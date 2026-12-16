# Product Types for Combining Multiple Data Components

A business value rarely consists of just a single number or a single string. A shipping address needs a street number, street name, and postal code; an order line needs a product code, quantity, and unit price; a 2D point needs `x` and `y` coordinates. Those components **coexist** to describe **a structured value**. In type theory, this is the idea of a **product type**.

Example in Java 17:

~~~java
record Point(int x, int y) {}

Point origin = new Point(0, 0);
Point destination = new Point(12, -3);
~~~

A `Point` is not **either `x` or `y`**: it has **both**. Grouping two pieces of data into one value helps functions accept exactly what they need:

~~~java
static long squaredDistance(Point a, Point b) {
    long dx = (long) b.x() - a.x();
    long dy = (long) b.y() - a.y();
    return Math.addExact(
        Math.multiplyExact(dx, dx),
        Math.multiplyExact(dy, dy)
    );
}
~~~

Instead of passing four unlabeled integer arguments at the call site, we pass **two meaningful points**. The method also expresses a clear domain rule: compute squared distance using overflow-checked arithmetic. The Java signature is still just an ordinary method, yet the data model is much better.

This lesson belongs to the **Types and Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module, where learners build functional thinking from the language-model level: pure functions, immutability, higher-order functions, composition, recursion, lazy evaluation, Functor/Monad types, and controlling side effects. **Product types** are a crucial foundation: they bundle data that belongs together into well-named values so pure functions can accept, transform, and return results without sharing mutable state.

The code snippets use **Java 17**, favoring `record`, `sealed interface`, `Optional`, and standard APIs. Standalone snippets may need to be placed inside a class or have imports added; the self-contained program in the hands-on section can be saved into a single file and compiled with `javac --release 17`.

## 1. Learning Objectives

After this lesson, you can:

- Explain that the product type `A × B` means **a pair of values holding both an A component and a B component simultaneously**.
- Relate the set of constructible values to the **Cartesian product** and the case-count formula for finite domains.
- Distinguish between **product types**, **sum types**, and the unit type (having only one value).
- Use Java `record` to create product types with **named components** and value semantics.
- Choose when to use a generic pair (`Pair`) and when to use a named domain type (`Money`, `OrderLine`, `Coordinate`).
- Group related parameters and return multiple named results instead of using `Object[]` or hard-to-read positional values.
- Create product types whose constructors protect **business invariants**, understanding the boundary between theoretical product types and the **subset of valid values**.
- Explain why `record` is shallowly immutable; protect lists, maps, arrays, and mutable elements properly.
- Use pure functions taking/returning product types to build clear transformations and pipelines.
- Evaluate trade-offs among flat records, nested records, arbitrary data clumps, and domain modeling.
- Properly test `equals`/`hashCode`, invariants, defensive copying, numeric computations, and boundary states.
- Recognize when you must use a **sum type** if data has mutually exclusive alternative states rather than coexisting ones.

**Target outcome:** design `Sku`, `Money`, `OrderLine`, and `PriceBreakdown` types, compute line amounts with pure functions, and test that input values are not mutated.

## 2. From Cartesian Product to Product Type

Given two types `A` and `B`, a value of the product type:

\[
A\times B
\]

has the form:

\[
(a,b),\quad a\in A,\;b\in B.
\]

Example:

~~~text
A = {S, M, L}               // sizes
B = {red, blue}             // colors

A × B = {
  (S, red), (S, blue),
  (M, red), (M, blue),
  (L, red), (L, blue)
}
~~~

If `A` has `m` values and `B` has `n` values, then:

\[
|A\times B|=|A|\cdot |B|=m\cdot n.
\]

In the example, there are `3 × 2 = 6` combinations. This is the **number of type-valid combinations**, before considering business constraints. If the store does not sell size `S` shirts in blue, the actual product set is **a subset** of the product above.

### "Product" Is Not Arithmetic Multiplication

The notation `A×B` denotes **combining two coexisting components**, not multiplying two numbers belonging to A and B.

For instance, `String × LocalDate` forms *(name, date)* pairs—it cannot be interpreted as "multiplying a string by a date."

### More Than Two Components

\[
A\times B\times C
\]

represents triples `(a,b,c)`. An address can be modeled with:

~~~java
record Address(String street, String city, String postalCode) {}
~~~

You do not have to use a `Pair<Pair<String,String>,String>` to represent three fields. **Named types** usually express meaning more clearly than nested positional pairs.

## 3. Thinking "Both" Instead of "Either"

Compare two models:

~~~text
Product type:
    OrderLine = SKU × Quantity × UnitPrice
    An OrderLine has all three fields.

Sum type:
    PaymentState = Pending | Paid | Failed
    A PaymentState is one of the three variants.
~~~

This is a foundational distinction:

- **Product types** let us **combine pieces of information that go together**.
- **Sum types** let us **choose one of several data shapes**.

Java 17 expresses these two concepts naturally with `record` and `sealed interface`:

~~~java
record OrderLine(String sku, int quantity, long priceCents) {}

sealed interface PaymentState
    permits PaymentState.Pending,
            PaymentState.Paid,
            PaymentState.Failed {

    record Pending() implements PaymentState {}
    record Paid(String receiptId) implements PaymentState {}
    record Failed(String errorCode) implements PaymentState {}
}
~~~

`OrderLine` is the product of three types; `PaymentState` is the **sum** of three cases. Real systems often combine both: each branch of a sum type can carry **its own product type**.

### State Counts Grow Differently

If there are three color values and four size values, a product type has `3×4=12` combinations. If one status case has three variants and another **alternative** has four variants, a corresponding simple sum type has `3+4=7` tagged options.

Do not use `null` or multiple boolean flags to turn a product type into an undeclared sum type; doing so can create **invalid combined states**.

## 4. Construction and Projections of a Product Type

Constructing a product value from two components:

\[
pair:A\times B\rightarrow Pair<A,B>
\]

and two projections:

\[
\pi_1(a,b)=a,\qquad \pi_2(a,b)=b.
\]

In Java:

~~~java
record Pair<A, B>(A first, B second) {}

Pair<String, Integer> item =
    new Pair<>("orange", 3);

String name = item.first();
int amount = item.second();
~~~

`first()` and `second()` are the projections. With a domain record:

~~~java
record StockItem(String sku, int quantity) {}

StockItem stock = new StockItem("SKU-7", 3);

String sku = stock.sku();
int quantity = stock.quantity();
~~~

the projections are named `sku` and `quantity`, making their meaning clearer at the call site. Structurally, both combine `String` and `int`; from a **domain modeling** perspective, they should not be treated as the same type.

### Diagram

~~~text
       "SKU-7"         3
          │            │
          └─────┬──────┘
                ▼
      StockItem("SKU-7", 3)
           │          │
        .sku()     .quantity()
           ▼          ▼
        "SKU-7"       3
~~~

These constructors and projections **require no mutable state**. A computation taking a product can extract parts and return a new product.

## 5. Why Is Java `record` a Suitable Representation?

In Java 17:

~~~java
record Coordinate(double latitude, double longitude) {}
~~~

A record provides:

- Named components and corresponding accessors: `latitude()`, `longitude()`.
- A canonical constructor (customizable) to construct values.
- Component fields that are `private final`.
- Component-based `equals`, `hashCode`, and `toString`.
- Concise syntax for representing data **by value**.

There is no need to write a class with setters, builders, and full boilerplate just to hold a simple pair of coordinates.

~~~java
Coordinate a = new Coordinate(10.5, 106.7);
Coordinate b = new Coordinate(10.5, 106.7);

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false: two different objects
~~~

### Pitfalls to Avoid

**Records do not automatically guarantee deep immutability.** If a component holds an `ArrayList`, `Date`, or array, the inner object can still be mutated. `final` only locks the reference, not the entire object graph.

**Records do not automatically validate value domains.** `new Coordinate(999, -999)` will still succeed unless a constructor validates latitude/longitude.

**Records are not identical to every "Data Class" in every language.** They have Java-specific rules regarding inheritance, components, constructors, and accessors; this lesson uses stable Java 17 features, without relying on record patterns from newer JDK releases.

## 6. Generic Pair vs. Named Types: Choosing by Meaning

A `Pair<A,B>` is useful in short internal code when two components are genuinely **temporary positional data**. However:

~~~java
Pair<String, Long> payment = new Pair<>("VND", 100_000L);
~~~

forces readers to remember that `first` is the currency code and `second` is the amount. A domain type:

~~~java
record Money(String currency, long minorUnits) {}

Money amount = new Money("VND", 100_000L);
~~~

shows the meaning right in the signature and accessors.

| Criterion | `Pair<String,Long>` | `Money` |
| --- | --- | --- |
| Field names | `first`, `second` | `currency`, `minorUnits` |
| Meaning in signature | Must read external docs | Immediately shows currency and units |
| Constraint checking | Must handle separately | Can live in the constructor |
| Risk of swapping arguments | Relatively high | Reduced by type name |
| Reuse across domain | Can become an ambiguous "bag" | Domain-specific, clear meaning |
| Temporary code in helpers | Concise | May add an unnecessary type name |

### Do Not Treat Pair as "Wrong"

If a generic algorithm defines zipping two lists, `Pair<A,B>` can be completely reasonable. Yet in **public APIs and the domain core**, a concretely named type is usually worth the declaration cost.

`Map.Entry<K,V>` also represents a key/value pair, though its primary meaning is **an entry in a map structure**. Do not use it to replace every domain record just because there are two fields.

## 7. Product Types Solve "Parameter Clumps"

A method receiving many parameters that belong together:

~~~java
static String formatDeliveryLabel(
    String recipientName,
    String street,
    String city,
    String postalCode,
    String countryCode
) {
    return recipientName + ": " + street + ", " +
        city + " " + postalCode + ", " + countryCode;
}
~~~

Callers can easily swap strings of the same type by mistake:

~~~java
formatDeliveryLabel(
    "An",
    "12 Nguyen Du",
    "700000",
    "Ho Chi Minh City",
    "VN"
);
~~~

Java still compiles because `city` and `postalCode` are both `String`, yet **the meanings have been swapped**.

Introduce a named product type:

~~~java
record PostalAddress(
    String street,
    String city,
    String postalCode,
    String countryCode
) {}

record Recipient(
    String displayName,
    PostalAddress address
) {}

static String formatDeliveryLabel(Recipient recipient) {
    PostalAddress address = recipient.address();
    return recipient.displayName() + ": " +
        address.street() + ", " +
        address.city() + " " +
        address.postalCode() + ", " +
        address.countryCode();
}
~~~

The single-parameter signature `Recipient` now states that **name and address must go together**. If multiple features use delivery addresses, `PostalAddress` becomes a reusable domain concept.

### Field Names Do Not Prevent All Positional Constructor Mistakes

~~~java
new PostalAddress(
    "12 Nguyen Du", "700000",
    "Ho Chi Minh City", "VN"
);
~~~

still compiles because all fields are `String`. Product types help group meaning, yet positional constructors still carry risk when components share the same type. You can use clearer factories, builders at input boundaries, or **value types** for postal codes and city names when the domain requires stricter protection.

## 8. When Should You Create a Product Type Instead of Adding Parameters?

Ask:

1. Do the components **jointly represent a single concept**?
2. Do they share the **same lifecycle** or are they frequently passed together?
3. Is there an **invariant between the components**?
4. Do multiple call sites repeat this parameter group?
5. Do readers understand the type name faster than the argument list?

If the answer is "yes" to several of these, a product type is usually worth considering.

Conversely, a simple `add(int a, int b)` function does not need an `AddInput` just to reduce two parameters to one. **Product types are not about minimizing parameter counts at all costs.**

### Design Smell: Bundling Unrelated Data

~~~java
record Everything(
    String userName,
    long serverUptime,
    String databaseUrl,
    boolean showTips
) {}
~~~

Formally this is still a product type, yet its fields may belong to **four unrelated areas of responsibility**. Mixing them into one object just because "all of them must pass through a pipeline" creates obscure dependencies.

**Fields should be grouped by meaning and invariants, not merely by co-occurrence in code.**

## 9. Domain Invariants: Not Every Element of the Product Is Valid

In shape, `OrderLine` can be described as:

\[
String\times Integer\times Long.
\]

Yet an actual order line has constraints:

- SKU is non-null, non-empty.
- Quantity is greater than `0`.
- Unit price is non-negative.

So the **domain-valid** value set is a subset of the formal product:

\[
ValidOrderLine\subseteq
String\times Integer\times Long.
\]

Java 17 allows enforcing invariants via a compact constructor:

~~~java
import java.util.Objects;

record OrderLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    public OrderLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("blank SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
        if (unitPriceCents < 0L) {
            throw new IllegalArgumentException(
                "unit price must be nonnegative"
            );
        }
    }
}
~~~

Then:

~~~java
OrderLine valid = new OrderLine("SKU-1", 2, 15_000L);
// new OrderLine("SKU-1", 0, 15_000L); // IllegalArgumentException
~~~

### The Cost of Validating Constructors

A product type cannot represent an invalid value **under the same type name**. Therefore, an API parsing external data should handle errors explicitly:

~~~text
RawInput
   │ parse
   ▼
ParsedInput
   │ validate / construct
   ├── success → OrderLine
   └── error   → ValidationError
~~~

Do not use `OrderLine` as a temporary container for invalid CSV rows and let broken rules leak into the system.

## 10. Small Value Objects Help Build Meaningful Product Types

Instead of putting every rule inside `OrderLine`, we can represent already-verified components:

~~~java
import java.util.Objects;

record Sku(String value) {
    public Sku {
        Objects.requireNonNull(value, "value");
        value = value.strip();
        if (!value.matches("[A-Z0-9-]+")) {
            throw new IllegalArgumentException("invalid SKU");
        }
    }
}

record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}

record UnitPrice(long cents) {
    public UnitPrice {
        if (cents < 0L) {
            throw new IllegalArgumentException(
                "negative unit price"
            );
        }
    }
}

record ProductLine(
    Sku sku,
    Quantity quantity,
    UnitPrice unitPrice
) {
    public ProductLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(quantity, "quantity");
        Objects.requireNonNull(unitPrice, "unitPrice");
    }
}
~~~

`ProductLine` is the product type:

\[
Sku\times Quantity\times UnitPrice.
\]

The component types have already restricted the value sets before `ProductLine` is created. Consequently, a function taking `ProductLine` has fewer conditions to check than one taking arbitrary `String, int, long`.

### Do Not Overuse Wrappers

If a `Count` type appears only once and has no useful invariant, creating a wrapper may not be worth it. However, `Sku` is an **identifier with distinct meaning**, and `Quantity` blocks non-positive values across many APIs. Decide based on error prevention needs and domain stability.

### Note on SKU Normalization

The `Sku` constructor above only calls `strip()`, without auto-uppercasing. That is an illustrative policy: accepting only uppercase characters. If the domain wants case-insensitive SKUs, normalize using `Locale.ROOT` before constructing `Sku` or adjust the constructor under a confirmed policy. **Do not silently alter identifiers that may be case-sensitive.**

## 11. Product Validity When Fields Have Relationships

Constraints do not always reside wholly within individual components.

For example, a time window:

~~~java
import java.time.Instant;
import java.util.Objects;

record TimeWindow(Instant start, Instant end) {
    public TimeWindow {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");
        if (!start.isBefore(end)) {
            throw new IllegalArgumentException(
                "start must be before end"
            );
        }
    }
}
~~~

Both `start` and `end` are individually valid `Instant` values, yet not every pair forms a valid `TimeWindow`:

\[
ValidWindow=\{(s,e)\in Instant\times Instant\mid s<e\}.
\]

This is a practical example of a **product type with relational constraints**. The components still coexist, but the constructor rejects combinations that violate the invariant.

### "Make Illegal States Unrepresentable" Has Limits

`TimeWindow`'s signature and validating constructor make many invalid states **impossible to create through normal public APIs**, yet that does not prove all system invariants hold:

- Timestamps might originate from unparsed external data.
- A valid time window might still **overlap** another window when business rules forbid overlap.
- System-wide constraints (such as non-overlapping room bookings) depend on other data and may require transactions.
- Reflection, serialization, and improper adapters still require boundary protection policies.

**Product types protect local structure; global conditions require dedicated models and mechanisms.**

## 12. Validation Errors Should Be a Different Result, Not an Optional Field

Counterexample:

~~~java
record Registration(
    String email,
    String validationError,
    boolean valid
) {}
~~~

As a product, all three components always exist, creating many nonsensical combinations: `valid=true` alongside `validationError="INVALID_EMAIL"`, or `valid=false` with no error.

If the domain has only two states—**success or failure**—a sum type is clearer:

~~~java
sealed interface RegistrationResult
    permits RegistrationResult.Accepted,
            RegistrationResult.Rejected {

    record Accepted(RegisteredUser user)
        implements RegistrationResult {}

    record Rejected(String code)
        implements RegistrationResult {}
}

record RegisteredUser(String email, String displayName) {}
~~~

`RegisteredUser` is a **product type** of email and display name; `RegistrationResult` is a **sum type** choosing between accepted and rejected.

### Combining Products and Sums to Reduce Spurious States

~~~text
RegistrationResult
  ├── Accepted(RegisteredUser(email, displayName))
  └── Rejected(errorCode)
~~~

There is no need to construct `RegisteredUser(null,null)` to represent failure. When states have **different sets of fields**, a sum type usually expresses intent better than a record with all-nullable fields.

## 13. Modeling Money: Values Always Have Units

A bare `long` does not say whether an amount is VND, USD, JPY, or an internal unit. A product type can combine **amount and unit**:

~~~java
import java.util.Currency;
import java.util.Objects;

record Money(Currency currency, long minorUnits) {
    public Money {
        Objects.requireNonNull(currency, "currency");
    }
}
~~~

`minorUnits` is the count of **smallest currency units according to application policy**, not always cents for every currency. For example, JPY and USD have different standard decimal digit counts; APIs must clearly state scale/rounding and any policy using `Currency.getDefaultFractionDigits()`. Never assume `minorUnits` always divides/multiplies by 100.

A money addition operation:

~~~java
static Money addMoney(Money left, Money right) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    if (!left.currency().equals(right.currency())) {
        throw new IllegalArgumentException(
            "currency mismatch"
        );
    }

    return new Money(
        left.currency(),
        Math.addExact(left.minorUnits(), right.minorUnits())
    );
}
~~~

The function **does not convert between currencies**; that is a separate business operation requiring exchange rates, timestamps, and rounding policies. Product types help us spot missing units right in the data type, though they do not automatically supply financial rules.

### A Product Type Can Contain Another Product Type

~~~java
record InvoiceLine(
    Sku sku,
    Quantity quantity,
    Money unitPrice
) {}
~~~

This is:

\[
Sku\times Quantity\times(Currency\times MinorUnits).
\]

In the monetary domain, one might require all `InvoiceLine` entries in the same invoice to share the **same currency**. That constraint belongs in the invoice aggregate/factory, not proven solely from the shape of `InvoiceLine`.

## 14. Product Types as Inputs to Pure Computations

A function:

\[
lineTotal: ProductLine\rightarrow Long
\]

can read components and produce a value:

~~~java
static long subtotalCents(ProductLine line) {
    Objects.requireNonNull(line, "line");

    return Math.multiplyExact(
        (long) line.quantity().value(),
        line.unitPrice().cents()
    );
}
~~~

`ProductLine` here holds a positive quantity and non-negative unit price per its constructor. Given the same `line`, the function returns the same total or throws `ArithmeticException` if it exceeds `long` range. No global state, I/O, or setters are invoked.

Example:

~~~java
ProductLine line = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(3),
    new UnitPrice(12_500L)
);

System.out.println(subtotalCents(line)); // 37500
~~~

### Why Do Products Aid Reasoning?

With input type `ProductLine`, we can state a clear **precondition**: every value created through the valid constructor has positive quantity and non-negative unit price. Not every calculation has to begin with `if (quantity <= 0)`.

**However:** valid inputs do not guarantee multiplication will not overflow. Distinguish between **data validity** and **numeric representation limits of operations**.

## 15. Returning Multiple Results With a Product Type

A computation can return **two or three related results**, such as subtotal before discount, discount amount, and final payable amount:

~~~java
record PriceBreakdown(
    long subtotalCents,
    long discountCents,
    long payableCents
) {
    public PriceBreakdown {
        if (subtotalCents < 0L ||
            discountCents < 0L ||
            payableCents < 0L) {
            throw new IllegalArgumentException(
                "negative monetary component"
            );
        }

        if (discountCents > subtotalCents ||
            payableCents !=
                Math.subtractExact(subtotalCents, discountCents)) {
            throw new IllegalArgumentException(
                "inconsistent price breakdown"
            );
        }
    }
}
~~~

Computation function:

~~~java
static PriceBreakdown price(ProductLine line) {
    long subtotal = subtotalCents(line);
    long discount = subtotal >= 100_000L
        ? subtotal / 10L
        : 0L;
    long payable = Math.subtractExact(subtotal, discount);

    return new PriceBreakdown(
        subtotal, discount, payable
    );
}
~~~

A product type fits because **all three numbers jointly describe one pricing decision**, and the result needs them simultaneously. Named accessors make subsequent code read:

~~~java
PriceBreakdown breakdown = price(line);
long total = breakdown.payableCents();
~~~

instead of having to remember what `result[2]` means.

### Compared With `long[]` or `Object[]`

~~~java
// Hard to read and easy to mix up indices:
long[] amounts = {subtotal, discount, payable};
long finalAmount = amounts[2];
~~~

Arrays are mutable and positional names are not part of the type. `PriceBreakdown` protects **the exact field count, field types, names, and invariants** in a single value.

## 16. Multi-Valued Outputs and Function Composition

Suppose an aggregating function needs to preserve `PriceBreakdown` alongside the applied rule category:

~~~java
record PricingReport(
    ProductLine source,
    PriceBreakdown amounts,
    String appliedRule
) {}

static PricingReport report(ProductLine line) {
    PriceBreakdown amounts = price(line);
    String rule = amounts.discountCents() > 0L
        ? "VOLUME_DISCOUNT_10_PERCENT"
        : "NO_DISCOUNT";

    return new PricingReport(line, amounts, rule);
}
~~~

`PricingReport` is the product:

\[
ProductLine\times PriceBreakdown\times String.
\]

We do not need to return three separate results in a language allowing only one return value: **a product is a single value containing multiple components**.

### A Product's Responsibility Is Not Performing I/O

`PricingReport` can be serialized, audited, or rendered on UI, yet **sending the report** should not be hidden inside `report` if we want to keep the function pure. Product types help design clear boundaries:

~~~text
ProductLine
   │ price / report (pure)
   ▼
PricingReport
   │ persist/publish (side-effect boundary)
   ▼
Database / external service
~~~

Named results also help verify that a calculation used a consistent snapshot of `ProductLine` and policy, instead of scattering temporary values across mutable singletons.

## 17. An Immutable Update Returns a New Product

When increasing quantity, do not mutate `Quantity` inside `ProductLine`:

~~~java
static ProductLine withQuantity(
    ProductLine line,
    int newQuantity
) {
    Objects.requireNonNull(line, "line");
    return new ProductLine(
        line.sku(),
        new Quantity(newQuantity),
        line.unitPrice()
    );
}
~~~

~~~java
ProductLine before = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(2),
    new UnitPrice(12_500L)
);

ProductLine after = withQuantity(before, 3);

System.out.println(before.quantity().value()); // 2
System.out.println(after.quantity().value());  // 3
~~~

The `Sku` and `UnitPrice` references can **be shared** between `before` and `after` because they are immutable value objects. There is no need to copy every field when no mutation threatens them.

### "Withers" and Valid Copies

Java records have no setters, so `withQuantity` is a **function producing a new value**. The `Quantity` and `ProductLine` constructors validate the new input. This differs from:

~~~java
mutableLine.setQuantity(3);
~~~

because that call mutates the old object and every alias to it observes the change.

## 18. Nested Products vs. Flat Products

Two representations:

~~~java
record ShippingLabelFlat(
    String recipient,
    String street,
    String city,
    String postalCode,
    String country
) {}

record PostalAddress(
    String street,
    String city,
    String postalCode,
    String country
) {}

record ShippingLabel(
    String recipient,
    PostalAddress address
) {}
~~~

Both hold the same information—recipient name and four address components—yet the nested structure **names the address concept** and shares address validation across use cases.

### Mathematically

There is a natural correspondence between:

\[
(A\times B)\times C
\]

and:

\[
A\times(B\times C).
\]

They can **change structural grouping without losing information** when no extra constraints exist. In Java, `Pair<Pair<A,B>,C>` and `Pair<A,Pair<B,C>>` are still **two distinct types**, not automatically assignable to one another.

### When Should You Nest?

- A group of components has its **own domain name and invariants**.
- Multiple APIs reuse that group.
- Reading and writing at data boundaries needs to process that part independently.
- You want to reduce repeatedly passing related parameters together.

### When Should You Keep Flat?

- Small, locally used results with no meaningful subgroup.
- Deep nesting creates overly long navigation chains.
- Serialization/schema requires a flat structure (an adapter can still be used).

Object depth is not a measure of quality. **Every nesting level should reflect a useful concept or invariant.**

## 19. Product Types, `Optional`, and Incomplete States

Suppose a customer may not yet have a phone number:

~~~java
import java.util.Optional;

record Contact(
    String email,
    Optional<String> phone
) {}
~~~

In shape, this is a product:

\[
Email\times Optional<Phone>.
\]

That is, a `Contact` always has an `email` field and **an `Optional` value** representing presence or absence of a phone number. This is still a product type; **optionality sits inside one component of the product**, not turning `Contact` itself into different sum variants.

### More Meaningful Than Null

~~~java
Contact contact = new Contact(
    "an@example.test",
    Optional.empty()
);
~~~

`Optional.empty()` communicates a valid absent state better than `phone = null` when the contract allows the field to be missing.

However, consider **Java usage**: `Optional` is usually best suited as an **API return value**. Using it as a record field can be acceptable in internal models, yet may complicate serialization, ORMs, or framework conventions. A sealed domain type or conversion adapter may fit better at boundaries.

### Null Is Not "Rescued" by an Optional Field

~~~java
new Contact("an@example.test", null);
~~~

can still be constructed if the record does not check. A good constructor must guard against it:

~~~java
record Contact(
    String email,
    Optional<String> phone
) {
    public Contact {
        java.util.Objects.requireNonNull(email, "email");
        java.util.Objects.requireNonNull(phone, "phone");
    }
}
~~~

If `phone` is present, phone format rules remain a separate invariant. **Having a product type does not automatically solve all validation.**

## 20. Product Types Should Not Replace Sum Types When Multiple Valid Shapes Exist

An error-prone payment model:

~~~java
record PaymentRecord(
    String status,
    String transactionId,
    String failureReason
) {}
~~~

Ambiguous combinations:

~~~text
status=PAID, transactionId=null, failureReason="DENIED"
status=FAILED, transactionId="tx-123", failureReason=null
status=PENDING, transactionId="tx-123", failureReason="?"
~~~

If status determines which fields are valid, use a sum type:

~~~java
sealed interface Payment
    permits Payment.Pending,
            Payment.Completed,
            Payment.Rejected {

    record Pending(String requestId) implements Payment {}

    record Completed(
        String transactionId,
        long paidAtEpochMillis
    ) implements Payment {}

    record Rejected(
        String code,
        String message
    ) implements Payment {}
}
~~~

`Completed` is still a **product** of ID and timestamp; `Rejected` is still a **product** of code and message. **Sum types choose the shape; product types describe the components within each shape.**

### Why Does This Matter for API Design?

A callback handling `Payment.Completed` can trust that it receives both `transactionId` and `paidAtEpochMillis` (assuming constructors also block null/constraints). There is no need to check myriad combinations of flags and null fields permitted by the previous model.

## 21. Algebraic Properties of Products

The product concept has several useful structural correspondences:

\[
A\times B \cong B\times A
\]

when we **define an intentional swap**:

\[
swap(a,b)=(b,a).
\]

However, in Java:

~~~java
record WidthHeight(int width, int height) {}
record HeightWidth(int height, int width) {}
~~~

the two types cannot be swapped automatically, and **their business meanings may differ**. Mathematical isomorphism only says there is a lossless conversion in an appropriate model—it does not permit arbitrarily renaming fields or mixing up units.

### Associativity

\[
(A\times B)\times C \cong A\times(B\times C).
\]

Via explicit grouping/ungrouping, we can change how data is nested, though Java structures and related invariants must be updated. It does not mean differently nested records share the same `equals` or JSON schema.

### The Unit Type (*unit*)

There is a type carrying only one unique value, often denoted `1` or `Unit`:

\[
A\times 1\cong A.
\]

In Java:

~~~java
enum Unit {
    INSTANCE
}

record WithUnit<T>(T value, Unit unit) {}
~~~

`WithUnit<String>("hello", Unit.INSTANCE)` carries no more information than `"hello"` beyond structural shape. `Unit` can be useful in generic APIs representing **an action that succeeded without returning new data**; there is no need to add a `Unit` field to every business record.

### Empty Type Differs From Unit

A type with **no values** is often denoted `0`. `Unit` has **strictly one value**, not "no values." In Java, `void` is a special method return type, not an ordinary `Unit` value that can be passed directly as a generic type argument.

## 22. State Counting: Products Help Spot Nonsensical Combinations

Consider two boolean flags:

~~~java
record ShippingFlags(
    boolean shipped,
    boolean cancelled
) {}
~~~

Each boolean has two values, so:

\[
Bool\times Bool
\]

has `2×2=4` combinations:

| shipped | cancelled | Meaning |
| --- | --- | --- |
| false | false | Not shipped, not cancelled |
| true | false | Shipped |
| false | true | Cancelled |
| true | true | Contradiction if business forbids both |

If the domain permits only three states, a sum type fits better:

~~~java
enum ShippingState {
    PENDING,
    SHIPPED,
    CANCELLED
}
~~~

**Not because product types are bad**, but because we chose the product of two booleans to model a **mutually exclusive choice**. Counting type combinations exposes nonsensical states before writing code.

### Flags Are Still Appropriate Sometimes

If `shipped` and `insured` are **independent** attributes that can validly be both true or both false, a product of two booleans can make sense. The deciding question is: **are the components truly independent and coexisting?**

## 23. Multi-Argument Functions vs. Functions Taking One Product

Mathematically, a two-argument function:

\[
f:A\times B\rightarrow C
\]

takes **a pair `(a,b)`** and produces `C`. In Java, this can be expressed in several ways:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> add =
    Integer::sum;

record IntPair(int first, int second) {}

Function<IntPair, Integer> addPair =
    pair -> Math.addExact(pair.first(), pair.second());
~~~

`BiFunction.apply(a,b)` takes two arguments per the Java API; `Function<IntPair,C>` takes an explicit product. For simple generic logic, `BiFunction` is often concise. For domain data with invariants, a dedicated record brings significant benefits.

### Currying Is Another Representation

We can also construct:

\[
A\rightarrow(B\rightarrow C).
\]

Java:

~~~java
Function<Integer, Function<Integer, Integer>> addCurried =
    a -> b -> Math.addExact(a, b);

Function<Integer, Integer> addTen =
    addCurried.apply(10);

System.out.println(addTen.apply(5)); // 15
~~~

`addCurried` is a function taking `a` and returning **a function waiting for `b`**. This is a tool of **higher-order functions**, distinct from creating a named value object.

### Choosing

- `BiFunction<A,B,C>`: short generic operation with two inputs.
- `Function<Pair<A,B>,C>`: general algorithm truly operating on pairs.
- `Function<DomainInput,C>`: meaningful business contract needing validation.
- `Function<A,Function<B,C>>`: needing **partial application** or argument-by-argument composition.

Do not use currying merely to replace a meaningful domain record with nested, hard-to-read lambdas.

## 24. Function Composition Over Product Types

Products become inputs/outputs of pure functions, building pipelines:

~~~java
import java.util.function.Function;

Function<ProductLine, Long> calculateSubtotal =
    YourClass::subtotalCents;

Function<ProductLine, PriceBreakdown> calculatePrice =
    YourClass::price;

Function<ProductLine, PricingReport> createReport =
    YourClass::report;
~~~

`YourClass` is the enclosing class containing the `static` methods in the snippet; in your own code, replace it with the actual class name.

A function receiving a thoroughly validated `ProductLine` can focus on **business rules**. To create a summary:

~~~java
record Summary(Sku sku, long payableCents) {}

Function<ProductLine, Summary> summarize =
    line -> new Summary(
        line.sku(),
        price(line).payableCents()
    );
~~~

With multiple lines:

~~~java
List<Summary> summaries = lines.stream()
    .map(summarize)
    .toList();
~~~

`lines` here is a `List<ProductLine>` supplied by the caller. `Stream.map` creates a `Summary` value for each line traversed; the original `ProductLine` instances are not mutated.

### Product Types Carry Domain Context, Not Every Dependency

If pricing depends on tax tables or promotions, do not read a singleton inside `price` and still call the result pure. You can accept an additional immutable policy record:

~~~java
record PricingPolicy(long discountThresholdCents) {}

static PriceBreakdown priceWithPolicy(
    ProductLine line,
    PricingPolicy policy
) {
    long subtotal = subtotalCents(line);
    long discount = subtotal >= policy.discountThresholdCents()
        ? subtotal / 10L
        : 0L;
    return new PriceBreakdown(
        subtotal,
        discount,
        Math.subtractExact(subtotal, discount)
    );
}
~~~

**Note:** this snippet assumes the policy has a non-negative threshold and a 10% discount; production code must validate the policy. Grouping data into product types makes **dependencies explicit**, though it does not prove policy invariants if the constructor does not enforce them.

## 25. Mapping Over One Component: Intentional Updates

In FP, we sometimes want to update **one field** of a product type while preserving the remaining fields. Java records do not auto-generate `copy`/`with`, yet we can write a helper:

~~~java
static ProductLine adjustQuantity(
    ProductLine source,
    java.util.function.IntUnaryOperator update
) {
    java.util.Objects.requireNonNull(source, "source");
    java.util.Objects.requireNonNull(update, "update");

    int next = update.applyAsInt(
        source.quantity().value()
    );

    return new ProductLine(
        source.sku(),
        new Quantity(next),
        source.unitPrice()
    );
}
~~~

~~~java
ProductLine increased = adjustQuantity(
    line,
    old -> Math.addExact(old, 1)
);
~~~

An `IntUnaryOperator` takes and returns an integer; the helper preserves invariants by constructing `new Quantity(next)`. `line` is not mutated.

### Connection to Lenses

In FP ecosystems, a **lens** describes focusing on **one part inside a product**: reading the sub-value and producing a new structure with that sub-value updated. In Java 17, you do not need a heavy optics library just to update one field. However, the "read component + construct new copy" idea is very helpful when working with immutable nested products.

Example:

~~~java
record CustomerProfile(String id, PostalAddress address) {}

static CustomerProfile withCity(
    CustomerProfile source,
    String newCity
) {
    PostalAddress old = source.address();
    PostalAddress changed = new PostalAddress(
        old.street(),
        newCity,
        old.postalCode(),
        old.country()
    );
    return new CustomerProfile(source.id(), changed);
}
~~~

`PostalAddress` here is the record from section 18. This approach is clear for a few updates; when updates are deep and repetitive, specialized helpers/lenses can be considered while weighing maintenance benefit.

## 26. Equality, Identity, and Value-Based Product Types

Records compare by **components**:

~~~java
OrderLine first = new OrderLine("SKU-1", 2, 15_000L);
OrderLine second = new OrderLine("SKU-1", 2, 15_000L);

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false
~~~

`equals` expresses whether **two products have equivalent component values**, whereas `==` asks whether they are the **exact same object**.

### Value Semantics Fits When

- Comparing inputs/outputs of pure functions.
- Using objects as map/set keys (when components are stable).
- Checking whether old and new data differ.
- Testing that two transformations produce the same logical result.

### Note on Domain Identity

Two customers with the same name and birth date **are not necessarily one customer**. A `CustomerNameAndBirthday` record can compare by value; a `Customer` entity has its own identity such as `CustomerId` and lifecycle. Using product types does not mean every entity should define equality across all fields.

**Distinguish value objects from entities by semantics**, not merely by `record` vs. `class`.

## 27. Shallow Immutability: A Product Can Hold Mutable Data

Example:

~~~java
import java.util.List;

record ShoppingBasket(String customerId, List<OrderLine> lines) {}
~~~

Record component fields cannot be reassigned after the constructor. Yet if the caller passes an `ArrayList` and then mutates it:

~~~java
List<OrderLine> working = new java.util.ArrayList<>();
working.add(new OrderLine("SKU-1", 1, 10_000L));

ShoppingBasket basket = new ShoppingBasket("C-1", working);
working.add(new OrderLine("SKU-2", 1, 20_000L));

System.out.println(basket.lines().size()); // 2
~~~

Syntactically, `ShoppingBasket` is the **product of `customerId` and a list of order lines**, yet its observable state **still changes through an alias**.

### Protecting With Defensive Copy

~~~java
import java.util.List;
import java.util.Objects;

record ShoppingBasket(
    String customerId,
    List<OrderLine> lines
) {
    public ShoppingBasket {
        Objects.requireNonNull(customerId, "customerId");
        lines = List.copyOf(lines);
    }
}
~~~

Now `lines` is an **unmodifiable list snapshot through the `List` API**; mutating the source list later does not alter the basket's list. Because `OrderLine` in section 9 contains only `String` and immutable primitives, the elements are also safe under this model.

### Outer Copy Does Not Deep-Copy

If the list holds `MutableOrderLine` with setters, `List.copyOf` does not clone each element. A caller retaining a reference to an element can still mutate the quantity observed by the basket. **For a product to be deeply immutable by value, all observable mutable components must be protected.**

## 28. Arrays and `Date`: Traps in Records

Arrays are mutable objects:

~~~java
record BinaryPayload(byte[] bytes) {}
~~~

Even though the record field is `final`, a caller can do:

~~~java
byte[] original = {1, 2, 3};
BinaryPayload payload = new BinaryPayload(original);
original[0] = 9;

System.out.println(payload.bytes()[0]); // 9
~~~

One way to encapsulate this:

~~~java
import java.util.Arrays;
import java.util.Objects;

record BinaryPayload(byte[] bytes) {
    public BinaryPayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    // For value equality by array contents:
    @Override
    public boolean equals(Object other) {
        return other instanceof BinaryPayload that &&
            Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

This code intentionally accesses the `bytes` field directly inside the record so `equals` avoids allocating a clone through the accessor. Callers only receive clones of the array, so they cannot mutate the internal array through normal APIs.

### Why Custom `equals`/`hashCode`?

By default, records compare array components by **reference equality**, not element-by-element. Two different array objects with identical contents can make two records unequal (`!equals`). If the goal is a byte sequence with value semantics, define content-based equality as shown above.

### Cost of Copying

Cloning very large arrays on both input and output has time and memory cost. That is an intentional safety trade-off. If you need zero-copy internally, design explicit ownership and access controls; do not drop copying and still advertise the API as deeply immutable while aliases remain.

### The `java.util.Date` Case

`Date` is a mutable object. A record with a `Date` component can still be mutated via a reference retained by the caller:

~~~java
record LegacyEvent(java.util.Date happenedAt) {}

java.util.Date when = new java.util.Date();
LegacyEvent event = new LegacyEvent(when);
when.setTime(0L); // Changes data observed through event.
~~~

If the domain only needs an instant in time, switch to `Instant`:

~~~java
record Event(java.time.Instant happenedAt) {}

Event safe = new Event(when.toInstant());
~~~

`Instant` is immutable, so mutating `when` after building `Event` does not change `safe.happenedAt()`. If forced to use `Date` at legacy adapters, perform defensive copying at boundaries accepting/returning references and define equality to match intended semantics.

## 29. Product Types Used as Map Keys: Contents Must Be Stable

Composite key example:

~~~java
record InventoryKey(String warehouseId, Sku sku) {}

java.util.Map<InventoryKey, Integer> stock =
    new java.util.HashMap<>();

InventoryKey key = new InventoryKey(
    "WH-1",
    new Sku("SKU-7")
);

stock.put(key, 20);
System.out.println(
    stock.get(new InventoryKey("WH-1", new Sku("SKU-7")))
); // 20
~~~

`InventoryKey` represents the product:

\[
WarehouseId\times Sku
\]

and the value is the stock quantity of **one SKU at one warehouse**. An SKU can appear in many warehouses and a warehouse can hold many SKUs, so this pair is a reasonable domain key.

### Do Not Use Mutable Components in Keys

If a component affecting `equals`/`hashCode` mutates after the key is inserted into a `HashMap`, lookups can fail or map invariants break. **Having the right product structure is not enough; keys must remain value-stable for the duration of storage.**

### Risks of Generic Keys

~~~java
Pair<String, String> key = new Pair<>("WH-1", "SKU-7");
~~~

The generic form works, yet `InventoryKey` prevents accidentally swapping `sku` and `warehouseId` in APIs expecting domain types (especially when `Sku` and `WarehouseId` are separate records). It also centralizes validation policy in one place.

## 30. Generic Product Types: When Generality Helps

A `zip` algorithm pairing elements of two lists:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Pair<A, B>(A first, B second) {}

static <A, B> List<Pair<A, B>> zip(
    List<A> left,
    List<B> right
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    int length = Math.min(left.size(), right.size());
    List<Pair<A, B>> working = new ArrayList<>(length);

    for (int index = 0; index < length; index++) {
        working.add(
            new Pair<>(left.get(index), right.get(index))
        );
    }

    return List.copyOf(working);
}
~~~

Example:

~~~java
List<Pair<String, Integer>> combined = zip(
    List.of("A", "B", "C"),
    List.of(10, 20)
);

System.out.println(combined);
// [Pair[first=A, second=10], Pair[first=B, second=20]]
~~~

The contract here is **truncating to the shorter length**. Some libraries instead report an error on mismatched lengths or pad with defaults; there is no single universally right `zip` behavior.

### Here Is Where Pair Shines

`zip` works over arbitrary `A` and `B` without knowing domain meanings. `Pair<A,B>` is clearer than creating `List<Object[]>` and casting at the call site.

### Immutability Must Be Understood by Layers

The `List.copyOf` result cannot have its list structure mutated; `Pair` has no setters. Yet if `A` or `B` are mutable objects, the values referenced by the pair can still change. A generic algorithm cannot **deep-copy** arbitrary `A,B` without an additional contract.

## 31. Nested Records and Local Records in Java 17

To organize product types by usage scope, Java allows declaring **nested records** or **local records**:

~~~java
final class Geometry {
    record Point(int x, int y) {}

    static long squaredDistance(Point a, Point b) {
        long dx = (long) b.x() - a.x();
        long dy = (long) b.y() - a.y();
        return Math.addExact(
            Math.multiplyExact(dx, dx),
            Math.multiplyExact(dy, dy)
        );
    }
}
~~~

A nested record is **implicitly static**; it does not retain a reference to a `Geometry` instance.

Local record:

~~~java
static String formatLocation(int x, int y) {
    record Coordinate(int x, int y) {}

    Coordinate point = new Coordinate(x, y);
    return "(" + point.x() + ", " + point.y() + ")";
}
~~~

`Coordinate` exists only within the **method declaration scope**. This is useful when a computation needs a named intermediate structure that should not become public API.

### Be Careful Not to Hide Domain Models in Local Records

If `Coordinate` is used by multiple methods or has significant invariants, place it in an appropriate shared scope. If it only supports one short algorithm, a local record avoids bloating the API.

## 32. Java 17 Does Not Support Stable Record Patterns

In Java 17, components are read via accessors:

~~~java
Geometry.Point point = new Geometry.Point(4, 7);

int x = point.x();
int y = point.y();
~~~

And you can pattern-match **types** with `instanceof`:

~~~java
static String describe(Object candidate) {
    if (candidate instanceof Geometry.Point point) {
        return point.x() + ", " + point.y();
    }
    return "not a point";
}
~~~

However, **record deconstruction pattern** syntax such as:

~~~java
// Not stable Java 17 syntax:
// if (candidate instanceof Geometry.Point(int x, int y)) { ... }
~~~

is not in standard Java 17. Do not mix Java 21+ record-pattern / pattern-switch examples into code marked `javac --release 17`.

### Accessors Suffice for Reading Components

Most of learning product types—constructing records, projecting components, creating updated copies, passing into pure functions—**does not need special destructuring syntax**. Do not confuse nicer syntax in newer JDKs with changing the nature of product types.

## 33. Public APIs and Evolving Product Types Over Time

Suppose version one of an API:

~~~java
record CustomerSummary(String id, String displayName) {}
~~~

Later, a `loyaltyTier` field is added:

~~~java
record CustomerSummary(
    String id,
    String displayName,
    String loyaltyTier
) {}
~~~

A seemingly simple change can affect:

- Every call to `new CustomerSummary(id,name)`.
- JSON/database mappings assuming two fields.
- Places using `equals`/`hashCode` as keys/caches.
- Snapshot tests and result-comparison code.
- Consumers using reflection or published schemas.

**Changing the number of components of a product type changes the type's structure and can be a breaking API contract change**, not merely adding a property in an implementation.

### Design Approaches When Schemas Change

- Create factories/adapters for legacy inputs with clear default policies.
- Separate domain models from wire formats/schemas when lifecycles differ.
- Introduce a new record for a new API version if the change is incompatible.
- Add defaults only where **business meaning is genuinely valid**.
- Keep domain invariants in constructors/factories rather than scattering checks in controllers.

### Serialization Dependencies

JSON/ORM libraries vary by version in how they support Java records. Do not assume adding a component leaves every JSON reader/writer compatible. Write **contract tests at boundaries** with real mappers and legacy-version payloads.

## 34. Performance: Many Small Objects Do Not Automatically Mean "Slow"

Product types using records can allocate additional intermediate objects. For example:

~~~java
ProductLine line = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(2),
    new UnitPrice(10_000L)
);
~~~

Compared with three primitive variables:

~~~java
String sku = "SKU-7";
int quantity = 2;
long unitPriceCents = 10_000L;
~~~

the first approach allocates value objects syntactically. Yet actual runtime performance depends on:

- Whether the JVM/JIT inlines or eliminates non-escaping allocations.
- Workload size and call frequency.
- Boxing/unboxing and collection layouts.
- GC throughput, latency, retained memory, and cache locality.
- Business/I/O cost relative to record allocation cost.

There is no universal fixed rule like "records cost 20%" across all applications.

### When Products Deliver Benefits Outweighing Cost

- Fewer swapped-argument bugs.
- Centralized validation in one constructor.
- Readable test oracles.
- Safe immutable snapshots.
- Easier API reviews because component types express meaning.

### When to Measure Before Optimizing

In hot loops processing millions of points or telemetry samples, **object data representations** may warrant evaluation against primitive arrays, specialized structures, or alternative storage. Keep identical semantics and use JMH or profiling to measure throughput, allocation, heap, and GC under workload.

**The design goal is optimizing overall software quality**, not minimizing `new` counts regardless of correctness and maintainability.

## 35. Case Study: From Flat Data to an Order Line Model

A system initially receives the function:

~~~java
static long calculate(
    String sku,
    int quantity,
    long unitPriceCents,
    boolean hasDiscount,
    String currencyCode
) {
    // Business logic not yet clearly modeled.
    throw new UnsupportedOperationException("illustrative");
}
~~~

Issues:

1. `sku`, `quantity`, `unitPriceCents` form an **order line**, yet appear as three separate parameters.
2. `hasDiscount` does not express **which policy** or threshold applies.
3. `currencyCode` must accompany the unit price to avoid mixing currencies.
4. No invariants exist at the boundary.
5. Returning only `long` loses subtotal and discount breakdown details.

A better design could be:

~~~java
record DiscountPolicy(
    long thresholdMinorUnits,
    int percent
) {
    public DiscountPolicy {
        if (thresholdMinorUnits < 0L ||
            percent < 0 || percent > 100) {
            throw new IllegalArgumentException("invalid policy");
        }
    }
}

record PricedOrderLine(
    ProductLine source,
    PriceBreakdown breakdown
) {}
~~~

With a fixed currency established at the boundary, `ProductLine` identifies the line, `DiscountPolicy` describes the policy, and `PriceBreakdown` reports all three monetary values. If a real system supports multiple currencies, change `UnitPrice` or use `Money` with currency and scale rules rather than **keeping `long cents` and ignoring currency codes**.

### Product Types Do Not Solve Everything in Business Logic

A real transaction also involves inventory, customer-specific discounts, concurrency, transactions, and external I/O. Those concerns need **corresponding contracts and boundaries**. Product types merely clarify the data flowing through computations; they do not automatically provide atomic updates or idempotency.

### A Role-Based Pipeline

~~~text
RawOrderLine (strings from API)
       │ parse / normalize / validate
       ▼
ProductLine (valid domain value)
       │ price with DiscountPolicy
       ▼
PriceBreakdown (product of three values)
       │ combine source + breakdown
       ▼
PricedOrderLine (nested product)
       │ persist / publish (I/O boundary)
       ▼
Database / external system
~~~

Named types prevent **mixing raw data with validated data**, while pure functions can be tested without a live server.

## 36. Self-Contained Java 17 Program for Practice

This section contains complete declarations and a `main` method to verify the flow **multi-component product → computation → result product → immutable snapshot**. Save as `ProductTypeLab.java`; no external libraries or preview features are needed.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class ProductTypeLab {
    private ProductTypeLab() {}

    record Sku(String value) {
        Sku {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("invalid SKU");
            }
        }
    }

    record Quantity(int value) {
        Quantity {
            if (value <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }
        }
    }

    record UnitPrice(long cents) {
        UnitPrice {
            if (cents < 0L) {
                throw new IllegalArgumentException(
                    "unit price must be nonnegative"
                );
            }
        }
    }

    record ProductLine(
        Sku sku,
        Quantity quantity,
        UnitPrice unitPrice
    ) {
        ProductLine {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(quantity, "quantity");
            Objects.requireNonNull(unitPrice, "unitPrice");
        }
    }

    record PriceBreakdown(
        long subtotalCents,
        long discountCents,
        long payableCents
    ) {
        PriceBreakdown {
            if (subtotalCents < 0L ||
                discountCents < 0L ||
                payableCents < 0L ||
                discountCents > subtotalCents) {
                throw new IllegalArgumentException(
                    "invalid breakdown"
                );
            }
            if (payableCents !=
                Math.subtractExact(subtotalCents, discountCents)) {
                throw new IllegalArgumentException(
                    "inconsistent breakdown"
                );
            }
        }
    }

    record PricingReport(
        ProductLine source,
        PriceBreakdown breakdown,
        String rule
    ) {
        PricingReport {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(breakdown, "breakdown");
            Objects.requireNonNull(rule, "rule");
        }
    }

    record Basket(List<ProductLine> lines) {
        Basket {
            lines = List.copyOf(lines);
        }
    }

    static long subtotalCents(ProductLine line) {
        Objects.requireNonNull(line, "line");
        return Math.multiplyExact(
            (long) line.quantity().value(),
            line.unitPrice().cents()
        );
    }

    static PriceBreakdown price(ProductLine line) {
        long subtotal = subtotalCents(line);
        long discount = subtotal >= 100_000L
            ? subtotal / 10L
            : 0L;
        long payable = Math.subtractExact(subtotal, discount);
        return new PriceBreakdown(subtotal, discount, payable);
    }

    static PricingReport report(ProductLine line) {
        PriceBreakdown b = price(line);
        String rule = b.discountCents() > 0L
            ? "DISCOUNT_10_PERCENT"
            : "NO_DISCOUNT";
        return new PricingReport(line, b, rule);
    }

    static ProductLine withQuantity(
        ProductLine source,
        int quantity
    ) {
        Objects.requireNonNull(source, "source");
        return new ProductLine(
            source.sku(),
            new Quantity(quantity),
            source.unitPrice()
        );
    }

    static long sumPayableCents(
        List<PricingReport> reports
    ) {
        return reports.stream()
            .mapToLong(r -> r.breakdown().payableCents())
            .reduce(0L, Math::addExact);
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ProductLine a = new ProductLine(
            new Sku(" sku-a "),
            new Quantity(2),
            new UnitPrice(60_000L)
        );
        ProductLine b = new ProductLine(
            new Sku("SKU-B"),
            new Quantity(1),
            new UnitPrice(10_000L)
        );

        require(a.sku().value().equals("SKU-A"), "SKU normalized");

        PriceBreakdown amountsA = price(a);
        require(amountsA.subtotalCents() == 120_000L, "subtotal");
        require(amountsA.discountCents() == 12_000L, "discount");
        require(amountsA.payableCents() == 108_000L, "payable");

        List<ProductLine> source = new ArrayList<>();
        source.add(a);
        source.add(b);

        Basket basket = new Basket(source);
        source.add(
            new ProductLine(
                new Sku("SKU-C"),
                new Quantity(1),
                new UnitPrice(5_000L)
            )
        );

        require(basket.lines().size() == 2, "defensive copy");

        List<PricingReport> reports = basket.lines().stream()
            .map(ProductTypeLab::report)
            .toList();

        long total = sumPayableCents(reports);
        require(total == 118_000L, "total");

        ProductLine revised = withQuantity(a, 3);
        require(a.quantity().value() == 2, "old unchanged");
        require(revised.quantity().value() == 3, "new quantity");

        boolean rejectedInvalid = false;
        try {
            new Quantity(0);
        } catch (IllegalArgumentException expected) {
            rejectedInvalid = true;
        }
        require(rejectedInvalid, "invalid quantity rejected");

        boolean rejectedMutation = false;
        try {
            basket.lines().add(b);
        } catch (UnsupportedOperationException expected) {
            rejectedMutation = true;
        }
        require(rejectedMutation, "unmodifiable snapshot");

        System.out.println("firstSku = " + a.sku().value());
        System.out.println(
            "firstPayableCents = " + amountsA.payableCents()
        );
        System.out.println("totalPayableCents = " + total);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Run commands:

~~~bash
javac --release 17 ProductTypeLab.java
java ProductTypeLab
~~~

Expected output:

~~~text
firstSku = SKU-A
firstPayableCents = 108000
totalPayableCents = 118000
ALL CHECKS PASSED
~~~

### What the Program Verifies

1. A `ProductLine` actually holds SKU, quantity, and unit price.
2. `Sku`/`Quantity`/`UnitPrice` block invalid values per policy.
3. `PriceBreakdown` holds three amounts and the relational invariant among them.
4. Different `ProductLine` instances produce immutable `PricingReport` values.
5. `Basket` snapshots the list; mutating the source list does not alter the basket.
6. Updating quantity produces a new `ProductLine` without mutating the old value.
7. Per-line results and total amount match independent expected values.

### Distinguishing Illustration From Production Code

This is a small exercise on **product types**; it assumes monetary units are cents in a single currency, a 10% discount policy at the 100,000-cent threshold, and no side effects. Real e-commerce systems must handle currencies, taxes, stock reservation, per-customer discounts, authorization, persistence, refunds, and additional error observability policies.

**Compilation commands are provided for learners to run locally; authoring this lesson does not implicitly claim compiler execution or integration test runs.**

## 37. Testing Product Types: Shape, Invariants, and Computations

A named product type adds little value if its constructor permits invalid states or consuming functions ignore its contract. Write tests organized by **risk categories**.

### Group A — Components Are Preserved Accurately

~~~java
ProductLine line = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(3),
    new UnitPrice(12_500L)
);

if (!line.sku().value().equals("SKU-7") ||
    line.quantity().value() != 3 ||
    line.unitPrice().cents() != 12_500L) {
    throw new AssertionError("product components");
}
~~~

### Group B — Constructor Rejects Invalid Inputs

~~~java
boolean invalidQuantity = false;

try {
    new Quantity(-1);
} catch (IllegalArgumentException expected) {
    invalidQuantity = true;
}

if (!invalidQuantity) {
    throw new AssertionError("negative quantity accepted");
}
~~~

Other cases: blank/malformed SKU, negative unit price, `ProductLine` receiving null for any component, `PriceBreakdown` with discount exceeding subtotal.

### Group C — Value-Based Equality

~~~java
ProductLine one = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(3),
    new UnitPrice(12_500L)
);

ProductLine two = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(3),
    new UnitPrice(12_500L)
);

if (!one.equals(two) ||
    one.hashCode() != two.hashCode()) {
    throw new AssertionError("value semantics");
}
~~~

Testing `hashCode` alongside `equals` is critical if the product is used as a key. It is **not** required that two unequal values have different `hashCode`s: hash collisions remain valid.

### Group D — Multi-Component Results Satisfy Relationships

~~~java
PriceBreakdown breakdown = price(one);

if (breakdown.subtotalCents() != 37_500L ||
    breakdown.discountCents() != 0L ||
    breakdown.payableCents() != 37_500L) {
    throw new AssertionError("pricing output");
}
~~~

Tests should include **threshold boundaries** at 99,999, 100,000, and 100,001 cents per policy; when subtotal is too large, overflow must be caught explicitly without wraparound.

## 38. Property Tests: Laws of Products and the Domain

Beyond example-based tests, we can state **properties** holding for all valid values in the defined domain.

### Law 1 — Construct Then Project Components

For a simple record:

\[
\pi_1(pair(a,b))=a,\quad
\pi_2(pair(a,b))=b.
\]

In Java:

~~~java
Pair<Integer, String> pair = new Pair<>(7, "A");

if (pair.first() != 7 ||
    !pair.second().equals("A")) {
    throw new AssertionError("projections");
}
~~~

For constructors with **normalization**, the law must be adjusted. `new Sku(" sku-a ").value()` equals `"SKU-A"`, not the raw input string: that is an **intentional transformation**, not a projection bug.

### Law 2 — Reconstructing From Components Preserves Value

For a valid product:

~~~java
ProductLine sameValue = new ProductLine(
    line.sku(),
    line.quantity(),
    line.unitPrice()
);

if (!sameValue.equals(line)) {
    throw new AssertionError("round trip");
}
~~~

This law relies on record **value semantics** and immutable components. Do not assume it holds automatically for array components or mutable objects with non-standard equality.

### Law 3 — Updating One Component Preserves Others

With `withQuantity(line, next)`:

\[
sku(after)=sku(before),
\]

\[
unitPrice(after)=unitPrice(before),
\]

\[
quantity(after)=next.
\]

Within the domain `next>0`, also test that `before` remains unchanged.

### Law 4 — Monetary Amounts Satisfy Internal Relations

For a valid `PriceBreakdown`:

\[
payable=subtotal-discount,
\]

\[
0\le discount\le subtotal.
\]

If computing in `long`, use checked arithmetic and state a **no-overflow** precondition when generating random inputs.

### Law 5 — Snapshot Prevents Source Mutation

~~~java
List<ProductLine> source = new java.util.ArrayList<>();
source.add(line);

Basket basket = new Basket(source);
source.clear();

if (basket.lines().size() != 1) {
    throw new AssertionError("source alias leaked");
}
~~~

This is an essential property for products holding collections. `List.copyOf` only guarantees an outer collection snapshot; to verify **deep immutability**, inspect the element types.

### Do Not Only Compare Two Implementations Against Each Other

If two pricing functions share the same discount bug, checking `f(x)==g(x)` will still pass. Always use **independent expected values derived from policy**, such as line `2 × 60,000` having subtotal `120,000`, discount `12,000`, and payable `108,000`.

## 39. Decision Matrix: Record, Pair, Array, or Class?

| Need | Approach to Consider | Reason |
| --- | --- | --- |
| Business value with several fields | `record DomainType(...)` | Type/field names, equality, validation |
| Meaningful multi-component result | `record ResultDetails(...)` | Avoids index errors and casting |
| Two temporary values in a generic algorithm | `Pair<A,B>` | No need to invent fake domain names |
| Pairing map key/value data | `Map.Entry<K,V>` if genuinely a map entry | Fits map structure context |
| Distinguishing alternative states | `sealed interface`/enum | Needs a sum type, not a product with flags/nulls |
| Collection of multiple records | `List<DomainRecord>` | Each element is a typed product |
| Multi-dimensional key | `record CompositeKey(...)` | Stable value-based equality/hashCode |
| Mutable structure with identity/lifecycle | `class` with encapsulation | Records do not replace every entity |
| Structure holding mutable arrays/buffers | Record with defensive copy or dedicated class | Preserves clear ownership |
| Extremely hot optimized data path | Primitives/specialized representation after measurement | Can reduce allocation at the cost of clarity |
| API receiving fields that always travel together | Meaningful input record | Avoids parameter clumps |
| Algorithm needing just 2 temporary numbers | Two local variables | Avoids meaningless object creation |

### A Short Selection Process

1. Ask **what concept this value represents** in the domain.
2. Ask **whether the components coexist or are mutually exclusive**.
3. If coexisting, list **fields, types, and invariants**.
4. Check whether any subgroup has a distinct name and invariants worth nesting.
5. Decide **public API** vs. local type to choose naming and compatibility rules.
6. Guard against nulls, mutable components, and invariants.
7. Write value/error tests before optimizing.

**A good product type has a name matching domain truth, not merely a bundle of variables to reduce parameter counts.**

## 40. Common Conceptual and Design Mistakes

| Misconception | Consequence | Fix |
| --- | --- | --- |
| "Product type means numeric multiplication." | Misunderstands `A×B` | View it as the set of value pairs |
| "A product is one of multiple choices." | Confuses product with sum | Product has **both**; sum picks **one variant** |
| "Whenever there are two fields, use Pair." | Ambiguous domain APIs | Use a named record when semantically meaningful |
| "Pair is always an anti-pattern." | Fake classes for generic algorithms | Use Pair when two values are genuinely positional |
| "Records are automatically deeply immutable." | Mutable components mutated via aliases | Defensive copies / immutable elements |
| "`final` on a field makes an array immutable." | Array elements can still be mutated | Clone / clear ownership |
| "`List.copyOf` deep-copies every element." | Mutable elements still change | Freeze/copy elements |
| "An unmodifiable view is a snapshot." | Mutating source still changes the view | Snapshot per contract when needed |
| "Record equals compares arrays by content." | Two equal-byte payloads are not `equals` | Custom `equals`/`hashCode` or value wrapper |
| "Every product with a constructor is valid." | Blank SKU, negative quantity | Invariants in constructor/factory |
| "The name `Validated` suffices to stop bugs." | Invalid states can still be built | Enforce with logic and tests |
| "Two individually valid fields imply a valid pair." | `TimeWindow` start after end | Check cross-field relationships |
| "No invalid states because booleans are used." | Product creates unwanted combinations | Sum type/enum when mutually exclusive |
| "Every record is an entity." | Wrong equality for business identity | Distinguish value objects from entities |
| "Every entity must be a record." | Ignores lifecycle/identity/state | Choose class/value based on domain |
| "Swapping two fields of the same type is harmless." | City and postal code get swapped | Named types, factories, value objects |
| "Isomorphism `A×B ≅ B×A` means Java swaps automatically." | Type/schema/unit mismatches | Explicit conversion and tests |
| "`Money(USD,100)` is equivalent to `Money(JPY,100)`." | Mixed units | Check currency and scale |
| "`long cents` suffices for every currency." | Wrong currency unit assumptions | `Money` with currency and policy |
| "Product automatically prevents overflow." | Wrong monetary totals | `Math.*Exact` and error policy |
| "Using multiple nullable fields expresses status." | Many nonsensical combinations | Sealed sum type |
| "Changing quantity should mutate the old record." | Breaks value semantics | Return a new record instance |
| "Adding a field to a public record is always backward-compatible." | Old callers/schemas break | Versioning and contract tests |
| "Nested records hold an outer instance." | Misunderstands lifetime | Nested records are implicitly static |
| "Java 17 has stable record patterns." | Examples fail to compile | Use accessors + `instanceof` type patterns |
| "Many value objects are guaranteed to be slow." | Premature optimization without data | Measure workload, consider bug prevention |
| "Pure functions cannot throw exceptions." | Misunderstands contracts | Pure functions can still have deterministic errors |
| "Testing only the happy path suffices." | Misses null, overflow, equality, aliasing | Test boundary values and invariants |

**Evaluate designs by verifiable conditions:** which values can be constructed, which states are blocked, who can mutate components, and whether transformations uphold contracts.

## 41. Hands-On Exercises

All exercises target **Java 17**. For each exercise, explicitly state **type shapes, valid values, construction/projection, invariants, failure tests, and expected outputs**. Use `record` or `sealed interface` where appropriate; do not add external libraries solely for `Pair`.

### Exercise 1 — Enumerating Values of a Product

Given `Size = {S,M,L}` and `Color = {RED,BLUE}`, list all pairs in `Size×Color` and count them using `|A×B|`. Use Java enums and `record Variant(Size size,Color color)` to build the list of six combinations.

**Self-check:** there are strictly `3×2=6` distinct values if the two enums have no extra constraints.

### Exercise 2 — Constructing and Projecting a Point

Write `record Point(int x,int y)`, construct two points, and read `x()`/`y()`. Compute squared distance using `long` and checked arithmetic. Test `Point(0,0)` to `Point(3,4)` yielding `25`. Distinguish this from Euclidean distance `5`.

### Exercise 3 — Product or Sum?

Classify these scenarios:

1. An address with street and city.
2. A parse result: success or failure.
3. A payment card with number and expiry.
4. A task that is `Pending`, `Succeeded`, or `Failed`.
5. An invoice with multiple lines and a total amount.

For each case, sketch an appropriate product, sum, or **sum of products**. Explain via the question "coexisting or mutually exclusive?"

### Exercise 4 — Replacing Pair With a Domain Type

An API returns `Pair<String,Integer>` with `first=sku`, `second=quantity`. Create `record StockCount(Sku sku,Quantity quantity)`, update the function and unit tests. Compare the clarity of the two signatures.

### Exercise 5 — Parameter Clumps

A function takes recipient name, street, city, postal code, country. Design `PostalAddress` and `Recipient`, refactor the signature and call sites. Try swapping city/postal code while both are still `String`; propose a factory or additional value types if stronger swap protection is needed.

### Exercise 6 — Constructors Enforcing Invariants

Write `record Quantity(int value)` and `record UnitPrice(long cents)`. Reject quantity `<=0` and negative prices. Test boundaries `1`, `0`, `-1`, `Long.MAX_VALUE`. Why might unit price `0` be valid under some policies while quantity `0` is invalid here?

### Exercise 7 — Product With Relational Invariant

Write `record TimeWindow(Instant start,Instant end)` accepting only `start.isBefore(end)`. Test start before end, equal, and after end. Distinguish valid components from a valid pair.

### Exercise 8 — Raw Data vs. Verified Data

Design `RawOrderLine(String sku,String quantityText,String priceText)` and `ProductLine(Sku,Quantity,UnitPrice)`. Write a parse/validate pipeline. Clearly report `NOT_INTEGER`, `NOT_POSITIVE`, and `INVALID_SKU`; do not construct a `ProductLine` with null placeholders to represent errors.

### Exercise 9 — Returning Three Named Results

Compute subtotal, discount, and payable for a `ProductLine` under a 10% policy at a 100,000-cent threshold. Return `PriceBreakdown` instead of `long[]`. With quantity `2` and unit price `60,000`, expected: `120,000`, `12,000`, `108,000`.

### Exercise 10 — Blocking Contradictory Results

In `PriceBreakdown`, reject `discount > subtotal`, negative numbers, and `payable != subtotal-discount`. Write one passing constructor test and at least three failing constructor tests.

### Exercise 11 — Overflow Is a Computation Error, Not a Product-Construction Error

Given `Quantity(2)` and `UnitPrice(Long.MAX_VALUE)`, the components remain valid per domain policy, yet multiplication overflows. Distinguish errors caused by **arithmetic representation limits** from negative-quantity errors. Why should multiplication not wrap around and return a negative number as a valid price?

### Exercise 12 — Money and Currency Units

Design `Money(Currency,long minorUnits)` and write `addMoney` that only adds matching currencies using `Math.addExact`. Test USD + USD and USD + JPY. Discuss why `minorUnits` does not always represent two decimal places across all currencies.

### Exercise 13 — Nested Products

Write `ShippingLabel(String recipient,PostalAddress address)` and a flat five-field record version. Create a pros/cons table covering reuse, validation, JSON schema, and accessor count at call sites. Do not claim nesting is always better.

### Exercise 14 — A×B and B×A

Write `Pair<A,B>` and the function:

~~~java
static <A, B> Pair<B, A> swap(Pair<A, B> input) {
    return new Pair<>(input.second(), input.first());
}
~~~

Verify `swap(swap(pair)).equals(pair)` with stable components. Explain why swapping data does not mean two fields of the same type but different business meanings can be arbitrarily swapped.

### Exercise 15 — Structural Associativity

Construct `Pair<Pair<String,Integer>,Boolean>` and convert it to `Pair<String,Pair<Integer,Boolean>>` losslessly. Write the inverse function and test round-trip equality. Point out why the two nested types are not automatically assignable in Java.

### Exercise 16 — Unit Type

Create `enum Unit { INSTANCE }` and `record ActionResult(String actionId,Unit done)`. Explain why `Unit` has **strictly one value**, unlike an empty type with zero values; compare with Java's `void` return type.

### Exercise 17 — Product of Two Booleans

List the four states of `ShippingFlags(boolean shipped,boolean cancelled)`. If the system forbids both `shipped` and `cancelled` being true, propose a three-state enum or sealed type. When are two booleans **genuinely independent** such that a product is a good choice?

### Exercise 18 — Currying vs. Product Input

Write three forms of addition: `BiFunction<Integer,Integer,Integer>`, `Function<IntPair,Integer>`, and `Function<Integer,Function<Integer,Integer>>`. Using input `(10,5)`, verify all three return `15`. State when partial application is useful to create `addTen`.

### Exercise 19 — Updating One Field Immutably

Write `withQuantity(ProductLine,int)`. Starting from quantity `2`, produce a copy with quantity `3`, confirming both coexist independently and SKU/unit price stay unchanged. Call with quantity `0` to verify the invariant.

### Exercise 20 — Defensive Copy of a List

Create `record Basket(List<ProductLine> lines)` with compact constructor `lines=List.copyOf(lines)`. Have the caller retain the source `ArrayList` and mutate it after creating `Basket`. Verify `Basket` does not change; attempt `basket.lines().add(...)` and confirm it is rejected.

### Exercise 21 — Arrays and Equality

Write `record BinaryPayload(byte[] bytes)` cloning in both constructor and accessor, and defining content-based `equals`/`hashCode` via `Arrays.equals`/`Arrays.hashCode`. Create two arrays with identical contents but distinct identities; verify the payloads are equal and mutating the source array has no effect.

### Exercise 22 — Composite Key for Inventory

Create `record InventoryKey(WarehouseId warehouse,Sku sku)` with two immutable components. Use it as a `HashMap` key and verify two instances with the same warehouse+sku resolve the same entry. Explain why mutable components whose hashes change break map assumptions.

### Exercise 23 — Java 17 and Record Scoping

Write a nested record `Geometry.Point` and a local record `Coordinate` inside a method. Use `instanceof Point point` to read accessors. Explain why `instanceof Point(int x,int y)` is not stable Java 17 syntax.

### Exercise 24 — Reviewing a Multi-State Domain Model

An API returns:

~~~java
record Response(
    boolean success,
    String value,
    String errorCode,
    String errorMessage
) {}
~~~

Point out the invalid combinations that can be constructed; refactor into a sum type `Success(ResultPayload) | Failure(ErrorDetails)` where each variant holds its own product type. Write at least three tests proving the new API prevents callers from creating "success with an errorCode" through normal construction.

### Exercise 25 — Controlled Performance Experiment

Build two implementations processing one million small lines:

1. Named product records and pure functions.
2. Primitives or specialized arrays.

Keep identical output values and overflow policies, measure allocation/throughput with a proper benchmark—do not draw conclusions from a single un-warmed `System.nanoTime()` run. List trade-offs in clarity and prevented bugs.

### Exercise 26 — Writing a Design Proposal

Choose a use case of your own (address, order, coordinates, analysis result, or configuration). Write a short document covering:

- Which components **coexist**?
- What is the type of each component?
- Which combinations are invalid?
- Are there **mutually exclusive** states requiring a sum type?
- Flat or nested product? Why?
- Are there mutable components and aliases needing protection?
- Which pure calculations or multi-value returns are needed?
- Which tests prove constructor invariants, equality, conversions, and error boundaries?

## 42. Checklist Before Exposing a Product Type in an API

1. **What domain concept does the value represent?** Is there a clearer name than `Pair`?
2. **Do the fields coexist simultaneously?** Or are they mutually exclusive variants?
3. **Have product and sum been clearly distinguished?** Avoid multiple flags/nulls for alternative states.
4. **Do value combinations create nonsensical states?** Can they be constrained via constructors or sum types?
5. **Does each component have the right type?** Identifiers, quantities, money, timestamps, units?
6. **Can same-typed parameters be swapped easily?** Are value objects or factories needed?
7. **Which fields form a named subgroup with its own invariants?**
8. **Is a flat or nested record clearer?** Have you avoided excessive nesting?
9. **Does the constructor block null, blank strings, negative numbers, and relational violations?**
10. **Are individually valid components checked when combined as a pair?**
11. **Does a type named `Validated` actually enforce invariants?**
12. **Is unverified external data separated from domain values?**
13. **Do parse/validation errors have a dedicated channel rather than inserting placeholders into products?**
14. **Do monetary amounts have appropriate currency, scale, and rounding policies?**
15. **Do computations check for overflow when the contract requires it?**
16. **When returning multiple values, are named records used instead of `Object[]`?**
17. **Does the product contain lists/maps/arrays/mutable elements?**
18. **Are inputs/outputs defensively copied at boundaries where needed?**
19. **Is `List.copyOf` mistakenly assumed to perform deep copying?**
20. **Do array components need content-based `equals`/`hashCode`?**
21. **If used as a map key, do all components have stable `equals`/`hashCode`?**
22. **Have value objects been distinguished from entities with identity/lifecycle?**
23. **Do updates return new values while keeping old snapshots intact?**
24. **Are immutable subcomponents safely shared instead of needlessly copied?**
25. **Are functions taking products easy to reason about and test?**
26. **Are you creating an "everything bag" product lacking cohesive responsibility?**
27. **Is generic `Pair` genuinely more appropriate than a domain record?**
28. **Do local/nested types have an appropriate visibility scope?**
29. **Is code strictly Java 17 without newer JDK record patterns?**
30. **Do component changes impact public constructors, schemas, and consumers?**
31. **Do unit tests cover values, invalid inputs, equality, overflow, and aliasing?**
32. **Are there independent expected values instead of comparing two potentially buggy implementations?**
33. **Is the pure core separated from I/O and shared mutable state?**
34. **Has performance been measured on realistic workloads if object allocation is a constraint?**
35. **Can maintainers read the type signature and immediately understand which components travel together?**

## 43. Key Takeaways

**A product type (`A×B`) is a value combining multiple coexisting components.** It is not "one of several options"—that is the role of a **sum type**. In Java 17, `record` is a natural way to express a product with named components, constructor, accessors, and value-based equality.

**Type names and business invariants give product types real design value.** `Pair<String,Long>` expresses the shape of a pair, whereas `Money(currency,minorUnits)` or `ProductLine(sku,quantity,unitPrice)` expresses **meaning**. Constraints such as positive quantity, non-negative price, `start < end`, or `payable = subtotal − discount` are not guaranteed by record syntax alone: they require constructors/factories and tests.

**Product types are the input/output material of pure functions.** They group related parameters, return multiple named results, yield new versions on updates, and compose computations without mutating old data. To keep values stable when shared, you must understand **shallow immutability of records, aliasing, defensive copying, and mutable elements**.

In **FUNCTIONAL_PROGRAMMING**, what matters is not memorizing mathematical structure names, but knowing how to **model coexisting data into typed, meaningful values with invariants**, and using those values to build clear, testable, reusable transformations. Knowing how to distinguish products from sums—and choosing between domain types, generic `Pair`, or simpler representations—reduces state bugs, swapped-argument errors, and hidden side effects in real software.
