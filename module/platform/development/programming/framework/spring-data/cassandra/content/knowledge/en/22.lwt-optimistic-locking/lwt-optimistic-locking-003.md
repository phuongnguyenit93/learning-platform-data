# The applied Result and Current Values When Conditions Do Not Match

In Apache Cassandra, a conditional statement such as `INSERT ... IF NOT EXISTS` or `UPDATE ... IF status = 'PENDING'` uses a **lightweight transaction (LWT)** to decide whether the operation is applied. The primary response field is the **`[applied]`** column: `true` means the condition held and the mutation was applied; `false` means the condition did not hold. When the condition does not match, Cassandra **may return the current values** of the row or relevant columns so the application understands why the conflict occurred.

The hard part here is not reading a boolean, but **interpreting the response accurately**: which data is actually returned, whether those values are still fresh by the time the application handles them, how to distinguish `[applied] = false` from a timeout, and when to re-read data before making a business decision.

This lesson belongs to the **LWT and Optimistic Locking** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module teaches Cassandra access via entity mapping, Repositories, `CassandraTemplate`, and CQL, while emphasizing query-driven table design, partition keys, consistency, paging, and performance control in a distributed data model. This lesson focuses on **LWT conditional responses and handling optimistic conflicts**, without treating LWT as a multi-table relational transaction.

**After this lesson, you will be able to:**

1. Read and classify `[applied] = true`, `[applied] = false`, and **unknown outcomes** caused by timeouts or infrastructure errors.
2. Know which current values **can** appear when `IF NOT EXISTS` or `IF column = value` fails.
3. Read LWT results using Java Driver 4.x and check **column definitions/nulls** before accessing values.
4. Use version/status as optimistic locking conditions without assuming write timestamps or consistency levels provide CAS.
5. Structure a DAO/service to return clear outcome types instead of merely throwing exceptions or returning contextless booleans.
6. Handle retries, idempotency, contention, multi-datacenter setups, and appropriate HTTP responses.
7. Write integration tests verifying **applied, not applied, and timeout cases**.

## 1. What Problem Does LWT Solve?

Suppose two workers concurrently receive requests to move a booking from `PENDING` to a terminal state:

- Worker A wants to transition to `CONFIRMED`.
- Worker B wants to transition to `CANCELLED`.

If both workers just issue regular `UPDATE`s, both writes may be acknowledged; Cassandra resolves the final cell value via **last-write-wins by write timestamp**. That **does not guarantee** only one worker is allowed to report "state transition completed."

With LWT, each worker sends **the condition it believes still holds**. For example:

```sql
UPDATE booking_state_by_id
SET status = 'CONFIRMED'
WHERE booking_id = ?
IF status = 'PENDING';
```

When two conditional operations compete on the same row within a valid consensus scope, Cassandra uses **Paxos/LWT** to decide the condition and outcome. One operation can receive `[applied] = true`, while the other receives `[applied] = false` because the current value has changed.

**Key point:** LWT checks the condition inside the consensus protocol. It is not merely running a client-side `SELECT` followed by an `UPDATE`.

## 2. Illustrative CQL Table: One Booking, One Partition

We use a state table keyed by `booking_id`:

```sql
CREATE TABLE IF NOT EXISTS booking_state_by_id (
    booking_id uuid PRIMARY KEY,
    status text,
    business_version bigint,
    holder_id uuid,
    last_event_id uuid,
    updated_at timestamp
);
```

| Column | Meaning |
| --- | --- |
| `booking_id` | Partition key; all writers for the same booking contend on one object |
| `status` | Status such as `PENDING`, `CONFIRMED`, `CANCELLED` |
| `business_version` | Application-managed business version for optimistic lock checks |
| `holder_id` | Party currently holding processing/reservation rights per the domain |
| `last_event_id` | ID of the applied request/event to support idempotency |
| `updated_at` | Business timestamp; **not automatically Cassandra's write timestamp** |

Sample data:

```sql
INSERT INTO booking_state_by_id (
    booking_id, status, business_version, holder_id, last_event_id, updated_at
) VALUES (
    5947e8fa-770c-43ce-a890-9b26c5e175dd,
    'PENDING',
    3,
    735a9cdb-3c13-462f-9d20-c4f51e52eed5,
    945eab85-38c1-41b0-bb12-8a31a931edce,
    '2026-11-25T03:00:00Z'
);
```

These UUIDs and timestamps are only **practice** data. The table is designed for queries by `booking_id` and does not support arbitrary scans by `status` merely because LWT is used.

## 3. The [applied] Column Is the Condition Result Contract

A CQL conditional statement returns a result containing a boolean **`[applied]`** field.

| Value | Meaning | Is It an Infrastructure Error? |
| --- | --- | --- |
| `[applied] = true` | Cassandra confirmed the condition was true and the mutation was applied | No |
| `[applied] = false` | Cassandra confirmed the condition was **false**; the conditional mutation was not applied | No |
| No response due to timeout/error | The client cannot determine the final outcome with certainty | **Possibly**, but does not mean `false` |

**Three points to remember:**

1. `[applied] = false` is a **valid returned query result**, typically mapped to a **business conflict**, not a mandatory `DataAccessException`.
2. `[applied] = true` indicates that **the conditional statement was applied**, not that all external side effects such as sending emails or charging cards have finished.
3. A timeout **has no reliable `[applied]` value**. A request may have been committed in the cluster while the client never received the response.

### Illustrative CQL

```sql
UPDATE booking_state_by_id
SET status = 'CONFIRMED', business_version = 4
WHERE booking_id = 5947e8fa-770c-43ce-a890-9b26c5e175dd
IF status = 'PENDING' AND business_version = 3;
```

If the existing row has `PENDING`, version `3`, and no competing writer changed it before the condition was decided, the expected output is:

```text
 [applied]
-----------
      True
```

If status/version has changed, the result might look like:

```text
 [applied] | status    | business_version
-----------+-----------+-----------------
     False | CANCELLED |                4
```

The `false` result table is **an illustration of the data shape**, not a guarantee that every Cassandra version always returns these exact columns, order, and sample values. The exact column set depends on **the `IF` condition, DML type, and schema**.

## 4. Why Does Cassandra Return Current Data When IF Fails?

When a condition is not satisfied, the client often needs to know **which version won**:

- You sent `IF status = 'PENDING'`, but the current value is `CANCELLED`.
- You sent `IF business_version = 3`, but the row is already at version `4`.
- You sent `INSERT ... IF NOT EXISTS`, but a booking already exists at that key.

Cassandra may return current values related to the condition so the application can:

1. Interpret **why the operation was not applied**.
2. Provide conflict details to the API or logs (when permitted).
3. Distinguish a **retry of the same business operation** from another competing request.
4. Decide whether to run **a fresh SELECT** to fetch the full current state.

**However:** those values reflect the state observed when evaluating the condition, **not an immutable snapshot once the response reaches the client**. Another writer may update the row immediately afterward.

## 5. Distinguishing IF NOT EXISTS and IF column = value

Two common conditional forms have **different checking semantics**:

| CQL Statement | Condition | Note When `false` |
| --- | --- | --- |
| `INSERT ... IF NOT EXISTS` | Creates only if the target row does not exist per CQL semantics | May return **values of the existing row** to indicate the conflict |
| `UPDATE ... IF status = ?` | Updates only if the `status` column equals the expected value | Usually includes **current values of the checked column** |
| `UPDATE ... IF status = ? AND business_version = ?` | Both conditions must hold together | Usually includes **current values of the columns in IF** |
| `UPDATE ... IF EXISTS` | Updates only if the row exists | If absent, **there is no full row to return** |
| `DELETE ... IF ...` | Deletes only when the condition holds | May return condition-related values on failure |

**Do not design a DAO assuming "every failed LWT returns the entire row."** In particular, when `IF EXISTS` fails, there is no row to provide; when `IF column = value` fails, columns **not in the IF clause** may be absent from the response.

### Example: Checking IF status When You Want holder_id

```sql
UPDATE booking_state_by_id
SET status = 'CONFIRMED'
WHERE booking_id = ?
IF status = 'PENDING';
```

If the result is `false`, you may see the current value of `status`. **Do not assume** `holder_id` or `updated_at` will always be present in the same response; inspect metadata or re-read by key if the business logic needs those fields.

## 6. Case 1: INSERT IF NOT EXISTS When the Row Already Exists

The application wants to create a new booking:

```sql
INSERT INTO booking_state_by_id (
    booking_id, status, business_version, holder_id, last_event_id, updated_at
) VALUES (?, 'PENDING', 1, ?, ?, ?)
IF NOT EXISTS;
```

Two requests with the same `booking_id`:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cassandra
    A->>C: INSERT booking=X IF NOT EXISTS
    B->>C: INSERT booking=X IF NOT EXISTS
    Note over C: LWT/Paxos on the same key, same consensus policy
    C-->>A: [applied] = true (illustrative)
    C-->>B: [applied] = false + existing data (if returned)
    Note over A,B: B must not be treated as a "server error" by default
```

When B receives `false`, there are two distinct business questions:

- **Is this a duplicate retry of A itself?** Compare `last_event_id`/idempotency key if that value is in the response or after a verification read.
- **Is this a booking created by another request?** If so, return a conflict and do not overwrite data.

**Caution on row existence:** `IF NOT EXISTS` is a row/key condition under Cassandra semantics and should not be equated with "every column is non-null." A row can exist even when some optional columns are null.

## 7. Case 2: UPDATE ... IF and the Condition Columns

Suppose a valid state for confirmation is `PENDING` at version `3`:

```sql
UPDATE booking_state_by_id
SET status = 'CONFIRMED',
    business_version = 4,
    updated_at = ?
WHERE booking_id = ?
IF status = 'PENDING' AND business_version = 3;
```

Two requests A and B both read version `3`. A applies first:

```text
A: expected status=PENDING, expected version=3
   -> [applied]=true, row transitions to CONFIRMED/version=4

B: expected status=PENDING, expected version=3
   -> [applied]=false,
      condition info may indicate status=CONFIRMED, version=4
```

You should not automatically execute:

```text
B: Sees new version is 4.
   Automatically changes expected version to 4 and retries UPDATE immediately.
```

That behavior may **overwrite A's decision** without checking whether the transition is still valid. Return a business conflict or re-run the state machine against the new information with a clear **retry limit**.

### Why Check Both status and version?

- `status` expresses **the required state** for the transition to be valid.
- `business_version` detects modifications even if status was moved back to an earlier value (an **ABA**-like scenario).
- Checking both conditions makes the contract stricter, but only holds if **all relevant writers update the version consistently and never bypass LWT**.

A plain column named `business_version` **does not enable optimistic locking automatically**. It only works when included in an atomic condition or managed by Spring Data via `@Version` in a supported version.

## 8. Case 3: IF EXISTS Has No Full Row Data

Statement:

```sql
UPDATE booking_state_by_id
SET status = 'PENDING'
WHERE booking_id = ?
IF EXISTS;
```

If the target row **does not exist**, `[applied] = false`. There is no basis for extracting `holder_id`, `status`, or `business_version` from a non-existent row.

**Why still use IF EXISTS?**

- You do not want a regular `UPDATE` to create new data as an upsert.
- You need to distinguish "the row already existed" from "the row was never created."
- You want an operation to succeed only when the target record exists.

**Important limitation:** `IF EXISTS` only checks **existence**, not a specific business transition. If the row is `CANCELLED`, `UPDATE ... SET status = 'PENDING' IF EXISTS` can still be applied. To check the prior state, use `IF status = ?` or an appropriate version/state machine mechanism.

## 9. Returned Data Is Not SELECT * by Default

Habits from relational databases may lead developers to expect:

```sql
UPDATE ... IF ... RETURNING *;
```

However, Cassandra LWT does not have a general SQL `RETURNING *` contract like that. Data returned in a conditional response depends on statement type and condition:

1. **Conditional INSERT when the row exists** may return columns of the existing row.
2. **Failed conditional UPDATE/DELETE** may return the columns checked in `IF`.
3. **Failed `IF EXISTS`** has no existing row to return in full.
4. **`Applied = true`** typically only needs the success boolean; do not assume all existing columns are echoed back.
5. Different Cassandra/driver versions and query shapes can vary in **column set, nulls, column names, and metadata**.

### Safe API Rules

**Only read a column after confirming it is actually present in `ColumnDefinitions`.** Then check for null before reading primitive types. If the data is not returned and the service needs full state, execute a **SELECT by primary key** with an appropriate consistency level, understanding that it is a read at a different point in time.

Do not rely on **the second/third positional index** in `Row` when you can read by explicit column name; response column order can vary across conditional statements.

## 10. Java Driver 4.x: Reading [applied] from Row

Assuming the application configured `CqlSession` via Spring and the table exists:

```java
import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public class BookingTransitionGateway {
    private final CqlSession session;
    private final PreparedStatement transition;

    public BookingTransitionGateway(CqlSession session) {
        this.session = session;
        this.transition = session.prepare("""
            UPDATE booking_state_by_id
            SET status = ?, business_version = ?,
                last_event_id = ?, updated_at = ?
            WHERE booking_id = ?
            IF status = ? AND business_version = ?
            """);
    }

    public ResultSet executeTransition(
            UUID bookingId,
            String newStatus,
            long nextVersion,
            UUID eventId,
            Instant now,
            String expectedStatus,
            long expectedVersion) {

        BoundStatement statement = transition.bind(
                newStatus,
                nextVersion,
                eventId,
                now,
                bookingId,
                expectedStatus,
                expectedVersion)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_SERIAL);

        return session.execute(statement);
    }
}
```

This example presents a clean API, though in production **you should not let `ResultSet` leak out across controllers/services**: the DAO layer should convert it into a **typed outcome** and separate conflicts from infrastructure errors. The `ConsistencyLevel` settings above are illustrative; real choices depend on RF, topology, and writer strategy, especially in multi-DC setups.

### Reading the [applied] Boolean

```java
ResultSet rs = gateway.executeTransition(
    bookingId, "CONFIRMED", 4L, eventId, Instant.now(),
    "PENDING", 3L);

Row response = rs.one();
if (response == null) {
    throw new IllegalStateException(
            "Conditional statement returned no result row");
}

boolean applied = response.getBoolean("[applied]");
if (applied) {
    // Transition was applied.
} else {
    // Condition not met; read current values if returned.
}
```

The driver also has the convenience API `ResultSet.wasApplied()` to check the conditional outcome. In practice, you should still **understand Row metadata/values** when you need to explain conflicts; a single boolean does not carry current status/version.

**Do not infer `applied = false` by checking `rs.one() == null`.** A valid conditional result has an `[applied]` row; if none is present, that is a different situation to classify according to the driver contract.

## 11. Java Driver: Reading Current Values Defensively

Suppose the `IF` clause checks `status` and `business_version`. On a failed LWT, the response may contain these two current values. **Do not access columns arbitrarily before checking metadata**:

```java
import com.datastax.oss.driver.api.core.cql.Row;

static String currentStatusOrNull(Row row) {
    if (!row.getColumnDefinitions().contains("status")) {
        return null; // This column is absent from the conditional response.
    }
    return row.isNull("status") ? null : row.getString("status");
}

static Long currentVersionOrNull(Row row) {
    if (!row.getColumnDefinitions().contains("business_version")) {
        return null;
    }
    return row.isNull("business_version")
            ? null : row.getLong("business_version");
}
```

The two functions above **return null in two distinct cases**: the column **is absent from the response** or the column **is present with SQL/CQL NULL**. If the application needs to distinguish them precisely, do not share a single `null`; return a state type such as `NOT_RETURNED`/`PRESENT_NULL`/`PRESENT_VALUE`.

**Why check null before `getLong`?** `long` is a primitive and cannot represent null. Use `row.isNull(...)` to avoid mistaking "no version" for a valid number or hitting a decoding error. When version is modeled as a nullable `Long` in the domain, do not automatically treat null as version `0` unless the contract specifies it.

### Complete Example of Three Field States

```java
enum FieldPresence {
    NOT_RETURNED,
    PRESENT_NULL,
    PRESENT_VALUE
}

record CurrentField<T>(FieldPresence presence, T value) {}

static CurrentField<String> inspectStatus(Row row) {
    if (!row.getColumnDefinitions().contains("status")) {
        return new CurrentField<>(
                FieldPresence.NOT_RETURNED, null);
    }
    if (row.isNull("status")) {
        return new CurrentField<>(
                FieldPresence.PRESENT_NULL, null);
    }
    return new CurrentField<>(
            FieldPresence.PRESENT_VALUE, row.getString("status"));
}
```

This snippet uses Java `record` support. `CurrentField` and `FieldPresence` are **application-layer models**, not classes returned by Cassandra. They prevent the API from implicitly claiming it read the current status when the driver actually **did not return that column**.

## 12. Caution with IF NOT EXISTS: Current Row and Idempotency

When `INSERT ... IF NOT EXISTS` is rejected, Cassandra may respond with data from the existing row. For example:

```sql
INSERT INTO booking_state_by_id (
    booking_id, status, business_version,
    holder_id, last_event_id
) VALUES (
    5947e8fa-770c-43ce-a890-9b26c5e175dd,
    'PENDING', 1,
    735a9cdb-3c13-462f-9d20-c4f51e52eed5,
    945eab85-38c1-41b0-bb12-8a31a931edce
) IF NOT EXISTS;
```

If `[applied] = false`:

- **Do not take `[applied]` alone and conclude this booking belongs to someone else.**
- Check `last_event_id`/request ID if the response returns it and policy permits.
- If the existing ID matches the retried request, this **may be a retry** of an already completed operation.
- If the ID differs, it may be a competing request; return a conflict per business rules.
- If the needed field **is not in the response**, read by `booking_id` and decide using state/version.

**Important:** an existing record having the same `last_event_id` is an idempotency signal only when **the entire ID-issuing and field-updating workflow is reliably designed**. Do not treat an arbitrary client-supplied string as proof of booking ownership.

## 13. A False Response Does Not Lock State for Subsequent Processing

Suppose `UPDATE ... IF status = 'PENDING'` returns:

```text
[applied] = false
status    = CONFIRMED
version   = 4
```

Right after Cassandra decides the condition, another writer can transition `CONFIRMED` to `CANCELLED`/version `5`. By the time the service receives the response:

```text
Time T1: B's CAS does not apply; current=CONFIRMED/v4.
Time T2: Writer C applies a new transition; current=CANCELLED/v5.
Time T3: B receives response containing CONFIRMED/v4.
```

**Do not interpret a false response as "a snapshot locked for B to read forever."** It is conflict information from the moment the conditional statement was processed; no new transaction automatically protects subsequent actions.

Therefore, if the service wants to **attempt another transition**, it must issue a **new LWT condition** based on a domain-valid state/version instead of issuing a regular write based on stale info.

### Should You SELECT Again Immediately?

Not always:

- If the API only needs to return `409 Conflict`, the columns returned by the conditional response may suffice for a safe message.
- If retry logic needs to evaluate a new state, re-read or issue a new CAS with explicit expected state/version.
- If displaying booking details, a SELECT by key may be required because an LWT response does not promise to return all columns.

**Re-reading is not an immutable snapshot either.** If correctness requires protection between read and write, the condition must be checked **inside the next mutation**.

## 14. Distinguishing Business Conflicts from Unknown Outcomes

Do not use a single boolean to represent every case:

```mermaid
flowchart TD
    A["Execute UPDATE ... IF"] --> B{"Valid response received?"}
    B -->|"Yes"| C{"[applied]"}
    C -->|"true"| D["APPLIED: continue business flow"]
    C -->|"false"| E["CONFLICT: inspect current fields if present"]
    B -->|"Timeout/error"| F["UNKNOWN / ERROR: classify"]
    F --> G{"Might it have committed?"}
    G -->|"Yes/unclear"| H["Reconcile by ID/version; no blind retry"]
    G -->|"Definite schema/permission error"| I["Fix config/query, report error"]
```

| Outcome Category | Was the Operation Applied? | Handling |
| --- | --- | --- |
| **APPLIED** | Confirmed | Return success, execute idempotent side effects |
| **NOT_APPLIED** | Condition not met; LWT mutation not applied | Return conflict or re-evaluate state machine |
| **UNKNOWN** | Client **does not know for sure** | Reconcile, read-verify, bounded retry if safe |
| **FAILED_INFRA** | Request failed due to config/connection/overload/permission | Handle by error type; do not disguise as conflict |

**Forbidden anti-pattern:**

```java
try {
    return executeConditionalUpdate();
} catch (RuntimeException ex) {
    return false; // WRONG: turns a timeout into "condition did not match".
}
```

A timeout can occur **after the mutation was applied** but before the client received the response. If the service returns a conflict in that case, the user might submit a new request and trigger duplicate side effects.

## 15. Designing a Typed Outcome Instead of Returning Only a Boolean

A testable DAO layer should expose a **clearly classified outcome**:

```java
import java.util.UUID;

public sealed interface CasOutcome {
    record Applied(UUID bookingId, long newVersion)
            implements CasOutcome {}

    record Rejected(
            UUID bookingId,
            CurrentField<String> currentStatus,
            CurrentField<Long> currentVersion)
            implements CasOutcome {}

    record Unknown(UUID bookingId, String reason)
            implements CasOutcome {}
}
```

The snippet above illustrates Java 17+; `CurrentField` is the type defined in Section 11. If the system uses an older Java version, use classes/enums instead of a `sealed interface`.

Mapping the response:

```java
Row row = result.one();
if (row == null) {
    throw new IllegalStateException("No LWT result row");
}

if (row.getBoolean("[applied]")) {
    return new CasOutcome.Applied(bookingId, newVersion);
}

return new CasOutcome.Rejected(
        bookingId,
        inspectStatus(row),
        inspectVersion(row)); // Analogous to inspectStatus for bigint.
```

`inspectVersion` is **a helper analogous to `inspectStatus`** shown earlier and should be added in a real project. Response mapping belongs in the DAO/gateway; controllers should only know `Applied`/`Rejected`/`Unknown`, not depend on the driver column `[applied]`.

### Do Not Mechanically Turn Every Exception into Unknown

A DAO can map timeouts/retryable errors into an outcome requiring reconciliation per contract, but **invalid CQL**, wrong mapping, or permission errors are not "might have written" states in the same way. Classify exceptions accurately according to **driver and deployment environment**.

For severe errors the system cannot handle, **throw a structured exception** rather than forcing everything into an `Unknown` type.

## 16. @Version and Optimistic Locking in Spring Data Cassandra

Spring Data Cassandra supports optimistic locking for entities marked with **`@Version`** in supported versions. With proper mapping, Spring Data can use **compare-and-set/LWT** to prevent updates with a stale version.

Entity example:

```java
import java.util.UUID;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("booking_state_by_id")
public class BookingState {
    @PrimaryKey("booking_id")
    private UUID bookingId;

    private String status;

    @Version
    private Long businessVersion;

    // Add constructors/getters/setters as required by mapping.
}
```

**Note:** when mapping `businessVersion` to column `business_version`, declare `@Column("business_version")` if your naming strategy does not convert it automatically as desired. For example:

```java
@Version
@org.springframework.data.cassandra.core.mapping.Column("business_version")
private Long businessVersion;
```

With proper mapping and a supported version, updating an entity carrying a stale version can raise **`OptimisticLockingFailureException`**. However, an important difference from the Java Driver:

- **Repository/Template at the entity layer** can **translate conflicts into exceptions** per API contract.
- That **does not mean** the exception always includes the current values of `status` and `business_version`.
- If the business logic needs to return the current version to the user, **re-read after the conflict** or use a custom gateway for the LWT response.
- Do not increment `@Version` manually alongside the framework's versioning mechanism without understanding how it manages values.

**This lesson uses `business_version` in two different ways for comparison:** one as a regular field checked manually by the application via `IF`; the other as a field annotated with `@Version` managed by the framework. **Do not combine both mechanisms arbitrarily** on the same entity/write path.

## 17. Repository and @Query: Do Not Automatically Infer [applied]

Repositories help read/write entities and express queries via method names or `@Query`:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface BookingStateRepository
        extends CassandraRepository<BookingState, UUID> {
}
```

However, distinguish:

1. A regular `repository.save(entity)` is a mapping/write operation per the repository contract. It does not automatically apply `IF status = ?` just because the entity has a `status` field.
2. For entities with **`@Version`**, the Spring Data module supports optimistic locking under its own rules; check your version and exception contract.
3. A `@Query` with `UPDATE ... IF ...` **does not guarantee** that arbitrary repository return types will directly expose `Row`/`[applied]`/current fields as you expect.
4. Derived queries are usually **not the right place** to handle metadata-rich conditional responses.

When the goal is simply to **reject stale updates**, `@Version` can be clear enough. When you need to **return current status/version from the LWT response** or classify detailed outcomes, a custom DAO using `CqlSession` is usually easier to control.

### CassandraTemplate and CqlOperations

`CassandraTemplate` provides mapping/query/options. `CqlOperations`/`CqlTemplate` lets you execute CQL and use a `RowMapper`/callback. If the API/version supports reading conditional results and full options cleanly, you can use them; otherwise drop to the Java Driver to control `BoundStatement` and `ResultSet` explicitly.

Do not open a new `CqlSession` per LWT. Inject **the same Spring-managed session bean** so all access paths share connection infrastructure.

## 18. Regular Consistency Levels and Serial Consistency

A conditional statement involves **two types of consistency**:

| Category | Example Values | Function |
| --- | --- | --- |
| Regular consistency | `ONE`, `LOCAL_QUORUM`, `QUORUM`, `ALL` | Replica requirements for the normal read/write/apply phase |
| Serial consistency | `SERIAL`, `LOCAL_SERIAL` | Scope of the **Paxos/LWT** consensus phase |

Java Driver 4.x:

```java
BoundStatement statement = prepared.bind(
        newStatus, newVersion, eventId, now,
        bookingId, expectedStatus, expectedVersion)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_SERIAL);
```

**Do not confuse them:** `LOCAL_QUORUM` does not create compare-and-swap, and `LOCAL_SERIAL` does not replace regular consistency. A statement becomes an LWT because it has **`IF`**.

In multi-datacenter systems, `LOCAL_SERIAL` reaches consensus only within the local DC under Cassandra's model, so **it does not automatically enforce global invariants if competing writers hit the same key across multiple DCs**. Analyze `SERIAL` or explicit writer ownership/routing carefully.

### Scope Boundaries

LWT protects conditions within the scope of the operation and designed key. It **does not turn multiple tables/partitions into a general ACID transaction**. If a booking appears across multiple denormalized tables, LWT succeeding on the state table does not prove copies in timeline/search tables have been updated.

## 19. Optimistic Locking and Business State Machines

Suppose the workflow is:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CONFIRMED: Payment succeeded
    PENDING --> CANCELLED: Cancelled before payment
    CONFIRMED --> FULFILLED: Fulfilled
    CONFIRMED --> CANCELLED: Cancelled per policy
    FULFILLED --> [*]
    CANCELLED --> [*]
```

An optimistic lock does not know **which transitions are valid**. The condition `IF business_version = 3` only verifies the version has not changed; it does not decide that transitioning `CANCELLED → PENDING` violates business rules.

Therefore:

- **State machine** defines which transitions are allowed.
- **Version/status checks via LWT** protect the decision under concurrency.
- **Idempotency key** prevents executing the same intent multiple times.
- **Reconciliation/outbox** protects side effects and denormalized tables.

Do not treat `[applied] = true` as a guarantee that the application has completed **all** workflow steps outside Cassandra.

## 20. Handling Conflicts in HTTP APIs

A `PATCH /bookings/{id}/status` API may accept **`expectedVersion`** from the client under an optimistic concurrency contract. The service executes CAS, then maps:

| Internal Outcome | Common HTTP Status | Notes |
| --- | --- | --- |
| `Applied` | `200 OK` / `204 No Content` | Return payload or empty body per contract |
| `Rejected` due to changed version/state | `409 Conflict` | May use `412 Precondition Failed` if based on `If-Match`/ETag |
| `Rejected` because record does not exist | `404 Not Found` in appropriate contracts | Failed `IF EXISTS` has no full row data |
| Timeout/unknown outcome | `503 Service Unavailable` or API retry/reconcile status | Never claim with certainty that the mutation did not apply |
| Invalid input/transition | `400 Bad Request` or `422 Unprocessable Content` | Distinguish business rule violations from concurrent conflicts |

### Example Safe Conflict Payload

```json
{
  "code": "BOOKING_VERSION_CONFLICT",
  "message": "Booking has changed; please reload before trying again.",
  "currentStatus": "CONFIRMED",
  "currentVersion": 4,
  "retryable": false
}
```

The `currentStatus`/`currentVersion` fields should appear **only when the backend actually has valid data and the caller is authorized to see it**. If the conditional response did not return those columns, **omit the fields or mark them unknown** rather than guessing a version. If the latest data is needed, perform a `SELECT` by key and verify authorization before returning it.

**Never return another tenant's holder/owner details** in a conflict response simply because Cassandra returned some current columns. LWT does not replace authorization.

## 21. Should Conflicts Be Retried Automatically?

**Do not blindly retry every `[applied] = false`.** It is a meaningful business event: your prior assumption no longer holds.

For example:

```text
Worker A: PENDING/v3 -> CONFIRMED/v4 [applied=true]
Worker B: PENDING/v3 -> CANCELLED/v4 [applied=false]
```

If B inspects the new version and automatically swaps in `IF version = 4` so `CANCELLED` wins, B has **changed the business decision** without evaluating the workflow. Proper handling can be:

- Stop and return a conflict for the caller to decide.
- Re-read, check if the transition is still allowed, and then submit a **new CAS**.
- If the request is an idempotent retry of an already-applied operation, return the equivalent success.
- For explicitly designed commutative operations, bounded retries may be used while still protecting version/state and side effects.

### Bounded Retry Plan

```text
1. Each request carries a stable idempotency key.
2. Attempt CAS against expected state/version.
3. If applied: record success.
4. If false: inspect returned current values / re-read when needed.
5. If same event already processed: return idempotent result.
6. If real conflict: return conflict or feed into state machine.
7. If timeout: reconcile; do not guess false.
8. Cap retry count and backoff per policy.
```

Do not generate a new `eventId` for **the same retried request** if the idempotency contract must recognize the same intent. If the event ID changes on every attempt, a committed attempt whose response was lost can be mistaken for a brand-new transaction.

## 22. Are Returned Current Values Read-Your-Writes?

**No.** When `[applied] = false`, current fields describe the state involved in evaluating the condition; they are not a guarantee that the client read a transactional snapshot or holds a lock on the row.

Distinct concepts:

| Concept | Definition |
| --- | --- |
| Current values in LWT false | Data Cassandra may return to explain why the condition failed |
| Read-your-writes | Seeing the effects of a client's own writes under appropriate consistency/topology |
| Linearizable conditional operation | Condition evaluated via consensus protocol within the protected scope |
| Long-lived snapshot | Dataset remaining unchanged across multiple reads |
| Entity version | Business/framework value used to guard against stale updates |

Do not infer from a returned current value that **the entire row, all tables, or all DCs** were locked/read in a single snapshot. Cassandra LWT provides guarantees scoped to its condition, not multi-table relational transactions for business APIs.

## 23. Timeouts, Unavailable Errors, and Contention

LWT has higher coordination overhead than regular writes and is sensitive to contention on the same partition. Scenarios:

| Scenario | Is [applied] Present? | Strategy |
| --- | --- | --- |
| Condition false | Yes, `false` | Business conflict |
| Condition true | Yes, `true` | Continue business flow |
| Client timeout before response | Usually no valid response | Unknown/reconcile |
| Replica unavailable | No confirmed conditional outcome | Check availability/topology, controlled retry |
| Multi-writer contention | Possible conflicts, timeouts, or version-specific contention errors | Limit concurrent CAS per key, backoff |
| Schema/permission error | Invalid execution | Fix query/config; do not retry infinitely |

**Especially for timeouts:** an error response does not prove the condition was false. Do not convert every `WriteTimeoutException` or other driver error into `NOT_APPLIED`. A conditional request may already have been decided/applied in the cluster before the client gave up.

### Reconciling After Unknown

1. Use `booking_id` and the stable event ID to re-read.
2. Check `last_event_id`/version/status according to the workflow.
3. Classify as "already completed," "belongs to another request," or "still unclear."
4. Retry only under an idempotent policy.
5. Emit metrics for unknown outcomes and manual interventions.

A `SELECT` after a timeout must also use appropriate consistency and **is not standalone proof** while concurrent activity or replication lag persists.

## 24. Integration Testing False Responses

A unit test mocking a boolean is necessary, but **does not prove which columns Cassandra returns**. Run integration tests against Cassandra at the same version as production or an equivalent environment.

**Prepare a row:**

```sql
INSERT INTO booking_state_by_id (
    booking_id, status, business_version, holder_id, last_event_id
) VALUES (
    5947e8fa-770c-43ce-a890-9b26c5e175dd,
    'PENDING', 3,
    735a9cdb-3c13-462f-9d20-c4f51e52eed5,
    945eab85-38c1-41b0-bb12-8a31a931edce
) IF NOT EXISTS;
```

**Test A — Applied:**

```sql
UPDATE booking_state_by_id
SET status = 'CONFIRMED', business_version = 4
WHERE booking_id = 5947e8fa-770c-43ce-a890-9b26c5e175dd
IF status = 'PENDING' AND business_version = 3;
```

Expected in a clean test environment: `[applied] = true`.

**Test B — Not applied due to stale version:**

```sql
UPDATE booking_state_by_id
SET status = 'CANCELLED', business_version = 4
WHERE booking_id = 5947e8fa-770c-43ce-a890-9b26c5e175dd
IF status = 'PENDING' AND business_version = 3;
```

Expected: `[applied] = false`. Log **the actual column list** in the response and assert values of `status` and `business_version` **only when present in metadata**.

**Test C — IF NOT EXISTS when row already exists:**

```sql
INSERT INTO booking_state_by_id (
    booking_id, status, business_version
) VALUES (
    5947e8fa-770c-43ce-a890-9b26c5e175dd,
    'PENDING', 1
) IF NOT EXISTS;
```

Expected: `[applied] = false`; verify which current fields the response contains on the Cassandra/driver version under test.

**Test D — IF EXISTS when row is absent:**

```sql
UPDATE booking_state_by_id
SET status = 'PENDING'
WHERE booking_id = 81760cbb-c387-4fbd-96ba-993ce66247d0
IF EXISTS;
```

Expected for an ID with no prior row: `[applied] = false`, **do not expect a full current row**.

**Test data requirements:** use a dedicated keyspace and fresh IDs with no prior data; never run against real bookings. For repeatable tests, reset data per policy and do not assume a `DELETE` instantly erases all historical tombstones.

## 25. Testing with Java Driver: Metadata and Nulls

An integration test should check three layers of information:

```java
ResultSet result = session.execute(boundStatement);
Row row = result.one();

if (row == null) {
    throw new AssertionError("Expected conditional response row");
}

boolean applied = row.getBoolean("[applied]");

// Verify result shape:
boolean hasStatus =
        row.getColumnDefinitions().contains("status");
boolean hasVersion =
        row.getColumnDefinitions().contains("business_version");

if (!applied && hasStatus && !row.isNull("status")) {
    String currentStatus = row.getString("status");
    // Assert status against test state, not column order.
}

if (!applied && hasVersion &&
        !row.isNull("business_version")) {
    long currentVersion = row.getLong("business_version");
    // Assert version against stored data.
}
```

In the test environment, log:

- `row.getColumnDefinitions()`: which columns actually appear.
- `applied`: true/false.
- Presence/absence of `status`, `business_version`.
- Null/non-null values.
- Cassandra server / Java Driver / Spring Data versions.

**In production, do not dump all columns containing PII/sensitive IDs** just to debug conflicts. Logs may record column names, conflict counts, latency, query shape, and correlation IDs per security policy.

## 26. Testing Concurrency: Two Writers on the Same Version

To verify optimistic locking, create a test booking with `status = PENDING` and version `3`, then run two concurrent requests:

```text
Writer A:
  SET status=CONFIRMED, version=4
  IF status=PENDING AND version=3

Writer B:
  SET status=CANCELLED, version=4
  IF status=PENDING AND version=3
```

When both execute under the same LWT scope and no writer bypasses the condition, expect that **both cannot return applied=true**. Normally one wins and one fails the condition; under load/faults, timeouts or unknown outcomes may occur.

After the test:

1. Read the row by `booking_id` to verify final state.
2. Compare current fields in the false response with the current data at receipt/query time, accepting they may differ if further writes occurred.
3. Verify only the applied worker is allowed to trigger subsequent side effects, and that side effects are idempotent.
4. Check for any writer using regular updates that could break the invariant.
5. Measure conflict rate, p95/p99 latency, and retry counts.

**Do not use both API calls returning HTTP 200 as proof that both LWTs applied.** HTTP mapping can be buggy; integration tests must inspect `[applied]` directly.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `[applied] = false` as a network error | Pointless retries, wrong HTTP status | Handle as a business conflict |
| Converting timeout into `false` | Hides the possibility that the operation committed | Return unknown/reconcile |
| Assuming a failed LWT always returns `SELECT *` | Reading missing columns, decoder errors, data leaks | Check ColumnDefinitions; re-read when needed |
| Calling `getLong` on a null version column | Incorrect handling or exception | Check `isNull` and metadata |
| Treating an unreturned field as an actual DB null | Reports wrong current state | Distinguish NOT_RETURNED/PRESENT_NULL |
| Returning current holder to another tenant | Data leak | Enforce authorization and data minimization |
| Blindly incrementing expected version and retrying on conflict | Overwrites another valid transition | Re-run state machine, bound retries |
| Using regular `UPDATE` on another writer | Breaks LWT invariant | Standardize write paths |
| Thinking `QUORUM` equals CAS | Lost updates still happen | Use `IF`/`@Version` as required |
| Not using a stable event ID | Retries create duplicate side effects | Idempotency key/last event tracking |
| Using `IF EXISTS` as a valid-state check | Applies invalid transition when row exists | Check specific status/version |
| Treating a false response as an immutable snapshot | Decisions made on stale state | Revalidate/issue new CAS when needed |
| Mocking repositories only, skipping real response tests | Fails to catch missing current fields | Integration test against Cassandra |
| Looking only at average latency | Misses contention/tail latency | Measure p95/p99 and conflict rate |

## 28. API Selection Matrix

| Need | Reasonable Choice | Reason |
| --- | --- | --- |
| CRUD without CAS | Repository/`CassandraTemplate` | Minimal code, leverages mapping |
| Optimistic locking by entity version | `@Version` if supported by Spring Data version | Framework manages version/conflicts |
| Need `applied` and current fields on failed LWT | **`CqlSession` + `PreparedStatement` + `Row`** | Clear control over response and metadata |
| Simple conditional CQL with sufficient framework callbacks | `CqlOperations`/`CqlTemplate` | Execute CQL and map results via callback |
| Multi-DC LWT | API with explicit serial/regular CL support | Requires consensus/writer ownership policy |
| Conflict HTTP response with full status/version | Custom gateway + DTO | Keeps controllers decoupled from `Row` |
| History of all transitions | Dedicated event/audit table | LWT responses are not an event log |
| Cross-table ACID transactions and side effects | Proper workflow/outbox/saga design | Cassandra LWT does not solve this alone |

**Tool selection rule:** prefer the highest abstraction that faithfully expresses **the write condition, outcome, and required observability**. Dropping down to the Java Driver is justified when you need exact conditional response inspection, without turning all CRUD into driver code just to see `[applied]`.

## 29. Self-Check Questions

**Question 1.** Is `[applied] = false` an exception or a timeout?

<details>
<summary>Suggested Answer</summary>

No. It is a valid LWT result when the condition is not met; a timeout can leave an unknown outcome and must be handled separately.
</details>

**Question 2.** Why must you not always read `holder_id` from a failed `UPDATE ... IF status = ?` response?

<details>
<summary>Suggested Answer</summary>

Because the response may include only the columns checked in `IF`, not the entire row. Inspect column metadata or run a SELECT when holder details are required.
</details>

**Question 3.** `INSERT ... IF NOT EXISTS` returns false and the current `last_event_id` matches the request ID. What can be concluded?

<details>
<summary>Suggested Answer</summary>

This may be a retry of an already-applied request. Verify the idempotency contract and related data before returning an equivalent success; do not assume every false belongs to someone else's booking.
</details>

**Question 4.** Why does a `business_version` column on an entity not automatically enforce optimistic locking?

<details>
<summary>Suggested Answer</summary>

A plain field is just data. You need `IF business_version = ?`/LWT or Spring Data's supported `@Version` mechanism used properly to guard against stale updates.
</details>

**Question 5.** Cassandra returns `status = 'CONFIRMED'` in a false response. Is that value guaranteed to still hold one second later?

<details>
<summary>Suggested Answer</summary>

No. Another writer may update the row right after LWT evaluated the condition. To make a change based on the new state, enforce it with a fresh atomic condition.
</details>

**Question 6.** When the version field is present in `Row` as null, can `getLong` be called directly as a valid version?

<details>
<summary>Suggested Answer</summary>

No. Check `isNull` before reading primitives and maintain a contract distinguishing null, unreturned columns, and actual version numbers.
</details>

**Question 7.** Does `LOCAL_QUORUM` replace `LOCAL_SERIAL` on a conditional update?

<details>
<summary>Suggested Answer</summary>

No. Regular consistency and serial consistency are two separate settings; LWT uses a distinct Paxos consensus phase.
</details>

**Question 8.** When a client times out after an LWT, should it immediately retry with a new event ID?

<details>
<summary>Suggested Answer</summary>

No. The prior request may have already been applied. Use a stable event ID, perform verification reads/reconciliation, and use bounded retries under an idempotency policy.
</details>

**Question 9.** Does a `@Version` conflict always carry the current status/version inside the exception?

<details>
<summary>Suggested Answer</summary>

No. The framework may throw `OptimisticLockingFailureException` without carrying the full current row. If the API needs that info, use a custom DAO or re-read after the conflict.
</details>

**Question 10.** Does `applied=true` from an LWT on the state table prove that the timeline table and email notification also succeeded?

<details>
<summary>Suggested Answer</summary>

No. LWT only protects the condition scope executed by Cassandra. Writes to other tables and side effects require independent retry/outbox/reconciliation.
</details>

## 30. Production Deployment Checklist

1. Does the **partition key** match the exact object whose invariant must be protected?
2. Do all related writers follow **the same conditional/LWT policy**, avoiding regular-write bypasses?
3. Does the `IF` clause verify the **status, version, and owner** required by the domain?
4. Does the DAO read and classify **`[applied] true/false`** accurately?
5. On `false`, does code read only **columns present in ColumnDefinitions**?
6. Does it distinguish **unreturned columns**, **null columns**, and **actual values**?
7. Is current-state data returned via the API restricted by **tenant/authorization**?
8. Are **timeouts/unknown outcomes** handled differently from business conflicts?
9. Are idempotency/event IDs **stable across retries**?
10. Do you avoid infinite immediate retries or blindly incrementing expected version after a conflict?
11. Do regular consistency and serial consistency fit your RF/topology?
12. Does multi-DC writer ownership protect the intended invariant?
13. Is Spring Data `@Version` verified for your exact version/mapping and integration-tested?
14. Are `INSERT IF NOT EXISTS` true/false, `UPDATE IF` true/false, and `IF EXISTS` false all tested?
15. Are concurrency, infrastructure failures, timeouts, and HTTP status mappings tested?
16. Are metrics logged for **applied rate, conflict rate, unknown outcomes, and p95/p99 latency**?
17. Is there a reconciliation workflow for denormalized tables and external side effects?

## 31. Key Takeaways

- **`[applied] = true`**: the conditional statement was applied. **`[applied] = false`**: the condition did not match—not a network error. **Timeout**: the outcome may be unknown.
- When an LWT fails, Cassandra **may return current data**, but **does not guarantee every `IF` variant returns the whole row**.
- With `IF status = ?` or `IF business_version = ?`, a false response usually contains current values **of the checked columns**. With `IF NOT EXISTS`, it may contain data from the existing row. With failed `IF EXISTS`, there is no full row to return.
- Use **`Row.getColumnDefinitions()`** and **`Row.isNull(...)`** before reading fields. **Never return a guessed column** when the response does not contain it.
- Current values in a false response **are not an immutable snapshot**. To make a new decision, use a state machine and a fresh CAS; re-reading cannot replace an atomic condition.
- Spring Data Cassandra's **`@Version`** can support optimistic locking, but conflict exceptions **do not automatically carry the current row**. When detailed metadata is needed, use a custom gateway/Java Driver.
- **Regular consistency** and **serial consistency** differ; `QUORUM` does not create CAS, and `LOCAL_SERIAL` must be evaluated carefully in multi-DC setups.
- **Do not retry blindly** on timeouts or conflicts. Use stable event IDs, idempotency, reconciliation, and bounded concurrency.
- LWT protects **conditions within the operation's scope**, not multi-table transactions, event history, or external side effects outside Cassandra.

### References

- [Apache Cassandra – CQL data manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra – CQL consistency levels](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/consistency.html)
- [Apache Cassandra – Architecture overview](https://cassandra.apache.org/doc/stable/cassandra/architecture/overview.html)
- [Apache Cassandra Java Driver – Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/)
- [Apache Cassandra Java Driver – Prepared statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Apache Cassandra Java Driver – Consistency](https://apache.github.io/cassandra-java-driver/4.18.0/core/consistency/)
- [Spring Data for Apache Cassandra – Optimistic locking](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Repository query methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
- [Spring Data for Apache Cassandra – CqlTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html)
