# Context Boundaries in Batch Processing and Multi-Transaction Workflows

## 1. The Problem: Processing 100,000 Records Is Not Like Processing One Entity

In a Java application using Jakarta Persistence (JPA) and Hibernate ORM, a single CRUD operation is usually straightforward:

~~~java
@Transactional
public void renameProduct(Long id, String newName) {
    Product product = entityManager.find(Product.class, id);
    product.rename(newName);
}
~~~

Within a valid transaction, `Product` is managed by the **persistence context**; Hibernate tracks changes and synchronizes them to the database at flush time. However, when scaling from one record to hundreds of thousands of records, two questions become much more critical:

1. **How long should a persistence context live and how many entities should it hold?**
2. **Should the transaction span the entire dataset or only a small slice (chunk)?**

Suppose we need to import 100,000 products from a CSV file. The intuitive implementation:

~~~java
@Transactional
public void importAll(List<ProductInput> inputs) {
    for (ProductInput input : inputs) {
        entityManager.persist(new Product(
            input.sku(),
            input.name(),
            input.price()
        ));
    }
}
~~~

can run into several issues:

- The persistence context accumulates large numbers of managed entities, snapshots, collections, and pending actions, driving up memory consumption.
- Long transactions hold locks longer, increase log/undo volume, tie up connections, and make rollbacks expensive.
- A single bad record near the end can force all 100,000 records to roll back.
- Flush may push a huge volume of SQL through JDBC in a short burst.
- If the import runs across multiple threads or nodes, contention and duplicate handling become complex.
- Queries reading the same table being written may encounter changing data, stale entities, or pagination skipping records.

To solve this, you must clearly separate **persistence context**, **transaction**, **flush**, **clear**, **commit**, and **business unit-of-work boundaries**.

This lesson covers patterns used in Java SE and Spring, from a single transaction with periodic flush/clear to multiple small transactions with dedicated contexts, and expands to pagination, bulk DML, retries, idempotency, and concurrency.

> **API Scope:** Examples use `jakarta.persistence.*`, modern Hibernate ORM, and—where `@Transactional`/`TransactionTemplate` appear—Spring Framework. Certain batching, streaming, `StatelessSession`, flush mode, and provider-specific mechanisms depend on Hibernate version, dialect, and JDBC driver. SQL snippets are illustrative; always verify against your actual schema during implementation.

## 2. Persistence Context and Transaction Are Two Different Concepts

### 2.1. The Persistence Context Manages Objects

A **persistence context** is the set of entity instances managed by the JPA provider under a persistence identity. Hibernate `Session` is the native API tied to this mechanism; `EntityManager` is the Jakarta Persistence API.

Within one context, if the same entity type and ID are loaded multiple times, the provider maintains the same corresponding managed entity instance:

~~~java
Product a = entityManager.find(Product.class, 42L);
Product b = entityManager.find(Product.class, 42L);

System.out.println(a == b); // true in the same persistence context
~~~

The persistence context provides:

- Identity map: one managed instance per entity identity within the context.
- Dirty checking: detecting changes to persistent state.
- Managing pending insert/update/delete operations and syncing at flush.
- Lazy loading while the session/context remains valid.
- Cascades, lifecycle callbacks, and other JPA semantics.

The **first-level cache** is the entity-management portion of the persistence context itself. It is not the second-level cache shared across sessions.

A context holding tens of thousands of managed entities can consume significant memory, especially when entities have collections, snapshots, or related graphs. Even after SQL is sent via `flush()`, those entities **are not automatically removed from the context**.

### 2.2. Transactions Manage Atomicity of Changes

A **transaction** is the boundary of database operations that succeed or roll back together according to the database's consistency/isolation policy.

~~~text
Transaction A:
    INSERT product 1
    INSERT product 2
    INSERT product 3
    COMMIT   -> all 3 confirmed

Transaction B:
    INSERT product 4
    INSERT product 5
    ROLLBACK -> B's changes are not committed
~~~

Transactions govern commit, rollback, isolation, and database locks; they do not themselves dictate how many entities are held in the first-level cache.

An application-managed `EntityManager` can stay open across multiple transactions in Java SE. Conversely, in many Spring/Jakarta EE configurations, the persistence context is transaction-scoped. Therefore, **do not assume context and transaction always share the exact same lifecycle**.

### 2.3. Diagram of the Two Boundaries

~~~text
MODEL 1: One context + one long transaction

EntityManager / Persistence Context
+-------------------------------------------------------+
| Transaction ----------------------------------------  |
|   record 1 ... record 100000                          |
|   multiple flush/clear calls if present               |
|   one commit                                          |
+-------------------------------------------------------+


MODEL 2: Multiple transactions, one context per transaction

Chunk 1    [EntityManager A] [Transaction A] COMMIT
Chunk 2    [EntityManager B] [Transaction B] COMMIT
Chunk 3    [EntityManager C] [Transaction C] ROLLBACK
Chunk 4    [EntityManager D] [Transaction D] ... per policy
~~~

In Model 2, the commits of chunks 1 and 2 **are not rolled back** when chunk 3 fails. This is an important change in **business semantics**, not merely a performance optimization.

### 2.4. Flush Differs from Commit; Clear Differs from Rollback

| Operation | Main Effect | Not Equivalent To |
|---|---|---|
| `persist(entity)` | Moves new entity to managed state, requests saving per lifecycle | Committed INSERT |
| `flush()` | Synchronizes pending context SQL down to database within transaction | Commit |
| `clear()` | Removes all managed instances from context; unflushed edits may be dropped | Rollback |
| `detach(entity)` | Removes one instance from context | Deleting DB row |
| `commit()` | Confirms transaction succeeded | Auto-releasing all entities from an open context |
| `rollback()` | Discards uncommitted transaction changes | Reverting Java setter mutations |
| `close()` | Closes application-managed EntityManager, releases context | Committing transaction |
| `merge(detached)` | Copies state into managed instance and returns that instance | Turning input object itself into managed |

Calling `flush(); clear();` periodically only controls how many entities stay in memory and when SQL is sent; it **does not split one large transaction into multiple small transactions**.

## 3. Domain and Input Data Example for Batching

Suppose a system needs to import a product catalog. A minimal entity:

~~~java
package example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "product_seq")
    @jakarta.persistence.SequenceGenerator(
        name = "product_seq",
        sequenceName = "product_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "display_name", nullable = false, length = 160)
    private String displayName;

    @Column(name = "price", nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Version
    private long version;

    protected Product() {}

    public Product(String sku, String displayName, BigDecimal price) {
        this.sku = sku;
        this.displayName = displayName;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getDisplayName() { return displayName; }
    public BigDecimal getPrice() { return price; }

    public void changePrice(BigDecimal newPrice) {
        this.price = newPrice;
    }
}
~~~

An illustrative PostgreSQL table:

~~~sql
CREATE SEQUENCE product_id_seq START WITH 1 INCREMENT BY 50;

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    display_name VARCHAR(160) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    version BIGINT NOT NULL
);
~~~

Depending on Hibernate config, sequence allocation, and generators, exact DDL may differ; this example only conveys intent. When schema is managed via Flyway/Liquibase, DDL/migrations must match actual mappings and generators.

Input data is represented by a non-entity DTO:

~~~java
public record ProductInput(
    String sku,
    String name,
    BigDecimal price
) {}
~~~

Separating input DTOs from entities prevents parsers/readers from accidentally creating large numbers of managed entities. DTOs still consume memory if an entire file is loaded into a `List`; for very large files, read via streams or pages/chunks rather than holding the whole file.

## 4. Strategy A: One Transaction, Periodic Flush and Clear

One improvement over a naive persist loop is bounding managed entities via flush/clear every fixed number of records:

~~~java
public void importAtomically(
        EntityManagerFactory emf,
        Iterable<ProductInput> inputs) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    int processed = 0;
    int contextBatchSize = 100;

    try {
        tx.begin();

        for (ProductInput input : inputs) {
            Product entity = new Product(
                input.sku(), input.name(), input.price()
            );
            em.persist(entity);

            processed++;
            if (processed % contextBatchSize == 0) {
                em.flush();
                em.clear();
            }
        }

        em.flush();  // Synchronize remaining batch.
        tx.commit(); // Single commit for entire import.
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

Example imports use `jakarta.persistence.EntityManager`, `EntityManagerFactory`, and `EntityTransaction`.

### 4.1. What Improves?

After every group of 100 entities, `flush()` sends pending operations and `clear()` detaches managed instances, preventing the persistence context from holding all 100,000 entities. This reduces memory pressure in simple import loops.

However, a single transaction still spans start to finish. If record 99,999 hits a unique constraint error and the transaction rolls back, **all earlier flushed INSERTs are also rolled back**, as long as they ran in the same database transaction.

### 4.2. What Does Not Improve?

- The transaction can still be very long.
- DB locks and resources may stay held for a long time.
- Full rollback remains costly.
- No commit checkpoints exist to resume per chunk.
- Results do not support **partial success**.
- SQL INSERTs may require separate batching optimization rather than gaining throughput from periodic `flush` alone.

Choose this approach when business rules genuinely demand **all-or-nothing atomicity for the whole import**, record counts and transaction duration remain acceptable, and mid-run commit checkpoints are unnecessary.

### 4.3. Why Flush Before Clear?

~~~java
em.persist(product);
em.clear(); // Not a substitute for flush.
~~~

`clear` removes entities from the context and can discard unsynchronized changes, so you should not expect a subsequent `commit` to save everything. To shrink the context while keeping transaction work, execute `flush` cleanly **before** `clear`, then continue with fresh operations.

**Flush still does not commit.** If an exception and rollback occur after flush, data already sent to the DB but uncommitted must roll back with the transaction.

### 4.4. Lifecycle Callback and Reference Details

After `em.clear()`, all earlier entities become **detached**. If code holds onto a reference and edits it:

~~~java
Product p = new Product("SKU-1", "A", new BigDecimal("10.00"));
em.persist(p);
em.flush();
em.clear();

p.changePrice(new BigDecimal("12.00"));
// p is detached; this change is not auto-saved onward.
~~~

If you must keep modifying `p`, fetch a new managed instance via `find`/query or consider `merge`. With `merge`, the returned instance is the managed copy; the input object does not become managed itself.

When loops involve parent–child relationships, do not accidentally clear the context right after persisting a parent and then keep operating as if the parent were still managed. Align chunk boundaries with **an aggregate unit that can complete independently**, rather than slicing across an unsynchronized graph.

## 5. JDBC Batching Is Not Transaction Batching

The term "batch" can refer to at least three things:

1. **Context chunk size:** after how many entities to `flush/clear`.
2. **JDBC batch size:** how many compatible SQL statements Hibernate/driver groups in one send.
3. **Transaction chunk size:** how many records share one commit/rollback.

They are **not a single parameter**.

Common Hibernate configuration example:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

Effects to understand:

- `hibernate.jdbc.batch_size` enables Hibernate JDBC batching when statements and mappings allow.
- `order_inserts` and `order_updates` can group similarly shaped SQL statements to boost batching opportunities, though sorting carries overhead and requires checking application semantics.
- Batching eligibility also depends on driver, ID generator, dialect, entity type interleaving, and SQL statement shape.
- ID strategies like `GenerationType.IDENTITY` commonly restrict INSERT batching in Hibernate because the ID may need to be assigned immediately by the DB.

For instance, `@GeneratedValue(strategy = GenerationType.SEQUENCE)` combined with suitable sequence allocation generally supports batch inserts better on sequence-capable databases, though it does not guarantee every insert always batches cleanly in groups of 50.

### 5.1. The Three Sizes Can Differ

~~~text
10,000-row file
  |
  +-- transaction chunk: 1,000 rows / commit
        |
        +-- context flush/clear: 100 rows
              |
              +-- JDBC batch: 50 statements
~~~

Inside a 1,000-row transaction, there can be 10 flush/clear cycles and multiple JDBC batches within them. **The transaction still has one commit for 1,000 rows.**

Values 50/100/1000 are illustrative only. Pick sizes based on memory, entity graph complexity, timeouts, DB latency, lock contention, constraints, throughput, error/retry model, and business requirements. There is no universal "best batch size" for every system.

### 5.2. Why Can Increasing Batch Size Indefinitely Backfire?

Overly large batches can:

- Reduce round trips while increasing resource hold times.
- Increase pending SQL volume and memory footprint.
- Increase the number of records needing retry after failure.
- Strain transaction logs, indexes, and constraint checking.
- Make per-record error handling harder.

Measure **context size**, **JDBC batch size**, and **transaction size** separately in operations. Fewer round trips may not offset long-transaction and massive-retry costs.

## 6. Strategy B: Dedicated Transaction and Persistence Context per Chunk

When business rules allow **part of the data to commit even if a later part fails**, process each chunk in an independent transaction. A fresh context per chunk bounds managed entity counts, shortens database connection/lock hold times, and simplifies checkpoint/retry tracking.

~~~text
Input file / Work queue
         |
         v
    Split into chunks
         |
         +--> Chunk 1: context A, transaction A --> COMMIT
         +--> Chunk 2: context B, transaction B --> COMMIT
         +--> Chunk 3: context C, transaction C --> ROLLBACK
         +--> Chunk 4: not run yet or continues per policy

Chunk 3 rollback DOES NOT undo committed results of chunks 1, 2.
~~~

This is a change in **business semantics**, not just a performance tuning tweak. If the entire import must be all-or-nothing, you cannot use independent transactions and expect rolling back the last transaction to erase earlier committed chunks.

### 6.1. Java SE: One `EntityManager` per Chunk

Code using `RESOURCE_LOCAL` should explicitly begin transactions, commit/roll back, and close the EntityManager:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import java.util.List;

public final class ProductChunkWriter {
    private final EntityManagerFactory emf;

    public ProductChunkWriter(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public void writeChunk(List<ProductInput> rows) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            for (ProductInput row : rows) {
                em.persist(new Product(
                    row.sku(),
                    row.name(),
                    row.price()
                ));
            }

            em.flush();  // Chunk SQL; can catch errors before commit.
            tx.commit(); // Commits only this chunk.
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

In production, also handle errors during rollback/close, log failures, and record job status. Main takeaway of the example: **each chunk gets a fresh persistence context and a fresh transaction**. When a chunk fails with `PersistenceException`, do not keep using the broken context/transaction to write later rows.

### 6.2. Coordinating Data via an `Iterator`

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public final class ProductImportRunner {
    private final ProductChunkWriter writer;

    public ProductImportRunner(ProductChunkWriter writer) {
        this.writer = writer;
    }

    public void run(Iterator<ProductInput> source, int chunkSize) {
        if (chunkSize <= 0) {
            throw new IllegalArgumentException("chunkSize must be positive");
        }

        List<ProductInput> chunk = new ArrayList<>(chunkSize);

        while (source.hasNext()) {
            chunk.add(source.next());

            if (chunk.size() == chunkSize) {
                writer.writeChunk(List.copyOf(chunk));
                chunk.clear();
            }
        }

        if (!chunk.isEmpty()) {
            writer.writeChunk(List.copyOf(chunk));
        }
    }
}
~~~

With an `Iterator` backed by a file reader, you can import without holding all 100,000 rows in RAM; remember to close the reader resource where it is owned. If chunk 3 fails, the loop stops while previously committed chunks remain intact. You can choose retry, skip, or fail-fast; define this explicitly in the job design.

### 6.3. Transaction Chunk Size Differs from Context Flush Size

Suppose 10,000 rows, each chunk holding 500 rows:

~~~text
Chunk 1: records 1..500      -> COMMIT
Chunk 2: records 501..1000   -> COMMIT
...
Chunk 20: records 9501..10000 -> COMMIT
~~~

Each transaction manages at most 500 new entities in the simple example. If chunk 7 fails, the prior 6 chunks stay committed. Inside each 500-row chunk, you can optionally call `flush(); clear();` every 100 rows, yet that **does not split the chunk into 5 transactions**.

When chunks are already relatively small and the EntityManager closes right after commit, `clear()` inside each chunk is usually unnecessary. Explicit `flush()` before commit helps surface errors inside the method, though it is not strictly required on every transaction since commit normally syncs pending changes.

### 6.4. Why Not Keep One `EntityManager` Open Across Many Transactions?

An application-managed EntityManager can survive across transactions, yet in long batches reusing a single context increases risk of:

- Managed entities from old chunks remaining unreleased, accumulating memory.
- First-level cache holding stale data after another system updates the DB.
- An entity modified unintentionally in an earlier transaction flushing in a later transaction.
- Difficulty tracing which context/transaction owns an object during debugging.
- Rollbacks and exceptions rendering the context unsafe to continue using.

Hence, **a dedicated EntityManager per chunk transaction** is usually the simplest and easiest-to-observe choice.

## 7. Spring: Transaction-Scoped Context, `REQUIRES_NEW`, and Self-Invocation

In Spring with Hibernate/JPA, a bean can have transactions managed via `@Transactional`.

### 7.1. Extracting the Writer into a Separate Bean

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;

@Service
public class ProductChunkService {
    @PersistenceContext
    private EntityManager em;

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeChunk(List<ProductInput> rows) {
        for (ProductInput row : rows) {
            em.persist(new Product(
                row.sku(),
                row.name(),
                row.price()
            ));
        }

        em.flush();
        // Actual commit is managed by the Spring transaction manager.
    }
}
~~~

Orchestrator calling through the bean proxy:

~~~java
import org.springframework.stereotype.Service;
import java.util.List;

@Service
public class ProductImportService {
    private final ProductChunkService writer;

    public ProductImportService(ProductChunkService writer) {
        this.writer = writer;
    }

    public void importChunks(List<List<ProductInput>> chunks) {
        // No @Transactional on the outer orchestration method.
        for (List<ProductInput> chunk : chunks) {
            writer.writeChunk(chunk);
        }
    }
}
~~~

`List<List<ProductInput>>` merely illustrates coordination; for large datasets, read chunk by chunk from the source. `@PersistenceContext` typically injects an EntityManager proxy bound to transaction scope. `REQUIRES_NEW` starts a new transaction when invoked through the appropriate Spring proxy/interceptor. `em.flush()` does not itself commit.

If a chunk fails and throws a `RuntimeException`, Spring rolls back that method's transaction per default rules; checked exceptions require checking `rollbackFor` settings. Do not swallow exceptions and report success.

### 7.2. Self-Invocation Trap

~~~java
@Service
public class BrokenImporter {
    public void importAll(List<ProductInput> rows) {
        this.writeChunk(rows); // Direct call on the same instance.
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeChunk(List<ProductInput> rows) {
        // ...
    }
}
~~~

In standard Spring proxy-based transaction management, `this.writeChunk(...)` **bypasses the proxy**, so `@Transactional` may not open a transaction as the developer expects. Place the writer in a separate bean and invoke through the Spring-managed bean, or use `TransactionTemplate` to demarcate transactions explicitly via callbacks.

### 7.3. `REQUIRES_NEW` Does Not Slice an Outer Transaction into Small Parts

If the caller already has transaction A:

~~~text
Transaction A (caller)  ---- suspend ------------> resume
                                 |
                                 v
                          Transaction B (chunk)
                               COMMIT
~~~

Transaction B can commit even if A rolls back later. Suspending A can also hold a connection/locks open while B acquires a second connection, increasing connection pool pressure. If the goal is purely one transaction per chunk, typically **do not open an outer transaction** in the orchestrator.

### 7.4. `TransactionTemplate`

`TransactionTemplate` controls boundaries without relying on proxy self-invocation rules:

~~~java
import org.springframework.transaction.support.TransactionTemplate;
import java.util.List;

public class TemplateChunkWriter {
    private final TransactionTemplate txTemplate;
    private final EntityManager em; // Injected transaction-scoped proxy.

    public TemplateChunkWriter(
            TransactionTemplate txTemplate,
            EntityManager em) {
        this.txTemplate = txTemplate;
        this.em = em;
    }

    public void writeChunk(List<ProductInput> rows) {
        txTemplate.executeWithoutResult(status -> {
            for (ProductInput row : rows) {
                em.persist(new Product(
                    row.sku(), row.name(), row.price()
                ));
            }
            em.flush();
        });
    }
}
~~~

This snippet assumes the template is configured with the application's transaction manager. If an outer transaction exists, default propagation may join it; to force a new transaction, configure appropriate propagation on the template. When using Spring Data JPA, repositories can be called inside the transaction callback, keeping in mind repository save/flush is not commit.

### 7.5. Entities from Chunk A Do Not Stay Managed in Chunk B

A `Product` created in transaction A and retained as a Java reference becomes detached relative to transaction B's persistence context. To modify it in B, use `find` or a query by ID to fetch the current managed entity, or `merge` intentionally and continue working with **the managed instance returned by merge**. Do not assume an object having an ID means it is still managed.

## 8. Transaction Units Must Match Business Invariants

Suppose a goods receipt has a header and three lines:

~~~text
InventoryReceipt R-100
  |
  +-- Line 1: +10 SKU A
  +-- Line 2: +12 SKU B
  +-- Line 3: +5  SKU C
~~~

splitting the transaction between line 1 and line 2 could commit a half-finished receipt even though every transaction committed cleanly. Here technical chunk size clashes with the **domain consistency boundary**.

Design options:

- One receipt is one transaction unit, even if line counts vary.
- Use `DRAFT`/`IN_PROGRESS` status, import across multiple transactions, and publish once complete.
- Import into staging tables, then validate and activate data in a controlled transaction.
- Across multiple services/DBs, use outbox, saga, or coordinated workflows rather than relying solely on JPA transactions.

**Chunk size is a technical choice; transaction boundary is a data-consistency decision.** They align only when each chunk can genuinely commit independently.

Questions to answer when using multiple commits:

- Are committed chunks immediately visible to users?
- If the job fails halfway, can the already-imported portion remain usable?
- Are checkpoint/resume and partial-success reporting needed?
- Should one bad record fail the whole chunk or be skipped?
- Are multiple workers allowed to process the same record?
- If processing order matters, how is ordered committing enforced?

None of these questions can be answered by `flush` or `clear` alone.

## 9. Checkpoints, Retries, and Idempotency Across Transactions

A batch job spanning multiple transactions must know which chunks committed, which remain unprocessed, and which have an uncertain status.

Suppose this timeline:

~~~text
09:00:01  Chunk 17 COMMIT succeeds.
09:00:02  Process crashes before writing "chunk 17 done".
09:00:10  New worker resumes from checkpoint chunk 16.
09:00:11  Chunk 17 is reprocessed.
~~~

If each import auto-generates a new ID with no business constraints, retrying can insert duplicate data. Hence **idempotency** is essential: re-running the same task must not produce unintended side effects.

### 9.1. Business Keys and `UNIQUE` Constraints

`Product.sku` can serve as a business key. The database should have an actual unique constraint:

~~~sql
ALTER TABLE products
ADD CONSTRAINT uk_products_sku UNIQUE (sku);
~~~

This constraint prevents two rows with the same SKU. Yet a retry hitting a duplicate error is not automatically treated as success. The application must decide:

- If the existing row matches intended content identically: skip and mark processed?
- If the existing row differs: overwrite, reject, or create a revision?
- If SKU belongs to a tenant: should uniqueness be `(tenant_id, sku)` instead of SKU alone?
- If data uses soft deletes: should the unique index cover only active rows?

A `SELECT` checking "no SKU exists yet" before `INSERT` does not prevent race conditions when two workers check concurrently. You need DB constraints and violation handling. Database-specific upserts such as PostgreSQL `ON CONFLICT` can help, though note native SQL/bulk DML has different semantics from JPA entity lifecycles.

### 9.2. Storing Checkpoints and Data in the Same Transaction

Example chunk-tracking table:

~~~sql
CREATE TABLE import_chunks (
    job_id VARCHAR(64) NOT NULL,
    chunk_number BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    processed_count INTEGER NOT NULL,
    PRIMARY KEY (job_id, chunk_number)
);
~~~

When sharing the same database and transaction, processing a chunk can write the products and update the chunk's `COMPLETED` status **before the same commit**. Progress and data then succeed or roll back together.

Avoid writing data in transaction A and recording the checkpoint in a separate transaction B while ignoring the crash window between commits. When architecture forces two separate systems, use reconciliation, outbox, or an appropriate protocol.

Checkpoints are meaningful only when the input source is deterministically addressable. Reading files may require file ID/hash and byte/line offset; reading DBs may require a cutoff ID, versioned query, and job config. If source data shifts between runs, "resume at line 5000" may no longer map to the same work.

### 9.3. Commit Failures Can Be Ambiguous

If connection drops right at COMMIT: the application may not know whether the database committed or not. A network exception is insufficient to conclude "definitely not saved". Blindly retrying in that case can duplicate effects.

A job model might distinguish:

- `COMPLETED`: data and checkpoint confirmed.
- `FAILED`: rollback/non-executable failure confirmed.
- `UNKNOWN`: commit outcome unclear; query to reconcile before retrying.
- `RETRYING`: controlled retry using an idempotency key.

These status names are application design, not mandatory Hibernate enums.

### 9.4. Retries Must Use a Fresh Transaction and Context

Dangerous handling pattern:

~~~java
try {
    em.persist(productA);
    em.flush();
} catch (PersistenceException ex) {
    // Do not swallow the error and keep using the failed transaction.
    em.persist(productB);
}
~~~

After a constraint violation or SQL error, the transaction may be marked rollback-only or considered aborted by the database. Nor should the Hibernate persistence context after an error be assumed in sync with the database.

Reliable approach:

1. Roll back the failed transaction, if still active and roll-backable.
2. Close/discard the chunk's EntityManager.
3. Classify the failure: transient, business conflict, malformed data, infrastructure failure.
4. If retried, create a **new transaction and persistence context**; do not reuse the broken context.
5. Apply bounded retries with appropriate backoff, preserving idempotency.
6. Record job progress/errors at an appropriate transaction boundary.

A deadlock is a candidate for retry after rollback; a malformed ISBN/SKU will not be fixed by retrying the exact same payload.

### 9.5. Isolating Bad Records Within a Chunk

A 500-row chunk has just one row violating `UNIQUE`. Once the DB rejects an operation in a transaction, you cannot portably ignore that row and continue inside the same transaction.

Options include:

- Roll back the whole chunk and require fixing the input data.
- Roll back and bisect into smaller chunks to pinpoint the bad row.
- Pre-validate to catch predictable errors while keeping DB constraints against concurrency.
- When row-level partial success is allowed, use smaller transactions for problematic rows within resource bounds.
- Use Spring Batch skip/retry features where appropriate, understanding reader/writer transaction semantics.

Direct JDBC savepoints exist in some databases, yet do not assume retaining a Hibernate persistence context and state after an error with partial savepoint rollbacks is safe across all versions/providers.

## 10. Reading Data in Batches Without Bloating the Context

Batching is not only about INSERTs. A task often **reads existing entities, mutates them, and writes them back**. Loading 200,000 managed entities into a single persistence context can spike memory even when editing just one simple field.

### 10.1. Avoid Loading Everything with `findAll`

Risky pattern:

~~~java
List<Product> products = em.createQuery(
    "select p from Product p",
    Product.class
).getResultList();

for (Product p : products) {
    p.changePrice(calculatePrice(p));
}
~~~

Depending on table size, the query can load hundreds of thousands of entities and keep them in the first-level cache. Even with `hibernate.jdbc.batch_size` set, that affects only eligible JDBC statements and **does not shrink the Java list**.

### 10.2. `OFFSET` Pagination: Easy to Understand, Risky at Scale

~~~java
List<Product> page = em.createQuery(
        "select p from Product p order by p.id",
        Product.class)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

If the source never changes during the job, OFFSET pagination can work for moderate datasets. However:

- Large OFFSETs can perform poorly depending on database and execution plan.
- Concurrent inserts/deletes in the traversed set shift pages.
- If the read filter depends on a column being updated, rows can be skipped or processed twice.
- A long transaction reading many pages holds snapshots/locks longer.
- Ordering must be deterministic; queries without `order by` make no guarantee which page holds which records.

### 10.3. Keyset Pagination by Ascending Key

A common strategy when reading by a stable ID:

~~~java
List<Long> ids = em.createQuery(
        "select p.id from Product p " +
        "where p.id > :lastId and p.id <= :cutoff " +
        "order by p.id",
        Long.class)
    .setParameter("lastId", lastId)
    .setParameter("cutoff", cutoffId)
    .setMaxResults(pageSize)
    .getResultList();
~~~

After each page, update `lastId` to the last selected ID and write the checkpoint if needed.

Suppose cutoff is determined at job start:

~~~java
Long cutoffId = em.createQuery(
    "select max(p.id) from Product p", Long.class
).getSingleResult();

if (cutoffId == null) {
    return; // Table is empty.
}
~~~

`cutoffId` bounds higher IDs inserted after the job begins. It is **not** a comprehensive transaction snapshot: rows with IDs below the cutoff can still appear late, be modified, deleted, or change filter eligibility depending on generators/concurrency. Guaranteeing a frozen source dataset requires extra consistency, staging/snapshot, or locking/claim strategies.

### 10.4. Read IDs/DTOs First, Write in a Separate Context

An easily managed pattern:

~~~text
Reader (read-only context / short transaction)
        |
        +-- SELECT id order by id, limit 500
        |
        v
List<Long> IDs (not managed entities)
        |
        v
Writer (separate transaction & persistence context)
        |
        +-- appropriate find/getReference/update for each ID
        +-- flush
        +-- commit
        |
        v
Checkpoint last successfully processed ID
~~~

When the reader uses a DTO projection like `select new ...`, it allocates no managed instances for the DTOs themselves. This cuts first-level cache pressure compared to reading full entities and carrying them across transactions.

One caveat: **splitting read and write transactions creates a window where data can change**. The writer must revalidate business preconditions or use optimistic locking/claims so it does not process records whose state changed unexpectedly.

### 10.5. Avoid Passing Detached Entities Across Chunks

Dangerous example:

~~~java
// Reader in transaction A:
List<Product> list = emA.createQuery(
    "select p from Product p", Product.class
).getResultList();
emA.close();

// Writer in transaction B:
for (Product p : list) {
    p.changePrice(...); // p is now detached.
}
~~~

Mutating `p` after the read context closed does not auto-UPDATE. You could `merge`, yet merging a large detached graph risks copying stale data, triggering cascades, and overwriting newer DB changes if uncontrolled.

It is usually clearer to pass **IDs + required payload** to the writer, then fetch managed entities inside the write transaction and modify just the permitted fields.

### 10.6. When Multiple Workers Read Data Concurrently

If two job instances select `status = 'PENDING'` with a plain query, both may grab the same rows. A work-claiming mechanism is needed:

- Status column `PENDING -> PROCESSING -> DONE` with conditional update.
- Optimistic locking via `@Version`.
- Database locking like `SELECT ... FOR UPDATE SKIP LOCKED` where DB supports it, with proper isolation and transactions.
- Work queues/message brokers with matching semantics and idempotent consumers.
- Partition keys splitting work into disjoint ranges.

`SKIP LOCKED` is database-specific and not portable JPQL across every DB. Verify exact driver, dialect, and row-level locking behavior; do not treat it as an "exactly once" promise for the whole job.

## 11. Streaming, Scrolling, and Context Lifetime

Hibernate and JPA offer streaming or cursor-scrolling result APIs, yet **streaming does not mean all data is automatically freed**.

Example:

~~~java
try (Stream<Product> stream = em.createQuery(
        "select p from Product p order by p.id",
        Product.class).getResultStream()) {

    stream.forEach(product -> process(product));
}
~~~

The snippet requires `java.util.stream.Stream`. Streaming/cursor behavior depends on Hibernate version and JDBC driver. Key points:

- Queries returning **entities** can make every fetched row managed, bloating the context even though the `ResultSet` is read row by row.
- Cursors/streams can keep a JDBC connection, transaction, or ResultSet open; close streams and contexts within proper scopes.
- Do not assume you can commit a transaction holding a cursor and validly continue iterating on every database.
- Calling `clear()` mid-stream detaches earlier entities; lazy relationships and inter-entity references can change behavior.
- Long-lived cursors are not always suited to multi-short-transaction jobs; keyset pagination/partitioned readers are often clearer.

Hibernate also has `scroll()` and `ScrollableResults` in specific versions. When using them, read the exact Javadoc on resource lifecycles, forward-only scrolling, flush/clear, and persistence context impact. Do not copy legacy Hibernate 5 scroll methods to Hibernate 6/7 without checking.

## 12. Bulk JPQL/SQL and Stale Context State

When raising prices by 10% across many products, you can choose:

**Entity-by-entity approach:**

~~~java
List<Product> products = em.createQuery(
    "select p from Product p where p.active = true",
    Product.class
).getResultList();

for (Product p : products) {
    p.changePrice(p.getPrice().multiply(new BigDecimal("1.10")));
}
~~~

This illustration assumes the real entity has an `active` field and corresponding methods. It exercises dirty checking, entity callbacks, and optimistic locking per standard mappings, yet loads many entities and can issue many SQL UPDATEs.

**Bulk JPQL DML approach:**

~~~java
int updated = em.createQuery(
        "update Product p " +
        "set p.price = p.price * :factor " +
        "where p.id <= :cutoff")
    .setParameter("factor", new BigDecimal("1.10"))
    .setParameter("cutoff", cutoffId)
    .executeUpdate();
~~~

Bulk DML acts directly on multiple rows without managing individual entities via dirty checking. It can be more efficient for simple updates, yet note carefully:

- `Product` instances already managed in the context **can continue holding old prices** in RAM.
- Entity lifecycle callbacks such as `@PreUpdate` do not run per entity as in normal managed-entity updates.
- Cascades and association lifecycles do not apply like an entity-processing loop.
- Optimistic versioning in bulk updates must be handled explicitly; bulk JPQL DML does not automatically provide full per-managed-entity version checks.
- `executeUpdate` generally requires an active transaction.
- Affected row counts and DB constraints must be monitored/evaluated per business rules.

### 12.1. Bulk Update Followed by `find` with Same ID in the Old Context

~~~java
Product p = em.find(Product.class, productId);
// p.price = 100

em.createQuery(
    "update Product p set p.price = 120 where p.id = :id"
).setParameter("id", productId).executeUpdate();

// p in context may still hold price = 100.
~~~

If you immediately call `em.find(Product.class, productId)` in the same context, Hibernate can return the old managed instance from the identity map rather than auto-refreshing after bulk DML. Handle stale context explicitly:

- Use a fresh transaction/context after bulk operations.
- Call `em.clear()` if no unflushed managed changes need preserving.
- Call `em.refresh(p)` when updating a specific instance and knowing local changes may be overwritten.

**Do not call `clear()` unconditionally** if the context still holds pending edits on other entities. You may need to flush before the bulk operation and close/clear the context afterward at an intentional boundary.

### 12.2. Native SQL Does Not Automatically Notify Contexts of All Changes

If a JDBC call or another system modifies the database outside Hibernate, the first-level cache of an open EntityManager does not auto-update. This further explains why holding a single context across multiple transactions is risky in jobs with frequently changing data.

On large tables, bulk DML can be the right choice when the requirement is purely a uniform SQL-expression update. Yet if update logic relies on domain methods, validation, cascades, or entity callbacks, carefully weigh the cost of bypassing entity-level processing.

## 13. Hibernate `StatelessSession`: When to Drop Persistence Context Overhead?

Hibernate provides a dedicated `StatelessSession` API for high-volume read/write tasks where full management mechanics of a standard `Session` are unnecessary.

### 13.1. Conceptual Differences

| Capability | `EntityManager` / stateful `Session` | Hibernate `StatelessSession` |
|---|---|---|
| First-level persistence context/identity map | Yes | None in the standard stateful sense |
| Automatic dirty checking | Yes | Does not operate via managed entity + dirty checking model |
| Flush/clear managed entities | Meaningful | Different semantics since no managed graph is held |
| Cascades from entity mappings | Applied per operation and mapping | Not automatically equivalent to stateful Session cascades |
| Lazy collections and proxies | Supported per mapping/context | Understand limits; do not rely on lazy graphs like stateful Session |
| Effect of setter mutations | Can flush if entity is managed | Explicit write operations required per API contract |
| Entity callbacks/interceptors | Per JPA/Hibernate mechanisms | Do not assume lifecycle events match stateful Session |
| Best suited for | Business CRUD, aggregates, dirty checking, relationships | Certain data-centric ETL/import/export with minimal graph needs |

`StatelessSession` is not a "make Hibernate faster while keeping all behavior intact" switch. It shifts responsibility for SQL and state onto the application. If business logic depends on cascading, dirty checking, lazy collections, or entity listeners, swapping in `StatelessSession` can break behavior.

### 13.2. When to Consider It?

A bulk data transformation job with these traits:

- Each record is relatively independent.
- Input data is already validated and normalized at the input layer.
- Deep object graph traversal is unnecessary.
- Per-entity JPA lifecycle callbacks are unnecessary.
- Code can explicitly invoke insert/update/delete.
- Schema and transaction boundaries are cleanly managed.

In such cases, `StatelessSession` can trim entity-state overhead. Still, viability depends on Hibernate version and `StatelessSession` JDBC batching behavior in that version; do not assume batch inserts work identically to stateful Sessions with the same config.

### 13.3. Conceptual Pattern, Not Drop-In Code

~~~text
Per chunk:
    open StatelessSession
    begin transaction
    for each record in chunk:
        map Input -> suitable entity/value
        invoke explicit write operation (insert/update)
    commit chunk
    close StatelessSession

On exception:
    rollback
    close session
    retry with fresh context/session per idempotency
~~~

When writing real code, use the API of your exact Hibernate version to open the session, begin transactions, write, and handle exceptions. Several Hibernate 6.x/7.x APIs—especially around native sessions, mutations, and batching—differ in signatures and behavior. Read Javadoc for your version instead of converting a `Session` snippet to `StatelessSession` just by renaming types.

### 13.4. Can Plain JDBC Still Be Used?

Yes. For simple SQL, database-specific upserts, COPY/bulk-loaders, or massive set-based operations, `JdbcTemplate` or plain JDBC can outperform an entity loop. In return, the application owns SQL mapping, transactions, driver quirks, constraints, and error handling.

Selection rule:

- Need dirty checking/cascades/entity logic: start with stateful EntityManager.
- Need independent per-record imports while keeping Hibernate mappings: consider `StatelessSession` with clear awareness of its limits.
- Need bulk SQL, upserts, or DB-specific features: consider JDBC or native SQL.
- Need jobs with checkpoints, retries, skips, and restarts: consider an orchestration-level batch framework, not just swapping persistence APIs.

## 14. Spring Batch and Chunk Transaction Boundaries

If the application runs scheduled, fault-tolerant jobs needing restartability, configurable skips, and retries, Spring Batch is a more specialized choice than hand-rolling all orchestration mechanics.

Conceptually:

~~~text
Job
  |
  +-- Step
       |
       +-- ItemReader    (read)
       +-- ItemProcessor (transform/validate)
       +-- ItemWriter    (write)
       |
       +-- Chunk boundary
             read N items
             process N items
             write N items
             COMMIT
             update job/step execution metadata accordingly
~~~

The framework supports declarative chunk-oriented processing, transaction managers, restartability, and fault-tolerance policies per version/configuration. **You cannot simply pass one shared `EntityManager` into every step and assume context boundaries are optimal.** Understand:

- Does the item reader return DTOs, entities, or managed objects?
- If the reader is a JPA paging reader, are entities after each page still managed in the writer?
- Does the writer use `JpaItemWriter` or a JDBC writer, and which transaction covers the write method?
- Where is the context cleared/detached?
- Are chunk retries idempotent?
- Is the reader's checkpoint based on cursor, index, business key, or source state?
- If running multiple partitions/threads, is an EntityManager shared? (Never share an EntityManager across threads.)
- Does the framework write `JobRepository` metadata and business rows using the same transaction manager/database?

Job/Step/Reader/Writer configuration APIs evolve between Spring Batch versions. Follow documentation for your dependency version rather than copying outdated builder APIs.

### 14.1. A Chunk Step Does Not Guarantee System-Wide Exactly-Once

Even when Spring Batch saves progress, if a writer calls a REST API or publishes a message to another service, the step's database transaction **cannot automatically roll back side effects in external systems**. A sent message cannot be "unsent" simply because the DB rolled back.

In those cases, use outbox, idempotent external APIs, duplicate detection, or appropriate coordination/compensation workflows. Never claim a job is exactly-once merely because it uses chunk commits.

### 14.2. Bounding Concurrency

Multiple threads can raise throughput yet also introduce:

- Connection pool contention.
- Database deadlocks or lock contention.
- Unique key collisions.
- Non-deterministic processing order.
- Duplicate retries when workers claim the same job item.
- Higher memory consumption proportional to concurrent chunks.

Design explicit partitioning/claiming, concurrency limits, and locking policies. `EntityManagerFactory` is typically thread-safe across threads per provider contract; **`EntityManager` is not thread-safe** and must be scoped properly.

## 15. Isolation, Versions, and Stale Contexts Across Transactions

### 15.1. The First-Level Cache Does Not See Changes from Other Transactions

Example:

~~~text
Context A / Tx A:
    SELECT Product #42, price=100
    COMMIT A
    keeps context A open

Context B / Tx B:
    UPDATE Product #42, price=120
    COMMIT B

Context A:
    find(Product.class, 42)
    may return managed instance price=100 from identity map
~~~

B's commit does not automatically invalidate another EntityManager's first-level cache. If A keeps its context alive too long, it can read stale entity state or perform unintended writes based on outdated data.

With a fresh transaction-scoped context per chunk, the risk of holding stale managed instances across transactions drops sharply. Concurrency still exists, however, because data can change between when the reader fetches an ID and when the writer processes it.

### 15.2. Optimistic Locking with `@Version`

An entity:

~~~java
@Version
private long version;
~~~

allows Hibernate to detect certain concurrent updates on the same row in managed-entity update flows. Example:

~~~text
Transaction A reads Product #42, version=3
Transaction B reads Product #42, version=3

B updates and commits -> version=4
A tries updating from version=3 -> OptimisticLockException or related error
~~~

The exception can surface at flush/commit. On an optimistic-lock conflict, you normally roll back the current chunk and retry in a fresh transaction/context with reloaded data, or handle the conflict per business rules.

Do not assume native SQL/bulk JPQL updates auto-increment version like Hibernate entity updates. When using set-based SQL, write explicit version predicates/increments if optimistic locking is required.

### 15.3. Isolation Levels Do Not Replace Checkpoints

Isolation levels such as READ COMMITTED, REPEATABLE READ, or SERIALIZABLE govern how transactions view concurrent data and handle anomalies; details depend on the database. Yet even under SERIALIZABLE, **multiple separate transactions still have multiple commit points**, rather than forming one atomic transaction for the entire import.

A multi-transaction job can observe source data shifting between chunks. To freeze a consistent input snapshot, you need:

- Staging/snapshotting the input IDs/records beforehand.
- Defining stable cutoff and read conditions.
- Using appropriate DB snapshot mechanisms when truly needed (with their own cost).
- Or accepting "process rows matching the criteria as of each chunk's execution".

### 15.4. Pessimistic Locking and `SKIP LOCKED`

A database-backed queue can use row locks so multiple workers claim tasks without grabbing the same row. Depending on the DB, `FOR UPDATE SKIP LOCKED` lets workers skip rows locked by another worker.

Important points:

- Locks live within the transaction, not as a property on detached entities.
- Commit/rollback releases locks per DB rules.
- `SKIP LOCKED` does not guarantee strict ordering or fairness.
- A claimed row needs a status/lease or recovery mechanism if a worker crashes.
- Long lock waits/heavy contention degrade throughput instead of improving it.

For multi-worker jobs, workload partitioning and idempotent claiming usually matter more than tweaking `hibernate.jdbc.batch_size` alone.

## 16. OSIV and Request-Scoped Long Contexts

**Open Session in View (OSIV)** keeps the session/persistence context available across web request processing so lazy associations remain accessible after the service finishes its transaction. This is a web-layer architectural choice, not a batch-job optimization mechanism.

Likewise, keeping an EntityManager open too long to dodge `LazyInitializationException` can cause:

- Connections/queries firing outside intended business transactions.
- Uncontrolled object-graph loading from serializers/views.
- First-level cache retaining stale state.
- Ambiguous transaction boundaries during error handling.
- Long-lived memory retention risks.

In batches/background workers, establish **clear context boundaries**: each chunk or unit of work opens/binds a context per transaction and closes/leaves it once finished. For APIs, explicit DTOs or fetch plans avoid keeping contexts alive just so JSON serializers can walk associations.

## 17. Patterns to Avoid and Alternatives

| Error-Prone Pattern | Problem | Better Approach |
|---|---|---|
| One EntityManager processing millions of entities without clear | First-level cache and snapshots bloat | Split into chunks, flush/clear, or use fresh contexts |
| Treating `flush()` as chunk commit | No transaction checkpoint; rollback still wipes everything | Commit/roll back per independent chunk |
| Calling `clear()` before pending changes flush | May discard unsynchronized operations | Intentionally flush before clear |
| Reusing one context across many transactions to save setup | Stale state, memory growth, complex transaction interaction | Fresh context per transaction/chunk |
| Enabling JDBC batch size without bounding entity graph | SQL batching does not free managed instances | Bound context size and data reader |
| Calling `@Transactional` method in same class via `this` | Spring proxy may skip transaction | Separate writer bean or `TransactionTemplate` |
| Outer transaction wrapping all chunks while expecting per-chunk commits | Atomicity differs from expectation | Orchestrate without outer transaction |
| Retrying on same EntityManager after `PersistenceException` | Context/transaction may be broken or DB aborted | Roll back, close, and use fresh context |
| Writing checkpoint only after commit in another transaction | Crash leaves progress out of sync with data | Same transaction when feasible, plus idempotency |
| OFFSET pagination on mutating dataset | Skips/duplicates rows or high cost | Stable-key keyset pagination and snapshot policy |
| Passing detached entities from reader to writer and mutating | Dirty checking does not run on detached objects | Pass IDs/DTOs, find managed entities in writer |
| Bulk JPQL DML followed by reading stale managed entity | Stale first-level cache | Fresh context or controlled refresh/clear |
| Cascade REMOVE on shared entity | Deletes shared data mistakenly | Design lifecycle/cascades per aggregate |
| Iterating huge entity stream assuming constant memory | Entities may still stay managed | DTO projections or clear/reader strategy |
| Using stateful Session API across multiple threads | EntityManager/Session is not thread-safe | Dedicated context per worker/thread |
| Using `StatelessSession` expecting old callbacks/cascades/dirty checking | Different API semantics | Pick API per needs, write operations explicitly |

### 17.1. When Connections Close or Time Out Mid-Chunk

If a job runs heavy CPU work between DB calls, holding a transaction open throughout computation ties up connections unnecessarily. You can split:

1. Read input data (DTOs) and run CPU work outside the write transaction.
2. Open the transaction when ready to write a chunk.
3. Revalidate conditions that could have changed.
4. Write results and checkpoint in a short transaction.
5. Commit and close context.

Still, correctness of revalidation must rely on unique constraints/versions/locking under concurrent modifications. Do not merely check before the transaction and assume data stayed unchanged.

### 17.2. Do Not Use `EntityManagerFactory` Like `EntityManager`

`EntityManagerFactory` is a high-level object, typically created once per persistence unit and shared across the application. `EntityManager` is created/injected with an appropriate scope per unit of work.

Do not recreate `EntityManagerFactory` per chunk because bootstrapping metadata/pools is far too expensive. Equally, do not pass the same `EntityManager` instance across all chunks/threads to avoid context creation cost. The two objects have completely different lifecycles.

### 17.3. When Should You Switch to Set-Based SQL?

If you only need to raise prices matching a condition, `UPDATE ... WHERE ...` in SQL can be much faster than loading entities into Java, dirty-checking, and issuing per-row UPDATEs. However, set-based SQL does not automatically execute:

- Entity lifecycle callbacks such as updating audit fields via `@PreUpdate`.
- Domain methods enforcing mutation rules.
- Entity graph cascades.
- Optimistic version checks per entity, unless written explicitly.
- Synchronization of managed entities already in the context.

If business logic requires those behaviors, stick with chunked stateful entity processing, or add equivalent guards/computations alongside bulk SQL.

## 18. Choosing a Strategy: Decision Matrix

| Primary Requirement | Usually Suitable Approach |
|---|---|
| Entire import must be all-or-nothing | One transaction, periodic `flush/clear` if needed |
| Independent chunk commits allowed | Chunk transactions with dedicated contexts |
| Very large job needing resume/retry | Checkpoints + idempotency + per-chunk transactions |
| Complex data graph needing cascades and dirty checking | Stateful `EntityManager`/`Session` |
| Independent records, no stateful lifecycle needed | Consider `StatelessSession` or JDBC |
| Updating millions of rows by simple condition | Bulk JPQL/SQL set-based with stale-context control |
| Reader scanning large mutating table | Keyset/claim/snapshot strategy per semantics |
| Need reader/writer orchestration and restarts | Spring Batch or suitable batch framework |
| Multiple parallel nodes/workers | Partitioning/claiming/locking/idempotency |
| Cross-table data invariants must commit together | Aggregate-scoped transactions, staging, or coordinated workflows |
| Spring bean calling its own `@Transactional` method | Separate bean/proxy properly or `TransactionTemplate` |
| Consistency after bulk SQL | Fresh context or timely refresh/clear |

This table helps ask the right questions rather than replacing workload-specific design. For example, whether 100 records per chunk is too small or too large depends on entity graph complexity and the database. Size chunks according to resource limits, latency/throughput targets, and partial-success rules.

## 19. Scenario Exercises

### Exercise 1 — Flush Is Not Commit

A job opens one transaction and calls `em.flush(); em.clear();` every 100 rows. At row 5,000 it hits a `UNIQUE` error and rolls back the transaction.

**Question:** Are the 4,900 previously flushed rows kept in the DB?

**Guidance:** If they belonged to the same database transaction and had not committed, rollback undoes the flushed SQL too. Flush reduces context/pending work, **without** creating commit checkpoints.

### Exercise 2 — Identifying Where Memory Goes

A loop fetches 100,000 managed `Product` entities with `getResultList()`, calls setters, and calls `flush()` only once at the end.

**Question:** Does setting `hibernate.jdbc.batch_size=50` eliminate the memory growth risk from 100,000 managed entities?

**Guidance:** No. JDBC batching reduces round trips for eligible SQL; it does not cap the Java list or first-level cache. You need a paged/streamed reader with context management and flush/clear or chunked transactions.

### Exercise 3 — Per-Chunk Commits

A job has 20 chunks of 500 rows each, one transaction per chunk. Chunk 7 fails and rolls back.

**Question:** What is the state of chunks 1–6? Can the entire job be declared successful?

**Guidance:** Previously committed chunks are not rolled back by chunk 7. The job has partial results; you need checkpoints, error reporting, and resume/retry rules. You cannot report full success if all 20 chunks were required.

### Exercise 4 — Spring Self-Invocation

~~~java
public void importAll(...) {
    this.writeChunk(...);
}

@Transactional(propagation = Propagation.REQUIRES_NEW)
public void writeChunk(...) { ... }
~~~

**Question:** Why might a new transaction not open as expected?

**Guidance:** In Spring proxy-based transaction management, direct calls via `this` bypass the proxy. Use a separate writer bean or `TransactionTemplate`.

### Exercise 5 — Reader and Writer Using Different Contexts

The reader queries `Product` entities in transaction A and closes the context. The writer receives the objects, calls `changePrice` without calling `merge`/`find`, and commits transaction B.

**Question:** Why doesn't the DB update automatically?

**Guidance:** Objects from A are detached. Context B's dirty checking does not track them. Pass IDs/DTOs to the writer, fetch managed instances in B and mutate them, or merge intentionally.

### Exercise 6 — Pagination Over a Mutating Dataset

A job queries `WHERE status = 'PENDING' ORDER BY id OFFSET :offset LIMIT 100`, processes the page, changes status to `DONE`, and increments offset by 100.

**Question:** Can rows be skipped?

**Guidance:** Yes. Processed rows no longer match the filter, shrinking the result set; advancing OFFSET can skip over the next 100 rows. Keyset pagination by stable ID or work claiming is usually easier to reason about, while still requiring concurrency/snapshot semantics.

### Exercise 7 — Bulk JPQL Update and Managed State

In the same context, the application loaded `Product #42` with price 100. A bulk JPQL update sets the DB price to 120. Afterward `em.find(Product.class, 42L)` is called.

**Question:** Is it guaranteed to return price 120?

**Guidance:** No. `find` can return the managed instance sitting in the identity map with stale data. Use a new context or intentional refresh/clear, watching for unflushed edits.

### Exercise 8 — Retrying When Commit Outcome Is Unclear

A worker sends commit and loses connection; the application receives no confirmation. The next run decides to re-insert the same data.

**Question:** Why is this unsafe?

**Guidance:** The DB might have committed. You need idempotency keys/business keys, checkpoints, and reconciliation. Losing the commit response is not proof the transaction failed.

### Exercise 9 — Choosing `StatelessSession`

A job needs to insert 300,000 independent records with no cascades, yet relies on lifecycle callbacks to update an audit log for every entity.

**Question:** Should you switch straight to `StatelessSession` without changing code?

**Guidance:** No. `StatelessSession` does not share the same lifecycle/callback semantics as a stateful Session. Evaluate the audit requirement and write audit records explicitly if adopting the lower-level API.

### Exercise 10 — Business-Aligned Transactions

A goods receipt has a header and 40 lines. Chunk size is 25 rows.

**Question:** Should the first 25 lines commit first, and the remaining 15 lines plus header commit in another transaction?

**Guidance:** Only if the business model supports intermediate states and partial success. If the receipt must be atomic, the transaction boundary should cover the whole receipt or use a staging/publish protocol.

### Exercise 11 — Multiple Workers and `SELECT PENDING`

Two workers concurrently SELECT the same `PENDING` row and both process it.

**Question:** Does adding `em.clear()` every 100 rows prevent duplicate execution?

**Guidance:** No. Clear manages only the first-level cache. You need claiming, locking, optimistic versioning, partitioning, or idempotent consumers per concurrency design.

### Exercise 12 — `EntityManagerFactory` and `EntityManager`

A job creates a new `EntityManagerFactory` for every chunk because it wants "a fresh context per chunk".

**Question:** Is this the right approach?

**Guidance:** No. The factory is an expensive bootstrap object meant to be shared per application/persistence unit. Create a new `EntityManager` for each context/chunk, never recreate the factory repeatedly.

## 20. Takeaways

When designing batch processing with Hibernate, answer three questions separately:

1. **How many managed entities does the persistence context hold, and until when?**
2. **Which unit of work does the database transaction cover, and where does it commit?**
3. **After an error, crash, or rerun, how does the system determine and protect committed outcomes?**

Key conclusions:

- `flush()` sends pending SQL yet **does not commit**; `clear()` detaches entities yet **does not roll back**.
- A single transaction with flush/clear can reduce memory while preserving whole-batch atomicity, meaning the entire batch still rolls back if an error occurs at the end.
- Multiple chunked transactions enable partial success and usually bound contexts better, yet require checkpoint, retry, and idempotency strategies.
- `hibernate.jdbc.batch_size` optimizes JDBC SQL batching; it **is not the transaction chunk size** and does not automatically limit the persistence context.
- In Spring, transaction proxies and propagation must be applied properly. Self-invocation can prevent `@Transactional` from firing; outer transactions and `REQUIRES_NEW` carry distinct commit semantics.
- For large reads, avoid retaining full managed entities. Keyset pagination, DTO projections, controlled readers, and dedicated per-chunk contexts usually outperform whole-table `findAll`.
- Bulk JPQL/SQL does not automatically synchronize stale managed entities in the first-level cache; manage stale state explicitly.
- `StatelessSession` can trim stateful persistence overhead, yet does not replace `EntityManager`'s dirty-checking/cascade/callback behaviors.
- When SQL/transaction errors occur, roll back and discard the broken context instead of trying to keep writing into it.
- **Transaction boundaries must align with business invariants**; never commit a half-complete aggregate just for a convenient chunk size number.

For production workloads, a solid boundary pattern is: **read a deterministically re-identifiable slice of input, run safe processing outside transactions, open a short transaction/context to write a consistent unit, commit alongside a checkpoint, then close the context and move to the next slice**. Optimal tuning still depends on database, driver, Hibernate version, data volume, and failure-recovery requirements.

### Official References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — persistence context, EntityManager, flush, transactions, and lifecycle.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — version-specific user guides: batching, flushing, persistence context, StatelessSession.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — batch processing, fetching, and bulk mutations.
- [Spring Framework Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — `@Transactional`, propagation, proxies, and `TransactionTemplate`.
- [Spring Batch Reference](https://docs.spring.io/spring-batch/reference/) — chunk-oriented processing, checkpoints, restarts, and fault tolerance.
- [PostgreSQL Documentation](https://www.postgresql.org/docs/current/) — transaction isolation, constraints, locking, and target-database SQL.

> Examples in this lesson illustrate design principles and common APIs. When implementing, consult documentation matching your exact Jakarta Persistence, Hibernate, Spring, JDBC driver, and dialect versions; chunk size, concurrency, and timeout choices must be grounded in data consistency boundaries and system operability.
