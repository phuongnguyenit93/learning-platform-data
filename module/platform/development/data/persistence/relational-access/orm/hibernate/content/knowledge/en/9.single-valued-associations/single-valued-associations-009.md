# Distinguishing the JPA owning side from the business lifecycle owner

In Hibernate/JPA, a relationship between two entities is typically described using `@ManyToOne`, `@OneToOne`, and sometimes the inverse side `@OneToMany` or `@OneToOne(mappedBy = "...")`. In documentation, you will encounter the term **owning side** (the side managing the association mapping). In domain design, you also encounter **aggregate root** or **lifecycle owner**. Both concepts talk about "ownership," yet they answer **two completely different questions**:

- **JPA owning side:** When a relationship changes, which side does Hibernate rely on to update the foreign key or association record in the database?
- **Business lifecycle owner:** Which object or aggregate decides when an object is created, modified, transferred, or deleted according to system rules?

An entity can be the **side managing the foreign key** while having **no authority over the lifecycle** of the entity it references. Conversely, an aggregate root can manage the entire lifecycle of its child entities even though it is the **inverse side** (`mappedBy`) in the JPA relationship.

This lesson focuses on single-valued associations such as `@ManyToOne` and `@OneToOne`, while using bidirectional examples to clarify how those two concepts stay separate.

## 1. Three types of "ownership" easily confused

| Concept | Question to answer | Determined by | Example |
| --- | --- | --- | --- |
| **JPA owning side** | Who defines the relationship mapping so Hibernate writes link changes? | `@JoinColumn`, `mappedBy`, `@JoinTable`, and association type | `OrderLine.order` holds the `order_id` column mapping |
| **Business lifecycle owner** | Who is allowed to create, edit, cancel objects and protect business invariants? | Domain rules, aggregate boundaries, application services | `Order` decides adding/removing `OrderLine` |
| **Database foreign key owner** | Which table physically holds the FK, unique constraint, or join table? | SQL schema design | The `order_lines` table holds `order_id` referencing `orders.id` |

In a typical bidirectional `@ManyToOne` relationship, the JPA owning side sits on the entity with the `@ManyToOne` property. Yet the aggregate root may sit on the `@OneToMany(mappedBy = ...)` side. This divergence **is not a design flaw**.

Also distinguish "lifecycle owner" from "user access permissions" or "which service calls a repository." A use case may check user permissions and coordinate multiple aggregates, yet the rule **child entities may only be created/deleted through the aggregate root** remains a domain decision independent of Hibernate APIs.

## 2. What is the JPA owning side?

In a **bidirectional** relationship, both entities can hold Java references to each other. JPA needs one side as the mapping authority so it does not treat the two properties as two separate links.

Example of an order with many order lines:

~~~java
@Entity
public class Order {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}
~~~

~~~java
@Entity
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private Order order;
}
~~~

In this mapping:

- `OrderLine.order` is the **owning side** of the relationship: there Hibernate sees how the `order_id` FK is mapped.
- `Order.lines` is the **inverse side**: `mappedBy = "order"` references the **Java property name** `order` in `OrderLine`, not the column name `order_id`.
- Both fields describe **the same single link**, viewed from two different Java directions.

~~~mermaid
flowchart LR
    O["Order<br/>lines @OneToMany(mappedBy='order')<br/>JPA inverse side"] <-->|"bidirectional Java reference"| L["OrderLine<br/>order @ManyToOne<br/>JPA owning side"]
    L -->|"FK order_id"| D[("order_lines.order_id<br/>→ orders.id")]
~~~

The SQL schema can be:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id) REFERENCES orders(id)
);
~~~

There is no column named `lines` in the `orders` table just because `Order` has a `lines` collection. With this mapping, the link is represented by an FK in `order_lines`.

### 2.1. Changing the inverse side alone is not enough

Suppose:

~~~java
Order order = em.find(Order.class, orderId);
OrderLine line = em.find(OrderLine.class, lineId);

// Modifying only the inverse collection.
order.getLines().add(line);
~~~

This mutates an in-memory collection, yet **does not specify updating the FK via the owning side** `line.order`. Do not rely on the snippet above to make `order_lines.order_id` update as expected.

Conversely:

~~~java
line.setOrder(order);
~~~

acts on the owning side. If `line` is managed and the change is valid, Hibernate has the basis to update the link on flush. Still, the `order.lines` collection in the same object graph may **not immediately reflect** the new link if you do not synchronize it yourself.

Therefore, in bidirectional relationships, the practical rule is **synchronize both sides in memory**, while Hibernate relies on the owning side to persist the link.

### 2.2. Owning side does not mean "owning" the referenced object

`OrderLine.order` owns the FK; that does not mean an `OrderLine` has the right to delete `Order` or decide the order's payment status.

Similarly, if `Invoice.customer` is `@ManyToOne`, `Invoice` holds the `customer_id` FK; that by no means grants an invoice the right to delete a customer when the invoice is deleted.

Owning side is a **persistence mapping** term, not evidence of **business ownership**.

## 3. What is a domain lifecycle owner?

In domain design, an object can be responsible for protecting rules such as:

- An order cannot add order lines after payment.
- Every order line's quantity must be greater than 0.
- An order line belongs to exactly one order; it cannot arbitrarily move to another order.
- Deleting an order means deleting the order lines that compose it.
- A customer continues to exist even if an invoice referencing them is deleted.

If `Order` is chosen as the **aggregate root**, the application typically operates through:

~~~java
order.addLine(productId, quantity, unitPrice);
order.removeLine(lineId);
order.confirm();
~~~

These methods validate state and business invariants. External code avoids directly creating an `OrderLine` with a different FK or deleting an `OrderLine` outside `Order`.

That remains true even though `Order` carries `mappedBy` while `OrderLine` holds the FK.

### 3.1. The aggregate root governs behavior, not annotation names

No standard JPA annotation declares "this is an aggregate root" and automatically enforces all domain invariants. Defining aggregate boundaries is a design decision driven by business rules and transactional consistency.

JPA `@Entity` merely says a class has identity and persistent state. `@ManyToOne`, `@OneToOne`, and `@OneToMany` describe association mappings. They do not dictate which entity is the business root.

### 3.2. Distinguishing "contains" from "references"

Unidirectional or bidirectional relationships in Java do not necessarily imply lifecycle dependency:

- `Order` **contains** `OrderLine` as part of the order: usually a lifecycle dependency.
- `Invoice` **references** `Customer`: both can be independent aggregate roots.
- `Employee` references `Department`: deleting an employee does not delete the department.
- `Account` has a dependent `AccountSettings`: settings can be created/deleted alongside the account, depending on business rules.

To identify the lifecycle owner, ask: "If entity A disappears, does entity B still have independent meaning and identity?" The answer depends on the domain, not on which table holds the FK column.

## 4. Complete example: Order owns the lifecycle, OrderLine owns the FK

This is the classic illustration where the two concepts of "owner" **sit on opposite sides**.

### 4.1. Order entity: aggregate root, JPA inverse side

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Entity
@Table(name = "orders")
public class Order {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status = OrderStatus.DRAFT;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected Order() {}

    public Long getId() {
        return id;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(Long productId, int quantity,
                        BigDecimal unitPrice) {
        requireDraft();

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than 0");
        }
        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Invalid unit price");
        }

        OrderLine line = new OrderLine(productId, quantity, unitPrice);
        lines.add(line);
        line.attachTo(this); // Update the JPA owning side.
    }

    public void removeLine(Long lineId) {
        requireDraft();

        OrderLine target = lines.stream()
            .filter(item -> item.getId() != null
                && item.getId().equals(lineId))
            .findFirst()
            .orElseThrow(() ->
                new IllegalArgumentException("Order line not found"));

        lines.remove(target); // orphanRemoval handles deleting the child entity.
        target.attachTo(null); // Keep both sides consistent in RAM.
    }

    public void confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("Order is empty");
        }
        status = OrderStatus.CONFIRMED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Order lines can only be edited when status is DRAFT");
        }
    }
}
~~~

`OrderStatus` is a business enum with `DRAFT` and `CONFIRMED` values. The code intentionally places line-modification methods on `Order` so the root controls the rules; this is a design example and omits full pricing, tax, and inventory checks of a commercial system.

### 4.2. OrderLine entity: JPA owning side, yet does not govern lifecycle

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private Order order;

    @Column(name = "product_id", nullable = false)
    private Long productId;

    @Column(nullable = false)
    private int quantity;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    OrderLine(Long productId, int quantity, BigDecimal unitPrice) {
        this.productId = productId;
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    public Long getId() {
        return id;
    }

    public Long getProductId() {
        return productId;
    }

    public int getQuantity() {
        return quantity;
    }

    void attachTo(Order owner) {
        this.order = owner;
    }
}
~~~

Here:

- `@ManyToOne` and `@JoinColumn(name = "order_id")` identify the **JPA owning side**.
- `Order.addLine()`, `Order.removeLine()`, and `Order.confirm()` govern **business lifecycle and behavior**.
- `attachTo()` has package-private visibility, reducing the risk of code outside the aggregate altering the FK via a public setter.
- `cascade = CascadeType.ALL` and `orphanRemoval = true` on the collection reflect the dependent lifecycle of order lines; **they do not turn the `Order.lines` collection into the owning side of the FK**.
- `optional = false` and `nullable = false` express the intent that every order line must have an order, though real migrations/constraints in the database are still required to protect data outside the ORM.

### 4.3. Creating an order and order lines

Example with a service-managed transaction:

~~~java
@Transactional
public Long createDraftOrder() {
    Order order = new Order();
    order.addLine(10L, 2, new BigDecimal("120000.00"));
    order.addLine(20L, 1, new BigDecimal("90000.00"));

    entityManager.persist(order);
    return order.getId();
}
~~~

Thanks to `cascade = ALL` on `Order.lines`, Hibernate can persist the new order lines when persisting the root. At write time, `OrderLine.order` already points to `Order`, so Hibernate has the information to set `order_id`.

Declaring cascade on the `mappedBy` side is **valid**: cascade controls propagating entity management operations, while the owning side controls the link value to write. They are two separate mechanisms.

### 4.4. Removing an order line

When `Order` is loaded inside a transaction:

~~~java
Order order = entityManager.find(Order.class, orderId);
order.removeLine(lineId);
~~~

With `orphanRemoval = true`, an existing order line removed from the dependent collection is deleted by Hibernate under orphan removal semantics when state synchronizes. You do not need to manually call `entityManager.remove(line)` for this use case.

Points to remember:

- Once you decide order lines depend in lifecycle on an order, **do not arbitrarily move the same `OrderLine` to another `Order`**. Orphan removal matches the semantics of deleting a child when detached from its parent; if business logic allows moving children between parents, reconsider this choice.
- `attachTo(null)` synchronizes the in-memory object graph; deletion happens via orphan removal, not as an intent to keep the line existing with a null FK.
- Hibernate may schedule the SQL DELETE at flush time. Exact SQL order depends on the engine and entity state.
- If order lines are referenced by other tables, design FKs and lifecycle rules appropriately; orphan removal does not resolve those on the domain's behalf.

## 5. Why cascade does not determine the owning side

`CascadeType` specifies which JPA lifecycle operations propagate across an association. For example:

| Cascade | Basic meaning |
| --- | --- |
| `PERSIST` | When persisting the source entity, persist the target entity along the link |
| `MERGE` | Propagate merge operations to the target entity |
| `REMOVE` | Propagate remove operations to the target entity |
| `REFRESH` | Propagate refresh |
| `DETACH` | Propagate detach |
| `ALL` | Includes all cascade types above |

An inverse-side collection can declare:

~~~java
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
private List<OrderLine> lines;
~~~

Hibernate still treats `OrderLine.order` as the owning side of the FK. Cascade does not alter that role.

### 5.1. Do not cascade REMOVE from a child to an independent root

The following configuration is usually very dangerous:

~~~java
@ManyToOne(cascade = CascadeType.REMOVE)
private Customer customer;
~~~

If you delete an invoice or order referencing `Customer`, cascade remove can propagate to the customer even while that customer is still used by many other transactions. This is almost never the desired lifecycle for a "reference to another aggregate" relationship.

Similarly, `CascadeType.ALL` on `@ManyToOne` can unintentionally propagate inappropriate operations. Only declare cascade based on genuine lifecycle semantics, not merely to save a few repository calls.

### 5.2. Cascade and orphanRemoval are different

Two annotations easily conflated:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

- `CascadeType.REMOVE`: when **deleting the parent**, the remove operation can propagate down to related children.
- `orphanRemoval = true`: when **a child is detached from an owning relationship** in a child collection or suitable one-to-one, the child can be deleted even while the parent still exists.

Not every collection should use orphan removal. If a child entity has an independent identity, lifecycle, or is shared, removing it from a collection must not implicitly mean deleting it from the database.

## 6. @ManyToOne: the FK owner is usually the referencing entity, while the business owner may differ

In JPA, `@ManyToOne` is a single-valued association from the current entity to a target entity. The `@ManyToOne` property typically holds the FK mapping; it is the owning side of this link.

Yet a ManyToOne relationship falls into at least two business categories:

| Relationship | JPA owning side | Who governs the lifecycle of the target entity? |
| --- | --- | --- |
| `OrderLine.order` | `OrderLine` | `Order` is the root managing lines, while lines do not manage the order's lifecycle |
| `Invoice.customer` | `Invoice` | `Customer` is normally independent, not created/deleted by invoices |
| `Employee.department` | `Employee` | `Department` is normally independent |
| `Ticket.assignee` | `Ticket` | `User` is managed by user management, independent of tickets |
| `Address.country` | `Address` | `Country`/reference catalog is independently referenced data |

Looking at `@ManyToOne` alone only tells you about **reference direction and mapping**; it is insufficient to decide whether to cascade remove, who may be updated, or which entity is the aggregate root.

### 6.1. Case of referencing an independent aggregate

Suppose:

~~~java
@Entity
public class Invoice {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;
}
~~~

In this model, `Invoice` holds the `customer_id` FK. Yet `Customer` remains intact when an invoice is deleted. Normally **do not declare `CascadeType.REMOVE` from Invoice to Customer**; the service only fetches a reference to an existing customer while checking business rules.

If two aggregates must coordinate in a workflow, an application service can orchestrate them; orchestration does not turn Invoice's foreign key into lifecycle control over Customer.

## 7. @OneToOne: the side holding the FK is not necessarily the lifecycle owner

In a one-to-one relationship, one side typically holds a UNIQUE-constrained FK, while the other side may declare `mappedBy`.

For example, an account has exactly one set of settings dependent on the account.

### 7.1. Account is the business root; AccountSettings holds the FK

~~~java
@Entity
@Table(name = "accounts")
public class Account {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(
        mappedBy = "account",
        cascade = CascadeType.ALL,
        orphanRemoval = true,
        fetch = FetchType.LAZY
    )
    private AccountSettings settings;

    protected Account() {}

    public void initializeSettings(String locale) {
        if (settings != null) {
            throw new IllegalStateException("Settings already exist");
        }

        AccountSettings next = new AccountSettings(locale);
        next.attachTo(this);
        this.settings = next;
    }

    public void changeLocale(String locale) {
        if (settings == null) {
            throw new IllegalStateException("Settings not initialized");
        }
        settings.changeLocale(locale);
    }

    public void removeSettings() {
        AccountSettings old = this.settings;
        this.settings = null;
        if (old != null) {
            old.attachTo(null);
        }
    }
}
~~~

~~~java
@Entity
@Table(
    name = "account_settings",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_settings_account",
        columnNames = "account_id"
    )
)
public class AccountSettings {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "account_id",
        nullable = false,
        unique = true
    )
    private Account account;

    @Column(nullable = false, length = 15)
    private String locale;

    protected AccountSettings() {}

    AccountSettings(String locale) {
        changeLocale(locale);
    }

    void attachTo(Account owner) {
        this.account = owner;
    }

    void changeLocale(String locale) {
        if (locale == null || locale.isBlank()) {
            throw new IllegalArgumentException("Invalid locale");
        }
        this.locale = locale;
    }
}
~~~

Here:

- `AccountSettings.account` is the JPA owning side, as it maps the `account_id` column.
- `Account.settings` is the JPA inverse side with `mappedBy = "account"`.
- `Account` is the business owner deciding creation, modification, and deletion of `AccountSettings`.
- `cascade` and `orphanRemoval` express lifecycle dependency from account down to settings.
- `account_id` needs UNIQUE so no two settings rows point to the same account. JPA annotations should be backed by actual migrations/constraints.

Database diagram:

~~~text
accounts
  id PK
     ^
     | account_settings.account_id (FK, UNIQUE, NOT NULL)
     |
account_settings
  id PK
  account_id
  locale
~~~

`UNIQUE` prevents *one account having multiple settings*, while `NOT NULL` prevents settings existing without pointing to an account. Neither constraint **automatically forces every account to have exactly one settings row**; if business rules require always having settings, enforce creation/validation rules in the domain and consider additional constraints if needed.

### 7.2. Placing the FK on the root side is also valid if the schema fits

Another design could place a `settings_id` column inside `accounts`:

~~~java
@Entity
class Account {

    @Id
    Long id;

    @OneToOne(fetch = FetchType.LAZY, cascade = CascadeType.ALL)
    @JoinColumn(name = "settings_id", unique = true)
    AccountSettings settings;
}
~~~

Then `Account` is both the **JPA owning side** and the **root managing the business lifecycle** if the domain is designed that way.

Thus, the relationship between the two types of "owner" is **independent**; there is no rule forcing them onto the same side or opposite sides.

### 7.3. @MapsId: dependent lifecycle and shared primary key

When settings do not require an independent identity, consider a **shared primary key** one-to-one:

~~~java
@Entity
class AccountSettings {

    @Id
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "id")
    private Account account;
}
~~~

Here `account_settings.id` is both the PK and references `accounts.id`. `@MapsId` links the child entity's identity to the parent entity. The side with `@JoinColumn` and `@MapsId` remains the FK-mapping side; business rules can still require all settings changes to go through `Account`.

Choosing a shared primary key is a schema/identity decision, not a prerequisite for identifying the aggregate root.

## 8. Synchronizing both Java sides and what happens on flush?

With a bidirectional mapping, an association has **one logical link** yet two Java references:

~~~text
order.lines.contains(line) == true
line.order == order
~~~

If those two expressions disagree, the object graph is inconsistent. This can cause:

- Business code reading from the collection to see missing or extra entities.
- Validation logic miscounting order lines.
- Hibernate updating the FK via the owning side differently from what the inverse collection led you to expect.
- Subsequent operations in the same persistence context to behave unpredictably.

Therefore, provide **centralized helper methods** managing both sides, typically on the aggregate root if the root owns the behavior.

~~~java
public void addLine(OrderLine line) {
    requireDraft();

    if (line == null) {
        throw new IllegalArgumentException("Order line is empty");
    }

    if (!lines.contains(line)) {
        lines.add(line);
    }

    line.attachTo(this);
}
~~~

This is a simple variant; production systems also check whether the line already belongs to another order and handle identity of new/saved entities. Do not use helpers to allow unconditionally moving child entities across aggregates.

**Do not expect `flush()` or `refresh()` to fix a Java object graph that is already semantically inconsistent.** Hibernate synchronizes persistent state from the mapping, while the domain should guarantee both references are consistent beforehand.

## 9. Deletion mechanisms: ORM cascade, orphan removal, and FK ON DELETE CASCADE

These three mechanisms serve different purposes:

| Mechanism | Where is it executed? | Typical scenario |
| --- | --- | --- |
| JPA `CascadeType.REMOVE` | Hibernate/JPA when calling remove and processing related entities | Deleting a root and propagating down to children per mapping |
| JPA `orphanRemoval = true` | Hibernate/JPA when a dependent entity is removed from an association | Removing a child from the root's collection |
| SQL `ON DELETE CASCADE` | Database when the parent row is deleted | DB automatically deletes rows holding referencing FKs |

SQL example:

~~~sql
ALTER TABLE order_lines
ADD CONSTRAINT fk_order_line_order
FOREIGN KEY (order_id)
REFERENCES orders(id)
ON DELETE CASCADE;
~~~

When a database has `ON DELETE CASCADE`, executing a delete on `orders` lets the DB delete related `order_lines` automatically. **This is a DB constraint**, not equivalent to Hibernate invoking `remove()` for every child entity or running Java lifecycle callbacks/cascades.

Keep in mind:

- Using native SQL or bulk JPQL to delete rows can **bypass entity lifecycles** and ORM callbacks/cascades.
- If relying on database cascade, an already loaded persistence context may need resynchronization.
- ORM cascade and DB cascade can coexist, yet you must understand how Hibernate handles them and avoid false assumptions about Java callbacks or domain events.
- Do not put `ON DELETE CASCADE` on an FK pointing to an independent aggregate if deleting the referenced aggregate must not delete referencing objects in the domain.

Deletion design must originate from **lifecycle rules**, and only then choose Hibernate/SQL mechanisms to implement it safely and efficiently.

## 10. Business lifecycle and transaction boundaries

An aggregate root is typically the **consistency boundary of a single transaction** in domain design. For example, confirming an order must simultaneously protect these conditions:

1. The order is in `DRAFT` status.
2. The order has at least one valid order line.
3. Total quantity and order value satisfy business rules.
4. The new status becomes `CONFIRMED`, and order lines can no longer be edited.

An application service can open a transaction and invoke a domain method:

~~~java
@Transactional
public void confirmOrder(Long orderId) {
    Order order = entityManager.find(Order.class, orderId);

    if (order == null) {
        throw new IllegalArgumentException("Order not found");
    }

    order.confirm();
}
~~~

Transactions and dirty checking persist the `status` change. `OrderLine.order` remains the FK owning side; it **does not dictate** authority to confirm the order.

When multiple requests update the same aggregate concurrently, optimistic locking can be used:

~~~java
@Version
private long version;
~~~

Placing a version on the root suits detecting concurrent modifications to the root itself. However, do not assume every child modification automatically increments the root's version in all mappings/providers. If invariants depend on both children and concurrent transactions, design appropriate locking/versioning or consistent queries for your actual setup.

### 10.1. Do not confuse an orchestrating service with the owning-side entity

A service may call repositories for multiple entities, a transaction manager coordinates connections, and Hibernate emits SQL. Those mechanisms belong to the application/persistence layers.

The aggregate root is where business rules are expressed and protected. The JPA owning side simply tells Hibernate "which property represents the link in the database." These are decisions at two different levels of abstraction.

## 11. Cases that clarify boundaries

### 11.1. Can a child move to another parent?

For instance, an employee transfers from department A to department B:

~~~java
employee.changeDepartment(newDepartment);
~~~

`Employee.department` is the JPA owning side, yet `Department` is normally an independent entity. Transferring departments must delete neither the employee nor the department. `orphanRemoval` on the department's employee collection does not fit that meaning.

Conversely, an `OrderLine` belonging to order A might not be permitted to move to order B: moving is effectively cancelling the line on A and creating a new line on B under new rules. In that case, orphan removal can fit.

### 11.2. Does a child have an independent identity?

If `Address` is an immutable shipping address captured on an Order at checkout, it may suit `@Embeddable` or a value object. If `Address` lives in a user's reusable address book, it can be an independent entity.

Decide on entity vs. value object and aggregate boundaries first, then choose `@OneToOne`, `@ManyToOne`, or `@Embedded`.

### 11.3. A single-valued association does not imply lifecycle ownership

`Ticket.assignee` is a `@ManyToOne` reference from a ticket to a user. The ticket holds the FK, yet the user exists independently. Never cascade remove from ticket to user.

### 11.4. Can two aggregates reference each other?

Yes, though consider reducing coupling and keeping transaction boundaries clean. Many DDD designs store only the ID of an external aggregate instead of a direct object reference. JPA can map entity references, yet doing so does not imply the two aggregates share a lifecycle or should cascade everything.

## 12. Interaction with queries and data loading

The owning side **does not dictate fetch strategy**. For a single-valued association:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

`FetchType.LAZY` is a deferred-loading hint, useful when `Customer` is not needed for every invoice. Monitor emitted SQL, N+1 issues, and persistence context scope.

With bidirectional one-to-one relationships, especially the `mappedBy` side, the provider may need an extra query to determine whether the related entity exists; `@OneToOne` lazy capability also depends on Hibernate version, mapping style, and bytecode enhancement. Do not claim "the owning side is always LAZY and the inverse side is always EAGER."

Optimizing queries via DTO projections, fetch joins, or entity graphs is a **data access** decision; it does not change FK ownership or the aggregate root.

### 12.1. Does querying a child directly break aggregate boundaries?

A repository might need to read `OrderLine` rows for reporting. **Reading** order lines via an independent query does not require allowing business code to **modify** them outside the root.

In domain design, you can separate read models/DTOs used for reporting from commands that mutate state. That protects invariants without forcing every read use case to load full aggregates.

## 13. Common mistakes

| Claim | Why is it inaccurate? | How to fix |
| --- | --- | --- |
| "`mappedBy` means this entity is not managed by Hibernate." | `mappedBy` only identifies the inverse side of a **relationship**; the entity itself is still persisted and dirty-checked | Separate entity lifecycle from association ownership |
| "Whichever side has `@JoinColumn` is the business parent." | Where the FK sits does not dictate the aggregate root | Decide based on invariants and lifecycle dependencies |
| "The root must be the JPA owning side." | In Order–OrderLine, the root can be the `mappedBy` side | Design relationships according to schema and domain separately |
| "`cascade = ALL` makes an entity the owning side." | Cascade only propagates entity operations | Owning side is still determined by `mappedBy`/join mapping |
| "Adding to the inverse collection alone updates the FK." | The FK is managed through the owning side | Use helper methods updating both sides |
| "Deleting a child should delete the parent too." | Holding an FK does not mean the child owns the parent | Do not cascade REMOVE from `@ManyToOne` to independent roots |
| "`orphanRemoval` is the same as `CascadeType.REMOVE`." | Orphan removal deletes children detached from an association; REMOVE propagates when the parent is deleted | Choose based on business behavior |
| "FK `ON DELETE CASCADE` triggers Hibernate callbacks." | The database deletes rows without executing the full Java entity lifecycle | Design DB cascade and business events separately |
| "If `@OneToOne`, the two entities always share a lifecycle." | One-to-one cardinality says nothing about identity or deletion authority | Inspect actual lifecycles |
| "Same transaction means one aggregate." | A single transaction may touch multiple aggregates when necessary | An aggregate is a business boundary; a transaction is a consistency mechanism |

## 14. Design workflow for a new relationship

When modeling two entities A and B, decide in two passes:

**Pass 1 — Business design**

1. Do A and B have independent identities?
2. Can B validly exist if A is deleted?
3. Can B be referenced by multiple distinct A instances?
4. Who is allowed to create, edit, transfer, or delete B?
5. Which invariants must be protected together atomically?
6. Should this be a child entity, a value object, or an independent aggregate?

**Pass 2 — Persistence design**

1. Cardinality: one-to-one or many-to-one?
2. Which table holds the FK? Are UNIQUE, NOT NULL, or a join table needed?
3. Which attribute is the owning side (`@JoinColumn`); if bidirectional, which attribute uses `mappedBy`?
4. Are `PERSIST`/`MERGE`/`REMOVE` cascades needed to match the lifecycle?
5. Does orphan removal match the true semantics?
6. How will both Java sides be synchronized via helper methods?
7. How will database constraints, transactions, versioning/locking, and migrations protect the data?
8. Which fetch strategies and read queries match each use case?

There is no need to force the answers from Pass 1 and Pass 2 to land on the same "owner" entity.

## 15. Applied exercises

### Exercise 1 — Order and OrderLine

Given the mapping:

~~~java
class Order {
    @OneToMany(mappedBy = "order",
               cascade = CascadeType.ALL,
               orphanRemoval = true)
    List<OrderLine> lines;
}

class OrderLine {
    @ManyToOne
    @JoinColumn(name = "order_id")
    Order order;
}
~~~

Identify: (a) the JPA owning side; (b) the lifecycle owner if lines exist only with an order; (c) why adding a line to the collection alone is insufficient; (d) the meaning of orphan removal.

### Exercise 2 — Invoice and Customer

An `Invoice` references `Customer` with `@ManyToOne` and `@JoinColumn(name = "customer_id")`. When deleting an Invoice, should `REMOVE` cascade to `Customer`? Why does the JPA owning side not answer this question?

### Exercise 3 — Account and Settings

An `Account` has a dependent `AccountSettings`; a `UNIQUE` FK `account_id` resides in `account_settings`. Propose where to place `@OneToOne`, `@JoinColumn`, `mappedBy`, and `cascade`/`orphanRemoval` so the `Account` root controls settings' lifecycle.

### Exercise 4 — Transferring employees between departments

Entity `Employee` has `@ManyToOne Department department`; `Department` has `@OneToMany(mappedBy = "department") List<Employee> employees`. An employee can transfer departments. Should `orphanRemoval = true` be set on the department's employee collection? Which Java references must be updated?

### Exercise 5 — Statement evaluation

Evaluate the following statements and explain:

1. "An entity on the `mappedBy` side cannot have `cascade = ALL`."
2. "If two entities have a `@OneToOne` link, the side holding the FK must delete the other side when deleted."
3. "When deleting a root via bulk JPQL, entity lifecycle callbacks and cascades always run just like `entityManager.remove(root)`."
4. "The root governs rules for adding children, yet a child can hold the FK and be the JPA owning side."

### Guided answers

- **Exercise 1:** The JPA owning side is `OrderLine.order`; the lifecycle owner is `Order`; helper methods must synchronize both the collection and the reference; orphan removal handles deleting children detached from the dependent relationship.
- **Exercise 2:** Do not cascade REMOVE to `Customer` if `Customer` is independent; FK ownership only determines mapping.
- **Exercise 3:** `AccountSettings.account` carries `@JoinColumn` and owns the FK; `Account.settings` uses `mappedBy = "account"`, with cascade/orphan removal placed from root to dependent.
- **Exercise 4:** Do not use orphan removal when the goal is transferring an employee between departments without deleting them; update `employee.department` and both the old and new department collections in memory.
- **Exercise 5:** (1) False, cascade is independent of the owning side; (2) False, depends on domain rules; (3) False, bulk operations do not apply entity lifecycles like removing individual objects; (4) True.

---

**Principle to remember:** **The JPA owning side manages persisting the link**, whereas **the aggregate root/lifecycle owner governs creation, modification, and deletion rules in business logic**. When designing `@ManyToOne` or `@OneToOne`, decide lifecycles from the domain, place FKs per appropriate schema design, synchronize both sides of bidirectional relationships, and use cascade/orphan removal only when they accurately reflect those rules.
