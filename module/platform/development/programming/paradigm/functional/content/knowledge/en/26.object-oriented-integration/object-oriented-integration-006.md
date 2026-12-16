# Designing Value Objects Instead of Unnecessarily Stateful Entities

In an object-oriented system, it is easy to create classes with multiple fields, setters, and dedicated lifecycles simply because a group of data needs a name. For instance, a **Price** with a **setAmount** method, an **Address** with a row of setters, or a **DateRange** with two independently mutable attributes. This style may feel familiar, yet it frequently raises hard questions: who is allowed to mutate the object, do two places referencing the same object affect each other, and does a validated value stay valid after the next mutation?

In many cases, such objects are **not entities with independent identity and lifecycles**, but **value objects**: they are identified by **content**, not by an ID or memory address. Instead of mutating state in place, we create a new value when an update is needed. The result is code that is easier to reason about, has fewer hidden dependencies, and aligns with **immutable data, pure functions, and composition** in functional programming.

This lesson belongs to the **Object-Oriented Integration** chapter of the **FUNCTIONAL_PROGRAMMING** module. The goal is not to declare that every class must be immutable, but to learn how to **distinguish situations that genuinely need identity and lifecycle** from places that only need a value with validity rules. Java serves as the illustrative language, showing Java 8 implementations and optional **record** syntax from Java 16+.

## Learning Objectives

After this lesson, you can:

1. Distinguish **entity**, **value object**, **DTO**, and **state snapshot** by semantics, not just syntax.
2. Recognize signs that a mutable class has **unnecessary state**.
3. Design value objects with **invariants**, **immutable types**, **value-based equality**, and updates via **new values**.
4. Avoid shallow-immutability pitfalls: **`final` holding mutable references**, **getters returning internal collections**, and **records containing mutable components**.
5. Write functional-style operations: **explicit inputs, new outputs, no modification of source objects**.
6. Know when to **keep real entities** such as accounts, orders, or transaction sessions because identity and lifecycle matter.
7. Integrate value objects into OO systems with repositories, ORMs, JSON, and I/O without blurring side-effect boundaries.
8. Test invariants, equality, non-sharing of mutable state, and performance trade-offs.

## 1. Entities and Value Objects Are Different Concepts

### 1.1. Entity: What Matters Is **Which Object It Is**

An **entity** maintains continuous identity across its business lifecycle. Two user records sharing the same name and date of birth are not automatically the same person. Two orders with identical amounts and items can still be **two distinct orders** if they have separate IDs or transaction histories.

~~~text
Order(id=ORD-101, status=NEW, total=200)
   |
   | confirm payment
   v
Order(id=ORD-101, status=PAID, total=200)

Order identity remains ORD-101.
Business state evolves across its lifecycle.
~~~

Entities can be implemented as mutable or immutable. **Needing identity** does not mean **requiring public setters**; an immutable entity can return a new version carrying the same ID after a valid state transition.

### 1.2. Value Object: What Matters Is **What the Value Is**

A **Money** of 125,000 VND does not need a separate ID just to distinguish it from another Money of 125,000 VND. A **DateRange** from day A to day B needs no independent lifecycle if it only describes a span of dates. Two value objects are equal when their **domain-meaningful components** are equal.

~~~text
Money(125000, "VND")     Money(125000, "VND")
        |                         |
        +------ equal by value ---+

Money(125000, "VND")  ≠  Money(125000, "USD")
                           Currency is also part of the meaning.
~~~

Guiding mindset: **“Changing a value” means creating a different value**, not altering an object with continuous identity.

### 1.3. Both Are Java Classes, Yet Their Contracts Differ

| Criterion | Entity | Value object |
| --- | --- | --- |
| Identity | Meaningful independently of current attributes | Usually identified by content |
| Lifecycle | Has history, states/state transitions | Usually needs no separate lifecycle |
| Comparison | Usually by domain ID and identity policy | By the attributes forming the value |
| Change | Per business rules; may produce new version | Prefer creating a new value |
| Examples | Account, Order, Customer | Money, EmailAddress, DateRange, Quantity |
| Persistence | May need ID, version, optimistic lock | Usually persisted with owning entity |
| Risk | Losing identity or history when recreated | Mutating content silently affects other places |

**Warning:** this table is a design criterion, not a rule saying “every class with an ID is an entity.” For instance, a multi-character **postal code** can be a value; storing it in a table with a technical primary key does not automatically give it business identity.

### 1.4. DTOs and Snapshots Are Not Synonymous with Value Objects

A **DTO (Data Transfer Object)** is primarily a structure for transporting data across layers or over the network. It may be mutable to accommodate frameworks, have blank fields, or hold unvalidated state. A **value object** must enforce **business domain rules** and value equality.

A **snapshot** is a capture of state at a point in time. A snapshot may contain value objects or have an immutable structure; however, taking a snapshot of **Order(id=...)** does not stop Order from being an entity. It is merely a representation of entity state at one moment.

## 2. Why Does Unnecessary Mutable State Cause Trouble?

Consider a price class written like a “mini entity”:

~~~java
class MutablePrice {
    private long amountCents;
    private String currency;

    MutablePrice(long amountCents, String currency) {
        this.amountCents = amountCents;
        this.currency = currency;
    }

    long getAmountCents() {
        return amountCents;
    }

    void setAmountCents(long amountCents) {
        this.amountCents = amountCents;
    }

    void setCurrency(String currency) {
        this.currency = currency;
    }
}
~~~

This object has no ID or separate history. Yet two different parts of a program can hold **the same reference**:

~~~java
MutablePrice price = new MutablePrice(10_000L, "VND");
MutablePrice selectedPrice = price;

price.setAmountCents(500L);

System.out.println(selectedPrice.getAmountCents()); // 500
~~~

The variable **selectedPrice** was never reassigned, yet its observed value changed because the object is shared. This is **aliasing**: multiple references pointing to a single mutable object.

### 2.1. Validity Rules Are Easily Broken

If every price must be non-negative, have a currency, and match units, public setters force us to revalidate on every operation:

~~~java
// Dubious states:
price.setAmountCents(-100L);
price.setCurrency(null);
~~~

An object valid at creation time can be put into an invalid state later. The program must constantly ask: **“who modified it since the last check?”**

### 2.2. External State Breaks Function Purity

~~~java
static long calculateDiscount(MutablePrice price) {
    return price.getAmountCents() / 10;
}
~~~

Looking at the signature, a reader might assume **same input → same output**. Yet if the same price object is modified elsewhere, two consecutive calls with **the exact same reference** can return different results. This makes reasoning via expression substitution (*referential transparency*) difficult.

### 2.3. Impact on Caches, Maps, and Concurrency

If a mutable object is used as a **HashMap key** and fields involved in equals/hashCode are modified, key lookup can fail. If multiple threads read/write mutable fields without synchronization, race conditions or inconsistent state observations can arise.

Not every mutable object is wrong. An **actively edited shopping cart**, an **ORM-managed entity**, an **algorithmic buffer**, or a **UI input object** may need mutation. The right question is: **does this mutation serve genuine identity, lifecycle, or performance needs, or is it just a habit of adding setters?**

## 3. When to Choose a Value Object?

A class is a strong candidate to become a value object when:

1. Two instances with equal contents are **business-interchangeable**.
2. There is no requirement to track **independent history** per instance.
3. Updates can be expressed as **creating a new value**.
4. There are **invariants** tied to the field group itself, such as a date range always satisfying **start ≤ end**.
5. Multiple actors do not need to steer a single mutable object via shared references.
6. The value is needed as a **function parameter, return value, Map key, or component of a larger model**.

### 3.1. Common Examples

| Domain concept | Candidate | Reason |
| --- | --- | --- |
| Money amount and currency | Money | Cannot add two different currencies without conversion |
| Normalized email address | EmailAddress | Has invariants and comparison rules to define |
| Date span | DateRange | start/end have a valid ordering relation |
| Geometric dimensions | Dimensions | width/height have units and bounds |
| Coordinates | Coordinate | Two components form a single value |
| Item count | Quantity | Integer value with invariants/units |
| Search filters | SearchCriteria | Can be treated as an immutable query description |
| Pagination parameters | PageRequest | page/size form a configuration value |

### 3.2. When **Not** to Erase Identity

**BankAccount** has a balance, owner, and transaction history that must be tracked under a specific identity. Two accounts with the same balance are not the same account. **Order** and **User** also normally carry long-lived identity.

A good design can combine both:

~~~text
Order (Entity, with ID and lifecycle)
  |
  +-- Money (Value Object)
  +-- ShippingAddress (Value Object)
  +-- OrderLine (can be value or entity depending on business rules)
         |
         +-- Quantity (Value Object)
         +-- Money (Value Object)
~~~

**OrderLine** illustrates context dependency: if each order line is identified by a line ID and returned/exchanged individually over time, it may carry identity. If it is simply a value composing the order, replaced as a whole, it can be a value object. **Do not decide solely from class names or membership in a collection.**

## 4. Four Principles for Designing a Value Object

### 4.1. Enforce Invariants at Creation Time

Invalid values should be rejected at the object-creation boundary, rather than allowing a “half-valid” object to exist and hoping callers fix it later.

~~~java
final class Quantity {
    private final int units;

    private Quantity(int units) {
        if (units < 0) {
            throw new IllegalArgumentException(
                "Quantity cannot be negative"
            );
        }
        this.units = units;
    }

    static Quantity of(int units) {
        return new Quantity(units);
    }

    int getUnits() {
        return units;
    }
}
~~~

Here **Quantity.of(-1)** is rejected immediately. Choose invariants per business rules: an **inventory stock quantity** may allow 0, while an **order-line quantity** may require strictly greater than 0. Two concepts close in integer type do not necessarily share the same invariant.

### 4.2. Do Not Let Callers Mutate Internal State

For classic Java value objects, prefer:

- **`final` class** unless intentionally supporting inheritance.
- **`private final` fields** to prevent reference reassignment.
- **No setters** or methods returning internal mutable references.
- **Only immutable components**, or defensive copies for mutable components.

### 4.3. Define Equality by Domain Semantics

Two `Quantity` instances with equal `units` are considered the same value:

~~~java
import java.util.Objects;

@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof Quantity)) return false;
    Quantity that = (Quantity) other;
    return units == that.units;
}

@Override
public int hashCode() {
    return Integer.hashCode(units);
}
~~~

This snippet shows methods **placed inside the Quantity class**, not standalone external code. When overriding `equals`, you must override `hashCode` consistently: **a.equals(b) ⇒ a.hashCode() == b.hashCode()**. Comparison should be reflexive, symmetric, transitive, and consistent while the object is unchanged.

### 4.4. Every “Modification” Produces a New Value

~~~java
Quantity existing = Quantity.of(4);
Quantity updated = Quantity.of(existing.getUnits() + 2);

System.out.println(existing.getUnits()); // 4
System.out.println(updated.getUnits());  // 6
~~~

The old value remains intact; callers can choose to keep **existing** or use **updated**. When value objects provide `withX`/`plus` methods, those methods should **return a new object** rather than mutating `this`.

**Performance note:** Creating a new object is not mandatory in every case; an immutable object can return **this** when the value does not change and identity is not an issue. The property to guarantee is that **existing values are not mutated**, not that every call allocates a fresh memory address.

## 5. Java 8 Example: `Money` as a Value, Not an Entity

Money is a classic value object example because **amount and currency** must travel together. Using just a `double` or an untagged `amount` variable easily leads to meaningless additions.

The example below uses **`long` representing minor units**: dong, cents, or the subdivision chosen by the system. This convention is **explicitly captured in the data contract**, since not every currency has two decimal places. To stay focused on value objects, the example only validates three-letter currency codes, rather than acting as a full ISO 4217 validation or FX conversion library.

### 5.1. Complete Class with Immutability and Value Equality

~~~java
import java.util.Locale;
import java.util.Objects;

public final class Money {
    private final long minorUnits;
    private final String currency;

    private Money(long minorUnits, String currency) {
        this.minorUnits = minorUnits;
        this.currency = normalizeCurrency(currency);
    }

    public static Money ofMinor(long minorUnits, String currency) {
        return new Money(minorUnits, currency);
    }

    private static String normalizeCurrency(String raw) {
        Objects.requireNonNull(raw, "currency");
        String normalized = raw.trim().toUpperCase(Locale.ROOT);
        if (!normalized.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                "Currency code must be three letters"
            );
        }
        return normalized;
    }

    public long getMinorUnits() {
        return minorUnits;
    }

    public String getCurrency() {
        return currency;
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Cannot add/subtract different currencies"
            );
        }
    }

    public Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(
            Math.addExact(minorUnits, other.minorUnits),
            currency
        );
    }

    public Money minus(Money other) {
        requireSameCurrency(other);
        return new Money(
            Math.subtractExact(minorUnits, other.minorUnits),
            currency
        );
    }

    public Money times(int multiplier) {
        return new Money(
            Math.multiplyExact(minorUnits, multiplier),
            currency
        );
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Money)) return false;
        Money that = (Money) other;
        return minorUnits == that.minorUnits
            && currency.equals(that.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(minorUnits, currency);
    }

    @Override
    public String toString() {
        return currency + " " + minorUnits + " minor units";
    }
}
~~~

Save in **Money.java** to compile standalone. Methods **plus**, **minus**, and **times** return new values without modifying arguments or `this`. **Math.addExact**, **subtractExact**, and **multiplyExact** throw `ArithmeticException` on `long` overflow instead of silently wrapping around.

### 5.2. Trying Out `Money`

~~~java
Money price = Money.ofMinor(12_500L, "vnd");
Money shipping = Money.ofMinor(2_000L, "VND");
Money total = price.plus(shipping);

System.out.println(total.getMinorUnits()); // 14500
System.out.println(price.getMinorUnits()); // 12500 (unchanged)

Money sameValue = Money.ofMinor(12_500L, "VND");
System.out.println(price.equals(sameValue)); // true
System.out.println(price == sameValue);      // false

// Business-invalid:
// price.plus(Money.ofMinor(100L, "USD"));
~~~

**==** compares references. **equals** compares content and lets two distinct-reference objects represent the same value. Never make business decisions with **==** just because some instances might be cached or JVM-optimized.

### 5.3. Place Amount Invariants Where Used

`Money` allows negative amounts to express **refunds, adjustments, or balances owed**, since those can be valid. However, a listed **Price** may have to be non-negative. Do not force invariants of every monetary concept into one class when semantics differ.

~~~java
public final class Price {
    private final Money amount;

    public Price(Money amount) {
        this.amount = java.util.Objects.requireNonNull(
            amount, "amount"
        );
        if (amount.getMinorUnits() < 0L) {
            throw new IllegalArgumentException(
                "Unit price cannot be negative"
            );
        }
    }

    public Money getAmount() {
        return amount;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Price)) return false;
        Price that = (Price) other;
        return amount.equals(that.amount);
    }

    @Override
    public int hashCode() {
        return amount.hashCode();
    }
}
~~~

Here `Money` is immutable so the getter can return the **Money** reference directly without external callers mutating its contents. If a class held a mutable object, that practice would be **unsafe**.

### 5.4. `BigDecimal` Equality Requires a Consistent Policy

When using **BigDecimal**, note:

~~~java
import java.math.BigDecimal;

BigDecimal first = new BigDecimal("1.0");
BigDecimal second = new BigDecimal("1.00");

System.out.println(first.equals(second));    // false
System.out.println(first.compareTo(second)); // 0
~~~

**BigDecimal.equals** checks both value and scale; `compareTo` compares numeric value. If a value object uses `BigDecimal` for money, choose **a normalized form meaningful to the domain** (e.g., fixed scale per currency, explicit rounding) before defining `equals`/`hashCode`. Never override `equals` using `compareTo` while keeping `BigDecimal`'s default `hashCode`, as that breaks the `equals`/`hashCode` contract.

Example policy **strictly for USD with two decimal digits**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal usd = new BigDecimal("1.0")
    .setScale(2, RoundingMode.UNNECESSARY);

System.out.println(usd); // 1.00
~~~

This is an **example USD rule**, and scale 2 cannot be applied blindly to every currency. Serious financial systems must define scale, precision, exchange rate, rounding, and conversion policies at clear boundaries.

## 6. Immutability Must Hold Across the Entire Data Graph

Declaring **final** only prevents reassigning a variable or reference field. It **does not freeze the referenced object**.

### 6.1. Common Mistake with `List`

~~~java
import java.util.List;

final class BadCart {
    private final List<String> skuCodes;

    BadCart(List<String> skuCodes) {
        this.skuCodes = skuCodes; // Keeps caller's reference.
    }

    List<String> getSkuCodes() {
        return skuCodes; // Exposes internal list.
    }
}
~~~

If the caller keeps a reference to the passed list, they can add/remove elements after `BadCart` is created. The getter also permits direct mutation. **A `final` field does not make list contents immutable.**

### 6.2. Defensive Copying and Unmodifiable Views

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class CartItems {
    private final List<String> skuCodes;

    public CartItems(List<String> source) {
        Objects.requireNonNull(source, "source");
        List<String> copy = new ArrayList<>(source.size());
        for (String code : source) {
            Objects.requireNonNull(code, "sku code");
            if (code.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "SKU code cannot be empty"
                );
            }
            copy.add(code);
        }
        this.skuCodes = Collections.unmodifiableList(copy);
    }

    public List<String> getSkuCodes() {
        return skuCodes;
    }

    public CartItems withAddedSku(String code) {
        List<String> updated = new ArrayList<>(skuCodes);
        updated.add(code);
        return new CartItems(updated);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CartItems)) return false;
        CartItems that = (CartItems) other;
        return skuCodes.equals(that.skuCodes);
    }

    @Override
    public int hashCode() {
        return skuCodes.hashCode();
    }
}
~~~

Save in **CartItems.java** when running standalone. The constructor creates a **new copy**, wraps it with **unmodifiableList**, and rejects null or empty strings. Because **String is immutable**, this list's content cannot be altered via an element alias.

### 6.3. Updates Return a New Object

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> external = new ArrayList<>(
    Arrays.asList("SKU-A")
);

CartItems initial = new CartItems(external);
external.add("SKU-B"); // Does not modify initial.

CartItems next = initial.withAddedSku("SKU-C");

System.out.println(initial.getSkuCodes()); // [SKU-A]
System.out.println(next.getSkuCodes());    // [SKU-A, SKU-C]

// Throws UnsupportedOperationException:
// initial.getSkuCodes().add("SKU-D");
~~~

In this example, **equals/hashCode** uses **ordered list** semantics for `skuCodes`. If the domain treats SKUs as a **multiset of items** where order does not matter, model and compare by **item code + quantity** accordingly; do not rely on `List.equals` when it mismatches the domain.

### 6.4. Shallow Copy Is Insufficient for Mutable Elements

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.List;

List<Date> dates = new ArrayList<>();
Date date = new Date();
dates.add(date);

List<Date> copied = Collections.unmodifiableList(
    new ArrayList<>(dates)
);

date.setTime(0L); // Value inside copied also changes.
~~~

**new ArrayList<>(dates)** copies the list structure, not the `Date` objects. For deep immutability, switch to **java.time.LocalDate/Instant** (which are immutable) or defensively copy each `Date` on entry/exit per contract.

### 6.5. Getters Returning Arrays Must Copy

~~~java
import java.util.Arrays;

final class BinaryDigest {
    private final byte[] bytes;

    BinaryDigest(byte[] bytes) {
        this.bytes = Arrays.copyOf(bytes, bytes.length);
    }

    byte[] getBytes() {
        return Arrays.copyOf(bytes, bytes.length);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof BinaryDigest)) return false;
        BinaryDigest that = (BinaryDigest) other;
        return Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

With arrays, **Arrays.equals/hashCode** compares contents; default array `equals` only compares references. Both constructor and getter must copy to prevent callers from mutating internal data.

If `BinaryDigest` represents **cryptographic material or secrets**, constant-time comparison, zeroing sensitive memory, and other security requirements also apply; the example above teaches **defensive copying** and equality for non-sensitive binary data.

## 7. Java `record` Reduces Boilerplate, but Does Not Guarantee Deep Immutability

**Record** became a standard Java feature in **Java 16**. Records declare data structures with compiler-generated components, constructors, accessors, and `equals`/`hashCode`/`toString`, fitting many simple value objects.

### 7.1. Record with Immutable Components

~~~java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");
        if (end.isBefore(start)) {
            throw new IllegalArgumentException(
                "End date must be >= start date"
            );
        }
    }

    public boolean includes(LocalDate day) {
        Objects.requireNonNull(day, "day");
        return !day.isBefore(start) && !day.isAfter(end);
    }

    public DateRange withEnd(LocalDate newEnd) {
        return new DateRange(start, newEnd);
    }
}
~~~

**LocalDate** is immutable; a record disallows reassigning components after creation. The compact canonical constructor enforces invariants; **withEnd** returns a new `DateRange` and revalidates.

~~~java
DateRange stay = new DateRange(
    LocalDate.of(2026, 12, 1),
    LocalDate.of(2026, 12, 5)
);

DateRange extended = stay.withEnd(
    LocalDate.of(2026, 12, 7)
);

System.out.println(stay.end());     // 2026-12-05
System.out.println(extended.end()); // 2026-12-07
~~~

Records with immutable components integrate cleanly with pure functions: **DateRange → DateRange** or **DateRange × LocalDate → boolean**.

### 7.2. Records with Mutable `List` Still Have Holes

~~~java
// Java 16+; not safe for deep immutability:
record BadRoster(java.util.List<String> names) {}
~~~

~~~java
java.util.List<String> source =
    new java.util.ArrayList<>();
source.add("A");

BadRoster roster = new BadRoster(source);
source.add("B");

System.out.println(roster.names()); // [A, B]
~~~

Records **do not automatically copy components**. If a component is a mutable `List`, both the default constructor and accessor expose an alias.

### 7.3. Record with `List.copyOf`

~~~java
import java.util.List;
import java.util.Objects;

public record TeamRoster(List<String> names) {
    public TeamRoster {
        Objects.requireNonNull(names, "names");
        names = List.copyOf(names); // Java 10+
    }
}
~~~

**List.copyOf** creates an unmodifiable list and rejects `null` elements. Yet if elements are mutable objects, copying the structure **does not achieve deep immutability**. This uses Java 16+ for records, while `List.copyOf` has existed since Java 10.

### 7.4. Generated Equality Does Not Always Fit the Domain

Records compare components using their `equals` semantics, whereas for **arrays**, records use reference comparison on the array component. Two records holding **two distinct `byte[]` references with identical bytes** may not be `equals`.

If the domain needs **array content** comparison, use a wrapper with defensive copies and `Arrays.equals/hashCode`, or implement `equals/hashCode` explicitly. **Records do not automatically understand domain-specific invariants or equality.**

### 7.5. When to Choose a Class Over a Record

Choose a **`final class`** instead of a record when you need a public API that does not expose all state as components, want to keep internal representation flexible, or have complex invariants/equality. Choose a record when components are directly part of the data contract and Java's generated comparison reflects domain meaning.

The decision criterion is **domain modeling and invariant control**, not shorter line count.

## 8. Functional-Style Updates: Keep the Old Value, Return a New Value

A useful value object does more than “hold readable data.” It typically provides **clearly named transformations** returning another value object.

### 8.1. Replace Setters with Transformations

With a mutable class:

~~~java
// Stateful design:
// address.setCity("Da Nang");
// address.setPostalCode("550000");
~~~

Two setters can create an **intermediate inconsistent state**: city changed while postalCode has not yet changed, and another method might even read the object mid-way. With a value object, produce an atomic update as a whole:

~~~java
public final class ShippingAddress {
    private final String city;
    private final String postalCode;

    public ShippingAddress(String city, String postalCode) {
        if (city == null || city.trim().isEmpty()) {
            throw new IllegalArgumentException("Empty city");
        }
        if (postalCode == null || postalCode.trim().isEmpty()) {
            throw new IllegalArgumentException("Empty postal code");
        }
        this.city = city.trim();
        this.postalCode = postalCode.trim();
    }

    public String getCity() {
        return city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public ShippingAddress relocate(
            String newCity, String newPostalCode) {
        return new ShippingAddress(newCity, newPostalCode);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ShippingAddress)) return false;
        ShippingAddress that = (ShippingAddress) other;
        return city.equals(that.city)
            && postalCode.equals(that.postalCode);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(city, postalCode);
    }
}
~~~

This is a simplified example to teach immutability. In real applications, a **postal address** involves multiple fields, country formats, and cross-field validation rules; two independently non-empty city/postalCode strings are not enough to verify a real address.

~~~java
ShippingAddress original =
    new ShippingAddress("Hanoi", "100000");

ShippingAddress moved =
    original.relocate("Da Nang", "550000");

System.out.println(original.getCity()); // Hanoi
System.out.println(moved.getCity());    // Da Nang
~~~

**relocate** does not modify `original`. Both objects go through the invariant-checking constructor.

### 8.2. Old State Is Useful for Comparison and Testing

~~~java
ShippingAddress oldAddress =
    new ShippingAddress("Hanoi", "100000");

ShippingAddress proposed =
    oldAddress.relocate("Da Nang", "550000");

boolean changed = !oldAddress.equals(proposed);
System.out.println(changed); // true
~~~

With immutable data, **before/after** comparison is direct: no need to clone a mutable object right before calling a setter to preserve old state. However, this **does not automatically generate audit logs**; if legal/business change history is required, organize explicit events or persistence.

### 8.3. Pure Functions Taking Immutable Objects

~~~java
import java.util.Objects;

static boolean isInCity(
        ShippingAddress address, String city) {
    Objects.requireNonNull(address, "address");
    Objects.requireNonNull(city, "city");
    return address.getCity().equalsIgnoreCase(city);
}
~~~

Provided neither argument mutates, the call depends on no shared memory or timing. This is a **pure read function** within the described logic. **equalsIgnoreCase** is not a geographic normalization solution; the example merely shows decoupling read logic from mutable state.

### 8.4. With Collections: Map to New Values

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<ShippingAddress> addresses = Arrays.asList(
    new ShippingAddress("Hanoi", "100000"),
    new ShippingAddress("Hue", "530000")
);

List<ShippingAddress> updated = addresses.stream()
    .map(address -> "Hue".equals(address.getCity())
        ? address.relocate("Da Nang", "550000")
        : address)
    .collect(Collectors.toList());
~~~

The source `addresses` is unmodified. **Returning the same `address`** on the unchanged branch is acceptable because it is an immutable value object. The other branch creates a new value. This fits **map**, though it should only be used when predicate-based replacement matches actual business requirements.

## 9. Entities Keep Identity, While Value Objects Keep Internal State Safe

Do not interpret this lesson as “replace every `Order` with a value object.” An **Order** still has an **ID**, payment status, version, and state-transition rules. However, its **money amounts**, **shipping address**, or **tax parameters** can be modeled as value objects.

### 9.1. Distinguishing Identity from State Snapshots

~~~text
Order ID: O-2026-001
  state 1: NEW, total=Money(10000,VND)
       |
       v
  state 2: PAID, total=Money(10000,VND)

These are two states of the same entity by domain ID.
Money needs no separate entity ID to represent 10000 VND.
~~~

An **immutable entity** can still carry the same ID across versions. Updating an entity via copies requires a layer managing versions, transactions, or optimistic locking to avoid overwriting concurrent updates; snapshot immutability **does not solve persistence consistency on its own**.

### 9.2. Example of an Immutable Order with Identity and Value Objects

This example assumes the **Money** class defined in section 5.

~~~java
import java.util.Objects;

public final class Order {
    public enum Status { NEW, PAID }

    private final String id;
    private final long version;
    private final Money total;
    private final Status status;

    public Order(
            String id, long version, Money total, Status status) {
        if (id == null || id.trim().isEmpty()) {
            throw new IllegalArgumentException("Empty order ID");
        }
        if (version < 0L) {
            throw new IllegalArgumentException("Negative version");
        }
        this.id = id;
        this.version = version;
        this.total = Objects.requireNonNull(total, "total");
        this.status = Objects.requireNonNull(status, "status");
    }

    public String getId() {
        return id;
    }

    public long getVersion() {
        return version;
    }

    public Money getTotal() {
        return total;
    }

    public Status getStatus() {
        return status;
    }

    public Order withShippingFee(Money fee) {
        if (status != Status.NEW) {
            throw new IllegalStateException(
                "Cannot change fee after payment"
            );
        }
        return new Order(
            id,
            Math.addExact(version, 1L),
            total.plus(fee),
            status
        );
    }

    public Order markPaid() {
        if (status != Status.NEW) {
            throw new IllegalStateException(
                "Order is not in NEW status"
            );
        }
        return new Order(
            id,
            Math.addExact(version, 1L),
            total,
            Status.PAID
        );
    }
}
~~~

Here `Order` is an **entity by domain ID**, even though the class is immutable. On transitions, methods produce a new snapshot with the same `id` and incremented `version`. In this example, `fee` could be negative because `Money` permits negatives; if business rules mandate **non-negative shipping fees**, add an invariant in **withShippingFee** or use a dedicated `ShippingFee` type.

~~~java
Order draft = new Order(
    "O-2026-001",
    0L,
    Money.ofMinor(10_000L, "VND"),
    Order.Status.NEW
);

Order updated = draft.withShippingFee(
    Money.ofMinor(2_000L, "VND")
);

Order paid = updated.markPaid();

System.out.println(draft.getVersion());  // 0
System.out.println(updated.getVersion()); // 1
System.out.println(paid.getVersion());    // 2
System.out.println(paid.getStatus());     // PAID
~~~

This is an **in-memory state-transition model**. A real transactional application must handle two processes concurrently reading version 0, computing two distinct updates, and both attempting to save. The repository must enforce **version checks/optimistic locking or transactions** as required.

### 9.3. Entity Equality Should Not Blindly Copy Value Object Equality

If two `Order`s have different IDs yet identical `status` and `total`, they **do not become the same entity**. When implementing `equals/hashCode` for entities, you must choose a domain policy regarding identity, when IDs are assigned, ORM proxies, and pre-persistence state.

For value objects, component-wise equality is natural. For entities, **ID-based comparison** or specific identity management must be designed carefully. Never auto-generate `equals` over all mutable fields of an entity and use it as a `HashMap` key.

### 9.4. Avoid Entities for Lifecycle-Free Components

Suppose a system has an **order_shipping_address** table with a surrogate key generated by the ORM. That does not automatically mean `ShippingAddress` needs a separate domain entity. If the address is simply a **value on the order**, replaced as a whole per business rules, map it as a value object even if stored across multiple columns or an auxiliary table.

Conversely, if **shipping addresses have change histories, verification states, separate confirmations, and multiple actors referencing them by identity**, a dedicated entity may fit. Decisions must start from business semantics first, persistence second.

## 10. Boundary Between Functional Core and Imperative Shell

Value objects make the **pure business logic (functional core)** easy to test. The **imperative shell** layer handles reading/writing databases, calling APIs, controlling transactions, and publishing events.

~~~mermaid
flowchart TD
    A["HTTP / CLI / Message"] --> B["Imperative shell: accept input, I/O"]
    B --> C["Validate / convert DTO to value object"]
    C --> D["Functional core: rules, calculations, state transitions"]
    D --> E["New values / decisions / snapshots"]
    E --> F["Imperative shell: repository, transaction, send notifications"]
    F --> G["Result to caller"]
~~~

### 10.1. An I/O-Independent Calculation Function

~~~java
import java.util.List;
import java.util.Objects;

static Money calculateTotal(
        List<Money> prices, String currency) {
    Objects.requireNonNull(prices, "prices");
    Money zero = Money.ofMinor(0L, currency);
    return prices.stream().reduce(zero, Money::plus);
}
~~~

**calculateTotal** operates on immutable `Money` instances and **does not modify the input list**. With the specified currency and same-currency elements, it sums associatively with identity `0`. If the list contains a `Money` of a different currency, **plus** throws an error rather than mixing units.

~~~java
import java.util.Arrays;

Money total = calculateTotal(Arrays.asList(
    Money.ofMinor(4_000L, "VND"),
    Money.ofMinor(6_000L, "VND")
), "VND");

System.out.println(total.getMinorUnits()); // 10000
~~~

**Limitation:** If the list is concurrently mutated by another thread, streaming can be unsafe even though `Money` elements are immutable. The list itself may need a snapshot or clear ownership. Additionally, summing can overflow and `Math.addExact` will throw; error policy belongs to the calling API.

### 10.2. Service Orchestrating Side Effects

~~~java
// Architectural sketch: repository and gateway are interfaces
// supplied by the application; not a standalone program.

Order current = repository.load(orderId);
Order proposal = current.withShippingFee(shippingFee);

repository.saveIfVersionMatches(
    proposal,
    current.getVersion()
);

// If events need publishing or payment gateway needs calling,
// the orchestrator must manage transactions/idempotency.
~~~

**withShippingFee** is domain logic testable without a database. **load/saveIfVersionMatches** are side effects with dedicated protocols. Creating `proposal` **writes nothing**; persistence occurs only when the shell decides to save.

Never send emails or call payment gateways inside `Money`'s constructor or `Address` setters. Side effects belong at **observable, monitorable, retryable boundaries** instead of being buried inside value transformations.

### 10.3. Do Not Turn Failures into Half-Valid Objects

There are two choices when external input is invalid:

1. **Factory throws an explicit exception** if it is a programming bug or precondition violation on an internal API.
2. **Factory returns `Result/Either` or a validation type** if invalid input is an expected business scenario and callers need structured error messages.

~~~java
// Option/Result types here illustrate domain API shape.
// Result<ShippingAddress, ValidationError> createAddress(...);
~~~

Either way, **once a value object is constructed, its invariants must hold**. Never return a `ShippingAddress` missing `city` and expect the caller to call `setCity` so the object becomes “valid later.”

## 11. ORM, JSON, and Application Frameworks: Keep Boundaries Clear

Many popular OO frameworks work smoothly with **no-arg constructors, setters, proxies, reflection, or JSON payloads missing fields**. That does not force the entire domain model to be mutable.

### 11.1. Persistence Model Differs from Domain Value Objects

One integration pattern is **separating the persistence model** from the domain model:

~~~text
Database row / ORM entity
    |
    | mapper (validate + convert types)
    v
Immutable Domain Entity / Value Objects
    |
    | pure business logic
    v
New Domain Entity / Value Objects
    |
    | mapper
    v
Persistence operation inside transaction
~~~

For example, an ORM has **amount_minor** and **currency_code** columns. A mapper converts them into **Money.ofMinor(amount, currency)**; the constructor checks invariants. If stored data is invalid, the mapper **reports an error** rather than silently creating corrupt `Money`.

### 11.2. JPA `@Embeddable` When Supported by Technology

Some ORM/JPA implementations support **@Embeddable** to map column groups into value types. Use it when suitable, yet **how JPA accesses fields, constructors, proxies, equality, and immutable types depends on provider/version/mapping**.

Do not assume a Java `record` is automatically compatible with every JPA provider or drop annotations onto domain types expecting immutable constructors to always be invoked properly by the ORM. If the framework demands mutable structures, consider an adapter/persistence DTO or a mapping approach officially supported by the vendor.

### 11.3. JSON DTOs Need a Dedicated Validation Step

~~~java
// Boundary DTO sketch, may contain nulls/missing fields:
class AddressRequest {
    public String city;
    public String postalCode;
}

static ShippingAddress toDomain(AddressRequest dto) {
    if (dto == null) {
        throw new IllegalArgumentException("Missing address");
    }
    return new ShippingAddress(dto.city, dto.postalCode);
}
~~~

**AddressRequest** is an ingestion structure, not required to be immutable. **ShippingAddress** is a valid domain value after passing the constructor. Separating the two prevents nulls or unvalidated inputs from penetrating deep into the core.

### 11.4. Domain Events Do Not Replace Identity

In event-driven design, an event like **ShippingAddressChanged(orderId, oldAddress, newAddress)** can contain immutable value objects. Yet it still refers to **an Order with identity**, rather than turning the order's entire evolution into unrelated values.

If auditing, versioning, concurrency, or business history are needed, preserve entity aggregates and proper event/persistence mechanisms instead of expecting immutability to provide all those guarantees automatically.

## 12. Immutable Values Aid Concurrency Reasoning, but Do Not Replace Transactions

### 12.1. No Need to Synchronize Individual Value Object Fields

If `Money` has `final` fields containing only immutable `String`/`long`, once the object is constructed and **safely published**, multiple threads can read the same instance without worrying that another thread will alter `Money`'s contents. Pure functions like **money.plus(other)** do not modify either operand; they fit parallel pipelines far better than mutating a shared money object.

~~~java
Money base = Money.ofMinor(10_000L, "VND");

// Multiple calculations read the same base and create new Money values;
// they do not need to modify base.
Money a = base.plus(Money.ofMinor(1_000L, "VND"));
Money b = base.plus(Money.ofMinor(2_000L, "VND"));
~~~

This eliminates **one class of shared mutable state**. However, whole-application concurrency safety still depends on collections, caches, repositories, I/O, callback behavior, and object publication.

### 12.2. Entity State Still Needs Coordination

Two requests can concurrently read `Order` version 0:

~~~text
Request A reads Order(version=0)
Request B reads Order(version=0)

A computes proposal A(version=1)
B computes proposal B(version=1)

If both save without checking version:
  the later write can overwrite the earlier write.
~~~

**Immutable Order snapshots do not prevent lost updates.** Repositories can use optimistic locking based on version, transactions, or a suitable coordination policy.

### 12.3. Concurrency Does Not Make Side-Effecting Operations Pure

~~~java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong counter = new AtomicLong();

java.util.function.Function<Money, Long> countCalls =
    money -> counter.incrementAndGet();
~~~

`AtomicLong` guarantees atomic increments under its concurrency contract, yet the callback still depends on external state and returns results based on invocation count. It lacks **referential transparency**. Switching input data to value objects does not make every lambda consuming them pure.

### 12.4. Caches with Value Objects as Keys

~~~java
import java.util.HashMap;
import java.util.Map;

Map<Money, String> labels = new HashMap<>();
Money key = Money.ofMinor(5_000L, "VND");
labels.put(key, "Fee tier A");

Money equivalentKey = Money.ofMinor(5_000L, "VND");
System.out.println(labels.get(equivalentKey)); // Fee tier A
~~~

With consistent `equals/hashCode` and immutable objects, values remain stable Map keys throughout the Map's lifetime. Conversely, entities with mutable attributes should usually not use their **entire mutable state** as a key if `hashCode` can change.

## 13. Costs of Immutability and Strategies to Avoid Overuse

Value objects generally aid correctness and maintainability, yet they are **not strictly free**.

### 13.1. Creating New Objects Has Allocation Cost

~~~java
Money sum = Money.ofMinor(0L, "VND");

for (Money item : values) {
    sum = sum.plus(item); // May allocate many new objects.
}
~~~

For moderate counts, this code is expressive. For millions of elements and very lightweight additions, creating intermediate objects can raise allocation/GC pressure. The JVM may optimize via escape analysis, yet **you should not rely on it as a guarantee**.

If only the total minor units are needed, aggregate via primitives and wrap once:

~~~java
long totalMinor = values.stream()
    .mapToLong(Money::getMinorUnits)
    .reduce(0L, Math::addExact);

Money total = Money.ofMinor(totalMinor, "VND");
~~~

**Critical condition:** Only do this once you have **validated that every Money shares currency VND**. Ignoring currencies during aggregation without checking destroys the addition invariant. For mixed-currency data, group by currency or define a conversion step with proper exchange rates and timestamps.

### 13.2. Deep Copying Can Be Memory-Intensive

Updating a large `List` via **new ArrayList<>(old)** each time copies many references. In domains with large data and frequent updates, consider:

- **Batch updates**: collect changes inside a local mutable scope and produce an immutable snapshot at the end.
- **Persistent data structures** with structural sharing if libraries and ecosystem fit.
- **Redesigning aggregates** so updates modify only a small part instead of copying the entire graph.
- **Keeping mutable state at algorithm edges** when mutation is genuinely the efficient implementation, without leaking it into domain contracts.

Do not pull in a persistent-collections library just to store a handful of SKUs. **Abstraction complexity** is also a cost.

### 13.3. Value Objects Do Not Need Separate IDs and Standalone Storage

Turning every `Money` or `DateRange` into a separate table row with an ID can create unnecessary **joins**, lifecycles, transactions, and management overhead. If data belongs strictly to one `Order`, storing its attributes **as part of the aggregate** can be simpler.

### 13.4. Expensive Equality Is Not Always Suitable

Comparing a massive vector or list by value can cost O(n) compared to O(1) identity checks. Equality decisions should reflect **domain meaning** and data size. Do not turn a huge internally mutable structure into a Map key just to call it a value object.

### 13.5. Verify Through Measurement Rather Than Guesswork

Prioritize clear, correct design first. For genuine bottlenecks, use proper benchmarks to compare allocation, GC, latency, and throughput. When optimizing, maintain **immutable contracts at boundaries** even if tightly encapsulated mutable buffers are used inside algorithms.

## 14. Common Anti-Patterns

| Symptom | Risk | Remedy |
| --- | --- | --- |
| Setters on every field of Price/Address | Invariants broken after construction | Value object with factory/constructor and `withX` methods |
| Comparing Money with `==` | Confuses memory address with value | Semantic `equals/hashCode` |
| Money with only `amount` | Adds incompatible currencies | Attach currency and addition/subtraction rules |
| Value object holding caller's mutable List | Aliasing changes value after creation | Defensive copy + unmodifiable |
| Record holding an array expecting content equality | Compares array reference | Wrapper/equals using `Arrays.equals` |
| Using `BigDecimal.equals` without scale normalization | `1.0` differs from `1.00` despite equal number | Scale policy + consistent equality |
| Passing JSON DTO directly as valid domain model | Nulls/bad fields enter core logic | Mapping + boundary validation |
| Turning every entity into an ID-less record | Loses identity/lifecycle | Keep entities where business requires |
| Assuming immutable snapshot prevents lost updates | Concurrent writes overwrite each other | Versioning/locking/transactions |
| Putting repositories or HTTP clients inside Money | Simple value acquires side effects | Functional core / imperative shell |
| Allocating new objects on tiny steps in huge loops | Unnecessary allocation | Measure, batch, primitive/persistent structures |
| Computing `hashCode` from mutable fields | Map/Set lookups fail after mutation | Immutable keys or stable identity |
| Throwing all data into generic `Object`/Map | Loses invariants and domain types | Clearly named value types |

### 14.1. Do Not Confuse “Immutability” with “Putting `final` Everywhere”

~~~java
final java.util.List<String> names =
    new java.util.ArrayList<>();

names.add("A"); // Valid: variable names is final, List object stays mutable.
~~~

**final** on a local variable only prevents reassigning the variable to another reference. `final` alone **is no guarantee of deep immutability**.

### 14.2. Do Not Use Mutable Objects as Keys by Changing Content

~~~java
// Dangerous design illustration:
// Map<MutablePrice, String> prices = new HashMap<>();
// prices.put(price, "X");
// price.setAmountCents(999);
// prices.get(price); // May fail to find if hash changes.
~~~

If `MutablePrice` bases `equals/hashCode` on `amountCents`, changing the amount after insertion breaks hashing assumptions. An immutable value object keeps hashes stable by content.

### 14.3. Do Not Equate Data Classes with Value Objects

~~~java
class RawAddress {
    public String city;
    public String postalCode;
}
~~~

`RawAddress` may fit as a boundary DTO, yet is **not yet a reliable value object** without invariants, equality contracts, and mutation control. Converting a class into a record also leaves domain modeling incomplete if components lack validation or hold mutable objects.

### 14.4. Do Not Blindly Convert Every Update into a Full Copy

For **entities with lifecycles** or **very large data**, immutable snapshots are an option, not a mandate. An aggregate can use internal mutable state and expose immutable values across its API, provided **invariants, concurrency, and ownership** are properly controlled.

### 14.5. Do Not Create a Class Just to Have a Class

If a simple value has no invariants, introduces no type confusion, and is used locally, adding multiple wrappers can weigh down code. Value objects shine when they **protect a domain concept**, not when merely replacing a well-named variable with a behavior-less class.

## 15. Complete Java 8 Example: Entity Containing Value Objects

The following is a standalone program **ValueObjectDemo.java**. It models an order with **identity**, a monetary value, and a shipping address **not mutated in place**. Transformations return new snapshots while constructors enforce invariants.

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class ValueObjectDemo {
    static final class Money {
        private final long minorUnits;
        private final String currency;

        private Money(long minorUnits, String currency) {
            this.minorUnits = minorUnits;
            this.currency = Objects.requireNonNull(
                currency, "currency"
            );
            if (!currency.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException(
                    "Invalid currency"
                );
            }
        }

        static Money of(long minorUnits, String currency) {
            return new Money(minorUnits, currency);
        }

        Money plus(Money other) {
            Objects.requireNonNull(other, "other");
            if (!currency.equals(other.currency)) {
                throw new IllegalArgumentException(
                    "Different currency"
                );
            }
            return new Money(
                Math.addExact(minorUnits, other.minorUnits),
                currency
            );
        }

        long minorUnits() {
            return minorUnits;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Money)) return false;
            Money that = (Money) other;
            return minorUnits == that.minorUnits &&
                currency.equals(that.currency);
        }

        @Override
        public int hashCode() {
            return Objects.hash(minorUnits, currency);
        }
    }

    static final class Address {
        private final String city;
        private final String postalCode;

        Address(String city, String postalCode) {
            if (city == null || city.trim().isEmpty()) {
                throw new IllegalArgumentException("Empty city");
            }
            if (postalCode == null || postalCode.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Empty postal code"
                );
            }
            this.city = city.trim();
            this.postalCode = postalCode.trim();
        }

        String city() {
            return city;
        }

        Address relocate(String city, String postalCode) {
            return new Address(city, postalCode);
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Address)) return false;
            Address that = (Address) other;
            return city.equals(that.city) &&
                postalCode.equals(that.postalCode);
        }

        @Override
        public int hashCode() {
            return Objects.hash(city, postalCode);
        }
    }

    static final class Order {
        enum Status { NEW, PAID }

        private final String id;
        private final long version;
        private final Money total;
        private final Address address;
        private final Status status;

        Order(String id, long version, Money total,
              Address address, Status status) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("Empty ID");
            }
            if (version < 0L) {
                throw new IllegalArgumentException(
                    "Negative version"
                );
            }
            this.id = id;
            this.version = version;
            this.total = Objects.requireNonNull(total);
            this.address = Objects.requireNonNull(address);
            this.status = Objects.requireNonNull(status);
        }

        Order withAddress(Address newAddress) {
            if (status != Status.NEW) {
                throw new IllegalStateException(
                    "Cannot change address after payment"
                );
            }
            return new Order(
                id,
                Math.addExact(version, 1L),
                total,
                Objects.requireNonNull(newAddress),
                status
            );
        }

        Order markPaid() {
            if (status != Status.NEW) {
                throw new IllegalStateException(
                    "Can only pay when NEW"
                );
            }
            return new Order(
                id,
                Math.addExact(version, 1L),
                total,
                address,
                Status.PAID
            );
        }

        String id() { return id; }
        long version() { return version; }
        Address address() { return address; }
        Money total() { return total; }
        Status status() { return status; }
    }

    public static void main(String[] args) {
        Money first = Money.of(12_500L, "VND");
        Money equivalent = Money.of(12_500L, "VND");

        if (!first.equals(equivalent) || first == equivalent) {
            throw new AssertionError("Wrong Money equality");
        }

        Map<Money, String> cache = new HashMap<>();
        cache.put(first, "Old total");
        if (!"Old total".equals(cache.get(equivalent))) {
            throw new AssertionError("Wrong Money hash");
        }

        List<Money> prices = Arrays.asList(
            Money.of(10_000L, "VND"),
            Money.of(2_500L, "VND")
        );

        Money total = prices.stream().reduce(
            Money.of(0L, "VND"),
            Money::plus
        );

        Order original = new Order(
            "ORDER-7",
            0L,
            total,
            new Address("Hanoi", "100000"),
            Order.Status.NEW
        );

        Order relocated = original.withAddress(
            original.address().relocate(
                "Da Nang", "550000"
            )
        );
        Order paid = relocated.markPaid();

        if (!original.id().equals(relocated.id()) ||
            !relocated.id().equals(paid.id())) {
            throw new AssertionError("Lost entity identity");
        }
        if (!"Hanoi".equals(original.address().city())) {
            throw new AssertionError("Modified original object");
        }
        if (!"Da Nang".equals(paid.address().city())) {
            throw new AssertionError("Wrong new address");
        }
        if (original.version() != 0L ||
            relocated.version() != 1L ||
            paid.version() != 2L ||
            paid.status() != Order.Status.PAID) {
            throw new AssertionError("Wrong transition");
        }
        if (paid.total().minorUnits() != 12_500L) {
            throw new AssertionError("Wrong sum");
        }

        System.out.println("PASS: value objects + entity snapshot");
    }
}
~~~

### 15.1. What the Example Guarantees

- **Money** and **Address** have no setters; equality is based on domain components.
- **Order** has an ID and version; it remains an **entity**, even though the object is immutable.
- **withAddress** and **markPaid** return new snapshots without mutating `original`.
- Pricing functions do not depend on a database, clock, or network.
- Invalid conditions are caught in constructors or at state-transition steps.

### 15.2. What the Example **Does Not** Guarantee

- **No persistence**: no transactions, version-conflict handling, or event logs.
- **No currency conversion**: `Money` values are added only when currencies match.
- **No real address verification**: only checks non-empty strings.
- **No solution for payment side effects**: calling gateways and managing retries/idempotency belong to application services.
- **No performance proof**: the example demonstrates type correctness and immutability, not a benchmark.

This is a key integration principle: **OO still organizes identity and responsibilities**, while **FP encourages expressing computations and state changes as data transformations with explicit inputs and outputs**. The two styles complement rather than exclude each other.

## 16. Practice Exercises

### Exercise 1 — Classify Entity vs. Value Object

Consider the concepts: **BankAccount**, **Money**, **EmailAddress**, **Order**, **DateRange**, **ShoppingCartSession**, **Quantity**, **CustomerId**. Classify them by business identity/lifecycle. Are there cases requiring more context before concluding? Why is `CustomerId` usually a value object even though it **represents the identity** of a Customer?

### Exercise 2 — Spot Unnecessary State

Given class:

~~~java
class MutablePoint {
    private int x;
    private int y;

    MutablePoint(int x, int y) {
        this.x = x;
        this.y = y;
    }

    void setX(int x) { this.x = x; }
    void setY(int y) { this.y = y; }
    int getX() { return x; }
    int getY() { return y; }
}
~~~

Rewrite it as an immutable value object with a **translate(dx,dy)** method returning a new point. Name a case where keeping a mutable `Point` makes more sense than replacing everything with new objects.

### Exercise 3 — Invariant Checks

Design **DateRange(start,end)** so both dates are non-null and **end is not before start**. Write **contains(day)**. When updating `end`, use a non-mutating update method.

### Exercise 4 — Money Value and Units

Why is **Money(100,"USD")** not equivalent to **Money(100,"VND")**? Write `plus` ensuring matching currencies and detecting `long` overflow. To convert between USD and VND, what additional data must be provided?

### Exercise 5 — `equals`/`hashCode`

Two `Quantity` instances have `units = 5`. Should **==** be used to test domain equality? Write `equals`/`hashCode` and explain why using mutable objects with state-based `hashCode` as `HashMap` keys is dangerous.

### Exercise 6 — Deep Immutability with `List`

Given:

~~~java
class Roster {
    private final List<String> members;

    Roster(List<String> members) {
        this.members = members;
    }

    List<String> members() {
        return members;
    }
}
~~~

Fix it so mutating the caller's passed list or calling **roster.members().add(...)** cannot alter `Roster`'s contents. If the `List` held `Date` instead of `String`, what would still be missing?

### Exercise 7 — Is `record` Immutable Enough?

~~~java
record Payload(byte[] data) {}
~~~

Does the record let callers mutate **data[0]** after creation? Does record-generated `equals` compare `byte[]` contents? Propose a safer representation and state the minimum Java version for records.

### Exercise 8 — `BigDecimal` Policy

Explain why:

~~~java
new BigDecimal("1.0").equals(
    new BigDecimal("1.00")
)
~~~

returns `false`. Why is overriding `equals` via `compareTo` while keeping `BigDecimal`'s default `hashCode` wrong? State a monetary normalization policy when using `BigDecimal`.

### Exercise 9 — Order State Transitions

An **Order** has `id`, `version`, `status`, and `Money`. Design **markPaid** returning a new snapshot with the **same ID**, version incremented by one, and `status = PAID`. Why can two Orders with identical totals and statuses yet different IDs never be the same entity?

### Exercise 10 — Lost Update

Two concurrent requests read **Order(id=A, version=5)**, then both produce snapshot **version=6** and save. Does immutability prevent the later write from overwriting the earlier one? Describe at least one persistence-layer coordination method.

### Exercise 11 — Functional Core, Imperative Shell

An application needs to:

1. Receive a JSON request to change shipping address.
2. Validate city/postalCode.
3. Read Order from repository.
4. Compute the new Order snapshot.
5. Save with version check.
6. Emit notification.

Classify which steps belong in the **functional core** and which in the **imperative shell**. Can email sending go inside `ShippingAddress`'s constructor? Why?

### Exercise 12 — Immutability and Concurrency

A `Money` holds only `final` `long`/`String`, has no setters, and shares no mutable objects. Two threads read `Money` and compute two independent sums. Do they need locks to protect `Money`'s contents? Does that guarantee **repository save** cannot suffer lost updates?

### Exercise 13 — Stream Calculations

Given `List<Money>` all in currency VND, write a function computing the sum without mutating the list. When is **mapToLong + sum** handier than **reduce(Money::plus)**? Which conditions must be checked to avoid losing currency semantics or ignoring overflow?

### Exercise 14 — Address Equality

For `ShippingAddress` holding `city` and `postalCode`, list two possible equality policies: **comparing normalized strings** or **comparing additional domain components**. If two addresses share city/postalCode yet are in different countries, is two-field equality still right?

### Exercise 15 — Copy Costs

A value object holds a list of one million elements and is “appended one element” hundreds of times per second. What can happen if **new ArrayList<>(old)** is created every time? Propose two improvements while preserving the contract not to modify published objects.

### Exercise 16 — ORM and DTOs

A JSON framework supplies a DTO with **amountMinor = -5** for a non-negative `Price`. Should the DTO pass straight into the domain or go through an invariant-checking constructor/factory? If an ORM requires a no-arg constructor or proxy, must domain `Money` have public setters?

### Exercise 17 — Laws of `Money.plus`

Assume `Money` values share one currency and sums stay within `long` bounds. Check:

~~~text
a.plus(zero) = a
zero.plus(a) = a

a.plus(b).plus(c)
  =
a.plus(b.plus(c))
~~~

Must both sides be the same object reference? Why do these laws help use `Money` in `reduce`? What scenarios could make checking these laws lose business validity?

### Exercise 18 — Redesigning Unnecessary State

Given a system with three mutable classes:

~~~text
OrderEntity(id, status, addressId, totalId)
AddressEntity(id, city, postalCode)
PriceEntity(id, amountMinor, currency)
~~~

Assume `AddressEntity` and `PriceEntity` **have no independent lifecycle, history, access rights, or business identity**. Propose a new model preserving only necessary identity. Can you keep the existing database tables while changing the domain model?

### Exercise 19 — Purity of Value Object Methods

An immutable `Money` class has the method:

~~~java
String display() {
    return formatter.format(this) + " at " +
        System.currentTimeMillis();
}
~~~

Why is this method **impure** even though `Money` is immutable? Propose a signature taking needed dependencies as arguments to make formatting easier to test.

### Exercise 20 — Balanced Choices

An algorithm processing millions of pixels uses a local mutable buffer to avoid allocations. Must every update in the buffer be changed into allocating a new value object? Propose a reasonable boundary that delivers performance while keeping shared mutable state out of domain APIs.

## 17. Suggested Answers and Verification Criteria

**Exercise 1.** **BankAccount, Order** are usually entities due to identity and transaction history; **Money, EmailAddress, DateRange, Quantity, CustomerId** are usually value objects. **ShoppingCartSession** can be an entity if a session ID and lifecycle are needed, or a value structure if no independent identity is required. **CustomerId** is the *value representing the ID* of a Customer, not necessarily carrying its own separate entity lifecycle.

**Exercise 2.** Example immutable `Point`:

~~~java
final class Point {
    private final int x;
    private final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    Point translate(int dx, int dy) {
        return new Point(
            Math.addExact(x, dx),
            Math.addExact(y, dy)
        );
    }

    int x() { return x; }
    int y() { return y; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Point)) return false;
        Point that = (Point) other;
        return x == that.x && y == that.y;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(x, y);
    }
}
~~~

An **internal geometry buffer** updated millions of times per second can use a tightly encapsulated mutable class to reduce allocations. Yet `Point` values published to the domain/API can stay immutable.

**Exercise 3.** Use immutable `LocalDate` and check **start != null**, **end != null**, **!end.isBefore(start)** in the constructor. `contains`:

~~~java
boolean contains(LocalDate day) {
    return !day.isBefore(start) && !day.isAfter(end);
}
~~~

To update `end`, return **new DateRange(start,newEnd)**; the constructor revalidates the invariant. Specify **inclusive vs. exclusive bounds**; the example above uses inclusive endpoints.

**Exercise 4.** Currency is part of the value. **Money(100,"USD")** and **Money(100,"VND")** differ even when minor units are both 100. `plus` must verify matching currencies and use `Math.addExact` or another suitable arithmetic policy. For conversion, you need **exchange rate, currency pair, rate timestamp, rounding policy, and rate source**.

**Exercise 5.** Do not use `==` to compare values of distinct objects. Implement `equals` and `hashCode` by `units`; immutability keeps `hashCode` stable. Mutating a key's hashed fields after insertion can make `HashMap` fail to locate the key in its old bucket.

**Exercise 6.** Copy the list upon construction, wrap with `unmodifiableList` or use `List.copyOf` on Java 10+, and never return internal mutable references. With `List<Date>`, copying the list is a **shallow copy**; copy each `Date` or switch to immutable `java.time` types.

**Exercise 7.** Yes: callers can still mutate `byte[]` after passing it to the record, and the accessor returns the array allowing mutation. Record-generated `equals` compares array references, not byte-by-byte contents. Use a wrapper class with **Arrays.copyOf** on input/output and **Arrays.equals/hashCode**, or an immutable binary type. Records became standard in **Java 16**.

**Exercise 8.** `BigDecimal.equals` compares scale; `1.0` has scale 1 and `1.00` has scale 2. If `equals` treats them as equal while `hashCode` uses raw `BigDecimal`, it breaks the **equals/hashCode contract**. Normalize scale per currency and rounding policy before comparing; never assume all currencies use two decimal places.

**Exercise 9.** `markPaid` checks valid status, creates a new `Order` with the **same id**, **version + 1**, **status = PAID**, preserving `Money` and address per business rules. Two Orders with identical totals/statuses yet different IDs still have **distinct identities and lifecycles**, so they cannot be merged into one entity.

**Exercise 10.** Snapshot immutability does not prevent two competing writes. Use **optimistic locking**: the update statement succeeds only if current version equals the version read by the writer; otherwise retry/merge/report conflict. Or use transactions/locks as needed.

**Exercise 11.** The shell receives JSON, calls the repository, saves with version checks, and emits notifications. Converting DTOs to value objects must validate; rules computing the new `Order` snapshot belong to the core. `ShippingAddress`'s constructor must not send emails because that creates hidden I/O, hindering retries, transactions, and testing.

**Exercise 12.** Two threads reading a safely published immutable `Money` need no locks to protect `Money`'s contents. However, the repository still needs synchronization/transactions when saving two entity states sharing the same ID.

**Exercise 13.** Use **reduce(Money.ofMinor(0,"VND"), Money::plus)** to enforce currency checks on every addition. **mapToLong(...).reduce(0L,Math::addExact)** avoids intermediate `Money` allocations, yet requires verifying all elements are VND and checking non-negativity/bounds if invariant. Do not use **sum()** if overflow detection is required, as `sum()` does not throw on overflow.

**Exercise 14.** Equality must reflect all meaningful fields: city, postalCode, country, street, region, etc. per domain. Omitting country when real addresses differ by country makes city/postalCode equality incomplete. Case/Unicode, whitespace, and country-code normalization require clear policies rather than arbitrary `toLowerCase()`.

**Exercise 15.** Copying a million elements frequently causes allocations, GC pressure, and O(n) cost per update. Use **persistent collections with structural sharing**, **batch updates in a local mutable builder before publishing a snapshot**, or split the aggregate into smaller value pieces to shrink copy scope.

**Exercise 16.** JSON DTOs are untrusted data; pass through a **Price/Money factory with invariants** and reject invalid amounts. An ORM needing setters/no-arg constructors does not force domain `Money` to be mutable: use mappers/persistence DTOs or provider-supported embeddable/immutable mappings.

**Exercise 17.** Equalities hold by **Money value**, not reference. For the same currency, integer addition within valid range has identity 0 and associativity. That enables `reduce`. Overflow, mixed currencies, or business rules involving time-bound fees/FX rates break the assumption of simple uniform addition.

**Exercise 18.** Keep **Order** as an entity with ID and lifecycle. Turn address into a **ShippingAddress** value object and monetary total into a **Money** or **Price** value object inside `Order`. The database can keep the old table layout during migration; use mappers between **persistence representation ↔ domain representation** and manage versions/transactions. Do not invent separate IDs for value objects unless required by the domain.

**Exercise 19.** The method depends on a potentially mutable `formatter` and **System.currentTimeMillis()**, so the same `Money` can display differently over time. Pass dependencies as arguments, such as:

~~~java
static String displayAt(
        Money money,
        java.util.function.Function<Money, String> formatter,
        long timestampMillis) {
    return formatter.apply(money) +
        " at " + timestampMillis;
}
~~~

This function is easier to test **if the supplied formatter is pure**. Making dependencies parameters clarifies effects; it **does not automatically prove every passed Function is pure**.

**Exercise 20.** You do not have to allocate a new object for every pixel in the buffer. Keep a **local mutable buffer**, ensuring it is never shared outside the algorithm's scope; afterward, produce an **immutable result/snapshot or clear ownership transfer**. If publishing the buffer outward, control aliases and write permissions.

## 18. Summary: Combining OO and FP by Proper Responsibility

### 18.1. Checklist for Identifying Value Objects

1. **Can two instances with equal contents be substituted for each other?** If yes, consider a value object.
2. **Is there genuine independent identity/lifecycle?** If yes, consider an entity.
3. **Are there multi-field invariants?** Enforce invariants at constructor/factory.
4. **Does anyone retain aliases to mutable data?** Use defensive copies and control getters.
5. **Do `equals`/`hashCode` match domain semantics?** Especially currency, units, scale, nested components.
6. **Can updates return new values?** Use `plus`, `withX`, `relocate`, `copy` where fitting.
7. **Is immutability only superficial or deep?** Inspect `List`, arrays, `Date`, nested objects.
8. **Does the problem still need transactions/lifecycles?** Keep entities and proper persistence layers.
9. **Are side effects kept at controllable boundaries?** Do not hide I/O inside value objects.
10. **Has performance actually been measured as an issue?** Do not prematurely optimize with shared mutable state.

### 18.2. Decision Table

| Question | Prefer when suitable |
| --- | --- |
| A group of fields jointly represents one concept? | **Value object** |
| Need identity across updates and history? | **Entity**, optionally using immutable snapshots |
| Must ingest unvalidated JSON data? | **Boundary DTO** + validating conversion |
| Want to change a published value? | **Create a new value** instead of setters |
| Need a Map key by content? | **Immutable value object with proper `equals/hashCode`** |
| Need to persist transactional state? | **Repository/transaction/versioning** |
| Need easily testable domain calculations? | **Functional core** with value objects |
| Need to call APIs or publish events? | **Imperative shell** with error handling |
| Updating large structures at high frequency? | **Persistent structures or controlled local mutation** |

### Quick Takeaways

- **Value objects are identified by value**, not technical IDs or memory addresses. Entities are identified by **business identity**.
- **Immutability** reduces aliasing and hard-to-observe state, yet **`final`** or **`record`** does not guarantee deep immutability.
- **Constructors/factories protect invariants**; `equals/hashCode` reflect value semantics; **plus/withX** operations return new values.
- **Money needs currency**, `DateRange` needs boundary rules, and `Address` needs component and normalization policies. Value objects are more than classes with getters.
- **Entities can be immutable** and remain entities. State transitions carry IDs/versions; persistence must handle lost updates and transactions.
- **Functional core** computes over immutable values; **imperative shell** manages I/O, concurrency, retries, and side effects.
- **Do not overdo it:** local mutable buffers can fit performance needs, and ORM/DTOs can be mutable at boundaries; what matters is keeping unnecessary mutability out of domain contracts.

When an object **needs no separate identity or lifecycle**, ask: **“If two instances have the same contents, what makes them two distinct things?”** Without a compelling business reason, an **immutable value object** usually expresses it more accurately. This is the productive intersection of object-oriented design and functional thinking: **keep identity where identity is needed, keep values where only values are needed, and turn state changes into explicit, testable transformations**.
