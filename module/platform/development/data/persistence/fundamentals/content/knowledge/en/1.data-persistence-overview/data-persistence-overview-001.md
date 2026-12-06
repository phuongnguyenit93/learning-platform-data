# What is Data Persistence and What Problems Does It Solve?

> **Chapter:** Orientation  
> **Scope:** DATA_PERSISTENCE_FUNDAMENTALS — foundations of persistent data storage in applications, especially when designing a data access layer for Java.

## 1. Starting from a Familiar Scenario

Suppose a sales application has an order placement feature. When a customer clicks **Place Order**, the program needs to record the order, decrement the inventory quantity, and return an order ID. If all information lives only in variables, Java objects, or a collection inside the running process, what happens when the application restarts?

- The newly created order can disappear.
- The inventory may revert to its old quantity, causing the system to oversell beyond actual stock.
- Customers cannot look up their purchase history.
- Two concurrent order requests might both see the last remaining item and both believe they purchased it successfully.
- If the system reports an error partway through, it is unclear whether the order was saved or not.

These are the problems that **data persistence** helps solve. It does not just answer the question “how do we put data onto a disk?”, but also helps an application manage data **across time, across failures, and across multiple sessions**.

After this lesson, you will be able to:

1. Explain data persistence and distinguish transient data from data that needs to survive long-term.
2. Identify requirements for correctness, durability, retrieval, concurrency, and recovery.
3. Understand the roles of data models, schemas, queries, indexes, and transactions in a persistence system.
4. Outline the persistence boundary of a Java application and choose a storage approach suited to the problem.

## 2. What is Data Persistence?

**Data persistence** is the ability to record and maintain data state so that the data can still be retrieved after the current operation ends, in-memory objects are destroyed, or the application process stops running. Typically, data is placed in a storage system capable of existing independently of the process lifecycle, such as files on a storage device, a relational database, or an object store.

Let us distinguish two kinds of state:

| State type | Examples | If the Java process stops |
| --- | --- | --- |
| **Transient** | Local variables, in-progress search result lists, in-RAM caches | Usually lost; can be recomputed or reloaded |
| **Persistent** | User profiles, orders, invoices, account balances, job state | Must remain retrievable according to the system's guarantees |

For example, the following Java statements only create data in memory:

~~~java
Map<String, String> orders = new HashMap<>();
orders.put("ORD-1001", "CONFIRMED");
~~~

If the JVM exits, the contents of the map do not automatically become persistent data. A persistence mechanism must write the state to be retained into an appropriate storage location, and then be able to read it back to serve subsequent requests.

### “Persistence” is a Conditional Guarantee

Durability does not mean data can **never** be lost under any circumstances. It depends on hardware capabilities, database management system configuration, when a write is acknowledged as successful, backup policies, and the failure model the system is designed to withstand.

For instance, a database may acknowledge a transaction after writing the necessary information to a recovery log (a write-ahead log, if the DBMS applies that technique). The data can then be recovered if the process crashes. However, if the entire storage device is destroyed and there are no replicas or backups, data can still be lost. Therefore, **transaction durability, replication, and backups are mechanisms with different purposes**.

### Persistence is Not Identical to Adjacent Concepts

| Concept | Primary purpose | Relationship to persistence |
| --- | --- | --- |
| **Serialization** | Convert objects into bytes, JSON, XML, etc. | A data representation technique; conversion alone does not make data persist long-term |
| **Caching** | Reduce latency by keeping frequently accessed results | Often disposable and recomputable; some caches support durable storage, but they do not automatically become the primary data source |
| **Replication** | Maintain copies across multiple nodes/locations | Improves availability and fault tolerance; accidental deletes or bad writes can still propagate to replicas |
| **Backup** | Store a recoverable copy at a point in time | Supports recovery after severe failures, human mistakes, or data loss |
| **Archiving** | Retain old data for lookup, auditing, or compliance | Focuses on long-term retention, typically accessed much less often than operational data |

## 3. What Core Problems Does Persistence Solve?

### 3.1. Retaining Data Across the Application Lifecycle

Users expect information saved today to still be available the next time they log in. Data must be independent of the lifecycle of an HTTP request, a Java object, and a server run. This also allows redeploying the application without keeping the old process alive.

### 3.2. Sharing State Across Requests and Sessions

An order might be created from a mobile phone, processed by warehouse staff via a web interface, and looked up later by customer support. These components need to look at a single source of data with clear validation, update, and query rules.

### 3.3. Ensuring Related Changes Happen Consistently

When placing an order, decrementing inventory and creating the order are two business-related changes. If only one operation succeeds, data can become inconsistent. Transactions, data constraints, and concurrency control help manage this scenario.

### 3.4. Querying Data Efficiently

Applications frequently need to answer questions such as “what is the customer's most recent order?” or “which products are in stock?”. Storing data alone is not enough; the system also needs suitable structure, keys, queries, and indexes to handle growing data volumes.

### 3.5. Recovery and Risk Control

Applications must have ways to cope when network connections drop, disks fill up, storage services go down, or operators accidentally delete data. Persistence requires defining which data is protected, how much loss is acceptable, and how quickly it must be recovered.

### 3.6. Managing Data Over Long Periods

Business rules change across product versions: an order may need a delivery address, a promo code, or a refund status added. Schemas and read/write logic must evolve so new application versions can work with already existing data.

## 4. How Does Data Travel from a User Request to Storage?

In a Java application, a typical processing flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["User sends request"] --> B["API / Controller"]
    B --> C["Validate input and business rules"]
    C --> D["Application Service"]
    D --> E["Repository / Persistence Adapter"]
    E --> F[("Database")]
    F --> G{"Transaction succeeded?"}
    G -- "Yes, COMMIT" --> H["Return recorded result"]
    G -- "No, ROLLBACK" --> I["Report error or handle retry"]
~~~

This diagram is a conceptual model. A real system may also involve queues, caches, multiple data stores, and asynchronous tasks. The key point is that **the application must define where responsibility for writing data lies, when an operation is considered successful, and what to do when the write outcome is uncertain**.

A common sequence:

1. Receive and validate the input data structure (for example, order quantity must be greater than 0).
2. Check business preconditions (for example, whether the product is sellable).
3. Open a transaction or join an already configured transaction context.
4. Write the related changes while verifying constraints and affected row counts.
5. Confirm the transaction (*commit*) when all operations are valid, or cancel it (*rollback*) on error.
6. Return the result to the caller; if the connection drops at a sensitive moment, there must be a way to determine the actual state.

**Note:** “Request received successfully” and “data written successfully” are not the same event. Returning a success code too early can make users believe information was saved while the write operation is still pending.

## 5. Five Foundational Components of a Persistence Design

### 5.1. Data Model: Which Facts Need to Be Retained?

Before choosing a database product, identify:

- **Entities:** customers, products, orders, payments, etc.
- **Attributes:** identifiers, creation timestamps, quantities, statuses, etc.
- **Relationships:** an order consists of multiple line items; a customer can have multiple orders.
- **Business invariants:** inventory quantity is non-negative, order IDs are unique, each line item has a positive quantity.
- **Lifecycle:** when data is created, modified, finalized, archived, and deleted.

A good model clarifies what is stored as a **source fact** and what can be derived. For instance, an order total can be calculated from its line items, but you should consider storing the unit price at the time of ordering so historical totals are not affected when list prices change.

### 5.2. Schema and Constraints: What Does Valid Data Look Like?

For relational databases, a schema defines tables, columns, types, keys, and constraints. The example below uses PostgreSQL syntax to illustrate a simple order model:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0)
);

CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('NEW', 'CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_id UUID NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor >= 0),
    PRIMARY KEY (order_id, product_id)
);
~~~

Here, the **primary key** prevents duplicate identifiers, **foreign keys** prevent line items from referencing non-existent orders or products, and **CHECK** blocks invalid values right at the data layer. If a customers table already exists, a foreign key from **customer_id** to that table can be added.

The **unit_price_minor** field uses the smallest currency unit (such as cents for currencies with fractional units) to avoid binary floating-point rounding errors when representing money. The monetary unit and currency still need to be clearly defined by the business; not every currency has two decimal places.

**Constraints in the database are an additional layer of protection**, not a replacement for input validation and business rules in Java. They are especially valuable when multiple applications or processes write to the same data source.

### 5.3. Queries and Indexes: How Do We Find Data?

For example, a requirement to fetch a customer's 20 most recent orders:

~~~sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 101
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

As order volume grows, an appropriate index can help the query avoid scanning the entire table:

~~~sql
CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at DESC, order_id DESC);
~~~

Indexes speed up certain read patterns, but they also consume storage and add work during inserts, updates, and deletes. Therefore, design indexes based on **actual query patterns**, then verify with query execution plans and measurements. If paginating across multiple calls, define a deterministic ordering to avoid skipping or duplicating records.

### 5.4. Transactions: Treating Multiple Changes as One Unit

A transaction groups related operations into a single unit of work. In relational transactional systems, the **ACID** properties are commonly used to explain them:

| Property | Meaning | Example |
| --- | --- | --- |
| **Atomicity** | Changes in the transaction are committed together or rolled back together | Do not create an order if decrementing stock fails |
| **Consistency** | A valid transaction moves data from one constraint-satisfying state to another | Inventory quantity cannot become negative |
| **Isolation** | Concurrent transactions observe each other according to the chosen isolation level | Two people cannot both buy the last item due to an update anomaly |
| **Durability** | Once a transaction is committed successfully, the system preserves the outcome according to its durability guarantees | A committed order remains retrievable after the application service restarts |

Example logic for ordering a single item, with parameters supplied by the application:

~~~sql
BEGIN;

UPDATE products
SET stock_qty = stock_qty - :quantity
WHERE product_id = :productId
  AND stock_qty >= :quantity;

-- The application must verify that the updated row count equals 1.
-- If it equals 0, ROLLBACK and report out-of-stock or missing product.

INSERT INTO orders (order_id, customer_id, status)
VALUES (:orderId, :customerId, 'NEW');

INSERT INTO order_items (order_id, product_id, quantity, unit_price_minor)
VALUES (:orderId, :productId, :quantity, :unitPriceMinor);

COMMIT;
~~~

This is **illustrative SQL for the transaction flow**: colon-prefixed variables represent parameters, not syntax runnable verbatim in every SQL tool. If the inventory update does not affect exactly one row or any statement errors, the data access layer must roll back rather than proceed to commit. The **conditional UPDATE** prevents inventory from going negative even when multiple transactions compete concurrently.

A database transaction **does not automatically span** external side effects such as calling a payment gateway, sending an email, or writing to another system. When combining those components, the application must design additional mechanisms such as idempotency, reliable messaging, transactional outbox, or compensation workflows.

### 5.5. Concurrency Control: What Happens When Multiple Actors Edit Together?

Suppose a product has stock equal to 1. Two requests both read this value, and each computes **1 - 1 = 0** and writes the result. If the flow relies only on “read then write”, both may receive a success response.

Several ways to handle this:

- **Conditional update and row-count check:** as in the stock-decrement example above; well suited for many simple increment/decrement operations.
- **Pessimistic locking:** lock the record while deciding on the update; requires managing lock hold duration and deadlock risk.
- **Optimistic locking:** store a version column and update only if the version has not changed; on conflict, report an error or perform a controlled retry.
- **Transaction isolation levels:** choose based on the anomalies to avoid (dirty read, non-repeatable read, phantom, lost update, write skew, etc.) alongside the specific DBMS's characteristics.

Do not treat “transactions are enabled” as sufficient proof that every concurrency scenario is safe. A transaction can still read stale data or encounter conflicts depending on the isolation level and query pattern.

## 6. Choosing a Storage Location: Start from Needs, Not Technology

Persistence has many implementations; no single storage type is optimal for all data.

| Mechanism | Typical strengths | Good fit when | Considerations |
| --- | --- | --- | --- |
| **Local files** (CSV, JSON, binary, etc.) | Simple, portable, easy to inspect for small datasets | Configuration, personal tools, data exports, single-process apps | Concurrent writes, file locking, atomic writes, device sync, and backups |
| **Relational DB** (PostgreSQL, MySQL, etc.) | Schemas, flexible querying, constraints, and transactions | Orders, accounts, finance, clear data relationships | Schema design, migrations, indexes, operational overhead |
| **Document database** | Store and query nested structured documents | Document-oriented data, aggregate read models | Constraints and transactions depend on product; managing duplication |
| **Persistent key–value store** | Fast lookup by key | Persisted sessions, distributed config, ID-based lookups | Durability level, query capabilities, and configuration vary by product |
| **Object storage** | Store large objects with service-level durability | Images, videos, documents, exports, or backups | Does not replace relational queries and multi-record transactions |
| **Append-only/event log** | Preserves event history, convenient for replay or integration | Auditing, event processing, event-driven architectures | Idempotency design, event ordering, building current state |

Even **files** can provide persistence if written properly and retained after the process exits. Conversely, using a DBMS does not guarantee safety if the application mismanages transactions, grants overly broad permissions, or lacks a recovery strategy.

Start with these questions:

1. What data needs to be queried? Key-based lookups, or filtering, sorting, and joining across tables?
2. How many objects must a single change affect atomically?
3. What levels of consistency, latency, throughput, and offline/partition tolerance are required?
4. How much data, how many concurrent writers, and what partitioning or scaling needs are expected?
5. How much data loss and downtime can the system tolerate at maximum?
6. Who is allowed to read, modify, or delete the data, and how long must it be retained?

## 7. Persistence Boundaries in a Java Application

A testable design typically lets **business logic** invoke a data access contract, while the infrastructure layer decides whether to use JDBC, JPA, or a specific storage technology. For example:

~~~java
import java.sql.SQLException;
import java.util.UUID;

record CreateOrder(
        UUID orderId,
        long customerId,
        long productId,
        int quantity) {}

interface OrderRepository {
    // Save the order and update inventory within the same transaction boundary.
    void createAtomically(CreateOrder command) throws SQLException;

    // Used to re-check the outcome when a write response is interrupted.
    boolean exists(UUID orderId) throws SQLException;
}

final class CheckoutService {
    private final OrderRepository orders;

    CheckoutService(OrderRepository orders) {
        this.orders = orders;
    }

    void placeOrder(CreateOrder command) throws SQLException {
        if (command.orderId() == null
                || command.customerId() <= 0
                || command.productId() <= 0
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid order information");
        }

        orders.createAtomically(command);
    }
}
~~~

This is an example of **responsibility boundaries**, not a complete e-commerce program. An **OrderRepository** implementation might use **DataSource** and JDBC with **Connection**, **PreparedStatement**, and **commit/rollback**, or use a framework transaction manager. What matters is that wherever **transaction start/end** is decided, it fully encompasses all writes that require atomicity.

Useful design rules:

- Keep business code working with order concepts and “place order” operations, avoiding SQL or connection details in controllers.
- Use parameterized queries (**PreparedStatement** in JDBC); never concatenate raw user input directly into SQL strings.
- Manage connection lifecycles with **try-with-resources** or an equivalent mechanism; use a connection pool when serving multiple requests.
- Distinguish **business errors** (out of stock, invalid input) from **infrastructure errors** (pool exhaustion, timeout, database temporarily unavailable).
- Clearly define who is responsible for retries, retry limits, and how to prevent duplicate records.
- Never mask write failures by returning fake success; interrupted operations need verifiable outcomes.

### What If the Connection Drops Right at Commit?

A tricky case is when the application sends the commit command but loses the connection before receiving the response. Two possibilities exist: the database committed the transaction, or it did not. From the network error alone, the program **cannot always conclude** which happened.

If you blindly create a new order on every retry, the customer may end up with two orders. A safer design is to keep a stable **orderId** or **idempotency key** for the same business request, store it with a unique constraint, and query its status before deciding to retry. A unique constraint prevents duplicate writes; the application must still define how to respond when it detects the request already exists.

## 8. Failures to Anticipate from the Start

| Scenario | Risk | Common design countermeasures |
| --- | --- | --- |
| App restarts after a write | Data held only in RAM is lost | Store in durable storage; clearly define write completion points |
| One statement fails after earlier ones | Order created without stock update, or vice versa | Transactions and full rollback |
| Two requests edit the same record | Overwrites, overselling, lost updates | Constraints, conditional updates, locks/versions, appropriate isolation level |
| Write timeout | Unknown whether transaction committed | Unique request key, status lookup, idempotent retry |
| Database pause or connection expiration | Request failures, resources held too long | Explicit timeouts, properly configured pool, bounded retries for recoverable errors |
| Disk full or hardware failure | Write failures, potential data loss | Capacity alerts, monitoring, redundancy, backups, and restore drills |
| Accidental delete or bad migration | Widespread data loss or corruption | Backups, access control, planned and recoverable migrations |
| Sensitive data exposure | Customer data leaked | Least-privilege access, appropriate encryption, secret management, log masking |

**Retries are not always safe.** Reads can generally be retried more easily; for operations like creating orders, charging money, or sending notifications, uncontrolled retries can duplicate side effects. Moreover, aggressive retries when the database is overloaded can worsen the outage. Use sensible timeouts, bounded retry counts, and backoff intervals.

## 9. Data Outlives Source Code: Schema, Security, and Backups

### 9.1. Schema Evolution

Suppose a new version adds a **delivery_note** field to orders. A backward-compatible rollout can include:

1. Add a column allowing **NULL** or with an appropriate default value.
2. Deploy application code that reads both old and new data while writing the new field.
3. Backfill old data in batches if required by the business.
4. Once both data and applications are verified compatible, tighten constraints or remove obsolete columns.

This workflow is often called **expand–migrate–contract**. The goal is to avoid situations where a running application version cannot read a newly updated schema. Migrations should be versioned, executed in a controlled manner, and backed by a recovery plan on failure.

### 9.2. Security and Access Control

Persisted data often involves customer information, transactions, and activity history. You must define which users and services may read or write each data group. Baseline practices include:

- Grant **least privilege** to application accounts and separate operational/migration privileges where possible.
- Protect connections with TLS when appropriate; encrypt data at rest and backups according to sensitivity.
- Store credentials in a secret management system; never hardcode passwords in source code.
- Validate inputs, use parameterized queries, and never log sensitive values in plaintext.
- Maintain retention, deletion, and auditing policies aligned with business and legal requirements.

### 9.3. Backups, Recovery, and Serviceability

**Backups** are only truly useful when they can be **restored**. Two metrics help frame recovery requirements:

- **RPO (Recovery Point Objective):** the maximum acceptable data loss, typically measured as a time interval. For example, a 15-minute RPO means the recovery plan must target losing no more than about 15 minutes of data.
- **RTO (Recovery Time Objective):** the target time to restore service after an incident. For example, a 1-hour RTO means aiming to bring the service back online within 1 hour.

Meeting these targets may require combining periodic backups, change logs, replication, standby infrastructure, monitoring, and recovery drills. Replication helps when a node fails, but it does not replace independent backups if data is accidentally deleted or corrupted and synced to other nodes.

## 10. Performance: Store Correctly First, Then Optimize Storage Access

At scale, the persistence layer often becomes a bottleneck due to queries, connections, or write contention. Areas to observe and improve include:

| Symptom | What to inspect |
| --- | --- |
| Order list page loads slowly | Filter conditions, sorting, query plan, indexes, pagination |
| One screen triggers many small queries | **N+1 query** issue; consider batching, joins, or changing the fetch strategy |
| Connection exhaustion at peak hours | Pool size, connection hold duration, overly long transactions, database limits |
| Slow writes under high buyer concurrency | Contention on hot records, locks, deadlocks, update strategy |
| Rapid data growth | Retention, partitioning, historical archiving, index size, and backup size |

An index or cache can help one query path, but it also carries costs. Measure **percentile latency**, throughput, error rates, connection wait times, and slow queries instead of optimizing on guesswork. Caches can return data staler than the primary source; consistency requirements must be agreed upon before adding caching.

## 11. Seeing the Full Lifecycle of a Record

Take an order as an example:

~~~mermaid
flowchart LR
    A["Create order"] --> B["Write in transaction"]
    B --> C["Read and update status"]
    C --> D["Complete / cancel"]
    D --> E["Retain history"]
    E --> F["Archive or delete per policy"]
    B -. "Backup and recovery" .-> G["Recovery copy"]
    C -. "Backup and recovery" .-> G
    E -. "Backup and recovery" .-> G
~~~

At each stage, ask:

- **Writes:** which operations must be atomic, who is allowed to write, and when is success returned?
- **Reads:** is the latest data required or is slightly stale data acceptable; is pagination needed?
- **Updates:** what happens when two actors modify the same record?
- **Retention:** how long must data live, and is it needed for auditing or reporting?
- **Recovery:** what happens if a service, connection, or device fails?
- **Version changes:** can both new and old application versions read the same data during deployment?

These questions reflect the real scope of persistence: from **modeling, schema, queries, and indexes** to **transactions, isolation, connection handling, data evolution, security, backups, and performance**.

## 12. Self-Assessment of an Initial Persistence Design

Before considering a feature production-ready, you can use this short checklist:

- [ ] Identified which data is persistent state and where its source of truth lives.
- [ ] Defined clear identifiers, appropriate data types, and constraints preventing invalid states.
- [ ] Identified writes that belong in the same transaction and concurrency handling rules.
- [ ] Distinguished business errors, connection errors, and uncertain write outcomes.
- [ ] Defined an idempotency strategy or status check for operations that may be retried.
- [ ] Identified primary queries, pagination needs, and how performance will be measured.
- [ ] Planned migrations for schema changes.
- [ ] Defined access permissions, sensitive data protection, and retention policies.
- [ ] Defined recovery targets and verified restore capability from backups.

## 13. Conclusion

Data persistence is the foundation that enables an application to **remember what happened** and keep operating correctly when users return, servers restart, or multiple operations run concurrently. Choosing where to write data is only the starting point; a solid persistence design also defines valid data, consistent update mechanics, efficient reads, and recovery capabilities when failures occur.

For Java applications, start with **business boundaries and data access contracts**, then choose the technology, schema, transactions, and operational mechanisms that satisfy those requirements. This approach ensures persistence serves long-term system correctness rather than becoming a collection of ad-hoc reads and writes.
