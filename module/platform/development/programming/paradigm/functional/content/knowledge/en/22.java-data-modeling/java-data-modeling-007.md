# Building Optional and Error-Carrying Result Types with Records and Sealed Interfaces

## 1. Why Model "Potentially Missing" and "Potentially Failing" as Data Types?

In a Java application, not every computation yields the desired value. Looking up an account may find **nothing**; parsing a number may be **invalid**; checking an order may be **rejected** with a specific error code. A familiar habit is returning `null` or throwing an exception:

```java
static Integer parseQuantity(String text) {
    try {
        return Integer.valueOf(text);
    } catch (NumberFormatException ex) {
        return null;
    }
}
```

This is short, yet has drawbacks: `null` gives no reason, callers easily forget to check it, and the return type `Integer` hides the possibility of absence. Using exceptions for routine validation errors can also tie normal business control flow to exception handling.

In Functional Programming, we can treat **success, absence, and failure as data**. Two general-purpose types are particularly helpful:

- **`Option<T>`:** holds a value `T` or holds no value.
- **`Result<T,E>`:** succeeds with `T` or fails with a typed error `E`.

```text
Option<T>
  ├── Some<T>(value)
  └── None<T>()

Result<T,E>
  ├── Ok<T,E>(value)
  └── Err<T,E>(error)
```

Since Java 17, **`record`** and **`sealed interface`** allow us to express these choices explicitly:

- `record` represents structured data, generating constructors, accessors, `equals`, `hashCode`, and `toString`.
- `sealed interface` restricts which types may directly implement the interface, making the model's branches **closed and enumerable**.
- Generic types let the same model work across many value and error types.
- `map`, `flatMap`, and `fold` chain steps functionally without repetitive branch checks.

This lesson belongs to the **Java Data Modeling** chapter of the **FUNCTIONAL_PROGRAMMING** module, connecting functional thinking at the language-modeling level: pure functions, immutable data, higher-order functions, composition, Functor/Monad, and separation of side effects. Primary examples target **Java 17 and later**; wherever pattern matching in `switch` appears, the Java 21 requirement is noted explicitly.

### Learning Outcomes

After this lesson, you should be able to:

1. Build `Option<T>` and `Result<T,E>` types with a **closed set of branches** and invariant-preserving constructors.
2. Use `fold` to handle all cases exhaustively, and build type-safe `map` and `flatMap`.
3. Distinguish business errors, missing values, `null`, and exceptions.
4. Design error codes with records/enums without losing information during transformations.
5. Recognize that records are immutable at the **field level**, not deeply immutable by default.
6. Apply these types to an I/O-free parsing, validation, and quoting pipeline.
7. Understand limits of Generics, Pattern Matching, Java's `Optional`, and asynchronous handling.
8. Write tests verifying Functor/Monad laws and boundary conditions.

## 2. Algebraic Data Types: Sum Types Instead of Implicit States

`Result<T,E>` is a **sum type**: a value belongs to **exactly one** of two possibilities.

```text
Result<T,E> = Ok(T) + Err(E)
```

The plus sign here is not arithmetic addition; it denotes a choice between branches.

A record holding both a value and an error as "both nullable" easily admits contradictory states:

```java
record WeakOutcome<T>(
    T value,
    String error
) {}
```

Such an object could be:

- `value != null` and `error == null`: looks like success.
- `value == null` and `error != null`: looks like failure.
- `value == null` and `error == null`: unclear meaning.
- `value != null` and `error != null`: both succeeded and failed?

With a sum type, the data structure directs users to **one specific branch**:

```text
Result<Order, Problem>
    ├── Ok<Order, Problem>(order)
    └── Err<Order, Problem>(problem)
```

This avoids an object simultaneously holding "success data" and "an error" without clear rules.

### 2.1. Product Types Inside Each Branch

A `record` such as:

```java
record Problem(String field, String code) {}
```

bundles **both fields** into a single value. This is a **product type**: one value composed of multiple components.

Combining product types in the branches with a sum type at the outer layer expresses:

```text
Result<Order, Problem>

= choice between
  ├── Order(sku, quantity)
  └── Problem(field, code)
```

Modeling clarifies data meaning before writing control-flow conditions.

## 3. What Do `record` and `sealed interface` Provide?

### 3.1. `record`: Structured Data, Not Universal Immutability

```java
record Customer(String id, String email) {}

Customer customer =
    new Customer("C-001", "c@example.test");

System.out.println(customer.id());
System.out.println(customer.email());
```

Records automatically provide accessors `id()` and `email()`, the canonical constructor, component-based `equals`/`hashCode`, and `toString`. Record component fields are `private final`, so they cannot be reassigned after construction.

However, if a component is a `List` or mutable object, records **do not deep-copy or freeze** that object. We address this separately in the immutability section.

### 3.2. `sealed interface`: Restricting Permitted Branches

```java
sealed interface Choice
    permits Choice.Yes, Choice.No {

    record Yes() implements Choice {}
    record No() implements Choice {}
}
```

Only types listed in `permits` may **directly** implement `Choice`. Here `Yes` and `No` are records and thus implicitly `final`; external code cannot add a third branch merely by writing `implements Choice`.

In Java, a class directly extending/implementing a sealed type must declare `final`, `sealed`, or `non-sealed` as appropriate; records are implicitly `final` so no extra modifier is required.

### 3.3. Limits of Sealed Types

A sealed interface guarantees **the direct branch set is closed** as declared. If a branch is `non-sealed`, further subclasses can be opened from it. Thus you cannot assume "every sealed interface in the world has only a handful of runtime classes" without checking each permitted branch.

In both models of this lesson, we keep **every branch as a final record**, tightly controlling the actual variants.

## 4. Complete Implementation of `Option<T>` with Two Records

We choose a clear contract: `Some` **rejects `null`**, while `None` represents absence. Instead of using `null` as a signal, the type forces callers to distinguish branches.

### 4.1. `Option.java` (Java 17)

```java
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Supplier;

public sealed interface Option<T>
    permits Option.Some, Option.None {

    // Branch by type: missing or present.
    <R> R fold(
        Supplier<? extends R> onNone,
        Function<? super T, ? extends R> onSome
    );

    // Transform inner value while preserving presence/absence.
    default <U> Option<U> map(
        Function<? super T, ? extends U> mapper
    ) {
        Objects.requireNonNull(mapper, "mapper");

        return fold(
            Option::none,
            value -> Option.some(mapper.apply(value))
        );
    }

    // Chain a step also returning Option, avoiding Option<Option<U>>.
    default <U> Option<U> flatMap(
        Function<? super T, ? extends Option<U>> next
    ) {
        Objects.requireNonNull(next, "next");

        return fold(
            Option::none,
            value -> Objects.requireNonNull(
                next.apply(value),
                "flatMap result"
            )
        );
    }

    default boolean isPresent() {
        return fold(() -> false, value -> true);
    }

    default T orElse(T fallback) {
        return fold(() -> fallback, Function.identity());
    }

    default T orElseGet(Supplier<? extends T> fallback) {
        Objects.requireNonNull(fallback, "fallback");
        return fold(fallback, Function.identity());
    }

    static <T> Option<T> some(T value) {
        return new Some<>(value);
    }

    static <T> Option<T> none() {
        return new None<>();
    }

    static <T> Option<T> fromNullable(T value) {
        return value == null ? none() : some(value);
    }

    record Some<T>(T value) implements Option<T> {
        public Some {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <R> R fold(
            Supplier<? extends R> onNone,
            Function<? super T, ? extends R> onSome
        ) {
            Objects.requireNonNull(onNone, "onNone");
            Objects.requireNonNull(onSome, "onSome");
            return onSome.apply(value);
        }
    }

    record None<T>() implements Option<T> {
        @Override
        public <R> R fold(
            Supplier<? extends R> onNone,
            Function<? super T, ? extends R> onSome
        ) {
            Objects.requireNonNull(onNone, "onNone");
            Objects.requireNonNull(onSome, "onSome");
            return onNone.get();
        }
    }
}
```

**Important convention:** `fold` in both branches validates that callbacks are non-null, yet **only executes the callback matching the active branch**. Thus `Option.none().map(f)` does not invoke `f`, and `orElseGet` invokes the supplier only when absent.

### 4.2. Why Are the Records Nested?

Here `Some` and `None` are declared as member types of `Option`. Callers can refer to `Option.Some<T>` and `Option.None<T>` while publishing a single `Option.java` file.

Member record types are **implicitly static**. They hold no enclosing `Option` instance reference and can declare their own type parameter `<T>`. Nesting also keeps the value variants cleanly grouped under `Option`.

### 4.3. Using Factories Instead of Direct Record Construction

```java
Option<Integer> found = Option.some(42);
Option<Integer> missing = Option.none();

System.out.println(found);   // Some[value=42]
System.out.println(missing); // None[]

System.out.println(found.isPresent());   // true
System.out.println(missing.isPresent()); // false
```

The `some`/`none` factories centralize creation policy; callers usually need not construct records directly. However, since `Some` and `None` are public types nested inside a public interface, callers can still construct them directly. If a production API must lock down all construction paths, design visibility and file layout accordingly; `sealed interface` **does not automatically make a record's public constructor private**.

### 4.4. Handling `null` Intentionally

```java
Option<String> a = Option.fromNullable("hello");
Option<String> b = Option.fromNullable(null);

// a is Some("hello").
// b is None.

// Option.some(null) throws NullPointerException.
```

The non-null contract prevents ambiguous `Some(null)` states: does that mean "present with null" or "absent"? Here we intentionally **use only `None` to represent missing data**.

If a business domain truly must distinguish "a value explicitly set to null" from "missing value," design a separate model instead of quietly removing the null check in `Some`.

## 5. What Do `Option.map` and `Option.flatMap` Express?

### 5.1. `map` Accepts an Ordinary Transformation

```java
Option<String> raw = Option.some("  Java  ");

Option<String> normalized = raw.map(
    text -> text.trim().toLowerCase()
);

System.out.println(normalized);
// Some[value=java]
```

`map` transforms the value only in `Some`; for `None`, absence is preserved.

```java
Option<Integer> none = Option.none();

Option<Integer> doubled =
    none.map(value -> value * 2);

// doubled is None[]; callback never runs.
```

### 5.2. When the Callback Itself Returns `Option`

Suppose a step accepts only non-blank strings:

```java
static Option<String> nonBlank(String text) {
    String value = text.trim();

    return value.isEmpty()
        ? Option.none()
        : Option.some(value);
}
```

Calling `map` with a callback returning `Option` produces two layers:

```java
Option<String> raw = Option.some("  hello  ");

Option<Option<String>> nested = raw.map(
    text -> nonBlank(text)
);
```

When chaining steps that may themselves be absent, use `flatMap`:

```java
Option<String> result = raw.flatMap(
    text -> nonBlank(text)
);

// Some[value=hello]
```

Formula:

```text
map:
    Option<A> + (A → B)
       → Option<B>

flatMap:
    Option<A> + (A → Option<B>)
       → Option<B>
```

`flatMap` keeps one `Option` layer, without collapsing unrelated context layers like `Result<Option<T>,E>`. Those layers may each carry distinct business meaning.

### 5.3. `fold` Handles Both Branches Exhaustively

```java
Option<String> maybeEmail = Option.none();

String display = maybeEmail.fold(
    () -> "No email provided",
    email -> "Email: " + email
);

System.out.println(display); // No email provided
```

Unlike `orElse`, `fold` lets both branches produce results via **two different computations**. It also implements `map`/`flatMap` cleanly without generic casts or manual `instanceof` checks at every call site.

## 6. Why Is `fold` Useful on Java 17?

In Java 17, records and sealed interfaces are standard features. However, **pattern matching for `switch` over sealed hierarchies** only became standard in Java 21. If code must run on Java 17 without preview flags, `fold` provides safe, easy-to-test exhaustive branching.

```java
static String label(Option<Integer> option) {
    return option.fold(
        () -> "no value",
        number -> "value: " + number
    );
}
```

No unsafe casts are needed. `fold` turns branching into a **higher-order function**: both branches are passed as typed callbacks.

### 6.1. `instanceof` Handling Has Generic Limitations

Java 17 supports pattern matching for `instanceof`:

```java
static String describe(Option<?> value) {
    if (value instanceof Option.Some<?> some) {
        return "Some: " + some.value();
    }

    return "None";
}
```

At runtime, the generic parameter `T` undergoes **type erasure**. Hence, when testing an unknown generic value, `Option.Some<?>` is appropriate; you cannot arbitrarily write `instanceof Option.Some<String>` to test an object's type argument at runtime.

Manually casting `Some<?>` to `Some<T>` everywhere introduces unchecked warnings and bugs. Centralizing branching inside `fold` frees callers from repeating those casts.

### 6.2. Java 21: `switch` Over Sealed Branches

From Java 21, pattern matching for `switch` offers a more direct style:

```java
// Example requires Java 21 or later:
static String describe(Option<?> option) {
    return switch (option) {
        case Option.Some<?> some ->
            "Present: " + some.value();
        case Option.None<?> none ->
            "Missing";
    };
}
```

Because `Option` is sealed and its records are listed, the compiler can verify exhaustiveness. `null` remains a separate case if input references may be null: `sealed` **does not prevent an `Option<?>` variable from holding `null`**. Under a non-null contract, check at the boundary or handle `null` explicitly.

**Version note:** Do not copy this `switch` into a non-preview Java 17 project expecting it to compile. Main examples in this lesson use `fold` and work on Java 17.

## 7. Complete Implementation of `Result<T,E>`

`Option` only expresses presence/absence. To know **why** an operation failed, use `Result<T,E>`, where `E` can be a `String`, `enum`, or structured `record`.

### 7.1. `Result.java` (Java 17)

```java
import java.util.Objects;
import java.util.function.Function;

public sealed interface Result<T, E>
    permits Result.Ok, Result.Err {

    <R> R fold(
        Function<? super E, ? extends R> onError,
        Function<? super T, ? extends R> onSuccess
    );

    default <U> Result<U, E> map(
        Function<? super T, ? extends U> mapper
    ) {
        Objects.requireNonNull(mapper, "mapper");

        return fold(
            Result::err,
            value -> Result.ok(mapper.apply(value))
        );
    }

    default <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> next
    ) {
        Objects.requireNonNull(next, "next");

        return fold(
            Result::err,
            value -> Objects.requireNonNull(
                next.apply(value),
                "flatMap result"
            )
        );
    }

    default <F> Result<T, F> mapError(
        Function<? super E, ? extends F> mapper
    ) {
        Objects.requireNonNull(mapper, "mapper");

        return fold(
            error -> Result.err(mapper.apply(error)),
            Result::ok
        );
    }

    default boolean isOk() {
        return fold(error -> false, value -> true);
    }

    static <T, E> Result<T, E> ok(T value) {
        return new Ok<>(value);
    }

    static <T, E> Result<T, E> err(E error) {
        return new Err<>(error);
    }

    record Ok<T, E>(T value) implements Result<T, E> {
        public Ok {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(onError, "onError");
            Objects.requireNonNull(onSuccess, "onSuccess");
            return onSuccess.apply(value);
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        public Err {
            Objects.requireNonNull(error, "error");
        }

        @Override
        public <R> R fold(
            Function<? super E, ? extends R> onError,
            Function<? super T, ? extends R> onSuccess
        ) {
            Objects.requireNonNull(onError, "onError");
            Objects.requireNonNull(onSuccess, "onSuccess");
            return onError.apply(error);
        }
    }
}
```

Contract of this example:

- `Ok` and `Err` reject `null`.
- `Result.ok(value)` represents success.
- `Result.err(error)` represents failure with a typed error.
- `map` transforms `Ok` and preserves `Err`.
- `flatMap` chains a step returning `Result` with the same error type `E`; `Err` skips the callback.
- `mapError` transforms the error type while preserving success values.
- `fold` forces callers to handle both branches.

We deliberately keep `flatMap`'s return type as `Result<U,E>` with the same `E`. An FP library might offer a more flexible variant unifying `E1` and `E2` at the cost of heavier signatures. This example prioritizes clear type relationships.

### 7.2. Quick Branch Check

```java
Result<Integer, String> good = Result.ok(8);
Result<Integer, String> bad = Result.err("invalid_number");

Result<Integer, String> doubled =
    good.map(n -> n * 2);

Result<Integer, String> unchanged =
    bad.map(n -> n * 2);

System.out.println(doubled);
// Ok[value=16]

System.out.println(unchanged);
// Err[error=invalid_number]
```

Only `Ok` runs the multiplication. `Err` is preserved across `map`.

### 7.3. Handling Errors into a Common Return Type

```java
static String toMessage(Result<Integer, String> result) {
    return result.fold(
        error -> "Error: " + error,
        value -> "Success: " + value
    );
}
```

`fold` returns a `String` from both branches. To return an HTTP response or view model, substitute the appropriate result type as long as both callbacks return a common `R`.

## 8. `Result.map`, `flatMap`, and `mapError`

### 8.1. `map` Transforms Successful Results

```java
Result<Integer, String> parsed = Result.ok(12);

Result<String, String> label =
    parsed.map(n -> "quantity=" + n);

// Ok[value=quantity=12]
```

The callback `n -> ...` is pure if it depends solely on `n`; calling `map` does not ensure purity if the callback performs I/O or mutates shared state.

### 8.2. `flatMap` Chains Fallible Steps

```java
static Result<Integer, String> requireEven(int n) {
    return n % 2 == 0
        ? Result.ok(n)
        : Result.err("not_even");
}

static Result<Integer, String> half(int n) {
    return Result.ok(n / 2);
}

Result<Integer, String> result =
    Result.<Integer, String>ok(8)
        .flatMap(n -> requireEven(n))
        .flatMap(n -> half(n));

// Ok[value=4]
```

Using `map` to call `requireEven` would produce `Result<Result<Integer,String>,String>` — two nested `Result` layers.

### 8.3. `mapError` Converts Technical Errors to Domain Errors

```java
record ApiProblem(String code, String message) {}

Result<Integer, String> raw =
    Result.err("invalid_quantity");

Result<Integer, ApiProblem> described =
    raw.mapError(code ->
        new ApiProblem(code, "Invalid quantity")
    );

// Err[error=ApiProblem[...]]
```

`mapError` does not run when the result is `Ok`. It helps adapt **error structure**, but avoid using it to drop information needed for logging, retries, or user feedback.

### 8.4. Laws Do Not Permit Reordering Business Steps

`map` and `flatMap` obey composition laws when instances are valid and callbacks are pure. That does not mean you can swap **validating quantity** with **deducting stock**. Side-effecting steps must still execute in the required business and transactional order.

## 9. Designing Structured Error Types

Using `String` for `E` is easy to start with, yet larger systems need typed errors with codes and context.

```java
record Problem(
    String field,
    String code
) {
    Problem {
        java.util.Objects.requireNonNull(field);
        java.util.Objects.requireNonNull(code);
    }
}
```

Example:

```java
Problem invalidQuantity =
    new Problem("quantity", "invalid_positive_integer");

Problem missingProduct =
    new Problem("sku", "unknown_product");
```

Benefits of an error record:

- Contents can be compared via `equals`.
- Errors can be distinguished by `field` and `code`.
- Business logic need not parse message strings.
- Easy to add CSV row coordinates, request IDs, or UI metadata in a dedicated type.

### 9.1. Stable Error Codes Differ from Display Messages

Do not use full UI prose as error identifiers:

```text
"You did not enter a quantity" ← prone to change with UI copy edits

"invalid_quantity"             ← stable code for logic
```

The presentation layer can translate `Problem.code` into localized text, while tests and orchestration rely on stable codes.

### 9.2. `enum` or `record`?

When there is a fixed set of errors without extra context:

```java
enum ValidationCode {
    MISSING_SKU,
    INVALID_QUANTITY,
    OUT_OF_STOCK
}
```

When location or dynamic metadata is needed:

```java
record ValidationIssue(
    ValidationCode code,
    String field,
    int rowNumber
) {}
```

Both combine cleanly. `Result<T,ValidationIssue>` conveys **error kind** and **error context** across steps without exceptions.

### 9.3. Why Not Use `Throwable` for Every Kind of Error?

Distinguish clearly among:

- **Expected business failures:** invalid user quantity, nonexistent product, missing permission.
- **Environment errors:** network loss, timeouts, database unavailability.
- **Programming bugs:** invariant violations, invalid dereferences, implementation flaws.

Some environment errors can be represented as `Result` if the application manages them as data. However, do not force **every `Throwable`** into a generic business error that masks bugs. Define clear boundaries for exception translation, handled errors, and logging/monitoring.

## 10. Case Study: From Raw Request to a Pure Quote

Let us combine both constructs in a realistic workflow:

```text
RawOrder
   │ validateOrder
   ▼
Result<Order, Problem>
   │ flatMap(quoteOrder)
   ▼
Result<Quote, Problem>
```

Input is unvalidated data. Output is either a usable quote or a structured error code.

### 10.1. Domain Business Records

```java
import java.util.Objects;

record RawOrder(String sku, String quantity) {}

record Order(String sku, int quantity) {
    Order {
        Objects.requireNonNull(sku, "sku");

        if (!sku.matches("[A-Z0-9-]+") || quantity <= 0) {
            throw new IllegalArgumentException("Invalid Order");
        }
    }
}

record Product(
    String sku,
    long unitPriceVnd,
    int available
) {
    Product {
        Objects.requireNonNull(sku, "sku");

        if (
            !sku.matches("[A-Z0-9-]+") ||
            unitPriceVnd < 0 ||
            available < 0
        ) {
            throw new IllegalArgumentException("Invalid Product");
        }
    }
}

record Quote(
    String sku,
    int quantity,
    long totalVnd
) {
    Quote {
        Objects.requireNonNull(sku, "sku");

        if (quantity <= 0 || totalVnd < 0) {
            throw new IllegalArgumentException("Invalid Quote");
        }
    }
}
```

`RawOrder` may contain `null` or malformed data because it describes unvalidated input. `Order`, `Product`, and `Quote` are **validated domain data**, with constructors enforcing key invariants.

Having constructors throw `IllegalArgumentException` on invariant violations does not conflict with **normal validation** returning `Result.err`. We validate raw data first, then build domain types; constructor exceptions represent **programming bugs or contract violations** if callers bypass validation.

### 10.2. Parsing Quantity with Typed Errors

```java
static Result<Integer, Problem> parseQuantity(String raw) {
    if (
        raw == null ||
        !raw.matches("[1-9][0-9]*")
    ) {
        return Result.err(
            new Problem("quantity", "invalid_positive_integer")
        );
    }

    try {
        return Result.ok(Integer.parseInt(raw));
    } catch (NumberFormatException exception) {
        // Digits-only string exceeding int range.
        return Result.err(
            new Problem("quantity", "out_of_range")
        );
    }
}
```

This parser accepts only positive decimal strings without leading zeros. That is an **example policy**; another application might trim whitespace or accept different formats.

### 10.3. Validating SKU and Building `Order`

```java
static Result<Order, Problem> validateOrder(RawOrder raw) {
    if (raw == null) {
        return Result.err(
            new Problem("request", "missing_request")
        );
    }

    if (
        raw.sku() == null ||
        !raw.sku().matches("[A-Z0-9-]+")
    ) {
        return Result.err(
            new Problem("sku", "invalid_sku")
        );
    }

    return parseQuantity(raw.quantity())
        .map(quantity -> new Order(raw.sku(), quantity));
}
```

`map` fits the `Order` creation step because `new Order(...)` returns **an `Order`**, not a `Result`. If parsing fails, the callback does not run.

An out-of-range `quantity` error keeps its `field/code`. `Order`'s constructor re-checks invariants to protect objects if other code constructs it directly.

### 10.4. Looking Up Product, Checking Stock, and Calculating Total

```java
import java.util.Map;

static Result<Quote, Problem> quoteOrder(
    Order order,
    Map<String, Product> catalog
) {
    Product product = catalog.get(order.sku());

    if (product == null) {
        return Result.err(
            new Problem("sku", "unknown_product")
        );
    }

    if (order.quantity() > product.available()) {
        return Result.err(
            new Problem("quantity", "out_of_stock")
        );
    }

    try {
        long total = Math.multiplyExact(
            product.unitPriceVnd(),
            (long) order.quantity()
        );

        return Result.ok(
            new Quote(order.sku(), order.quantity(), total)
        );
    } catch (ArithmeticException exception) {
        return Result.err(
            new Problem("totalVnd", "amount_overflow")
        );
    }
}
```

This function assumes `catalog` is a valid snapshot not mutated by other threads during calculation. `Math.multiplyExact` ensures `long` overflow is never silently accepted.

**Note:** Checking inventory on snapshot data **is not a stock-reservation transaction**. When actually placing an order, conditional updates, transactions, or consistency mechanisms are needed in the I/O layer.

### 10.5. Chaining the Pipeline with `flatMap`

```java
Map<String, Product> catalog = Map.of(
    "BOOK", new Product("BOOK", 120_000L, 5),
    "PEN", new Product("PEN", 15_000L, 20)
);

RawOrder input = new RawOrder("BOOK", "2");

Result<Quote, Problem> outcome =
    validateOrder(input)
        .flatMap(order -> quoteOrder(order, catalog));

System.out.println(outcome);
// Ok[value=Quote[sku=BOOK, quantity=2, totalVnd=240000]]
```

Other scenarios:

| Input | Expected Result |
| --- | --- |
| `RawOrder("BOOK","2")` | `Ok(Quote("BOOK",2,240000))` |
| `RawOrder("BOOK","0")` | `Err(Problem("quantity","invalid_positive_integer"))` |
| `RawOrder("MISSING","1")` | `Err(Problem("sku","unknown_product"))` |
| `RawOrder("BOOK","9")` | `Err(Problem("quantity","out_of_stock"))` |
| `RawOrder(null,"2")` | `Err(Problem("sku","invalid_sku"))` |

If `validateOrder` fails, `quoteOrder` **does not run**, matching the fail-fast behavior of the Result Monad. If the product is missing, stock checking and multiplication do not execute.

### 10.6. Must Every Conditional Become `flatMap`?

No. Inside `quoteOrder`, typed `if` statements are clear, perform no I/O, and return `Result` on error paths. Forcing every `if` into a separate Monad call can make simple problems harder to read.

**Good design** applies abstractions where they reduce boilerplate checking or express intent clearly, not to avoid imperative syntax at all costs.

## 11. Choosing `Option` vs. `Result` by Information Retained

Consider three outcomes when looking up a customer:

1. Customer exists.
2. Query succeeded, customer not found.
3. Query failed due to missing permissions or connection drop.

`Option<Customer>` represents the first two states (present/absent), yet cannot express the third if error causes are needed.

`Result<Customer, Problem>` can return `Err("not_found")` or `Err("forbidden")`. However, some designs treat "not found" as a normal query result rather than an error.

In that case, nest them:

```text
Result<Option<Customer>, Problem>
    ├── Ok(Some(customer))  : found
    ├── Ok(None)            : query succeeded, not found
    └── Err(problem)        : query failed
```

### 11.1. Query Example Over Existing Data

```java
record Customer(String id, String name) {}

static Option<Customer> findCustomer(
    java.util.List<Customer> customers,
    String id
) {
    for (Customer customer : customers) {
        if (customer.id().equals(id)) {
            return Option.some(customer);
        }
    }

    return Option.none();
}
```

`findCustomer` is pure assuming the list and `Customer` instances are immutable snapshots. It avoids framing "not found" as an error when absence is normal.

### 11.2. Mapping Across Two Layers

Suppose a query returns `Result<Option<Customer>,Problem>`. We want the customer's name while preserving success/error/absence:

```java
Result<Option<Customer>, Problem> found =
    Result.ok(
        Option.some(new Customer("C-01", "Lan"))
    );

Result<Option<String>, Problem> names =
    found.map(optionalCustomer ->
        optionalCustomer.map(Customer::name)
    );

// Ok(Some("Lan"))
```

Two `map` calls keep both `Result` and `Option` layers intact because each layer carries **a distinct meaning**. Do not flatten all errors into `None` for "simplicity" if the application must distinguish not found from unauthorized.

### 11.3. Layer Order Cannot Be Swapped Arbitrarily

`List<Option<T>>` describes a list with potentially missing elements. `Option<List<T>>` describes **having or lacking the entire list**.

Likewise, `Result<Option<T>,E>` differs from `Option<Result<T,E>>`: the latter can represent **no result evaluated yet**, and once evaluated, either success or error. Choose context nesting to match actual domain states.

## 12. Functor Laws for `map`

Any abstraction claiming to be a Functor must satisfy two laws under an appropriate equivalence relation.

### 12.1. Identity

```text
map(identity, fa) = fa
```

Example with `Option`:

```java
Option<Integer> value = Option.some(10);

Option<Integer> same =
    value.map(java.util.function.Function.identity());

// same has equivalent contents to value.
```

### 12.2. Composition

For `f: A → B` and `g: B → C`:

```text
map(g, map(f, fa)) = map(g ∘ f, fa)
```

```java
Option<Integer> value = Option.some(5);

Option<Integer> separate =
    value.map(n -> n + 1)
         .map(n -> n * 2);

Option<Integer> combined =
    value.map(n -> (n + 1) * 2);

// Both are Some(12).
```

Practical condition: callbacks should be pure and neither throw exceptions nor mutate external state in ways that break equivalence under refactoring.

**Object identity limit:** two records with identical contents may be distinct object instances. Use `equals` to check value contracts, never `==`, when testing Functor laws.

## 13. Three Monad Laws for `flatMap`

With `M` as `Option` or `Result`, `of` as `some`/`ok`, and `flatMap` defined per branch:

### 13.1. Left Identity

```text
flatMap(of(a), f) = f(a)
```

```java
java.util.function.Function<Integer, Option<Integer>> f =
    n -> n % 2 == 0
        ? Option.some(n / 2)
        : Option.none();

Option<Integer> left =
    Option.some(8).flatMap(f);

Option<Integer> right = f.apply(8);

// Both sides are Some(4).
```

### 13.2. Right Identity

```text
flatMap(m, of) = m
```

```java
Option<Integer> value = Option.some(7);

Option<Integer> same =
    value.flatMap(Option::some);

// Both sides have equivalent contents.
```

### 13.3. Associativity

```text
flatMap(flatMap(m,f),g)
    =
flatMap(m, a -> flatMap(f(a),g))
```

```java
java.util.function.Function<Integer, Option<Integer>> halve =
    n -> n % 2 == 0
        ? Option.some(n / 2)
        : Option.none();

java.util.function.Function<Integer, Option<String>> label =
    n -> Option.some("value=" + n);

Option<Integer> start = Option.some(8);

Option<String> left =
    start.flatMap(halve).flatMap(label);

Option<String> right =
    start.flatMap(n -> halve.apply(n).flatMap(label));

// Both are Some("value=4").
```

These laws govern **grouping** of chained operations; they do not permit reordering validation, querying, and persistence. `Result` stops early when a step returns `Err`—that is chaining semantics, not a database transaction.

## 14. Java Records Do Not Automatically Provide Deep Immutability

Records make component fields `final`, yet do not guarantee **referenced objects** are immutable.

```java
import java.util.ArrayList;
import java.util.List;

record Team(String id, List<String> members) {}

List<String> source = new ArrayList<>(List.of("An"));

Team team = new Team("T-01", source);

source.add("Binh");

System.out.println(team.members());
// [An, Binh]
```

`team`'s `members` component cannot be reassigned, yet the inner `List` changes via the `source` alias.

### 14.1. Protecting Structure with a Compact Constructor

```java
record SafeTeam(String id, List<String> members) {
    SafeTeam {
        java.util.Objects.requireNonNull(id, "id");
        members = List.copyOf(members);
    }
}
```

`List.copyOf` returns a structurally unmodifiable list decoupled from subsequent source additions/removals. It **rejects `null` elements** and does not deep-copy element objects.

```java
List<String> source = new ArrayList<>(List.of("An"));
SafeTeam safe = new SafeTeam("T-01", source);

source.add("Binh");

System.out.println(safe.members()); // [An]

// safe.members().add("Chi"); // UnsupportedOperationException
```

If `members` held `MutableMember` instead of `String`, both source and snapshot could still point to **the same `MutableMember`**. Deep immutability requires immutable element types or appropriate copying.

### 14.2. Applying This to `Option.some` and `Result.ok`

The two factories in this lesson **only check for `null`**; they do not automatically copy or freeze values:

```java
List<String> mutable = new ArrayList<>(List.of("A"));

Option<List<String>> wrapped =
    Option.some(mutable);

mutable.add("B");

// The inner Some still holds the mutated List.
```

If snapshot semantics are desired here:

```java
Option<List<String>> snapshot =
    Option.some(List.copyOf(mutable));
```

Note that this provides only a **list structure snapshot**. For mutable elements, apply appropriate protections.

**In short:** "immutable record" means **component fields cannot be reassigned**, not immutability across the entire heap object graph.

## 15. `sealed` Does Not Replace Validation

Different constructs guard different invariants:

- `sealed`: restricts **the set of subtypes**.
- `record`: provides data layout and accessors.
- `Objects.requireNonNull`: forbids a `null` component.
- Business validation: checks quantity, SKU, monetary range, account state.
- Ownership/snapshots: prevents data from being mutated through aliases.

For instance, a `Some` wrapping an `Order` with negative quantity is prevented by `Order`'s constructor if using the model above. Yet `Some<T>` **knows nothing** about invariants of arbitrary `T`, nor should it enforce domain rules for every type.

This is a key reason to **layer responsibilities**: domain records guard valid structures; `Result` represents validation failure; services/business cores compose steps in order.

## 16. Generic Variance and Java Type System Limits

`Option<T>` and `Result<T,E>` are generic types. Java generics are **invariant** by default:

```java
Option<Integer> ints = Option.some(1);

// Does not compile:
// Option<Number> numbers = ints;
```

Even though `Integer extends Number`, `Option<Integer>` does not extend `Option<Number>`.

### 16.1. Using Wildcards to Accept Compatible Types

```java
static void printPresent(
    Option<? extends Number> value
) {
    String text = value.fold(
        () -> "missing",
        number -> "number=" + number
    );

    System.out.println(text);
}

printPresent(Option.some(12));
printPresent(Option.some(3.5));
```

`Option<? extends Number>` lets you read a value as `Number`. Wildcards do not mean you can insert arbitrary `Number`s into any such container.

### 16.2. Why Do Callback Signatures Use `? super T` and `? extends U`?

In `map`:

```java
Function<? super T, ? extends U>
```

- `? super T` lets the callback accept a supertype of `T`, because the function consumes `T`.
- `? extends U` lets the callback return a subtype compatible with `U`, because the function produces `U`.

This applies the **PECS** principle: Producer Extends, Consumer Super. Choosing appropriate wildcards makes APIs more flexible while preserving type safety.

### 16.3. Type Erasure at Runtime

You cannot use `instanceof Option.Some<String>` as a runtime check for the exact `String` type argument, as generic type parameters are erased at runtime. Use wildcards/patterns appropriately or keep branching inside `fold`.

### 16.4. `Result.flatMap` Intentionally Does Not Unify Error Types

The signature:

```java
<U> Result<U, E> flatMap(
    Function<? super T, ? extends Result<U, E>> next
)
```

requires the next step to use the same error type `E`. If one step returns `Result<U,DatabaseError>` while the first returns `Result<T,ValidationError>`, they do not align directly.

Design options:

1. **Standardize errors** into a common domain type like `Problem` before chaining.
2. Use `mapError` to convert the sub-step's error to the common type.
3. Build a richer abstraction if unifying disparate error types is truly needed.

This lesson chooses **one structured error type** to keep pipelines readable.

## 17. Comparing Custom `Option<T>` with `java.util.Optional<T>`

Java already provides `Optional<T>` in the standard library:

```java
import java.util.Optional;

Optional<String> builtIn =
    Optional.ofNullable(null);

Optional<String> normalized =
    Optional.of("  Java  ")
        .map(String::trim)
        .filter(text -> !text.isBlank());
```

There is rarely a need to build a custom `Option` in production Java apps. `Optional` already includes `map`, `flatMap`, `filter`, `orElse`, `orElseGet`, and `ifPresent`.

| Criterion | Standard `Optional<T>` | Lesson's `Option<T>` |
| --- | --- | --- |
| Purpose | Presence/absence of one value | Presence/absence of one value |
| In JDK | Yes | Custom-defined |
| Exposes `Some`/`None` variants | Does not expose extendable/matchable variant classes like this example | Two sealed records |
| `map` when mapper returns `null` | Result becomes `Optional.empty()` | `Some` constructor throws NPE |
| `ofNullable` | Yes | `fromNullable` with matching null-conversion policy |
| General two-callback `fold` | No method with this exact name | Built into API |
| Java ecosystem integration | Broad | Depends on team and ecosystem |

**Important semantic detail:** `Optional.map` treats mapper outputs as nullable and yields empty on `null`, whereas our `Option.map` explicitly rejects `null` via `Some`'s constructor.

### 17.1. When Is Creating a Custom Type Worthwhile?

A custom `Option` type can be useful when:

- Learning how to model sum types and Functor/Monad laws.
- Following an internal domain/library standard unifying multiple result types.
- Needing named variant types with sealed hierarchies and pattern matching.
- Requiring operations or expressiveness absent from `Optional`.

If the need is simply "may be absent" without special policies, **evaluate standard `Optional` first**. Writing a custom `Option` and converting back and forth with `Optional` everywhere adds API friction without clear value.

## 18. Does the JDK Include a Standard `Result` Type?

Java 17/21 does not provide a standard generic `Result<T,E>` (`Ok`/`Err`) in `java.util` equivalent to this lesson's model. Exceptions (`try/catch`, checked/unchecked exceptions) are the long-standing built-in mechanism. Third-party libraries offer `Either`, `Try`, or `Result` with their own contracts.

If you write `Result` in a project, specify clearly:

- Is `Ok(null)` allowed?
- Is `Err(null)` allowed?
- How do `map`/`flatMap` handle exceptions thrown by callbacks?
- Are errors accumulated or fail-fast?
- Which APIs must translate checked exceptions into typed errors?
- Are deep immutability or serialization required?
- Are type parameters and variance policies needed on both success and error?

**Do not assume a type named `Result` works identically across libraries.** Always read the contract of the implementation in use.

## 19. `Result` Does Not Automatically Catch Exceptions

Consider:

```java
Result<Integer, String> value = Result.ok(5);

Result<Integer, String> transformed =
    value.map(n -> {
        if (n == 5) {
            throw new IllegalStateException("boom");
        }
        return n * 2;
    });
```

Here `IllegalStateException` **escapes as an exception**, rather than turning into `Err("boom")`. That matches our `map` implementation: it invokes the mapper and wraps its return value.

When a fallible operation is **part of normal business flow**, write a callback returning `Result` and use `flatMap`, or write an adapter translating specific exceptions into typed errors:

```java
static Result<Integer, Problem> safeParseInt(
    String input
) {
    try {
        return Result.ok(Integer.parseInt(input));
    } catch (NumberFormatException ex) {
        return Result.err(
            new Problem("value", "invalid_integer")
        );
    }
}
```

Catch only expected error types. Do not write `catch (Throwable)` turning every failure into "invalid data," as that masks critical errors and program bugs.

### 19.1. Checked Exceptions Need Clear Boundaries

If a `Function<T,R>` callback calls an API declaring `throws IOException`, Java requires handling or wrapping the checked exception because `Function.apply` does not declare `throws IOException`.

Options:

1. Handle at the I/O layer, returning `Result<T,IoProblem>`.
2. Use a dedicated functional interface declaring `throws` if the contract demands it.
3. Wrap in `UncheckedIOException` with clear handling rules.

Choose based on testing and operational goals, not merely to make a lambda compile.

## 20. Handling Collections: `List<Result<T,E>>` vs. `Result<List<T>,E>`

Given a list of strings to parse:

```java
java.util.List<String> texts =
    java.util.List.of("12", "bad", "7");

java.util.List<Result<Integer, Problem>> outcomes =
    texts.stream()
        .map(text -> safeParseInt(text))
        .toList();
```

`List<Result<Integer,Problem>>` keeps **per-element results**. If business logic requires "every element must succeed to produce the list of numbers," convert to:

```text
List<Result<T,E>>
    → Result<List<T>,E>
```

This transformation is commonly called **`sequence`**. When a callback both transforms and collects results, it is **`traverse`**.

### 20.1. Fail-Fast at the List Level

A straightforward Java 17 implementation loops sequentially and returns immediately on error. You could use `fold` and a local holder, though avoid obscuring the rule:

```java
static <A, B, E> Result<java.util.List<B>, E> traverse(
    java.util.List<A> input,
    java.util.function.Function<A, Result<B, E>> mapper
) {
    java.util.List<B> output = new java.util.ArrayList<>();

    for (A item : input) {
        Result<B, E> next = mapper.apply(item);

        // Extract both branches without unchecked casts.
        java.util.Optional<B> value = next.fold(
            error -> java.util.Optional.empty(),
            java.util.Optional::of
        );

        if (value.isEmpty()) {
            // Retrieve error via fold; success branch will not run.
            E error = next.fold(
                e -> e,
                ignored -> {
                    throw new IllegalStateException(
                        "Unreachable success branch"
                    );
                }
            );

            return Result.err(error);
        }

        output.add(value.get());
    }

    return Result.ok(java.util.List.copyOf(output));
}
```

This implementation handles both branches via `fold` without unchecked casts. It is somewhat roundabout because `fold` returns a unified type while the loop needs early exit. In real projects, you can:

- Provide a dedicated visitor on `Result`.
- Use Java 21 pattern `switch` on sealed variants.
- Use a library supporting `traverse`.
- Write a clear purpose-built function if full generality is unneeded.

The core idea is **the fail-fast contract**, not forcing every problem through one generic API.

### 20.2. Accumulating All Errors Differs from Fail-Fast

If 1,000 CSV rows have multiple errors, stopping at the first error forces users into tedious fix-and-retry loops. Instead, return a report:

```java
record IndexedProblem(
    int rowNumber,
    Problem problem
) {}

record BatchReport<T>(
    java.util.List<T> successes,
    java.util.List<IndexedProblem> failures
) {
    BatchReport {
        successes = java.util.List.copyOf(successes);
        failures = java.util.List.copyOf(failures);
    }
}
```

An accumulator can collect both groups, or return `Result<List<T>,List<IndexedProblem>>` when the policy is "any error fails the entire batch."

To **collect all independent errors**, use an **Applicative Validation** style with error-combining rules (e.g., list concatenation) rather than fail-fast `Result.flatMap`. Notably, you cannot accumulate errors from a computation whose **required dependent input failed to build**; distinguish independent checks from sequential dependent steps.

## 21. Asynchronous Results: `CompletableFuture<Result<T,E>>`

In Java, `CompletableFuture<T>` represents a value that may arrive later. Combined with `Result`:

```text
CompletableFuture<Result<T,E>>
```

there are **two context layers**:

1. `CompletableFuture` can complete normally or exceptionally.
2. When completed normally, `Result` can be `Ok` or `Err`.

### 21.1. Transforming Values While Preserving Business Errors

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Result<Integer, Problem>> future =
    CompletableFuture.completedFuture(
        Result.ok(42)
    );

CompletableFuture<Result<String, Problem>> labeled =
    future.thenApply(result ->
        result.map(n -> "value=" + n)
    );

// On join(): Ok("value=42").
```

If the inner `Result` is `Err`, `map` preserves the error; if the `CompletableFuture` completed exceptionally, `thenApply`'s success callback **never runs**.

### 21.2. `Result.err` Does Not Mean `CompletableFuture` Failed

```java
CompletableFuture<Result<Integer, Problem>> businessError =
    CompletableFuture.completedFuture(
        Result.err(new Problem("sku", "not_found"))
    );

CompletableFuture<Result<Integer, Problem>> transportError =
    CompletableFuture.failedFuture(
        new java.io.IOException("network")
    );
```

`businessError` is a `CompletableFuture` completing **normally** with an error `Result`. `transportError` is a `CompletableFuture` completing **exceptionally**. They differ in handling, retries, and observability.

To normalize infrastructure errors into `Result`, add a `handle`/`exceptionally` or `try/catch` boundary with explicit policy. Do not treat every exceptional completion as a `Problem` validation error, or you risk losing infrastructure diagnostics.

### 21.3. `thenApply` vs. `thenCompose`

`thenApply` maps a value `T` to `U`. If the callback returns a `CompletableFuture`, it produces nested futures. `thenCompose` chains a step **that also returns a future**.

```java
CompletableFuture<Integer> first =
    CompletableFuture.completedFuture(5);

CompletableFuture<Integer> doubled =
    first.thenCompose(n ->
        CompletableFuture.completedFuture(n * 2)
    );

// On join(): 10
```

This illustrates composing asynchronous contexts. **There is no need** to build a general Monad just to use `thenCompose` properly; prefer standard Java tools when their contracts fit.

## 22. Boundary Between Pure Functions and I/O

`Option` and `Result` are data values; they do not make I/O pure. A function querying a repository, database, clock, or network still has effects even if it returns `Result`.

A practical architecture:

```text
HTTP / CLI / Scheduler
         │
         ▼
I/O Orchestration
  - read data
  - normalize infra errors
  - build reliable snapshots
         │
         ▼
Functional core
  - parseQuantity
  - validateOrder
  - quoteOrder
  - Option / Result / record
         │
         ▼
I/O Orchestration
  - persist or reject request
  - log / send response
```

The business functions in our example take fixed inputs and return new values or structured errors. They do not mutate the input `Map`, emit events, or read global state.

If inventory must subsequently be **decremented**, do so inside an appropriate transaction or consistent API. Returning `Result.err` **does not roll back** prior side effects.

### 22.1. Keep I/O Out of `map` Callbacks for Algebraic Reasoning

```java
// This callback has a side effect:
Result<Integer, Problem> logged =
    Result.<Integer, Problem>ok(5)
        .map(n -> {
            System.out.println("processing " + n);
            return n * 2;
        });
```

This runs, yet logging becomes coupled to when `map` executes; refactoring or caching alters observable behavior. To capture audit details inside the core, return a record holding **both the value and intended events**, letting the I/O layer record them.

## 23. Modeling Business States with Sealed Hierarchies

`Option` and `Result` exemplify a broader pattern: **using sealed interfaces to express valid system states**.

Order status example:

```java
sealed interface OrderStatus
    permits OrderStatus.Pending,
            OrderStatus.Paid,
            OrderStatus.Cancelled {

    record Pending() implements OrderStatus {}

    record Paid(String transactionId)
        implements OrderStatus {
        Paid {
            java.util.Objects.requireNonNull(transactionId);
        }
    }

    record Cancelled(String reason)
        implements OrderStatus {
        Cancelled {
            java.util.Objects.requireNonNull(reason);
        }
    }
}
```

When states carry extra data, separate records preserve invariants: `Paid` must have a transaction ID, `Cancelled` has a reason. A single object with `boolean paid`, `boolean cancelled`, `String transactionId` risks contradictory states unless guarded carefully.

### 23.1. Separating State from State Transitions

A pure function can accept `OrderStatus` and an action, returning a `Result` of the next state:

```text
transition:
    (OrderStatus, Command)
        → Result<OrderStatus, TransitionProblem>
```

This contract never secretly updates a database. It expresses **state transitions as data**, forming a clean basis for testing transitions and enforcing invariants.

### 23.2. Sealed Hierarchies and Extensibility

Closed state sets let the compiler and readers see all valid branches. In return, adding a new status can require updating exhaustive handlers and serialization APIs. That is usually a **strength** when every state must be accounted for, while requiring version management in distributed systems.

Not all data should be a sealed hierarchy. For plugin architectures with open variant sets, an unsealed interface or extension mechanism fits better.

## 24. Designing `Result` to Fit Needs: One Shared Type or Many?

### 24.1. One Shared `Result<T,E>`

A general `Result<T,E>` enables reusing `map`/`flatMap`, reduces repetitive error checks, and clarifies data flow. It fits projects with many fallible operations sharing the same fail-fast semantics.

### 24.2. Domain-Specific Outcome Types

Sometimes an API only has two or three domain-specific states:

```java
sealed interface PaymentDecision
    permits PaymentDecision.Approved,
            PaymentDecision.Declined {

    record Approved(String authorizationId)
        implements PaymentDecision {}

    record Declined(String reasonCode)
        implements PaymentDecision {}
}
```

A domain-specific type can read clearer than `Result<Authorization, String>` when callers must clearly see the distinction between **approved** and **declined** in payment logic.

### 24.3. Avoid Over-Generalized Abstractions

Creating a "UniversalResult<T,E,M,S,...>" carrying metadata, HTTP statuses, retries, messages, transaction IDs, and every error policy makes call sites confusing. Extract common structure only when **current variants genuinely share a contract**; keep domain data clearly named.

A key goal of functional design is **just enough generality** without hiding business decisions.

## 25. Runtime Costs and Design Trade-Offs

Records and sealed interfaces express data models cleanly, yet do not remove all runtime overhead:

- Each `Some`, `Ok`, and `Err` is typically an allocated object holding components; the JVM may optimize some cases, though never assume every allocation disappears.
- Generic types box primitives (`Integer`, `Long`) in many contexts.
- Pipelines nesting `Option` and `Result` can allocate multiple wrappers.
- Record `equals`/`hashCode` depend on components; if a component is mutable, equality behavior shifts when inner objects change.
- `List.copyOf` may allocate or reuse a suitable unmodifiable structure per contract; do not rely on identity or specific optimization details.
- `sealed` gives information to the compiler and JVM without guaranteeing a fixed performance gain.

Prioritize **correct, clear data contracts**. Optimize only with representative benchmarks after observing real costs. Never replace sum types with `null` or scattered flags purely on a hunch that allocations are a bottleneck.

## 26. Testing Branches and Laws Properly

### 26.1. Basic `Option` Cases

```java
Option<Integer> some = Option.some(5);
Option<Integer> none = Option.none();

// Use record equals for content comparison:
boolean one = some.map(n -> n * 2)
    .equals(Option.some(10));

boolean two = none.map(n -> n * 2)
    .equals(Option.none());

boolean three = Option.fromNullable(null)
    .equals(Option.none());

// All three are true.
```

Do not test with `==` because `new Some<>(...)` and `new None<>(...)` may be separate instances despite equal data.

### 26.2. Basic `Result` Cases

```java
Result<Integer, String> ok = Result.ok(5);
Result<Integer, String> err = Result.err("invalid");

boolean mappedOk = ok.map(n -> n + 1)
    .equals(Result.ok(6));

boolean keptError = err.map(n -> n + 1)
    .equals(Result.err("invalid"));

// Both are true.
```

### 26.3. Testing Short-Circuiting (Callback Skipped on Error)

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

Result<Integer, String> input = Result.err("bad");

Result<Integer, String> output = input.flatMap(value -> {
    calls.incrementAndGet();
    return Result.ok(value + 1);
});

// Expectations:
// calls.get() == 0
// output.equals(Result.err("bad"))
```

Here `AtomicInteger` is used solely in the test to observe invocation count. It is **not proof of callback purity**; it verifies the short-circuiting contract.

### 26.4. Identity and Composition Laws

With `Function.identity()`, `map` preserves contents. With pure functions `f` and `g`, two chained `map`s equal one composed `map`. Test across:

- `Some` and `None`.
- `Ok` and `Err`.
- Functions changing types (`Integer → String`).
- Large lists or validated boundary data.
- Results containing objects with proper value equality.

Laws apply under **data equivalence**, not mere reference equality. If callbacks have side effects or violate non-null contracts, do not apply algebraic rewrites ignoring effects.

### 26.5. Testing Constructors and Null Policies

```java
// Expected to throw NullPointerException:
// Option.some(null);
// Result.ok(null);
// Result.err(null);

// Expected to return None:
// Option.fromNullable(null);
```

These are the invariants of this lesson's implementation. If a project chooses another policy, update contract tests accordingly.

## 27. Common Mistakes with Records and Sealed Interfaces

### Mistake 1 — Thinking `record` Makes Everything Immutable

`record Payload(List<String> data)` can still hold a mutable list. Use snapshots and immutable elements when the contract requires it.

### Mistake 2 — Assuming `sealed` Means `null` Is Impossible

`Option<?> value = null` remains valid Java. `sealed` restricts implementing classes, not `null` references.

### Mistake 3 — Casting `Some<?>` to `Some<T>` Everywhere

Generic types are erased. Use `fold`, wildcards, or suitable patterns rather than relying on unchecked casts across branches.

### Mistake 4 — Returning `Ok(null)` Without a Contract

In this implementation `Ok(null)` is rejected. To represent absence, use `Option`/`None`; if nullable values must be valid data, adjust the design explicitly.

### Mistake 5 — Using `map` When the Callback Returns `Result`

`map` produces `Result<Result<U,E>,E>`. To chain fallible steps, use `flatMap`.

### Mistake 6 — Expecting `flatMap` to Accumulate All Errors

`Result.flatMap` is fail-fast: `Err` skips subsequent steps. To collect all independent validation errors, use Applicative Validation or a dedicated batch report.

### Mistake 7 — Turning Every Exception into One Business Error

Do not hide programming bugs and environment failures as `Problem("request","invalid")`. Translate only expected errors at proper boundaries.

### Mistake 8 — Treating Every Missing Case as "Unauthorized"

`None` carries no failure cause. Never invent a specific error reason without evidence of the cause.

### Mistake 9 — Treating `Result` Like a Transaction

Returning `Err` does not roll back prior writes. Side effects, retries, and idempotency require separate design.

### Mistake 10 — Using Java 21 Syntax in a Java 17 Project

Pattern matching `switch` standardized in Java 21, not Java 17. Use `fold`/`instanceof` when targeting non-preview Java 17.

### Mistake 11 — Running Pipelines Over Concurrently Mutated Maps

Pure functions over snapshots require stable inputs. A concurrently modified `Map` can alter outputs or violate assumptions even if the function never calls `put`.

### Mistake 12 — Building Over-Abstracted Generic Frameworks for Small Domains

A well-named domain record often beats a custom HKT framework when only a few validation flows exist. Balance generality against real needs and team readability.

## 28. Practice Exercises

### Exercise 1 — Identifying Sum Types and Product Types

Explain why `Result<T,E>` is a choice between two branches, whereas `Problem(field,code)` is a value with two components. Show how they combine to model validation errors.

### Exercise 2 — Implementing `Option.map`

Starting from `Option.java` above, remove `map`'s implementation and rewrite it via `fold`. Verify:

```java
Option.some(5).map(n -> n * 3);
// Some(15)

Option.<Integer>none().map(n -> n * 3);
// None
```

Why is the callback not called in the `None` branch?

### Exercise 3 — Distinguishing `map` and `flatMap`

Given:

```java
static Option<Integer> halfIfEven(int n) {
    return n % 2 == 0
        ? Option.some(n / 2)
        : Option.none();
}
```

Compare types and results of:

```java
Option.some(8).map(n -> halfIfEven(n));
Option.some(8).flatMap(n -> halfIfEven(n));
```

Guided answer: the first has two `Option` layers; the second has one.

### Exercise 4 — Designing `Result<Order,Problem>`

Write a function validating a request with SKU, quantity, and expected delivery date. Separate raw input, valid domain records, and errors carrying code/field. Ensure domain constructors reject invalid states.

### Exercise 5 — Using `mapError`

A function returns `Result<Integer,String>` with technical error codes. Convert it to `Result<Integer,Problem>` via `mapError` and explain why `Ok` values remain untouched.

### Exercise 6 — Handling Both Branches with `fold`

Write:

```java
static String display(
    Result<Quote, Problem> outcome
) {
    // Return "OK: ..." or "ERR: ..." using fold.
}
```

Do not use unsafe `get` or unchecked casts.

### Exercise 7 — Record Holding Mutable `List`

Create a record with a `List<String> tags` field. Show how mutating the original list affects the record. Add a compact constructor using `List.copyOf`; state the limit when elements are mutable objects.

### Exercise 8 — Java 17 vs. Java 21

Implement an `Option` display function using `fold` for Java 17. Then write a Java 21 pattern-matching `switch` handling `Some`/`None`, explaining sealed hierarchy exhaustiveness.

### Exercise 9 — Choosing the Right Lookup Return Type

Design a user lookup API with three states: found, not found, query failed. Compare `Option<User>`, `Result<User,Problem>`, and `Result<Option<User>,Problem>`.

### Exercise 10 — Fail-Fast vs. Accumulate-All

A CSV has three invalid rows; compare:

- `List<Result<Row,Problem>>`.
- `Result<List<Row>,Problem>` with fail-fast policy.
- `Result<List<Row>,List<Problem>>` collecting all errors.
- A report storing both valid rows and errors.

Specify how row numbers are retained and the rule **never persist if any errors remain**.

### Exercise 11 — Concurrency and State

A quoting function receives a mutable product `Map` updated by another thread. Analyze why the function no longer has stable inputs and propose an appropriate snapshot/transaction contract.

### Exercise 12 — Exception Boundaries

A repository can throw `IOException`, while quantity validation returns `Result.err`. Sketch an orchestrating layer converting expected failures into domain types without hiding `NullPointerException` bugs.

### Exercise 13 — Testing Monad Laws

With `m = Option.some(8)`, `f = halfIfEven`, and `g(n) = Option.some("v=" + n)`, write tests for left identity, right identity, and associativity using `equals`.

### Exercise 14 — Designing an Order Status Hierarchy

Create a sealed interface `OrderStatus` with `Pending`, `Paid(transactionId)`, and `Cancelled(reason)`. Add a transition function returning `Result<OrderStatus,TransitionProblem>`. Specify which transitions are rejected.

### Exercise 15 — Custom Type vs. JDK Trade-Offs

A team only needs to represent an optional secondary address field. Should they use `Optional<Address>` or build a custom `Option<Address>`? Analyze needs, API compatibility, conversion costs, and required transformations.

## 29. Self-Assessment Questions

1. Why are `null` and exceptions not always appropriate for representing business errors?
2. How do `Option<T>` and `Result<T,E>` differ in retained information?
3. Which methods does `record` generate for structured data?
4. What does `sealed interface` restrict, and what does it not guarantee?
5. Why are record variants convenient for a sealed interface?
6. At what support level does Java 17 provide `record` and `sealed interface`?
7. In which Java version did pattern matching in `switch` become standard?
8. How does `fold` make both branches of `Option`/`Result` explicit?
9. When `Option.none().map(f)` runs, is `f` invoked?
10. Why does `flatMap` differ from `map` when the callback returns `Option` or `Result`?
11. Why does this lesson's `Result.flatMap` require the same error type `E`?
12. What does `mapError` do, and how is the `Ok` branch treated?
13. Why does `Result.err` not automatically catch exceptions thrown by callbacks?
14. When is `Result<Option<A>,E>` a more accurate model than `Option<A>`?
15. Why is a record holding a `List` not guaranteed to be deeply immutable?
16. What does `List.copyOf` guarantee and what does it not guarantee?
17. What does Java generic invariance mean for `Option<Integer>` and `Option<Number>`?
18. Why use `? extends` and `? super` wildcards in `map` callbacks?
19. How does type erasure affect `instanceof` on generic types?
20. How does `Optional.map` differ from this lesson's `Option.map` when a callback returns `null`?
21. How does a custom `Result` type differ from Java's standard exception mechanism?
22. How does `List<Result<A,E>>` differ from `Result<List<A>,E>`?
23. When is fail-fast appropriate, and when should all errors be accumulated?
24. Why does `Result` not replace transactions/rollbacks?
25. How many context layers does `CompletableFuture<Result<T,E>>` have?
26. What is the difference between an exceptionally completed `CompletableFuture` and `Result.Err`?
27. Inside a pure business core, why must input snapshots be controlled?
28. Why is content-based `equals` more meaningful than `==` for records in tests?
29. When adding a new branch to a sealed hierarchy, how should exhaustive handlers be reviewed?
30. What decides whether to use built-in `Optional` or build a custom `Option` type?

## 30. Conclusion: Expressing Valid States with Types

With Java 17 and later, `record` and `sealed interface` provide a clear foundation for modeling two common scenarios:

```text
Option<T>
   Some(value) | None

Result<T,E>
   Ok(value)   | Err(error)
```

`record` creates data-carrying branches with accessors and content equality; `sealed interface` restricts implementable branches. `fold` handles all branches cleanly on Java 17; `map` and `flatMap` transform and chain steps functionally. When structured errors are needed, `Result<T,E>` retains reasons instead of forcing callers to rely on `null` or exception messages.

Still, **the type system alone does not guarantee every invariant**: records are not deeply immutable, `sealed` does not forbid `null` references, generics undergo type erasure, callbacks can throw or cause side effects, and `Result` does not manage transactions. Handle those limits through constructors, null policies, data ownership, validation, API design, and proper I/O boundaries.

**The core skill of Functional Programming in Java data modeling** is turning meaningful states into **well-named, composable, testable data types**, rather than scattering ad-hoc error checks throughout the program. Start from business needs, use `Optional` when sufficient, and build custom `Option`/`Result` types only when their contracts and benefits are genuinely clear.
