# Validating Relationships and Object Structures Before Saving in JPA

When persisting data with **Jakarta Persistence (JPA)**, an object rarely exists in isolation. It may reference other entities via `@ManyToOne`, hold child collections via `@OneToMany`, embed value objects via `@Embedded`, and carry business rules spanning the entire **object graph**.

For example, a command to create an order may look valid when inspecting individual fields: customer ID is non-null, quantity exceeds 0, price is nonnegative. Yet the object can still be **structurally invalid** if an order line points to a different order, two lines repeat the same product when policy forbids it, a product belongs to a different tenant, the customer does not exist, or an order is in `SUBMITTED` status with zero lines.

Therefore, pre-save validation cannot stop at `@NotNull` on a few isolated attributes.

> **Core Principle:** Validate an object graph in layers: **input data shape → per-object constraints → relationship consistency → aggregate invariants → database existence and state → transactional and concurrency constraints**. Each layer catches a different class of error; no single annotation replaces them all.

This lesson belongs to the **Data Validation** chapter under **Data Persistence Relational Access ORM JPA**. It uses `PurchaseOrder`, `OrderLine`, `Product`, and `Customer` to cover constructing, validating, and persisting graphs cleanly; distinguishing `@Valid` from JPA cascades; bidirectional consistency, ownership, orphan removal, DTOs, validation groups, custom validators, transactions, concurrency, and testing strategies.

---

## 1. What Does "Valid Object Structure" Mean?

Suppose an API receives an order creation request:

```json
{
  "customerId": 501,
  "items": [
    {"productId": 101, "quantity": 2},
    {"productId": 202, "quantity": 1}
  ]
}
```

To save a valid order, the system must verify multiple categories of conditions.

| Category | Example Questions | Appropriate Layer |
| --- | --- | --- |
| Input shape | Is `items` null? Is `quantity` positive? | DTO validation |
| Field constraints | Is `reference` non-blank? Is `unitPrice` nonnegative? | Bean Validation, domain constructors |
| Mandatory relationships | Does each `OrderLine` have a `Product` and `PurchaseOrder`? | JPA mapping, Bean Validation |
| Bidirectional consistency | Are `line.order == order` and `order.lines.contains(line)` both true? | Aggregate methods, graph validator |
| Aggregate invariants | Does a `SUBMITTED` order have at least one line? | Domain methods / class-level validation |
| Data existence | Do `Customer#501` and `Product#101` exist in the database? | Transactional service + FK |
| Business eligibility | Is the Customer suspended, Product discontinued, or wrong tenant? | Domain / application service |
| Uniqueness | Does each product appear at most once per order? | Domain + DB unique constraint |
| Concurrency | Did the Product just go out of stock or change price after checking? | Transactions, version/locking, atomic SQL |
| Final persistence | Can any record reference a nonexistent row? | Database FK / NOT NULL / CHECK |

A graph that is **valid in Java** is not guaranteed valid at commit: another transaction may change data after the application checks it. Conversely, a graph that **persists to the database** may still violate business rules if the database does not encode every domain constraint.

### 1.1. Data Structure Differs from Data Syntax

`@NotBlank` validates a string. It cannot confirm:

- An `OrderLine` belongs to the right `PurchaseOrder`.
- Each `Product` appears only once.
- Totals match the lines.
- Customer and products belong to the same tenant.
- The order is in a valid state before submitting.

These conditions require validating **relationships between properties or between entities**.

### 1.2. Early Validation and Late Protection

Ideally, errors owned by the application are caught when constructing or updating the aggregate before issuing SQL. Yet **database constraints remain the final guard** for expressible rules, especially under multiple writers or competing requests.

Do not choose between "validate in Java **or** constrain in the DB"; most systems need **both**.

## 2. Example Model: Orders and Relationships

We use this graph:

```text
                   +--------------------+
                   | Customer           |
                   | id, tenantId       |
                   | active             |
                   +--------------------+
                          ^
                          | ManyToOne
                          |
+-------------------------------------------------+
| PurchaseOrder                                   |
| id, tenantId, status, createdAt, version        |
| customer : Customer                             |
| lines : List<OrderLine>                         |
+-------------------------------------------------+
                     | 1
                     | OneToMany
                     v *
           +-------------------------+
           | OrderLine               |
           | id, quantity, unitPrice |
           | order : PurchaseOrder   |
           | product : Product       |
           +-------------------------+
                          |
                          | ManyToOne
                          v
                   +---------------------+
                   | Product             |
                   | id, tenantId, sku   |
                   | active, unitPrice   |
                   +---------------------+
```

**Assumed Business Rules:**

1. Each `PurchaseOrder` belongs to exactly one `Customer`.
2. `PurchaseOrder` may be in `DRAFT` status with no lines; `SUBMITTED` requires at least one line.
3. Each `OrderLine` belongs to exactly one `PurchaseOrder` and references an eligible `Product`.
4. A `Product` may appear only once per `PurchaseOrder`; adding it again either merges quantity or is rejected per policy.
5. `Product` and `Customer` must belong to the `PurchaseOrder`'s tenant.
6. `quantity >= 1`, `unitPrice >= 0`.
7. The line price is a **price snapshot at order creation time**, never trusted from client input.
8. Lines cannot be edited once the order is `SUBMITTED` under this example policy.
9. Removing an `OrderLine` from the aggregate must align with `orphanRemoval` and transactions.

These assumptions form a coherent example for discussing **structural validation before persistence**. Other systems may have different policies, such as permitting duplicate `Product` lines by lot or unit of measure.

## 3. Do Not Start by Persisting DTOs as Entities

A request DTO represents boundary data; it is not a validated JPA graph.

Example:

```java
package com.example.orders.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record CreateOrderRequest(
    @NotNull Long customerId,
    @NotEmpty List<@NotNull @Valid LineRequest> items
) {
    public record LineRequest(
        @NotNull Long productId,
        @Min(1) int quantity
    ) {}
}
```

This is **request-shape validation**:

- `customerId` must be supplied.
- `items` is non-empty.
- Each element of `items` is non-null.
- Each `productId` is non-null.
- Each `quantity` is at least 1.

It **does not prove** those IDs exist in the database or that the `Product` is active.

### 3.1. Why Not Bind JSON Directly to Entities?

If an HTTP request deserializes straight into `PurchaseOrder` or `OrderLine`, a client could send:

```json
{
  "id": 999,
  "status": "SUBMITTED",
  "version": 17,
  "customer": {"id": 501},
  "lines": [
    {
      "id": 700,
      "order": {"id": 123},
      "product": {"id": 101},
      "unitPrice": "0.01"
    }
  ]
}
```

Risks include:

- **Mass assignment:** client alters unauthorized internal fields.
- Client forges `version` or `status`.
- Client passes a child ID belonging to another order.
- Client sends inconsistent bidirectional relationships.
- Client sets the price instead of the server determining it.
- Calling `merge()` on an incomplete detached graph causes unintended side effects.

Use **command/DTO objects containing only permitted inputs**, then assemble the aggregate inside the service.

### 3.2. Request Validation Is the First Step, Not the Final Verdict

A request passing `@Valid` may still reference a deleted or deactivated `Product#101`. DB-dependent checks must execute inside the transaction as needed.

## 4. JPA Mappings Must Accurately Express Relationships

The following entities use Jakarta Persistence and Jakarta Bean Validation. Snippets are split by class and assume a Java version supporting `record` for request records.

### 4.1. `Customer`

```java
package com.example.orders.domain;

import jakarta.persistence.*;
import jakarta.validation.constraints.NotBlank;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @NotBlank
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private boolean active;

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public boolean isActive() {
        return active;
    }
}
```

### 4.2. `Product`

```java
package com.example.orders.domain;

import jakarta.persistence.*;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @NotBlank
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @NotBlank
    @Column(nullable = false, length = 80)
    private String sku;

    @NotNull
    @DecimalMin("0.00")
    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal unitPrice;

    @Column(nullable = false)
    private boolean active;

    @Version
    private Long version;

    protected Product() {}

    public Long getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public boolean isActive() {
        return active;
    }
}
```

A `Product` is a separate aggregate/data object from `Order`. `OrderLine` **references** `Product`; it does not own `Product`'s lifecycle. Do not place `CascadeType.REMOVE` from `OrderLine` to `Product`.

### 4.3. `OrderStatus`

```java
package com.example.orders.domain;

public enum OrderStatus {
    DRAFT,
    SUBMITTED,
    CANCELLED
}
```

### 4.4. `PurchaseOrder` — Aggregate Root

```java
package com.example.orders.domain;

import jakarta.persistence.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank
    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @NotNull
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @NotNull
    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private OrderStatus status = OrderStatus.DRAFT;

    @NotNull
    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private Long version;

    @Valid
    @OneToMany(
        mappedBy = "order",
        cascade = {CascadeType.PERSIST, CascadeType.MERGE},
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(
            String tenantId,
            Customer customer,
            Instant createdAt) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId");
        }

        this.tenantId = tenantId;
        this.customer = Objects.requireNonNull(customer);
        this.createdAt = Objects.requireNonNull(createdAt);
    }

    public void addLine(Product product, int quantity) {
        requireDraft();
        Objects.requireNonNull(product, "product");

        if (quantity < 1) {
            throw new IllegalArgumentException("quantity");
        }

        if (product.getId() == null) {
            throw new IllegalArgumentException(
                "Product must already exist"
            );
        }

        boolean duplicate = lines.stream().anyMatch(line ->
            product.getId().equals(line.getProduct().getId())
        );

        if (duplicate) {
            throw new IllegalArgumentException(
                "Product already exists in this order"
            );
        }

        OrderLine line = new OrderLine(
            this,
            product,
            quantity,
            product.getUnitPrice()
        );

        lines.add(line);
    }

    public void removeLine(OrderLine line) {
        requireDraft();
        if (lines.remove(line)) {
            line.detachFromOrder();
        }
    }

    public void submit() {
        requireDraft();

        if (lines.isEmpty()) {
            throw new IllegalStateException(
                "Submitted order requires a line"
            );
        }

        if (customer == null || !customer.isActive()) {
            throw new IllegalStateException(
                "Customer is not eligible"
            );
        }

        for (OrderLine line : lines) {
            if (line.getOrder() != this) {
                throw new IllegalStateException(
                    "Broken order-line association"
                );
            }
            if (line.getProduct() == null ||
                    !line.getProduct().isActive()) {
                throw new IllegalStateException(
                    "Inactive or missing product"
                );
            }
        }

        status = OrderStatus.SUBMITTED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Order cannot be edited now"
            );
        }
    }

    public Long getId() { return id; }

    public String getTenantId() { return tenantId; }

    public Customer getCustomer() { return customer; }

    public OrderStatus getStatus() { return status; }

    public Instant getCreatedAt() { return createdAt; }

    public Long getVersion() { return version; }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
```

Methods `addLine()`, `removeLine()`, and `submit()` serve as **gatekeepers for graph mutations** instead of letting callers modify the `List` or foreign keys directly.

### 4.5. `OrderLine` — Child Entity

```java
package com.example.orders.domain;

import jakarta.persistence.*;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(
    name = "order_lines",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_order_product",
        columnNames = {"order_id", "product_id"}
    )
)
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotNull
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @NotNull
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Min(1)
    @Column(nullable = false)
    private int quantity;

    @NotNull
    @DecimalMin("0.00")
    @Column(
        name = "unit_price",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal unitPrice;

    protected OrderLine() {}

    OrderLine(
            PurchaseOrder order,
            Product product,
            int quantity,
            BigDecimal unitPrice) {

        this.order = Objects.requireNonNull(order);
        this.product = Objects.requireNonNull(product);

        if (quantity < 1) {
            throw new IllegalArgumentException("quantity");
        }

        if (unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice");
        }

        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }

    void detachFromOrder() {
        this.order = null;
    }

    public Long getId() { return id; }

    public PurchaseOrder getOrder() { return order; }

    public Product getProduct() { return product; }

    public int getQuantity() { return quantity; }

    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

`OrderLine.order` is the **owning side** of `@OneToMany(mappedBy="order")`; the `order_id` column resides in `order_lines`.

### 4.6. Mappings Do Not Replace All Business Checks

Even with:

```java
@ManyToOne(optional = false)
@JoinColumn(nullable = false)
private Product product;
```

the system must still determine:

- Does the `Product` exist?
- Does it belong to the right tenant?
- Is it active?
- Is the user permitted to select that `Product`?
- Is the `Product` eligible for sale under current time-dependent rules?

Mappings describe the relationship for JPA and the database; they do not verify `Product` eligibility.

## 5. Order of Constructing an Object Graph Before `persist`

A clean, controllable sequence:

```text
HTTP DTO
   |
   v
Validate request fields
   |
   v
BEGIN TRANSACTION
   |
   v
Resolve Customer and Products
   |
   v
Check tenant / active / eligibility
   |
   v
new PurchaseOrder(...)
   |
   +-- addLine(productA, 2)
   +-- addLine(productB, 1)
   |
   v
Validate structure + aggregate invariants
   |
   v
em.persist(order)
   |
   v
flush / commit
```

### 5.1. Why Build the Graph Before Calling `persist`?

It surfaces **application-owned errors** before issuing `INSERT`s or letting the provider cascade across a half-built graph.

Avoid:

```java
PurchaseOrder order = new PurchaseOrder(...);
em.persist(order);

// Attaching relationships piecemeal later
// assuming every intermediate state is harmless.
```

JPA can auto-flush before a query in the same transaction; with `GenerationType.IDENTITY`, `persist` may execute `INSERT` early to obtain an ID. Thus "we will fill in the rest before commit" does not always avoid mid-transaction flush/constraint errors.

### 5.2. An ID Is Not Required Before Validation

A new entity using `@GeneratedValue` normally has `id == null` before saving.

Do not require:

```java
if (order.getId() == null) {
    throw new ValidationException("Invalid order");
}
```

for an order being created. A **transient** graph can be domain-valid before receiving an ID. Require an ID only in use cases operating on already-persisted entities.

## 6. Bidirectional Relationships: Update Both Sides

With:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

and:

```java
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
```

two in-memory references represent the same relationship:

```text
PurchaseOrder.lines contains OrderLine#X
            ↕
OrderLine#X.order == PurchaseOrder
```

### 6.1. Mistake: Adding to the Collection Without Setting the Owning Side

Wrong:

```java
order.getLines().add(line);
// line.order is still null.
```

Even though the collection changed, the FK-owning side lacks the reference. The provider may INSERT the child with `order_id = NULL` or mismanage the association, causing constraint violations.

### 6.2. Mistake: Setting Only the Owning Side, Skipping the Inverse Side

Broken in the in-memory object graph:

```java
line.setOrder(order);
// order.lines still does not contain line.
```

The FK side may be fine, yet the in-memory graph is inconsistent. A service computing totals from `order.lines` will miss `line` even though `line.order` points to `order`.

### 6.3. Use a Helper That Synchronizes Both Sides

Pattern:

```java
public void addLine(Product product, int quantity) {
    OrderLine line = new OrderLine(
        this,
        product,
        quantity,
        product.getUnitPrice()
    );
    lines.add(line);
}
```

The constructor sets `line.order = this`, and the helper adds `line` to `order.lines`.

Avoid exposing public setters on both sides if callers could break the invariant by calling only one side.

### 6.4. Why Not Rely Solely on `@Valid`?

`@Valid` catches `line.order == null` if `OrderLine` is traversed and annotated with `@NotNull`, yet **it never adds `line` to the `List`, fixes FK ownership, or checks `line.order == order` equality**.

Verifying **bidirectional consistency** requires aggregate helpers/domain invariants or a custom graph validator.

## 7. `@Valid` and `CascadeType` Do Not Serve the Same Purpose

These two annotations are among the most frequently confused.

```java
@Valid
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

Here:

- **`@Valid`** belongs to **Jakarta Bean Validation**, instructing validation to cascade into the referenced object graph when validation runs.
- **`cascade = CascadeType.PERSIST`** belongs to **JPA**, propagating the `persist` operation to related child entities.

### 7.1. Comparison Table

| Scenario | `@Valid` | `CascadeType.PERSIST` |
| --- | --- | --- |
| Checks `@Min(1)` on `OrderLine` when root is validated | Yes, per validation traversal | Not its primary function |
| Auto-INSERTs new `OrderLine` when persisting `PurchaseOrder` | No | Yes, with proper mapping and lifecycle |
| Automatically fixes `line.order` | No | No |
| Automatically checks `Product` exists in the DB | No | No |
| Automatically deletes an `OrderLine` removed from the `List` | No | No; see `orphanRemoval`/remove |
| Automatically checks matching tenant | No, unless custom constraint logic exists | No |
| Propagates `merge()` | No | `CascadeType.MERGE` is separate |

### 7.2. Missing Cascade Despite `@Valid`

```java
@Valid
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

Children may validate cleanly, yet the provider is not told to persist transient children alongside the order—resulting in unpersisted children or exceptions depending on graph management.

### 7.3. Having Cascade Without `@Valid`

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

JPA can persist children. Yet when the application calls `validator.validate(order)`, without `@Valid` on the traversal path, child constraints **are not traversed automatically just because cascade persist is set**.

**Both mechanisms must be designed independently.**

### 7.4. Avoid Cascading from `OrderLine` to `Product`

Never write:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Product product;
```

when `Product` has an independent lifecycle not owned by `OrderLine`. Removing an `OrderLine` with `CascadeType.REMOVE` to `Product` can fail badly or delete shared catalog data.

A reference relationship and lifecycle ownership are two different things.

## 8. Jakarta Bean Validation on Entity Fields

Common annotations:

| Constraint | Meaning |
| --- | --- |
| `@NotNull` | Value must not be null |
| `@NotBlank` | String is non-null and has non-whitespace content |
| `@NotEmpty` | String/collection/map/array is non-empty per contract |
| `@Size(min=..., max=...)` | String/collection size within bounds |
| `@Min`, `@Max` | Integer/numeric thresholds per contract |
| `@DecimalMin`, `@DecimalMax` | Decimal bounds, suited for `BigDecimal` |
| `@Positive`, `@PositiveOrZero` | Strictly positive or nonnegative |
| `@Pattern` | Regular expression check on strings |
| `@Past`, `@Future` | Temporal constraints |
| `@Valid` | Requests cascading validation into related value |

### 8.1. `@NotNull` on a Relationship

```java
@NotNull
@ManyToOne(optional = false, fetch = FetchType.LAZY)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
```

There are **three distinct layers of meaning**:

1. `@NotNull`: Bean Validation constraint on the reference.
2. `optional = false`: JPA metadata indicating a non-optional association.
3. `nullable = false`: schema metadata on the join column.

Do not treat the three as identical copies. Combining them expresses intent across layers, while the **DB FK** is still needed to ensure the referenced row exists.

### 8.2. Primitives and Null

```java
@Min(1)
private int quantity;
```

`int` cannot be null; on fresh instantiation, its default `0` fails `@Min(1)`.

If the request uses a boxed wrapper:

```java
@NotNull
@Min(1)
private Integer quantity;
```

it distinguishes missing values from values less than 1. Choose types matching the input contract and entity mapping.

### 8.3. Do Not Apply `@NotBlank` to `Long` IDs

`@NotBlank` is for `CharSequence`. Never put it on `Long customerId`. Use `@NotNull` (and `@Positive` if appropriate) on DTO ID fields.

### 8.4. `@Size` Does Not Validate Child Graph Contents

```java
@Size(min = 1)
private List<OrderLine> lines;
```

only checks `List` size. It does not check that elements are non-null, lines have valid `Product`s, or `line.order` matches the owner.

You can combine:

```java
@Valid
private List<@NotNull @Valid OrderLine> lines;
```

while also understanding Jakarta Validation traversal rules, JPA associations, and cross-element invariants.

## 9. Explicit `Validator` Before `persist`

You can validate a graph before calling `em.persist()` using Jakarta Validation:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import jakarta.validation.Validator;
import java.util.Set;

Set<ConstraintViolation<PurchaseOrder>> errors =
    validator.validate(order);

if (!errors.isEmpty()) {
    throw new ConstraintViolationException(
        "Order graph is invalid",
        errors
    );
}
```

In Spring, `Validator` is injected via Jakarta Validation integration. In Java SE, construct a `ValidatorFactory`:

```java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.ValidatorFactory;

try (ValidatorFactory factory =
        Validation.buildDefaultValidatorFactory()) {

    Validator validator = factory.getValidator();

    // Validate the fully constructed object graph.
    validator.validate(order);
}
```

### 9.1. Advantages of Explicit Validation

- Surfaces field errors **before SQL operations**.
- Easily maps violations to structured API errors.
- Supports selecting **validation groups** per use case.
- Can validate transient objects that have no database ID yet.
- Can run in unit tests without starting an `EntityManager`.

### 9.2. What Explicit `Validator` Does Not Do Automatically

It does not:

- Verify `customerId`/`productId` exist in the database.
- Guarantee uniqueness under concurrent contention.
- Fix broken bidirectional associations.
- Persist transient children.
- Lock database rows.
- Commit transactions.
- Replace database constraints.

Combine explicit Bean Validation with domain checks and transaction logic.

### 9.3. `ConstraintViolationException` Can Be Confused

Two different exceptions share a similar name:

- `jakarta.validation.ConstraintViolationException`: Bean Validation constraint failure.
- Database/provider constraint violation exceptions: unique, FK, check, or not-null errors during SQL execution.

Distinguish where each error originates and standardize API error mapping; never catch everything containing `"constraint violation"` and assume one cause.

## 10. Automatic Integration of Bean Validation with the JPA Lifecycle

When a Bean Validation provider is integrated and a compatible validation mode is enabled, JPA can run Bean Validation at lifecycle events such as **pre-persist** and **pre-update**.

Example configuration:

```xml
<persistence-unit name="ordersPU">
    <validation-mode>AUTO</validation-mode>
</persistence-unit>
```

This is an illustrative snippet inside `persistence.xml`, not a complete configuration file.

General modes:

| Mode | Meaning |
| --- | --- |
| `AUTO` | Enables integration when a Bean Validation provider is present per JPA semantics |
| `CALLBACK` | Requires callback validation integration; missing a provider fails bootstrap |
| `NONE` | Disables automatic Bean Validation lifecycle integration |

### 10.1. Detecting Errors at Flush or Commit

Snippet:

```java
em.persist(order);

// Provider may validate during lifecycle processing.
em.flush();

// Commit remains the final transaction boundary.
tx.commit();
```

When automatic validation fails, exceptions can surface at persist, flush, or commit depending on lifecycle, provider, and execution timing. **Do not depend on a single line throwing.**

### 10.2. Default Validation Groups

Automatic lifecycle validation uses configured JPA groups; by default pre-persist and pre-update run the `Default` group, while pre-remove runs no validation by default.

Properties configure group lists per lifecycle event, e.g.:

```properties
jakarta.persistence.validation.group.pre-persist=\
com.example.orders.validation.SubmissionChecks

jakarta.persistence.validation.group.pre-update=\
com.example.orders.validation.SubmissionChecks
```

These follow Jakarta Persistence property naming; configure per your bootstrap/provider setup and **only assign groups valid across the entire persistence unit**. Never apply `SubmissionChecks` to every entity update if most updates save `DRAFT`s.

### 10.3. Do Not Rely on Automatic Validation to Inspect Entire DB-Backed Graphs

JPA/Bean Validation integration uses traversability rules to decide what gets walked, especially for lazy associations. On a loaded managed entity, an uninitialized `LAZY` collection will not necessarily be fetched and validated in full as one might imagine.

When business logic requires verifying **all lines of an order**, explicitly load the required data and run an appropriate domain validator inside the transaction rather than expecting automatic flush validation to traverse arbitrary unloaded relations.

## 11. Validation Groups by Status: `DRAFT` vs. `SUBMITTED`

An entity does not always obey the exact same constraints in every state.

For example:

- A `DRAFT` order may have zero lines.
- A `SUBMITTED` order must have at least one line.
- A draft order may omit a shipping address, whereas submission requires it.

If you put:

```java
@NotEmpty
private List<OrderLine> lines;
```

on all orders and validate `Default` on persist, it **forbids empty `DRAFT`s**, breaking the business contract.

### 11.1. Defining a Submission Group

```java
package com.example.orders.validation;

import jakarta.validation.groups.Default;

public interface SubmissionChecks extends Default {
}
```

Here the group extends `Default` so basic `Default` constraints are also evaluated when validating `SubmissionChecks`.

### 11.2. Attaching the Constraint to the Group

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;

@NotEmpty(
    groups = SubmissionChecks.class,
    message = "Submitted order needs at least one line"
)
@Valid
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
```

In the full entity above, add this annotation to `PurchaseOrder.lines` while keeping the chosen JPA mapping attributes.

### 11.3. Explicit Validation on Submit

```java
Set<ConstraintViolation<PurchaseOrder>> errors =
    validator.validate(order, SubmissionChecks.class);

if (!errors.isEmpty()) {
    throw new ConstraintViolationException(errors);
}

order.submit();
```

In practice, `order.submit()` may be invoked **before** validation to establish `SUBMITTED` state, followed by validating the target-state group in the same service prior to flush.

A clearer sequence:

```text
Construct DRAFT graph
    |
Check domain transition rules
    |
order.submit()
    |
validator.validate(order, SubmissionChecks.class)
    |
persist/flush/commit
```

Never attach constraints to `SubmissionChecks` and assume JPA automatic `Default` validation runs that group.

### 11.4. Do Not Turn Groups into a Workflow Engine

With dozens of states and overlapping constraint groups, group hierarchies become hard to maintain. Complex transitions belong in domain methods and services, with Bean Validation assisting simpler field/rule checks.

## 12. Class-Level Constraints for Multi-Property Invariants

Field-level annotations suit independent constraints. Some rules compare **multiple fields**:

> If `Order` is `SUBMITTED`, `lines` must be non-empty, each line must point back to this order, and no two lines may share the same `Product`.

Use a **class-level custom constraint**.

### 12.1. `@ConsistentOrderGraph` Annotation

```java
package com.example.orders.validation;

import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = ConsistentOrderGraphValidator.class)
public @interface ConsistentOrderGraph {

    String message() default
        "Order graph is not structurally consistent";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
```

### 12.2. `ConstraintValidator`

```java
package com.example.orders.validation;

import com.example.orders.domain.OrderLine;
import com.example.orders.domain.OrderStatus;
import com.example.orders.domain.PurchaseOrder;
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;
import java.util.HashSet;
import java.util.Set;

public class ConsistentOrderGraphValidator
        implements ConstraintValidator<
            ConsistentOrderGraph, PurchaseOrder> {

    @Override
    public boolean isValid(
            PurchaseOrder order,
            ConstraintValidatorContext context) {

        if (order == null) {
            // Null root is handled separately by @NotNull.
            return true;
        }

        if (order.getLines() == null) {
            return false;
        }

        if (order.getStatus() == OrderStatus.SUBMITTED
                && order.getLines().isEmpty()) {
            return false;
        }

        Set<Long> products = new HashSet<>();

        for (OrderLine line : order.getLines()) {
            if (line == null || line.getOrder() != order) {
                return false;
            }

            if (line.getProduct() == null
                    || line.getProduct().getId() == null) {
                return false;
            }

            if (!products.add(
                    line.getProduct().getId())) {
                return false;
            }
        }

        return true;
    }
}
```

Attaching to `PurchaseOrder`:

```java
@Entity
@ConsistentOrderGraph
public class PurchaseOrder {
    // ...
}
```

### 12.3. Limitations of This Validator

This validator checks the **in-memory graph**. It does not verify:

- That the `Product` ID exists in the database.
- That the `Product` is still active at commit time.
- Cross-entity tenant/eligibility rules.
- That another writer did not insert a duplicate in a competing transaction.
- Whether an unloaded lazy collection contains complete data.

If invoked on a managed entity with an uninitialized `LAZY` collection, iterating `lines` can trigger extra SQL/N+1 queries or notable overhead. Invoke this validator **deliberately on an appropriately loaded aggregate**, rather than blindly on every update regardless of use case.

### 12.4. Avoid Database Queries Inside `ConstraintValidator`

Never inject `EntityManager` into a custom validator to issue `SELECT`s per line implicitly. Doing so:

- Triggers N+1 queries.
- Can execute outside the intended transaction.
- Depends on validator lifecycle/traversal order.
- Cannot prevent races between `SELECT` and commit.
- Makes framework-triggered automatic validation unpredictable.

Database-dependent checks belong in transactional application services and domain repositories with explicit fetch plans.

### 12.5. Using `context` to Point to an Error Path

To attach a detailed error to the `lines` property:

```java
context.disableDefaultConstraintViolation();

context.buildConstraintViolationWithTemplate(
        "Order lines must be consistent"
    )
    .addPropertyNode("lines")
    .addConstraintViolation();

return false;
```

This customizes the violation path in Jakarta Validation when the validator detects a rule failure.

## 13. Reference Cycles in Graphs

Bidirectional JPA associations form cycles:

```text
Order -> lines -> OrderLine -> order -> Order -> ...
```

Writing a naive recursive traversal across all fields without cycle tracking:

```java
validate(order.getLines());
validate(line.getOrder());
validate(order.getLines());
...
```

causes infinite recursion or `StackOverflowError`.

### 13.1. Bean Validation Handles Graph Cycles

Jakarta Bean Validation specifies cascaded validation with cycle tracking to avoid infinite reference loops within a single validation pass; never replace it with naive recursive reflection.

### 13.2. Design Directionally from Aggregate Root to Children

For `Order`:

```text
Validate PurchaseOrder root
    |
    +-- scalar constraints
    |
    +-- @Valid lines
           |
           +-- OrderLine constraints
```

Do not blindly place `@Valid` on both ends of every association.

For instance, avoid adding:

```java
@Valid
@ManyToOne
private PurchaseOrder order;
```

on `OrderLine` while `PurchaseOrder` already has `@Valid` on `lines`. Even though Bean Validation prevents cycles, indiscriminate annotations complicate traversal and increase cost.

### 13.3. Traversal Boundaries Are an Architectural Decision

When `Product` is a separate aggregate, `OrderLine` usually needs only:

```java
@NotNull
@ManyToOne
private Product product;
```

Do not cascade-validate the entire `Product` and its associations every time an `Order` is validated.

`Product` eligibility (tenant, active status, price) is an **intentional application/domain check**, not an unbounded graph traversal.

## 14. Object Graphs Containing Transient, Managed, and Detached Entities

The JPA lifecycle state of each object in the graph affects persistence.

| State | Characteristics | Risks When Saving Graph |
| --- | --- | --- |
| **Transient / new** | Unmanaged, no DB row yet | Missing cascade `PERSIST`, null FK, no ID |
| **Managed** | Tracked in persistence context | Dirty flush changes, lazy associations, version |
| **Detached** | Previously persistent, no longer managed | `merge` copies stale/missing fields, optimistic conflicts |
| **Removed** | Marked for deletion in context | Unsafe to reuse as a valid reference |

### 14.1. New Children and Cascade Persist

A new `PurchaseOrder` has new `OrderLine`s. With `@OneToMany(cascade=PERSIST)`, persisting the order propagates `persist` to lines.

Without cascade configured, persist children intentionally with proper ownership and transaction boundaries; never expect `@Valid` to persist them.

### 14.2. Referencing an Existing `Product`

`OrderLine` should reference an existing, eligible `Product`. One way to load `Product`:

```java
Product product = em.find(Product.class, productId);

if (product == null) {
    throw new IllegalArgumentException(
        "Product not found"
    );
}
```

This lets you inspect `active`, `tenantId`, and `unitPrice` for validation.

### 14.3. Do Not Mistake `getReference` for an Existence Check

```java
Product product =
    em.getReference(Product.class, productId);
```

can return a proxy/reference **without querying the database immediately**. It does not verify the row exists, and accessing properties later may throw `EntityNotFoundException` if missing.

If business logic requires "Product must exist and be active" before creating an `OrderLine`, load and verify the entity while still retaining FKs and transactions at commit.

### 14.4. Detached Graphs and `merge` Are Not `PATCH`

If a client sends back a detached `PurchaseOrder` with an empty `lines` list because the UI omitted children, and code calls:

```java
em.merge(detachedOrder);
```

with `orphanRemoval = true`, copying graph state may delete/orphan existing lines depending on state, mapping, and merge behavior.

**Never treat an omitted collection in a payload as "keep existing collection" when calling `merge` on an entity graph.** Use explicit DTOs/commands to modify specific fields or relationships.

## 15. Ownership Relationships and `orphanRemoval`

In our example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE},
    orphanRemoval = true
)
private List<OrderLine> lines;
```

When an existing line is removed from the owning collection, JPA can delete the child row on flush via `orphanRemoval`.

### 15.1. `removeLine` Should Maintain Both Sides

```java
public void removeLine(OrderLine line) {
    requireDraft();

    if (lines.remove(line)) {
        line.detachFromOrder();
    }
}
```

Never let controllers call `lines.clear()` directly without accounting for deletion effects.

### 15.2. Do Not Arbitrarily Reassign an Orphan to Another Parent

Suppose a line belonged to `Order A` and was removed under `orphanRemoval`. Immediately attaching that same instance to `Order B` can lead to unpredictable orphan-removal lifecycle behavior or ownership conflicts.

If business rules require **moving a line** between orders, design a dedicated operation managing entity lifecycle/ownership cleanly; often creating a new child and removing the old one is safer.

### 15.3. Validation Does Not Handle Orphan Lifecycles

`@NotNull` on `OrderLine.order` does not tell JPA "delete a line removed from the `List`." That is handled by ownership, `orphanRemoval`, and lifecycle operations.

### 15.4. `orphanRemoval` Does Not Replace Authorization

An unauthorized user could still trigger child deletion if allowed to mutate the graph arbitrarily. Check permissions in the service before calling `removeLine()`.

## 16. Preventing Duplicate Products in the Same Order

Suppose input is:

```json
{
  "items": [
    {"productId": 101, "quantity": 2},
    {"productId": 101, "quantity": 3}
  ]
}
```

Two valid business policies exist:

- **Reject duplicates**.
- **Merge into one `OrderLine` with `quantity=5`**.

This example chooses **reject**.

### 16.1. Checking at the DTO

```java
Set<Long> seen = new HashSet<>();

for (CreateOrderRequest.LineRequest item :
        request.items()) {

    if (!seen.add(item.productId())) {
        throw new IllegalArgumentException(
            "Duplicate productId: " + item.productId()
        );
    }
}
```

This catches duplicates early before loading `Product`s.

### 16.2. Checking in the Aggregate

`PurchaseOrder.addLine()` checks for duplicates as well, covering callers outside the HTTP API.

**Do not rely solely on DTO validation**, since entities may also be constructed by batch imports, message consumers, or unit tests.

### 16.3. Database Unique Constraint

Mapping:

```java
@Table(
    name = "order_lines",
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"order_id", "product_id"}
    )
)
```

Matching DDL:

```sql
ALTER TABLE order_lines
ADD CONSTRAINT uq_order_product
UNIQUE (order_id, product_id);
```

If two competing writers or non-JPA paths bypass Java validation, the unique constraint still prevents two rows with the same `(order_id, product_id)`.

### 16.4. Why Are Java Checks Insufficient Under Concurrency?

Two transactions can both observe "no `Product#101` in `Order#500` yet" and both insert. Neither sees the other's uncommitted row at check time.

Only a unique constraint or appropriate locking/isolation protects the invariant across concurrent writers.

## 17. Checking Tenant, Ownership, and Authorization

A non-null object reference is not necessarily **authorized to be referenced**.

Example:

```text
Order.tenantId = "tenant-A"
Customer#501.tenantId = "tenant-A"
Product#101.tenantId = "tenant-B"
```

Validating only `@NotNull Product` would still allow persisting a cross-tenant link.

### 17.1. Domain Check in Service

```java
if (!tenantId.equals(customer.getTenantId())) {
    throw new IllegalArgumentException(
        "Customer belongs to another tenant"
    );
}

if (!tenantId.equals(product.getTenantId())) {
    throw new IllegalArgumentException(
        "Product belongs to another tenant"
    );
}
```

### 17.2. Never Trust `tenantId` from the HTTP Body by Default

Derive the request tenant from trusted authentication/authorization context. If a client passes `tenantId`, verify it against the caller's permissions.

### 17.3. Database FKs Do Not Automatically Enforce Tenant Isolation

An FK solely on `product_id` permits a `tenant-A` order to reference a `tenant-B` product unless the schema includes a tenant invariant (such as a composite FK on `(tenant_id, product_id)` or another DB isolation mechanism).

Do not assume "having an FK means all business relationships are valid."

### 17.4. Entity Listeners Are Not Authorization Boundaries

Never place all user authorization logic inside `@PrePersist`. Callbacks may execute in batch jobs lacking HTTP user context or at unexpected times; authorization belongs in the application/service boundary.

## 18. Selecting Data and Validating Inside a Transaction

A `CreateOrder` service must not:

1. Query `Product` outside the transaction.
2. Wait indefinitely.
3. Construct and save `Order` in a separate transaction.
4. Assume `Product` is still active and unchanged in price.

Business eligibility often depends on **point-in-time state** and must be evaluated inside the transaction.

### 18.1. Spring Service Example

```java
package com.example.orders.application;

import com.example.orders.api.CreateOrderRequest;
import com.example.orders.domain.*;
import jakarta.persistence.*;
import jakarta.validation.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.Clock;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;

@Service
public class OrderCreationService {

    @PersistenceContext
    private EntityManager em;

    private final Validator validator;
    private final Clock clock;

    public OrderCreationService(
            Validator validator,
            Clock clock) {
        this.validator = validator;
        this.clock = clock;
    }

    @Transactional
    public Long create(
            String trustedTenantId,
            CreateOrderRequest request) {

        requireValidRequest(request);

        Customer customer =
            em.find(Customer.class, request.customerId());

        if (customer == null ||
                !customer.isActive() ||
                !trustedTenantId.equals(customer.getTenantId())) {
            throw new IllegalArgumentException(
                "Customer is not eligible"
            );
        }

        PurchaseOrder order = new PurchaseOrder(
            trustedTenantId,
            customer,
            Instant.now(clock)
        );

        Set<Long> productIds = new HashSet<>();

        for (CreateOrderRequest.LineRequest item :
                request.items()) {

            if (!productIds.add(item.productId())) {
                throw new IllegalArgumentException(
                    "Duplicate product: " + item.productId()
                );
            }

            Product product =
                em.find(Product.class, item.productId());

            if (product == null ||
                    !product.isActive() ||
                    !trustedTenantId.equals(
                        product.getTenantId())) {
                throw new IllegalArgumentException(
                    "Product is not eligible"
                );
            }

            // Price snapshot taken from server-side Product.
            order.addLine(product, item.quantity());
        }

        // Business transition applies current rules.
        order.submit();

        Set<ConstraintViolation<PurchaseOrder>> errors =
            validator.validate(order);

        if (!errors.isEmpty()) {
            throw new ConstraintViolationException(errors);
        }

        em.persist(order);

        // Surfaces SQL/constraints before returning ID;
        // commit can still fail at method exit.
        em.flush();

        return order.getId();
    }

    private void requireValidRequest(
            CreateOrderRequest request) {

        if (request == null) {
            throw new IllegalArgumentException("request");
        }

        Set<ConstraintViolation<CreateOrderRequest>> errors =
            validator.validate(request);

        if (!errors.isEmpty()) {
            throw new ConstraintViolationException(errors);
        }
    }
}
```

**Assumptions:** the application supplies a Spring `Clock` bean, `Validator` is integrated, and the service runs through a transaction proxy. Entities and DTOs were defined in earlier snippets.

### 18.2. What This Service Controls

- Request DTO is validated before touching entities.
- `Customer` and `Product` must exist in the database.
- Tenant and active states are verified explicitly.
- Duplicate products are rejected.
- Prices come from current `Product` state in the persistence context, never the body.
- Object graph is assembled via aggregate methods.
- `submit()` checks aggregate invariants.
- Bean Validation checks fields and child graphs.
- `persist(order)` cascades to `OrderLine` per mapping.
- `flush()` forces DB FK/unique/not-null/check verification prior to commit.

### 18.3. What This Service Alone Cannot Guarantee

A `Product` can still be modified by another transaction after `em.find`. Depending on invariants, you may need `@Version`, lock modes, isolation levels, FK/check constraints, or a consistent write protocol.

For example, if business policy requires **prices must not change mid-checkout**, simply reading price in the transaction may not suffice. Use explicit version/price-snapshot contracts or product locks per product policy.

### 18.4. Why Check at Business Execution Time?

Never mechanically push all service checks into `PurchaseOrder`'s `@PrePersist`, because callbacks are poor places to query `Customer`/`Product` and coordinate transactions.

## 19. Loading Multiple Referenced Entities: Avoiding N+1 Queries

The service above loops:

```java
for (LineRequest line : request.items()) {
    Product p = em.find(Product.class, line.productId());
}
```

For a few lines, this is straightforward. For hundreds of products, it issues many SQL `SELECT`s.

### 19.1. Collect IDs First

```java
Set<Long> ids = request.items().stream()
    .map(CreateOrderRequest.LineRequest::productId)
    .collect(java.util.stream.Collectors.toSet());
```

Then query by IDs:

```jpql
SELECT p
FROM Product p
WHERE p.id IN :ids
  AND p.tenantId = :tenantId
```

And build an ID map to verify **every requested product**:

```java
Map<Long, Product> byId = products.stream()
    .collect(Collectors.toMap(
        Product::getId,
        Function.identity()
    ));
```

Add `java.util.Map`, `java.util.function.Function`, and `java.util.stream.Collectors` imports per class layout.

### 19.2. Do Not Assume All IDs Exist Simply Because the Query Returns Non-Empty

If the request has 100 IDs and the query returns 99 products, one ID is missing, belongs to another tenant, or was filtered out.

Check explicitly:

```java
if (byId.size() != ids.size()) {
    throw new IllegalArgumentException(
        "Some products are missing or not allowed"
    );
}
```

Only then construct lines from each `Product`.

### 19.3. `IN` Queries Do Not Preserve Request Order

If request line ordering matters for display, **iterate `request.items()`** and look up each `Product` from the `Map`, rather than relying on SQL `IN` result ordering.

### 19.4. Batching Is an Optimization, Not a Replacement for Validation

A batch query returning 99 of 100 products must still reject missing or unauthorized items. SQL optimization must never drop structural graph checks.

## 20. Relationships and Derived Values: `totalAmount`

A `PurchaseOrder` often has a total amount:

\[
\text{totalAmount} = \sum_{line \in lines} line.quantity \times line.unitPrice
\]

If the entity persists a `totalAmount` field, keep it consistent with its children.

### 20.1. Compute with `BigDecimal`

```java
public BigDecimal calculateTotal() {
    return lines.stream()
        .map(line -> line.getUnitPrice().multiply(
            BigDecimal.valueOf(line.getQuantity())
        ))
        .reduce(BigDecimal.ZERO, BigDecimal::add);
}
```

Use `BigDecimal` for money instead of `double` to avoid binary floating-point rounding errors in decimal arithmetic.

### 20.2. If `totalAmount` Is Persisted in the Database

Consider:

- Recalculating on add/remove/update of lines.
- Constraint/domain checks prior to submission.
- Rounding and currency scale rules.
- Ensuring bulk SQL and external writers do not break maintenance.
- Aggregate versioning/concurrency when multiple transactions edit lines.

Never blindly trust client-supplied totals or rely on a `@PrePersist` callback summing a collection without understanding lifecycle and cascade timing.

### 20.3. `@AssertTrue` on a Getter Is Not a Panacea

```java
@AssertTrue
public boolean isTotalConsistent() {
    return storedTotal.compareTo(calculateTotal()) == 0;
}
```

Works for local invariants when all lines are loaded and the graph is complete. Yet if a `LAZY` association is uninitialized, the getter may trigger SQL or operate on incomplete data. Avoid validators that force large graph traversals on every persistence update.

## 21. Validating When Updating a Managed Graph

Validation is not just for creation. Existing orders can be modified:

- Changing quantity.
- Adding lines.
- Removing lines.
- Transitioning status.
- Changing Customer if allowed.

### 21.1. Load the Aggregate with the Right Scope

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :id
```

Use this for a **single specific order** to load lines before validating or mutating the graph. Never combine collection fetch joins with pagination over order lists.

### 21.2. Do Not Let Callers Mutate the `List` Arbitrarily

```java
public List<OrderLine> getLines() {
    return Collections.unmodifiableList(lines);
}
```

Restricting public mutation forces changes through `addLine`/`removeLine`, preserving bidirectional links and state rules.

### 21.3. `EntityManager` Can Still Manage the Collection

Returning an unmodifiable view is **domain-model API encapsulation**. The JPA provider accesses the persistent field via its configured access strategy. It does not make the database collection immutable; internal entity methods mutate it safely.

### 21.4. Check Before Deleting a Child

With `orphanRemoval = true`, removing a line triggers a `DELETE`. Therefore the service must:

- Verify the order is still `DRAFT`.
- Verify the caller is authorized to modify it.
- Verify the line actually belongs to this order.
- Ensure removal does not violate current-state rules.

An unconditional `order.getLines().remove(line)` is insufficient.

## 22. Validation with `merge` and Detached Graphs

In many applications, HTTP/serialization detaches graphs and code calls `merge`.

### 22.1. `merge` Copies State; It Is Not "Validate and Update Sent Fields"

```java
PurchaseOrder managed =
    em.merge(detachedOrder);
```

`merge` returns a managed instance per JPA semantics; the detached instance itself remains detached. Copying state can alter associations depending on cascades and what graph was passed.

### 22.2. Partial Graphs Are Dangerous

If a DTO only updates `reference`, yet gets mapped to a detached `PurchaseOrder` with `lines=[]` and passed to `merge`, the system may interpret that as emptying the collection.

Use explicit commands:

```java
public record ChangeOrderReference(
    Long orderId,
    Long expectedVersion,
    String newReference
) {}
```

Then:

```text
@Transactional:
  find managed order
  check authorization + expectedVersion
  changeReference()
  validate transition/aggregate
  flush/commit
```

Never pass partial graphs missing fields into `merge` just to PATCH one field.

### 22.3. `@Version` Does Not Enforce Every Business Invariant

`@Version` detects stale updates on the versioned entity. If an invariant spans a set of children or multiple tables, design appropriate transactions and locking. Never assume a root `@Version` detects every concurrent insert into a child table unless root version or constraints are coordinated.

## 23. Checking That a Child Belongs to the Right Parent

An API accepts `orderId` and `lineId` to remove a line.

Wrong:

```java
OrderLine line = em.find(OrderLine.class, lineId);
em.remove(line);
```

without verifying `line` belongs to `orderId` and the caller has permission on that order.

### 23.1. Clearer Approach

Inside a transaction:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

if (order == null) {
    throw new EntityNotFoundException();
}

// Load or find the line within the order's graph.

OrderLine target = order.getLines().stream()
    .filter(line -> lineId.equals(line.getId()))
    .findFirst()
    .orElseThrow(() ->
        new IllegalArgumentException(
            "Line does not belong to this order"
        )
    );

order.removeLine(target);
```

Check authorization before mutating state.

### 23.2. Checking Membership via Query

For very large graphs, fetch the child with both parent and child IDs:

```jpql
SELECT l
FROM OrderLine l
WHERE l.id = :lineId
  AND l.order.id = :orderId
```

This query explicitly enforces ownership rather than trusting client assumptions.

### 23.3. Avoid Broken `equals`/`hashCode` Implementations

If `OrderLine.equals()` relies on generated IDs when IDs are still null, two transient lines may appear equal if implemented carelessly.

Graph-checking helpers need sound entity equality strategies. In this example, the `List` stores object references without overriding `equals`, and duplicate `Product` detection checks non-null `Product` IDs.

## 24. Database Constraints Are the Final Layer of Defense

Illustrative schema:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    active BOOLEAN NOT NULL
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    active BOOLEAN NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    version BIGINT,
    CONSTRAINT ck_product_price
        CHECK (unit_price >= 0)
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    version BIGINT
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    CONSTRAINT ck_order_line_quantity CHECK (quantity >= 1),
    CONSTRAINT ck_order_line_price CHECK (unit_price >= 0),
    CONSTRAINT uq_order_product UNIQUE (order_id, product_id)
);

CREATE INDEX idx_order_lines_order_id
    ON order_lines(order_id);
```

This illustrative DDL uses PostgreSQL-like syntax. Production schemas must match the target database/dialect, migrations, index strategy, and domain policies. For instance, cross-tenant constraints via composite FKs are not shown here.

### 24.1. What the DB Checks Well

- `NOT NULL`.
- `FOREIGN KEY` existence.
- `UNIQUE` combinations.
- Single-row `CHECK` constraints.
- Transaction atomicity.
- Specialized DBMS constraints, indexes, or triggers.

### 24.2. What the DB Does Not Know from Mappings Alone

- Whether the user is authorized.
- Whether the `Product` is currently sellable to that tenant under domain rules.
- Whether a status transition is permitted.
- Which lines the client intended to add or remove.
- Which timestamp governs the price snapshot.

### 24.3. Checking Before `INSERT` Does Not Eliminate Races

```text
T1: SELECT product -> exists
T2: DELETE product, COMMIT
T1: INSERT order_line referencing deleted product
```

T1 can still fail on FK depending on isolation and locks. Early Java validation does not guarantee referenced rows remain until commit.

**Keep FKs and handle DB errors**, while using isolation/locking when business rules require it.

## 25. Transactions and Concurrency: "Validate Then Save" Is Not Automatically Atomic

A transaction checks a condition:

```text
T1: available = 10
T2: available = 10
T1: order requests 7
T2: order requests 7
```

If both transactions rely solely on pre-write validation "`available >= 7`", both accept 7 even though 14 > 10.

### 25.1. Invariant Protection Strategies

Depending on business needs:

- `@Version` to detect stale updates.
- `PESSIMISTIC_WRITE` when locking upfront.
- Atomic conditional `UPDATE` with inventory predicates.
- Database constraints.
- Appropriate transaction isolation.
- Aggregate root versioning.
- Queuing/serialization per resource key.

### 25.2. Atomic Conditional Update Example

```sql
UPDATE inventory
SET available = available - :qty
WHERE product_id = :productId
  AND available >= :qty;
```

After executing, inspect affected row count: `1` means the predicate held and the update applied; `0` means insufficient stock or missing row. This is illustrative SQL, not something Bean Validation generates.

### 25.3. Do Not Query the Database from Custom Bean Validation per Line

A `@ValidProductAvailability` validator running a `SELECT` per `OrderLine` neither prevents races nor avoids N+1 queries. Place inventory checks and reservations inside transactional services with clear concurrency policies.

### 25.4. `@Version` on `Order` Does Not Protect Shared `Product`s

Two distinct new `Order`s referencing `Product#101` have separate `Order` versions, so `Order` versioning will not detect both consuming `Product` inventory. Protect shared `Product`/inventory invariants on the shared resource itself.

## 26. When to Run Validation in the Workflow

Separate the flow into explicit phases:

```text
Phase A: Parse + validate request DTO
    |
Phase B: Resolve referenced entities
    |
Phase C: Build aggregate graph
    |
Phase D: Validate graph/domain rules
    |
Phase E: Persist/merge/remove
    |
Phase F: Flush + database constraints
    |
Phase G: Commit transaction
```

### 26.1. Errors to Catch Early

- Null/blank fields.
- Zero or negative quantities.
- Duplicate `Product` IDs in request.
- Empty lines when submitting.
- Broken parent-child backlinks.
- Tenant mismatches observable when loading entities.

### 26.2. Errors That May Surface Only at Flush/Commit

- Concurrently deleted foreign keys.
- Competing unique constraint inserts.
- Optimistic lock conflicts.
- Transaction deadlocks or timeouts.
- Constraints altered by triggers/procedures.
- Database connection or commit failures.

**Never return API success solely because `validator.validate(...)` returned an empty set.** Persistence still has to commit.

### 26.3. Flush Does Not Replace Commit

```java
em.persist(order);
em.flush();
```

surfaces many SQL errors early, yet the transaction can still roll back or fail at commit. With Spring `@Transactional`, commit normally happens after the service method body exits.

## 27. Clear Validation Error Handling

An API can classify errors as:

| Error | Source | Typical HTTP Response |
| --- | --- | --- |
| Missing/malformed request data | DTO validation | 400 |
| Invalid graph fields/domain state | Validation/domain exception | 400 or 422 per contract |
| Missing `Customer`/`Product` | Service/reference lookup | 404 or domain error |
| Unauthorized resource reference | Authorization | 403/404 per security policy |
| Duplicate product line | Domain or DB unique | 409 or 400 per contract |
| Version conflict | JPA optimistic locking | 409 |
| DB constraint error | Persistence exception | Classify; never expose raw SQL |
| Deadlock/lock timeout | DB/provider | Controlled retry or transient error |

These are **common API conventions**; JPA does not dictate HTTP status codes.

### 27.1. Reading Field Paths from `ConstraintViolation`

```java
for (ConstraintViolation<?> violation : errors) {
    String path =
        violation.getPropertyPath().toString();

    String message = violation.getMessage();

    // Translate into controlled API error.
}
```

Example paths:

```text
items[1].quantity
lines[2].product
reference
```

Exact paths depend on validation target and container element constraints.

### 27.2. Never Return Stack Traces or Raw SQL to Clients

DB constraint errors may expose table names, column names, SQL, and sensitive data. Normalize into intentional messages and log internally per security policy.

### 27.3. Never Swallow Exceptions Inside a Transaction

Wrong:

```java
try {
    em.flush();
} catch (PersistenceException ex) {
    log.warn("Will continue");
}
tx.commit();
```

After a persistence error, the transaction may be rollback-only/uncommittable. Roll back per transaction policy instead of continuing with an uncertain in-memory graph.

## 28. Pre-Remove Validation Differs from Pre-Persist Validation

Creation may require complete fields, whereas deletion obeys different rules:

- Cannot delete a paid Order.
- Cannot delete a referenced Product if forbidden by policy.
- Cannot delete a Customer with active orders.
- When deleting an Order, which child entities are deleted vs. retained?

These are **operation business rules**, not mere field constraints.

### 28.1. `@PreRemove` Is Not the Only Place to Check Deletion Rights

`@PreRemove` runs during JPA removal, yet user authorization and cross-aggregate checks belong in the service.

### 28.2. JPA `CascadeType.REMOVE` Differs from `orphanRemoval`

- `CascadeType.REMOVE`: propagates `remove(parent)` to matching children.
- `orphanRemoval = true`: deletes children detached from an owning relationship.
- `@Valid`: validation traversal, performs no deletion.
- DB `ON DELETE CASCADE`: SQL-level database action, separate from JPA cascade.

### 28.3. Do Not Let Default Validation Block Cleanup of Legacy Records

An old entity violating a newer constraint may still need deletion. Design validation groups/policies around lifecycle operations instead of forcing every pre-remove through create/submit checks.

## 29. To-One and To-Many Relationships Have Distinct Validation Needs

### 29.1. `@ManyToOne`

Example `OrderLine → Product`:

- Non-null reference.
- ID exists.
- Valid FK.
- Matching tenant/ownership.
- Do not cascade REMOVE to shared `Product`.
- `Product` data fresh enough for business rules.

### 29.2. `@OneToOne`

Example `Order → ShippingAddressEntity`:

- Is 1:1 mandatory?
- Which side owns the FK?
- Does a unique constraint enforce 1:1 uniqueness?
- Should new targets cascade persist?
- Can one Address be linked to two Orders?
- If optional, is null valid in the current state?

### 29.3. `@OneToMany`

Example `Order → Lines`:

- Can the collection be empty?
- Can the list contain nulls?
- Are duplicate business keys permitted?
- Does every child backlink point to the parent?
- Do cascade persist/merge/remove match ownership?
- Is `orphanRemoval` appropriate?
- Is the collection too large to validate in full on every update?

### 29.4. `@ManyToMany`

Example `Student ↔ Courses`:

- Are duplicate links prevented?
- Does the join table have a unique pair constraint?
- Do both entity types have independent lifecycles?
- Could cascade REMOVE delete a shared entity?
- Does the link carry attributes like `enrolledAt` or `grade`? If so, model an **association entity** instead of direct `@ManyToMany`.

### 29.5. `@Embedded` and `@ElementCollection`

Value objects and element collections are also part of aggregate structure:

- `@Embedded` `ShippingAddress`: are zip/country/city mutually consistent?
- `@ElementCollection` tags: are counts and uniqueness valid?
- Should `@Valid` traverse embedded objects?
- Are value objects immutable and validated in constructors/factories?

Do not limit "object graph" thinking solely to entity-to-entity associations.

## 30. `@Embedded` Case: Validating Value Objects

Example `ShippingAddress`:

```java
@Embeddable
public class ShippingAddress {

    @NotBlank
    private String country;

    @NotBlank
    private String city;

    @NotBlank
    private String street;

    protected ShippingAddress() {}

    public ShippingAddress(
            String country,
            String city,
            String street) {

        if (country == null || country.isBlank()
                || city == null || city.isBlank()
                || street == null || street.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid shipping address"
            );
        }

        this.country = country;
        this.city = city;
        this.street = street;
    }
}
```

In `Order`:

```java
@Valid
@Embedded
private ShippingAddress shippingAddress;
```

If `ShippingAddress` is required only when `SUBMITTED`, use a domain transition check or class-level constraint; do not place `@NotNull` in `Default` if drafts are allowed to omit the address.

### 30.1. `@Embedded` Is Not an Independent Child Entity

An embeddable lacks its own identity and lifecycle unlike `OrderLine`. It is stored as part of the owner per mapping. Validating it naturally cascades from the aggregate root.

### 30.2. Immutable Value Objects Reduce Invalid States

When `Address` can only be constructed through a validating constructor/factory, invalid states cannot easily arise in normal application code. Still, JPA needs compatible construction/mapping and legacy DB rows may be dirty, so Bean Validation and DB constraints remain useful.

## 31. Why Not Validate the Entire Database Graph on Every Save?

A `PurchaseOrder` may reach:

```text
Order
  -> Customer
      -> all Orders
           -> all Lines
                -> Product
                    -> Categories
                         -> Products
```

Putting `@Valid` on every association turns one validation pass into an unbounded graph crawl.

### 31.1. Define Validation Boundaries

For Order creation:

- Validate the `Order` root.
- Validate new `OrderLine`s owned by the `Order`.
- Verify `Customer`/`Product` references with purposeful business queries.
- Never cascade-validate all `Customer` orders or `Product` categories.

### 31.2. Avoid Hidden Queries Inside Validators

If a class-level constraint reads `order.getCustomer().getOrders()` or `product.getInventoryBalances()` across `LAZY` associations, validation triggers extra SQL.

### 31.3. Keep Validation Costs Observable

In production, monitor:

- Number of fields/objects validated.
- Object graph depth.
- SQL queries triggered during validation.
- Endpoint p95 latency.
- Heap usage on large collections.
- Any validators performing queries or external I/O.

A logically correct graph validator that loads 50,000 associations every time an Order name changes still needs redesign.

## 32. Layer Unit Tests and Integration Tests Separately

### 32.1. Unit Tests for Domain Methods

Using transient `Order`/`Product`/`Customer` fixtures, verify:

- `addLine` creates a child with the right parent.
- Duplicate `Product` is rejected.
- Quantity `0` is rejected.
- Empty `Order` cannot be submitted.
- Lines cannot be edited after submit.
- `removeLine` removes from `List` and clears owning side.
- Service/domain tenant checks behave properly with appropriate test fixtures.

Unit tests need no database for pure Java invariants.

### 32.2. Unit Tests for Bean Validation

Build a `Validator` with the chosen implementation, validate an `Order` graph with an invalid child quantity, and assert the expected violation.

Do not unit-test `new OrderLine(...)` alone expecting that to verify automatic JPA validation; they are distinct mechanisms.

### 32.3. Integration Tests for JPA Mapping and DB Constraints

Using a provider and DBMS close to production:

1. Persist an `Order` with two `Lines`.
2. Commit the transaction.
3. Open a fresh `EntityManager`.
4. Query `Order`/`Lines`.
5. Assert `line.order.id == order.id`.
6. Assert `order_id` and `product_id` are stored accurately.
7. Attempt inserting duplicate `(order_id, product_id)` and verify DB rejection.
8. Attempt an invalid `Product` reference and verify FK failure.
9. Remove a `Line` with `orphanRemoval`, commit, and verify the row is deleted.
10. Verify automatic Bean Validation if the project enables `validation-mode`.

### 32.4. Concurrency Integration Tests

Two concurrent transactions:

- Both add the same `Product` to an `Order`.
- Both reserve inventory for a `Product`.
- One deletes a `Product` while the other creates an `OrderLine`.
- One updates version while the other edits the `Order`.

Verify constraints, locking, and final transaction outcomes—not merely "`Validator` passed."

### 32.5. Test Case Matrix

| Test Case | Expected Outcome |
| --- | --- |
| DTO missing `customerId` | Request validation fails |
| DTO empty `items` | Fails if endpoint creates submitted orders |
| Line `quantity = 0` | Validation/domain rejection |
| Nonexistent `Product` ID | Service rejects and/or DB FK protects |
| `Product` from another tenant | Service rejects |
| Inactive `Product` | Service rejects |
| Duplicate `Product` in request | Rejected or merged per policy |
| `Child.order` null when complete graph required | Graph/domain validation fails |
| `Child.order` points to another `Order` | Graph validator fails |
| `DRAFT` order with no lines | Valid if domain permits |
| `SUBMITTED` order with no lines | Domain/group validation fails |
| Orphan line removed | DB `DELETE` runs per lifecycle |
| Partial payload omitting lines | Does not accidentally delete children |
| Two writers insert same `Product` line | Unique constraint blocks duplicate |
| Update `Order` with stale version | Optimistic conflict handled properly |
| Bulk `UPDATE` outside entity path | Dedicated audit/validation strategy applies |
| Unloaded `LAZY` collection | Never assume auto-validation walked whole graph |

### 32.6. Tests Must Inspect Committed State

A transaction can pass `flush()` and fail `commit()` for another reason. Integration tests should verify database state in a fresh `EntityManager`/transaction after the test transaction ends.

## 33. Common Mistakes When Validating Object Graphs

### Mistake 1 — Using `@NotNull` Alone and Concluding the Relationship Is Valid

A non-null reference does not guarantee the row exists, belongs to the right tenant, is active, or belongs to the parent.

### Mistake 2 — Thinking `@Valid` Persists Children

`@Valid` is validation cascade, not JPA `CascadeType.PERSIST`.

### Mistake 3 — Thinking `cascade=PERSIST` Validates Children

Persistence cascade does not replace explicit or cascaded Bean Validation.

### Mistake 4 — Adding Child Only to `parent.lines`

The owning side `line.order` remains null and the FK fails.

### Mistake 5 — Setting Only `line.order`

The inverse-side collection in memory becomes inconsistent.

### Mistake 6 — Letting Controllers Mutate Collections Directly

Easily breaks invariants, `orphanRemoval`, or state transitions.

### Mistake 7 — Assuming Generated IDs Must Exist Before `persist`

A transient graph can be valid even while `@GeneratedValue` IDs are still null.

### Mistake 8 — Accepting Price and Status from the Client to Build Entities

Leads to mass assignment and price/authorization bypasses.

### Mistake 9 — Using `getReference` as an Existence Check

Proxies/references do not necessarily query the DB immediately.

### Mistake 10 — Failing to Check Duplicates by Business Key

`List` permits duplicates; JPA does not infer that a `Product` can have only one line.

### Mistake 11 — Checking Uniqueness Only with `SELECT`

Two transactions can both see it absent. A unique constraint or concurrency strategy is required.

### Mistake 12 — Putting `@NotEmpty` on Collections in Every State

Breaks empty `DRAFT`s if business allows empty drafts.

### Mistake 13 — Putting `@Valid` on Both Sides of Associations Everywhere

Causes broad traversal, unwanted lazy loading, and unpredictable costs.

### Mistake 14 — Custom Validators Querying the DB per Child

Causes N+1 queries, context coupling, and still fails to prevent races.

### Mistake 15 — Failing to Distinguish Bean Validation Exceptions from SQL Constraint Violations

Errors from different layers must be classified and normalized separately.

### Mistake 16 — Calling `merge` on Partial DTOs

Omitted collections may be interpreted as deleting children.

### Mistake 17 — Cascading `REMOVE` from `OrderLine` to Shared `Product`

Can delete or corrupt shared catalog records outside the aggregate.

### Mistake 18 — Treating `orphanRemoval` as a Validation Rule

Orphan removal controls child deletion lifecycles, not business permissions.

### Mistake 19 — Assuming Validation Pass Equals Commit Success

SQL, FKs, unique keys, concurrency, or transactions can still fail.

### Mistake 20 — Skipping Database Constraints Because Java Validated

External writers and concurrent transactions bypass application-level checks.

### Mistake 21 — Putting All Business Rules in `@PrePersist`

Callbacks are unsuitable for multi-aggregate queries, network I/O, or transaction coordination.

### Mistake 22 — Validating Only Object Fields, Skipping Tenant/Ownership

Exposes cross-tenant references and IDOR vulnerabilities.

### Mistake 23 — Ignoring Stale L1 State After Bulk Updates

Bulk JPQL DML does not automatically sync already-loaded managed entities like entity-level updates.

### Mistake 24 — Failing to Define `Product` Price Snapshot Semantics

If clients supply `unitPrice` or `Product` prices change mid-flow, totals violate business policy.

### Mistake 25 — Unit-Testing Object Graphs Without Testing Persistence Mapping

Valid Java graphs do not prove FKs, cascades, `orphanRemoval`, uniqueness, or flush/commit work properly.

## 34. Practice Exercises

### Exercise 1 — Choosing the Validation Layer

Request has `quantity = -2`.

**Answer:** DTO `@Min(1)` and domain constructor/method reject early; DB `CHECK` continues protecting data for other writers.

### Exercise 2 — Does `Product` Exist?

`productId != null`, yet the `Product` was deleted.

**Answer:** `@NotNull` on ID checks no DB table. The service resolves `Product` per use case; the DB FK is the final guard.

### Exercise 3 — Broken Bidirectional Link

`order.lines.contains(line) == true`, yet `line.order == null`.

**Answer:** Inconsistent graph; use a helper updating both sides. With `mappedBy="order"`, `line.order` owns the FK.

### Exercise 4 — `@Valid` Only

An `Order` has new lines, while `@OneToMany` has no cascade persist.

**Answer:** `@Valid` does not insert children. Configure appropriate cascades or persist each child deliberately.

### Exercise 5 — `CascadeType.PERSIST` Only

An `Order` has a child with `quantity = 0` and no `@Valid` on the traversal path.

**Answer:** Cascade persist does not make root Bean Validation traverse children. Protect via constructors/domain rules, `@Valid`, or DB `CHECK`.

### Exercise 6 — Duplicate `Product`

An `Order` has two lines with `productId = 101` when policy allows only one.

**Answer:** Check with a `Set` in request and aggregate, backed by `UNIQUE(order_id, product_id)` in the DB.

### Exercise 7 — Empty Draft

Can a `DRAFT` Order with no lines be persisted?

**Answer:** Depends on the domain. If empty drafts are allowed, do not put `Default` `@NotEmpty` blocking all inserts; validate on submission via groups or rules.

### Exercise 8 — Empty Submitted Order

An `Order` is in `SUBMITTED` status with empty `lines`.

**Answer:** Domain transitions or class-level/group validation must reject it. Single-row DB `CHECK`s on parent tables cannot easily enforce "at least one child row."

### Exercise 9 — Tenant Mismatch

A `tenant A` Order references a `tenant B` Product.

**Answer:** Service/domain must reject it; the DB needs composite tenant FKs or equivalent schema rules to enforce cross-tenant integrity at constraint level.

### Exercise 10 — `getReference`

`em.getReference(Product.class, 999L)` returns an object.

**Answer:** Does not prove `Product#999` exists. Verify explicitly as required and enforce with FKs.

### Exercise 11 — Partial Update

Payload carries only `reference`, and code merges a detached `Order` with `lines=[]`.

**Answer:** Risks wiping/altering the collection. Load the managed `Order` and apply explicit field updates.

### Exercise 12 — Orphan Removal

A user deletes a line after the `Order` is `SUBMITTED`.

**Answer:** Check business transitions and authorization before removing; `orphanRemoval` does not know deletion is forbidden.

### Exercise 13 — Uniqueness Race

Two requests simultaneously add `Product#101` to `Order#500`.

**Answer:** Java validation is insufficient under concurrency. `UNIQUE` constraints and transaction/version/locking strategies provide final protection.

### Exercise 14 — `LAZY` Graph

A graph validator calls `order.getLines()` across 1,000 uninitialized `LAZY` orders.

**Answer:** Risks N+1 queries and performance degradation; bound validation scope and align fetch plans with the use case.

### Exercise 15 — Price Snapshot

A client passes a `unitPrice` lower than the `Product`'s current selling price.

**Answer:** Never trust client prices. The service resolves price per domain policy and stores the confirmed snapshot.

### Exercise 16 — Bulk Update

A JPQL bulk `UPDATE` changes the status of 1,000 Orders.

**Answer:** Do not assume per-entity lifecycle callbacks or Bean Validation run. Handle validation, auditing, transactions, and persistence context/cache state separately.

### Exercise 17 — Transaction Failure After Validation

`validator.validate(order)` returns an empty set, yet `em.flush()` hits an FK violation.

**Answer:** Java validation does not replace DB constraints. Roll back and return an appropriate error without treating the order as saved.

### Exercise 18 — `@Embedded`

`ShippingAddress` has an empty `city`.

**Answer:** Validate via `@NotBlank` on the embedded class, `@Valid` when cascading, validating constructors/factories, and DB constraints per mapping.

## 35. Self-Check Questions

**1. How does object graph validation differ from field validation?**

Graph validation also checks relationships between objects, child collections, and aggregate invariants, rather than isolated scalar values alone.

**2. Does `@NotNull` on `@ManyToOne` guarantee the referenced row exists?**

No. It checks only that the Java reference is non-null; FKs, services, and the database cover existence.

**3. How do `optional = false` and `nullable = false` differ from `@NotNull`?**

They are JPA relationship/schema metadata; `@NotNull` belongs to Bean Validation.

**4. Does `@Valid` execute SQL `INSERT` for children?**

No.

**5. Does `CascadeType.PERSIST` fix both sides of a bidirectional association?**

No.

**6. In a bidirectional `OneToMany`/`ManyToOne`, which side usually owns the FK?**

The `@ManyToOne` side carrying `@JoinColumn`, which is `OrderLine.order` in our example.

**7. Why provide `addLine`/`removeLine` helpers?**

To keep parent/child references and business invariants synchronized on every mutation.

**8. When can `@NotEmpty` on `lines` be wrong?**

When `DRAFT` orders are allowed to have zero lines yet a `Default` constraint forbids all empty collections.

**9. Why use validation groups?**

To select constraint subsets matching a specific use case or state, such as validating at submission.

**10. What conditions suit class-level constraints?**

Rules comparing multiple fields or children of the same object, such as consistency or duplicate product IDs.

**11. Why avoid querying the database inside every custom validator?**

Causes N+1 queries, context coupling, and fails to eliminate commit-time races.

**12. What problems can placing `@Valid` on both ends of associations cause?**

Complex traversal, unwanted lazy loading, and hard-to-bound costs; Bean Validation handles cycles, not architectural scope.

**13. Does `getReference()` always query the DB immediately?**

No.

**14. Is a null `@GeneratedValue` ID before `persist` necessarily an invalid graph?**

No; a valid transient aggregate normally lacks a database ID yet.

**15. What is `orphanRemoval` used for?**

Deleting child entities when detached from their owning association per mapping.

**16. Why not cascade `REMOVE` from `OrderLine` to `Product`?**

`Product` is shared, has an independent lifecycle, and is not owned by the order line.

**17. Why are DTOs safer than deserializing directly into entities?**

Restricts client-editable fields and avoids forged graphs or unintended merge effects.

**18. Does passing validation guarantee commit succeeds?**

No. DB constraints and concurrency conflicts can still fail.

**19. What does a `UNIQUE` constraint protect that Java checks cannot?**

Concurrent inserts and writers bypassing Java validation.

**20. When is `@Version` needed?**

When stale updates must be detected under entity concurrency policies; it does not replace multi-row invariants.

**21. If `Product.active = true` in the service, does that stay true until commit?**

Not automatically; use transactions, isolation, locking, or versioning per business rules.

**22. Does a JPQL bulk `UPDATE` trigger `@PreUpdate` on each entity?**

Not via normal managed-entity lifecycles.

**23. When Bean Validation integrates with JPA, where can errors appear?**

During persist/update lifecycle handling, flush, or commit depending on provider and transaction boundaries.

**24. Does `@Valid` on `Order.lines` guarantee every unloaded `Line` in the DB is validated?**

No; traversability, lazy state, and fetch plans determine what data is loaded and validated.

**25. Why check tenant when linking a `Product`?**

A valid FK does not mean the `Product` belongs to the caller's tenant or is authorized.

**26. Should a class-level validator call a payment gateway?**

No. External calls belong in explicit workflows addressing transactions and idempotency.

**27. How do Bean Validation violations differ from SQL constraint violations?**

One comes from validation metadata on Java objects; the other comes from database constraints during SQL execution.

**28. Why test against a real database?**

To verify owning sides, cascades, FKs, `UNIQUE`, `CHECK`, `orphanRemoval`, flush/commit, and concurrency.

**29. When should `@Embedded` be used?**

To map a value object owned by the parent entity, optionally paired with `@Valid` to validate its fields.

**30. What is the single most important principle?**

Build object graphs through domain methods, validate at the right layers and boundaries, and rely on transactions and DB constraints to protect integrity when persisting.

## 36. End-to-End Scenario: Confirming an Order Across Multiple Validation Layers

Suppose a business workflow requires:

- Client sends only `customerId`, `Product` IDs, and `quantity`.
- `Customer` and `Product`s must exist, be active, and belong to the same tenant.
- `OrderLine` must link to the right parent.
- No duplicate `Product`s.
- `Order` can be submitted only if non-empty.
- Prices come from the server.
- Transactions protect consistency under concurrent changes.
- Retrying an uncertain request must not create duplicate orders.

### 36.1. Recommended Flow

```text
POST /orders
    |
    v
Authentication + tenant/permission context
    |
    v
DTO validation
    |
    +-- customerId != null
    +-- items not empty
    +-- quantity >= 1
    +-- distinct product IDs
    |
    v
BEGIN TRANSACTION
    |
    v
Find Customer + Products
    |
    +-- exists
    +-- same tenant
    +-- active / eligible
    |
    v
Construct PurchaseOrder (DRAFT)
    |
    +-- addLine() sets OrderLine.order
    +-- Product refs are existing, not cascaded
    +-- price snapshot from server
    |
    v
order.submit()
    |
    +-- at least 1 line
    +-- associations consistent
    +-- allowed status transition
    |
    v
Bean Validation (root + @Valid children)
    |
    v
em.persist(order)
    |
    +-- cascade PERSIST to new lines
    |
    v
flush
    |
    +-- foreign keys
    +-- NOT NULL / CHECK
    +-- UNIQUE(order_id, product_id)
    |
    v
COMMIT
    |
    +-- success -> response
    |
    +-- failure -> rollback and
                   classified error/retry policy
```

### 36.2. Request Idempotency

If a caller times out after the server possibly committed and resends the request, the "validate and create order" flow may run twice. Production systems often require an **idempotency key** or unique business request ID with a `UNIQUE` constraint to prevent duplicate orders.

This differs from single-pass graph validation, yet is vital for write integrity under HTTP retries.

### 36.3. Validating All Children Does Not Mean Locking the Entire Product Catalog

Checking active status and snapshot price may fit the use case, whereas checkout/inventory may require stricter rules. Do not blindly pessimistic-lock all `Product` rows just because `@Valid` validates `OrderLine`s.

### 36.4. Postconditions After Commit

- `PurchaseOrder` references a `Customer` in the same tenant.
- Each `OrderLine` links to the right `Order` via FK.
- No duplicate `Product`s per business key.
- Quantities and prices satisfy constraints.
- A `SUBMITTED` order has valid lines.
- Zero partial inserts if the transaction rolls back.
- Concurrent operations violating invariants are blocked by the DB/transactions.
- API responses reflect committed transactions, not merely in-memory objects.

## 37. Conclusion

**Validating relationships and object structures before saving** in JPA is a multi-layered responsibility. `@NotNull` and `@Valid` are helpful tools, yet they do not repair bidirectional associations, persist children, verify external DB references, protect uniqueness under concurrency, or replace transactions and database constraints.

A solid strategy:

1. **Accept inputs via DTOs/commands**, preventing clients from assembling or merging arbitrary entity graphs.
2. **Construct aggregates via controlled methods** like `addLine()`/`removeLine()`, keeping owning and inverse sides consistent.
3. **Separate `@Valid` from JPA cascades**: validation traversal is not lifecycle propagation.
4. **Use field constraints, validation groups, and class-level validators** for rules suited to the in-memory graph.
5. **Bound graph traversal** to avoid unwanted lazy loading, N+1 queries, and validating unrelated aggregates.
6. **Resolve and check referenced entities** inside transactional services: existence, tenant, authorization, status, and pricing policies.
7. **Keep `FK`, `UNIQUE`, `CHECK`, and `NOT NULL` in the database** to catch failures Java checks cannot prevent concurrently.
8. **Choose transaction, version, and locking strategies matching each invariant** rather than treating pre-persist validation as atomic.
9. **Be cautious with merging partial graphs, `orphanRemoval`, and bulk DML**, as they bypass or alter normal validation assumptions.
10. **Test both in-memory object graphs and real persistence**, covering flush, commit, concurrency, and invalid-data paths.

The goal is not merely "Bean Validation returned zero errors," but **a domain-consistent graph mapped accurately by JPA and persisted durably by the database without breaking invariants under concurrent requests**.
