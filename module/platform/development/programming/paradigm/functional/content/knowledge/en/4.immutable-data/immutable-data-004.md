# Value Object Design and Value Equality Rules

In a retail program, two objects representing **150 USD cents** should usually be considered **equal**, even if created by two separate `new` calls. Conversely, two customer objects with the same name and address can still represent **two different customers**. That distinction does not lie in Java syntax: it lies in **business domain semantics**.

A **value object** represents a **meaningful value**, not identified primarily by the identity of an instance. When using immutable data in **Functional Programming**, value objects let us treat many computations as transformations from **input values** to **output values**, rather than depending on an object changing elsewhere. For this model to work, you must design both **immutability** and **value equality** together.

This lesson belongs to the **Immutable Data** chapter of the **FUNCTIONAL_PROGRAMMING** module. We go from business requirements to selecting which fields participate in comparison, validating and canonicalizing values, implementing Java's `equals`/`hashCode` contract, controlling mutable aliasing, and examining effects on `Set`, `Map`, caches, Streams, and testing. The main examples use **Java 8**, with a standalone runnable program; newer Java features are noted separately. The goal is not writing boilerplate, but **making clear what constitutes a value and when two values are interchangeable**.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **value object**, **entity**, and **DTO/snapshot** by identity, lifecycle, and comparison rules.
2. Turn a statement like "SKU codes are case-insensitive" into **canonicalization rules** and business-meaningful `equals`.
3. State Java's `equals` contract accurately: **reflexive, symmetric, transitive, consistent, non-null**.
4. Explain the relationship between `equals` and `hashCode`, especially with `HashMap`, `HashSet`, and `Stream.distinct`.
5. Build Java 8 value objects with **`private final` fields, invariant-validating constructors/factories**, and no exposed mutable state.
6. Distinguish **shallow immutability**, **deep immutability**, **unmodifiable view**, and **defensive copy**.
7. Choose the right equality key components: **currency + amount**, **canonical code**, **ordered list**, or unordered set according to business rules.
8. Avoid pitfalls with `BigDecimal.equals` vs. `compareTo`, `double` approximate tolerances, arrays, inheritance, and objects with mutable fields.
9. Write property tests for `equals`/`hashCode`, immutability, and collection operations.
10. Know when creating a value object is worthwhile, and when to use primitives, enums, or an entity with its own identity.

## 1. Root Question: What Does It Mean for Two Values to Be "Equal"?

Consider these pairs of data:

| Data pair | Should they be equal? | What must we ask? |
|---|---|---|
| `USD 1.50` and `USD 1.50` from two instantiations | Yes, by monetary value | Same **currency** and same amount? |
| `USD 1.50` and `EUR 1.50` | No | No exchange rate rule is provided |
| SKU `" ab-12 "` and `"AB-12"` | Yes, **if** SKU policy trims and ignores case | Is canonicalization actually part of requirements? |
| Two address copies with identical components | Usually yes | Which fields define the address value? |
| Two customers with same name and address | Not by default | Are there two distinct customer identities? |
| Two orders with identical line items | Not by default | Does an order have its own `orderId` and lifecycle? |
| Two line lists with the same items in reversed order | Depends | Is order business-significant? |

There is no one-size-fits-all "compare every field with reflection" solution. We need **semantic choices**.

### 1.1. Same Reference vs. Same Value

```java
String a = new String("CODE");
String b = new String("CODE");

System.out.println(a == b);      // false: two instances.
System.out.println(a.equals(b)); // true: same contents.
```

The `==` operator on **object references** checks whether two variables point to the **same instance**. `equals` expresses comparison as **defined by the data type**. For many value objects, `equals` should use **meaningful value components**, rather than inheriting `Object`'s reference-identity definition.

### 1.2. Superficially Similar Objects Are Not Always in the Same Value Domain

For example, `Money(150, "USD")` does not equal `Money(150, "EUR")` even though the number `150` matches. Without an exchange rate, transaction date, or rounding rule, two currencies cannot be treated as the same economic value.

Similarly, `Temperature(20, CELSIUS)` and `Temperature(68, FAHRENHEIT)` can be normalized to compare **physical quantity**, yet precision/tolerance must be clearly defined before using them as `HashMap` keys.

### 1.3. Equality Is Part of the API

If `equals` changes, the behavior of `contains`, `remove`, `distinct`, `groupingBy`, `HashSet`, and tests can change with it. Choosing equality rules is not merely "adding two nice methods", it is a **contract decision** that must be reviewed when designing the type.

## 2. Where Do Value Objects, Entities, and DTOs Differ?

In domain modeling, two concepts are often confused:

**Value object:** identified by **value**. A `Money` with the same currency/amount can be substituted for another `Money` without changing the meaning of a calculation.

**Entity:** typically has **stable identity over time**, even as attributes change. `Customer(id="C-7", name="Lan")` and `Customer(id="C-8", name="Lan")` are not automatically the same customer; `Customer(id="C-7")` changing its name can still be the same entity.

**DTO/snapshot:** a way to **transport or capture data**. A DTO might be compared by all fields, by ID, or have no custom equality. Simply being a DTO does not imply it is a true value object.

### 2.1. Side-by-Side Example

```text
Money:
  (currency = USD, minorUnits = 150)
  identity: no independent individual identity
  equality: currency + minorUnits

Customer:
  (customerId = C-7, name = Lan, status = Active)
  identity: customerId (within system scope)
  equality: depends on entity/persistence design

CustomerSnapshot:
  (customerId = C-7, name = Lan, version = 9)
  identity/value semantics: decided by snapshot contract
  may want to distinguish version 8 from version 9
```

In real applications, overriding `equals` on an entity must consider ORM proxies, lifecycles, unassigned IDs, and persistence boundaries. **Do not copy value-object `equals` onto entities while ignoring identity.**

### 2.2. Can a Value Object Hold an ID Code?

Yes. `CustomerId` is **an identifier value**: two `CustomerId("C-7")` instances are equal by their ID string. Yet the **Customer entity** carrying that ID does not thereby become a value object based solely on its visible fields.

### 2.3. Substitutability by Value

A litmus test: if two instances have the same value by contract, does swapping instance A for instance B in a pure calculation change the business result?

- `sum(Money("USD",100), Money("USD",50))` should not care which instance was constructed first.
- `charge(Customer("C-7"))` is an effectful operation needing customer identity and payment protocols; comparing all customer fields is insufficient.

**Conclusion:** value equality is tied to **domain semantics and substitutability**, not merely the number of fields in a class.

## 3. From Business Statements to Equality Rules

Suppose the product team confirms:

1. SKU codes consist only of **ASCII letters `A-Z`, digits `0-9`, hyphens, and underscores**.
2. SKUs are **case-insensitive**.
3. Leading/trailing whitespace from input is stripped before validation.
4. All comparisons, lookups, and keying rely on the **canonical code**.
5. When displaying the exact original input string is needed, the system stores it in a **separate field** and does not use it as a key.

This is enough information to design:

\[
\operatorname{canonical}(s)=
\operatorname{upperRoot}(\operatorname{trim}(s)).
\]

\[
\operatorname{Sku}(a)=\operatorname{Sku}(b)
\iff
\operatorname{canonical}(a)=\operatorname{canonical}(b).
\]

In Java:

```java
String canonical = raw.trim()
        .toUpperCase(java.util.Locale.ROOT);
```

After normalization, validate with a regular expression matching **the stated SKU policy**. For an ASCII-only domain, `Locale.ROOT` avoids depending on the JVM's default locale when uppercasing.

### 3.1. Canonicalization Is Not Arbitrary Data Mutilation

Do not blindly apply `toLowerCase` to every string:

- **Email:** the local part can have case-sensitivity rules depending on contract/provider; do not lowercase the entire address by default without a policy.
- **Secrets/tokens:** usually must preserve exact bytes/characters; trimming or changing case can alter identity.
- **Person names:** matching names do not mean the same person.
- **Unicode strings:** `trim`, `strip`, Unicode normalization, and case folding are **different rules**. `strip` was introduced in Java 11, not Java 8.

The goal is not "normalize everything", but **normalize precisely what the domain defines as equivalent**.

### 3.2. Lock Immutability at Creation

For `Sku`, the constructor/factory must ensure:

- Input is non-null.
- After trim/uppercase, the value is non-empty.
- The canonical string satisfies the pattern and length limits.
- Once created, the object cannot change its canonical code.

If you normalize an external mutable string on every comparison instead, equality can become unstable. **Canonicalizing once when creating the value object** is usually much easier to reason about.

### 3.3. Is It Mandatory to Keep Both Raw and Canonical?

No. If `Sku` only means the normalized identifier, storing a single `canonicalCode` field suffices. If the business needs the original input for auditing, you can create `EnteredSku(raw,canonical)` or a separate command object. Putting `raw` into `Sku.equals` would violate the "case-insensitive" rule.

## 4. Value Equality Is an Equivalence Relation

To use an equality rule in structures like hash sets, we need properties matching an **equivalence relation**:

### 4.1. Reflexive

\[
\forall x:\quad x=x.
\]

In Java, for any valid non-null object `x`, `x.equals(x)` must return `true`.

### 4.2. Symmetric

\[
x=y\Longleftrightarrow y=x.
\]

If `a.equals(b)` is true, `b.equals(a)` must also be true. This is why many `equals` implementations involving inheritance and added fields break.

### 4.3. Transitive

\[
(x=y)\land(y=z)\Longrightarrow(x=z).
\]

If any pair "within tolerance 0.1" were treated as equal, transitivity could break: `0.00` is near `0.09`, `0.09` is near `0.18`, yet `0.00` is not near `0.18`.

### 4.4. Consistent

Across repeated calls to `equals`, if relevant facts have not changed, the result must not change. An immutable value object makes this condition far easier to guarantee. If `equals` reads a clock, live configuration, or mutable properties, results can change between comparisons.

### 4.5. Non-null

For non-null `x`:

```java
x.equals(null) // must return false.
```

In `equals(Object other)`, checking `other` with `instanceof` or proper class comparison before reading fields helps avoid errors.

### 4.6. The Law Does Not Require Distinct Objects to Have Distinct Hashes

`equals` tells whether two values are equivalent. `hashCode` only returns **an integer used to partition lookups**; unequal objects **can still share the same hash** (*collision*). A good hash reduces common collisions, yet uniqueness cannot be demanded in just 32 bits.

## 5. The `equals` and `hashCode` Contract in Java

The most important contract:

\[
x.equals(y)=true
\Longrightarrow
x.hashCode()=y.hashCode().
\]

The converse **is not required**:

\[
\operatorname{hashCode}(x)=\operatorname{hashCode}(y)
\quad\text{is insufficient to conclude}\quad x=y.
\]

### 5.1. Why Must Both Be Overridden?

`HashMap` and `HashSet` use **hashes** to direct lookups, then use equality to confirm keys. If two value objects are equal under `equals` yet return different hashes, a map may fail to find a value using a distinct yet equivalent key.

```java
Map<Sku, String> names = new HashMap<>();
names.put(new Sku(" ab-12 "), "Sổ tay");

String name = names.get(new Sku("AB-12"));
// Expected: "Sổ tay" because the two SKUs are equal by value.
```

In `HashMap`, this requires both `Sku.equals` **and** `Sku.hashCode` to use the same canonical representation.

### 5.2. Default `Object.equals` Is Insufficient for Value Objects

Without overriding `equals`, inheritance from `Object` typically gives **same-instance** semantics. Two `new Sku("AB-12")` instances would be treated as distinct keys despite identical contents.

### 5.3. Avoid Using Fields Excluded from `equals` When Computing Hash

If `equals` compares `currency` and `minorUnits`, `hashCode` must likewise be based on **the corresponding components**. Adding a `debugId` or creation timestamp to the hash without including it in `equals` violates the law for two equal objects.

### 5.4. Field Order Does Not Change the Rule, Yet Must Be Synchronized

For an immutable value object:

```java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (!(other instanceof Money)) {
        return false;
    }
    Money that = (Money) other;
    return minorUnits == that.minorUnits
            && currency.equals(that.currency);
}

@Override
public int hashCode() {
    return java.util.Objects.hash(currency, minorUnits);
}
```

`Money` in the example is a **final class**. Because no subtype can alter equality, `instanceof Money` is safer than in complex inheritance hierarchies. In the full program, we use consistent versions of these two methods.

### 5.5. Overriding `equals` Just Because the IDE Suggests It Is Not Enough

An IDE can generate code comparing all fields. The more important questions are:

- Which fields carry **meaningful value**?
- Which fields are merely caches, logging timestamps, or technical metadata?
- Are any fields **mutable**?
- Does canonicalization need to happen **before instance creation**?
- Do subtypes or ORM proxies affect equality?

Code generation is merely a tool; **key semantics** must still be decided by design.

## 6. Immutability Is the Foundation for Stable Equality

Suppose a `HashSet` holds a `ProductKey` based on an SKU code, yet after inserting into the Set, the SKU code is mutated. Upon lookup, the new hash may differ from the hash used at insertion time. Consequently, `set.contains(key)` can return false **even though that key still sits inside the internal structure**.

### 6.1. Anti-Pattern: Key with Mutable Field

```java
final class MutableKey {
    String code;

    MutableKey(String code) { this.code = code; }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof MutableKey)) return false;
        return java.util.Objects.equals(
                code, ((MutableKey) other).code);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(code);
    }
}

MutableKey key = new MutableKey("A");
java.util.Set<MutableKey> set = new java.util.HashSet<>();
set.add(key);

key.code = "B"; // Mutated a component participating in hash/equality.

// No guarantee key lookup still works properly.
// set.contains(key) may be false.
```

This is a **design flaw**, not a bug in `HashSet`.

### 6.2. Minimum: `final` Fields and No Leaked Mutable State

```java
final class ImmutableKey {
    private final String code;

    ImmutableKey(String code) {
        this.code = java.util.Objects.requireNonNull(code);
    }

    String code() { return code; }
}
```

`String` is immutable; there are no setters or references to external mutable data. To use it as a value key, you still must implement `equals/hashCode` properly. **`final` does not auto-generate those two methods.**

### 6.3. Local Mutation Can Be Used to Build a Value Object

A constructor can read/validate and then assign `final` fields, or a factory can use a local builder before returning an immutable object. What matters is that once the object **is published**, callers cannot mutate the components determining its value.

In pragmatic FP, **controlled construction** differs from letting an object already used as a key mutate over time.

## 7. Shallow Immutability, Deep Immutability, and Defensive Copies

`final` on a reference only forbids **reassigning the reference**, not mutating the pointed-to object.

```java
final java.util.List<String> values =
        new java.util.ArrayList<>();

values.add("A"); // Valid even though values is final.
```

### 7.1. Unmodifiable Views Are Not Snapshots

```java
java.util.List<String> source =
        new java.util.ArrayList<>();
source.add("A");

java.util.List<String> view =
        java.util.Collections.unmodifiableList(source);

source.add("B");
System.out.println(view.size()); // 2.
```

`view` disallows modification through itself, yet still **sees changes to the source**. Using `view` inside `equals/hashCode` of an object labeled immutable can break stability laws.

### 7.2. Copy Structure Before Wrapping

```java
java.util.List<String> snapshot =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source)
        );

source.add("C");
System.out.println(snapshot.size()); // 2.
```

Here we copied the **List structure**, so adding elements to `source` after copying does not alter `snapshot`.

### 7.3. Shallow Copies Still Share Mutable Elements

```java
final class MutablePoint {
    int x;
    MutablePoint(int x) { this.x = x; }
}

MutablePoint p = new MutablePoint(1);
java.util.List<MutablePoint> source =
        new java.util.ArrayList<>();
source.add(p);

java.util.List<MutablePoint> copy =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source));

p.x = 9;
System.out.println(copy.get(0).x); // 9.
```

If `MutablePoint`'s content participates in equality, the object holding `copy` **is not truly immutable by value**. You need to snapshot into an **immutable point**, or deep-copy to the necessary extent without allowing elements to be mutated externally.

### 7.4. Copying While the Source Is Mutated Concurrently Can Still Be Inconsistent

`new ArrayList<>(source)` **does not guarantee an atomic snapshot** if another thread mutates `source` without proper synchronization. I/O/concurrency boundaries must define ownership, locks, or versioned snapshots. A value object created from **inconsistent facts** can still be immutable, yet immutability does not make those facts right.

### 7.5. Mutable JDK Types to Watch Out For

- `Date`, `Calendar`: mutable; consider `Instant`/`LocalDate` or defensive copying.
- `List`, `Map`, `Set`: interfaces make no promise of immutability.
- Arrays `byte[]`, `int[]`: mutable; clone on input and output if used inside a value object.
- `StringBuilder`, `ByteBuffer`: commonly carry mutable state.
- Child objects returned by libraries: read mutability/ownership contracts rather than guessing from getter names.

## 8. Canonicalization Rules Must Preserve Equality Laws

Suppose SKUs are **case-insensitive**. There are two approaches:

**Approach A — normalize at creation:**

```java
this.code = raw.trim().toUpperCase(Locale.ROOT);
```

Then `equals` simply needs `code.equals(other.code)`.

**Approach B — compare case-insensitively each time:**

```java
return code.equalsIgnoreCase(other.code);
```

If choosing B, `hashCode` must be computed on an equivalent representation following that exact rule; calling `code.hashCode()` directly would **break the contract** when `"abc"` and `"ABC"` are deemed equal.

### 8.1. Canonicalization Forms an Equivalence Class

The following inputs represent one code under the hypothetical policy:

```text
" ab-12 "
"AB-12"
"aB-12"
          |
          v
      "AB-12"
```

We can treat them as belonging to **the same equivalence class** and store solely the representation `"AB-12"`.

### 8.2. Canonicalization Must Have Clear Domain Boundaries

The `toUpperCase(Locale.ROOT)` rule is relatively simple for **ASCII-restricted codes**. With human names, international addresses, accented characters, and Unicode normalization, rules become complex:

- Two strings can look identical while having different Unicode sequences.
- Lowercasing/uppercasing can change string length for certain characters.
- Locale can affect case conversion.
- Normalization choices can have security implications for identifiers.

When a system needs Unicode identifiers, you must design an explicit normalization/case-folding policy and test edge cases rather than relying on this simple ASCII example.

### 8.3. Where Should Normalization Happen?

Prefer **a single domain entry point**, such as `Sku.of(raw)`. Other components use `Sku` rather than re-normalizing ad hoc across repositories, controllers, and services. If identifiers arrive from legacy systems with different rules, use an adapter/migration or a distinct type to avoid mixing two policies.

### 8.4. Conditions for Use as a Key

With an immutable `Sku`:

- Two canonically equal inputs give `equals == true`.
- `hashCode` is based on `canonical`, so hashes match.
- Once inserted into a `HashMap`, the canonical code never changes.
- When serializing/deserializing, reconstruction must **apply the same normalization and validation rules**.

These are good properties for unit tests and property-based tests.

## 9. Design Example: `Sku`, `Money`, and `CartLine`

An application can model three value types:

| Type | Value-forming components | Equality rule |
|---|---|---|
| `Sku` | Canonicalized SKU string | Same canonical code |
| `Money` | Currency code + minor unit count | Same currency **and** same amount |
| `CartLine` | SKU + quantity + unit price | All three corresponding components have equal values |

### 9.1. SKU Is a Normalized Identifier, Not an Entity

`Sku(" ab-12 ")` and `Sku("AB-12")` are equal under this lesson's policy, yet two **catalog items** might have different lifecycles, versions, and metadata. `Sku` is an **identifier value**, whereas a catalog item remains an entity or read model with its own contract.

### 9.2. `Money` Must Be Bound to a Currency

If `Money` were represented solely as `long minorUnits`, `150` could be 150 USD cents, 150 euro cents, or 150 Vietnamese đồng. When handling multiple currencies, omitting the currency makes equality and addition meaningless.

```text
Money(USD, 150) == Money(USD, 150) : true
Money(USD, 150) == Money(EUR, 150) : false
Money(USD, 150) + Money(EUR, 150)  : disallowed
```

The **smallest unit** of every currency is not always 1/100: JPY normally has no decimal digits, and VND also has 0 fraction digits by currency code configuration. In the sample program, `minorUnits` is the amount **in the chosen minor unit** of the corresponding currency; for example, `USD 150` means **1.50 USD**. If an application needs fractional precision beyond ISO 4217 or sub-units per custom accounting policies, design explicit numeric/currency scale types.

### 9.3. A Cart Line Is a Multi-Component Value

Suppose a line in a **cart draft** is defined by:

```text
(sku, quantity, unitPrice)
```

Two lines with the same SKU yet **different unit prices** are not equal under this contract, e.g., because prices were locked at different times. A line with the same SKU and price yet **different quantity** is also unequal.

If in a real system each order line has its own `lineId`, transaction state, and lifecycle, it may be an **entity**, not a value object across all attributes. We are modeling **`CartLine` as a value snapshot**, not claiming every line item in every application must use value equality.

### 9.4. Line Total Is a Pure Function

```java
Money total = line.unitPrice().times(line.quantity());
```

If `Money` and `CartLine` are immutable, multiplication neither reads a database nor mutates objects, and the result depends solely on inputs. It can return a **new Money**; callers can compare by value rather than by reference. If multiplication exceeds `long` range, the sample policy throws `ArithmeticException` rather than silently wrapping around.

## 10. Complete Java 8 Program: Equality in Collections

The program below has **one `public` class** containing value objects as `static final` nested classes, so it fits cleanly inside **`ValueObjectEqualityDemo.java`**. It uses Java 8 with no external libraries.

The program verifies:

1. Two normalized SKUs are equal and share the same hash.
2. Two USD Money values with equal amounts are equal; USD Money differs from EUR Money.
3. `HashMap` finds values using a new yet equivalent key.
4. `HashSet` deduplicates properly according to equality.
5. `CartLine` compares **SKU, quantity, and unit price**.
6. `CartSnapshot` protects list structure and **preserves order** by contract.
7. Modifying the source List **after** creating the snapshot does not change the snapshot.
8. Money addition/multiplication checks currencies and overflow.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Currency;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ValueObjectEqualityDemo {
    private ValueObjectEqualityDemo() {}

    // SKU is a value; canonicalization belongs to the domain.
    static final class Sku {
        private final String canonical;

        private Sku(String canonical) {
            this.canonical = canonical;
        }

        static Sku of(String raw) {
            Objects.requireNonNull(raw, "sku");
            String trimmed = raw.trim();

            // Example policy: 1..20 ASCII characters,
            // first char: letter or digit, subsequent chars:
            // letter, digit, underscore, hyphen.
            if (!trimmed.matches(
                    "[A-Za-z0-9][A-Za-z0-9_-]{0,19}")) {
                throw new IllegalArgumentException(
                        "Invalid SKU: " + raw);
            }
            return new Sku(
                    trimmed.toUpperCase(Locale.ROOT));
        }

        String code() {
            return canonical;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Sku)) return false;
            Sku that = (Sku) other;
            return canonical.equals(that.canonical);
        }

        @Override
        public int hashCode() {
            return canonical.hashCode();
        }

        @Override
        public String toString() {
            return canonical;
        }
    }

    // Non-negative monetary amount in the currency's minor units.
    static final class Money {
        private final String currencyCode;
        private final long minorUnits;

        private Money(String currencyCode, long minorUnits) {
            this.currencyCode = currencyCode;
            this.minorUnits = minorUnits;
        }

        static Money ofMinor(
                String currencyCode, long minorUnits
        ) {
            Objects.requireNonNull(currencyCode, "currencyCode");
            String trimmed = currencyCode.trim();

            if (!trimmed.matches("[A-Za-z]{3}")
                    || minorUnits < 0L) {
                throw new IllegalArgumentException(
                        "Invalid money value");
            }
            String code = trimmed.toUpperCase(Locale.ROOT);

            // Accept only currencies recognized by JDK
            // with defined fraction digits.
            Currency currency = Currency.getInstance(code);
            if (currency.getDefaultFractionDigits() < 0) {
                throw new IllegalArgumentException(
                        "Currency has no defined fraction digits");
            }
            return new Money(code, minorUnits);
        }

        String currencyCode() {
            return currencyCode;
        }

        long minorUnits() {
            return minorUnits;
        }

        Money plus(Money other) {
            Objects.requireNonNull(other, "other");
            if (!currencyCode.equals(other.currencyCode)) {
                throw new IllegalArgumentException(
                        "Cannot add different currencies");
            }
            return new Money(
                    currencyCode,
                    Math.addExact(minorUnits, other.minorUnits)
            );
        }

        Money times(int quantity) {
            if (quantity < 0) {
                throw new IllegalArgumentException(
                        "Negative quantity");
            }
            return new Money(
                    currencyCode,
                    Math.multiplyExact(minorUnits, (long) quantity)
            );
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Money)) return false;
            Money that = (Money) other;
            return minorUnits == that.minorUnits
                    && currencyCode.equals(that.currencyCode);
        }

        @Override
        public int hashCode() {
            return Objects.hash(currencyCode, minorUnits);
        }

        @Override
        public String toString() {
            return currencyCode + " " + minorUnits
                    + " minor units";
        }
    }

    // Value description of a cart line, not representing
    // an invoice line entity with a lifecycle.
    static final class CartLine {
        private final Sku sku;
        private final int quantity;
        private final Money unitPrice;

        CartLine(Sku sku, int quantity, Money unitPrice) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.unitPrice = Objects.requireNonNull(
                    unitPrice, "unitPrice");
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "Quantity must be positive");
            }
            this.quantity = quantity;
        }

        Sku sku() { return sku; }
        int quantity() { return quantity; }
        Money unitPrice() { return unitPrice; }

        Money total() {
            return unitPrice.times(quantity);
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof CartLine)) return false;
            CartLine that = (CartLine) other;
            return quantity == that.quantity
                    && sku.equals(that.sku)
                    && unitPrice.equals(that.unitPrice);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, quantity, unitPrice);
        }

        @Override
        public String toString() {
            return "CartLine(" + sku + ", " + quantity
                    + ", " + unitPrice + ")";
        }
    }

    // In this type, line order is part of the value.
    static final class CartSnapshot {
        private final List<CartLine> lines;

        CartSnapshot(List<CartLine> source) {
            Objects.requireNonNull(source, "source");
            List<CartLine> copy = new ArrayList<>(
                    source.size());
            for (CartLine line : source) {
                copy.add(Objects.requireNonNull(line, "line"));
            }
            // Expose only an unmodifiable view of the private copy.
            this.lines = Collections.unmodifiableList(copy);
        }

        List<CartLine> lines() {
            return lines;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof CartSnapshot)) return false;
            CartSnapshot that = (CartSnapshot) other;
            return lines.equals(that.lines);
        }

        @Override
        public int hashCode() {
            return lines.hashCode();
        }

        @Override
        public String toString() {
            return lines.toString();
        }
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        Sku skuA = Sku.of(" ab-12 ");
        Sku skuB = Sku.of("AB-12");
        Sku otherSku = Sku.of("CD-07");

        check(skuA != skuB, "Different references");
        check(skuA.equals(skuB), "Canonical SKU equality");
        check(skuA.hashCode() == skuB.hashCode(),
                "Equal SKU hashes");
        check(!skuA.equals(otherSku), "Different SKU");
        check(!skuA.equals(null), "SKU must not equal null");
        check(skuA.equals(skuA), "Reflexive SKU equality");

        Map<Sku, String> catalog = new HashMap<>();
        catalog.put(skuA, "Sổ tay");
        check("Sổ tay".equals(catalog.get(skuB)),
                "Value key lookup failed");

        Set<Sku> uniqueSkus = new HashSet<>();
        uniqueSkus.add(skuA);
        uniqueSkus.add(skuB);
        uniqueSkus.add(otherSku);
        check(uniqueSkus.size() == 2,
                "Equal values should deduplicate");

        Money usdA = Money.ofMinor("usd", 150L);
        Money usdB = Money.ofMinor("USD", 150L);
        Money eur = Money.ofMinor("EUR", 150L);

        check(usdA != usdB, "Separate Money instances");
        check(usdA.equals(usdB), "Same money value");
        check(usdA.hashCode() == usdB.hashCode(),
                "Equal Money hashes");
        check(!usdA.equals(eur), "Currency matters");

        Money total = usdA.plus(
                Money.ofMinor("USD", 50L));
        check(total.equals(Money.ofMinor("USD", 200L)),
                "Money plus");
        check(usdA.times(2).equals(
                Money.ofMinor("USD", 300L)),
                "Money times");

        boolean crossCurrencyRejected = false;
        try {
            usdA.plus(eur);
        } catch (IllegalArgumentException expected) {
            crossCurrencyRejected = true;
        }
        check(crossCurrencyRejected,
                "Mixed-currency addition must fail");

        CartLine first = new CartLine(skuA, 2, usdA);
        CartLine equivalent = new CartLine(
                skuB, 2, usdB);
        CartLine differentQuantity = new CartLine(
                skuB, 3, usdB);
        CartLine second = new CartLine(
                otherSku, 1, Money.ofMinor("USD", 200L));

        check(first.equals(equivalent),
                "Composed value equality");
        check(first.hashCode() == equivalent.hashCode(),
                "Composed hash equality");
        check(!first.equals(differentQuantity),
                "Quantity must affect equality");
        check(first.total().equals(
                Money.ofMinor("USD", 300L)),
                "Pure line total");

        List<CartLine> editable = new ArrayList<>();
        editable.add(first);
        CartSnapshot snapshot = new CartSnapshot(editable);

        // Mutate source structure AFTER creating snapshot.
        editable.add(second);
        check(snapshot.lines().size() == 1,
                "Defensive copy must preserve snapshot");

        CartSnapshot sameSnapshot = new CartSnapshot(
                Arrays.asList(equivalent));
        check(snapshot.equals(sameSnapshot),
                "Snapshot equality by value");
        check(snapshot.hashCode()
                        == sameSnapshot.hashCode(),
                "Snapshot equality implies same hash");

        CartSnapshot forward = new CartSnapshot(
                Arrays.asList(first, second));
        CartSnapshot reversed = new CartSnapshot(
                Arrays.asList(second, first));
        check(!forward.equals(reversed),
                "This snapshot treats order as significant");

        boolean immutableApi = false;
        try {
            snapshot.lines().add(second);
        } catch (UnsupportedOperationException expected) {
            immutableApi = true;
        }
        check(immutableApi, "Snapshot view is read-only");

        // Verify Money's overflow policy.
        boolean overflowReported = false;
        try {
            Money.ofMinor("USD", Long.MAX_VALUE)
                    .plus(Money.ofMinor("USD", 1L));
        } catch (ArithmeticException expected) {
            overflowReported = true;
        }
        check(overflowReported, "Overflow must be reported");

        System.out.println(
                "PASS: value equality, hashing, snapshots");
    }
}
```

### 10.1. How to Run

If JDK and `javac`/`java` are on your PATH:

```bash
javac -encoding UTF-8 ValueObjectEqualityDemo.java
java ValueObjectEqualityDemo
```

Expected output when all checks pass:

```text
PASS: value equality, hashing, snapshots
```

The tests in `main` use fixed inputs without reading a clock, RNG, or database. `System.out.println` sits only in the test driver layer, not inside `equals`, `hashCode`, or value transformations.

### 10.2. What the Program Verified

**Canonical SKU:** `Sku.of(" ab-12 ")` and `Sku.of("AB-12")` share the same `canonical` field. They are not required to be **the same object** (`==` is false).

**Money with currency dimension:** `Money.ofMinor("USD",150)` and `Money.ofMinor("EUR",150)` differ; `plus` rejects cross-currency addition.

**Compositional equality:** `CartLine.equals` delegates to `Sku` and `Money` equality while comparing `quantity`. Changing any component changes the value by contract.

**Order preservation:** `CartSnapshot.equals` relies on `List.equals`, so `[first,second]` differs from `[second,first]`. This is a **design decision**, not a default property of every shopping cart.

**Defensive copy:** `CartSnapshot` creates its own list and holds immutable `CartLine` elements, so adding `second` to the source list afterward does not mutate the snapshot.

**Explicit overflow:** `Math.addExact`/`Math.multiplyExact` throw exceptions when arithmetic exceeds `long`, never silently wrapping to negative numbers or wrong results.

### 10.3. Why Does the `CartSnapshot` Constructor Iterate Over Each Element?

The goal is **rejecting null elements** and creating an intentional copy. `Objects.requireNonNull(source)` only checks the List itself, not individual elements. If null were valid in a different domain, validation rules would change accordingly.

### 10.4. Limitations of the Sample Snapshot

The constructor cannot automatically turn an `ArrayList` being mutated **concurrently** by another thread into an atomic snapshot source. The source must be provided under a proper ownership/synchronization contract. The copy **after successful construction** has fixed state because the `CartLine`s inside are immutable.

### 10.5. Limitations of the Sample Money

This is an intentionally simplified teaching model:

- `Money` represents only **non-negative** amounts; refunds or debts may require distinct types or rules.
- Does not convert between currencies.
- Does not use `double`.
- `minorUnits` uses the chosen minor-unit precision for the currency; custom accounting precision needs different numeric contracts.
- `Currency.getInstance` recognizes currency codes per current JDK data; if non-ISO tokens/units must be supported, use a custom currency type.
- `toString` is only for debugging, not a replacement for `Locale`-aware formatting and display rules.

Do not copy this prototype directly as a production billing library without evaluating currencies, transactions, rounding, and tax laws.

## 11. Rules of Equality When Composing Value Objects

If `Sku` and `Money` both have valid equality, we can build `CartLine` with the rule:

\[
\operatorname{CartLine}(s_1,q_1,p_1)
=
\operatorname{CartLine}(s_2,q_2,p_2)
\]

if and only if:

\[
(s_1=s_2)\land(q_1=q_2)\land(p_1=p_2).
\]

This is **structural value equality** over **the fields chosen by the domain**.

### 11.1. A Field Excluded from Equality Changes the Meaning

Suppose we add `String displayLabel` to `CartLine` purely for UI display. If two lines have the same sku/quantity/price yet translated labels, should they count as **the same value**?

Both directions can make sense:

- If the label is **display metadata**, exclude it from the order-line value's equality.
- If the snapshot must guarantee **the exact content presented to the customer**, the label may be part of the snapshot's equality, or modeled as a separate `RenderedCartLine` type.

Asking "should the new field go into `equals`?" is asking **whether the value contract changed**.

### 11.2. Technical Keys Should Not Automatically Enter Value Equality

A `generatedDebugId`, `cachedHash`, or object creation timestamp for observability generally does not belong to business value. Including such fields in `equals` can make two equivalent pure computation results appear "different" due to technical metadata.

### 11.3. An Immutable Value Can Be Replaced by Another Instance

```java
Sku a = Sku.of("ab-12");
Sku b = Sku.of("AB-12");

CartLine x = new CartLine(a, 2, Money.ofMinor("USD",150));
CartLine y = new CartLine(b, 2, Money.ofMinor("USD",150));

System.out.println(x.equals(y)); // true.
```

This snippet uses the nested types from `ValueObjectEqualityDemo`, so outside that class you would qualify the class names or adjust visibility. The emphasis is **substitutability by value**, not identity.

## 12. Is Order Part of the Value?

Container choice determines part of the semantics, yet the domain must still decide:

```text
List[A, B]  != List[B, A]  (under List.equals)
Set{A, B}  == Set{B, A}   (under Set.equals)
```

### 12.1. When Lists Are Ordered

An **approval step list**, **routing operation sequence**, or **ordered product display lines** can treat order as meaningful. `CartSnapshot` in the sample program follows this model.

```java
java.util.List<String> a =
        java.util.Arrays.asList("A", "B");
java.util.List<String> b =
        java.util.Arrays.asList("B", "A");

System.out.println(a.equals(b)); // false.
```

### 12.2. When Order Does Not Matter

A set of **granted permissions** may not care about order:

```java
java.util.Set<String> a = new java.util.HashSet<>(
        java.util.Arrays.asList("READ", "WRITE"));
java.util.Set<String> b = new java.util.HashSet<>(
        java.util.Arrays.asList("WRITE", "READ"));

System.out.println(a.equals(b)); // true.
```

However, `Set` also **deduplicates**. If the domain needs a **multiset** (counting occurrences) without caring about order, using `Set` drops information. You may need `Map<Item,Integer>` or a multiset type with multiplicity-aware equality.

### 12.3. Map Equality

`Map.equals` compares **key → value mappings** using key and value equality, regardless of entry iteration order:

```java
java.util.Map<String, Integer> a =
        new java.util.HashMap<>();
a.put("A", 1);
a.put("B", 2);

java.util.Map<String, Integer> b =
        new java.util.LinkedHashMap<>();
b.put("B", 2);
b.put("A", 1);

System.out.println(a.equals(b)); // true.
```

**Note:** do not use a Map containing mutable keys as a component of a value object if keys can be mutated after insertion.

### 12.4. Container Equality Depends on Element Equality

If `Product` is an entity and `Product.equals` is not defined as intended, `List<Product>.equals` may compare by identity rather than visible data. Copying a List does not automatically convert **element equality** into value semantics.

## 13. The `BigDecimal.equals` vs. `compareTo` Trap

In Java, `BigDecimal` is an immutable type often used for exact decimal numbers. Yet you must understand that these two comparisons **do not share the same semantics**:

```java
java.math.BigDecimal a =
        new java.math.BigDecimal("1.0");
java.math.BigDecimal b =
        new java.math.BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true.
System.out.println(a.equals(b));         // false.
```

`compareTo` compares **numerical value**; `equals` also checks **scale**, so `1.0` and `1.00` are unequal under `BigDecimal.equals`.

### 13.1. Impact on `HashSet` and `TreeSet`

```java
java.util.Set<java.math.BigDecimal> byEquals =
        new java.util.HashSet<>();
byEquals.add(new java.math.BigDecimal("1.0"));
byEquals.add(new java.math.BigDecimal("1.00"));
System.out.println(byEquals.size()); // 2.

java.util.Set<java.math.BigDecimal> byOrder =
        new java.util.TreeSet<>();
byOrder.add(new java.math.BigDecimal("1.0"));
byOrder.add(new java.math.BigDecimal("1.00"));
System.out.println(byOrder.size()); // 1.
```

`HashSet` relies on `equals/hashCode`; `TreeSet` uses **natural ordering or a comparator** to decide whether two elements are duplicate sort keys. Because `BigDecimal.compareTo` is inconsistent with `equals`, the two Sets can yield **different sizes**.

### 13.2. When to Normalize Scale?

Suppose the business domain specifies that USD prices in an API must have **exactly two decimal places**, and `1.0`/`1.00` are **the same value**. A factory can use:

```java
static java.math.BigDecimal usdAmount(
        java.math.BigDecimal raw
) {
    return java.util.Objects.requireNonNull(raw)
            .setScale(
                    2,
                    java.math.RoundingMode.UNNECESSARY
            );
}
```

`setScale(2, UNNECESSARY)`:

- Converts `1.0` to `1.00`.
- Keeps `1.00` as `1.00`.
- Fails if the input requires rounding to fit two decimal places, such as `1.234`.

After normalization, `BigDecimal.equals` across values in that domain **having the same scale** aligns better with numerical expectations.

### 13.3. Do Not Hardcode Scale 2 for Every Currency

JPY and some other currencies do not use two decimal places under standard minor-unit conventions. Applications needing special precision, exchange rates, or multi-tier taxes also have distinct policies. Better to let a **`Money` or `CurrencyPolicy` type** manage scale, rounding, and value ranges rather than scattering `setScale(2)` calls.

### 13.4. `stripTrailingZeros` Also Needs a Contract

`stripTrailingZeros()` can help canonicalize by numerical value, yet the result may have a **negative scale** and scientific notation formatting (for example, large round numbers). When fixed formatting or serialization is required, stripping all trailing zeros is not always the desired representation.

**Principle:** When value equality must follow "numeric value" while standard objects compare differently, **choose a controlled canonical representation** rather than patching `equals` while neglecting `hashCode`.

## 14. Why Not Use Tolerance Comparison in Floating-Point `equals`?

Some approximate algorithms work with `double` or `float`. An author might propose:

```java
static boolean approximatelyEqual(double x, double y) {
    return Math.abs(x - y) < 0.1;
}
```

This is an **approximate check for a specific computation purpose**, not something to use as `equals` for key objects.

### 14.1. Counterexample Breaking Transitivity

With these values:

```text
a = 0.00
b = 0.09
c = 0.18
tolerance = 0.10
```

We have:

\[
|a-b|<0.1,\qquad |b-c|<0.1,
\]

yet:

\[
|a-c|=0.18\not<0.1.
\]

Conclusion:

```text
a ≈ b
b ≈ c
a is not ≈ c
```

If `≈` were used as `equals`, **transitivity** would be violated. Hash codes would also be nearly impossible to make consistent for every pair "close" within a threshold.

### 14.2. Tolerance Is a Context-Specific Predicate

Instead of defining:

```java
@Override
public boolean equals(Object other) {
    // Counterexample: abs(x - other.x) < epsilon
}
```

use a clearly named function:

```java
static boolean isWithinTolerance(
        double actual, double expected, double epsilon
) {
    if (!Double.isFinite(actual)
            || !Double.isFinite(expected)
            || !Double.isFinite(epsilon)
            || epsilon < 0.0) {
        throw new IllegalArgumentException(
                "Non-finite value or invalid epsilon");
    }
    return Math.abs(actual - expected) <= epsilon;
}
```

This function performs an **intentional approximate comparison** on finite values with a finite, non-negative `epsilon`. Even under these preconditions, it is still not an equivalence relation because it lacks transitivity. That is why approximate comparisons need **their own arithmetic contract**, never becoming default equality.

### 14.3. `NaN` and `-0.0` Need Explicit Handling

`double` has special cases:

- Under numeric `==`, `Double.NaN == Double.NaN` is false.
- `Double.valueOf(Double.NaN).equals(Double.valueOf(Double.NaN))` is true per Java wrapper contracts.
- `+0.0 == -0.0` is true under numeric `==`.
- `Double.valueOf(+0.0).equals(Double.valueOf(-0.0))` is false.

If a value object holds a `double`, consider `Double.compare` or appropriate wrapper methods instead of ambiguous comparisons with NaN/signed zero. For money, **do not use `double` just to avoid designing rounding rules**.

### 14.4. Quantize into Discrete Values If the Business Needs Keys

If the domain truly mandates storing all lengths in **integer millimeters**, you can normalize/quantize inputs at the boundary, store `long millimeters`, and use integer equality. However, **rounding from floats** must be specified clearly; two nearby floats do not necessarily land in the same bucket, and noisy measurements must be handled per domain rules.

## 15. Arrays and Mutable Values: When to Use `Arrays.equals`?

Java arrays lack default value equality like `List`.

```java
byte[] a = new byte[] {1, 2, 3};
byte[] b = new byte[] {1, 2, 3};

System.out.println(a.equals(b));                // false.
System.out.println(java.util.Arrays.equals(a,b)); // true.
```

`a.equals(b)` uses array's `Object.equals`, essentially checking same reference. If a value object holds an array and must compare by content, you need:

```java
java.util.Arrays.equals(bytesA, bytesB);
java.util.Arrays.hashCode(bytesA);
```

For nested arrays, `Arrays.deepEquals`/`deepHashCode` can be used as appropriate for the structure and component types.

### 15.1. Arrays Are Mutable: Content Comparison Alone Is Not Enough

```java
final class BytesValue {
    private final byte[] bytes;

    BytesValue(byte[] input) {
        this.bytes = java.util.Objects.requireNonNull(
                input, "input").clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof BytesValue)) return false;
        return java.util.Arrays.equals(
                bytes, ((BytesValue) other).bytes);
    }

    @Override
    public int hashCode() {
        return java.util.Arrays.hashCode(bytes);
    }
}
```

The constructor **clones input** and the getter **clones output**. If the getter returned the internal array directly, a caller could mutate it after inserting the object into a Set, breaking equality/hash stability.

### 15.2. Secret Contents Require Separate Security Consideration

Do not include passwords, tokens, or secret keys in `toString`/`hashCode` by default for debugging. Encryption, memory zeroing, constant-time comparison, and secret management require dedicated security design; an ordinary value object does not guarantee those properties.

### 15.3. Arrays in Java `record`

If using `record DocumentId(byte[] bytes)` in newer Java, auto-generated `equals` for an array component **does not convert arrays to content-based value equality**, and the array remains mutable. You must override it or choose an immutable representation with proper equality.

## 16. Inheritance and the `equals` Symmetry Problem

A classic mistake: a subclass adds a field participating in equality while the superclass treats every subtype as the same kind of point.

```java
class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof Point)) return false;
        Point that = (Point) other;
        return x == that.x && y == that.y;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(x, y);
    }
}

class ColoredPoint extends Point {
    final String color;

    ColoredPoint(int x, int y, String color) {
        super(x, y);
        this.color = color;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof ColoredPoint)) {
            return false;
        }
        ColoredPoint that = (ColoredPoint) other;
        return super.equals(that)
                && java.util.Objects.equals(color, that.color);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(x, y, color);
    }
}
```

Then:

```java
Point p = new Point(1, 2);
ColoredPoint red = new ColoredPoint(1, 2, "red");

System.out.println(p.equals(red));   // true.
System.out.println(red.equals(p));   // false.
```

**Symmetry is broken.** Furthermore, two objects where `p.equals(red)` returns true can have different hashes, breaking the hash contract too.

### 16.1. Why Is This Not Merely an `instanceof` Condition Bug?

We have a semantic conflict:

- `Point` wants to compare only `(x,y)`, ignoring subtype color.
- `ColoredPoint` wants color to be part of the value.

Swapping a class check might patch one law while violating other expectations. In the domain, the issue is **subclassing a value-equality type and adding new value components in the subtype**.

### 16.2. Safe Direction: `final` Value Types and Composition

```java
final class PointValue {
    final int x;
    final int y;

    PointValue(int x, int y) {
        this.x = x;
        this.y = y;
    }
    // equals/hashCode by x and y.
}

final class ColoredPointValue {
    final PointValue point;
    final String color;

    ColoredPointValue(PointValue point, String color) {
        this.point = java.util.Objects.requireNonNull(point);
        this.color = java.util.Objects.requireNonNull(color);
    }
    // equals/hashCode by point and color.
}
```

When each value object is **`final`**, the set of fields and comparison rules are closed cleanly. `ColoredPointValue` **contains** a `PointValue` instead of trying to define a subtype that is both "equal to a Point" and "has an extra color".

### 16.3. `getClass` vs. `instanceof`

- `getClass() == other.getClass()` compares exact runtime classes; excludes subclasses from equality.
- `instanceof` accepts subtypes at the type level; may make sense for final types or specific inheritance designs.

There is no single choice valid for every hierarchy. For **new value objects**, prefer `final` and composition to avoid symmetry/transitivity problems. For ORM entities/proxies, always read the framework contract rather than applying `getClass` or `instanceof` mechanically.

## 17. Java `record`: Convenient, Not a Substitute for Semantic Design

Since Java 16, `record` is a standard feature for concisely defining data-carrier types; Java 17 is commonly used as a practical baseline:

```java
// Java 16+ (not Java 8).
record MoneyCode(String currencyCode, long minorUnits) {
    MoneyCode {
        java.util.Objects.requireNonNull(currencyCode);
        if (minorUnits < 0L) {
            throw new IllegalArgumentException("Negative amount");
        }
    }
}
```

Java generates accessors, `equals`, `hashCode`, and `toString` from the record components. Yet certain things **are not automatically guaranteed**:

1. `currencyCode` is not automatically trimmed/uppercased/validated against currency rules.
2. Two distinct record types remain distinct types even with identical fields.
3. A `List` or array component can still be mutable.
4. Generated equality uses **all record components**, without knowing which fields the business wants compared.
5. If a value requires a canonical representation, the constructor/factory must still enforce it.

### 17.1. `record` and Arrays

```java
record RawBytes(byte[] data) {}
```

Two records holding **two separate arrays with identical contents** can be unequal because default array equality is identity. Moreover, the array can be mutated from outside; this is not a complete immutable value object.

### 17.2. `record` and `BigDecimal` Values

```java
record DecimalAmount(java.math.BigDecimal value) {}
```

`DecimalAmount(new BigDecimal("1.0"))` and `DecimalAmount(new BigDecimal("1.00"))` are not automatically equal, due to `BigDecimal` component equality. Scale normalization or another rule is needed if the domain treats them as identical.

### 17.3. Java 8 Can Still Build Value Objects

As seen in `ValueObjectEqualityDemo`, Java 8 uses `final class`, `private final`, factories, validation, and manual `equals/hashCode`. `record` reduces boilerplate where suitable, yet **is not a prerequisite for immutable data or pure values**.

## 18. Equality in Streams, `distinct`, `groupingBy`, and `toMap`

In Java's functional programming style, collections and Streams perform many transformations relying on **element equality rules**. A faulty `Sku.equals` can break an entire pipeline even when `map` and `filter` lambdas are completely pure.

### 18.1. `distinct` Uses Value Equality

```java
java.util.List<Sku> input = java.util.Arrays.asList(
        Sku.of(" ab-12 "),
        Sku.of("AB-12"),
        Sku.of("CD-07")
);

java.util.List<Sku> unique = input.stream()
        .distinct()
        .collect(java.util.stream.Collectors.toList());

System.out.println(unique.size()); // 2.
```

`Sku` here is the type defined in the sample program. For ordered sequential Streams, `distinct` retains **the first occurrence** of each equivalent value. However, `distinct` is a stateful operation: it must remember seen values, so memory usage can scale with the number of distinct values.

If `Sku` failed to override `equals/hashCode`, or the two methods used mismatched rules, the pipeline could retain duplicate SKUs or behave unexpectedly.

### 18.2. Grouping by Value Keys

```java
java.util.List<Sku> input = java.util.Arrays.asList(
        Sku.of(" ab-12 "),
        Sku.of("AB-12"),
        Sku.of("CD-07")
);

java.util.Map<Sku, Long> counts = input.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                sku -> sku,
                java.util.stream.Collectors.counting()
        ));

// counts contains 2 keys:
// AB-12 -> 2; CD-07 -> 1.
```

`groupingBy` keys the Map using `equals/hashCode`. If SKU policy changes from case-sensitive to case-insensitive, **the number of groups can change**. Changing value equality can therefore be a business change requiring migration and tests.

### 18.3. `Collectors.toMap` and Duplicate Keys

Suppose entries carry equal-valued SKUs:

```java
java.util.List<Sku> skus = java.util.Arrays.asList(
        Sku.of("ab-12"),
        Sku.of("AB-12")
);

// Without a merge function, Collectors.toMap
// throws IllegalStateException on duplicate keys.
// skus.stream().collect(
//     Collectors.toMap(s -> s, Sku::code));
```

An approach with an explicit merge policy:

```java
java.util.Map<Sku, String> bySku = skus.stream()
        .collect(java.util.stream.Collectors.toMap(
                s -> s,
                Sku::code,
                (first, second) -> first
        ));
```

This merge function picks the first value in encounter order in certain contexts. When executing in parallel or when business rules forbid dropping data, examine **associativity of the merge function, encounter order, and duplicate rules**. Never treat "a Map only allows one key" as an excuse to silently discard the second record without understanding what it means.

### 18.4. `Set` Deduplicates by Value, Not by an Imagined ID

If two `CartLine`s share the same SKU yet differ in `quantity` or `unitPrice`, they **are not equal** in the sample program. Putting them into a `HashSet<CartLine>` does not enforce "one entry per SKU"; the Set will keep both.

If the requirement is "one line per SKU", you need a **grouping step by `Sku`** and a rule for merging quantities/prices; that is a different business rule **from `CartLine` equality**.

## 19. Using Value Objects as Cache Keys and Hash Structures

One benefit of immutable value objects is serving as **meaningful keys**:

```java
java.util.Map<Money, String> labels =
        new java.util.HashMap<>();

labels.put(Money.ofMinor("USD", 150L), "One dollar fifty");

System.out.println(labels.get(
        Money.ofMinor("usd", 150L)));
// "One dollar fifty".
```

Two different objects with the same value find the same entry because `equals/hashCode` align.

### 19.1. Cache Keys Must Include All Result-Affecting Information

Suppose a quote depends on:

\[
\operatorname{price}:
(\mathrm{Sku},\mathrm{PolicyVersion},\mathrm{Currency})
\rightarrow\mathrm{Money}.
\]

If a cache keys solely by `Sku`, changing the policy version or currency can return stale/wrong prices. A `PriceKey(sku,version,currency)` value object bundles the facts **that actually determine the result**.

### 19.2. An Immutable Key Does Not Keep Cached Data Fresh

Even when `PriceKey` is completely immutable and `equals` is spotless, a cache still needs policies:

- When to invalidate?
- Cache by version or TTL?
- Are prices shared across tenants?
- Is staleness tolerated or forbidden?
- During concurrent updates, which result do callers read?

**Equality solves "is it the same key?", not value freshness.**

### 19.3. Connection to Referential Transparency

If `calculate(a)` is a pure function, equal input values yield equal output values, so memoizing by **complete inputs** is semantically valid. If a function secretly reads a clock, database, or mutable config, a key missing hidden inputs makes "same key" fail to imply "same result."

Value objects make inputs explicit, yet do not turn an I/O-performing function into a pure one.

### 19.4. Do Not Cache `hashCode` Before Needed

For small value objects, computing the hash from a few fields is usually fast enough. You can cache the hash if a profiler identifies a real bottleneck, ensuring:

- Hash components **cannot change**.
- Lazy caching introduces no visibility or data race issues under the contract.
- A hash value of 0 is handled properly if 0 is used as a "not yet computed" sentinel.

Never include a mutable `cachedHash` field in `equals` as part of business value.

## 20. Immutable Objects Do Not Make Every Operation Using Them Thread-Safe

An immutable `Sku` or `Money` can be shared across threads to **read values** without synchronization protecting those fields, once the object is **safely published** under the Java Memory Model.

Yet that does not make surrounding components thread-safe:

```java
Money amount = Money.ofMinor("USD", 150L);

// amount is immutable; yet the map below is a mutable HashMap.
java.util.Map<Sku, Money> prices =
        new java.util.HashMap<>();

// Multiple threads calling put/get without a proper
// synchronization protocol remain a concurrency problem.
```

### 20.1. Distinguish Element Immutability from Collection Immutability

- `List<Money>` can change **element count/order** even though each `Money` is immutable.
- `Collections.unmodifiableList(source)` is only a view and can still observe source changes.
- `Collections.unmodifiableList(new ArrayList<>(source))` captures structure when copied under proper conditions, with immutable `Money` elements.
- `ConcurrentHashMap<Sku, Money>` supports concurrent operations under its own contract, yet iterating over it does not automatically provide a **global point-in-time snapshot**.

### 20.2. Safe Publication of Value Objects

`final` fields support safe publication rules in Java, provided the object is properly constructed and does not let `this` escape before the constructor finishes. In the `static final` nested model of the sample program, objects are returned **only after initialization completes**.

**Do not use a constructor to register an object into a global listener** before all fields are assigned; leaking `this` can break initialization safety expectations.

### 20.3. Immutability Also Helps with Parallel Streams

```java
long count = skus.parallelStream()
        .filter(sku -> sku.code().startsWith("AB"))
        .count();
```

The predicate only reads immutable `Sku`s. That makes callbacks more **stateless and non-interfering**, though you must still ensure **the source is not mutated concurrently**, and parallel reductions/collectors obey proper contracts.

Parallelism does not automatically run faster, save memory, or manage I/O side effects.

### 20.4. A Mutable Builder Should Have One Clear Owner

A builder may be mutated while constructing a value object; after `build`, return an **immutable copy**. If the builder retains and continues mutating the same `List` referenced by the returned product, the "immutable" object can be changed indirectly.

## 21. Functional Update: Changing Value by Creating a New Value

In FP, to "change" immutable data, we do not mutate the old instance; we construct a **new value**:

\[
\operatorname{update}:\mathrm{Value}\times\mathrm{Change}
\rightarrow\mathrm{Value'}.
\]

Cart quantity example:

```java
static CartLine withQuantity(
        CartLine line, int newQuantity
) {
    return new CartLine(
            line.sku(), newQuantity, line.unitPrice());
}
```

With an immutable `CartLine`, if `line` has quantity 2 and `newQuantity` is 3, creating the new line does not mutate `line`:

```java
CartLine original = new CartLine(
        Sku.of("AB-12"), 2, Money.ofMinor("USD", 150));
CartLine changed = withQuantity(original, 3);

System.out.println(original.quantity()); // 2.
System.out.println(changed.quantity());  // 3.
```

### 21.1. Creating New Does Not Mean Deep-Copying Everything Inside

If `Sku` and `Money` are both immutable, `changed` can **share references** to those exact same value objects with `original` without fearing their contents will change. That is a simple form of **structural sharing**.

### 21.2. Copy-on-Write with `List`

```java
static CartSnapshot append(
        CartSnapshot source, CartLine next
) {
    java.util.List<CartLine> copy =
            new java.util.ArrayList<>(source.lines());
    copy.add(next);
    return new CartSnapshot(copy);
}
```

This function allocates a new list, and then `CartSnapshot` copies again on initialization to protect ownership. It is **clear, though it incurs extra allocations**, suitable for small examples; in systems with large data, you can optimize builder/ownership or use persistent collections while preserving immutability.

### 21.3. Persistent Data Structures

A **persistent collection** preserves old versions after updates and typically uses **structural sharing** across versions rather than copying the entire tree of data. Structures such as persistent vectors/maps require specialized algorithms; Java's standard `ArrayList` **is not a persistent vector**.

Choice depends on:

- Update/read frequency.
- Data size.
- Need for retaining history/undo.
- GC and memory pressure.
- Allowed libraries and concurrency model.

**Immutability is a semantic property; implementation can be full copy or structural sharing.**

## 22. Serializing, Deserializing, and Evolving Equality Rules Across Versions

When data passes through JSON, databases, message queues, or distributed caches, we may reconstruct **new instances** for the same value:

```text
Instance A -> JSON -> Instance B

A != B (reference)
A.equals(B) == true under the same value semantics
```

### 22.1. Re-apply Invariants When Reading Data In

If `Sku`'s constructor validates the canonical code, yet a deserialization framework writes directly into fields and **bypasses validation**, you can end up with instances violating domain rules. Design adapters to route DTO data through **validating factories** such as `Sku.of(raw)`.

### 22.2. Changing Canonicalization Can Change Key Identity

Suppose a system initially treats SKUs as case-sensitive, storing `"ab-12"` and `"AB-12"` as two distinct codes. A new release switches to case-insensitive. Two previously distinct codes **merge into one** under the new equality. This can affect:

- Unique constraints in databases.
- Stored map keys/caches.
- References from orders or history.
- Consistency between old and new services.
- Migration/deduplication rules on schema changes.

Never alter equality/canonicalization in a release without evaluating **the impact on existing data**.

### 22.3. `hashCode` Is Not a Durable Storage Key

`hashCode` can collide and is not designed as a unique identifier stable across deployments/JVMs/schemas. Never store a 32-bit hash as the **unique ID** of a customer, transaction, or important value.

If a persistent key is needed, store the **canonical value** or a dedicated identifier, along with a version when needed.

### 22.4. Snapshot Equality May Need a Version

Should two `PriceSnapshot`s with the same amount yet from **two policy versions** be treated as equal? Depends on the contract:

- If the snapshot only represents a **monetary value at a point in time**, comparing `Money` may suffice.
- If it also represents **provenance and audit value**, version is part of snapshot equality.

You can create **two distinct types** (e.g., `Money` and `QuotedPrice`) instead of cramming both meanings into an ambiguous `equals`.

## 23. Execution Cost: Design Right First, Benchmark Later

Value objects often allocate many small instances. However, do not assume:

- "All immutable objects are slow."
- "Records are always faster than classes."
- "Hand-written hashes always beat `Objects.hash`."
- "A `cachedHash` field always improves performance."

The JVM has JIT, escape analysis, GC, and workload-driven optimizations. Real evaluation requires data:

| Measurement item | What to understand |
|---|---|
| Allocation bytes/op | Are excessive wrappers/temporary objects being created? |
| `equals` duration | Does every comparison iterate over huge Lists/arrays? |
| `hashCode` cost | Are composite/deep hashes consuming CPU? |
| Hash distribution | Are collisions slowing lookups? |
| Memory retention | Are old snapshots/versions still held by caches? |
| GC pause/throughput | Do high allocations affect latency? |
| Key correctness | Do caches/Sets still work when data changes? |

### 23.1. Do Not Trade Immutability Away Just to Avoid a Few Allocations

Mutating a `Money` used as a key can cause far subtler bugs than the savings of avoiding an allocation. If a profiler proves constructors or hashing are genuine bottlenecks, improve **representation/algorithms** without breaking contracts.

### 23.2. Avoid I/O Inside `equals`

An implementation like:

```java
@Override
public boolean equals(Object other) {
    // COUNTEREXAMPLE: calling a repository or HTTP
    // to fetch data for comparison.
}
```

can cause a `HashSet.contains` call to unexpectedly block on the network, time out, or return different answers over time. Value-object equality should **rely on values already inside the object**, without reading the outside world.

### 23.3. Evaluate Collections by Data Domain

A `HashSet` needs stable hashes/equality; a `TreeSet` needs a suitable comparator; a `List` consumes memory proportional to element count. If you only need to **count distinct SKUs**, `distinct().count()` has stateful cost. If you need to **retain all elements**, the resulting list is an intentional cost.

Do not force every problem into one data structure purely out of FP habit.

## 24. Writing Tests for Equality and Immutability Contracts

A test checking only `a.equals(b)` on one example pair does not prove equality is correct. You must verify **both mathematical laws and collection behavior**.

### 24.1. Test Matrix for `Sku`

| Scenario | Input | Expectation |
|---|---|---|
| Same instance | `a.equals(a)` | true |
| Case/trim normalization | `" ab-12 "`, `"AB-12"` | equals true |
| Different codes | `"AB-12"`, `"CD-07"` | equals false |
| Compare with null | `a.equals(null)` | false |
| Symmetry | `a.equals(b)` and `b.equals(a)` | both true |
| Transitivity | `a="ab-12"`, `b="AB-12"`, `c=" Ab-12 "` | all three pairs equal |
| Equal hashes | `a.equals(b)` | equal `hashCode` |
| Hash key lookup | put with `a`, get with `b` | finds exact value |
| Invalid input | empty string, illegal chars | factory reports error |
| Immutability | create `a` then mutate original input variable | `a.code()` unchanged |

### 24.2. Test Matrix for `Money`

| Scenario | Input | Expectation |
|---|---|---|
| Same currency and amount | USD 150, USD 150 | equals true |
| Different currency | USD 150, EUR 150 | equals false |
| Different amount | USD 150, USD 151 | equals false |
| Negative amount | USD −1 | factory reports error |
| Invalid currency | code unrecognized by JDK | factory reports error |
| Add same currency | USD 150 + USD 50 | USD 200 |
| Add different currencies | USD 150 + EUR 50 | clear error |
| Addition overflow | `Long.MAX_VALUE + 1` | `ArithmeticException` |
| Multiplication overflow | large amount × large quantity | `ArithmeticException` |
| Hash key | new USD 150 key | finds entry by value |

### 24.3. Systematically Checking Laws

Some baseline assertions:

```java
Sku a = Sku.of(" ab-12 ");
Sku b = Sku.of("AB-12");
Sku c = Sku.of("aB-12");

if (!a.equals(a)) {
    throw new AssertionError("Reflexivity");
}
if (a.equals(b) != b.equals(a)) {
    throw new AssertionError("Symmetry");
}
if (a.equals(b) && b.equals(c) && !a.equals(c)) {
    throw new AssertionError("Transitivity");
}
if (a.equals(b) && a.hashCode() != b.hashCode()) {
    throw new AssertionError("Hash consistency");
}
if (a.equals(null)) {
    throw new AssertionError("Non-null rule");
}
```

Here `Sku` is the nested class inside the complete program; the snippet can be placed inside `ValueObjectEqualityDemo` or adjusted if placed externally.

**Do not test only three equal SKUs.** With property-based testing, generate both equal and unequal groups, including boundary values, so tests have a chance to catch bugs.

### 24.4. Note That Consistency Does Not Mean Same Object

`Sku.of("AB-12")` may return a new instance each time; tests should check **value**, without requiring `==` to be true. Objects may be interned/cached as an optimization, yet callers of value objects should not rely on interning unless the API promises it.

### 24.5. Testing Defensive Copies

```java
List<CartLine> editable = new ArrayList<>();
editable.add(first);

CartSnapshot snapshot = new CartSnapshot(editable);
editable.clear();

if (snapshot.lines().size() != 1) {
    throw new AssertionError("Aliasing from source");
}

boolean blocked = false;
try {
    snapshot.lines().clear();
} catch (UnsupportedOperationException expected) {
    blocked = true;
}
if (!blocked) {
    throw new AssertionError("Mutable result escaped");
}
```

These variables/types are in the scope of Section 10's program; with mutable elements, you must also test **mutating an element from outside**. Sample `CartLine` is immutable, so shallow copying suffices for list structure.

### 24.6. Testing Results in Actual Maps/Sets Is Genuinely Useful

A `hashCode` bug often surfaces only when callers use `HashMap`. Do not just compare `hashCode` manually; include cases like:

```java
Map<Sku, Integer> inventory = new HashMap<>();
inventory.put(Sku.of("ab-12"), 5);

Integer found = inventory.get(Sku.of("AB-12"));
if (!Integer.valueOf(5).equals(found)) {
    throw new AssertionError("Value lookup failed");
}
```

Similarly for `HashSet.contains`, `Stream.distinct`, and `groupingBy` if the system actually uses them.

### 24.7. Property-Based Testing Must Respect Domain Bounds

Generate valid SKUs with ASCII characters and length limits, then vary **case/trim** and verify canonicalization. For invalid SKUs, expect validation errors; do not test reflexivity on unconstructed objects.

Generate `Money` with `minorUnits >= 0` and valid currencies; when testing `plus`/`times`, separate **successful results** from **overflow**. If you want to test addition laws within the non-overflowing range, bound amounts so operations stay meaningful in `long`.

### 24.8. Equality Laws Must Be Preserved Across Build Versions

When modifying constructors, adding fields, or changing normalization, re-run property tests and migration tests. Especially for objects used as cache keys or persisted data, changing equality can cause bugs only when multiple versions are deployed simultaneously.

## 25. Process for Designing a Value Object from Business Requirements

A workflow usable in code reviews:

1. **Name the value.** Is it Money, SKU, Email, Address, Measurement, Quantity, or an identity-bearing entity?
2. **Define equality semantics.** When are two values interchangeable? Are there currency, unit, version, or ordering dimensions?
3. **Choose representation.** `long` minor units, canonical `String`, `Instant`, scaled `BigDecimal`, List/Set, or a dedicated domain type?
4. **Document invariants.** Nulls, negative numbers, lengths, character sets, overflow rules, and emptiness.
5. **Define canonicalization.** Perform before the object exists; document rules and domain limits clearly.
6. **Close mutation paths.** `final class`, `private final`, no setters; inspect all child objects and collections.
7. **Block aliasing.** Defensively copy mutable inputs and outputs; ensure snapshots are collected from sources with proper ownership/synchronization.
8. **Write `equals`.** Compare precisely the fields forming value meaning; preserve reflexivity, symmetry, transitivity.
9. **Write `hashCode`.** Use components consistent with `equals`, reading no mutable data/time/I/O.
10. **Decide ordering.** If implementing `Comparable`/comparators, verify consistency with equality when used in `TreeSet`/`TreeMap`.
11. **Consider serialization/versioning.** Does reconstruction pass through validation? Does changing normalization require migration?
12. **Write tests.** Equality laws, hash keys, invalid inputs, immutability across aliases, and usage in Stream/Set/Map.
13. **Measure if needed.** If performance is an issue, measure allocations/GC/hash collisions instead of dropping immutability.

### 25.1. Checklist: Value Object vs. Entity

| Question | Signal leaning toward value object | Signal leaning toward entity |
|---|---|---|
| Can two instances with identical facts substitute for each other? | Yes | Not necessarily |
| Does an identity persist across attribute changes? | No | Yes |
| Does it need an individual lifecycle and events? | Usually no | Usually yes |
| Can it be reconstructed purely from value components? | Yes | Possibly, yet identity remains central |
| Does it make sense for two independent copies to be equal? | Yes | Only if identity contract permits |
| Examples | Money, Sku, Coordinate, DateRange | Customer, Order, Payment |

Columns are **design signals**, not rigid classifications by class name. For example, `Sku` is an **identifier value**, whereas a `CatalogItem` carrying that SKU can be an entity.

### 25.2. Checklist: "Are Two Objects Equal?"

Before answering, confirm:

- Same **domain data type** or two distinct types?
- Same **unit/currency/zone/scale**, or is a normalization rule defined?
- Does an **ID or version** belong to the value meaning?
- Does a collection care about **order** and **multiplicity**?
- Which fields are **non-meaningful** (cache/debug metadata)?
- Does any **mutable state or environment observation** affect comparison?
- Are `equals` rules synchronized with `hashCode` and comparators?

### 25.3. Design Sketch to Write Before Coding

```text
Name: Sku
Semantics: product code, ASCII case-insensitive
Representation: canonical String, length 1..20
Factory: Sku.of(raw), trim, validate ASCII, uppercase Locale.ROOT
Equality: same canonical String
Hash: canonical String.hashCode
Immutability: final class, private final, no setters
Errors: null -> NullPointerException; invalid -> IllegalArgumentException
Usage: HashMap key, Grouping, Stream.distinct
Tests: symmetry, transitivity, canonical variants, invalid inputs
```

Writing this out lets reviewers spot two major issues before reading `equals`: **which inputs count as equivalent** and **how the value could change after serving as a key**.

## 26. Design Mistakes to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Comparing references with `==` | Two independent value instances treated as unequal | Use `equals` per contract |
| Overriding `equals` without `hashCode` | Key cannot be found in Map/Set | Override both using the same values |
| Hash includes field absent from `equals` | Equal objects can have different hashes | Synchronize value-forming components |
| Using mutable fields in keys | Set/Map lose reliable lookups | Immutable keys, defensive copies |
| Treating `final List` as immutable | List can still mutate | Choose proper snapshot/ownership |
| Treating unmodifiable view as snapshot | Source edits alter the view | Copy then protect, check deep immutability |
| Using `BigDecimal.equals` as numeric equality | `1.0` differs from `1.00` | Choose canonical scale or intentional comparison |
| Using epsilon inside `equals` | Breaks transitivity | Dedicated tolerance predicate, not hash key |
| Using default array `equals` | Compares identity instead of content | `Arrays.equals/hashCode` and clone |
| Subclassing value object and adding fields to `equals` | Breaks symmetry/transitivity/hash | `final` + composition |
| Auto-normalizing secrets/emails | Distinct values wrongly merged | Domain- and security-specific rules |
| Using `Set` for multisets | Loses occurrence counts | Counting Map or multiset type |
| Caching only by ID, omitting version/currency | Stale or cross-domain results | Key includes all inputs plus freshness policy |
| Using `hashCode` as persistent unique ID | Collisions, implementation changes | Store canonical value / designed ID |
| Using `record` and assuming deep immutability | Mutable components can still be mutated | Constructor copies / immutable elements |
| Calling database/clock in `equals` | Unstable results, I/O overhead | Snapshot facts into the object first |

### 26.1. Damage Can Spread Beyond the Class

A small bug in `equals` can lead to:

```text
Faulty Sku.equals/hashCode
         |
         +--> HashMap cache lookup miss
         |
         +--> HashSet holds duplicate SKUs
         |
         +--> Stream.distinct fails to deduplicate properly
         |
         +--> groupingBy creates extra groups
         |
         +--> Confusing JUnit failures comparing List<Product>
```

**A well-designed value object protects many downstream data paths.**

### 26.2. Do Not Cram Every Meaning into `equals`

Some comparisons are **relations distinct from equality**:

- `sameCurrency(a,b)`: same currency unit, not necessarily same amount.
- `isWithinTolerance(a,b,epsilon)`: close within a threshold.
- `isSameCustomerId(a,b)`: same customer identity despite different snapshot versions.
- `overlaps(rangeA,rangeB)`: two time ranges intersect, not equal.
- `hasSameItemsIgnoreOrder(cartA,cartB)`: order-insensitive cart comparison for a specific use case.

Name **distinct meaningful relations** explicitly instead of making `equals` sometimes compare values and other times compare context-dependent criteria.

## 27. Redesign Practice: Refactoring a Mutable Value

Given legacy code:

```java
class LegacyPrice {
    String currency;
    java.math.BigDecimal amount;
    java.util.List<String> tags;

    LegacyPrice(
            String currency,
            java.math.BigDecimal amount,
            java.util.List<String> tags
    ) {
        this.currency = currency;
        this.amount = amount;
        this.tags = tags;
    }
}
```

Callers want to use `LegacyPrice` as a key in a `HashMap` to cache a price table, but hit these problems:

- `currency` may be written `"usd"` or `"USD"`.
- `amount` may be `new BigDecimal("1.0")` or `new BigDecimal("1.00")`.
- `tags` can be mutated after creation, or supplied in a different order.
- There is no value-based `equals`/`hashCode`.
- It is unclear whether **tags** belong to the quote's monetary value or are merely display/search metadata.

### 27.1. Stage A — Clarify Business Questions

Before coding, pin down:

1. Is money represented in **integer minor units** or `BigDecimal` with currency scale?
2. Can currency be mixed-case?
3. Are `"1.0"` and `"1.00"` considered the same value?
4. Do tags affect **payment obligations** or **quote output**?
5. If tags belong to the value, **does order matter**, and do duplicate entries matter?
6. Must negative amounts, discounts, refunds, or exchange rates be supported?
7. Does the price table have versions/times/countries/tenants affecting price?

**Without enough answers, do not rush into writing `equals`.**

### 27.2. Stage B — Choose a Clear Model

Suppose the business confirms:

- Store only non-negative minor units, with validated ISO currencies.
- ASCII currency codes are **case-insensitive**.
- Tags are strictly for UI, **not** part of the monetary value.
- Policy-based pricing also depends on a **version**.

We can separate:

```text
Money = (currency, minorUnits)

PriceKey = (sku, policyVersion, market)

DisplayedPrice = (Money value, List<String> tags)
```

If caching by SKU/policy/market, **do not use `DisplayedPrice` as the cache key**. The key holds the facts **determining** price; `Money` is the **result** of the calculation, while tags belong to display.

### 27.3. Stage C — Step-by-Step Refactoring

1. Add `Money.ofMinor(currency,amount)`, validate and normalize.
2. Implement `Money.equals/hashCode` using currency and minorUnits.
3. Update calculation functions to accept/return `Money` instead of separate `String/long` parameters.
4. Design an immutable `PriceKey` with `Sku/version/market` and matching equality.
5. Move tags into a display or snapshot object with clear copying and ownership.
6. Write independent tests for `Money`, `PriceKey`, and `DisplayedPrice`.
7. Separate ingress/egress adapters to convert legacy DTOs into valid value objects.
8. Check migration if legacy data has invalid currencies/amounts.

### 27.4. Stage D — Before/After Verification

A minimal test suite:

| Case | Expectation |
|---|---|
| `usd/150` vs. `USD/150` | `Money` equals true |
| `USD/150` vs. `EUR/150` | `Money` equals false |
| Same SKU/version/market | `PriceKey` equals true |
| Different `policyVersion` | `PriceKey` equals false |
| Changing display tags | Does not alter `Money` |
| Mutating source tags List after snapshot | `DisplayedPrice` snapshot unchanged |
| Looking up via equivalent key in `HashMap.get` | Finds exact value |
| Negative money or bad code | Factory reports error |
| Adding USD and EUR | Rejected with clear error |

If the domain decides tags are **part of the displayed value**, `DisplayedPrice.equals` can compare tags using `List.equals` or set/multiset semantics per contract. **There is no universal answer from the name `tags` alone.**

### 27.5. Acceptance Criteria

A good solution must:

- Explain why this is a value object rather than an entity.
- Have **immutability and an explicit canonicalization policy**.
- Uphold `equals`/`hashCode` laws.
- Not expose mutable Lists/arrays that alter created values.
- Distinguish monetary results from versioned quote keys.
- Include value-key lookup tests and input/alias mutation tests.
- Never turn data/infrastructure errors into ambiguous `null`s.

## 28. Self-Check Exercises

**Question 1.** Two `Money("USD",150)` objects are created via two independent `new` calls. Under this lesson's value-object definition, what should `==` and `equals` return?

**Question 2.** Why might two `Customer` objects with the same name and address not be equal, even though two `Address` objects with identical fields can be equal?

**Question 3.** Can `CustomerId` be a value object even though `Customer` is an entity? Explain.

**Question 4.** For case-insensitive SKUs, should `" ab-12 "` and `"AB-12"` be equal? Where should normalization happen?

**Question 5.** Why can't we arbitrarily apply `trim().toLowerCase()` to security tokens or all email addresses?

**Question 6.** State the five core requirements of `equals` in Java.

**Question 7.** State the law linking `equals` and `hashCode`. Must two objects with the same hash be equal?

**Question 8.** If `Sku.equals` compares case-insensitively while `hashCode` uses the raw string directly, what bug can the system hit?

**Question 9.** A mutable object used as a `HashSet` key has a `hashCode`-participating field modified after insertion. Why can `contains` fail?

**Question 10.** Distinguish `final List<String>` from a List with **immutable structure**.

**Question 11.** How do `Collections.unmodifiableList(source)` and `Collections.unmodifiableList(new ArrayList<>(source))` differ when `source` is mutated **after creation**?

**Question 12.** If elements are `MutablePoint`, does copying a `List<MutablePoint>` prevent point field `x` from being mutated through an external reference?

**Question 13.** Why does `new ArrayList<>(source)` while another thread mutates `source` not automatically produce an atomic snapshot?

**Question 14.** In `Money`, why must equality compare **both currency and amount**, not just `minorUnits`?

**Question 15.** Are two `CartLine`s with the same SKU and unit price yet different quantities equal under the program model? If the domain wants one line per SKU, what rule must be added?

**Question 16.** Are two `CartSnapshot`s holding `[A,B]` and `[B,A]` equal under the sample program? What changes if the domain ignores order?

**Question 17.** Why can't `Set<A,B>` replace a multiset holding `A,A,B` if occurrence counts matter?

**Question 18.** What does `BigDecimal("1.0").equals(BigDecimal("1.00"))` return? What does `compareTo` return?

**Question 19.** Why can `HashSet<BigDecimal>` and `TreeSet<BigDecimal>` end up with different sizes when adding `1.0` and `1.00`?

**Question 20.** If the domain fixes scale 2 for USD amounts, how can `BigDecimal` be normalized without silently rounding disallowed inputs?

**Question 21.** Using `Math.abs(a-b)<0.1` as `equals` with `a=0.00`, `b=0.09`, `c=0.18` violates which law?

**Question 22.** Given two `new byte[]{1,2}` arrays with distinct instances, what do `a.equals(b)` and `Arrays.equals(a,b)` return? What safeguards must a value object holding an array implement?

**Question 23.** A `Point` class uses `instanceof Point` in `equals`; subclass `ColoredPoint` adds color to equality. Which law risks breaking? What is the safe design direction?

**Question 24.** Does Java `record` automatically make `List` or `byte[]` components deeply immutable and compare arrays by content? Explain.

**Question 25.** What does `Stream.distinct` rely on to identify duplicate `Sku` elements? Is it always memory-cheap?

**Question 26.** When `Collectors.toMap` encounters two equal `Sku` keys, what happens without a merge function? With a merge function, what must be decided?

**Question 27.** Why can using only `Sku` as a cache key be wrong if price also depends on `policyVersion` or `currency`?

**Question 28.** Does sharing an immutable value object across threads make a `HashMap` containing it automatically thread-safe?

**Question 29.** In functional updates, why can immutable `Sku` and `Money` be reused between old and new `CartLine`s?

**Question 30.** Why should `hashCode` never be stored as the unique persistent ID of a transaction?

**Question 31.** A team changes SKU policy from case-sensitive to case-insensitive. What risks can arise for already-deployed data and systems?

**Question 32.** If two quote snapshots contain **the exact same Money yet different `policyVersion`s**, should they be equal? Distinguish `Money` and `QuotedPriceSnapshot`.

**Question 33.** Someone writes `equals` to query a database for current product price. Identify at least three problems with this design.

**Question 34.** List the minimum checks before using a custom class as a `HashMap` key.

**Question 35.** When is creating wrappers like `Sku`/`Money` worth it over `String`/`long`? When are primitives still a reasonable choice?

<details>
<summary>Suggested Answers and Analysis</summary>

1. Two distinct instances mean `==` is normally false; if currency and amount match by contract, `equals` must return true and corresponding hashes must match. Do not depend on interning.
2. Entity `Customer` has its own identity/lifecycle, not just visible attributes. `Address` can be defined by address components, making two value-identical copies equivalent.
3. Yes. `CustomerId` is an **identifier value** compared by code; entity `Customer` is identified by its ID and lifecycle.
4. Yes under the agreed policy. Normalize in a factory like `Sku.of(raw)` and store only the immutable canonical code; avoid letting each caller normalize inconsistently.
5. Tokens can be byte-sensitive; emails have local-part and provider rules, so not all Unicode strings/addresses are case-insensitive. Normalization must follow domain and security contracts.
6. Reflexive, symmetric, transitive, consistent when facts do not change, and `x.equals(null) == false` for non-null `x`.
7. If `x.equals(y)` is true then `x.hashCode()==y.hashCode()`. Equal hashes **do not require** `equals` to be true because collisions are valid.
8. Two equal SKUs can have different hashes, causing `HashMap.get`, `HashSet.contains`, `Stream.distinct`, or grouping to fail value-equality expectations.
9. Upon insertion, the lookup slot was determined by the old hash; after mutation, the new hash may point to another slot. Since the key in the structure was not rehashed, `contains` can return false.
10. `final` only forbids reassigning the reference variable; the `List` object can still undergo `add/remove`. An immutable snapshot requires proper ownership/copying and element contracts.
11. The view forbids mutating through the view yet sees later changes to `source`; the copy preserves the structure as of successful copy completion. However, copying is shallow and requires a stable source during copying.
12. No. The copy still holds references to `MutablePoint`; mutating `p.x` changes observable contents in both Lists. Snapshot the elements or use an immutable point.
13. Structural copying does not guarantee an atomic point-in-time read when the source is written concurrently. Locks, ownership, or source snapshot/version mechanisms are required.
14. Because `USD 150` and `EUR 150` are amounts in different units; they must not be silently treated as equal or added directly without exchange-rate rules.
15. No, because `quantity` participates in equality. If one line per SKU is desired, group by `Sku` and define how quantities/prices merge and how duplicates are handled.
16. No: `CartSnapshot` uses `List.equals`, so order is part of the value. If the domain ignores order, model as a set or multiset matching multiplicities; do not blindly switch to `Set` when duplicates exist.
17. `Set` deduplicates by equality; `{A,A,B}` collapses to `{A,B}`. Use `Map<Item,Integer>` or a multiset type if counts matter.
18. `equals` is false due to differing scales; `compareTo` returns 0 because numeric values are equal.
19. `HashSet` uses `equals/hashCode` and keeps both `BigDecimal`s with different scales; `TreeSet` uses `compareTo`, which returns 0, treating them as one sort key.
20. Use `raw.setScale(2,RoundingMode.UNNECESSARY)` in a factory to normalize and throw when rounding would be needed; suitable only if the domain truly fixes scale 2.
21. Breaks **transitivity**: a is near b, b is near c, yet a is not near c. A tolerance predicate should not be `equals` on hash keys.
22. `a.equals(b)` is false when references differ; `Arrays.equals(a,b)` is true by content. Value objects must clone arrays on input/output and use `Arrays.equals/hashCode`; for nested arrays consider deep variants.
23. Can break symmetry and hash consistency: `Point.equals(ColoredPoint)` is true while the reverse is false. Prefer `final` value objects and composition instead of subclassing with additional equality state.
24. No. Records hold final references, yet `List`/arrays inside remain mutable; arrays default to identity comparison. Must copy/validate and choose proper representations/equality.
25. `distinct` relies on element equality/hash per the Stream contract. It is a stateful operation that may retain seen elements; no O(1) memory guarantee.
26. `Collectors.toMap` typically throws `IllegalStateException` on duplicate keys without a merge function. With a merge function, decide whether to keep first, keep last, merge, or fail, and account for parallel rules.
27. Prices can vary across versions or currencies; keying only by SKU omits inputs affecting the result. Need `PriceKey(sku,version,currency,...)` plus freshness/invalidation policies.
28. No. Immutable elements are safe to read, yet a mutable `HashMap` still needs synchronization or a proper concurrent collection when multiple threads read/write.
29. Because `Sku`/`Money` cannot change after creation, two `CartLine`s can share them without altering the old object's value. This is simple structural sharing.
30. Hashes have collisions, are not unique identifiers, and can depend on representation/implementation. Persistent IDs should be dedicated or store suitable canonical values.
31. Previously distinct codes can merge into one; unique constraints, cache keys, references, and services running mixed old/new versions may disagree. Requires migration, collision analysis, and coordinated testing.
32. Depends. `Money` values are equal because currency/amount match; `QuotedPriceSnapshot` may include `policyVersion` and audit metadata, making them unequal despite equal `Money`. Best to separate types to preserve both meanings.
33. Equality depends on live state, can change over time, causes I/O/timeouts in `Set.contains`, breaks hash consistency, and loses referential transparency. Take a snapshot first and compare immutable fields.
34. Test reflexivity/symmetry/transitivity, non-null, consistency, equal-implies-same-hash, equivalent-key lookup in HashMap/HashSet, validation, and post-creation alias/mutation attempts.
35. Wrappers are worthwhile when units, domain invariants, canonicalization, or API boundaries must prevent argument mix-ups; primitives may suffice in short internal functions with clear names. Do not create hundreds of wrappers without concrete benefit.

</details>

## 29. Key Takeaways

- **Value objects are identified by value**, whereas entities typically have their own identity and lifecycle. `CustomerId` can be a value object even when `Customer` is an entity.
- **Equality is a business decision**, not a default "compare all fields." Clarify units, canonical representation, version, and whether order is significant.
- **`equals` must be an equivalence relation**: reflexive, symmetric, transitive, consistent, and non-null; equal values must have **the same `hashCode`**.
- **Immutability protects key consistency.** `final`, unmodifiable views, and shallow copies do not guarantee deep immutability or concurrent snapshots.
- **Canonicalize at the value-creation boundary** under an explicit policy; do not lowercase tokens, emails, or Unicode identifiers without a contract.
- **`Money` requires currency and arithmetic rules**, avoiding `double` for money; `BigDecimal.equals` uses scale semantics, unlike `compareTo`.
- **Arrays, approximate floats, and inheritance** have distinct equality traps. `record` cuts boilerplate without automatically guaranteeing deep immutability or domain rules.
- **`HashMap`, `HashSet`, `Stream.distinct`, and grouping depend on equality.** A bug in a value object ripples into caches, groupings, and tests.
- **Functional updates produce new values**, sharing genuinely immutable components; persistent collections can optimize structural sharing when needed.
- **Test the laws, not only examples**; measure performance with data and preserve the value-equality contract when optimizing.

Designing a value object well means answering **"what constitutes this value?"** and protecting that answer with **types, immutability, canonicalization, `equals`/`hashCode`, and tests**. When values are reliably interchangeable, pure transformations, function composition, caching, and large-dataset processing all become easier to reason about.
