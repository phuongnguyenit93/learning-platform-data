# readOnly as an optimization hint and its protection limits

A product lookup API is annotated with `@Transactional(readOnly = true)`. While editing code, a developer accidentally calls a setter on the freshly loaded entity. Three misleading outcomes can occur: the returned object changed while the database kept the old value; an update statement is rejected by the database; or another write path still works. These outcomes can appear under different configurations without changing the fundamental meaning of the annotation.

In Spring, `readOnly` expresses the intent of the unit of work and provides information for the transaction infrastructure to optimize. It does not establish a universal contract that every write operation must throw an exception. A transaction manager that does not support this attribute may ignore it. [Spring Framework: readOnly contract](https://docs.spring.io/spring-framework/docs/6.2.16/javadoc-api/org/springframework/transaction/annotation/Transactional.html#readOnly())

This lesson places that attribute in the Spring Data JPA data-access layer: how to choose read boundaries, its effects on Hibernate, interaction with outer transactions, and how to verify data-protection limits. Examples use Java 17+, Spring Framework 6.2, Spring Data JPA 3.5, and Hibernate ORM 6.6; entity code uses `jakarta.persistence`. When using a different version or provider, verify the integration instead of assuming all optimization mechanisms behave identically.

## 1. One flag, multiple processing layers

Do not collapse all "read-only" concepts into a single mechanism:

| Layer | Meaning to distinguish | What that layer does not prove |
| --- | --- | --- |
| Spring transaction | A unit of work declared with read intent | The database rejected every write command |
| Hibernate Session | How entities, dirty checking, and flush are managed | Java objects become immutable |
| JDBC connection | State requested on the connection | Every driver handles the request identically |
| Database transaction | Access mode enforced by the DBMS | The API caller has appropriate business permissions |
| Authorization | Who is allowed to view or edit which kinds of data | Queries are optimized for memory and CPU |

An important example is `TransactionSynchronizationManager.isCurrentTransactionReadOnly()`. A `true` value describes the Spring transaction context currently observed. It is not the result of checking the database account's `UPDATE` privilege.

Conceptual flow when a method is called through a proxy:

```text
Caller
  |
  v
Spring proxy đọc thuộc tính @Transactional
  |
  v
Transaction manager tạo mới hoặc tham gia giao dịch
  |
  +-- Tích hợp JPA có thể chuẩn bị EntityManager/Session
  |
  +-- Tích hợp JDBC có thể chuẩn bị connection
                              |
                              v
                       Driver và database
```

These are the points where the flag may be processed, not a guarantee that every manager performs all steps. If the method participates in an existing transaction, the characteristics of the outer transaction can still determine the effective mode.

When investigating an issue, ask in order: where was the transaction opened, what configuration did the provider receive, what SQL was sent down, and how did the database handle that SQL. Reading the annotation on the last method in the call chain is insufficient.

## 2. What do Hibernate's optimizations relate to?

### 2.1. Cost of managed entities

In a normal update flow, the JPA provider manages entities in the persistence context. After the application alters entity state, the provider can detect changes and generate SQL upon flush. Comparing state, keeping information for dirty checking, and scanning managed entities can carry significant overhead when loading large datasets.

A task that only fetches data for display does not necessarily need all that preparation for updates. With Hibernate, Spring Data JPA describes using flush mode `MANUAL` in read-only transactions to reduce synchronization and dirty-checking work. [Spring Data JPA 3.5: Transactionality](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html)

However, separate two decisions:

- Flush mode controls when Hibernate automatically synchronizes pending changes.
- Entity read-only status controls change tracking for the entity under Hibernate's mechanism.

Hibernate provides APIs to set default loading of entities in read-only mode and to set read-only status on individual entities. Entities in that status can avoid dirty checking and snapshots used for this operation. The object remains a Java object and can still receive setter calls. [Hibernate ORM 6.6: Session](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Session.html)

Spring's integration with Hibernate may use these mechanisms together. The scope of application also depends on how the EntityManager is created, when entities are loaded, and integration settings. In particular, do not infer that every entity already present in a persistence context automatically changes its status merely because another method marked read-only was called.

### 2.2. In-memory values differ from stored data

Consider an example deliberately misused:

```java
@Transactional(readOnly = true)
public String tryRename(long productId) {
    Product product = repository.findById(productId).orElseThrow();
    product.rename("Tên dùng thử");
    return product.getName();
}
```

Calling `rename()` can change the `name` field. The method can then return `Trial name` even though the database did not change. To know whether data was saved, distinguish three pieces of evidence:

1. Object state in memory.
2. Actual SQL statements sent during the transaction.
3. Data re-read after the transaction finishes using a fresh persistence context.

Do not rely on "modifying entities without flushing" to build a preview feature. For previews, compute the display name in a DTO or a separate object. That way, the intent not to save data is expressed by program structure rather than depending on a provider optimization detail.

### 2.3. What readOnly does not optimize for you

This attribute does not add indexes, reduce returned columns, or fix N+1 queries. If a report loads hundreds of thousands of entities just to read three columns, examine projections, pagination, and query design alongside transaction boundaries.

For a very small primary-key query, network or database time may dominate latency; reducing dirty checking may not create a visible difference. For large queries, memory and entity-management overhead can matter more. Conclusions should rely on measurements representative of real load.

## 3. A clearly declared read-and-write service

The product catalog management example below uses a DTO for lookups and an entity for updates. Public types belong to package `com.example.catalog`, each placed in its corresponding Java file when applied in a project.

### 3.1. Entity and return type

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "catalog_product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    protected Product() {
    }

    public Product(String sku, String name, BigDecimal price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Tên sản phẩm không được rỗng");
        }
        name = newName;
    }
}
```

```java
package com.example.catalog;

import java.math.BigDecimal;

public record ProductView(Long id, String sku,
                          String name, BigDecimal price) {
}
```

This DTO contains only the values needed for the screen. The caller does not receive a managed entity to continue mutating fields or accessing lazy relationships. Choosing to return a DTO helps express a read interface; the DTO itself is not a database authorization mechanism.

### 3.2. Repository

```java
package com.example.catalog;

import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends JpaRepository<Product, Long> {

    @Query("""
            select new com.example.catalog.ProductView(
                p.id, p.sku, p.name, p.price
            )
            from Product p
            where p.id = :id
            """)
    Optional<ProductView> findViewById(@Param("id") long id);
}
```

### 3.3. Read default at class level, write operations declared on methods

```java
package com.example.catalog;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductView findView(long id) {
        return repository.findViewById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                "Không tìm thấy sản phẩm: " + id));
    }

    @Transactional(readOnly = false)
    public void rename(long id, String newName) {
        Product product = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                "Không tìm thấy sản phẩm: " + id));
        product.rename(newName);
    }
}
```

Assume the caller is another bean calling through the Spring proxy without an already-open transaction. `findView()` inherits read-only intent from the class annotation; `rename()` has its own declaration allowing writes. The entity is found and modified inside the same write transaction, so the example relies on dirty checking when the transaction synchronizes state. There is no need to call `save()` just to make an already-managed entity managed again.

If a team finds that a class-level default makes it easy to forget annotations on new write methods, they can split `ProductQueryService` and `ProductCommandService`. That separation aids readability, yet you still must inspect the caller's transaction to know the effective characteristics.

Do not call `rename()` from a read-only method inside `ProductService` itself and expect `rename()`'s annotation to change the transaction. Under standard proxy mechanics, internal calls do not pass through the transaction interceptor again. Place boundaries at public services invoked by other beans and aligned with business units of work.

## 4. Repositories do not determine the entire use case's transaction

Read CRUD methods inherited from Spring Data JPA's default implementation have a read-only transaction configuration; other CRUD methods use standard transaction configuration. Custom query methods do not automatically receive the same configuration simply because their names start with `find`. [Spring Data JPA: repository transaction configuration](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/transactions.html)

In the example above, `findViewById()` runs inside the service's transaction. The service boundary represents the entire lookup operation for an application request. If later it needs to call two repositories to build a DTO, the service remains the place describing the shared unit of work.

Conversely, reading an annotation on a repository is not enough to know whether the current transaction allows writes or is read-only. An outer transaction may already have been opened before calling the repository. This is why you must trace back to the caller when debugging "annotated readOnly yet still updates."

## 5. Outer transactions can determine the effective mode

### 5.1. REQUIRED joins an existing transaction

By default `@Transactional` uses `REQUIRED` propagation: when a compatible transaction already exists, the method joins that transaction. In default mode, local attributes such as read-only do not automatically alter the characteristics of an existing physical transaction. [Spring Framework 6.2: Transaction Propagation](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/tx-propagation.html)

Suppose two services are separate beans and calls go through proxies:

```java
@Service
public class CheckoutService {

    private final ProductService products;

    public CheckoutService(ProductService products) {
        this.products = products;
    }

    @Transactional
    public ProductView prepareCheckout(long productId) {
        return products.findView(productId);
    }
}
```

The outer transaction of `prepareCheckout()` allows writes. `findView()` joins that transaction; the read-only annotation on `ProductService` does not create a new read-only physical transaction. If the use case needs to both read information and create an order, a write-capable outer transaction may be the exact right design.

Now reverse it:

```java
@Transactional(readOnly = true)
public void inspectAndRename(long productId) {
    products.rename(productId, "Tên mới");
}
```

`rename()` has `readOnly = false`, yet still uses `REQUIRED`. It does not automatically upgrade an outer read-only transaction. The write outcome may not match expectations or may be rejected depending on configuration. The fix is to review whether this use case is a write unit of work, rather than assuming the annotation closest to the setter wins.

| State before call | Attribute on REQUIRED method | Meaning when joining or creating transaction |
| --- | --- | --- |
| No existing transaction | `readOnly = true` | Creates new with read-only intent |
| No existing transaction | `readOnly = false` | Creates new allowing writes |
| Existing write transaction | `readOnly = true` | Joins existing write transaction |
| Existing read-only transaction | `readOnly = false` | Does not automatically turn outer transaction into writable |

The table assumes a standard transaction manager without extra configuration rejecting participation. If a method is not intercepted, even declarations in the table may not yet have been applied.

### 5.2. Detecting inconsistent declarations

Spring's transaction infrastructure provides the `validateExistingTransaction` option. When supported by the manager and enabled appropriately, requesting writes while joining a read-only transaction can be detected rather than silently accepted. This detects conflicts between transaction declarations; it does not turn the annotation into a data authorization mechanism. [Spring Framework: validating existing transactions](https://docs.spring.io/spring-framework/reference/6.2/data-access/transaction/declarative/tx-propagation.html)

You must configure the transaction manager that actually serves the JPA datasource. If an application has multiple managers, changing a manager that is not selected will not affect the flow under inspection.

`REQUIRES_NEW` allows an independent transaction, yet changes commit/rollback boundaries and needs its own resources. For example, an update in the new transaction can commit even if outer work fails later. Use it only when the business logic requires that independence; do not use it as a trick to fix every misplaced `readOnly` declaration.

## 6. Reducing dirty checking does not mean blocking every write path

### 6.1. Entity mutation and bulk DML differ

Modifying managed entities normally passes through state synchronization:

```java
Product product = entityManager.find(Product.class, productId);
product.rename("Tên mới");
```

This path depends on the provider tracking the entity and generating update SQL upon synchronization. An optimization affecting flush or dirty checking can directly impact the outcome.

Bulk JPQL requests DML execution without calling setters on individual entities:

```java
int affected = entityManager.createQuery("""
        update Product p
        set p.name = :name
        where p.id = :id
        """)
    .setParameter("name", "Tên mới")
    .setParameter("id", productId)
    .executeUpdate();
```

If tested inside a read-only transaction, the database may reject it or allow it depending on how read-only mode is applied. You cannot infer the outcome of bulk DML from the fact that a setter in another experiment did not emit SQL.

With bulk DML, you must also watch the persistence context: entities loaded earlier may not reflect values changed by the DML statement. Native SQL, direct JDBC, and database routines also have execution paths that must be checked separately. A `find()` within the same context does not guarantee a fresh database read.

Examples that intentionally write inside a read-only scope are strictly for observing mechanics on test data. In business code, data modification must reside within an appropriate write transaction boundary.

### 6.2. save and flush cannot fix an improperly declared intent

A managed entity in a write transaction can be updated via dirty checking without calling `save()` again. Conversely, calling `save()` does not mean a physical read-only transaction automatically becomes writable.

Adding `saveAndFlush()` or `entityManager.flush()` is also not a general fix. If the database is enforcing read-only mode, the write command may be rejected. If the entity was loaded in read-only status and field changes are not tracked, an explicit flush also does not guarantee earlier setters are turned into SQL.

Fix the transaction boundary first, then verify persistence after commit. Do not build update flows that depend on a particular write style accidentally slipping past a read-only configuration.

### 6.3. No exception is not yet business success

| Observed outcome | Appropriate conclusion |
| --- | --- |
| Function returns the new name | Returned object or DTO contains the new name |
| No `UPDATE` seen | The observed execution path did not send that update statement |
| DML command rejected by database | Database enforced a restriction on the transaction or account under test |
| Transaction completes without error | Insufficient to prove a specific change was persisted |
| Fresh read after commit shows new name | Evidence exists that the updated data was saved in the test context |

A reliable test must tie observations to the right conclusions. Mixing up object state, SQL, and committed data makes bugs like "screen says renamed, yet reopening shows old name" harder to diagnose.

## 7. Data protection mechanisms must be enforced at the right layer

### 7.1. JDBC describes only part of the contract

JDBC describes `Connection.setReadOnly(true)` as a hint to the driver to enable optimizations. You cannot infer that every driver turns this call into the same database setting or rejects the same set of statements. [Java SE 21: Connection.setReadOnly](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html#setReadOnly(boolean))

In Spring's JPA integration with Hibernate, `HibernateJpaDialect` has a `prepareConnection` option enabled by default. If this option is disabled, the integration does not call `Connection.setReadOnly(true)` for read-only transactions. Therefore, dialect configuration can also affect whether the database receives read-only mode. [Spring Framework: HibernateJpaDialect](https://docs.spring.io/spring-framework/docs/6.2.16/javadoc-api/org/springframework/orm/jpa/vendor/HibernateJpaDialect.html#setPrepareConnection(boolean))

Let the transaction manager and pool manage connection preparation and restoration. Manually calling setters on the connection mid-way through a business method to allow writes may not be accepted by the driver and violates transaction management responsibilities.

### 7.2. Database READ ONLY mode has specific limits

PostgreSQL supports `READ ONLY` transactions. This mode forbids many write operations on non-temporary tables along with some schema-altering operations. The rules have a specific scope; it does not mean the system performs zero physical disk writes. [PostgreSQL 17: SET TRANSACTION](https://www.postgresql.org/docs/17/sql-set-transaction.html)

In a PostgreSQL practice environment, you can inspect:

```sql
SHOW transaction_read_only;
SHOW transaction_isolation;
```

These statements must be executed on the exact connection and transaction you want to observe. Running them in a SQL tool with a separate session only reports the state of that tool's session.

You must also distinguish transaction mode from account privileges. If an account still has write privileges, a transaction flag on one call path does not automatically revoke that privilege on other paths. Conversely, an account forbidden from updating business tables is not granted extra privileges just because the application uses `readOnly = false`.

### 7.3. Protection requirement example: reporting account

Suppose a report export feature must only read the product table and must not modify prices. You can combine the following decisions per application architecture:

- The service layer expresses the read unit of work with an appropriate transaction.
- Returned data is a projection or DTO tailored to reporting needs.
- The datasource dedicated to reporting uses an account with appropriate privileges.
- The database enforces necessary restrictions on the relevant tables, views, or routines.
- Tests confirm forbidden write paths on the exact deployment account and database.

Authorizing the API caller remains a separate requirement. Someone allowed to view reports does not by default have permission to view every product of every organization. `readOnly` does not add tenant filters, does not filter rows a user may read, and does not replace business authorization checks.

Combining these layers helps separate bugs cleanly: a missed annotation is an application declaration bug; a reporting account having unexpected update privileges is a permissions configuration bug. The two bugs require different evidence and fixes.

## 8. Things that cannot be inferred from readOnly

### Does not automatically select a replica

Spring does not automatically create a read datasource or configure replication just because it sees `readOnly = true`. A system may have a custom routing datasource based on transaction info; in that case, verify when the router selects the connection, which resources are held in the transaction, and state restoration when returning connections to the pool.

If reading from a replica, replication lag can affect "read-your-own-writes" requirements. The read-only flag does not solve that consistency requirement automatically. Routing must be designed and tested against the application's read-after-write flows.

### Does not automatically raise isolation

Read-only describes access intent. Isolation describes data phenomena a transaction can observe when other transactions run concurrently. Whether two queries see the same state still depends on isolation and the database. Enabling `readOnly` does not turn `READ COMMITTED` into `REPEATABLE READ`.

### Does not mean no locks or no held resources

Queries still use connections, CPU, memory, and database concurrency mechanisms. Locking behavior also depends on SQL, lock modes, and the DBMS. A query requesting update locks may also be incompatible with the active read-only mode.

Long-running report transactions can hold resources or snapshots for a long time. You still need to consider timeouts, pagination, and transaction duration. Reducing dirty checking does not solve holding a connection while waiting on a slow network service.

### Does not prevent all Java side effects

A read-only method can still send emails, make HTTP calls, write files, or mutate caches. If the business requirement is a lookup operation with no side effects, design and tests must cover those resources. A JPA transaction annotation does not turn an entire method into a pure function.

## 9. Practicing verification layer by layer

The practice goal is to confirm what behavior the running system actually has and which mechanism produces it. Do not assume a universal rule that every `save()` call in a read-only transaction must throw an exception.

Prepare a test database with the `catalog_product` structure matching the entity and a product with a known initial name. Use a driver, transaction manager, and configuration representative of the deployed application if you want to verify the database's write-rejection behavior.

### 9.1. Confirming the Spring context

You can temporarily inspect inside the service:

```java
boolean active = TransactionSynchronizationManager
    .isActualTransactionActive();
boolean readOnly = TransactionSynchronizationManager
    .isCurrentTransactionReadOnly();
```

This class belongs to `org.springframework.transaction.support`. For a call from another bean through the proxy with no wrapping transaction, the read method is expected to run inside a real transaction marked read-only. If not, check the caller, proxy, propagation, and selected transaction manager.

When testing nested cases, place observations both before and inside the inner call. That helps reveal clearly that a read method may be participating in a write transaction. Do not use Spring flag checks as a substitute for verifying the database mode.

### 9.2. Observing Hibernate mechanics when explanation is needed

In a project using Hibernate, you can diagnose Session settings:

```java
Session session = entityManager.unwrap(Session.class);
FlushMode flushMode = session.getHibernateFlushMode();
boolean defaultReadOnly = session.isDefaultReadOnly();
```

The types are `org.hibernate.Session` and `org.hibernate.FlushMode`. When an entity is managed by the Session, `session.isReadOnly(entity)` helps observe the status of that specific entity. This information is helpful when explaining why a setter did not produce an update.

This is a provider-dependent observation. Do not put Hibernate flush mode assertions into every business test. If you switch providers, the business contract must still hold even though the diagnostic tools change.

### 9.3. Separating questions into distinct test cases

| Test case | Call setup | Evidence to collect |
| --- | --- | --- |
| Read DTO | Caller without an open transaction calls `findView()` | Correct DTO, right Spring flags for context |
| Valid update | Similar caller invokes `rename()` | New data after commit, read via fresh context |
| Mutating entity in read-only | Experimental method loads then renames | Object state, SQL, and data after transaction |
| Bulk DML in read-only | Direct DML experiment | Whether statement is sent, whether database allows or rejects |
| Outer write transaction | Call read method with REQUIRED | Mode of the joined transaction |
| Outer read-only transaction | Call write method with REQUIRED | Whether conflicting declaration is detected, actual behavior |
| Restricted account | Try updating a table in forbidden scope | Database rejects per protection requirement |

Cases that intentionally write out of scope must use test data and never be exposed in production APIs. Each case should verify one specific mechanism rather than using a single outcome to draw conclusions about proxies, Hibernate, and the database all at once.

### 9.4. Avoiding test transactions masking the service

`@DataJpaTest` normally runs tests inside a transaction. A test using `@Transactional` can also create an outer transaction before calling the service. Because the service uses `REQUIRED`, it joins the test transaction; attributes on the service may no longer govern the physical transaction as the tester assumes.

To test a service's annotation boundary, use a caller that does not already have an open transaction. For example, an integration test with `@SpringBootTest` can call the service bean from a test without `@Transactional`, then read data using a fresh transaction. You must actively prepare and clean up data when the test does not rely on automatic rollback of an outer transaction.

When the goal is to test a programmatically configured transaction, you can use `TransactionTemplate`:

```java
TransactionTemplate readTransaction =
    new TransactionTemplate(transactionManager);
readTransaction.setReadOnly(true);

ProductView view = readTransaction.execute(status ->
    repository.findViewById(productId).orElseThrow()
);
```

`TransactionTemplate` belongs to `org.springframework.transaction.support`; `transactionManager` must manage the right JPA datasource. The example assumes no wrapping outer transaction, since the template also uses `REQUIRED` by default. This checks programmatic transaction configuration and does not prove that a service's annotation was intercepted.

### 9.5. Re-reading after commit with a fresh context

After an update call, let the business transaction finish and then read using a fresh transaction and persistence context. If you keep using the old context, JPA may return the object still sitting in memory, making the test appear to have checked database data.

A test that always rolls back the outer transaction also has not tested the real commit path merely by calling the service and seeing fields change. When what needs verification is committed data, actively define the commit boundary and read verification accordingly.

When verifying a database's write-prevention mechanism, verify data state after the error using an appropriate independent transaction. Do not keep using a failed transaction as evidence that the database stayed unchanged.

### 9.6. Measuring optimizations with representative load

Compare both configurations on the same query, same row count, and representative data. Record metrics relevant to the bottleneck under investigation: SQL count, duration, memory, and number of managed entities. If the query already returns a scalar DTO, avoiding loading entities may already have eliminated part of the work you intended to attribute to `readOnly`.

Do not infer from a single faster call that the annotation always improves latency. Exclude caching, warm-up effects, and database variance in your measurement design.

## 10. Reading symptoms to choose a direction

### Annotated readOnly yet still writes

Check whether the method crosses the proxy or is running inside an outer write transaction. Next, identify whether the write path is entity mutation, bulk DML, native SQL, or JDBC. If SQL reached the database, inspect the transaction mode on the exact connection and account privileges.

If the product needs to forbid writes, set up and test a mechanism enforcing that requirement. A write path succeeding does not prove all `readOnly` optimizations have no effect; it proves the write path tested is not blocked by the current configuration.

### Modified entity yet did not save and threw no error

Confirm whether the real transaction allows writes, in what context the entity was loaded, and whether update SQL ran. Distinguish no SQL generated from SQL generated followed by transaction rollback. After fixing the write boundary as intended, re-read data with a fresh context after commit.

Do not add a flurry of `flush()` calls to treat symptoms before understanding who opened the transaction.

### Works in one environment, fails as read-only in another

Compare drivers, databases, accounts, transaction managers, and JPA dialect configuration. One environment may translate the flag into an enforced database mode; another may only use part of it as an optimization hint.

If the operation is a valid update, fix the transaction declaration on the unit of work. If the operation must be read-only, the error may be exposing an unintended side effect that needs to be removed.

### Added readOnly yet reports remain slow

First confirm no outer transaction is shadowing the new declaration. Then examine the query, row counts, relationship accesses, and resource wait times. Reducing dirty-checking overhead does not fix a query missing indexes or loading more data than needed.

## 11. Self-check questions

1. Does an object being renamed in Java prove the database changed? What additional evidence is needed?
2. What two different things do flush mode and entity read-only status control?
3. Why does a setter emitting no SQL not prove that bulk DML will be rejected?
4. When a read method with REQUIRED joins a write transaction, which mode is used?
5. Does `readOnly = false` on an inner method automatically upgrade an outer read-only transaction?
6. When might observing Spring flags not reflect what you want to verify on a service?
7. To guarantee a reporting account cannot modify business tables, what additional mechanism must be verified?
8. Why can a test with a wrapping transaction yield wrong conclusions about a service's annotation?
9. To confirm an update committed, why must you avoid re-reading objects from the old context?
10. If the system has replicas, what issues still require design beyond setting `readOnly = true`?

A consistent way to answer is always to tie requirements to the responsible layer. Use `readOnly` to express read work and aid optimization. Use appropriate transaction boundaries for update operations. For data-protection requirements, verify privileges and execution modes in the database along with application authorization; never take an unflushed setter as substitute evidence.
