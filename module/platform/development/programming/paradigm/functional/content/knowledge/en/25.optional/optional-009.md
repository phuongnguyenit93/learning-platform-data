# Null Behavior and Limits When Checking Functional Laws

In Java, `Optional<T>` represents **a value of type `T` that may be present or absent**. This construct encourages developers to handle missing data with `map`, `flatMap`, `filter`, and combinators instead of scattering `null` checks across the program. However, Java remains a language that permits `null` references, and `Optional` methods **do not all handle `null` in the same way**. That directly affects how `Optional` compares with algebraic concepts in functional programming such as **Functor** and **Monad**.

This lesson belongs to the **Optional** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We use `Optional` to practice pure-function thinking, composition, reasoning about absent branches, and separating missing data from execution failures—while clearly examining the limits when mapping theoretical laws onto Java APIs that have `null`, exceptions, and side effects.

After this lesson, you will be able to:

- State accurately how `of`, `ofNullable`, `map`, `flatMap`, `filter`, `or`, and fallback-providing methods behave when encountering `null`.
- Explain why a callback **returning `null`** differs from passing a **callback reference that is `null`**.
- Explain and test the two Functor laws—**identity** and **composition**—including a concrete counterexample on `Optional.map`.
- Understand the conditions for the three Monad laws on `flatMap` to hold and recognize when a mapper returning `null` violates the contract.
- Build missing-data pipelines without silently swallowing errors or turning invalid states into "not found".
- Choose suitable API designs and tests when integrating legacy Java systems that return `null`.

## 1. Optional Models Absence, Not Every Error

A method looking up a customer may yield a result or no result. With a legacy API:

```java
Customer findById(String id); // May return null if not found.
```

The caller has to know a convention not fully expressed in the return type:

```java
Customer customer = repository.findById("C1");

if (customer != null) {
    System.out.println(customer.name());
}
```

With `Optional`:

```java
Optional<Customer> findById(String id);
```

The caller sees directly in the signature that **not found is a normal possibility**:

```java
repository.findById("C1")
        .map(Customer::name)
        .ifPresent(System.out::println);
```

In real code, `Customer` and `repository` are application-defined types/values. The point here is that `map` runs only when a customer is present; `ifPresent` prints only when a name is present.

However, three cases must be distinguished:

| Situation | Usually appropriate representation | Example |
| --- | --- | --- |
| **Valid missing data** | `Optional.empty()` | Customer not found by ID |
| **Valid present data** | `Optional.of(value)` | Customer found |
| **Error or contract violation** | Intentional exception or error-carrying result type | DB connection failure, severely malformed data |

`Optional.empty()` holds no information about **why** the value is absent. Therefore, do not collapse I/O failures, parse errors, or invariant violations into `empty()` and treat them all alike. When the domain needs to distinguish multiple error kinds, use an application- or library-defined `Result`/`Either` type, or an explicit exception strategy.

## 2. Two States of Optional and the Null Boundary

`Optional<T>` has two conceptual states:

```text
Optional<T>
    ├── Present: Optional.of(value), value != null
    └── Absent:  Optional.empty()
```

`Optional` **has no state "present holding null"**. When converting a Java value that might be `null` into `Optional`, pick the right construction method:

```java
import java.util.Optional;

Optional<String> present = Optional.of("Java");
Optional<String> missing = Optional.empty();
Optional<String> fromNullable = Optional.ofNullable(null);

System.out.println(present);      // Optional[Java]
System.out.println(missing);      // Optional.empty
System.out.println(fromNullable); // Optional.empty
```

Crucial difference:

```java
// Throws NullPointerException immediately:
// Optional<String> broken = Optional.of(null);

// Valid, represents missing value:
Optional<String> safe = Optional.ofNullable(null);
```

- `Optional.of(value)` asserts **the value must be non-null**. If not, it throws `NullPointerException`.
- `Optional.ofNullable(value)` turns `null` into `Optional.empty()`; if non-null, it wraps the value.
- `Optional.empty()` expresses absence explicitly.

`ofNullable` is useful at the **boundary** between legacy and modern code; using it everywhere, however, can conceal contract violations. When a field is required, `Optional.of` or explicit validation helps catch bad data earlier.

### 2.1. The Optional Reference Itself Can Be Null

Java does not prevent a developer from writing:

```java
Optional<String> invalidResult = null;

// Calling any instance method on invalidResult will throw:
// invalidResult.map(String::toUpperCase);
```

This is an **API contract violation**, not a valid third state of `Optional`. Adopt the convention: **a method declared to return `Optional<T>` must always return a non-null Optional object**, even if it is `Optional.empty()`.

Do not patch over an API that promises Optional yet occasionally returns `null` by wrapping calls in `Optional.ofNullable(optionalValue)` everywhere; that produces `Optional<Optional<T>>` or merges contract bugs into absence. Fix or adapt the data source at a clear boundary.

## 3. Table of Null Behaviors Worth Remembering

These methods do not treat `null` identically:

| Expression | Result / behavior | Meaning |
| --- | --- | --- |
| `Optional.of(null)` | Throws `NullPointerException` | Rejects null value |
| `Optional.ofNullable(null)` | `Optional.empty()` | Converts null into missing data |
| `Optional.of("A").map(x -> null)` | `Optional.empty()` | `map` accepts **null mapper return** and converts to empty |
| `Optional.empty().map(x -> null)` | `Optional.empty()` | Does not run mapper since no value exists |
| `Optional.of("A").flatMap(x -> null)` | Throws `NullPointerException` | `flatMap` requires mapper to return a **non-null Optional** |
| `Optional.empty().flatMap(x -> null)` | `Optional.empty()` | Mapper is not called when already empty |
| `Optional.of("A").filter(x -> false)` | `Optional.empty()` | Element fails predicate |
| `Optional.empty().map(null)` | Throws `NullPointerException` | Null **mapper reference** is invalid |
| `Optional.empty().filter(null)` | Throws `NullPointerException` | Null **predicate reference** is invalid |
| `Optional.empty().orElse(null)` | `null` | Can return null out of Optional |
| `Optional.empty().orElseGet(() -> null)` | `null` | Fallback Supplier can produce null |
| `Optional.empty().or(() -> null)` | Throws `NullPointerException` | `or`'s Supplier must return a non-null Optional |

**Distinguish two kinds of "null":**

1. **Null function argument:** `map(null)` means there is no `Function` object to invoke, so Java rejects it immediately, even if the Optional is empty.
2. **Valid function returning null:** `map(x -> null)` is a valid mapper invoked when the Optional is present; its null return is turned into empty by `map`.

Without separating these two meanings, learners often misstate "`Optional.map` never throws null errors" or "`flatMap` always throws when a mapper might return null." Both statements omit essential conditions.

## 4. `map`: Null Returns Are Converted to Empty

`Optional.map` accepts a `Function<T, U>`, applies it to the present value, and returns `Optional<U>`. Behaviorally, it resembles:

```java
// Illustrative model, not verbatim JDK source code.
static <T, U> Optional<U> mapLikeOptional(
        Optional<T> source,
        java.util.function.Function<? super T, ? extends U> mapper
) {
    java.util.Objects.requireNonNull(mapper);
    if (source.isEmpty()) {
        return Optional.empty();
    }
    return Optional.ofNullable(mapper.apply(source.orElseThrow()));
}
```

The decisive part is **`Optional.ofNullable(mapper.apply(...))`**. Thus:

```java
import java.util.Optional;

Optional<String> value = Optional.of(" A ");
Optional<String> cleaned = value.map(String::strip);

System.out.println(cleaned); // Optional[A]

Optional<String> lost = value.map(text -> null);
System.out.println(lost); // Optional.empty
```

This helps when the mapped method **may lack a value under legacy Java conventions**:

```java
record Customer(String id, String nickname) {}

Customer customer = new Customer("C1", null);

Optional<String> nickname = Optional.of(customer)
        .map(Customer::nickname);

System.out.println(nickname); // Optional.empty
```

However, a mapper returning `null` leaves no trace: we can no longer distinguish **an initially empty Optional source** from **a mapper returning null due to missing data**. If nullable nickname is an intentional contract, that is fine; if nickname is a required field, the pipeline just turned **corrupted data** into "no nickname".

### 4.1. Do Not Use `map` to Mask Invariant Bugs

Suppose every valid customer must have an email:

```java
record Customer(String id, String email) {}

Optional<String> email = Optional.of(customer)
        .map(Customer::email)
        .map(String::strip);
```

If `customer.email()` returns `null`, `map(Customer::email)` immediately converts it to empty; `String::strip` does not run. That avoids `NullPointerException`, yet can **hide data bugs** when email is mandatory.

For data that must be valid, validate when constructing `Customer`:

```java
import java.util.Objects;

record ValidCustomer(String id, String email) {
    ValidCustomer {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(email, "email");
        if (email.isBlank()) {
            throw new IllegalArgumentException("Email must not be blank");
        }
    }
}
```

Once inputs satisfy invariants, reasoning about `map` and functional laws becomes much clearer.

## 5. `flatMap`: Mapper Must Return Optional, Never Null

`flatMap` handles mapping functions that **already return an Optional**. With `map`:

```java
import java.util.Optional;

Optional<String> text = Optional.of("FP");

Optional<Optional<Integer>> nested = text.map(
        value -> Optional.of(value.length())
);
```

We get `Optional<Optional<Integer>>` because the function turns each `String` into `Optional<Integer>` and `map` wraps that result in another Optional layer.

With `flatMap`:

```java
Optional<Integer> flat = text.flatMap(
        value -> Optional.of(value.length())
);

System.out.println(flat); // Optional[2]
```

`flatMap` composes potentially absent computations **without stacking multiple Optional layers**.

The difference from `map` is stark when the mapper returns null:

```java
Optional<String> some = Optional.of("A");

Optional<String> viaMap = some.map(value -> null);
System.out.println(viaMap); // Optional.empty

// Throws NullPointerException because mapper result is not an Optional:
// Optional<String> viaFlatMap = some.flatMap(value -> null);
```

The proper way to represent a missing value from `flatMap` is **returning `Optional.empty()`**, never `null`:

```java
Optional<String> noResult = some.flatMap(
        value -> Optional.empty()
);

System.out.println(noResult); // Optional.empty
```

If calling a legacy API that may return null, convert the result right at the integration point:

```java
String lookupLegacy(String code) {
    return null; // Example of an API that may lack a result.
}

Optional<String> resolved = some.flatMap(
        code -> Optional.ofNullable(lookupLegacy(code))
);
```

`Optional.ofNullable` inside the lambda handles **the legacy API's nullable value**; the outer `flatMap` always receives a valid Optional object.

### 5.1. Empty Does Not Invoke the Mapper

```java
Optional<String> missing = Optional.empty();

Optional<String> result = missing.flatMap(
        value -> null
);

System.out.println(result); // Optional.empty
```

Here the lambda **does not run**, so no exception is thrown for returning null. That does not make the lambda a good mapper: as soon as the source becomes present, the bug surfaces.

Remember also that `flatMap(null)`—passing a null mapper reference—is rejected immediately even when the source is already empty. **An uninvoked callback** differs from **an invalid callback**.

## 6. `filter`, `orElse`, `orElseGet`, and `or` Are Not Alike

### 6.1. `filter` Inspects a Value Without Creating a New One

`Optional.filter(Predicate<T>)` keeps the value if the condition holds; if false, it produces empty:

```java
Optional<String> code = Optional.of("AB12");

Optional<String> allowed = code
        .filter(value -> value.length() >= 4);

Optional<String> rejected = code
        .filter(value -> value.length() > 10);

System.out.println(allowed);  // Optional[AB12]
System.out.println(rejected); // Optional.empty
```

If a valid predicate throws an exception at runtime, that exception propagates outward; `filter` does not turn it into empty. If the predicate reference itself is `null`, `filter(null)` throws `NullPointerException` even when the Optional has no value.

Distinguish **initially empty**, **failed filter**, and **mapper returned null**: all three can produce `Optional.empty()`, yet their business causes differ. When the specific cause matters, use a data type capturing reasons rather than a single "present/absent" bit.

### 6.2. `orElse` Takes an Already-Evaluated Fallback Value

```java
static String createDefault() {
    System.out.println("Build default");
    return "anonymous";
}

Optional<String> present = Optional.of("Lan");

String value = present.orElse(createDefault());

System.out.println(value); // Lan
```

Java **evaluates method arguments before calling `orElse`**, so `createDefault()` still runs and prints `Build default`, even though `"Lan"` is ultimately returned.

`orElse` can also return `null` if the fallback value is `null`:

```java
String fallback = Optional.<String>empty().orElse(null);
System.out.println(fallback == null); // true
```

This is a case where **null exits Optional**. If the API's goal is keeping missing data inside an explicit type, do not casually pass null fallbacks.

### 6.3. `orElseGet` Calls the Supplier Only When Missing

```java
Optional<String> present = Optional.of("Lan");
Optional<String> absent = Optional.empty();

String a = present.orElseGet(() -> createDefault());
String b = absent.orElseGet(() -> createDefault());

// a = "Lan"; b = "anonymous".
// createDefault is called only for the absent case.
```

`orElseGet` is the right choice when computing the fallback is costly or has effects that should be deferred. Still, `Supplier.get()` **can return null**, so `orElseGet` does not guarantee a non-null result by itself.

### 6.4. `or` Keeps the Result Inside Optional

Java 9+ provides `Optional.or(Supplier<? extends Optional<? extends T>>)`, used when trying **another source that also returns Optional**:

```java
Optional<String> fromPrimary = Optional.empty();

Optional<String> resolved = fromPrimary.or(
        () -> Optional.of("from-backup")
);

System.out.println(resolved); // Optional[from-backup]
```

`or`'s Supplier must **return a non-null Optional object** when invoked:

```java
// Throws NullPointerException because Supplier returns null:
// Optional.empty().or(() -> null);
```

Unlike `orElseGet`, `or` does not unwrap the fallback to a bare `T`, instead **preserving the Optional structure**. It fits composing lookups that may lack data.

## 7. Why Examine Functor/Monad Laws?

In functional programming, **laws** let us determine when two ways of writing code can substitute for one another **without changing meaning**. When laws hold, we can refactor or compose steps with confidence.

For a Functor-like structure with `map`, the two classic laws are:

1. **Identity:** mapping with the identity function leaves the contained value unchanged.
2. **Composition:** mapping `f` followed by `g` equals mapping once with the composition `g ∘ f`.

For a Monad-like structure with `flatMap`, the three laws are:

1. **Left identity:** putting a value into context then binding `f` equals running `f` on that value.
2. **Right identity:** binding a value in context with the unit function that puts values back into context leaves the meaning unchanged.
3. **Associativity:** how valid bind steps are parenthesized does not change the result.

These laws do not automatically hold just because method names match. We must specify:

- What is the valid value domain?
- Are transformation functions allowed to return `null`?
- Can callbacks throw exceptions or cause side effects?
- Does "two results are equal" mean **by value/observation**, rather than `==` object reference identity?

`Optional` is a **value-based class** in Java. When comparing two Optional results, use `equals`, not object identity or whether specific instances share a reference.

## 8. Functor Identity Law: Mapping the Identity Function

The identity law takes the form:

```text
map(id, m) = m

with id(x) = x
```

In Java:

```java
import java.util.Optional;
import java.util.function.Function;

Optional<String> present = Optional.of("Java");
Optional<String> missing = Optional.empty();

System.out.println(
        present.map(Function.identity()).equals(present)
); // true

System.out.println(
        missing.map(Function.identity()).equals(missing)
); // true
```

Because Optional holds only **non-null** values when present, `Function.identity()` returns the exact valid value. When empty, `map` does not call the function and stays empty.

When discussing identity, two Optionals are equal if they share the same state and their inner values match under `equals`. We do not assert `present.map(Function.identity()) == present`; reference identity is not part of Optional's contract.

## 9. Functor Composition Law: Counterexample from `map` and Null

The composition law is usually written:

```text
map(g, map(f, m)) = map(g ∘ f, m)

In Java:
m.map(f).map(g) ≡ m.map(f.andThen(g))
```

With functions that are **pure, total on valid domains, and never return null**, the two forms are generally equivalent.

Good example:

```java
import java.util.Locale;
import java.util.Optional;
import java.util.function.Function;

Function<String, String> trim = String::strip;
Function<String, String> upper =
        value -> value.toUpperCase(Locale.ROOT);

Optional<String> source = Optional.of("  java  ");

Optional<String> left = source.map(trim).map(upper);
Optional<String> right = source.map(trim.andThen(upper));

System.out.println(left);              // Optional[JAVA]
System.out.println(right);             // Optional[JAVA]
System.out.println(left.equals(right)); // true
```

However, Java's `Optional.map` turns a **null mapper result** into empty. Therefore, for arbitrary Java functions, the composition law **does not hold unconditionally**.

### 9.1. Verifiable Counterexample

Pick `f` returning `null`, and `g` **handling null by producing a non-null value**:

```java
import java.util.Optional;
import java.util.function.Function;

Function<String, String> f = value -> null;

Function<String, String> g = value ->
        value == null ? "RECOVERED" : value.toUpperCase();

Optional<String> source = Optional.of("abc");

Optional<String> left = source.map(f).map(g);
Optional<String> right = source.map(f.andThen(g));

System.out.println(left);  // Optional.empty
System.out.println(right); // Optional[RECOVERED]

System.out.println(left.equals(right)); // false
```

**Step-by-step explanation:**

- **Left-hand side:** `source.map(f)` calls `f("abc")` and gets `null`; `Optional.map` converts it to `Optional.empty()`. Being empty, `map(g)` **never calls `g`**.
- **Right-hand side:** `f.andThen(g)` is a `Function`. When invoked, it computes `f("abc")` yielding `null`, and **still passes `null` into `g`**. `g(null)` returns `"RECOVERED"`. Only then does `Optional.map` wrap the result into `Optional[RECOVERED]`.

Diagram:

```mermaid
flowchart TD
    A["Optional.of('abc')"] --> B["map(f)"]
    B --> C["f('abc') = null"]
    C --> D["Optional.empty()"]
    D --> E["map(g) skips g"]
    E --> F["Left result: empty"]
    A --> G["map(f.andThen(g))"]
    G --> H["f('abc') = null"]
    H --> I["g(null) = 'RECOVERED'"]
    I --> J["Right result: Optional[RECOVERED]"]
```

This is a **very concrete limitation** when applying Functor laws to `Optional.map` with Java `Function`s permitted to return null. In theoretical Functor models, `f : A → B` is a **total function into valid `B` values**, where `null` is not treated as a `B` value silently convertible to "absent". Java allows functions like `f` above, and `Optional.map` interprets null returns as a missing-data effect.

**Accurate conclusion:** Neither "Optional cannot be used Functor-style" nor "Functor laws always hold for all Java lambdas" is true. The laws support reasoning within a **well-defined function domain and contract**, such as pure transformations that never return null.

### 9.2. Why Testing a Few Examples Does Not Prove a Law Holds Generally

If `g(null)` throws `NullPointerException`, the right side throws while the left returns empty. If `g(null)` returns null, both sides may become empty even though `f` violated non-nullness. Thus a few passing tests **do not prove** universality of a law.

When refactoring `m.map(f).map(g)` into `m.map(f.andThen(g))`, check whether `f` can return null and how `g` handles null. That is a **real semantic change**, not merely a syntactic rewrite.

## 10. The Three Monad Laws and Valid Conditions for `flatMap`

`flatMap` accepts a function of shape:

```text
f : A → Optional<B>
```

To reason using Monad laws, `f` must be a **valid, consistent function**: for every input on which it is invoked, it returns a **non-null Optional**, and for equational substitution to preserve observable behavior, it should be pure, free of side effects, and free of unexpected exceptions.

Consider two illustrative functions:

```java
import java.util.Optional;
import java.util.function.Function;

Function<String, Optional<Integer>> nonBlankLength =
        value -> value.isBlank()
                ? Optional.empty()
                : Optional.of(value.length());

Function<Integer, Optional<String>> positiveLabel =
        number -> number > 0
                ? Optional.of("length=" + number)
                : Optional.empty();
```

Neither function **returns a null Optional**. `nonBlankLength` intentionally maps empty/whitespace strings to empty; `positiveLabel` also has a valid empty branch.

### 10.1. Left Identity

Law form:

```text
pure(a).flatMap(f) = f(a)
```

For non-null `a`, pick `pure(a) = Optional.of(a)`:

```java
String value = "FP";

Optional<Integer> left =
        Optional.of(value).flatMap(nonBlankLength);

Optional<Integer> right =
        nonBlankLength.apply(value);

System.out.println(left);               // Optional[2]
System.out.println(left.equals(right)); // true
```

This substitution is valid because `nonBlankLength` **always returns an Optional**, even when taking the empty branch.

If you write `f = x -> null` and expect a valid Optional on the right side, you have **stepped outside the function domain the law describes**: `Optional.of(value).flatMap(f)` throws `NullPointerException`, while `f.apply(value)` returns a `null` reference rather than a valid Optional.

### 10.2. Right Identity

Law form:

```text
m.flatMap(pure) = m
```

In Java, for non-null present values, `Optional::of` serves as `pure`:

```java
Optional<String> some = Optional.of("FP");
Optional<String> none = Optional.empty();

System.out.println(
        some.flatMap(Optional::of).equals(some)
); // true

System.out.println(
        none.flatMap(Optional::of).equals(none)
); // true
```

`Optional::of` is applied only when Optional contains a non-null value. On empty, `flatMap` does not call the mapper.

### 10.3. Associativity

Law form:

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

Example:

```java
Optional<String> source = Optional.of("Java");

Optional<String> left = source
        .flatMap(nonBlankLength)
        .flatMap(positiveLabel);

Optional<String> right = source.flatMap(
        value -> nonBlankLength.apply(value)
                .flatMap(positiveLabel)
);

System.out.println(left);               // Optional[length=4]
System.out.println(left.equals(right)); // true
```

Both groupings produce the same result because `f` and `g` satisfy the contract of returning valid Optionals.

**When do these conditions break?**

- A `flatMap` mapper returns a `null` reference instead of `Optional.empty()`.
- A mapper depends on mutable variables or the clock, producing different results for the same input.
- A mapper performs I/O / logs / DB writes such that regrouping or optimization alters externally observable effects.
- A mapper throws unmodeled exceptions; the operation is no longer a total transformation on the assumed domain.

With exceptions or side effects, two expressions might still happen to produce the same output or exception on a specific input. Yet you **cannot conclude** they satisfy ideal algebraic laws under arbitrary context changes, call reordering, or execution strategies.

### 10.4. Do Not Confuse `map` with `flatMap` When Stating Laws

`map` takes `A → B` and has **null → empty** behavior. `flatMap` takes `A → Optional<B>` and **rejects null Optionals**. This difference in mapper contracts means counterexamples for `map` cannot be transferred mechanically to every `flatMap` expression.

## 11. Side Effects Make Law-Based Reasoning Less Useful

Even without null, a mapper can log or increment a counter:

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

Optional<String> value = Optional.of("A");

Optional<String> transformed = value.map(text -> {
    calls.incrementAndGet();
    return text.toLowerCase();
});
```

The result `Optional[a]` may be right, yet the computation is impure because it **mutates `calls`**. Two refactored variants might produce equal Optional values while differing in how many times side effects execute or in their ordering when combined with `null`, filters, or other calls.

In functional programming, "two programs are equivalent" considers **everything externally observable**, not merely `Optional.equals`. That is why algebraic laws are typically used to reason within a pure-function domain.

If logging, event emission, or DB writes are needed, organize those effects at clear **business boundaries**; do not treat an `Optional.map` pipeline as an automatic manager or deferrer of effects.

## 12. Standalone Java 17 Example: Adapting Nullable Data at Boundaries

Suppose a system has a legacy storage API returning `null` when a customer is not found, while address data is sometimes missing. We want to turn those missing-data possibilities into `Optional` at the integration point, then use `flatMap` in business logic.

Save the code below as `OptionalNullContractsDemo.java` and run with Java 17+:

```java
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.Function;

public class OptionalNullContractsDemo {

    record Address(String city) {
        Address {
            Objects.requireNonNull(city, "city");
        }
    }

    // Address can be null to simulate legacy data.
    record LegacyCustomer(String id, Address address) {}

    static final class LegacyRepository {
        private final Map<String, LegacyCustomer> records = Map.of(
                "C1", new LegacyCustomer(
                        "C1", new Address("  Hanoi  ")
                ),
                "C2", new LegacyCustomer("C2", null)
        );

        // Legacy convention: returns null when not found.
        LegacyCustomer findNullable(String id) {
            Objects.requireNonNull(id, "id");
            return records.get(id);
        }
    }

    static final class CustomerRepository {
        private final LegacyRepository legacy;

        CustomerRepository(LegacyRepository legacy) {
            this.legacy = Objects.requireNonNull(legacy);
        }

        // New boundary: never returns a null Optional.
        Optional<LegacyCustomer> findById(String id) {
            return Optional.ofNullable(legacy.findNullable(id));
        }
    }

    // A customer may lack an address.
    static Optional<String> normalizedCity(
            LegacyCustomer customer
    ) {
        return Optional.ofNullable(customer.address())
                .map(Address::city)
                .map(String::strip)
                .filter(city -> !city.isBlank())
                .map(city -> city.toUpperCase(Locale.ROOT));
    }

    // Composing two potentially absent steps.
    static Optional<String> cityOf(
            String id,
            CustomerRepository repository
    ) {
        return repository.findById(id)
                .flatMap(OptionalNullContractsDemo::normalizedCity);
    }

    public static void main(String[] args) {
        CustomerRepository repository =
                new CustomerRepository(new LegacyRepository());

        System.out.println(cityOf("C1", repository));
        // Optional[HANOI]

        System.out.println(cityOf("C2", repository));
        // Optional.empty (customer found, but address missing)

        System.out.println(cityOf("UNKNOWN", repository));
        // Optional.empty (customer not found)

        // map does not guarantee composition if mappers arbitrarily return null.
        Function<String, String> f = ignored -> null;
        Function<String, String> g = value ->
                value == null ? "RECOVERED" : value;

        Optional<String> source = Optional.of("A");
        System.out.println(source.map(f).map(g));
        // Optional.empty

        System.out.println(source.map(f.andThen(g)));
        // Optional[RECOVERED]
    }
}
```

### 12.1. What Improved?

- `LegacyRepository.findNullable` keeps its legacy contract; `CustomerRepository.findById` converts **the legacy API's null** into a valid Optional at the boundary.
- `normalizedCity` handles the optional address field with `ofNullable`, then `map` performs string transformations. `Address.city` is guaranteed non-null by its constructor.
- `cityOf` uses `flatMap` because `normalizedCity` already returns `Optional<String>`; no `Optional<Optional<String>>` is created.
- No step ever **returns a null Optional**. Every branch lacking a city is represented by `Optional.empty()`.

### 12.2. Business Limitation of `Optional.empty`

Results for `C2` and `UNKNOWN` are both `Optional.empty()`, yet **their causes differ**:

- `C2`: customer exists, but address is missing.
- `UNKNOWN`: customer does not exist.

If the UI merely displays the city when available, merging both into empty may be acceptable. But if a shipping workflow needs to distinguish **account does not exist** from **customer has not entered an address**, the API must return a richer result type, such as enum states, a sealed interface, or a `Result` carrying error codes.

Do not use `orElse("UNKNOWN")` to resolve missing data ambiguously when the source of absence affects business behavior.

## 13. Optional in Streams: Null Elements and Null Optional Elements

Java 9+ lets you convert an Optional into a Stream of **0 or 1 element**:

```java
import java.util.List;
import java.util.Optional;

List<Optional<String>> values = List.of(
        Optional.of("A"),
        Optional.empty(),
        Optional.of("B")
);

List<String> presentValues = values.stream()
        .flatMap(Optional::stream)
        .toList();

System.out.println(presentValues); // [A, B]
```

This turns a list of present/absent possibilities into a list **containing only present values**. It works when **list elements are non-null Optionals**.

If a `Stream<Optional<String>>` actually contains a **null Optional reference**, `Optional::stream` is not null-safe and can throw `NullPointerException`. For instance, a list from a legacy API might contain nulls; validate or clean the source first rather than treating "null Optional" as a normal state.

### 13.1. `Stream.findFirst` Does Not Turn a Null Element into `Optional.empty`

A notable difference between `Optional.map` and a Stream terminal operation:

```java
import java.util.stream.Stream;

// Throws NullPointerException when the selected element is null:
// Optional<String> first = Stream.<String>of(null, "A").findFirst();
```

`findFirst` returns an `Optional<T>` of the selected element. Because a present Optional cannot hold `null`, encountering a null selected element makes this operation throw `NullPointerException` — **not** treat it as an empty stream.

If the source permits null and business rules want to **skip null elements**, filter explicitly:

```java
import java.util.Objects;

Optional<String> firstNonNull = Stream.<String>of(null, "A")
        .filter(Objects::nonNull)
        .findFirst();

System.out.println(firstNonNull); // Optional[A]
```

Do not overgeneralize "`map` turns null into empty" to every API with an Optional return type.

## 14. Fallbacks and the Consequences of Leaving Optional

A pipeline may return `Optional<T>` to the caller, or **exit the Optional context** to obtain a `T`.

The options have distinct meanings:

| Method | Returns | When data is missing |
| --- | --- | --- |
| `orElse(value)` | `T` | Uses already-evaluated fallback value |
| `orElseGet(supplier)` | `T` | Invokes Supplier when fallback is needed |
| `orElseThrow()` | `T` | Throws `NoSuchElementException` |
| `orElseThrow(exceptionSupplier)` | `T` | Throws exception provided by Supplier |
| `ifPresent(consumer)` | `void` | Does nothing when empty |
| `ifPresentOrElse(consumer, runnable)` | `void` | Runs absent branch (Java 9+) |
| `or(optionalSupplier)` | `Optional<T>` | Tries another Optional source (Java 9+) |
| `stream()` | `Stream<T>` | Empty Stream (Java 9+) |

When business logic demands data, `orElseThrow` with an appropriate exception is clearer than unchecked `get()`:

```java
String city = cityOf("C1", repository)
        .orElseThrow(
                () -> new IllegalStateException(
                        "City required for delivery"
                )
        );
```

This snippet assumes `cityOf` and `repository` from the previous program example. When data is missing, the exception explicitly states the violated requirement.

If missing data is normal, keep `Optional` or return a meaningful fallback value. **Avoid falling back to `null`** via `orElse(null)` just to mimic legacy APIs, unless an explicit compatibility boundary is documented.

## 15. Testing Laws Under Valid Conditions

Rather than testing only one "happy" example, test the **present path**, the **empty path**, and the **legacy null boundary path**. Also test laws over a well-defined function domain.

Below is an example test using Java `assert` over valid cases; when running, enable assertions with `-ea`, or replace with JUnit assertions in a project:

```java
import java.util.List;
import java.util.Optional;
import java.util.function.Function;

public class OptionalLawsCheck {
    public static void main(String[] args) {
        Function<String, String> trim = String::strip;
        Function<String, String> exclaim = value -> value + "!";

        List<Optional<String>> cases = List.of(
                Optional.empty(),
                Optional.of("  A  "),
                Optional.of("B")
        );

        for (Optional<String> value : cases) {
            // Functor identity
            assert value.map(Function.identity()).equals(value);

            // Functor composition with non-null-returning functions.
            assert value.map(trim).map(exclaim)
                    .equals(value.map(trim.andThen(exclaim)));

            // Monad right identity
            assert value.flatMap(Optional::of).equals(value);
        }

        Function<String, Optional<Integer>> f =
                value -> value.isBlank()
                        ? Optional.empty()
                        : Optional.of(value.length());

        Function<Integer, Optional<String>> g =
                length -> Optional.of("length=" + length);

        Optional<String> source = Optional.of("Java");

        // Monad associativity
        assert source.flatMap(f).flatMap(g)
                .equals(source.flatMap(
                        text -> f.apply(text).flatMap(g)
                ));

        // Monad left identity
        assert Optional.of("Java").flatMap(f)
                .equals(f.apply("Java"));

        // Counterexample: map composition fails arbitrarily with null.
        Function<String, String> returnsNull = ignored -> null;
        Function<String, String> repairsNull =
                text -> text == null ? "fallback" : text;

        assert !source.map(returnsNull).map(repairsNull)
                .equals(source.map(
                        returnsNull.andThen(repairsNull)
                ));
    }
}
```

**Limitation of this kind of test:** A finite set of examples cannot prove a law for **every** Java function. Tests catch bugs and document design assumptions; general claims still rest on API contracts and valid value domains.

If using *property-based testing*, generate many values and restrict functions to the defined domain. You cannot pass arbitrary null-returning, exception-throwing, side-effecting callbacks and demand pure algebraic laws to hold unconditionally.

## 16. Design Trade-offs: What Optional Helps With and What It Does Not

| Benefit | Limitation to remember |
| --- | --- |
| Expresses **potentially missing** results directly in return types | Does not express why data is missing |
| `map`/`flatMap` reduce repetitive `null` checks | `map` and `flatMap` differ when a mapper returns null |
| Composes lookup, validation, and transformation steps | Callbacks throwing exceptions or having side effects do not become pure |
| `or` and `orElseGet` express conditional fallbacks | Suppliers can still return null or cause effects |
| `Optional.stream` integrates with Stream API | `Stream.findFirst` rejects selected null elements |
| Supports Functor/Monad reasoning within valid function domains | `map` composition has counterexamples when transforms return null |
| Curbs null propagation across layers | Does not stop an `Optional` reference itself from being null |
| Can make APIs clearer | Should not be defaulted into every field, parameter, or collection |

### 16.1. When Not to Use Optional?

- **Required fields always having a value:** use non-null types with validation rather than `Optional` just to dodge contract checks.
- **Values that may be absent for multiple distinct reasons:** consider a richer result type instead of merging all causes into empty.
- **JavaBean, ORM, or serialization objects with existing conventions:** check compatibility rather than placing `Optional` in every field. `Optional` was designed primarily for **potentially absent return values**.
- **Lists of multiple results:** an empty `List<T>` usually suffices for "no elements"; `Optional<List<T>>` is needed only when **presence of the list itself** has independent meaning.
- **Primitive-heavy numeric code:** `OptionalInt`, `OptionalLong`, or `OptionalDouble` can avoid boxing, though their APIs are not identical to generic `Optional<T>`.

The key is choosing types that reveal **business intent**, rather than using `Optional` as a decorative wrapper around every value.

## 17. Common Misconceptions

**"Optional.of(null) creates an empty Optional."** Wrong. `Optional.of(null)` throws `NullPointerException`; use `ofNullable` if null is an allowed input.

**"Optional.map always throws if the mapper returns null."** Wrong. `map` turns a null mapper return into `Optional.empty()` when the mapper is invoked.

**"Optional.flatMap also turns a null mapper return into empty."** Wrong. `flatMap` requires the mapper to return a **non-null** Optional; if it returns null when invoked, it throws `NullPointerException`.

**"If Optional is empty, passing `map(null)` is harmless."** Wrong. `map` checks the mapper reference upfront and throws `NullPointerException` even when there is no value to map.

**"orElseGet always guarantees a non-null result."** Wrong. The Supplier can return `null`; `orElseGet` returns that exact value when the Optional is empty.

**"orElse and orElseGet both defer computing the fallback."** Wrong. `orElse`'s argument expression is evaluated eagerly by Java method-call rules; `orElseGet` invokes its Supplier only when needed.

**"Optional.map obeys the composition law for every Java Function."** Wrong. If `f` returns null and `g` handles null by returning a non-null value, `m.map(f).map(g)` differs from `m.map(f.andThen(g))`.

**"Optional.flatMap cannot fail because it models a Monad."** Wrong. A mapper can still throw exceptions or violate its contract by returning a null Optional.

**"Passing law checks on a few values proves the laws always hold."** Wrong. You must state the function domain, purity, non-null conditions, and what equivalence means.

**"Optional.empty always means the customer was not found."** Wrong. It may also come from a failed filter or a mapper returning null. Causes are merged unless modeled separately.

**"findFirst turns a leading null element into empty."** Wrong. When the selected element is null, `findFirst` throws `NullPointerException`.

**"With Optional, null can no longer exist in the program."** Wrong. Java still allows null Optional references, callbacks can return null, and some fallback methods can return null outward.

## 18. Practice Exercises

### Exercise 1 — Fill in the Exact Outcomes

Predict the results or exceptions:

```java
Optional<String> a = Optional.ofNullable(null);
Optional<String> b = Optional.of("x").map(v -> null);
Optional<String> c = Optional.empty().flatMap(v -> null);
String d = Optional.<String>empty().orElse(null);

// These lines throw exceptions if uncommented:
// Optional<String> e = Optional.of(null);
// Optional<String> f = Optional.of("x").flatMap(v -> null);
// Optional<String> g = Optional.<String>empty().map(null);
```

**Answer hint:** `a`, `b`, and `c` are all `Optional.empty()`; `d` is `null`. Expressions `e`, `f`, and `g` throw `NullPointerException`, yet **for different reasons and at different moments**.

### Exercise 2 — Verifying Functor Composition

Given:

```java
Function<String, String> f = text -> null;
Function<String, String> g =
        text -> text == null ? "DEFAULT" : text + "!";

Optional<String> source = Optional.of("A");
```

Evaluate `source.map(f).map(g)` and `source.map(f.andThen(g))`. Write out the step-by-step trace rather than relying only on output. Then change `f` to a function **always returning a non-null String**, such as `String::strip`, and explain why the counterexample no longer applies.

### Exercise 3 — Valid `flatMap` Mapper

A legacy API `String findCityNullable(String id)` returns `null` when not found. Write:

```java
Optional<String> findCity(String id)
```

using `Optional.ofNullable`. Then compose it with an `Optional<Customer>` via `flatMap` without ever returning a `null` Optional.

### Exercise 4 — Checking Monad Associativity

Define two functions:

```java
Function<String, Optional<Integer>> parsePositive;
Function<Integer, Optional<String>> formatNonZero;
```

where `parsePositive` returns empty when the string is not a valid positive integer and `formatNonZero` returns empty when the input is 0. Compare:

```java
source.flatMap(parsePositive).flatMap(formatNonZero);

source.flatMap(value ->
        parsePositive.apply(value).flatMap(formatNonZero)
);
```

Test valid input, invalid input, and `Optional.empty()`. Ensure functions return **valid Optionals** on every branch; if the parser uses exceptions, handle them at the parse boundary according to a clear contract.

### Exercise 5 — `orElse` vs `orElseGet`

A function `loadDefaultProfile()` performs an expensive query. Why does `optional.orElse(loadDefaultProfile())` still invoke the function when `optional` is present? Rewrite with `orElseGet`, and explain when `or` is more suitable.

### Exercise 6 — Distinguishing Absence and Failure

Starting from `OptionalNullContractsDemo`, propose a result type with three states:

1. Customer not found.
2. Customer found, but city missing.
3. Valid city found.

You may use a `sealed interface` in Java 17 or a custom `Result` type. Explain why `Optional<String>` cannot represent all three states without losing information.

### Exercise 7 — Writing Property Tests

Write tests for `map(Function.identity())` and `flatMap(Optional::of)` across a set of present and empty `Optional<String>` values. Add the null composition counterexample and document the **function-domain preconditions**. Why should you not use `==` to compare Optionals?

### Self-Check Question

**Can every `optional.map(f).map(g)` expression be refactored into `optional.map(f.andThen(g))` based on the Functor composition law?**

**No.** In Java, `Optional.map` turns null results into empty immediately after each step, whereas `Function.andThen` can pass null from `f` into `g` before `Optional.map` inspects the final result. Apply this substitution only after confirming the functions' contracts—especially null returns, exceptions, and side effects.

## 19. Summary

`Optional` helps represent potentially missing data and compose processing steps in functional style, yet it **does not eliminate Java's `null` semantics**. `of` rejects null; `ofNullable` turns null into empty; `map` converts **a null mapper result** into empty; `flatMap` requires **the mapper to return a non-null Optional**; and some fallback methods can let null back out into the program.

When checking Functor and Monad laws, the decisive factor is the **valid function domain**. With pure functions that never return out-of-contract nulls and introduce no hidden effects, `Optional` supports reasoning via identity, composition, and associativity effectively. However, if arbitrary Java `Function`s are allowed to return null, **Functor composition on `Optional.map` has concrete counterexamples**, so laws must never be applied mechanically.

Handle nullable data at boundaries, preserve domain invariants, use `Optional.empty()` for valid absence, and model errors explicitly when causes must be distinguished. Done that way, `Optional` keeps code readable while ensuring compositions remain meaningful and verifiable.
