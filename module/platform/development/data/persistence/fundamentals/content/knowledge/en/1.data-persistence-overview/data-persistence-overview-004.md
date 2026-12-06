# Source of Truth and Data Ownership Responsibilities

Within the **DATA_PERSISTENCE_FUNDAMENTALS** module, choosing a database, designing schemas, queries, indexes, transactions, and concurrency mechanisms only makes sense when the application clearly knows **which data is authoritative** and **which component is permitted to modify it**. These two decisions form the foundation of a Java application's persistence boundary while also governing connection failure handling, schema evolution, security, backups, and performance optimization.

After this lesson, you will be able to:

- Distinguish a source of truth from replicas, caches, read models, and aggregated data.
- Assign ownership for each data group, business rule, and write operation.
- Design read/write flows across ownership boundaries, including when multiple services participate in one workflow.
- Identify risks from duplicate writes, concurrent updates, replication lag, and incident recovery.

## 1. What is a Source of Truth?

A **source of truth** is the authoritative location that establishes the valid value of **a specific business fact or attribute**, at a given point in time and within a defined scope. When two copies disagree, the system must know which source to consult for reconciliation and to fix the other copy.

For example, a sales platform may store customer information in several places:

- The customer profile service manages the **current contact email**.
- An order stores the **notification email at the time the order was placed** to preserve transaction history.
- The search system keeps a copy of the email for fast display.
- The analytics warehouse stores change history for reporting.

Different values are not necessarily bugs. Current email and email at order placement are **two distinct business facts** that can have two distinct owners. Therefore, you cannot simply ask “which database is the source of truth?”; you must ask **“source of truth for which data field, at what point in time, serving which decision?”**.

### 1.1. Distinguishing Types of Data Stores

| Type | Role | Can it independently decide business values? |
| --- | --- | --- |
| **Source of truth** | Maintains authoritative state and business invariants | Yes, subject to write permissions and published rules |
| **Read replica** | Serves queries and offloads read traffic from the writer | No; can lag behind the primary |
| **Cache** | Reduces latency and query frequency | No; governed by expiration or invalidation policies |
| **Read model / materialized view** | Aggregates data for search, display, or reporting | No; must be rebuildable from the source |
| **Analytics warehouse** | Serves aggregated metrics and historical analysis | Can be authoritative for *defined metrics*, but not implicitly authoritative for live transaction state |
| **External system** | Holds a fact outside the application's control | Can be authoritative for that fact, such as a payment provider's transaction outcome |

In an **event-sourced** system, an immutable event log can serve as the source of truth while current state is reconstructed from those events. In a conventional CRUD system, state stored in transactional tables typically serves as the source of truth; logs or event messages do not automatically take over that role.

**A source of truth is a commitment regarding data authority, not a requirement that the entire system have only one server, one database, or one physical copy.** You can deploy replication, backups, and caches while still maintaining a single clear authoritative write path.

## 2. Data Ownership Responsibilities

A **data owner** is responsible for defining the meaning, validation rules, mutation permissions, lifecycle, and quality of a group of data. In software design, that responsibility usually aligns with a **bounded context** or a well-bounded module. A database administrator may operate infrastructure without thereby having authority to alter business rules across every table.

Three related responsibilities should be separated:

| Responsibility | Primary decisions |
| --- | --- |
| **Business** | What a field means; which states are valid; when records may be edited or deleted |
| **Application / technical** | Which API or command performs writes; how transactions, validations, locks, and migrations execute |
| **Operations / administration** | Who gets access; how backups, recovery, monitoring, incident handling, and auditing work |

On a small team, the same people may hold all three roles; what matters is that **each responsibility is explicit and verifiable**.

### 2.1. Example Ownership Assignment

| Data / fact | Authoritative component | Key rule | How other components access it |
| --- | --- | --- | --- |
| Current customer profile | Customer | Contact email must be valid; manages profile updates | Query API or subscribe to update events |
| Currently active prices and sales terms | Catalog / Pricing | Prices apply by time window and policy | Read pricing contract; orders store locked-in prices |
| Order and fulfillment status | Order | Permits only valid state transitions | Query Order API, consume order events |
| Available stock and stock reservations | Inventory | Never reserve more than available quantity | Send reserve/release commands; never write stock tables directly |
| Payment gateway transaction outcome | Payment provider | Transaction ID and outcome confirmed by provider | Payment verifies webhook/API and reconciles |
| Internal payment processing status | Payment | Record once per transaction ID; manage refunds | Order receives verified business outcome |

Even two fields that look similar can have separate owners: **current list price** belongs to Pricing, whereas **line-item price on a confirmed order** belongs to Order. Orders must not mutate their historical prices merely because the current price catalog changed.

### 2.2. Questions to Answer When Assigning Ownership

For each important data group, establish:

1. **Meaning and identity:** which fact does a record represent, what is its unique key, and which version or timestamp matters?
2. **Create/update/delete rights:** which module validates and executes mutations; what rights apply to administrative or data-fix tasks?
3. **Business invariants:** what must always hold true, such as non-negative stock or an order never being confirmed twice?
4. **Access contract:** do other parties read via API, events, granted queries, or a specific read model?
5. **Consistency level:** do readers need the absolute latest value immediately, or is a few seconds of lag acceptable?
6. **Lifecycle and recovery responsibility:** how long is it kept, who resolves discrepancies, and which data can be rebuilt?

Without answers to these questions, choosing SQL vs. NoSQL, adding caches, or splitting into microservices will not resolve data conflicts at their root.

## 3. Persistence Boundaries in a Java Application

Ownership boundaries should be enforced through **controlled write paths**. Whether running in a monolith or across multiple services, code in the Order module must not quietly mutate Inventory state via a direct SQL query just because both modules share a DBMS.

A straightforward way to organize this:

- **Domain / application service** receives commands, checks permissions, and coordinates business rules.
- **The owning module's repository** reads/writes the tables owned by that module.
- **The transactional database** maintains locks, constraints, atomicity, and concurrency mechanisms.
- **APIs or events** serve as contracts for other modules to request actions or receive updates.

The diagram below depicts mutation authority per data domain:

~~~mermaid
flowchart LR
    UI["Application / API"] --> O["Order"]
    O -->|"Reserve stock request"| I["Inventory"]
    O -->|"Payment request"| P["Payment"]
    I -->|"StockReserved"| O
    P -->|"PaymentConfirmed"| O
    O --> OD[("Order store")]
    I --> ID[("Inventory store")]
    P --> PD[("Payment store")]
    O -->|"Publish event"| RM["Read model / reporting"]
~~~

Each store in the diagram represents an **owned data scope**, not necessarily a separate physical server. In a monolith, modules can share a database with separated schemas, repositories, access permissions, and change rules. When deployed as independent services, one service must not directly update another service's internal tables.

### 3.1. Invariants Must Be Protected at the Owner

Suppose Inventory manages reservable stock. The invariant “never reserve beyond available stock” must be protected right at the write site, even when two order requests arrive concurrently:

~~~sql
CREATE TABLE inventory_stock (
    sku VARCHAR(64) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

UPDATE inventory_stock
SET available = available - ?,
    version = version + 1
WHERE sku = ?
  AND available >= ?;
~~~

The application passes the same positive quantity for the first and third parameters. If the updated row count is **1**, the stock deduction succeeded; if **0**, the SKU does not exist or stock is insufficient. The conditional update checks and modifies state in **one atomic database operation**, instead of “reading the quantity and then deciding to write” based on a potentially stale value.

In JDBC, the data access layer can wrap the operation in a transaction:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class InventoryRepository {
    private final DataSource dataSource;

    public InventoryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean decreaseIfAvailable(String sku, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        String sql = "UPDATE inventory_stock "
                + "SET available = available - ?, version = version + 1 "
                + "WHERE sku = ? AND available >= ?";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int changed;
                try (PreparedStatement statement =
                        connection.prepareStatement(sql)) {
                    statement.setInt(1, quantity);
                    statement.setString(2, sku);
                    statement.setInt(3, quantity);
                    changed = statement.executeUpdate();
                }

                if (changed != 1) {
                    connection.rollback();
                    return false;
                }

                connection.commit();
                return true;
            } catch (SQLException error) {
                connection.rollback();
                throw error;
            }
        }
    }
}
~~~

This snippet illustrates how an owner protects a **single local update**. It **does not yet provide idempotency for the business request**: if the client resends the same command after a dropped connection, the quantity could be deducted again. In a real system, add a request identifier and a reservation record as shown next.

Database engines differ in syntax, constraint enforcement, and locking behavior; verify against the specific database type and isolation level in use. Do not replace a conditional statement with a read-then-write sequence lacking proper locking or version checks.

## 4. When Multiple Components Participate: Who Confirms What?

An order workflow typically crosses Order, Inventory, and Payment. **Each module confirms only facts within its own responsibility**:

1. Order creates an order in a pending/processing state with a unique order ID.
2. Order sends a reservation request to Inventory, accompanied by a stable **request ID**.
3. Inventory checks stock and stores a reservation record; only Inventory confirms the reservation result.
4. Payment executes or verifies the transaction with the payment provider; only Payment publishes the verified outcome.
5. Order receives the necessary outcomes and transitions order state per Order's rules.

If payment succeeds yet the event sent to Order is delayed, Payment may have recorded the payment while Order still displays “processing”. This is **consistency lag between authoritative sources**, not a reason for Order to modify Payment's records directly.

### 4.1. Strong Consistency Within One Boundary, Controlled Coordination Across Boundaries

**Within a local transaction**, ensure data and invariants that belong together update atomically. For example, Inventory can write both remaining stock and the reservation record in the same transaction.

**Across independent modules or services**, do not assume a shared database transaction. Workflows often need intermediate states, events, retries, timeouts, and compensation actions if a later step fails. If reservation succeeds yet payment fails, Order can ask Inventory to release the reservation; Inventory remains the actor performing that change.

Three techniques often work together:

| Technique | Purpose | Points to watch |
| --- | --- | --- |
| **Idempotency key** | Resend the same request without repeating business side effects | Unique key tied to outcome and request payload; must handle two identical submissions arriving concurrently |
| **Transactional outbox** | Persist business change and intent to publish an event in the same transaction | Publisher may emit duplicates; consumers must still deduplicate |
| **Reconciliation** | Detect and resolve mismatched state or missing events | Arbitration rules must rely on the authoritative source and audit logs |

For example, reservation records can enforce uniqueness per request:

~~~sql
CREATE TABLE inventory_reservation (
    request_id VARCHAR(80) PRIMARY KEY,
    sku VARCHAR(64) NOT NULL REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
~~~

Within the **same transaction**, Inventory checks whether the request ID has already been processed, conditionally updates stock, inserts the reservation record, and writes the outbound event to an outbox. If two transactions submit the same request ID simultaneously, the unique key constraint prevents inserting two reservations; the losing transaction rolls back its changes and reads the committed outcome to respond consistently. Reusing a request ID with a different SKU or quantity must be rejected as a conflict. If the transaction commits successfully yet the connection drops before the client gets the response, the client can query the outcome by request ID instead of triggering a new deduction.

Do not design writes followed by broker calls as two uncoordinated steps without recovery: if the database commits yet publishing fails, readers may never learn the record changed. With an outbox, an event relay reads committed entries, retries as needed, and marks them sent reliably.

### 4.2. Data Freshness Must Be Stated Explicitly

A screen might read from a cache or a read model updated asynchronously by events. In that case, results **may lag**, even while the source of truth is accurate. Read contracts should state acceptable staleness—for instance, “order list may lag by a few seconds”—and clarify which operations must read directly from the authoritative source.

Never use a lagging copy for decisions requiring the latest state—such as checking stock availability to deduct inventory—unless concurrency controls guarantee correctness at the write site. Distinguish clearly:

- **Reading for display:** may tolerate staleness per product goals.
- **Writing for decisions:** must be validated by the owner against authoritative data and constraints.

## 5. Data Contracts and Schema Changes

Declaring “Customer owns customers” is not enough. A **data contract** must specify how other parties interpret and interact with that data. Example for inventory:

| Contract attribute | Illustrative specification |
| --- | --- |
| Data | Available reservable quantity per SKU, not total received stock |
| Owner | Inventory |
| Source of truth | Stock and reservation tables in Inventory's transactional store |
| Identifiers | SKU; unique request ID for reservation commands |
| Writes | Reserve/release commands via Inventory's interface |
| Reads | Inventory API; events to build read models |
| Invariants | No negative reservations; never process the same request ID twice |
| Freshness | Reservation decisions check the write store; UI screens may use lagging copies |
| Recovery | Reconcile reservations, stock, and events; maintain audit logs |

The owner is also responsible for **evolving the schema** without breaking consumers. A safe workflow typically follows:

1. **Expand:** add new fields/tables/API versions in a way compatible with currently running versions.
2. **Migrate:** update writers, move or backfill data, and verify both old and new values.
3. **Contract:** remove legacy fields or read paths only after all consumers have migrated.

Event contracts also require versioning, clear field semantics, and handling of older events. Avoid letting multiple modules depend directly on the owning module's internal table layout: otherwise, one schema change turns into a forced system-wide deployment.

## 6. Who Owns Security, Operations, and Recovery?

Data ownership includes responsibility during incidents. Each important data group should have designated owners for:

- **Authorization:** only authorized service accounts or operators may write; enforce least privilege. Analytics and reporting systems should use dedicated read paths.
- **Sensitive data protection:** classify fields, control access, encrypt in transit and at rest when needed, mask sensitive data in logs, and define retention and deletion workflows per applicable rules.
- **Quality monitoring:** detect invalid values, failed writes, retry counts, replica/event lag, and records awaiting reconciliation.
- **Auditing:** log who or which system changed data, business reason, request ID, and timestamp; avoid uncontrolled manual edits.
- **Backup and recovery:** define **RPO** (maximum acceptable data loss) and **RTO** (maximum recovery time), run periodic restore drills, and verify integrity after restoration.

Replication improves availability and read throughput, yet **does not replace backups**: accidental deletions or corrupted data can propagate to replicas. Caches and read models can generally be rebuilt from the source of truth, provided the pipeline, events, or source records remain intact.

After a connection failure, distinguish **commands guaranteed to have failed** from **commands that may have committed before the response was lost**. When the outcome is unknown, query by business identifier/idempotency key before deciding to retry. Never blindly re-run non-idempotent balance or inventory deductions.

## 7. Design Patterns That Cause Drift

| Symptom | Consequence | Remedy |
| --- | --- | --- |
| Two modules write to the same status field | “Last write wins”, hard to determine who is right | Pick one owner; have the other send commands or propose state changes |
| UI updates cache directly without updating primary | Data lost or overwritten when cache refreshes | Write at the source of truth, then update/invalidate the cache |
| Read stock then write without locking/concurrency check | Overselling when concurrent requests arrive | Use conditional updates, database constraints, and proper transactions |
| Write DB and publish event without recovery | Read models miss updates | Use transactional outbox, controlled retries, and idempotent consumers |
| Receive payment webhook and blindly trust order state | Erroneous updates or duplicate processing | Verify authenticity, deduplicate by transaction ID, reconcile with payment source |
| Grant internal table write rights to multiple services | Migrations break dependents, loss of control | Restrict permissions and publish stable access contracts |
| Treat replicas or backups unconditionally as primary | Risk writing to lagging data or restoring stale state | Define explicit failover, synchronization, and reconciliation policies |

## 8. Practical Scenario: Two Different Stock Counts

A customer sees “5 in stock” on the search page, yet when placing an order, Inventory returns “insufficient stock”. Proper diagnosis:

1. **Clarify data meaning:** “5 in stock” is the search index figure from an earlier sync; “insufficient stock” is the check at reservation time.
2. **Identify source of truth:** Inventory owns available quantity; search holds only a read model.
3. **Keep the decision at the write site:** do not override the reservation outcome with the displayed number. If stock is insufficient, show an appropriate message to the user.
4. **Find the cause of lag:** check outbox backlog, consumers, event processing latency, cache TTL, and SKU matching.
5. **Repair the copy:** replay valid events or rebuild the search read model from Inventory; never push “5” back into Inventory's table.
6. **Prevent recurrence:** monitor maximum sync lag and surface freshness expectations; when needed, the detail page can query Inventory directly for fresher values.

If Inventory itself appears wrong, inspect reservations, releases, rolled-back transactions, change logs, and inbound/outbound stock records before adjusting anything. Every manual data correction must follow an audited owner workflow.

## 9. Checklist When Designing a New Data Group

Before implementing a new table, repository, or service, verify:

- [ ] Clearly described the fact/attribute and point in time the data represents.
- [ ] Assigned a single owner validating rules and write decisions for each fact/attribute.
- [ ] Put identifying keys, data constraints, and write-site invariants in place.
- [ ] Defined transaction boundaries, isolation levels, and concurrent-update protections.
- [ ] Consumers know the source, access contract, and permissible staleness.
- [ ] Retries, idempotency, event publishing, and reconciliation account for partial failures.
- [ ] Processes exist for migrations, authorization, auditing, backups, and restore testing.
- [ ] Caches and read models can be rebuilt without turning into a second write source.

**Key takeaway:** Good persistence design starts with deciding *who has the authority to declare what is true*. Databases, transactions, indexes, caches, and service architectures are tools to uphold that commitment. When ownership boundaries are clear, Java systems remain easy to keep accurate, recover from failures, and evolve without competing versions of “truth”.
