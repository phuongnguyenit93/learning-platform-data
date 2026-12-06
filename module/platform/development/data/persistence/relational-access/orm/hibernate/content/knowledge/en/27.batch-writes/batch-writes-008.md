# Guarantees, Callbacks, and Batching Capabilities of StatelessSession Across Versions

## 1. Problem statement: batch writing is more than calling insert() repeatedly

When importing one million transaction rows, synchronizing data from another system, or modifying hundreds of thousands of records, the standard approach:

```java
for (ImportRow row : rows) {
    entityManager.persist(toEntity(row));
}
```

can hold too many managed entities in the Persistence Context, driving up memory, dirty checking, and flush duration. Hibernate provides different options for handling this:

1. **Stateful Session + JDBC batching + periodic flush/clear** when full entity lifecycle is required.
2. **StatelessSession** when operating via explicit commands without holding a first-level cache.
3. **Bulk HQL/Criteria/native SQL** when updating/deleting an entire set of rows by predicate without materializing individual entities.
4. **JDBC or database bulk-import mechanisms** when the workload demands optimizations below the ORM level.

A common mistake is treating `StatelessSession` as "a faster Session where all guarantees remain intact". In reality, it is **a different programming model**: no Persistence Context managing entities, no dirty checking, no automatic command cascades, plus significant changes in **callbacks, second-level caching, and batching between Hibernate 6.x and 7.x**.

Desired flow of a job:

```text
CSV / message stream
      |
      v
validate / normalize input
      |
      v
StatelessSession.insert(...) or insertMultiple(...)
      |
      v
Database constraints + transaction
      |
      v
checkpoint / metrics / audit
```

To design it properly, you must answer:

- Which operations are guaranteed to execute when a method returns?
- Are entities still tracked by Hibernate after `insert()`/`get()`?
- Do `@PrePersist`, `@PostPersist`, interceptors, and entity listeners run?
- Which versions does `hibernate.jdbc.batch_size` affect StatelessSession in?
- Does `insertMultiple()` mean one SQL statement or one commit?
- If an exception occurs, does the transaction roll back automatically or must the caller decide?
- What do caches, optimistic locking, DB triggers, and foreign keys still protect?

**Version scope:** this lesson uses Hibernate ORM 6.0–6.6 and 7.0–7.4 APIs as reference examples. This is a Hibernate-specific feature, not standard `jakarta.persistence.EntityManager`. Hibernate evolves continuously; for production code, consult the exact Javadocs **of the actual Hibernate artifact on your classpath** and verify with integration tests.

## 2. What is StatelessSession?

`org.hibernate.StatelessSession` is a command-oriented API for working with entity instances **outside a first-level Persistence Context**.

Hibernate 6.6 example:

```java
import org.hibernate.SessionFactory;
import org.hibernate.StatelessSession;
import org.hibernate.Transaction;

try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        OrderArchive archive = new OrderArchive();
        archive.setId(123L);
        archive.setDescription("Imported");

        ss.insert(archive);
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

A newly `insert`ed entity does not become a managed instance tracked by dirty checking as with `Session.persist(...)`.

Example:

```java
ss.insert(archive);              // Explicit write command.
archive.setDescription("Later"); // Modifies only the Java object.
// No automatic dirty checking.
ss.update(archive);              // Explicit write command needed to update.
```

**There is no stateful-style `flush()`** because StatelessSession does not maintain a queue for Persistence Context transactional write-behind/diff-based dirty checking. Standard `insert`/`update`/`delete` commands target SQL directly; **automatic JDBC batching**, however, can defer dispatching certain statements when explicitly enabled, so batching must be examined separately.

## 3. Comparing Session and StatelessSession by responsibility

| Topic | Stateful Session / EntityManager | StatelessSession |
|---|---|---|
| First-level Persistence Context | Yes | No |
| Identity map for loaded entities | Yes | No |
| Dirty checking | Yes | No |
| Auto-update on managed field mutation then flush | Yes | No |
| Transactional write-behind | Yes | Not in the stateful model |
| `persist`/`merge`/`remove` | Managed entity model | Replaced by explicit `insert`/`update`/`delete` commands per API |
| Cascading via association mapping | Yes when configured properly | Does not auto-cascade on commands |
| Collection persistence | Hibernate tracks managed collections | Does not track collection changes automatically |
| Lazy associations | Triggered automatically per mapping/context | Mainly explicit fetching; do not assume transparent loading |
| L2 cache | Depends on cache mode/config | **Differs by version**: 6.x avoids cache; 7.x uses L2 by default |
| Lifecycle callbacks/interceptors | Normal stateful event pipeline | **Differs by version and callback type** |
| Default JDBC batching | Depends on `hibernate.jdbc.batch_size` and mapping | **Differs by version**; 7.x has dedicated explicit batching |
| Memory for multi-row jobs | Requires flush/clear or closing context | Does not accumulate a managed identity map |

Do not read this table as a promise that StatelessSession "skips all of Hibernate". It still uses mappings, type conversions, dialects, JDBC, transactions, entity metadata, and may use caches/callbacks in specific versions.

## 4. Three kinds of "batch" to keep separate

The word "batch" is often used for three different mechanisms.

### 4.1. Processing multiple objects in a Java loop

```java
for (ImportRow row : rows) {
    ss.insert(map(row));
}
```

This is a **bulk-processing loop**. If each `insert` runs a separate statement, statement count and round trips can still roughly equal the object count. A Java loop alone does not mean JDBC batching.

### 4.2. JDBC batching

The driver receives multiple sets of parameters for a compatible statement:

```text
INSERT INTO archived_orders(id, description) VALUES (?, ?)
  batch values: (1, "A")
  batch values: (2, "B")
  batch values: (3, "C")
```

The goal is reducing the overhead of sending/executing similar statements repeatedly. A JDBC batch **does not guarantee** one SQL statement, one network round trip, or one transaction.

### 4.3. Predicate-based bulk DML

```hql
update OrderArchive a
set a.status = :newStatus
where a.createdAt < :cutoff
```

A single query can update many rows directly in the DB **without** instantiating a Java object per row. This is a set-based operation, distinct from a list of `insert(entity)` calls and distinct from JDBC batching.

### Brief comparison

| Approach | Input | Main work | Responsibility |
|---|---|---|---|
| `ss.insert(entity)` loop | N entity objects | N entity commands | Ordering, transactions, events/callbacks per version |
| JDBC batch | N parameter sets | Grouping compatible SQL commands | Driver, batch size, update counts |
| `ss.insertMultiple(list)` (7.x) | A list of entities | Explicit multi-operation API | Hibernate organizes operations per API |
| HQL `update ... where ...` | Predicate | Bulk DB mutation | Watch out for lifecycle/cache/version |
| DB COPY/bulk loader | Stream/file | Vendor bulk import | Separate dialect, validation, and staging |

## 5. Version milestones: do not say broadly "StatelessSession always skips callbacks"

**This is the most important part of this lesson.** Hibernate documentation sources have changed across versions, and even in 6.6 general docs and Javadocs express things differently. Never turn a sentence from an older version's documentation into a rule for every release.

| Version line | Cache | Callbacks/interceptors | Batching |
|---|---|---|---|
| **6.0–6.5** | Does not interact with L2 per API description | Javadocs describe bypassing event model, lifecycle callbacks, and interceptors | Lacks 7.0's `insertMultiple/updateMultiple/deleteMultiple`; verify batch behavior in exact build |
| **6.6** | Javadocs describe no L2 interaction | `StatelessSession` Javadocs explicitly mention `@PostPersist`, `@PostUpdate`, `@PostRemove`; `Interceptor` also has stateless callbacks; User Guide still has a paragraph mentioning "bypass event model/interceptors" | Lacks 7.0's explicit multi-methods; do not infer batching merely from setting property |
| **7.0 onward** | Uses second-level cache by default; can set `CacheMode.IGNORE` | Javadocs describe certain Post callbacks and stateless `Interceptor` methods | `hibernate.jdbc.batch_size` **has no effect** on StatelessSession; prefer `insertMultiple`/`updateMultiple`/`deleteMultiple`; automatic batching can be enabled via `setJdbcBatchSize` |

Origins of the differences:

- Hibernate ORM **6.5 Javadocs** still stated StatelessSession operations bypass lifecycle callbacks and interceptors.
- Hibernate ORM **6.6 Javadocs** documented `PostPersist`/`PostUpdate`/`PostRemove` callbacks firing after successful operations; `Interceptor` Javadocs distinguish stateful vs stateless callbacks (`onInsert`, `onUpdate`, `onUpsert`, `onDelete` for StatelessSession).
- The Hibernate **7.0 Migration Guide** explicitly noted the default L2 cache change and that `hibernate.jdbc.batch_size` no longer affects StatelessSession.
- Hibernate **7.x StatelessSession Javadocs** confirm the new multi-methods introduced since 7.0.

Therefore, whenever a framework/service relies on `@PrePersist` to populate audit fields, `@PostPersist` to update state, or an `Interceptor` to intercept SQL, **test the exact expected callback** on the exact artifact version. Never collapse the word "callback" into a blanket "has everything" or "has nothing".

## 6. How to verify the project's actual Hibernate version

Do not use the Spring Boot or Hibernate Validator version to guess the Hibernate ORM core version. Transitive dependencies, overrides, and runtime packaging can shift the expected version.

In Java code with Hibernate:

```java
import org.hibernate.Version;

String hibernateVersion = Version.getVersionString();
System.out.println("Hibernate ORM = " + hibernateVersion);
```

You can also inspect the application's Gradle/Maven dependency tree or build lockfile. API docs should be opened at version-pinned URLs, such as:

- `https://docs.hibernate.org/orm/6.5/javadocs/org/hibernate/StatelessSession.html`
- `https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/StatelessSession.html`
- `https://docs.hibernate.org/orm/7.4/javadocs/org/hibernate/StatelessSession.html`

Do not blindly rely on `/current/` if the project still runs 6.4 or 6.6. A behavioral change between versions can affect both correctness and performance.

## 7. First-level cache and identity map: what StatelessSession lacks

With stateful `Session`:

```java
OrderArchive a = session.find(OrderArchive.class, 100L);
OrderArchive b = session.find(OrderArchive.class, 100L);

// Inside the same Persistence Context, usually a == b.
```

`Session` manages a single entity identity with one managed instance within a context.

With `StatelessSession`:

```java
OrderArchive a = ss.get(OrderArchive.class, 100L);
OrderArchive b = ss.get(OrderArchive.class, 100L);

// No identity map guaranteeing a == b.
```

Two objects can represent the same database row without sharing Java identity, or hold state loaded at two different times. This is **data aliasing**.

### Why is data aliasing concerning?

```java
OrderArchive older = ss.get(OrderArchive.class, 100L);
OrderArchive newer = ss.get(OrderArchive.class, 100L);

older.setDescription("A");
newer.setDescription("B");

ss.update(older);
ss.update(newer);
```

Two explicit update commands can sequentially overwrite different states onto the same row. There is no single managed object and dirty checker to reconcile intent.

In a bulk job, you must:

- Avoid accidentally processing the same ID multiple times.
- Define a duplicate policy for imported data.
- Consider version/optimistic locking or SQL conditions.
- Sort/lock/deduplicate input by business key if needed.
- Never use `==` to decide whether two entities represent the same row.

## 8. No dirty checking, no automatic flushing of changes

`StatelessSession#get()` returns a detached object:

```java
try (StatelessSession ss = factory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        OrderArchive order = ss.get(OrderArchive.class, 100L);

        order.setDescription("Recalculated");

        // Only modifies the Java object, no update command yet.
        ss.update(order);

        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

There is no sequence:

```text
get -> mutate field -> commit -> auto dirty checking -> SQL update
```

like stateful Session.

Instead:

```text
get -> mutate field -> update(entity) -> SQL update
```

This makes the operation flow predictable while placing responsibility on the caller to invoke the required commands.

### Should you call flush()/clear() every 50 rows?

That is a stateful `Session` technique to bound the Persistence Context:

```java
session.flush();
session.clear();
```

**Do not copy this pattern directly to StatelessSession**: there is no stateful first-level cache to clear and no equivalent dirty-change flush. Batch size, transaction chunk size, and resource lifecycles must be designed using concepts appropriate to StatelessSession.

## 9. No cascading of entity operations across associations

Suppose:

```java
@Entity
public class ImportBatch {
    @Id
    private Long id;

    @OneToMany(
        mappedBy = "batch",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<ImportItem> items = new ArrayList<>();
}
```

With stateful Session, `persist(batch)` can cascade `PERSIST` to ImportItem per mapping.

With stateless:

```java
ss.insert(batch);
```

**Does not automatically insert all `batch.getItems()`** just because `cascade = CascadeType.ALL` is present. That design limitation is explicitly highlighted in the Javadocs.

### Explicit handling approach

```java
ss.insert(batch);

for (ImportItem item : batch.getItems()) {
    item.setBatch(batch);
    ss.insert(item);
}
```

Insert order must satisfy foreign keys, ID generation, and constraints. If children reference the parent via generated IDs, verify identifiers are generated/assigned at the right time per mapping.

### Database cascades still differ from ORM cascades

`ON DELETE CASCADE` on a foreign key is a **database** mechanism. It can still fire when a stateless session's DELETE removes the parent, even though ORM `CascadeType.REMOVE` is not applied.

Do not confuse them:

- ORM cascade = Hibernate traverses entity associations to issue additional entity operations.
- DB cascade = database executes behavior itself per foreign key constraint.

A DB cascade deleting children does not mean Java `@PreRemove` callbacks on child objects will be called.

## 10. Collections are not managed automatically

Example:

```java
ImportBatch batch = ss.get(ImportBatch.class, 10L);
batch.getItems().add(new ImportItem());

// No persistent collection dirty checking.
```

StatelessSession does not track collection mutations to auto-generate element INSERTs/DELETEs like stateful Session. To write child rows, run appropriate operations directly on each child or choose HQL/JDBC/native SQL.

Certain lazy associations can be fetched explicitly:

```java
ss.fetch(batch.getItems());
```

`fetch(Object)` initializes a lazy association/proxy when supported by mapping and version. **Fetching an association does not enable collection dirty tracking or cascades**.

For use cases needing updates across a complex object graph, stateful `Session` is usually a better fit than StatelessSession.

## 11. What kinds of callbacks exist?

The word "callback" is used for several distinct mechanisms:

### 11.1. Jakarta Persistence entity callbacks

Common annotations:

```java
@PrePersist
@PostPersist
@PreUpdate
@PostUpdate
@PreRemove
@PostRemove
@PostLoad
```

Can live on the entity or on a listener class inside `@EntityListeners`.

### 11.2. Hibernate Interceptor

`org.hibernate.Interceptor` provides methods for stateful operations plus dedicated stateless callbacks like `onInsert`, `onUpdate`, and `onUpsert` in corresponding versions.

### 11.3. Hibernate event system

Internal listeners like pre-insert, post-insert, and the stateful event pipelines. Do not treat them all as equivalent to JPA annotated callbacks or `Interceptor`.

### 11.4. Database triggers

Triggers like `BEFORE INSERT`, `AFTER UPDATE`, etc., are a **database feature**, not a JPA/Hibernate callback. Whenever real SQL reaches the database and a trigger is defined, the trigger runs per DB semantics regardless of the ORM event model.

### 11.5. Application/domain callbacks

Methods called explicitly by application code:

```java
validate(row);
normalize(row);
ss.insert(entity);
emitImportResult(entity.getId());
```

This is explicit application logic; it is always easier to control than relying on a provider-specific callback if an invariant is critical to the job.

**Never use a single test showing "@PostPersist ran" to conclude that `@PrePersist`, `Interceptor`, Hibernate event listeners, and DB triggers all behave the same way.**

## 12. Differences between 6.5 and 6.6 regarding callbacks

6.5 Javadocs state StatelessSession bypasses:

```text
Hibernate event model
Lifecycle callbacks
Interceptors
```

In 6.6, **interface Javadocs explicitly state**:

- `insert(entity)`: `@PostPersist` callback is fired upon successful operation.
- `update(entity)`: `@PostUpdate` callback is fired upon successful operation.
- `delete(entity)`: `@PostRemove` callback is fired upon successful operation.
- `Interceptor` Javadocs distinguish stateful vs stateless callbacks.

Meanwhile, the **6.6 User Guide batching section** still contains a general statement that stateless operations bypass Hibernate's event model and interceptors.

### How to read conflicting documentation?

1. Read the **exact interface/method Javadocs** for the version in use.
2. Check the exact callback your application needs (`Pre` or `Post`? entity listener or `Interceptor`?).
3. Write a small integration test with your exact Hibernate runtime, DB, mapping, and callback class.
4. Treat observed behavior plus version contract as your design baseline.
5. For critical invariants, enforce them with service validation/DB constraints rather than relying purely on callbacks with a history of change.

**Do not conclude that from 6.6 onward all `@Pre...` callbacks are supported** just because Javadocs mention `@Post...` callbacks. Nor conclude "StatelessSession has no callbacks at all" when on 6.6+.

## 13. Why can `@PostPersist` not replace `@PrePersist`?

Example entity:

```java
@Entity
public class OrderArchive {
    @Id
    private Long id;

    private Instant importedAt;

    @PrePersist
    public void setImportedAt() {
        importedAt = Instant.now();
    }
}
```

If a batch job relies on `@PrePersist` to populate a `imported_at NOT NULL` column, a callback difference between versions can cause INSERTs to fail or leave values NULL.

### A sturdier approach for stateless imports

```java
OrderArchive entity = new OrderArchive();
entity.setId(row.id());
entity.setImportedAt(clock.instant());
entity.setDescription(row.description());

validateRequiredFields(entity);
ss.insert(entity);
```

Here required fields are assigned **before the insert command**, independent of whether `@PrePersist` fires.

If stronger guarantees are needed, add:

```sql
imported_at TIMESTAMP NOT NULL
```

or an appropriate default/database trigger. DB constraints remain the final line of defense even when application code has bugs.

### Post-SQL callbacks are not after-commit callbacks

Even if `@PostPersist` runs after a successful INSERT, the transaction can still roll back. Avoid:

```java
@PostPersist
void sendEmail() {
    externalEmailService.send(...);
}
```

assuming the email is only sent once the transaction commits.

For external side effects, use a transactional outbox or a dedicated after-commit mechanism; "Post" callbacks refer only to the lifecycle operation, **not durable commit guarantees**.

## 14. Designing a matrix test for callbacks

Probe entity:

```java
@Entity
@Table(name = "callback_probe")
public class CallbackProbe {
    @Id
    private Long id;

    private String description;

    @Transient
    private final List<String> events = new ArrayList<>();

    @PrePersist
    void prePersist() { events.add("prePersist"); }

    @PostPersist
    void postPersist() { events.add("postPersist"); }

    @PreUpdate
    void preUpdate() { events.add("preUpdate"); }

    @PostUpdate
    void postUpdate() { events.add("postUpdate"); }

    @PreRemove
    void preRemove() { events.add("preRemove"); }

    @PostRemove
    void postRemove() { events.add("postRemove"); }
}
```

This pattern observes callbacks on the **same instance passed by the job**. A real entity class needs constructors, getters, and an injected recorder if observing callbacks inside a separate lifecycle listener. Another test can use a static/test-scoped recorder to observe instances instantiated by Hibernate during queries.

Test model:

```java
CallbackProbe probe = new CallbackProbe();
probe.setId(1L);
probe.setDescription("first");

try (StatelessSession ss = factory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        ss.insert(probe);
        probe.setDescription("changed");
        ss.update(probe);
        ss.delete(probe);
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}

// Assert event list against the contract of the version under test.
```

### Matrix to build

| API | Pre callback | Post callback | Interceptor | Notes |
|---|---|---|---|---|
| `insert()` | `PrePersist`? | `PostPersist`? | `onInsert`? | Record result for exact version |
| `update()` | `PreUpdate`? | `PostUpdate`? | `onUpdate`? | Distinguish from dirty checking |
| `delete()` | `PreRemove`? | `PostRemove`? | `onDelete`? | Check DB cascade separately |
| `get()` | — | `PostLoad`? | `onLoad`? | May differ from `Session` |
| `insertMultiple()` (7.x) | Per element? | Per element? | Which callback? | Do not blindly infer from `insert()` |
| `upsert()` | Per insert or update branch? | Which callback? | `onUpsert`? | Dialect and method specific |

**The `?` marks denote items to verify**, not assertions that callbacks do not run. Test `@EntityListeners` separately from entity-level callbacks if your project uses listeners.

## 15. Hibernate Interceptor is not a JPA callback

In 6.6 and 7.x Javadocs, `Interceptor` has separate method groups for stateful vs stateless:

```text
Stateful:
  onLoad
  onPersist
  onRemove
  onFlushDirty

Stateless:
  onLoad
  onInsert
  onUpdate
  onUpsert
  onDelete
```

Do not port an interceptor relying on `onFlushDirty()` to StatelessSession expecting it to run after `ss.update(entity)`. StatelessSession does not generate stateful-style flush dirty events.

When using an interceptor for normalization/auditing/authorization, verify:

- Does the corresponding stateless callback exist in your **version**?
- Is it registered on the `SessionFactory` or current Session?
- Does it run before or after SQL, and what state is it allowed to mutate?
- With explicit batching, does callback timing relative to execution match expectations?
- Could the callback invoke Hibernate Session/lazy loading and trigger reentrancy?

Safe business invariants should use DB constraints/explicit application logic, whereas interceptors suit well-tested cross-cutting technical concerns.

## 16. Transaction guarantees: DB transactions exist, auto-rollback does not

StatelessSession **does not eliminate transactions**. When operations must be atomic together, use normal transactions:

```java
try (StatelessSession ss = factory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        ss.insert(first);
        ss.insert(second);

        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

When the database and transaction support it, commit/rollback governs whether both INSERTs persist.

### Two things to distinguish

- `ss.insert(entity)` executing a statement successfully **does not mean the transaction committed**.
- StatelessSession Javadocs note that an exception in a stateless session **does not automatically mark the transaction rollback-only in the same way a stateful Session does**.

Therefore, when a command fails, code must explicitly decide to roll back and stop; the DB itself may move the transaction into an aborted state after an SQL error (e.g., many PostgreSQL errors), and handling depends on dialect/transaction manager.

### Why not try to "finish the rest" after an error?

If a job has inserted 499 rows and row 500 violates a unique constraint, continuing to insert row 501 without a clear failure policy can result in:

- The transaction already marked failed by the database.
- Partial data unintentionally committed when using multiple transactions.
- Skewed audits/checkpoints.
- Duplicate records upon import retry.

Decide in advance:

1. **All-or-nothing**: roll back the entire batch transaction when a single row fails.
2. **Best-effort per chunk**: roll back the failing chunk, route bad rows to dead-letter/quarantine, continue with remaining chunks.
3. **Idempotent retry**: use natural/unique keys and checkpoints to prevent duplicate writes.

Never let unhandled exceptions dictate business policy by accident.

## 17. Flush differs from commit; stateless does not make transactions free

In stateful Session, `flush()` sends pending changes without committing.

In StatelessSession, normal `insert`/`update` commands execute directly upon invocation; there is no flush needed to "wake up" dirty checking. Yet:

- The transaction still holds locks and rollback state until commit.
- The driver/database still processes WAL/redo, indexes, and foreign keys.
- `setJdbcBatchSize()` can defer statement execution when automatic batching is enabled.
- Explicit multi-operation methods can execute in batches within the call scope.

**Do not time `insert` calls alone and conclude everything is durable.** To measure throughput accurately, include commit, batch execution, and DB synchronization per policy.

## 18. Batching in Hibernate 6.x: read documentation boundaries carefully

In Hibernate 6.x, the traditional stateless API has `insert`, `update`, `delete`, `get`, and from 6.3 `upsert` (incubating). The `insertMultiple`/`updateMultiple`/`deleteMultiple` suite is marked **Since 7.0**, so do not use them in code targeting 6.6 compatibility.

6.6 Javadocs/User Guide passages emphasize commands normally run synchronously and directly. However, exact stateless batching configuration details in the 6.x line—including the effect of `hibernate.jdbc.batch_size` and `setJdbcBatchSize` in a given environment—must be verified via documentation/version/SQL traces of your runtime. The Hibernate 7.0 Migration Guide explicitly states behavior changed in 7.0; **do not extrapolate backward that every 6.x release shares identical batching**.

### A 6.6 loop

```java
try (StatelessSession ss = factory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        for (OrderArchive archive : chunk) {
            ss.insert(archive);
        }
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

Measure:

- N statement executions or fewer?
- Does Hibernate call JDBC `addBatch/executeBatch`?
- What are the round trips?
- Are statements executed immediately due to ID generation or varying SQL shapes?
- Do batch sizes and update counts match expectations?

If you need guaranteed bulk JDBC behavior in a 6.x-compatible model, consider stateful Session with batching or direct JDBC; never assume a stateless loop turns into a batch automatically.

## 19. Hibernate 7.x: `hibernate.jdbc.batch_size` does not affect stateless

**Official change from Hibernate 7.0:** `hibernate.jdbc.batch_size` **has no effect on StatelessSession**.

This does not diminish that property's importance for **stateful Session batching**. It pertains specifically to the stateless execution path in Hibernate 7.x.

Example config:

```properties
hibernate.jdbc.batch_size=50
```

Do not read that configuration and assume:

```java
for (OrderArchive entity : entities) {
    ss.insert(entity);
}
```

will automatically group into JDBC batches of 50 when using Hibernate 7.x StatelessSession.

### Two options in Hibernate 7.x

1. **Prefer explicit multiple operations** `insertMultiple`, `updateMultiple`, `deleteMultiple`.
2. If automatic batching is truly needed, **explicitly** call `ss.setJdbcBatchSize(n)`, accepting deferred execution semantics.

Javadocs describe the explicit multi-methods as the **preferred** approach; automatic batching turns normally synchronous operations into deferred execution, making error diagnosis and ordering harder to reason about.

## 20. Hibernate 7.x: insertMultiple(), updateMultiple(), deleteMultiple()

From Hibernate 7.0:

```java
import org.hibernate.StatelessSession;

List<OrderArchive> chunk = getNextChunk();

try (StatelessSession ss = factory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        ss.insertMultiple(chunk);
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

Per 7.x Javadocs, these methods execute multiple record operations based on the passed list:

```java
ss.insertMultiple(toInsert);
ss.updateMultiple(toUpdate);
ss.deleteMultiple(toDelete);
```

These APIs are marked `@Incubating` in several 7.x versions; verify API stability on upgrades.

### Things you MUST NOT infer

- One `insertMultiple(list)` **does not guarantee a single SQL INSERT**.
- Does not guarantee a single JDBC call or single round trip.
- Does not guarantee auto-commit after the method.
- Does not guarantee cascading the relationship graph.
- Does not guarantee all stateful callbacks run.
- Does not guarantee immunity from ID generation/DB constraint issues.

**A list of entities** defines the explicit operation scope; actual statements and batching mechanics are governed by Hibernate/driver/dialect.

### Order within the list

Javadocs state processing follows the order of entities in the list. However, distinguish **programmatic execution order** from **record visibility order across transactions**. DB concurrency, triggers, retries, and isolation can still influence observed outcomes.

If parent/child require insertion order for foreign keys, separate phases intentionally and verify SQL/constraints.

## 21. Hibernate 7.x: upsertMultiple() and other cases

7.4 Javadocs also include:

```java
ss.upsert(entity);
ss.upsertMultiple(entities);
```

`upsertMultiple` is documented since 7.0. `upsert` is an operation with database/dialect-dependent insert-or-update semantics, unlike stateful Session `merge`.

Points to watch:

- `upsert` does not perform generated-ID creation in this path and requires assigned identifiers.
- Do not treat upsert as an automatic optimistic concurrency mechanism.
- Ensure proper unique keys/IDs and conflict policies.
- A DB may use SQL `MERGE` or dialect-equivalent syntax.
- When imported data contains duplicate business keys, define whether "last wins", reject, or field merge applies.
- DB triggers and constraints still apply.

Do not use `upsertMultiple` to skip idempotency design; it is merely a primitive data operation.

## 22. Automatic batching via setJdbcBatchSize(): trading off synchronicity

Hibernate 7.x Javadocs allow explicitly enabling automatic JDBC batching:

```java
try (StatelessSession ss = factory.openStatelessSession()) {
    ss.setJdbcBatchSize(32);

    Transaction tx = ss.beginTransaction();
    try {
        for (OrderArchive archive : chunk) {
            ss.insert(archive);
        }
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

This pattern **differs** from the normal example in how SQL is dispatched:

```text
Without automatic batching:
  insert(a) -> execute SQL a
  insert(b) -> execute SQL b
  insert(c) -> execute SQL c

With automatic batching:
  insert(a) -> queue JDBC params
  insert(b) -> queue JDBC params
  insert(c) -> queue JDBC params
  ...
  executeBatch when threshold met / batch closed / transaction completion
```

Consequences:

- An SQL error for a record can surface **later** than its `insert(record)` call.
- Timing of ID generation, returning values, and callbacks must be verified.
- Do not assume a later command already sees a previous command's row before the batch executes, unless the API/DB explicitly guarantees it.
- When debugging, identifying the exact failing row can be harder if batch execution reports a composite error.

Therefore, in Hibernate 7.x, **prefer explicit multi-methods** for well-defined batches; enable automatic batching only after understanding its semantics and testing with your driver.

## 23. JDBC batch size and transaction size are two different numbers

Example:

```text
JDBC batch size       = 40 statements
Entity chunk size     = 200 entities
Transaction chunk     = 2,000 entities
Import job            = 2,000,000 entities
```

Concepts:

| Size | Effect |
|---|---|
| JDBC batch size | Number of compatible parameter sets/SQL executions grouped |
| Explicit list size | Number of entities passed into one `insertMultiple` |
| Transaction chunk size | Number of operations committed/rolled back together |
| Read fetch size | Hint for JDBC driver fetching result rows; **not** JDBC write batching |
| Application queue buffer | Number of input rows held in RAM |

A transaction containing 2,000 entities can call `insertMultiple(listOf200)` 10 times. That **does not mean 10 commits**. Conversely, each 200-entity chunk can be a separate transaction if the job is designed that way.

Choose transaction chunk based on:

- Rollback/retry bounds.
- Redo/WAL volume and lock duration.
- Connection pool/timeouts.
- Checkpointing capability.
- Domain idempotency and consistency.

Do not set every number to 10,000 just to minimize method calls.

## 24. Streaming large datasets without holding all entities in RAM

StatelessSession eliminates the first-level cache, **yet the application itself can still retain too many objects**:

```java
List<OrderArchive> all = loadAllTenMillionRows();
ss.insertMultiple(all);
```

If the list holds ten million objects, memory can run out even though Hibernate does not manage the entities.

Instead:

```text
Source reader
  -> read 200 rows
  -> validate/map
  -> insertMultiple(chunk)
  -> clear application list / release references
  -> read next 200 rows
```

Java pattern:

```java
List<OrderArchive> chunk = new ArrayList<>(200);

for (ImportRow row : sourceRows) {
    chunk.add(toEntity(row));

    if (chunk.size() == 200) {
        ss.insertMultiple(chunk);
        chunk.clear();
    }
}

if (!chunk.isEmpty()) {
    ss.insertMultiple(chunk);
    chunk.clear();
}
```

This snippet targets Hibernate **7.x**, placed inside a managed transaction boundary. `sourceRows` must support incremental reading; if it is already a List holding all data, RAM savings drop. The batch method must finish working with the list before reusing/clearing it; obey the specific method's contract.

## 25. Do not use scroll/stream and forget to close JDBC resources

For a job reading from the database and writing after processing:

```java
try (StatelessSession ss = factory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try (ScrollableResults<OrderArchive> cursor =
            ss.createSelectionQuery(
                "from OrderArchive a order by a.id",
                OrderArchive.class
            ).scroll(ScrollMode.FORWARD_ONLY)) {

        while (cursor.next()) {
            OrderArchive record = cursor.get();
            transform(record);
            ss.update(record);
        }
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

This example shows Hibernate 6.6-style APIs and should be adjusted if newer versions alter `ScrollableResults`/query overloads. In large jobs, **reading and writing to the same table being scrolled** can have driver/lock/cursor visibility restrictions; test against the real DB.

Notes:

- Stateless keeps no first-level cache, yet a JDBC cursor still consumes a connection/resources.
- `ScrollMode.FORWARD_ONLY` suits forward reading when the driver genuinely supports server-side cursors/fetch size.
- The transaction can stay open for the entire scroll duration.
- Do not hold one transaction/cursor open for hours without assessing timeouts and lock/MVCC impact.
- For jobs needing resume/retry, keyset/chunked reads by stable ID are often simpler than holding a long-lived cursor open.

## 26. ID generation and batching capability

Hibernate ID mapping can impact batch write performance.

### 26.1. Assigned ID

```java
@Id
private Long id;
```

The application supplies the ID before calling insert; Hibernate does not wait for the database to return a new ID. This can favor certain batch paths, though uniqueness, consistency, and ID allocation strategy must be ensured.

### 26.2. SEQUENCE or pooled generator

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
```

Certain sequence/pooled generators can allocate multiple IDs efficiently, creating batching opportunities. Details still depend on database dialect, generator mapping, and version.

### 26.3. IDENTITY

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

In some Hibernate/JDBC paths, INSERTs must execute early to retrieve generated IDs, which can restrict batch execution. Generated keys, RETURNING, and multi-insert capabilities depend on provider/driver.

**Do not pick an ID strategy just to force a better JDBC batch benchmark** while neglecting uniqueness, DB constraints, scale, and migrations.

## 27. Optimistic locking and `@Version` are not dirty checking

An entity:

```java
@Entity
public class OrderArchive {
    @Id
    private Long id;

    @Version
    private long version;

    private String description;
}
```

`@Version` is a concurrency mapping mechanism. In StatelessSession, however:

- There is no managed snapshot/diff to detect modified fields automatically.
- `update(entity)` is an explicit command.
- Update SQL, version checks, and generation behavior depend on mapping/version and operation.
- For `upsert`/native/bulk DML, **do not assume** all optimistic locking semantics match managed entity updates.

### Scenario to test

1. Two transactions read the same row and version.
2. Transaction A calls `update(entityA)` and commits.
3. Transaction B uses the stale version to call `update(entityB)`.
4. Check whether Hibernate raises an optimistic locking failure.
5. Inspect the entity's version after update and DB state.

If a use case has the invariant "must not overwrite updates from another transaction", turn that requirement into an integration test; never see `@Version` and assume it suffices for every code path.

## 28. SQL constraints, triggers, and transactions still protect data

Lacking a Persistence Context **does not mean bypassing database constraints**.

Example:

```sql
CREATE TABLE archived_orders (
    id BIGINT PRIMARY KEY,
    external_key VARCHAR(80) NOT NULL UNIQUE,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount >= 0),
    customer_id BIGINT NOT NULL REFERENCES customers(id)
);
```

Database rules:

- `PRIMARY KEY`.
- `UNIQUE`.
- `NOT NULL`.
- `CHECK`.
- `FOREIGN KEY`.
- Triggers and row-level security when configured.

still apply when SQL executes through StatelessSession.

### Entity validation can differ from DB validation

If an application relies on Bean Validation/Jakarta Persistence callbacks to validate entities before `persist`, re-examine those integration points when moving to stateless. **Do not assume `@NotNull`, `@Valid`, and `@PrePersist` provide identical auto-validation across all stateless operations and versions.**

Safe approach:

- Invoke validators/domain validation explicitly prior to commands.
- Maintain DB constraints for mandatory invariants.
- Handle exceptions and map errors back to input records for reporting.

## 29. Second-level cache: a major change from Hibernate 7.0

### Hibernate 6.x

Per 6.5/6.6 Javadocs, StatelessSession does not interact with the second-level cache.

Traditional implications:

- Optimizing bulk streaming avoids maintaining entities in L2 on the stateless path.
- Do not expect a stateless import to auto-populate entity caches.
- If stateful Sessions with caching run concurrently, check cache invalidation/staleness from external data mutations.

### Hibernate 7.x

**StatelessSession uses the second-level cache by default**.

In a bulk job where cache interaction is unwanted:

```java
try (StatelessSession ss = factory.openStatelessSession()) {
    ss.setCacheMode(CacheMode.IGNORE);
    // ... bulk operations ...
}
```

Per the migration guide:

- `CacheMode.IGNORE`: bypasses the second-level cache per migration guidance.
- `CacheMode.GET`: may fit if you want to avoid cache puts while still allowing reads.
- `jakarta.persistence.cache.retrieveMode` and `jakarta.persistence.cache.storeMode` with `BYPASS` can be used per cache guides.

### Do not confuse cache modes

`IGNORE` and `GET` do not serve the same goal. If a job updates millions of entities, creating unnecessary cache entries can cause cache churn/memory pressure. If a job reads hot cached rows, skipping the cache can increase DB reads.

Choose based on throughput and consistency; test with real L2 config. Especially if the application mixes stateful and stateless, understand cache invalidation scopes and transaction commit ordering.

## 30. Mixing stateful Session and StatelessSession in one application

Using both in one system is completely possible, yet they **do not share a first-level Persistence Context**.

```java
OrderArchive managed = statefulSession.find(
    OrderArchive.class,
    100L
);

OrderArchive imported = statelessSession.get(
    OrderArchive.class,
    100L
);

imported.setDescription("Updated by import");
statelessSession.update(imported);
```

The state of `managed` in stateful Session **may remain stale**. Updating via stateless does not automatically mutate managed objects in another context.

If `managed` continues to be used, decide between:

- `statefulSession.refresh(managed)`.
- `statefulSession.clear()` and reloading.
- Separating units of work/transactions.
- Using optimistic locking to prevent lost updates.
- Checking L2 cache when enabled.

Using two Sessions with two connections while assuming they share **the same transaction** is discouraged. If a shared transaction is desired, configure appropriate JTA/connection propagation and test it.

## 31. StatelessSession does not turn queries into set-based bulk DML

If changing the status of one million rows matching a condition:

```hql
update OrderArchive a
set a.status = :status
where a.createdAt < :cutoff
```

it is usually worth trying a **bulk mutation** before:

1. Loading one million entities.
2. Mutating each Java object.
3. Calling `ss.update(entity)` one million times.

Key difference:

| Problem | Option to consider |
|---|---|
| All rows undergo the same predicate-based status change | Bulk HQL/native UPDATE |
| Each row needs custom transformation from a source | StatelessSession or JDBC batching |
| Need cascades, callbacks, and dirty checking | Stateful Session |
| Need per-record read + modify + write without huge identity map | StatelessSession |
| Massive ingestion needing vendor bulk loader | JDBC COPY/bulk API |

StatelessSession suits **entity-oriented commands** that do not need a managed lifecycle; do not assume it is fastest for every kind of bulk mutation.

## 32. Batching and transaction/commit performance

Suppose every transaction commits just one INSERT:

```text
INSERT row1; COMMIT
INSERT row2; COMMIT
INSERT row3; COMMIT
...
```

Even with StatelessSession, throughput will suffer from heavy commit overhead.

With chunked transactions:

```text
BEGIN
  insertMultiple(200 rows)
  insertMultiple(200 rows)
  insertMultiple(200 rows)
COMMIT
```

This reduces transaction boundary overhead. Yet overly large transactions can:

- Hold locks too long.
- Generate huge WAL/redo.
- Increase rollback costs.
- Increase wait times for other transactions.
- Make partial retries hard.

For imports requiring resumption after failure, choose chunk sizes and checkpoints:

```text
chunk 001 -> COMMIT -> checkpoint 001
chunk 002 -> COMMIT -> checkpoint 002
chunk 003 -> ROLLBACK -> retry/quarantine
chunk 004 -> ...
```

Checkpoints must be marked successful **only after actual commit**, not right after `insertMultiple` returns. If the checkpoint lives outside the DB, an idempotency mechanism is needed to handle crashes between commit and checkpoint.

## 33. Retrying imports and duplicate data

A job may rerun due to timeout/crash.

If importing:

```text
source id = EXT-1001
source id = EXT-1002
source id = EXT-1003
```

and the job retries the entire chunk, duplicates must be prevented.

How:

1. Define a unique business key/ID in the database.
2. Decide on insert-only, reject duplicate, or upsert.
3. Check payload when the same key carries different data.
4. Use clear transaction chunks.
5. Have a retry policy for deadlocks/transient errors.
6. Use checkpoints and idempotency keys when integrating with message queues.

Do not treat `ss.upsert()`/`ss.upsertMultiple()` as sufficient for every case. Upsert resolves row existence, yet does not automatically decide conflict policy, external side effects, or event ordering.

## 34. Concurrency and write ordering: guarantees you must not infer

StatelessSession lacks an identity map or dirty checker, yet the database still enforces concurrency control.

Do not infer:

- Calling `insert(A)` before `insert(B)` guarantees users in other transactions always see A before B.
- Using `insertMultiple(list)` means the 1st record has committed when the 2nd starts.
- Batches always write in exact callback/DB trigger order under every optimizing driver.
- Having no first-level cache means lost updates cannot occur.
- Having no auto-rollback means you can continue the transaction after any error.

If order is a business invariant, express it with:

- Foreign key / unique constraints.
- Explicit transaction/command ordering.
- Sequence numbers or monotonic event versions.
- Appropriate optimistic/pessimistic concurrency.
- Multi-transaction integration tests.

Never use callback timing or log output as proof of committed ordering.

## 35. Security, tenancy, and filters in stateless processing

An import job often has broader write privileges than a normal HTTP request.

Verify:

- Is the tenant identifier passed properly into SessionFactory/session context?
- Is schema/database routing right?
- Do Hibernate filters or `@SQLRestriction` apply to specific queries/loads/mutations?
- Is database row-level security enabled?
- Does the job run under an elevated service account?
- Is there auditing for changes requiring traceability?

StatelessSession is not intended to bypass all mapping restrictions. At the same time, **never assume all automatic filters/authorizations of a stateful repository apply identically** to every stateless command and bulk SQL.

In multi-tenant systems:

1. Obtain tenant only from a trusted source.
2. Set session/connection tenant context explicitly.
3. Seed two tenants' data and test against cross-tenant reads/writes.
4. Test delete/update with identical logical IDs across tenants if the schema allows it.
5. Inspect actual SQL rather than trusting API names.

DB constraints/RLS provide an independent safeguard when properly configured.

## 36. Handling validation and auditing without relying on callbacks

Two-step ingest pattern:

```java
public OrderArchive mapValidated(
        ImportRow row,
        Clock clock) {

    if (row.externalId() == null || row.externalId().isBlank()) {
        throw new ValidationException("Missing external ID");
    }

    OrderArchive entity = new OrderArchive();
    entity.setExternalId(row.externalId());
    entity.setDescription(row.description());
    entity.setImportedAt(clock.instant());
    return entity;
}
```

Then:

```java
List<OrderArchive> entities = rows.stream()
    .map(row -> mapValidated(row, clock))
    .toList();

ss.insertMultiple(entities); // Hibernate 7.x
```

If auditing requires `who/when/sourceJobId`, populate those fields explicitly or write an audit/outbox record inside the same DB transaction. Do not place mandatory invariants inside `@PrePersist` assuming StatelessSession will always fire it.

### Why not rely solely on DB defaults either?

DB defaults/triggers protect rows, yet business validation still needs meaningful error messages per input record. Combine:

- Application validation: errors caught near the source.
- DB constraints: final line of defense.
- Transactions: atomicity.
- Audit/outbox: traceability and side effects.

## 37. Testing batching via JDBC instead of just counting SQL log lines

A log showing:

```text
insert into archived_orders (...) values (...)
insert into archived_orders (...) values (...)
insert into archived_orders (...) values (...)
```

does not prove whether the driver batched: some loggers print statements on prepare/bind without reflecting exact `executeBatch()` calls.

To verify, inspect:

- JDBC `addBatch` and `executeBatch` calls (via an appropriate DataSource proxy/driver metrics).
- Number of prepared statement executions and round trips.
- Hibernate statistics where meaningful, understanding each counter's scope.
- Database-side executions/latency/rows affected.
- Driver properties (e.g., rewrite batched statements mode if supported by DB driver).
- SQL generated keys/RETURNING and error behavior.

### Distinguishing batch size from throughput

Batch size 100 is not guaranteed faster than 25:

- Drivers may limit packets/parameters.
- Complex SQL can make large batches slow.
- Indexes/foreign keys/triggers dominate most DB time.
- Wide rows inflate memory and network packets.
- Large transaction chunks increase lock contention.

Benchmark at representative sizes such as 20, 50, and 100 on the target database.

## 38. Regression testing when upgrading from 6.x to 7.x

Because 7.0 changes `hibernate.jdbc.batch_size` and second-level caching, test the following:

| Scenario | Required test |
|---|---|
| `hibernate.jdbc.batch_size=50` with stateless loop | Confirm batching is no longer governed by this property |
| Switching to `insertMultiple` | Verify SQL counts, rows, transaction boundaries |
| Using `setJdbcBatchSize` | Verify deferred execution and error timing |
| Having `@PostPersist`/`@PostUpdate` | Verify actual callback behavior on new version |
| Having `@PrePersist` | Do not assume invocation; test and move mandatory validation out |
| Having custom `Interceptor` | Verify stateless callbacks, not just stateful ones |
| L2 cache enabled | Inspect puts/gets/evictions and staleness |
| Mixing Session and StatelessSession | Verify managed state/cache refreshes properly |
| Entity with `@Version` | Test concurrent updates and stale versions |
| IDENTITY/SEQUENCE | Test generated keys and batching eligibility |
| Parent/child cascades | Confirm no automatic cascade from stateless commands |
| Errors mid-chunk | Verify rollback/checkpoint/retry |

In particular, compare performance **before and after upgrade** because default caching and batching can alter both DB I/O and memory footprint.

## 39. Alternative import approach using stateful Session

If full callbacks/cascades are needed, stateful Session with batching is worth considering:

```java
try (Session session = factory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        int count = 0;

        for (ImportRow row : rows) {
            session.persist(toEntity(row));

            if (++count % 50 == 0) {
                session.flush();
                session.clear();
            }
        }

        session.flush();
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

When configured properly, stateful Session can leverage `hibernate.jdbc.batch_size` and related batching optimizations. Every 50 entities, `flush/clear` bounds managed object count.

### Trade-offs

- Entity callbacks and cascades run per stateful lifecycle.
- Identity map and dirty checking when needed.
- Memory must be managed with flush/clear.
- ID generation and entity relationships affect ordering/batching.
- Not exempt from transaction/DB errors.

**Do not pick StatelessSession just to avoid writing `flush/clear`**, if the use case genuinely depends on stateful guarantees.

## 40. When to choose bulk HQL/native SQL instead of StatelessSession?

Suppose all expired OrderArchives need updating:

```hql
update OrderArchive a
set a.status = :archived
where a.status = :active
  and a.createdAt < :cutoff
```

A set-based statement can process massive rows far more efficiently than:

```java
List<OrderArchive> all = ...;
for (OrderArchive entity : all) {
    entity.setStatus(ARCHIVED);
    ss.update(entity);
}
```

However, bulk HQL/native also bypasses most of the managed entity lifecycle and must handle:

- First-level cache and L2/cache invalidation.
- `@Version`/optimistic concurrency.
- Per-entity callbacks not running like managed updates.
- Database constraints/triggers.
- Business auditing and outbox.

Conclusion: choose **set-based bulk** for uniform transformations that do not need per-object handling; choose **StatelessSession** when you need ORM mapping and individual entity processing without keeping a Persistence Context.

## 41. Common misconceptions

### "StatelessSession has no transactions"

False. It can still participate in JDBC/JTA transactions; you must begin/commit/roll back per transaction manager.

### "StatelessSession always skips every callback"

Not true across versions. 6.5 Javadocs state bypass; 6.6 and 7.x document certain Post callbacks and stateless Interceptor methods.

### "If `@PostPersist` runs, `@PrePersist` definitely runs"

Cannot be inferred. Test each callback separately.

### "PostPersist running means data committed"

No. Callbacks can fire before transaction commit; rollback can still occur.

### "StatelessSession updates when I mutate a field and commit"

No. Explicit `update(entity)` is required.

### "StatelessSession executes `cascade = ALL`"

No. Entity operations do not auto-cascade; handle children explicitly or rely intentionally on DB cascades.

### "StatelessSession never uses L2 cache"

No longer true as of Hibernate 7.0: L2 cache is used by default.

### "`hibernate.jdbc.batch_size=100` will batch stateless in Hibernate 7"

No. Since 7.0 this property has no effect on StatelessSession.

### "insertMultiple is a single SQL statement"

There is no such guarantee. It is a multi-entity operation API.

### "Increasing JDBC batch size increases transaction size"

No. Those are two independent sizes.

### "Without a Persistence Context, there is no stale data"

False. Another stateful Session may hold stale objects; the same StatelessSession can return independent instances representing one row.

### "Not auto-marking rollback means you can continue after any error"

False. The database/transaction manager can still force rollback; the application needs a failure policy.

### "insertMultiple auto-validates every entity and emits audits"

Do not assume that. Validation/callbacks/side effects vary by version and explicit integration.

## 42. Lab 1: verify detached behavior

Create an `OrderArchive` entity with `id` and `description`.

1. Open a StatelessSession and transaction.
2. `get(OrderArchive.class, 1L)`.
3. Mutate `description` **without calling update**; commit.
4. Read from a fresh Session, verifying the DB did not change.
5. Repeat with `ss.update(entity)`.
6. Call `get` twice for the same ID and compare Java identity.

Explain why there is no dirty checking and no identity map.

## 43. Lab 2: callback matrix across versions

Run the same entity/listener test across two Hibernate versions supported by your project (e.g., a 6.x and a 7.x release), each against a compatible database.

Fill out the table:

| Event | 6.x test result | 7.x test result |
|---|---|---|
| `@PrePersist` | Measure empirically | Measure empirically |
| `@PostPersist` | Measure empirically | Measure empirically |
| `@PreUpdate` | Measure empirically | Measure empirically |
| `@PostUpdate` | Measure empirically | Measure empirically |
| `@PreRemove` | Measure empirically | Measure empirically |
| `@PostRemove` | Measure empirically | Measure empirically |
| `@PostLoad` | Measure empirically | Measure empirically |
| Interceptor `onInsert` | Measure empirically | Measure empirically |
| Interceptor `onUpdate` | Measure empirically | Measure empirically |

Goal: prove why **you cannot write a blanket rule "StatelessSession ignores callbacks" for every version**.

## 44. Lab 3: batching benchmark

Seed 20,000 input rows and compare:

1. Hibernate 6.6 stateless `insert` loop.
2. Hibernate 7.x stateless `insert` loop with `hibernate.jdbc.batch_size=50`.
3. Hibernate 7.x `insertMultiple` with list sizes 25, 50, 100.
4. Hibernate 7.x `setJdbcBatchSize(50)` + `insert` loop.
5. Stateful Session with `hibernate.jdbc.batch_size=50`, flush/clear.
6. Direct JDBC PreparedStatement batch if permitted.

Measure:

- Total duration (including commit).
- JDBC addBatch/executeBatch counts.
- Number of statements and DB round trips.
- Peak heap/GC.
- Number of successfully inserted rows.
- Behavior when row 501 violates a constraint.
- Generated ID behavior.

Do not compare based solely on SQL loggers. Use the real driver/DB and equivalent schemas/indexes.

## 45. Lab 4: verify L2 cache after upgrading

1. Enable L2 cache for OrderArchive.
2. Load OrderArchive with stateful Session to populate a cache entry.
3. Read/update via StatelessSession 6.x in your test harness.
4. Read/update via StatelessSession 7.x.
5. Repeat with `ss.setCacheMode(CacheMode.IGNORE)`.
6. Measure cache puts/gets/misses/evictions and check state after commit.
7. Open a new Session and verify whether DB/cache return accurate data.

Note: `CacheMode.IGNORE` is an explicit choice for bulk jobs wanting to bypass cache in 7.x. Do not assume CacheMode affects only performance while ignoring consistency.

## 46. Lab 5: error handling, rollback, and checkpoints

Create 1,000 ImportRows where row 501 duplicates a unique business key.

Requirements:

1. All-or-nothing policy: all 1,000 rows in one transaction.
2. Observe exception and rollback.
3. 200-row chunked policy: when the chunk containing row 501 fails, roll back that chunk.
4. Write a quarantine record for the failing row and retry valid rows under an explicit policy.
5. Write the chunk checkpoint only after commit.
6. Restart the job and verify no duplicate imports.
7. If using automatic batching, observe errors surfacing later at executeBatch.

From there, design an import API returning:

```java
public record ImportResult(
    long received,
    long committed,
    long rejected,
    String checkpoint
) {}
```

Do not assume `received == committed` when the job supports partial success.

## 47. Lab 6: cascades and validation

Create `ImportBatch` containing `ImportItem` with `cascade = CascadeType.ALL` and a database foreign key.

1. Run `session.persist(batch)` using stateful Session.
2. Compare against `ss.insert(batch)` using StatelessSession.
3. Check whether child rows exist.
4. Write code to insert children explicitly.
5. Add `@PrePersist` populating a mandatory field, comparing behavior across both paths.
6. Switch to setting the field before the command + DB `NOT NULL` constraint.
7. Test DB `ON DELETE CASCADE` separately and verify it is not an ORM cascade.

Goal: distinguish the three layers: **mapping cascades, application validation, and database constraints**.

## 48. Pre-production checklist for StatelessSession

| Check | Question |
|---|---|
| Version | Is the actual runtime Hibernate 6.x or 7.x? |
| API | Are `insertMultiple/updateMultiple/deleteMultiple` available? |
| Dirty checking | Does the job call explicit `update` for every change to save? |
| Entity graph | Does it depend on cascades or orphanRemoval? |
| Callbacks | Which `@Pre...`, `@Post...`, interceptors actually fire? |
| Validation | Are mandatory invariants backed by application validation + DB constraints? |
| Cache | Does 7.x need `CacheMode.IGNORE`/GET? |
| Batch setting | Is `hibernate.jdbc.batch_size` confused with stateless 7.x? |
| JDBC execution | Have addBatch/executeBatch/round trips been measured? |
| IDs | Does the identifier generator affect batching? |
| Optimistic lock | Has `@Version` been tested with real conflicts? |
| Transactions | Are rollback policies and chunk boundaries clear? |
| Exceptions | If DB transaction failed, does retry open a new context? |
| Duplicate rows | Are unique keys/idempotency in place? |
| Resource lifetime | Are cursors, Sessions, and transactions closed properly? |
| Tenant/security | Do tenancy/filters/RLS hold under stateless commands? |
| Audit/outbox | Are post-SQL callbacks mistakenly treated as committed? |
| Migration | Have regression tests run when moving 6.x → 7.x? |
| Performance | Benchmarked on real DB/version/schema? |

## 49. Principles to remember

1. **StatelessSession is a command-oriented API without a Persistence Context**, not a stateful Session with a "speed flag" turned on.
2. **No first-level cache, identity map, dirty checking, or stateful transactional write-behind.** Writes/updates/deletes require explicit commands.
3. **No automatic cascades or collection change tracking**; child entities and foreign key order must be handled explicitly.
4. **Callback behavior differs by version and documentation.** 6.5 describes bypass; 6.6/7.x Javadocs document certain `@Post...` callbacks and stateless Interceptor methods. Test each callback individually.
5. **`@PostPersist` is not after-commit**; side effects like sending emails require an outbox/after-commit policy.
6. **From Hibernate 7.0 onward, `hibernate.jdbc.batch_size` does not affect StatelessSession.** Prefer `insertMultiple`, `updateMultiple`, `deleteMultiple`, noting APIs may carry `@Incubating`.
7. **`setJdbcBatchSize` can enable automatic batching in 7.x, yet alters the normal synchronous nature of commands.** SQL/error timing must be verified.
8. **JDBC batch size, list size, and transaction chunk size are independent concepts**; never confuse batching with commit.
9. **Hibernate 7.x interacts with the second-level cache by default**; bulk jobs should actively select a cache mode such as `CacheMode.IGNORE`.
10. **Database constraints/transactions remain active.** Yet exceptions do not automatically set failure policy; the application must roll back/retry/checkpoint properly.
11. **StatelessSession carries data aliasing risks**, and mixing it with stateful Session requires managing stale managed instances and caches.
12. **Not every bulk workload needs StatelessSession.** Set-based HQL/native UPDATE or JDBC bulk loaders may fit better when per-entity objects are unneeded.
13. **Benchmark on your exact version and target DB/driver.** Verify callbacks, JDBC batching, and caching via tests rather than inferring from API names.

When designing a batch write job, distinguish **"which lifecycle guarantees are needed?", "how is SQL actually batched?", and "how do transactions/commits and caches behave in this version?"**. Only after answering all three can `StatelessSession` be used both fast and safely without losing business invariants previously upheld by stateful Session.

### Version-specific references

- [Hibernate ORM 6.5 Javadocs — StatelessSession](https://docs.hibernate.org/orm/6.5/javadocs/org/hibernate/StatelessSession.html)
- [Hibernate ORM 6.6 Javadocs — StatelessSession](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/StatelessSession.html)
- [Hibernate ORM 6.6 Javadocs — Interceptor](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Interceptor.html)
- [Hibernate ORM 6.6 User Guide — StatelessSession and batching](https://docs.hibernate.org/orm/6.6/userguide/html_single/#batch-stateless-session)
- [Hibernate ORM 7.0 Migration Guide — StatelessSession behavior](https://docs.hibernate.org/orm/7.0/migration-guide/#stateless-session-behavior)
- [Hibernate ORM 7.0 What's New — Batch operations and L2 cache](https://docs.hibernate.org/orm/7.0/whats-new/)
- [Hibernate ORM 7.4 Javadocs — StatelessSession](https://docs.hibernate.org/orm/7.4/javadocs/org/hibernate/StatelessSession.html)
- [Hibernate ORM 7.4 Javadocs — Interceptor](https://docs.hibernate.org/orm/7.4/javadocs/org/hibernate/Interceptor.html)
- [Hibernate ORM User Guide — Batching](https://docs.hibernate.org/orm/7.4/userguide/html_single/#batch)
- [Jakarta Persistence specification](https://jakarta.ee/specifications/persistence/)
