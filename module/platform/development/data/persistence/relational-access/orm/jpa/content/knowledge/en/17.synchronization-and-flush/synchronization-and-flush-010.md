# Coordinating Flush and Clear When Processing Many Entities

> **Topic:** Data Persistence – Relational Access ORM JPA  
> **Knowledge group:** Synchronization and Flush

When a Java application uses JPA to import tens of thousands of records, update many entities, or process large data chunks, **`EntityManager.flush()`** and **`EntityManager.clear()`** are frequently used together. Yet they serve **two completely different roles**:

- **`flush()`** asks JPA to synchronize pending changes in the **persistence context** down to the database using appropriate SQL statements.
- **`clear()`** removes managed entities from the **persistence context**, making them **detached** so they are no longer automatically dirty-checked in that context.

The standard order for a batch chunk is:

~~~java
entityManager.flush();
entityManager.clear();
~~~

This coordination **prevents holding too many managed entities and snapshots in memory** while iterating over large datasets. However, **flush is not commit**, **clear is not rollback**, and **flush + clear alone does not automatically speed up INSERTs via JDBC batching**.

This lesson explains persistence context mechanics, execution order, safe chunking, transactions, entity states, relationships and cascades, ID generation, performance, error handling, and complete examples in plain JPA and Spring Data JPA.

## 1. Why does processing many entities put pressure on the persistence context?

Suppose an application needs to import **100,000 Customers**:

~~~java
for (CustomerInput input : inputs) {
    Customer customer = new Customer(input.code(), input.name());
    em.persist(customer);
}
~~~

An entity passed to **persist** becomes **managed** in the persistence context. Depending on provider and mapping, the context retains:

- Identity and references to entities;
- State-management metadata;
- Snapshots or change-tracking structures for dirty checking;
- Pending INSERT/UPDATE/DELETE actions;
- Metadata related to collections, associations, and cascades.

When iterating over a very large number of entities without a management strategy, **Java memory usage can grow**, dirty checking and flushing can become slow, and objects stay retained longer than necessary.

~~~text
EntityManager / Persistence Context
│
├── Customer#1   (managed)
├── Customer#2   (managed)
├── Customer#3   (managed)
│     ...
└── Customer#100000 (managed)
       │
       ├── manages identity / state
       ├── dirty checking
       └── SQL pending synchronization
~~~

100,000 entities will not inevitably exhaust memory: exact RAM depends on mappings, provider, object size, fetch plans, collections, LOBs, and JVM settings. Still, letting a persistence context grow unboundedly is a clear risk in long-running batch jobs.

### 1.1. A persistence context is not an ordinary Java list

It is an environment managing entities by identity. Within the same context:

~~~java
Customer a = em.find(Customer.class, customerId);
Customer b = em.find(Customer.class, customerId);

System.out.println(a == b);         // true in the same context.
System.out.println(em.contains(a)); // true.
~~~

The same database row is represented by a single managed instance in the context. When a managed entity changes, the provider detects it via dirty checking at flush.

~~~java
Customer customer = em.find(Customer.class, customerId);
customer.changeName("New name");

// No immediate UPDATE needed at the setter line.
// On flush/commit, the provider synchronizes changes appropriately.
~~~

Because the context must track managed entities, the number of loaded entities and object graphs directly affects memory.

### 1.2. Persistence context and transaction are not the same thing

A **transaction** defines the boundary for data atomicity/commit/rollback. A **persistence context** defines which Java instances are managed by JPA.

A resource-local `EntityManager` can outlive a commit if kept open, whereas a container-managed transaction-scoped context has a lifecycle tied to the transaction. Key points:

- **flush** does not end the transaction;
- **clear** does not end the transaction;
- **commit** does not necessarily mean `clear` across every kind of `EntityManager`;
- **rollback** does not automatically revert Java fields on all held object references.

Understand both scopes before chunking work.

## 2. What does EntityManager.flush() actually do?

The method:

~~~java
em.flush();
~~~

requests JPA to synchronize pending persistence context state with the database within an appropriate transaction.

Example:

~~~java
em.persist(new Customer("C001", "Lan"));
em.persist(new Customer("C002", "Minh"));
em.flush();
~~~

The provider may emit:

~~~sql
INSERT INTO customers (code, name) VALUES ('C001', 'Lan');
INSERT INTO customers (code, name) VALUES ('C002', 'Minh');
~~~

SQL details depend on ID strategy, provider, batching, schema, and entity state. With **`GenerationType.IDENTITY`**, an INSERT may run immediately at `persist` to obtain the generated key, so never assume "all INSERTs only happen at flush".

### 2.1. Flush can send INSERT, UPDATE, and DELETE

| Operation on managed entity | SQL potentially executed on flush |
|---|---|
| persist new entity | INSERT |
| Modify basic field | UPDATE when dirty checking finds changes needing writes |
| remove managed entity | DELETE |
| Change owning side of association | FK UPDATE or join table operations |
| Add/remove collection per mapping | Join table INSERT/DELETE, FK UPDATE, or orphan DELETE per lifecycle |
| @Version | SQL checking/incrementing entity version |

You cannot assume **one entity always produces one SQL statement**: cascades, inheritance, collections, generated values, triggers, and providers can produce varying statement counts.

### 2.2. Flush is not commit

~~~java
EntityTransaction tx = em.getTransaction();
tx.begin();

em.persist(new Customer("C003", "An"));
em.flush(); // SQL sent within transaction.

tx.rollback(); // DB does not retain uncommitted changes.
~~~

After flush, changes may have been validated and written by the DB inside an **uncommitted transaction**, yet the transaction can still roll back. Do not treat flush as proof that a record is committed and visible to other transactions.

### 2.3. Why proactively flush before clear?

If an application holds managed entities with pending changes and calls:

~~~java
em.clear();
~~~

**without flushing first**, those entities become detached from the context; unsynchronized changes may never be written to the database.

Safe order when pending changes must be preserved:

~~~java
em.flush();
em.clear();
~~~

The first operation sends the changes; the second releases managed references and context tracking state.

### 2.4. Automatic flush timing

JPA has two standard flush modes:

- **`FlushModeType.AUTO`**: the provider must ensure the effect of pending changes on query results matches flush-mode semantics, flushing before queries when needed.
- **`FlushModeType.COMMIT`**: primarily synchronizes at commit; whether pending changes appear in pre-commit queries is not fully specified by this mode.

Thus, a query inside a loop can trigger an early flush depending on flush mode and provider:

~~~java
em.persist(customer);

Long count = em.createQuery(
    "select count(c) from Customer c", Long.class
).getSingleResult();
~~~

Avoid unnecessary repeated queries inside loop iterations and do not assume SQL only runs right at chunk boundaries. **Flush mode does not replace explicit flush before clear**, and **COMMIT does not mean you can commit without flushing valid changes**.

## 3. What does EntityManager.clear() actually do?

The method:

~~~java
em.clear();
~~~

**detaches all entities currently managed in the persistence context**. It does not delete database records, does not roll back the transaction, and does not null out Java variables.

Before clear:

~~~java
Customer customer = em.find(Customer.class, customerId);

System.out.println(em.contains(customer)); // true.
~~~

After clear:

~~~java
em.clear();

System.out.println(em.contains(customer)); // false.
~~~

The `customer` object still exists in Java if a variable references it, yet it is **detached** from that context.

### 3.1. Clear is not DELETE

~~~java
Customer customer = em.find(Customer.class, customerId);
em.clear();

// The customer record still exists in the database.
~~~

SQL DELETE only comes from remove operations, bulk deletes, cascade constraints, or other write paths; **clear** does not mean "delete all entities from the database".

### 3.2. Clear does not free all application memory

If the caller still holds:

~~~java
List<Customer> allCustomers = new ArrayList<>();

for (...) {
    Customer customer = ...;
    em.persist(customer);
    allCustomers.add(customer);
}

em.flush();
em.clear();
~~~

then **`allCustomers`** still pins all those Java objects in memory. Clear only drops references/tracking held by the context; objects are only reclaimed by GC when no strong references remain, per GC lifecycle.

To genuinely reduce peak memory, also:
- avoid holding all entities in an external list;
- process inputs via streaming/pagination/chunks when possible;
- limit loaded associations;
- avoid unbounded accumulation of DTOs, log buffers, or byte arrays/LOBs.

### 3.3. Clear does not automatically wipe the second-level cache

The JPA persistence context is often called the **first-level cache**. **`em.clear()`** affects the current context; it is not synonymous with clearing the `EntityManagerFactory`'s **second-level cache** or provider query caches.

To evict the second-level cache, the API and scope differ:

~~~java
emf.getCache().evict(Customer.class, customerId);
// Example API to evict an L2 cache entry; does not replace em.clear().
~~~

Do not perform mass L2 evictions by default after every chunk, as it degrades caching effectiveness and impacts other requests.

### 3.4. Clear stops subsequent changes from being tracked

~~~java
Customer c = em.find(Customer.class, customerId);

em.flush();
em.clear();

c.changeName("After clear");

// c is detached: this change will not be written automatically on commit.
~~~

To modify it further, reload a managed entity:

~~~java
Customer managedAgain = em.find(Customer.class, customerId);
managedAgain.changeName("After clear");
~~~

Or merge the detached source and **use the returned instance**:

~~~java
Customer managedAgain = em.merge(c);
managedAgain.changeName("After clear");
~~~

Merge carries risks when an old source contains stale state; if you only know the ID and a few fields to change, **finding and updating just those fields** is usually easier to control.

## 4. Flush then clear: order and lifecycle of a chunk

Common batching technique:

~~~java
for (int i = 0; i < inputs.size(); i++) {
    em.persist(new Customer(
        inputs.get(i).code(),
        inputs.get(i).name()
    ));

    if ((i + 1) % BATCH_SIZE == 0) {
        em.flush();
        em.clear();
    }
}
~~~

With batch size 100, flush/clear occurs after 100, 200, 300... entities.

~~~text
Chunk 1:  Customer 1  ... Customer 100
            persist
            persist
              ...
            flush  → necessary SQL sent to DB
            clear  → processed entities become detached

Chunk 2:  Customer 101 ... Customer 200
            persist ...
            flush
            clear

Chunk 3:  Customer 201 ... Customer 300
            ...
~~~

### 4.1. Why flush before clear?

Wrong:

~~~java
if (count % 100 == 0) {
    em.clear();
    em.flush();
}
~~~

Pending changes can be detached before flushing, causing missing INSERT/UPDATEs. Right:

~~~java
if (count % 100 == 0) {
    em.flush();
    em.clear();
}
~~~

This is the central rule of this lesson: **to keep pending changes, always flush before clear**.

### 4.2. Handling a final remainder smaller than batch size

If there are 250 records and batch size is 100:

~~~text
100  → flush + clear
200  → flush + clear
250  → remainder of 50 records
~~~

Do not forget the remainder:

~~~java
if (count % BATCH_SIZE != 0) {
    em.flush();
    em.clear();
}
~~~

In addition, transaction **`commit()`** can auto-flush unsynchronized changes, though explicitly flushing the tail surfaces SQL errors at a code-defined boundary. A final `clear` is unnecessary if commit closes a transaction-scoped context; add `clear` when you want to keep the context clean for subsequent work on the same `EntityManager`.

### 4.3. What batch size should you pick?

There is no universally optimal number. Common starting points to test are **25, 50, 100, or 500 entities per flush/clear**, depending on graph size, DB, provider, memory, and workload.

**Java loop batch size is not necessarily equal to JDBC batch size.** Distinguish:
- **Flush/clear interval:** number of entities or work units kept managed before synchronizing/detaching.
- **JDBC batch size:** number of compatible statements grouped into one driver-level batch when supported by the provider.
- **Transaction chunk size:** number of work units committed in a single transaction.

These three numbers may match or differ depending on goals.

## 5. Plain JPA example: importing many Customers in one transaction

Simple entity:

~~~java
package com.example.batch;

import jakarta.persistence.*;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customers_code",
        columnNames = "external_code"
    )
)
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "customer_seq")
    @SequenceGenerator(
        name = "customer_seq",
        sequenceName = "customer_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "external_code", nullable = false, length = 40)
    private String externalCode;

    @Column(name = "name", nullable = false, length = 120)
    private String name;

    protected Customer() { }

    public Customer(String externalCode, String name) {
        if (externalCode == null || externalCode.isBlank()) {
            throw new IllegalArgumentException("externalCode required");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name required");
        }
        this.externalCode = externalCode;
        this.name = name;
    }

    public Long getId() { return id; }

    public void rename(String nextName) {
        if (nextName == null || nextName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        this.name = nextName;
    }
}
~~~

Input DTO:

~~~java
public record CustomerInput(String externalCode, String name) { }
~~~

Batch service using **`EntityManagerFactory`** and a **resource-local `EntityManager`**:

~~~java
package com.example.batch;

import jakarta.persistence.*;
import java.util.List;
import java.util.Objects;

public class CustomerImporter {
    private static final int FLUSH_INTERVAL = 100;

    private final EntityManagerFactory emf;

    public CustomerImporter(EntityManagerFactory emf) {
        this.emf = Objects.requireNonNull(emf);
    }

    public int importAll(List<CustomerInput> inputs) {
        Objects.requireNonNull(inputs);

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();
        int processed = 0;

        try {
            tx.begin();

            for (CustomerInput input : inputs) {
                Customer customer = new Customer(
                    input.externalCode(),
                    input.name()
                );

                em.persist(customer);
                processed++;

                if (processed % FLUSH_INTERVAL == 0) {
                    em.flush();
                    em.clear();
                }
            }

            if (processed % FLUSH_INTERVAL != 0) {
                em.flush();
                em.clear();
            }

            tx.commit();
            return processed;
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackEx) {
                    ex.addSuppressed(rollbackEx);
                }
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

The example makes the semantics explicit: **the entire `importAll` runs in one transaction**. If the 8th chunk's flush fails and the transaction rolls back, the INSERTs flushed in chunks 1–7 within that same transaction also roll back. There is no per-100-row commit here.

### 5.1. Step-by-step outcome

~~~text
Inputs 1..100
  em.persist(Customer)
  em.flush()   → DB receives statements in transaction
  em.clear()   → context no longer holds Customers 1..100

Inputs 101..200
  em.persist(Customer)
  em.flush()
  em.clear()

...
Finally
  tx.commit()  → commits all flushed statements if successful
~~~

Because the entity uses **`GenerationType.SEQUENCE`** with `allocationSize` 50, the provider can optimize ID allocation compared to single-row INSERT key retrieval, subject to support and configuration. **Sequences and JDBC batching are two separate mechanisms**; verify your provider/driver/database rather than assuming `allocationSize` turns on JDBC batching automatically.

### 5.2. Corresponding schema

PostgreSQL example:

~~~sql
CREATE SEQUENCE customer_seq START WITH 1 INCREMENT BY 50;

CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    external_code VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(120) NOT NULL
);
~~~

**Important:** the physical sequence increment and ID allocation strategy must match your actual provider and `allocationSize` configuration. Do not blindly run this script on an existing schema using a different sequence increment without checking migrations/generators. This code illustrates choosing a pooled sequence in batch imports.

### 5.3. The input List can still consume significant memory

The example accepts **`List<CustomerInput>`**, so the caller can still hold all 100,000 DTOs in RAM. Flush/clear only bounds **managed entity state**; to cut total peak memory further, read inputs via a streaming parser or iterator/pagination and feed chunks into the importer. Avoid accumulating all output entities in a collection when RAM efficiency is the goal.

### 5.4. Do not overuse flush after every entity

~~~java
for (CustomerInput input : inputs) {
    em.persist(new Customer(input.externalCode(), input.name()));
    em.flush();
}
~~~

Flushing after every single record reduces work grouping, increases synchronizations, and adds round-trip overhead. The exception is when business logic genuinely needs per-record constraint checks or DB-generated data right away. If the goal is merely saving memory, use an appropriate chunk interval instead of per-row flushing.

## 6. Flush/clear reduces memory, yet may not reduce database cost

Separate the performance layers:

~~~text
Java input generation / parsing
          ↓
JPA persistence context (managed entities, dirty checking)
          ↓
Hibernate/EclipseLink SQL action queue
          ↓
JDBC driver batching (if configured/supported)
          ↓
Database constraints / indexes / logs / locks
          ↓
Transaction commit
~~~

Flush/clear addresses mainly the first two layers. Actual speed still depends on:
- Network round-trips and JDBC batching;
- ID strategy;
- Index counts and FK constraints;
- Triggers and generated columns;
- Data sizes;
- Batch insert/update ordering;
- Transaction logs, locks, and concurrent workloads;
- DB/server throughput;
- SQL statement counts emitted by cascades/relationship mappings.

If the bottleneck is an overloaded database, shrinking the number of managed entities will not increase throughput on its own. If the bottleneck is JVM heap from an overgrown persistence context, flush/clear can help substantially.

## 7. Configuring JDBC batching with Hibernate

**Hibernate is a JPA provider** with proprietary optimization settings. They are **not part of standard JPA**, so verify property names and support in your active Hibernate/driver versions.

Spring Boot properties example:

~~~properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
~~~

General meaning:

- **`hibernate.jdbc.batch_size`**: instructs Hibernate to group eligible statements into JDBC batches up to the specified max size.
- **`hibernate.order_inserts`**: can sort INSERTs by entity/table to form more batchable statement groups, subject to provider costs and constraints.
- **`hibernate.order_updates`**: can sort UPDATEs to optimize batching and reduce certain lock contention patterns in specific workloads.

A flush/clear loop every 100 entities **does not automatically enable** these properties. Conversely, enabling JDBC batch size while keeping millions of entities in the context still leaves memory pressure unresolved.

### 7.1. GenerationType.IDENTITY can restrict insert batching

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

With Hibernate, INSERTs using IDENTITY typically must run early to fetch the generated key. This **often limits or disables JDBC insert batching** for those entities in common configurations.

For high-volume INSERTs, consider:
- Sequences with suitable pooled allocation;
- Assigned identifiers if the domain and collision strategy allow;
- Batching capabilities of your current driver and provider;
- JDBC bulk loaders, `COPY`, or specialized DB tools when an ORM is not optimal.

Never swap ID generators on a production database solely for speed without designing migrations, sequence states, foreign keys, and compatibility.

### 7.2. Flush interval and JDBC batch size can differ

Example:
- Flush interval: 200 entities;
- JDBC batch size: 50 statements.

Within one flush, the provider may organize multiple JDBC batch groups, or encounter unbatchable statements (due to differing SQL, IDENTITY, cascades, constraints, etc.). There is no guarantee that "200 entities = exactly 4 JDBC batches".

### 7.3. Inspect SQL/statistics instead of guessing

When tuning performance:
1. Measure total job duration and throughput.
2. Monitor heap, GC, and context size.
3. Inspect SQL statement counts and JDBC batch executions if the provider exposes statistics.
4. Check database waits/locks/IO.
5. Test different flush intervals and JDBC batch sizes.
6. Choose settings based on realistic workloads.

Logging one SQL line per statement does not necessarily reveal whether the driver batched them. Use statistics or appropriate profiling tools.

## 8. Transactions: one big transaction or many small transactions?

This is a decision **independent of flush/clear**.

### 8.1. One transaction for the entire job

~~~text
begin transaction
  chunk 1 → flush + clear
  chunk 2 → flush + clear
  chunk 3 → flush + clear
commit transaction
~~~

Pros:
- Entire job is **atomic**: all succeed or all roll back.
- Avoids complex mid-job resume workflows.
- Uncommitted intermediate data is not exposed as final results to other transactions, depending on isolation.

Cons:
- Database holds transaction logs, locks, MVCC state, or resources for a long time.
- A late error rolls back all prior work.
- Flush/clear does not shorten transaction duration.
- Queries in long transactions face isolation and concurrent-write impacts.

### 8.2. One transaction per chunk

~~~text
chunk 1: begin → persist → flush → commit
chunk 2: begin → persist → flush → commit
chunk 3: begin → persist → flush → commit
~~~

Pros:
- Reduces duration of each transaction;
- Enables checkpoint/resume if properly designed;
- An error in a later chunk does not roll back previously committed chunks.

Cons:
- **Loses whole-job atomicity**.
- If chunk 3 fails, chunks 1 and 2 already exist.
- Requires idempotency, offset/lastId tracking, retry handling, and reconciliation.
- You cannot simply assume clear after commit ends every EntityManager/context in Spring.

Choose transaction chunking based on **business requirements**. If an import must be all-or-nothing, one larger transaction may be necessary despite its cost. If incremental ingestion is acceptable, per-chunk commits can fit, provided partial success is handled.

### 8.3. Do not catch per-entity errors and continue using a failed transaction

Error-prone pattern:

~~~java
try {
    em.persist(customer);
    em.flush();
} catch (PersistenceException ex) {
    // Ignore error and keep persisting other customers?
}
~~~

An SQL or persistence error can mark the transaction **rollback-only** or leave the context inconsistent. Never continue using that transaction as if nothing happened.

If business rules require skipping invalid records and continuing:
- Validate data before persisting;
- Isolate records/chunks in separate transactions;
- Write to an error table and resume via checkpoints;
- Use DB staging tables or appropriate batch import workflows;
- Remember unique constraints and idempotent retries.

## 9. Spring Data JPA example: batched updates

A Spring service using an injected `EntityManager`:

~~~java
@Service
public class CustomerBatchService {
    private static final int FLUSH_INTERVAL = 100;

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void renameCustomers(List<Long> customerIds, String suffix) {
        int processed = 0;

        for (Long id : customerIds) {
            Customer customer = em.find(Customer.class, id);
            if (customer == null) {
                continue;
            }

            customer.rename(customer.getName() + suffix);
            processed++;

            if (processed % FLUSH_INTERVAL == 0) {
                em.flush();
                em.clear();
            }
        }

        if (processed % FLUSH_INTERVAL != 0) {
            em.flush();
            em.clear();
        }
    }
}
~~~

For this snippet to compile, the `Customer` entity needs:

~~~java
public String getName() {
    return name;
}
~~~

Spring annotations come from their corresponding Spring packages; **`@PersistenceContext`** belongs to Jakarta Persistence.

Key highlights of the example:
- Entities are loaded via **`find`** and are managed when `rename` runs;
- Dirty checking writes updates on flush;
- Clear detaches processed Customers;
- The transaction remains **one large transaction** because a single `@Transactional` method wraps the entire loop.

### 9.1. Calling saveAll does not automatically flush/clear

~~~java
customerRepository.saveAll(customers);
~~~

`saveAll` saves multiple entities per repository semantics, yet **has no contract to automatically flush/clear every 100 entities or configure optimal JDBC batching**. `saveAllAndFlush` requests a flush after processing per its API, yet also **does not replace clear**, does not commit an enclosing transaction, and does not guarantee a bounded persistence context.

To control large-scale batch ingestion, use `EntityManager` or a chunk-oriented repository/service with clear understanding of persist/merge and transaction scope.

### 9.2. `@Transactional` must actually apply

Spring's standard proxy mechanism has a self-invocation limitation: a method calling another `@Transactional` method **on the same instance** may bypass the proxy.

If a new transaction is needed per chunk:
- Place the chunk-processing method in a separate Spring bean and invoke it through that bean;
- Or use `TransactionTemplate` / an appropriate transaction API;
- Explicitly specify `Propagation.REQUIRES_NEW` if required by the contract.

Do not just put `@Transactional` on a private method assuming each internal call commits separately.

## 10. Using flush/clear on updates, not just INSERTs

Batch updates can also grow the context large:

~~~java
for (Long id : customerIds) {
    Customer customer = em.find(Customer.class, id);
    customer.rename("Customer-" + id);
}
~~~

Loaded Customers become managed and stay in the context until clear/close. You can apply:

~~~java
int processed = 0;

for (Long id : customerIds) {
    Customer customer = em.find(Customer.class, id);
    if (customer == null) {
        continue;
    }

    customer.rename("Customer-" + id);
    processed++;

    if (processed % 100 == 0) {
        em.flush();
        em.clear();
    }
}

if (processed % 100 != 0) {
    em.flush();
    em.clear();
}
~~~

### 10.1. Watch out for source objects from an external list

If code holds:

~~~java
List<Customer> customers = ...; // Initially managed.

for (int i = 0; i < customers.size(); i++) {
    customers.get(i).rename(...);

    if ((i + 1) % 100 == 0) {
        em.flush();
        em.clear();
    }
}
~~~

After the first clear, remaining Customers **that were already loaded into that list beforehand** become detached too—even before the loop processes them! Subsequent `rename` calls only modify detached objects and may emit no SQL UPDATE.

This is a core pitfall when processing many entities: **clear detaches the entire context**, not just the 100 entities "just processed".

Solutions:
- Avoid pre-loading all managed entities before starting;
- Iterate over IDs or pages of IDs, loading managed entities on demand within each chunk;
- If holding detached instances already, reload managed targets or do a controlled merge using the returned value;
- Never assume clear affects only the most recently touched entities.

### 10.2. Do not hold managed references across chunk boundaries

~~~java
Customer first = em.find(Customer.class, 1L);

em.flush();
em.clear();

first.rename("Edit again"); // first is detached.
~~~

If you need to modify Customer#1 again:

~~~java
Customer managedAgain = em.find(Customer.class, 1L);
managedAgain.rename("Edit again");
~~~

Although both variables share the same database ID, they can be different Java references after clear. That is normal.

## 11. ID-based pagination and flush/clear for large datasets

If you need to update every Customer in the database, loading all entities with:

~~~java
List<Customer> all = em.createQuery(
    "select c from Customer c", Customer.class
).getResultList();
~~~

and then processing and clearing **defeats the purpose**: `all` still holds all references, and after the first clear, remaining items become detached.

Instead, paginate **fetching only IDs**, then load managed entities per chunk.

### 11.1. Keyset pagination on a stable primary key

~~~java
public int normalizeNames(EntityManager em, int pageSize) {
    long lastId = 0L;
    int changed = 0;

    while (true) {
        List<Long> ids = em.createQuery(
            """
            select c.id
            from Customer c
            where c.id > :lastId
            order by c.id asc
            """,
            Long.class
        )
        .setParameter("lastId", lastId)
        .setMaxResults(pageSize)
        .getResultList();

        if (ids.isEmpty()) {
            break;
        }

        for (Long id : ids) {
            Customer customer = em.find(Customer.class, id);
            if (customer != null) {
                customer.rename(customer.getName().trim());
                changed++;
            }
        }

        em.flush();
        em.clear();

        lastId = ids.get(ids.size() - 1);
    }

    return changed;
}
~~~

This method **must be invoked inside an appropriate transaction**. The code assumes Customer has `getName`/`rename` and positive IDs. With UUIDs, composite keys, or negative keys, adjust the cursor and ordering accordingly.

**Advantages**:
- Does not load the entire managed graph at once;
- Holds only one page of scalar IDs and entities in that page;
- ID ordering does not shift when modifying only `name`;
- Avoids large-`OFFSET` performance penalties.

### 11.2. Keyset does not automatically guarantee a data snapshot

If other transactions concurrently INSERT/DELETE/UPDATE:
- New rows with ID greater than `lastId` may appear;
- Deleted rows may no longer be found;
- Changed filter attributes may move rows into/out of the result set;
- Isolation level governs what data the transaction sees.

If you need to process a fixed snapshot at a point in time, pick suitable snapshot/isolation or capture the target ID set appropriately. Capping an initial `maxId` can exclude newly inserted rows, though `maxId` **does not solve concurrent deletes/updates**.

### 11.3. Offset pagination can skip records

Suppose a query fetches Customers with `status=PENDING` and each pass sets `status=DONE`. Using:

~~~java
query.setFirstResult(pageIndex * 100)
     .setMaxResults(100);
~~~

the first page leaves the PENDING set after flush; page two with `OFFSET 100` can **skip the next 100 remaining records**. Keyset pagination on an immutable ID avoids OFFSET positional shifting when filter status changes that way, though you must still account for isolation and concurrent writes.

### 11.4. Streams/cursors and clear are not automatically portable

Providers may support streams or scrolling results. Yet **calling clear while an iterator/cursor is open** can affect object state, fetching, JDBC cursors, or continued traversal. In portable JPA, the most controllable pattern is paginating IDs or chunking input outside the ORM, processing a page, flushing/clearing, and reading the next page.

If using Hibernate `ScrollableResults`/`StatelessSession` or driver cursors, follow that version's API and resource lifecycle rules. Do not assume `Query.getResultStream` with millions of managed entities and mid-stream `clear` is always safe.

## 12. Relationships and foreign keys after clear

When batching child rows referencing an existing parent, `clear` can detach the old parent reference. This easily causes **detached entity passed to persist**, or miswritten associations when cascades/states do not align.

Example:

~~~java
@Entity
@Table(name = "departments")
public class Department {
    @Id
    private Long id;
    // ...
}
~~~

~~~java
@Entity
@Table(name = "employees")
public class Employee {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "department_id", nullable = false)
    private Department department;

    protected Employee() { }

    public Employee(Department department) {
        this.department = Objects.requireNonNull(department);
    }
}
~~~

### 12.1. Trap: holding a parent reference across chunks

~~~java
Department department = em.find(Department.class, departmentId);

for (int i = 0; i < employees.size(); i++) {
    Employee employee = new Employee(department);
    em.persist(employee);

    if ((i + 1) % 100 == 0) {
        em.flush();
        em.clear();
        // department is now detached.
    }
}
~~~

After the first chunk, **`department` is no longer managed** in the context. Some providers/mappings may still write the FK using the detached reference's ID, yet cascades and lifecycles can throw errors. Never build a workflow assuming the parent stays managed after clear.

### 12.2. Re-acquiring a managed reference in the new chunk

~~~java
Department managedDepartment = em.getReference(
    Department.class, departmentId);

em.persist(new Employee(managedDepartment));
~~~

You can re-acquire the reference after each clear:

~~~java
Department managedDepartment = null;
int processed = 0;

for (EmployeeInput input : inputs) {
    if (managedDepartment == null) {
        managedDepartment = em.getReference(
            Department.class, departmentId);
    }

    em.persist(new Employee(managedDepartment));
    processed++;

    if (processed % 100 == 0) {
        em.flush();
        em.clear();
        managedDepartment = null;
    }
}
~~~

**`getReference`** may not query the database immediately, so it is not an existence check. An invalid ID may only fail when accessing an attribute or when the DB rejects the FK. If the service must validate Department existence/permissions/status before writing, use `find` or an explicit query instead.

### 12.3. Do not cascade persist to an independent parent

~~~java
@ManyToOne(cascade = CascadeType.PERSIST)
private Department department;
~~~

Do not add `PERSIST` cascade onto an existing Department just to "make saving Employees easier". If a new Employee points to a detached Department, cascade persist can raise errors. Use a managed parent or managed reference of the parent, and align cascades with business ownership.

### 12.4. Do not clear in the middle of building an incomplete aggregate

With Order–OrderLine:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
~~~

If an Order has many Lines, do not clear mid-construction and then keep adding Lines to the detached Order expecting cascade to apply automatically.

Instead:
1. Build reasonably sized Order aggregates.
2. Set both owning/inverse sides via helpers.
3. Persist root and cascaded children.
4. Flush once the aggregate is complete.
5. Clear before starting the next aggregate.

If a single Order has millions of children, use a dedicated ingestion design: persist the root, acquire managed references, and write children in chunks with proper transactions/idempotency. Do not simply drop `clear` into the middle of one huge aggregate.

### 12.5. Clear does not trigger orphanRemoval

Clear detaches parent and children; **it does not delete all children**. `orphanRemoval` applies when a child is removed from a managed relationship under appropriate semantics. Conversely, merging a detached parent whose collection is missing elements can cause unintended DELETEs under orphan removal. When updating an individual child, load the managed child and edit the needed fields rather than merging a partial graph.

## 13. After clear, merge returns a different managed object

~~~java
Customer source = em.find(Customer.class, 10L);

em.flush();
em.clear();

source.rename("From detached"); // No longer dirty-checked.

Customer managed = em.merge(source);
managed.rename("Final value");

em.flush();
~~~

After clear:
- `source` is detached;
- `merge` copies state into a managed target;
- the `managed` return value must be used for further edits;
- `source` itself does not become managed.

Wrong:

~~~java
em.merge(source);
source.rename("Edit after merge"); // Not automatically tracked.
~~~

When `source` has been detached for a long time or holds an incomplete snapshot, merge can overwrite newer state with old state. If you only need to modify one field given an ID, **finding the managed entity and updating that field** is usually safer.

### 13.1. Optimistic locking

~~~java
@Version
private Long version;
~~~

If `source` holds a stale version, `merge`/`flush` can throw **`OptimisticLockException`** when another transaction has modified the same row. Never manually alter the version to force a merge, and never continue a failed transaction. Version protects per-entity concurrency conflicts per JPA semantics; it does not automatically protect multi-row invariants.

## 14. Bulk JPQL DML differs from processing managed entities

When millions of rows need the exact same simple update, finding every entity may be unnecessary:

~~~java
int updated = em.createQuery(
    """
    update Customer c
    set c.name = :newName
    where c.name = :oldName
    """
)
.setParameter("newName", "Unnamed")
.setParameter("oldName", "")
.executeUpdate();
~~~

Bulk JPQL DML:
- Can update many rows in a single statement instead of per-entity dirty checking;
- Skips standard per-row lifecycle callbacks/cascades;
- Does not automatically synchronize already-loaded managed objects;
- Has different version rules, usually not incrementing `@Version` like dirty checking does.

### 14.1. Order when mixing bulk UPDATE/DELETE with EntityManager

~~~java
em.flush(); // Push pending changes before bulk.

int changed = em.createQuery(
    "update Customer c set c.name = :name where c.id > :minId")
    .setParameter("name", "Normalized")
    .setParameter("minId", 100L)
    .executeUpdate();

em.clear(); // Discard managed instances that may now be stale.
~~~

If there are pending changes before bulk DML, flushing first avoids unpredictable write ordering. After bulk DML, `clear` prevents previously loaded entities from retaining stale state and being reused. To read afterward, `find`/query in the context after `clear`.

### 14.2. Bulk DELETE and cascades

~~~java
int deleted = em.createQuery(
    "delete from Customer c where c.name = :name")
    .setParameter("name", "Deactivated")
    .executeUpdate();
~~~

Bulk delete does not execute JPA cascades, `orphanRemoval`, or callbacks the way per-entity `em.remove` does, and FKs can reject DELETE if child rows remain. Only use bulk DML when data and domain rules allow. If per-entity callbacks or lifecycles are required, process managed entities in batches or use an appropriate DB workflow.

### 14.3. Refresh to read DB-generated data

If a database trigger or default computes a new value after INSERT/UPDATE, flush **does not necessarily** update DB-generated fields on the Java instance immediately. With a compatible mapping while the entity is still managed:

~~~java
em.flush();
em.refresh(customer);
String normalized = customer.getNormalizedCode();
em.clear();
~~~

This example assumes Customer has a `normalizedCode` field/getter. **`refresh`** can emit a SELECT and replace managed state; order it properly so pending modifications are not lost.

After clear, the entity is detached:

~~~java
em.clear();
em.refresh(customer); // Invalid if customer is detached.
~~~

To re-read after clear, use `em.find` in the fresh context.

## 15. Flush does not mean a record committed

In a batch job:

~~~java
processed++;
~~~

only indicates the input was processed in code; **it does not prove commit**.

| Metric | Meaning |
|---|---|
| attempted | Input attempted to be processed |
| persistedToContext | Entity passed to `persist` |
| flushed | Passed SQL synchronization point in transaction |
| committed | Changes confirmed by a successful transaction commit |
| failed | Record/chunk hit an error or rolled back |
| skipped | Input skipped per policy |

If an import runs in **one large transaction** with 100 `flush/clear` cycles and rolls back at commit, never report "committed 10,000 rows" just because 10,000 rows were flushed.

### 15.1. Side effects that cannot be rolled back

~~~text
chunk flush succeeds
    → sends "imported" email
    → next chunk fails
    → DB transaction rolls back
    → email was still sent
~~~

If events/emails must be sent only after data has committed, use an after-commit flow or an appropriate **transactional outbox**. **Flush is not a commit boundary** for side effects outside the DB.

## 16. Choosing an approach for processing many entities

| Problem | Approach to consider | Caution |
|---|---|---|
| INSERT many entities with associations/callbacks | Chunked `persist` + `flush/clear` | Keep owning sides and cascades accurate |
| UPDATE per entity using domain methods | `find` by ID/page + mutate + `flush/clear` | Preserves `@Version`/validation |
| UPDATE millions of rows matching a condition | Bulk JPQL UPDATE or SQL | Bypasses normal lifecycle; leaves context stale |
| DELETE many rows with relationships | Batched `em.remove` or DB workflow | Check FKs, cascades, callbacks |
| Very large flat data import | JDBC batching, staging tables, DB COPY/loader | Trades away ORM semantics |
| Large read reporting | DTO projections, paging, provider streams | Avoid building full managed graphs |
| Need checkpoint/resume | Chunk transactions + idempotency | Accepts partial commits |
| Need whole-job atomicity | Single transaction with `flush/clear` | Watch lock/log/duration limits |
| Need external notifications outside DB | After-commit/outbox | Do not rely on flush |

If you merely need to flip `status` on a million rows, an SQL bulk update is likely better than loading every entity. If each row has individual business rules, callbacks, auditing, and optimistic locking, chunked entity management may be right. **Business correctness must drive optimization choices.**

## 17. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Lost INSERT/UPDATEs | `clear` before `flush` | Always flush before clear when keeping pending changes |
| Only first chunk updated | Clear detached pre-loaded, unprocessed entities | Load by chunk/IDs |
| Other transactions don't see data | Flush has not committed | Commit successfully |
| RAM still grows | Caller holds List of entities/DTOs or LOBs | Stream/paginate, drop external references |
| FK/parent detached in later chunk | Parent reference held across clear | Re-fetch via `getReference`/`find` in fresh context |
| Cascade PERSIST fails | Cascading onto existing/detached parent | Align cascade with lifecycle |
| Children get deleted | Merging partial graph + `orphanRemoval` | Modify managed children deliberately |
| JDBC still inserts row-by-row | IDENTITY, or incompatible batch config/driver/SQL | Check provider and ID strategy |
| Flushing every entity is too slow | Excessive synchronization | Tune flush interval |
| SQL error followed by continuing tx | Transaction marked rollback-only/invalid | Roll back, start fresh transaction |
| Entities hold stale state after bulk DML | Bulk bypasses context | Flush before, clear after, reload |
| DB-triggered fields not updated | Missing refresh/generation mapping | Refresh while managed or re-find |
| `em.refresh` complains detached | Called after clear | Refresh before clear or re-find |
| OFFSET skips rows | Updates shift query results | Use keyset/snapshot appropriately |
| Job holds locks too long | Clear does not commit | Revisit transaction chunking |
| `saveAll` still grows context huge | No periodic clear guarantee | Design explicit batched service |
| N+1 queries | Poor fetch plan | Projections / join fetch / batch fetch |
| Retries create duplicates | Missing unique constraints/idempotency | DB constraints and checkpoint logic |
| LAZY fails after clear | Entity is detached | Fetch before clear or re-query |

## 18. Flush and clear apply to the entire persistence context

A dangerous misconception is "flush/clear only affects the 100 entities this loop just processed". In reality, in the standard API:

~~~java
em.flush();
em.clear();
~~~

**there is no entity-list parameter**. They affect the **entire persistence context managed by that EntityManager**, not just a collection chosen by the application.

Suppose another service already modified an entity in the same context:

~~~java
Customer priorityCustomer = em.find(Customer.class, priorityId);
priorityCustomer.rename("Edit in progress");

// Calls batch importer sharing the same em:
importChunk(em, inputs);  // calls em.flush(); em.clear(); inside

priorityCustomer.rename("Continue editing");
// priorityCustomer is already detached after em.clear().
~~~

The importer's flush can write `priorityCustomer`'s changes even though it was not part of the input chunk. The importer's clear also detaches `priorityCustomer`, causing subsequent edits on that same reference not to be tracked automatically.

### 18.1. Consequences for multi-step services

If a transaction must:
1. Update Customer settings;
2. Import a batch of Orders;
3. Continue updating Customer;
4. Commit all;

then **`em.clear()` in step 2** leaves step 3 holding a detached object.

How to resolve:
- Define clear batch-work boundaries;
- After clear, **re-find** any entity that needs further editing;
- Separate responsibilities into distinct transactions/contexts if the domain permits;
- Never call `em.clear()` inside a shared helper invoked by larger services without advertising that side effect;
- Pass DTOs/IDs instead of holding managed references across chunks.

### 18.2. Flush also does not send SQL only for the current batch

If 10 other dirty Customers were already in the same context before entering the importer, an `em.flush()` call synchronizes those 10 Customers too. That can surface constraint errors earlier than expected or emit SQL for unrelated business units.

That is not a bug in flush: it is doing its job of synchronizing the **persistence context**. The flaw is a service design that misunderstood the operation's scope.

### 18.3. Never share an EntityManager across multiple threads

**`EntityManagerFactory`** is designed to create `EntityManager` instances, whereas an **`EntityManager`** must not be shared concurrently across threads.

When parallelizing imports:
- Each worker/task needs its own persistence context and transaction;
- Never share one `EntityManager` or managed entities across threads;
- Partition chunks to avoid writing overlapping rows, backed by DB constraints and optimistic/pessimistic locking;
- Bound concurrent transactions according to database capacity.

Parallel `EntityManager`s have separate identity maps, so clearing one context does not affect another's managed state; however, **DB concurrency** remains a shared concern.

## 19. Testing flush/clear coordination

Write integration tests running against a provider/database close to production. Examples below assume a JUnit test class with a configured transactional `EntityManager`, JUnit assertion imports, and `Customer` from earlier with `getName()`.

### 19.1. Clear after flush detaches entities while DB holds changes

~~~java
@Test
void flushThenClearDetachesEntityAndPreservesChanges() {
    Customer customer = new Customer("C001", "Lan");

    em.persist(customer);
    em.flush();

    Long id = customer.getId();

    assertTrue(em.contains(customer));

    em.clear();

    assertFalse(em.contains(customer));

    Customer reloaded = em.find(Customer.class, id);

    assertNotSame(customer, reloaded);
    assertEquals("Lan", reloaded.getName());
    assertTrue(em.contains(reloaded));
}
~~~

**Flush + clear** ensures the cleared context does not hand back the detached reference; `find`/queries reload state from the DB (subject to applicable caches and provider rules). This tests persistence identity and managed state.

### 19.2. Clear before flush can lose unsynchronized UPDATEs

~~~java
@Test
void clearWithoutFlushDiscardsUnflushedUpdate() {
    Customer customer = new Customer("C002", "Minh");
    em.persist(customer);
    em.flush();
    Long id = customer.getId();

    em.clear();

    Customer managed = em.find(Customer.class, id);
    managed.rename("Unflushed name");

    em.clear(); // Did not flush changes not yet synced to DB.

    Customer reloaded = em.find(Customer.class, id);
    assertEquals("Minh", reloaded.getName());
}
~~~

This demonstrates `clear` discarding pending changes on a managed instance. In complex setups where queries or auto-flush happen before clear, configure test transactions/flush modes appropriately to isolate the no-intermediate-flush scenario.

### 19.3. Changes on a detached object are not automatically saved

~~~java
@Test
void entityIsNotTrackedAfterClear() {
    Customer customer = new Customer("C003", "An");

    em.persist(customer);
    em.flush();
    Long id = customer.getId();

    em.clear();

    customer.rename("Modified while detached");
    em.flush(); // No UPDATE because this object is detached.

    Customer reloaded = em.find(Customer.class, id);
    assertEquals("An", reloaded.getName());
}
~~~

In the same test, **`em.contains(customer)`** is false after clear. To save changes, mutate a newly loaded managed instance:

~~~java
Customer managedAgain = em.find(Customer.class, id);
managedAgain.rename("Modified while managed");
em.flush();
~~~

### 19.4. Chunked imports must process the remainder

~~~java
@Test
void import205CustomersDoesNotMissLastChunk() {
    List<CustomerInput> inputs = new ArrayList<>();

    for (int i = 1; i <= 205; i++) {
        inputs.add(new CustomerInput("C-" + i, "Name-" + i));
    }

    int count = importer.importAll(inputs);

    assertEquals(205, count);

    // Use a new EntityManager to query data after importer commits.
    EntityManager verifyEm = emf.createEntityManager();
    try {
        Long saved = verifyEm.createQuery(
            "select count(c) from Customer c", Long.class
        ).getSingleResult();

        assertEquals(205L, saved);
    } finally {
        verifyEm.close();
    }
}
~~~

Assumes a clean test database or a `COUNT` filtered for this batch test so prior test records do not skew counts. The importer uses its own transaction; avoid running a resource-local importer inside a Spring/JTA test transaction assuming they share the same transaction.

### 19.5. Flush then rollback still does not commit

Test flow with a resource-local transaction:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();
Long id;

try {
    tx.begin();

    Customer customer = new Customer("C-ROLLBACK", "Temporary");
    em.persist(customer);
    em.flush();

    id = customer.getId();
    tx.rollback();
} finally {
    if (tx.isActive()) {
        tx.rollback();
    }
    em.close();
}

// Use a different EntityManager after rollback to look up by id:
EntityManager verifyEm = emf.createEntityManager();
try {
    assertNull(verifyEm.find(Customer.class, id));
} finally {
    verifyEm.close();
}
~~~

This demonstrates **flush is not synonymous with commit**. With sequence IDs, an ID may be allocated and the sequence incremented despite rollback; sequence gaps **do not prove an INSERT committed**.

### 19.6. Other useful tests

| Scenario | What to verify |
|---|---|
| Flush/clear every 50 entities | Context holds only the current chunk's entities |
| Out-of-batch entity in same context | Clear detaches that entity too |
| Parent reference across clear | Service acquires fresh managed reference |
| Child FK | Owning side and DB constraints persist correctly |
| Cascade/Orphan | No unintended data deletions during batching |
| JDBC batch with sequence | Observe statement/batch statistics for your provider |
| IDENTITY | Measure actual INSERT count / round-trips |
| AUTO query mid-loop | Know when provider flushes early |
| Bulk update | Managed state after clear reloads accurately |
| Optimistic locking | Chunks handle conflicts and roll back properly |
| Chunk transaction retry | No duplicates or false committed counts |
| OFFSET when filter changes | No skipped records |
| Keyset pagination | Processes IDs in stable order |
| Error in final chunk | In a single transaction, earlier chunks also roll back |

## 20. Practice exercises

### Exercise 1: Pick the right order

Given:

~~~java
for (int i = 0; i < 1000; i++) {
    em.persist(new Customer("C-" + i, "Name-" + i));

    if ((i + 1) % 100 == 0) {
        em.clear();
        em.flush();
    }
}
~~~

Explain the bug. Rewrite in the right order and handle the remainder if the total is not divisible by 100.

**Guidance:** flush must happen before clear so pending changes synchronize before entities are detached.

### Exercise 2: Which objects does clear affect?

An EntityManager loaded A, B, C. A loop modifies only A and calls `em.flush(); em.clear()`.

Questions:
- Are A, B, C still managed?
- If code modifies B after clear, will the database automatically receive an UPDATE?
- What must be done to continue modifying B?
- Does flush only write A if C was already dirty earlier?

### Exercise 3: 250 entities with interval 100

Describe the flush/clear calls executed. If the transaction rolls back at record 250, how many committed records from this job remain in the DB when everything runs in **one transaction**?

**Hint:** the whole transaction rolls back; there are no "200 committed records" just because two earlier flushes succeeded.

### Exercise 4: Choosing transaction boundaries

One job imports 1,000,000 log rows where incremental chunk saving is acceptable. Another job transfers money between accounts requiring whole-job atomicity.

In both cases, is splitting transactions per chunk appropriate? Why doesn't flush/clear split transactions automatically? What state must be persisted to retry the import job safely?

### Exercise 5: Distinguishing JDBC batching and flush interval

Hibernate is configured with `jdbc.batch_size=50`, flush/clear interval=200, and IDENTITY is used for Customer.

Explain why you cannot guarantee exactly four JDBC batches per chunk, and how IDENTITY can affect insert batching. Propose how to observe JDBC batch statistics instead of guessing from SQL logs alone.

### Exercise 6: Detached parent reference

A managed Department is loaded before a loop importing 500 Employees. Every 100 rows, code flushes/clears.

Why is the Department reference no longer managed in chunk 2? Rewrite using `em.getReference` or `em.find` in the fresh context. At which step should Department existence and permissions be checked?

### Exercise 7: Processing pre-loaded entities

Code loads a `List<Customer>` of 5,000 managed instances, renames each item, and flushes/clears every 100. Why might items after the first clear fail to be dirty-checked?

Propose iterating scalar IDs and finding entities within each chunk.

### Exercise 8: Broken offset pagination

Query Orders with `status=PENDING` using `OFFSET` 0, 100, 200 and mark each page `DONE`. Explain how rows get skipped as the result set changes, and propose keyset pagination by stable ID.

### Exercise 9: Bulk JPQL update

Write JPQL updating all Customers with empty names to `"Unnamed"`. Earlier, the service modified a managed Customer; after bulk update, it still wants to read fresh data.

Identify where `flush`, `executeUpdate`, `clear`, and `find` belong. Why doesn't bulk update run entity callbacks like normal managed updates?

### Exercise 10: Identifying memory efficiency

A batch persists 100,000 Customers and clears every 100, yet still appends each Customer to `List<Customer> allCustomers`.

Why can heap still grow? What other references besides the persistence context can retain memory? How does reading input via stream/iterator help?

### Exercise 11: Verifying flush does not commit

In a resource-local transaction: persist 20 Customers, call `em.flush()`, then `tx.rollback()`. What should you expect when querying from another EntityManager after rollback? Why might the sequence still increment despite no new rows?

### Exercise 12: Can you refresh after clear?

Code:

~~~java
em.persist(customer);
em.flush();
em.clear();
em.refresh(customer);
~~~

Identify the error. To read a value just generated by a DB trigger, where should `refresh` go? Once cleared, how do you reload a managed instance?

### Exercise 13: Optimistic locking error after clear

A Customer is updated, flushed, and cleared; afterward, the detached source is edited and merged after another transaction already updated the same row.

What is the role of `@Version`? If merge/flush reports a conflict, may you continue writing other records in that transaction? How should retries be handled in a new transaction?

### Exercise 14: Designing a Spring batch service

Write a `@Transactional` service with an injected `EntityManager`, iterating IDs, finding Customer, calling a business method, and flushing/clearing every 100. Explain:
- Why calling `repository.save` for every managed entity is unnecessary;
- Why `@Transactional` self-invocation may fail to start a transaction;
- When chunks should be split into separate transactions for checkpointing.

### Exercise 15: Choosing ORM vs. bulk SQL

One job sets `status='EXPIRED'` on 3,000,000 token rows with no lifecycle callbacks and a single SQL condition. Another job updates each Invoice with business validation, auditing, and optimistic locking.

Choose the approach for each job and explain why flush/clear is not the only tool for every batch task.

### Exercise 16: Analyzing a real bug

A system logs:

~~~text
Chunk 1: flushed 100
Chunk 2: flushed 100
Chunk 3: flushed 100
Commit: failed due to unique constraint
HTTP response: 300 rows imported successfully
~~~

Point out why this response can be false if all three chunks share one transaction. Propose reporting success only after commit, plus how to design partial commits if business rules genuinely want each 100-row chunk saved independently.

## 21. Checklist for applying flush/clear in projects

Before using flush and clear inside a large loop, verify:

1. **Unit of work**: single entity, aggregate, or DTO chunk?
2. **Dataset size**: can everything be loaded, or must you paginate/stream?
3. **Persistence context scope**: are other entities outside the batch managed in the same context?
4. **Order**: always flush before clear when preserving pending changes.
5. **Remainder handling**: is the final chunk smaller than the interval flushed?
6. **Transaction**: single transaction for the whole job or one transaction per chunk?
7. **Atomicity**: are earlier committed chunks acceptable if a later chunk fails?
8. **Read path**: are you holding a `List` of managed entities across clear?
9. **Parent references**: do references become detached across chunks?
10. **Owning side**: are FKs and collections updated properly via helpers?
11. **Cascade/orphanRemoval**: any risk of unintended child saves/deletes?
12. **ID generation**: how do IDENTITY/SEQUENCE affect insert timing and batching?
13. **JDBC batching**: configured and measured on actual provider/driver?
14. **Memory**: do external references/LOBs/DTO lists still hold objects after clear?
15. **Flush mode/queries**: could AUTO trigger early flushes on queries inside the loop?
16. **Bulk DML**: could it leave managed objects stale?
17. **Version/concurrency**: how are concurrent updates detected and handled?
18. **DB constraints**: do UNIQUE, NOT NULL, FK, and CHECK actually exist in the DB?
19. **Rollback/retry**: on exceptions, do you roll back and use a fresh context?
20. **Outcome reporting**: only report committed counts after a successful commit; do not confuse flushed with committed.
21. **Testing**: do tests cover flush/clear, detached state, partial chunks, rollbacks, and FKs?
22. **Performance**: have you measured heap, JDBC round-trips, locks, and throughput?

Short reminder:

~~~text
persist / mutate managed entities
              |
              v
       flush() → synchronize SQL inside transaction
              |
              v
       clear() → detach all managed entities
              |
              v
       next chunk: load fresh managed instances
              |
              v
       commit() → complete transaction if successful

flush != commit
clear != delete
clear != rollback
flush/clear interval != JDBC batch size
clear() affects the entire persistence context, not just the current chunk
~~~

**Conclusion:** Coordinating **flush before clear** is an essential technique for bounding persistence context size when processing many entities in JPA. Flush synchronizes pending state with the database, while clear detaches managed instances to avoid pinning huge graphs in memory. Yet this technique only works properly when you remember **clear affects the entire context**, cleared objects become detached, and relationships/foreign keys must be reloaded or re-referenced in the next chunk. Combined with proper transaction boundaries, JDBC batching, pagination, optimistic locking, constraints, and testing, it enables high-volume processing that is **data-accurate, memory-bounded, and operationally stable**, rather than merely fast in a simple loop.
