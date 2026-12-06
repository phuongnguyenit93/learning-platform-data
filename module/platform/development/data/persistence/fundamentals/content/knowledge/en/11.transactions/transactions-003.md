# Distinguishing Invariant Consistency from Replica Consistency

## 1. Why Must They Be Distinguished?

In applications with persistent data, the term **consistency** commonly appears in two different questions:

1. **Does the written data still satisfy business rules?** For example: inventory is non-negative, a seat is not sold to two people, and the total amount debited from one account equals the total amount credited to another.
2. **Do different places storing or reading the data see the same state?** For example: after an order is confirmed, a replica serving the product page still displays one item remaining for a few hundred milliseconds.

The first question addresses **invariant consistency**. The second question addresses **replica consistency**. They are related, yet one does not replace the other. A system can accurately enforce every invariant on the authoritative data source while read replicas lag behind. Conversely, all replicas can agree on a state that already violates business rules.

This topic falls under **DATA_PERSISTENCE_FUNDAMENTALS**: designing data models and persistence boundaries in Java, using transactions, isolation mechanisms, and concurrency control to protect data; while selecting how to read from replicas according to latency, availability, and data freshness requirements.

## 2. What Is Invariant Consistency?

An **invariant** is a predicate that must hold true at every accepted state under a defined business boundary. In a transactional database, we typically require invariants to hold at every **committed** state; intermediate changes inside an unpublished transaction do not necessarily satisfy every multi-step constraint on their own.

Examples:

| Context | Invariant to Maintain | Common Protection Mechanisms |
| --- | --- | --- |
| Sales | `available >= 0` for each SKU | `CHECK`, conditional update, row locking |
| Seat booking | Each seat on a trip has at most one active booking | `UNIQUE` on appropriate keys, transactions |
| Money transfer | A transfer order neither creates nor loses money between two internal accounts | Updating both balances in one transaction, double-entry ledger |
| Quotas | Total allocated quota does not exceed original quota | Checking and writing within a sufficiently strong isolation boundary |
| Request processing | One request ID does not produce two business side effects | Unique idempotency key, checking result state |

For a state `S`, an invariant can be thought of as a predicate `I(S)`. An accepted operation must transform `S` into `S'` such that `I(S') = true`. However, checking on a stale read before writing does not guarantee this: two transactions can both see the condition as true and concurrently produce an invalid state.

### Role of ACID and Transactions

The **C (Consistency)** in ACID refers to a transaction transitioning a valid state into another valid state according to enforced rules. The database automatically enforces declared rules such as primary keys, foreign keys, `UNIQUE`, and `CHECK`; undeclared business rules still require application logic or suitable transaction design.

- **Atomicity:** a set of changes succeeds together or rolls back together; useful when an operation updates multiple tables.
- **Isolation:** controls how transactions interleave and observe one another. An isolation level that is too weak can break an invariant even if each individual transaction appears valid.
- **Durability:** committed data is stored durably per the storage system's guarantees. Durability is distinct from every read replica having received that record.

An atomic transaction alone is **not enough** to protect invariants requiring multi-row comparisons under concurrent access. For example, two doctors simultaneously check "at least one doctor must remain on call" and then update the on-call status of *two different rows*: under some snapshot isolation implementations, both can commit and nobody remains on call (write skew). In that case, a **serializable** transaction, locking the right dataset, or reorganizing the model so the constraint is checked atomically is required.

## 3. What Is Replica Consistency?

A system may maintain a primary database (leader/primary), multiple read replicas (replica/follower), caches, or event-updated projections. Replica consistency describes **when and in what order** updates become observable at those locations.

Several common guarantees:

| Read/Write Guarantee | Practical Meaning | Things to Note |
| --- | --- | --- |
| **Eventual consistency** | If writes stop and synchronization succeeds, replicas eventually converge | While syncing, reads may observe stale data |
| **Read-your-writes** | Within a session, a user reads at least their own acknowledged writes | Requires keeping the session on an appropriate source, version tokens, or waiting for a replica to catch up |
| **Monotonic reads** | The same session does not go backward to an older version than already read | Switching replicas arbitrarily can break this guarantee |
| **Causal consistency** | Causally related operations are observed in dependency order | Does not require a global total order for all independent operations |
| **Linearizability** | Each operation appears to take effect at a single point between invocation and response; a read after a completed write sees the appropriate value | Strong guarantee for operations/objects within scope, typically requiring coordination |

**Do not equate linearizability with serializability.** Serializability controls the ordering of **transactions** so the result matches a serial schedule; linearizability adds the requirement to respect real-time ordering across **operations**. When both properties are needed for transactions, the common term is **strict serializability**. Linearizable single-key reads/writes alone do not create atomic multi-key transactions.

Labels like "synchronous replication," "quorum," or "primary–replica" are also insufficient to conclude that a system provides linearizable reads or every multi-key invariant. You must inspect the exact consensus mechanism, write acknowledgment rules, read paths, leader failover, and transaction isolation levels.

## 4. Example: Only One Item Left in Stock

Suppose the authoritative data source holds `inventory(sku='LAPTOP-1', available=1)` and a read replica serves the product listing page.

```mermaid
sequenceDiagram
    participant A as Customer A
    participant P as Primary
    participant R as Read replica
    participant B as Customer B
    A->>P: Order 1 item
    P->>P: Conditional UPDATE: 1 → 0; COMMIT
    P-->>A: Confirm order
    Note over P,R: Asynchronous replication, replica still has available=1
    B->>R: View remaining stock
    R-->>B: available=1 (stale info)
    B->>P: Attempt to order 1 item
    P-->>B: Out of stock (0 rows updated)
    P-->>R: Sync state available=0
```

Progression:

1. **T0:** both primary and replica have `available=1`.
2. **T1:** primary commits customer A's order, updating `available=0`; the invariant `available >= 0` still holds.
3. **T2:** the replica has not yet received the change, so B sees "in stock." This is a **stale read from the replica**, not proof of overselling.
4. **T3:** B's order request runs a conditional update **at the primary**; the update fails, so B gets no confirmed order.
5. **T4:** the replica receives the update and shows out of stock.

If T3 were replaced by B deciding success based on the stale read, or if two independent regions granted an allocation without coordination, the system **could violate the global invariant**. Replication lag then turns into a business bug because the write path relied on evidence that was no longer trustworthy.

### Two Questions to Verify Separately

- "After two successful order requests, does inventory go negative or do confirmed orders exceed quantity?" → checks **invariants**.
- "Right after A finishes buying, does B opening the page still see '1 item'?" → checks **read freshness/consistency**.

A good user experience may need both: protecting the order transaction on the primary and using read-your-writes or re-reading from the primary on the confirmation screen.

## 5. Enforcing Invariants at the Java Persistence Boundary

With a transaction-capable relational database, a minimal inventory design can be:

```sql
CREATE TABLE inventory (
    sku VARCHAR(64) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE orders (
    order_id VARCHAR(36) PRIMARY KEY,
    sku VARCHAR(64) NOT NULL REFERENCES inventory(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

An **anti-pattern** is reading `available` from a replica, checking in Java that the quantity is sufficient, and writing back a new value based on that calculation. Even when reading from the primary, two concurrent transactions doing read-modify-write without synchronization can still cause lost updates or overselling.

A **better pattern** is a conditional update in the authoritative database and inserting the order in the **same transaction**:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity;
-- Insert order only if affected_rows = 1; otherwise reject or roll back.
```

In JDBC, a clear transaction boundary can be structured as follows:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void placeOrder(UUID orderId, String sku, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        // DataSource must connect to the primary for this write flow.
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int changed;
                try (PreparedStatement update = connection.prepareStatement(
                        "UPDATE inventory SET available = available - ? " +
                        "WHERE sku = ? AND available >= ?")) {
                    update.setInt(1, quantity);
                    update.setString(2, sku);
                    update.setInt(3, quantity);
                    changed = update.executeUpdate();
                }

                if (changed != 1) {
                    throw new IllegalStateException("Not enough inventory");
                }

                try (PreparedStatement insert = connection.prepareStatement(
                        "INSERT INTO orders(order_id, sku, quantity) VALUES (?, ?, ?)")) {
                    insert.setString(1, orderId.toString());
                    insert.setString(2, sku);
                    insert.setInt(3, quantity);
                    insert.executeUpdate();
                }

                connection.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

The snippet demonstrates two properties: the inventory update is **a conditional operation on the primary**, and the order record is committed in the **same transaction** as the stock deduction. If the order insert fails, rollback restores the inventory change. The `CHECK` constraint acts as an extra defense layer if another write path tries to make stock negative.

The scope of guarantees must be stated clearly:

- Every flow that reduces inventory must go through the same authoritative data source or an equivalent coordination protocol; fixing only one repository cannot protect write paths outside it.
- For rules spanning multiple rows or tables, a single-row conditional update may not suffice. Consider `UNIQUE`, `SELECT ... FOR UPDATE`, optimistic locking with a version column, or **SERIALIZABLE** transactions depending on the invariant and DBMS characteristics.
- A unique `order_id` helps detect duplicate requests. However, the snippet above is **not yet complete for idempotent retries**: when the client does not know whether the commit succeeded (such as a timeout receiving the response), the server must look up by idempotency key and return the previous result rather than treating every retry as a new transaction.
- Isolation levels, lock behavior, constraint evaluation timing, and error handling can vary across DBMSs; verify them on the actual database engine.

## 6. When Do Replicas Become a Source of Invariant Violations?

### Case A: Replicas Only Serve Display Reads

The catalog page fetches data from a stale replica, while all checkout operations check stock or reserve items on the primary inside a transaction. The result may be a delayed "in stock" notice, yet **orders are never confirmed beyond available quantity**. This is a user-experience/freshness issue if the product requires real-time figures, not necessarily an invariant violation.

### Case B: Business Decisions Are Finalized from a Stale Replica

The application reads the quantity from a replica and issues an order confirmation before the primary accepts the conditional update. Here, a stale read has crossed the **decision boundary**, so a freshness flaw can become an invariant violation. The fix is to move the decision point into the transaction on the authoritative source and only confirm after commit.

### Case C: Two Regions Both Have Write Authority

Two regions share a total quota of 1 and temporarily lose connectivity. Each region reads its local state "1 remaining," both create an order, and both decrement local quota to 0. Each replica **locally satisfies** "local inventory is non-negative," yet **total system orders = 2** violates the rule "at most 1 order."

To preserve global invariants, a commensurate mechanism is required: routing writes to a single authority, suitable distributed transactions/consensus, or **pre-partitioning quotas** (escrow/quota partitioning)—for instance allocating 60 units to region A and 40 units to region B out of a total 100. Each region may only sell within its assigned budget; moving quota between regions must be controlled.

Data-merging structures such as CRDTs are useful for certain kinds of concurrent updates, yet **automatic convergence does not mean every global constraint is preserved**. Rules such as "never exceed 100 total" require dedicated design.

## 7. Choose Read Strategies by Need, Write Strategies by Invariant

| Task | Minimum Guarantee to Consider | Viable Strategy |
| --- | --- | --- |
| Deduct inventory / reserve a seat | Do not exceed quota and do not double-write | Atomic write on the authority; suitable transactions and constraints |
| View catalog page | Can tolerate bounded, disclosed lag | Read replica/cache with a staleness budget and replication lag monitoring |
| View newly placed order | User sees the result they just committed | Read-your-writes: read primary, pin session, or wait for replica to reach required version |
| Reload page repeatedly | Do not show an older version than already read | Monotonic reads via session token / session-based routing |
| Statistical reports | Can lag by minutes, but data timestamp should be known | Asynchronous projections, watermarks, or last-updated timestamps |
| Money transfer / quota processing | Multi-step invariants and contended ordering | Sufficiently isolated transactions, locks/constraints, conflict checks, and proper retries |

Several ways to implement read-your-writes:

1. Read directly from the primary for requests immediately following a write; simple to reason about, though it increases load on and dependency on the primary.
2. Attach the **commit log position/version** to the write response; when reading from a replica, wait until it has applied at least that position, with a timeout cap and clear fallback.
3. Use session affinity to a caught-up replica, while also handling replica role changes or session expiration.

Simply routing all requests to "one fixed replica" does not automatically guarantee read-your-writes: that replica might still not have received the newly committed write.

## 8. Transactions, Events, and Consistency Boundaries

In a Java system, there is often a transactional DB for order writes alongside other components for email, search, reporting, or caching. Distinguish:

- **Core invariants:** the order is created and stock is reduced in the same transaction on the source DB. Conditions like uniqueness, balance limits, or valid state transitions must be enforced at commit time.
- **Replicas or projections:** search indexes and analytics can update post-commit. Lag here should be measured and reflected in read behavior, though it does not invalidate the source transaction.
- **External side effects:** sending an email or calling a payment API outside the DB does not become atomic simply by sitting between two JDBC calls. You can use a **transactional outbox** to record the event in the source transaction and dispatch it asynchronously with idempotent consumers. This improves reliable event publishing; it does not turn all services into one global transaction.

When the primary fails, also verify **under what criteria writes were acknowledged** and whether the failover procedure retains those writes. A system that acknowledges writes on the primary and replicates asynchronously may lose the most recent writes when failing over to a lagging replica; this is a durability and failover policy issue to evaluate alongside read lag.

## 9. How to Test and Diagnose

Do not test only a single sequential path. Separately test **invariant preservation under write contention** and **data freshness when reading via replicas**.

**Testing invariants:** initialize stock to 1, send many concurrent order requests with different `order_id` values; assert that at the end at most one order succeeded and stock is non-negative. For multi-row invariants, construct a scenario where two transactions check the same condition and modify different rows. Run at realistic isolation levels, including tests for retries, timeouts around commit, and lock conflicts.

**Testing replicas:** intentionally induce or simulate replication lag; after an order commits, read from a replica and measure the lag until the new version appears. Verify read-your-writes, monotonic reads, replica switching, failover, and timeout/fallback policies. The UI showing stale numbers should be tracked independently from the "no overselling" test result.

Design questions worth answering:

1. What is the exact invariant, and does it apply to **one row, multiple rows, or across multiple regions**?
2. Where is the authoritative write source? Do all business operations pass through the same protective boundary?
3. Which constraints, locks, or isolation levels guarantee the invariant under real contention?
4. How stale can reads be? Are read-your-writes or monotonic reads required?
5. If a write committed yet the response was lost, how does a retry determine the prior outcome?
6. If replication lags or a node fails, how does the application surface staleness, fall back, and recover?

## 10. Self-Check

**Scenario 1.** Customer A just booked seat 12 successfully; customer B's seat map still shows the seat free for 2 seconds. B tries to book it and is rejected at the primary. Was the invariant "one seat has only one booking" violated?

**Scenario 2.** Two transactions both read that 4/5 slots are taken; each inserts a different booking row and commits, resulting in 6/5 slots. Replicas are completely in sync. Which category does this bug belong to?

**Scenario 3.** A successful write returns to the user; an immediate status check request is routed to a lagging replica. What read guarantee is needed so the user sees their order?

**Answer hints:** (1) No; the invariant still holds, though the replica served a stale read. (2) An invariant violation due to insufficient concurrency/transaction control, even though replicas have converged. (3) Read-your-writes, such as reading the primary or waiting for the replica to reach the commit version.

## Conclusion

**Invariant consistency** asks whether every accepted business state is valid; it requires designing transactions, constraints, and concurrency mechanisms at the write boundary. **Replica consistency** asks which version readers see at each location and when; it requires designing replication, read strategies, and session requirements. Guaranteeing one does not automatically bring the other. When designing persistence in Java, state both **invariants at commit** and **required freshness at read time** explicitly to choose the right tool for each problem.
