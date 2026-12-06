# First-level cache and object identity in PersistenceContext

When two pieces of code in the same unit of work load the same customer by ID, they can receive the exact same Java object. If one modifies the name on that object, the other immediately sees the change, even before a database commit. This is a consequence of PersistenceContext managing entity identity, not merely an optimization to avoid SELECTs.

In Spring Data JPA, repositories operate through `EntityManager`, while the persistence context holds managed entities and the state needed for their lifecycle. Hibernate commonly calls this the first-level cache. Understanding its scope and behavior helps explain dirty checking, stale data, merging, lazy loading, and persistence tests that appear to re-read the database when they are actually looking only at an in-memory object.

This lesson uses Jakarta Persistence 3.1, Hibernate 6.6, and common Spring transaction integration as reference. Specific SQL optimizations still depend on provider, fetch plans, and cache configuration.

## 1. PersistenceContext is a set of managed entities with identity

JPA defines a persistence context as a set of entity instances in which for any persistent entity identity there is a unique entity instance within that context. `EntityManager` is the API used to interact with the context and perform lifecycle operations. [Jakarta Persistence 3.1: Persistence Context](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

This can be visualized broadly as:

```text
PersistenceContext A
    |
    +--> Customer có ID 10 ------> object Java X
    +--> Customer có ID 20 ------> object Java Y
    +--> PurchaseOrder ID 10 ----> object Java Z
```

`Customer` ID 10 and `PurchaseOrder` ID 10 are two distinct identities. An ID number does not carry global meaning outside its entity type and corresponding persistence unit.

The diagram above illustrates only the identity map, not the complete internal structure. The provider may also hold loaded state, snapshots, collections, and structures used for change synchronization.

An entity having an ID is not automatically managed. A new object constructed from JSON or an object that has left a context can still carry an ID, yet the current context does not manage that specific instance.

## 2. Why is it called the first-level cache?

Hibernate treats the set of managed entities in a `Session` as a first-level cache. Unlike the second-level cache, it is bound to the current session/persistence context rather than sharing objects by default across all requests in the application. [Hibernate 6.6: Cache Levels](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Cache.html).

Comparison:

| Component | Scope and general contents |
|---|---|
| First-level cache / PersistenceContext | Managed entity instances within a specific context. |
| Second-level cache | Entity state or cached data shared according to provider configuration. |
| Query cache | Query results via a separate caching mechanism when supported and enabled. |
| Database buffer/cache | Data and memory pages managed by the database. |

These layers are not synonymous. Disabling the second-level cache does not disable the persistence context's identity map. Enabling query cache also does not allow sharing the same managed object across contexts.

The word "cache" easily misleads learners into thinking there must be a TTL or a separate on/off switch. With a persistence context, the primary question is which context manages an entity and for how long, not whether each object expires after a number of seconds.

## 3. Sample entity and repository

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "customer_code", nullable = false, unique = true)
    private String customerCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Version
    private Long version;

    protected Customer() {
    }

    public Customer(String customerCode, String displayName) {
        this.customerCode = customerCode;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void rename(String displayName) {
        this.displayName = displayName;
    }
}
```

Repository:

```java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository extends JpaRepository<Customer, Long> {
    Optional<Customer> findByCustomerCode(String customerCode);
}
```

The example omits business validation to focus on lifecycle. Unique constraints and schema characteristics must be created by the project's schema-management mechanism, rather than assuming annotations altered an existing database.

`@Version` supports concurrent update checks per mapping. It does not make the persistence context query the database on every getter call.

## 4. Same identity in the same context yields the same instance

Inside an appropriate transaction/persistence context:

```java
Customer first = entityManager.find(Customer.class, customerId);
Customer second = entityManager.find(Customer.class, customerId);

boolean sameReference = first == second;
```

If the entity exists and remains managed in the same context, both references represent that same managed instance. JPA specifies that `find` returns the entity from the persistence context if it is already present there. [Jakarta Persistence: EntityManager.find](https://jakarta.ee/specifications/persistence/3.0/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html).

```text
first  ----+
           +----> Customer object X
second ----+
```

When calling:

```java
first.rename("An Nguyễn");
```

then:

```java
second.getDisplayName();
```

reads the same updated Java state, without waiting for an UPDATE or commit to observe it in this object.

This property prevents a unit of work from accidentally holding two independent managed copies of the same identity with divergent state. However, code must still handle detached objects or DTOs with the same ID brought in from outside.

## 5. ==, equals, and persistent identity are not the same concept

| Comparison | Question it answers |
|---|---|
| `a == b` | Do they point to the same object reference in the JVM? |
| `a.equals(b)` | Does the equality policy defined by the Java class consider them equal? |
| Same persistent identity | Do they represent the same entity identity in the corresponding persistence model? |

Two instances from different persistence contexts can share the same ID yet `a != b`. The value of `equals` depends on the entity's implementation, not automatically decided by JPA for every class.

Conversely, inside one context, the same instance makes `==` true. This does not eliminate the need to design `equals/hashCode` when using entities in a `Set`, comparing across contexts, or working with proxies.

Do not use a passing `equals` test to prove the identity map works. To test same-instance identity, use a reference-equality assertion such as `isSameAs`.

Also avoid mechanically including mutable associations in `equals/hashCode`. That can cause lazy loading, recursion, and hash changes when the graph or ID changes.

## 6. find differs from caching all query results

Suppose `Customer` ID 10 is already in the context. A normal `find(Customer.class, 10)` call can use that instance without a fresh ID lookup in the database.

However, a JPQL query may still need SQL to determine the result set:

```java
Customer fromQuery = entityManager.createQuery("""
        select c
        from Customer c
        where c.customerCode = :code
        """, Customer.class)
        .setParameter("code", "C-010")
        .getSingleResult();
```

If the result contains an already managed identity, the provider returns or reuses the appropriate managed representation of that identity. This does not mean the provider maintains a cache mapping every JPQL query and parameter set to result lists.

Two distinct things are happening:

```text
Chọn những identity thỏa điều kiện query
                  |
                  v
Đưa entity của những identity đó vào kết quả
                  |
                  v
Tái sử dụng instance nếu identity đã managed
```

Therefore:

- Getting the same instance does not prove a query emitted no SQL.
- Seeing a SQL SELECT does not prove the provider created a new managed object for an already-held identity.
- Count, aggregate, and scalar queries have different goals than finding an entity by ID.
- Query cache is a separate capability, not another name for the persistence context.

SQL counts are also affected by pre-query flushes, fetch plans, locks, caches, and the provider. Do not deduce a rigid query-count rule solely from calling a method twice.

## 7. How does dirty checking relate to the context?

A managed entity can be modified via a business method:

```java
@Transactional
public void renameCustomer(Long id, String newName) {
    Customer customer = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Customer not found"));

    customer.rename(newName);
}
```

The example assumes the service is a bean invoked through the appropriate transaction mechanism. The provider tracks changes to managed entities and synchronizes at flush/transaction boundaries. There is no need to call `save` after every setter for JPA to detect changes.

The persistence context is not just an in-memory object cache; it is a state-management environment for synchronization. Once an instance becomes detached, the same `rename` call is no longer tracked automatically by that context.

### Flush is not refresh or clear

- `flush()` synchronizes necessary changes to the database per the current context/transaction.
- It does not automatically remove entities from the context.
- It does not automatically re-read every entity to replace them with the latest state from other sources.
- It does not commit the transaction.

JPA states that synchronizing the persistence context with the database does not automatically refresh managed entities. [Jakarta Persistence 3.1: Synchronization](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

After flush, two `find` calls for the same identity in that context can still return the exact same instance as before.

## 8. contains checks managed instance membership, not row existence

```java
boolean managed = entityManager.contains(customer);
```

`contains` answers whether the passed-in instance itself belongs to the current context in a managed state. It does not replace `existsById` or a database check.

Examples:

| Situation | Meaning of `contains` |
|---|---|
| Newly persisted entity | Can already be managed even if INSERT still depends on sync timing. |
| Entity loaded from current context | Managed unless detached/removed per lifecycle. |
| Detached object still carrying valid ID | Not managed in this context. |
| Different object with same ID as managed entity | Not considered managed just because IDs match. |
| Reference returned from `getReference` | Can belong to the context, without proving the row was read and exists. |

A removed entity has its own semantics; `contains` is not a check for "has SQL DELETE committed?" Lifecycle effects inside the context can take effect before database changes complete.

Do not use `contains` returning false as a reason to blindly INSERT a new row with the same ID. A detached instance and a nonexistent record are two different questions.

## 9. detach and clear alter identity tracking in the context

### Detach a single entity

```java
entityManager.flush();
entityManager.detach(customer);
```

After `detach`, further changes to that object are not automatically synchronized by the current context as a managed entity. The Java reference still exists; `detach` does not null out variables and does not delete database rows.

Other objects holding references to `customer` retain those references. Nor does `detach` guarantee the entire graph is detached unless corresponding cascade/lifecycle rules apply.

### Clear the entire context

```java
entityManager.flush();
entityManager.clear();
```

`clear` removes managed entities from the context. It is not a DELETE of the entire database and does not commit the transaction.

If pending changes must be kept, flush at a designed boundary before clearing. Unsynchronized changes can be lost from management. However, do not infer that "no explicit flush was called" means the provider definitely never emitted SQL; synchronization can happen at other times depending on configuration. [Jakarta Persistence: clear and detach](https://jakarta.ee/specifications/persistence/3.0/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html).

### Reload after clear

```java
Customer oldReference = customer;
entityManager.flush();
entityManager.clear();

Customer loadedAgain = entityManager.find(Customer.class, oldReference.getId());
```

`loadedAgain` belongs to the context after clearing. `oldReference` remains the old detached object. Two objects can share the same identity without sharing the same reference.

Reading again after clear may still hit the second-level cache if configured. Therefore, "cleared" does not guarantee every subsequent read reaches the SQL database if the test's goal is to measure that layer.

## 10. Refresh preserves the instance while reloading state

```java
entityManager.refresh(customer);
```

`refresh` reloads the managed entity's state from the database according to JPA semantics and current transaction conditions. Unlike `clear`, you keep working with the same instance, while its persistent values are reloaded.

Use caution because `refresh` can overwrite unsaved local changes. It is not a harmless operation to call after every read method.

If the transaction has an isolation level producing a specific read snapshot, what data is seen depends on the database and that transaction. Do not interpret `refresh` as a guarantee to read all latest external changes regardless of isolation.

Comparison:

| Operation | Keeps entity managed? | Syncs pending changes? | Primary purpose |
|---|---|---|---|
| `flush` | Yes, normally | Yes, per flush mechanism | Push changes to the database. |
| `refresh` | Yes | Can overwrite local changes | Reload entity state. |
| `detach` | Not for that instance | Not a flush by itself | Detach one instance from context. |
| `clear` | Not for entities in context | Not a flush by itself | Detach all managed entities. |

The table is a general model; cascades, entity states, and transaction conditions still must be evaluated per operation.

## 11. Stale data when the database changes outside the context

Suppose the context has loaded:

```text
Customer ID 10, displayName = "Tên cũ"
```

Another job updates that row in the database. The object in the current context does not receive a push notification to update its fields.

Even when a query runs, do not assume it refreshes every value of already-managed entities. The system can retain the existing representation state for that identity. This is why you can see a SELECT in logs while the object still retains old values.

Sources of changes outside normal tracking include:

- Another application transaction.
- SQL jobs or admin tools.
- Triggers or integration pipelines.
- JPQL bulk update/delete.
- JDBC or native updates not coordinated with managed state.

Do not try to solve every case by disabling the second-level cache, since stale data can sit right inside the first-level context.

Choose an action per use case: keep units of work short, refresh entities intentionally, clear and reload when appropriate, or design suitable transactions/locking. Each choice impacts unsaved changes and consistency.

## 12. Bulk updates and clearAutomatically

A Spring Data JPA method can perform a bulk update:

```java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query("""
        update Customer c
        set c.displayName = :name
        where c.id = :id
        """)
int renameInBulk(@Param("id") Long id, @Param("name") String name);
```

This snippet belongs in a repository, requiring `Modifying`, `Query`, `Param` imports and an appropriate write transaction boundary. The example illustrates only context synchronization, without prescribing a versioning policy for bulk updates.

`flushAutomatically` requests flushing the context before the operation; `clearAutomatically` requests clearing after the operation per Spring Data configuration. Neither is enabled together by default. [Spring Data JPA 3.5: Modifying](https://docs.spring.io/spring-data/jpa/reference/3.5/api/java/org/springframework/data/jpa/repository/Modifying.html).

Because `clear` applies to the context rather than just the updated row, other entities in the use case can also become detached. Old references still do not automatically turn into newly reloaded objects.

Do not add these two flags to every modifying query as a ritual. Determine whether flushing the whole context is appropriate, whether the caller holds a managed graph it still needs, and how version/optimistic locking is handled.

## 13. Merge does not reattach the input object itself

Consider a detached entity:

```java
customer.rename("Tên gửi từ bên ngoài");
Customer managedCopy = entityManager.merge(customer);
```

`merge` copies appropriate state into a managed instance per JPA and returns that instance. The input object does not become managed simply by being passed to `merge`.

```text
customer: object detached
            |
            | merge state
            v
managedCopy: instance managed trong context hiện tại
```

If the context already holds an entity with the same identity, the existing managed instance can be the target receiving the state. This aligns with the rule that one identity has only one managed instance per context.

With `repository.save`, if it takes the merge path, use the returned value rather than assuming the input was reattached. An entity having an ID or full fields is still not enough to infer `contains(input)` will be true after merge.

Accepting a full entity from a request and merging all of it also risks unintentionally overwriting fields or associations. An update use case can usually load the managed entity, check permissions/invariants, and apply allowed changes from a command/DTO, rather than treating merge as an automatic PATCH handler.

## 14. PersistenceContext and transactions in Spring

Two closely related yet non-identical concepts:

```text
Transaction: ranh giới đồng bộ, commit/rollback và tương tác database
PersistenceContext: tập entity managed cùng vòng đời quản lý
```

In typical Spring usage, repositories join a service transaction and use the entity manager appropriate to that transaction. A shared injected `EntityManager` can be a proxy resolving to the actual entity manager bound to the current transaction. [Spring Framework 6.2: JPA Integration](https://docs.spring.io/spring-framework/reference/6.2/data-access/orm/jpa.html).

Therefore, having the same `EntityManager` proxy field in a singleton service does not prove all requests share the same context. Do not use the object identity of the injected proxy to infer the identity of the underlying persistence context.

Cases to watch for:

- Two repository calls within the same service transaction can share that context.
- Two independent calls without an outer transaction have no guarantee of sharing one context across the use case.
- `REQUIRES_NEW` or multiple persistence units can create different scopes.
- Extended contexts or mechanisms keeping an entity manager across a request can extend the context beyond one transaction depending on configuration.

Do not oversimplify to "context always equals transaction" for every architecture. Identify the actual lifecycle in the application.

The real `EntityManager` is not a mutable resource safe to share across multiple threads. Spring's shared proxy does not make managed entities and Java graphs thread-safe. For async processing, pass IDs or appropriate data and open an appropriate unit of work where execution happens.

## 15. Testing identity and detach with an integration test

Example test using a repository and `EntityManager` in `@DataJpaTest`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class PersistenceContextIdentityTest {

    @Autowired
    CustomerRepository repository;

    @PersistenceContext
    EntityManager entityManager;

    @Test
    void returnsSameInstanceInsideOneContext() {
        Customer saved = repository.saveAndFlush(
                new Customer("C-001", "Tên ban đầu"));
        Long id = saved.getId();
        entityManager.clear();

        Customer first = repository.findById(id).orElseThrow();
        Customer second = repository.findById(id).orElseThrow();

        assertThat(second).isSameAs(first);
        assertThat(entityManager.contains(first)).isTrue();

        first.rename("Tên đã đổi");
        assertThat(second.getDisplayName()).isEqualTo("Tên đã đổi");
    }

    @Test
    void clearSeparatesOldReferenceFromNewManagedInstance() {
        Customer first = repository.saveAndFlush(
                new Customer("C-002", "Tên ban đầu"));
        Long id = first.getId();

        entityManager.clear();
        Customer second = repository.findById(id).orElseThrow();

        assertThat(second).isNotSameAs(first);
        assertThat(second.getId()).isEqualTo(first.getId());
        assertThat(entityManager.contains(first)).isFalse();
        assertThat(entityManager.contains(second)).isTrue();

        first.rename("Chỉ đổi object detached");
        assertThat(second.getDisplayName()).isEqualTo("Tên ban đầu");
    }
}
```

The test assumes appropriate application configuration, test database, and schema mapping. It verifies object identity and managed status inside the test transaction; it does not assert specific SELECT counts or second-level cache behavior.

If the goal is to verify data after a real update, flush and clear in an intentional sequence then reload. If the goal is to prove SQL hits the database, also observe SQL/statistics and relevant cache settings rather than relying solely on `clear`.

Do not modify an entity in a test and read from the same reference to conclude UPDATE mapping works. You may only have proved a Java setter changed an in-memory field.

## 16. Large contexts and memory

Managed entities and their tracking structures consume memory. A job reading or writing hundreds of thousands of entities in a long-lived context can accumulate a huge graph and snapshots.

A batch-processing pattern that can be used:

```text
Xử lý một nhóm entity
        |
        v
flush nếu cần giữ các thay đổi
        |
        v
clear context theo ranh giới đã thiết kế
        |
        v
xử lý nhóm tiếp theo
```

Flush/clear does not commit each batch. If everything remains inside one huge transaction, locks, transaction duration, rollback, and other database resources still must be accounted for separately.

`clear` also does not cause the JVM to free objects still held by other code in a large list. It only removes managed state from the context via its mechanism; garbage collection eligibility still depends on remaining references.

Do not clear arbitrarily in the middle of a use case that needs the managed graph, because subsequent edits may stop being tracked and lazy associations may no longer work as before.

## 17. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Same ID across requests is always the same Java object. | Managed identity guarantees are tied to a specific context, not the whole JVM. |
| Calling a query twice means no SQL the second time. | First-level cache is not a cache of every result set. |
| Seeing a SELECT means the object was definitely refreshed. | Queries can reuse existing managed representations. |
| Flush means clearing the cache. | Flush synchronizes changes; entities normally stay managed. |
| Clear means commit or delete database. | Clear detaches entities in the context; it does neither of those two. |
| `contains` true means the row committed. | `contains` describes the instance's state in the context. |
| Merge makes the input object managed. | The returned value is the managed instance to use. |
| Disabling second-level cache eliminates all stale data. | First-level context can still hold unrefreshed state. |
| Entity with an ID is managed. | Having an ID does not prove the instance belongs to the current context. |
| Context is thread-safe because repositories are singletons. | The underlying entity manager and mutable entities still require proper usage boundaries. |

## 18. Check your understanding

**Do two find calls with the same ID in the same context return two independent managed objects?**

No. The context maintains one managed instance per persistent identity; references normally point to that same instance.

**Does receiving the same object from JPQL mean the query ran no SQL?**

No. Selecting the result set and reusing entity instances are two distinct steps.

**If the context already holds an old name and another transaction updates the name, will the getter automatically fetch the new name?**

No. The getter normally reads the existing object. You need an appropriate read/refresh/context strategy, still accounting for transaction isolation.

**After clear, does the still-existing old object continue undergoing dirty checking?**

Not as a managed entity of that context. It is a detached old reference; a reloaded object can be a different instance.

**Why is using repository.save's return value important when merging occurs?**

Because merge returns the managed instance receiving the state; the input is not reattached merely by that call.

**Does flush then clear guarantee each batch has committed?**

No. Commit depends on transaction boundaries. Flush/clear handles synchronization and context state, without splitting transactions.

**Does injecting an EntityManager into a singleton service mean all requests share one context?**

No. Spring infrastructure typically uses a proxy resolving to the entity manager for the current scope. Check the actual transaction and lifecycle configuration.

The first-level cache primarily protects identity consistency and managed state within a unit of work. By distinguishing it from query caches, transactions, and the database, you can explain more accurately why two references change together, why data stays stale, and when to flush, detach, clear, or refresh.
