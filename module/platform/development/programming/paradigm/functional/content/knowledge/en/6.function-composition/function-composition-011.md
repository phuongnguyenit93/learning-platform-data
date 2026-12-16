# Fallible Composition and Chaining Results Within a Context

In simple examples, function composition connects one function's output directly to the next function's input:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C
\]

We obtain the composition:

\[
g\circ f:A\rightarrow C,\qquad (g\circ f)(x)=g(f(x))
\]

In Java 17, we can write `f.andThen(g)` or `g.compose(f)`. Yet real programs do not consist solely of transformations that always succeed. Parsing a string into a number can fail due to invalid format; a syntactically valid SKU may not exist in the catalog; multiplying unit price by quantity can overflow `long`; or an HTTP call can fail.

Then the question arises: **What should the next step do if the previous step did not produce a normal value?**

If the first step returns `Result<B>` instead of `B`, a downstream function expecting `B` cannot receive the right input type. We need a way to **chain computations operating inside the same context**: success or failure, presence or absence of data, or awaiting an asynchronous result. Depending on language and data type, this chaining operation is typically called **`flatMap`**, **`bind`**, or **Kleisli composition**.

This lesson belongs to the **Function Composition** chapter of the **`FUNCTIONAL_PROGRAMMING`** module, building toward pure functional thinking, immutable data, higher-order functions, recursion, lazy evaluation, side effects, and Functor/Monad ideas in software design. We move from the type-mismatch problem, through a custom Java 17 `Result`, to test suites, composition laws, and practical trade-offs.

> **Scope:** Java 17 lacks a built-in `Result<T,E>` in the JDK. This lesson defines a `Result<T>` with a fixed domain error type `Problem` to illustrate the core principles clearly. It is a learning vehicle, not a mandate that every project write its own monad library.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish ordinary composition `A → B → C` from fallible composition `A → Result<B> → Result<C>`.
- Explain why `Function.andThen` does not automatically unwrap `Result<B>` to feed `B` to the next function.
- Use `map` when the next step is a pure value transformation `B → C`, and `flatMap` when the next step itself returns `Result<C>`.
- Explain why `flatMap` must **preserve the existing error**, **skip subsequent steps on failure**, and **avoid wrapping an unnecessary `Result<Result<T>>` layer**.
- Design domain errors with codes and messages clear enough for callers to separate malformed input, missing data, and overflow.
- Implement a `Result<T>` using `sealed interface`, `record`, and `fold` in Java 17 without abusing `null` or catch-all exceptions.
- Build a combinator composing two fallible steps, then scale it to a multi-step pipeline.
- Compare `Optional.flatMap`, `Result.flatMap`, `CompletableFuture.thenCompose`, and `Validation`'s error-accumulation strategy.
- State the identity and associativity laws of `flatMap` over pure callbacks with clear contracts.
- Classify side effects such as file/DB reads, emails, logging, and retries separately from errors returned as data.
- Write JUnit 5 unit tests covering the happy path, fail-fast short-circuiting, error preservation, immutable data, boundary values, and overflow.
- Judge when a `flatMap` chain is clear vs. when an explicit coordination loop or named domain result type fits better.

## 2. From Error-Free Chains to Fallible Chains

### 2.1. Ordinary Composition

Suppose:

```java
import java.util.function.Function;

Function<String, String> strip = String::strip;
Function<String, Integer> length = String::length;

Function<String, Integer> pipeline =
        strip.andThen(length);

System.out.println(
        pipeline.apply("  BOOK  ")
); // 4
```

Each step here returns a plain value directly:

```text
String --strip--> String --length--> Integer
```

### 2.2. When the Preceding Step Returns a Contextual Result

Now we want to parse a string into a positive integer. `"15"` is valid, whereas `"abc"` or `"-2"` is invalid.

A new contract:

```text
parsePositive:
    String → Result<Integer>
```

A subsequent computation:

```text
calculateFee:
    Integer → Result<Long>
```

We **cannot** wire these two directly by assuming types align like this:

```java
// Does not compile when calculateFee takes Integer while
// parsePositive returns Result<Integer>.
// parsePositive.andThen(calculateFee);
```

Because:

```text
parsePositive returns Result<Integer>
calculateFee requires Integer
                         ▲
                 Type boundary mismatch.
```

Calling or chaining:

```java
Function<String, Result<Integer>> parsePositive;
Function<Integer, Result<Long>> calculateFee;
```

requires a chaining operation that knows how to **handle both branches of `Result`**.

### 2.3. Three Decisions Required When Failure Exists

1. If the previous step succeeds with `value`, should we invoke the next step on `value`?
2. If the previous step fails with `problem`, should we **preserve that exact problem** and stop?
3. If the next step can also fail, should we **avoid an extra nested wrapper layer**?

Intuition:

```text
Result<Integer>
    ├── Ok(15)   ── calculateFee(15) ──► Result<Long>
    └── Err(...) ── skip next step   ──► Err(...)
```

The next step must never run on an `Err` as if it held an integer.

## 3. Diagramming the Success/Failure Context

```mermaid
flowchart TD
    A["Raw input"] --> B["parse: A → Result<B>"]
    B --> C{"Outcome?"}
    C -->|"Ok(value)"| D["Invoke next(value): B → Result<C>"]
    C -->|"Err(problem)"| E["Preserve Err(problem)"]
    D --> F{"Next succeeded?"}
    F -->|"Ok(result)"| G["Ok(result)"]
    F -->|"Err(problem2)"| H["Err(problem2)"]
```

The arrow from `Err` bypasses `next`. This is a form of **fail-fast sequencing**: halting the chain at the first failure along the execution path.

The program does not halt abruptly or crash; an `Err` is still **a returned value**. The application shell receives that value and decides how to render it, record metrics, or build an HTTP response.

## 4. What Is a Context in This Setting?

Here, a **context** is a structural type wrapping additional meaning around a value:

| Context | Example | Primary Meaning |
| --- | --- | --- |
| Presence or absence | `Optional<T>` | Value may be absent |
| Success/failure | `Result<T>` | Holds a value or a modeled problem |
| Typed two-parameter success/failure | `Either<E,T>` | Left branch typically error, right branch value |
| Deferred outcome | `CompletableFuture<T>` | Result may complete later or fail |
| Multiple values | `List<T>` / `Stream<T>` | Multiple elements to transform/combine |
| Accumulated log | `Writer<T,Log>` (conceptual) | Value paired with accumulated log data |
| State transition | `State<S,A>` (conceptual) | Computation depending on and returning state |

These types **do not share identical semantics**, even though all support operations resembling `map` or `flatMap`.

The crucial question is: **what information does the context carry, and how must chaining preserve or transform that information?**

With `Result<T>`, the context carries an **explainable failure path**. With `Optional<T>`, the context only carries **presence/absence**, which cannot distinguish a missing SKU from a database timeout.

## 5. `map`: Transforming the Value Inside a Context

Given:

\[
Result<A>
\]

and a function **returning a plain value directly**:

\[
f:A\rightarrow B
\]

`map` has the signature:

\[
map:Result<A>\times(A\rightarrow B)\rightarrow Result<B>
\]

Example:

```text
Ok(12).map(n → n × 2) = Ok(24)

Err(INVALID_INPUT).map(n → n × 2)
    = Err(INVALID_INPUT)
```

When holding an `Err`, the mapper **is never invoked**. The error value is preserved so callers know why the pipeline stopped.

### 5.1. `map` Is Not for Catching Arbitrary Exceptions

In this lesson's design, if a mapper `A → B` throws a `NullPointerException` due to a bug or performs I/O and fails, `map` **does not silently catch it to fabricate an `Err`**. There are two reasons:

- Catching everything can disguise programming bugs as unfixable user errors.
- Converting exceptions into domain errors requires an explicit policy: which exception types to catch, which error code to assign, whether to retry, and whether to preserve the cause.

**Modeled failures** and **unexpected contract-violating exceptions** belong to distinct layers. Intentional exception conversion usually belongs in **adapters or at the boundary of fallible operations**.

## 6. `flatMap`: Chaining Another Step That Can Also Fail

Suppose the next step does not return `B`, but returns `Result<B>`:

\[
g:A\rightarrow Result<B>
\]

We want:

\[
flatMap:Result<A>\times(A\rightarrow Result<B>)\rightarrow Result<B>
\]

This is the centerpiece of the lesson.

Example:

```text
Ok(12).flatMap(n → Ok(n × 2))
    = Ok(24)

Ok(12).flatMap(n → Err(REJECTED))
    = Err(REJECTED)

Err(INVALID_INPUT).flatMap(g)
    = Err(INVALID_INPUT)
    // g is never called.
```

### 6.1. Why Would `map` Create an Extra Layer?

When `g` returns `Result<B>`:

```text
Ok(A).map(g) → Result<Result<B>>
```

By contrast:

```text
Ok(A).flatMap(g) → Result<B>
```

The `Err` branch must also keep the unified return type rather than forcing callers to unwrap nested layers.

### 6.2. Quick Selection Rule

| Function Passed | Use | Output Type |
| --- | --- | --- |
| `A → B` | `result.map(f)` | `Result<B>` |
| `A → Result<B>` | `result.flatMap(g)` | `Result<B>` |
| `A → Optional<B>` on `Optional<A>` | `optional.flatMap(g)` | `Optional<B>` |
| `A → CompletableFuture<B>` on future | `future.thenCompose(g)` | `CompletableFuture<B>` |

**Never pick `flatMap` merely because it looks "more functional" than `map`.** Pick based on the **callback's return type** and **context semantics**.

## 7. From `flatMap` to Kleisli Composition

A function with signature:

\[
f:A\rightarrow Result<B>
\]

and another:

\[
g:B\rightarrow Result<C>
\]

are called **steps producing results in a context**. To combine them into one function:

\[
h:A\rightarrow Result<C>
\]

we define:

\[
h(x)=f(x).flatMap(g)
\]

This is an instance of **Kleisli composition**.

In pseudocode:

```text
thenResult(f, g) =
    input -> f(input).flatMap(g)
```

Reading in data-flow direction:

```text
A
  -- f --> Result<B>
             ├─ Ok(b)  -- g --> Result<C>
             └─ Err(e) --------> Err(e)
```

### 7.1. Why `Function.andThen` Alone Is Insufficient

`Function.andThen` understands the contract:

```text
Function<A,B> andThen Function<B,C>
    → Function<A,C>
```

For `f:A → Result<B>`, it expects a downstream function **taking `Result<B>`**:

```text
Function<A,Result<B>>
andThen Function<Result<B>, X>
    → Function<A,X>
```

Whereas `g` accepts only `B`, not `Result<B>`. A Result-specific combinator knows how to **unwrap the success branch and preserve the error branch**.

That is why **Functor/Monad** appears in functional programming theory—not merely as another name for `andThen`, but as the **contract for chaining contextual computations**.

## 8. Business Scenario: Turning an Order Line into a Receipt Row

We build a pipeline processing a raw request line:

```text
RawOrderLine(skuText, quantityText)
    ↓ normalize
NormalizedLine
    ↓ parse
RequestedLine
    ↓ lookup price from immutable PriceTable
PricedLine
    ↓ calculate exact amount
LineAmount
    ↓ render
ReceiptRow
```

Steps **that can fail**:

- Missing input fields.
- Blank or syntactically invalid SKU.
- Quantity not a positive integer.
- SKU missing from the price table.
- `quantity × unitPriceVnd` overflowing `long`.

The `render` step simply formats a value and cannot fail under its validated contract.

### 8.1. Example Inputs and Outputs

```text
Input:
    RawOrderLine(" book ", " 2 ")

PriceTable:
    BOOK → 100000 VND
    PEN  → 40000 VND

Output:
    Ok(ReceiptRow("BOOK", 2, 200000,
                  "BOOK x2 = 200000 VND"))
```

For `" book "` and `"two"`:

```text
Err(INVALID_QUANTITY)
```

For `"BAG"` absent from the price table:

```text
Err(UNKNOWN_SKU)
```

For `"GOLD"` priced at `Long.MAX_VALUE` with quantity `2`:

```text
Err(AMOUNT_OVERFLOW)
```

What matters is not merely "it failed." **Each case carries a distinct reason**, letting callers choose the proper message or recovery action.

## 9. Layering: Which Step Owns Which Failure?

```mermaid
flowchart LR
    A["RawOrderLine"] --> B["normalize"]
    B --> C["parse"]
    C --> D["lookupPrice"]
    D --> E["calculate"]
    E --> F["render"]
    B -.-> G["MISSING_FIELD"]
    C -.-> H["INVALID_SKU / INVALID_QUANTITY"]
    D -.-> I["UNKNOWN_SKU"]
    E -.-> J["AMOUNT_OVERFLOW"]
```

All these steps remain **pure** in our example because the price table is an immutable value passed in upfront. If prices come from real HTTP/database calls, that read operation belongs in the **integration layer**, or must be modeled as an explicit effect rather than pretending external reads are pure.

### 9.1. Failure Contract Table

| Step | Input | Normal Result | Domain Error |
| --- | --- | --- | --- |
| `normalize` | `RawOrderLine` | `NormalizedLine` | `MISSING_FIELD` |
| `parse` | `NormalizedLine` | `RequestedLine` | `INVALID_SKU`, `INVALID_QUANTITY` |
| `lookupPrice` | `RequestedLine` + price table | `PricedLine` | `UNKNOWN_SKU` |
| `calculate` | `PricedLine` | `LineAmount` | `AMOUNT_OVERFLOW` |
| `render` | `LineAmount` | `ReceiptRow` | No domain error under current contract |

Each responsibility is explicitly named. When a customer reports an error, we can inspect the **exact boundary** instead of digging into one giant `catch (Exception)` at the end of a pipeline.

## 10. Modeling Errors and Values as Named Types

A small Java 17 model:

```java
enum ErrorCode {
    MISSING_FIELD,
    INVALID_SKU,
    INVALID_QUANTITY,
    UNKNOWN_SKU,
    AMOUNT_OVERFLOW
}

record Problem(ErrorCode code, String message) {}

sealed interface Result<T>
        permits Ok, Err {}

record Ok<T>(T value) implements Result<T> {}

record Err<T>(Problem problem) implements Result<T> {}
```

**This is only a type sketch**, without `map` and `flatMap` implemented yet. The full program in the next section adds null-checking constructors, `fold`, and both chaining operations.

### 10.1. Why `Problem` Instead of Just a String?

A plain String like `"bad input"` may pass in a tiny demo, yet callers struggle to tell apart:

- Client-fixable input mistakes.
- SKUs requiring re-selection.
- Overflow requiring numeric range changes or limit alerts.
- Infrastructure failures requiring retries or alerting.

`ErrorCode` gives a **stable code for branching**, while `message` explains it to humans. In real applications, customer-facing text should be localized separately rather than exposing raw exception messages from external systems.

### 10.2. Should `Problem` Store a Stack Trace?

Not necessarily. A validation failure like `INVALID_QUANTITY` is an **expected validation outcome**, not a crash needing a stack trace. For infrastructure exceptions, shells/adapters can log safe diagnostic metadata to observability tools while domain results carry only an error code and a correlation ID.

## 11. Complete Java 17 Program: Result and a Fallible Pipeline

Save the code below in `FailureCompositionDemo.java`. It is standalone with no Spring or external FP dependencies. The sole I/O is console printing in `main`; **the price table is immutable input data**, not a hidden repository call.

```java
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

public final class FailureCompositionDemo {

    private FailureCompositionDemo() {}

    // ==========================================================
    // 1. Named domain errors with safe messages.
    // ==========================================================

    public enum ErrorCode {
        MISSING_FIELD,
        INVALID_SKU,
        INVALID_QUANTITY,
        UNKNOWN_SKU,
        AMOUNT_OVERFLOW
    }

    public record Problem(ErrorCode code, String message) {
        public Problem {
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(message, "message");
        }
    }

    // ==========================================================
    // 2. Result<T> with fold, map, and flatMap.
    //    Errors use one fixed application-wide Problem type.
    // ==========================================================

    public sealed interface Result<T> permits Ok, Err {

        <R> R fold(
                Function<? super T, ? extends R> onSuccess,
                Function<? super Problem, ? extends R> onFailure
        );

        default <U> Result<U> map(
                Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");

            return fold(
                    value -> Result.<U>ok(
                            Objects.requireNonNull(
                                    mapper.apply(value),
                                    "mapper returned null"
                            )
                    ),
                    problem -> Result.<U>err(problem)
            );
        }

        default <U> Result<U> flatMap(
                Function<? super T, ? extends Result<U>> next
        ) {
            Objects.requireNonNull(next, "next");

            return fold(
                    value -> Objects.requireNonNull(
                            next.apply(value),
                            "flatMap callback returned null"
                    ),
                    problem -> Result.<U>err(problem)
            );
        }

        static <T> Result<T> ok(T value) {
            return new Ok<>(value);
        }

        static <T> Result<T> err(Problem problem) {
            return new Err<>(problem);
        }
    }

    public record Ok<T>(T value) implements Result<T> {

        public Ok {
            Objects.requireNonNull(value, "value");
        }

        @Override
        public <R> R fold(
                Function<? super T, ? extends R> onSuccess,
                Function<? super Problem, ? extends R> onFailure
        ) {
            Objects.requireNonNull(onSuccess, "onSuccess");
            Objects.requireNonNull(onFailure, "onFailure");
            return onSuccess.apply(value);
        }
    }

    public record Err<T>(Problem problem) implements Result<T> {

        public Err {
            Objects.requireNonNull(problem, "problem");
        }

        @Override
        public <R> R fold(
                Function<? super T, ? extends R> onSuccess,
                Function<? super Problem, ? extends R> onFailure
        ) {
            Objects.requireNonNull(onSuccess, "onSuccess");
            Objects.requireNonNull(onFailure, "onFailure");
            return onFailure.apply(problem);
        }
    }

    // ==========================================================
    // 3. Values flowing through each stage.
    // ==========================================================

    // Raw input may contain nulls before adapter validation.
    public record RawOrderLine(
            String skuText,
            String quantityText
    ) {}

    public record NormalizedLine(
            String sku,
            String quantityText
    ) {
        public NormalizedLine {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(
                    quantityText, "quantityText"
            );
        }
    }

    public record RequestedLine(
            String sku,
            int quantity
    ) {
        public RequestedLine {
            Objects.requireNonNull(sku, "sku");

            if (!sku.matches("[A-Z][A-Z0-9_-]{0,15}")
                    || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid requested line"
                );
            }
        }
    }

    public record PricedLine(
            String sku,
            int quantity,
            long unitPriceVnd
    ) {
        public PricedLine {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    quantity <= 0 ||
                    unitPriceVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid priced line"
                );
            }
        }
    }

    public record LineAmount(
            String sku,
            int quantity,
            long amountVnd
    ) {
        public LineAmount {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank() ||
                    quantity <= 0 ||
                    amountVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid line amount"
                );
            }
        }
    }

    public record ReceiptRow(
            String sku,
            int quantity,
            long amountVnd,
            String display
    ) {
        public ReceiptRow {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(display, "display");
        }
    }

    // In-memory price snapshot: zero network or DB calls.
    public record PriceTable(Map<String, Long> bySku) {

        public PriceTable {
            Objects.requireNonNull(bySku, "bySku");

            Map<String, Long> snapshot =
                    Map.copyOf(bySku);

            for (var entry : snapshot.entrySet()) {
                if (!entry.getKey().matches(
                            "[A-Z][A-Z0-9_-]{0,15}"
                        ) || entry.getValue() < 0L) {
                    throw new IllegalArgumentException(
                            "Invalid price table"
                    );
                }
            }

            bySku = snapshot;
        }
    }

    // ==========================================================
    // 4. Each step takes a value and returns Result.
    // ==========================================================

    public static Result<NormalizedLine> normalize(
            RawOrderLine raw
    ) {
        if (raw == null ||
                raw.skuText() == null ||
                raw.quantityText() == null) {
            return Result.err(new Problem(
                    ErrorCode.MISSING_FIELD,
                    "SKU or quantity is missing"
            ));
        }

        return Result.ok(new NormalizedLine(
                raw.skuText()
                        .strip()
                        .toUpperCase(Locale.ROOT),
                raw.quantityText().strip()
        ));
    }

    public static Result<RequestedLine> parse(
            NormalizedLine normalized
    ) {
        Objects.requireNonNull(normalized, "normalized");

        if (!normalized.sku().matches(
                "[A-Z][A-Z0-9_-]{0,15}"
        )) {
            return Result.err(new Problem(
                    ErrorCode.INVALID_SKU,
                    "SKU has invalid format"
            ));
        }

        final int quantity;

        try {
            quantity = Integer.parseInt(
                    normalized.quantityText()
            );
        } catch (NumberFormatException badNumber) {
            return Result.err(new Problem(
                    ErrorCode.INVALID_QUANTITY,
                    "Quantity is not a valid integer"
            ));
        }

        if (quantity <= 0) {
            return Result.err(new Problem(
                    ErrorCode.INVALID_QUANTITY,
                    "Quantity must be positive"
            ));
        }

        return Result.ok(new RequestedLine(
                normalized.sku(), quantity
        ));
    }

    public static Result<PricedLine> lookupPrice(
            RequestedLine requested,
            PriceTable prices
    ) {
        Objects.requireNonNull(requested, "requested");
        Objects.requireNonNull(prices, "prices");

        Long price = prices.bySku().get(
                requested.sku()
        );

        if (price == null) {
            return Result.err(new Problem(
                    ErrorCode.UNKNOWN_SKU,
                    "SKU does not exist in the price table"
            ));
        }

        return Result.ok(new PricedLine(
                requested.sku(),
                requested.quantity(),
                price
        ));
    }

    public static Result<LineAmount> calculate(
            PricedLine priced
    ) {
        Objects.requireNonNull(priced, "priced");

        try {
            long amount = Math.multiplyExact(
                    priced.unitPriceVnd(),
                    (long) priced.quantity()
            );

            return Result.ok(new LineAmount(
                    priced.sku(),
                    priced.quantity(),
                    amount
            ));
        } catch (ArithmeticException overflow) {
            return Result.err(new Problem(
                    ErrorCode.AMOUNT_OVERFLOW,
                    "Line amount does not fit in long"
            ));
        }
    }

    // Pure function A -> B, so wire it with Result.map.
    public static ReceiptRow render(
            LineAmount amount
    ) {
        Objects.requireNonNull(amount, "amount");

        String display = amount.sku() +
                " x" + amount.quantity() +
                " = " + amount.amountVnd() +
                " VND";

        return new ReceiptRow(
                amount.sku(),
                amount.quantity(),
                amount.amountVnd(),
                display
        );
    }

    // ==========================================================
    // 5. Direct version: chaining steps with flatMap.
    // ==========================================================

    public static Result<ReceiptRow> process(
            RawOrderLine raw,
            PriceTable prices
    ) {
        Objects.requireNonNull(prices, "prices");

        return normalize(raw)
                .flatMap(FailureCompositionDemo::parse)
                .flatMap(line -> lookupPrice(line, prices))
                .flatMap(FailureCompositionDemo::calculate)
                .map(FailureCompositionDemo::render);
    }

    // ==========================================================
    // 6. Kleisli composition: two functions A->Result<B> and
    //    B->Result<C> become one function A->Result<C>.
    // ==========================================================

    public static <A, B, C>
    Function<A, Result<C>> thenResult(
            Function<A, Result<B>> first,
            Function<B, Result<C>> next
    ) {
        Objects.requireNonNull(first, "first");
        Objects.requireNonNull(next, "next");

        return input -> Objects.requireNonNull(
                first.apply(input),
                "first callback returned null"
        ).flatMap(next);
    }

    public static Function<RawOrderLine, Result<ReceiptRow>>
    buildPipeline(PriceTable prices) {
        Objects.requireNonNull(prices, "prices");

        Function<RawOrderLine, Result<NormalizedLine>> n =
                FailureCompositionDemo::normalize;

        Function<NormalizedLine, Result<RequestedLine>> p =
                FailureCompositionDemo::parse;

        Function<RawOrderLine, Result<RequestedLine>> ready =
                thenResult(n, p);

        Function<RawOrderLine, Result<PricedLine>> priced =
                thenResult(
                        ready,
                        request -> lookupPrice(request, prices)
                );

        Function<RawOrderLine, Result<LineAmount>> totaled =
                thenResult(
                        priced,
                        FailureCompositionDemo::calculate
                );

        // Final step produces a plain value, so use map.
        return raw -> totaled.apply(raw)
                .map(FailureCompositionDemo::render);
    }

    // ==========================================================
    // 7. Imperative shell: decides how to present outcomes.
    // ==========================================================

    public static void main(String[] args) {
        PriceTable prices = new PriceTable(Map.of(
                "BOOK", 100_000L,
                "PEN", 40_000L,
                "GOLD", Long.MAX_VALUE
        ));

        var pipeline = buildPipeline(prices);

        for (RawOrderLine raw : new RawOrderLine[] {
                new RawOrderLine(" book ", " 2 "),
                new RawOrderLine("PEN", "two"),
                new RawOrderLine("BAG", "1"),
                new RawOrderLine("GOLD", "2"),
                new RawOrderLine(null, "1")
        }) {
            Result<ReceiptRow> result =
                    pipeline.apply(raw);

            String message = result.fold(
                    row -> "OK: " + row.display(),
                    issue -> "ERROR: " + issue.code()
                            + " - " + issue.message()
            );

            System.out.println(message);
        }
    }
}
```

### 11.1. Illustrative Output

```text
OK: BOOK x2 = 200000 VND
ERROR: INVALID_QUANTITY - Quantity is not a valid integer
ERROR: UNKNOWN_SKU - SKU does not exist in the price table
ERROR: AMOUNT_OVERFLOW - Line amount does not fit in long
ERROR: MISSING_FIELD - SKU or quantity is missing
```

The example demonstrates constructing a pipeline once from an immutable `PriceTable` and applying it across multiple inputs. When any step fails, `flatMap` preserves that failure and skips remaining steps.

### 11.2. Under What Conditions Is Purity Preserved?

In this example:

- `normalize`, `parse`, `lookupPrice`, `calculate`, and `render` depend solely on their parameters.
- `PriceTable` stores a `Map.copyOf` snapshot; `String`, `Long`, and records maintain immutable value semantics.
- Zero calls to `Files.readString`, `repository.find`, or `Instant.now` appear in the core.
- No mutable object is modified and exposed externally.
- Domain failures arise strictly from explicit input conditions.

Given identical `raw` and `prices`, the output is always the same `Result<ReceiptRow>` value. Still, **`Result.flatMap` can accept impure callbacks**. A higher-order combinator is pure only when passed callbacks are also pure and data-source invariants hold.

### 11.3. Why Not Catch Every Exception?

This lesson adopts a **narrow exception-catching policy**:

- `NumberFormatException` from `Integer.parseInt` becomes `INVALID_QUANTITY` because it is an expected input error.
- `ArithmeticException` from `Math.multiplyExact` becomes `AMOUNT_OVERFLOW`.
- `NullPointerException` caused by a buggy custom mapper returning null, or bugs outside these cases, **are not converted into ordinary data errors**.

`Result.map`/`flatMap` intentionally throw when callbacks return null rather than manufacturing an ambiguous `Err`. That is an intentional design choice, not a mandatory rule across every Result library.

### 11.4. Why Fix the Error Type to `Problem`?

A general type typically looks like:

```text
Result<T, E>
```

where `E` is the error type parameter. This lesson fixes `Result<T>` to a shared `Problem` to keep the Java 17 examples free from extra generic covariance boilerplate across varying error types.

If your project tracks distinct validation, domain, and integration error families, consider `Result<T,E>` or a **sealed hierarchy** for approved error families. Remember that converting error `E1` to `E2` requires an explicit mapping policy; **never collapse all errors down to a single String**.

### 11.5. Do Not Mistake `Result` for a Transaction

An `Ok` simply states that **the modeled pure transformation succeeded**. It does not mean a quote was written to the database, an email was sent, or a transaction committed.

Applications can structure layers as:

```text
Core:  RawOrderLine + PriceTable → Result<ReceiptRow>
Shell: receive Result → send HTTP / write audit / persist if allowed
```

Separating the two lets readers see **values** and **side effects** in their proper places.

## 12. Tracing Types Across the Entire Chain

| Step | Type Before | Callback | Type After |
| --- | --- | --- | --- |
| Start | `RawOrderLine` | `normalize` | `Result<NormalizedLine>` |
| Step 2 | `Result<NormalizedLine>` | `flatMap(parse)` | `Result<RequestedLine>` |
| Step 3 | `Result<RequestedLine>` | `flatMap(lookupPrice)` | `Result<PricedLine>` |
| Step 4 | `Result<PricedLine>` | `flatMap(calculate)` | `Result<LineAmount>` |
| Step 5 | `Result<LineAmount>` | `map(render)` | `Result<ReceiptRow>` |

This table reveals key principles:

- `Result` **never disappears** mid-chain.
- Only the **inner value type** evolves after each successful transformation.
- Whenever any step returns `Err`, downstream callbacks do not execute.
- `map` fits the final step because `render` returns `ReceiptRow` directly rather than `Result<ReceiptRow>`.

### 12.1. What If `flatMap` Were Replaced by `map` at `parse`?

Instead of:

```text
Result<NormalizedLine>
    .flatMap(parse)
        → Result<RequestedLine>
```

we get:

```text
Result<NormalizedLine>
    .map(parse)
        → Result<Result<RequestedLine>>
```

The following step cannot accept `RequestedLine` directly. Callers are forced to unwrap an extra layer unnecessarily when only **one unified success/failure channel** is wanted.

### 12.2. What If `map(render)` Were Replaced by `flatMap(render)`?

`render` returns `ReceiptRow`, not `Result<ReceiptRow>`, so it fails the parameter type of `flatMap`. You could force it via:

```java
.flatMap(amount -> Result.ok(render(amount)))
```

yet that wraps an infallible value transformation unnecessarily. `map` states intent cleanly: "if a success value is present, transform it into the display row."

## 13. Tracing Two Concrete Failure Paths

### 13.1. Bad Quantity

```text
RawOrderLine("BOOK", "two")
    ↓ normalize
Ok(NormalizedLine("BOOK", "two"))
    ↓ flatMap(parse)
Err(INVALID_QUANTITY)
    ↓ flatMap(lookupPrice)
Err(INVALID_QUANTITY)    // lookupPrice skipped.
    ↓ flatMap(calculate)
Err(INVALID_QUANTITY)    // calculate skipped.
    ↓ map(render)
Err(INVALID_QUANTITY)    // render skipped.
```

The final error is the **exact error raised by `parse`**, not a fabricated downstream "missing data" error.

### 13.2. Valid SKU Missing from Price Table

```text
RawOrderLine("BAG", "1")
    ↓ normalize
Ok(...)
    ↓ parse
Ok(RequestedLine("BAG", 1))
    ↓ lookupPrice
Err(UNKNOWN_SKU)
    ↓ calculate / render
Preserve Err(UNKNOWN_SKU), skipping both steps.
```

Returning `Result.empty` or `Optional.empty` cannot distinguish these two failure paths. `Problem` retains the diagnostic information needed to pick the right response.

## 14. Why Is `fold` Useful in `Result`?

`fold` collapses both branches into **a single value requested by the caller**:

```java
String message = result.fold(
        value -> "OK " + value,
        problem -> "ERROR " + problem.code()
);
```

Type signature of `fold` here:

```text
Result<T>
    + (T → R)
    + (Problem → R)
        → R
```

Both callbacks return the same result type `R`. This allows:

- UI layers to render display text.
- HTTP adapters to return responses with appropriate status codes.
- Tests to extract values or assert failure details.
- Orchestrators to decide which effect to run once the branch is known.

### 14.1. `fold` Does Not Imply Purity in All Scenarios

If callbacks passed to `fold` write files or send alerts, calling `fold` triggers side effects. In our demo, `fold` builds a pure String, while `System.out.println` happens outside.

Another usage pattern:

```java
result.fold(
        value -> {
            gateway.save(value);
            return "saved";
        },
        problem -> {
            audit.record(problem);
            return "failed";
        }
);
```

This is a **sketch using application-defined `gateway`/`audit` ports**. That is completely reasonable inside an application shell, yet must never be called pure merely because it calls `fold`.

## 15. How Fail-Fast Composition Must Preserve Errors

Buggy implementations might do this:

```java
// Anti-pattern sketch:
Result<B> next(Result<A> source, Function<A, Result<B>> f) {
    if (source.isFailure()) {
        return Result.err(
                new Problem(UNKNOWN_SKU, "Unknown problem")
        );
    }

    return f(source.getValue());
}
```

This snippet is not standalone code; it illustrates the bug of **synthesizing a generic error code** when `source` already failed.

Given `Err(INVALID_QUANTITY)`, chaining must never rewrite it to `Err(UNKNOWN_SKU)`. A compliant combinator must **propagate the original error untouched**:

```text
Err(originalProblem).flatMap(f)
    = Err(originalProblem)
```

With Java records, two `Err` objects may differ in object identity yet carry equal `Problem` values. What matters is **error data and semantics**, not reference equality.

### 15.1. Adding Error Context Must Be Intentional

Sometimes adding stage context helps:

```text
INVALID_QUANTITY at parse, row=12
```

In that case, provide `mapError` or `withContext` on `Result`, rather than overwriting the original error code. Context additions should **enrich** errors without breaking callers branching on original codes.

## 16. Errors Are Data, Yet Not Every Error Should Be Treated Alike

Distinguish three tiers:

| Category | Examples | Typical Handling |
| --- | --- | --- |
| **Expected domain failures** | Unknown SKU, negative quantity | Typed `Err(Problem)` |
| **Integration/infrastructure failures** | Unreadable file, HTTP timeout | Named exceptions or boundary infrastructure Results |
| **Programming bugs / precondition violations** | Callback returning null against contract | Fail loudly, test/alert; never coerce to "not found" |

Some systems also choose to **model infrastructure errors as `Result`**. That works well when use cases branch explicitly on retries or fallbacks. Still, it never justifies catching `Throwable` indiscriminately and returning one generic `Err`.

### 16.1. Never Swallow Infrastructure Errors Just to Keep Chains Clean

This smells structurally wrong:

```java
// Avoid:
try {
    return Result.ok(httpClient.fetchPrice(sku));
} catch (Exception ignored) {
    return Result.err(
            new Problem(UNKNOWN_SKU, "No price")
    );
}
```

If an HTTP timeout occurs, returning `UNKNOWN_SKU` misleads users into thinking the SKU does not exist. Separate:

- Catalog validly reports no price for the SKU.
- Catalog service timed out or failed to respond.
- Response payload was malformed.
- Catalog returned an invalid negative price.

**Chaining contextual results is a tool for preserving failure details, never an excuse to erase them.**

## 17. JUnit 5 Tests: Correct Outputs and Preserved Errors

Fallible composition must be tested along **both paths**, especially verifying that on failure downstream steps **never execute**. Tests covering only happy-path values miss bugs like collapsing all errors into `UNKNOWN_SKU` or falling back to default unit prices.

Save in `FailureCompositionDemoTest.java` under your JUnit Jupiter test source root, in the same package as Section 11's `FailureCompositionDemo.java`.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

import org.junit.jupiter.api.Test;

class FailureCompositionDemoTest {

    private static FailureCompositionDemo.PriceTable prices() {
        return new FailureCompositionDemo.PriceTable(
                Map.of(
                        "BOOK", 100_000L,
                        "PEN", 40_000L,
                        "GOLD", Long.MAX_VALUE
                )
        );
    }

    private static FailureCompositionDemo.Problem failureOf(
            FailureCompositionDemo.Result<
                    FailureCompositionDemo.ReceiptRow
            > result
    ) {
        return result.fold(
                row -> {
                    throw new AssertionError(
                            "Expected Err, but got Ok"
                    );
                },
                problem -> problem
        );
    }

    @Test
    void validLineBecomesReceipt() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        " book ", " 2 "
                ),
                prices()
        );

        assertEquals(
                new FailureCompositionDemo.Ok<>(
                        new FailureCompositionDemo.ReceiptRow(
                                "BOOK",
                                2,
                                200_000L,
                                "BOOK x2 = 200000 VND"
                        )
                ),
                result
        );
    }

    @Test
    void missingInputHasItsOwnErrorCode() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        null, "1"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.MISSING_FIELD,
                failureOf(result).code()
        );
    }

    @Test
    void invalidSkuIsNotConvertedToUnknownSku() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BAD SKU", "1"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.INVALID_SKU,
                failureOf(result).code()
        );
    }

    @Test
    void nonNumericQuantityIsRejectedAtParse() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BOOK", "two"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.INVALID_QUANTITY,
                failureOf(result).code()
        );
    }

    @Test
    void zeroQuantityIsRejected() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BOOK", "0"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.INVALID_QUANTITY,
                failureOf(result).code()
        );
    }

    @Test
    void unknownSkuHasItsOwnErrorCode() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BAG", "1"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.UNKNOWN_SKU,
                failureOf(result).code()
        );
    }

    @Test
    void multiplicationOverflowIsReportedAsData() {
        var result = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "GOLD", "2"
                ),
                prices()
        );

        assertEquals(
                FailureCompositionDemo.ErrorCode.AMOUNT_OVERFLOW,
                failureOf(result).code()
        );
    }

    @Test
    void errorShortCircuitsFlatMap() {
        AtomicInteger called = new AtomicInteger();

        var originalProblem = new FailureCompositionDemo.Problem(
                FailureCompositionDemo.ErrorCode.INVALID_QUANTITY,
                "Bad quantity"
        );

        FailureCompositionDemo.Result<Integer> failed =
                FailureCompositionDemo.Result.err(
                        originalProblem
                );

        FailureCompositionDemo.Result<Integer> output =
                failed.flatMap(value -> {
                    called.incrementAndGet();
                    return FailureCompositionDemo.Result.ok(
                            value + 1
                    );
                });

        assertEquals(0, called.get());
        assertEquals(failed, output);
    }

    @Test
    void errorShortCircuitsMap() {
        AtomicInteger called = new AtomicInteger();

        var problem = new FailureCompositionDemo.Problem(
                FailureCompositionDemo.ErrorCode.INVALID_SKU,
                "Invalid SKU"
        );

        FailureCompositionDemo.Result<Integer> failed =
                FailureCompositionDemo.Result.err(problem);

        FailureCompositionDemo.Result<String> output =
                failed.map(value -> {
                    called.incrementAndGet();
                    return "Value=" + value;
                });

        assertEquals(0, called.get());
        assertEquals(
                new FailureCompositionDemo.Err<String>(problem),
                output
        );
    }

    @Test
    void mapAndFlatMapHaveDifferentResultShapes() {
        FailureCompositionDemo.Result<Integer> start =
                FailureCompositionDemo.Result.ok(5);

        FailureCompositionDemo.Result<
                FailureCompositionDemo.Result<Integer>
        > nested = start.map(value ->
                FailureCompositionDemo.Result.ok(
                        value * 2
                )
        );

        FailureCompositionDemo.Result<Integer> flat =
                start.flatMap(value ->
                        FailureCompositionDemo.Result.ok(
                                value * 2
                        )
                );

        assertEquals(
                new FailureCompositionDemo.Ok<>(
                        new FailureCompositionDemo.Ok<>(10)
                ),
                nested
        );

        assertEquals(
                new FailureCompositionDemo.Ok<>(10),
                flat
        );
    }

    @Test
    void twoPipelineRepresentationsProduceSameValue() {
        var input = new FailureCompositionDemo.RawOrderLine(
                "PEN", "3"
        );

        var direct =
                FailureCompositionDemo.process(input, prices());

        var composed =
                FailureCompositionDemo.buildPipeline(prices())
                        .apply(input);

        assertEquals(direct, composed);
    }

    @Test
    void composedPipelineKeepsSameFailure() {
        var input = new FailureCompositionDemo.RawOrderLine(
                "BAG", "1"
        );

        var direct =
                FailureCompositionDemo.process(input, prices());

        var composed =
                FailureCompositionDemo.buildPipeline(prices())
                        .apply(input);

        assertEquals(direct, composed);
        assertEquals(
                FailureCompositionDemo.ErrorCode.UNKNOWN_SKU,
                failureOf(composed).code()
        );
    }

    @Test
    void priceTableIsSnapshotNotMutableView() {
        Map<String, Long> mutable = new HashMap<>();
        mutable.put("BOOK", 100_000L);

        var snapshot =
                new FailureCompositionDemo.PriceTable(mutable);

        mutable.put("BOOK", 1L);
        mutable.put("NEW", 999L);

        var output = FailureCompositionDemo.process(
                new FailureCompositionDemo.RawOrderLine(
                        "BOOK", "2"
                ),
                snapshot
        );

        long amount = output.fold(
                row -> row.amountVnd(),
                problem -> -1L
        );
        assertEquals(200_000L, amount);

        assertThrows(
                UnsupportedOperationException.class,
                () -> snapshot.bySku().put("X", 1L)
        );
    }

    @Test
    void resultRejectsNullFromMapCallback() {
        var value = FailureCompositionDemo.Result.ok(5);

        assertThrows(
                NullPointerException.class,
                () -> value.map(number -> null)
        );
    }

    @Test
    void resultRejectsNullFromFlatMapCallback() {
        var value = FailureCompositionDemo.Result.ok(5);

        assertThrows(
                NullPointerException.class,
                () -> value.flatMap(number -> null)
        );
    }

    @Test
    void purePipelineHasStableOutputForSameInput() {
        var input = new FailureCompositionDemo.RawOrderLine(
                " BOOK ", "2"
        );

        var table = prices();

        assertEquals(
                FailureCompositionDemo.process(input, table),
                FailureCompositionDemo.process(input, table)
        );
    }

    @Test
    void streamCanKeepSuccessAndFailurePositions() {
        var pipeline =
                FailureCompositionDemo.buildPipeline(prices());

        var input = List.of(
                new FailureCompositionDemo.RawOrderLine(
                        "BOOK", "1"
                ),
                new FailureCompositionDemo.RawOrderLine(
                        "BAG", "1"
                ),
                new FailureCompositionDemo.RawOrderLine(
                        "PEN", "1"
                )
        );

        var results = input.stream()
                .map(pipeline)
                .toList();

        assertEquals(3, results.size());

        assertTrue(results.get(0)
                instanceof FailureCompositionDemo.Ok<?>);

        assertTrue(results.get(1)
                instanceof FailureCompositionDemo.Err<?>);

        assertTrue(results.get(2)
                instanceof FailureCompositionDemo.Ok<?>);
    }

    @Test
    void kleisliLeftIdentityForPureStep() {
        Function<Integer,
                FailureCompositionDemo.Result<Integer>> f =
                value -> FailureCompositionDemo.Result.ok(
                        value * 2
                );

        assertEquals(
                f.apply(7),
                FailureCompositionDemo.Result.ok(7)
                        .flatMap(f)
        );
    }

    @Test
    void kleisliRightIdentityForBothBranches() {
        FailureCompositionDemo.Result<Integer> ok =
                FailureCompositionDemo.Result.ok(7);

        FailureCompositionDemo.Result<Integer> err =
                FailureCompositionDemo.Result.err(
                        new FailureCompositionDemo.Problem(
                                FailureCompositionDemo.ErrorCode.INVALID_SKU,
                                "Bad SKU"
                        )
                );

        assertEquals(
                ok,
                ok.flatMap(FailureCompositionDemo.Result::ok)
        );

        assertEquals(
                err,
                err.flatMap(FailureCompositionDemo.Result::ok)
        );
    }

    @Test
    void kleisliAssociativityForPureFunctions() {
        Function<Integer,
                FailureCompositionDemo.Result<Integer>> f =
                n -> FailureCompositionDemo.Result.ok(n + 3);

        Function<Integer,
                FailureCompositionDemo.Result<Integer>> g =
                n -> FailureCompositionDemo.Result.ok(n * 2);

        FailureCompositionDemo.Result<Integer> start =
                FailureCompositionDemo.Result.ok(4);

        var left = start.flatMap(f).flatMap(g);

        var right = start.flatMap(
                n -> f.apply(n).flatMap(g)
        );

        assertEquals(left, right);
        assertEquals(
                new FailureCompositionDemo.Ok<>(14),
                left
        );
    }
}
```

### 17.1. Testing Fail-Fast Requires Observing "Not Called"

`errorShortCircuitsFlatMap` and `errorShortCircuitsMap` do more than check the returned `Err`. They use `AtomicInteger` to verify **the callback never ran on the failure branch**.

The counter here is an **API semantic testing tool**, not a hint to place counters in business mappers. In real applications, keeping callbacks pure makes optimization and reasoning about call counts straightforward.

### 17.2. Test Both Failures and Successes of Composed Functions

`twoPipelineRepresentationsProduceSameValue` verifies:

```text
process(raw, prices) ==
    buildPipeline(prices).apply(raw)
```

for a success case.

`composedPipelineKeepsSameFailure` verifies the same equality on the **failure path**. Testing only successes allows a broken `thenResult` to silently corrupt failure details while tests stay green.

### 17.3. Immutable Data Types Alone Do Not Prove Business Logic

`PriceTable` defensively copies its map, yet business checks remain essential:

- Which SKUs belong in the catalog?
- Are prices denominated in VND?
- Which effective timestamp do prices represent?
- Are discounts or taxes applicable?
- Does pricing come from an authoritative source rather than client-supplied numbers?

The `Result` pattern **preserves errors**, rather than replacing **business specifications**.

## 18. Reviewing `map` and `flatMap` via a Table

Suppose:

```text
x = Ok(5)
e = Err(INVALID_INPUT)

f(n) = n * 2
g(n) = Ok(n * 2)
h(n) = Err(REJECTED)
```

| Expression | Result |
| --- | --- |
| `x.map(f)` | `Ok(10)` |
| `e.map(f)` | `Err(INVALID_INPUT)` |
| `x.map(g)` | `Ok(Ok(10))` |
| `x.flatMap(g)` | `Ok(10)` |
| `x.flatMap(h)` | `Err(REJECTED)` |
| `e.flatMap(g)` | `Err(INVALID_INPUT)` |

In row `x.map(g)`, `g` returns a **Result**, so `map` simply wraps that output as a **value inside the outer Result**. `flatMap` joins **two Result computations** directly as intended.

### 18.1. When Is Nested `Result<Result<T>>` Meaningful?

Not every `Result<Result<T>>` is a mistake. Sometimes you must separate:

- Did the outer remote service call succeed?
- Inside the response, did an inner domain evaluation succeed?

However, when two layers appear accidentally from calling `map` instead of `flatMap`, they force extra unwrapping branches while adding zero information. If two contexts are genuinely distinct, give them meaningful domain names.

## 19. Identity Laws of Contextual Chaining

In Monad theory, algebraic laws make composition predictable. For our `Result`:

- `pure(x)` or `Result.ok(x)`: lifts a plain value into the success context.
- `flatMap`: chains a function returning a contextual result.

### 19.1. Left Identity

For `f:A → Result<B>`:

\[
pure(x).flatMap(f)=f(x)
\]

Wrapping a plain value in `Ok` and immediately calling `flatMap(f)` yields the exact same **value outcome** as calling `f(x)` directly.

```java
Function<Integer,
        FailureCompositionDemo.Result<Integer>> doubleIt =
        value -> FailureCompositionDemo.Result.ok(
                value * 2
        );

var direct = doubleIt.apply(5);

var wrapped =
        FailureCompositionDemo.Result.ok(5)
                .flatMap(doubleIt);

// direct and wrapped are both Ok(10).
```

### 19.2. Right Identity

For `r: Result<A>`:

\[
r.flatMap(pure)=r
\]

Example:

```text
Ok(5).flatMap(Ok::new) = Ok(5)
Err(E).flatMap(Ok::new) = Err(E)
```

On the `Err` branch, `pure` is never called because there is no success value to supply.

### 19.3. What to Verify in Java

These laws express **value-semantic equivalence** under an appropriate contract. They do not promise:

- Reference identity `==` between objects.
- Cached results.
- Identical stack traces across method references.
- Safe refactoring when callbacks perform side effects under arbitrary algebraic rewrites.

If `f` reads the clock, sends an email, or mutates a global variable, two expressions may match on one observation yet trigger different effects under other usages or optimizations. To rely on these laws when refactoring, keep callbacks pure and inputs well-defined.

## 20. Associativity Law: Regrouping Without Changing Failure Paths

Associativity of `flatMap`:

\[
(r.flatMap(f)).flatMap(g)
=
r.flatMap(x\rightarrow f(x).flatMap(g))
\]

Where:

\[
f:A\rightarrow Result<B>,\qquad
g:B\rightarrow Result<C>
\]

A three-stage chain:

```text
r
  ├─ Ok(a) -> f(a)
  │            ├─ Ok(b) -> g(b)
  │            └─ Err(e) -> Err(e)
  └─ Err(e0) -> Err(e0)
```

Whether grouped as `(r.flatMap(f)).flatMap(g)` or `r.flatMap(a -> f(a).flatMap(g))`, values and error paths remain identical under this rule.

### 20.1. Associativity Is Not Commutativity

**Never swap the order of steps** based on associativity.

```text
normalize → parse → price
```

cannot become:

```text
price → parse → normalize
```

because both types and business semantics break. Associativity only permits changing **grouping parentheses**, never **data-dependency order**.

### 20.2. Watch External State and Exceptions

If `f` queries a DB and `g` writes logs, restructuring the pipeline can alter **when resources open**, failure paths, or invocation counts in a larger system. Before treating algebraic laws as refactoring guarantees, check **full observable semantics**—especially I/O, retries, and transactions.

The Monad laws are a **design-contract target**, not an automatic proof that every method named `flatMap` in every codebase behaves properly.

## 21. Comparison with `Optional.flatMap`

In Java:

```java
import java.util.Optional;

Optional<String> sku =
        Optional.of("BOOK");

Optional<Long> price =
        sku.flatMap(code -> switch (code) {
            case "BOOK" -> Optional.of(100_000L);
            case "PEN" -> Optional.of(40_000L);
            default -> Optional.empty();
        });
```

Here:

```text
Optional<String> + (String → Optional<Long>)
    → Optional<Long>
```

If the SKU is absent, `Optional` becomes empty and subsequent steps skip.

### 21.1. Optional Fits When "Absent" Is Enough

An API looking up an optional field:

```java
Optional<String> findNickname(String customerId);
```

fits nicely if the domain only cares about **present vs. absent**.

In an order pipeline, however, a single `empty` hides:

- Syntactically malformed SKU.
- Valid SKU not found.
- Unit price out of bounds.
- Catalog connection failure.

When callers must distinguish causes, `Result` or a multi-branch domain type is more appropriate.

### 21.2. `Optional.map` and `Optional.flatMap` Have Specific Null Rules

`Optional.map(f)` silently converts a `null` mapper output into `Optional.empty()`. `Optional.flatMap(f)` requires a non-null `Optional` return value; returning `null` throws `NullPointerException`.

Consequently, you cannot blindly equate:

```java
optional.map(f).map(g)
```

with:

```java
optional.map(f.andThen(g))
```

if `f` can return `null`. In the first, `Optional` turns empty **before calling `g`**; in the second, `g` receives `null`.

This illustrates why **context semantics** must always be checked when rewriting compositions.

### 21.3. Never Use Optional to Hide Data Exceptions

Avoid:

```java
// Anti-pattern:
try {
    return Optional.of(Integer.parseInt(input));
} catch (Exception ignored) {
    return Optional.empty();
}
```

If callers must distinguish arithmetic vs. infrastructure failures, design explicit error codes. Only when the sole specification is "can this string parse as an int?" can a narrow exception-checked `OptionalInt` helper be reasonable.

**There is no rule saying "Result is always better than Optional."** Choose based on the information callers require.

## 22. Comparison with `CompletableFuture.thenCompose`

A function can return an asynchronous future result:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> sku =
        CompletableFuture.completedFuture("BOOK");
```

Chaining a plain transformation:

```java
CompletableFuture<Integer> length =
        sku.thenApply(String::length);
```

When the next step also returns a future:

```java
// Hypothetical method declared in the application:
// CompletableFuture<Long> fetchPriceAsync(String sku)

CompletableFuture<CompletableFuture<Long>> nested =
        sku.thenApply(code -> fetchPriceAsync(code));
```

We usually want:

```java
CompletableFuture<Long> price =
        sku.thenCompose(code -> fetchPriceAsync(code));
```

Snippets referencing `fetchPriceAsync` are **sketches**, not standalone programs. The type alignment is:

```text
CompletableFuture<A>
    + (A → CompletableFuture<B>)
        → CompletableFuture<B>
```

`thenCompose` chains asynchronous contextual steps—analogous in shape to `Result.flatMap`, yet carrying **different timing and failure semantics**.

### 22.1. Future Failure Does Not Automatically Become a Domain Result Error

`CompletableFuture` typically encodes failures as **exceptional completion**. `thenCompose` propagates exceptional completion per future semantics without converting `IOException` into `UNKNOWN_SKU` or `AMOUNT_OVERFLOW`.

If combining both layers:

```text
CompletableFuture<Result<Quote>>
```

you must decide:

- Should infrastructure future failures be translated into `Result.err`?
- If yes, at which boundary?
- Does a `Result.err` fail the future exceptionally? Typically no—it is a **normal future completion** holding a domain failure value.
- On timeout or cancellation, must underlying work be aborted or compensated?

These are two **meaningfully distinct nested contexts**, not layers to flatten casually.

### 22.2. Futures Do Not Guarantee Idempotency

If an external callback retries, duplicate writes can occur. `thenCompose` only chains async dependencies; transactions, retries, authorization, and **exactly-once** notifications are separate responsibilities.

## 23. Comparison with `Stream.flatMap`

`Stream.flatMap` maps each element to a stream of results:

```java
import java.util.List;

List<List<String>> groups = List.of(
        List.of("BOOK", "PEN"),
        List.of("BAG")
);

List<String> all = groups.stream()
        .flatMap(List::stream)
        .toList();

// [BOOK, PEN, BAG]
```

Its type pattern is roughly:

```text
Stream<A> + (A → Stream<B>) → Stream<B>
```

Here the context is **multiplicity (zero, one, or many values)** rather than **success/failure**.

### 23.1. Do Not Flatten Order Errors Away

A dangerous snippet:

```java
// Suppose catalog.findPrice returns OptionalLong.
// Missing SKUs get silently dropped from the pipeline.
long total = lines.stream()
        .flatMapToLong(line ->
                catalog.findPrice(line.sku()).stream()
        )
        .sum();
```

This sketch omits quantity multiplication. It highlights a trap: if the domain mandates **every SKU must be priced**, flattening `Optional` into `Stream` silently discards missing SKUs and yields an understated total.

Concise code is not always **business-information-preserving**. When missing items are errors, use `Result` or explicit checks rather than filtering them out.

### 23.2. Lazy Evaluation Differs from Eager Result

Our custom `Result.flatMap` **evaluates its callback eagerly** on `Ok`. `Stream.flatMap` is a **lazy** intermediate operation running only when a terminal operation consumes the Stream. Therefore, never rely on Stream callback counts to write audits or send emails.

## 24. Fail-Fast vs. Error Accumulation Are Different Strategies

Our `Result.flatMap` **stops at the first failure** along the flow.

Yet validating a registration form with:

- Malformed email.
- Too-short password.
- Invalid birth date.

often demands returning **all independent errors at once** so users can fix them together.

That motivates **Validation/Applicative** patterns instead of fail-fast `Result` chains for independent checks.

### 24.1. Comparison

| Criterion | Fail-Fast `Result.flatMap` | Accumulating `Validation` |
| --- | --- | --- |
| Next step depends on previous step's success value | **Well suited** | Only with explicit dependency support |
| Multiple independent checks on the same payload | Reports only the first failure in order | Can collect all failures |
| Error representation | Single `Problem` | Usually non-empty `List<Problem>` |
| Check order | Determines which failure wins first | Needs deterministic error-list ordering rules |
| Composition | `flatMap`/`bind` | `map`/`ap` or applicative combinators |
| Example | Parse SKU → look up price → compute amount | Independently check email, name, birth date |

### 24.2. Cannot Accumulate Across Missing Dependent Values

Suppose quantity must parse into an `int` before multiplying. If parsing fails, no valid integer exists to multiply. **You cannot also report an "overflow on multiplication" error without fabricating a placeholder quantity.**

You can **accumulate independent checks upfront**, then enter a fail-fast pipeline for dependent stages. Both models complement each other.

### 24.3. Batch Error Accumulation vs. Per-Line Fail-Fast

Across 1,000 order lines, at least two distinct decisions exist:

1. Within **each line**, halt downstream steps once an earlier step fails.
2. At the **batch level**, keep processing remaining lines to collect all failing lines?

A sound design can evaluate each line via fail-fast `Result`, gather `List<Result<ReceiptRow>>` preserving row indices, and reject the batch if any row erred. That **does not turn single-line `Result` into Applicative**; it is batch-level orchestration.

## 25. Combining Multiple Result Rows: Choosing "Sequence"

Suppose we have:

```text
[
    Ok(ReceiptRow A),
    Err(INVALID_QUANTITY),
    Ok(ReceiptRow C)
]
```

Two distinct aggregate shapes exist:

```text
List<Result<ReceiptRow>>
```

versus:

```text
Result<List<ReceiptRow>>
```

They are **not informationally equivalent**.

### 25.1. Keeping Per-Row Results

```text
List<Result<Row>>
```

preserves each row's position and outcome. It helps when:

- Reporting errors by row index.
- Allowing partial batch imports.
- Counting succeeded vs. failed rows.
- Displaying every discovered error.

If rows contain sensitive payloads, enforce appropriate retention/logging policies.

### 25.2. Collapsing into One Result for the Whole List

```text
Result<List<Row>>
```

typically models an all-or-nothing policy:

- Succeeds **only if every row is valid**.
- Fails if at least one error occurs.

This operation is often called `sequence` or `traverse`. If implemented **fail-fast**, it stops at the first error encountered. If **accumulating multiple errors**, the error type must store multiple `Problem`s or use a Validation strategy.

### 25.3. Illustrating Fail-Fast Sequence by Value

An illustrative algorithm starts at:

```text
Ok([])
```

and for each `Result<Row>`:

```text
Ok(rows) + Ok(row) → Ok(rows + row)
Ok(rows) + Err(e)  → Err(e)
Err(e) + anything  → Err(e)
```

Once an error occurs, later values are excluded and the earlier error stays intact. Note, however, that copying a growing list per item costs `O(n²)` overall. For large batches, a **local mutable builder** checking fail-fast and freezing into an immutable snapshot upon completion can be efficient while preserving pure value semantics externally.

## 26. Do Not Mask Failures by Falling Back to Fake Success Defaults

An anti-pattern:

```java
// Not recommended:
Result<Long> priceResult = lookupPrice(sku);

long price = priceResult.fold(
        found -> found,
        problem -> 0L
);
```

This sketch refers to `Result<Long>` and `lookupPrice` from a hypothetical app. Turning a missing SKU or catalog outage into `0L` lets the system issue **fake zero-cost quotes**.

Core takeaways:

- **Fallback is a business policy decision**, never a blanket default across all errors.
- When fallback applies, specify **exact error codes** eligible for fallback.
- When errors are transient, retry at the boundary per policy.
- Whenever fallback affects money, security, or permissions, test and audit thoroughly.

### 26.1. `recover` Can Help When Governed by a Contract

A Result library may expose:

```text
recover: Result<T> × (Problem → T) → T
orElse: Result<T> × T → T
mapError: Result<T,E1> × (E1 → E2) → Result<T,E2>
```

These differ from `flatMap`:

- `flatMap` extends the **success path** with another fallible computation.
- `recover` handles the **error path** to supply a fallback value.
- `mapError` transforms only error metadata without touching success values.

Named operations with clear contracts let reviewers see **which failures get replaced and with what**. Never abuse `fold` to quietly turn every failure into `0`.

## 27. Keeping Side Effects at the Proper Boundary

In this lesson, `PriceTable` lives already in memory. Real applications may fetch catalogs via HTTP, JDBC, or CSV files.

A typical architecture:

```mermaid
flowchart TD
    A["HTTP request / input file"] --> B["Adapter: read and prepare data"]
    B --> C["Immutable snapshot"]
    C --> D["Core: normalize → parse → lookup → calculate"]
    D --> E{"Result?"}
    E -->|"Ok"| F["Shell: respond / persist result"]
    E -->|"Err"| G["Shell: translate error appropriately"]
    B -. "Source failure" .-> H["I/O boundary / retry / monitoring"]
```

### 27.1. Never Hide Service Calls Inside Mappers and Claim Purity

```java
// Sketch needing careful review:
Result<PricedLine> price(RequestedLine request) {
    long value = repository.currentPrice(request.sku());
    return Result.ok(new PricedLine(
            request.sku(),
            request.quantity(),
            value
    ));
}
```

Even though this returns `Result`, it **triggers a read side effect** depending on database state, timing, transactions, and network errors. `Result` is merely a **return-value shape**, not proof of purity.

A clearer separation:

```text
Shell:
    load price table / snapshot / rules
Core:
    process(raw, immutablePriceTable) → Result<ReceiptRow>
Shell:
    persist / render / respond
```

### 27.2. Modeling Infrastructure Errors as Result When Appropriate

If a use case wants every failure modeled in one named pipeline, adapters can return:

```text
Result<PriceSnapshot>
    ├─ Ok(snapshot)
    └─ Err(SOURCE_UNAVAILABLE)
```

Inside the core, shared `Problem` or explicit error variants work cleanly—just specify **timeouts, cancellation, retries, and root-cause preservation** rather than flattening outages into `UNKNOWN_SKU`.

### 27.3. Never Perform I/O Inside Potentially Retried Callbacks

APIs such as `AtomicReference.updateAndGet` can **re-invoke updaters** on contention. Placing emails, charges, or DB writes inside such callbacks triggers duplicate effects even when only one state transition wins.

Our `Result.flatMap` does not retry by itself, yet wrapping the pipeline in an **outer retry loop** replays every callback inside it. Keeping the core pure prevents duplicating external side effects.

## 28. Avoid Overusing `Result<Result<T>>` or Multi-Layer Wrappers

If a pipeline produces:

```text
Optional<Result<Optional<Result<Quote>>>>
```

readers must constantly ask:

- What does an empty outer Optional mean?
- Does the first Result failing differ from the inner Result failing?
- Does an empty inner Optional mean SKU missing or never evaluated?
- Failures at which layer trigger retries?

Occasionally nested contexts **are genuinely needed**—such as deferred futures or three independent status layers. Yet whenever wrappers pile up from misusing `map` or avoiding domain names, redesign the model.

### 28.1. Name Domain States Explicitly

Instead of undocumented `Optional<Result<Optional<Quote>>>`, consider:

```java
sealed interface QuoteState
        permits NotRequested, Ready, Rejected {}

record NotRequested() implements QuoteState {}

record Ready(Quote quote) implements QuoteState {}

record Rejected(QuoteProblem problem)
        implements QuoteState {}
```

This sketch assumes application-defined `Quote` and `QuoteProblem`. Clear names tell readers **exactly which states are legal**. Conversely, do not build a full sealed hierarchy when simple two-way presence/absence is enough.

### 28.2. `Result` Does Not Replace Business Rules

A flexible Result type can represent any failure, yet you still must answer domain questions:

- Can uncataloged SKUs still be ordered manually?
- Is a `0` VND price valid or a warning?
- Does one bad row reject the whole batch or allow partial import?
- Should transient source failures retry?
- Should overflows trigger `BigInteger` pricing or rejection?

Types **express these decisions clearly**; they never invent business policy on their own.

## 29. How to Review a Fallible Pipeline

When reading:

```java
return normalize(raw)
        .flatMap(this::parse)
        .flatMap(this::lookup)
        .flatMap(this::calculate)
        .map(this::render);
```

ask in order:

1. Does `normalize` handle raw/null inputs safely?
2. Does `parse` convert expected format errors into `Result` without leaking uncaught expected exceptions?
3. Does `lookup` run purely on a snapshot rather than hitting a live database?
4. Does `calculate` use exact overflow-checked arithmetic and clear currency units?
5. Does `render` strictly build a value without dispatching notifications?
6. When an error occurs, does `flatMap` **preserve that exact error and skip downstream callbacks**?
7. On full success, is the final type exactly `Result<ReceiptRow>`?
8. Can readers pinpoint failure causes by code and stage?
9. Did any nested wrapper appear due to using `map` instead of `flatMap`?
10. Are fallback and retry policies approved and tested?

A concise chain alone never guarantees good design. **Per-step contracts** remain the foundation of reliability.

## 30. Comparing Control-Flow Patterns

| Pattern | Best Suited For | Watch Out For |
| --- | --- | --- |
| Explicit `if/else` | Few branches needing crystal-clear local error reasons | Repetitive boilerplate across many similar steps |
| Boundary `try/catch` | APIs/parsers throwing expected exceptions | Overly broad catches hiding bugs |
| `Optional.flatMap` | Simple present/absent chains | Loses failure codes/reasons |
| `Result.flatMap` | Dependent steps needing first error preserved | Fail-fast; does not accumulate all errors |
| `Validation` | Multiple independent checks reporting every error | Cannot feed dependent steps once an earlier check failed |
| `CompletableFuture.thenCompose` | Async steps returning futures | Needs dedicated timeouts, executors, cancellation |
| `Stream.flatMap` | Zero-to-many outputs per element | Can silently drop rows/errors if flattened carelessly |
| Named domain state ADT | Distinct domain lifecycle states | Keep state invariants and naming tight |
| Kleisli `thenResult` | Composing/reusing multiple `A→Result<B>` functions | Avoid generic over-abstraction for small flows |

No single operator fits every scenario. **Output shape and information preservation** determine the right composition style.

## 31. Common Misconceptions

**"`Function.andThen` understands `Result` natively."** No. It wires raw return types directly; `Result<B>` does not match `B`.

**"A fallible step should use `map` instead of `flatMap`."** Wrong when the callback returns `Result`; `map` creates `Result<Result<T>>`.

**"Every `map` should be rewritten as `flatMap`."** No. When callbacks return plain values directly, `map` is cleaner.

**"`flatMap` always represents error handling."** No. `Stream.flatMap` handles multiplicity, `Optional.flatMap` handles absence, and `Result.flatMap` handles success/failure.

**"On `Err`, downstream steps still run to supply defaults."** False under fail-fast contracts. Fallbacks are explicit error-recovery operations governed by policy.

**"`Err(INVALID_QUANTITY)` can be replaced with `Err(UNKNOWN_SKU)` since both are failures."** No if callers branch on root cause. Preserve or translate errors intentionally.

**"A String error type suffices for every app."** Usually too weak when machines branch on codes, trigger retries, or localize UI responses.

**"Result catches all exceptions automatically."** No. Our implementation catches narrowly at expected failure points; out-of-contract mapper bugs still throw.

**"Returning Result guarantees code is pure."** No. Callbacks can still query DBs, write files, or capture mutable state.

**"`Result.flatMap` is inherently lazy."** No. In our demo, `Ok.flatMap` evaluates the callback eagerly when called.

**"Monad requires installing a heavy framework."** No. The `map`/`flatMap` laws guide reasoning; a minimal sealed Result or explicit branching often suffices.

**"Associativity allows reordering pipeline steps."** No. It only regroups parentheses while preserving data-dependency order.

**"Fail-fast Result collects every form validation error."** No. It preserves the first error on the path; use Validation to accumulate independent checks.

**"Even if quantity parsing fails, we can still report multiplication overflow."** Impossible without a valid quantity; never fabricate dummy numbers.

**"Using `Optional.empty()` for timeouts and not-found is identical."** No. It destroys the distinction between retryable outages and bad inputs.

**"`CompletableFuture.thenCompose` guarantees exactly-once delivery."** No. It sequences async steps; transactions and idempotency belong elsewhere.

**"`Result<List<T>>` keeps per-row errors just like `List<Result<T>>`."** No if the error side carries only a single `Problem`.

**"An immutable `PriceTable` record proves client-sent prices are trustworthy."** No. Price authority and versioning must still be enforced.

**"Returning null from a callback should turn into `UNKNOWN_SKU`."** No. Violating non-null contracts is a bug distinct from named domain failures.

**"Every nested Optional/Result/Future must be flattened."** Not when nested layers convey distinct meanings. Know what information flattening discards first.

**"More `flatMap` calls make code more functional."** No. Clarity of data flow and error semantics matters—not operator count.

**"Treating errors as data eliminates the need for logging/tracing."** No. Observability at boundaries with secret redaction and correlation IDs remains essential.

## 32. Lesson Completion Checklist

- [ ] I can distinguish `A→B` from `A→Result<B>`.
- [ ] I can explain why two `Result`-returning functions cannot compose directly with ordinary `andThen`.
- [ ] I choose `map` when a callback returns a plain value directly.
- [ ] I choose `flatMap` when a callback returns a value in the same context.
- [ ] I know `Err` must preserve its error and skip downstream callbacks under fail-fast semantics.
- [ ] I define clear error codes for bad inputs, missing SKUs, and arithmetic overflow.
- [ ] I avoid using `Optional.empty()` to mask distinguishable infrastructure errors.
- [ ] I know `Result` does not swallow arbitrary exceptions and understand boundary exception translation.
- [ ] I know `fold` handles both branches and may be pure or effectful depending on its callbacks.
- [ ] I can compose `A→Result<B>` with `B→Result<C>` via Kleisli composition.
- [ ] I understand left identity, right identity, and associativity over well-behaved callbacks.
- [ ] I never confuse associativity with commutativity (step reordering).
- [ ] I distinguish `Optional.flatMap`, `Result.flatMap`, `Stream.flatMap`, and `thenCompose`.
- [ ] I know when to use fail-fast chains vs. accumulating `Validation`.
- [ ] I know the difference between `List<Result<T>>` and `Result<List<T>>`.
- [ ] I avoid accidental nested wrappers caused by misusing `map`.
- [ ] I keep I/O, transactions, and retries at layers with clear ownership.
- [ ] I write tests verifying **subsequent steps skip on failure** and **error codes stay intact**.
- [ ] I write tests for overflow, null callbacks, immutable data, and happy paths.
- [ ] I can walk through a pipeline by stating **input/output types at each stage**.

## 33. Applied Exercises

### Exercise 1 — Finding Type Boundaries

Given:

```text
parse: String → Result<Integer>
price: Integer → Result<Long>
label: Long → String
```

Why cannot `parse.andThen(price)` compose directly? Write the valid expression using `flatMap` or a two-step Kleisli helper.

### Exercise 2 — Choosing `map` vs. `flatMap`

Given `r:Result<Integer>`, determine the result types of:

```java
r.map(n -> n * 2)
r.map(n -> Result.ok(n * 2))
r.flatMap(n -> Result.ok(n * 2))
```

Which expression produces `Result<Result<Integer>>`?

### Exercise 3 — Tracing the Failure Path

Construct `Err(INVALID_QUANTITY)` and chain three `flatMap` calls onto it. Diagram which callbacks **do not execute**, the final error code, and why.

### Exercise 4 — Distinguishing Three Independent Failures

Using `FailureCompositionDemo`, run:

- `RawOrderLine("BAD SKU", "2")`.
- `RawOrderLine("BOOK", "two")`.
- `RawOrderLine("BAG", "1")`.

At which stage does each fail? Write tests verifying none collapse into one generic failure code.

### Exercise 5 — Overflow

Add `"GOLD" → Long.MAX_VALUE` to the price table, process quantity `2`, and assert `AMOUNT_OVERFLOW`. Why is `Math.multiplyExact` superior to unchecked `price * quantity` in VND pricing examples?

### Exercise 6 — Null Callbacks

Evaluate:

```java
Result.ok(3).map(n -> null)
Result.ok(3).flatMap(n -> null)
```

Describe how the lesson's implementation behaves. Why does it not return `UNKNOWN_SKU` or an ordinary data error?

### Exercise 7 — Implementing `thenResult`

Given two functions `A→Result<B>` and `B→Result<C>`, write a generic helper returning `A→Result<C>`. State the conditions needed to regroup nested `thenResult` calls via associativity.

### Exercise 8 — Two Equivalent Representations

Run `process(raw, prices)` and `buildPipeline(prices).apply(raw)` on a valid line, a malformed quantity line, and an unknown SKU line. Compare results via `assertEquals` rather than comparing `Function` object identities.

### Exercise 9 — Writing a Fail-Fast Test

Create a failing `Result` and a callback incrementing an `AtomicInteger` inside a test. Call `flatMap` and assert the counter remains `0`. Explain why this check adds value beyond comparing `Err` values.

### Exercise 10 — Turning Expected Exceptions into Data

A legacy parser throws `NumberFormatException` on invalid quantity strings. Write a `parseQuantity` step returning `Result<Integer>` with `INVALID_QUANTITY` without catching `Throwable`. Explain the boundary between expected errors and bugs.

### Exercise 11 — Which Failures Allow Fallback?

A system wants to fall back to cached older unit prices when the catalog times out, yet **never** fall back when an SKU legitimately does not exist. Design suitable error types and recovery policy. Why would `Optional.empty()` fail both cases?

### Exercise 12 — Left Identity Law

Given a pure function `f(n)` returning `Ok(n+3)` when valid, compare:

```text
Result.ok(7).flatMap(f)
f(7)
```

Include a test case where `f` returns an error.

### Exercise 13 — Right Identity Law

Take an `Ok(7)` and an `Err(INVALID_SKU)`. Check:

```text
r.flatMap(Result::ok) = r
```

Why is equality here **Result value equality** rather than `==` object identity?

### Exercise 14 — Associativity Law

Create two pure functions `f:Integer→Result<Integer>` and `g:Integer→Result<Integer>`. Compare:

```text
r.flatMap(f).flatMap(g)

r.flatMap(n -> f(n).flatMap(g))
```

Test with both a succeeding `r` and a failing `r`. Explain why swapping `g` and `f` is a different problem altogether.

### Exercise 15 — Choosing Optional vs. Result

A customer nickname lookup legitimately returns empty. A quote calculator can fail due to bad quantity, missing SKU, or arithmetic overflow. Choose `Optional` or `Result` for each and explain what information must be preserved.

### Exercise 16 — Three States That Cannot Be Flattened Casually

An `Optional<Optional<String>>` encodes: unconfigured, configured-but-empty, and configured-with-value. If flattened to `Optional<String>`, which states collapse together? Propose a clearly named sealed type.

### Exercise 17 — Validation Model

A signup form has an invalid email, a short password, and an invalid birth date. Design a `Validation<List<Problem>,User>` style to return multiple independent errors. Point out where a step must still wait for a valid value before running.

### Exercise 18 — Sequencing a List

Given:

```text
[Ok(A), Err(BAD_ROW), Ok(C)]
```

Contrast `List<Result<T>>` and `Result<List<T>>`. Which fits **partial import**? What policy does **all-or-nothing** require?

### Exercise 19 — Nested Futures

Suppose `fetchAsync(id)` returns `CompletableFuture<Customer>`. Identify the types of:

```java
future.thenApply(this::fetchAsync)
future.thenCompose(this::fetchAsync)
```

Why do neither handle retries, timeouts, cancellation, or duplicate writes by themselves?

### Exercise 20 — Two Independent Contexts

A workflow returns `CompletableFuture<Result<Quote>>`. Explain how exceptional future completion differs from `Result.err(UNKNOWN_SKU)`. When and at which boundary should future failures translate into named application errors?

### Exercise 21 — Stream Flattening Dropping Data

A program uses `flatMap(Optional::stream)` to drop unpriced SKUs and sums the rest. If a user orders three SKUs and one is missing, why is the result wrong? Rewrite it under an order-rejection policy.

### Exercise 22 — Refactoring Side-Effecting Mappers

A `Result.flatMap` callback queries a repository and writes logs. Analyze whether it remains pure, which I/O failures risk being obscured, and how to separate snapshots/adapters from the calculation core.

### Exercise 23 — Enriching Errors with Row Context

Add `rowNumber` to `Problem` when importing multi-row CSVs. Design `mapError` or batch-level wrapping that **preserves the original `ErrorCode`** instead of flattening all errors to `BAD_ROW`.

### Exercise 24 — Strengthening PriceTable

Currently `PriceTable` uses `Map.copyOf`. Write a test mutating the caller's map after creating `PriceTable` and verifying outputs remain unchanged. If the map stored `MutablePrice` instead of `Long`, what defensive copying or types would be needed?

### Exercise 25 — Fault-Tolerant API Design Critique

A team proposes replacing all errors with `Optional.empty()` to shrink branching code. Write a code review noting the impact on retries, customer support, audit logs, UI error messages, and financial accuracy.

### Exercise 26 — Measuring Abstraction Cost

Across millions of rows, compare a `Result.flatMap` chain against an explicit error-checking loop. Design a benchmark measuring allocations, throughput, and memory. Why should error contracts never be dropped prematurely without evidence?

### Exercise 27 — Multi-Step Refactoring Plan

Take legacy code structured as:

```text
validate → lookup → calculate → render
```

heavily relying on `try/catch` and `null`. Draft a refactoring plan:

1. Classify errors and states to preserve.
2. Define immutable value types per stage.
3. Convert expected failures into `Result` at the proper boundaries.
4. Wire stages using `map`/`flatMap` per signature.
5. Add regression tests for success and every failure path.
6. Audit callbacks for purity and hidden I/O.
7. Benchmark only after correctness is protected.

### Exercise 28 — Explaining Monads at the Model Level

Without building a framework, use `Result.ok` and `flatMap` to express the three identity/associativity laws in prose and formulas. Explain why they help compose fallible steps, and what practical Java caveats require care during refactoring.

### Self-Check Question

**Why do `f:A→Result<B>` and `g:B→Result<C>` require a dedicated chaining operation instead of plain `f.andThen(g)`?**

**Because `f` returns `Result<B>`, not a plain `B`.** `g` expects `B`. A contextual combinator like `flatMap`/Kleisli composition inspects the context: when `f` yields `Ok(b)`, it calls `g(b)`; when `f` yields `Err(e)`, it preserves the error and skips `g`. The final result is **`Result<C>`**, avoiding nested `Result<Result<C>>` and retaining the exact failure reason.

## 34. Summary

**Fallible composition** expands our mental model from "one function's output feeds the next function's input" to "one function's output carries **a context that must be interpreted and preserved**."

Five principles to keep in mind:

1. **Read types carefully.** `A→Result<B>` cannot connect directly to `B→Result<C>` via ordinary `Function.andThen`. Composition must understand `Result`'s structure.
2. **Choose `map` vs. `flatMap` by callback return type.** `map` fits `A→B`, whereas `flatMap` fits `A→Result<B>`. This prevents redundant wrapper layers and keeps a single error channel.
3. **Preserve failure semantics.** The `Err` branch must retain modeled error causes, halt dependent downstream steps, and avoid fabricating default values or generic codes.
4. **Distinguish contexts.** `Optional` models presence/absence, `Result` models success/failure, `CompletableFuture` adds asynchrony, and `Stream` models multiplicity. Neither `flatMap` nor `thenCompose` means blindly "strip any wrapper."
5. **Keep side effects at the boundary.** Snapshot price tables, overflow checks, and rendering belong in the pure core. Network I/O, timeouts, retries, persistence, and auditing belong in boundaries with dedicated contracts. `Result` does not turn a database query into a pure function.

The identity and associativity laws of `flatMap` give us a vocabulary for **chaining dependent computations without manual error checks on every line**. Still, never chase long chains for their own sake: when business branching, error kinds, or effects grow complex, named domain types and explicit orchestration can be clearer.

The goal of this lesson is looking at a pipeline:

```java
normalize(raw)
    .flatMap(this::parse)
    .flatMap(this::lookup)
    .flatMap(this::calculate)
    .map(this::render);
```

and explaining **the data type at each stage, execution order, where evaluation halts on failure, which error is preserved, and why the final step uses `map`**. That forms a pragmatic foundation for deeper study of Functor, Applicative, Monad, and reliable functional software design.
