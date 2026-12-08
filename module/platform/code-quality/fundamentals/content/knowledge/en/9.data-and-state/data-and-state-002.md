# Data Types, Units, and Domain Constraints

Consider the following Java method signature:

```java
void reserve(String productId, int quantity, long amount, long expiresAt);
```

The compiler knows the types `String`, `int`, and `long`, but a reader still has to guess: can `quantity` be 0, is `amount` in dong or cents, is `expiresAt` in Unix milliseconds or seconds, and can `productId` be an empty string? These questions determine business correctness. If the answers exist only in documentation, comments, or the author's head, every call site risks interpreting them differently.

In the **Data and State** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, choosing data types is an important part of making code **reliable, understandable, and easy to change**. Good types tell readers which concept a value represents; good constraints prevent invalid states from appearing or propagating deep into the system; clear units prevent calculations that are syntactically valid but semantically wrong.

After this lesson, you can:

- Distinguish **technical storage types** from **business domain types**.
- Choose the right representations for quantities, money, rates, instants in time, and durations.
- Detect when two values share the same primitive type but have different units or meanings.
- Describe valid value domains and enforce constraints at the appropriate places.
- Use `record`, `enum`, immutable classes, and boundary checks to clarify data contracts.
- Recognize the limits of validation, type systems, and constraints in multithreaded or multi-service environments.

## 1. A Data Type Answers More Than "How Is It Stored?"

Data types in programming languages usually describe representation and available operations. For example, `int` allows 32-bit signed integers; `String` allows text; `Instant` represents a point on the timeline. Yet business rules often require a narrower set of values:

- Order quantity must be from 1 to 100.
- Payment amount must be non-negative and have a defined currency.
- Delivery date must not precede order date according to the business calendar.
- Payment status may only be `PENDING`, `PAID`, or `FAILED`.
- Order ID must not be empty and must not be swapped with user ID.

We can look at data design through three questions:

| Question | Example | What the design must make clear |
| --- | --- | --- |
| **What is it?** | Order ID, quantity, point in time | Name and type expressing the concept |
| **What unit does it use?** | VND, USD, seconds, milliseconds | Unit in the type, name, or contract |
| **What values is it allowed to hold?** | 1–100, non-negative, list of statuses | Domain constraints and how errors are reported |

A variable named `value` of type `long` says very little. A `MoneyVnd`, `Quantity`, or `Duration` value conveys much more information and helps catch certain mistakes early.

### Value Domains Do Not Necessarily Match Primitive Type Ranges

For `int`, Java permits negative numbers, zero, and positive numbers within the type's range. However, the domain of "purchase quantity" may include only positive integers with a business-defined upper bound.

If every call site writes `if (quantity <= 0)` on its own, the rule is scattered. If one place forgets to check, bad data can slip through. When a constraint has broad and stable meaning, you can place it inside a shared type or value-creation point.

**Principle:** express the inherent constraints of a concept as close to creation as possible, while keeping context-dependent constraints at the place that owns that context.

## 2. Wrong Units: The Program Compiles, Yet the Result Is Wrong

Two values of the same `long` type can still represent incompatible quantities:

```java
long timeout = 3_000;
long elapsedSeconds = 5;

if (elapsedSeconds > timeout) {
    // ...
}
```

If `timeout` is in milliseconds, the condition compares **seconds against milliseconds**. Java reports no error because both are `long`. Likewise, adding 100 USD to 100 VND or comparing kilograms with grams without conversion produces wrong results even though the operators are valid.

Common kinds of units:

| Data | Common ambiguity | Clearer representation |
| --- | --- | --- |
| Money | Major units, cents, USD, VND | `MoneyVnd`, smallest currency unit, or `Money(currency, amount)` |
| Time duration | Seconds, milliseconds, nanoseconds | `Duration` |
| Point in time | Unix seconds/millis, local time | `Instant`, `ZonedDateTime` as required |
| Calendar date | Date in which time zone? | `LocalDate` paired with calendar context |
| Distance | Meters or kilometers | Unit-explicit name or measurement type |
| Rate | 0.15 or 15 or 1,500 basis points | `Percentage` or `DiscountRate` with explicit convention |

When no dedicated domain type exists yet, name suffixes such as `timeoutMillis`, `amountVnd`, and `distanceMeters` can significantly reduce confusion. When a unit crosses multiple layers or has its own operations, a type representing the quantity offers stronger protection.

### Use Built-In Time Types

Instead of:

```java
long timeoutMillis = 3_000;
long startedAtMillis = System.currentTimeMillis();
```

you can express it as:

```java
import java.time.Duration;
import java.time.Instant;

Duration paymentTimeout = Duration.ofSeconds(3);
Instant startedAt = Instant.now();
Instant deadline = startedAt.plus(paymentTimeout);
```

`Duration` is a **length of time**; `Instant` is a **point in time**. These two concepts cannot be substituted for each other directly. If you need to measure elapsed timeout inside a process, a monotonic clock is more suitable than subtracting `Instant.now()` or `System.currentTimeMillis()` values because wall-clock time can be adjusted; API choice depends on what is being measured.

If an API requires milliseconds, convert at a clear boundary, such as `paymentTimeout.toMillis()`, and watch out for numeric overflow when converting very large durations.

### Dates, Instants, and Time Zones Are Not the Same

Suppose a requirement states "the order expires at the end of November 30 in Vietnam time." `LocalDate.of(2026, 11, 30)` represents a **calendar date**, without time of day or time zone; `Instant` represents an absolute point in time; `ZonedDateTime` combines local date-time with a time zone.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate expiryDate = LocalDate.of(2026, 11, 30);
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant exclusiveDeadline = expiryDate.plusDays(1)
        .atStartOfDay(businessZone)
        .toInstant();
```

This example chooses **the start of the next day as an exclusive deadline**, matching the condition "valid when `now.isBefore(exclusiveDeadline)`". Do not derive an absolute instant from a `LocalDate` without knowing the business time zone. In time zones with daylight saving transitions, the length of a calendar day is not always exactly 24 hours either.

## 3. Money: The Right Numeric Type Is Not Enough Without Rules

The following snippet is easy to write and easy to get rounding errors from:

```java
double total = 0.1 + 0.2;
boolean exact = total == 0.3; // Often false in IEEE 754.
```

`double` is binary floating-point and cannot represent every decimal fraction exactly. Therefore, using `double` for monetary calculations that require exactness under decimal rules is usually inappropriate.

Two commonly used representations:

1. **Integer minor units**: `long amountMinorUnits`, with a contract stating the unit clearly (such as USD cents or VND dong).
2. **Exact decimal numbers**: `BigDecimal`, combined with currency code and clearly defined scale and rounding rules.

Which approach to choose depends on the currency unit, numeric range, tax/discount rules, and storage/communication formats. Do not assume every currency has two decimal places.

### A Small Type for Non-Negative VND

Suppose the current domain works only with **non-negative, whole Vietnamese dong** amounts:

```java
record MoneyVnd(long amount) {
    MoneyVnd {
        if (amount < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
    }

    MoneyVnd add(MoneyVnd other) {
        if (other == null) {
            throw new IllegalArgumentException("Money is required");
        }
        return new MoneyVnd(Math.addExact(amount, other.amount()));
    }

    MoneyVnd multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
        return new MoneyVnd(Math.multiplyExact(amount, quantity));
    }
}
```

Here:

- The name `MoneyVnd` clarifies the unit.
- The constructor rejects negative values according to the **chosen domain**.
- `Math.addExact` and `Math.multiplyExact` detect overflow, avoiding sign flips or silent errors that plain `long` arithmetic can cause.
- Addition only accepts another `MoneyVnd`, preventing direct addition of VND with another quantity.

**Limitation:** this type does not represent negative amounts used in accounting entries, adjustments, or multiple currencies. If the business needs those cases, design dedicated concepts rather than bypassing constraints or dropping checks arbitrarily.

### Multi-Currency Money: Clarify Both Currency and Rounding

Example using `BigDecimal` with `Currency`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

record Money(Currency currency, BigDecimal amount) {
    Money {
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(amount, "amount");

        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits < 0) {
            throw new IllegalArgumentException("Unsupported currency scale");
        }

        amount = amount.setScale(fractionDigits, RoundingMode.UNNECESSARY);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
    }

    Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(currency, amount.add(other.amount()));
    }
}
```

`RoundingMode.UNNECESSARY` rejects values that would require rounding to fit the scale, rather than silently rounding them. This is an **illustrative policy**: in a real product, a tax or exchange-rate calculation might need to keep higher internal precision and round only at a prescribed point. Do not apply the constructor above blindly to every stage of financial calculation.

To construct decimals from text, prefer `new BigDecimal("12.50")` or a deterministic decimal source. Avoid `new BigDecimal(0.1)` if you expect the exact decimal value 0.1. When comparing `BigDecimal`, `equals` also checks scale (for example, `1.0` differs from `1.00`), whereas `compareTo` compares numeric value; choose whichever matches your contract.

## 4. Domains and Invariants: Put What Must Always Hold Where Data Is Created

An order quantity must be positive. If this rule applies to every order line, you can create a type whose constructor validates it:

```java
record Quantity(int value) {
    Quantity {
        if (value <= 0 || value > 100) {
            throw new IllegalArgumentException(
                    "Quantity must be between 1 and 100");
        }
    }
}
```

The assumption here is that each order line is allowed 1 to 100 items. If "100" varies by customer, stock, or promotion campaign, that limit may belong to order-validation policy rather than being a permanent property of `Quantity`. Data types should protect the **invariants of the concept** and avoid baking context-varying rules into a constructor used across the whole system.

With `record` in Java 17, the compact constructor receives parameters matching the component names. If the constructor throws an exception, the object is not constructed. This reduces the chance of `Quantity(0)` existing through normal instantiation paths.

### A Data Type Should Protect What It Claims

For a class with public getters and setters, constructor validation alone is not enough:

```java
class QuantityBox {
    private int value;

    QuantityBox(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        this.value = value;
    }

    void setValue(int value) {
        this.value = value; // Can break the invariant after construction.
    }
}
```

To maintain validity, every mutating operation must preserve the invariant. An **immutable value** whose operations return new values is usually easier to verify:

```java
record InventoryCount(int value) {
    InventoryCount {
        if (value < 0) {
            throw new IllegalArgumentException("Stock cannot be negative");
        }
    }

    InventoryCount remove(int quantity) {
        if (quantity < 0 || quantity > value) {
            throw new IllegalArgumentException("Invalid removal");
        }
        return new InventoryCount(value - quantity);
    }
}
```

`InventoryCount` enforces the non-negative rule **within a local computation**. However, two servers reading inventory and computing new values concurrently can still overwrite each other. Object invariants do not by themselves replace transactions or atomic updates in a shared data store.

## 5. Protecting Two Concepts That Share the Same Primitive Type

Consider an order cancellation API:

```java
void cancelOrder(String orderId, String userId) {
    // ...
}

cancelOrder(userId, orderId); // Still compiles if both variables are String.
```

Both IDs are `String` at the storage level, yet they belong to two different value domains. We can express them with two types:

```java
record OrderId(String value) {
    OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order ID is required");
        }
    }
}

record UserId(String value) {
    UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("User ID is required");
        }
    }
}

void cancelOrder(OrderId orderId, UserId userId) {
    // ...
}
```

Now, passing a `UserId` where an `OrderId` is expected is a compile-time type error. The payoff is large when a system uses many IDs, units, or concepts that look structurally identical but differ in meaning.

The trade-off is conversion overhead at APIs, databases, and libraries. You do not need wrapper classes for **every** string if they only add layers without protecting a real concept. Prioritize places with high swap risk or where validation needs to be centralized.

### Types Are Part of the Contract, Not Just Variable Names

The name `userId` only helps human readers; the compiler still allows passing `orderId` there when both are `String`. The `UserId` type prevents that swap. Yet types also have limits: a `UserId` created from a valid string does not prove that the user exists, has permission to cancel the order, or is active. That information depends on data and context at execution time.

## 6. Modeling Finite Value Sets with Enums

Suppose a system stores payment status using numeric codes:

```java
int status = 2;

if (status == 2) {
    // Paid?
}
```

An `enum` expresses a finite set of options and the name of each option:

```java
enum PaymentStatus {
    PENDING,
    PAID,
    FAILED
}

void process(PaymentStatus status) {
    if (status == null) {
        throw new IllegalArgumentException("Missing status");
    }

    switch (status) {
        case PENDING -> displayPending();
        case PAID -> displayPaid();
        case FAILED -> displayFailure();
    }
}
```

This is Java 17 syntax. The allowed value set is described right in the type rather than expecting every call site to remember what 1, 2, or 3 means.

If data from an external system uses strings `"P"`, `"D"`, `"F"`, map them to `PaymentStatus` at the data ingestion boundary and decide explicitly how to handle unrecognized codes. Never default an unrecognized code to `PAID` just to avoid a parse error.

### Avoid Invalid State Sets Created by Multiple Flags

Two booleans such as `isPaid` and `isFailed` produce four combinations, of which `true/true` may be meaningless. An enum can narrow simple statuses down to three valid choices. However, if a workflow has genuinely independent dimensions—such as **payment status** and **shipping status**—do not force two dimensions into one enum containing dozens of combined names. You may need two statuses with cross-constraints enforced at the business object level.

An enum defines the **set of states**; it does not by itself define **valid state transitions**. That must be expressed in the class owning the behavior or in a state model.

## 7. Cross-Field Constraints Do Not Belong to a Single Property

Some invariants depend on **multiple properties at once**. For example, if a payment is in the `PAID` state, it must have a capture confirmation reference, and in this model a capture reference is valid only when `PAID`:

```java
record PaymentSnapshot(
        String paymentId,
        PaymentStatus status,
        String captureReference
) {
    PaymentSnapshot {
        if (paymentId == null || paymentId.isBlank()) {
            throw new IllegalArgumentException("Payment ID is required");
        }
        if (status == null) {
            throw new IllegalArgumentException("Status is required");
        }

        boolean hasCaptureReference =
                captureReference != null && !captureReference.isBlank();
        if ((status == PaymentStatus.PAID) != hasCaptureReference) {
            throw new IllegalArgumentException(
                    "Capture reference must exist exactly for PAID");
        }
    }

    PaymentSnapshot markPaid(String confirmedCaptureReference) {
        if (status != PaymentStatus.PENDING) {
            throw new IllegalStateException("Payment is not pending");
        }
        return new PaymentSnapshot(
                paymentId, PaymentStatus.PAID, confirmedCaptureReference);
    }
}
```

This model **intentionally simplifies** business rules: only the captured state has a `captureReference`. Real payment systems may have transaction references during authorization, settlement, or refunds; in those cases, field names and invariants must reflect actual states. Do not apply this illustrative rule to every payment system.

Thanks to the constructor, a snapshot cannot be created with `PAID` while missing proof. The `markPaid` method clearly names the transition and rejects transitions from `FAILED` or other disallowed states.

### Distinguish In-Memory State from Shared State

A `PaymentSnapshot` that was valid when constructed **does not guarantee** it is still fresh when written to the database. Two concurrent requests may read the same `PENDING` state and both attempt to transition it.

For shared data, you need concurrency control such as conditional updates, record versioning, or appropriate transactions. Illustrative SQL example assuming a table with `sku`-like columns `status`, `capture_reference`, and `version`:

```sql
UPDATE payments
SET status = 'PAID',
    capture_reference = :capture_reference,
    version = version + 1
WHERE id = :payment_id
  AND status = 'PENDING'
  AND version = :expected_version;
```

If zero rows are updated, the status may have changed or the version may not match; the caller must determine next steps based on business rules. The `:` parameter syntax here is illustrative framework syntax, not universal bind syntax across all JDBC drivers.

A Java model protects the object currently in use; databases and transactions protect against contention across processes.

## 8. Data Boundaries: Where and How Many Times to Validate?

Most applications receive data from JSON, forms, files, message queues, or external systems. Initial input cannot be assumed valid just because the DTO's Java types match.

Request example:

```java
record CreateOrderRequest(
        String productId,
        int quantity,
        long unitPriceVnd
) {}
```

That DTO can still contain `productId = ""`, `quantity = -10`, or `unitPriceVnd = -1`. Before passing data into business logic, a conversion function can build validated types:

```java
record OrderLine(
        String productId,
        Quantity quantity,
        MoneyVnd unitPrice
) {
    OrderLine {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Product ID is required");
        }
        if (quantity == null || unitPrice == null) {
            throw new IllegalArgumentException("Line data is required");
        }
    }

    MoneyVnd lineTotal() {
        return unitPrice.multiply(quantity.value());
    }
}

final class OrderLineMapper {
    OrderLine toDomain(CreateOrderRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("Request is required");
        }
        return new OrderLine(
                request.productId(),
                new Quantity(request.quantity()),
                new MoneyVnd(request.unitPriceVnd())
        );
    }
}
```

Here the DTO describes the structure crossing the network; `OrderLine` expresses validated domain data. There is no need to catch every exception and return a default value. The API layer can translate `IllegalArgumentException` into an input error response with appropriate information, while unexpected errors should be handled separately.

### Distinguish Three Layers of Constraints

| Layer | What needs protection | Example |
| --- | --- | --- |
| **Data ingestion boundary** | Format, required fields, length limits / parseable types | JSON missing `productId`, code string too long |
| **Domain model** | Invariants always true for the concept | `Quantity > 0`, `MoneyVnd >= 0` |
| **Context-dependent business logic / storage** | Permissions, inventory, cross-record constraints, concurrent updates | Customer authorized, item in stock, unique order code |

Do not validate only in the controller and assume every internal caller will always be right. Yet do not check customer access permissions inside the constructor of a `Quantity` type either: that is not an invariant of quantity.

In environments with multiple data sources, boundary validation is necessary for clear error responses. Domain types act as an extra defense layer so inner logic rarely has to handle invalid combinations of values.

## 9. Collection Invariants and Mutable Data

A `record` does not automatically make an **entire data graph** immutable. If a record contains a mutable list, the caller can change the data after validation:

```java
record Cart(List<OrderLine> items) {}
```

If `items` is an `ArrayList`, the caller still holds a reference to the list and can add or remove elements. For the rule "a cart must have at least one line," validating at creation time is not enough if the list can be mutated afterward.

A better-controlled version:

```java
import java.util.List;

record Cart(List<OrderLine> items) {
    Cart {
        if (items == null || items.isEmpty()) {
            throw new IllegalArgumentException("Cart cannot be empty");
        }
        items = List.copyOf(items);
    }

    MoneyVnd totalVnd() {
        MoneyVnd total = new MoneyVnd(0);
        for (OrderLine line : items) {
            total = total.add(line.lineTotal());
        }
        return total;
    }
}
```

`List.copyOf` creates a list that cannot be modified through the list API and does not share the same mutable list outside. It also rejects `null` elements. However, this is a **shallow copy**: if elements contain mutable objects, internal element state can still change. The example above uses `OrderLine`, `Quantity`, and `MoneyVnd` as records holding immutable data to avoid that risk.

If a class needs to allow updating a collection, provide explicit business methods such as `addItem` or `removeItem` that ensure every post-update state remains valid. Do not expose a mutable list and rely on callers to obey the rules on their own.

## 10. "Absent", "Unknown", and "Not Applicable" Have Different Meanings

Many APIs use `null`, `0`, or `-1` to carry multiple meanings. For example:

```java
long shippingFeeVnd = -1;
```

`-1` could mean not yet calculated, delivery unsupported, missing address, or fee service error. Those cases require different behaviors; collapsing them into one special value makes code hard to understand and prone to wrong outputs.

If you only need to express **the presence or absence of a result**, `Optional<T>` or `OptionalLong` may be suitable:

```java
import java.util.Optional;

Optional<MoneyVnd> fee = calculateShippingFee(order);

if (fee.isPresent()) {
    showFee(fee.get());
} else {
    showFeeNotAvailable();
}
```

However, if the business needs to distinguish **not yet calculated**, **unsupported**, and **temporary failure**, `Optional.empty()` still lacks information. You can create a dedicated named result type:

```java
sealed interface ShippingFeeResult
        permits FeeCalculated, UnsupportedDestination, FeeUnavailable {}

record FeeCalculated(MoneyVnd fee) implements ShippingFeeResult {}
record UnsupportedDestination(String region) implements ShippingFeeResult {}
record FeeUnavailable(String reason) implements ShippingFeeResult {}
```

`sealed interface` and `record` syntax works in Java 17. With this result, each state has its own type. Choose a representation suited to your Java version and application needs.

**Do not turn every infrastructure failure into a normal business state.** For example, a system timeout may need an exception or a dedicated operational error type; choose a result type only when the caller is responsible for handling that situation under the contract.

## 11. Appropriate Types Reduce Impossible States

A weak model might store multiple flags:

```java
record PaymentFlags(
        boolean paid,
        boolean failed,
        boolean pending
) {}
```

Three boolean flags produce eight combinations, whereas the business may only have three mutually exclusive states. Combinations like `paid = true` and `failed = true` force readers to guess handling precedence.

A single `PaymentStatus` removes these invalid combinations right in the model. If states need to carry different data, subtypes like `PendingPayment`, `PaidPayment(captureId)`, and `FailedPayment(reason)` may fit better.

As a mental model, ask: **"How many ways are there to create a state that the business says cannot exist?"** If the number is large, check whether the data model represents too many meaningless combinations.

Still, do not over-model. A boolean variable like `isArchived` remains reasonable when it is an independent two-state attribute with clear meaning. Adding dozens of type wrappers just to avoid `boolean` can increase complexity without protecting any extra invariant.

## 12. Database Constraints and Contention Protection

A Java model protects objects created along normal paths, but systems also ingest data from migrations, batch jobs, scripts, other services, or older versions of the application. If a rule matters for stored data, consider adding database constraints.

Illustrative example:

```sql
CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    product_id VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_vnd BIGINT NOT NULL,
    CONSTRAINT chk_quantity_positive CHECK (quantity > 0),
    CONSTRAINT chk_unit_price_non_negative CHECK (unit_price_vnd >= 0)
);
```

These constraints prevent certain invalid data from entering the table regardless of write path. Depending on the DBMS, there are also `UNIQUE` for business keys, `FOREIGN KEY` for relationships, `NOT NULL`, and other mechanisms.

Yet database constraints cannot replace every business policy either:

- A rule like "maximum quantity 100" may depend on specific products or customers.
- Protecting "do not oversell stock" typically requires conditional updates, locks, or proper transactions under contention.
- Checking money amounts with currency and rounding rules requires a clear model, not just a numeric column.
- Information from external services may not participate in the same database transaction.

A valid **single** value does not mean an update spanning **multiple entities** will be consistent. Types, invariants, transactions, and concurrency control complement one another.

## 13. Choose Modeling Depth Proportional to Risk

Not every value needs to become its own class. Choose a level of expressiveness matched to the cost of change and risk of bugs.

| Situation | Usually sufficient solution | When to raise the modeling level |
| --- | --- | --- |
| A loop counter | `int`, clear variable name | When a specific domain rule emerges to protect |
| API timeout | `Duration` | When timeout policies vary by operation type |
| Money in an app using only whole VND | `long amountVnd` or `MoneyVnd` | When many functions pass money around and shared invariants/operations are needed |
| Multi-currency money | `Currency` + `BigDecimal` in a domain type | When there are conversions, rounding, and multiple entry types |
| Fixed status set | `enum` | When states carry distinct data or complex behavior |
| Easily swapped IDs | `OrderId`, `UserId` | When boundaries are broad, call sites are numerous, or risk is high |
| List that must stay valid | Immutable copy or validated mutation API | When there are lifecycle changes and concurrency |
| Optional value | `Optional` | When multiple distinct absence states are needed |

Every new domain type adds conversion cost, library integration, serialization work, and conceptual learning. Choose a type when it genuinely clarifies a concept, prevents mix-ups, or centralizes important rules.

A helpful indicator: if a rule must be repeated in many places, is hard to spot when modified, or is frequently violated, turning it into a centralized invariant can lower total maintenance cost.

## 14. Refactoring Data Types Without Unintended Behavior Changes

Suppose a system currently uses:

```java
long price = 25_000;
int quantity = 2;
long total = price * quantity;
```

You want to migrate to `MoneyVnd` and `Quantity`. Proceed in a controlled manner:

1. **Confirm the old contract:** what unit is price in, are negative numbers allowed, is quantity 0 allowed, is there an upper bound?
2. **Document boundary cases:** quantity 0, negative, maximum; price 0; `long` multiplication overflow; missing or mistyped API data.
3. **Create new types with confirmed constraints:** avoid adding rules because they "seem reasonable" without business agreement.
4. **Convert at boundaries:** DTOs or the persistence layer can still use integers initially, converting to domain types upon entering business processing.
5. **Replace call sites gradually:** remove raw arithmetic where `MoneyVnd.multiply` or `OrderLine.lineTotal` is already available.
6. **Re-test behavior:** pay special attention to the difference between previously ignored overflow and overflow that now throws an exception; this may be an intentional change to prevent corrupted data.
7. **Remove old representations when no longer used:** avoid two parallel money-calculation paths leading to discrepancies.

JUnit 5 example testing core constraints:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderLineTest {
    @Test
    void calculatesTotalUsingVnd() {
        OrderLine line = new OrderLine(
                "sku-123",
                new Quantity(2),
                new MoneyVnd(25_000)
        );

        assertEquals(new MoneyVnd(50_000), line.lineTotal());
    }

    @Test
    void rejectsInvalidQuantity() {
        assertThrows(IllegalArgumentException.class, () -> new Quantity(0));
        assertThrows(IllegalArgumentException.class, () -> new Quantity(101));
    }

    @Test
    void rejectsOverflowInsteadOfProducingWrongTotal() {
        OrderLine line = new OrderLine(
                "sku-123",
                new Quantity(2),
                new MoneyVnd(Long.MAX_VALUE)
        );

        assertThrows(ArithmeticException.class, line::lineTotal);
    }
}
```

These tests protect local behavior. For stored data and concurrent requests, add integration tests for constraints, transactions, and competing updates; a unit test on a record does not prove system-wide consistency.

## 15. Practice Scenarios

### Scenario A: Weight-Based Shipping Fee

An API receives `weight = 1_500`, and the rate table says "20,000 VND per kilogram." You do not know whether `weight` is in grams or kilograms.

Propose a name or type expressing weight, the unit conversion point, the rounding rule for billable weight, and boundary tests. Note that integer division `1500 / 1000` yields `1`, which may be wrong if policy rounds up to 2 kg.

### Scenario B: Multi-Currency Discount

An order has `amount = 100` and `currency = "USD"`; a voucher lists `discount = 50` without a currency.

Identify the constraints required before subtracting, how to represent currency, how to handle currency mismatches, and rounding rules. Do not blindly subtract 50 or assume the voucher shares the order's currency.

### Scenario C: Order Status Update

A DTO stores three flags: `isPaid`, `isCancelled`, `isShipped`. A record has both `isCancelled` and `isShipped` set to `true`, while policy states a cancelled order cannot be shipped.

Choose an appropriate state model, define allowed transitions, and decide where to enforce the constraint if multiple workers update concurrently.

### Scenario D: Promotion Expiration

A promotion is valid through **the end of December 31** in each market's local time. The system stores `expiresAt = "2026-12-31"` and compares it directly against a UTC timestamp.

Identify what data is missing, how to convert a calendar date to a timestamp in a time zone, and why the upper bound condition should be written explicitly as inclusive or exclusive.

### Scenario E: Customer Lookup Not Found

A function returns `customerLevel = -1` when not found, `0` for new customers, and positive numbers for loyal customers. Another team wants to add a "not permitted to view" status.

Choose a result type distinguishing not found, unauthorized, and valid level 0; explain why a sentinel number is insufficient.

For each scenario, answer in three steps: **what the value is**, **what the unit and valid domain are**, and **where responsibility lies for keeping the rule true**.

## 16. Key Takeaways

Data types, units, and domain constraints are part of design, not merely variable declaration details.

- Primitive types describe storage; domain types express meaning and important constraints.
- Two `long` values can carry completely different units and semantics; clarify units before computing.
- Use `Duration`, `Instant`, `LocalDate`, `Currency`, `BigDecimal`, or domain types when they fit the problem.
- Place inherent invariants at data creation and mutation points, while keeping context-dependent rules where enough information exists.
- Use `enum` or named result types to avoid ambiguous states and meaningless boolean combinations.
- Protect mutable data, ingestion boundaries, and storage rules; valid objects do not replace concurrency control.
- Maintain readability and modifiability by choosing a modeling depth proportional to risk, not creating types just because you can.

When names, types, units, and constraints jointly express the right business concepts, readers have to guess less, the compiler and validation catch more mistakes, and code changes become easier to verify.
