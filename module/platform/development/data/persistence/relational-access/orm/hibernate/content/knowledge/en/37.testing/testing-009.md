# Testing Cascade, orphanRemoval, Soft Delete, and Historical Data

An entity can save cleanly in a unit test and still corrupt data in production: saving an Order without its OrderLines, deleting a parent while leaving children behind, removing an element from a collection without the database deleting the orphan, soft delete hiding records from current queries while audit history fails to record properly, or a business rollback leaving unwanted revisions in history.

These bugs typically emerge at the boundary between **relationship mappings, the Hibernate persistence context, executed SQL, transactions, and history mechanisms**. Consequently, calling setters and asserting on in-memory objects is insufficient. Tests must verify outcomes after flush, after refreshing the persistence context, in the real database, and in audit history if the application uses Envers.

This lesson presents how to build tests for four behavioral groups:

- **Cascade:** do operations on a parent propagate to associated entities as configured?
- **orphanRemoval:** is a child removed from an owning relationship deleted from the database on flush?
- **Soft delete:** does deletion mark the record, hide it from current queries, and retain data per policy?
- **Historical data:** are changes recorded under the right revision, state, and add/modify/delete type?

The goal is testing both intended behavior and failure-prone paths: mutating the owning side, rollbacks, bulk DML, native SQL, concurrency, caching, and migrations. Examples use Jakarta Persistence, Hibernate ORM, JUnit 5, and Spring Data JPA conceptually; soft-delete and Envers annotations/APIs must match your exact Hibernate version.

## 1. Distinguish the Four Concepts Before Writing Tests

| Mechanism | Question it answers | Behaviors to test |
|---|---|---|
| Cascade | Do lifecycle operations on this entity propagate to related entities? | persist, merge, remove, refresh, detach |
| orphanRemoval | Does a child dropped from an owning relationship become an orphan and get deleted? | Collection diff, owning side, flush |
| Soft delete | How is logical deletion stored and filtered? | Flag updates, visibility, uniqueness, restore |
| Audit/history | How are committed versions recorded? | Revisions, before/after, ADD/MOD/DEL, rollback |

They can coexist, yet do not replace one another:

- Cascade REMOVE does not equal `orphanRemoval`.
- `orphanRemoval` does not equal soft delete.
- Soft delete does not guarantee Envers records complete history automatically.
- Envers does not turn bulk SQL into entity lifecycle operations.
- Database `ON DELETE CASCADE` is a separate mechanism from JPA cascade.

A solid test suite identifies exactly which layer owns each behavior.

## 2. Domain Example Used in This Lesson

Suppose an order management system:

```text
PurchaseOrder (1) -------- (*) OrderLine
       |
       +---- Customer
       |
       +---- Audit revisions

OrderLine (*) -------- (1) Product
```

An order owns its order lines. When an order is deleted per business rules, its lines must also be handled per policy. When a user removes a line from an order, that line can become an orphan and get deleted. Customer and Product are referenced entities, not necessarily owned by Order.

Entity examples:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public void addLine(OrderLine line) {
        lines.add(line);
        line.setOrder(this);
    }

    public void removeLine(OrderLine line) {
        lines.remove(line);
        line.setOrder(null);
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(int quantity) {
        this.quantity = quantity;
    }

    void setOrder(PurchaseOrder order) {
        this.order = order;
    }

    public Long getId() { return id; }
    public int getQuantity() { return quantity; }
}
```

This example models a one-to-many relationship where Order is the business aggregate owner. `mappedBy = "order"` indicates `OrderLine.order` is the owning side of the JPA mapping.

## 3. What Is Cascade?

Cascade allows specific lifecycle operations on a source entity to propagate to target entities.

JPA cascade types:

| Cascade type | Meaning |
|---|---|
| `PERSIST` | persisting source can persist related targets |
| `MERGE` | merging source can merge related targets |
| `REMOVE` | removing source can remove related targets |
| `REFRESH` | refreshing source can refresh related targets |
| `DETACH` | detaching source can detach related targets |
| `ALL` | Includes all types above |

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

Calling `entityManager.persist(order)` lets Hibernate persist properly linked `OrderLine`s via cascade PERSIST.

**Cascade is an ORM lifecycle propagation rule**, not a claim that two tables share the same physical lifecycle across all SQL paths.

## 4. Cascade REMOVE Differs from orphanRemoval

These two configurations do not mean the same thing:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines;
```

```java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true
)
private List<OrderLine> lines;
```

- `cascade = REMOVE`: when removing Order, the remove operation propagates to `OrderLine`.
- `orphanRemoval = true`: when an `OrderLine` is dropped from the owning relationship, the child becomes an orphan and may be deleted on flush.
- Both can be combined with `CascadeType.ALL`, provided ownership and lifecycle are clearly understood.
- `orphanRemoval` is not a standalone constant in the `CascadeType` enum.

A test that only removes the parent does not prove `orphanRemoval` works. Write a separate test removing a child from the collection while the parent still exists.

## 5. Owning Side and Inverse Side

In a bidirectional mapping:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

```java
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

`OrderLine.order` is the owning side because it maps the `order_id` foreign key. `PurchaseOrder.lines` is the inverse side because `mappedBy` points to the owning-side property.

A common mistake:

```java
order.getLines().add(line);
// Forgot line.setOrder(order)
```

The in-memory collection shows the child, yet the foreign key is not set properly. A test asserting only `order.getLines().size()` before flush can pass while the database lacks the intended relationship.

Use helper methods to keep both sides in sync:

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.setOrder(this);
}

public void removeLine(OrderLine line) {
    lines.remove(line);
    line.setOrder(null);
}
```

Tests must confirm both sides and the foreign key after flush/reload.

## 6. Database Cascade Differs from JPA Cascade

A database can declare:

```sql
foreign key (order_id)
references purchase_orders(id)
on delete cascade
```

This is a DBMS behavior when deleting a parent row. Meanwhile:

```java
cascade = CascadeType.REMOVE
```

is an ORM lifecycle behavior.

Both mechanisms can coexist, yet semantics and observability differ:

| Aspect | JPA cascade REMOVE | DB ON DELETE CASCADE |
|---|---|---|
| ORM knows child lifecycle | Can inspect and process child entities | DB deletes child rows internally |
| Entity callbacks | Invoked per ORM lifecycle | Does not run JPA callbacks per DB-deleted child |
| Envers | Can record child changes via Hibernate events | Direct DB cascade may skip child audit entries |
| SQL | Emits DELETEs for children and parent | DB deletes children internally when parent is DELETEd |
| Native SQL | Does not auto-trigger JPA cascade | DB constraint still applies |

Do not enable both blindly. Define audit/callback requirements first, then test real behavior on the DBMS.

## 7. Why Integration Tests with a Real Database Are Needed

Cascade/orphan-removal behavior depends on:

- Mapping metadata.
- Hibernate action queue and flush ordering.
- Foreign key constraints.
- Database dialect.
- `ON DELETE` behavior.
- Soft-delete implementation.
- Audit listeners.
- Transaction isolation.
- Cache provider.
- Schema migrations.

H2 helps with fast tests, yet does not prove PostgreSQL, MySQL, Oracle, or SQL Server will behave identically regarding SQL, constraint semantics, and triggers.

For critical deletion logic, use Testcontainers or an integration environment matching the production database vendor.

## 8. Setting Up Integration Tests with JUnit and Testcontainers

Illustrative Gradle dependencies:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Versions should be managed via a project-appropriate BOM/dependency management.

Container example:

```java
@Testcontainers
@SpringBootTest
class OrderLifecycleIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    // Configure datasource from container properties.
}
```

This is a skeleton. Wire container properties into the Spring datasource, run migrations, and bootstrap Hibernate before testing.

**Never treat tests using `create-drop` as equivalent to production migrations.** If the app uses Flyway/Liquibase, tests must run the same migrations.

## 9. Why Must Tests Flush Then Clear?

Hibernate uses a persistence context to manage entities. After mutating objects, changes may sit only in memory with no SQL sent yet.

Example:

```java
order.addLine(new OrderLine(2));

assertEquals(1, order.getLines().size());
```

This assertion only confirms the Java collection changed. It does not prove cascade PERSIST ran.

Test pattern:

```java
entityManager.persist(order);
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, orderId);

assertEquals(1, reloaded.getLines().size());
```

- `flush()` forces Hibernate to sync pending changes to the database.
- `clear()` removes managed entities from the L1 persistence context.
- Subsequent `find()` must load fresh state from cache/database per config.
- To prove raw database state, verify via SQL/JDBC or an independent DB query while controlling L2 cache.

This is one of the most important patterns for testing an ORM.

## 10. Testing Cascade PERSIST

Suppose Order has two new OrderLines and the mapping has `cascade = PERSIST` or `ALL`.

```java
@Test
void persistOrderAlsoPersistsNewLines() {
    PurchaseOrder order = new PurchaseOrder();

    order.addLine(new OrderLine(2));
    order.addLine(new OrderLine(3));

    entityManager.persist(order);
    entityManager.flush();

    Long orderId = order.getId();

    entityManager.clear();

    PurchaseOrder loaded =
        entityManager.find(PurchaseOrder.class, orderId);

    assertNotNull(loaded);
    assertEquals(2, loaded.getLines().size());
}
```

To make the test stronger, query row counts in `order_lines` via JDBC or a fresh repository instead of relying solely on the collection loaded by Hibernate under the same mapping.

Test cases to cover:

- New parent with 0 children.
- New parent with 1 child.
- New parent with multiple children.
- Child already attached to another parent.
- Child missing the owning side.
- NOT NULL/FK violations.
- Transaction rollback after persist.

## 11. Testing Missing Cascade PERSIST

A negative test confirms a mapping does not accidentally cascade:

```java
@Test
void persistParentWithoutCascadeDoesNotSilentlyPersistChild() {
    PurchaseOrder order = new PurchaseOrder();
    OrderLine line = new OrderLine(1);

    order.getLines().add(line);

    assertThrows(
        PersistenceException.class,
        () -> {
            entityManager.persist(order);
            entityManager.flush();
        }
    );
}
```

Exact behavior depends on mappings and how the owning side was set. If a transient child is referenced via a non-cascading association, Hibernate may raise a transient object exception on flush. Do not hard-code one specific exception class if Hibernate versions/wrappers wrap exceptions; assert the appropriate cause.

This test catches developers adding a child to a collection and expecting the ORM to save it even when cascade is disabled.

## 12. Testing Cascade MERGE

MERGE applies to detached state. Example:

```java
@Test
void mergeDetachedOrderMergesCascadedLines() {
    PurchaseOrder order = createOrderWithLine();
    Long id = order.getId();

    entityManager.flush();
    entityManager.clear();

    PurchaseOrder detached =
        entityManager.find(PurchaseOrder.class, id);

    entityManager.detach(detached);

    detached.changeLineQuantity(0, 5);

    PurchaseOrder managed =
        entityManager.merge(detached);

    entityManager.flush();
    entityManager.clear();

    PurchaseOrder reloaded =
        entityManager.find(PurchaseOrder.class, id);

    assertEquals(5, reloaded.getLines().get(0).getQuantity());
    assertNotSame(detached, managed);
}
```

`changeLineQuantity` is an illustrative domain helper defined on the entity. Key points:

- `merge()` copies state from the detached object into a managed instance.
- The object returned by `merge()` is the managed instance.
- Do not assume the input object becomes managed.
- Cascade MERGE applies only per relevant mappings.
- Collections and orphan removal need separate tests.

Never call `merge()`, keep editing the detached object, and expect those edits to save automatically.

## 13. Testing Cascade REMOVE

If the mapping uses `cascade = REMOVE` or `ALL`:

```java
@Test
void removingOrderRemovesOwnedLines() {
    Long orderId = createOrderWithTwoLines();

    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    entityManager.remove(order);
    entityManager.flush();

    assertEquals(0, countOrderLinesFor(orderId));
    assertEquals(0, countOrdersById(orderId));
}
```

`countOrderLinesFor` and `countOrdersById` are helpers querying the database independently.

Clarify the policy when a parent is deleted:

- Physical delete of children?
- Soft delete of children?
- Children kept and detached from parent?
- DB `ON DELETE CASCADE`?
- Audit records for each child?

Do not only assert the parent vanished; verify child rows, FKs, and history.

## 14. Testing orphanRemoval When Dropping a Child from a Collection

This test is distinct from cascade REMOVE.

```java
@Test
void removingLineFromCollectionDeletesOrphan() {
    Long orderId = createOrderWithTwoLines();
    Long lineId = findFirstLineId(orderId);

    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, orderId);

    OrderLine line = order.getLines().stream()
        .filter(x -> x.getId().equals(lineId))
        .findFirst()
        .orElseThrow();

    order.removeLine(line);

    entityManager.flush();

    assertEquals(0, countLinesById(lineId));
    assertEquals(1, countOrderLinesFor(orderId));
}
```

After flush, the orphaned child is handled per `orphanRemoval=true`. Verify via database query or clear/reload to avoid asserting only on the in-memory collection.

### Do Not Confuse with Setting Foreign Key to Null

If the foreign key is NOT NULL, Hibernate cannot simply update `order_id=null` and keep the child. `orphanRemoval` expresses that the child is no longer owned and must be removed per JPA semantics.

## 15. Testing Collection Reference Replacement

A common mistake happens when a developer replaces the entire collection:

```java
order.setLines(new ArrayList<>(newLines));
```

Hibernate wraps collections in persistent collection trackers; replacing the collection reference on an entity with `orphanRemoval` can throw errors or yield unexpected semantics depending on version/mapping.

Prefer mutating the already-managed collection via helper methods:

```java
order.removeLine(oldLine);
order.addLine(newLine);
```

Tests must confirm the old child is handled properly and the new child is persisted properly. Do not merely assert equal collection sizes before flush.

## 16. Testing Moving a Child from One Parent to Another

Removing a child from parent A and adding it to parent B can have sensitive semantics when `orphanRemoval` is enabled. Under the ownership model, a child orphaned from A may be scheduled for deletion; re-attaching the exact same child to B in the same unit of work should not be assumed safe by default.

Domain design should clarify:

- Should `OrderLine` genuinely be allowed to move between Orders?
- Should the old line be deleted and a new line created?
- Should ID and history be preserved?
- Does it need an explicitly supported reassign operation?

If business rules allow moves, write a dedicated integration test on the real Hibernate version. Never assume removing from collection A and adding to B automatically cancels orphan removal as desired.

## 17. Cascades Should Not Propagate Across Every Relationship

A dangerous configuration:

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Product> products;
```

When deleting an Order, a Product may be deleted even though multiple Orders share that Product. For many-to-many, normally do not cascade REMOVE to shared target entities; removing the association/join rows suffices.

Negative test:

- Two Orders reference the same Product.
- Delete one Order.
- The Product still exists.
- The remaining Order's association stays intact.
- Only the relevant join row is deleted per policy.

Cascade REMOVE should only apply when the source truly owns the target's lifecycle.

## 18. Cascades and ManyToOne

Typically, do not place `CascadeType.REMOVE` from `OrderLine` to `Product` or `Customer` when they are shared data.

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Product product;
```

Deleting an `OrderLine` should not delete the `Product`. Tests must confirm:

- The `OrderLine` is deleted.
- The `Product` still exists.
- Other `OrderLine`s still reference the `Product`.
- FKs remain intact.

This test guards against cascade overreach.

## 19. CascadeType.ALL Is Not the Default Choice for Every Association

`ALL` includes persist, merge, remove, refresh, and detach. Several of these operations are inappropriate for shared target entities.

For instance, if an Order references an independently existing Customer, `CascadeType.ALL` can propagate removing an Order to deleting the Customer. That is far more dangerous than cascading only PERSIST.

When reviewing/testing mappings, list the lifecycle owner for each relationship and test specific operations. Never use `ALL` just to silence a transient-child error on persist.

## 20. Flush Ordering and Constraint Violations

Hibernate maintains an action queue, so SQL execution order can differ from Java method call order. When orphan removal and insert/update occur in the same transaction, DB constraints can affect outcomes.

Example: replacing a line with a new line sharing the same unique business key:

- Delete the old line.
- Insert the new line.
- The unique constraint may be checked at a specific moment.
- Hibernate may order SQL actions differently than expected.

Test on a real DBMS to confirm behavior. If strict ordering is required, design operations/mappings/transactions explicitly instead of relying on incidental SQL ordering.

Do not write tests asserting exact ordering of every DELETE/INSERT statement unless ordering itself is a required contract. Prefer asserting database state and constraints.

## 21. What Is Soft Delete?

Soft delete marks a record inactive while keeping the row in the database.

```sql
update purchase_orders
set deleted = true,
    deleted_at = current_timestamp
where id = ?;
```

Instead of:

```sql
delete from purchase_orders
where id = ?;
```

The entity may have a flag:

```java
@Column(name = "deleted", nullable = false)
private boolean deleted;
```

Soft delete helps when data recovery, preserving historical references, preventing loss of business records, supporting audit/retention, and distinguishing inactive records from hard-deleted rows are needed.

However, soft delete adds new requirements: all current queries, unique constraints, associations, reports, and background jobs must understand the deleted state.

## 22. Distinguishing Application-Level vs. Hibernate Soft Delete

Multiple implementations exist:

1. Application calls domain method `markDeleted()` and updates a flag.
2. Hibernate `@SoftDelete` in supported versions.
3. Legacy/custom `@SQLDelete` paired with filters/restrictions.
4. Database triggers or stored procedures.
5. Soft delete in services/repositories via explicit SQL.

These approaches are not equivalent in lifecycle and Envers behavior.

- Application flag updates generate UPDATE events and MOD audits.
- Hibernate `@SoftDelete` has ORM/provider-specific semantics and can be modeled as logical removal.
- `@SQLDelete` replaces SQL on remove, yet mappings/filters remain necessary.
- Direct SQL/triggers can bypass Hibernate listeners and cache invalidation.

Tests must verify your project's specific deletion path, not merely check that a `deleted` column exists.

## 23. Testing Soft Delete via Domain Flags

A straightforward approach:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(nullable = false)
    private boolean deleted;

    private Instant deletedAt;

    public void markDeleted(Instant now) {
        this.deleted = true;
        this.deletedAt = now;
    }

    public boolean isDeleted() {
        return deleted;
    }
}
```

Test:

```java
@Test
void markingOrderDeletedKeepsPhysicalRow() {
    Long id = createOrder();

    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    order.markDeleted(clock.instant());
    entityManager.flush();
    entityManager.clear();

    PurchaseOrder reloaded =
        entityManager.find(PurchaseOrder.class, id);

    assertTrue(reloaded.isDeleted());
    assertEquals(1, countPhysicalRows(id));
}
```

This verifies soft-delete state, yet does not verify visibility filtering. If `find` by ID still returns the deleted row, the application must ensure APIs/repositories do not expose deleted records where prohibited.

## 24. Testing That Current Queries Hide Soft-Deleted Rows

If using filters/restrictions or repository predicates:

```java
List<PurchaseOrder> findByDeletedFalse();
```

Test:

```java
@Test
void activeOrderQueryExcludesSoftDeletedRows() {
    Long activeId = createOrder();
    Long deletedId = createOrder();

    markDeleted(deletedId);

    entityManager.flush();
    entityManager.clear();

    List<PurchaseOrder> active =
        repository.findByDeletedFalse();

    assertTrue(active.stream()
        .anyMatch(x -> x.getId().equals(activeId)));

    assertFalse(active.stream()
        .anyMatch(x -> x.getId().equals(deletedId)));
}
```

Do not test only one repository method. Check other read paths:

- `findAll`.
- Query by example/specification.
- JPQL/Criteria.
- Entity associations.
- Count queries.
- Native SQL.
- Reporting/export jobs.
- Admin endpoints authorized to view deleted rows.

If filters are enabled per Session, tests must verify every code path enables the filter properly.

## 25. Hibernate @SoftDelete

Recent Hibernate versions provide `org.hibernate.annotations.SoftDelete` to express soft-delete mapping at the ORM level. Introduced in modern Hibernate releases (generally starting in the 6.4 line); exact status, package APIs, and supported mappings must be verified against your specific version.

Conceptual example:

```java
@Entity
@SoftDelete
public class PurchaseOrder {

    @Id
    private Long id;

    private String orderCode;
}
```

Strategy/column/converter can be customized per your version's API. Never copy examples from another version without consulting the Javadocs.

### What Must Be Tested

- Does `remove()` emit a flag UPDATE or a DELETE?
- Does `find()` by ID hide the deleted entity?
- Do JPQL/Criteria automatically exclude deleted rows?
- Do associations and collection loads filter properly?
- How do unique constraints treat deleted rows?
- Which revision type does Envers record?
- Does bulk DML go through soft-delete semantics?
- Is restore/undelete supported by the ORM mapping or does it require custom SQL?

Never treat an annotation as a substitute for integration tests.

## 26. Legacy @SQLDelete and Filters/Restrictions

Legacy mappings may define custom SQL on Hibernate remove:

```java
@SQLDelete(
    sql = "UPDATE purchase_orders SET deleted = true WHERE id = ?"
)
```

Filters/restrictions are then needed so normal queries ignore deleted rows, using Hibernate-specific mechanisms per version.

Points to note:

- Placeholder count/order must match the mapping and version.
- Entities with `@Version` may require the version column in custom SQL.
- Row count expectations must be handled properly.
- Custom SQL only overrides ORM remove statements; it does not ensure all native queries filter deleted rows.
- Caches and Envers must be verified.
- Annotations like `@Where` have changing/deprecated status across Hibernate versions; newer APIs may use `@SQLRestriction` or equivalent filters.

This area is error-prone during Hibernate upgrades. Always run tests on the exact production version.

## 27. Testing Custom Soft-Delete SQL

Do not only assert the entity disappears from the repository. Inspect the database:

```java
@Test
void removeUsesSoftDeleteSql() {
    Long id = createOrder();

    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    entityManager.remove(order);
    entityManager.flush();
    entityManager.clear();

    assertEquals(1, countPhysicalRows(id));
    assertTrue(readDeletedFlag(id));
}
```

If the mapping filters deleted rows, `find()` may return null after clear. That is intended behavior when the application contract requires deleted rows to stay hidden from current views.

Also inspect SQL logs/proxies to confirm the ORM emits a flag UPDATE rather than a physical DELETE if that is a mapping requirement.

## 28. Unique Constraints with Soft Delete

Suppose `order_code` is unique:

```sql
create unique index uk_order_code
on purchase_orders(order_code);
```

Because soft delete retains the row, creating a new order with the same `order_code` still violates the unique constraint even though the old order is marked deleted.

Policies may be:

- Order codes may never be reused.
- Unique across active rows via partial/filtered unique index if DBMS supports it.
- Include tenant + deleted state in business keys per schema strategy.
- Generate new codes when restoring/recreating.
- Move deleted rows into a separate history namespace.

PostgreSQL partial unique index example:

```sql
create unique index uk_active_order_code
on purchase_orders(order_code)
where deleted = false;
```

Test:

1. Create active row A100.
2. Soft-delete A100.
3. Create a new active row with the same code if policy permits.
4. Confirm DB constraint accepts it.
5. Restore old row and verify conflict policy.

Do not only test the repository; the DB constraint is what guarantees uniqueness under concurrent requests.

## 29. Soft-Deleting Parent and Child: Policy Must Be Explicit

When an Order is soft-deleted, how should its `OrderLine`s be handled?

Common policies:

- Soft-delete parent and all owned children.
- Soft-delete parent, keep child rows yet hide them via parent association.
- Soft-delete parent and physically delete ephemeral children.
- Only mark parent; children stay intact for reporting.
- Archive the whole aggregate to a history schema/table.

No single choice fits every domain. Mappings and service code must enforce the chosen policy.

| Action | Parent | Child rows | Current query | History |
|---|---|---|---|---|
| Soft-delete Order | `deleted=true` | Per policy | Hides Order | Records delete event/state |
| Remove one line | Active | Child handled per orphan policy | Line disappears | Records line change |
| Restore Order | `deleted=false` | Per restore policy | Order reappears | Records new revision |
| Hard purge | Row deleted | FK/cleanup per policy | Gone | Separate retention/audit policy |

Do not assume `cascade=REMOVE` automatically converts every child into a soft-deleted record as business intends. Test against the real mapping and provider.

## 30. What Complexity Arises Combining orphanRemoval and Soft Delete?

`orphanRemoval=true` means an orphaned child is removed per JPA lifecycle. However, if the child has a soft-delete mapping, removal may translate into a flag UPDATE rather than a physical DELETE.

This depends on Hibernate version/mapping and requires integration tests.

Scenario:

1. Create Order with 2 Lines.
2. Drop Line A from the collection.
3. Flush.
4. Confirm Line A is soft-deleted or physically deleted per policy.
5. Confirm Line B stays active.
6. Query Order's collection.
7. Query physical child rows.
8. Check Envers history for Line A if auditing is enabled.

Do not only assert the collection holds one item; know whether the old row was physically deleted or remains with a deleted flag.

## 31. Restoring a Soft-Deleted Entity

Restore can be a domain operation:

```java
public void restore() {
    if (!deleted) {
        throw new IllegalStateException("Order is active");
    }
    deleted = false;
    deletedAt = null;
}
```

Test:

```java
@Test
void restoreMakesOrderVisibleAgain() {
    Long id = createOrder();
    markDeleted(id);

    entityManager.flush();
    entityManager.clear();

    assertFalse(repository.existsActiveById(id));

    restoreOrder(id);

    entityManager.flush();
    entityManager.clear();

    assertTrue(repository.existsActiveById(id));
}
```

Decide whether restore restores children, whether unique keys can conflict, and who is authorized to restore. If soft delete uses Hibernate `@SoftDelete` whose API does not trivially clear the indicator, use an explicit strategy compatible with the mapping/provider rather than arbitrary native updates bypassing caches/history.

## 32. How Does Envers Record History?

If an entity is marked:

```java
@Entity
@Audited
public class PurchaseOrder {
    // persistent fields
}
```

Envers can record historical versions in audit tables like `purchase_orders_AUD` and revision metadata in `REVINFO` (exact names/structure depend on config).

Revision types:

| Type | Meaning |
|---|---|
| `RevisionType.ADD` | Entity added |
| `RevisionType.MOD` | Entity modified |
| `RevisionType.DEL` | Entity removed per Envers semantics |

One transaction can create a single revision shared by multiple audited entity changes. Revision numbers do not equal setter call counts and are not necessarily consecutive.

## 33. Testing ADD/MOD/DEL History

Tests must separate actions into committed transactions:

1. Transaction A: persist Order.
2. Transaction B: modify status.
3. Transaction C: remove/soft-delete per mapping.
4. Transaction D: read Envers history.

Query example:

```java
AuditReader reader =
    AuditReaderFactory.get(entityManager);

List<?> rows = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,
        true
    )
    .add(AuditEntity.id().eq(orderId))
    .addOrder(AuditEntity.revisionNumber().asc())
    .getResultList();

List<RevisionType> types = rows.stream()
    .map(row -> (RevisionType) ((Object[]) row)[2])
    .toList();
```

On a standard hard-delete path, tests may expect ADD → MOD → DEL when each operation runs in a committed transaction and Envers mapping works.

**With soft delete, do not assume the event is DEL.** Hibernate `@SoftDelete`, custom `@SQLDelete`, explicit flag updates, and Envers integration can produce different audit semantics per version. Base expectations on tested behavior rather than the method name `remove()`.

## 34. Testing Historical Snapshots Before and After Changes

`AuditReader.find()` retrieves state effective at a revision:

```java
PurchaseOrder atRevision =
    reader.find(
        PurchaseOrder.class,
        orderId,
        revisionNumber
    );
```

Tests should verify:

- Before update, status holds the old value.
- At the update revision, status holds the new value.
- At another revision where Order did not change, the snapshot matches the earlier effective state.
- After a deletion revision, the entity may no longer have a snapshot.
- With soft delete, confirm state/visibility per Envers mapping.

Do not confuse as-of snapshot queries with event queries. `find()` does not return `RevisionType` and can return an entity at a revision in which that entity did not change.

## 35. Deletion Audit Rows May Not Store All Fields

In Envers, the common setting `store_data_at_delete=false` can cause DEL audit rows to retain only identifier/revision metadata while remaining audited property values are null.

Common property:

```properties
org.hibernate.envers.store_data_at_delete=true
```

When enabled per version/config, Envers can store pre-deletion state inside the DEL row.

Tests must clarify policy:

- If DEL rows must hold fields, enable the setting and assert data.
- If DEL rows hold only IDs, fetch the previous snapshot to display pre-delete state.
- For older history, do not assume enabling the setting today backfills earlier DEL rows.
- Never interpret nulls in a DEL row as an update setting all fields to null.

## 36. Testing That Rollbacks Leave No Committed Audit Revisions

Envers audit writes typically participate in the same database transaction. If the transaction rolls back, that transaction's audit records also roll back per transactional semantics.

Example:

```java
@Test
void rolledBackUpdateDoesNotRemainInHistory() {
    Long id = createOrderAndCommit();

    int before = readRevisionCountInNewTransaction(id);

    assertThrows(RuntimeException.class, () ->
        transactionTemplate.executeWithoutResult(status -> {
            PurchaseOrder order =
                entityManager.find(PurchaseOrder.class, id);

            order.changeStatus(OrderStatus.PAID);
            entityManager.flush();

            throw new RuntimeException("force rollback");
        })
    );

    int after = readRevisionCountInNewTransaction(id);

    assertEquals(before, after);
}
```

The helper `readRevisionCountInNewTransaction` must use a fresh transaction/persistence context after rollback.

Revision ID sequences can still gap due to sequence allocation. Do not assert consecutive revision numbers to infer whether rollback occurred.

## 37. Testing Whether Soft Delete Creates Audit History

This is a critical test because semantics vary by mapping/version.

Scenario:

1. Create audited entity.
2. Commit.
3. Invoke soft delete via the application/ORM path in use.
4. Commit.
5. Query current table and verify deleted visibility.
6. Query Envers history.
7. Inspect revision number and `RevisionType`.
8. Inspect deleted flag/value in historical snapshots.
9. Check whether audit rows hold fields or nulls.
10. Repeat for restore if supported.

If soft delete runs via native SQL or triggers, Envers may receive no event. Tests must then document which mechanism generates history (triggers, CDC, outbox, or a separate audit table).

## 38. Testing Cascade and Child Entity History

If both Order and OrderLine are `@Audited`, removing a parent with cascade to children can create audit changes for each entity along the Hibernate lifecycle.

Tests should inspect history individually for:

- `PurchaseOrder`.
- Each `OrderLine`.
- `Customer`/`Product` too if mappings/cascades actually audit them.

Do not query only the parent's history and conclude child rows were audited. Association/collection audit semantics and cascade mappings need individual verification.

If database `ON DELETE CASCADE` deletes child rows without Hibernate executing child lifecycles, Envers may not record child DEL revisions.

## 39. Testing Collection Changes with Envers

Adding/removing an `OrderLine` can affect:

- `OrderLine`'s audit row.
- The collection audit table if the collection mapping is audited.
- Revision metadata.
- The parent entity's audit row (depending on persistent field/version/mapping changes).

Do not assume modifying a collection always creates a parent MOD row. Tests must ask precisely what historical data is required:

- Do you need collection membership at older revisions?
- Do you need child entity state?
- Do you need a parent revision per line addition/removal?
- Do you need a domain event like `OrderLineRemoved`?

Envers is entity-state auditing; it does not automatically become a fine-grained domain event stream.

## 40. Testing Bulk JPQL DML and Native SQL Bypasses

Bulk delete example:

```java
entityManager.createQuery("""
    delete from PurchaseOrder o
    where o.status = :status
    """)
    .setParameter("status", OrderStatus.CANCELLED)
    .executeUpdate();
```

Bulk JPQL/HQL DML does not load individual entities and does not run cascade/orphanRemoval/callbacks the way `entityManager.remove(entity)` does per object. Native SQL/JDBC can also bypass ORM lifecycles and Envers event listeners.

Negative test:

1. Create parent and children.
2. Run bulk DELETE on parent.
3. Check FK/child rows per DB constraints.
4. Check whether soft-delete semantics were bypassed.
5. Check whether Envers wrote revisions or skipped them.
6. Check for stale L1/L2 caches after bulk mutation.
7. Document whether the bulk path is allowed in that domain.

If auditing/cascading is mandatory, never use bulk DML as if it were equivalent to looping `remove()`.

## 41. Testing Database FK Restrictions

FK constraints are a data protection layer independent of the ORM.

If children exist when a parent is hard-deleted:

- FK `RESTRICT`/`NO ACTION` rejects it.
- `ON DELETE CASCADE` deletes children.
- FK `SET NULL` detaches children if nullable.

Tests should run with real constraints from migrations. Never disable FKs in tests just to pass.

A negative test can attempt deleting a parent via native SQL while children exist and verify the database rejects it per policy. This proves DB invariants still guard data even when the ORM is bypassed.

## 42. Testing Transaction Boundaries in Spring Data JPA

`@DataJpaTest` normally runs tests in a transaction and rolls back afterward. This aids data isolation, yet can mask commit behavior differences:

- Envers revisions may be generated at flush while the transaction ultimately rolls back.
- After-commit listeners do not run as in a real committed transaction.
- Cache state can be affected by transaction rollback.
- Deferred constraints may only be checked at commit.

For tests needing to prove **post-commit behavior**, use `TransactionTemplate`/programmatic transactions or suitable test setups to commit for real, then open a fresh EntityManager to read.

Do not assume `flush()` equals `commit()`.

## 43. Testing Cascade Rollback

Scenario:

1. Create Order and two Lines, commit.
2. Open a new transaction.
3. Remove Order.
4. Flush so Hibernate emits DELETE/soft-delete statements.
5. Throw an exception to roll back.
6. Open another transaction.
7. Confirm parent and children returned to their initial state.
8. Confirm no committed audit revision exists for the rolled-back operation.

This test catches non-DB side effects that fail to roll back. For instance, an entity listener sending a message/email before commit will not automatically retract on transaction rollback.

To publish events after commit, use a transactional outbox or after-commit mechanism tested separately.

## 44. Testing Flush, Clear, and Reload for Each Lifecycle

A pattern:

```java
entityManager.flush();
entityManager.clear();

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, orderId);
```

Use after cascade persist, cascade merge, orphan removal, hard delete, soft delete, restore, and updates to audited fields.

However, `clear()` only clears L1. If L2 cache is enabled, the entity may come from L2 rather than the database. To prove row-level DB state, use an independent JDBC query or evict L2 in an isolated test and inspect the DB.

Never clear production caches for testing; eviction belongs strictly to controlled test environments/scopes.

## 45. Verifying the Database via JDBC

Helper example:

```java
int countLinesForOrder(Long orderId) {
    return jdbcTemplate.queryForObject(
        """
        select count(*)
        from order_lines
        where order_id = ?
        """,
        Integer.class,
        orderId
    );
}
```

With soft delete:

```java
boolean readDeletedFlag(Long id) {
    return jdbcTemplate.queryForObject(
        """
        select deleted
        from purchase_orders
        where id = ?
        """,
        Boolean.class,
        id
    );
}
```

JDBC assertions inspect physical database rows rather than ORM-filtered views. Still, use deliberate transaction visibility: inside an uncommitted transaction, a different JDBC connection may not see changes depending on isolation. For post-commit assertions, open a fresh transaction.

## 46. Capturing SQL to Confirm Operation Types

Use Hibernate SQL logging, `StatementInspector`, `datasource-proxy`, or P6Spy to observe SQL.

A test might confirm:

- Hard delete emits DELETE.
- Soft delete emits flag UPDATE.
- Orphan removal emits child deletion.
- Cascade persist emits INSERTs for parent/children.
- Bulk DML emits a set-based statement.
- Envers emits audit table writes.

Avoid byte-for-byte SQL string assertions where aliases/formatting/quoting can vary by Hibernate version. Favor assertions on statement category, target table, affected row count, and final database state.

SQL capture is an observation aid, not a replacement for verifying database correctness.

## 47. Testing Entity Callbacks and Listeners

If the application uses `@PreRemove`, `@PostRemove`, entity listeners, or auditing callbacks, verify:

- Does the callback run on the ORM remove path?
- Does orphan removal trigger lifecycle callbacks for children per mapping/provider semantics?
- Do bulk JPQL/native SQL bypass callbacks?
- Does the callback cause un-rollbackable side effects?
- Does the callback mutate persistent state at an inappropriate moment?

Example:

```java
@PreRemove
void beforeRemove() {
    // Perform only logic suited to a lifecycle callback.
}
```

Never fire HTTP requests, emails, or message brokers directly inside callbacks assuming the database transaction is guaranteed to commit. Callbacks can run before transaction completion.

Rollback tests must verify side-effect policies separately.

## 48. Testing Concurrent Updates and Deletes

Two transactions can act on the same Order simultaneously:

```text
T1: load Order#10
T2: load Order#10
T1: remove Line#20
T2: update Line#20
T1: commit
T2: flush/commit
```

Outcomes depend on optimistic locking, row locks, FKs, and transaction isolation. If entities carry `@Version`, tests should clarify which transaction fails and what the final data looks like.

Concurrency tests must:

- Use two real EntityManagers/transactions.
- Synchronize via latches/barriers instead of arbitrary sleeps.
- Assert optimistic lock exceptions or outcomes per policy.
- Confirm no unintended orphan/child rows remain.
- Confirm audit history contains only committed changes.
- Run on a production-equivalent DBMS.

A sequential test cannot prove race conditions are handled.

## 49. Testing Soft-Delete Visibility Through Associations

Suppose Customer has Orders:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
```

When an Order is soft-deleted, tests must verify:

- Does querying `Customer.orders` exclude the deleted Order?
- Do JPQL joins filter deleted entities?
- Does collection `size()` reflect active orders or physical rows?
- Do native reports filter the flag?
- Do count queries share the same semantics as content queries?

If filters apply at Session scope, test opening a new Session and testing lazy loading with filters enabled/disabled. Never assume every association load applies the same filter automatically in all configurations.

## 50. Testing Restore Without Overwriting History

Restore must not edit old audit rows. It is a new transition of current state.

```text
REV 10: ADD, deleted=false
REV 14: MOD, status=PAID
REV 20: soft-delete state
REV 25: restore, deleted=false
```

Tests must confirm:

- Revision 20 still exists.
- Revision 25 is newly recorded.
- Snapshot at 20 still reflects deleted state.
- Snapshot at 25 reflects restored state.
- Current queries see the entity per policy.
- Historical audit records are never updated/deleted to pretend the entity was never deleted.

With explicit flag updates, Envers may record MOD instead of DEL/ADD. That is valid if the audit contract defines soft delete as a state transition. What matters is documenting and consistently testing the semantics.

## 51. Testing Unique Keys After Restore

If a deleted row allows creating a new row with the same business key, restoring the old row can cause a conflict.

Example:

1. Create Order A100.
2. Soft-delete A100.
3. Create new Order A100.
4. Restore old Order.
5. Verify unique constraint/policy.

The application must choose one behavior:

- Reject restore because the key is in use.
- Require renaming the code.
- Disallow key reuse even for deleted rows.
- Use a unique partial index for active rows and handle restore conflicts.

DB constraint tests are mandatory; pre-checking the repository before updating is vulnerable to race conditions.

## 52. Testing Tenant Isolation with Cascade and History

In multi-tenant systems, two tenants can share the same entity ID. Test:

- Tenant A has Order#10 and Lines A.
- Tenant B has Order#10 and Lines B.
- Delete Order#10 in A.
- Confirm B is untouched.
- Query Envers history in A and see only A's history.
- Query history in B and see none of A's audit records.
- Caches do not return another tenant's state.
- Native SQL/bulk paths respect tenant boundaries.

If using schema/database per tenant, test connection routing. If using shared tables, test tenant predicates/RLS.

Cascade and orphan removal do not provide tenant isolation on their own; mappings and connection/query policies must be right.

## 53. Testing with L2 Cache Enabled and Disabled

Caches can mask stale state after native SQL, bulk DML, or custom soft deletes.

A useful test runs two configurations:

- L2 off: verifies baseline database/ORM semantics.
- L2 on: verifies invalidation and read visibility.

After delete/restore operations:

1. Warm cache in Session A.
2. Delete/soft-delete in Session B.
3. Commit.
4. Read in fresh Session C.
5. Confirm deleted entity does not appear.
6. If using native SQL, confirm cache eviction executed.
7. Repeat for query cache and associations.

Do not test only on cold caches; production normally holds warm entries.

## 54. Testing Bulk Delete vs. Explicit Remove

Compare the two paths:

**ORM lifecycle:**

```java
PurchaseOrder order =
    entityManager.find(PurchaseOrder.class, id);

entityManager.remove(order);
```

**Bulk DML:**

```java
entityManager.createQuery("""
    delete from PurchaseOrder o
    where o.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();
```

These two paths can differ in cascades, orphanRemoval, entity callbacks, Envers, soft-delete mapping, L1 state, L2/query cache invalidation, and DB FK cascades.

After bulk DML, the persistence context may hold stale managed entities. Clear/refresh appropriately and evict caches per policy. If the application requires lifecycle/auditing, never swap explicit remove for a bulk query without redesigning semantics.

## 55. Testing Soft Delete with Custom SQL Row Counts

Custom `@SQLDelete` must match the mapping's placeholder count, identifier, and version columns. If the UPDATE does not affect the expected row count, stale-state or row-count verification will catch the error.

Test:

- Delete existing entity.
- Delete already-deleted entity.
- Delete concurrently updated entity.
- Version column incremented.
- Wrong ID/tenant.
- DB constraint/trigger error.
- Transaction rollback.

Do not check only the final flag; verify optimistic locking and affected-row behavior per mapping.

## 56. Testing Historical Data When Cascading Aggregate Deletion

An aggregate can create multiple history rows when parent/children are removed.

```text
PurchaseOrder#10:
  ADD -> MOD -> DEL

OrderLine#20:
  ADD -> MOD -> DEL

OrderLine#21:
  ADD -> DEL
```

Tests should not assert only overall revision counts because one transaction can share a revision number across multiple entities. Instead, query history per entity ID and check:

- Revision numbers.
- `RevisionType`.
- Snapshot values.
- Revision metadata.
- Delete data policy.
- Transaction commit/rollback.

If business requires an aggregate event `OrderCancelled`, Envers entity histories may be insufficient to express that event; use domain events/outbox alongside it.

## 57. Testing Audit Listener Metadata

If a custom revision entity stores the actor:

```java
@RevisionEntity(ActorRevisionListener.class)
public class ActorRevisionEntity {
    // revision ID, timestamp, actor, correlation ID
}
```

Tests should:

1. Set an authenticated actor context.
2. Create/update/delete entity.
3. Commit.
4. Query revision metadata.
5. Assert actor/correlation ID.
6. Test background job actor.
7. Test missing context (must fail or use system identity per policy).
8. Test context cleanup between two requests.
9. Test rollback creates no committed revision.
10. Test one transaction modifying multiple entities has accurate metadata.

Never take the actor from untrusted input. Listeners run when the revision is created, not after commit.

## 58. Testing Migrations and Schema Constraints

Migrations must properly create:

- Parent/child tables.
- Foreign keys.
- Unique constraints.
- Soft-delete columns/defaults.
- Indexes and partial indexes if supported by DBMS.
- Audit tables and revision metadata.
- Version columns.
- Sequences/identity generators.
- Triggers/functions if present.

Integration tests should start an empty database, run migrations in real order, and then run cascade/orphan/soft-delete/history tests.

Never let Hibernate generate schemas in tests and miss missing migrations in production. Use `ddl-auto=validate` after migrations to confirm mapping/schema compatibility.

## 59. Test Data Setup and Cleanup

Test data should be created per test or explicit fixture. Avoid sharing fixed IDs across tests where DB sequences/caching/parallel execution can collide.

Principles:

- Use factories/builders to create valid parents and children.
- Build relationships via helper methods updating both sides.
- Never blindly call repository save repeatedly to force tests green.
- Flush to catch constraint violations early.
- Clean up data in FK order or via transaction rollback.
- When tests commit for real, clean up in a separate transaction.
- With Envers, note that ORM-based data cleanup generates extra audit history.
- If using SQL truncate, that test bypasses the ORM lifecycle; keep intent clear.

Test data must be diverse enough to catch unique/FK/orphan/soft-delete bugs.

## 60. Do Not Assert Overly Fragile SQL Strings

Hibernate SQL can change aliases, whitespace, quoting, and column order across versions/dialects.

Instead of asserting full SQL strings byte-for-byte, consider asserting:

- Statement targets the right table.
- Statement category is DELETE or UPDATE per policy.
- Identifier bound properly.
- Affected row count matches.
- Final database state is right.
- Audit revision is right.

If SQL shape is a critical performance/locking contract, inspect normalized SQL or plans on the specific DBMS, with version-specific tests and clear rationale.

## 61. Suggested Test Matrix

| Group | Scenario | Key assertion |
|---|---|---|
| Cascade PERSIST | Persist parent + transient children | Child rows exist, FK right |
| Cascade MERGE | Merge detached aggregate | Managed state and DB state right |
| Cascade REMOVE | Remove parent | Children handled per policy |
| Orphan removal | Drop one child from collection | Child removed/soft-deleted |
| Owning side | Add child via helper | FK points to parent |
| Many-to-many | Remove parent sharing target | Target not deleted |
| Soft delete | Remove via ORM | Flag/visibility right |
| Soft delete restore | Restore entity | Visible to current queries, new history |
| Unique key | Reuse key after delete | DB constraint matches policy |
| Envers | ADD/MOD/DEL | `RevisionType`/snapshots right |
| Rollback | Flush then roll back | No committed state/history |
| Bulk DML | JPQL/native update/delete | Bypass semantics recognized |
| Cache | Warm L2 then delete | No stale reads |
| Multi-tenant | Same ID in A/B | No mixed rows/history |
| Concurrency | Parallel update and remove | Optimistic lock/FK policy right |
| Migration | Fresh DB from migrations | Valid schema and behavior |

This matrix is a starting point. Select only tests relevant to real mappings and business contracts; avoid creating meaningless combinations.

## 62. Lifecycle Testing Flow Diagram

```mermaid
flowchart TD
    A["Create parent + children"] --> B["Persist / cascade PERSIST"]
    B --> C["Flush"]
    C --> D["Clear persistence context"]
    D --> E["Reload and check FK/rows"]
    E --> F["Remove one child from collection"]
    F --> G["Flush orphanRemoval"]
    G --> H["Verify child row/soft-delete flag"]
    H --> I["Soft-delete parent per policy"]
    I --> J["Commit transaction"]
    J --> K["New Session: check current visibility"]
    K --> L["AuditReader: read revisions/snapshots"]
    L --> M["Test rollback/concurrency/bulk bypass"]
```

The takeaway is not stopping at `persist` when the in-memory object graph looks right. Critical assertions happen after flush, clear, commit, and querying in a fresh context.

## 63. Sample Aggregate Helper for Tests

A simple factory:

```java
private PurchaseOrder createOrderWithLines(int... quantities) {
    PurchaseOrder order = new PurchaseOrder();

    for (int quantity : quantities) {
        order.addLine(new OrderLine(quantity));
    }

    entityManager.persist(order);
    entityManager.flush();

    return order;
}
```

If tests need real commits, call this helper in a dedicated transaction or via `TransactionTemplate`.

Avoid returning managed entities out of a transaction and treating them as detached fixtures without clear state. Returning the ID is cleaner:

```java
Long createOrderAndCommit(int... quantities) {
    return transactionTemplate.execute(status -> {
        PurchaseOrder order = new PurchaseOrder();
        for (int q : quantities) {
            order.addLine(new OrderLine(q));
        }
        entityManager.persist(order);
        entityManager.flush();
        return order.getId();
    });
}
```

Then the test opens a new transaction to operate.

## 64. Testing Real Commits with TransactionTemplate

Spring `TransactionTemplate` lets you control boundaries:

```java
Long id = transactionTemplate.execute(status -> {
    PurchaseOrder order = createAndPersistOrder();
    entityManager.flush();
    return order.getId();
});

// Transaction callback finishes normally => commit
```

Read in a fresh transaction:

```java
transactionTemplate.executeWithoutResult(status -> {
    entityManager.clear();

    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    assertNotNull(order);
});
```

When a test must prove after-commit listeners, verify the transaction genuinely committed rather than merely flushing inside a test transaction that rolls back at the end.

## 65. Testing No-Op and Double Delete

Edge cases:

- Removing a child no longer in the collection.
- Calling soft delete twice.
- Restoring an already-active entity.
- Removing a non-existent parent.
- Deleting a child already soft-deleted.
- Two requests concurrently deleting the same entity.
- Orphan removal combined with explicit child remove.
- Deleting parent when child was already archived.

Domains can choose idempotent behavior or rejection. Tests must assert the chosen contract instead of leaving behavior accidental per persistence provider.

With custom SQL, double deletes can affect row-count checks and optimistic locking. Verify against the real Hibernate version.

## 66. Testing Association Loading After Soft Delete

A soft-deleted child may physically remain. When loading the parent's collection, does the ORM filter it out?

Test:

1. Create parent with 3 children.
2. Soft-delete one child.
3. Clear Session.
4. Load parent.
5. Read collection.
6. Confirm only active children appear.
7. Query physical child rows via JDBC to confirm the deleted child still exists if policy requires.
8. Query historical snapshots if needed.

If filters do not apply to collection loads, adjust mappings/filters or repository queries. Do not test only direct `find(Child.class, id)`.

## 67. Testing Envers with Bulk SQL and Cache

If the application has a bulk path to archive orders:

- Query current entities first to warm L2.
- Run bulk update/delete.
- Clear L1.
- Reload in a fresh Session.
- Check whether L2/query cache is stale.
- Check whether Envers recorded history.
- Check physical database state.
- Check alternative audit mechanisms (triggers/outbox/CDC) if designed.

Bulk SQL can skip the ORM lifecycle and Envers. This test documents audit gaps so developers hold no false expectations.

## 68. Observability When Lifecycle Tests Fail

When a cascade/orphan/soft-delete test fails, collect:

- Hibernate SQL logs.
- Redacted bind parameter types/values.
- Transaction boundary and commit/rollback outcome.
- Hibernate version and Dialect.
- Schema migration version.
- Database FK/unique constraints.
- Row counts before/after.
- Cache state and L2 metrics if enabled.
- Envers revision rows and `RevisionType`.
- Correlation/test ID.

Never enable TRACE bind values globally in production as it can expose PII/secrets. In test environments using synthetic data, detailed logging is valuable.

## 69. Rules for Writing ORM Lifecycle Tests

- **Test behavior in the database**, not just the in-memory object graph.
- **Flush then clear/reload** so L1 never masks outcomes.
- **Separate cascade REMOVE and `orphanRemoval`** into two scenarios.
- **Verify owning side and FKs** on both add and remove.
- **Never cascade REMOVE onto shared entities** like Product/Customer unless owned.
- **Test hard delete and soft delete separately**; do not treat them as the same SQL behavior.
- **Check both current visibility and physical rows** for soft delete.
- **Read Envers history per entity/revision** and verify the mapping's DEL semantics.
- **Use real committed transactions** when testing committed historical data.
- **Verify rollbacks after opening a fresh context**.
- **Treat bulk DML/native SQL as distinct paths** that may bypass cascades, callbacks, Envers, and cache invalidation.
- **Use a production-equivalent DBMS** for FKs, custom SQL, partial indexes, and concurrency.
- **Test cache/tenant isolation** if the application uses those features.
- **Do not assert incidental SQL formatting** if it is not a contract.
- **Keep migration schemas aligned** with mappings in tests.

## 70. Summary

Testing cascade, `orphanRemoval`, soft delete, and historical data must span multiple persistence layers:

1. **Cascade** verifies persist/merge/remove/refresh/detach propagate across associations per mapping.
2. **`orphanRemoval`** verifies a child dropped from an owning relationship is removed at flush while the parent remains.
3. **Owning side** verifies foreign keys are actually written properly; mutating inverse collections in memory is insufficient.
4. **Database cascade** is a separate FK mechanism that can bypass JPA callbacks/Envers for child rows.
5. **Soft delete** verifies flags/SQL, current visibility, association filtering, unique constraints, restore, and physical row retention.
6. **Envers/history** verifies revision types, snapshots, deletion data policy, and actor metadata if present.
7. **Transaction tests** distinguish flush from commit and confirm rollbacks leave no committed history.
8. **Bulk/native paths** must be tested separately because they can bypass cascades, `orphanRemoval`, lifecycle callbacks, Envers, and cache invalidation.
9. **Caches and multi-tenancy** can mask stale state or leak data; test identical IDs across tenants and warm L2 states.
10. **Production-equivalent DBMSs and migrations** are essential for FKs, custom SQL, soft-delete mappings, uniqueness, and concurrency.

A trustworthy ORM test does not stop at asserting on a freshly modified collection. It proves that after the transaction finishes, the database holds the right rows, foreign keys are valid, current queries see the right records, deleted records obey policy, and history accurately mirrors committed changes. That provides the foundation to change mappings or Hibernate versions without silently corrupting data lifecycles.
