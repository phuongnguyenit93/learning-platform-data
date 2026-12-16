# Using Java Records and Understanding Deep Immutability Limits

In Clean Architecture, a **Value Object** describes a business concept identified by **its values and rules**, rather than a distinct identity that must be tracked across changes. For instance, two monetary amounts with the same minor-unit count and currency can be treated as equal; there is no need to ask which Java object instances created them.

Since Java 16, **`record`** provides a concise syntax for expressing data types with fixed components (*record components*), along with structurally generated constructors, accessors, and `equals()`/`hashCode()`/`toString()` methods. However, **records do not automatically guarantee deep immutability**. If a component holds a `List`, an array, or a mutable object, the record's observable value can still mutate after construction.

This distinction is critical when designing domain entities, value objects, use cases, and boundaries: a supposedly immutable value object whose internal contents change can corrupt test results, caches, `HashMap` keys, or business invariants. This lesson uses **Java 17** as its baseline (records became standard in Java 16) and illustrates how to build reliable value objects in the Clean Architecture core without depending on ORMs, UIs, or frameworks.

## 1. What Does a Record Provide?

The simplest example is a pair of coordinates:

```java
// domain/Coordinate.java
public record Coordinate(int latitudeMicro, int longitudeMicro) {
}
```

In terms of public behavior, Java generates for this record:

- A canonical constructor taking `latitudeMicro` and `longitudeMicro`.
- Accessors `latitudeMicro()` and `longitudeMicro()`.
- `equals(Object)` and `hashCode()` based on the record's components.
- `toString()` displaying the record name and component values.
- Component backing fields declared **`private final`**; the record class itself is **`final`** and cannot be subclassed.

This reduces boilerplate, yet does not replace defining **meaning, valid ranges, comparison rules, and full data immutability**.

```java
var a = new Coordinate(106700000, 10700000);
var b = new Coordinate(106700000, 10700000);

System.out.println(a.equals(b)); // true: component-wise comparison
System.out.println(a == b);      // false: two distinct objects
```

**A record is not synonymous with a value object:** a record may simply be an API DTO or carry data with no business rules at all. Conversely, a domain value object can be written as a regular class if complex immutability/defensive logic, presentation control, or technical constraints require it.

### Records vs. Domain Entities

| Aspect | Value object using record | Domain entity |
| --- | --- | --- |
| How it is identified | By component values and semantics | By stable identity within the business context |
| Mutability | Usually immutable; to change, create a new value | Can transition state while remaining the same entity |
| Equality | Usually compares normalized components | Usually compares appropriate identity |
| Examples | `Money`, `DateRange`, `EmailAddress`, `Quantity` | `Order`, `Enrollment`, `Customer` |
| Location | Domain core when carrying business semantics; may appear as DTO at boundaries | Domain core when holding identity and behavior |
| Frameworks | No ORM/HTTP imports needed in the core | Also no ORM/HTTP imports needed in the core |

Do not pick a record simply because “it has multiple fields”; check whether **the fields genuinely form one value, carry business invariants, and can be compared stably**.

## 2. Shallow Immutability vs. Deep Immutability

**Shallow immutability** means an object's reference fields cannot be reassigned after initialization. **Deep immutability** requires that observable state reachable from the object also cannot be mutated through external references during the value's lifetime.

For example, a `final List<String> names` field cannot be pointed to a different `List`, yet the existing list can still have `add()` or `clear()` called if it is mutable. Arrays behave similarly: `final byte[] data` cannot be reassigned to another array, yet `data[0]` can still be modified.

```mermaid
flowchart LR
    subgraph Outside["External caller code"]
      Source["Mutable ArrayList"]
      Caller["Caller's reference"]
    end
    subgraph Record["Created record"]
      Field["final List field"]
    end
    Source -->|"Passed into constructor"| Field
    Caller -->|"May retain reference to"| Source
    Field -->|"Same List object"| Source
```

The reference link to the `List` may be fixed, while **the list contents are not fixed**. The diagram illustrates the aliasing problem (multiple parties holding references to a mutable object), not dependency direction between architectural layers.

### Bug Example: final Yet Still Mutable

```java
import java.util.List;

public record UnsafeOrderLines(List<String> skus) {
}
```

```java
import java.util.ArrayList;
import java.util.List;

var input = new ArrayList<>(List.of("SKU-1"));
var value = new UnsafeOrderLines(input);

input.add("SKU-2");        // mutates via input reference
value.skus().clear();      // mutates via accessor
System.out.println(value); // UnsafeOrderLines[skus=[]]
```

No statement reassigned the `skus` field, yet the contents inside the record changed. If this object is used as a `HashMap` key, `hashCode()` (generated by the record and computed by `List.hashCode()` from elements) can change after insertion, making key lookups unreliable.

**Takeaway:** `record` + `final` is only **part** of an immutability design. You must evaluate every component and all objects reachable from them.

## 3. Designing Value Objects with Records and Business Rules

Records work well when components are immutable types, value-based equality makes sense, and the constructor enforces invariants.

Currency example: use `long minorUnits` to represent **minor units per currency** (e.g., 100 cents per 1 USD, while VND has no standard decimal fraction). Integers avoid certain `double` representation errors. Real systems still must verify currency codes and amount limits according to business rules.

```java
// domain/Money.java
import java.util.Currency;
import java.util.Objects;

public record Money(long minorUnits, Currency currency) {
    public Money {
        Objects.requireNonNull(currency, "currency");
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
        return new Money(
            Math.addExact(minorUnits, other.minorUnits()),
            currency
        );
    }
}
```

```java
var usd = java.util.Currency.getInstance("USD");
var oneDollar = new Money(100L, usd);
var sameValue = new Money(100L, usd);

System.out.println(oneDollar.equals(sameValue)); // true
System.out.println(oneDollar.add(sameValue));    // Money[minorUnits=200, ...]
```

Points to note:

1. `Currency` and integer primitives here support stable value creation; the record contains no mutable components.
2. The compact canonical constructor `public Money { ... }` runs before components are assigned to fields. This is the place to validate or normalize parameters.
3. `add()` returns a **new** `Money`, without modifying `this`.
4. `Math.addExact()` catches `long` overflow instead of silently wrapping around.
5. If the business allows only non-negative amounts, create a dedicated type/condition such as `ChargeAmount` or add a scoped invariant; do not arbitrarily ban negative values if the domain includes refunds or reversal entries.

### Equality Must Match Business Semantics

With Java's `BigDecimal`, `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` is **false**, even though `compareTo()` returns 0. Consequently, a record with a `BigDecimal` component inherits `BigDecimal.equals()`, including *scale*.

```java
import java.math.BigDecimal;

record DecimalAmount(BigDecimal amount) {
}

var x = new DecimalAmount(new BigDecimal("1.0"));
var y = new DecimalAmount(new BigDecimal("1.00"));

System.out.println(x.equals(y)); // false
```

If the business considers these two numbers the same value, you can:

- Normalize `BigDecimal` to a fixed scale in the constructor (with a confirmed rounding/precision policy), **or**
- Model money in integer minor units like `Money` where appropriate.

Never casually override `equals()` with `compareTo() == 0` while forgetting `hashCode()`. **Two equal values must have equal hash codes**, and normalization must stay consistent with arithmetic, serialization, and currency limits. If currencies have different decimal places, assuming one fixed scale for all currencies is incorrect.

## 4. Arrays: The Double Problem of Immutability and Equality

Java arrays are mutable. A record with an array component does not copy the array on construction, and the default accessor returns the **exact same reference**.

```java
public record UnsafeBytes(byte[] bytes) {
}
```

```java
byte[] source = {1, 2, 3};
var value = new UnsafeBytes(source);
source[0] = 9;            // value.bytes()[0] also becomes 9
value.bytes()[1] = 8;    // mutation via accessor

var a = new UnsafeBytes(new byte[]{1, 2, 3});
var b = new UnsafeBytes(new byte[]{1, 2, 3});
System.out.println(a.equals(b)); // false
```

**The second bug:** the record's default `equals()`/`hashCode()` compares components directly; for arrays, that means **reference equality**, not element-by-element comparison. Hence two distinct arrays with identical bytes are unequal under the default record implementation.

### Solution When You Must Hold an Array

```java
// domain/ByteSequence.java
import java.util.Arrays;
import java.util.Objects;

public record ByteSequence(byte[] bytes) {
    public ByteSequence {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ByteSequence value
            && Arrays.equals(bytes, value.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }

    @Override
    public String toString() {
        return "ByteSequence[length=" + bytes.length + "]";
    }
}
```

Here:

- **Copy-in:** the constructor `clone()`s the array, eliminating caller aliasing.
- **Copy-out:** the accessor returns a copy, preventing callers from mutating the stored array.
- **Value equality:** `Arrays.equals()` and `Arrays.hashCode()` replace reference equality.
- **Controlled representation:** avoids printing raw byte contents into logs. For sensitive data like secrets/tokens, also consider memory handling and constant-time comparison; this example **does not by itself constitute a security design for secrets**.

For multidimensional arrays, `clone()` copies only the **outermost array**, leaving inner arrays still shared. You must copy level by level (or convert to another immutable type) and implement matching deep equality. There is no universal `clone()` call that makes an entire object graph immutable.

**Performance note:** every call to `bytes()` allocates a new array. For large binary payloads, consider a controlled-access API, a dedicated immutable container, or another model. Do not drop copy-out just to optimize before correctness requirements are clear.

## 5. Collections: What `List.copyOf()` Does and Does Not Help With

Since Java 10, `List.copyOf(collection)` creates an **unmodifiable list** whose contents at creation time are detached from the original mutable list. This is usually a strong choice for a record holding a `List` **of already-immutable elements**.

### 5.1. Defensive Copying in the Canonical Constructor

```java
// domain/OrderLine.java
import java.util.Objects;

public record OrderLine(String sku, int quantity) {
    public OrderLine {
        sku = Objects.requireNonNull(sku, "sku").strip();
        if (sku.isEmpty()) {
            throw new IllegalArgumentException("SKU_REQUIRED");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("QUANTITY_MUST_BE_POSITIVE");
        }
    }
}
```

```java
// domain/OrderLines.java
import java.util.List;
import java.util.Objects;

public record OrderLines(List<OrderLine> lines) {
    public OrderLines {
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("ORDER_LINES_REQUIRED");
        }
    }
}
```

Result:

```java
import java.util.ArrayList;
import java.util.List;

var input = new ArrayList<>(List.of(new OrderLine("A-1", 2)));
var orderLines = new OrderLines(input);

input.clear();              // does not alter orderLines
System.out.println(orderLines.lines().size()); // 1
// orderLines.lines().add(new OrderLine("B-2", 1));
// -> UnsupportedOperationException
```

In this example **there is no need to override `lines()`**, because the list has already been copied into an unmodifiable list, and each element is a record holding `String` and `int` (both suitable for immutability). To add an item, construct a **new `OrderLines`** rather than mutating the old list.

`List.copyOf()` rejects `null` elements; extra rules like non-empty lists, no duplicate SKUs, or bounded total quantity must be explicitly checked in the constructor/use case if required by domain policy.

### 5.2. Do Not Confuse a Copy with an Unmodifiable View

`Collections.unmodifiableList(source)` returns a **view that forbids mutation through the view itself**, but if `source` remains mutable, mutations to `source` show up through the view.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

var source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("B");
System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
```

Hence, wrapping a list in an unmodifiable view **does not eliminate input aliasing**. `List.copyOf()` is a readable solution for a point-in-time list snapshot, subject to the depth caveat below.

### 5.3. `List.copyOf()` Copies the Collection, Not Each Element

```java
import java.util.List;

final class MutableDiscount {
    private int percent;

    MutableDiscount(int percent) {
        this.percent = percent;
    }

    int percent() {
        return percent;
    }

    void setPercent(int newPercent) {
        this.percent = newPercent;
    }
}

record UnsafeDiscountRules(List<MutableDiscount> discounts) {
    public UnsafeDiscountRules {
        discounts = List.copyOf(discounts);
    }
}
```

```java
var discount = new MutableDiscount(5);
var rules = new UnsafeDiscountRules(List.of(discount));

discount.setPercent(40);
System.out.println(rules.discounts().get(0).percent()); // 40
```

The list forbids adding/removing elements, yet **the `MutableDiscount` element remains mutable**. This is not deep immutability. `Set.copyOf()` and `Map.copyOf()` carry the exact same limitation regarding the elements, keys, and values they reference.

The cleanest fix is usually to **convert elements to an immutable value object**:

```java
public record DiscountPercent(int value) {
    public DiscountPercent {
        if (value < 0 || value > 100) {
            throw new IllegalArgumentException("INVALID_DISCOUNT_PERCENT");
        }
    }
}
```

Then use `List<DiscountPercent>` and `List.copyOf()`. If forced to accept a mutable class from a legacy API, a boundary mapper can convert each element into a **new** `DiscountPercent` before creating the unmodifiable list.

### 5.4. Nested Collections Must Be Copied at Each Level

For example, a study plan uses a list of sessions, each containing a list of module codes:

```java
// domain/StudyPlan.java
import java.util.List;
import java.util.Objects;

public record StudyPlan(List<List<String>> sessions) {
    public StudyPlan {
        Objects.requireNonNull(sessions, "sessions");
        sessions = sessions.stream()
            .map(session -> List.copyOf(session))
            .toList();
    }
}
```

`Stream.toList()` (Java 16+) creates an unmodifiable outer list; `List.copyOf(session)` creates an unmodifiable inner list. Both levels are detached from the mutable input lists; leaf elements are immutable `String`s.

```java
import java.util.ArrayList;
import java.util.List;

var session = new ArrayList<>(List.of("JAVA"));
var all = new ArrayList<List<String>>();
all.add(session);

var plan = new StudyPlan(all);
session.add("SQL");           // does not change plan
all.clear();                 // does not change plan
System.out.println(plan.sessions()); // [[JAVA]]
```

This works well **because the data shape is known in advance** and `String` is immutable. With `List<Map<String, MutableThing>>`, you must continue inspecting/mapping elements inside the map. Blindly “deep-copying everything” without defining object-graph boundaries is expensive and can fail on cyclic graphs.

## 6. Observable Immutability and Aliasing Across Other Types

`List` and arrays are not the only risks. You must inspect every component that external code might retain or mutate.

| Component | Immutability Capability | Typical Handling |
| --- | --- | --- |
| `String`, primitives, enums, `UUID` | Immutable in normal usage | Use directly; still validate value range |
| `BigDecimal`, `BigInteger`, `LocalDate`, `Instant` | Immutable | Can use directly; check scale, time zone/business meaning if relevant |
| `java.util.Currency` | Immutable currency metadata | Use directly; specify minor-unit rules |
| `java.util.Date`, `Calendar` | Mutable | Prefer `java.time`; if required, copy-in and copy-out |
| `byte[]`, `int[]`, object arrays | Mutable | Clone/copy per level; handle equality/hashCode |
| `ArrayList`, `HashMap`, `HashSet` | Mutable | Create unmodifiable snapshots; check elements/keys/values too |
| `List.copyOf()` of mutable elements | Unmodifiable list, mutable elements | Convert elements to immutable types or copy needed data |
| `StringBuilder`, `AtomicInteger`, `AtomicReference` | Mutable | Do not place directly in value objects needing deep immutability |
| Record holding a mutable component | **Does not become deeply immutable automatically** | Handle components and aliasing boundaries just like a regular class |

### Date: Example of Copy-In and Copy-Out

If a legacy API only accepts `Date`, you can wrap it:

```java
import java.util.Date;
import java.util.Objects;

public record LegacyTimestamp(Date value) {
    public LegacyTimestamp {
        value = new Date(
            Objects.requireNonNull(value, "value").getTime()
        );
    }

    @Override
    public Date value() {
        return new Date(value.getTime());
    }
}
```

However, for new domains, `Instant` or `LocalDate` is much simpler because both are inherently immutable. Choosing the right type must match meaning: a **birth date** typically needs no time zone like an absolute instant, whereas a **transaction timestamp** requires a different model.

### Deep Immutability Does Not Mean Holding Zero References

A record can hold `List<Money>` and still be considered deeply immutable with respect to observable data if:

1. The list is snapshotted at creation.
2. Accessors expose no way to mutate the list.
3. Each `Money` element inside is immutable.
4. No backdoors (callbacks, views, static mutable state, dependent mutable objects) allow changing the held values.

What we are protecting is that **the observable value meaning cannot change by itself over time**. Having internal mutable data for caching, synchronization, or lazy evaluation can be valid in carefully crafted classes, yet usually adds complexity and is ill-suited for simple record-based value objects.

## 7. Canonical Constructors and Normalization Rules

Records support a **compact canonical constructor** to place invariants at the single point of value creation:

```java
// domain/EmailAddress.java
import java.util.Locale;
import java.util.Objects;

public record EmailAddress(String value) {
    public EmailAddress {
        value = Objects.requireNonNull(value, "value").strip();
        if (value.isBlank()) {
            throw new IllegalArgumentException("EMAIL_REQUIRED");
        }
        // Illustrates canonicalization only per system-specific rules.
        // Do not default to lowercasing the entire email without confirmed policy.
    }
}
```

The snippet above **only checks non-blankness**, not a production email validator. Rules for casing, Unicode, whitespace, phone numbers, postal codes, or currencies must follow **business rules and integration contracts**, not arbitrary technical shortcuts.

### Requirements to Decide Before Writing the Constructor

| Issue | Business Question |
| --- | --- |
| Normalization | Are “A-01” and “a-01” the same item code? |
| Null | Can the value be absent, or should there be a distinct “unspecified” type? |
| Value range | Must quantities be positive, non-negative, or can they be negative for returns? |
| Precision | When is money rounded, under what rule, and for which currencies? |
| Ordering | Are two lists with the same elements in different order the same value object? |
| Duplicates | Would a `Set` lose multiplicity or priority information? |
| Error state | Should the constructor throw an exception, or does the use case need a structured error list? |

Records generate `equals()` from the components actually stored. If equality must reflect **normalized values**, ensure normalization occurs before fields are assigned; if complex custom equality is needed, consider an explicit class rather than forcing a record.

### A Record Is Re-Created Rather Than Mutated in Place

```java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("POSITIVE_QUANTITY_REQUIRED");
        }
    }

    public Quantity plus(int delta) {
        return new Quantity(Math.addExact(value, delta));
    }
}
```

If `plus()` produces an invalid number, the new constructor rejects it. The caller receives a **new `Quantity`**; the previous value remains untouched. This fits how value objects protect policies in the core, while an entity can hold a new `Quantity` reference when the business updates a quantity.

## 8. Value Objects Across Clean Architecture Layers

Domain value objects should describe **business meaning**, not storage layout or frameworks. For example:

- `Money`, `Quantity`, `OrderLines` belong to the domain when they hold value rules.
- `PlaceOrder` is a use case coordinating entities, value objects, and output ports.
- `OrderRepository` is an output port owned by the appropriate application/domain layer.
- `SqlOrderRepository` is an adapter mapping values to SQL/ORMs.
- The HTTP adapter converts JSON into input data; the composition root instantiates adapters and injects them into use cases.

```mermaid
flowchart LR
    Http["HTTP adapter"] --> UseCase["PlaceOrder use case"]
    UseCase --> Entity["Order entity"]
    Entity --> Money["Money / Quantity (records)"]
    UseCase --> Port["OrderRepository port"]
    Sql["SQL / ORM adapter"] --> Port
    Sql --> Entity
    Sql --> Money
    Root["Composition root"] --> Http
    Root --> UseCase
    Root --> Sql
```

**Arrows indicate source code dependencies.** A record is a domain-layer value not because of the `record` keyword, but because **its semantics and rules** do not depend on SQL, HTTP, or frameworks. At runtime, the use case can call the SQL adapter through the port, while the use case source code still depends only on contracts and the core.

### 8.1. Example of a Boundary with Value Objects

Suppose an API receives an order with quantity and money. The HTTP adapter can read JSON and construct `Quantity` and `Money` at the appropriate boundary; the domain and use case need not know about `HttpServletRequest` or serialization library annotations.

```java
// application/ports/OrderRepository.java
package application.ports;

import domain.Order;

public interface OrderRepository {
    void save(Order order);
}
```

```java
// domain/Order.java (abbreviated illustration)
package domain;

import java.util.Objects;
import java.util.UUID;

public final class Order {
    private final UUID id;
    private final Money total;

    public Order(UUID id, Money total) {
        this.id = Objects.requireNonNull(id, "id");
        this.total = Objects.requireNonNull(total, "total");
    }

    public UUID id() { return id; }
    public Money total() { return total; }
}
```

```java
// application/PlaceOrder.java
package application;

import application.ports.OrderRepository;
import domain.Money;
import domain.Order;
import java.util.Objects;
import java.util.UUID;

public final class PlaceOrder {
    private final OrderRepository orders;

    public PlaceOrder(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public UUID execute(UUID orderId, Money total) {
        var order = new Order(orderId, total);
        orders.save(order);
        return order.id();
    }
}
```

This illustration shows **dependency direction and boundary crossing**. A real ordering workflow must compute totals from order lines, apply pricing policies, manage transactions, check authorization, and enforce consistency; never blindly trust a client-supplied total amount without verification. The SQL adapter maps `Money.minorUnits()` and `Money.currency()` to columns, while the composition root wires the concrete `OrderRepository` implementation into `PlaceOrder`.

### 8.2. Should Records Be Used Directly as ORM Entities?

In traditional JPA, entities typically must satisfy requirements such as **being a non-final class with a no-arg constructor of appropriate visibility**. Records are `final` and lack a default no-arg constructor for all components, so they are **not the normal choice for JPA-managed entities**. Some frameworks/versions may support records as **projections, DTOs, or embeddables** under specific rules; that does not mean every record can replace a JPA entity.

A straightforward way to obey the Dependency Rule:

```text
HTTP JSON
    ↓ input adapter
PlaceOrder (use case) → Money / Order (domain)
    ↓ OrderRepository port
SqlOrderRepository (adapter)
    ↓ mapper
JPA entity / SQL row / database
```

**Do not add ORM annotations onto `Money` just to make SQL persistence easier** if the goal is an infrastructure-independent domain. Mappers can read record components via accessors to populate storage models; on read, mappers invoke domain constructors/factories to **re-validate invariants** on persisted data.

### 8.3. A Record Used as a DTO Does Not Become a Domain Policy

A record like `record CreateOrderRequest(String id, long amount) {}` can serve as an HTTP input DTO. The keyword “record” does not make it a business value object. In the domain, `Money` expresses units, addition rules, and equality; in the adapter, `CreateOrderRequest` simply packages protocol data.

Avoid letting the domain import request/response types or ORM objects. Even when both sides use records, **the Dependency Rule looks at import direction and contract meaning**, not the `record` keyword.

## 9. Testing Deep Immutability and Equality with JUnit

Testing records should not stop at checking accessors. You should deliberately **attempt mutation from every entry and exit point**, and confirm values remain intact. The tests below use JUnit 5, assuming the `Money`, `OrderLine`, `OrderLines`, and `ByteSequence` records were created in separate files as above.

### 9.1. Money and Domain Invariants

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Currency;
import org.junit.jupiter.api.Test;

class MoneyTest {
    @Test
    void sameValueMeansEqualMoney() {
        var usd = Currency.getInstance("USD");
        var first = new Money(125L, usd);
        var second = new Money(125L, usd);

        assertEquals(first, second);
        assertEquals(first.hashCode(), second.hashCode());
        assertNotSame(first, second);
    }

    @Test
    void addingMoneyCreatesNewValue() {
        var usd = Currency.getInstance("USD");
        var original = new Money(125L, usd);
        var result = original.add(new Money(75L, usd));

        assertEquals(200L, result.minorUnits());
        assertEquals(125L, original.minorUnits());
    }

    @Test
    void cannotAddDifferentCurrencies() {
        var usd = new Money(100L, Currency.getInstance("USD"));
        var eur = new Money(100L, Currency.getInstance("EUR"));

        assertThrows(IllegalArgumentException.class, () -> usd.add(eur));
    }
}
```

### 9.2. Collection Snapshots and Preventing Mutation Through Accessors

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderLinesTest {
    @Test
    void inputMutationCannotChangeValue() {
        var input = new ArrayList<>(List.of(new OrderLine("A-1", 2)));
        var value = new OrderLines(input);

        input.clear();
        assertEquals(1, value.lines().size());
        assertEquals("A-1", value.lines().get(0).sku());

        assertThrows(UnsupportedOperationException.class,
            () -> value.lines().add(new OrderLine("B-2", 1)));
    }

    @Test
    void equalLinesHaveEqualValues() {
        var a = new OrderLines(List.of(new OrderLine("A-1", 2)));
        var b = new OrderLines(List.of(new OrderLine("A-1", 2)));

        assertEquals(a, b);
        assertEquals(a.hashCode(), b.hashCode());
    }
}
```

### 9.3. Arrays Must Be Defended on Both Sides

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ByteSequenceTest {
    @Test
    void bothInputAndAccessorAreDefensivelyCopied() {
        byte[] source = {1, 2, 3};
        var value = new ByteSequence(source);

        source[0] = 99;
        byte[] exposed = value.bytes();
        exposed[1] = 88;

        assertArrayEquals(new byte[]{1, 2, 3}, value.bytes());
    }

    @Test
    void equalityUsesArrayContents() {
        var a = new ByteSequence(new byte[]{1, 2, 3});
        var b = new ByteSequence(new byte[]{1, 2, 3});

        assertEquals(a, b);
        assertEquals(a.hashCode(), b.hashCode());
    }
}
```

These tests verify **observable immutability across the tested access paths**. They do not replace reviewing untested nested components, multi-threaded flows, serialization, or ORM integration.

### 9.4. Testing Adapters and Contracts

For a `Money` persisted through an SQL adapter, integration tests are needed to confirm:

1. Writing and reading back the exact **minorUnits** and currency code, with no accidental rounding.
2. Constructors/factories reject invalid stored data rather than silently constructing broken value objects.
3. Mappers do not pass mutable driver references into domain records.
4. When the schema changes, value equality and semantics **remain unchanged** per the application contract.

When verifying the **Dependency Rule**, add static checks ensuring `domain` does not import `infrastructure`, JPA, HTTP frameworks, or storage SDKs. Even a deeply immutable record carrying ORM annotations can **violate architectural dependency direction**.

## 10. Common Mistakes and How to Fix Them

| Mistake | What Can Go Wrong | How to Fix |
| --- | --- | --- |
| “Records are automatically deeply immutable.” | Mutable components still change, causing silent bugs | Inspect the entire object graph and aliasing |
| Only placing a `List` inside a `final` component | List can be added to/cleared via another reference | Snapshot in constructor, return unmodifiable data |
| Using `Collections.unmodifiableList(source)` while retaining `source` | View reflects mutations to `source` | Use `List.copyOf()` for an appropriate snapshot |
| Using `List.copyOf()` with mutable elements | Elements still change after record creation | Convert elements to immutable value objects |
| Copying an array in constructor yet returning the raw array from accessor | Callers mutate contents through the accessor | Clone on both copy-in and copy-out |
| Record holding an array while relying on auto-generated `equals()` | Two arrays with identical contents compare unequal | Sync `Arrays.equals()` and `Arrays.hashCode()` |
| Overriding `equals()` and forgetting `hashCode()` | Breaks hash-based collection contracts | Define equality and hash over the same values |
| Using `BigDecimal` without deciding scale | Numerically “equal” values compare unequal | Define canonical representation and arithmetic rules |
| Adding setters/mutating logic to an object while calling it a value object | Value can change unexpectedly | Create a new value for each business change |
| Using records as JPA entities while ignoring provider rules | Mapping/constructors/proxies may fail | Use a JPA-compatible persistence model; records for domain/DTO where fitting |
| Applying arbitrary string normalization | Can alter meaning of emails, SKUs, identifiers | Confirm business rules before normalizing |
| Treating an API request record as domain policy | Protocol leaks into the core | Separate adapter DTOs from domain value objects |
| Deep-copying every object regardless of size | Increases time and memory, still misses complex graphs | Prefer immutable components; bound copy boundaries and measure cost |

## 11. Workflow for Choosing Record vs. Class for a Value Object

A short, pragmatic workflow:

1. **Confirm domain language:** is this a **value** or an object with its own identity/lifecycle? Should two instances with equal components be treated as the same value?
2. **List invariants:** nullability, emptiness, value ranges, units of measurement, normalization rules, comparison, and failure cases.
3. **Inspect every component:** inherently immutable, mutable, array, collection, nested object, or service reference?
4. **Design copy-in and copy-out:** when needed, copy on entry; never expose internal mutable state to callers.
5. **Define equality/hashCode:** default record behavior suffices when all components have proper equality; for arrays or special canonicalization, design explicitly.
6. **Check dependency direction:** domain value objects need no ORM, HTTP, database, or DI container; mapping happens in adapters.
7. **Write immutability-breaking tests:** attempt mutating inputs and outputs, nulls, numeric bounds, overflow, nested mutation, and mapper round-trips.
8. **Balance cost:** when a record requires heavy copying/overrides/custom behavior or wraps a large mutable API, a **handwritten immutable class** can be clearer.

### Quick Decision Table

| Case | Suggested Choice | Notes |
| --- | --- | --- |
| Small value, immutable components, component-wise equality | `record` | Leverage generated constructor and methods |
| Record with `List<String>` or immutable `List<OrderLine>` | `record` + `List.copyOf()` | Guard nested components as well |
| Record with `byte[]` | `record` + copy both ways + custom equality/hash | Weigh copy cost and representation |
| Record with `List<MutableThing>` | Convert to immutable type before creation | `List.copyOf()` alone is not enough |
| Value with complex invariants/equality needing data hiding | Custom immutable class | Do not force a record if it obscures code |
| Object with identity and business state transitions | Domain entity | Records are not a default fit for state-mutating entities |
| Class managed by JPA ORM | JPA-compatible persistence model | Records usually fit DTOs/projections/domain values better |

## 12. Hands-On Exercises

**Exercise A — Spotting Mutation:** Given `record Cart(List<String> items) {}`. A caller passes an `ArrayList`, then removes items from the original list. Explain why `Cart` changes contents even though the record is `final`. Write a constructor using `List.copyOf()` and test it with JUnit.

**Exercise B — Mutable Elements:** Given `record PromotionRules(List<MutableDiscount> rules)` whose constructor already calls `List.copyOf()`. Demonstrate that `PromotionRules` can still be mutated via the old element reference; propose an immutable `DiscountPercent` to eliminate aliasing.

**Exercise C — Array Equality:** Two `record HashValue(byte[] data)` instances are built from two arrays with identical bytes. Why can the default `equals()` return `false`? Add defensive copying, `Arrays.equals()`, and `Arrays.hashCode()`, then write tests.

**Exercise D — BigDecimal:** Design `Price` so that `1.0` and `1.00` compare equal when policy dictates. Present the choices of normalizing scale vs. storing minor units; point out the limitations of each choice across multiple currencies.

**Exercise E — Records and ORM:** A project stores `Money` in an `orders` table using JPA. Sketch the differences between `Money` in the domain, `OrderJpaEntity` in infrastructure, and the mapper. Identify the valid import direction per the Dependency Rule.

**Exercise F — Nested Collections:** Fix `record Schedule(List<List<String>> slots)` so mutating either the outer list or inner lists has no effect on the record. Then replace `String` with a mutable class and explain how the design must change.

### Quick Check Questions

1. What does a record guarantee at the **reference field** level, and what does it not guarantee for the **referenced object**?
2. Why does `List.copyOf()` differ from `Collections.unmodifiableList()` when the source is mutated?
3. When must a record accessor be overridden? Why is that insufficient without copying in the constructor?
4. How does auto-generated `equals()` handle arrays? What happens if a mutable array is used inside a `HashMap` key?
5. Why must `BigDecimal.equals()` be examined before designing `Money`?
6. Is a deeply immutable record automatically a domain value object? What defines the boundary?
7. Are records suitable for typical JPA-managed entities, and why distinguish DTOs/projections from entities?
8. When is a handwritten immutable class clearer than a record?

## 13. Conclusion

**A record is a tool for expressing value-based data, not a “deep immutability switch.”** Component fields are `final`, yet a record holding a `List`, array, `Date`, or mutable object can still change its observable contents. To use records as trustworthy value objects, define domain invariants, normalize in the constructor, defensively copy at necessary boundaries, use immutable components, and ensure `equals()`/`hashCode()` match true value semantics.

In Clean Architecture, these value objects belong to **inner policies** whenever they carry business rules. Use cases and entities interact through framework-independent types, while adapters handle JSON, SQL, JPA, and technical mappings. Combining **true immutability** with the **Dependency Rule** keeps rules testable, prevents aliasing bugs, and lets the system swap storage or UI technologies without changing domain semantics.
