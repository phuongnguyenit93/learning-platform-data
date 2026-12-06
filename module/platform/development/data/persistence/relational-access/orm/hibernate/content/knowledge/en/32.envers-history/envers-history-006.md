# Tracking Relationships and the Boundary Between Audited and Non-Audited Data

Hibernate Envers is a module that records **the version history of entities marked for auditing**. When an entity is added, modified, or deleted via ORM operations supported by Envers, Envers saves the historical state into audit tables so the application can ask: "At revision R, what did this record look like?".

For basic attributes like `name`, `status`, `total`, the answer is straightforward. But when an entity links to other entities, questions become harder:

- **At which revision did an order change its customer?**
- **Which lines belonged to the order's `OrderLine` list at revision R?**
- **If Customer is audited but ProductCategory is not audited, will reading an old order show the old category name or the current name?**
- **If the target entity was deleted, can relationship history still be read?**
- **How does `@NotAudited` on a field differ from `@Audited(targetAuditMode = NOT_AUDITED)` on an association?**
- **Does a change via bulk SQL or outside Hibernate enter Envers history?**

This is the problem of the **audit boundary**: which parts of the object graph are reconstructed historically, which parts come only from live data, and which parts are excluded from auditing altogether.

This lesson focuses on how Envers records `@ManyToOne`, `@OneToMany`, `@OneToOne`, `@ManyToMany`, collection membership, and join tables; how to use `@Audited`, `@NotAudited`, `RelationTargetAuditMode.NOT_AUDITED`, `@AuditJoinTable`, `@AuditMappedBy`; how to read snapshots with `AuditReader`; as well as limitations around consistency, deletions, transactions, migrations, security, and testing.

> **Core principle:** Having history for entity A does not automatically mean the application owns an "immutable snapshot of the entire graph of A" at that time. Relationship history is accurate only when you know how both **the link** and **the target entity state** are audited.

---

## 1. What Does Envers Store When an Entity Is Audited?

Basic declaration:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.envers.Audited;

@Entity
@Audited
public class Customer {

    @Id
    private Long id;

    private String displayName;

    // Constructors, methods...
}
```

When Hibernate/Envers is properly configured, entity `Customer` has a main data table and a history table, usually suffixed with `_AUD`.

Conceptual example:

```text
customers
  id | display_name
  42 | "An Nguyen"

customers_AUD
  id | REV | REVTYPE | display_name
  42 |  7  |  ADD    | "An"
  42 | 12  |  MOD    | "An Nguyen"

REVINFO
  REV | REVTSTMP
   7  | ...
  12  | ...
```

`REVTYPE` in the DB contains codes Envers uses for `ADD`, `MOD`, `DEL`; the words in the table are explanatory labels. Actual table/column/primary-key names depend on naming strategy, Envers settings, and audit strategy.

Envers records history by **revision**, rather than copying the entire database each time:

- A revision is a change milestone managed by Envers, typically bound to a transaction with audited state changes.
- Multiple entities modified in the same transaction can share a revision.
- For each audited entity, audit tables contain the rows needed to retrieve state at that revision.
- A non-audited entity **does not automatically gain audit rows**, even if referenced by another entity.

### 1.1. Dependency and Basic Setup

Gradle:

```kotlin
dependencies {
    implementation("org.hibernate.orm:hibernate-envers")
}
```

In a real project, manage versions with a Hibernate BOM / dependency management so `hibernate-core` and `hibernate-envers` share compatible major/minor versions.

In modern Hibernate versions, Envers registers listeners via module integration; typically there is no need to manually configure Envers event listeners as in very old Hibernate releases.

Envers applies to entities/fields annotated with `@Audited`. It **does not automatically enable auditing for the entire persistence unit**.

### 1.2. Envers Is Not a Global Database Audit Log

Envers relies on entity lifecycle actions processed by Hibernate. It does not automatically see:

- `UPDATE`/`DELETE` run directly by DBA scripts.
- JDBC statements from other services.
- SQL triggers modifying columns not managed by the ORM through matching events.
- Bulk JPQL/HQL/native SQL mutating rows in bulk without going through per-entity lifecycles.
- Operations on external data stores.

If auditing **every writer** to the database is required, Envers may be insufficient; consider database triggers, CDC, transaction logs, or a strictly enforced single write boundary.

## 2. Distinguishing Four Levels of "Having History"

In a system with `Order`, `Customer`, `Product`, and `OrderLine`, do not ask broadly "is this relationship audited?" — separate four levels:

1. **Owner attribute history**: at revision R, what were `Order.status` and `Order.total`?
2. **Association key history**: at revision R, which ID did `Order.customer_id` point to?
3. **Collection membership history**: at revision R, which line IDs were in `Order.lines`?
4. **Target object content history**: at revision R, what were `Customer.displayName`, `Product.price`, `OrderLine.quantity`?

Level 2 can exist while level 4 does not.

Example:

```text
Revision R=5:
  Order#1000.customer_id -> Customer#42

Revision R=10:
  Order#1000.customer_id -> Customer#43
```

If `Order` is audited, the FK change can be stored in `Order_AUD`. Yet to know *Customer#42's name at R=5*, Customer itself must also be audited, or you must store that name as independent snapshot data.

### 2.1. Boundary Decision Table

| Owner | Relationship | Target Entity | What Can Be Read Back? |
| --- | --- | --- | --- |
| Audited | Audited, audited target | Audited | Relationship and target data by revision |
| Audited | Audited, target `NOT_AUDITED` | Not audited | Historical relationship key, current target data |
| Audited | Audited, target `NOT_AUDITED` | Audited yet forced to current-target | Historical relationship and target's current state per version semantics |
| Audited | `@NotAudited` | Any | No historical contract for that property/relationship |
| Not audited | Normal association | Audited | Owner does not get Envers history just because target is audited |
| Not audited | Normal association | Not audited | No Envers history |

A historical link to a **target ID** is not equal to a full copy of the target.

## 3. Example Model: Order – Customer – Category – OrderLine

We use four entities:

```text
PurchaseOrder (audited)
   | customer (audited target)
   v
Customer (audited)

PurchaseOrder (audited)
   | category (non-audited reference data)
   v
ProductCategory (not audited)

PurchaseOrder (audited)
   | lines (audited collection + audited targets)
   v
OrderLine (audited)
```

Business intent:

- Orders need history of status, total amount, and assigned customer.
- Customers can change names; historical reports need the name as of the revision.
- ProductCategory is catalog reference data, allowed to show **its current name** (if those semantics are acceptable).
- OrderLine needs to record price, quantity, and membership at each revision.
- A technical field such as `lastViewedAt` does not need history.

### 3.1. Audited Customer

```java
import jakarta.persistence.*;
import org.hibernate.envers.Audited;

@Entity
@Table(name = "customers")
@Audited
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private String displayName;

    protected Customer() {}

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }

    public void rename(String next) {
        displayName = java.util.Objects.requireNonNull(next);
    }
}
```

### 3.2. Non-Audited ProductCategory

```java
import jakarta.persistence.*;

@Entity
@Table(name = "product_categories")
public class ProductCategory {

    @Id
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String displayName;

    protected ProductCategory() {}

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getDisplayName() { return displayName; }
}
```

Without `@Audited` on `ProductCategory`, Envers does not create `product_categories_AUD` for this entity.

### 3.3. Audited OrderLine

```java
import jakarta.persistence.*;
import org.hibernate.envers.Audited;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
@Audited
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 18, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    void attachTo(PurchaseOrder nextOrder) {
        order = nextOrder;
    }

    public int getQuantity() { return quantity; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

`unitPrice` is **the price finalized at sale time**, not the current catalog price. This is an important design choice: financial data should not depend on re-reading a changing product catalog.

### 3.4. Audited PurchaseOrder with Three Relationship Types

```java
import jakarta.persistence.*;
import org.hibernate.envers.Audited;
import org.hibernate.envers.NotAudited;
import org.hibernate.envers.RelationTargetAuditMode;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
@Audited
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(nullable = false)
    private String orderNumber;

    @Column(nullable = false)
    private String status;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal total;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    @Audited(
        targetAuditMode = RelationTargetAuditMode.NOT_AUDITED
    )
    private ProductCategory category;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    @NotAudited
    @Column(name = "last_viewed_at")
    private Instant lastViewedAt;

    protected PurchaseOrder() {}

    public Customer getCustomer() { return customer; }
    public ProductCategory getCategory() { return category; }
    public List<OrderLine> getLines() { return lines; }

    public void addLine(OrderLine line) {
        lines.add(line);
        line.attachTo(this);
    }

    // Remaining setters, guards, and invariants...
}
```

Points to note here:

- Both `PurchaseOrder` and `Customer` are audited: by default an audited relation can point to **historical Customer**.
- `ProductCategory` is **not audited**. The `category` relation must declare `targetAuditMode = NOT_AUDITED` if you want to track the relation reference without requiring category history.
- `OrderLine` is audited and is the owning side of FK `order_id`. The `lines` collection on `PurchaseOrder` is the standard inverse side.
- `lastViewedAt` is excluded from auditing via `@NotAudited`.

The entities use assigned IDs for readability in examples; production can use appropriate sequence/identity generators and migrations creating audit tables. Snippets illustrate annotations, not a complete compile-ready application codebase.

## 4. Class-Level vs. Field-Level `@Audited`

If:

```java
@Entity
@Audited
public class PurchaseOrder {
    // ...
}
```

Envers treats the entity's persistent properties as audited per its mapping/support rules, except those excluded via `@NotAudited` or configured with appropriate overrides.

Conversely, if you only want certain fields:

```java
@Entity
public class Customer {

    @Id
    private Long id;

    @Audited
    private String displayName;

    private String internalNote;
}
```

separate the audited part from the non-audited part. Property-level annotations must match the entity's access type (field/property) and actual structure.

### 4.1. `@NotAudited` Means "Do Not Store History for This Property"

Example:

```java
@Audited
@Entity
public class Customer {

    @Id
    private Long id;

    private String displayName;

    @NotAudited
    private String cachedSearchText;
}
```

When `cachedSearchText` changes while other audited properties remain unchanged, there is no reason to treat that as a business history change of `Customer` under the chosen audit mapping.

**Do not use `@NotAudited` to mean "the target entity need not be audited yet I still want relationship history"**. That belongs to `targetAuditMode`, not `@NotAudited`.

## 5. The Three Most Commonly Confused Annotations

| Annotation | Where Placed | Correct Meaning |
| --- | --- | --- |
| `@Audited` | Entity/class or persistent property | Record history for the entity/property |
| `@NotAudited` | Property/association | Exclude that property/association from auditing |
| `@Audited(targetAuditMode = NOT_AUDITED)` | Association property | Track the relationship, yet resolve **target at current state** instead of audited target state |

These two forms **are not equivalent**:

```java
@NotAudited
@ManyToOne
private ProductCategory category;
```

and:

```java
@Audited(
    targetAuditMode = RelationTargetAuditMode.NOT_AUDITED
)
@ManyToOne
private ProductCategory category;
```

First form: `category` is outside the audit contract; you cannot ask Envers for category association history.

Second form: Envers tracks the order's relation reference, yet when reading `ProductCategory` from a historical order, it fetches **the current record** of the category.

## 6. Why Does Envers Need `targetAuditMode = NOT_AUDITED`?

An audited association defaults in the audit model to expecting the target of the relationship also has history to retrieve at the corresponding revision.

If:

```java
@Audited
@Entity
class PurchaseOrder {

    @ManyToOne
    private ProductCategory category;
}
```

while `ProductCategory` is not audited, Envers cannot build the relation mapping under default audit semantics and will report a configuration error at bootstrap.

To state the boundary explicitly:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "category_id")
@Audited(
    targetAuditMode = RelationTargetAuditMode.NOT_AUDITED
)
private ProductCategory category;
```

This is not "turning off auditing for PurchaseOrder". It only chooses how Envers resolves **the target entity** of an audited association.

### 6.1. Suitable Scenarios

- `country_codes` table with stable country codes that rarely change.
- Taxonomy table with fixed IDs where reading the current label is enough.
- Document type tables that do not require reconstructing old descriptions.
- Reference entities managed by another system where the business accepts current representations.

### 6.2. Scenarios Where Not to Use It

- Product price on the purchase date.
- Tax/fee rates applied to past transactions.
- Access permissions required for historical investigation.
- Legal/contract clauses that must remain as signed.
- Exchange rates applied to a transaction.
- Classification labels where renaming changes the meaning of old reports.

In those cases, auditing the target or storing an **immutable snapshot/value** on the audited entity per domain design is the better choice.

## 7. Reading Relations to Non-Audited Targets: Mixing Present and Past

Suppose:

```text
R1:
  PurchaseOrder#100.category_id = 9
  ProductCategory#9.displayName = "Electronics"

R2:
  ProductCategory#9.displayName renamed to "Digital Devices"
  (ProductCategory is not audited)

R3:
  PurchaseOrder#100.status changed from DRAFT -> PAID
```

Reading the order at R1:

```java
AuditReader reader = AuditReaderFactory.get(entityManager);

PurchaseOrder orderAtR1 =
    reader.find(PurchaseOrder.class, 100L, r1);

String name = orderAtR1.getCategory().getDisplayName();
```

The result can be `"Digital Devices"` — **the current name**, not `"Electronics"` at R1 — because category is a non-audited target.

Diagram:

```text
PurchaseOrder_AUD (as of R1)
  order_id=100
  category_id=9
      |
      v
ProductCategory (live table, CURRENT)
  id=9
  display_name="Digital Devices"
```

That is a historical owner paired with a **live referenced entity**.

### 7.1. Do Not Call This Result an "Intact Snapshot of the Entire Graph"

It is accurate only within the chosen contract. If displaying an "Order details on purchase date" screen using the current category name, understand and accept the consequence, or explicitly label that the UI shows **the current category label**.

### 7.2. Storing Important Attribute Snapshots When Needed

For example, OrderLine has:

```java
@Audited
@Column(name = "product_name_at_purchase")
private String productNameAtPurchase;

@Audited
@Column(name = "unit_price", precision = 18, scale = 2)
private BigDecimal unitPrice;
```

Even if `Product` in the catalog changes name or price, historical transaction data still holds the exact information at purchase time.

There is no need to duplicate the whole Product entity if only a few immutable values are needed for invoices/receipts. Choose explicit **business snapshot fields**.

## 8. Relationships Between Two Audited Entities

If both `PurchaseOrder` and `Customer` are `@Audited`, the relation:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

defaults to audited target semantics.

Example:

```text
R4: Customer#42.displayName = "An"
R6: Order#100.customer_id = 42
R9: Customer#42.displayName = "An Nguyen"
```

Reading Order#100 at R6:

```java
PurchaseOrder oldOrder =
    reader.find(PurchaseOrder.class, 100L, 6);

String customerName =
    oldOrder.getCustomer().getDisplayName();
```

With a supported audited relation mapping, Envers resolves **the historical Customer at R6**, typically `"An"`, rather than the new name at R9. The relationship has a historical FK and the target has audit rows, so a historical slice at the revision can be reconstructed.

### 8.1. Same Revision Does Not Mean Same Absolute Timestamp

Envers revisions typically represent audited state changes within transactions. A historical graph "as-of R" means selecting states effective at that revision.

Do not assume revision numbers are strictly sequential by wall-clock across all databases/nodes, or gapless. Revision identifiers and timestamps are metadata subject to transaction concurrency, ID allocation, and clock policies.

## 9. A Change in Hibernate 7.3 You Need to Know

Before Hibernate 7.3, there was a case:

```java
@ManyToOne
@Audited(
    targetAuditMode = RelationTargetAuditMode.NOT_AUDITED
)
private Customer customer;
```

where **Customer was actually also `@Audited`**. Even though the developer specified `NOT_AUDITED`, older Hibernate could ignore that setting and still resolve **historical Customer**.

According to the Hibernate ORM **7.3 Migration Guide**, starting in Hibernate 7.3, `NOT_AUDITED` is respected: when reading the historical owner, `Customer` is fetched from **current state**, even when Customer has its own audit table.

That leads to an observable difference:

| Configuration | Pre-7.3 Hibernate (case noted in migration guide) | Hibernate 7.3+ |
| --- | --- | --- |
| Owner audited, target audited, `targetAuditMode=NOT_AUDITED` | Could resolve historical target because setting was ignored | Resolves current target |
| Owner audited, target audited, default `AUDITED` | Historical target | Historical target |
| Owner audited, target not audited, `NOT_AUDITED` | Current target | Current target |

This is why **when upgrading Hibernate you must re-run integration tests for historical associations**, not just verify compilation.

Official reference: [Hibernate ORM 7.3 Migration Guide — Envers association not-audited target mode](https://docs.hibernate.org/orm/7.3/migration-guide/).

## 10. Current Target Already Deleted: Risk of NOT_AUDITED

Suppose Order#100's audit row at R1 still holds:

```text
category_id = 9
```

Yet `ProductCategory#9` was deleted from the live table:

```sql
DELETE FROM product_categories WHERE id = 9;
```

The historical relation still knows ID=9, but the current target no longer exists.

Depending on Envers configuration and mapping, accessing the association can cause:

- `EntityNotFoundException` or equivalent loading error.
- `null` if a missing-target-ignore mode was selected.
- Differences in lazy/eager loading and query behavior.

**Never assume a historical relation can always be traversed when a non-audited target has been hard-deleted.**

### 10.1. Approach 1: Keep Reference Data, Do Not Hard-Delete

For dictionary tables, you can use:

```java
@Column(nullable = false)
private boolean active;
```

Instead of DELETE, mark `active=false` and keep the row so historical references can still resolve.

This preserves identity, though it does not solve renamed labels; the historical owner still sees the current label.

### 10.2. Approach 2: Specify Missing-Target Policy

Modern Hibernate Envers versions have an attribute on `@Audited`:

```java
@Audited(
    targetAuditMode = RelationTargetAuditMode.NOT_AUDITED,
    targetNotFoundAction =
        org.hibernate.envers.RelationTargetNotFoundAction.IGNORE
)
@ManyToOne(fetch = FetchType.LAZY)
private ProductCategory category;
```

Intent: when the target is not found, ignore instead of throwing an exception in circumstances where Envers applies this policy. Verify the exact version because the API/policy includes `@Incubating` elements and legacy settings/behavior have evolved.

Another approach described in Hibernate documentation:

```java
@org.hibernate.annotations.NotFound(
    action = org.hibernate.annotations.NotFoundAction.IGNORE
)
```

For to-one associations, `@NotFound(IGNORE)` can cause **implicit eager fetching**, hurting performance. Do not enable `IGNORE` as a way to hide data errors that ought to be reported.

### 10.3. Do Not Turn "Target Deleted" into Null and Ignore Business Rules

If legal records must display the partner name at signing time, `null` is not accurate history. Audit the partner or store an immutable snapshot rather than just turning exceptions into null.

## 11. What Does `@NotAudited` on a Relationship Mean?

Example:

```java
@Audited
@Entity
class SupportTicket {

    @ManyToOne
    @NotAudited
    private Employee lastViewer;
}
```

The `lastViewer` field is not part of SupportTicket's history contract. Ticket history does not promise to know who last viewed it at an earlier revision.

This suits:
- Cache/technical information.
- Last-viewed, last-indexed.
- Presentation associations unrelated to auditing.
- Redundant or very frequently changing data.

Do not use `@NotAudited` for:
- Owners of contracts requiring audit.
- Transaction approvers.
- Charged accounts.
- Source relationships affecting recorded monetary amounts.

If the business still needs the historical relationship ID, `@NotAudited` is not the right choice.

## 12. `@AuditOverride`: Changing Scope on Superclasses/Embeddables

An application has shared fields:

```java
@MappedSuperclass
public abstract class AuditableBase {

    @Column(name = "created_by")
    protected String createdBy;

    @Column(name = "last_indexed_at")
    protected Instant lastIndexedAt;
}
```

If a subclass is `@Audited`, you may want to override auditing for an inherited property:

```java
@Entity
@Audited
@AuditOverride(
    forClass = AuditableBase.class,
    name = "lastIndexedAt",
    isAudited = false
)
public class PurchaseOrder extends AuditableBase {
    // ...
}
```

The example focuses on `@AuditOverride`; the real class still needs `@Id` and other mappings.

This annotation is also useful for attributes inside `@Embeddable` as supported by Hibernate Envers. There is no need to put the entire superclass into audit history just because one field in it is important.

### 12.1. Audit Boundaries Should Be Reviewed Like a Schema Contract

If a superclass adds `metadataJson` containing sensitive info, having every subclass annotated `@Audited` can inadvertently bring that content into audit tables.

Review new fields by policy:
- Is history needed?
- Does it contain PII/secrets?
- Are there retention requirements?
- Does it impact audit table sizes?
- Is there a corresponding audit schema migration?

## 13. `@ManyToOne`: FK and Target Version

An `Order` has:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
```

If `Order` and `Customer` are audited:

```text
Order_AUD:
  order_id, revision, customer_id, ...

Customer_AUD:
  customer_id, revision, display_name, ...
```

Reading `Order` at R20 typically requires:

1. Determining the effective Order version at R20 from `Order_AUD`.
2. Getting `customer_id` from that version.
3. Resolving the Customer version effective at R20.
4. When the association is accessed, hydrating Customer history state, not `customers` current row.

If `targetAuditMode = NOT_AUDITED`, step 3 changes to **reading current Customer**.

### 13.1. Association FK Changes Are Also History Changes

Suppose:

```text
R10: Order#100.customer_id = 42
R14: Order#100.customer_id = 43
```

To investigate "which customer was assigned to the order before reassignment?", FK history is valuable data.

But if `Order.customer` has `@NotAudited`, Envers does not guarantee storing this transition.

## 14. `@OneToOne`: Must Distinguish Owning and Inverse Sides

A one-to-one relationship:

```java
@Entity
@Audited
public class OrderPayment {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id", unique = true)
    private PurchaseOrder order;
}
```

If both OrderPayment and PurchaseOrder are audited, the FK `order_id` on the owning side is part of the relationship information to check when reconstructing history.

On the inverse side:

```java
@OneToOne(mappedBy = "order")
private OrderPayment payment;
```

Hibernate may need queries/audit metadata to reconstruct the relationship at a revision. Do not assume all one-to-one variants have identical performance or audit schemas.

### 14.1. Shared Primary Key One-to-One

`@MapsId` can cause the dependent entity's ID to be shared with the principal. If the dependent is audited while the principal is not, reconstructing history still requires deciding target audited/current semantics and handling potential principal deletion.

Do not use "same PK" as a substitute for auditing relationship meaning.

## 15. `@OneToMany(mappedBy=...)`: Inverse Collection and Owning Side

Common relationship:

```java
@Entity
@Audited
public class PurchaseOrder {

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();
}
```

```java
@Entity
@Audited
public class OrderLine {

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;
}
```

`OrderLine.order` is the **owning side of the FK**. Modifying the relationship must be kept consistent on both sides of the Java object graph.

```java
public void addLine(OrderLine line) {
    lines.add(line);
    line.setOrder(this);
}
```

If you only write:

```java
order.getLines().add(line);
```

without updating the owning side, Hibernate may not persist the FK as the application expects. Envers cannot "record accurate history" for a relationship whose ORM mapping is misused.

### 15.1. History of Collection Membership

When adding lines:

```text
R1: Order#100 lines = {Line#1}
R5: Order#100 lines = {Line#1, Line#2}
R8: Order#100 lines = {Line#2}
```

With supported mapping/Envers configuration, reading order at R5 allows determining the line set corresponding to R5.

Relationship history is not a Java List serialized whole into one cell; Envers reconstructs it from related audit rows/audit association metadata.

### 15.2. Collection Changes Can Create Revisions on the Inverse Side

Hibernate Envers has a setting:

```properties
org.hibernate.envers.revision_on_collection_change=true
```

usually `true` by default, governing revision generation when a non-owning relation field changes in cases Envers tracks.

Do not infer from "parent did not change scalar fields" that the parent cannot have an audit revision related to the collection. Conversely, this setting does not guarantee valid SQL/history if Java List mutations violate the owning side.

## 16. `orphanRemoval` and `CascadeType.REMOVE` in History

Example:

```java
order.removeLine(line);
```

with `orphanRemoval=true`, Hibernate can delete the OrderLine entity on flush. For audited OrderLine, Envers typically records a DELETE-type revision for the child per processed entity lifecycle actions.

Distinguish between:

- **Removing membership** from a collection.
- **Deleting the target entity**.
- **Moving the target entity to another parent**.
- **Marking inactive without hard-deleting**.

These four business actions have different histories.

If a Line moves from Order A to Order B, history should record **old FK/new FK** via the owning side. If orphan removal accidentally deletes Line instead of moving it, it no longer reflects the business event, even though audit tables contain many rows.

### 16.1. Do Not Cascade Remove Across Shared References

A `ManyToMany` or `ManyToOne` to a shared entity should not casually cascade REMOVE. Doing so can delete someone else's data and create hard-to-explain history.

Envers history records what the ORM did; it does not validate that the operation makes business sense.

## 17. `@OneToMany + @JoinColumn` and `@AuditJoinTable`

There is a mapping style:

```java
@Entity
@Audited
public class Organization {

    @Id
    private Long id;

    @OneToMany
    @JoinColumn(name = "organization_id")
    private List<Office> offices;
}
```

In a **unidirectional `@OneToMany` with `@JoinColumn`**, the FK column resides on the child table, yet the association is managed from the collection side. Envers documentation explains that in some of these mappings, Envers needs an additional **audit join table** to keep accurate membership history, especially when child entity state does not create corresponding revisions for every membership change.

You can configure the audit join table name:

```java
@OneToMany
@JoinColumn(name = "organization_id")
@AuditJoinTable(
    name = "organization_offices_AUD"
)
private List<Office> offices;
```

`@AuditJoinTable` is in:

```java
org.hibernate.envers.AuditJoinTable
```

This sample illustrates the annotation and its purpose; whether `Office` is audited, FK ownership, schema, collection type, and Envers configuration must be explicitly defined in the actual model.

### 17.1. Audit Join Table Is Not the Same as a Business Join Table

The live business database may only have:

```text
office.organization_id
```

yet Envers still uses an association history table such as:

```text
organization_offices_AUD
```

to reconstruct collection membership by revision.

**Do not add `@JoinTable` to your JPA mapping just because you see Envers has an audit join table.** The two decisions are independent: one is current relational mapping, the other is history storage.

### 17.2. Why Not Put `@AuditJoinTable` on Every Collection?

Not every `@OneToMany(mappedBy=...)` or `@ManyToMany` needs this annotation. Use it when Envers actually creates an extra audit join table and you need to configure its name/schema/inverse join columns.

Before adding it, inspect the generated Envers schema for **that exact collection mapping**, test revision membership, and check real migrations.

## 18. `@AuditMappedBy`: "Fake Bidirectional" and Its Limits

A less common mapping pattern uses:

- `@OneToMany` + `@JoinColumn` on the one side.
- `@ManyToOne` on the many side with read-only FK mapping (`insertable=false, updatable=false`).
- In JPA/Hibernate semantics, the collection remains the owning side, while the many side behaves like a read-only association over the FK.

Hibernate Envers provides `@AuditMappedBy` to describe the reverse property for this "fake bidirectional" case, enabling membership auditing closer to standard bidirectional relations.

Structural example:

```java
@OneToMany
@JoinColumn(name = "organization_id")
@AuditMappedBy(mappedBy = "organization")
private List<Office> offices;
```

In this special case, `Office.organization` must be mapped as required by `@AuditMappedBy`; do not apply this annotation arbitrarily to **standard bidirectional** mappings that already use `mappedBy` on the collection.

### 18.1. `@AuditMappedBy` Is Hibernate-Specific and Experimental

According to Hibernate Javadoc, this annotation is marked experimental. Some variants include `positionMappedBy` for indexed collections using `@OrderColumn`.

Unless you actually have a "fake bidirectional" mapping, prefer standard JPA association mapping. Using `@AuditMappedBy` requires thorough testing on your exact Hibernate major version.

## 19. `@ManyToMany`: History of the Link Table

Example where both Customer and Tag are audited:

```java
@Entity
@Audited
public class Customer {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "customer_tags",
        joinColumns = @JoinColumn(name = "customer_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    private Set<Tag> tags = new HashSet<>();
}
```

```java
@Entity
@Audited
public class Tag {

    @Id
    private Long id;

    private String label;
}
```

In the live database:

```text
customer_tags
  customer_id | tag_id
        42    |  7
        42    |  9
```

When membership changes, audit storage must represent the link at each revision. Envers can use an audit join table for this kind of relation per mapping/config.

Distinguish:
- Tag#7 exists with label `VIP`.
- Customer#42 has Tag#7 at R10.
- Tag#7 renames its label at R15.
- Customer#42 removes Tag#7 at R20.

If **Tag is audited**, the historical graph at R10 can retrieve Tag's label at R10.

If **Tag is not audited** and the association uses `targetAuditMode=NOT_AUDITED`, membership history can still identify the tag ID, while the label is fetched from the current live Tag.

### 19.1. Do Not Cascade Remove on Shared ManyToMany

```java
@ManyToMany(cascade = CascadeType.REMOVE)
```

easily deletes a `Tag` shared by many Customers. Removing a link should not mean deleting the Tag entity.

This is a relational/business rule, not only an Envers rule.

## 20. Collections with Non-Audited Elements

Suppose `ProductCategory` is a non-audited dictionary, while an audited `Product` has multiple category tags.

You may need to audit **the set of category IDs attached to the product**, without auditing every ProductCategory row.

To design this properly:
1. Keep the collection association inside the audit contract.
2. Choose `targetAuditMode=NOT_AUDITED` where supported by Envers.
3. Ensure appropriate membership/join-table history storage.
4. Do not hard-delete reference rows if historical traversal still needs them.
5. Test add/remove/reassign operations at specific revisions.
6. Check version behavior and mapping exceptions for the collection type.

Do not assume "non-audited target means collection cannot be audited" or "non-audited target means every collection type works automatically". Support depends on the specific mapping.

## 21. Element Collections and Value Objects

`@ElementCollection` has no independent entity identity, for example:

```java
@ElementCollection
@CollectionTable(
    name = "order_labels",
    joinColumns = @JoinColumn(name = "order_id")
)
@Column(name = "label")
private Set<String> labels = new HashSet<>();
```

If the owner is audited and the mapping is supported by Envers, collection values/membership can be stored in the corresponding audit collection table.

Unlike a relation to a non-audited entity:

- A `String` in an element collection is a **value**, with no separate entity row to resolve current state from.
- An `@Embeddable` with basic fields is treated as a value object snapshot per supported mapping.
- An entity in `@ManyToOne` has independent identity/lifecycle and requires target resolution.

Therefore, if you only need to keep some immutable labels/values per version, an element collection or snapshot field may be simpler than complex relationship history.

### 21.1. Value Object Equality Affects Membership

With `Set<Embeddable>`, how Hibernate tracks changes and Envers audits the collection depends on `equals`/`hashCode`, mutability, and collection semantics. Never mutate a key/hash field after an object has been placed in a HashSet.

## 22. `@OrderColumn` and Collection Order History

A `List<OrderLine>` with:

```java
@OrderColumn(name = "line_position")
private List<OrderLine> lines;
```

means **position** is persistent data. Reordering the list can trigger collection DML and corresponding position history per Envers mapping.

Questions to clarify:
- Does order have business meaning or is it only UI sorting?
- Which column stores position?
- Should drag-and-drop reordering create a revision?
- Does deleting a line reindex the remaining lines?
- Does the audit join table/collection mapping record positions properly?

Do not rely on natural SQL row order to infer historical order: SQL guarantees no row order without `ORDER BY`.

## 23. Historical Revisions Are Not "Every Intermediate State"

For example, within one transaction:

```java
order.setStatus("DRAFT");
em.flush();

order.setStatus("PAID");
em.flush();

tx.commit();
```

Envers typically groups audited changes according to its revision/transaction semantics. Do not expect every setter call or every flush call to become an **independent, queryable** revision.

If the business needs to record every state transition `DRAFT -> VALIDATING -> PAID` even when occurring in a single transaction, create a separate **domain event/history model** recording each action.

Envers mainly serves database entity versioning per transaction revision, not replacing event sourcing.

## 24. Revision Number and Point in Time Differ

AuditReader:

```java
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

AuditReader reader = AuditReaderFactory.get(em);
```

A revision number is an Envers logical milestone. It is not necessarily an entity-specific timestamp.

To get revisions for an entity:

```java
List<Number> revisions =
    reader.getRevisions(PurchaseOrder.class, 100L);
```

To read state as-of a revision:

```java
PurchaseOrder historical =
    reader.find(PurchaseOrder.class, 100L, revision);
```

`find()` usually selects the version effective at the specified revision, not requiring an audit row with `REV` **strictly equal** to that revision.

### 24.1. When Is an Entity Not Found?

If the entity did not yet exist at the queried revision or was deleted at/before that revision, `find()` may return null per contract/history semantics. Do not treat null as "audit table missing" without evidence.

### 24.2. Getting Revision Timestamp

Envers provides APIs for revision date/number mappings and has a revision entity containing a timestamp. Do not grab `Instant.now()` at read time and attach it to history.

Consistency **by revision** differs from a legal requirement for "exact snapshot at UTC timestamp T" when transactions overlap or span multiple databases; check business requirements and metadata recording.

## 25. Reconstructing a Historical Graph with `AuditReader`

Example:

```java
AuditReader reader = AuditReaderFactory.get(em);

Number rev = 12;
PurchaseOrder oldOrder =
    reader.find(PurchaseOrder.class, 100L, rev);

if (oldOrder != null) {
    Customer historicalCustomer = oldOrder.getCustomer();
    ProductCategory currentCategory = oldOrder.getCategory();
    List<OrderLine> historicalLines = oldOrder.getLines();
}
```

Intended semantics:

- `oldOrder` is the historical PurchaseOrder snapshot.
- `historicalCustomer` is resolved by revision because the relation is audited by default.
- `currentCategory` is **live** ProductCategory because `targetAuditMode=NOT_AUDITED`.
- `historicalLines` reflects collection history if the mapping is audited and supported.

**Do not treat the result of `AuditReader.find()` as a normal managed entity for further updates.** It represents historical state, not a current transactional aggregate. To edit the current order, use `em.find(PurchaseOrder.class, id)` in a new appropriate unit of work.

### 25.1. Lazy Loading and N+1 with History

Historical associations can emit extra SQL querying audit tables or live tables. Looping:

```java
for (PurchaseOrder order : histories) {
    order.getCustomer().getDisplayName();
    order.getCategory().getDisplayName();
}
```

risks N+1 queries, especially when non-audited targets read live rows. Measure actual SQL, and consider revision queries/projections mapped to appropriate DTOs.

Do not assume an Envers historical graph behaves like a standard JPQL `JOIN FETCH`; AuditQuery has its own API/traversal limits.

## 26. Querying History by Association Key

To find revisions/order snapshots with a specific Customer ID, Envers `AuditEntity` provides operators for association IDs.

Directional example:

```java
import org.hibernate.envers.query.AuditEntity;

var auditQuery = reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(
        AuditEntity.relatedId("customer").eq(42L)
    );

List<?> raw = auditQuery.getResultList();
```

When using `forRevisionsOfEntity(entityClass, false, true)`, each result usually has the form `Object[]` tuple containing entity snapshot, revision entity, and `RevisionType`; with `selectEntitiesOnly=true` the result shape differs.

### 26.1. `relatedId()` Does Not Mean Joining the Whole Historical Graph

`relatedId("customer")` compares the association key; it does not automatically read all audited properties of Customer and does not guarantee support for all complex relationships.

Querying across associations (*relation traversal*) has expanded in newer Hibernate versions, yet mapping/operator limits remain. When filtering by Customer's name at revision R, test the exact AuditQuery API/SQL on your target version.

### 26.2. Check Both Owner Revisions and Target Revisions

If a Customer renames at R11 while PurchaseOrder does not change, `getRevisions(PurchaseOrder, id)` does not necessarily contain R11.

However, reading **PurchaseOrder at R11** with an audited target can return Customer's name at R11, because target history is resolved at the revision. This is an important distinction between:
- **Revisions of the owner**.
- **State of the owner + target graph as-of a revision**.

## 27. Divergence Between Owner Revisions and Associated Revisions

Example:

```text
R1: Order#100 created with Customer#42 ("An")
R2: Customer#42 renamed to "An Nguyen"
R3: Order#100 status changed to PAID
```

Audit tables may look like:

```text
Order_AUD:
  R1, R3

Customer_AUD:
  R1 (or an earlier revision), R2
```

Querying:

```java
reader.getRevisions(PurchaseOrder.class, 100L);
```

may return `[R1, R3]`, excluding R2 because Order had no change in transaction R2.

Yet:

```java
PurchaseOrder asOfR2 =
    reader.find(PurchaseOrder.class, 100L, R2);
```

can return Order version R1 and resolve Customer version R2.

This is why "the owner did not create a new revision" does not mean "the historical graph cannot change between two global revision numbers" when an audited target changes.

## 28. Audit Strategy: Default vs. Validity

Hibernate Envers supports two main audit strategies:

1. **DefaultAuditStrategy**: uses start revision; history queries often need subqueries to find the record with the largest REV not exceeding the target revision.
2. **ValidityAuditStrategy**: stores start revision and **end revision** (`REVEND` by default) to define validity intervals.

Illustration:

```text
Default:
  id=100, REV=1, status=DRAFT
  id=100, REV=9, status=PAID

Validity:
  id=100, REV=1, REVEND=9,    status=DRAFT
  id=100, REV=9, REVEND=NULL, status=PAID
```

`ValidityAuditStrategy` can help certain historical range queries and joins, yet increases the cost of updating audit rows when new versions arrive. It does not give non-audited targets history.

### 28.1. Choose Strategy Before Long-Term Rollout

Switching between Default and Validity after audit history already exists requires migrating/backfilling valid audit metadata. Do not just change:

```properties
org.hibernate.envers.audit_strategy=...
```

and expect Hibernate to convert millions of existing audit rows automatically.

### 28.2. Cost When Many Relationships Are Audited

A historical graph query may require:
- An audit query for the owner.
- Audit queries for to-one targets.
- Audit join/collection queries.
- Entity audit queries for children.
- Live table queries for non-audited targets.

Adding many audited associations can significantly increase storage, write amplification, and read latency. Design scope based on actual requirements.

## 29. Delete Revisions and `store_data_at_delete`

When an audited entity is deleted, Envers typically writes an audit row with `RevisionType.DEL`.

Under the common default configuration:

```properties
org.hibernate.envers.store_data_at_delete=false
```

attributes other than ID in the delete revision may not be fully stored in the DEL row itself. You can enable:

```properties
org.hibernate.envers.store_data_at_delete=true
```

to record entity values upon deletion per Envers configuration.

Consequences:

- Increases storage on delete events.
- Simplifies querying some data at the delete revision.
- Does not guarantee associated non-audited targets still exist.
- Does not automatically satisfy retention or privacy requirements.
- Does not turn Envers into an immutable forensic log if DBAs can alter audit tables.

### 29.1. Hard Delete and Historical Foreign Keys

An `Order_AUD` table may store `customer_id=42` even when the current `customers` table no longer has row #42. This is **normal for history**, because historical references should not require foreign key constraints into live tables.

Do not enforce FKs from every audit association to live targets without considering valid target deletion. For audited targets, their own history can still exist; for non-audited targets, use row-preservation/soft-delete/snapshot policies.

## 30. Using `withModifiedFlag` to Know Which Field Changed

An audited entity:

```java
@Audited(withModifiedFlag = true)
@Entity
public class PurchaseOrder {
    // ...
}
```

allows Envers to store modified flags for audited properties per supported configuration, typically as columns suffixed with `_MOD`.

Concept:

```text
Order_AUD:
  REV | customer_id | customer_MOD | status | status_MOD
   1  |      42     |     true     | DRAFT  |    true
   5  |      43     |     true     | DRAFT  |    false
   8  |      43     |     false    | PAID   |    true
```

Actual `_MOD` names and columns depend on naming strategy/config.

You can query:

```java
reader.createQuery()
    .forRevisionsOfEntity(PurchaseOrder.class, false, true)
    .add(AuditEntity.property("status").hasChanged())
    .getResultList();
```

### 30.1. Modified Flags Do Not Replace Historical Data

A flag indicates a property was considered changed at the corresponding revision, not storing an "oldValue/newValue" table for every field. To know before/after values, compare snapshots at appropriate revisions.

For collections, modified flags and `revision_on_collection_change` have specific semantics; test on the exact mapping if using flags to infer element additions/removals.

## 31. History Tables and Schema Migrations

Projects using Flyway/Liquibase should not let Hibernate `ddl-auto=update` create/alter audit tables in production without review.

A basic layout:

```text
purchase_orders
purchase_orders_AUD
order_lines
order_lines_AUD
customers
customers_AUD
product_categories
REVINFO
```

In practice there may also be:
- Audit join tables.
- Audit collection tables.
- Sequences/indexes/constraints for revision metadata.
- `REVEND`, `REVEND_TSTMP` for Validity strategy.
- Modified flag columns.
- Audit tables for secondary tables/embeddables.

### 31.1. Migrations Must Update Both Live and Audit Tables

If adding an audited field:

```java
@Column(name = "approved_by")
private String approvedBy;
```

the schema needs the new column in the entity table **and the matching audit structure** per Envers mapping.

If switching a field to `@NotAudited`, do not automatically drop old audit columns/history. Dropping historical data requires a reviewed migration/retention decision.

### 31.2. Generate Reference Schema from Envers to Inspect, Not Auto-Apply to Prod

You can generate a reference schema using Hibernate schema tooling on a separate test database to identify needed audit objects, then write/review corresponding Flyway migrations.

Do not switch `ddl-auto=validate` to `create-drop` on a database with real data. Generated schemas can change across Hibernate versions/naming strategies; snapshot/diff before upgrading.

## 32. Starting to Audit an Entity with Millions of Existing Rows

If `PurchaseOrder` was previously not audited and `@Audited` is added today, Envers **cannot retroactively reconstruct history from before today**.

Example:

```text
2019–2025: Order updated many times, unaudited
2026:      Envers enabled
2026+:     ORM-supported changes begin recording
```

You cannot deduce past customer reassignments, price changes, or deleted rows from the current table.

Options:

- Accept "audit starts at deployment date".
- Create a **baseline revision** representing current state at start time (needs careful design).
- Import data from another reliable historical source if one exists.
- Use existing domain event logs/CDC to backfill if data is complete.

Do not arbitrarily INSERT into audit tables/`REVINFO` without understanding revision numbers, composite keys, revision types, and audit strategy.

### 32.1. Can You Audit Owner First and Target Later?

If Order is audited from R1 yet Customer starts being audited at R10:

- The relation at R5 may contain a customer ID.
- Customer has no history before R10.
- Historical target resolution at R5 may fail or lack snapshots depending on semantics.

Do not assume adding `@Audited` later makes the entire earlier historical graph complete.

## 33. Changes Envers Does Not See

A bulk update:

```java
em.createQuery("""
    update PurchaseOrder o
    set o.status = :newStatus
    where o.status = :oldStatus
    """)
    .setParameter("newStatus", "PAID")
    .setParameter("oldStatus", "DRAFT")
    .executeUpdate();
```

can modify many rows directly via SQL without firing lifecycle events per entity.

**Envers does not fully record bulk JPQL/HQL/CriteriaUpdate/Delete/native SQL like normal managed entity changes.**

If every state must have history:
- Avoid bulk DML for audited data, or
- Write audit records manually via a designed mechanism, or
- Use database triggers/CDC, or
- Route all writes through a service layer with a controlled audit contract.

### 33.1. Lifecycle with Database Cascades

If the database uses `ON DELETE CASCADE`, deleting a parent can make the database delete child rows automatically. Hibernate Envers does not necessarily receive entity delete events for each child deleted by the database.

Do not rely on Hibernate's audit listeners to prove every DB-side cascade delete has complete child audit records.

## 34. Envers Is Versioning, Not Event Sourcing

Comparison:

| Aspect | Envers | Event Sourcing |
| --- | --- | --- |
| Fundamental unit | Entity snapshots/changes by revision | Domain events |
| Strongest question | What did the entity look like at revision R? | Which business actions occurred? |
| Transaction meaning | Revision tied to audited changes | Event append/stream semantics |
| Boundary | Audited entities/properties | Domain-defined events |
| Relation to non-audited target | Can point to current state | Depends on event payload and projections |
| Bulk/external writes | Not auto-covered | Also uncovered if bypassing event store |
| State reconstruction | Envers AuditReader | Replay events/projectors |
| Design requirements | ORM mapping and audit schema | Event schema, ordering, idempotency |

If the problem only needs reviewing entity state and change history through Hibernate, Envers is a good fit. If you need "who approved", "why did status change", "an action was requested then rejected", or "was an email sent", a separate domain event/audit log is needed.

## 35. Security Boundaries and Sensitive Data

Do not unconditionally `@Audited` every field.

Example:

```java
@Entity
@Audited
public class Account {

    @Id
    private Long id;

    private String displayName;

    @NotAudited
    private String passwordHash;

    @NotAudited
    private String passwordResetToken;
}
```

`@NotAudited` for password/reset token is a basic choice to avoid historizing secrets. Still, verify:
- Is the value embedded in another audited field/JSON payload?
- Do logs/CDC/backups retain that information?
- Do Envers audit tables from **before `@NotAudited` was added** still hold sensitive data?
- Do retention and data erasure policies apply to audit tables?
- Who is authorized to query AuditReader or view the audit schema directly?

### 35.1. Adding `@NotAudited` Does Not Delete Old History

If a `secret` field was previously audited, adding:

```java
@NotAudited
private String secret;
```

today only changes the future audit contract. Previously stored audit rows can still retain the secret. Addressing historical data requires a separate remediation/retention migration depending on legal and business requirements.

### 35.2. Checking Permissions When Viewing History

Someone not authorized to view the current Order is certainly not authorized to view the historical Order. AuditReader queries still need authorization and tenant scoping.

Never allow an API like:

```text
GET /orders/{id}/revisions/{revision}
```

to return data based solely on ID+revision while skipping permission checks. History may hold information edited out or hidden from the current UI for security reasons.

## 36. Multi-Tenancy and Revision Namespaces

Envers revision numbers typically relate to persistence unit/schema/database audit metadata. In multi-tenant systems:

- Tenants using separate databases/schemas may have separate `REVINFO` tables.
- Tenants sharing tables need proper audit row and query isolation per tenant model.
- A revision number **is not necessarily a global identifier** across multiple databases/persistence units.
- Do not build an API taking tenant A's revision to read tenant B's audit rows.
- Audit table partitioning, retention, and index design must account for tenant cardinality.

### 36.1. Non-Audited Targets Can Cause Cross-Tenant Leakage

A historical Order of tenant A points to `category_id=9`. If live Category has IDs colliding across tenants or a custom resolver forgets the tenant key, a `NOT_AUDITED` lookup may return the wrong tenant's data.

Do not assume Envers/association mapping handles all application-specific tenant isolation. Real tests must include two tenants with colliding logical IDs if the model permits them.

## 37. History May Not Be Consistent Across Multiple Databases

If PurchaseOrder in DB A is audited, yet ProductCatalog in DB B is not audited, `Order.category` may only be joined/resolved by the application via a service call rather than a JPA association in one persistence unit.

Even if both sources have history, "R10" in DB A is not equivalent to "R10" in DB B.

If a **cross-service consistent snapshot** is required, you need:
- Temporal versioning/correlatable version IDs.
- Event/transaction ordering metadata.
- Immutable snapshots per aggregate/business document.
- An explicit distributed consistency model.
- Do not assume AuditReader solves distributed consistency.

## 38. Performance and Audit Table Size

A system with 10 million Orders, 5 Lines/Order, and frequent updates can produce many audit rows over time.

Costs include:
- Additional INSERTs into audit tables when audited state changes.
- Revision entity rows.
- Indexes and storage for revision-based queries.
- Audit join tables/collection histories.
- SQL when resolving historical graphs.
- VACUUM/archival/partitioning/retention.
- L2 cache/query-cache interactions.

### 38.1. Do Not Audit Huge Collections by Default

If an entity has a collection with hundreds of thousands of members changing frequently, membership auditing may cost more than the value it brings.

Ask:
- Do we need exact membership at every revision?
- Do we need every member's contents at each revision?
- Could we store business events or a smaller summary snapshot?
- How long is retention required?
- Does AuditQuery mostly read 1 entity or bulk reports?
- Should older revisions be archived?

### 38.2. History Queries Need Indexes Too

Appropriate indexes typically involve columns such as:
- Entity identifier.
- `REV`.
- `REVEND` with Validity strategy.
- FK/join keys of audit association tables.

Exact index/DDL configuration depends on the generated audit schema and DB query plan. Do not copy indexes blindly; measure `EXPLAIN` on realistic data.

## 39. Integration Tests: How Should Boundaries Be Tested?

A valuable test suite must have **at least two independent transactions**, one updating the current target and one querying historical revisions.

Suggested fixture:

```text
R1: Create Customer#42 ("An")
R2: Create ProductCategory#9 ("Electronics") [not audited]
R3: Create Order#100 with Customer#42, Category#9
R4: Customer#42 rename -> "An Nguyen"
R5: ProductCategory#9 rename -> "Digital Devices"
R6: Order#100 change status
R7: Add Line#1
R8: Add Line#2
R9: Remove Line#1 (orphanRemoval)
```

Note R2/R5 do not necessarily create **Envers revisions** because they only change non-audited Category. The R2/R5 labels here should be understood as **business timeline points**, not guaranteed to have matching revision numbers in `REVINFO`.

Actual tests should save `Number orderCreationRev`, `Number orderUpdateRev` via `reader.getRevisions(...)` **after transactions commit**, instead of hardcoding revision numbers 1, 2, 3.

### 39.1. Test Audited Owner + Audited Target

After Customer renames, read Order at the earlier creation revision:

```java
PurchaseOrder old =
    reader.find(PurchaseOrder.class, 100L, creationRevision);

assertEquals(
    "An",
    old.getCustomer().getDisplayName()
);
```

Preconditions: Customer was already audited, relation mapping is audited, audit schema is valid, context has no stale managed references, and test transactions/revisions are isolated.

### 39.2. Test Audited Owner + Non-Audited Target

After Category renames and commits:

```java
PurchaseOrder old =
    reader.find(PurchaseOrder.class, 100L, creationRevision);

assertEquals(
    "Digital Devices",
    old.getCategory().getDisplayName()
);
```

This behavior must be validated under `NOT_AUDITED` target mode: old Order + current Category.

If this test fails after an upgrade, check Hibernate version, category cache/L1, transaction isolation, and specifically the Hibernate 7.3 behavior change when the target is actually also audited.

### 39.3. Test `@NotAudited` Guarantees No History

Change `lastViewedAt` multiple times without modifying audited properties:

- Observe whether Envers creates any revision from that change under the chosen model/config.
- Read history and confirm the application **does not depend** on `lastViewedAt`'s historical value.
- Do not assert a specific default/null value unless it is a provider-supported contract.

### 39.4. Test Membership Across Collection Revisions

Execute:
1. Create Order with Line#1, commit.
2. Add Line#2, commit.
3. Remove Line#1 with orphanRemoval, commit.
4. Read Order as-of the three revisions where changes occurred.
5. Assert line ID sets equal `{1}`, `{1,2}`, `{2}` respectively.
6. Assert Line#1's state at the revision before deletion is still retrieved per supported semantics.

If the owning side was not updated, the test may expose a bug in the helper method before even reaching Envers.

## 40. Integration Test: Deleting a Non-Audited Target

Flow:

1. Create audited Order pointing to non-audited Category#9.
2. Commit, capture Order's creation revision.
3. Delete Category#9 via an allowed process (if live FKs do not block it).
4. Open a new EntityManager, read historical Order.
5. Access `old.getCategory()`.
6. Check behavior per `targetNotFoundAction`/`@NotFound`/provider version.

This test is crucial because:
- Live schema FKs may block deleting Category#9 if Order still points to it.
- To hard-delete Category, business logic usually detaches current Order relations or uses soft delete.
- The audit row still holds the historical category ID.
- Accessing the historical target may throw an exception or return null per policy.

Do not design tests by disabling FK constraints and concluding production workflows can legally delete targets.

### 40.1. Test Rollback Leaves No Committed History

Create Order and flush then roll back:

```java
tx.begin();
em.persist(order);
em.flush();
tx.rollback();
```

Then in another EntityManager, check:
- Live Order row does not exist.
- Audit rows for the rolled-back transaction were not committed either.
- Revision IDs may have gaps depending on generator/DB; do not assert contiguous revision numbers.

**`flush()` is not `commit()`** for both entity data and audit data.

## 41. Testcontainers and Audit Schema Migrations

A project using PostgreSQL in production should test Hibernate + Envers against PostgreSQL in Testcontainers rather than H2 alone.

Integration suite plan:

```text
Start PostgreSQL container
      |
      v
Apply Flyway/Liquibase migrations:
  main entity tables
  _AUD tables
  REVINFO
  audit join tables
      |
      v
Bootstrap Hibernate (ddl-auto=validate)
      |
      v
Write through EntityManager
      |
      v
Commit + open new EntityManager
      |
      v
AuditReader historical reads
      |
      v
Assertions for owner, target, membership,
missing target, delete, rollback
```

Tests must use the exact production audit strategy/naming/versions. When switching from Default to ValidityAuditStrategy, or changing target audit mode, test migrations/existing data rather than only fresh databases.

### 41.1. Do Not Reuse the Same Persistence Context for All Steps

When testing a current target changing while a historical owner uses a non-audited relation, an EntityManager holding the pre-change Category in L1 can make assertions wrong or confusing.

Use a fresh transaction/context for each step, clear/close lifecycle properly, and inspect cache/config when verifying current-target semantics.

## 42. Troubleshooting: When Relationship History Does Not Match Expectations

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Envers bootstrap error due to non-audited relation target | Audited relation defaults to requiring audited target | Consider `targetAuditMode=NOT_AUDITED` or audit target |
| Historical Order shows new Category name | Target resolved from live table | This is `NOT_AUDITED` semantics; snapshot/audit if old name needed |
| Historical relation suddenly returns current target after Hibernate upgrade | Hibernate 7.3 fixed `NOT_AUDITED` behavior on audited targets | Review migration guide and adjust expectations/tests |
| `EntityNotFoundException` when opening old relation | Current non-audited target was deleted | Soft-delete, snapshot, or intentional missing-target policy |
| `@NotFound(IGNORE)` emits extra queries | To-one association triggers eager checking | Measure N+1, redesign missing target handling |
| `@NotAudited` loses FK history | Excluded property from auditing | Use audited relation if history is needed |
| Added child yet history unchanged | Did not update owning-side FK | Helper syncing both sides, test SQL |
| OneToMany `@JoinColumn` gives wrong membership history | Needs audit join table in that mapping | Check `@AuditJoinTable` and schema |
| ManyToMany misses members when reading old R | Audit join table/schema/mapping mismatch | Test add/remove/roles/migrations |
| Customer renamed yet Order has no new revision | Target changed, owner unchanged | Use as-of global revision; do not require owner revision |
| Bulk UPDATE has no audit history | Bypassed entity listeners | Avoid bulk or add another audit layer |
| DB cascade deletes child with no DEL audit | Database-side work bypassed entity events | Triggers/CDC or ORM-controlled deletion |
| AuditQuery historical graph too slow | Subqueries/joins/N+1/audit growth | Indexes, Validity strategy, DTO queries |
| `@NotAudited` did not remove old secrets | Only affects future auditing | Data retention/remediation on audit table |
| Envers revisions have gaps | ID generator/rollback/concurrency | Do not require contiguous revision numbers |
| Historical entity used to UPDATE | Confused snapshot with current managed entity | Use `em.find()` current and domain commands |
| Tenant A sees tenant B's history | Missing scope/authorization | RLS/security/query scoping and tests |
| Audit tables missing new columns | Migration only updated live schema | Migrate audit schema and validate |
| Missing target appears only in production | Hard-deleted data/constraints differ from tests | Test real DB + retention policy |
| `AuditReader` accepts R without exact audit row | `find` reads version effective as-of R | Understand revision semantics |
| Audit row FK points to no-longer-live entity | History retains reference, live lifecycle differs | Do not blindly enforce FKs from audit to live |

## 43. Audit Boundary Design Checklist

Before adding an association to an audited model, answer:

1. **Why is history needed?** Investigation, invoicing, state restore, compliance, or just debugging?
2. **Need the relationship ID or target's historical attributes?** Two different requirements.
3. **Is owner audited? Is target audited?**
4. **Does the association need auditing or is it a technical `@NotAudited` field?**
5. **If target is not audited, is seeing the current target acceptable?**
6. **If target is audited yet current semantics are desired, does your Hibernate version respect `NOT_AUDITED`?**
7. **Can the target be hard-deleted?** If yes, how does history resolve?
8. **Does financial/legal data need immutable snapshots?**
9. **Is collection membership business history?**
10. **Is the JPA association's owning side updated properly?**
11. **Are there `@OneToMany@JoinColumn` or fake bidirectional mappings needing special audit tables?**
12. **Do any bulk/native/JDBC write paths bypass Envers?**
13. **Do database cascades/triggers affect entity history?**
14. **Need to observe every intermediate state, not just transaction revisions?**
15. **Are there retention/PII erasure requirements for audit tables?**
16. **Is the audit schema in migrations and CI tests?**
17. **Can historical queries run at large data volumes?**
18. **Are there multi-tenancy/cross-service consistency issues?**
19. **When upgrading Hibernate, are there regression tests for relation target mode?**
20. **Who is authorized to read history, and could logs/exports accidentally leak old data?**

A good audit boundary is one **chosen for business requirements**, not from slapping `@Audited` everywhere and hoping every relation preserves accurate history automatically.

## 44. Case-Study Exercises

### Exercise 1 — Distinguishing Two Annotations

An audited `Order` points to non-audited `Category`. Compare:

```java
@NotAudited
private Category category;
```

and:

```java
@Audited(targetAuditMode = RelationTargetAuditMode.NOT_AUDITED)
private Category category;
```

**Answer:** The first excludes the relationship from the audit contract. The second audits the reference yet resolves the current Category.

### Exercise 2 — Label Changed

Order at R1 pointed to Category#9 when its name was `"Electronics"`. Category is not audited, now named `"Digital Devices"`. Reading Order R1 yields which name?

**Answer:** With `NOT_AUDITED` target mode and live Category still existing, the current name `"Digital Devices"`.

### Exercise 3 — Price at Time of Sale

OrderLine points to non-audited ProductCatalog whose catalog prices change daily. Is using historical ProductCatalog's current price to print old invoices right?

**Answer:** No. Store `unitPrice` and finalized invoice data as audited/immutable snapshots.

### Exercise 4 — Target Entity Also Audited

Order.Customer and Customer are both audited, yet the relation has `NOT_AUDITED`. Why could upgrading to Hibernate 7.3 change the output?

**Answer:** Hibernate 7.3 fixed ignoring this setting when the target is also audited; from then on it queries the current target instead of history.

### Exercise 5 — Deleted Target

Historical Order has `category_id=9`; live Category#9 was deleted. What errors might occur?

**Answer:** Historical target lookup fails to find it, potentially throwing an exception or returning null per policy/version. Preserve reference data, use snapshots, or set an intentional missing-target strategy.

### Exercise 6 — `@NotAudited` Field

Changing `lastViewedAt` 100 times without modifying audited properties. Should that be treated as 100 business revisions?

**Answer:** No. That field is excluded from auditing; do not use Envers to track it.

### Exercise 7 — Inverse Collection

You call `order.getLines().add(line)` without `line.setOrder(order)`. Is membership history guaranteed accurate?

**Answer:** No. The owning-side FK was not properly updated; you need a relationship-syncing helper before even considering Envers.

### Exercise 8 — `@AuditJoinTable`

Why might Envers need an extra audit join table for `@OneToMany + @JoinColumn`?

**Answer:** To accurately store membership history when the JPA relation lacks a live join table and membership cannot be inferred from child audit state across all mappings.

### Exercise 9 — `@AuditMappedBy`

Should `@AuditMappedBy` be placed on every bidirectional `@OneToMany(mappedBy=...)`?

**Answer:** No. It is an experimental annotation for specific fake bidirectional mappings, not a replacement for standard `mappedBy`.

### Exercise 10 — Owner Unchanged Yet Target Changed

Customer renames at R7, Order unchanged since R5. Does `getRevisions(Order.class,id)` have to include R7?

**Answer:** Not necessarily. Owner revisions and global as-of graph snapshots are two distinct concepts.

### Exercise 11 — Bulk SQL

A job uses JPQL bulk UPDATE to change 10,000 Order statuses. Does Envers automatically record 10,000 audited updates?

**Answer:** No. Bulk DML bypasses per-entity lifecycle callbacks; an alternative audit path is required if full history is mandated.

### Exercise 12 — ON DELETE CASCADE

Deleting a parent via native DELETE causes the database to cascade-delete children. Is Envers guaranteed to save DEL history for every child?

**Answer:** No. Database-side cascades do not emit per-child Hibernate entity events.

### Exercise 13 — `store_data_at_delete`

Does enabling `org.hibernate.envers.store_data_at_delete=true` make historical non-audited ProductCategory appear?

**Answer:** No. The setting relates to audited entity data at its delete revision; it creates no history for non-audited targets.

### Exercise 14 — Switching to Validity

A system already has millions of audit rows under Default strategy. Does changing the property to Validity automatically convert all history?

**Answer:** No. Appropriate audit metadata migration/backfill and historical query testing are required.

### Exercise 15 — Security

Previously a password reset token was audited; now `@NotAudited` is added. Does the old token remain in the audit DB?

**Answer:** Potentially yes. Separate retention/remediation is needed; the new annotation does not erase old history.

### Exercise 16 — Late Audit Adoption

Order has transaction history since 2020, yet Envers was only enabled in 2026. Can 2020 customer assignment history be reconstructed automatically?

**Answer:** No, unless an independent historical source exists. You can only baseline current state or import from a reliable legacy source.

### Exercise 17 — Transaction Rollback

`em.persist(order); em.flush(); tx.rollback();`. Does Envers have a committed audit row?

**Answer:** No, if audit writes and entity writes share the same DB transaction and roll back cleanly.

### Exercise 18 — One Revision, Multiple Entities

One transaction modifies Order and Customer. Must there be two separate revision numbers?

**Answer:** Usually they can share one revision because Envers records audited changes per transaction, not per entity.

### Exercise 19 — Finding Orders of an Old Customer

Want to query historical Orders with `customer_id=42`. Can `AuditEntity.relatedId("customer").eq(42L)` be used?

**Answer:** This is how Envers supports filtering by association identifier in suitable mappings; verify with the query API/version and choose proper revision conditions.

### Exercise 20 — L2 Cache

Historical Order points to non-audited Category, yet the current EntityManager holds an older Category in L1. Could it show the old label even though the DB was updated?

**Answer:** Yes. Current-target semantics do not bypass L1 cache/transaction isolation; use fresh contexts and appropriate caching policies when testing.

## 45. Official References

- [Hibernate Envers — Official Overview](https://hibernate.org/orm/envers/): revision model, historical entity/association snapshots, module dependency, and overview.
- [Hibernate ORM 7.1 User Guide — Envers](https://docs.hibernate.org/orm/7.1/userguide/html_single/#envers): basics, relation auditing, audit strategies, AuditReader, mapping exceptions, collection changes, and configuration.
- [Hibernate ORM 7.3 Migration Guide — NOT_AUDITED target mode](https://docs.hibernate.org/orm/7.3/migration-guide/): important change when an association target is actually also audited.
- [Hibernate ORM 7.1 Javadocs — `Audited`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/envers/Audited.html): entity/property auditing, target audit mode, target missing action, and modified flags.
- [Hibernate ORM 7.1 Javadocs — `NotAudited`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/envers/NotAudited.html): excluding properties from audit.
- [Hibernate ORM 7.1 Javadocs — `RelationTargetAuditMode`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/envers/RelationTargetAuditMode.html): audited/non-audited target semantics.
- [Hibernate ORM 7.1 Javadocs — `AuditJoinTable`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/envers/AuditJoinTable.html): configuring historical join tables.
- [Hibernate ORM 7.1 Javadocs — `AuditMappedBy`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/envers/AuditMappedBy.html): fake bidirectional relation; experimental.
- [Hibernate ORM 7.1 Javadocs — `AuditOverride`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/envers/AuditOverride.html): changing audit behavior of inherited/embedded properties.
- [Hibernate ORM 7.1 Javadocs — `AuditReader`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/envers/AuditReader.html): `find`, `getRevisions`, and metadata.
- [Hibernate ORM 7.1 Javadocs — `AuditEntity`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/envers/query/AuditEntity.html): querying historical attributes/relation identifiers.
- [Hibernate ORM 7.1 Javadocs — `EnversSettings`](https://docs.hibernate.org/orm/7.1/javadocs/org/hibernate/envers/configuration/EnversSettings.html): audit strategy, collection changes, modified flags, and delete behavior.
- [Hibernate ORM User Guide — Hibernate associations](https://docs.hibernate.org/orm/7.1/userguide/html_single/#associations): owning/inverse sides, collection mapping, join tables.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): entity lifecycle, relationship mapping, cascade, transaction semantics.

**Version note:** Envers is Hibernate-specific; `@AuditMappedBy` is experimental; `@Audited(targetNotFoundAction=...)` and relation target behavior change across versions. In particular, read the migration guide when upgrading from Hibernate 6/7.2 to 7.3+, because an audited target with `NOT_AUDITED` may switch from historical resolution to current resolution. Examples use modern JPA/Hibernate mappings and must be verified against your project's exact Hibernate, DBMS, migrations, and caching configuration.

## Conclusion

The audit boundary determines what a historical record **can reconstruct**. `@Audited` records entity/property history; `@NotAudited` excludes a property from auditing; `@Audited(targetAuditMode=NOT_AUDITED)` keeps reference history yet **reads the target entity in its current state**, without creating history for the target. Thus, an "Order at revision R" can be a mix of historical Order/Customer and current ProductCategory.

For collections, you must understand JPA owning sides, membership history, audit join tables, and special mappings like `@AuditJoinTable`/`@AuditMappedBy`. For financial, legal, or point-in-time-accurate data, truly audit the target or store immutable snapshots of critical values rather than relying on current reference data.

Finally, Envers does not automatically cover bulk/native SQL, database cascades, external writers, or every intermediate state within a transaction. Clearly design the audit boundary, protect history by tenant/permission, manage migrations/retention, and write integration tests spanning multiple revisions/transactions to verify **both the relationship and the target entity's state** before trusting historical graphs as a reliable data source.
