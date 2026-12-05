# One-to-many mapping with @OneToMany

An order having many order lines, a post having many comments, or a department having many employees can all be viewed from the "one" side as a collection. In JPA, `@OneToMany` describes a collection of related entities, yet this annotation alone does not determine the entire schema, data lifecycle, or optimal loading strategy.

To map properly with Spring Data JPA, you need to know which side writes the association to the database, whether the collection uses a join table or a direct foreign key, and whether removing an element means unlinking or deleting the entity. Those decisions must come from the business domain and schema, not merely from Java needing a `List`.

This lesson uses Jakarta Persistence 3.1 and Hibernate 6.6 as reference. The main example is a bidirectional association between `PurchaseOrder` and `OrderLine`, where each order line belongs exclusively to one order.

## 1. One-to-many in the model and database

In the example:

```text
PurchaseOrder 1 ---- 0..N OrderLine

Một đơn hàng có thể chưa có dòng hàng.
Mỗi dòng hàng trong schema bắt buộc thuộc một đơn hàng.
```

The relational schema that typically fits is:

```text
purchase_orders
  id                primary key
  order_number

order_lines
  id                primary key
  order_id          foreign key -> purchase_orders.id
  sku
  quantity
```

The foreign key resides in the `order_lines` table, i.e., the many side. The parent table does not have a column containing a list of IDs of all order lines.

A one-to-many relationship does not automatically mean the parent must have at least one element. If business rules require a confirmed order to have order lines, that is an invariant to validate in the appropriate business operation; an FK from child to parent alone does not express that rule.

## 2. Key attributes of @OneToMany

| Attribute | Role | Defaults to remember |
|---|---|---|
| `mappedBy` | Points to the attribute on the opposite side that owns the relationship mapping. | No default name for a bidirectional relationship. |
| `cascade` | Propagates selected entity operations from parent to child. | No operations cascaded. |
| `orphanRemoval` | Applies remove to child entities removed from the relationship per orphan semantics. | false. |
| `fetch` | Requests or hints how to load the collection. | LAZY. |
| `targetEntity` | Specifies the target entity when it cannot be inferred from the collection type. | Usually inferred from the generic type. |

LAZY is a hint under JPA, whereas EAGER is a requirement to load eagerly; how the provider executes it and the SQL count still need observation. Generic collections like `List<OrderLine>` are usually sufficient to determine the target entity. [Jakarta Persistence: OneToMany](https://jakarta.ee/specifications/persistence/3.0/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html).

Having no default cascade means merely adding a new object to the collection is not enough to ensure that object is persisted when the parent is persisted. You must persist children separately or choose cascades matching the designed lifecycle.

## 3. Ownership in a bidirectional relationship

Common bidirectional mapping:

```text
PurchaseOrder.lines: @OneToMany(mappedBy = "order")
                          |
                          | tham chiếu tên thuộc tính Java
                          v
OrderLine.order: @ManyToOne + @JoinColumn(name = "order_id")
```

`OrderLine.order` is the side owning the foreign key mapping. The `PurchaseOrder.lines` collection is the inverse side, using `mappedBy` to refer to that attribute.

Three things easily confused:

- Business "parent" does not equate to the JPA owning side.
- `mappedBy = "order"` uses the Java attribute name, not the column name `order_id`.
- The two annotations describe two navigation directions of the same relationship, not a request to create two foreign keys.

JPA requires the many side to own the corresponding bidirectional one-to-many/many-to-one relationship; the application must keep both sides consistent. [Jakarta Persistence 3.1: Entity Relationships](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

Do not put `@JoinColumn` on a collection that has `mappedBy` and treat it as adding extra information for the same mapping. The join column is declared on the owning side in this bidirectional model.

## 4. Example parent entity with collection management helpers

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @OneToMany(
            mappedBy = "order",
            cascade = CascadeType.ALL,
            orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderNumber) {
        if (orderNumber == null || orderNumber.isBlank()) {
            throw new IllegalArgumentException("Order number is required");
        }
        this.orderNumber = orderNumber;
    }

    public OrderLine addLine(String sku, int quantity) {
        OrderLine line = new OrderLine(sku, quantity);
        line.attachTo(this);
        lines.add(line);
        return line;
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.detachFrom(this);
        }
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
```

Intentional design choices in the example:

- The collection is initialized immediately so a new entity can use helpers.
- Only `addLine` creates new order lines, preventing arbitrary reuse of the same child across two parents.
- Adding and removing elements updates both the collection and the child-side reference.
- The getter prevents callers from arbitrarily mutating the collection outside helpers.
- JPA field access is determined by placing mappings on fields, so the provider manages the collection field directly.

Returning an unmodifiable view from the getter is a Java API decision. It does not make the collection eager and does not make reading the collection after the persistence context closes safe.

The `removeLine` helper example assumes the caller passes an order-line instance belonging to the currently managed graph. When working with entities across multiple persistence contexts, identity/equality policies and element selection must be explicitly designed rather than relying on two objects happening to have the same data.

## 5. Child entity holding the foreign key

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {
    }

    OrderLine(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    void attachTo(PurchaseOrder order) {
        if (order == null) {
            throw new IllegalArgumentException("Order is required");
        }
        if (this.order != null && this.order != order) {
            throw new IllegalStateException("Line already belongs to another order");
        }
        this.order = order;
    }

    void detachFrom(PurchaseOrder expectedOrder) {
        if (this.order != expectedOrder) {
            throw new IllegalStateException("Unexpected order");
        }
        this.order = null;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public PurchaseOrder getOrder() {
        return order;
    }
}
```

Both classes are placed in a package allowing use of package-private helpers. `optional=false` expresses a mandatory association in the model; `nullable=false` expresses column metadata. Real schema migrations still need to create `order_id NOT NULL` and the appropriate FK.

The `@ManyToOne` side is explicitly set to LAZY because defaults for to-one associations differ from collection defaults. Proxy behavior and actual loading still depend on provider/configuration, so do not treat the annotation as proof no extra queries occur.

Do not cascade REMOVE from order line to purchase order in the example. Deleting one line does not mean permission to delete the entire parent and other lines.

## 6. Why must both sides be synchronized?

Two one-sided changes have different problems:

```java
order.getLines().add(line);
```

if the collection allows mutation, it can still leave `line.order` unset. The owning side does not yet reflect the desired foreign key.

Conversely, if only `line.order` is set, the database may be updated according to the owning side upon appropriate persist/flush, yet the parent's collection already in memory may not reflect the new child.

As a result, code in two places inspecting the same graph receives two different answers. Hibernate describes keeping both sides synchronized via helpers as an important part of bidirectional relationships. [Hibernate 6.6: Bidirectional OneToMany](https://docs.hibernate.org/orm/6.6/userguide/html_single/#associations-one-to-many-bidirectional).

Hence helpers are not just "to make the ORM happy." They protect the consistency of the Java graph that business logic uses.

With the example's unmodifiable getter, direct collection mutation is rejected. Callers must use `addLine` or `removeLine`, rather than having a setter that arbitrarily replaces the whole list.

## 7. Saving an aggregate via Spring Data JPA

Repository:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {
}
```

Service creating an order:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final PurchaseOrderRepository repository;

    public OrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Long createOrder(String number) {
        PurchaseOrder order = new PurchaseOrder(number);
        order.addLine("BOOK-01", 2);
        order.addLine("PEN-02", 5);

        PurchaseOrder saved = repository.save(order);
        return saved.getId();
    }
}
```

With the chosen cascades, saving the parent can propagate appropriate persistence operations down to the new lines. You do not need to call `save` for every individual line just to repeat the same intent.

SQL timing depends on provider, ID strategy, flush, and transaction. Do not use the example to assert there are always three consecutive INSERT statements immediately at one Java line. An outer transaction can also roll back after SQL has been emitted.

Placing `@Transactional` at the use case gives graph creation and persistence a clear boundary. Collection associations do not automatically turn a sequence of repository operations into an atomic business transaction.

## 8. How do cascade and orphanRemoval differ?

### Cascade

Cascade propagates an entity operation from parent to child according to the selected types. For example:

- PERSIST: persisting the parent can persist new children in the association.
- MERGE: merging the graph can merge child state per mapping.
- REMOVE: removing the parent can remove corresponding children.
- ALL: the set of JPA cascade types, broader in scope than only persist/remove.

It does not mean every field edit waits for a `save` call to propagate. Managed entities are also subject to dirty checking in the persistence context.

### Orphan removal

`orphanRemoval=true` fits when the child belongs exclusively to the parent's lifecycle. A persistent/managed child removed from the association can be removed upon flush according to JPA semantics.

```text
Xóa cha
    -> câu hỏi cascade/remove của graph

Loại một con khỏi collection nhưng giữ cha
    -> câu hỏi orphanRemoval hoặc xử lý liên kết
```

The specification notes orphan removal is intended for entities privately owned by the parent, with restrictions around new, detached, or already removed entities; portable applications should not reassign an orphan to another relationship and rely on specific deletion ordering. [Jakarta Persistence 3.1: Orphan Removal](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

In the order-line example, temporarily setting `line.order=null` in the graph when removing a line is the relationship-sync step before the orphan is processed. It does not mean the schema allows keeping an independent line with a null FK after commit.

### When not to use this configuration

Employees who can transfer departments or documents with an independent lifecycle from the managing group usually require a different contract. Removing an employee from a department's list does not by default mean deleting the employee from the system.

Do not apply `cascade=ALL, orphanRemoval=true` to every collection out of habit. If children can be shared or transferred across owners, re-evaluate the lifecycle and business operations.

## 9. Cases without orphanRemoval

If keeping the child after unlinking, answer where the child will point:

- Is the FK allowed to be null?
- Is it transferred to a new parent via an explicit use case?
- Is there a business status instead of physical deletion?
- Is deleting or saving the child performed separately?

In an `order_id NOT NULL` schema, setting the FK to null while keeping the child row cannot be a valid post-commit state. Merely removing the element from the inverse collection also does not automatically provide appropriate FK handling.

Unlinking, deleting an entity, and changing business status are three distinct operations. The aggregate's API design should clarify which operations are allowed.

## 10. Unidirectional mapping options

### Unidirectional with a join table

A `@OneToMany` collection without a `@ManyToOne` attribute on the child side normally uses a join table under default mapping:

```java
@OneToMany(cascade = CascadeType.PERSIST)
private List<OrderLine> lines = new ArrayList<>();
```

This is an alternative to the bidirectional model, not changing annotations while keeping `order` on the child and assuming both mappings form one relationship.

Conceptual schema:

```text
purchase_orders
order_lines
purchase_order_lines_link
  order_id
  line_id
```

A join table for a one-to-many relationship needs appropriate constraints so each child is not unintentionally linked as a many-to-many relationship. When adding/removing elements, the provider manages the link rows according to the mapping. SQL costs may differ from a bidirectional FK relationship. [Hibernate 6.6: Unidirectional OneToMany](https://docs.hibernate.org/orm/6.6/userguide/html_single/#associations-one-to-many-unidirectional).

### Unidirectional with a foreign key on the child table

JPA also supports declaring a join column on the collection side:

```java
@OneToMany(cascade = CascadeType.PERSIST)
@JoinColumn(name = "order_id")
private List<OrderLine> lines = new ArrayList<>();
```

In this approach, the child entity needs no reverse Java reference, yet the child table still holds the FK. The collection controls this unidirectional mapping.

This option can fit certain schemas or navigation needs, but measure the SQL and check constraints with the actual provider. Do not promise the exact same INSERT/UPDATE counts as the bidirectional approach.

### Choosing based on needs

| Condition | Direction to consider |
|---|---|
| Need child-to-parent navigation and clear FK | Bidirectional `OneToMany(mappedBy)` + `ManyToOne`. |
| Only need parent-to-child, join table acceptable | Unidirectional OneToMany with join table. |
| Only need parent-to-child, schema keeps FK on child table | Unidirectional OneToMany with JoinColumn, verify provider behavior. |
| Collection is very large or parent-side access unneeded | Consider mapping only ManyToOne and querying children by parent. |

You are not required to put a collection on the parent just because the database has a one-to-many relationship. The data access model can use the child's repository to paginate by parent ID.

## 11. Fetch LAZY and N+1 risk

A LAZY collection is typically loaded on demand within an appropriate persistence context. If you load a list of many orders and iterate over `getLines()` for each order, many additional queries for the collections can be emitted.

```text
1 truy vấn lấy danh sách cha
+ các truy vấn tải collection của từng cha
= nguy cơ N+1
```

Changing every collection to EAGER is not a universal cure. It can force use cases that do not need order lines to load large graphs, or produce suboptimal query plans.

For a single-order detail screen, you can choose a dedicated fetch plan, for instance:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("""
        select distinct o
        from PurchaseOrder o
        left join fetch o.lines
        where o.id = :id
        """)
Optional<PurchaseOrder> findDetailById(@Param("id") Long id);
```

This is an additional method in the repository, requiring appropriate interface imports. `left join fetch` preserves the ability to return a parent that has no children yet. SQL may return multiple rows for one parent due to the join; the provider reconstructs the entity graph according to query semantics.

Entity graphs are also a tool for choosing per-method fetch plans in Spring Data JPA. They are not by themselves a guarantee that every provider emits exactly one SQL statement in every situation. [Spring Data JPA: EntityGraph](https://docs.spring.io/spring-data/jpa/reference/3.5/api/java/org/springframework/data/jpa/repository/EntityGraph.html).

When paginating parents with collections, do not apply a collection fetch join and assume the database paginates parents accurately and efficiently. Use an appropriate strategy such as fetching a page of parent IDs first and then loading details for that ID set, or using another projection/query per use case.

## 12. Large collections and transaction scope

An order with a few dozen lines differs from an account with millions of transactions. Mapping everything under one collection does not turn the collection into a pagination API.

Seemingly small operations can trigger data loading:

- Iterating the collection to find a child.
- Calling `size`, checking, or sorting depending on how the collection is managed.
- Serializing the entity to JSON.
- Logging or `toString` referencing the collection.
- Comparing entities if `equals/hashCode` pulls in the whole graph.

When you only need one page of children, use a query selecting children with the FK condition and an appropriate `Pageable`. Do not load the whole collection and slice a page in Java.

Reading a collection after the persistence context closes may fail to initialize lazy data. A common design approach is selecting the right fetch/projection inside a service transaction and returning a DTO serving the use case, rather than keeping an unbounded transaction open in the presentation layer to mask every loading error.

## 13. List, Set, and data ordering

### List does not automatically persist business ordering

Choosing `List<OrderLine>` does not by default persist insertion order. If you need read-time ordering based on an attribute, consider `@OrderBy`:

```java
@OrderBy("id ASC")
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

`id` here is an entity attribute, not an arbitrary SQL column expression. The snippet illustrates adding ordering, not a complete configuration replacing the cascades/lifecycle of the main sample.

If you need to persist a position reorderable via drag-and-drop, `@OrderColumn` is a different model using a position column. Inserting/deleting/reordering can require updating multiple rows.

### Set requires proper identity/equality

`Set` expresses uniqueness under Java equality, yet does not automatically create all business uniqueness constraints in the database. For entities whose IDs are generated after persist, using a changing ID in `hashCode` can make an object unfindable in a hash set.

Do not generate `equals`, `hashCode`, and `toString` over all bidirectional associations by default. This can cause recursion, unintended lazy loading, and issues when entity state changes.

In the main sample, a universal equality implementation is intentionally omitted. That decision should be made consistently with entity lifecycle and how the application exchanges objects across persistence contexts.

## 14. ORM deletion vs bulk deletion or database cascade

`CascadeType.REMOVE` and `orphanRemoval` are ORM lifecycle mechanisms. They do not imply automatic `ON DELETE CASCADE` on the FK in migration-created schemas.

Conversely, if the database performs cascades, the persistence context holding entities may need management so stale state does not remain. Know which layer is the authoritative source of deletion.

Bulk JPQL/SQL or batch delete APIs should not be treated as calling remove on each entity with the same lifecycle. Callbacks, cascades, and managed graphs can have different semantics.

Therefore, before optimizing aggregate deletion with a bulk statement, check:

- Do FKs and constraints permit it?
- Do child lifecycles and callbacks still need to run?
- Does the persistence context hold entities deleted outside it?
- Is there shared data or business history that must be preserved?

Do not take a passing in-memory single-object deletion test as proof that production bulk deletes behave identically.

## 15. Verifying mappings with database state

A meaningful persistence test should go through flush and reload, rather than merely checking the Java collection just added by a helper.

Scenarios to consider:

| Scenario | What to verify |
|---|---|
| Create parent with multiple children | Children saved, FKs right, no unintended join table. |
| Reload after clear | Collection and child-parent references match database data. |
| Remove saved child with orphanRemoval | Child row deleted per contract, other children intact. |
| Remove parent | Children and constraints handled per lifecycle/schema. |
| Modify only one side in a negative test | Test suite detects unexpected graph or FK mismatch. |
| Empty collection | Detail read still returns parent if use case allows. |
| Large data | SQL count and fetched data volume appropriate, no unintended N+1. |

In a managed test transaction, the observation sequence can be:

```text
Tạo graph -> lưu -> flush -> clear
                         |
                         v
                   đọc lại từ database
```

For orphan removal, fetch a child currently in the managed graph, use the helper to remove it, flush and clear, then check the child row by ID along with the remaining collection. Do not rely on the object disappearing from the `List` to conclude the database deleted it.

Use a database or test schema representative of the target environment when verifying FKs, nullability, identity, and SQL. These checks are guidelines for learners and do not replace designing proper project migrations.

## 16. Common mistakes

| Mistake | Cause or fix |
|---|---|
| `mappedBy="order_id"` | Using column name instead of Java attribute `order`. |
| Unexpected join table | Unidirectional mapping or missing opposite side per intended design. |
| FK is null despite populated collection | Owning side unset or persistence/cascade misconfigured. |
| Child added in DB yet old parent collection unchanged | Both sides of graph not synchronized in memory. |
| New child not saved | Child not persisted and lacks appropriate cascade. |
| Removing child from collection deletes data unexpectedly | Orphan removal does not match child lifecycle. |
| Deleting child triggers deleting parent | Cascade in child-to-parent direction misconfigured for needs. |
| `LazyInitializationException` when returning response | Fetch plan and persistence context boundary mismatched. |
| Many SQLs when iterating parent list | N+1 from loading each collection; use query/fetch plan per use case. |
| List changes order after reload | Persistent ordering or query ordering not designed. |
| Set fails to remove entity | Unstable equality/hashCode across lifecycle or wrong instance used. |

## 17. Check your understanding

**In a bidirectional relationship, does the @OneToMany side always own the FK?**

No. In the standard mapping with `mappedBy`, the child's `@ManyToOne` side owns the FK relationship; the parent's collection is the inverse side.

**Does mappedBy take order or order_id?**

The Java attribute name on the child entity, e.g., `order`. The FK column name is declared on `@JoinColumn`.

**Does Cascade ALL mean removing an element from the List will always delete the child row?**

No. Operation cascading and orphan removal are distinct concepts. Check lifecycle, entity state, and mapping.

**If parent-to-child navigation is unneeded, is adding a collection mandatory?**

No. You can map only `ManyToOne` and query children by parent, especially with large collections.

**Why must helpers still update both sides when only the owning side determines the FK?**

So the Java graph stays consistent while business code uses it. The database and the in-memory collection should not tell two different stories.

**Does setting EAGER eliminate every N+1 problem?**

No. It changes the loading contract and can cause over-fetching; design fetch plans per use case and inspect SQL.

**Does List guarantee insertion order is preserved after reloading?**

Not automatically. You must design read ordering or persisted position according to requirements.

A good `@OneToMany` mapping clarifies the schema, owning side, and child lifecycle before choosing cascade or fetch options. When helpers keep the graph consistent and queries are designed around read needs, collection relationships become a predictable and testable part of the persistence model.
