# Updating Records by Creating New Instances and Preserving Invariants

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Records were standardized in Java 16 and remain well-suited in modern Java for representing value-based data. Because record components cannot be reassigned after initialization, the natural way to update one is to create a **new instance** from the existing data and the changed values. This lesson shows how to design copy-with-changes methods, protect invariants, and safely update nested data.

## Objectives

After this lesson, you will be able to:

- Explain why records have no setters and how updates work by creating new instances.
- Write `withX(...)`-style methods to change one or more components.
- Place validation in the canonical constructor so every new instance preserves invariants.
- Update records containing collections or nested records without mutating old data.
- Use immutable transformations with Streams, Maps, and common data structures.
- Distinguish record immutability from deep immutability, thread-safety, and value equality.

## 1. Why Update a Record by Creating a New Instance?

Example record representing a product:

```java
public record Product(
        String code,
        String name,
        BigDecimal price,
        int stock
) {}
```

Components are stored in `private final` instance fields. After the constructor finishes, `price` or `stock` cannot be reassigned. Records do not generate setters, so the following is invalid:

```java
Product product = new Product(
        "P-01", "Keyboard", new BigDecimal("750000"), 12);

// Invalid: there is no setter and components cannot be reassigned.
// product.setPrice(new BigDecimal("700000"));
```

If the price needs to change, create another `Product` with the new price:

```java
Product discounted = new Product(
        product.code(),
        product.name(),
        new BigDecimal("700000"),
        product.stock()
);
```

`product` still holds the old price; `discounted` is a separate instance holding the new price. This approach is commonly called *immutable update* or *copy with changes*.

Benefits of this update style:

- Each instance maintains stable state after creation.
- There are no public setters that mutate data while bypassing validation.
- Old instances can be retained for comparison, auditing, or other calculations.
- Composes easily with Streams and value-returning transformations.
- Since components participate in `equals()`/`hashCode()`, each state is compared by its own data.

## 2. Writing `with` Methods to Create Modified Copies

Java does not automatically generate `withName`, `withPrice`, or a `with` update syntax for records. When needed, you define methods that return a new instance.

Example:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record Product(
        String code,
        String name,
        BigDecimal price,
        int stock
) {
    public Product {
        code = requireText(code, "code");
        name = requireText(name, "name");
        Objects.requireNonNull(price, "price");

        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
        if (stock < 0) {
            throw new IllegalArgumentException("stock must not be negative");
        }
    }

    public Product withName(String newName) {
        return new Product(code, newName, price, stock);
    }

    public Product withPrice(BigDecimal newPrice) {
        return new Product(code, name, newPrice, stock);
    }

    public Product withStock(int newStock) {
        return new Product(code, name, price, newStock);
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field);
        String normalized = value.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return normalized;
    }
}
```

Usage:

```java
Product original = new Product(
        "P-01", "Keyboard", new BigDecimal("750000"), 12);

Product renamed = original.withName("Mechanical Keyboard");
Product repriced = original.withPrice(new BigDecimal("700000"));
Product restocked = original.withStock(20);
```

Each `withX` method calls the constructor to create a new record. The constructor re-checks all invariants, even for unchanged components. As a result, updates always enforce the same rules as initial creation.

### 2.1. Why Not Reassign Fields Directly?

An update method inside a record cannot write `this.price = newPrice` because component fields are `final`. You should also avoid using reflection or external mechanisms to break immutability. Creating a new instance is the designed update model for records.

### 2.2. Updating Multiple Components Together

If a business operation always updates several related components together, define a method expressing that operation:

```java
public Product withPriceAndStock(BigDecimal newPrice, int newStock) {
    return new Product(code, name, newPrice, newStock);
}
```

The snippet above is an additional method inside the `Product` record from the previous section. It is useful when changing price and stock must be treated as a single unified action. Do not create methods for every possible combination; add only operations that are meaningful to consumers of the type.

### 2.3. Chaining Multiple `with` Methods

Because each method returns a new `Product`, operations can be chained:

```java
Product updated = original
        .withName("Keyboard Pro")
        .withPrice(new BigDecimal("990000"))
        .withStock(8);
```

Each step creates an intermediate instance before the next step creates another. For small records, this style is clean. If an operation must update multiple components at once, a single method like `withPriceAndStock` better expresses intent and avoids unnecessary intermediate allocations.

## 3. Enforcing Invariants via the Canonical Constructor

An *invariant* is a condition that must always hold for every valid instance. For example:

- Product code must not be blank.
- Price and quantity must be non-negative.
- Start date must not be after end date.
- Money must have a currency.
- Order status must obey domain rules.

A record can use a compact canonical constructor to validate and normalize components. This is a critical enforcement point because the constructor runs both on initial creation and whenever `withX` methods create copies.

### 3.1. Per-Component Invariants

Example `Money`:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must not be negative");
        }

        amount = amount.stripTrailingZeros();
    }

    public Money withAmount(BigDecimal newAmount) {
        return new Money(newAmount, currency);
    }
}
```

`withAmount` does not repeat its own validation checks. It delegates to the constructor, which checks non-negative amount, non-null currency, and normalizes scale.

Normalizing `BigDecimal` is only appropriate when the business domain dictates that scale is not part of the value. For monetary values, define the decimal-place and rounding policies suited to each currency before applying such normalization.

### 3.2. Multi-Component Invariants

Some rules can only be checked when inspecting multiple components together. For example, a date range:

```java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException("start must not be after end");
        }
    }

    public DateRange withStart(LocalDate newStart) {
        return new DateRange(newStart, end);
    }

    public DateRange withEnd(LocalDate newEnd) {
        return new DateRange(start, newEnd);
    }
}
```

Example:

```java
DateRange range = new DateRange(
        LocalDate.of(2026, 1, 1),
        LocalDate.of(2026, 12, 31));

DateRange nextRange = range.withStart(LocalDate.of(2026, 2, 1));

// Throws IllegalArgumentException because the new start date is after the end date.
DateRange invalid = range.withStart(LocalDate.of(2027, 1, 1));
```

`withStart` only replaces the `start` component, yet the constructor validates both `start` and `end`. If the change violates the invariant, no new instance is created. The original `range` instance remains valid and untouched.

### 3.3. Do Not Duplicate Validation in Every `with` Method

If validation exists only in `withPrice` while the public constructor performs no checks, callers can still construct invalid data through the constructor. Conversely, once the constructor validates thoroughly, `with` methods do not need to duplicate the same validation logic.

A sound rule of thumb:

1. Place invariants in the record's constructor.
2. Have every copy-creating method delegate to the constructor.
3. Add extra checks inside a `with` method only when a rule applies specifically to that transition, rather than being a general invariant.

## 4. Updating Nested Records and Collections

A record can contain other records or collections. Creating a new outer instance is not enough if inner components remain shared and mutable.

### 4.1. Copying Collections in the Constructor

Example order line:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(String sku, int quantity, BigDecimal unitPrice) {
    public OrderLine {
        Objects.requireNonNull(sku, "sku");
        sku = sku.strip();
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (sku.isEmpty() || quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }

    public OrderLine withQuantity(int newQuantity) {
        return new OrderLine(sku, newQuantity, unitPrice);
    }

    public OrderLine withUnitPrice(BigDecimal newUnitPrice) {
        return new OrderLine(sku, quantity, newUnitPrice);
    }
}
```

An order containing a list of order lines:

```java
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record Order(UUID id, List<OrderLine> lines) {
    public Order {
        Objects.requireNonNull(id, "id");
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));

        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must have at least one line");
        }
    }

    public Order withLines(List<OrderLine> newLines) {
        return new Order(id, newLines);
    }
}
```

`List.copyOf` creates a list that cannot be modified via the accessor and ignores structural changes to the source list. Since `OrderLine` is also a record containing only immutable types, the line list in this example is suitable as a snapshot.

### 4.2. Updating One Element Inside a List

To change the quantity of one order line, create a new line and then create a new `Order` with the new list:

```java
public Order withLineQuantity(String sku, int newQuantity) {
    Objects.requireNonNull(sku, "sku");

    List<OrderLine> updatedLines = new ArrayList<>(lines);
    boolean found = false;

    for (int i = 0; i < updatedLines.size(); i++) {
        OrderLine line = updatedLines.get(i);

        if (line.sku().equals(sku)) {
            updatedLines.set(i, line.withQuantity(newQuantity));
            found = true;
            break;
        }
    }

    if (!found) {
        throw new IllegalArgumentException("Unknown SKU: " + sku);
    }

    return new Order(id, updatedLines);
}
```

This is an additional method inside the `Order` record from the previous section. It requires imports `java.util.ArrayList`, `java.util.List`, and `java.util.Objects`. The temporary list is mutated locally, while the old `Order`'s `lines` remains untouched. When constructing the new `Order`, the constructor applies `List.copyOf` and checks invariants again.

If a SKU can appear multiple times and all matching lines should be updated, remove `break` and define aggregation rules clearly. If SKUs must be unique, enforce that invariant in `Order`'s constructor.

### 4.3. Stream-Based Version

For straightforward transformations, you can build the new list with a Stream:

```java
List<OrderLine> updatedLines = order.lines().stream()
        .map(line -> line.sku().equals(targetSku)
                ? line.withQuantity(newQuantity)
                : line)
        .toList();

Order updatedOrder = order.withLines(updatedLines);
```

`map` returns a new line at the target position and keeps the remaining lines as-is. `Stream.toList()` from Java 16 returns an unmodifiable list; `Order`'s constructor still copies to guard its own invariants.

If an error must be thrown when the SKU does not exist, check beforehand with `anyMatch` or use a loop that searches and builds the list in one pass. Do not silently return the old order if business rules require the SKU to exist.

### 4.4. Shallow vs. Deep Immutability

`List.copyOf` only copies the list structure; it does not deep-copy individual elements. If a record holds `List<MutableItem>`, callers can still invoke mutating methods on each `MutableItem`.

Options:

- Prefer immutable elements, such as other records holding only immutable types.
- Transform mutable elements into snapshot records when constructing the list.
- If holding mutable objects is unavoidable, provide a controlled API and do not claim the object graph is deeply immutable.

A record can only be considered deeply immutable when all state observable through its components is also immune to unintended mutation.

## 5. Updating Records Inside Stream Pipelines

Because `with` methods return new instances, they can be used directly inside `map` to transform lists:

```java
List<Product> repriced = products.stream()
        .map(product -> product.withPrice(
                product.price().multiply(new BigDecimal("0.95"))))
        .toList();
```

Each input element produces a new `Product` with a 5% price reduction. The source list and old `Product` instances remain untouched. The constructor continues checking the new price against invariants.

### 5.1. Updating Only Elements Matching a Condition

```java
List<Product> restocked = products.stream()
        .map(product -> product.stock() < 5
                ? product.withStock(20)
                : product)
        .toList();
```

Elements not matching the condition keep their existing reference. This is safe when `Product` and all its components are immutable. If components contain mutable state, keeping existing references may cause two lists to share the same mutable object.

### 5.2. Transforming and Then Sorting

```java
List<Product> result = products.stream()
        .map(product -> product.withPrice(
                product.price().multiply(new BigDecimal("0.90"))))
        .sorted(Comparator.comparing(Product::price))
        .toList();
```

The pipeline applies price updates using new instances, then sorts by the updated price. The comparator reads the accessor of the newly created records.

### 5.3. Avoid Using Side Effects to Update Records

Do not try to mutate records inside `forEach` or store results into shared variables merely to mimic setters. Streams work best as value-transforming pipelines; `map` directly expresses creating new data.

If you need to update a mutable collection managed by another class, perform that update at the appropriate boundary. Each record itself should still be constructed fresh and maintain invariants via its constructor.

## 6. Updating Values in a `Map`

Records are often used as `Map` values. When data changes, create a new value and replace the entry:

```java
Map<String, Product> productsByCode = new HashMap<>();
productsByCode.put("P-01", original);

productsByCode.computeIfPresent(
        "P-01",
        (code, current) -> current.withStock(current.stock() + 5)
);
```

`computeIfPresent` receives the current value and returns the replacement value. `withStock` creates a new `Product`; the old `Product` instance does not change.

If a record is used as a **key**, values participating in equality/hash code must not change after insertion into the map. Records prevent reassigning components, yet mutable components can still shift a key's hash. If a logical key changes, remove the entry under the old key and insert an entry with the new key, or design the key with immutable types.

Immutable key example:

```java
import java.util.HashMap;
import java.util.Map;

record ProductKey(String warehouse, String sku) {}

class InventoryIndex {
    private final Map<ProductKey, Integer> stockByKey = new HashMap<>();

    void moveStockKey() {
        ProductKey oldKey = new ProductKey("WH-01", "P-01");
        stockByKey.put(oldKey, 10);

        Integer quantity = stockByKey.remove(oldKey);
        ProductKey newKey = new ProductKey("WH-02", "P-01");

        if (quantity != null) {
            stockByKey.put(newKey, quantity);
        }
    }
}
```

Keys are replaced via remove and put. There is no "in-place key mutation" operation in `HashMap`.

## 7. Distinguishing `with` Methods, Factories, and Builders

For records, different ways of creating new instances serve distinct purposes:

| Approach | Purpose | When to use |
|---|---|---|
| Canonical constructor | Create an instance and enforce all invariants | Every creation or copy |
| Hand-written `withX(...)` | Create a copy changing a few components | Small updates with clear meaning |
| Factory method | Create an instance using a named rule or preset | Multiple creation paths or hiding the constructor |
| Builder | Collect many optional parameters before building | Complex inputs, many optional fields, or step-by-step APIs |

Records do not automatically generate builders or withers. Avoid adding a builder merely because a record has several components; if all components are required and the constructor is clear, the canonical constructor is usually enough.

Factory example:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record Percentage(BigDecimal value) {
    public Percentage {
        Objects.requireNonNull(value, "value");
        if (value.compareTo(BigDecimal.ZERO) < 0
                || value.compareTo(new BigDecimal("100")) > 0) {
            throw new IllegalArgumentException("Percentage must be 0..100");
        }
    }

    public static Percentage zero() {
        return new Percentage(BigDecimal.ZERO);
    }

    public Percentage withValue(BigDecimal newValue) {
        return new Percentage(newValue);
    }
}
```

`zero()` expresses a named creation path; `withValue` expresses updating from an existing value. Both pass through the constructor and enforce the same invariant.

## 8. Equality, `hashCode`, and Copy Lifecycle

A record generates `equals()` and `hashCode()` from all components. When a component changes, the new instance is typically not equal to the old instance:

```java
Product before = new Product(
        "P-01", "Keyboard", new BigDecimal("750000"), 12);

Product after = before.withStock(20);

System.out.println(before.equals(after)); // false
System.out.println(before.stock());        // 12
System.out.println(after.stock());         // 20
```

This makes sense for value objects and snapshots. However, if a type represents an entity with its own identity where equality relies solely on ID, a record may be unsuitable because default equality checks every component. In such cases, a regular class lets you design identity-based equality and manage a mutable lifecycle.

Do not keep a record inside a `HashSet` or as a `HashMap` key if components participating in hashing can change indirectly. The record itself prevents component reassignment, yet components referencing mutable collections or mutable objects can still change.

## 9. Limitations to Keep in Mind

### 9.1. Creating New Instances Does Not Automatically Guarantee Thread-Safety

An immutable record with immutable components is safer to share across threads because its state does not change. However, updating a shared reference still requires appropriate synchronization.

For example, two threads reading the current value and writing two new instances can overwrite each other's updates if the shared reference is not managed properly. Use transactions, locks, or atomic mechanisms such as `AtomicReference.updateAndGet` when atomic updates are required. Do not conclude that all operations on collections or Maps holding records are automatically thread-safe.

### 9.2. Creating Copies Can Incur Allocations

Every `with` method allocates a new instance. For small records and typical updates, this is usually clean and predictable. When processing very high data volumes, benchmark with realistic workloads before optimizing. Do not switch to mutable objects solely on the assumption that allocation will be a bottleneck.

### 9.3. Do Not Turn a Record into a Mutable Entity Using Mutable Components

Putting an `AtomicInteger`, mutable `Date`, modifiable collection, or mutable entity inside a component does not make the record an immutable object. Choose immutable component types or apply defensive copying. For date/time data, prefer `java.time` types such as `LocalDate`, `Instant`, and `YearMonth`.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Expecting a record to have setters | Cannot mutate components | Write `withX` methods returning new instances |
| Writing validation only inside `with` methods | Constructor can still create invalid instances | Place invariants in the canonical constructor |
| `with` method omits a component | Copy accidentally loses existing data | Forward all unchanged components |
| Using a mutable `List` directly as a component | Data can be mutated from outside | Copy using `List.copyOf` |
| Thinking `List.copyOf` is a deep copy | Mutable elements still change | Use immutable elements or convert to snapshots |
| Mutating a record key after inserting into a `Map` | Hash/equality may shift if components are mutable | Use immutable keys; remove/put when logical key changes |
| Using a record for an entity with a mutable lifecycle | All-component equality may not fit | Consider a class managing identity and state |
| Assuming new instances imply thread-safety | Shared references can still race | Use proper synchronization/atomic updates |

## 11. Design Checklist

Before adding update methods to a record, verify:

1. Does the method return a new instance while leaving the old instance untouched?
2. Are all unchanged components passed along completely?
3. Does the canonical constructor check all invariants?
4. Have collection components been defensively copied?
5. Are elements inside collections immutable?
6. Does the `with` method represent a clearly named domain operation?
7. Are `equals`/`hashCode` after an update compatible with how the record is used in `Map`/`Set`?
8. If references are shared across threads, does replacing the reference require atomicity?

## 12. Practice Exercises

**Exercise 1 — Product updates:** Create `Product(code, name, price, stock)` with invariants requiring non-blank code/name and non-negative price/stock. Write `withPrice`, `withStock`, and `withName`. Demonstrate that the original instance remains unchanged after each call.

**Exercise 2 — Multi-component invariants:** Create `DateRange(start, end)` requiring start not to be after end. Write `withStart` and `withEnd`. Attempt an update producing an invalid date range and verify the exception.

**Exercise 3 — Order updates:** Create `Order` holding `List<OrderLine>`. Copy the list in the constructor. Write `withLineQuantity(sku, quantity)` to construct a new line and a new order; specify how missing SKUs or duplicate SKUs are handled.

**Exercise 4 — Stream transformation:** Given a list of products, discount prices by 10% using `map(product -> product.withPrice(...))`, filter in-stock products, and sort by the new price. Explain why the source list is not mutated.

**Exercise 5 — Map values and keys:** Use `computeIfPresent` to update a record value. Then construct a new record key and replace the entry using remove/put. Explain why mutable components should not be used in keys.

---

**Remember:** Records are not updated with setters. Create a new instance from existing components and changed values, while letting the canonical constructor enforce invariants on every creation path. When a record contains collections or nested objects, protect those inner references as well. This approach fits DTOs, snapshots, and value objects particularly well in modern Java.
