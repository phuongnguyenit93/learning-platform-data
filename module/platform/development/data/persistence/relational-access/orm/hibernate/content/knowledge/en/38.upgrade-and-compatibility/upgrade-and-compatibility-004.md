# Identifying Legacy APIs Such as save, update, saveOrUpdate, and Legacy Hibernate Criteria

## 1. Why Must You Identify Legacy Hibernate APIs?

In a long-lived Java project, you may encounter code like:

```java
session.save(order);
session.update(order);
session.saveOrUpdate(order);

Criteria criteria = session.createCriteria(PurchaseOrder.class);
criteria.add(Restrictions.eq("status", "PAID"));
criteria.addOrder(Order.desc("createdAt"));
List<?> orders = criteria.list();
```

These APIs were once very common in the Hibernate native API. When upgrading Hibernate or migrating code to JPA, they frequently appear in services, DAOs, custom repositories, and old tests.

The issue is that the method names sound equivalent to newer APIs, yet **their semantics are not identical**:

- Hibernate native `save()` is not identical to JPA `persist()`.
- Legacy `update()` attaches a detached instance to the `Session`; `merge()` copies state into a managed instance.
- `saveOrUpdate()` relies on Hibernate detecting transient vs detached state via identifier, version, and `unsaved-value` mapping; it is not a database UPSERT.
- `org.hibernate.Criteria` is a Hibernate-specific API, completely distinct from the JPA Criteria API.
- The legacy Hibernate Criteria API was removed in Hibernate ORM 6.0; JPA Criteria still exists and is supported.

This lesson helps you recognize legacy code, understand its behavior, and choose the right replacement. The goal of migration is to preserve **business intent and persistence semantics**, not just rename methods so the code compiles.

## 2. Distinguishing Hibernate Native API and JPA API

Hibernate provides its own `Session` API while also implementing the Jakarta Persistence/JPA standard via `EntityManager`.

| Hibernate native API | JPA API | Purpose |
|---|---|---|
| `Session` | `EntityManager` | Manage persistence context/unit of work |
| `Session.persist()` | `EntityManager.persist()` | Transition a new entity into managed state |
| `Session.merge()` | `EntityManager.merge()` | Copy entity state into a managed instance |
| `Session.remove()` | `EntityManager.remove()` | Mark a managed entity for deletion |
| `Session.get()`/`find()` depending on version | `EntityManager.find()` | Load entity by primary key |
| `Session.createQuery()` | `EntityManager.createQuery()` | HQL/JPQL query |
| Legacy `Session.createCriteria()` | JPA `CriteriaBuilder`/`CriteriaQuery` | Criteria-style query API; the two APIs are not of the same kind |

Example obtaining `Session` from `EntityManager`:

```java
Session session = entityManager.unwrap(Session.class);
```

A project may use both APIs, but it should establish clear boundaries and know which contract each method call belongs to. If code needs portable JPA, prefer `EntityManager` and JPA Criteria. If Hibernate-specific features are needed, use the `Session` API intentionally.

## 3. Entity State Is the Foundation for Understanding Legacy Methods

Before reading `save`, `update`, or `saveOrUpdate`, you need to understand the entity lifecycle:

| State | Meaning |
|---|---|
| Transient/new | New Java object, not managed by a Persistence Context and has no persistent identity in the DB |
| Managed/persistent | Entity belongs to the current Persistence Context; Hibernate tracks changes |
| Detached | Entity was previously managed but no longer belongs to the current Persistence Context |
| Removed | Managed entity marked for deletion; `DELETE` will be synchronized on flush |

Diagram:

```text
new object
   |
   | persist()
   v
managed entity
   |
   | clear() / detach() / close Session
   v
detached entity
   |
   | merge()
   v
managed copy (a different object may be returned)
   |
   | remove()
   v
removed entity
```

A non-null ID by itself does not prove an entity is managed or definitely exists in the database. With assigned IDs, an application can create a new object with its ID already populated before persisting.

## 4. What Is Hibernate Session.save()?

Legacy Hibernate native API:

```java
Serializable id = session.save(order);
```

`save()` was used to save a transient object. It returns the identifier (type `Serializable` in the legacy API), rather than `void` like JPA `persist()`.

Legacy example:

```java
PurchaseOrder order = new PurchaseOrder();
order.setStatus("NEW");

Serializable id = session.save(order);
```

In JPA:

```java
PurchaseOrder order = new PurchaseOrder();
order.setStatus("NEW");

entityManager.persist(order);
Long id = order.getId();
```

### Differences to Remember

| Characteristic | Legacy Hibernate `save()` | JPA `persist()` |
|---|---|---|
| API | Hibernate-specific | JPA standard |
| Return | Identifier (`Serializable`) | `void` |
| Purpose | Save transient instance | Make transient instance managed |
| Is it a commit? | No | No |
| Guarantees SQL runs immediately? | Depends on ID strategy/flush timing | Depends on ID strategy/flush timing |
| Portable across JPA providers? | No | Yes per standard |

Do not interpret `save()` as "write and commit". The transaction still needs to commit; SQL may be issued at flush or earlier if ID generation requires it.

## 5. When to Replace save() with persist()?

If legacy code simply creates a new entity:

```java
Long id = (Long) session.save(order);
```

It can usually be converted to:

```java
entityManager.persist(order);
```

Then retrieve the ID from the entity:

```java
entityManager.persist(order);
entityManager.flush(); // If you need to ensure INSERT has been synchronized here.
Long id = order.getId();
```

Not every ID strategy requires an explicit flush to obtain the ID. With sequences, the ID can be allocated before `INSERT`; with `IDENTITY`, the provider usually must execute `INSERT` to obtain the generated key. Call `flush` only when a clear SQL/constraint checkpoint is needed, not arbitrarily after every `persist`.

### persist() Does Not Accept a Detached Object as New

JPA `persist()` is intended for new/transient entities. Passing a detached entity may cause the provider to throw `EntityExistsException` or a persistence exception at `persist` or `flush` time depending on mapping and provider.

If an object comes from a request/DTO or an earlier `Session`, do not call `persist` just because you want to "save again". First determine whether the operation creates a new entity or updates an existing one.

## 6. What Did Legacy Session.update() Do?

The legacy Hibernate native API had:

```java
session.update(detachedOrder);
```

`update()` was used to reattach a detached instance to the current `Session`. Hibernate treats that object as the managed instance to track state and write changes at flush time.

Example:

```java
Session firstSession = sessionFactory.openSession();
PurchaseOrder order =
    firstSession.get(PurchaseOrder.class, 100L);
firstSession.close(); // order becomes detached.

order.setStatus("PAID");

Session secondSession = sessionFactory.openSession();
Transaction tx = secondSession.beginTransaction();
secondSession.update(order);
tx.commit();
secondSession.close();
```

After the first `Session` closes, `order` is detached. Legacy `update()` attempts to attach that exact object to the second `Session`.

### Conflict with an Already-Managed Object of the Same ID

Suppose the second `Session` has already loaded an instance:

```java
PurchaseOrder managed =
    secondSession.get(PurchaseOrder.class, 100L);

secondSession.update(detachedOrder);
```

If `managed` and `detachedOrder` are two distinct Java objects with the same entity type/identifier, Hibernate cannot manage both instances as the same identity within one Persistence Context. Legacy `update()` commonly leads to `NonUniqueObjectException`.

This is one reason not to treat `update()` as a universal replacement for every "save existing" operation.

## 7. How Does merge() Differ from update()?

JPA provides:

```java
PurchaseOrder managed = entityManager.merge(detachedOrder);
```

`merge()` copies the state of the source object into a corresponding managed instance in the current Persistence Context. **The passed-in object does not become managed simply by calling `merge`.** The return value is the managed instance that the application should continue using.

Example:

```java
PurchaseOrder detached = loadAndDetachOrder();
detached.setStatus("PAID");

PurchaseOrder managed = entityManager.merge(detached);

assertThat(entityManager.contains(managed)).isTrue();
assertThat(entityManager.contains(detached)).isFalse();
```

If an entity with the same ID is already managed, `merge` copies state into that instance instead of attempting to manage two separate instances.

### Important Rule: Use the Return Value

Error-prone code:

```java
entityManager.merge(detachedOrder);
detachedOrder.setStatus("SHIPPED");
```

`detachedOrder` remains detached; changes after `merge` are not automatically tracked by dirty checking.

Better:

```java
PurchaseOrder managedOrder =
    entityManager.merge(detachedOrder);

managedOrder.setStatus("SHIPPED");
```

Still, do not overuse `merge` for every update. The next section shows a pattern for updating managed entities that is usually safer.

## 8. Comparison Table: save, persist, update, and merge

| API | Typical input | Result | Persistence Context |
|---|---|---|---|
| Legacy Hibernate `save()` | Transient entity | Identifier | Entity placed in persistent state per Hibernate |
| JPA `persist()` | Transient entity | Returns nothing | The passed instance itself becomes managed |
| Legacy Hibernate `update()` | Detached entity | Returns nothing | Attempts to reattach the instance itself; can conflict on identity |
| JPA `merge()` | Detached or new entity | Managed copy | Copies state into managed instance; source object stays detached |

You cannot perform a mechanical rename:

- `save()` is usually close to `persist()` intent.
- `update()` can be close to `merge()` if the goal is copying state from a detached object.
- However, if the goal is updating an existing record in a business service, **loading the managed entity and mutating permitted fields** is usually clearer.

## 9. Why Is merge() Not Always the Best Way to Update?

A request sends a DTO:

```json
{
  "id": 100,
  "status": "PAID"
}
```

If you map the DTO into a new entity object and then merge:

```java
PurchaseOrder detached = new PurchaseOrder();
detached.setId(100L);
detached.setStatus("PAID");

PurchaseOrder managed = entityManager.merge(detached);
```

Fields not sent in the payload may be `null`, `0`, or Java default values. `merge` copies state per the entity mapping, risking overwriting existing data with values omitted from the request.

For example, the entity has:

```text
id = 100
status = NEW
totalAmount = 250.00
shippingAddress = "12 Example Street"
```

The DTO only carries `id` and `status`. Creating a detached entity with `totalAmount = null` and `shippingAddress = null` allows `merge` to copy those values into the managed state and generate an `UPDATE` accordingly.

### Usually Safer Update Pattern

```java
@Transactional
public void changeOrderStatus(long id, ChangeStatusCommand command) {
    PurchaseOrder order = entityManager.find(PurchaseOrder.class, id);

    if (order == null) {
        throw new OrderNotFoundException(id);
    }

    order.changeStatus(command.status());
}
```

The entity loaded within the transaction is managed. Only changes permitted by the domain method are written to the DB by dirty checking.

## 10. What Was Legacy saveOrUpdate()?

The legacy Hibernate native API had:

```java
session.saveOrUpdate(order);
```

The method's intent was to handle an entity according to its state:

- If Hibernate detects the object as transient/new, it performs semantics close to `save()`.
- If it detects the object as detached/existing, it performs semantics close to `update()`.

This was a convenience of the Hibernate native API, not a standard JPA method.

### It Is Not a Database UPSERT

`saveOrUpdate()` is not equivalent to:

```sql
INSERT ...
ON CONFLICT (...) DO UPDATE ...
```

It is not an atomic database upsert resilient to race conditions. Determining transient vs detached typically relies on identifier, version, and `unsaved-value` mappings; afterward, Hibernate executes persistence operations per the `Session` lifecycle.

Two concurrent transactions can both classify an object as new and both execute `INSERT`, leading to a unique/primary-key violation. If you need atomic database upsert, use a DB-specific mechanism or appropriate concurrency/constraint design.

## 11. How Does Hibernate Distinguish Transient from Detached?

For an entity with a generated identifier:

```java
@Id
@GeneratedValue
private Long id;
```

`id == null` is usually a sign of a new entity, though this should not be treated as a universal rule for every mapping.

For an assigned identifier:

```java
@Id
private String code;
```

A new object may already have `code` set before being persisted. Merely checking for a non-null ID cannot reliably distinguish transient from detached.

Hibernate uses concepts such as:

- `unsaved-value`.
- Version property.
- Identifier generator strategy.
- Entity persister metadata.
- Interceptor/`unsaved-value` customization in legacy mappings.

This made `saveOrUpdate()` convenient, yet also made behavior dependent on mappings and how objects are initialized.

### Example: Ambiguous Assigned ID

```java
Customer customer = new Customer();
customer.setCode("C-100");
customer.setName("New customer");

session.saveOrUpdate(customer);
```

Hibernate must determine whether `C-100` is a new identifier or a detached object of an existing row. If the mapping/`unsaved-value` cannot distinguish clearly, the application may encounter an existence `SELECT`, unexpected `INSERT`/`UPDATE`, or an exception.

Do not write business logic based on the guess "non-null ID definitely means update".

## 12. Replacing saveOrUpdate() with Explicit Logic

No single JPA method replaces all semantics of `saveOrUpdate()`. Choose the behavior according to intent.

### Case A: Always Create New

```java
entityManager.persist(newOrder);
```

Use when the command is a create and database/business key uniqueness is enforced.

### Case B: Update an Existing Entity

```java
PurchaseOrder managed =
    entityManager.find(PurchaseOrder.class, id);

if (managed == null) {
    throw new OrderNotFoundException(id);
}

managed.changeStatus(newStatus);
```

Use when the API is an update; check permissions and domain invariants on the managed entity.

### Case C: Accept a Complete Detached Aggregate

```java
PurchaseOrder managed = entityManager.merge(detachedOrder);
```

Use only when copying the entire detached state into the context is intentional, the input payload is complete, and cascade `MERGE` is well understood.

### Case D: Create-or-Update by Business Key

```java
PurchaseOrder existing = repository
    .findByTenantIdAndExternalReference(tenantId, externalReference)
    .orElse(null);

if (existing == null) {
    entityManager.persist(createNewOrder(command));
} else {
    applyAllowedChanges(existing, command);
}
```

This is a read-then-write pattern. If concurrent transactions can create the same business key simultaneously, you need a unique constraint and conflict/retry handling; do not treat this code as an atomic UPSERT.

## 13. Spring Data Repository save() Is Not Hibernate Session.save()

This is a common confusion because both APIs share the same name:

```java
session.save(entity);       // Hibernate legacy native API
repository.save(entity);    // Spring Data repository API
```

`JpaRepository.save()` typically chooses `EntityManager.persist()` or `EntityManager.merge()` based on Spring Data's new-entity detection mechanism.

Conceptually:

```java
if (entityInformation.isNew(entity)) {
    entityManager.persist(entity);
    return entity;
}
return entityManager.merge(entity);
```

This is a conceptual description, not a guarantee that the internal implementation is identical across every Spring Data version.

### How Does Spring Data Detect a New Entity?

Typically it may inspect:

- A nullable `@Version` property, if present.
- The identifier property.
- `Persistable.isNew()` if the entity supplies its own new-state check.

With assigned IDs or domains where the ID is created before persisting, checking for a "null ID" may not reflect the true new state. In that case, understand the `EntityInformation`/`Persistable` strategy of your Spring Data version.

### What Value Does save() Return?

On the `merge` path, the repository usually returns the managed copy. Use the returned object:

```java
PurchaseOrder saved = repository.save(detachedOrder);
```

Do not discard the return value if the entity might be merged.

### saveAndFlush() Is Not Commit Either

```java
PurchaseOrder saved = repository.saveAndFlush(order);
```

This method saves and then requests a flush. The transaction may still roll back afterward; the method does not commit a caller-managed transaction on its own.

## 14. @Version and Detached Updates

An entity with optimistic locking:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @Version
    private long version;

    private String status;
}
```

When a detached object is submitted back after some time, the database may have been modified by another transaction.

`merge`/updates need version control to prevent silent overwrites. If the old version no longer matches, Hibernate/JPA can detect an optimistic locking conflict at merge, flush, or commit depending on provider/timing.

### Example

```text
Transaction A reads version 4
Transaction B reads version 4

A updates -> version 5, commits
B merges stale version 4 -> optimistic conflict
```

Do not remove `@Version` just to stop merge tests from failing. The conflict may be the proper signal for the application to ask the client to reload data or perform conflict resolution.

## 15. Cascade PERSIST and MERGE Have Different Meanings

Aggregate example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

- `CascadeType.PERSIST`: persisting the parent can cascade persist to children per mapping.
- `CascadeType.MERGE`: merging the parent can cascade merge state to children.

When migrating from `saveOrUpdate()` to `persist()` or `merge()`, cascade configuration affects the outcome. Do not add `CascadeType.ALL` just to replace a legacy API; cascades must reflect lifecycle ownership.

### Incomplete Detached Graphs

If you merge a parent whose collection holds only a subset of its children, collection state is copied according to mapping/provider semantics. Unintended inserts/updates/deletes can happen, especially when `orphanRemoval = true`.

For REST partial updates, load the managed aggregate and apply explicit commands rather than merging an object graph built from JSON.

## 16. What Is the Old Hibernate Criteria API?

Hibernate previously provided its own query API:

- `org.hibernate.Criteria`
- `Session.createCriteria(...)`
- `Restrictions`
- `Order`
- `Projections`
- `Criterion`
- `DetachedCriteria`
- `createAlias()` and `setFetchMode()`

Legacy Hibernate example:

```java
Criteria criteria =
    session.createCriteria(PurchaseOrder.class);

criteria.add(Restrictions.eq("status", "PAID"));
criteria.add(Restrictions.ge("totalAmount", new BigDecimal("100")));
criteria.addOrder(Order.desc("createdAt"));
criteria.setFirstResult(0);
criteria.setMaxResults(20);

List<?> results = criteria.list();
```

This is **Hibernate native Criteria**, not the JPA Criteria API.

This legacy API was once useful for building dynamic queries without concatenating HQL strings. However, it was proprietary, tied to Hibernate-specific abstractions, and was deprecated before being removed in Hibernate ORM 6.0.

## 17. Version Milestones for Legacy Hibernate Criteria

| Hibernate line | Legacy `org.hibernate.Criteria` |
|---|---|
| Hibernate 4.x | Widely used |
| Hibernate 5.0–5.1 | Still present |
| Hibernate 5.2–5.6 | Deprecated; should migrate to JPA Criteria or HQL/JPQL |
| Hibernate 6.0+ | Legacy Criteria API removed |

When upgrading from 5.x to 6.x, code calling `Session.createCriteria()`, `Restrictions`, or `org.hibernate.Criteria` will fail to compile because the API is gone.

Do not confuse the removal of legacy Criteria with removal of the **JPA Criteria API**. JPA Criteria is the standard API and continues to exist and be supported in Hibernate 6/7 under package `jakarta.persistence.criteria`.

## 18. What Is the JPA Criteria API?

The JPA Criteria API is the standard API for constructing queries using an object model rather than concatenating JPQL strings.

Components:

| Component | Role |
|---|---|
| `CriteriaBuilder` | Creates predicates, expressions, ordering, and queries |
| `CriteriaQuery<T>` | Defines a `SELECT` query returning type `T` |
| `Root<T>` | Represents the root entity in `FROM` |
| `Join<X,Y>` | Represents a join to an association |
| `Predicate` | `WHERE`/`HAVING` condition |
| `Path<T>` | Property access |
| `Order` | Sort ordering |
| `TypedQuery<T>` | Query created from `CriteriaQuery` |

Example:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root = cq.from(PurchaseOrder.class);

Predicate paid = cb.equal(root.get("status"), "PAID");
Predicate minimumAmount = cb.greaterThanOrEqualTo(
    root.get("totalAmount"),
    new BigDecimal("100")
);

cq.select(root)
  .where(cb.and(paid, minimumAmount))
  .orderBy(cb.desc(root.get("createdAt")));

List<PurchaseOrder> results = entityManager
    .createQuery(cq)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

Hibernate 6/7 uses Jakarta Persistence, so imports usually start with `jakarta.persistence.criteria.*`. Older JPA projects may use `javax.persistence.criteria.*`; do not mix both namespaces in the same application.

## 19. Migrating Restrictions to JPA Predicates

| Legacy Hibernate Criteria | JPA Criteria |
|---|---|
| `Restrictions.eq("status", value)` | `cb.equal(root.get("status"), value)` |
| `Restrictions.ne(...)` | `cb.notEqual(...)` |
| `Restrictions.gt(...)` | `cb.greaterThan(...)` |
| `Restrictions.ge(...)` | `cb.greaterThanOrEqualTo(...)` |
| `Restrictions.lt(...)` | `cb.lessThan(...)` |
| `Restrictions.le(...)` | `cb.lessThanOrEqualTo(...)` |
| `Restrictions.between(...)` | `cb.between(...)` |
| `Restrictions.like(...)` | `cb.like(...)` |
| `Restrictions.isNull(...)` | `cb.isNull(...)` |
| `Restrictions.isNotNull(...)` | `cb.isNotNull(...)` |
| `Restrictions.in(...)` | `path.in(values)` |
| `Restrictions.and(a,b)` | `cb.and(a,b)` |
| `Restrictions.or(a,b)` | `cb.or(a,b)` |
| `Restrictions.not(a)` | `cb.not(a)` |

Example:

```java
Predicate byStatus = cb.equal(root.get("status"), status);
Predicate byDate = cb.between(root.get("createdAt"), from, to);
Predicate byIds = root.get("id").in(ids);

cq.where(cb.and(byStatus, byDate, byIds));
```

This is a conceptual mapping. Generic types of `Path` and `Expression` should be declared explicitly when the compiler needs precise type inference.

## 20. Migrating Order, Projections, and Row Count

Legacy:

```java
criteria.addOrder(Order.desc("createdAt"));
criteria.setProjection(Projections.rowCount());
```

JPA Criteria:

```java
cq.orderBy(cb.desc(root.get("createdAt")));
```

Count query:

```java
CriteriaQuery<Long> countQuery = cb.createQuery(Long.class);
Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.select(cb.count(countRoot))
          .where(cb.equal(countRoot.get("status"), "PAID"));

Long count = entityManager.createQuery(countQuery)
    .getSingleResult();
```

If count distinct is needed:

```java
countQuery.select(cb.countDistinct(countRoot));
```

If multi-column projection is needed, you can use `cb.construct(Dto.class, ...)`, a `Tuple` query, or a JPQL constructor projection.

Example:

```java
CriteriaQuery<OrderSummary> summaryQuery =
    cb.createQuery(OrderSummary.class);
Root<PurchaseOrder> orderRoot =
    summaryQuery.from(PurchaseOrder.class);

summaryQuery.select(cb.construct(
    OrderSummary.class,
    orderRoot.get("id"),
    orderRoot.get("status"),
    orderRoot.get("totalAmount")
));
```

Do not try to replace every legacy `ResultTransformer` with a single API. First determine the output shape: entity, DTO, tuple, map, or grouped result.

## 21. Migrating createAlias() to Join

Legacy:

```java
criteria.createAlias("customer", "c");
criteria.add(Restrictions.eq("c.region", region));
```

JPA Criteria:

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.where(cb.equal(customer.get("region"), region));
```

You can use a `LEFT` join:

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.LEFT);
```

Importantly, the join type affects the result set. `INNER JOIN` can filter out root rows without a matching association; `LEFT JOIN` keeps the root row and yields `null` for the target when there is no match.

If the legacy query has alias reuse, nested aliases, or multiple joins, you must faithfully reconstruct the join graph and predicate placement, not just swap `createAlias` for `join`.

## 22. Migrating DetachedCriteria and Dynamic Queries

The legacy API had `DetachedCriteria` to construct criteria decoupled from a `Session` and attach it to an execution context in the legacy Hibernate way.

JPA Criteria does not have the exact same `DetachedCriteria` abstraction under that contract. Common replacements are:

- Writing helpers that take `CriteriaBuilder` and `Root<T>` and return a `Predicate`.
- Using Spring Data `Specification<T>`.
- Using QueryDSL or a project-selected query builder.
- Using JPQL/HQL if the query has a relatively fixed structure.

Helper example:

```java
static Predicate statusPredicate(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        OrderStatus status) {

    if (status == null) {
        return cb.conjunction();
    }

    return cb.equal(root.get("status"), status);
}
```

Building the query:

```java
List<Predicate> predicates = new ArrayList<>();
predicates.add(statusPredicate(cb, root, status));
predicates.add(cb.equal(root.get("tenantId"), tenantId));

cq.where(cb.and(predicates.toArray(Predicate[]::new)));
```

Helpers should keep domain/query logic small and strongly typed, without inventing an overly complex custom criteria framework.

## 23. Spring Data Specification Is an Option for Dynamic Queries

If the application uses Spring Data JPA, `Specification<T>` can compose query conditions.

Example:

```java
public static Specification<PurchaseOrder> hasStatus(
        OrderStatus status) {

    return (root, query, cb) -> status == null
        ? cb.conjunction()
        : cb.equal(root.get("status"), status);
}

public static Specification<PurchaseOrder> belongsToTenant(
        String tenantId) {

    return (root, query, cb) ->
        cb.equal(root.get("tenantId"), tenantId);
}
```

Composing:

```java
Specification<PurchaseOrder> specification =
    belongsToTenant(tenantId).and(hasStatus(status));

Page<PurchaseOrder> page =
    repository.findAll(specification, pageable);
```

The repository must extend `JpaSpecificationExecutor<PurchaseOrder>`.

`Specification` fits dynamic filters/search; it is not a reason to convert every HQL query to criteria. When a query is complex and rarely changes, clear JPQL/HQL can be easier to maintain.

## 24. Static Metamodel Helps Reduce Property-Name Typos

JPA Criteria examples often use strings:

```java
root.get("createdAt")
```

If a field is renamed without updating the string, the error may surface only when the query runs.

A static metamodel enables:

```java
root.get(PurchaseOrder_.createdAt)
```

Metamodel classes are typically generated by an annotation processor matching the Jakarta Persistence version. Build configuration must align with the `jakarta` or `javax` namespace.

Benefits:

- Compiler checks property names.
- Better IDE refactoring.
- Fewer typos in dynamic queries.

Do not add metamodel generation to a migration just to replace a few small queries if the project does not need it; choose an approach consistent with the codebase.

## 25. Legacy Criteria and HQL/JPQL: Criteria Is Not Always Better

Fixed query example:

```java
select o
from PurchaseOrder o
where o.tenantId = :tenantId
  and o.status = :status
order by o.createdAt desc
```

JPQL/HQL is usually concise and readable:

```java
List<PurchaseOrder> orders = entityManager.createQuery("""
    select o
    from PurchaseOrder o
    where o.tenantId = :tenantId
      and o.status = :status
    order by o.createdAt desc
    """, PurchaseOrder.class)
    .setParameter("tenantId", tenantId)
    .setParameter("status", status)
    .getResultList();
```

Criteria is appropriate when query structure is genuinely assembled dynamically from many optional filters, joins, and expressions.

| Situation | Usually fits |
|---|---|
| Fixed, readable query | JPQL/HQL |
| Many optional conditions | JPA Criteria/`Specification` |
| Simple DTO read model | JPQL constructor projection |
| DB-specific SQL | Deliberate native SQL |
| Complex type-safe queries | JPA metamodel or QueryDSL per project convention |

## 26. Legacy createCriteria() Removed: Recognizing Compile Errors When Upgrading to Hibernate 6

After upgrading dependencies from Hibernate 5.x to 6.x, code like:

```java
session.createCriteria(PurchaseOrder.class);
```

will report a missing method. Imports like:

```java
import org.hibernate.Criteria;
import org.hibernate.criterion.Restrictions;
```

also become invalid because the legacy Criteria package/API was removed.

### How to Handle It

1. Find all imports of `org.hibernate.Criteria`, `org.hibernate.criterion.*`.
2. Find `Session.createCriteria`, `DetachedCriteria`, `Restrictions`, `Projections`.
3. Classify each query: fixed or dynamic, entity or projection, joins/pagination/count.
4. Choose JPQL/HQL, JPA Criteria, or Spring Data `Specification`.
5. Write tests comparing result semantics on a real DB.

Do not add an old Hibernate dependency back just to make the code compile while running Hibernate 6. Mixing Hibernate core versions or trying to preserve removed APIs can cause deeper incompatibilities.

## 27. Recognizing Old Imports and the javax/jakarta Namespace

Hibernate 6 moved to the Jakarta Persistence namespace.

Old code:

```java
import javax.persistence.EntityManager;
import javax.persistence.criteria.CriteriaBuilder;
```

Hibernate 6+ code:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
```

This namespace migration is broader than Criteria. You must align JPA annotations, `EntityManager`/`EntityTransaction`, the Criteria API, persistence exceptions, `AttributeConverter`, and integration libraries.

Do not import both `javax.persistence.*` and `jakarta.persistence.*` for the same model. They are two distinct packages even though class names match.

## 28. Other Legacy APIs You May Encounter Together

During a Hibernate 5 → 6 migration, in addition to the main group, watch for:

| Legacy API/convention | Replacement direction to consider |
|---|---|
| `Session.save()` | `persist()` for create |
| `Session.update()` | `merge()` or load managed entity then mutate |
| `Session.saveOrUpdate()` | Decide create/update explicitly; no single drop-in replacement |
| `Session.delete()` | `remove()` with managed entity |
| `Session.load()` | `getReference()`/`find()` per required semantics |
| `Session.get()` | `find()` if JPA semantics are desired |
| `Session.createCriteria()` | JPA Criteria/HQL/`Specification` |
| Legacy `org.hibernate.Query` | `org.hibernate.query.Query`/JPA `Query` depending on API |
| `createSQLQuery()` | `createNativeQuery()` |
| `setResultTransformer()` | `Tuple`/constructor projection or version-appropriate transformer API |
| `javax.persistence.*` | `jakarta.persistence.*` |

Not every item in the table was removed at the same time or has completely identical semantics. Use the table as a recognition checklist, then consult Javadocs/migration guides for the exact version.

## 29. Why Shouldn't Every Update Be Replaced with merge?

An explicit update service:

```java
@Transactional
public void renameCustomer(long id, String newName) {
    Customer customer = entityManager.find(Customer.class, id);
    if (customer == null) {
        throw new CustomerNotFoundException(id);
    }
    customer.rename(newName);
}
```

Advantages:

- The entity is managed in the current transaction.
- Only permitted fields are changed.
- No need to build a detached graph.
- Dirty checking tracks changes.
- Authorization/domain invariants can be checked before mutation.
- Works naturally with `@Version`.

`merge` fits when you intentionally need to copy the state of a detached entity according to merge semantics. For DTO-driven updates, loading the managed entity and applying a patch is usually easier to control.

## 30. Migrating save/update Requires Checking the Identifier Strategy

Generated ID example:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
```

For a new object, `persist` is the clear intent.

Assigned ID example:

```java
@Id
private String externalCode;
```

A new object can already have an ID before `persist`. You cannot infer new/existing solely from `id != null`.

Approaches:

- Use separate create/update commands.
- Use a nullable `@Version` if it fits the domain and Spring Data new detection.
- Use `Persistable.isNew()` in Spring Data when custom new-state detection is needed.
- Use a repository lookup by business key plus a unique constraint.
- Avoid writing custom heuristics based on ID values if the mapping is complex.

## 31. Merge and Associations: Check Cascade, orphanRemoval, Lazy State

A detached graph may not contain all existing associations. `merge` copies state according to mapping and `MERGE` cascades; collection behavior can modify children.

Before replacing `update()` with `merge()`:

1. Inspect cascades on each association.
2. Inspect owning side and inverse side.
3. Inspect `orphanRemoval`.
4. Check whether collections are complete or just subsets from an API payload.
5. Check optimistic `@Version`.
6. Check whether lazy attributes could be inadvertently serialized/copied.

Do not merge an entity graph constructed from a partial DTO hoping Hibernate will guess which fields were "not sent".

## 32. Criteria Migration Must Preserve Query Semantics

A legacy query might include:

```java
criteria.createAlias("customer", "c");
criteria.add(Restrictions.eq("c.region", region));
criteria.add(Restrictions.or(
    Restrictions.eq("status", "NEW"),
    Restrictions.eq("status", "PAID")
));
criteria.addOrder(Order.desc("createdAt"));
criteria.setFirstResult(offset);
criteria.setMaxResults(pageSize);
```

When converting to JPA Criteria, preserve:

- `INNER` vs `LEFT` join.
- Predicate placement in `WHERE` vs `ON`.
- `OR`/`AND` grouping.
- Null semantics.
- Sort direction and tie-breakers.
- Pagination offset/limit.
- `distinct` behavior if joining a collection.
- Projection/result shape.

Making the query compile does not prove the new query returns the same result set.

## 33. Criteria Joins and Pagination Can Produce Duplicate Roots

Joining from `Order` to multiple `Lines` can make one `Order` appear across multiple SQL rows. A Criteria query may need:

```java
cq.distinct(true);
```

However, `distinct` on entity results does not always eliminate row multiplication costs in the database.

When paginating over a to-many join, check:

- Are root entities duplicated or missing in results?
- Is the count query accurate?
- How many rows must the DB sort?
- Does Hibernate log a warning or paginate in memory?

For paged root entities, you can fetch the paged IDs first and then fetch associations for those IDs in a second query.

## 34. Dynamic Predicates and Null Handling

Legacy Criteria was often used to conditionally add filters from a request:

```java
if (status != null) {
    criteria.add(Restrictions.eq("status", status));
}
```

JPA Criteria:

```java
List<Predicate> predicates = new ArrayList<>();

if (status != null) {
    predicates.add(cb.equal(root.get("status"), status));
}

if (from != null) {
    predicates.add(cb.greaterThanOrEqualTo(
        root.get("createdAt"), from
    ));
}

if (to != null) {
    predicates.add(cb.lessThan(
        root.get("createdAt"), to
    ));
}

cq.where(predicates.toArray(Predicate[]::new));
```

If the predicates list is empty, do not add an arbitrary condition like `status = null`; leave the query without a `WHERE` clause or use `cb.conjunction()` as intended.

In particular, `IS NULL` and `= NULL` are not the same in SQL. Use `cb.isNull(path)` when filtering for null.

## 35. Query Parameters Must Still Be Bound

Do not concatenate user input into JPQL/HQL/SQL strings:

```java
// Avoid:
String hql = "from PurchaseOrder o where o.status = '" + status + "'";
```

Use parameters:

```java
entityManager.createQuery(
    "from PurchaseOrder o where o.status = :status",
    PurchaseOrder.class
).setParameter("status", status);
```

The Criteria API also uses typed parameters or expressions, avoiding string concatenation and supporting type checking.

## 36. Do Not Replace Hibernate Criteria with Native SQL Unless Needed

Legacy Criteria was often used for dynamic queries. During migration, it can be tempting to write native SQL to avoid learning JPA Criteria.

Native SQL is appropriate when you need DB-specific features, queries require window functions/CTEs/vendor syntax not well expressed by the ORM, or you are optimizing a measured bottleneck query.

However, native SQL requires managing result column mapping, parameter binding, tenant predicates/security, pagination syntax, portability, and Persistence Context synchronization for native DML.

Do not convert every Criteria query to native SQL just to keep old string-building habits.

## 37. Step-by-Step Migration

### Step 1: Inventory

Search for:

```text
session.save(
session.update(
session.saveOrUpdate(
session.delete(
session.createCriteria(
createCriteria(
DetachedCriteria
Restrictions.
Projections.
org.hibernate.criterion
setResultTransformer(
```

Also search for static imports and DAO wrappers:

```bash
rg -n "saveOrUpdate|createCriteria|Restrictions|ResultTransformer" .
```

Classify call sites, entity types, transaction boundaries, and intent.

### Step 2: Identify Entity Lifecycle Intent

For each call site, ask:

- Creating new?
- Updating an existing entity?
- Accepting a detached graph?
- Syncing by business key?
- Deleting an entity?

Do not replace distinct intents with a single generic API.

### Step 3: Migrate Write Operations

- Create: `persist()`.
- Update: load managed entity then mutate.
- Detached full-state copy: `merge()` and use the return value.
- Delete: load managed entity then `remove()`.
- Create-or-update: explicit logic + unique constraint/concurrency handling.

### Step 4: Migrate Query Operations

- Fixed queries: JPQL/HQL.
- Dynamic queries: JPA Criteria/`Specification`.
- Projections: DTO constructor/`Tuple`.
- DB-specific: deliberate native SQL.

### Step 5: Check Associations and Concurrency

Review cascades, `orphanRemoval`, owning side, version, assigned IDs, and lazy state.

### Step 6: Before/After Testing

Compare result sets, SQL behavior, transaction semantics, and exception paths on the target database.

## 38. Finding Legacy APIs in the Codebase

You can use ripgrep:

```bash
rg -n "session\\.(save|update|saveOrUpdate|delete|createCriteria)\\(" src
rg -n "org\\.hibernate\\.criterion|DetachedCriteria|Restrictions\\.|Projections\\." src
rg -n "javax\\.persistence" src
```

Search results must be triaged manually:

- A method named `save` might belong to a Spring Data repository rather than a Hibernate `Session`.
- `Criteria` might be JPA Criteria or another API.
- Code might live in test/legacy modules outside the runtime path.

Do not delete or edit calls in bulk based solely on method name without checking the receiver type/imports.

## 39. Intent-Based Migration Matrix

| Legacy code | Actual intent | New direction |
|---|---|---|
| `session.save(newEntity)` | Create new entity | `entityManager.persist(newEntity)` |
| `session.update(detached)` | Reattach detached state | `merge(detached)` if copying state is intended; otherwise load managed and mutate |
| `session.saveOrUpdate(x)` | Auto-choose insert/update | Separate create/update clearly; no single one-line replacement |
| `session.delete(managed)` | Delete managed entity | `entityManager.remove(managed)` |
| `createCriteria(...).add(Restrictions...)` | Dynamic query | JPA Criteria/`Specification` |
| `Projections.rowCount()` | Count rows | `cb.count(root)` |
| `createAlias()` | Join association | `root.join(...)` |
| `setResultTransformer()` | Transform result | DTO constructor, `Tuple`, or suitable projection |
| `DetachedCriteria` | Reuse query conditions | Predicate helper/`Specification`/JPQL |

## 40. Testing Migration for save/persist

For create:

```java
entityManager.persist(order);
entityManager.flush();
Long id = order.getId();

entityManager.clear();

PurchaseOrder actual =
    entityManager.find(PurchaseOrder.class, id);

assertThat(actual).isNotNull();
assertThat(actual.getStatus()).isEqualTo("NEW");
```

Verify the row is created, ID matches strategy, cascaded children are persisted, unique constraints hold, and transaction rollback/commit works properly.

## 41. Testing Migration for merge

A test:

```java
PurchaseOrder original = entityManager.find(PurchaseOrder.class, id);
entityManager.detach(original);

original.setStatus("PAID");

PurchaseOrder managed = entityManager.merge(original);

assertThat(entityManager.contains(original)).isFalse();
assertThat(entityManager.contains(managed)).isTrue();

entityManager.flush();
entityManager.clear();

PurchaseOrder actual =
    entityManager.find(PurchaseOrder.class, id);
assertThat(actual.getStatus()).isEqualTo("PAID");
```

This test clarifies `merge` return semantics. Add tests for non-existent IDs, stale-version detached entities, `MERGE` association cascades, partial collection state/orphan removal, and an already-managed object with the same ID in the context.

## 42. Testing Criteria Migration via Result Equivalence

With the same dataset:

1. Run the legacy query on a Hibernate version that still supports it.
2. Save the resulting IDs and order.
3. Run the new JPA Criteria query.
4. Compare IDs, ordering, pagination, and count.
5. Test null values, empty filters, and duplicate join rows.
6. Test tenant scope and authorization predicates.

If running both versions side by side is impossible, build deterministic fixtures and expected results from business rules. Do not treat snapshots from a legacy query as ground truth if the old query itself had a bug.

## 43. Practice Exercise 1: save() and persist()

1. Create a new entity with a generated ID.
2. Save it with the legacy Hibernate `Session` API in a suitable project version.
3. Observe return type/ID timing.
4. Migrate to JPA `persist`.
5. Flush and reload.
6. Compare lifecycle and transaction behavior.

Explain why `persist()` does not return an identifier and why neither commits the transaction.

## 44. Practice Exercise 2: update() and merge()

1. Load an entity in Session A.
2. Close Session A to create a detached object.
3. Modify the detached object.
4. Try legacy `update()` in Session B.
5. Load the same ID before `update` to observe the identity conflict.
6. Switch to `merge()`.
7. Assert the source object is detached and the returned object is managed.
8. Try modifying the source object after `merge` and compare against the managed return value.

## 45. Practice Exercise 3: saveOrUpdate() and Assigned Identifier

1. Create an entity with an assigned ID.
2. Try saving a new object with the ID already assigned.
3. Try a detached object with the same ID.
4. Observe transient/detached detection per mapping/version.
5. Replace with explicit create/update commands.
6. Add a unique constraint and concurrent create test.

Explain why `saveOrUpdate()` is not an atomic database UPSERT.

## 46. Practice Exercise 4: Converting Hibernate Criteria to JPA Criteria

Legacy query uses:

```java
criteria.add(Restrictions.eq("status", "PAID"));
criteria.addOrder(Order.desc("createdAt"));
criteria.setMaxResults(20);
```

Convert to `CriteriaBuilder`/`CriteriaQuery`:

1. Create the root.
2. Create the status predicate.
3. Create the ordering.
4. Set pagination.
5. Execute on the same dataset.
6. Compare result IDs/order/count.

## 47. Practice Exercise 5: Joins, Projections, and Dynamic Filters

1. Create a legacy alias/customer region criteria query.
2. Convert to `root.join("customer")`.
3. Convert `Projections.rowCount()` to `cb.count`.
4. Convert the projection to a DTO constructor.
5. Add optional predicates.
6. Test `INNER`/`LEFT` joins, nulls, and to-many duplicates.

## 48. Self-Check Questions

1. How does Hibernate `Session.save()` differ from `EntityManager.persist()`?
2. Why does `save()` not mean commit?
3. How do transient, managed, detached, and removed entity states differ?
4. What does legacy `update()` do with a detached entity?
5. Why can `update()` throw `NonUniqueObjectException`?
6. Which object does `merge()` copy state into?
7. Why must you use the object returned from `merge()`?
8. What is the risk of merging an entity constructed from a DTO missing fields?
9. When is loading a managed entity and mutating it better than `merge`?
10. What information does `saveOrUpdate()` use to decide insert vs update?
11. Why is `saveOrUpdate()` not an SQL UPSERT?
12. How do assigned IDs make transient detection harder?
13. Is Spring Data `repository.save()` the same as Hibernate `Session.save()`?
14. How does Spring Data determine whether an entity is new?
15. Does `saveAndFlush()` commit?
16. How does `CascadeType.PERSIST` differ from `CascadeType.MERGE`?
17. Why is an incomplete detached collection dangerous with `orphanRemoval`?
18. How does legacy Hibernate Criteria differ from JPA Criteria?
19. In which Hibernate major version was legacy `org.hibernate.Criteria` removed?
20. Does Hibernate 6 use the `javax` or `jakarta` persistence namespace?
21. How is `Restrictions.eq()` migrated to JPA Criteria?
22. Which API replaces `createAlias()`?
23. What does `Projections.rowCount()` convert to?
24. Why can't `INNER JOIN` and `LEFT JOIN` be swapped arbitrarily?
25. When is JPQL/HQL easier to maintain than Criteria?
26. Why does bulk query/criteria migration require result equivalence tests?
27. Why is `@Version` important when merging detached state?
28. Which call sites should be searched before upgrading Hibernate 5 to 6?

**Hints:** (1) native Hibernate returning ID vs JPA void; (2) transaction has not ended; (3) lifecycle states; (4) reattaches the exact object; (5) two instances with the same identity in one context; (6) managed instance; (7) source object stays detached; (8) nulls/defaults may overwrite; (9) partial updates/domain rules; (10) ID/version/unsaved-value; (11) not an atomic DB statement; (12) non-null ID does not indicate state; (13) no; (14) version/ID or `Persistable`; (15) no; (16) cascade create vs copy state; (17) can unintentionally delete children; (18) proprietary vs JPA standard; (19) 6.0; (20) jakarta; (21) `cb.equal`; (22) `root.join`; (23) `cb.count`; (24) affects root rows; (25) fixed queries; (26) preserve semantics; (27) detects stale writes; (28) `save`/`update`/`saveOrUpdate`/`createCriteria`/`Restrictions`/`Projections`/`DetachedCriteria`/transformers/`javax` imports.

## 49. Key Principles to Remember

1. **Hibernate `Session.save()` is a legacy native API; JPA `persist()` is the standard API and does not return an identifier.**
2. **`persist()` is for new entities.** Do not use it as a command to update detached objects.
3. **Legacy `update()` tries to reattach the detached instance itself.** It can conflict with an already-managed instance of the same ID.
4. **`merge()` copies state to a managed instance and returns that instance.** The passed object remains detached; always use the return value.
5. **Loading a managed entity and mutating it usually fits business updates/partial DTOs**, because only permitted fields change.
6. **`saveOrUpdate()` is not an atomic database UPSERT.** It uses entity-state detection based on identifier/version/`unsaved-value` and mapping.
7. **Assigned IDs make distinguishing transient from detached harder.** Do not infer state solely from a non-null ID.
8. **Spring Data `repository.save()` differs from `Session.save()`.** Spring Data may choose `persist` or `merge`; use the return value and understand new-entity detection.
9. **`saveAndFlush()` flushes, but does not commit.**
10. **Cascade `PERSIST` and `MERGE` are two distinct lifecycle semantics.** Inspect mappings rather than adding `ALL` mechanically.
11. **Legacy `org.hibernate.Criteria` differs from JPA Criteria.** The legacy API was deprecated in Hibernate 5.2 and removed in Hibernate 6.0; JPA Criteria remains supported.
12. **Hibernate 6 moved from `javax.persistence` to `jakarta.persistence`.** Align annotations, imports, and dependencies.
13. **Criteria migration must preserve join types, predicates, null semantics, projections, ordering, pagination, and counts.**
14. **JPQL/HQL is usually clearer for fixed queries; JPA Criteria/`Specification` is useful for dynamic queries.**
15. **Successful migration requires tests for lifecycle, concurrency, associations, and result equivalence**, not just compilation.

When upgrading a Hibernate project, what matters is identifying whether legacy code wants to **create an entity, reattach detached state, update an existing entity, or build a dynamic query**. Those intents were once wrapped inside `save`, `update`, `saveOrUpdate`, and `createCriteria`, whereas newer APIs require expressing them more explicitly. Choosing `persist`, `merge`, managed-entity mutation, JPQL, or JPA Criteria according to the right semantics makes migration less error-prone and easier to maintain.

### Official References

- [Hibernate ORM 5.6 Javadocs — Session](https://docs.hibernate.org/orm/5.6/javadocs/org/hibernate/Session.html)
- [Hibernate ORM 6.0 Javadocs — Session](https://docs.hibernate.org/orm/6.0/javadocs/org/hibernate/Session.html)
- [Hibernate ORM 6.0 Migration Guide](https://docs.hibernate.org/orm/6.0/migration-guide/)
- [Hibernate ORM 6.6 User Guide — Entity states and persistence context](https://docs.hibernate.org/orm/6.6/userguide/html_single/)
- [Hibernate ORM 6.6 Javadocs — Session](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Session.html)
- [Jakarta Persistence API — EntityManager](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/entitymanager)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [Spring Data JPA Reference — Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)
- [Spring Data JPA Reference — Specifications](https://docs.spring.io/spring-data/jpa/reference/jpa/specifications.html)
- [Hibernate ORM User Guide — HQL](https://docs.hibernate.org/orm/current/querylanguage/html_single/)
