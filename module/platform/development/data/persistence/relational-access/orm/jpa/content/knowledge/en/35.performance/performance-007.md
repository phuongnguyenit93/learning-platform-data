# Processing Multiple Entities in Chunks with flush and clear

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Area:** Performance

A job that imports 500,000 records, recalculates prices for 200,000 products, or normalizes customer data can run very slowly even when each individual write statement is very simple. When using JPA, a common cause is that the **persistence context** holds too many entities in the managed state: the provider must track object identity, dirty checking, cascades, and related state to perform write operations correctly. If hundreds of thousands of entities are loaded and saved continuously in the same EntityManager without managing their lifecycle, memory usage, flush duration, and database pressure can increase significantly.

Two important operations are:

~~~java
entityManager.flush();
entityManager.clear();
~~~

However, this is **not a magic speedup pair**. You must understand accurately:

- **flush()** synchronizes pending changes of the persistence context to the database within the current transaction; **it is not COMMIT**.
- **clear()** detaches **all managed entities** from the persistence context; it **does not write** unflushed changes for you.
- **flush before clear** is the order typically used when processing in chunks so pending changes are not lost.
- **Chunked flush/clear** controls persistence context size, while the number of transaction COMMITs and JDBC batching configuration are separate concerns.
- **flush/clear does not delete data in the database, does not solve N+1 queries, does not automatically enable JDBC batching, and does not guarantee that a failure in one chunk affects only part of a transaction**.

This lesson progresses from a small example to safe bulk import and update workflows, analyzing memory layers, transactions, JDBC batches, performance, locks, errors, testing, and alternative strategies when actual volumes are very large.

## 1. Why Does Processing Many Entities Require a Dedicated Strategy?

### 1.1. A Simple Loop Can Create a Very Large Persistence Context

Example:

~~~java
EntityTransaction tx = em.getTransaction();
tx.begin();

for (ProductInput input : inputs) {
    Product product = new Product(
        input.sku(),
        input.price()
    );
    em.persist(product);
}

tx.commit();
~~~

With a few dozen entities, the code above is usually fine. With 500,000 entities, it can encounter issues:

1. Each persisted Product becomes **managed**.
2. The EntityManager must retain information to identify managed entities.
3. The provider may retain snapshots, dirty-check state, pending actions, and cascade information.
4. At flush time, the accumulated work is very large.
5. Java heap/GC may experience high pressure, or an OutOfMemoryError may occur.
6. An overly long transaction puts pressure on locks, transaction logs, MVCC/vacuum, and connection resources.
7. If an error occurs at the end of the transaction, the entire work may have to roll back.

Even though providers have internal optimizations, you should not build a program assuming the EntityManager will automatically detach every object when volume grows high.

### 1.2. First-Level Cache Is the Persistence Context

An EntityManager uses the **persistence context** as an identity map. For example:

~~~java
Product first = em.find(Product.class, 42L);
Product second = em.find(Product.class, 42L);

System.out.println(first == second); // true
~~~

For the same entity identity, within a single persistence context, JPA returns the same managed instance. This is useful for object graph consistency, but it also causes every loaded entity to potentially remain in the context for the entire unit of work.

**Disabling the second-level cache does not eliminate the persistence context/first-level cache.** The flush/clear pair in this lesson acts directly on the managed state of the persistence context, not a Redis cache backend.

### 1.3. A Chunk-Based Processing Flow

~~~text
Input list: 100,000 ProductInputs
                  |
                  v
           Take chunk 1..500
                  |
                  v
           persist / update
                  |
                  v
             em.flush()
                  |
                  v
             em.clear()
                  |
                  v
          Take chunk 501..1000
                  |
                  v
           persist / update
                  |
                  v
             em.flush()
                  |
                  v
             em.clear()
                  |
                 ...
                  |
                  v
           COMMIT per policy
~~~

A chunk of **500** is only an example. The optimal size depends on the entity graph, JDBC driver, database, column count, SQL strategy, heap, transaction duration, indexes, triggers, and network latency.

### 1.4. Distinguishing Three Important Units

| Concept | Example | What It Controls |
|---|---|---|
| Persistence-context chunk | Flush/clear after 500 entities | Number of managed entities existing between clear calls |
| JDBC batch | Group up to 50 INSERT/UPDATE statements into one driver batch | Number of statements/round trips depending on provider/driver capabilities |
| Database transaction | Commit after 5,000 rows or the entire file | Boundaries of atomicity, rollback, locks, and transaction log |

These three numbers **can differ**. You must not equate JDBC `batchSize` with flush/clear `chunkSize` or transaction size.

## 2. Example Model Used Throughout This Lesson

We use a simple Product, avoiding complex relationships for the first example.

### 2.1. Entity Product

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_products_sku",
        columnNames = "sku"
    )
)
public class Product {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_seq_gen"
    )
    @SequenceGenerator(
        name = "product_seq_gen",
        sequenceName = "product_seq",
        allocationSize = 50
    )
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    protected Product() {}

    public Product(String sku, BigDecimal price) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        this.sku = sku;
        changePrice(price);
        this.active = true;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getSku() { return sku; }
    public BigDecimal getPrice() { return price; }
    public boolean isActive() { return active; }

    public void changePrice(BigDecimal newPrice) {
        Objects.requireNonNull(newPrice, "price");
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("Price must not be negative");
        }
        this.price = newPrice;
    }

    public void deactivate() {
        this.active = false;
    }
}
~~~

The example uses **Jakarta Persistence**. For legacy projects using `javax.persistence`, replace the namespace consistently. The SEQUENCE strategy is chosen to illustrate where batching can be effective, not as a requirement that every entity must switch from IDENTITY to SEQUENCE.

### 2.2. Input DTO

~~~java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductInput(
    String sku,
    BigDecimal price
) {}
~~~

A batch import should read/parse/validate input according to policy before or within each chunk, rather than holding millions of DTO objects if the input file can be streamed.

### 2.3. Illustrative PostgreSQL Schema

~~~sql
CREATE SEQUENCE product_seq
    START WITH 1
    INCREMENT BY 50;

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    price NUMERIC(19,2) NOT NULL,
    active BOOLEAN NOT NULL,
    CONSTRAINT uk_products_sku UNIQUE (sku),
    CONSTRAINT ck_products_price_nonnegative
        CHECK (price >= 0)
);
~~~

This schema is only an example: **sequence increment, allocationSize, and provider optimizer must be configured compatibly**. Do not assume every Hibernate version or every `SequenceGenerator` strategy has the same DDL requirements. Migrations must be tested against the actual provider.

**Do not rely solely on entity validation**: SQL writers outside JPA can bypass Java methods. Database constraints protect data across all write paths.

## 3. Entity States Determine the Effect of flush/clear

JPA uses key entity states:

- **New/transient:** a new object, not yet managed by a persistence context.
- **Managed:** an entity currently tracked by the EntityManager.
- **Detached:** an entity that was once managed but has left the context; changes to the object are not automatically dirty-checked.
- **Removed:** a managed entity marked for deletion, whose SQL DELETE may not have executed yet.

### 3.1. persist Puts an Object into the Managed State

~~~java
Product product = new Product(
    "KB-001",
    new BigDecimal("120000.00")
);

System.out.println(em.contains(product)); // false

em.persist(product);

System.out.println(em.contains(product)); // true
~~~

The EntityManager tracks Product until it is detached/cleared/closed or the context lifecycle ends appropriately.

### 3.2. clear Makes an Entity Detached

~~~java
em.persist(product);
em.flush();
em.clear();

System.out.println(em.contains(product)); // false
~~~

**The Java object still exists in RAM if the `product` variable or an external collection holds a reference to it.** `clear` only removes the entity from the persistence context; it does not run `System.gc()`, does not delete the Java object, and does not guarantee heap immediately drops if code still keeps lists of objects.

### 3.3. Changes to a Detached Entity Are Not Automatically Saved

~~~java
Product p = em.find(Product.class, 42L);
em.clear();

p.changePrice(new BigDecimal("150000.00"));

// p is detached.
// An UPDATE is not automatically generated just by committing the transaction.
~~~

To update it again, you need to load a fresh managed entity or use `merge` with full understanding of merge semantics. Do not call `persist` on an existing detached entity as if it were a new object.

### 3.4. clear Affects All Managed Entities in the Context

~~~java
Customer customer = em.find(Customer.class, customerId);
Product product = em.find(Product.class, productId);

em.clear();

// Both customer and product are no longer managed.
~~~

This is why **you must not put `em.clear()` inside a shared helper without the caller knowing**. A large transactional service might be modifying other managed Customer/Order entities; `clear` will detach them and may discard unflushed changes.

### 3.5. clear vs. detach

| Operation | Scope | Situation |
|---|---|---|
| `em.detach(product)` | One entity and `CascadeType.DETACH` per mapping | Want to remove a specific entity |
| `em.clear()` | Entire persistence context | Want to release managed state after a chunk |
| `em.close()` | Closes an application-managed EntityManager | End of unit of work |
| New context/transaction | A separate lifecycle | Start the next processing unit |

For a dedicated batch import, `em.clear()` is usually reasonable because the context is dedicated to the batch. In a mixed transactional service, `detach` or a separate context may be safer.

## 4. What Exactly Does flush() Do?

### 4.1. Synchronizes Changes to the Database

~~~java
Product p = em.find(Product.class, 42L);
p.changePrice(new BigDecimal("130000.00"));

em.flush();
~~~

The provider synchronizes necessary pending changes according to JPA semantics, potentially issuing SQL UPDATE statements. If the UPDATE succeeds, the changes **still reside within an uncommitted transaction**.

~~~text
Managed Product.price = 130000
             |
             v
          em.flush()
             |
             v
   SQL UPDATE in transaction
             |
             +-- COMMIT → takes durable effect
             |
             +-- ROLLBACK → DB returns to pre-tx state
~~~

### 4.2. Flush Is Not Commit

~~~java
tx.begin();
em.persist(new Product("MS-001", BigDecimal.TEN));
em.flush();
tx.rollback();
~~~

If the transaction rolls back successfully, the INSERT that was just flushed does not become committed data. **Flush does not split a transaction into permanently saved parts.**

### 4.3. Flush Can Trigger Error Checks

At flush, JPA/the provider can:
- Check Jakarta Bean Validation callbacks if integrated;
- Run dirty checking;
- Issue INSERT/UPDATE/DELETE;
- Encounter database NOT NULL, UNIQUE, CHECK, or FK constraints;
- Detect optimistic locking conflicts;
- Encounter deadlock/lock timeout;
- Send a JDBC batch and receive a `BatchUpdateException`.

Therefore, chunked flushing also helps **detect errors earlier** in the process, though not every error is guaranteed to appear right at flush: deferred DB constraints or commit failures can appear later.

### 4.4. Flush Mode and Auto-Flush Timing

Common flush modes in JPA:

~~~java
em.setFlushMode(FlushModeType.AUTO);
em.setFlushMode(FlushModeType.COMMIT);
~~~

- **AUTO:** the provider handles flushing so queries/transactions observe data according to the corresponding semantics.
- **COMMIT:** the provider defers flushing according to policy; the effect of pending changes on queries before commit cannot be reasoned about the same way as AUTO.

Do not treat flush mode COMMIT as a way to eliminate the need for explicit flush before clear. In this lesson, **`em.flush()` is called explicitly** to establish a chunk synchronization boundary.

### 4.5. Queries Can Automatically Trigger a Flush

In AUTO mode, a JPQL query inside an import loop can cause the provider to flush beforehand so query results are consistent. Calling `existsBySku` via a query every 100 rows can inadvertently trigger extra flushes/round trips and break batching effectiveness.

Avoid per-row existence queries when you can switch to:
- Per-chunk pre-validation;
- Fetching by a set of SKUs;
- Database UNIQUE constraints to guard against races;
- Batch querying/deduplication;
- Appropriate bulk operations.

## 5. What Exactly Does clear() Do?

### 5.1. Clear Does Not Send SQL for You

~~~java
tx.begin();

Product product = new Product(
    "HD-001", new BigDecimal("400000.00")
);

em.persist(product);
em.clear();

tx.commit();
~~~

Changes that **have not been flushed** may not be synchronized to the DB because the entity is detached and pending state has been dropped from the context. Do not use the snippet above as a safe data import pattern.

### 5.2. Commonly Used Order of Operations

~~~java
em.persist(product);

// After accumulating enough rows in the chunk:
em.flush(); // Push pending SQL to the database.
em.clear(); // Detach managed objects from the context.
~~~

**Flush before clear** ensures pending operations are synchronized before discarding managed state. However, if flush throws an exception, **do not proceed to clear and continue running the failed transaction** as if nothing happened. You must roll back or let the transaction manager handle the failure.

### 5.3. Not Every Object Loses Its Reference After clear

~~~java
List<Product> all = new ArrayList<>();

for (ProductInput input : inputs) {
    Product p = new Product(input.sku(), input.price());
    em.persist(p);
    all.add(p);  // Retains long-lived references.
    // flush/clear per chunk here...
}
~~~

Even after `clear`, the `all` list still holds every Product object. If the goal is saving heap, do not accumulate entity references in an unbounded collection. Keep only minimal **IDs/summaries/metrics** or stream the input.

### 5.4. Lazy Relations on Detached Objects

If after `clear`, code accesses an unloaded lazy association:

~~~java
em.clear();

product.getCategory().getName();
~~~

you can hit a lazy-loading error when the provider no longer has a suitable context. Although the exact exception depends on the provider, the rule is **do not use a detached entity graph as if it were still managed**. Compute required DTOs before clearing or reload them via an appropriate query.

### 5.5. Clear Does Not End the Transaction

~~~java
tx.begin();
em.persist(...);
em.flush();
em.clear();

em.persist(...);
em.flush();
em.clear();

tx.commit();
~~~

Both flush/clear pairs are still inside **one transaction** if the code does not commit/begin again. `clear` only alters the persistence context; it does not commit or roll back on its own.

## 6. Basic Pattern: Persisting in Chunks Within One Transaction

Problem: import a list of ProductInputs read from a file/service. You need to bound the number of managed Product objects at one time, while business rules require **the entire import to either succeed or roll back**.

### 6.1. Implementation with a JPA Resource-Local Transaction

~~~java
package com.example.catalog.imports;

import com.example.catalog.Product;
import com.example.catalog.ProductInput;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class ProductImporter {

    private final EntityManagerFactory emf;

    public ProductImporter(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public long importAll(
            Iterable<ProductInput> inputs,
            int chunkSize) {

        if (chunkSize <= 0) {
            throw new IllegalArgumentException(
                "chunkSize must be greater than 0"
            );
        }

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();
        long processed = 0;

        try {
            tx.begin();

            for (ProductInput input : inputs) {
                Product product = new Product(
                    input.sku(),
                    input.price()
                );

                em.persist(product);
                processed++;

                if (processed % chunkSize == 0) {
                    em.flush();
                    em.clear();
                }
            }

            // Synchronize the final chunk if count is not divisible.
            em.flush();
            em.clear();

            tx.commit();
            return processed;
        } catch (RuntimeException failure) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
            }
            throw failure;
        } finally {
            em.close();
        }
    }
}
~~~

**Limitations and conditions of the example:**

- Uses a **resource-local EntityTransaction**. Do not call `em.getTransaction()` inside a context controlled by JTA or a Spring transaction manager.
- Input is an **Iterable**; to actually save heap, the caller must supply an appropriate iterator/streaming source, rather than prebuilding a List of 1 million DTOs/entities.
- A single transaction is held from `tx.begin` to `tx.commit`.
- Calls flush/clear after each chunk, but **does not commit per chunk**.
- If the final chunk is empty or just flushed at an exact multiple of `chunkSize`, the trailing flush call may have no pending inserts; the example prioritizes readability.
- If a flush fails, **roll back the entire transaction**; do not continue to the next row.
- An input stream/iterator holding file/socket resources must be closed by the caller per its own lifecycle.

### 6.2. Why Validate chunkSize Before Modulo?

~~~java
if (processed % chunkSize == 0) {
    em.flush();
    em.clear();
}
~~~

If `chunkSize = 0`, modulo throws an error. Negative numbers are also meaningless in a batching policy. Validating parameters before opening a transaction prevents configuration errors from being mistaken for DB failures.

### 6.3. Why Not Hold All Products in a List?

The goal of `clear` is to keep the first-level cache small. If the code writes:

~~~java
List<Product> saved = new ArrayList<>();

for (ProductInput input : inputs) {
    Product entity = new Product(input.sku(), input.price());
    em.persist(entity);
    saved.add(entity);
    // flush/clear...
}
~~~

then the List still holds references; Objects still occupy heap, only no longer managed. With millions of rows, return a **count**, **importId**, or numeric summaries instead of a collection holding all entities.

### 6.4. Why Not clear Before flush?

Wrong:

~~~java
if (processed % chunkSize == 0) {
    em.clear();
    em.flush();
}
~~~

Entities are detached before synchronization, so pending changes may not be written. **Do not treat the order of these two calls as arbitrary.**

### 6.5. Why Does One Large Transaction Still Carry Risk?

Flush/clear reduces the number of managed entities, but the transaction is still very long, leading to:
- Growing transaction log/WAL/undo;
- Locks held across chunks;
- Old MVCC snapshots, vacuum pressure (DB-dependent);
- Long-held connections;
- A failure at the end potentially rolling back everything;
- High commit latency and recovery cost.

If all-or-nothing is not required for the entire file, consider **transaction-per-chunk**.

## 7. Transaction-per-Chunk Pattern: Committing Each Chunk

If business logic accepts incremental chunk imports, each chunk gets its own transaction. When chunk 5 fails, chunks 1–4 that already committed **are not automatically rolled back**.

### 7.1. Structure of One Transaction per Chunk

~~~text
Input stream
    |
    +-- Chunk#1 (IDs 1..500)
    |      BEGIN
    |      persist
    |      flush
    |      COMMIT
    |      close EntityManager
    |
    +-- Chunk#2 (IDs 501..1000)
    |      BEGIN
    |      persist
    |      flush
    |      COMMIT
    |      close EntityManager
    |
    +-- Chunk#3 ...
           BEGIN
           ...
           FAILURE → ROLLBACK only Chunk#3
~~~

The difference from one large transaction is **chunk-level atomicity**, rather than whole-import atomicity.

### 7.2. Function to Persist One Chunk

~~~java
public int persistChunk(
        List<ProductInput> chunk) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        for (ProductInput input : chunk) {
            em.persist(
                new Product(input.sku(), input.price())
            );
        }

        em.flush();

        // Because the EntityManager will be closed, clear is not
        // strictly required for memory in this example.
        tx.commit();
        return chunk.size();

    } catch (RuntimeException failure) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw failure;

    } finally {
        em.close();
    }
}
~~~

This method assumes **the chunk is already size-bounded** by the caller. After each call, the EntityManager is closed, so there is no need to call `clear` just to clean up a context about to be closed.

### 7.3. Coordinating the Input List by Chunks

~~~java
public long importPerChunk(
        Iterator<ProductInput> source,
        int chunkSize) {

    if (chunkSize <= 0) {
        throw new IllegalArgumentException("chunkSize");
    }

    long committed = 0;

    while (source.hasNext()) {
        List<ProductInput> chunk =
            new ArrayList<>(chunkSize);

        while (source.hasNext()
                && chunk.size() < chunkSize) {
            chunk.add(source.next());
        }

        committed += persistChunk(chunk);
    }

    return committed;
}
~~~

Implementation requires imports for `Iterator`, `List`, `ArrayList`, and the `persistChunk` method above. Each chunk list lives only within the loop iteration; do not store all processed chunks in a large collection.

**Important:** If a chunk commits successfully but the response is lost, the caller cannot assume the chunk did not commit. For retryable imports, you must design **idempotency**, an import run ID, offsets/checkpoints, or unique keys.

### 7.4. Failure Boundaries of the Two Strategies

| Scenario | Single Transaction for Whole File | Transaction-per-Chunk |
|---|---|---|
| Failure at row 1,000 | Rolls back whole file | Prior chunks may already be committed |
| Atomicity | Whole file | Each chunk |
| DB transaction duration | Very long | Shorter |
| Rollback cost | Potentially high | Smaller |
| Resume/retry | Re-run whole file after rollback | Re-run failed chunk if idempotent |
| Performance | Potentially fewer commits, but larger log/locks | More commits, but shorter resource holds |
| Business consistency | Fits all-or-nothing | Fits incremental imports |

### 7.5. Choose by Business Semantics, Not Just Runtime

If a batch is an accounting ledger transfer that cannot leave half a file succeeded, transaction-per-chunk can be wrong for the business. If a batch is a resumable catalog sync, transaction-per-chunk is often more suitable.

Do not pick commit-per-chunk just because it is faster in a benchmark if partial success breaks system invariants.

## 8. Spring @Transactional: One Transaction, Multiple flush/clear Calls

In Spring, a `@Transactional` method typically has a persistence context bound to the transaction. You can inject `EntityManager` and flush/clear per chunk.

~~~java
package com.example.catalog.imports;

import com.example.catalog.Product;
import com.example.catalog.ProductInput;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringProductImporter {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public long importAll(
            Iterable<ProductInput> inputs,
            int chunkSize) {

        if (chunkSize <= 0) {
            throw new IllegalArgumentException("chunkSize");
        }

        long count = 0;

        for (ProductInput input : inputs) {
            em.persist(
                new Product(input.sku(), input.price())
            );
            count++;

            if (count % chunkSize == 0) {
                em.flush();
                em.clear();
            }
        }

        em.flush();
        em.clear();
        return count;
    }
}
~~~

**Important:** `@Transactional` does not commit after each `em.flush()`. The transaction is managed by Spring at the outer boundary of the method. If a row fails anywhere in the method, the entire transaction may roll back per rollback rules.

### 8.1. @PersistenceContext Uses a Container-Managed Proxy/Context

Do not call:

~~~java
em.close();
~~~

arbitrarily on an EntityManager managed by Spring/container via `@PersistenceContext`. The framework owns its lifecycle, and closing may be invalid on a proxy/shared EntityManager.

### 8.2. Self-Invocation and @Transactional

Wrong with respect to proxy expectations:

~~~java
@Service
class ImportService {
    public void start() {
        importChunk(...); // Call on the same object.
    }

    @Transactional
    public void importChunk(...) {
        // ...
    }
}
~~~

When Spring uses proxy-based transaction management, self-invocation can bypass the proxy, so the `@Transactional` annotation on `importChunk` **does not take effect as expected**. Place the chunk handler in a separate bean invoked through its proxy, or use `TransactionTemplate`.

### 8.3. Do Not Accidentally Join a Caller's Transaction

A `@Transactional` method with `REQUIRED` propagation can join an already open caller transaction. If the caller holds managed Customer/Order entities, **`em.clear()` inside the importer can detach those entities**.

Therefore a batch importer needs:
- Clear transaction boundaries;
- No context sharing with unrelated business work;
- An API contract specifying the caller does not open an outer transaction when the importer manages chunks itself;
- Or an appropriate transaction propagation/EntityManager policy.

### 8.4. Do Not Catch and Swallow PersistenceException

~~~java
@Transactional
public void importAll(...) {
    try {
        // persist/flush/clear
    } catch (PersistenceException ex) {
        // Wrong if logged and then execution continues.
    }
}
~~~

When flush fails, the transaction may become rollback-only or the DB transaction may already be aborted. Returning a success result leaves business state inconsistent. Propagate the error or design a retry in a new transaction.

## 9. Spring Transaction-per-Chunk with a Separate Bean

A readable strategy: a coordinator without `@Transactional`, and a chunk writer with `@Transactional`. Each call through the Spring proxy gets its own transaction.

### 9.1. ChunkWriter

~~~java
@Service
public class ProductChunkWriter {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public int write(List<ProductInput> inputs) {
        for (ProductInput input : inputs) {
            em.persist(
                new Product(input.sku(), input.price())
            );
        }

        em.flush();

        // No clear needed if the context closes at
        // transaction end under normal lifecycle.
        // May clear if using a specially extended context.
        return inputs.size();
    }
}
~~~

In a standard Spring transaction-scoped context, when the transaction ends, the context does not continue holding entities like a long import transaction. Do not assume this if using an extended persistence context or custom configuration.

### 9.2. Coordinator

~~~java
@Service
public class ProductImportCoordinator {

    private final ProductChunkWriter writer;

    public ProductImportCoordinator(ProductChunkWriter writer) {
        this.writer = writer;
    }

    public long importChunks(
            Iterator<ProductInput> source,
            int chunkSize) {

        if (chunkSize <= 0) {
            throw new IllegalArgumentException("chunkSize");
        }

        long committed = 0;

        while (source.hasNext()) {
            List<ProductInput> chunk = new ArrayList<>();

            while (source.hasNext()
                    && chunk.size() < chunkSize) {
                chunk.add(source.next());
            }

            // Call via another bean/proxy.
            committed += writer.write(chunk);
        }

        return committed;
    }
}
~~~

If `writer.write` throws an exception, **previous chunks may already have committed**. The coordinator must record a checkpoint or return a failure result reflecting the succeeded portion per the business contract; do not assume a transaction rolls back earlier chunks.

### 9.3. TransactionTemplate Is Another Option

~~~java
public void persistChunkWithTemplate(
        List<ProductInput> chunk) {

    transactionTemplate.executeWithoutResult(status -> {
        for (ProductInput input : chunk) {
            em.persist(
                new Product(input.sku(), input.price())
            );
        }
        em.flush();
    });
}
~~~

In Spring, `transactionTemplate` must be configured with the right transaction manager; `em` is the transaction-managed EntityManager. This example makes it clear that commit happens **after the callback**, controlled by `TransactionTemplate`. When calling `TransactionTemplate` from a coordinator, ensure there is no outer transaction causing the template to join an unintended large transaction.

### 9.4. @Transactional(propagation=REQUIRES_NEW) Is Not a Silver Bullet

`REQUIRES_NEW` can be used when an outer transaction must be suspended to open an independent chunk transaction, but it often requires an extra connection, increases pool pressure, and can break atomicity. Do not blindly apply it to every chunk when you can structure a non-transactional coordinator and a `REQUIRED` writer.

### 9.5. Chunk Writer Must Define When Success Is Reported

Inside the `writer.write` method body, execution returns before the Spring proxy completes commit, whereas **the caller through the proxy** receives control only after the invocation interceptor handles the transaction commit (if commit succeeds). With direct self-invocation, semantics differ. Record "committed rows" statistics in the coordinator **after the proxy call returns successfully**, and verify actual behavior with your transaction manager.

## 10. Updating Many Existing Entities in Chunks

Inserting new entities is fairly straightforward. Updating is harder because you have to **load entities**, modify state, perform dirty checking, and avoid holding the entire query result in memory.

### 10.1. An Approach That Easily Blows Up Heap

~~~java
List<Product> all = em.createQuery(
    "select p from Product p",
    Product.class
).getResultList();

for (Product p : all) {
    p.changePrice(calculatePrice(p));
}

em.flush();
~~~

If the table has millions of Products, the List retains all Java objects and the persistence context can also retain managed instances. Even with a `clear` at the end, heap pressure has already occurred beforehand.

### 10.2. Read IDs by Page, Load Each Batch

One strategy:
1. Read a page of **IDs or projections** rather than loading the entire entity graph;
2. Load only the Products for that page;
3. Apply the business transformation;
4. Flush and clear;
5. Move to the next page.

Example:

~~~java
public int updateIds(
        EntityManager em,
        List<Long> productIds,
        UnaryOperator<BigDecimal> priceRule) {

    int count = 0;

    for (Long id : productIds) {
        Product p = em.find(Product.class, id);
        if (p == null) {
            continue; // Or handle per contract.
        }

        p.changePrice(
            priceRule.apply(p.getPrice())
        );

        count++;
    }

    em.flush();
    em.clear();
    return count;
}
~~~

Imports: `java.util.List`, `java.util.function.UnaryOperator`, `java.math.BigDecimal`, and the `Product` entity. The method assumes **`productIds` is a bounded chunk** and `em` is in an appropriate transaction.

### 10.3. Reading IDs via Keyset Pagination

~~~java
List<Long> nextIds = em.createQuery(
    """
    select p.id
    from Product p
    where p.id > :lastId
    order by p.id
    """,
    Long.class
)
.setParameter("lastId", lastId)
.setMaxResults(chunkSize)
.getResultList();
~~~

After each batch, update `lastId` to **the largest ID scanned**, not the largest ID successfully updated, if the goal is a single scan of the set. If the table is written concurrently, define a snapshot/window/upperBound to avoid skipping or including out-of-scope rows.

### 10.4. Why Can OFFSET Pagination Go Wrong When the Predicate Changes?

Suppose a query selects `active=true`:

~~~sql
SELECT id
FROM products
WHERE active = true
ORDER BY id
OFFSET 1000
LIMIT 500;
~~~

If the previous chunk **deactivated 500 Products**, the set of rows matching `active=true` has shrunk. The next OFFSET can skip unprocessed rows even though the database reports no error.

**Keyset pagination on a stable key** generally avoids this problem better when scanning and modifying the exact dataset being queried.

### 10.5. Keyset Needs a Stable Order and a Concurrent-Write Policy

The condition **`id > lastId`** only scans by ID; it does not create a consistent snapshot on its own. Concurrent INSERTs with new IDs or DELETE/UPDATE operations by other processes can alter the dataset.

If business rules require processing the exact set present at start time, you can:
- Fix an `upperBound` ID;
- Materialize the ID list into a staging table;
- Use a suitable snapshot transaction (mind the cost);
- Attach a `batch_run_id`/claim state;
- Design idempotent processing.

### 10.6. Avoid Querying All Entities and Calling clear Mid-ResultList

If a `resultList` already contains 10,000 managed entities, calling `clear` mid-loop detaches every object remaining in the List. Modifying them after `clear` will not be dirty-checked.

This is a common logic bug:

~~~java
List<Product> products = query.getResultList();

for (int i = 0; i < products.size(); i++) {
    Product p = products.get(i);
    p.changePrice(...);

    if ((i + 1) % 500 == 0) {
        em.flush();
        em.clear();
        // Products not yet reached in the List
        // have also been detached!
    }
}
~~~

You must load **each page separately** or manage flush/clear so you do not detach entities that still need updating.

## 11. JDBC Batching and flush/clear Are Not the Same Mechanism

An important misconception: **Calling `em.flush()` every 100 entities means the database receives one JDBC batch of 100 statements.** This is **not guaranteed**.

### 11.1. Two Different Mechanisms

**JPA flush/clear** manages state lifecycle and when the provider synchronizes DML:

~~~text
500 managed Product instances
             |
          em.flush()
             |
   Provider builds SQL actions
             |
   JDBC statements / batches
             |
          Database
             |
          em.clear()
             |
   Context drops managed state
~~~

**JDBC batching** is the driver/provider mechanism that groups compatible statements to reduce overhead. Grouping still depends on:
- The Hibernate/JPA provider and configuration;
- The JDBC driver and dialect;
- Identity generation;
- Statement ordering;
- Entity types/column SQL shapes;
- Bind parameter limits;
- Batch insert/update strategy;
- Driver/server protocol.

Even when flushing by 500, the provider may send multiple batches of 50 statements, individual statements, or fail to batch at all.

### 11.2. Configuring Hibernate JDBC Batch Size

A common Hibernate property:

~~~properties
hibernate.jdbc.batch_size=50
~~~

With Spring Boot:

~~~properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
~~~

This is a **Hibernate provider property**, not a portable Jakarta Persistence API. It generally enables Hibernate to use JDBC batching when sending DML where applicable.

**Do not infer** from setting the property alone that the JDBC driver is definitely batching. Observe Hibernate statistics, JDBC proxy/batch metrics, or relevant logs in a test environment.

### 11.3. Comparing Three Numbers

Suppose:
- **`chunkSize=500`** for flush/clear;
- **`hibernate.jdbc.batch_size=50`**;
- **`transactionSize=5,000`** entities.

One flow could look like:

~~~text
Transaction A: 5,000 entities
    |
    +-- Chunk 1: 500 entities → flush → clear
    |        JDBC batches up to ~50 statements
    |
    +-- Chunk 2: 500 entities → flush → clear
    |        Similar JDBC batches
    |
    ...
    |
    +-- Chunk 10: 500 entities → flush → clear
    |
    +-- COMMIT transaction A
~~~

If switched to transaction-per-chunk of 500, every 500 entities gets its own COMMIT. Same chunkSize and JDBC batchSize, yet very different atomicity/rollback behavior.

### 11.4. order_inserts and order_updates

Hibernate provides commonly used settings:

~~~properties
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

When the provider groups INSERT/UPDATE statements of the same entity type/SQL shape together, the chance of combining them into a JDBC batch can increase. However, there are trade-offs:
- Extra action-sorting work;
- Business code should not rely on DML order;
- Foreign keys/cascades can constrain execution order;
- Changing lock ordering can affect deadlock patterns;
- Must be benchmarked on a realistic dataset.

Do not assume enabling both is always faster.

### 11.5. Entity Count Does Not Equal Statement Count

A simple Product may generate one INSERT. But if Product has:
- One-to-many children with cascade;
- Join-table rows;
- ElementCollection;
- Audit triggers;
- Versioning;
- Secondary tables;

then persisting one logical Product can generate **multiple SQL statements**. JDBC batch size counts compatible statements, not "50 aggregate roots."

### 11.6. SQL Shape Limitations

Hibernate may not batch two UPDATEs with different SQL shapes, for example:
- `UPDATE products SET price=? WHERE id=? AND version=?;`
- `UPDATE products SET active=? WHERE id=? AND version=?;`

A provider/dynamic-update strategy can emit different SQL shapes depending on dirty fields, reducing batching opportunities. Choosing between **`@DynamicUpdate`** (provider-specific) and batching must be measured in practice.

### 11.7. The Driver Can Rewrite Batches

Some JDBC drivers have options to rewrite batched INSERTs into multi-values syntax or optimize statement transmission. How this works depends on the DB/driver and SQL statement. Do not reuse the same JDBC URL flag across every database expecting the same result.

**In summary:** `em.flush()` is an ORM command, while `addBatch`/`executeBatch` is a JDBC concept. The provider decides whether and how to use JDBC batching.

## 12. ID Generation Strategy Determines INSERT Batching Capability

### 12.1. IDENTITY Often Makes Batching Harder

Entity:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

In many Hibernate configurations, the provider needs to execute the INSERT early to obtain the generated key from the database; this **can restrict or disable JDBC INSERT batching for entities using IDENTITY**.

Do not claim that no provider, DB, or Hibernate version can ever batch anything with IDENTITY, but recognize this as a common limitation and verify it empirically.

### 12.2. SEQUENCE and Pooled Allocation

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "product_seq_gen"
)
@SequenceGenerator(
    name = "product_seq_gen",
    sequenceName = "product_seq",
    allocationSize = 50
)
private Long id;
~~~

The Sequence strategy can allow the provider to know IDs before INSERT and is more favorable for JDBC batching. **`allocationSize`** can reduce ID-allocation round trips if the provider uses a compatible pooling/optimizer mechanism.

Notes:
- The database must support sequences;
- Sequence increment and optimizer have compatibility requirements;
- DDL migrations must match;
- ID gaps can occur, which are not necessarily bugs;
- Do not change a primary key strategy solely to optimize batching if it breaks data or compatibility.

### 12.3. TABLE Generator and AUTO

A **TABLE generator** uses an auxiliary table to allocate IDs, which can cause contention with multiple writers. **AUTO** lets the provider pick a strategy depending on provider/dialect.

Do not assume AUTO always resolves to SEQUENCE or IDENTITY across every system. If import performance is critical, verify the **effective generator** via metadata, SQL logs, and measurements.

### 12.4. UUID and Client-Generated IDs

An entity with a client-generated ID avoids having to INSERT just to fetch a generated key, yet:
- UUID index locality can affect INSERT/index cost;
- DB storage/PK size increases;
- Not all UUID variants have the same characteristics;
- The provider might still not batch due to SQL shape/cascades;
- Business ID formats should not be changed solely for a benchmark.

Generating IDs on the client is an architectural choice, not an automatic guarantee of throughput.

### 12.5. Measuring Sequence SELECT Statements

If every entity issues:

~~~sql
SELECT nextval('product_seq');
~~~

then a batch insert can still suffer ID-allocation overhead. Sequence pooling can reduce call frequency, provided optimizer/DDL compatibility and multi-writer architecture are verified.

### 12.6. Summary Table on IDs and Batching

| ID Strategy | Characteristic | Impact to Check |
|---|---|---|
| IDENTITY | DB returns key on INSERT | Can block batch INSERT |
| SEQUENCE | Can allocate ID before INSERT | Usually more favorable for batching |
| SEQUENCE pooled | Allocates a block of IDs | Reduces sequence calls, requires correct config |
| TABLE | Table stores generator state | Can create contention |
| AUTO | Provider chooses strategy | Must verify on actual dialect |
| Assigned/UUID | ID ready before INSERT | Does not automatically optimize other DML |

## 13. saveAll, saveAndFlush, and Repository Abstractions

### 13.1. saveAll Is Not Necessarily a Single SQL Bulk INSERT

Spring Data JPA has:

~~~java
productRepository.saveAll(products);
~~~

The name **`saveAll`** does not mean the provider immediately generates a multi-row SQL INSERT or a single JDBC batch. The implementation may save each entity individually, using `persist` or `merge` depending on entity state.

Performance still depends on transaction boundaries, ID strategy, Hibernate batching, flush mode, and the number of managed entities.

### 13.2. saveAll with a Very Large List Still Consumes Heap

~~~java
List<Product> products = parseAllMillionRows();
productRepository.saveAll(products);
~~~

Even with good batching settings, **the input List already holds one million Product objects**. If the repository returns an `Iterable`/`List` of saved entities, code may retain even more references.

Split input from the file/stream into small chunks and call a writer with a clear transaction policy. With one large transaction and direct EntityManager access, flush/clear as needed.

### 13.3. saveAndFlush Does Not Replace clear

~~~java
productRepository.saveAndFlush(product);
~~~

calls save and then flush per repository semantics; **it does not clear the persistence context**. Calling `saveAndFlush` on every row can increase flush frequency and reduce batching opportunities.

### 13.4. Do Not Flush After Every Single Entity Unless Needed

~~~java
for (Product p : products) {
    em.persist(p);
    em.flush();
}
~~~

This pattern can defeat DML grouping, increasing round trips and dirty-checking overhead. Instead, flush/clear after a reasonable chunk.

### 13.5. saveAll with Detached Entities Can Trigger merge

Spring Data JPA typically distinguishes new vs. existing entities. For entities that already have an ID, save may call **`merge`**. Merge has different semantics from `persist`:
- The returned managed instance may differ from the source object;
- The provider may need to load state to merge;
- The detached source does not become the managed instance itself;
- Risk of overwriting if the source is stale;
- `@Version` helps detect conflicts when applied properly.

For batch updates, do not use `saveAll` on detached objects as a "just overwrite the database" tool if the domain must prevent lost updates. Loading managed entities by ID and modifying them usually makes dirty checking clearer.

### 13.6. When to Use Repository Abstractions?

- Ordinary business CRUD: Spring Data Repository is very convenient.
- Large imports: a dedicated JPA adapter using EntityManager and a batching policy can help control memory/flushing.
- Updating millions of rows matching a predicate: consider JPQL bulk DML/native SQL if entity callbacks are not needed.
- Dedicated high-throughput inserts: JDBC batch/COPY/staging may fit better than JPA entity lifecycles.

Do not "throw out Spring Data JPA" just because of a small benchmark; identify the bottleneck first.

## 14. Bulk JPQL UPDATE/DELETE Is a Very Different Strategy from Entity Batching

If you need to update the same field across hundreds of thousands of rows:

~~~java
int updated = em.createQuery(
    """
    update Product p
    set p.active = false
    where p.active = true
    """
).executeUpdate();
~~~

this is a **JPQL bulk update**, not a load-managed-change-flush-clear loop.

### 14.1. Advantages of Bulk DML

- Fewer entity objects need to be loaded into the Java heap;
- Can avoid per-entity dirty checking;
- A single SQL statement (or a set depending on provider/dialect) can handle many rows;
- Often better than an `EntityManager.find` loop when one simple rule applies uniformly to a set.

### 14.2. Bulk DML Bypasses Certain Managed Entity Semantics

JPQL bulk UPDATE/DELETE typically **does not** process entities the way modifying each managed object does:
- Does not invoke per-entity lifecycle callbacks in the normal ORM manner;
- Does not apply cascades/entity graph traversal like a loop of `em.remove`;
- Does not automatically synchronize state of existing managed entities;
- Does not automatically increment `@Version` per entity under normal optimistic locking lifecycles unless the query/provider handles it explicitly;
- Query cache/L2 invalidation needs to be checked against the provider.

Thus bulk DML is only appropriate when the problem allows those semantics.

### 14.3. The Persistence Context Can Become Stale After Bulk DML

~~~java
Product p = em.find(Product.class, 42L);

// Bulk SQL/JPQL changes the row value in the DB.
em.createQuery(
    "update Product p set p.active = false"
).executeUpdate();

// p may still hold active=true in the context!
~~~

If you need to keep reading current entity state, clear/refresh/reload within a transaction that has appropriate visibility.

### 14.4. Flush Before Bulk DML If Related Pending Changes Exist

If the persistence context has pending entity changes, running a bulk update without considering flush/ordering can create unintended conflicts. You may need:

~~~java
em.flush();

int count = em.createQuery(
    """
    update Product p
    set p.active = false
    where p.id in :ids
    """
)
.setParameter("ids", selectedIds)
.executeUpdate();

em.clear();
~~~

**`selectedIds`** must be non-empty and the parameter count must fit the dialect. The snippet above is a pattern and does not guarantee every provider automatically handles empty IN lists or full invalidation.

### 14.5. Bulk UPDATE and @Version

If the application relies on `@Version` to detect conflicts, normal bulk UPDATEs do not automatically apply optimistic version increments. A statement like:

~~~java
int count = em.createQuery(
    """
    update Product p
    set p.active = false,
        p.version = p.version + 1
    where p.id in :ids
    """
)
.setParameter("ids", selectedIds)
.executeUpdate();
~~~

is only an example for a **numeric version** on a supporting DB/provider; you must still evaluate concurrency, filters/tenants, version policy, and exact JPA bulk update semantics. Do not treat this as a complete replacement for per-entity optimistic locking.

### 14.6. Bulk DELETE vs. Per-Entity em.remove

~~~java
em.createQuery(
    "delete from Product p where p.active = false"
).executeUpdate();
~~~

does not guarantee invoking `@PreRemove` or cascades along the usual entity remove path. For foreign keys, soft deletes, auditing, and business events, design explicitly.

### 14.7. Deciding Which Approach to Use

| Requirement | Entity Batching with flush/clear | Bulk JPQL / Native SQL |
|---|---|---|
| Each row has distinct business logic | Suitable | Hard to express |
| Needs lifecycle callbacks | More suitable | Typically skips per-entity callbacks |
| Needs cascades/graph consistency | Can be suitable | Must handle separately |
| Same field updated uniformly | Has overhead | Usually efficient |
| Per-row `@Version` checks | Built into managed lifecycle | Must be designed |
| Want to bound Java heap | Solved by chunking | Usually fewer entity objects |
| Needs DB-specific SQL optimization | Not always best | Native/JDBC may fit |

## 15. Hibernate StatelessSession: A Provider-Specific Option, Not Standard JPA

Hibernate provides **`StatelessSession`** in its proprietary API, designed for use cases that do not need full persistence-context semantics. It has important differences from `Session`/`EntityManager`:
- No first-level persistence context in the sense of a regular managed identity map;
- Does not rely on automatic dirty checking like managed entities;
- Cascade/interceptor/event/collection semantics can differ;
- Insert/update/delete operations must follow the Hibernate version's API.

**`StatelessSession` is not part of the Jakarta Persistence API.** Do not propose it as a drop-in replacement for `EntityManager` when the application relies on cascades, lifecycle listeners, optimistic locking, entity relationships, or business invariants.

If chosen, place it inside a Hibernate-specific infrastructure adapter and test behavior for your exact version. Compare it against **`EntityManager` + `flush/clear`**, JDBC batching, or native bulk SQL on real data.

## 16. When JPA Is Not the Right Choice for the Entire Pipeline

For millions of rows, tasks exist such as:
- COPY/bulk load into a staging table;
- Dialect-specific INSERT SELECT or MERGE/UPSERT;
- JDBC `PreparedStatement` batching;
- DB stored procedures;
- Partition/CTAS migrations;
- Streaming ETL with a bulk writer.

These approaches can be faster than loops of managed entities by omitting object-mapping/dirty-checking overhead. However, you take on responsibility for:
- Data validation;
- Transaction/rollback;
- Constraints;
- Idempotency;
- Auditing;
- Version columns;
- Cache invalidation;
- Event publishing/outbox;
- Security/tenant isolation.

**Performance optimization must never trade away mandatory invariants.**

## 17. Memory Growth: What Does flush/clear Solve and What Does It Not?

### 17.1. Sources of Memory Consumption

~~~text
JVM heap
  |
  +-- Input buffers / parsed DTOs
  +-- Managed entity instances
  +-- Persistence context identity map
  +-- Entity snapshots / dirty-check state
  +-- Pending actions / cascading graphs
  +-- Query result lists
  +-- Application output/metrics buffers
  +-- Other caches / thread state
~~~

`em.clear()` primarily addresses the part related to **managed entities/persistence context**. It does not:
- Remove DTOs from a large input List;
- Clear application collections still holding references;
- Close ResultSets/streams;
- Close network input;
- Immediately free the entire JVM heap;
- Shrink the database transaction log;
- Evict the second-level cache.

### 17.2. Heap Can Still Grow Despite Proper Clearing

Code like:

~~~java
List<ProductInput> allInputs = parseEntireFile();
importAll(allInputs, 500);
~~~

still retains every `ProductInput` in memory. For very large files, read record-by-record/stream:
- `BufferedReader` or a streaming CSV parser;
- Streaming `JsonParser`;
- Pages/chunks from a queue;
- Proper resource lifecycle closing;
- Backpressure so many chunks do not pile up in memory simultaneously.

### 17.3. GC Heap Is Not Resident Memory (RSS)

A heap dump/GC log may show objects are no longer reachable, while the OS still reports high process RSS due to JVM memory management, direct buffers, caches, or GC heuristics. Do not look only at Windows Task Manager/RSS to conclude `em.clear` has no effect.

Measure:
- Live heap after GC in benchmarks;
- Allocations/GC pauses;
- Persistence context entity count if exposed by provider metrics;
- Input buffers;
- JDBC/pool memory;
- Application collections.

### 17.4. Large Contexts Affect Flush Time

Dirty checking often inspects state associated with managed entities depending on provider strategy; many managed entities can increase flush cost. Hibernate can support bytecode enhancement/dirty tracking, yet object count and cascades still matter.

For long business batches, bounding context size is **one performance component**. Never promise a fixed speedup factor without benchmarking.

### 17.5. em.clear Does Not Clear the L2 Cache

L2 and query caches (if enabled) have their own lifespan/region/invalidation. Clearing L1 is not equivalent to:

~~~java
emf.getCache().evictAll();
~~~

And you should not call `evictAll` after every chunk just to save L1 memory; doing so can cause cache misses and unnecessary database load.

## 18. How to Choose chunkSize and Transaction Size?

No single value fits every project. A two-column entity differs greatly from an aggregate with 20 children and multiple collections.

### 18.1. Start from a Reasonable Value and Measure

Numbers such as **50, 100, 250, 500, 1,000** can be used as **experimental starting points**, not default production recommendations. For some workloads, tiny chunks increase flush overhead; oversized chunks increase memory, latency, and rollback duration.

Use:
- The same dataset/fixtures;
- The same DB/driver/provider versions;
- The same connection pool size;
- The same indexes/triggers;
- The same transaction policy;
- The same warmup;
- Multiple runs with percentiles, rather than picking the best single run.

### 18.2. Metrics to Measure

| Metric | Why It Matters |
|---|---|
| Rows/second | Actual throughput |
| P50/P95/P99 chunk latency | Do not look only at aggregate throughput |
| Heap live set / allocation | Memory pressure |
| GC pause / GC frequency | Affects latency |
| Hibernate flush count/time | ORM synchronization overhead |
| Entity insert/update/delete count | Actual workload |
| JDBC batch execution count/size | Is batching actually happening? |
| SQL statement count | N+1/query per row? |
| Database CPU/I/O/WAL | Is the DB the bottleneck? |
| Lock wait/deadlock | How long transactions hold locks |
| Connection acquisition time | Pool saturation |
| Transaction duration | Rollback/timeout exposure |
| Error rate/retry rate | Is correctness preserved? |

### 18.3. Example Benchmarking Matrix

| Experiment | Flush/clear Chunk | JDBC Batch Config | Transaction Policy | What to Evaluate |
|---|---:|---:|---|---|
| A | Not explicitly | 0 or disabled | Whole file | Heap/GC baseline |
| B | 100 | 0 or disabled | Whole file | Benefit from L1 management alone |
| C | 100 | 50 | Whole file | Incremental benefit of JDBC batching |
| D | 500 | 50 | Whole file | Whether larger chunk helps |
| E | 500 | 50 | Per chunk commit | Transaction overhead/partial success |
| F | 1,000 | 100 | Per business window | DB saturation, lock time |

This table does not assert that C/D/E/F are always fastest; it helps design measurements that isolate factors.

### 18.4. Flushing Too Frequently

With `chunkSize=1`:

~~~java
for (ProductInput input : inputs) {
    em.persist(new Product(input.sku(), input.price()));
    em.flush();
    em.clear();
}
~~~

This can increase:
- Flush calls;
- JDBC round trips;
- SQL execution overhead;
- Total runtime;
- Network latency sensitivity.

However, cases exist where each row must immediately validate a DB constraint; that is a different business requirement from bulk throughput.

### 18.5. Overly Large Chunks

With `chunkSize=100,000`:
- Context retains many objects;
- GC may increase;
- Large flushes can be slow;
- A failure late in the chunk makes diagnosing the bad row difficult;
- Database transactions hold resources longer depending on commit policy;
- Actual SQL batches may still be much smaller than `chunkSize`.

Choose chunk size by benchmarking, not by targeting maximum heap capacity.

### 18.6. Transaction Size Is Independent of Chunk Size

One option:
- Flush/clear every 200 entities;
- Commit every 2,000 entities and open a new transaction.

However, if using a Spring container-managed EntityManager, do not call `tx.commit` directly inside a `@Transactional` method. Organize transaction boundaries via services/`TransactionTemplate`.

### 18.7. Is Adaptive Chunk Sizing Necessary?

A pipeline could shrink chunks when heap/DB latency spikes. However, dynamic strategies add complexity:
- Metrics have lag;
- Changing chunk sizes makes checkpoints harder to predict;
- Error recovery must preserve semantics;
- Transaction atomicity must not silently change outside the business contract;
- Easily causes oscillation.

Apply adaptive sizing only after establishing a baseline and understanding the bottleneck; a well-tested fixed chunk size is usually easier to operate.

## 19. Transactions, Locks, and Database Pressure

Flush/clear helps the ORM manage object state, yet **the database transaction still governs lock and rollback scope**.

### 19.1. Flush Does Not Release Already Held Database Locks

~~~text
BEGIN
  UPDATE 500 rows
  FLUSH
  CLEAR
  UPDATE 500 rows
  FLUSH
  CLEAR
COMMIT
~~~

Under many database/isolation configurations, locks from UPDATEs can remain held until transaction end. **`clear` does not send UNLOCK.** Thus, one transaction containing 100 flushes can still block other transactions for a long time.

### 19.2. Long Transactions Increase Blast Radius

If a single transaction encompasses all 2 million updates:
- An error near the end can roll back vast amounts of work;
- DB transaction log/undo can grow;
- Deadlocks or timeouts can occur;
- Replication lag can rise in some infrastructures;
- Progress tracking and resumption become harder.

Committing per chunk shrinks rollback scope at the cost of partial success. This is a **data consistency decision**, not merely memory tuning.

### 19.3. Lock Ordering and Deadlocks

Two workers updating Products in opposite orders:

~~~text
Worker A: locks Product#10 → waits for Product#20
Worker B: locks Product#20 → waits for Product#10
~~~

can deadlock. To reduce risk:
- Sort IDs in a stable order before updating;
- Keep transactions short;
- Avoid reading/modifying unrelated rows;
- Partition workloads to prevent overlap;
- Use bounded retries on a new transaction when the DB reports deadlock.

Hibernate's **`order_updates=true`** can affect SQL ordering, but it does not replace a concurrency plan grounded in business aggregates.

### 19.4. Isolation and Snapshots

A batch reading Products in a `REPEATABLE READ`/`SNAPSHOT` transaction may see a fixed snapshot while other workers make updates. When committing per chunk, each new transaction can observe a different state.

Clarify requirements:
- Consistently scan a dataset as of time T;
- Accept newly updated state in each chunk;
- Block concurrent writers;
- Use version checks and retries.

You cannot apply a single isolation level to every import/repair job without reviewing business semantics.

### 19.5. Transaction Timeouts

Spring or the JPA provider can set transaction/query timeouts, the database has lock/statement timeouts, and the pool has acquisition timeouts. Each behaves differently.

If a job times out on chunk 50, shrinking `chunkSize` might help, or might not:
- Query plan may be the issue;
- Transaction may still be too long;
- Pool may be exhausted;
- Lock contention on a single row;
- Database I/O saturation;
- Heavy triggers/index maintenance.

Trace the specific cause before tuning.

### 19.6. Do Not Fix Failures Simply by Increasing Timeouts

Increasing timeouts without shrinking the lock footprint or fixing SQL can jam the system longer. Analyze DB wait events, deadlocks, execution plans, and transaction durations.

## 20. Cascades, Associations, and Entity Graphs in Chunk Processing

A Product has a Category, Tags, PriceHistory, or stock records. A batch is no longer "one entity equals one INSERT."

### 20.1. Cascade Persist

~~~java
@Entity
public class Order {

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();
}
~~~

`em.persist(order)` can schedule INSERTs for both Order and OrderLine. If one chunk holds 500 Orders, total managed entities can be in the thousands.

**Chunking by root count** does not accurately reflect heap or SQL count. If each Order has 1,000 lines, a chunk of 500 roots may be far too large.

### 20.2. Do Not Clear Between Parent and Children Before the Graph Is Complete

~~~java
Order order = new Order(...);
em.persist(order);

em.flush();
em.clear();

// After clear, order is detached.
// Adding a line to order in Java and expecting
// cascade persist to run automatically at commit is wrong.
order.addLine(new OrderLine(...));
~~~

Complete the aggregate/cascade before flush/clear, or use a strategy to reload/attach managed references properly.

### 20.3. Two Chunks Referencing the Same Category

If Category already exists, do not persist a new Category for every Product.

You can use:

~~~java
Category categoryRef = em.getReference(
    Category.class,
    categoryId
);

Product product = new Product(...);
product.setCategory(categoryRef);
em.persist(product);
~~~

This example assumes `Product` has a `setCategory` method and matching `@ManyToOne` mapping. `getReference` returns a managed reference/proxy depending on the provider, and a nonexistent reference ID may only fail later. A DB FK constraint remains necessary.

After **`em.clear()`**, the old `categoryRef` may be detached; in the next chunk obtain a fresh reference in the current context instead of reusing an old managed Java proxy/reference across chunks.

### 20.4. getReference Is Not a Way to Bypass Validation

If `category_id` does not exist in the database, `getReference` may not query the DB immediately; failure can happen upon field access or FK flush. Do not treat this API as proof of a valid reference, and do not use it to skip authorization/tenant isolation.

### 20.5. orphanRemoval and clear

An aggregate:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

When modifying the collection, JPA can schedule INSERT/DELETE/UPDATE. Calling `em.clear()` before flush can discard pending orphan-removal changes. If the graph becomes detached mid-operation, subsequent edits may not be dirty-checked.

### 20.6. N+1 Queries Still Exist

A batch update:

~~~java
for (Product product : products) {
    String name = product.getCategory().getName();
    // ...
}
~~~

can emit an extra SELECT per Category if lazy associations are accessed suboptimally. Flush/clear does not fix N+1; in fact, clearing frequently can force the provider to reload the same data repeatedly.

Separate solutions:
- Projection queries;
- Controlled `JOIN FETCH`;
- `EntityGraph`;
- Provider-appropriate batch fetching;
- Caching read-only reference data when freshness policy allows;
- Preloading small lookup dictionaries/tables into a separate map when appropriate.

### 20.7. Fetch Join Collections and Pagination

Paginating in JPQL with collection fetch joins can produce duplicate rows or force the provider to paginate in memory. Do not use a giant collection `JOIN FETCH` query hoping `em.clear` will save heap.

One strategy:
1. Page root entity IDs;
2. Load the graph for the exact IDs in the chunk;
3. Transform;
4. Flush/clear;
5. Continue via keyset.

### 20.8. Audit Callbacks and Listeners

With `@PrePersist`/`@PreUpdate`, callbacks still execute under normal entity lifecycles. A callback that loads associations or calls external services can hurt throughput or cause unintended side effects during a batch.

If auditing/outbox is needed, ensure:
- DB operations share the same transaction;
- Events are not published prior to commit;
- Callbacks do not turn into per-row queries/service calls;
- Provider-specific event handling has tested behavior.

### 20.9. Parent–Child Graphs When Primary Keys Are Not Yet Assigned

With an IDENTITY generator, a parent ID may appear only after INSERT; with SEQUENCE, it can be allocated earlier. When creating children, do not assume every generated ID strategy behaves identically. Map associations properly and let the provider manage FKs through mappings rather than reading IDs before assignment.

## 21. @Version and Chunked Updates

### 21.1. Optimistic Locking Protects Against Stale Updates

~~~java
@Version
private Long version;
~~~

When a Product is loaded at `version=5` and another actor commits `version=6`, the batch's flush can throw **`OptimisticLockException`** if the provider updates against the old version.

This prevents silent overwrites, yet requires a clear recovery policy.

### 21.2. One Row Failure Can Roll Back the Entire Chunk

If 500 rows are updated in one transaction, an optimistic conflict on row 379 can roll back the transaction. Do not try to continue from row 380 inside the failed persistence context/transaction.

Options:
- Retry the whole chunk in a new transaction;
- Use smaller chunks when conflict rates are high;
- Isolate conflicting rows to quarantine/review per clear policy;
- Re-fetch current state and reapply business intent;
- Use conditional SQL when aligned with business rules.

### 21.3. Retrying a Detached Snapshot Verbatim Is Dangerous

Semantically wrong:

~~~java
catch (OptimisticLockException ex) {
    repository.saveAll(oldDetachedProducts);
}
~~~

If detached Products contain stale state, retrying verbatim can keep failing or overwrite newer data if code tampers with version numbers. Reload **current managed entities** and re-evaluate business intent.

### 21.4. Bulk Updates with Concurrent Writers

A price-recalculation batch and a manual price-update API may both write to Product. If the batch acts on an old price snapshot, decide:
- Does manual override take precedence?
- Should the batch recalculate against the new price?
- On conflict, retry or skip?
- Is a `version`/`updated_at` predicate needed?
- Is locking by SKU/id required?

`flush/clear` does not answer these questions; it only helps manage ORM state.

### 21.5. External SQL Writers and Version

If an ETL updates `price` via direct SQL without **incrementing `version`**, JPA optimistic locking may fail to detect conflicts. When multiple writers exist, maintain a consistent versioning/concurrency contract across every write path, not just entity annotations.

## 22. Reading Data by Page or by Stream?

### 22.1. getResultList Across an Entire Table Is Risky

~~~java
List<Product> all = em.createQuery(
    "select p from Product p",
    Product.class
).getResultList();
~~~

With millions of rows, both the List and persistence context can become huge. Calling `em.clear()` **after loading everything** does not undo the peak memory already consumed.

### 22.2. Keyset Pagination by ID

~~~java
List<Long> ids = em.createQuery(
    """
    select p.id
    from Product p
    where p.id > :lastId
      and p.id <= :upperBound
    order by p.id
    """,
    Long.class
)
.setParameter("lastId", lastId)
.setParameter("upperBound", upperBound)
.setMaxResults(chunkSize)
.getResultList();
~~~

Fixing `upperBound` at job start can bound the scanned ID range. However, it does not guarantee that rows below `upperBound` remain unchanged or still exist during execution.

### 22.3. Avoid OFFSET When the Predicate Is Mutated by the Job

If a job selects `active=true` and turns each processed record to `active=false`, subsequent `OFFSET` pages can skip rows. Keyset over a stable key is usually more suitable.

### 22.4. getResultStream and Cursors Do Not Always Save Memory

JPA offers `getResultStream`; the provider can execute it via a JDBC cursor/streaming or materialize data depending on implementation. Underneath it still depends on fetch size, transaction, and driver.

Therefore:

~~~java
try (Stream<Product> stream = query.getResultStream()) {
    stream.forEach(...);
}
~~~

is not a guarantee that every provider loads only a few rows at a time. If the provider materializes a List or retains managed entities, heap can still grow.

### 22.5. Clearing While Iterating a Stream Requires Careful Testing

If a stream holds an open ResultSet/cursor, calling `flush/clear` mid-stream can interact with provider session state, lazy loading, DB cursors, auto-flush, or transaction handling. **Do not claim a stream+clear pattern is portably safe across every provider.**

For predictable behavior, keyset ID paging + loading/updating one chunk is usually easier to control.

### 22.6. Never Share One EntityManager Across Threads

`EntityManager` is not thread-safe. For parallel imports:
- Each worker uses its own transaction/context;
- Never share managed entities across workers;
- Partition IDs/SKUs without overlap;
- Cap concurrency to connection pool and DB capacity;
- Prevent duplicate processing via claims/idempotency;
- Avoid inconsistent lock ordering that leads to deadlocks.

Do not let 8 threads call `em.persist` and `em.clear` on the same EntityManager.

## 23. Backpressure and Parallelism

### 23.1. More Workers Does Not Always Mean Faster

If one worker handles 10,000 rows/s and the database is already near I/O limits, scaling to 10 workers can:
- Reduce throughput;
- Increase lock contention;
- Exhaust the connection pool;
- Increase deadlocks;
- Increase WAL/redo pressure;
- Increase GC/CPU;
- Degrade online workload latency.

Measure at the DB bottleneck and compare against user-facing SLAs.

### 23.2. Bound the Chunk Queue

A producer parsing a file faster than consumers write to the DB can pile up thousands of chunks in heap. Use bounded queues, backpressure, and worker limits to keep memory bounded.

~~~text
Streaming parser
      |
      v
Bounded queue (e.g., max 8 chunks)
      |
      v
1..N workers
each with its own EntityManager/transaction
      |
      v
Database connection pool
      |
      v
Database
~~~

### 23.3. Concurrency Must Not Break Ordering/Idempotency

If Product#42 has two sequential updates in a file:
- `price=100`;
- `price=200`;

sending them to two parallel workers could let `UPDATE price=100` run after `price=200`, violating input semantics.

You must:
- Partition by entity key;
- Preserve order within each partition;
- Deduplicate/enforce last-write-wins with version/timestamp policy;
- Or collapse duplicate updates before writing.

### 23.4. Do Not Scale Workers Beyond Pool Capacity

For example, with 16 workers and a pool max of 8 connections, workers end up waiting on connections. If transactions also acquire secondary connections (`REQUIRES_NEW`), pressure worsens.

Tune worker count, pool size, and DB capacity together; do not treat every added thread as automatic throughput gain.

## 24. Read-Only Transactions and Batch Writes

### 24.1. @Transactional(readOnly=true) Is Not for Batch Writes

~~~java
@Transactional(readOnly = true)
public void importProducts(...) {
    em.persist(...);
}
~~~

Some transaction managers/providers treat `readOnly` as an optimization hint/flush-mode adjustment; the database may reject writes if the transaction is genuinely read-only. Do not put `readOnly=true` on a method that needs INSERT/UPDATE/DELETE.

### 24.2. Read-Only Phase and Write Phase

A job can:
1. Run a read-only transaction to read IDs/projections;
2. Run a write transaction per chunk;
3. Commit and record a checkpoint.

When transactions are separated, rows can change between read and write. Use version/business predicates to guard expected state.

### 24.3. Do Not Use Provider-Specific MANUAL Flush Mode as an Unconditional Optimization

Hibernate offers flush modes beyond the standard JPA values. Turning off auto-flush aggressively can prevent entity writes from syncing if a developer forgets an explicit flush. If using a provider-specific flush mode, confine it to an infrastructure adapter and test semantics thoroughly.

## 25. Handling Failures Within a Chunk

A chunk can fail due to duplicate SKU, NOT NULL/CHECK/FK violations, optimistic conflicts, deadlocks, lock timeouts, connection drops, mapping errors, or JDBC batch exceptions. Recovery depends on the **failure nature** and **transaction scope**.

### 25.1. Do Not Catch Flush Exceptions and Keep Going

Wrong:

~~~java
for (ProductInput input : inputs) {
    em.persist(new Product(input.sku(), input.price()));

    if (++count % chunkSize == 0) {
        try {
            em.flush();
        } catch (PersistenceException ex) {
            log.warn("Skipping bad chunk", ex);
        }
        em.clear();
    }
}
~~~

After a flush failure, the transaction may be rollback-only or the DB transaction aborted. **`em.clear` does not make a broken transaction clean again.** Roll back or let the transaction manager handle the error, then open a fresh transaction/context when retry policy permits.

### 25.2. One Error Does Not Necessarily Affect Just One Row

If a JDBC batch has 50 INSERT statements and statement 37 violates UNIQUE, the driver may throw `BatchUpdateException`. Earlier statements may have executed yet remain **uncommitted**. With transaction-per-chunk, rollback discards the chunk's uncommitted changes.

Do not infer from `BatchUpdateException` update counts that 36 entities were durably persisted.

### 25.3. Classifying Permanent vs. Transient Failures

| Error | Typical Nature | Handling Direction |
|---|---|---|
| Duplicate SKU | Uniqueness violation | Deduplicate, skip/reject per business rules |
| NOT NULL/CHECK | Invalid data | Validate/quarantine/fix input |
| FK invalid | Missing reference/race | Fix load order/relationship |
| Optimistic conflict | Stale snapshot | Reload/recompute/retry per policy |
| Deadlock | Transaction concurrency | Roll back, bounded retry in new transaction |
| Serialization failure | Snapshot concurrency | Retry entire unit of work if safe |
| Lock timeout | Contention | Investigate locks, bounded retry if suitable |
| Query timeout | Query/DB load | Do not retry blindly |
| Connection failure | Infrastructure, possibly unknown outcome | Idempotency/reconciliation |
| Mapping/schema mismatch | Code/migration bug | Fix deployment |

A permanent error will not disappear by reducing `chunkSize`. A transient error should not be retried infinitely.

### 25.4. Bisecting a Chunk to Isolate Bad Rows When Business Allows

When saving valid rows and isolating bad rows is acceptable:
1. Write a chunk of 500 rows in transaction A.
2. On failure, roll back transaction A.
3. Split the chunk in two halves.
4. Try each half in a **new transaction**.
5. Subdivide further as needed.
6. Quarantine the bad row with source offset and category.
7. Commit only valid parts per contract.

**Warning:** Not every error belongs to a single isolated row. Two rows with duplicate SKUs might each look valid alone while violating UNIQUE together. Input order/dependencies can matter. A deadlock is not a bad row. If commit outcome was unknown, retrying already-committed portions can produce duplicates.

Bisecting is a **conditional** technique, not a default handler.

### 25.5. What Should Quarantine Store?

An error table/file can record:
- Import run ID;
- Row number/source offset;
- Protected business key;
- Stable error category;
- Validation fields;
- Retry status/attempt count;
- Correlation ID;
- Schema/parser version.

Do not log raw SQL exceptions or full sensitive payloads. On reprocessing, check idempotency and input version.

### 25.6. Validate Before Persistence to Reduce Failures

~~~java
for (ProductInput input : chunk) {
    validateInput(input);
}

for (ProductInput input : chunk) {
    em.persist(new Product(input.sku(), input.price()));
}

em.flush();
~~~

Java validation catches bad input early, yet **does not replace database constraints**. UNIQUE can still race with another transaction.

### 25.7. Rollback Does Not Undo Every Side Effect

If a service sends an email or publishes a message before commit, a DB rollback cannot retract that email/event. For important batches, use a transactional outbox or publish-after-commit strategy with idempotent processing.

### 25.8. Unknown Commit Outcome

A connection can drop during COMMIT. The database may have committed without the caller receiving acknowledgment. Do not mark the chunk failed and INSERT again unless you have idempotency keys, `importRunId`/`chunkId`, reconciliation, and a mechanism to verify committed state.

## 26. Checkpoint, Resume, and Idempotency

### 26.1. Checkpoints Must Align with Transaction Outcome

~~~text
BEGIN transaction chunk#15
  INSERT/UPDATE Products
  FLUSH
  Record chunk#15 processed status in DB (if same resource)
COMMIT
       |
       v
  Chunk#15 durable
       |
       v
  May start chunk#16
~~~

If the checkpoint lives in a separate system, a crash can occur between DB COMMIT and checkpoint write. Reconciliation or a consistent protocol is needed.

### 26.2. A Chunk-Tracking Table

~~~sql
CREATE TABLE import_chunks (
    run_id VARCHAR(100) NOT NULL,
    chunk_id BIGINT NOT NULL,
    start_offset BIGINT NOT NULL,
    end_offset BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (run_id, chunk_id)
);
~~~

Record progress **in the same transaction as domain rows** whenever possible. UNIQUE `run_id`/`chunk_id` helps detect reprocessed chunks, though business idempotency is still needed if individual row processing has other side effects.

### 26.3. Sources Must Have Stable Versioning

An offset checkpoint like `offset=10,000` is meaningful only if the source does not mutate or has an immutable hash/version. If a file is edited and a row inserted before the offset, resuming can skip or duplicate rows.

Record source ID/hash, parser version, run parameters, last committed chunk, and `upperBound`/keyset cursor when reading from the DB.

### 26.4. UPSERT Does Not Automatically Resolve Business Conflicts

If a file contains two different updates for the same SKU, an UPSERT statement may let the later row win per SQL execution order, yet **that does not prove it is the right business rule**. Define a version/ordering/deduplication policy.

### 26.5. Partial Progress Must Be Reported Clearly

If 20 chunks committed, chunk 21 failed, and remaining chunks did not run, job status must report **partial success**, not all-success. On retry, distinguish committed row counts from rows merely parsed or flushed.

### 26.6. Exactly-Once Does Not Come from flush/clear

Systems subject to retries, duplicate message delivery, and unknown commit outcomes commonly rely on **at-least-once processing + idempotent side effects**. Do not promise exactly-once just because each chunk calls `em.flush` and `tx.commit`.

## 27. Spring Batch and Chunk-Oriented Processing

**Spring Batch** is a framework providing readers, processors, writers, step execution, job repository, restart, skip/retry, and partitioning. It is **not something you get automatically** just by calling `em.flush`/`em.clear`.

~~~text
ItemReader → ItemProcessor → ItemWriter
     |            |             |
     +---------- Chunk N --------+
                    |
                    v
             Transaction commit
                    |
                    v
               Job progress
~~~

Chunk size in Spring Batch usually relates to a step's transaction commit boundary per configuration, while exact buffering/retry/writer lifecycle details depend on the Spring Batch version.

### 27.1. JpaItemWriter and Versions

Spring Batch provides JPA item-writer support in matching versions. How flush/clear/persist/merge behave can vary by version and configuration. **Do not assume your current writer clears the exact same way described in an article written for a different version**; check the API and test its lifecycle.

### 27.2. Restartability Does Not Replace Idempotency

Job repository/checkpointing supports resume, yet does not solve every scenario:
- DB commit followed by crash before external checkpoint;
- Source mutation;
- External side effects outside the transaction;
- Duplicate business keys;
- Rows retried multiple times.

### 27.3. When to Choose a Framework?

Choose Spring Batch when jobs need multiple steps, restart/resume, retry/skip, partitioning, monitoring, and complex pipelines. For a simple import of a few thousand rows, a transaction-per-chunk service may suffice.

## 28. Measuring Performance Against End-to-End Goals

### 28.1. You Must Measure Flush and Commit

If you time only the `for` loop calling `em.persist`, you may miss the most expensive SQL work deferred until flush/commit.

~~~java
long start = System.nanoTime();

for (ProductInput input : chunk) {
    em.persist(new Product(input.sku(), input.price()));
}

em.flush();

long elapsedNanos = System.nanoTime() - start;
double elapsedMillis = elapsedNanos / 1_000_000.0;
~~~

The snippet above measures `persist` + `flush`, **not `commit`** if `tx.commit` is not included. When targeting end-to-end throughput, measure commit and checkpointing at transaction boundaries.

### 28.2. Do Not Log a Message per Row

~~~java
log.info("Persisted {}", product.getSku());
~~~

inside a loop of millions of rows causes heavy I/O overhead, balloons log volume, and exposes data. Replace with per-chunk summaries:
- Rows processed/committed;
- Duration;
- Error category;
- Import run/chunk IDs.

### 28.3. Benchmarks Need Representative Data

- JVM/JIT warmup;
- Connection pool;
- Warm/cold DB cache;
- Index sizes;
- Uniqueness distribution;
- Entity graph/cascades;
- Concurrent requests;
- Realistic transaction durations.

Do not compare a benchmark on an empty DB against production with many indexes/triggers and conclude throughput will match.

### 28.4. Throughput Alone Is Not Enough

A configuration with higher rows/sec but severe P99 chunk latency, lock waits, or connection pool pressure may be unsuitable for an online system. Use multiple metrics and SLAs to decide.

## 29. Observability and Hibernate Statistics

### 29.1. Observing Entity Counts and Flush Behavior

When using Hibernate, statistics can be enabled per configuration/provider version, e.g. with the common property:

~~~properties
hibernate.generate_statistics=true
~~~

In Spring Boot:

~~~properties
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Which metrics are exposed and their overhead depend on the Hibernate version. Use during development/benchmarking or enable cautiously in production.

### 29.2. Useful Signals

- Entity inserts/updates/deletes;
- Flush count;
- JDBC prepared statement count;
- JDBC batching execution/size if instrumentation provides it;
- Second-level cache hit/miss where relevant;
- Query execution statistics;
- Persistence context managed entity count via provider API if available;
- Transaction commits/rollbacks;
- GC heap and allocation;
- DB CPU/I/O/WAL/lock waits.

**Statement count does not equal network round-trip count**: JDBC batching and the driver can combine statements.

### 29.3. Flush Count Does Not Equal Commit Count

A transaction of 10 chunks can call `em.flush` 10 times while **committing only once**. Do not infer commit counts from flush metrics.

### 29.4. N+1 Queries Are a Separate Bottleneck

If a batch needs category names, SQL SELECT count can scale with Product count. Flush/clear does not fix N+1; frequent clearing can even force the same Category to be reloaded repeatedly. Tune query shape/preloading/batch fetching as appropriate.

### 29.5. Metric Labels Need Bounded Cardinality

Do not put raw SKUs, Product IDs, or SQL statements containing parameters into metric labels. Use operation, error category, chunk status, and transaction policy.

## 30. Recovery in Transaction-per-Chunk

### 30.1. Chunk N Fails

Suppose:
- Chunks 1–10 committed;
- Chunk 11 failed;
- Chunk 12 has not run.

Workflow:
1. Keep 1–10 as committed;
2. Roll back chunk 11 and close/discard the broken context;
3. Record error category and source offset;
4. Decide to quarantine, fix input, or retry;
5. For retry, open a fresh transaction/context;
6. Verify idempotency if commit outcome could be unknown;
7. Resume from a valid checkpoint.

Never call `em.clear` to "roll back" already committed chunks. Correcting committed data requires dedicated business **compensation/reversal**.

### 30.2. Skipping Invalid Rows Differs from Retrying Transient DB Errors

- Invalid CSV row → quarantine per policy;
- Duplicate SKU → skip, update, or reject per contract;
- Missing FK → may need parent imported first;
- Optimistic conflict → reload/resolve;
- Deadlock → bounded retry in new transaction;
- Connection failure → distinguish commit outcome.

Catching every Exception and continuing can turn DB incidents into false "completed" reports.

### 30.3. Retries Must Wrap the Entire Transaction

~~~text
Attempt #1:
    BEGIN transaction A
    writeChunk(chunk)
    FLUSH
    DEADLOCK
    ROLLBACK

Backoff outside transaction

Attempt #2:
    BEGIN transaction B (new)
    read current state if updating
    writeChunk(chunk) idempotently
    FLUSH
    COMMIT
~~~

Do not reuse the old persistence context after a flush failure.

### 30.4. Cancellation/Shutdown

When a job is cancelled:
- Stop accepting new chunks;
- Finish or roll back the current transaction per policy;
- Close input/output streams;
- Release the EntityManager/connection;
- Persist a durable checkpoint;
- Never mark an in-flight chunk as committed before commit;
- Support resuming via idempotency.

## 31. Deleting Entities in Chunks

Deleting Products individually when JPA cascades and lifecycle callbacks are required:

~~~java
long processed = 0;

for (Long id : productIds) {
    Product product = em.find(Product.class, id);

    if (product != null) {
        em.remove(product);
    }

    processed++;

    if (processed % chunkSize == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
em.clear();
~~~

Conditions:
- EntityManager is inside a write transaction;
- `em.remove` requires a managed entity;
- FK constraints can block DELETE;
- `CascadeType.REMOVE`/`orphanRemoval` can emit multiple SQL statements;
- `@PreRemove` may run;
- `clear` can detach unrelated managed objects;
- A long transaction still holds locks/rollback scope.

If bulk-deleting by predicate without needing callbacks/cascades, bulk JPQL DELETE may be faster, though its semantics differ from per-entity `em.remove`.

## 32. Streaming a Large File into a Chunk Writer

An application skeleton reading a file chunk by chunk without holding the entire input in memory:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public long importCsv(
        Path file,
        int chunkSize,
        ProductChunkWriter writer) throws IOException {

    if (chunkSize <= 0) {
        throw new IllegalArgumentException("chunkSize");
    }

    long committed = 0;

    try (BufferedReader reader =
             Files.newBufferedReader(file)) {

        List<ProductInput> chunk = new ArrayList<>(chunkSize);
        String line;

        while ((line = reader.readLine()) != null) {
            ProductInput input = parseCsvLine(line);
            // validateInput(input) if needed.

            chunk.add(input);

            if (chunk.size() == chunkSize) {
                committed += writer.write(chunk);
                chunk.clear();
            }
        }

        if (!chunk.isEmpty()) {
            committed += writer.write(chunk);
        }
    }

    return committed;
}
~~~

**Limitations:**
- This is a skeleton. You need a real `parseCsvLine` implementation handling quotes/escapes/headers/encoding. Do not use `line.split(",")` as a general CSV parser.
- `writer.write` must be a chunk writer with a **clear transaction boundary**, such as a `@Transactional` Spring bean called through a proxy.
- The writer must process the chunk **synchronously** and retain no reference to the List after returning. If the writer is asynchronous, `chunk.clear()` will mutate the buffer while a worker still reads it; transfer ownership or copy immutably instead.
- If the writer fails, `committed` only reflects chunks that returned successfully; crash recovery requires durable checkpointing/idempotency.
- The import file needs a source version/checksum if offsets are used for restarts.

## 33. Integration Tests: Verifying flush/clear and Transactions

Testing against a real database verifies provider semantics rather than relying solely on reading code.

### 33.1. Base Setup

- PostgreSQL/Testcontainers or a production-like DB;
- Compatible Jakarta Persistence provider/driver;
- Matching `products` + sequence migrations;
- Product entity with UNIQUE SKU and `@Version`;
- Resource-local `EntityManagerFactory` or clear Spring transaction environment;
- Fixtures created and cleaned up;
- Tests use a fresh transaction to verify commits;
- Never run against a production database.

### 33.2. Test That clear Detaches Entities

~~~java
@Test
void clearDetachesManagedProducts() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Product p = new Product(
            "SKU-" + UUID.randomUUID(),
            new BigDecimal("100.00")
        );

        em.persist(p);
        assertTrue(em.contains(p));

        em.flush();
        em.clear();

        assertFalse(em.contains(p));
        tx.rollback();

    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }
}
~~~

This test verifies **managed → detached**. Do not infer from `assertFalse` that the Java object was GC'd or that L2 cache was evicted.

### 33.3. Test That flush Is Not Commit

~~~java
@Test
void flushThenRollbackDoesNotCommitProduct() {
    String sku = "SKU-" + UUID.randomUUID();

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        em.persist(
            new Product(sku, new BigDecimal("100.00"))
        );
        em.flush();

        tx.rollback();
    } finally {
        if (tx.isActive()) {
            tx.rollback();
        }
        em.close();
    }

    EntityManager check = emf.createEntityManager();
    try {
        Long count = check.createQuery(
            """
            select count(p)
            from Product p
            where p.sku = :sku
            """,
            Long.class
        )
        .setParameter("sku", sku)
        .getSingleResult();

        assertEquals(0L, count);
    } finally {
        check.close();
    }
}
~~~

This test distinguishes flush from commit. The verification query uses a new EntityManager after rollback.

### 33.4. Test a Non-Divisible Final Chunk

For example, 1,050 rows with `chunkSize=200`:
- 5 full chunks of 200;
- Final chunk of 50;
- Result must have all 1,050 rows after commit.

If code forgets the final `em.flush`/commit or drops the remainder chunk in the caller, this test catches it. Do not test only inputs divisible by `chunkSize`.

### 33.5. Test All-or-Nothing in One Transaction

A batch of 100 Products with a duplicate SKU at row 75. With **one transaction for the whole file**:
1. Catch the exception from flush/commit;
2. Roll back;
3. Using a new context, verify zero imported Products from the batch exist;
4. Verify pre-existing rows remain intact.

### 33.6. Test Partial Success with Transaction-per-Chunk

Set up:
- Chunk#1: 100 valid Products;
- Chunk#2: contains a duplicate SKU;
- Chunk#3: not yet executed.

Expected:
- Chunk#1 may still be committed;
- Chunk#2 rolls back;
- Chunk#3 has no rows;
- Job status reflects partial success.

### 33.7. Test That clear Does Not Save Pending Changes

In a test with a managed entity modified yet **unflushed**, call `em.clear` and commit. Verify the database **does not receive the detached changes** under a controlled context/flush mode.

Do not test with an IDENTITY INSERT that already fired early and conclude `clear` "never affects pending persist" in general: IDENTITY can issue INSERT before `clear`. Use an existing managed entity, modify a field, and `clear` without flushing.

### 33.8. Test Dirty Checking Across Multiple Chunks

- Seed 1,100 Products;
- Read IDs via keyset of 200;
- Load each Product, `changePrice`;
- Flush/clear after each page;
- Commit;
- Query the database again to verify all IDs updated correctly.

The test should use stable input and a clear `upperBound` to avoid concurrent rows.

### 33.9. Test Not Editing Detached Entities After clear

A List of 1,000 Products fetched with `getResultList`; after calling `clear` at item 200, remaining objects are detached. A test can prove modifying them after `clear` **does not trigger automatic UPDATEs**. This serves as a regression test against mixing whole-result-list with chunked clear.

### 33.10. Test @Version Conflict

- EM A loads Product#42;
- EM B loads and commits a change incrementing version;
- A calls `changePrice`;
- A flushes → optimistic conflict;
- Roll back A;
- EM C reads the DB and sees B's update intact.

The test uses two independent transactions/connections, never sharing one EntityManager across threads.

### 33.11. Test Actual SQL Batching

Enable Hibernate JDBC batch settings and matching statistics/JDBC instrumentation:
- Count INSERT statements;
- Count batch executions/sizes if supported by instrumentation;
- Compare against batch disabled;
- Test IDENTITY vs. SEQUENCE;
- Measure throughput/latency and heap.

Do not assert "one flush = one JDBC batch" since that is not a JPA contract.

### 33.12. Test Spring @Transactional per Chunk

Invoke coordinator → `ProductChunkWriter` bean:
1. Chunk 1 commits;
2. Chunk 2 fails;
3. Query DB in another transaction;
4. Verify chunk 1 committed while chunk 2 did not;
5. Verify `@Transactional` genuinely went through the proxy (not self-invocation).

## 34. Practical Troubleshooting Table

| Symptom | Possible Cause | First Action |
|---|---|---|
| Heap grows steadily during import | Large L1 context | Chunked flush/clear |
| Heap still grows despite clear | DTO/entity List retains references | Streaming input, bounded buffer |
| OutOfMemory after getResultList | Query loads whole table | ID/keyset paging, projection |
| Far more SQL than rows | N+1 / cascade / no batching | JDBC/Hibernate statistics |
| Slow flush at end of file | Large context/action queue | Shrink chunk; measure dirty check |
| SaveAll is slow | Merge, identity generator, no batching | Check effective SQL/ID |
| INSERT per row despite jdbc.batch_size=50 | IDENTITY/statement shape/config | Measure JDBC batch activity |
| Updated 500 entities yet only few SQLs | Dirty checking saw no field changes or batching | Inspect actual DB/SQL |
| Long transaction locks | One transaction for entire file | Consider commit-per-chunk if business allows |
| First chunk committed despite job fail | Transaction-per-chunk | Report partial success/checkpoint |
| One row failure rolled back whole file | Single transaction | Pick atomicity policy |
| No UPDATE seen after clear | Cleared before flush or edited detached | Flush before clear / reload managed |
| Lazy loading fails after clear | Entity detached | Read required data before clear |
| Skipped rows | OFFSET with changing predicate | Keyset/cursor/ID staging |
| Query result stream consumes heap | Provider materializes or L1 holds entities | Test provider, ID paging |
| Batch update throws optimistic conflict | Stale `@Version` | Rollback/reload/resolution |
| Database reports FK violation | Parent/child ordering or bad mapping | Check graph/FK constraints |
| Retry still fails with same SKU | Permanent UNIQUE violation | Dedupe or handle business conflict |
| Deadlocks rise when adding workers | Lock ordering, contention | Partitioning, fixed lock order |
| Connection exhaustion | Worker count > pool capacity | Bounded concurrency |
| Missing final chunk after import | Forgot final flush/write | Test remainder chunk |
| Events published despite rollback | Side effect before commit | Outbox/after-commit |
| Duplicate data after restart | Missing checkpoint/idempotency | Unique keys/run ID |
| Uncommitted ORM SQL yet UI sees different | Transaction visibility/cache | Distinguish flush and commit |
| Hibernate metrics show many flushes | Query auto-flushes or flush per row | Query patterns, chunk strategy |
| 500 Products emit 4,000 statements | Cascades/secondary/join tables | Measure SQL per aggregate |
| H2 test fast but PostgreSQL slow | Different DB dialect/driver/indexes | Benchmark on target DB |
| Long import pauses every few seconds | GC or DB flush/checkpoint | Correlate GC/DB metrics |
| Changing chunkSize doesn't help | DB index/N+1/network bottleneck | End-to-end profiling |

## 35. Practice Exercises

These exercises use Product/ProductInput, EntityManager, and the transaction patterns covered. In your answers, explicitly distinguish **managed state, SQL flush, transaction commit, and rollback scope**. Never conflate these concepts.

### Exercise 1. Explain flush

Inside a transaction:

~~~java
em.persist(product);
em.flush();
tx.rollback();
~~~

Is Product permanently saved? Why is flush not commit?

### Exercise 2. Explain clear

~~~java
Product p = em.find(Product.class, id);
em.clear();
System.out.println(em.contains(p));
~~~

What is the expected output? Is object `p` immediately removed from the JVM heap?

### Exercise 3. Order of flush/clear

Compare:

~~~java
em.persist(p);
em.flush();
em.clear();
~~~

with:

~~~java
em.persist(p);
em.clear();
em.flush();
~~~

What difference relates to pending changes? Is there a case where SQL INSERT already executed early due to IDENTITY?

### Exercise 4. L1 Cache and Memory

A job persists 200,000 Products without clearing. What structures can the provider retain? Why doesn't disabling L2 cache solve all memory growth?

### Exercise 5. Chunk Size Equal to 0

In code:

~~~java
if (count % chunkSize == 0) {
    em.flush();
    em.clear();
}
~~~

What happens if `chunkSize=0`? Propose API validation before opening a transaction.

### Exercise 6. Final Chunk

Import 1,050 rows, `chunkSize=200`. After how many full chunks is there a remainder? If you forget to flush/commit the remainder, what can happen?

### Exercise 7. Single Transaction for the Whole File

Describe importing 1,000 Products with flush/clear every 100 and a single commit at the end. If row 999 is rejected by a database CHECK constraint, do the first 900 rows stay committed?

### Exercise 8. Transaction-per-Chunk

Import 1,000 rows with a transaction every 100. Chunk 7 fails. Identify which chunks may already have committed and how to report partial progress.

### Exercise 9. Managed State After clear

~~~java
Product p = em.find(Product.class, id);
em.clear();
p.changePrice(new BigDecimal("200"));
tx.commit();
~~~

Is a SQL UPDATE guaranteed to be generated? What must be done to update the entity properly?

### Exercise 10. List Holding Memory

Code persists in chunks and calls clear, yet still adds every Product to a List `allProducts`. Why can heap still grow? How should the importer's output contract be fixed?

### Exercise 11. Flushing Every Row

A developer calls `em.flush` after every `persist`. Why can this increase SQL/network overhead? In what situation might confirming each row immediately be a business requirement worth considering?

### Exercise 12. Flush Mode AUTO

Inside a persist loop, a developer calls an `existsBySku` query for each input. Why can the query trigger auto-flush and hurt throughput? How could you replace it with per-chunk pre-validation and a DB UNIQUE constraint?

### Exercise 13. JDBC Batch vs. ORM Chunk

Suppose:
- `chunkSize=500`;
- `hibernate.jdbc.batch_size=50`;
- `transactionSize=5,000`.

Structurally describe the number of flushes/clears and commits. Can you conclude the exact number of JDBC round trips?

### Exercise 14. IDENTITY and SEQUENCE

Compare JDBC INSERT batching capability when an entity uses IDENTITY vs. pooled SEQUENCE. Why should you not change a primary key strategy in production just to run faster without checking migration impact?

### Exercise 15. allocationSize

An entity has `@SequenceGenerator(allocationSize=50)`, yet the DB sequence has an increment incompatible with the provider optimizer. What errors/behaviors can occur? How should the configuration be verified?

### Exercise 16. saveAll

~~~java
repository.saveAll(products);
~~~

Is this guaranteed to be a SQL multi-values INSERT? If `products` contains one million entity objects, does memory pressure drop just from the API name `saveAll`?

### Exercise 17. saveAndFlush

A loop calls `repository.saveAndFlush` after each row. Compare with `em.persist` and chunked flush/clear. Does `saveAndFlush` automatically clear?

### Exercise 18. Spring Self-Invocation

A class has `start()` calling `this.writeChunk()`, while `writeChunk` has `@Transactional`. Why might proxy-based transactions fail to activate properly? Propose splitting into a separate bean or using `TransactionTemplate`.

### Exercise 19. @Transactional Propagation

A coordinator opens an outer transaction and calls a `@Transactional(REQUIRED)` chunk writer. Does the chunk writer commit separately? How do you ensure each chunk is genuinely its own transaction?

### Exercise 20. REQUIRES_NEW and Connection Pool

A service has an outer transaction and calls many `REQUIRES_NEW` chunks. Why can this require extra DB connections and cause pool starvation? Is there a way to organize the coordinator outside a transaction?

### Exercise 21. readOnly Transactions

If `importProducts` is annotated with `@Transactional(readOnly=true)`, what issues can occur? Should you rely on `em.flush` to override a DB read-only transaction?

### Exercise 22. Loading the Whole Table

~~~java
List<Product> products =
    em.createQuery("select p from Product p", Product.class)
      .getResultList();
~~~

With 2 million rows, does calling `em.clear` inside the processing loop undo the peak memory spent during `getResultList`? Propose ID paging.

### Exercise 23. Clearing Mid-ResultList

Code loads a `List<Product>` of 2,000 rows, edits 200 rows, then calls `em.clear`. Next it keeps editing the remaining 1,800 Products in the List. Why might those later changes not be saved?

### Exercise 24. OFFSET and Mutating Predicate

A job selects `WHERE active=true` and deactivates processed rows. Using OFFSET 0, 500, 1,000, how can rows be skipped? Write a keyset query using `id > :lastId`.

### Exercise 25. Keyset and Concurrent Writes

While using `id > lastId`, another transaction INSERTs a Product with ID above `upperBound` or DELETEs a row in the middle. What is the impact on the dataset processed by the job? Are snapshots/`upperBound`/staging needed?

### Exercise 26. Query Streams

Does `getResultStream` always keep heap O(1)? What factors determine driver fetch size, materialization, and persistence context growth? Why must stream+clear on the same cursor be tested per provider?

### Exercise 27. ManyToOne Reference Across Chunks

An existing Category is used for thousands of Products. If you retain a managed Category reference from the previous chunk and call `em.clear`, how does the reference's state change? Can you call `getReference` again in the new chunk?

### Exercise 28. Large Cascade Graph

Each Order has 1,000 OrderLines; `chunkSize=500` Orders. How many entity instances could be persisted in one chunk if all lines are cascaded? What does that suggest about sizing by aggregate complexity?

### Exercise 29. Lazy Loading After clear

A Product has a lazy Category. After `clear`, what problem can calling `product.getCategory().getName()` cause? Propose DTOs/projections or accessing before clear when needed.

### Exercise 30. @Version Conflict

Batch A loads Product `version=5`. API B commits `version=6`. Batch A flushes and hits `OptimisticLockException`. Should you catch and retry the same `oldDetachedProduct` in the current transaction? Propose a reload/resolution workflow.

### Exercise 31. External SQL Not Incrementing Version

An ETL updates `Product.price` via SQL without incrementing `version`. Will JPA optimistic locking detect every conflict? What consistency contract is needed?

### Exercise 32. Bulk UPDATE vs. Entity Batching

Requirement: deactivate all `active=true` Products. Compare:
- Loading each Product, calling `deactivate()`, flushing/clearing;
- JPQL bulk UPDATE.

Which needs `@PreUpdate`/cascade/versioning semantics? Which usually uses less Java heap?

### Exercise 33. Bulk DML and Stale L1

In a context already holding a managed Product `active=true`, run a JPQL bulk UPDATE `active=false`. Does the Java Product object automatically change to `active=false`? What refresh/clear is needed?

### Exercise 34. Bulk DELETE

How does per-entity `em.remove` differ from JPQL `DELETE FROM Product` regarding callbacks, cascades, FKs, and managed entity state?

### Exercise 35. Actual JDBC Batching

The system sets `hibernate.jdbc.batch_size=50`, yet logs show per-row INSERTs. List possible causes: IDENTITY, SQL shapes, config/dialect/driver, cascades. What metrics should you measure?

### Exercise 36. N+1

A batch updates Products and reads category name via a lazy getter for each Product. SELECT count grows with row count. Does flush/clear fix N+1? Propose projections/entity graphs/batch fetching.

### Exercise 37. Multiple Workers

Using 16 worker threads with a pool of only 8 connections. What symptoms can the system experience? Should 16 threads share a single EntityManager?

### Exercise 38. Deadlock and Lock Ordering

Worker A updates Product#1 then #2; Worker B updates #2 then #1. Draw the wait-for cycle and propose a stable ID ordering to reduce deadlocks.

### Exercise 39. Bisecting a Failing Chunk

A chunk of 100 Products fails due to a duplicate SKU within the chunk itself. When split in half, could both halves pass individually yet fail together? Why does bisecting not always pinpoint a single independent bad row?

### Exercise 40. Quarantine and Retry

Classify:
- Invalid `price=-10`;
- Duplicate SKU;
- Deadlock;
- Connection loss during commit;
- Missing foreign key.

Which go to quarantine, which get bounded retries, and which require reconciliation?

### Exercise 41. Partial Commit and Checkpointing

Chunk 1 commits, and the process crashes before writing a checkpoint to another system. Resuming may reprocess chunk 1. Design `runId`/`chunkId` UNIQUE and a DB-transactional checkpoint to prevent duplicates.

### Exercise 42. Mutating Source File

A checkpoint saved offset 10,000, yet the import file was edited and 5 rows were prepended at the top. Resuming from the old offset causes what problem? How are checksums/source versions needed?

### Exercise 43. Outbox

A batch persists 500 Products and publishes `ProductImported` events before COMMIT. If COMMIT fails, what do external consumers observe? Propose outbox/after-commit.

### Exercise 44. Memory Benchmark

Design a benchmark comparing:
- No flush/clear;
- `Chunk=100`;
- `Chunk=500`;
- `Chunk=1,000`.

Measure live heap set, GC, throughput, flush count, SQL count, and DB lock waits. Why not time only the `for` loop calling `persist`?

### Exercise 45. Test Flush Rollback

Write a resource-local test:
1. BEGIN;
2. `em.persist` Product;
3. `em.flush()`;
4. ROLLBACK;
5. New EM queries count by SKU;
6. Assert `count=0`.

State the significance of this test.

### Exercise 46. Test Clear Detached

Persist Product in a transaction, `em.flush()`, `em.clear()`. Assert `em.contains(product)==false`. Why does this test not prove the JVM has freed memory?

### Exercise 47. Test Remainder Chunk

Import 1,051 rows with `chunkSize=200`. State the expected count after commit; why test a count not divisible by `chunkSize`?

### Exercise 48. Test All-or-Nothing

Create 100 rows with row 75 having a duplicate SKU. In a single transaction, verify zero imported rows exist after rollback. In transaction-per-chunk, verify prior chunks may persist. Why must the two tests have different expectations?

### Exercise 49. Test Optimistic Conflict

Use two EntityManagers and `@Version`; commit B before A flushes. Ensure A rolls back and verify the DB retains B's state. Why not use the same EntityManager for both threads?

### Exercise 50. Complete Pipeline Design

Architect a 1-million-row Product import:
1. Streaming parser, validation, and bounded queue;
2. Configurable `chunkSize`;
3. JPA EntityManager/transaction per chunk;
4. Compatible JDBC batch configuration and ID strategy;
5. Ensuring flush before clear if reusing a context across chunks;
6. Commit/checkpoint and idempotency;
7. Invalid input quarantine;
8. Bounded retries for deadlocks/serialization;
9. Heap/GC/SQL/throughput/DB lock metrics;
10. Integration tests on a real database;
11. Ensuring tenant permissions and concurrency;
12. Recovery after crashes and unknown commit outcomes.

Explain key trade-offs rather than just writing a `for` loop with `em.flush/em.clear`.

## 36. Checklist for Implementing Chunked Entity Processing

### 36.1. Correctness of flush/clear

1. **Do you understand `em.flush()` sends pending SQL without COMMITting?**
2. **Do you understand `em.clear()` detaches all managed entities?**
3. **Do you always flush before clear when wanting to keep pending changes?**
4. **If flush fails, do you roll back instead of clearing and continuing?**
5. **Do you avoid editing detached entities after clear and expecting dirty checking?**
6. **Do you know `@Version`/optimistic locks can fail at flush/commit?**
7. **Do you avoid calling clear inside a service holding unrelated managed entities?**
8. **Do you understand EntityManager L1 differs from L2/Redis cache?**
9. **Do you handle lazy associations before entities become detached?**
10. **Do you avoid calling `em.persist` on an already existing detached entity?**

### 36.2. Transaction Boundaries

11. **Does the batch need whole-file all-or-nothing or chunk-level partial success?**
12. **Do you distinguish `chunkSize`, JDBC batch size, and transaction size?**
13. **Do you know 10 flushes can still belong to 1 transaction?**
14. **If committing per chunk, does the job report partial progress accurately?**
15. **Do you avoid `em.getTransaction()` inside JTA/Spring-managed contexts?**
16. **Do you verify `@Transactional` actually triggers via Spring proxy?**
17. **Do you avoid self-invocation breaking transaction boundaries?**
18. **Do you evaluate `REQUIRES_NEW`/pool connections before applying it?**
19. **Do you avoid `@Transactional(readOnly=true)` on write jobs?**
20. **Do you confirm transaction timeouts and lock durations are appropriate?**
21. **Do you know `em.clear` does not release DB locks while a transaction stays open?**
22. **Do you roll back and close/discard the context after persistence failures?**
23. **Do you handle unknown commit outcomes on connection loss at COMMIT?**

### 36.3. Persistence Context and Memory

24. **Do you bound managed entities before each clear?**
25. **Do you avoid whole-table `getResultList` followed by clear?**
26. **Do you use streaming/chunked input instead of parsing an entire file into a List?**
27. **Do you avoid retaining `allProducts`/`allResults` in a large collection?**
28. **Do you account for cascaded children when sizing chunks?**
29. **Do you verify references from old chunks are detached?**
30. **Do you bound input DTO buffers and queues?**
31. **Do you measure live heap, GC, and allocations instead of only RSS?**
32. **Do you close ResultSets/Streams/readers/resources in proper lifecycle order?**
33. **Do you prevent multiple threads from sharing an EntityManager?**

### 36.4. JDBC/ORM Performance

34. **Has Hibernate JDBC batching been enabled and actually measured?**
35. **Do you distinguish flush count from JDBC batch executions?**
36. **Have you checked whether IDENTITY is blocking batching?**
37. **If using pooled SEQUENCE, are optimizer/DDL increments compatible?**
38. **Have you checked SQL statement counts per aggregate?**
39. **Have you observed `order_inserts`/`order_updates` on realistic data?**
40. **Have you checked whether varying SQL shapes reduce batching?**
41. **Do you avoid `saveAndFlush` per row unless necessary?**
42. **Do you understand `saveAll` is not automatically a multi-values SQL INSERT?**
43. **Have you measured N+1 queries and repeated lazy loads?**
44. **Have you considered bulk JPQL/native SQL when all rows receive the same update?**
45. **If using bulk DML, have you handled stale L1, `@Version`/callbacks/cascades?**
46. **Have you measured throughput, P99 chunk latency, DB CPU/I/O/WAL, and locks?**
47. **Have you benchmarked multiple chunk sizes on a production-like database?**

### 36.5. Reading/Scanning Data

48. **Do you use keyset pagination when the predicate changes during updates?**
49. **Do you sort by a stable key and advance `lastId` properly?**
50. **Do you have an `upperBound`/snapshot/staging table when needing a fixed row set?**
51. **Do you avoid OFFSET on shrinking result sets?**
52. **Do you avoid clearing mid-`getResultList` and mutating remaining detached objects?**
53. **If using `getResultStream`, have you verified provider/driver fetch behavior?**
54. **Do you avoid uncontrolled collection fetch joins with pagination?**
55. **Do you handle concurrent INSERT/UPDATE/DELETE operations changing job scope?**

### 36.6. Associations, Concurrency, and Correctness

56. **Do you finish building the aggregate graph before flush/clear?**
57. **Do you obtain fresh managed references in the next chunk if associations need them?**
58. **Have you checked `CascadeType.PERSIST`/`REMOVE` and `orphanRemoval` effects?**
59. **Have you handled FK constraints and parent/child import ordering?**
60. **Do you avoid external side effects before DB commit?**
61. **Do you have a `@Version`/locking policy for concurrent writers?**
62. **Do you preserve processing order per entity key when parallelizing?**
63. **Do you partition workloads to avoid overlapping keys across workers?**
64. **Do you cap worker counts against pool/DB capacity?**
65. **Do you enforce lock ordering and bounded deadlock retries?**

### 36.7. Resume, Failures, and Operations

66. **Do you validate malformed inputs before persistence?**
67. **Do you distinguish permanent vs. transient failures?**
68. **Do you have quarantine and reprocessing policies for bad rows?**
69. **Do you roll back the chunk properly when JDBC `BatchUpdateException` occurs?**
70. **Do you avoid inferring committed counts from update counts before COMMIT?**
71. **Do you have `importRunId`/`chunkId` idempotency keys?**
72. **Do you store durable checkpoints in the same transaction when possible?**
73. **Do you store source file version/checksum to resume safely at offsets?**
74. **Do you have reconciliation when commit outcomes are unknown?**
75. **Do you use outbox or after-commit for events/notifications?**
76. **Do you emit metrics/error budgets/correlation IDs per import run?**
77. **Do you log per-chunk summaries instead of logging every entity?**
78. **Have you prepared graceful cancellation/shutdown and resume?**

### 36.8. Mandatory Tests Matching Goals

79. **Did you test that `em.flush` followed by rollback leaves no committed row?**
80. **Did you test that `em.clear` makes `em.contains(entity)==false`?**
81. **Did you test that modifying a detached entity after clear causes no dirty update?**
82. **Did you test an input count not divisible by `chunkSize`?**
83. **Did you test single-transaction all-or-nothing when the last row fails?**
84. **Did you test transaction-per-chunk partial success?**
85. **Did you test real database UNIQUE/FK/CHECK failures?**
86. **Did you test keyset paging does not skip rows when modifying predicates?**
87. **Did you test `@Version` conflicts using two EntityManagers?**
88. **Did you test queries/cascades/association graphs rather than only a simple Product?**
89. **Did you test actual SQL batching via JDBC/provider instrumentation?**
90. **Did you test Spring proxy transaction boundaries rather than self-invocation?**
91. **Did you test retry/idempotency after crash/redelivery?**
92. **Did you test performance on a DB/driver/provider close to production?**

## 37. Quick Operation Lookup Table

| Task | Generally Suitable Option | Warning |
|---|---|---|
| Persist many new entities needing JPA lifecycle | Chunked `em.persist` + flush/clear | Watch context, transaction |
| Update each entity with per-row business logic | Page IDs → load managed → change → flush/clear | `@Version` and concurrency |
| Delete individual entities needing callbacks/cascades | Chunked `em.remove` on managed | FK, `orphanRemoval`, lock duration |
| Uniform update across many rows | Bulk JPQL DML or SQL | Skips per-entity callbacks/automatic version handling |
| Import millions of rows needing only raw data | JDBC batch/COPY/staging | Manage validation/audit/version manually |
| Whole-file all-or-nothing needed | One transaction, multiple flush/clear | Log/lock/rollback pressure |
| Partial success and resume allowed | Transaction-per-chunk | Checkpoint + idempotency |
| Java heap grows due to managed entities | `em.flush` then `em.clear` | Do not retain references in Lists |
| Java heap grows due to input list | Streaming parser + bounded chunks | Clear does not free Lists |
| SQL INSERT does not batch | Check Hibernate properties/ID generator | IDENTITY often restricts batching |
| `saveAll` is slow | Measure persist/merge/SQL/transaction | Not automatically bulk SQL |
| Per-row queries / N+1 | Projections/fetch strategy | Flush/clear does not fix it |
| Offset pagination skips rows | Keyset paging/ID staging | Concurrent changes need policy |
| Spring annotation fails to commit per chunk | Separate bean/`TransactionTemplate` | Avoid self-invocation/outer tx |
| Flush exception | Rollback/new context | Clear does not heal failed tx |
| Optimistic conflict | Reload/resolve/retry policy | Do not retry stale snapshot verbatim |
| Deadlock/serialization failure | Bounded retry of whole transaction | Do not retry in broken tx |
| Unknown commit outcome | Reconcile via idempotency key | Avoid blind retry |
| Multiple workers contend on DB | Bounded concurrency/partitioning | EM is not thread-safe |

## 38. Strategy Selection Decision Tree

~~~text
Need to process very many records
             |
             v
  Does each entity need domain/cascade/callbacks?
           /                    \
         No                     Yes
          |                      |
          v                      v
  Bulk JPQL/SQL/JDBC?      JPA EntityManager
          |                      |
          |                      v
          |             Is input dataset small enough?
          |                   /       \
          |                 Yes        No
          |                  |          |
          |              Regular     Streaming,
          |              CRUD may    paging,
          |              suffice     chunking
          |                             |
          +-----------------------------+
                                        |
                                        v
                        Need whole-file atomicity?
                              /          \
                            Yes          No
                             |            |
                        One transaction   Commit per chunk
                        many flush/clear  + checkpoint
                             |            |
                             +------+-----+
                                    |
                                    v
                             Pick chunkSize
                       measure heap/GC/DB latency
                                    |
                                    v
                      Enable JDBC batching if applicable
                      + verify ID generator
                                    |
                                    v
                       Persist/update one chunk
                                    |
                                    v
                             em.flush()
                                    |
                                    v
                             Succeeded?
                            /         \
                          Yes          No
                           |            |
                        em.clear()    Roll back
                           |        classify error
                           v           |
                    Next chunk         +-- Permanent → repair/quarantine
                           |           +-- Transient → new tx bounded retry
                           v           +-- Unknown → reconcile
                    Commit per policy
                           |
                           v
                      Write checkpoint
                           |
                           v
                  Verify / metrics / resume
~~~

## 39. Summary

Processing multiple entities in chunks with **flush and clear** is a vital technique for **bounding the persistence context** so JPA bulk jobs do not accumulate managed entities indefinitely.

### 39.1. Two Commands to Remember

~~~java
em.flush(); // Synchronize pending changes to DB within transaction.
em.clear(); // Detach all managed entities from context.
~~~

**The order flush → clear** is usually right when you need to save pending changes before discarding managed state.

However:

- **flush does not commit**; a single transaction can contain many flush/clear cycles.
- **clear does not roll back, does not delete DB rows, and does not let the JVM reclaim objects** if code still holds references.
- **clear affects the entire persistence context**, including unrelated entities if the context is shared.
- **flush/clear does not automatically enable JDBC batching**; provider configuration, driver, ID generator, and SQL shape govern statement batching.
- **chunk size, JDBC batch size, and transaction size** are three independent parameters.
- **Spring `saveAll` is not bulk SQL by default**; `@Transactional` at the proxy boundary governs commits.
- **Per-entity update/delete** preserves lifecycle/cascade/dirty-checking semantics that differ from **JPQL bulk DML**.
- **Keyset pagination** prevents OFFSET from skipping rows when the job itself mutates the predicate, yet still needs a concurrent-data policy.
- **Transaction-per-chunk** enables job resumption and shrinks rollback scope, yet creates partial success requiring idempotency/checkpoints.
- **Every flush failure** must be handled according to transaction state; never clear and continue as though no error occurred.
- **Measure performance** using throughput, heap/GC, SQL/batch executions, DB locks, and commit latency; never rely on a fixed magic `chunkSize`.

### 39.2. Practical Recipe

For a single transaction spanning multiple chunks:

~~~java
for (ProductInput input : inputs) {
    em.persist(new Product(input.sku(), input.price()));
    processed++;

    if (processed % chunkSize == 0) {
        em.flush();
        em.clear();
    }
}

em.flush();
em.clear();

// Commit at the appropriate transaction boundary.
~~~

If each chunk must commit, **do not simply add `tx.commit` inside a Spring `@Transactional` method**. Instead use a coordinator/transaction-per-chunk writer or `TransactionTemplate` with proper propagation, managing idempotency and checkpoints.

### 39.3. Choosing a Solution by Need

~~~text
Only 100 Products:
  Simple JPA CRUD may suffice.

Importing 100,000 Products needing @PrePersist/cascades:
  Chunked JPA persist + flush/clear, JDBC batching if effective.

Updating 1 million Products by a uniform condition:
  Consider JPQL bulk UPDATE/native SQL.

Importing 10 million rows from a file:
  Consider streaming, JDBC batching, COPY/staging, and job orchestration.

Must roll back all rows if one row is invalid:
  One transaction (mind resource limits), do not auto-commit chunks.

Allowed to commit per chunk and resume after failure:
  Transaction-per-chunk + checkpoint + idempotency.
~~~

**Final rule:** Use **flush/clear** to manage EntityManager state, use **JDBC batching** to optimize SQL transmission, and use **transaction boundaries** to define data correctness. When all three are designed independently yet work consistently together, a JPA application can process large volumes of entities more reliably, conserve memory, and recover cleanly when failures happen.
