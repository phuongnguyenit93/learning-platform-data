# Session per Request, per Transaction, or per Batch Job

## 1. Why Must Session Scope Be Defined?

In Hibernate ORM, `Session` is the interface for working with a relational database at the object level. From a shared `SessionFactory`, an application opens a `Session` to load entities, persist data, track changes, run queries, and coordinate transactions.

Deciding **where to open a Session, how long to use it, and when to close it** directly affects:

- **Data consistency:** which operations belong together inside one transaction.
- **Entity lifecycle:** whether entities remain *managed* or become *detached*, and whether lazy loading can happen.
- **Resources:** retention duration of the persistence context, memory, connections, and JDBC resources.
- **Throughput / scalability:** concurrent request capacity and risk of long-running transactions.
- **Batch job stability:** number of entities accumulated in memory, transaction size, and recovery upon failure.

Three common organizational patterns are **Session per HTTP request**, **Session per transaction/business unit**, and **Session per batch job**. These are **ways to scope `Session` usage**, not three different `Session` classes.

### Distinguishing Session, Transaction, and Connection

| Concept | Primary Function | Should it be shared across requests/threads? |
|---|---|---|
| `SessionFactory` | Holds mappings and runtime services; creates Sessions | Usually **yes**: shared, application-scoped |
| `Session` | Persistence context, identity map, dirty checking, ORM operations | **No** concurrent sharing: not thread-safe |
| `Transaction` | Commit/rollback boundary for a group of operations | Tied to a specific processing scope |
| JDBC `Connection` | Physical or logical connection to the database | Managed by connection provider/pool and Hibernate |

**A Session is not synonymous with a transaction.** One Session can live across multiple transactions; one business transaction can be designed to use one Session. They are closely related, yet there is no rule that "one Session always equals one transaction." Acquiring and releasing connections also depends on connection handling mode, connection pool, and application configuration.

```mermaid
flowchart TD
    F["SessionFactory<br/>(application lifecycle)"] --> S1["Session A<br/>(unit of work 1)"]
    F --> S2["Session B<br/>(unit of work 2)"]
    S1 --> T1["Transaction: begin → commit / rollback"]
    S2 --> T2["Transaction: begin → commit / rollback"]
    T1 --> DB[("Database")]
    T2 --> DB
```

## 2. Background on Session Lifecycle

A basic lifecycle:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction transaction = session.beginTransaction();
    try {
        // Read or write data within the unit of work.
        transaction.commit();
    } catch (RuntimeException ex) {
        if (transaction.isActive()) {
            transaction.rollback();
        }
        throw ex;
    }
} // Session is closed automatically.
```

`sessionFactory` in the example was initialized once from Hibernate configuration; `Session` is opened for a specific unit of processing. Relevant imports:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;
```

While `Session` is open:

1. **Persistence context** tracks managed entities and ensures two loads of the same entity by identifier within the same context normally return the same Java instance.
2. **Dirty checking** can detect mutations on managed entities and emit SQL when flush occurs.
3. **Lazy loading** can initialize unloaded associations while the Session remains available and access conditions permit.
4. **Flush** synchronizes pending write changes with the database, yet **is not synonymous with commit**. A transaction can still roll back after flush.
5. **Close** ends the persistence context. Loaded entities are no longer managed by the closed Session; operations requiring lazy initialization may fail if data was not initialized.

### Session Is Not Thread-Safe

Do not store a `Session` as a singleton for concurrent use by multiple requests, do not place a `Session` in a static variable, and do not arbitrarily pass a Session to parallel asynchronous tasks. A Session carries mutable state per operation; concurrent actions can break assumptions about the persistence context, flush ordering, and transactions.

## 3. Session per HTTP Request (Session-per-Request)

**Session-per-request** means the application opens a `Session` at the start of an HTTP request and closes it at the end of the request. In this model, all components participating in handling the request can be designed to use the same Session, depending on how dependencies and transactions are wired.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant W as Web layer
    participant H as Hibernate Session
    participant D as Database
    C->>W: Request
    W->>H: openSession()
    W->>H: beginTransaction()
    H->>D: SELECT / INSERT / UPDATE
    D-->>H: Results
    W->>H: commit() or rollback()
    W->>H: close()
    W-->>C: Response
```

### When Is It Appropriate?

This model is easy to visualize in traditional web applications where each request is a relatively short unit of processing and components execute synchronously on the same thread or under a clear context-management mechanism.

Characteristics:

- **Advantage:** open/close rules align with the HTTP request lifecycle; multiple layers in a request can share the same persistence context.
- **Limitation:** if the Session stays alive across slow steps such as network calls, complex rendering, or waiting on input, the persistence context outlives actual database demand.
- **Design risk:** one request might run multiple transactions or keep the Session open after a transaction ends. That requires controlling entity state, subsequent queries, and connection acquisition.

### Example Application with a Short Request

The following code illustrates a handler in a synchronous web application. `Book` is a mapped entity; `BookResponse` is a DTO used to construct the HTTP response.

```java
public BookResponse handleGetBook(long id) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Book book = session.find(Book.class, id);
            if (book == null) {
                throw new BookNotFoundException(id);
            }

            // Extract data needed for return while session is open.
            BookResponse response =
                new BookResponse(book.getId(), book.getTitle());

            tx.commit();
            return response;
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
```

In this example, **request**, **Session**, and **transaction** share nearly the same scope. However, that is **one specific design choice**, not a mandatory condition of Session-per-request.

### Session-per-Request and Open Session in View (OSIV)

In many Java web applications, **Open Session in View** (often called Open EntityManager in View with JPA) is a variant that keeps the persistence context open into the view layer or response serialization so lazy data can be loaded late.

Example:

```text
HTTP request
    → open Session
    → Service: transaction + load entities
    → commit transaction
    → Controller/View/Serializer: access lazy association
    → close Session
    → send HTTP response
```

The convenience is that the presentation layer can access associations not loaded in the service layer. However, it also introduces hard-to-control issues:

- Serializers or templates can trigger unexpected `SELECT` statements; **N+1 query** risk increases.
- Accessing data after the service transaction has committed obscures DB access boundaries; transaction behavior for those late reads depends on configuration.
- How long the Session stays open depends on the HTTP/view layer too, not just business database needs.

A clearer design direction is **having the service query the exact dataset needed, map to a DTO inside the transaction, and return the DTO to the controller**. Techniques such as `join fetch`, entity graphs, and projections support intentional data loading. OSIV is not inherently wrong in every application, yet one must understand exactly when SQL can occur.

## 4. Session per Transaction (Session-per-Transaction)

**Session-per-transaction** opens a Session when starting a transaction or business unit requiring database access and closes it immediately after the transaction completes. In a web application, a single HTTP request may invoke **one or more** business units; the Session does not have to stretch until the HTTP response is built.

```mermaid
sequenceDiagram
    participant C as Controller
    participant S as Service
    participant H as Hibernate Session
    participant D as Database
    C->>S: Execute business logic
    S->>H: openSession()
    S->>H: beginTransaction()
    H->>D: Read / write operations
    D-->>H: Results
    S->>H: commit / rollback
    S->>H: close
    S-->>C: DTO / result
    C-->>C: Build HTTP response
```

### Advantages and Limitations

- **Advantage:** resource boundaries mirror business logic, transactions are short, flush/commit points are explicit, and Sessions are prevented from remaining open through rendering/serialization.
- **Advantage:** pairs cleanly with service-layer transaction management such as Spring's `@Transactional` or Jakarta Transactions in compatible containers.
- **Limitation:** entities returned out of the Session are normally detached, so external code must not arbitrarily lazy-load uninitialized associations.
- **Note:** do not open an independent transaction for each individual SQL statement if business logic requires multiple statements to **commit or roll back together**.

### Example: Updating a Book Title in One Transaction

```java
public void renameBook(long id, String newTitle) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Book book = session.find(Book.class, id);
            if (book == null) {
                throw new BookNotFoundException(id);
            }

            book.setTitle(newTitle);
            // Dirty checking handles UPDATE on appropriate flush.
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
```

Here, `Book` is loaded and modified while managed. It is not necessary to call `session.update(...)` or `session.merge(...)` just to save a mutation on an already-managed entity.

### One HTTP Request Can Contain Two Transactions

Suppose a request performs:

```text
POST /books/123/rename
  → transaction A: update book title
  → transaction B: persist independent audit record
  → response
```

If A and B are designed as two independent transactions, they may have **two separate Sessions**; if A commits and B rolls back, A's changes remain persisted. If the business requirement is **both succeed together or both fail together**, they must be placed inside **the same appropriate transaction boundary**. Atomicity cannot be assumed merely because they originate from the same HTTP request.

When a framework manages transactions, let the framework supply the Session/EntityManager bound to the current transaction. Manually calling `openSession()` inside a service with framework-managed transactions can create two distinct persistence contexts and break transaction-sharing assumptions.

### Distinguishing Session-per-Transaction from Session-per-Operation

**Session-per-operation** typically refers to opening and closing a Session for each individual query or command. Applied mechanically in a multi-step business operation, it easily fragments transactions unintentionally:

```text
Inappropriate for money transfer requiring atomicity:
  Session A: debit source account → commit
  Session B: credit destination account → failure/rollback
```

A money transfer requires a transaction spanning related updates, alongside appropriate locking/concurrency controls. **Business boundaries** must determine transactions first; from there, determine Session scope.

## 5. Session per Batch Job (Session-per-Batch / Batch Job)

A batch job may import tens of thousands of records, bulk-update data states, or run periodic processing. If using a single `Session`, by default it has a **first-level persistence context** (*first-level cache*) containing managed entities. As entity counts grow, memory usage and dirty-checking cost can rise substantially.

In batch processing, balance among:

- **Transaction size:** overly large transactions can hold locks, logs, and resources for too long; splitting transactions sacrifices job-wide atomicity.
- **Persistence context size:** holding many managed entities concurrently consumes RAM.
- **SQL round-trip count:** individual inserts/updates have different costs than JDBC batching and bulk DML.
- **Failure recovery:** a long job may need checkpoints, idempotency, retries, and tracking completed chunks.

**Session per batch is not a new class.** We still use normal `Session`, adjusting **session duration, retained entity count, flush/clear strategy, and transaction scope** for high-volume work.

### 5.1. Why Not Persist All Entities in One Session Without Clearing?

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        for (String title : incomingTitles) {
            session.persist(new Book(title));
        }
        tx.commit();
    } catch (RuntimeException e) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw e;
    }
}
```

This loop is easy to read and works for small datasets. For very large datasets, however, the Session retains many managed `Book` instances until the end of the transaction. Even when JDBC batching is configured, batching itself **does not clear the persistence context**.

### 5.2. Strategy A: One Transaction, Periodic Flush and Clear

When the job requires atomicity over the entire dataset and the transaction size remains acceptable, periodically call `flush()` then `clear()`:

```java
public void importBooksAtomically(List<String> titles) {
    final int flushInterval = 50;

    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            for (int i = 0; i < titles.size(); i++) {
                session.persist(new Book(titles.get(i)));

                if ((i + 1) % flushInterval == 0) {
                    session.flush(); // Push pending SQL to JDBC.
                    session.clear(); // Detach entities from persistence context.
                }
            }

            tx.commit(); // Flush remaining changes and commit.
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
```

**Walkthrough:**

1. `persist(...)` registers the new entity in the persistence context.
2. Every 50 entities, `flush()` tells Hibernate to synchronize pending changes with the database.
3. `clear()` removes managed entities from the current Session's persistence context; any entity references held externally become detached.
4. `commit()` finishes the transaction. Statements already flushed **can still roll back** if the transaction fails before commit.

Because it uses **a single transaction**, the overall job still carries long-transaction risks. This approach makes sense when atomicity is genuinely needed and data volume/resources allow it. Never mistake `flush()` for committing every 50 records.

### 5.3. Strategy B: One Session and Transaction per Chunk

When a batch can be split into independent portions, the more pragmatic approach is usually **a dedicated Session and transaction per chunk**:

```java
public int importBooksByChunk(List<String> titles) {
    final int chunkSize = 100;
    int imported = 0;

    for (int start = 0; start < titles.size(); start += chunkSize) {
        int end = Math.min(start + chunkSize, titles.size());

        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();
            try {
                for (int i = start; i < end; i++) {
                    session.persist(new Book(titles.get(i)));
                }

                tx.commit(); // Commit only the current chunk.
                imported += end - start;
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        }
    }

    return imported;
}
```

With this design:

- The persistence context lives at most for one chunk and then closes.
- Records from already-committed chunks are not rolled back if a subsequent chunk fails.
- The job can record progress per chunk and resume from a checkpoint, **provided idempotency or duplicate-prevention mechanisms are designed**.
- The result is **per-chunk transactions**, not a single transaction for the whole job.

In the example above, input data is already an in-memory `List`. For files with millions of rows or streaming sources, read in chunks so the entire list is not loaded into RAM upfront.

### 5.4. SQL Batching and Session Scope Are Two Different Things

Hibernate can group multiple DML operations into JDBC batches when configured. For example:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

Meaning:

- `hibernate.jdbc.batch_size` sets the JDBC batch size per Hibernate configuration.
- `hibernate.order_inserts` and `hibernate.order_updates` help group similar operations to increase batching opportunities; actual impact depends on workload.
- The `IDENTITY` key generation strategy typically prevents Hibernate from using JDBC insert batching for that entity, because it must retrieve generated keys upon insert. If bulk insert optimization is important, consider a key generation strategy suited to the database and schema, such as sequence allocation where supported.

**Do not equate "100 entities in a chunk" with "one 100-entity SQL batch."** Session/transaction boundaries govern lifecycle and atomicity; JDBC batching governs how SQL commands are grouped. Database drivers, ID generation, statement types, and Hibernate settings all affect batching results.

### 5.5. Bulk Updates and StatelessSession

For large-scale updates, options go beyond iterating over entities and relying on dirty checking:

- **Bulk HQL/JPQL update/delete:** suited when many rows can be updated by a single conditional statement, such as updating status by expiration date. Bulk DML has different semantics than operating on managed entities; pay attention to consistency of any active persistence context.
- **Scrollable results / streaming reads:** useful when processing many rows without holding the full result set in memory; manage transaction duration, fetch size, and cursor resources.
- **`StatelessSession`:** Hibernate provides a distinct API bypassing stateful Session persistence contexts and features like automatic dirty checking. Suitable for certain controlled bulk operations; not a drop-in replacement for `Session` across all workflows, especially where cascading, identity maps, or lifecycle events are needed.

Choosing an API must derive from **update requirements, consistency, record counts, and recoverability**, not merely data size.

## 6. Comparing the Three Session Scopes

| Criterion | Per Request | Per Transaction | Per Batch/Job |
|---|---|---|---|
| Starting point | When request enters application | When business unit/transaction starts | When chunk or job starts |
| Ending point | When request handling finishes | When transaction/business unit finishes | When chunk/job finishes |
| Typical scope | One HTTP request | One service operation | Import, export, migration, background job |
| Transactions per Session | May be one or multiple | Usually one | One transaction/job or one transaction per chunk |
| Main risks | Session living too long across web/view layers; uncontrolled lazy queries | Detached entities outside service; multi-step operations split across transactions | RAM growth, long transactions, partial failures and retries |
| Common solutions | DTOs/projections, closing Session per lifecycle | Transaction boundaries at service layer, load all needed data | Chunking, `flush()/clear()`, JDBC batching, checkpoints |
| Recommendation level | Choose intentionally based on web architecture | Clear default for most business services | Depends on atomicity needs and volume |

Key takeaway: **a request can contain one or multiple transactions; a job can split into multiple transactions; a Session can span multiple transactions, though that is not always advisable.** These are three distinct scoping axes.

## 7. Choosing Boundaries by Scenario

### Scenario A — API Reading Order Information

**Goal:** `GET /orders/{id}` returns order code, line items, and total amount.

Organization:

1. Controller calls the order-reading service.
2. Service opens a read transaction using the framework or Hibernate mechanism.
3. Load required associations with an appropriate fetch plan/projection.
4. Map to DTO while inside the Session scope.
5. Close Session/transaction; controller returns DTO.

This is a classic **Session-per-transaction** example. If the application uses OSIV, avoid letting the JSON serializer trigger unexpected SQL while walking the entity graph.

### Scenario B — Creating an Order and Writing Order Lines

**Goal:** either all order changes persist, or none commit.

Keep a single **business transaction** encompassing creating `Order`, creating `OrderLine`s, and updating related data if they must commit together. Splitting across multiple `Session`s and committing line by line can leave inconsistent partial data when a part fails.

### Scenario C — Importing 500,000 Records from CSV

**Goal:** handle large volume with recoverability after failures.

Typically requires:

- Reading input data via streaming/chunks.
- Opening a Session and transaction for each chunk.
- Recording checkpoints or processing identifiers for safe retries.
- Measuring commit latency, memory, database locks, and throughput to tune chunk/batch sizes.

If atomicity across all 500,000 records is strictly mandatory, transaction design, staging tables, or state-transition workflows must be evaluated separately; per-chunk commits do not provide job-wide atomicity.

## 8. Managed, Detached, and Lazy Entities Across Scopes

Suppose `Order` has a lazily loaded `lines` association.

```java
Order detachedOrder;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        detachedOrder = session.find(Order.class, orderId);
        tx.commit();
    } catch (RuntimeException e) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw e;
    }
}

// Session is closed. If lines was not initialized,
// accessing it below may throw LazyInitializationException:
int count = detachedOrder.getLines().size();
```

Safer approaches are loading the association within the transaction or querying DTO data directly:

```java
public OrderSummary findSummary(long orderId) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            Order order = session.createQuery(
                "select distinct o from Order o " +
                "left join fetch o.lines " +
                "where o.id = :id",
                Order.class
            ).setParameter("id", orderId)
             .getSingleResult();

            OrderSummary dto = new OrderSummary(
                order.getId(),
                order.getLines().size()
            );

            tx.commit();
            return dto;
        } catch (RuntimeException e) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw e;
        }
    }
}
```

The example assumes `Order` and `OrderSummary` are properly defined; `Order.lines` is a mapped collection association. In real queries, consider collection join fetch count, pagination, and result set size. The main point is preparing needed data **before the Session closes**.

### Do Not Extend the Session Just to Avoid Lazy Errors

When hitting `LazyInitializationException`, do not default to stretching the Session into every application layer. First determine **which fields the business output needs** and load them in an appropriate transaction. Stretching the Session solves immediate lazy access but can hide N+1 queries and blur database communication boundaries.

## 9. Resource Management, Errors, and Consistency

### Always Close Session via try-with-resources

`Session` implements `AutoCloseable`; using `try (Session session = ...)` closes the Session even when exceptions occur. When code runs under a framework managing sessions/transactions, follow the framework's lifecycle rather than manually closing a Session owned by the framework.

### Always Handle Commit and Rollback Explicitly

After an SQL/Hibernate error in a transaction, normally **roll back and discard the current Session**. Do not attempt to "recover and continue normally" on a Session whose state is no longer reliable after a persistence exception. Propagate the error so callers can retry at a new transaction boundary when safe.

### Be Careful with Long Transactions

Long transactions can hold locks, grow transaction logs/WAL, retain database resources longer, and increase conflict risk. Closing a Session does not substitute for deliberate commit/rollback. Conversely, calling `flush()` alone does not end a transaction.

### Keep Unnecessary Wait Operations Out of Transactions

Calling external HTTP services, waiting on users, processing huge files, or generating slow reports can needlessly prolong transactions. Design boundaries to enclose only steps requiring database consistency, and coordinate changes involving external systems (e.g., outbox, saga) when genuinely needed.

### Control Retries for Batches

With per-chunk commits, earlier chunks may have succeeded before a later chunk threw an error. When re-running, prevent duplicates via business keys/unique constraints, upserts, or proper checkpoint tables. Never blindly retry an entire job without knowing which chunks already committed.

## 10. Common Misconceptions

**"Every request must have strictly one transaction."**  
No. A request may be read-only or span multiple business operations. Transactions must be determined by required consistency. A request can have one transaction, several transactions, or no database access at all.

**"Once committed, the Session closes automatically."**  
No. `commit()` terminates the transaction; closing the Session is a separate action/lifecycle. In `try-with-resources`, the Session closes upon exiting the block. Some frameworks orchestrate this for you.

**"Closing the Session loses committed data."**  
No. Commit decides database persistence; closing the Session releases the persistence context and associated resources. Java entities still exist as detached objects, though no longer managed by the old Session.

**"Flush is the same as commit."**  
No. Flush sends pending operations to the database within the transaction; commit confirms the transaction. Flushing and then rolling back still aborts those changes.

**"Batch size equals the number of entities in the Session."**  
No. JDBC batch size, chunk size, managed entity count, and transaction size are distinct variables. Each impacts performance and consistency differently.

**"Session is thread-safe because SessionFactory is thread-safe."**  
No. `SessionFactory` is shared across threads, whereas `Session` is stateful and must be used within clear processing boundaries.

**"To stop JSON serializers from hitting lazy errors, always enable OSIV."**  
OSIV is a strategy, not a requirement. Loading data and mapping DTOs inside transactions generally makes queries visible and keeps API responses well controlled.

## 11. Quick Decision Guide

```mermaid
flowchart TD
    A{"What is the unit of processing?"}
    A -->|HTTP request| B{"Does the transaction end with the request?"}
    B -->|Yes, one short operation| C["Can use one Session for the request/transaction"]
    B -->|No, multiple steps or long view| D["Prefer Session per business unit"]
    A -->|Service/command| D
    A -->|Batch job| E{"Need job-wide atomicity?"}
    E -->|Yes| F["Consider one transaction + flush/clear or staging approach"]
    E -->|No| G["Split chunks: one Session and transaction per chunk"]
    C --> H["Close Session when defined scope completes"]
    D --> H
    F --> H
    G --> H
```

To make a grounded choice, answer these questions:

1. **Which business operations must commit/roll back together?** This defines the transaction.
2. **How long must entities remain managed?** This defines the Session.
3. **Is any lazy data needed after the transaction?** If so, define a fetch plan and convert to DTOs at the right time.
4. **Will data volume cause the persistence context to bloat?** If so, use chunks, flush/clear, or appropriate bulk APIs.
5. **When an operation fails, what is allowed to remain persisted?** The answer distinguishes job-wide transactions from per-chunk transactions.

## 12. Summary of Technical Principles

- **Session-per-request** aligns Session lifecycle with HTTP request lifecycle; convenient for web layers, but requires managing side effects of lazy queries and Session lifetime.
- **Session-per-transaction** binds Session to the unit of work needing commit/rollback; ideal for controlling business transactions, resources, and service return values.
- **Session-per-batch** scopes Session/transaction per chunk or whole job; requires actively managing the persistence context via `flush()/clear()`, optimizing JDBC batching, and planning recovery.

In standard Hibernate ORM applications, **start from business and transaction boundaries**, then choose a Session scope short enough to accomplish the work. For batches, factor memory limits, transaction size, and partial-failure handling into that decision.

### References

- [Hibernate ORM — User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html)
- [Hibernate ORM — Transactions and concurrency](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#transactions)
- [Hibernate ORM — Batching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#batch)
- [Hibernate ORM — Session Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/Session.html)
