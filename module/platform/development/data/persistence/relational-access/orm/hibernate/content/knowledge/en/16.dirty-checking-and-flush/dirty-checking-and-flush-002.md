# Snapshot Comparison vs. Bytecode Enhancement Dirty Tracking in Hibernate

When an entity is managed by a Hibernate `Session` or Jakarta Persistence `EntityManager`, the application can modify Java attributes without directly writing SQL `UPDATE` statements. At **flush** time, Hibernate must determine which objects have changed, which attributes need to be synchronized, and whether DML must be issued. This work is called **dirty checking**.

There are two important ways to recognize changes: **comparing current state against stored state snapshots (snapshot-based dirty checking)** and **tracking modifications inside enhanced entity bytecode (inline dirty tracking)**. Both share the same goal, but they differ in where changes are detected, their cost, and their limitations when values are mutable objects.

This article examines Hibernate ORM 6.x in the context of Dirty Checking and Flush architecture. Enhancement APIs, internal optimization details, and generated SQL may vary across Hibernate versions, mappings, JDBC drivers, and `Dialect`s. Other bytecode enhancement features such as lazy attribute loading and association management are separate capabilities and do not automatically mean dirty tracking is enabled.

## 1. Why does Hibernate need dirty checking?

Suppose an order management application has:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 24)
    private String status;

    @Column(name = "total_amount", precision = 19,
            scale = 2, nullable = false)
    private BigDecimal totalAmount;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public void markPaid() {
        status = "PAID";
    }

    public void changeTotal(BigDecimal amount) {
        totalAmount = amount;
    }

    public String getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public Long getId() { return id; }
}
~~~

When the entity is loaded in a transaction:

~~~java
PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, 42L);

order.markPaid();

// At flush, Hibernate decides whether a SQL UPDATE is needed.
entityManager.flush();
~~~

`markPaid()` only assigns a Java field. Hibernate must know that `status` changed, whether `totalAmount` changed, whether `version` must be incremented, and what SQL needs to be generated.

~~~mermaid
flowchart TD
    A[Entity loaded into Persistence Context] --> B[Application modifies field]
    B --> C[Flush]
    C --> D{Is there dirty state?}
    D -- No --> E[Do not generate entity UPDATE]
    D -- Yes --> F[Identify modified attributes]
    F --> G[Schedule update action and SQL DML]
    G --> H[DB executes within transaction]
    H --> I[Commit or rollback]
~~~

The diagram shows a conceptual flow: flush also handles inserts, deletes, collection actions, and other ORM operations. **Flush differs from commit**: SQL executed inside a transaction can still be rolled back.

## 2. How does snapshot-based dirty checking work?

### 2.1. Loaded state and current state

When Hibernate loads a managed entity, it usually retains **loaded state**: information about the values read or synchronized, organized according to mapping metadata. At flush, Hibernate can compare current state against this snapshot to identify dirty fields.

~~~text
At load time (Order id=42):

Database          Managed object        Loaded snapshot
status = NEW      status = NEW          status = NEW
total = 250.00    total = 250.00        total = 250.00
version = 3       version = 3           version = 3

Application calls order.markPaid():

Managed object        Loaded snapshot
status = PAID         status = NEW
total = 250.00        total = 250.00

At flush:
status: PAID != NEW       → dirty
total: 250.00 == 250.00   → unchanged
~~~

The state snapshot **is not necessarily a full cloned Java entity**. Hibernate stores state for comparison according to metadata and the type system. For mutable values, the snapshot/deep-copy mechanism must accurately reflect mutability to detect changes to internal content.

### 2.2. Comparison steps

In a simplified model, Hibernate:

1. Traverses the entities and collections that may need processing in the persistence context.
2. Reads the state of the attributes to be checked.
3. Compares each appropriate value with the loaded state or uses an existing dirty detection mechanism.
4. Uses Java/JDBC types, converters, equality, and mutability metadata to determine dirty attributes.
5. Creates an entity update action if needed, coordinating versioning, cascades, lifecycle, and collection actions.
6. Sends DML over JDBC at flush, then updates management state per the corresponding lifecycle.

Comparison cost can grow when the context holds many entities with many attributes. However, this is not an obligatory loop scanning every field in every case: Hibernate optimizes for immutable/read-only entities, dirty flags, collections, mapping types, and known states.

### 2.3. Comparison by type semantics

~~~java
order.changeTotal(new BigDecimal("375.00"));
~~~

`BigDecimal` is immutable. Hibernate evaluates values according to the corresponding mapping type rather than necessarily checking whether two objects share the same Java reference. Two distinct `BigDecimal` instances may be considered equal for dirty checking under the type's semantics.

Note that **a setter being called does not always mean an UPDATE**. If the new value does not differ from the snapshot according to how Hibernate determines equality, the entity may still be considered unchanged.

### 2.4. Advantages and limitations

The advantage of snapshot comparison is that it does not require entity classes to be instrumented. It can also detect certain **in-place** changes inside mutable objects if the snapshot/type mapping supports proper copying and comparison.

On the other hand, loaded snapshots have memory overhead, and flush may spend CPU checking attributes even when the application modifies only a small portion. When the number of managed entities is very large, you must consider the size of the persistence context, not just comparison runtime.

## 3. Inline dirty tracking via bytecode enhancement

**Bytecode enhancement** is the process of modifying an entity class's bytecode after compilation or during class loading in a supported environment. Hibernate injects logic so the entity records its own changes. When **inline dirty tracking** is enabled, Hibernate can ask an enhanced entity which attributes have been marked modified, instead of always having to find differences by comparing every attribute.

~~~mermaid
flowchart LR
    A[Java entity source] --> B[Compile .class]
    B --> C[Hibernate enhancer]
    C --> D[Enhanced entity bytecode]
    D --> E[Assign attribute]
    E --> F[Mark field dirty]
    F --> G[Flush reads tracking information]
    G --> H[Update actions / SQL]
~~~

### 3.1. Conceptual instrumentation example

The following is **pseudocode**, illustrating the idea only. It is not a public API to write manually into entities:

~~~java
// PSEUDOCODE - do not copy into production entities.
class EnhancedOrderConcept {
    private String status;
    private Set<String> dirtyFields = new HashSet<>();

    private void writeStatus(String newValue) {
        status = newValue;
        dirtyFields.add("status");
    }

    Set<String> dirtyFields() {
        return dirtyFields;
    }
}
~~~

In real Hibernate, the enhancer may add internal interfaces/hooks, interceptors, and specially named methods; data structures and tracker reset behavior vary by version. The application writes `order.markPaid()` as usual, while the instrumented bytecode detects the corresponding field write.

### 3.2. Comparing the two ways of detecting changes

| Aspect | Snapshot-based checking | Enhanced inline dirty tracking |
| --- | --- | --- |
| Primary signal | Difference between loaded state and current state | Change information recorded by enhanced entity when a field is written |
| Detection timing | Primarily during flush/dirty check | Signaled immediately during instrumented field operations; flush uses that info |
| Build/load dependency | No enhancement needed for normal use cases | Bytecode must actually be properly enhanced |
| Many fields, very few changes | May incur comparison overhead | Can reduce the number of comparisons needed |
| Mutable value modified in place | Detectable if snapshot and mutability are correct | **Not guaranteed** that internal edits bypassing field writes are recorded |
| Collections | Needs separate collection state/snapshot | Still needs separate collection handling |
| Assignment cost | Normally no dirty instrumentation | Adds minor overhead to instrumented operations |
| Snapshot in memory | Normally retains loaded state | **Not guaranteed** to eliminate all snapshots/loaded state |
| Column selection in SQL UPDATE | Based on dirty info + mapping/update strategy | Still based on dirty info + mapping/update strategy |
| Optimistic locking | Combined with `@Version`/locking | Combined with `@Version`/locking in the same way |

The two mechanisms are not necessarily mutually exclusive. Hibernate may still need snapshots, type descriptors, or fallback mechanisms depending on entity state and attribute types even when the class is enhanced.

### 3.3. Trading flush-time cost for field-assignment cost

Snapshot checking may spend significant time at flush inspecting state. Inline tracking adds change recording when a field is assigned, thereby reducing some diffing work at flush.

If a transaction loads thousands of entities and modifies only a few fields, the second approach **has the potential** to save CPU. Conversely, if millions of field writes occur on enhanced entities, the trackers themselves also have cost. SQL I/O, lock contention, still-needed snapshots, and persistence context traversal remain; enhancement cannot be assumed to always be faster from description alone.

## 4. Why are mutable attributes a special case?

The deepest difference emerges when an object changes **without the field in the entity being reassigned**.

### 4.1. `Date#setTime()` is not an entity field assignment

Suppose an entity has:

~~~java
import java.util.Date;
import jakarta.persistence.Temporal;
import jakarta.persistence.TemporalType;

// Inside @Entity:
@Temporal(TemporalType.TIMESTAMP)
private Date reviewedAt;

public Date getReviewedAt() {
    return reviewedAt;
}
~~~

The application writes:

~~~java
Date date = order.getReviewedAt();
date.setTime(date.getTime() + 86_400_000L);
~~~

Here there is no `order.reviewedAt = ...` statement. A tracker that only records **field assignment** operations will not automatically see an internal mutation inside `Date`. Meanwhile, a snapshot checker can detect the different timestamp if type metadata and deep-copying are correct.

**Do not conclude** that "enabling enhancement means Hibernate misses every mutable type". How Hibernate handles mutable values, type comparators, and fallbacks can vary by version/mapping. What is certain is that **tracking field writes alone is insufficient to guarantee visibility of every internal object mutation**.

### 4.2. Prefer immutable types when appropriate

~~~java
import java.time.Instant;

// Inside @Entity:
private Instant reviewedAt;

public void rescheduleReview(Instant newTime) {
    this.reviewedAt = newTime;
}
~~~

`Instant` is immutable: the application replaces the whole field value, making update intent explicit and friendly to both trackers and snapshots. With `Date`, you can assign a new object and use defensive copies:

~~~java
public void rescheduleReview(Date newValue) {
    this.reviewedAt = newValue == null
            ? null
            : new Date(newValue.getTime());
}

public Date getReviewedAt() {
    return reviewedAt == null
            ? null
            : new Date(reviewedAt.getTime());
}
~~~

This also prevents code outside the entity from holding a reference to an internal mutable object and mutating it unpredictably.

### 4.3. Byte arrays and mutable JSON

~~~java
import java.util.Map;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

// Inside @Entity:
private byte[] checksum;

@JdbcTypeCode(SqlTypes.JSON)
private Map<String, Object> attributes;
~~~

These edits:

~~~java
entity.getChecksum()[0] = 7;
entity.getAttributes().put("priority", "HIGH");
~~~

mutate elements of an array or `Map`. They do not necessarily produce a new assignment to the `checksum`/`attributes` fields, so you cannot rely solely on a field-write tracker.

With JSON/custom types, pay attention to `JavaType`, mutability, equality, serialization, and snapshots/deep copies. If a snapshot holds the exact same reference to the mutated object, both "before" and "after" may change together, losing the ability to compare accurately. Proper type configuration matters more than assuming a single annotation can automatically detect all mutations.

### 4.4. Collections are more than basic fields

With `@OneToMany` or `@ElementCollection`, Hibernate usually manages a **PersistentCollection wrapper**, membership snapshots, and separate actions:

~~~java
order.getItems().add(new OrderItem(...));
~~~

This is a collection mutation, not just `order.items = ...`. Entity bytecode-enhanced dirty tracking does not replace collection dirty checking, cascades, orphan removal, join tables, or foreign key updates.

If you call `order.getItems().get(0).setQuantity(4)`, the change belongs to the `OrderItem` entity, and `OrderItem` has its own dirty checking. For an internally mutated `@Embeddable`, you must also understand how Hibernate handles composite values and enhancement by version.

## 5. Flush processing sequence in both approaches

### 5.1. Snapshot comparison

~~~text
Load entity
   ↓
Manage entity + loaded snapshot
   ↓
Application changes values
   ↓
Flush
   ↓
Compare current state with loaded snapshot
   ↓
Determine dirty fields/actions
   ↓
Execute INSERT/UPDATE/DELETE/collection DML
   ↓
Transaction commit or rollback
~~~

### 5.2. Enhanced inline tracking

~~~text
Load enhanced entity
   ↓
Application writes instrumented field
   ↓
Enhanced entity records change
   ↓
Flush reads tracking data
   ↓
Hibernate combines it with mapping/type/collection requirements
   ↓
Determine update actions
   ↓
Execute SQL within transaction
~~~

Both still depend on the persistence context, transaction, action queue, and flush mode.

~~~java
entityManager.getTransaction().begin();
PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, 42L);

order.markPaid();          // Changes Java state.
entityManager.flush();     // May execute UPDATE.
entityManager.getTransaction().commit();
~~~

**Setters do not send SQL immediately by themselves.** `flush()` synchronizes SQL but **does not commit**; the transaction can still roll back. Under `FlushModeType.AUTO`, Hibernate may auto-flush before certain queries or at commit depending on rules and provider. `FlushModeType.COMMIT` or Hibernate-specific flush modes alter timing and semantics accordingly; enhancement does not replace flush modes.

### 5.3. Flush handles more than entity fields

Within the same flush, Hibernate may also have to process:

- Entity inserts/deletes, generated identifiers, and generated values.
- Collection add/remove/update, orphan removal, and association ownership.
- Cascading, lifecycle callbacks, and interceptors.
- Optimistic locking via `@Version` and other lock types.
- JDBC batching, SQL ordering, and DB constraints.
- Values handled specially by converters or custom types.

Therefore even when an enhanced tracker reports no dirty properties, Hibernate still needs to handle other work in the persistence context.

## 6. Dirty tracking differs from `@DynamicUpdate`

Distinguish between:

1. **Dirty detection:** Hibernate knows which entity/fields were modified.
2. **Update SQL strategy:** Hibernate decides which columns appear in `UPDATE SET`.

By default, an entity update may use **static SQL** including many updatable columns, even if only one property differs:

~~~sql
-- Illustrative, not promising exact SQL for every mapping:
update purchase_orders
set status = ?, total_amount = ?, version = ?
where id = ? and version = ?;
~~~

If `@DynamicUpdate` is enabled:

~~~java
import org.hibernate.annotations.DynamicUpdate;

@Entity
@Table(name = "purchase_orders")
@DynamicUpdate
public class PurchaseOrder {
    // Fields similar to example.
}
~~~

Hibernate may generate SQL that updates only the required columns along with the version:

~~~sql
-- Illustrative when only status is dirty:
update purchase_orders
set status = ?, version = ?
where id = ? and version = ?;
~~~

`@DynamicUpdate` **does not enable bytecode enhancement**. Snapshot checking can still identify dirty fields to generate dynamic updates; enhanced tracking can also work without dynamic updates. Dynamic SQL can reduce the number of columns written, but creates more statement variants, affecting statement caches, batching, and SQL generation cost. The choice depends on workload.

### 6.1. `@Version` solves a different problem

`@Version` supports optimistic locking **across transactions**. If transactions A and B load the same entity with version=3, and A updates it to version=4, then B's update with `version=3` can fail and Hibernate reports a conflict.

Snapshot/inline trackers only tell **what changed within a single context**. They do not by themselves prevent lost updates across two persistence contexts; optimistic/pessimistic locking, isolation, and a conflict policy are required.

## 7. Configuring bytecode enhancement

### 7.1. Build-time enhancement with Maven

One approach is using `hibernate-enhance-maven-plugin` matching the Hibernate version. Example configuration with illustrative version **6.6.0.Final**:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.hibernate.orm.tooling</groupId>
      <artifactId>hibernate-enhance-maven-plugin</artifactId>
      <version>6.6.0.Final</version>
      <executions>
        <execution>
          <goals>
            <goal>enhance</goal>
          </goals>
        </execution>
      </executions>
      <configuration>
        <enableDirtyTracking>true</enableDirtyTracking>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

When applying to a real project, use the **exact version** matching your Hibernate ORM runtime instead of copying the illustrative version number. Plugin goals, default properties, and activation flags can differ between Hibernate 5, 6, and 7. Check Hibernate's version documentation and build lifecycle before integrating.

Build-time enhancement transforms `.class` files during the build process. There is no need to manually insert internal tracker methods into Java source.

### 7.2. Gradle and runtime enhancement

Hibernate provides Gradle enhancement plugins/integrations in supported version lines. Groovy DSL and Kotlin DSL syntax differ; whichever module contains entities must be processed appropriately. Besides build-time, some environments can use load-time enhancement/Java agents, depending on class loaders, class-loading timing, and container integration.

Key points to verify:

- Does the build actually run the enhancer on the entity classes that will be deployed?
- Is the runtime artifact truly the enhanced artifact?
- Are other tools also transforming bytecode (weaving, frameworks, test runners)?
- Is dirty tracking enabled per the configuration and version?
- Are lazy attribute loading / association management needed and enabled separately?
- Do entities contain mutable types or custom mappings requiring extra caution?

**Enhancement does not make `Session`/`EntityManager` thread-safe.** They must still be used within proper unit-of-work boundaries, without sharing a single session across multiple threads.

## 8. CPU and memory cost: when is it beneficial?

A simple model: if a persistence context has `n` entities, each with `p` properties, naively comparing every property can correspond to `O(n × p)` inspections. If only `k` field writes are recorded, inline tracking can avoid most attribute comparisons when `k` is much smaller than `n × p`.

That is only an **explanatory estimate of the mechanism**, not a fixed complexity for Hibernate: entity state, type descriptors, collection checking, snapshots, callbacks, and optimizations can alter actual work.

| Scenario | Observation |
| --- | --- |
| A transaction loads 2–5 simple entities | Snapshots are usually good enough; enhancement benefit may be small |
| A transaction has very many managed entities, with few changes | Enhanced tracking has potential to reduce CPU time for property diffing |
| A batch modifies most entities | SQL/JDBC and locks may be the main bottleneck; tracking does not replace batching |
| Entities have many mutable values modified in place | Needs proper type/mutability policy; enhancement alone does not guarantee detection |
| Entities are mostly immutable/read-only | Hibernate can avoid part of dirty checking via mapping and read-only sessions |
| Large collections with many modifications | Collection snapshots/actions remain significant |
| Long-lived objects spanning multiple transactions | Must handle stale state and memory; enhancement does not solve everything |
| Goal is reducing `UPDATE` column count | Look at `@DynamicUpdate` and actual queries, not just the dirty tracker |

### 8.1. Are loaded snapshots still present after enhancement?

Do not claim that enhancement removes all loaded state. Hibernate may still need prior state for optimistic locking, state comparisons, collection snapshots, converters, callbacks, and other processing branches. Memory reduction depends on entity type, mapping, and version.

When considering optimization, measure **heap allocations, memory footprint, flush CPU, number of SQL statements, and DB latency**. Both dirty checking mechanisms can emit the **exact same SQL**, so merely counting `UPDATE`s is not enough to compare performance.

### 8.2. Be careful with "setter ran means dirty"

With snapshots, if a setter is called but the value still equals the old state, Hibernate can treat the property as unchanged. With an enhanced tracker, whether writing the same value marks it dirty can depend on instrumentation/version; do not assume every setter call always generates an `UPDATE`.

~~~java
// If status was already "PAID":
order.markPaid();
~~~

This statement alone does not prove a database change occurred. One must consider type semantics, tracker behavior, read-only mapping, and update scheduling.

## 9. Entity lifecycle: managed, detached, and merge

Dirty tracking does not automatically save an entity once it has left the persistence context.

~~~java
PurchaseOrder detached;

try (Session session = sessionFactory.openSession()) {
    detached = session.get(PurchaseOrder.class, 42L);
}

detached.markPaid();  // Only modifies a detached Java object.
~~~

Even if the class is enhanced, the `detached` entity no longer has a managing session to flush. In a new context, you can load a managed entity and apply the command:

~~~java
PurchaseOrder managed = em.find(PurchaseOrder.class, 42L);
managed.markPaid();
~~~

Or use `merge` when appropriate for the business need:

~~~java
PurchaseOrder managed = em.merge(detached);
~~~

`merge` returns a **managed instance** receiving the copied state; the `detached` argument remains detached. Do not rely on a detached entity's tracker to automatically synchronize with the database or replace concurrency management.

Easily confused APIs:

| API | Primary effect |
| --- | --- |
| `flush()` | Synchronizes pending DML to the DB within the transaction |
| `clear()` | Detaches all managed entities; unflushed pending changes may no longer be synchronized |
| `detach(entity)` | Stops managing one entity |
| `refresh(entity)` | Reloads managed entity state from the DB; may overwrite local changes |
| `close()` | Closes the session/entity manager and its context |
| `merge(detached)` | Copies state to a managed instance and returns that instance |

Bytecode enhancement does not alter these fundamental lifecycle contracts.

## 10. Not every dirty field is written to the database

Several situations prevent a change from producing an expected `UPDATE`:

- The entity is no longer managed (`detach`, `clear`, or closed session).
- The attribute has `@Column(updatable = false)`.
- The entity is declared immutable/read-only via mapping or session.
- The new value is considered equivalent to the snapshot by type semantics.
- In-place modification in a mutable value is not handled properly by tracking/types.
- Flush mode and transaction have not synchronized at the point of observation.
- The application changed the field and then changed it back to the old value before flush.
- A transaction failure caused DML to roll back.

`@Immutable` and read-only mode allow Hibernate to skip certain dirty checks/updates according to their semantics. They are not "faster versions of enhancement"; use them when the domain genuinely forbids updating the entity.

### 10.1. DB-side triggers, native SQL, and bulk HQL

If a DB trigger updates another column, or the application executes native SQL/bulk HQL bypassing managed entity state transitions, the persistence context may hold stale state.

~~~java
em.createMutationQuery(
        "update PurchaseOrder p set p.status = :status"
    )
    .setParameter("status", "ARCHIVED")
    .executeUpdate();
~~~

Bulk DML is not like operating on individual managed entities: it can bypass per-entity dirty checking/callbacks/optimistic locking semantics and does not automatically refresh existing managed objects. Manage `flush`/`clear`/`refresh` and transactions as needed.

Enhanced inline tracking only records changes along paths observable by the enhanced entity; it does not automatically detect changes made by triggers or another service in the database.

## 11. Dirty tracking with associations and collections

Suppose:

~~~java
// Inside Order entity:
@OneToMany(mappedBy = "order",
           cascade = CascadeType.ALL,
           orphanRemoval = true)
private List<OrderItem> items = new ArrayList<>();
~~~

Different operations require different mechanisms:

| Operation | Involved entity/state |
| --- | --- |
| `order.setStatus("PAID")` | Basic property of `Order` |
| `order.getItems().add(item)` | Managed collection membership; cascade/association |
| `order.getItems().remove(item)` | Collection dirty state, possibly orphan removal |
| `item.setQuantity(5)` | Basic property of `OrderItem` entity |
| `order.setItems(newList)` | Replacing collection reference; wrapper/ownership must be handled properly |

Inline tracking of `Order.status` does not replace collection snapshots and the action queue. If a relationship is bidirectional, keep the owning side synchronized in Java per the mapping. Bytecode enhancement has a separate *association management* feature in some versions, but that is not dirty tracking.

## 12. Custom types and `MutabilityPlan`

For a custom basic type, Hibernate needs to know:

1. Equality semantics of the Java value.
2. Whether the value is immutable or mutable.
3. How to copy/snapshot if mutable.
4. How to bind/extract via JDBC or converter.
5. Behavior with `null`, dirty checking, and cached state.

An immutable value object is usually easier to manage:

~~~java
public record Money(
        java.math.BigDecimal amount,
        String currency
) {}
~~~

If `Money` is stored via `@Embeddable` or an appropriate mapping, replacing the whole value object is an explicit operation. By contrast, a custom `MutableSettings` mutating an internal `Map` may not trigger a field assignment on the entity.

~~~java
public final class MutableSettings {
    private final Map<String, String> values = new HashMap<>();

    public void set(String key, String value) {
        values.put(key, value);
    }
}
~~~

This example assumes imports for `java.util.Map` and `java.util.HashMap`. When using a custom `JavaType`/`JdbcType`/`UserType`, define `MutabilityPlan` and equality to match the domain. A snapshot holding the same reference to a mutable object can cause both "before" and "after" to change together, breaking comparison.

## 13. Observing SQL and analyzing symptoms

In development, Hibernate 6 typically uses logger `org.hibernate.SQL` at DEBUG level to view statements, and `org.hibernate.orm.jdbc.bind` at TRACE level to inspect parameters when genuinely needed. Specific logger configuration depends on Spring Boot/Logback/Log4j; bind tracing can expose sensitive data, so do not enable it casually in production.

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, 42L);
order.markPaid();
em.flush();

order.changeTotal(new BigDecimal("390.00"));
em.flush();
~~~

Practical observations: number of `UPDATE`s, `SET` columns, flush timing, `version` changes, whether `@DynamicUpdate` is present, which collections are synchronized, driver, and transaction behavior. **A reasonable SQL UPDATE alone does not prove bytecode enhancement is enabled**, because the snapshot checker can produce that exact same SQL.

| Symptom | Explanations to investigate |
| --- | --- |
| Setter called but no SQL | Value matches snapshot; entity detached/read-only; flush has not occurred; column not updatable |
| Multi-column SQL update despite modifying one field | Static update SQL or other attributes/version written together |
| Modified JSON `Map` with `put` but no DML | Mutable type, snapshot/deep copy, and field-write tracking need review |
| Collection updated even though parent field was not reassigned | `PersistentCollection` recorded membership change |
| Entity is enhanced yet flush still takes time | Collections, action queue, snapshots, JDBC, locks, or DB I/O still have cost |
| After bulk update, `find` returns stale data | First-level cache retains managed state; bulk DML does not auto-refresh |
| Two transactions overwrite each other | Need optimistic/pessimistic locking, not changing dirty checking |
| Changes to detached object are not written | No persistence context managing the object at flush time |

## 14. Choices in application scenarios

### 14.1. Short REST CRUD

A service loading a few entities, modifying several fields, and committing usually works well with default dirty checking. Enhancement is not mandatory for the ORM to update properly. If performance profiling does not show significant dirty checking overhead, prioritize clear code/domain and concise transaction scope.

### 14.2. Large batches with many managed entities

Enhanced tracking can be helpful when entities have many fields but few change, though **chunked flush/clear**, transaction boundaries, ID generators, and JDBC batching remain the primary factors. Keeping 100,000 entities in one persistence context can cause memory pressure even with enhancement enabled.

### 14.3. Applications with many mutable values

`Date`, arrays, JSON `Map`s, or custom mutable types require deliberate design of equality, snapshots, and state modification. Prefer immutable value objects and replacing with a new value when suitable. Do not rely solely on a field-write tracker.

### 14.4. Wanting SQL to update only modified columns

Consider `@DynamicUpdate`, updatable columns, `@Version`, and actual SQL logs. Bytecode tracking helps detect changed fields but does not by itself guarantee an `UPDATE` writes only a single column. Measure dynamic SQL cost vs. benefit on the real DBMS.

### 14.5. Multi-threaded and multi-transaction systems

Each unit of work needs its own appropriate session/transaction; enhanced entities are not safe for arbitrary mutable state sharing across threads. `@Version` and locking resolve transaction conflicts; the first-level cache only manages entity identity within its own context.

## 15. Self-reflection questions

1. An entity has 60 attributes, yet only one setter is called. Why might snapshot checking compare more values than inline tracking?
2. An entity holds `Date reviewedAt`; `reviewedAt.setTime(...)` is called without reassigning the field. Why might a field-write tracker miss this change?
3. With `@DynamicUpdate` and without enhancement, can Hibernate identify dirty fields to generate dynamic SQL?
4. With `@ElementCollection List<String> tags`, calling `tags.add("new")`. Why is this not just a basic field assignment?
5. After `flush()` followed by `rollback()`, is the data considered committed?
6. An entity is enhanced but detached. Does modifying it cause another session to write to the DB automatically?
7. Two transactions both modify `PurchaseOrder#42`. Why doesn't dirty tracking replace `@Version`?
8. If both approaches generate identical SQL, what additional metrics are needed to compare their performance?

**Hints:** (1) snapshot comparison checks old/current, inline tracking has a dirty attribute set; (2) no entity field write occurred; (3) yes, dynamic SQL is separate from the detection mechanism; (4) Hibernate manages collection state separately; (5) no; (6) no; (7) concurrency differs from local dirty state; (8) flush CPU, allocations/heap, transaction duration, and database I/O.

## 16. References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): sections on dirty checking, bytecode enhancement, persistence context, flush, and mutable values.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): select the enhancer/plugin guide and migration guide for the exact Hibernate version in use.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): contracts for entity state, `EntityManager`, `flush`, managed/detached lifecycle, and transactions.

**Key takeaway:** snapshot-based dirty checking compares **before and after state**; bytecode-enhanced inline tracking records **changes observable by instrumented bytecode**. For mutable values, collections, and custom types, Hibernate also needs dedicated type/snapshot mechanisms. Regardless of the mechanism used, flush determines when SQL is synchronized; commit/rollback determines the transaction; optimistic locking handles conflicts across independent transactions.
