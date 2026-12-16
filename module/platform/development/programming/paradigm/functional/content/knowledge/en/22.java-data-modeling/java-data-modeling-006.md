# Representing Pairs, Multiple Components, and Intermediate Results with Named Types

In functional programming, we often advise that a function **accept explicit inputs and return explicit outputs**, rather than secretly mutating variables outside its scope. Yet a computation's result is rarely a single number. Validating an order line may yield **a normalized SKU, quantity, and unit price**; a pricing calculation may return **subtotal, discount, and total payable**; a string parser may return **a value and error details**. Java lets us express these results as **named types**, especially via `record`.

Many programs reach for makeshift options: returning `Object[]`, `Map<String, Object>`, a `Pair<A, B>` with `first`/`second`, or writing results into a passed-in mutable object. While occasionally handy in narrow scopes, once data flows across functions, **naming and typing each component** becomes decisive for readability, verification, and maintenance.

This lesson belongs to the **Java Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will learn how to design **product types** using records or immutable classes, distinguish them from **sum types** built with sealed interfaces, model intermediate results across transformation steps, manage errors, and avoid abusing generic tuples. The topic connects directly to **pure functions**, **immutable data**, **function composition**, `Option`/`Result` types, and side-effect boundaries.

Code snippets target **Java 17** or later. Each block is an example for its stated context; when assembling into a project, organize classes, imports, and visibility accordingly. Features from newer Java versions are noted explicitly so they are not confused with Java 17.

After this lesson, you will be able to:

- Explain why `Pair<...>`, positional tuples, or `Object[]` are usually less expressive than a named business type.
- Use `record` to return two or more components in a type-safe manner.
- Place validity constraints in constructors and understand `record` immutability limits.
- Design intermediate types for `map`, `filter`, and `reduce` pipelines without exposing mutable state.
- Distinguish **a product of components** (*product type*) from **a choice among cases** (*sum type*).
- Represent success and failure with explicit types rather than `null` or array positions as implicit signals.
- Evaluate trade-offs among type count, abstraction level, performance, and model clarity.

## 1. Why Is Returning Multiple Values a Design Problem?

Suppose a pricing function needs to return three quantities:

\[
\operatorname{calculate}(\text{items})
\longrightarrow
(\text{subtotal},\text{discount},\text{total})
\]

If only `long` is returned:

~~~java
long calculateTotalCents(/* inputs */) {
    // Returns only the total, losing subtotal and discount details.
    return 120_000L;
}
~~~

This suffices when **one** number is needed. If the UI must display all three figures, someone might switch to an array:

~~~java
long[] calculateAmounts() {
    return new long[] {150_000L, 30_000L, 120_000L};
}

void showAmounts() {
    long[] result = calculateAmounts();
    System.out.println(result[0]); // What is 0?
    System.out.println(result[1]); // What is 1?
    System.out.println(result[2]); // What is 2?
}
~~~

Readers must memorize the convention "0 is subtotal, 1 is discount, 2 is total." Swapping two elements still **compiles**, silently breaking business output.

Instead of an unnamed array, we can design a named type:

~~~java
record PriceBreakdown(
    long subtotalCents,
    long discountCents,
    long totalCents
) {}

PriceBreakdown amounts = new PriceBreakdown(
    150_000L, 30_000L, 120_000L
);

System.out.println(amounts.subtotalCents()); // 150000
System.out.println(amounts.discountCents()); // 30000
System.out.println(amounts.totalCents());    // 120000
~~~

All three values remain, now with **field names** and **a shared business concept**. The name `PriceBreakdown` says "these three numbers belong together," while `subtotalCents()` and `totalCents()` reduce positional mix-ups at call sites.

### Ask the Right Questions Before Creating a Type

Do not merely ask "how many values does the function return?" Ask:

1. Do the values form **a single meaningful concept together**?
2. Are component names needed to prevent positional confusion?
3. Are there **business invariants** that must hold across the components?
4. Is this result used **within one function**, across a pipeline, or across modules?
5. Is there a **failure-to-produce** case that must be modeled separately?

From those answers, choose a `record`, an immutable class, a success/failure result type, or a narrowly scoped temporary structure.

## 2. Positional Pairs: When Is `Pair` Helpful, and When Is It Ambiguous?

In math and many functional languages, a pair is written `(A, B)`. In Java, you can define a generic record:

~~~java
record Pair<A, B>(A first, B second) {}

Pair<String, Integer> entry = new Pair<>("lesson-42", 6);

System.out.println(entry.first());  // lesson-42
System.out.println(entry.second()); // 6
~~~

`Pair<A, B>` works well when saying **"there are two results and order is part of the contract."** For example, an internal algorithm pairing consecutive elements or `zip`ping two sequences naturally relies on position.

Now consider:

~~~java
Pair<Long, Long> price = new Pair<>(120_000L, 15_000L);
~~~

Both components are `Long`. Is `first` pre-discount price, post-discount price, or tax? Is `second` discount, shipping fee, or balance? Generic types enforce **component count and types**, not **business semantics**.

A specifically named type is much clearer:

~~~java
record DiscountedPrice(
    long originalCents,
    long discountCents
) {}

DiscountedPrice result = new DiscountedPrice(
    120_000L, 15_000L
);
~~~

**Rule of thumb:** `Pair` suits well-explained **positional algorithms**; named types suit cases where two components play **distinct domain roles**, especially when they share the same primitive or wrapper type.

### Java Has No General-Purpose `Pair` in `java.util`

Java SE does not provide `java.util.Pair` as a standard general pair type. Some libraries or frameworks define their own `Pair`; that does not mean they share identical contracts.

`Map.Entry<K, V>` can act as a pair in a **key–value** context:

~~~java
import java.util.Map;

Map.Entry<String, Integer> counted =
    Map.entry("chapter", 3);

System.out.println(counted.getKey());   // chapter
System.out.println(counted.getValue()); // 3
~~~

However, `Map.Entry` specifically expresses a **key–value relationship**. Do not use `Map.Entry<Long, Long>` to represent "subtotal and discount" just because it already has two slots. Moreover, `Map.entry` rejects `null` keys or values—its own contract to remember.

## 3. `record`: A Named, Concise Type with Clear Components

`record` is Java syntax for declaring a **record class** with fixed *components*. In Java 17, records are a standard language feature.

~~~java
public record Coordinate(
    double latitude,
    double longitude
) {}
~~~

`new Coordinate(10.8, 106.7)` constructs an object with two components. Java provides accessors:

~~~java
Coordinate point = new Coordinate(10.8, 106.7);

System.out.println(point.latitude());  // 10.8
System.out.println(point.longitude()); // 106.7
~~~

Record accessors share **the same name as components**, e.g., `latitude()`, rather than `getLatitude()` by default. Java also generates a canonical constructor (unless declared explicitly), plus `equals`, `hashCode`, and `toString` aligned with component state.

A concise named record works immediately inside examples:

~~~java
record ParsedAge(int years, boolean verified) {}

ParsedAge age = new ParsedAge(24, true);
System.out.println(age); // Record description showing component names.
~~~

### Records Are Named Data Types, Not Anonymous Tuples

Two records with identical component types **are not interchangeable types**:

~~~java
record ScreenPoint(int x, int y) {}
record GridCell(int row, int column) {}

ScreenPoint p = new ScreenPoint(2, 3);
GridCell cell = new GridCell(2, 3);

// Does not compile: no implicit conversion between the two types.
// ScreenPoint wrong = cell;
~~~

This is a design asset: `x/y` and `row/column` may both be `int`, yet represent **two distinct concepts**. Java prevents mixing them up merely because their surface shapes match.

### Records Are Not Object Literals from Other Languages

`new Coordinate(...)` is still a constructor call of **a Java class with its own identity**, and parameter order still matters. Records **do not turn Java into a language with anonymous tuples or named arguments**. Component names aid reading, validation, and usage; they do not make record instantiation support named arguments automatically.

If two parameters share a type and are easy to transpose, consider named factories or more expressive wrapper types.

## 4. Returning Multiple Components Without Output Parameters

In an imperative style, a method might accept a mutable object to populate results:

~~~java
class MutableStats {
    long total;
    int count;
}

static void calculateInto(
    int[] data,
    MutableStats output
) {
    long total = 0;
    for (int n : data) total += n;
    output.total = total;
    output.count = data.length;
}
~~~

Callers must pre-allocate `MutableStats` and remember the method **mutates it**. Results do not appear in the return type, obscuring data flow.

With a named type:

~~~java
record CountAndTotal(int count, long total) {}

static CountAndTotal summarize(int[] data) {
    long total = 0L;
    for (int number : data) {
        total = Math.addExact(total, number);
    }
    return new CountAndTotal(data.length, total);
}

CountAndTotal stats = summarize(new int[] {2, 4, 6});
System.out.println(stats.count()); // 3
System.out.println(stats.total()); // 12
~~~

`summarize` returns **a structured value** instead of mutating a caller-supplied object. The variable `total` changes **locally** inside the method; provided the input is not mutated externally during computation and addition does not overflow, behavior is determined purely by inputs.

Do not interpret "pure function" as "no `for` keyword or `=` assignment inside the body." **Local mutation unobservable from outside** can be a perfectly sound pure-algorithm implementation.

### Why Not Return a `String` or JSON?

~~~java
// Hard to check at compile time:
String summary = "3|12";
~~~

Strings or JSON belong at **network/file serialization boundaries**, not as the default internal return type. `CountAndTotal` lets the compiler verify names and types, whereas string payloads require parsers, formatting conventions, and error handling.

## 5. Constructors Protect Product-Type Invariants

A record is not merely an arbitrary container. It can enforce **which states are allowed to exist**. For instance, a discount cannot be negative or exceed the subtotal:

~~~java
public record PriceBreakdown(
    long subtotalCents,
    long discountCents,
    long totalCents
) {
    public PriceBreakdown {
        if (subtotalCents < 0L) {
            throw new IllegalArgumentException(
                "subtotal cannot be negative"
            );
        }
        if (discountCents < 0L ||
            discountCents > subtotalCents) {
            throw new IllegalArgumentException(
                "discount must be within subtotal"
            );
        }

        long expected = Math.subtractExact(
            subtotalCents,
            discountCents
        );

        if (totalCents != expected) {
            throw new IllegalArgumentException(
                "total must equal subtotal - discount"
            );
        }
    }
}
~~~

This is a **compact canonical constructor**. No parameter list is written in the constructor signature; Java uses the record's component list. You can **validate** or **normalize** parameters before component fields are assigned automatically.

~~~java
PriceBreakdown correct =
    new PriceBreakdown(100_000L, 20_000L, 80_000L);

// Throws IllegalArgumentException:
// new PriceBreakdown(100_000L, 20_000L, 90_000L);
~~~

Thus, functions accepting `PriceBreakdown` can rely on invariants **as long as all instances go through valid construction paths and hold no mutable components altering meaning**.

### Creating Named Factories to Avoid Same-Type Argument Mix-Ups

~~~java
record DiscountedTotal(long subtotal, long discount, long total) {
    DiscountedTotal {
        if (subtotal < 0 || discount < 0 || discount > subtotal) {
            throw new IllegalArgumentException("invalid amount");
        }
        if (total != subtotal - discount) {
            throw new IllegalArgumentException("invalid total");
        }
    }

    static DiscountedTotal from(long subtotal, long discount) {
        return new DiscountedTotal(
            subtotal,
            discount,
            Math.subtractExact(subtotal, discount)
        );
    }
}

DiscountedTotal value =
    DiscountedTotal.from(100_000L, 20_000L);
~~~

The `from` factory takes **two independent inputs** and computes the third component itself. It lowers the risk of passing three numbers out of order or miscomputing `total` at call sites.

For large monetary amounts, standardize units (e.g., **cents**) and use `Math.addExact`/`Math.subtractExact` or suitable numeric types. Using a record does not prevent arithmetic overflow before construction.

## 6. Record Immutability Is Shallow: Watch Lists, Arrays, and Nested Objects

Record component fields are `private final`, which only prevents **reassigning the component reference**. If the reference points to a mutable object, its internal state **can still change**:

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeTags(List<String> tags) {}

List<String> original = new ArrayList<>();
original.add("java");

UnsafeTags tags = new UnsafeTags(original);
original.add("functional");

System.out.println(tags.tags());
// [java, functional]: the record was affected indirectly.
~~~

Records do not provide automatic **deep immutability**. To protect a list component:

~~~java
import java.util.List;
import java.util.Objects;

record TagGroup(List<String> tags) {
    TagGroup {
        Objects.requireNonNull(tags, "tags");
        tags = List.copyOf(tags);
    }
}

List<String> originalTags =
    new java.util.ArrayList<>(List.of("java"));

TagGroup group = new TagGroup(originalTags);
originalTags.add("streams");

System.out.println(group.tags()); // [java]
~~~

`List.copyOf` returns a list blocking modification via `List` mutation methods; it also **rejects `null` elements**. For lists that are already unmodifiable, Java may reuse the instance instead of allocating a copy. When inner element mutation must be prevented, **copying the list alone is insufficient** if each element is a mutable object.

### Arrays Require Defense in Both Constructor and Accessor

~~~java
import java.util.Arrays;

record Samples(int[] values) {
    Samples {
        values = values.clone();
    }

    @Override
    public int[] values() {
        return values.clone();
    }

    @Override
    public String toString() {
        return "Samples" + Arrays.toString(values);
    }
}
~~~

Cloning only on construction while letting `values()` return the internal array directly allows callers to mutate internal data. **Two-way protection** is required when public APIs must preserve immutability.

However, records with array components have an even deeper issue: generated `equals`/`hashCode` use **reference comparison** on array components rather than element-wise `Arrays.equals`. If array-content equality is an important type invariant, implement consistent `equals`/`hashCode` explicitly or choose a different data structure. Avoid assuming "record + array" has **deep value semantics**.

## 7. Records Are Not Completely Identity-Less "Value Objects"

Two records with identical components are typically **value-equal via `equals`**:

~~~java
record Size(int width, int height) {}

Size a = new Size(8, 5);
Size b = new Size(8, 5);

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false for separately constructed instances.
~~~

`equals` and `hashCode` are generated from components. Still, a record remains **a Java class**, instantiated as standard objects; it is **not a primitive** and lacks identity-free guarantees found in specialized value types of other language models.

Do not use `==` to compare record contents, nor rely on runtime caching, inlining, or allocation optimizations as a business contract.

### Do Not Include Unintended Mutable State in Equality

~~~java
record Membership(
    String memberId,
    java.util.List<String> roles
) {}
~~~

If a caller retains a mutable `List` and modifies `roles` after using the record as a `HashMap` key, `hashCode` changes with list contents, breaking hash-collection stability assumptions.

Designing immutable inputs and copying at boundaries makes using records in `Set`/`Map` safer. Conversely, for entities with **their own identity and lifecycle** (such as a JPA entity with an ID and mutable state), an explicit class/entity often fits better than a value-semantic record.

## 8. Name Multiple Components by Domain Role, Not Position

Compare three ways of returning parsed line-item results:

~~~java
// 1. Positional convention: hard to understand without separate docs.
Object[] raw = {"SKU-7", 3, 12_000L};

// 2. Nested pairs: preserves types, yet hard to read when nested.
Pair<String, Pair<Integer, Long>> nested =
    new Pair<>("SKU-7", new Pair<>(3, 12_000L));

// 3. Named type: expresses each component's role.
record AcceptedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {}

AcceptedLine line =
    new AcceptedLine("SKU-7", 3, 12_000L);
~~~

In option 1, readers must cast from `Object` and remember indices. In option 2, generics preserve types, yet `nested.second().second()` obscures the meaning "unit price." In option 3, `line.unitPriceCents()` directly states the concept.

### The More Components, the More Names Matter

A result with four or five components is not necessarily "too big." The question is **whether they belong to the same concept**. For example, a statistical summary:

~~~java
import java.util.OptionalDouble;

record NumericSummary(
    long count,
    long total,
    int minimum,
    int maximum,
    OptionalDouble average
) {}
~~~

These fields form **one statistical report**, so grouping them makes sense. Conversely, do not pack statistics, a database connection, logger, retry callback, and UI config into one record merely because they happen to be used near each other.

A well-named type carries **one cohesive data responsibility**. Naming is not cosmetic; it prevents misinterpretation as data passes across modules.

## 9. Intermediate Types: Naming Each Stage of a Pipeline

Let us build a pricing pipeline for an order line. External input may be invalid, validated data can be priced, and priced data can be passed to display.

~~~text
RawLine (raw input strings)
          │
          ▼
  parse and validate
          │
          ▼
AcceptedLine (typed, validated value)
          │
          ▼
    compute amount
          │
          ▼
PricedLine (retains source fields and amount)
          │
          ▼
  aggregate all lines
          │
          ▼
PriceBreakdown / Quote
~~~

Example with two records:

~~~java
import java.util.Objects;

record AcceptedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    AcceptedLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku is blank");
        }
        if (quantity <= 0 || unitPriceCents < 0) {
            throw new IllegalArgumentException(
                "invalid quantity or price"
            );
        }
    }
}

record PricedLine(
    String sku,
    int quantity,
    long lineTotalCents
) {}
~~~

Transformation function:

~~~java
static PricedLine price(AcceptedLine line) {
    long total = Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceCents()
    );
    return new PricedLine(
        line.sku(),
        line.quantity(),
        total
    );
}
~~~

Here the intermediate result `PricedLine` retains **SKU**, **quantity**, and **line total**. That helps if a subsequent step needs per-line display or auditing, not merely a final grand total.

~~~java
import java.util.List;

List<AcceptedLine> lines = List.of(
    new AcceptedLine("A", 2, 10_000L),
    new AcceptedLine("B", 3, 7_000L)
);

List<PricedLine> priced = lines.stream()
    .map(line -> price(line))
    .toList();

long subtotal = priced.stream()
    .mapToLong(PricedLine::lineTotalCents)
    .reduce(0L, Math::addExact);

System.out.println(subtotal); // 41000
~~~

The lambda `line -> price(line)` calls the `static price` method defined in the same illustrative scope; place it inside an appropriate class when integrating into a project. `Math.multiplyExact` and `Math.addExact` prevent silent `long` overflow in monetary math; decide how `ArithmeticException` maps to domain errors at the boundary.

### Intermediate Types Do Not Force Materializing Every Stage

If `List<PricedLine>` does not need to be retained, transform and aggregate in one pipeline:

~~~java
long subtotal = lines.stream()
    .map(line -> price(line))
    .mapToLong(PricedLine::lineTotalCents)
    .reduce(0L, Math::addExact);
~~~

This illustrates **function composition**: `AcceptedLine → PricedLine → long → sum`. `PricedLine` still adds clarity by naming and structuring **a meaningful transformation step**, even when no intermediate list is stored.

## 10. Local Records and Nested Records: Limiting Scope to One Step

Not every intermediate type deserves to become **public API**. Java permits declaring records locally:

~~~java
import java.util.List;

class AverageLength {
    static double averageLength(List<String> names) {
        record SumCount(long sum, int count) {}

        SumCount result = names.stream()
            .map(name -> new SumCount(name.length(), 1))
            .reduce(
                new SumCount(0L, 0),
                (left, right) -> new SumCount(
                    Math.addExact(left.sum(), right.sum()),
                    Math.addExact(left.count(), right.count())
                )
            );

        return result.count() == 0
            ? 0.0
            : (double) result.sum() / result.count();
    }
}
~~~

`SumCount` is only needed inside `averageLength`; declaring it inside the method **avoids exposing an unnecessary abstraction**. `reduce` combines two `SumCount`s with identity `(0,0)`; both components combine consistently, matching **Monoid** reasoning over integer addition within non-overflowing bounds.

Note: here `Math.addExact` can throw on numeric bounds overflow. If inputs can exceed bounds, define an explicit numeric type and error strategy.

### Nested Records to Group Domain-Related Types

~~~java
final class CheckoutModels {
    private CheckoutModels() {}

    record CartLine(String sku, int quantity) {}
    record Shipping(long costCents, String method) {}
    record Quote(long subtotalCents, long shippingCents) {}
}
~~~

A record declared as a member class is **implicitly static**. You can group small domain types without carrying hidden references to an enclosing instance.

Still, do not dump every record into one giant `Models` class. Organize by **actual semantic cohesion and usage scope** so readers do not wade through hundreds of types to understand one result.

## 11. Product Types Differ from Sum Types: "Both" vs. "Choose One"

A record with two components represents a **product type**:

\[
A \times B
\]

meaning a result contains **one value of type `A` and one value of type `B`** simultaneously.

~~~java
record ParseSuccess(int quantity, long priceCents) {}
~~~

By contrast, parsing input may **succeed or fail**. It is not "having both a success value and an error," but **one of two possibilities**:

\[
\operatorname{Result<A,E>} \simeq A + E
\]

This is the intuition behind a **sum type**. Java 17 can express a closed set of variants using `sealed interface` and records:

~~~java
import java.util.List;

sealed interface ParseOutcome
    permits ParseOutcome.Success, ParseOutcome.Failure {

    record Success(ParseSuccess value) implements ParseOutcome {}

    record Failure(List<String> errors) implements ParseOutcome {
        public Failure {
            errors = List.copyOf(errors);
            if (errors.isEmpty()) {
                throw new IllegalArgumentException(
                    "failure must contain an error"
                );
            }
        }
    }
}
~~~

Each variant is a **named record**. `Success` holds the valid parsed value; `Failure` holds a non-empty list of errors. `sealed interface` restricts which types can implement the declared hierarchy—here only two cases.

### Usage in Java 17

~~~java
static String describe(ParseOutcome outcome) {
    if (outcome instanceof ParseOutcome.Success success) {
        ParseSuccess value = success.value();
        return "qty=" + value.quantity();
    }

    if (outcome instanceof ParseOutcome.Failure failure) {
        return "errors=" + failure.errors().size();
    }

    throw new IllegalStateException("unknown outcome");
}
~~~

Type pattern matching with `instanceof` works in Java 17. The example does not rely on **record patterns** inside `switch` from newer Java versions.

**Distinction:** a three-component record means **"three values appearing together."** A sealed hierarchy means **"picking one valid case from defined variants."** Mixing the two produces types full of nonsensical state combinations.

## 12. Avoid "Value or Error" Pairs with Nullable Sides

A frequently seen design:

~~~java
record MaybeResult<T>(
    T value,
    String error
) {}
~~~

This type lets callers construct:

~~~java
MaybeResult<Integer> both =
    new MaybeResult<>(12, "failed");

MaybeResult<Integer> neither =
    new MaybeResult<>(null, null);
~~~

Both **compile**, yet what do they mean? "Both succeeded and failed" and "neither value nor error" are unwanted states.

With an explicit choice type:

~~~java
sealed interface Outcome<T, E>
    permits Outcome.Ok, Outcome.Err {

    record Ok<T, E>(T value) implements Outcome<T, E> {}
    record Err<T, E>(E error) implements Outcome<T, E> {}

    static <T, E> Outcome<T, E> ok(T value) {
        return new Ok<>(value);
    }

    static <T, E> Outcome<T, E> err(E error) {
        return new Err<>(error);
    }
}
~~~

Programs must pick either **`Ok` or `Err`** when constructing a result:

~~~java
Outcome<Integer, String> success = Outcome.ok(12);
Outcome<Integer, String> failure = Outcome.err("not found");
~~~

This models the state space far better, though **the generic records above can still hold `null`** if passed in. If the contract forbids null values or errors, enforce `Objects.requireNonNull` in each variant's constructor or via validating factories.

In functional libraries, `Result`/`Either` usually provide `map`, `flatMap`, and `fold` to handle variants without repeated `instanceof` checks. Even with minimal methods, **a properly typed model** delivers immediate clarity.

## 13. Named Types Clarify Error and Missing-Data Pipelines

Suppose a user enters a quantity as a string. We want to return **either a valid integer or a named error**, without using `-1` as a sentinel:

~~~java
record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}

record InputIssue(String field, String code, String message) {}

sealed interface QuantityParse
    permits QuantityParse.Valid, QuantityParse.Invalid {

    record Valid(Quantity quantity) implements QuantityParse {}
    record Invalid(InputIssue issue) implements QuantityParse {}
}
~~~

A parser representing expected errors as data:

~~~java
static QuantityParse parseQuantity(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]*")) {
        return new QuantityParse.Invalid(
            new InputIssue(
                "quantity",
                "INVALID_FORMAT",
                "Quantity must be a positive integer"
            )
        );
    }

    try {
        return new QuantityParse.Valid(
            new Quantity(Integer.parseInt(raw))
        );
    } catch (NumberFormatException ex) {
        return new QuantityParse.Invalid(
            new InputIssue(
                "quantity",
                "OUT_OF_RANGE",
                "Quantity is outside the int range"
            )
        );
    }
}
~~~

After `parseQuantity("3")`, on `QuantityParse.Valid`, business logic uses `Quantity` without re-validating strings. On `Invalid`, callers have `field` and `code` to display or aggregate errors.

### Why Wrap a Primitive in a Named Type?

`int quantity` and `int percentage` are both `int`, yet semantically non-interchangeable. A `record Quantity(int value)` clarifies the domain concept and enforces **strictly positive**.

Still, Java records are objects; in ultra-hot numeric loops, wrapping primitives can incur overhead. **Base decisions on domain boundaries, data volume, and measurements**, rather than wrapping every number or forbidding wrappers dogmatically.

### `Option` Differs from Errors

Not finding a record is **not always an error**. When "present or absent" suffices, `Optional<T>` may fit:

~~~java
import java.util.Optional;

record UserView(String id, String displayName) {}

static Optional<UserView> findUser(String id) {
    if ("u-1".equals(id)) {
        return Optional.of(new UserView("u-1", "An"));
    }
    return Optional.empty();
}
~~~

`Optional<UserView>` says "present or absent," whereas `Outcome<UserView, LookupError>` distinguishes **system access failure** from **not found** when required. They are not interchangeable for every case.

## 14. Intermediate Results Avoid Shared Mutable State and Side-Effecting Callbacks

An unclear approach passes a mutable object across steps, filling fields one by one:

~~~java
class MutableQuote {
    long subtotalCents;
    long discountCents;
    long totalCents;
}

static void applyDiscount(
    MutableQuote quote,
    long discount
) {
    quote.discountCents = discount;
    quote.totalCents = quote.subtotalCents - discount;
}
~~~

Callers must know which fields are populated and which are not. An object can exist in a **half-valid state**, such as `subtotalCents` set while `totalCents` is not yet computed.

We can use two types representing two stages:

~~~java
record Subtotal(long cents) {}

record Quote(
    long subtotalCents,
    long discountCents,
    long totalCents
) {}

static Quote applyDiscount(Subtotal subtotal, long discount) {
    if (subtotal.cents() < 0 ||
        discount < 0 ||
        discount > subtotal.cents()) {
        throw new IllegalArgumentException("invalid discount");
    }

    return new Quote(
        subtotal.cents(),
        discount,
        Math.subtractExact(subtotal.cents(), discount)
    );
}
~~~

Data flow looks like:

~~~text
input → Subtotal → Quote
           │          │
           │          └── all three components needed for UI
           └── guarantees only that subtotal exists
~~~

In production APIs, place key constraints directly in the record/constructor or factory, not merely in an external utility method. `Quote` above is a simplified illustration; if every `Quote` must satisfy `subtotal - discount = total`, move that check into `Quote`'s constructor as in Section 5.

### Named Intermediate Types Are Not "The More, The Better"

If a step merely uppercases a `String`, creating a separate `UppercaseStringResult` adds clutter. An intermediate type is worthwhile when it:

- Bundles multiple values sharing **one cohesive meaning**.
- Holds a newly validated **invariant**.
- Crosses **an API boundary** or multiple steps.
- Eliminates hard-to-remember positional parameters, casts, or half-populated states.

For simple values spanning a few lines, a well-named `var total = ...` variable can be clearer than a new record.

## 15. Function Composition Through Named Types

Functional thinking focuses on steps with clear signatures:

\[
\begin{aligned}
\operatorname{validate} &: RawLine \rightarrow Result<AcceptedLine,Error>\\
\operatorname{price} &: AcceptedLine \rightarrow PricedLine\\
\operatorname{summarize} &: List<PricedLine> \rightarrow PriceBreakdown
\end{aligned}
\]

From types alone, you see **which step can fail**, **which steps purely transform values**, and **which data is retained**.

Example over a validated list:

~~~java
import java.util.List;
import java.util.function.Function;

Function<AcceptedLine, PricedLine> pricing =
    line -> new PricedLine(
        line.sku(),
        line.quantity(),
        Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceCents()
        )
    );

Function<PricedLine, String> label =
    line -> line.sku() + ": " + line.lineTotalCents();

Function<AcceptedLine, String> display =
    pricing.andThen(label);

String text = display.apply(
    new AcceptedLine("SKU-1", 2, 5_000L)
);

System.out.println(text); // SKU-1: 10000
~~~

`pricing` returns `PricedLine` and `label` accepts `PricedLine`; their types **align** for composition with `andThen`.

If `validate` returns `Result<AcceptedLine, E>`, plain `Function.andThen` **does not flatten the error context**. You need `map` on `Result` when the next step returns a pure value, or `flatMap` when the next step can also fail. This is why **explicit result types** connect data modeling directly to Functor/Monad concepts.

Do not hide side effects like network calls or storage writes inside `Function<AcceptedLine, PricedLine>` just to skip writing an orchestration step. When computation requires I/O, keep effect boundaries explicit.

## 16. Record, Immutable Class, or Builder?

`record` is an excellent choice for many **data values with fixed components**, though not always the right tool.

| Criterion | Record | Regular Immutable Class | Mutable Builder/DTO |
| --- | --- | --- | --- |
| Named data declaration | Very concise | Clear, though more boilerplate | Usually concise at assembly sites |
| Accessors / equality | Generated from components | Designed and implemented manually | Depends on framework and contract |
| Invariant enforcement | Constructor/factory | Constructor/factory with flexible control | Easy to expose incomplete build state |
| Class inheritance | Cannot extend another class | Possible within Java rules | Depends on class |
| State beyond components | No extra instance fields | Possible | Possible |
| JavaBeans / setter API | No default setters | Customizable | Integrates easily with setter frameworks |
| Typical target | Intermediate values, immutable DTOs, value-like models | Lifecycle entities/abstractions, complex internal representation | Framework interop or multi-step assembly |

A record:

- Can **implement interfaces**.
- Cannot extend an arbitrary class because records extend `java.lang.Record`.
- Cannot declare additional **instance fields** beyond its components.
- Can have **static fields**, methods, valid constructors, and factories.
- Has no component setters because component fields are `final`.
- Does not automatically protect mutable objects inside components.

**When to use a class instead of a record:** a domain object needing hidden storage layout, internal lazy caching, lifecycle identity, or framework-mandated constructors/setters. Do not force every object into a record purely for functional style.

### Names Do Not Replace State Design

A class named `OrderResult` with ten nullable fields is no better than a `Pair`. **Model quality comes from allowed states, enforced invariants, and how callers interact with it**, not simply having a class name.

## 17. Performance: Named Types Aid Understanding, Yet Have Costs

Records are Java objects, so instantiating them can allocate memory like regular objects. In high-frequency pipelines:

- The JVM may inline constructors/accessors or eliminate non-escaping allocations.
- Small records can improve **type clarity and optimization opportunities** over `Object[]`, though speedups are not guaranteed.
- An `int[]` of numbers has a very different memory layout from `List<SomeRecord>` holding object references.
- A record built around `List<T>` does not convert elements into primitives.
- Switching from primitive arrays to millions of record objects can increase memory pressure depending on workload and JIT optimizations.

Measure **actual hot paths**. If a step only sums numbers without needing per-item metadata, `mapToLong(...).sum()` or `reduce` can be simpler and lighter than allocating millions of `PricedLine`s.

Conversely, if per-line display, price breakdown, or auditing is needed, keeping `PricedLine` can be the **business-correct** choice despite allocation overhead.

### Avoid Premature Optimization Before Knowing Requirements

The right question is not "how much faster is an array than a record?", but "**which values actually need to travel together across which steps?**" For microbenchmarks, use tools like JMH with warmup and representative data; do not draw conclusions from a short un-warmed loop skewed by JIT or GC.

**Right types and semantics first; optimize from measurements afterward.**

## 18. Java 17 and Modern Features: Do Not Confuse `record` with Record Patterns

Java 17 supports:

- `record` declarations.
- `sealed interface` and `sealed class` declarations.
- `instanceof` type pattern matching.
- `Stream.toList()` and standard stream APIs.

However, Java 17 **does not yet have standard record patterns** to deconstruct a record directly in `instanceof`, such as:

~~~java
// Syntax example NOT in Java 17:
// if (obj instanceof Coordinate(double lat, double lon)) {
//     ...
// }
~~~

**Record patterns** were standardized in Java 21. Seeing `record Coordinate(...)` does not mean Java 17 supports tuple-like destructuring syntax found in other languages.

In Java 17, use accessors:

~~~java
record Coordinate(double latitude, double longitude) {}

static String show(Coordinate point) {
    return point.latitude() + ", " + point.longitude();
}
~~~

When writing multi-JDK libraries, set the **target Java version** in your build and stick to available features. Do not introduce Java 21 syntax into Java 17 code without updating project requirements.

## 19. Testing Named Types and Intermediate Results

A data model can fail in **constructors**, **value transformations**, or **branch handling**. Tests should cover all three.

### 19.1. Constructors Preserve Invariants

~~~java
PriceBreakdown correct =
    new PriceBreakdown(50_000L, 5_000L, 45_000L);

assert correct.totalCents() == 45_000L;

boolean rejected = false;
try {
    new PriceBreakdown(50_000L, 5_000L, 49_000L);
} catch (IllegalArgumentException ex) {
    rejected = true;
}
assert rejected;
~~~

Java's `assert` keyword executes checks only when **assertions are enabled** (e.g., `-ea`). For automated test suites, rely on test-framework assertions (such as JUnit) rather than Java `assert`, which may be disabled.

### 19.2. Input Data Remains Unmodified

~~~java
List<String> original = new java.util.ArrayList<>(
    List.of("fp")
);

TagGroup group = new TagGroup(original);
original.add("java");

if (!group.tags().equals(List.of("fp"))) {
    throw new AssertionError("defensive copy failed");
}
~~~

### 19.3. Intermediate Results Are Accurate at Every Step

~~~java
AcceptedLine line =
    new AcceptedLine("SKU-9", 3, 8_000L);

PricedLine priced = price(line);

if (priced.lineTotalCents() != 24_000L ||
    priced.quantity() != 3 ||
    !priced.sku().equals("SKU-9")) {
    throw new AssertionError("pricing step failed");
}
~~~

Step-by-step checks pinpoint **whether a bug occurred in parsing, validation, or pricing**. Checking only the grand total can miss cases where totals match by coincidence while quantities or labels are swapped.

### 19.4. Testing Both Success and Failure Variants

For `QuantityParse` in Section 13, test:

- Valid string `"3"`.
- Empty string `""`.
- `"0"` or negative strings.
- Non-integer string `"1.5"`.
- Digit-only string overflowing `int`.

Verify that every input yields either a valid `Valid(Quantity)` or an `Invalid(InputIssue)` with deterministic error codes, **never leaking unexpected exceptions for expected format errors**.

### 19.5. Testing Shared State and Equality

For records with `List` components, test that modifying the input list after construction does not affect the record when immutability is contracted. For `int[]`, verify two-way copying.

Also, never compare two distinct record instances with `==` to test data equality; use `equals`, keeping in mind equality limits on mutable components or arrays.

## 20. Common Mistakes

| Symptom | Risk | Clearer Design |
| --- | --- | --- |
| `Object[]` with casts and indices | Wrong positions still compile; runtime bugs | Record with named, typed components |
| `Pair<Long, Long>` in business logic | `first`/`second` obscure intent | Specific type such as `DiscountedPrice` |
| Deeply nested pairs | `second().first()` is hard to read | Multi-component record or proper domain split |
| `Map<String,Object>` for internal results | Loses compile-time type checks | Named type; reserve `Map` for truly dynamic schemas |
| `Result(value, error)` allowing both null | Permits invalid combinations | Sealed variants: success **or** failure |
| Record holding mutable `List` | Inner values can change | Defensive copy and immutable-element policy |
| Record holding array compared via `equals` | Compares array reference, not contents | Use a different structure or consistent equality |
| Constructor taking several ambiguous `long`s | Easy to swap parameter order | Named factory, clear components, or domain types |
| Passing mutable object to fill fields step-by-step | Half-valid states, hidden mutations | Return stage-specific named intermediate values |
| Creating a record for every tiny addition | Abstraction explosion, unnecessary code | Use primitives or local variables where appropriate |
| Believing records are "deeply immutable" | Nested references remain mutable | Define ownership, copies, and data boundaries |
| Adding records to API while skipping validation | Invariants fail across constructors | Validate in constructors/factories or return `Result` |
| Assuming Java 17 supports record destructuring | Code fails to compile | Accessors in Java 17; record patterns in Java 21 |
| Believing named types solve concurrency conflicts | Persisted state can still suffer lost updates | Revisions, transactions, and I/O coordination |

## 21. Practice Exercises

### Exercise 1 — Replacing `Object[]` with a Record

A function currently returns `new Object[] {name, age, active}`. Define a named record expressing **display name, age, and active status**, rewrite the function to return the record, and remove caller casts. Point out one argument-swapping bug the compiler catches once types differ.

### Exercise 2 — `Pair` or Business Type?

Classify each scenario: `Pair<A,B>`, `Map.Entry<K,V>`, or named record?

1. A `zip` algorithm pairing elements at matching indices of two arbitrary lists.
2. A summary returning `totalCents` and `taxCents`.
3. Iterating over a `Map` producing `key` and `value`.
4. A geometry calculation returning `latitude` and `longitude`.

Explain based on **data meaning**, not merely component count.

### Exercise 3 — Constructors Protecting Invariants

Write `record Percentage(int value)` accepting only `0..100`. Add a factory or method constructing `DiscountedPrice` from `subtotalCents` and a discount percentage. Specify rounding rules and arithmetic overflow handling.

### Exercise 4 — Intermediate Types for a Pipeline

Given a list of raw lines containing `sku`, string quantity, and string unit price, design `RawLine`, `AcceptedLine`, `PricedLine`, and an error type. State function signatures for **parse/validate**, **price**, and **summarize**, then implement at least one step using `Stream.map`.

### Exercise 5 — Protecting a `List` Component

Write `record Group(List<String> members)` whose constructor stores an unmodifiable copy. Mutate the input list after record creation and attempt `group.members().add(...)`. Explain the difference between an unmodifiable list and **whether elements inside** are immutable.

### Exercise 6 — Why Records with `int[]` Lack Value Semantics

Create two `Samples(int[] values)` records from distinct array instances holding identical numbers. Predict `equals` and describe how to fix it if content comparison is desired. Explain why `equals` and `hashCode` must remain consistent when overridden.

### Exercise 7 — Product Types and Sum Types

Design a product lookup returning three cases: `Found(Product)`, `NotFound(sku)`, and `Unavailable(reason)`. Use a `sealed interface` and implementing records. Write a Java 17 handler using `instanceof`; explain why `record ProductOrError(Product, String)` with two nullable fields is a weaker model.

### Exercise 8 — Composing Functions Through Named Types

Write `Function<AcceptedLine,PricedLine>` and `Function<PricedLine,String>`, composing them with `andThen`. Next, prepend a fallible parse step returning `Outcome<AcceptedLine,Issue>`. Explain why `map`/`flatMap` on the outcome type is needed instead of plain `Function.andThen` ignoring failures.

### Exercise 9 — Local Type or Public Type?

Suppose an average calculation uses `sum/count` strictly within one method, while a quote travels among controller, service, and UI. Decide which should be a local record and which a public record or domain class. Explain the impact on future API evolution.

### Exercise 10 — Optimization and Measurement

Design two ways to sum millions of lines: (a) create `PricedLine` per line then sum; (b) use `mapToLong` directly without intermediate records. Identify when per-line metadata is needed versus unneeded, and describe how to measure allocation/GC/throughput before picking one for production.

## 22. Decision Process When Multiple Values Are Needed

Before returning a pair or creating a new record, ask:

1. **How many components exist and what does each mean?** Name them by domain role rather than position when roles differ.
2. **Is it "all of these" or "one of these"?** Use product types (records) for co-existing components, sum types (sealed variants or `Result`) for success/failure or domain alternatives.
3. **Are there invariants to guard?** Enforce checks in constructors/factories or explicit error-carrying results.
4. **Are any components mutable?** Define ownership, defensive copies, and equality rules.
5. **Does the type serve one local step or cross module boundaries?** Choose local record, nested record, or public type to match scope.
6. **Is the domain name clear?** `Pair<A,B>` may suffice for `zip`, whereas `PriceBreakdown` beats `Pair<Long,Long>`.
7. **Do intermediate results need retention?** If only a grand total is needed without per-item metadata, avoid allocating a list only to discard it.
8. **Which steps can fail?** Let signatures show `Result`/`Optional` explicitly instead of sentinel values.
9. **Where is the I/O boundary?** In-memory records do not persist to databases or guarantee transactional consistency.
10. **Have trade-offs been measured?** Prioritize readability and testability first, then benchmark hot paths if needed.

## Key Takeaways

**Named types turn "returning two or more values" into "returning one meaningful result."** `Pair<A,B>` and positional structures fit short generic algorithms, yet in domain code, `record`s with named components express contracts better, eliminate casts, prevent argument swaps, and provide a natural home for invariants.

When a result holds **multiple co-existing components**, reach for a **product type** such as a record. When a result represents **success or a failure case**, reach for a **sum type** with sealed variants or a well-designed `Result`. **Intermediate types** like `AcceptedLine` and `PricedLine` make pipelines easier to reason about, keep `map`/`flatMap` steps semantically sound, and separate pure calculations from side effects.

Records do not automatically provide deep immutability, eliminate allocations, prevent arithmetic overflow, or resolve storage concurrency conflicts. Choose types by **meaning, invariants, and usage scope**, and measure performance when needed. That is how Java data modeling supports functional programming while keeping real-world software clear and maintainable.
