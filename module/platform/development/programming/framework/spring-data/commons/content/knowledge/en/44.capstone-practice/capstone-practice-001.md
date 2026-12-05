# Designing the Customer–Product–Order Model and Repository Contracts

## 1. Practice Objectives

In the **Capstone Practice** chapter of **SPRING_DATA_COMMONS**, this lesson designs a small ordering system to connect the domain model with repository contracts.

The focus is on deciding:

- Which objects are aggregate roots and have their own repositories.
- Which data is a reference and which data is a snapshot.
- Which invariants must be maintained within an order.
- Which result types and repository operations each use case requires.
- Which parts belong to the Commons abstraction and which must be handled by the store module.

This practice does not require using every Spring Data API. A good design chooses the appropriate abstractions and can explain the capabilities of the selected store.

The target outcome is a model with clear rules and interfaces specific enough to implement and test, rather than just three classes with getters/setters and three unrestricted CRUD repositories.

## 2. Business Scope and Initial Decisions

The system needs to support:

1. Registering and looking up customers.
2. Creating, updating, and discontinuing products.
3. Creating a draft order for an active customer.
4. Adding products to an order at the price captured when the line is added.
5. Confirming a valid order.
6. Cancelling an order according to status transition rules.
7. Viewing order details and a customer's order list.

The rules chosen for this exercise:

| Rule | Decision |
| --- | --- |
| Customer email | Has a normalized `emailKey` according to application policy and must be unique |
| Product SKU | Has a stable, unique `skuKey` |
| Currency | Each order uses a single currency |
| Historical selling price | Keep a snapshot on the order line; do not re-read the current price to recalculate past orders |
| Multiple occurrences of a product | Reject lines with duplicate `productId`; adjust quantity via a separate operation if adding more |
| Quantity | From 1 to 1000 per line in this exercise |
| Empty order | Allowed to exist in draft status, not allowed to be confirmed |
| Editing lines | Allowed only while the order is still in draft |
| Inventory and payment | Out of scope for this exercise |
| Deleting historical data | Do not delete orders simply because a customer or product becomes inactive |

The limit of 1000 and the snapshot policy are design decisions of this exercise, not Spring Data defaults.

`EmailKey` must have a clearly documented normalization rule. Do not treat lowercasing the entire email as a mandatory technical rule for every system; it must be a consciously chosen business policy.

## 3. Splitting into Three Aggregate Roots

~~~mermaid
flowchart LR
    C[Customer: aggregate root]
    P[Product: aggregate root]
    O[PurchaseOrder: aggregate root]
    L[OrderLine: order component]

    O -->|customerId and name snapshot| C
    O -->|owns lifecycle| L
    L -->|productId and product/price snapshot| P
~~~

The reference arrows do not mandate a specific relationship annotation type. This is the business model before choosing a persistence mapping.

### Customer

`Customer` manages customer identity and status. Renaming a customer does not automatically rewrite the name snapshot on all past orders.

### Product

`Product` manages SKU, name, current price, and sellability. Changing a product's price does not automatically alter previously created order lines.

### PurchaseOrder

`PurchaseOrder` manages the entire order lifecycle along with its lines. Invariants such as no duplicate products, single currency, and no confirming empty orders are enforced at the root.

### OrderLine

`OrderLine` belongs to `PurchaseOrder` and must not be updated independently to bypass order invariants.

Within the scope of this exercise, there is no public `OrderLineRepository`. Having a child table or sub-collection at the storage level does not automatically make that object an aggregate root.

## 4. Defining the Data of Each Model

### Customer

| Property | Suggested Type | Meaning |
| --- | --- | --- |
| id | UUID | Technical identifier |
| displayName | String | Current name |
| email | String | Email representation stored according to policy |
| emailKey | String | Normalized key for lookup and uniqueness |
| active | boolean | Whether new orders can be created |
| version | Long | Optimistic locking metadata if supported by the module |
| createdAt, lastModifiedAt | Instant | Auditing metadata as configured |

### Product

| Property | Suggested Type | Meaning |
| --- | --- | --- |
| id | UUID | Technical identifier |
| skuKey | String | Normalized, unique SKU key |
| name | String | Current name |
| price | Money | Current price |
| active | boolean | Whether it can be added to new order lines |
| version | Long | Concurrency metadata if supported |
| createdAt, lastModifiedAt | Instant | Auditing metadata |

### PurchaseOrder

| Property | Suggested Type | Meaning |
| --- | --- | --- |
| id | UUID | Order identifier |
| customerId | UUID | Reference to Customer |
| customerNameSnapshot | String | Name at the time of order creation |
| currency | String | Order currency |
| status | OrderStatus | Status |
| lines | List<OrderLine> | Data belonging to the aggregate |
| confirmedAt | Instant | Business confirmation timestamp |
| version | Long | Update version |
| createdAt, lastModifiedAt | Instant | Auditing metadata |

### OrderLine

| Property | Suggested Type | Meaning |
| --- | --- | --- |
| productId | UUID | Product reference |
| skuSnapshot | String | SKU at the time the line was created |
| productNameSnapshot | String | Name at the time the line was created |
| unitPrice | Money | Locked-in price for the line |
| quantity | int | Quantity |

`UUID` is the choice for this exercise. Store modules may store UUIDs in different representations; appropriate mapping and conversion are needed. Do not expect every store to auto-generate UUIDs using the same mechanism.

## 5. Distinguishing Identifiers from Business Keys

`Customer.id` and `Product.id` are used as references between aggregates. `EmailKey` and `skuKey` serve lookup and uniqueness rules.

Do not use customer name or product name as identifiers because they can change and are not unique.

A check like:

~~~java
if (customers.existsByEmailKey(emailKey)) {
    throw new DuplicateCustomerEmailException(emailKey);
}
~~~

can help provide early feedback, but it cannot protect against two concurrent requests registering the same email simultaneously.

An appropriate uniqueness mechanism is required at the store level, such as a constraint, unique index, or supported conditional operation. The application then translates actual conflicts into appropriate business outcomes.

Similarly, `version` must be mapped and participate in the proper update path. Simply having a field named `version` does not automatically enable optimistic locking.

### Pre-assigned IDs and New Entity Detection

If the application assigns a UUID before saving, a non-null ID alone does not prove the entity already exists. You must understand the module's `isNew` mechanism, the effect of `version`, and the `Persistable` option if you choose to use it.

Do not alter the design by arbitrarily omitting the ID or version just to force an insert or update branch.

## 6. The Money Value Object and Quantity Rules

Java 17 example:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.Objects;

public record Money(BigDecimal amount, String currency) {

    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        currency = currency.strip().toUpperCase(Locale.ROOT);
        if (!currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code");
        }

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount must not be negative");
        }

        amount = amount.setScale(2, RoundingMode.UNNECESSARY);
    }

    public Money plus(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount), currency);
    }

    public Money times(int quantity) {
        if (quantity < 1 || quantity > 1000) {
            throw new IllegalArgumentException("Quantity out of range");
        }
        return new Money(
                amount.multiply(BigDecimal.valueOf(quantity)),
                currency);
    }
}
~~~

This exercise uses the convention of two decimal places for practice data. The regex only validates the code format, not the product's list of allowed currencies. If the application supports multiple currencies, a specific minor-unit policy and valid code set are needed.

Do not construct `BigDecimal` from `double` for values requiring exact decimal representation in fixtures.

OrderLine:

~~~java
import java.util.Objects;
import java.util.UUID;

public record OrderLine(
        UUID productId,
        String skuSnapshot,
        String productNameSnapshot,
        Money unitPrice,
        int quantity) {

    public OrderLine {
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (skuSnapshot == null || skuSnapshot.isBlank()) {
            throw new IllegalArgumentException("Missing SKU snapshot");
        }
        if (productNameSnapshot == null || productNameSnapshot.isBlank()) {
            throw new IllegalArgumentException("Missing product name snapshot");
        }
        if (quantity < 1 || quantity > 1000) {
            throw new IllegalArgumentException("Quantity out of range");
        }
    }

    public Money subtotal() {
        return unitPrice.times(quantity);
    }
}
~~~

A Java `record` here models a value object. Support for mapping records or embedded values must be verified in the chosen module, not inferred solely from Java compilation success.

## 7. Placing Invariants on PurchaseOrder

Statuses:

~~~java
public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
~~~

State transitions for this exercise:

~~~text
DRAFT → CONFIRMED
DRAFT → CANCELLED
CONFIRMED → CANCELLED
CANCELLED cannot transition back to another status.
~~~

Refunds or inventory restoration are not modeled in this exercise because payment/inventory workflows are not yet included.

The root logic can be sketched as follows:

~~~java
public void addLine(OrderLine line) {
    requireDraft();

    if (!currency.equals(line.unitPrice().currency())) {
        throw new IllegalArgumentException("Order line currency mismatch");
    }

    boolean duplicated = lines.stream()
            .anyMatch(existing ->
                    existing.productId().equals(line.productId()));

    if (duplicated) {
        throw new IllegalStateException(
                "Product is already in the order");
    }

    lines.add(line);
}

public Money total() {
    Money total = new Money(BigDecimal.ZERO, currency);

    for (OrderLine line : lines) {
        total = total.plus(line.subtotal());
    }

    return total;
}

public void confirm(Instant confirmedAt) {
    requireDraft();

    if (lines.isEmpty()) {
        throw new IllegalStateException(
                "Cannot confirm an empty order");
    }

    this.confirmedAt = Objects.requireNonNull(confirmedAt);
    this.status = OrderStatus.CONFIRMED;
}

private void requireDraft() {
    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException(
                "Only draft orders can be modified");
    }
}
~~~

These are methods belonging to a `PurchaseOrder` that already has the fields from the design table; this is not the complete class with persistence mapping.

The root does not expose a mutable `List` for callers to invoke `add`/`remove` directly. It can return an immutable snapshot or an appropriate view so that modifications must go through invariant-preserving methods.

`confirmedAt` is the business timestamp supplied by the use case, which can be obtained from an injected `Clock`. `createdAt`/`lastModifiedAt` are auditing metadata. Do not let both the domain and auditing write to the same time field without a clear rule.

## 8. Snapshots Preserve True History

Suppose:

~~~text
P1: name = Keyboard, price = 100.00 USD.
P2: name = Mouse, price = 50.00 USD.

Order O1:
P1 × 2 → 200.00 USD.
P2 × 1 → 50.00 USD.
Total = 250.00 USD.
~~~

Later, P1 changes its name or changes its price to 160.00 USD. O1 still keeps the line price of 100.00 USD.

Do not recalculate O1 by reading the current `Product.price`.

Similarly, when a customer changes their name, `customerNameSnapshot` does not automatically change. Current information and historical information are two distinct read needs.

### When the Price Is Locked In

This exercise chooses to lock in the price when adding a line. Confirming the order preserves that snapshot.

If a real-world product requires re-checking the price at confirmation time, there must be an explicit repricing rule. Do not silently change prices using a persistence callback.

A product must be active when added to a new line according to the exercise rules. Discontinuing a product later does not automatically delete historical lines.

## 9. Repository Contracts Start from Use Cases

You do not need to expose every method of a CRUD interface if the application does not permit all those operations.

You can extend `Repository` and declare only the operations needed. For example:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

public interface CustomerRepository
        extends Repository<Customer, UUID> {

    Optional<Customer> findById(UUID id);

    Optional<Customer> findByEmailKey(String emailKey);

    boolean existsByEmailKey(String emailKey);

    <S extends Customer> S save(S customer);
}
~~~

Product:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

public interface ProductRepository
        extends Repository<Product, UUID> {

    Optional<Product> findById(UUID id);

    Optional<Product> findBySkuKey(String skuKey);

    Iterable<Product> findAllById(Iterable<UUID> ids);

    Slice<Product> findByActiveTrueAndNameContainingIgnoreCase(
            String keyword,
            Pageable pageable);

    <S extends Product> S save(S product);
}
~~~

These are illustrative contracts for modules that support the corresponding CRUD forms and derived queries. `ContainingIgnoreCase`, slicing, and result types must be verified against the real store.

If a module does not support a derived query by method name, you can preserve the business intent via an explicit implementation fragment rather than assuming absolute portability.

Do not expose `delete` just because it is available. Within the scope of this exercise, deactivation is a status change; order history must still be preserved.

## 10. Read and Write Contracts for Orders

A projection for list views:

~~~java
import java.time.Instant;
import java.util.UUID;

public interface OrderSummary {
    UUID getId();
    UUID getCustomerId();
    OrderStatus getStatus();
    Instant getCreatedAt();
}
~~~

Repository:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, UUID> {

    Optional<PurchaseOrder> findById(UUID id);

    Page<OrderSummary> findByCustomerId(
            UUID customerId,
            Pageable pageable);

    Slice<OrderSummary> findByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status,
            Pageable pageable);

    <S extends PurchaseOrder> S save(S order);
}
~~~

Properties referenced in methods and projections must exist according to the domain/mapping model. Physical column or field names may differ.

### Choosing Return Types Based on Requirements

| Use case | Contract type |
| --- | --- |
| View details of a single order | `Optional<PurchaseOrder>` |
| List requiring total count | `Page<OrderSummary>` |
| List needing only "load more" | `Slice<OrderSummary>` |
| Writing an aggregate | `save` result to obtain the effective instance/metadata |
| Iterating large datasets | Dedicated window/stream contract when required |

Do not call `findAll` and filter `customerId` in Java. Filtering conditions belong in the query.

Do not assume a projection always causes the query to fetch fewer fields; inspect the actual implementation and data. Nevertheless, projections clearly express the read intent of the use case.

### If the List Requires the Total Amount

The `OrderSummary` example does not include `total` yet because the total is currently computed from the lines in the domain.

If the list view needs the total amount, a clear design must be chosen:

- Store a computed total field and update it within the same order invariants.
- Or write a store-appropriate query/aggregation.
- Or use a read model with its own update contract.

Do not add `getTotal()` to a projection and assume the framework automatically translates any Java loop over `OrderLine` into a store-side calculation.

## 11. Using Fragments When Search Exceeds Readable Method Names

For example, searching orders by multiple optional criteria:

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderCriteria(
        UUID customerId,
        OrderStatus status,
        Instant createdFrom,
        Instant createdBefore) {
}
~~~

~~~java
public interface OrderSearch {
    Slice<OrderSummary> search(
            OrderCriteria criteria,
            Pageable pageable);
}
~~~

`OrderSearch` can be composed into the repository and implemented per module.

The contract must define:

- Whether `null` for each criterion means "do not filter" or "match null value".
- Whether time ranges are inclusive of start/end bounds.
- Default sorting.
- Maximum page size.
- Result type and available metadata.
- Behavior when criteria are invalid.

A fragment does not make a query automatically store-independent. It helps separate a clear contract from the specific implementation.

Query by Example may fit some simple filters when supported by the module, but it should not replace all range queries, joins/relationships, or aggregations.

## 12. Orchestrating the Order Creation Use Case

A reasonable flow:

~~~text
1. Validate command: customerId, currency, line list.
2. Find Customer and verify active status.
3. Collect productIds and detect duplicate lines per policy.
4. Load the required Products.
5. Reconcile requested IDs with actual results.
6. Check active status, currency, and quantity.
7. Create PurchaseOrder and OrderLine snapshots.
8. Save the root.
9. Return result based on the instance returned by save.
~~~

`findAllById` does not guarantee preserving input order or returning every requested ID. Build a map by ID and detect missing products.

Nor should you assume `findAllById` always generates a single `IN` query. Execution depends on the module and store limits.

### Transaction Boundaries

If the use case requires a transaction, place it at the appropriate service entry point and invoke it through the configured transaction mechanism. Each repository having its own transaction does not automatically make the entire use case atomic.

The transaction manager must manage the right resources. If aggregates reside across multiple stores, do not assume a single annotation creates a distributed transaction.

Reading product prices inside a transaction does not automatically resolve all concurrency issues either. This exercise chooses to snapshot the read price; if stricter rules are needed at confirmation time, design appropriate isolation, locking, or version checks.

### Concurrent Order Updates

Two requests modifying the same order simultaneously can lose updates without proper protection. When the module supports optimistic locking, map `version` and test actual conflicts.

Do not blindly retry every conflict by replaying the command without checking whether the operation is idempotent and whether price snapshots are permitted to change.

## 13. Store-Specific Mapping While Preserving Business Boundaries

| Aspect | Relational/JPA | Document | Aggregate-oriented relational such as JDBC |
| --- | --- | --- | --- |
| Root | Mapped entity | Root document | Mapped aggregate root |
| Order lines | Component/value collection or internal entity by design | Can be embedded in the order document | Aggregate component, typically represented as a child table |
| Product reference | Explicitly chosen ID or relationship | Appropriate ID/reference | Reference to another aggregate |
| Price snapshot | Column or value structure | Embedded field/document | Module-specific value mapping |
| Transaction | Per provider, manager, and database | Per store/topology capabilities | Per manager and database |
| Auditing/version | Corresponding annotation/config | Corresponding annotation/config | Corresponding annotation/config |

This table does not claim every module has the same cascade or traversal capabilities.

Do not configure deletion of `Customer`/`Product` simply because a `PurchaseOrder` is deleted. They are independent aggregates, whereas `OrderLine` belongs to the order lifecycle in this exercise.

For embedded documents, check document size and allowed line counts. For relational stores, check constraints, joins, and collection loading strategies.

`Money`, `UUID`, and `Instant` must be mapped properly. If using converters, verify both the domain value and raw representation, especially monetary precision and timestamps.

## 14. Auditing Metadata and Business Events

Auditing can populate `createdAt`, `lastModifiedAt`, and actor information depending on module capabilities.

Choose a controllable time source in tests. Do not rely on `sleep` to distinguish creation and update times.

Distinguish between:

~~~text
createdAt: record/aggregate creation metadata per policy.
confirmedAt: business timestamp when transitioning to CONFIRMED.
~~~

If adding an `OrderConfirmed` event, the root registers it upon valid state transition. Registering/publishing an event via a repository does not automatically mean the transaction has committed or that a message has been durably delivered to an external system.

This contract-design exercise does not require implementing full messaging. Simply state clearly what phase any post-confirmation side effects belong to and whether they depend on commit.

Do not put critical order validation into a callback that other write paths could bypass. Business invariants belong in the model or appropriate use case; callbacks serve clearly defined integration roles.

## 15. Fixtures and Required Evidence

Use labels `C1`, `P1`, `P2`, `O1` to describe fixtures; assign concrete UUIDs during implementation.

| Object | Data |
| --- | --- |
| C1 | Active customer |
| C2 | Inactive customer |
| P1 | Active, 100.00 USD |
| P2 | Active, 50.00 USD |
| P3 | Inactive |
| O1 | C1, P1 quantity 2 and P2 quantity 1 |

Expected total for O1 is `250.00 USD`.

After P1 changes its price, re-reading O1 must preserve the snapshot price. After C1 changes their name, the snapshot on O1 remains unchanged per exercise policy.

Key verification cases:

| Group | Verification case |
| --- | --- |
| Domain | Quantity of 0 is rejected |
| Domain | Two lines with the same `productId` are rejected |
| Domain | Mixing currencies is rejected |
| Domain | Confirming an empty order is rejected |
| Domain | Modifying lines after confirmation is rejected |
| Use case | Non-existent customer or product is clearly reported |
| Use case | Inactive customer cannot create a new order |
| Use case | Inactive product cannot be added as a new line |
| Snapshot | Changing current price/name does not rewrite history |
| Repository | Derived query returns the right customer and status |
| Repository | Projection and sorting work correctly |
| Store | `emailKey`/`skuKey` keys are protected under concurrency |
| Store | `version` detects stale updates if optimistic locking is used |
| Mapping | `Money`, `UUID`, `Instant`, and lines read/write accurately |

Unit tests with mocks are suitable for verifying service orchestration. Query derivation, mapping, constraints, and optimistic locking require integration tests against the real module/store.

## 16. Design Completion Criteria

An acceptable design must explain:

1. Why `Customer`, `Product`, and `PurchaseOrder` have separate repositories.
2. Why `OrderLine` is not modified through its own public repository.
3. Which data is snapshotted and when the snapshot is captured.
4. Which invariants live on the root and which must be checked in the use case or store.
5. Why each repository method has its chosen return type.
6. How uniqueness and concurrency are handled.
7. How store-specific mapping works along with unsupported features.
8. How to test contracts using data that differentiates failure modes.

You do not need to force every store to have the same schema or annotations. What must be preserved are the business contracts and acknowledged limitations.

An interface with many methods does not prove a good design. A method should exist because there is a use case and verified behavior for it.

## 17. Design Mistakes to Avoid

| Mistake | Consequence |
| --- | --- |
| Giving every table/document a public repository | Easy to bypass aggregate boundaries |
| Keeping only `productId` on `OrderLine` and reading current price | Old orders change when product prices change |
| Allowing callers to directly mutate `List lines` | Bypasses order invariants |
| Relying solely on `exists` to guard uniqueness | Causes race conditions on concurrent writes |
| Using a `total` getter expecting queries to aggregate automatically | No store-side execution contract |
| Returning the entire entity graph for list screens | Loads unnecessary data |
| Using `Page` when totals are unneeded without considering cost | May incur unnecessary count work |
| Using `Slice` but fabricating `totalElements` | Metadata violates the contract |
| Cascading deletes to `Customer`/`Product` | Loses independent data and history |
| Treating a pre-populated UUID as proof of an existing entity | Can trigger the wrong new-entity detection branch |
| Wrapping multiple stores in a transaction annotation without verification | Assumes atomicity without evidence |
| Mocking repositories and concluding mapping/queries are correct | Fails to exercise the infrastructure under test |

## 18. Implementation Exercise

1. Choose a store and list a table of required capabilities.
2. Implement `Customer`, `Product`, `Money`, `OrderLine`, and `PurchaseOrder` according to the invariants.
3. Write the minimal repository contracts for the stated use cases.
4. Map identifiers, value objects, audit fields, and version according to the module.
5. Implement the order creation flow with price snapshots, missing-product checks, and duplicate-line checks.
6. Implement order confirmation and status validation.
7. Write list queries with filtering, stable sorting, and appropriate projections.
8. Verify with fixtures containing control data and key concurrency cases.

The learner's deliverable should include an aggregate diagram, business rules, repository contracts, mapping choices, and corresponding test evidence.

A complete model must protect the meaning of an order over time while giving each use case a clear way to access data. Repositories are the gateway to aggregates; execution capability must still be verified on the chosen store.
