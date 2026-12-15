# Choosing `record` for DTOs, Query Results, and Value Objects

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. This lesson focuses on `record` usages standardized in Java 16 that remain well-suited for modern Java; it does not depend on preview features.

`record` (standardized in **Java 16**, JEP 395) is a good fit when a data type is defined primarily by **the data components it carries**. The three most common applications are **DTOs** (data exchanged across layers/systems), **query results** (projections), and **value objects**. All three require clear data representation, though their selection criteria and design constraints differ.

After this lesson, you will be able to:

- Identify when `record` is a better fit than a regular `class`.
- Design input/output DTOs and query result types that are decoupled from a persistent entity's lifecycle.
- Use a `record` constructor to protect value object invariants.
- Recognize limitations regarding immutability, `equals`/`hashCode`, frameworks, and data contract evolution.

## 1. Principles for Choosing `record`

Example declaration:

```java
public record ProductSummary(long id, String name, int stock) {}
```

The declaration above is roughly equivalent to a `final` class containing three `private final` fields, a constructor taking all three values, accessor methods `id()`, `name()`, `stock()`, and `equals()`, `hashCode()`, and `toString()` methods generated from the declared components. There are no setters; `ProductSummary` cannot be subclassed. However, a `record` is still allowed to implement interfaces, add methods, validate data in its constructor, and declare `static` members.

Two key characteristics when deciding to use `record`:

1. **State is structurally exposed.** Component names, types, and order are part of the API. Consumers of the type know what it holds and can reconstruct it using the *canonical constructor*.
2. **Reference-level immutability, not automatic deep immutability.** Record fields cannot be reassigned after initialization, but a mutable object held in a field can still change state without defensive copying.

| Need | Is `record` suitable? | Reason |
|---|---|---|
| Request/response DTOs carrying explicit data | **Often suitable** | Concise declaration, directly expresses the data contract |
| SQL result rows, report summaries | **Very suitable** | Holds only needed columns, carries no persistence behavior |
| Value objects like product codes, monetary amounts | **Suitable** | Data identity is defined by value; invariants can be validated |
| JPA entities with identity and update lifecycle | **Should not be used** | Entities typically require mutable state models and JPA constructor/proxy conventions |
| Objects requiring setters and continuous state transitions | **Not suitable** | `record` has no mutable entity state |
| Data containing `List`, arrays, or mutable objects | **Requires extra handling** | Must consider copying and equality semantics |

**Decision question:** "Should two objects with the same set of component values be considered the same value, and am I willing to expose those components as part of the API?" If the answer is yes, `record` is a strong candidate. If the object has its own identity, lifecycle, and state that changes over time, consider a `class`/entity.

## 2. `record` for DTOs: Boundaries Between Layers and APIs

A DTO (*Data Transfer Object*) carries data across a boundary such as an HTTP API, application layer, or event-publishing system. A DTO should not persist itself to a database or contain infrastructure-dependent business logic.

### 2.1. Request DTOs: Validating Immediately Upon Creation

File `CreateOrderRequest.java`:

```java
public record CreateOrderRequest(long productId, int quantity) {
    public CreateOrderRequest {
        if (productId <= 0) {
            throw new IllegalArgumentException("productId must be positive");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}
```

The syntax `public CreateOrderRequest { ... }` is a **compact canonical constructor**. Java automatically assigns the parameters to the corresponding fields after the constructor body runs. If the data fails validation, the object is not created. When user-friendly input error messages are needed in an HTTP API, the application can use the framework's validation mechanism and map exceptions to appropriate responses.

Example JSON payload corresponding to the DTO:

```json
{
  "productId": 42,
  "quantity": 3
}
```

The names `productId` and `quantity` are the field names in the contract. With JSON mapping libraries that support records (such as modern versions of Jackson), payloads can be mapped via the components and canonical constructor. Check your library version, configuration, and naming rules when integrating; the Java language itself does not perform JSON mapping automatically.

### 2.2. Response DTOs: Exposing Only Necessary Data

File `OrderResponse.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

public record OrderResponse(
        long id,
        String orderCode,
        BigDecimal total,
        Instant createdAt
) {
    public OrderResponse {
        if (id <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        orderCode = Objects.requireNonNull(orderCode, "orderCode").strip();
        if (orderCode.isEmpty()) {
            throw new IllegalArgumentException("orderCode must not be blank");
        }
        Objects.requireNonNull(total, "total");
        Objects.requireNonNull(createdAt, "createdAt");
    }
}
```

Usage:

```java
OrderResponse response = new OrderResponse(
        1001L,
        "ORD-1001",
        new BigDecimal("249000"),
        Instant.parse("2026-11-01T08:00:00Z")
);

System.out.println(response.orderCode()); // ORD-1001
```

Use `BigDecimal` for currency instead of `double` to avoid binary floating-point representation errors. `BigDecimal`, `String`, and `Instant` are all immutable types, giving `OrderResponse` stable semantics.

**Good DTO design:** keep only the fields needed for each API, use clear names, and decide up front how `null` values and time/currency encodings are handled. Do not return JPA entities directly to external callers, as doing so can expose internal data, lazy-loading relationships, and table schemas.

### 2.3. When a DTO Changes

Adding, removing, or reordering components changes the canonical constructor, which can break direct constructor callers; renaming or changing component types can also break the JSON contract. Therefore:

- Separate request and response DTOs when validation rules or data fields differ.
- Use dedicated DTOs for each purpose when a "shared DTO" starts accumulating too many optional fields.
- Evaluate API and serialization contract compatibility before changing components; use versioning or mapper/converter layers when needed.

## 3. `record` for Query Results: Concise and Safe Projections

Query results often need only a subset of columns or aggregated values. This is a **projection**: a read-only type describing the shape of returned data, not an entity with a lifecycle inside a persistence context.

Example revenue report by customer:

File `CustomerSpending.java`:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record CustomerSpending(
        long customerId,
        String customerName,
        BigDecimal totalSpent
) {
    public CustomerSpending {
        if (customerId <= 0) {
            throw new IllegalArgumentException("customerId must be positive");
        }
        Objects.requireNonNull(customerName, "customerName");
        Objects.requireNonNull(totalSpent, "totalSpent");
    }
}
```

### 3.1. Mapping with JDBC

File `SpendingRepository.java` (the application owns and manages the `Connection` lifecycle outside the method):

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class SpendingRepository {
    public List<CustomerSpending> findTotals(Connection connection)
            throws SQLException {
        String sql = """
                SELECT c.id AS customer_id,
                       c.name AS customer_name,
                       SUM(o.total) AS total_spent
                FROM customers c
                JOIN orders o ON o.customer_id = c.id
                GROUP BY c.id, c.name
                ORDER BY total_spent DESC
                """;

        List<CustomerSpending> rows = new ArrayList<>();

        try (PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                rows.add(new CustomerSpending(
                        rs.getLong("customer_id"),
                        rs.getString("customer_name"),
                        rs.getBigDecimal("total_spent")
                ));
            }
        }

        return List.copyOf(rows);
    }
}
```

Each SQL row is explicitly mapped into a `CustomerSpending`. The result objects need no setters and are not tied to the connection after reading completes. `List.copyOf` creates a list that cannot be modified via add/remove operations by the caller. The illustrative query assumes `customer_id` cannot be `NULL` and `total` is a SQL type compatible with `BigDecimal`; if the schema differs, `NULL` rules and type conversions must be handled accordingly.

### 3.2. Projection with JPQL/JPA

When using JPA, a constructor expression can be mapped directly into a record, provided the argument types and order match the canonical constructor:

```sql
SELECT NEW com.example.report.CustomerSpending(
    c.id,
    c.name,
    SUM(o.total)
)
FROM Order o
JOIN o.customer c
GROUP BY c.id, c.name
```

This is **illustrative JPQL**, where `Order` is the entity name and `com.example.report.CustomerSpending` is the fully qualified name of the record in the application. Verify the type of the `SUM` value returned by your provider (for example, `BigDecimal` when summing a `BigDecimal` attribute), and test against your actual JPA provider version.

Key takeaway: a record **can serve as a projection result**, but you should not turn it into a **JPA entity** for that reason. A JPA entity typically has a lifecycle and framework requirements that conflict with an immutable data carrier; a record is `final` and does not provide a no-arg constructor in the way JPA entities typically require.

### 3.3. Processing Results via Stream

With `List<CustomerSpending> rows`, Java 16 allows using `Stream.toList()` to produce an unmodifiable result list:

```java
import java.util.Comparator;
import java.util.List;

List<CustomerSpending> topCustomers = rows.stream()
        .filter(row -> row.totalSpent().signum() > 0)
        .sorted(Comparator.comparing(
                CustomerSpending::totalSpent).reversed())
        .limit(10)
        .toList();
```

`Stream.toList()` is a standard API since Java 16 and remains useful in modern Java. The resulting list is **unmodifiable**; if you need to add or remove elements, explicitly create `new ArrayList<>(topCustomers)`.

## 4. `record` for Value Objects: Value Matters More Than Identity

In domain modeling, a **value object** is defined by its value rather than a separate ID. Examples include `Money`, product codes, date ranges, or coordinates. A good value object must have clear immutability, consistent equality semantics, and operations that return new values.

### 4.1. Normalizing Values in a Compact Constructor

File `Money.java`:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        // BigDecimal.equals() distinguishes 10.0 from 10.00 if not normalized.
        amount = amount.stripTrailingZeros();
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount()), currency);
    }
}
```

Usage:

```java
Money first = new Money(
        new BigDecimal("10.0"), Currency.getInstance("USD"));
Money second = new Money(
        new BigDecimal("10.00"), Currency.getInstance("USD"));

System.out.println(first.equals(second)); // true after normalization
System.out.println(first.plus(second));   // Money[amount=2E+1, currency=USD]
```

A record automatically generates `equals()`/`hashCode()` based on its components. `BigDecimal.equals()` takes `scale` into account, so normalizing in the constructor prevents two monetary amounts with the same numerical value from being treated as unequal. `stripTrailingZeros()` may switch the string representation to scientific notation (`2E+1`): formatting monetary amounts for end users should be handled separately in the presentation layer.

In this example, negative numbers are **allowed** to represent adjustments or refunds; if the domain requires non-negative prices, add `amount.signum() >= 0` in a specialized type such as `NonNegativePrice`. Addition here rejects mismatched currencies; currency conversion is a separate domain operation requiring a specific exchange rate and point in time.

### 4.2. Value Objects Do Not Have to Be Data-Only

Value objects can still contain behavior:

- `Money.plus(...)` produces a new value without mutating the current object.
- `DateRange.contains(...)` checks whether a point in time falls within the range.
- `ProductCode` can normalize character casing and validate format upon creation.

`record` does not force a type to be "methodless"; it is simply suited for cases where **instance state** is fully expressed by the exposed components.

## 5. Common Pitfalls: Shallow Immutability and Comparison

### 5.1. `List` Requires Defensive Copying

Do not directly store a list that can be modified from the outside:

```java
import java.util.List;
import java.util.Objects;

record CartLine(String sku, int quantity) {
    CartLine {
        sku = Objects.requireNonNull(sku, "sku").strip();
        if (sku.isEmpty() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid cart line");
        }
    }
}

record CartSnapshot(long id, List<CartLine> lines) {
    CartSnapshot {
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
    }
}
```

`List.copyOf` eliminates the possibility of external callers modifying the snapshot list via operations on the source list, and also rejects `null` elements. The example above is safe because each `CartLine` holds only immutable types. If a list holds mutable elements, you must copy or transform **each element** or design immutable types for them.

### 5.2. Arrays Require Both Copying and Custom `equals`/`hashCode`

Two `byte[]` arrays with identical contents are not `equals` by content by default. If you put an array in a record and rely on the default generated methods, comparison will be based on array reference identity. A complete handling approach:

```java
import java.util.Arrays;
import java.util.Objects;

record Digest(byte[] bytes) {
    Digest {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return this == other
                || (other instanceof Digest d
                    && Arrays.equals(bytes, d.bytes));
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
```

`clone()` in the constructor protects against mutating the input array after creation; `clone()` in the accessor protects against mutating internal data via the returned reference; `Arrays.equals`/`Arrays.hashCode` base equality on contents. The `instanceof Digest d` syntax is also an improvement finalized in Java 16. Whenever possible, prefer genuinely immutable component types to reduce defensive code.

### 5.3. Other Considerations

| Situation | How to handle |
|---|---|
| Unintended `null` component | Use `Objects.requireNonNull` or establish an explicit rule when `null` is valid |
| Using `double` for currency | Choose `BigDecimal` and a domain-appropriate rounding/scale policy |
| Creating a record from an entity and assuming auto-sync | A record holds a snapshot; data does not automatically change when the entity updates |
| Logging an entire record containing sensitive data | Default `toString()` lists all components; control logging and what data enters the record |
| Expecting setters or a no-arg constructor | Design around the canonical constructor; use only with frameworks that support records |
| Wanting to "modify" a component | Create a new record from the existing values and the updated value |

## 6. Organizational Pattern When Combining All Three Roles

A retail application might use:

```mermaid
flowchart LR
    A["Request JSON"] --> B["CreateOrderRequest (Input DTO)"]
    B --> C["Application service"]
    C --> D["Entity / Business Logic"]
    D --> E["OrderResponse (Output DTO)"]
    E --> F["Response JSON"]
    G["SQL / JPQL Report Query"] --> H["CustomerSpending (Projection)"]
    D -. "uses value object" .-> I["Money (Value Object)"]
```

- **DTOs** define what is exchanged across the API and can be versioned independently of database tables.
- **Projections** describe the shape of read results, avoiding loading entire entities just to build reports.
- **Value objects** represent a domain concept with its own rules and can be used inside entities/services and DTOs when the contract permits.

Avoid reusing a single record for all three roles just because they happen to share a few fields today. They change for different reasons: DTOs change with API contracts, projections change with queries, and value objects change with domain rules. When purposes differ, defining separate types reduces coupling and prevents cascading changes.

## 7. Practical Checklist

Before choosing `record`, verify:

1. Is this data a **value/snapshot** rather than an entity with identity and lifecycle?
2. Do all components genuinely need to be exposed as part of the API?
3. Can the constructor validate input values and establish invariants from the start?
4. Are the components immutable? For collections/arrays, have defensive copying and comparison semantics been addressed?
5. Do the generated `equals()`/`hashCode()` match business semantics (especially with `BigDecimal`, arrays, and mutable types)?
6. Does your persistence/JSON framework properly map records via their canonical constructors?
7. When the data contract changes, how will direct constructor callers and external clients be affected?

### Practice Exercises

**Exercise 1 — DTO:** Create `RegisterUserRequest(String email, String displayName)`. Trim whitespace on the display name, reject blank values, and explain why a password should not appear in the `toString()` of a DTO used for logging.

**Exercise 2 — Projection:** Design `MonthlyRevenue(int year, int month, BigDecimal total)` and map it from a `GROUP BY` query. Ensure `total` is non-`null` and decide how to represent a month with no transactions.

**Exercise 3 — Value object:** Create `ProductCode(String value)` that normalizes the code to uppercase (`Locale.ROOT`) and validates the code format in the compact constructor. Demonstrate that two codes written differently that normalize to the same value are `equals()`.

**Completion criteria:** records have meaningful components, clear input constraints, do not leak unintended mutation via mutable references, and are placed cleanly at DTO/projection/domain boundaries.

---

**Remember:** `record` is a tool for transparently representing **value-based data**. From Java 16 to modern Java, it shines brightest for compact DTOs, read-only projections, and invariant-enforcing value objects; reliability comes from well-designed components and constructors, not just concise syntax.
