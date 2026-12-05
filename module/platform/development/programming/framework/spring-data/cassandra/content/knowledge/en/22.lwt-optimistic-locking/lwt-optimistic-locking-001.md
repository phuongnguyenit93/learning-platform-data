# Lightweight Transactions and Conditional Updates

## 1. The Problem: Two Requests Trying to Modify the Same Record

In **Spring Data Cassandra**, `CassandraRepository.save(...)`, `CassandraTemplate`, `CqlTemplate`, and regular CQL `INSERT`/`UPDATE` statements are primarily based on **upsert** by primary key. This fits many distributed systems that can safely rewrite the same value, but it does not automatically enforce rules such as:

- A reservation code may only be claimed successfully by the first caller.
- An order may only transition from `PENDING` to `PAID` if it is still `PENDING`.
- Two users editing the same object must not silently overwrite each other's changes.
- An idempotency key cannot be used by two requests for two different operations.
- An object should only be deleted when it is still at the expected version or in an allowed state.

Consider this example:

```text
Initial state: order.status = PENDING

Worker A: SELECT -> PENDING
Worker B: SELECT -> PENDING
Worker A: UPDATE status = PAID
Worker B: UPDATE status = CANCELLED

Both UPDATEs can typically be accepted.
The final state depends on write timestamps/conflict resolution rules,
not the business rule "whoever checked first gets the right to modify".
```

A **read-then-write** sequence is not an atomic compare-and-set. Even if both read and write use `LOCAL_QUORUM`, another writer can still intervene in the gap between the two requests.

**Lightweight transaction (LWT)** is Cassandra's mechanism for supporting **conditional operations**, such as `INSERT ... IF NOT EXISTS`, `UPDATE ... IF status = 'PENDING'`, and `DELETE ... IF EXISTS`. LWT relies on a **Paxos**-family consensus protocol so replicas coordinate to decide whether the mutation is applied.

```mermaid
flowchart TD
    A["Two clients read status=PENDING"] --> B["Client A: UPDATE ... IF status='PENDING'"]
    A --> C["Client B: UPDATE ... IF status='PENDING'"]
    B --> D["Cassandra coordinates the condition via LWT"]
    C --> D
    D --> E["One state transition is applied"]
    D --> F["The competing attempt no longer matches the condition"]
    E --> G["applied=true"]
    F --> H["applied=false"]
```

LWT does not turn Cassandra into an RDBMS with general-purpose ACID transactions. This lesson focuses on **a single row/partition and invariants that conditional CQL can actually verify**, while also pointing out limitations when an application has multiple denormalized read tables.

## 2. Distinguishing Upsert, Compare-and-Set, and Optimistic Locking

| Mechanism | Typical Statement | Primary Guarantee | Not Guaranteed |
| --- | --- | --- | --- |
| Regular write | `UPDATE ... SET ... WHERE pk=?` | Writes mutation by key, using Cassandra's reconciliation | Does not check prior values; may upsert |
| Conditional insert | `INSERT ... IF NOT EXISTS` | Inserts only if the row does not exist according to the LWT condition | Does not protect uniqueness in another table/key |
| Conditional update | `UPDATE ... IF status=?` | Writes only when the condition on current data matches | Does not automatically enforce invariants in other tables |
| Conditional delete | `DELETE ... IF EXISTS` or supported condition | Deletes only when the condition matches | Does not immediately reclaim bytes/tombstones across all replicas |
| Optimistic locking via version | `UPDATE ... IF version=?` or `@Version` | Detects that the record was modified compared to the version the caller read | Does not automatically merge changes or create cross-table transactions |
| Application-service coordination | Idempotency, workflow, retry, reconciliation | Preserves business contracts across multiple read models | Does not replace atomic conditions at the source of truth |

**Optimistic locking** does not mean "no need to handle contention." It means not holding a long-lived exclusive lock in the application; on write, the system **re-checks the condition** to detect if the version changed. LWT is one way Cassandra enforces that condition.

LWT is scoped to **the data checked by the condition within the relevant partition**. An `orders_by_id` table and an `orders_by_customer_day` table are two separate read models: an LWT succeeding on the first table **does not automatically synchronize** the second table.

## 3. Preparing a Schema with a Clear Primary Key

Example of an order management application:

```sql
-- Use this replication only for single-node local learning.
CREATE KEYSPACE IF NOT EXISTS shop_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop_lab.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    total_amount decimal,
    version bigint,
    last_request_id uuid,
    updated_at timestamp
);
```

`order_id` is the **partition key**, and also the entire primary key. With this table, `WHERE order_id = ?` identifies a single row unambiguously. All LWT examples below access a single `order_id` key; they do not rely on broad filtering queries over non-key columns.

Write an initial row:

```sql
INSERT INTO shop_lab.orders_by_id
    (order_id, customer_id, status, total_amount, version)
VALUES (
    11111111-1111-4111-8111-111111111111,
    22222222-2222-4222-8222-222222222222,
    'PENDING',
    199000.00,
    0
);
```

The `INSERT` statement above **does not have `IF NOT EXISTS`**, so writing the same key again acts as an upsert. If the business logic requires creating an order only the first time, a dedicated condition is needed.

### Java/Spring Application Configuration

Example dependency when using Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra</artifactId>
</dependency>
```

Illustrative local connection:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1:9042
    local-datacenter: datacenter1
    keyspace-name: shop_lab
    schema-action: none
```

`datacenter1` must be the actual DC name. Do not let the `SimpleStrategy`/RF=1 example go straight to production; when you need to observe Paxos/quorum and failure modes, prepare a multi-replica cluster with an appropriate replication strategy.

## 4. `INSERT ... IF NOT EXISTS`: Conditional Creation

### 4.1. CQL Syntax

```sql
INSERT INTO shop_lab.orders_by_id
    (order_id, customer_id, status, total_amount, version)
VALUES (
    33333333-3333-4333-8333-333333333333,
    22222222-2222-4222-8222-222222222222,
    'PENDING',
    199000.00,
    0
)
IF NOT EXISTS;
```

The first time, if the row does not exist yet, the condition result conceptually looks like:

```text
[applied]
---------
True
```

Resending the same `INSERT ... IF NOT EXISTS` when the row already exists typically returns:

```text
[applied]
---------
False
```

When the condition fails, Cassandra may return **the current values** related to the condition in the result set; the exact set of columns depends on the conditional statement type and how it was executed. **Do not write code that depends on the structure of extra columns without testing on your target Cassandra/driver version.** When you only need a success/failure decision, checking `[applied]` is the primary focus.

### 4.2. Suitable Use Cases

- Reserving a unique `request_id` in a key-designed idempotency table.
- Creating a resource if the key does not exist yet.
- Reserving an identifier **by the exact lookup key**, such as a normalized `external_ref`.
- Preventing two writers from concurrently creating rows with the same primary key when you need a "who wins creation rights" outcome.

**Important limitation:** `IF NOT EXISTS` only checks **the row corresponding to the primary key being written**. If you need to guarantee unique emails while the table is keyed by `user_id`, `INSERT IF NOT EXISTS` by `user_id` **does not check all rows with the same email**. You need a table design keyed by email or an appropriate consistent allocation/reservation mechanism, and then handle synchronization between the index table and the main table.

## 5. `UPDATE ... IF`: Conditional State Transitions

An order may only be paid if its current status is still `PENDING`:

```sql
UPDATE shop_lab.orders_by_id
SET status = 'PAID',
    updated_at = '2026-11-25T08:30:00Z'
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF status = 'PENDING';
```

**Meaning:** Cassandra evaluates the condition at **LWT coordination time**, rather than relying on a SELECT result that the client read earlier. If another request already transitioned `status` to `CANCELLED`, the statement above is not applied and returns `[applied]=false`.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant C as Cassandra LWT
    A->>C: UPDATE status=PAID IF status=PENDING
    B->>C: UPDATE status=CANCELLED IF status=PENDING
    Note over C: Competing LWTs on the same partition
    C-->>A: applied=true (illustrating A wins)
    C-->>B: applied=false
    Note over C: Actual outcome does not favor A merely for sending first
```

**Do not assume** that a subsequent regular `UPDATE` will automatically be blocked. If another writer does not use LWT and writes `status='CANCELLED'` with a newer write timestamp, it can still affect the final value. Writers managing the same invariant should go through **the same conditional write policy** or an equivalent coordination workflow.

### 5.1. Adding a Version Condition

Another way to detect concurrent modification is to use a `version` column:

```sql
UPDATE shop_lab.orders_by_id
SET status = 'PAID',
    version = 8
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF version = 7;
```

A client that read `version=7` is only allowed to write if the current version **is still 7**. If another writer changed the version first, `applied=false` forces the application to decide: re-read, return a conflict, or retry against the new state.

The numbers `7` and `8` only illustrate an **application-managed version increment rule**; they are not necessarily the initial version number of the `@Version` annotation. In a real application, you must ensure every write path affecting the same entity follows the version convention, otherwise optimistic locking can be bypassed.

### 5.2. `IF EXISTS` and Existence Checks

If you only want to update an existing row:

```sql
UPDATE shop_lab.orders_by_id
SET status = 'SHIPPED'
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF EXISTS;
```

This differs from a regular `UPDATE`, which can upsert a new row containing only `order_id` and `status`. `IF EXISTS` protects **existence**, but **does not enforce** a rule like "do not allow transitioning from CANCELLED to SHIPPED." When a state machine is required, choose a condition based on the appropriate status/version.

## 6. Conditional `DELETE` and Tombstones

Deletes can also carry conditions, for example:

```sql
DELETE FROM shop_lab.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF EXISTS;
```

For rows with business state, you may need to check a supported condition instead of deleting unconditionally:

```sql
DELETE FROM shop_lab.orders_by_id
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF status = 'CANCELLED';
```

Conditional delete statements return `[applied]` information. `applied=false` can mean the row is already gone or its current state does not satisfy the condition; handle it according to your defined business rules.

**When a delete succeeds, Cassandra still uses tombstones.** LWT guards **the delete execution condition**; it does not make data physically disappear immediately on all replicas or automatically delete copies in other tables, backups, caches, and downstream systems. In distributed data, tombstones, repair, and `gc_grace_seconds`/the corresponding collection mechanisms still need to be operated properly.

### When Should You Avoid Hard Deletes?

For orders that must retain an audit trail, a conditional transition to `CANCELLED` or `DELETED` may be more appropriate than deleting the row immediately. If privacy laws require data erasure, you need a broader deletion workflow across all related read models and replicas, not just a single `DELETE IF EXISTS`.

## 7. `[applied]`: Distinguishing Condition Failure from Execution Errors

The result of a conditional statement **differs** from a regular `UPDATE`:

| Result | What Is Known | Common Handling |
| --- | --- | --- |
| `[applied] = true` | The condition was accepted and the mutation was applied per the successful LWT result | Continue workflow, synchronize read models |
| `[applied] = false` | The condition was not met when processing the LWT | Identify conflict/already-exists, return business result |
| Timeout, connection loss, request error | The client **cannot know for sure** whether the mutation was applied from the error alone | Stop blind retries; reconcile or retry with a safe strategy |
| `Unavailable` | Insufficient replicas/quorum conditions for the request given the known cluster state | Check topology, RF, serial/normal consistency, and cluster health |

**Important retry warning:** suppose request A successfully transitioned `PENDING → PAID` in Cassandra, but the response was lost. A retries the same `IF status='PENDING'` statement; the second attempt may receive **`applied=false`**, because the status is now `PAID`. A false result on **the retry does not prove the first attempt failed**.

```text
Attempt 1:  UPDATE status=PAID IF status=PENDING
            Server: APPLIED
            Client: timeout, did not receive result

Attempt 2:  UPDATE status=PAID IF status=PENDING
            Server: NOT APPLIED because status is now PAID
            Client: receives applied=false

Correct conclusion: must check request identity and current state.
Do not conclude "payment failed" solely from Attempt 2's false.
```

If the business logic needs to report "this exact request has already been processed," you need a **stable request ID** and appropriate processing state/receipt, rather than comparing only a `status` value.

## 8. Java Driver: Prepare, Bind, Execute, and Read LWT Results

Java Driver 4.x allows handling conditional statements using `CqlSession` and `ResultSet.wasApplied()`.

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import org.springframework.stereotype.Repository;

@Repository
public class ConditionalOrderWriter {

    private final CqlSession session;
    private final PreparedStatement markPaid;

    public ConditionalOrderWriter(CqlSession session) {
        this.session = session;
        this.markPaid = session.prepare("""
            UPDATE shop_lab.orders_by_id
            SET status = ?
            WHERE order_id = ?
            IF status = ?
            """);
    }

    public boolean markPaidIfPending(UUID orderId) {
        BoundStatement statement = markPaid.bind(
            "PAID",
            orderId,
            "PENDING"
        ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
         .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(statement);
        return result.wasApplied();
    }
}
```

In the example above:

1. `PreparedStatement` is created once for **a fixed CQL template**, not re-prepared per request.
2. `BoundStatement` holds the values for each invocation; do not share a bound object across HTTP requests.
3. `setConsistencyLevel(...)` sets the **normal consistency** of the request.
4. `setSerialConsistencyLevel(...)` selects the **serial consistency** used for the LWT conditional phase.
5. `result.wasApplied()` is only meaningful when execution returned a valid result; it must not be inferred from a timeout.

**Environment note:** the `LOCAL_QUORUM`/`LOCAL_SERIAL` example illustrates configuration on a DC-local serving cluster. With local RF=1, you cannot test the quorum/failover trade-offs of an RF=3 cluster. Real applications must choose consistency levels based on replication strategy, local datacenter, SLOs, and workload type.

### 8.1. If You Need to Know Why the Condition Failed

In some conditional responses, Cassandra returns current values that can help diagnose a conflict. However, the result contract depends on the CQL statement and version. A safe application-layer pattern is:

```text
result.wasApplied() == false
    -> re-read the row by primary key
    -> distinguish NOT_FOUND, ALREADY_PAID, CANCELLED, CONFLICT
    -> apply authorization checks and retry/idempotency policy
```

Re-reading is **a separate query**, so it is not an immutable snapshot of the exact moment the LWT failed. Under ongoing contention, the value may have changed again; do not treat the re-read as an extended transaction.

### 8.2. Conditional Insert with Java Driver

```java
PreparedStatement create = session.prepare("""
    INSERT INTO shop_lab.orders_by_id
        (order_id, customer_id, status, version)
    VALUES (?, ?, ?, ?)
    IF NOT EXISTS
    """);

boolean created = session.execute(
    create.bind(orderId, customerId, "PENDING", 0L)
).wasApplied();
```

This snippet illustrates the body of a method with `session`, `orderId`, and `customerId` already available; check `created` and return the appropriate business outcome without treating a request timeout as `created=false`.

## 9. Normal Consistency and Serial Consistency: Two Control Knobs

Cassandra distinguishes:

| Option | Examples | General Role |
| --- | --- | --- |
| **Normal consistency** | `ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM` | Normal read/write response requirements associated with the request |
| **Serial consistency** | `SERIAL`, `LOCAL_SERIAL` | Scope of **serial/Paxos** coordination when evaluating the LWT condition |

Do not pass `LOCAL_SERIAL` instead of `LOCAL_QUORUM` on a regular `UPDATE` and assume it checks a condition automatically. The CQL statement must actually include `IF` or be a corresponding LWT operation.

With local RF = 3:

```text
LOCAL_QUORUM: requires a local replica majority (2 of 3) for normal quorum.
LOCAL_SERIAL: the conditional phase is coordinated under local serial consistency.
```

`SERIAL` and `LOCAL_SERIAL` have different implications in multi-datacenter topologies; a wrong choice can cause unexpected latency and consensus scope issues. In multi-DC deployments, evaluate multi-DC read/write strategies and your application's consistency policy rather than merely copying local examples.

### 9.1. Why Is LWT Usually Slower Than Regular Writes?

Conditional writes require **consensus/state-checking coordination rounds** beyond the regular write path. The actual number of round trips depends on the Cassandra version, contention state, optimizations, and topology. Therefore:

- LWT latency is typically higher than unconditional mutations.
- When many clients contend on the same partition, contention/retries can spike sharply.
- Do not turn **every** `save()` into an LWT if the business logic does not require a checked invariant.
- LWT protects correctness, but you still need **rate limiting, bounding concurrent writers, and measuring p95/p99**.

**Do not promise a fixed number** such as "LWT always takes exactly four network round trips," because implementations and optimizations vary across Cassandra versions.

## 10. Optimistic Locking with `@Version` in Spring Data Cassandra

When an application reads **an entire entity**, modifies it, and saves it, certain versions of Spring Data Cassandra support **optimistic locking** via `org.springframework.data.annotation.Version`.

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @Version
    @Column("version")
    private Long version;

    protected OrderById() {
    }

    public UUID getOrderId() {
        return orderId;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public Long getVersion() {
        return version;
    }

    // Add constructors/accessors for the remaining properties.
}
```

Repository:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
```

Business flow:

```java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.dao.OptimisticLockingFailureException;

@Service
public class OrderEditor {

    private final OrderByIdRepository repository;

    public OrderEditor(OrderByIdRepository repository) {
        this.repository = repository;
    }

    public void changeStatus(UUID id, String newStatus) {
        OrderById order = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        order.setStatus(newStatus);

        try {
            repository.save(order);
        } catch (OptimisticLockingFailureException conflict) {
            throw new OrderVersionConflictException(
                "Order has changed; reload state", conflict);
        }
    }
}

class OrderVersionConflictException extends RuntimeException {
    OrderVersionConflictException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

**Core idea:** Spring Data stores a version alongside the entity and applies a version condition on update. If the entity in the database already has a different version from the one the client read, the operation is treated as a **write conflict**, typically surfaced via `OptimisticLockingFailureException` on supported APIs.

**Points to verify against your current Spring Data Cassandra version:**

- The version property should use a framework-supported numeric type, such as `Long`/`Integer`, mapped to the corresponding CQL column.
- Version initialization rules and the starting value on insert are managed by the framework; **do not hardcode** assumptions that every version starts at 0 or 1.
- Which insert/update paths apply LWT conditions and which bypass that mechanism must be verified with integration tests against a real Cassandra instance.
- There is no automatic merge on conflict: the service must decide whether to return HTTP `409 Conflict`, display a message, re-read, or trigger a new workflow.
- If other writers still update the same row via regular CQL **without updating the version/condition**, they can bypass the application's optimistic locking contract. Write policies must be consistent across adapters.

### 10.1. Why Does `@Version` Differ from Just Adding a `version` Column?

If a table merely has a `version` column and the code runs:

```text
SELECT version = 7
UPDATE status = PAID, version = 8   -- no IF!
```

then two writers can still both read version 7 and overwrite each other. **Optimistic locking requires the version to be checked inside a conditional write operation**. `@Version` provides the framework mechanism to do that on supported APIs; if you write CQL manually, you must add `IF version = ?` and handle the `[applied]` result.

### 10.2. `@Version` Does Not Replace State Machine Rules

Suppose the read version is still accurate, but the caller attempts to transition `CANCELLED → PAID`, violating business rules. Optimistic locking only checks that **no concurrent modification occurred**; it does not know which state transitions are permitted.

The service layer must still validate domain rules; for invariants that must be protected under concurrency, a CQL `IF status = 'PENDING'` clause or an appropriate version/condition mechanism must be enforced at the source of truth.

## 11. Choosing Between `@Version` and Explicit CQL `IF`

| Scenario | Approach | Reason |
| --- | --- | --- |
| Editing a full entity via a "save changes" UI | `@Version` on the entity, supported repository save | Easily detects changes made by others |
| Transitioning only `PENDING → PAID` | `UPDATE ... IF status = 'PENDING'` | Condition directly expresses the domain invariant |
| Creating a resource once per key | `INSERT ... IF NOT EXISTS` | Protects creation rights on the same primary key |
| Updating a few columns with a version | `UPDATE ... SET ..., version=? IF version=?` | Avoids materializing/rewriting every field |
| Deleting only when in an allowed state | Conditional `DELETE` | Protects delete precondition under contention |
| Updating multiple denormalized tables | Application service + LWT at source of truth + reconciliation | No relational cross-table transactions |
| Counting views/approximate statistics | Counter or appropriate event aggregation | Avoid using LWT for every unconditional increment |

**The two approaches are not mutually exclusive:** a domain can use `@Version` for CRUD entity editing while also having a CQL `IF` adapter for critical state transitions. However, when two paths modify the same row, design a **shared version/state rule** so they do not leave a concurrency gap.

### Partial Updates and `@Version`

If you only need to modify `status`, do not read a partial projection missing other columns and call `save` as if it were the full entity. A conditional partial update statement is usually clearer:

```sql
UPDATE shop_lab.orders_by_id
SET status = 'PAID', version = 13
WHERE order_id = 11111111-1111-4111-8111-111111111111
IF version = 12;
```

The application must compute `newVersion` consistently and accept success only when `[applied]=true`. If the condition fails, do not blindly bump the version higher and retry: re-read the latest state and decide according to business rules.

## 12. Idempotency: Do Not Rely Solely on `IF`

LWT solves **race conditions at a single key**. Idempotency solves a related but different problem: **does submitting the same business request multiple times produce duplicate side effects?**

For example, `POST /payments` may be retried by a client due to network loss. Even if each attempt uses `UPDATE ... IF status='PENDING'`, you still need to distinguish:

- The first attempt applied, but the client never received the response.
- A different request just paid the same order.
- Same request ID, but a different payload.
- Multiple steps: recording the payment in table A, sending a notification, and updating read model B.

An illustrative idempotency table design:

```sql
CREATE TABLE IF NOT EXISTS shop_lab.payment_requests_by_id (
    request_id uuid PRIMARY KEY,
    order_id uuid,
    payload_hash text,
    state text,
    created_at timestamp
);
```

To **reserve a request ID**:

```sql
INSERT INTO shop_lab.payment_requests_by_id
    (request_id, order_id, payload_hash, state)
VALUES (?, ?, ?, 'RECEIVED')
IF NOT EXISTS;
```

When `[applied]=false`, read the current state of `request_id`, compare `order_id` and `payload_hash`, and decide whether to return the stored result or report a conflict. Keep the request ID stable across retries; generating a new UUID on every retry defeats idempotency.

**Important limitation:** successfully reserving `request_id` **does not mean** the `UPDATE orders_by_id` step or external payment gateway call has completed. Two tables or an external application **are not committed atomically** just because one `IF NOT EXISTS` statement succeeded. You need a stateful workflow (`RECEIVED` → `PROCESSING` → `COMPLETED`/`FAILED`), safe retries, monitoring, and reconciliation.

```mermaid
flowchart TD
    A["POST with stable requestId"] --> B["INSERT request IF NOT EXISTS"]
    B -->|"applied=true"| C["Claim right to process request"]
    B -->|"applied=false"| D["Read existing request"]
    D --> E{"Same payload?"}
    E -->|No| F["409 Conflict"]
    E -->|Yes| G["Return known result / processing status"]
    C --> H["Execute idempotent business logic"]
    H --> I["Update receipt & read models"]
```

Do not use a `state='PROCESSING'` column as a permanent distributed lock without a recovery policy for a worker dying mid-flight. If the system requires ownership/leases, design appropriate timeouts, fencing tokens, or conditional versioning.

## 13. LWT, Write Timestamps, and Contention with Regular Writes

In Cassandra, unconditional mutations typically use **last-write-wins based on write timestamps**. LWT uses a conditional mechanism to coordinate write decisions, but that does not mean every other unconditional write arriving at the same partition will wait on Paxos and honor domain invariants.

Principles to uphold:

1. Writers modifying the same critical data should follow **a consistent write policy**.
2. Do not manually set `USING TIMESTAMP` to force a value to win over LWT; conditional statements have restrictions regarding **user-supplied timestamps**.
3. If a service manually sets a write timestamp far into the future, subsequent valid writes may unexpectedly fail to win under LWW.
4. `LOCAL_QUORUM`/`ALL` on regular writes **does not create compare-and-set**.
5. LWT applies within **the condition and partition scope checked**, not as a cluster-wide MVCC snapshot.

### 13.1. Why Not Mix LWT with Arbitrary `USING TIMESTAMP`?

CQL may allow `USING TIMESTAMP` on many regular writes, but **conditional updates/inserts using LWT do not support arbitrary user timestamps in the same way** because consensus and mutation ordering must be managed consistently. Do not build an optimistic locking mechanism by "reading `WRITETIME` and adding 1 microsecond" without understanding the distributed consequences. Using `@Version` or `IF version = ...` is far more appropriate for update invariants.

### 13.2. Counters and LWT

Counter columns are used with addition/subtraction, for example:

```sql
UPDATE shop_lab.order_counters_by_id
SET view_count = view_count + 1
WHERE order_id = ?;
```

In Cassandra, counter tables require a dedicated schema, and regular conditions/TTL/LWT **do not apply to counters the same way as regular columns**. If you need strict duplicate-increment prevention, design an event stream with unique IDs and idempotent aggregation rather than expecting `counter + 1 IF ...` to solve it.

## 14. Conditional Batches and the Single-Partition Boundary

Cassandra supports batches with specific rules. For **conditional batches/LWT**, conditional statements must obey partition boundaries and the syntactic rules supported by your Cassandra version. You cannot arbitrarily bundle:

```text
UPDATE orders_by_id IF status = PENDING
INSERT orders_by_customer_day IF NOT EXISTS
INSERT payment_requests_by_id IF NOT EXISTS
```

and treat that as **an ACID transaction across three tables with different partition keys**. Those keyspaces/tables can be partitioned across different nodes/replicas and cannot be protected by a single Paxos condition in that manner.

Even a regular **logged batch** does not provide relational isolation like JPA/RDBMS. Batches have atomicity under Cassandra semantics, but that does not mean statements are always observed as a global transaction with automatic rollback for all business changes.

**When multiple steps are needed**, choose a source of truth and a workflow capable of detecting/reconciling state:

```text
PaymentService
   1. LWT transitions state at source of truth
   2. Record event/outcome with stable ID
   3. Synchronize orders_by_customer_day
   4. Retry/reconcile if writing a table fails
   5. Communicate API eventual consistency semantics
```

Retry policies, event/outbox durability, and partial failure handling must be designed explicitly; do not use `@Transactional` to assume ACID commits across Cassandra and external services.

## 15. Resolving Conflicts in the Application Service

LWT returns a **conditional result**, not the final UX or business decision. Suggestions for mapping outcomes to an API contract:

| Scenario | Check Condition | Suggested Application Response |
| --- | --- | --- |
| Create new resource | `INSERT IF NOT EXISTS` applied | `201 Created` |
| Resource already exists with same idempotency key/payload | `applied=false`, check receipt | Return prior result if already confirmed |
| Same idempotency key but different payload | `applied=false`, different hash | `409 Conflict` |
| State changed from expected | `UPDATE IF status=...` false | `409 Conflict` or appropriate domain response |
| Entity has a different version | `@Version` detects conflict | `409 Conflict`, instruct caller to reload |
| Order does not exist | Read/condition indicates absence | `404 Not Found` when appropriate |
| LWT timeout, outcome unknown | No `[applied]` confirmation | Outcome undetermined; check receipt/reconciliation, do not report false failure |

Do not treat the HTTP status codes in the table as a mandatory contract for every API; consider idempotency requirements, payment gateway synchronization, information sensitivity, and your system's error conventions.

### Example Service Handling Strategy

```java
public enum PaymentTransition {
    APPLIED,
    ALREADY_PAID,
    CONFLICT,
    NOT_FOUND
}
```

An implementation might call `writer.markPaidIfPending(id)`. If true, return `APPLIED`. If false, re-read the row to classify it, **however**, if the initial LWT result was lost due to a timeout, you cannot treat that as the `false` branch: you need a verification path by request ID. Re-reading may encounter a fresh race, so design responses to avoid overstating certainty.

### Security and Authorization Remain at the Service Layer

`IF status='PENDING'` does not verify whether the user is authorized to pay for the order. The application service must validate the tenant/customer before writing and restrict who is allowed to apply the transition. Do not treat hard-to-guess UUIDs or LWT conditions as a substitute for authorization.

## 16. Cost, Contention, and Performance Measurement

LWT should be used for **the correctness of a condition**, not out of an expectation of higher performance. Cost factors include:

| Factor | Why Does It Make LWT More Expensive? | Mitigation |
| --- | --- | --- |
| Paxos/coordination | Consensus is required for the condition | Use only for invariants that truly need it |
| Many writers on the same partition | Contention, retries, or receiving false | Bound concurrency, partition workload sensibly |
| Network across replicas/DCs | Increases round trips and tail latency | Choose appropriate topology and serial CL |
| Uncontrolled timeouts/retries | Retry storms, ambiguous state | Stable request IDs, retry budgets, and reconciliation |
| Large/hot partitions | Query/write latency on the partition increases | Design keys/buckets around queries |
| Extra read models | More write paths and consistency lag | Measure post-LWT synchronization cost |

### Metrics to Monitor

- **p50/p95/p99 latency** separately for LWTs and regular writes.
- Ratio of **`[applied]=true` / `false`** by query family, distinguishing expected conflicts from technical errors.
- Count of **timeouts, unavailable errors, and retries**, including unknown-outcome cases.
- Number of clients **contending on the same partition**, requests/second, and coordinator queues/timeouts.
- Count of unsynchronized read models, backlog event age, and reconciliation duration.
- CPU, network, disk/compaction, partition size, and replica health.

Do not assume every Cassandra/driver version exposes identical metric names. Use controlled tracing or metrics available in your real environment; avoid enabling query tracing for every production request.

### When Should You Use Another Approach?

If a system needs complex transactions across multiple entities, global invariants, exact monetary totals across many accounts, or cross-partition uniqueness, re-evaluate your domain boundaries and persistence architecture. LWT is very useful for **CAS on properly designed keys**, but it is not a drop-in replacement for an RDBMS transaction engine.

## 17. Common Mistakes

| Misconception or Bad Practice | Consequence | Fix |
| --- | --- | --- |
| "Reading at `QUORUM` then doing a regular update is enough" | Race between SELECT and UPDATE | Use `UPDATE ... IF` when atomicity is needed |
| "`INSERT` always errors on duplicate primary key" | Upsert can overwrite | Use `INSERT ... IF NOT EXISTS` for conditional creation |
| "`UPDATE` only modifies existing rows" | May create incomplete rows | Use `IF EXISTS` or a domain condition |
| "`applied=false` means a network error" | Confuses business conflict with technical failure | Classify conditional outcomes properly |
| "An LWT timeout definitely did not apply" | False failure report, retry causes side effects | Outcome unknown; verify via request ID |
| "A false LWT retry proves the first attempt failed" | False can happen because the first attempt succeeded | Read receipt/state via idempotency |
| "One `@Version` protects all write paths" | Regular CQL bypasses version | Standardize writers and test |
| "`@Version` understands the state machine automatically" | Invalid domain transitions can still apply | Domain validation + business condition |
| "`LOCAL_SERIAL` is a stronger normal CL" | Wrong role for the serial phase | Set normal and serial CL via the proper APIs |
| "LWT on table A also locks table B" | Read models drift out of sync | Service synchronization/reconciliation |
| "Batch turns three partitions into a JPA transaction" | Misunderstands atomicity/isolation | Respect batch limits and design workflows |
| "You can use LWT for counter +1" | Counters have dedicated rules and are not idempotent | Events with IDs and proper aggregation |
| "LWT is free so add it to every write" | p99, CPU, and contention increase | Use only where invariants require it |
| "Use a large `USING TIMESTAMP` to always win" | Skewed timestamps; later writes fail to win | Consistent timestamp policy; use CAS |
| "Conditional results don't need integration tests" | CQL, binding, or `[applied]` may be misused | Test against real Cassandra |

## 18. Testing LWT from Simple to Multi-Replica

### 18.1. Testing CQL in `cqlsh`

```sql
-- Pick a fresh ID for the test.
INSERT INTO shop_lab.orders_by_id
    (order_id, status, version)
VALUES (aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa, 'PENDING', 0)
IF NOT EXISTS;

UPDATE shop_lab.orders_by_id
SET status = 'PAID', version = 1
WHERE order_id = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
IF version = 0;

-- Resend; expect the version=0 condition to no longer hold.
UPDATE shop_lab.orders_by_id
SET status = 'PAID', version = 1
WHERE order_id = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
IF version = 0;

SELECT order_id, status, version
FROM shop_lab.orders_by_id
WHERE order_id = aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa;
```

Expected behavior in a clean lab with no other writers: the first insert applies, the first version update applies, the second version update does not apply, and the final row has `status=PAID`, `version=1`. `IF NOT EXISTS` does not create a duplicate row with the same primary key.

### 18.2. Spring Data Integration Test with `@Version`

Test a two-object-version scenario:

1. Create a new row through **the version-supported framework path**.
2. Read two independent entity copies `copyA` and `copyB` from the same primary key.
3. Modify `copyA`, call `save`, and verify the version changed.
4. Modify `copyB` still holding the old version, call `save`, and expect the framework to **detect an optimistic locking conflict**.
5. Verify `copyA`'s data was not overwritten by `copyB`.
6. Use a separate driver query to read `version` and the final values to cross-check.
7. Check whether custom CQL paths adhere to the version condition; if not, note the bypass risk.

Use a **real Cassandra test instance** whose schema matches the entity and Spring Data version. Mocking the repository only proves the service called the method, not that the framework generates conditional CQL or maps the version properly.

### 18.3. Contention Testing

Have multiple workers concurrently attempt to transition a `PENDING` order:

```text
Worker A: UPDATE status='PAID'      IF status='PENDING'
Worker B: UPDATE status='CANCELLED' IF status='PENDING'
Worker C: UPDATE status='PAID'      IF status='PENDING'
```

In a controlled test, verify that **conflicting transitions cannot all be applied from the same PENDING state** under LWT. Do not assume which worker wins based on thread creation order. Collect `applied`, response times, and final state.

### 18.4. Testing Timeouts and Unknown Outcomes

A realistic test should simulate network failure/lost response **after the coordinator may have already applied the mutation**. Verify:

- The service does not automatically treat a timeout as `applied=false`.
- Client retries keep the same `requestId` and payload.
- The system can return already-processed, processing, or needs-reconciliation rather than creating a second payment.
- If the retry LWT returns false, the service can distinguish **already paid by this request** from **conflict from another request**.
- There is no infinite retry loop when the cluster is unavailable.

### 18.5. RF=3 and Multi-Replica Topologies

A single Cassandra container with RF=1 **cannot test** full serial quorum behavior, replica loss, or Paxos in a real cluster. For a multi-replica test environment:

1. Verify the replication strategy/datacenter and the Java Driver's local DC.
2. Test the chosen normal CL/serial CL.
3. Simulate a replica going down and observe LWT latency/availability.
4. Simulate contention when multiple clients connect to different coordinators.
5. Verify replica recovery, repair, and consistent state after failure modes.

Do not shut down nodes or change RF in production just to verify exercises. Failover tests must have a recovery plan for the test cluster.

## 19. Practice Exercises

**Exercise 1 — Upsert or Conditional?** An API sends two `INSERT`s with the same `order_id`. Compare the outcome without `IF NOT EXISTS` versus with it. Design a test confirming only one request succeeds in creating the resource under the condition.

**Exercise 2 — Read-Then-Write Race.** Two workers both read `PENDING` before executing a regular `UPDATE`. Draw a timeline and explain why `LOCAL_QUORUM` on both steps does not create an atomic compare-and-set.

**Exercise 3 — CQL `IF`.** Write one statement that only transitions `PENDING → PAID` and one statement that only transitions `PENDING → CANCELLED`. When executed concurrently on the same key, how should the `[applied]` results be interpreted?

**Exercise 4 — Optimistic Version.** Use a `version bigint` column. Two clients both read `version=10`; write CQL to update status alongside `version=11` when `IF version=10`. Explain why both cannot succeed updating from version 10 if using the same proper conditional mechanism.

**Exercise 5 — `@Version`.** Declare a Spring Data Cassandra entity with `@Version Long version`, a repository, and test two objects read from the same row. Identify the exception type to handle when the second object attempts to save an old version.

**Exercise 6 — Unknown Outcome.** The first LWT was applied, but the response was lost; the second attempt of the same request receives `applied=false`. Why is concluding "the first payment attempt failed" wrong? Design a `request_id`/receipt mechanism to recover the result.

**Exercise 7 — Serial Consistency.** With local RF = 3, distinguish `LOCAL_QUORUM` and `LOCAL_SERIAL`, and explain why they live on two separate setter APIs on `BoundStatement`.

**Exercise 8 — Uniqueness.** `users_by_id` has partition key `user_id`. Why does `INSERT IF NOT EXISTS` on this table not guarantee unique `email` values? Design an email lookup table and analyze potential inconsistencies if user creation fails after reserving the email.

**Exercise 9 — Two Read Models.** Transitioning status on `orders_by_id` succeeds via LWT, while updating `orders_by_customer_day` times out. Describe handling the intermediate state, idempotent retries, and reconciliation.

**Exercise 10 — Distinguishing Conflicts from Infrastructure Errors.** Design a mapping from `applied=false`, `WriteTimeout`, `Unavailable`, and optimistic locking conflict to appropriate service/HTTP outcomes. Do not expose internal Cassandra details in HTTP responses.

### Self-Check Questions

1. What race condition does LWT solve that `SELECT` followed by a regular `UPDATE` does not?
2. Why does Cassandra use a Paxos mechanism for `IF` operations?
3. Within what key scope does `INSERT IF NOT EXISTS` check uniqueness?
4. How does `UPDATE ... IF status=?` differ from `UPDATE ... SET status=?`?
5. Does `[applied]=false` mean a timeout or network error?
6. Why can an LWT retry return false after the first attempt already succeeded?
7. At what layer is `@Version` used, and how can it be bypassed?
8. Why does optimistic locking not automatically enforce domain state machines?
9. How do normal consistency and serial consistency differ in LWT?
10. Why does LWT not automatically create an ACID transaction across two query-driven tables?
11. What is needed for a request ID to serve as a recoverable idempotency mechanism?
12. When can LWT incur high cost due to contention on a single partition?
13. Why is querying by partition key still necessary even when using LWT?
14. Which integration tests require a multi-replica cluster instead of local RF=1 Cassandra?

## Conclusion

**Lightweight transactions** in Cassandra provide conditional operations via a Paxos-style coordination mechanism: `INSERT ... IF NOT EXISTS`, `UPDATE ... IF ...`, and conditional `DELETE` forms help protect **an invariant tied to a properly designed key/partition**. `ResultSet.wasApplied()` indicates whether the conditional request was applied when a valid response is received; a timeout is an **unknown outcome** and cannot automatically be treated as a failure. With Spring Data Cassandra, `@Version` enables **optimistic locking** on supported entity paths, while CQL `IF version = ...` fits partial updates or explicit policies. However, LWT does not replace authorization, domain state machines, idempotency, cross-table transactions, or retry/reconciliation workflows across denormalized read models. Restrict LWT to where correctness requires it, configure normal/serial consistency appropriately, test under contention, and measure p95/p99 before deploying to high-throughput write paths.
