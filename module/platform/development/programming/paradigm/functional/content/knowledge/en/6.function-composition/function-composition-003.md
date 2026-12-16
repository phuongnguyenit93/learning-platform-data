# Data Pipelines and Separating Steps by Responsibility

A functional-style program is often described as **data flowing through small transformations**: receiving input, interpreting it into typed values, normalizing, verifying business rules, computing, and producing output. Each step should have **one clear meaning**, while the whole pipeline tells a story that can be read, tested, and modified.

Look at this example:

~~~java
var output = input.stream()
    .map(this::f)
    .filter(this::p)
    .map(this::g)
    .toList();
~~~

We see how Java `Stream` operators are chained, yet cannot tell why `f`, `p`, and `g` exist. Another version reveals responsibilities:

~~~java
var summaries = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .map(OrderPipeline::normalizeParsedLine)
    .map(OrderPipeline::validateNormalizedLine)
    .map(OrderPipeline::calculatePricedLine)
    .map(OrderPipeline::toLineSummary)
    .toList();
~~~

The second chain expresses: **parse imported data → normalize → validate → calculate price → build summary**. This readability comes from **function names, input/output types, and per-step contracts**, not merely from `map` syntax.

This lesson belongs to the **Function Composition** chapter of the **FUNCTIONAL_PROGRAMMING** module. We apply pure-function thinking, immutable data, higher-order functions, and composition, while showing the impact of **transformation order, errors, lazy evaluation, and side effects**. The goal is not turning every flow into one long Stream, but **separating responsibilities that can be reasoned about and connecting them with accurate semantics**.

Examples use **Java 17** and require no external libraries. Standalone snippets note when they depend on types defined in earlier sections; near the end of the lesson is a complete Java 17 program that can be copied into a single file and compiled.

## 1. Learning Objectives

Upon completing this lesson, you can:

- Recognize a pipeline as a **composition of multiple transformations**, not merely a chain of calls.
- Properly define responsibilities and **input → output → error** contracts for each stage.
- Distinguish `parse`, `normalize`, `validate`, `calculate`, `project`, and steps involving I/O.
- Name and define records for intermediate data states.
- Use `Function.andThen` and `Function.compose` in the right order and with matching types.
- Combine transformations with `Stream.map`, `filter`, `flatMap`, and terminal operations.
- Understand why `filter` does not replace `validate` when errors must be reported.
- Choose representations for **missing data** and **typed failures** during composition.
- Design pipelines with a pure core and clear I/O boundaries, avoiding hidden side effects in callbacks.
- Handle ordering dependencies, lazy evaluation, short-circuiting, and differences between per-element pipelines and batch processing.
- Write unit tests and property tests for individual stages and the overall pipeline.
- Evaluate trade-offs regarding step count, allocations, debuggability, and performance.

**Completion criterion:** build an order-line import pipeline in Java 17 such that for two valid lines the total payable amount is **118,000 cents**, every stage has clear responsibility, and source data remains unmodified.

## 2. A Pipeline Is More Than Dots Connecting Methods

Mathematically, a composition can be written:

\[
f:A\rightarrow B,\quad
g:B\rightarrow C,\quad
h:C\rightarrow D
\]

and:

\[
(h\circ g\circ f):A\rightarrow D
\]

To evaluate on a value `a`, we perform:

\[
a\xrightarrow{f}b\xrightarrow{g}c\xrightarrow{h}d
\]

A pipeline is a way to present **transformation flow and data dependencies**. To be useful in software design, each arrow must also answer:

1. What **type does this step take**, and what conditions has the input already met?
2. What **does this step guarantee** for the output?
3. Can this step **fail, omit a result, or perform side effects**?
4. Which step **must run first** so subsequent steps remain meaningful?

Two pipelines with the same number of `map` calls are not necessarily equivalent. Changing the order of normalization and validation, or placing I/O inside an apparently pure transformation, can alter observable outcomes.

### Smaller Responsibilities Are Not Automatically Better

If every step is just a wrapper calling a single accessor without adding a domain name or new invariant, the pipeline can become harder to follow. The goal is **one meaningful responsibility**, not one line of code per function.

## 3. Contract of a Stage

We can view a simple pure stage as:

~~~text
Stage<Input, Output>
    ├─ preconditions on Input
    ├─ transformation
    ├─ postconditions on Output
    └─ published error policy
~~~

In Java, you do not have to create an interface named `Stage`. Regular methods with clear names and signatures suffice:

~~~java
ParsedLine parseRawLine(RawLine raw);
NormalizedLine normalizeParsedLine(ParsedLine parsed);
ValidatedLine validateNormalizedLine(NormalizedLine normalized);
PricedLine calculatePricedLine(ValidatedLine valid);
~~~

Here, return types also serve as documentation: **a `RawLine` cannot be passed directly to a function expecting `ValidatedLine`** without going through the required steps.

### Naming by Business Meaning

| Stage | Purpose | Must not silently do |
| --- | --- | --- |
| `parseRawLine` | Convert string representations into numeric types | Save to database |
| `normalizeParsedLine` | Bring SKU to specified canonical form | Arbitrarily alter unit price |
| `validateNormalizedLine` | Check domain rules | Silently drop invalid lines |
| `calculatePricedLine` | Compute amounts using known policy | Submit payment |
| `toLineSummary` | Project result into summary shape | Write external audit log |
| `persistOrder` | Save to durable storage | Pretend to be a pure transformation |

A function can have a broader responsibility if it represents **one cohesive domain operation**, yet each helper needs a contract specific enough to pinpoint where failures occur.

## 4. Case Study: Importing Order Lines From an External System

Suppose an import service receives order lines containing:

- `sku`: product code as a string.
- `quantityText`: quantity as an integer string.
- `unitPriceCentsText`: unit price as a string, in **cents**.

Illustrative rules:

1. `quantityText` and `unitPriceCentsText` must parse to `int` and `long`, respectively.
2. SKU is case-insensitive, trimmed of leading/trailing whitespace, and normalized with `Locale.ROOT`.
3. A valid SKU contains only uppercase Latin letters, digits, and hyphens, and is non-empty.
4. Quantity must be **greater than 0**; unit price must be **non-negative**.
5. Pre-discount amount = `quantity × unitPriceCents`, using checked arithmetic.
6. If subtotal is **at least 100,000 cents**, apply a 10% discount; discount amount is rounded down via integer division since subtotal is non-negative.
7. Payable amount = subtotal − discount; perform no I/O in the calculation step.

This is a **hypothetical lesson policy**, not a universal rule for all sales systems. If SKUs are actually case-sensitive, uppercasing would be a business bug; if money has multiple currencies, using just `long cents` without currency would under-model the domain.

Diagram:

~~~text
           RawLine
              │
      parseRawLine
              ▼
          ParsedLine
              │
   normalizeParsedLine
              ▼
        NormalizedLine
              │
 validateNormalizedLine
              ▼
         ValidatedLine
              │
  calculatePricedLine
              ▼
           PricedLine
              │
       toLineSummary
              ▼
          LineSummary
~~~

A named stage makes **a concrete promise** about the data state reached. When diagnosing bugs, we do not have to re-read the entire chain to know whether a calculation receives a raw SKU or a normalized SKU.

## 5. Designing Intermediate Data Types

We use `record` to represent each stage. The declarations below are **independent domain types**, which can live at package level in the same demo file or be nested inside a class.

~~~java
import java.util.Locale;
import java.util.Objects;

record RawLine(
    String sku,
    String quantityText,
    String unitPriceCentsText
) {}

record ParsedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {}

record NormalizedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    NormalizedLine {
        sku = Objects.requireNonNull(sku, "sku")
            .strip()
            .toUpperCase(Locale.ROOT);
    }
}

record ValidatedLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    ValidatedLine {
        Objects.requireNonNull(sku, "sku");
        if (!sku.matches("[A-Z0-9-]+")) {
            throw new IllegalArgumentException("invalid SKU");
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

record PricedLine(
    String sku,
    int quantity,
    long subtotalCents,
    long discountCents,
    long payableCents
) {}

record LineSummary(
    String sku,
    int quantity,
    long payableCents
) {}
~~~

### Type Names and Processing States

- `RawLine`: external system data; may contain null or malformed strings.
- `ParsedLine`: numeric fields parsed into Java numbers; **not yet** guaranteed positive.
- `NormalizedLine`: SKU processed according to normalization rules via its constructor.
- `ValidatedLine`: SKU and numeric constraints checked in the constructor.
- `PricedLine`: priced result for one line.
- `LineSummary`: retains only required output data.

**Limitation:** `PricedLine` and `LineSummary` here are simple records without constructors checking `payable = subtotal − discount`. If the application allows creating these records in many places, consider adding invariants or factories so “priced” does not become an unprotected label.

### Why Not One Class With `parsed`, `normalized`, `validated` Flags?

A single class holding all fields and multiple flags allows **contradictory** states: `validated=true` while quantity is still a bad string, or `priced=true` while subtotal is uncomputed. Distinct types let the compiler help block calling a stage with the wrong type, even though they **do not replace all business checks**.

## 6. Parse Step: Converting Representations to Structured Types

~~~java
import java.util.Objects;

static ParsedLine parseRawLine(RawLine raw) {
    Objects.requireNonNull(raw, "raw");

    int quantity = Integer.parseInt(
        Objects.requireNonNull(
            raw.quantityText(), "quantityText"
        ).strip()
    );

    long price = Long.parseLong(
        Objects.requireNonNull(
            raw.unitPriceCentsText(), "unitPriceCentsText"
        ).strip()
    );

    return new ParsedLine(raw.sku(), quantity, price);
}
~~~

This function is responsible for **syntax and representation**: string `"002"` becomes integer `2`, string `"abc"` throws `NumberFormatException`, and numbers exceeding `int`/`long` bounds also fail parsing.

It **does not yet** check `quantity > 0` and `price >= 0`. Keeping this boundary clarifies that `"-2"` can parse successfully yet still be rejected during validation.

### Distinguishing Error Kinds

| Input | Parse | Validation |
| --- | --- | --- |
| `"2"` | Succeeds | Valid if other fields are valid |
| `" 002 "` | Succeeds, value `2` | Valid |
| `"abc"` | Fails | Does not run |
| `"-2"` | Succeeds, value `-2` | Fails due to negative quantity |
| `"0"` | Succeeds, value `0` | Fails due to non-positive quantity |
| String exceeding `int` range | Fails | Does not run |

In a production API, parse exceptions can be converted into a typed `ParseError` with line/column info at an **appropriate boundary**; there is no need to merge parsing and validation into one giant function just to produce error messages.

## 7. Normalize Step: Canonicalizing Without Changing Meaning

~~~java
static NormalizedLine normalizeParsedLine(
    ParsedLine parsed
) {
    Objects.requireNonNull(parsed, "parsed");
    return new NormalizedLine(
        parsed.sku(),
        parsed.quantity(),
        parsed.unitPriceCents()
    );
}
~~~

The constructor of `NormalizedLine` performs:

~~~java
String normalized = rawSku
    .strip()
    .toUpperCase(java.util.Locale.ROOT);
~~~

`rawSku` in this short snippet is an illustrative input variable. In the assumed case-insensitive SKU domain, `" a-1 "` and `"A-1"` mean the same thing. Using `Locale.ROOT` avoids results depending on the machine's default locale when casing identifiers.

### Two Important Rules

**First:** normalize does not replace validate. An SKU `"!!!"` after normalization is still `"!!!"` and must be rejected by validation.

**Second:** not every kind of “data cleaning” is safe normalization. Stripping special characters, dropping leading zeros on product codes, rounding unit prices, or converting currencies can **alter business meaning**. Doing so requires dedicated steps and policies.

A normalization operation is often expected to be **idempotent**:

\[
normalize(normalize(x))=normalize(x)
\]

yet idempotence **is not enough** to prove it preserves meaning. A function always returning `"UNKNOWN"` is also idempotent yet destroys data.

## 8. Validate Step: Guarding Domain Conditions

~~~java
static ValidatedLine validateNormalizedLine(
    NormalizedLine line
) {
    Objects.requireNonNull(line, "line");
    return new ValidatedLine(
        line.sku(),
        line.quantity(),
        line.unitPriceCents()
    );
}
~~~

Invariants are enforced in `ValidatedLine`'s constructor. Any caller constructing `new ValidatedLine(...)` must obey them, not only callers going through the pipeline.

Benefits:

- Quantity or SKU errors are caught **before pricing**.
- The pricing function can take a `ValidatedLine` with domain conditions guaranteed.
- Tests can separately verify `quantity=0`, `price=-1`, blank SKU, and invalid SKU characters.
- Type names in APIs help reduce accidental passing of unvalidated data.

### Validation Is a Domain Decision, Not Just Technical

For instance, only `[A-Z0-9-]+` SKUs are accepted. If a partner submits valid Unicode SKUs under a new policy, do not just “tweak the regex to make it run” without defining normalization, character preservation, and compatibility rules.

**Do not use `filter(isValid)` if the business requires knowing which lines were rejected and why.** `filter` properly discards data when the intent is **selecting a subset**, which differs from a validation step responsible for reporting errors.

## 9. Calculate Step: Turning Valid Values Into Business Results

~~~java
static PricedLine calculatePricedLine(
    ValidatedLine line
) {
    Objects.requireNonNull(line, "line");

    long subtotalCents = Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceCents()
    );

    long discountCents = subtotalCents >= 100_000L
        ? subtotalCents / 10L
        : 0L;

    long payableCents = Math.subtractExact(
        subtotalCents, discountCents
    );

    return new PricedLine(
        line.sku(),
        line.quantity(),
        subtotalCents,
        discountCents,
        payableCents
    );
}
~~~

`Math.multiplyExact` and `Math.subtractExact` enforce the policy of **never ignoring overflow**. With valid inputs and non-negative subtotal, dividing by 10 for the discount **rounds down to the nearest cent** under the example's policy.

Do not use `double` for all monetary operations without specifying rounding and precision. In complex domains, value objects carrying currency and rounding modes may fit better than `long cents`.

### Why Is Pricing a Pure Function?

The function:

- Reads only the immutable `ValidatedLine`.
- Uses a fixed threshold policy in the example.
- Makes no HTTP/database calls, writes no logs, and reads no clock.
- Returns a new `PricedLine`.

For the same input, it returns the same result or the same arithmetic error type per contract. If promotional rates vary over time, pass **`DiscountPolicy`** or a **timestamp** into the function rather than reading mutable config from a static variable inside.

## 10. Project Step: Choosing the Output Shape

~~~java
static LineSummary toLineSummary(PricedLine line) {
    Objects.requireNonNull(line, "line");
    return new LineSummary(
        line.sku(),
        line.quantity(),
        line.payableCents()
    );
}
~~~

`toLineSummary` does not alter prices, call a database, or perform JSON/HTTP output. It only selects the fields needed for presentation.

### Distinguishing Projection From Publication

~~~text
PricedLine
   │ toLineSummary  (pure)
   ▼
LineSummary
   │ serialize      (data representation)
   ▼
JSON bytes
   │ HTTP response / publish message (side effect)
   ▼
External system
~~~

Serialization can be a deterministic transformation if configuration and input data are fixed; **sending bytes over the network** is a distinct side effect. Separating them lets you test mapping and infrastructure communication with appropriate tools.

## 11. Composing All Steps With Java Stream

Suppose the records and methods above are placed in an `OrderPipeline` class:

~~~java
import java.util.List;

List<RawLine> importedLines = List.of(
    new RawLine(" a-1 ", "2", "60000"),
    new RawLine("B-2", "1", "10000")
);

List<LineSummary> summaries = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .map(OrderPipeline::normalizeParsedLine)
    .map(OrderPipeline::validateNormalizedLine)
    .map(OrderPipeline::calculatePricedLine)
    .map(OrderPipeline::toLineSummary)
    .toList();

long payableTotalCents = summaries.stream()
    .mapToLong(LineSummary::payableCents)
    .reduce(0L, Math::addExact);

System.out.println(payableTotalCents); // 118000
~~~

Manual check:

- `A-1`: 2 × 60,000 = 120,000 cents; discount 12,000; payable **108,000**.
- `B-2`: 1 × 10,000 = 10,000 cents; no discount; payable **10,000**.
- Total = **118,000 cents**.

### `Stream.map` Fits One-to-One Transformations

`map` takes a `T -> R` function and produces one `R` element for each traversed `T` element. When every stage produces **exactly one new value** or throws an error, a `map` chain is a reasonable shape.

If a branch **produces no output**, or one input line produces **multiple outputs**, `flatMap` or another context type may fit better — while preserving error policies and element counts.

### Not Automatically a Transaction

`Stream.toList()` returns an unmodifiable list via API, yet the pipeline does not automatically provide a **transaction**. If a `map` step throws on the third element, no final list is returned; any side effects that happened in callbacks for prior elements **are not automatically rolled back**.

## 12. Two Ways to Compose: `andThen` and `compose`

`java.util.function.Function<T,R>` has two default methods:

~~~java
Function<A, B> f = ...;
Function<B, C> g = ...;

Function<A, C> forward = f.andThen(g);
Function<A, C> backwardWritten = g.compose(f);
~~~

Both execute **`f` first, then `g`** when called with an `A`.

~~~text
f.andThen(g):       A --f--> B --g--> C
g.compose(f):       A --f--> B --g--> C
~~~

In Java 17, we can write:

~~~java
import java.util.function.Function;

Function<RawLine, ParsedLine> parse =
    OrderPipeline::parseRawLine;

Function<RawLine, PricedLine> priceImportedLine = parse
    .andThen(OrderPipeline::normalizeParsedLine)
    .andThen(OrderPipeline::validateNormalizedLine)
    .andThen(OrderPipeline::calculatePricedLine);

PricedLine priced = priceImportedLine.apply(
    new RawLine("a-1", "2", "60000")
);
~~~

When wanting to prepend a step **before** an existing transformation:

~~~java
Function<NormalizedLine, ValidatedLine> validate =
    OrderPipeline::validateNormalizedLine;

Function<ParsedLine, ValidatedLine> normalizeThenValidate =
    validate.compose(OrderPipeline::normalizeParsedLine);
~~~

`andThen` usually aligns with reading a pipeline left to right; `compose` fits when expressing `g ∘ f`. **Do not swap two functions merely because both are `Function`**: types may catch some mistakes, but if input/output share the same type, wrong order will still compile.

## 13. A Pipeline Does Not Need a Stream When Processing a Single Value

`Stream` is useful when processing **multiple elements**. For one order line, a pure orchestrating method can read more clearly than creating a single-element Stream:

~~~java
static PricedLine priceImportedLine(RawLine raw) {
    ParsedLine parsed = parseRawLine(raw);
    NormalizedLine normalized = normalizeParsedLine(parsed);
    ValidatedLine valid = validateNormalizedLine(normalized);
    return calculatePricedLine(valid);
}
~~~

This function has one high-level job: **turn an imported line into a priced line**, with individually named and tested stages. It can be passed as a method reference into a multi-element pipeline:

~~~java
List<PricedLine> priced = importedLines.stream()
    .map(OrderPipeline::priceImportedLine)
    .toList();
~~~

### Benefits of an Orchestration Function

- Shortens the pipeline at call sites.
- Consolidates an order-processing policy into a domain-named entry point.
- Lets you reorder steps in **one place** covered by tests.
- Shields callers from needing to know every intermediate record.

However, do not hide I/O inside `priceImportedLine` when the API is understood as pure computation. **A high-level name describes intent; it does not erase the duty to declare errors and side effects.**

## 14. Composability Depends on Types and Preconditions

With:

~~~text
parse:       RawLine        -> ParsedLine
normalize:   ParsedLine     -> NormalizedLine
validate:    NormalizedLine -> ValidatedLine
calculate:   ValidatedLine  -> PricedLine
~~~

The steps connect because **the output of the previous step has a type compatible with the input of the next step**.

Yet type compatibility is only a **necessary condition**:

- `ParsedLine` may contain a negative quantity; `calculate` must not assume it is already valid.
- `NormalizedLine` has an uppercase SKU, yet can still contain `!`; `validate` must reject it.
- `ValidatedLine` represents a valid line under the current policy; if the discount threshold changes, the pricing policy also needs updating.

### Type Signatures Aid Design, Not Replace Logic

Counterexample:

~~~java
static ValidatedLine unsafeValidate(NormalizedLine line) {
    // If ValidatedLine's constructor does not check invariants,
    // the name "ValidatedLine" becomes an unbacked promise.
    throw new UnsupportedOperationException("illustrative");
}
~~~

In the model from section 5, `ValidatedLine`'s constructor already enforces the necessary checks. What matters is that **state types must be constructed validly**. A function named `validate` that merely casts or sets a flag does not create real validation.

## 15. Missing Values: Using `Optional` for One Clear Semantics

Not every pipeline produces an output for every input. For example, a user **may not yet have** a nickname:

~~~java
import java.util.Optional;

record Profile(Optional<String> nickname) {}

static Optional<String> normalizedNickname(Profile profile) {
    return profile.nickname()
        .map(String::strip)
        .filter(name -> !name.isBlank());
}
~~~

The signature `Optional<String>` expresses **having or lacking a usable nickname**. Callers can continue:

~~~java
String label = normalizedNickname(profile)
    .map(name -> "Hello, " + name)
    .orElse("Hello");
~~~

### `Optional.map` vs. `Optional.flatMap`

~~~java
Optional<Profile> maybeProfile = ...;

Optional<Optional<String>> nested =
    maybeProfile.map(Profile::nickname);

Optional<String> flat =
    maybeProfile.flatMap(Profile::nickname);
~~~

`flatMap` is appropriate when the mapper already returns `Optional<R>`, avoiding an extra context layer.

**Do not use `Optional.empty()` for every failure.** If querying a customer hits a DB timeout, that is typically an infrastructure error requiring retry/error reporting, not a conclusion that “there is no customer”. Distinguish **absence** from **failure** before choosing types.

### `orElse` and `orElseGet`

`optional.orElse(expensiveFallback())` evaluates the fallback before calling `orElse` even when Optional has a value; `orElseGet(() -> expensiveFallback())` invokes the supplier only when empty. If the fallback performs I/O or consumes resources, this **execution-timing** difference must be treated as part of the design.

## 16. Typed Errors: When Exceptions Are No Longer Clear Enough

The simple pipeline in section 11 **throws exceptions** when parsing, validation, or overflow fails. This can fit if the caller aborts the entire import and a boundary converts the error into an HTTP response or batch report.

However, if you want to **know exactly which error belongs to which line** and keep processing other lines, named error types help more:

~~~java
sealed interface LineIssue
    permits LineIssue.InvalidNumber,
            LineIssue.InvalidSku,
            LineIssue.NonPositiveQuantity,
            LineIssue.NegativePrice,
            LineIssue.Overflow {

    record InvalidNumber(String field) implements LineIssue {}
    record InvalidSku(String sku) implements LineIssue {}
    record NonPositiveQuantity(int quantity)
        implements LineIssue {}
    record NegativePrice(long cents) implements LineIssue {}
    record Overflow(String operation) implements LineIssue {}
}
~~~

A result type can express:

\[
Result<T,E>=Ok(T)\;|\;Err(E)
\]

and clarify:

~~~text
RawLine
  │ parseResult
  ▼
Result<ParsedLine, LineIssue>
  │ flatMap(normalizeResult)
  ▼
Result<NormalizedLine, LineIssue>
  │ flatMap(validateResult)
  ▼
Result<ValidatedLine, LineIssue>
  │ flatMap(priceResult)
  ▼
Result<PricedLine, LineIssue>
~~~

Here each helper `parseResult`, `normalizeResult`, `validateResult`, and `priceResult` is a **Result-returning** transformation under the project's contract; they are not built-in JDK APIs. What to learn is that **errors are passed as data**, and subsequent steps are not invoked when an earlier step returns `Err`.

## 17. Minimal `Result<T,E>` Design to Understand `flatMap`

Java 17 has no standard `Result` type in `java.util`, yet `sealed interface` and `record` suffice to illustrate composition:

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E>
    permits Result.Ok, Result.Err {

    <U> Result<U, E> map(
        Function<? super T, ? extends U> mapper
    );

    <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> mapper
    );

    record Ok<T, E>(T value) implements Result<T, E> {
        public Ok {
            Objects.requireNonNull(value, "value");
        }

        public <U> Result<U, E> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return new Ok<>(
                Objects.requireNonNull(
                    mapper.apply(value), "mapped value"
                )
            );
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return Objects.requireNonNull(
                mapper.apply(value), "mapped result"
            );
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        public Err {
            Objects.requireNonNull(error, "error");
        }

        public <U> Result<U, E> map(
            Function<? super T, ? extends U> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }

        public <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> mapper
        ) {
            Objects.requireNonNull(mapper, "mapper");
            return new Err<>(error);
        }
    }
}
~~~

Semantics:

| Input state | `map(f)` | `flatMap(g)` |
| --- | --- | --- |
| `Ok(value)` | `Ok(f(value))` | `g(value)` |
| `Err(error)` | `Err(error)` | `Err(error)` |

### Does Not Automatically Catch All Exceptions

If a mapper inside `Ok` throws an exception, this implementation **does not catch and convert it into `Err`**. Thus functions in a Result pipeline must **actively convert expected failures into `Err`** or specify which exception types may escape to the boundary. Do not think having `flatMap` turns every exception into data.

### When to Use an External Library?

If many modules need `mapError`, `zip`, `traverse`, error-accumulating validation, and general conversions, a battle-tested data-types library can reduce maintenance cost. Yet for a small use case, domain records and clear exceptions can be enough; **do not expand a `Result` demo into an unneeded framework**.

## 18. Fail-Fast and Error Accumulation Are Two Different Pipelines

`Result.flatMap` has **fail-fast** semantics: when one step returns an error, subsequent steps depending on that value do not run.

~~~text
parseQuantity
     │
     ├─ Err(INVALID_NUMBER) ─► Stop
     ▼
validateQuantity
     │
     ├─ Err(NOT_POSITIVE) ──► Stop
     ▼
calculateSubtotal
~~~

However, a form with three independent fields may require displaying **all errors**. In that case, we can run independent checks and gather results:

~~~text
validateEmail ──┐
validateAge  ───┼──► Errors[email, age, address]
validateAddress ┘
~~~

This is **error-accumulating validation**, often modeled via a `Validation<T,E>` type and Applicative-style combination.

**The premise is that checks are independent.** If you need to parse a date before comparing it against the current date, do not force the later step to run with an unparsed date value just to collect more errors. Pipelines commonly have phases: validate independent fields, construct valid values, then run dependent checks.

### Local Mutation to Collect Errors Can Be Reasonable

~~~java
List<String> errors = new ArrayList<>();
if (sku == null || sku.isBlank()) {
    errors.add("SKU_REQUIRED");
}
if (quantity <= 0) {
    errors.add("QUANTITY_NOT_POSITIVE");
}

List<String> report = List.copyOf(errors);
~~~

`sku`/`quantity` in the snippet are parameters of an illustrative validation function. Mutating a local `ArrayList` and returning an immutable snapshot does not turn the whole service into a shared-mutable-state system. **Error representation depends on the contract, not on a slogan “forbid every assignment”.**

## 19. `filter` Selects Elements; `validate` Must Report Errors When Domain Demands It

Suppose we want to report **active orders**. `filter` fits this intent:

~~~java
List<Order> activeOrders = orders.stream()
    .filter(Order::active)
    .toList();
~~~

Here `Order` is an illustrative record/interface with `active()`. Inactive orders are **intentionally** excluded.

Conversely:

~~~java
List<RawLine> silentlyDropped = importedLines.stream()
    .filter(this::isValidRawLine)
    .toList();
~~~

if data import requires recording errors, `filter` can drop data without knowing which SKU/line was invalid. A better direction:

~~~text
RawLine
   │ validate
   ▼
Valid(line) | Invalid(list of issues)
   │
   ├── valid   → import into system
   └── invalid → report errors for correction
~~~

### `filter` Can Run After `validate` When Policy Excludes a Subset

For example, calculating discounts only for **valid lines eligible for promotion**:

~~~java
validatedLines.stream()
    .filter(PromotionRules::isEligible)
    .map(PromotionRules::calculateDiscount)
    .toList();
~~~

`PromotionRules` is an illustrative class with domain helpers. A valid line **not eligible for promotion** differs from an **invalid** input line; separating the two concepts keeps tests and reports accurate.

## 20. `flatMap` Handles 0..n Elements in a Pipeline

When a record contains multiple lines, a one-to-one transformation is not enough:

~~~java
record OrderBatch(String id, List<RawLine> lines) {}

List<RawLine> flattened = batches.stream()
    .flatMap(batch -> batch.lines().stream())
    .toList();
~~~

`batches` is a list of `OrderBatch`. `flatMap` obtains a `Stream<RawLine>` for each batch, then concatenates the elements into one flat stream.

### `map` Preserves a Nesting Layer

~~~java
List<List<RawLine>> nested = batches.stream()
    .map(OrderBatch::lines)
    .toList();
~~~

These are two semantically different results: **a list of batches** and **a list of all lines**. If grouping by batch matters for error reporting or transaction handling, flattening too early can lose needed metadata.

### When to Use `mapMulti`?

Java 17 has `Stream.mapMulti`, which can emit 0..n outputs through a consumer without allocating a sub-Stream per element. It helps in workloads where that style is clearer or reduces allocation overhead; yet do not convert every `flatMap` to `mapMulti` if code becomes harder to understand or without measured benefit.

**Note:** `Optional.flatMap`, `Result.flatMap`, and `Stream.flatMap` all avoid nested contexts, yet **context semantics differ**: missing value, error, or element multiplicity. Do not infer solely from the method name that they share the same error policy.

## 21. Combining Results: Aggregation Also Needs a Named Responsibility

A data-import pipeline typically has two processing levels:

1. **Per element:** from `RawLine` to `PricedLine` or `LineSummary`.
2. **Collection-wide:** summing totals, counting lines, grouping by SKU, building reports.

Example:

~~~java
static long sumPayableCents(
    List<LineSummary> summaries
) {
    return summaries.stream()
        .mapToLong(LineSummary::payableCents)
        .reduce(0L, Math::addExact);
}
~~~

The name `sumPayableCents` clarifies the **aggregation operation and unit**; `reduceData` does not convey the same meaning. On an empty list, the result is `0L`, the identity element of addition.

### Grouping by a Meaningful Key

~~~java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, List<LineSummary>> bySku =
    summaries.stream()
        .collect(Collectors.groupingBy(LineSummary::sku));
~~~

Grouping by SKU differs from summing amounts per SKU. If a sum is required:

~~~java
Map<String, Long> payableBySku =
    summaries.stream()
        .collect(Collectors.groupingBy(
            LineSummary::sku,
            Collectors.reducing(
                0L,
                LineSummary::payableCents,
                Math::addExact
            )
        ));
~~~

`Collectors.reducing` describes a fold; the same overflow rule is preserved with `Math.addExact`. Do not replace it with `Long::sum` if the contract requires overflow detection.

### Do Not Force Every Aggregation Into a Stream

If you need total quantity, total amount, and complex statistics simultaneously, folding into an accumulator record or using a local loop may allocate fewer collections and be easier to verify than multiple terminal operations over the same input.

## 22. Transformation Order Can Be a Business Rule

An example:

~~~text
normalizeSku → validateSku
~~~

allows inputting `" a-1 "` and normalizing it to `"A-1"` before regex checking.

Reversing it:

~~~text
validateSku → normalizeSku
~~~

may reject a value that would be valid after normalization. This is a **contract change**, not a harmless refactoring.

### Operations Are Not Always Commutative

Applying a 10% discount before calculating tax and rounding at each step can produce a different result from calculating tax first and discounting afterward. When unit prices or taxes involve fractions, rounding makes order matter.

Mathematically, do not assume:

\[
g(f(x))=f(g(x)).
\]

Two functions sharing the same input/output types can **be chained in either order as far as the compiler is concerned**, yet only one order reflects the right business logic.

### How to Protect Order

- Use records distinguishing states (`RawLine`, `NormalizedLine`, `ValidatedLine`).
- Name pipelines after policies (`priceImportedLine`).
- Write boundary tests, e.g., SKUs with whitespace and subtotals right at thresholds.
- Do not reorder `map`/`filter` to “boost performance” when conditions can fail or have side effects.

## 23. A Java `Stream` Is Lazy in Intermediate Operations

This snippet:

~~~java
var stream = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .map(OrderPipeline::normalizeParsedLine);
~~~

only **builds a pipeline description**; mapper calls have not necessarily run. When a terminal operation executes:

~~~java
List<NormalizedLine> normalized = stream.toList();
~~~

the Stream is traversed and required steps are computed.

### Consequences

1. If a line has invalid `quantityText`, the exception usually appears **when the terminal operation reaches that line**, not at the line adding `map`.
2. A regular Stream **cannot be reused** after a terminal operation has run.
3. With `findFirst`/`anyMatch`, the pipeline may **stop early**; do not assume every element is processed.
4. Stream optimizations may avoid invoking certain callbacks when the terminal result does not need them, as permitted by contract.

### Counterexample: Do Not Use `peek` for Auditing

~~~java
long count = importedLines.stream()
    .peek(line -> auditService.record(line))
    .count();
~~~

`auditService` is an illustrative dependency. With a sized source and certain pipelines, `count()` can be optimized without traversing every element, so `peek` **is not a reliable audit-recording mechanism**. Auditing is a side effect that must occur at a boundary with an explicit contract, not depend on incidental traversal behavior.

### Lazy Evaluation Differs From Memoization

A Stream can defer processing until the terminal operation, yet it **does not cache step results** to allow re-running the same Stream. If results must be used multiple times, materialize into a `List`, use a supplier producing a **fresh Stream**, or design a cache with clear ownership/consistency.

## 24. Callback Invocation Order and External State

A sequential Stream with an encounter order typically traverses elements in source order, yet **do not use side-effecting callbacks to deduce invocation count or timing** across terminal changes or parallel switches.

Counterexample:

~~~java
List<String> errors = new ArrayList<>();

importedLines.stream()
    .map(line -> {
        if (line.quantityText().isBlank()) {
            errors.add("missing quantity");
        }
        return line;
    })
    .findFirst();
~~~

If the goal is checking **every line**, `findFirst` only needs the first line and the pipeline can stop immediately. The `errors` list is therefore an incomplete report.

### Separating Inspection From Persisting Reports

A clearer direction:

~~~text
RawLine
   │ inspectRawLine (pure)
   ▼
InspectionResult
   │ collect all results
   ▼
ImportReport
   │ persist/report (effect boundary)
   ▼
External destination
~~~

An error recorded for each line should be **data in the result**, not a timing-sensitive side effect of intermediate operations.

## 25. I/O Boundaries: Functional Core and Imperative Shell

In real systems, inputs may come from HTTP, databases, or CSV; results must be persisted. We cannot eliminate all I/O, yet we can **separate when I/O happens** from pure computations:

~~~text
             Imperative shell
               ┌────────┐
  CSV/HTTP ────►│  read  │
               └───┬────┘
                   │ RawLine
                   ▼
             Functional core
            ┌──────────────┐
            │ parse        │
            │ normalize    │
            │ validate     │
            │ calculate    │
            │ project      │
            └──────┬───────┘
                   │ Summary/Result
                   ▼
             Imperative shell
               ┌────────┐
               │save/snd│ ───► DB/HTTP/Queue
               └────────┘
~~~

### Why Is This Separation Valuable?

- Testing parse/validate/calculate needs no database, network, or real clock.
- On a pricing bug, you can reproduce it using one `RawLine` and a fixed policy.
- On a timeout error, you know to inspect clients/transactions rather than just pricing algorithms.
- The core can be reused in batch jobs, CLIs, or APIs without pulling in infrastructure.

### Do Not Hide Time Dependencies

If a promotion applies before a campaign end date, the calculation step should accept the timestamp:

~~~java
static boolean isCampaignActiveAt(
    java.time.Instant checkedAt,
    java.time.Instant campaignEndsAt
) {
    return checkedAt.isBefore(campaignEndsAt);
}
~~~

The outer layer obtains time from `Clock` and passes it in. The function relies only on supplied data, making boundary expiration tests straightforward. Do not call `Instant.now()` secretly inside a helper advertised as pure.

## 26. Infrastructure Communication Is Not Like a One-to-One Transform

Do not stuff a database call into `map` just because it returns an object:

~~~java
// Counterexample: hiding I/O inside a projection-like step.
List<OrderView> views = orders.stream()
    .map(order -> {
        Customer customer = repository.load(order.customerId());
        return new OrderView(order, customer);
    })
    .toList();
~~~

`Order`, `Customer`, `OrderView`, and `repository` are illustrative types/dependencies. This code can trigger **N+1 queries**, make results depend on live DB state, and tangle error policies with view construction.

An alternative design:

~~~text
collect unique customer IDs
        │
        ▼
batchLoadCustomers (I/O, one boundary)
        │
        ▼
immutable customer snapshot by ID
        │
        ▼
enrichOrderWithCustomer (pure)
        │
        ▼
toOrderView (pure)
~~~

**Note:** batching only fits if upstream APIs support it and the snapshot is sufficiently consistent for the business. A strong transaction or locking may still be required if records must be read at the same logical instant.

## 27. Element-by-Element Pipelines vs. Batch Pipelines

An element-by-element flow:

~~~text
raw1 → parse → normalize → validate → price
raw2 → parse → normalize → validate → price
raw3 → parse → normalize → validate → price
~~~

differs from a phased batch flow:

~~~text
all raws
   → parse all
   → validate all / collect errors
   → batch load reference data
   → price all
   → commit all
~~~

### When Element-by-Element Processing Fits

- Elements are largely independent.
- No need to cross-reference other lines' data.
- Want to stream without holding all input in memory.
- Legitimately able to stop early on error.

### When Batch Processing Fits

- Need to report all errors before updating the DB.
- Want batch database lookups or grouped processing.
- Have cross-line constraints (duplicate SKUs, total limits).
- Need a transaction covering the **entire batch**.

**Do not just switch from `map` to `for` and consider batching designed.** What matters are **batch-wide check points, effect order, and commit scope**.

## 28. Immutability Keeps Steps Independent and Testable

In the record model:

~~~java
ParsedLine parsed = parseRawLine(raw);
NormalizedLine normalized = normalizeParsedLine(parsed);
ValidatedLine validated = validateNormalizedLine(normalized);
~~~

Each function **returns a new value**. `parsed` is not mutated by `normalizeParsedLine`; `normalized` is not mutated by `validateNormalizedLine`.

If using a mutable class and methods like:

~~~java
void normalize(MutableLine line);
void validate(MutableLine line);
void calculate(MutableLine line);
~~~

readers must track **which function mutates which fields**, and half-updated states can appear if an exception occurs. Mutation is not always wrong, yet it **creates extra state to track**.

### Do Not Forbid Local Mutation When Ownership Is Clear

~~~java
static List<String> toSkuList(
    List<ValidatedLine> lines
) {
    List<String> working = new ArrayList<>();
    for (ValidatedLine line : lines) {
        working.add(line.sku());
    }
    return List.copyOf(working);
}
~~~

`working` is a local accumulator that never escapes directly, the input consists of value records, and the output is an unmodifiable snapshot. The function can be pure from the caller's perspective given stable input.

### Avoid Aliasing With Mutable Fields

`record Report(List<MutableLine> lines)` does not provide deep immutability automatically. If a pipeline result is shared across services/threads, **copy at boundaries or use immutable element types**. The `record` keyword does not replace a data ownership contract.

## 29. Parallel Streams: Pure Transformations Reduce Risk but Are Not Enough

A pipeline can be switched to:

~~~java
List<LineSummary> summaries = importedLines
    .parallelStream()
    .map(OrderPipeline::priceImportedLine)
    .map(OrderPipeline::toLineSummary)
    .toList();
~~~

In this example:

- Each `RawLine` is immutable data with no mutable aliases in components.
- Stages do not mutate global variables or add to a shared `ArrayList`.
- Each line's result does not depend on other lines.
- Final aggregation must obey ordering and combination policies.

### Do Not Conclude “Parallel Is Faster”

Parallel streams incur splitting, scheduling, combining, and contention overhead. For 2 order lines, it is very likely **not worth** using. Measure throughput, latency, and resources under real workloads before choosing.

### Associativity of Aggregation

`reduce(identity, accumulator)` in parallel execution requires an **associative** combiner and a proper identity. For **non-negative** totals with `Math.addExact`, any grouping where the sum fits in `long` gives the same result; if the sum overflows, the overflow error is the contract. With `double`, groupings can differ due to rounding error, and if the combiner contains mutation/side effects, order can be affected too.

### Side Effects Into a Shared List Are a Counterexample

~~~java
List<String> shared = new ArrayList<>();
importedLines.parallelStream().forEach(
    raw -> shared.add(raw.sku())
);
~~~

`ArrayList` is not thread-safe; this code has a data race. Replace it with proper collection:

~~~java
List<String> skus = importedLines.parallelStream()
    .map(RawLine::sku)
    .toList();
~~~

If encounter order is required, preserve an ordered source and do not add `unordered()` just to optimize. **Concurrency is part of design, not an automatic bonus from using FP.**

## 30. Refactoring a Large Lambda Into Named Responsibilities

Initial code:

~~~java
List<LineSummary> summaries = importedLines.stream()
    .map(raw -> {
        String sku = raw.sku().strip()
            .toUpperCase(java.util.Locale.ROOT);
        int quantity = Integer.parseInt(
            raw.quantityText().strip()
        );
        long price = Long.parseLong(
            raw.unitPriceCentsText().strip()
        );
        if (!sku.matches("[A-Z0-9-]+") ||
            quantity <= 0 || price < 0L) {
            throw new IllegalArgumentException("invalid line");
        }
        long subtotal = Math.multiplyExact(
            (long) quantity, price
        );
        long discount = subtotal >= 100_000L
            ? subtotal / 10L : 0L;
        return new LineSummary(
            sku, quantity,
            Math.subtractExact(subtotal, discount)
        );
    })
    .toList();
~~~

This snippet is not necessarily wrong, yet maintainers must read the entire function to answer “is that a parse or price error?”, “where is SKU normalized?”, or “what is the discount threshold?”.

Refactored:

~~~java
List<LineSummary> summaries = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .map(OrderPipeline::normalizeParsedLine)
    .map(OrderPipeline::validateNormalizedLine)
    .map(OrderPipeline::calculatePricedLine)
    .map(OrderPipeline::toLineSummary)
    .toList();
~~~

### Safe Refactoring Roadmap

1. **Write tests describing behavior to preserve**: valid inputs, upper/lower SKU, malformed numbers, quantity 0, overflow, discount thresholds.
2. **Name variables** inside the large lambda first to understand what data means.
3. **Extract parse and normalize** without changing policy.
4. **Extract validation** with clear invariants and dedicated tests.
5. **Extract calculate** and check subtotal/discount/payable.
6. **Extract projection**, deciding which fields the output retains.
7. **Reconnect with method references**, verifying both values and error types.
8. **Measure if allocations or hot workloads change**.

**Refactoring is not permission to alter contracts.** Changing observed exceptions, swapping normalize/validate, or adding DB calls are changes requiring justification and separate tests.

## 31. Granularity: Separate Enough Responsibilities, Not Every Token

An example that does not necessarily need a helper:

~~~java
List<String> ids = orders.stream()
    .map(Order::id)
    .toList();
~~~

`Order::id` is self-explanatory. Creating `extractOrderId` just to call `id()` can increase jumping around when reading.

When should a separate stage be created?

| Signal | Reason |
| --- | --- |
| Has its own business term | Stage name expresses policy |
| Has distinct invariants and errors | Easy to unit-test and report errors |
| Reused across multiple pipelines | Prevents code/logic divergence |
| Has inputs/outputs in a different state | Types help prevent out-of-order misuse |
| Resource-intensive / reads separate dependencies | Can be profiled and boundary-managed |
| One lambda mixes parse, validate, I/O | Multiple responsibilities need separation |

Not every pipeline needs five records like this lesson. For a tiny problem, two records and a few functions may suffice. **Step count is the outcome of responsibility analysis**, not a KPI.

### Avoid Completely Obscuring the Pipeline

If `process()` only calls `stage1()`, and each stage calls `helper1()` then `helper2()`, readers may have to dig through many layers before seeing a rule. Keep **reasonable abstraction depth** and use helpful domain names at each layer.

## 32. Performance: Clean Composition Is Not Automatically Cheap or Expensive

Strategies:

~~~text
A. Stream.map(parse).map(normalize).map(validate).map(price)
B. One composite Function then Stream.map(composite)
C. A loop producing results via pure helpers
D. Batch parse/validate, batch lookup, then price
~~~

carry different costs: boxing, record allocations, intermediate lists, JIT inlining, database round trips, GC, and scheduling.

### Some Guidelines

- **Standard Stream pipelines** fuse intermediate operations in one pass when the terminal operation requests data, without necessarily allocating a List after every `map`.
- **Manually materializing Lists after each stage** aids debugging yet increases memory and copying.
- **Primitive streams** reduce boxing for totals: `mapToLong(...).reduce(0L,Math::addExact)`.
- **Extracting small helpers** does not necessarily add significant overhead because the JIT can inline, though inlining is never guaranteed for every call.
- **Per-row I/O** can outweigh any difference among pure pipeline styles; look at the main cost source first.

### When to Measure?

If code processes dozens of lines per request, prioritize correctness and readability. If processing millions of lines or running on a hot path with tight latency budgets, compare A/B/C **with the same data, same error policy, and same results** using JMH and monitor allocations; measure end-to-end when I/O is present.

Do not conclude “functional is slower than imperative” or vice versa from syntax alone.

## 33. Unit Testing Each Step: Failures Are Localized

A test can verify parse:

~~~java
RawLine raw = new RawLine(" a-1 ", "2", "60000");
ParsedLine parsed = OrderPipeline.parseRawLine(raw);

if (parsed.quantity() != 2 ||
    parsed.unitPriceCents() != 60_000L) {
    throw new AssertionError("parse failed");
}
~~~

And normalize:

~~~java
NormalizedLine normalized =
    OrderPipeline.normalizeParsedLine(parsed);

if (!normalized.sku().equals("A-1")) {
    throw new AssertionError("normalization failed");
}
~~~

Validation:

~~~java
ValidatedLine valid =
    OrderPipeline.validateNormalizedLine(normalized);

if (valid.quantity() != 2) {
    throw new AssertionError("validation output");
}
~~~

Pricing:

~~~java
PricedLine priced =
    OrderPipeline.calculatePricedLine(valid);

if (priced.subtotalCents() != 120_000L ||
    priced.discountCents() != 12_000L ||
    priced.payableCents() != 108_000L) {
    throw new AssertionError("pricing policy failed");
}
~~~

**If the parse test fails, inspect parse first.** If the final total is wrong while every `PricedLine` is right, inspect `sumPayableCents`. This is the direct benefit of separating responsibilities.

### Boundary Value Tests

| Scenario | Expectation |
| --- | --- |
| SKU `" a-1 "` | `"A-1"` |
| SKU `"!!!"` | Validation error |
| Quantity `"abc"` | Parse error |
| Quantity `"0"` | Validation error |
| Unit price `"-1"` | Validation error |
| Subtotal 99,999 cents | No discount |
| Subtotal 100,000 cents | 10,000 cents discount |
| Subtotal 100,001 cents | 10,000 cents discount due to floor rounding |
| `Long.MAX_VALUE × 2` | Overflow error |

Tests should include an **independent oracle** defined by contract; comparing only two implementations against each other can miss bugs shared by both.

## 34. Property Tests and Meaning-Preserving Laws

For `parse` and `validate`, checking a few examples may not be enough. We can state properties:

### Law 1 — Idempotent Normalization

\[
N(N(s))=N(s)
\]

for `s` in the permitted domain. Check **meaning preservation too**; idempotence alone is insufficient.

### Law 2 — Total Payable Unchanged When Only SKU Representation Changes

If `" a-1 "` and `"A-1"` represent the same SKU per policy, keeping quantity/price identical:

\[
payable(" a-1 ",q,p)=payable("A-1",q,p)
\]

provided both are valid after normalization and do not overflow.

### Law 3 — Staged Result Equals Direct Composition

\[
priceImportedLine(r)
=
calculate(validate(normalize(parse(r))))
\]

under the same policy and valid input conditions.

### Law 4 — Sum of Two Lists

For two lists of `LineSummary` with non-negative `payableCents` and non-overflowing sum:

\[
sum(A\mathbin{+\!\!+}B)=sum(A)+sum(B).
\]

`+\!\!+` denotes list concatenation. With error types, or when folds have side effects, splitting/joining can alter behavior; define the domain of the law.

### Law 5 — Input Data Is Not Mutated

After processing `RawLine`, source data and all retained intermediate records **remain unchanged**. Since `RawLine` contains only `String`, this follows from records having no mutable components.

**Property tests do not replace concrete business tests.** When policy changes, update law descriptions and corresponding tests rather than enforcing an outdated property.

## 35. Strategic Debugging: Checkpoints Without Cluttering the Pipeline

To track down a bug occurring only with Unicode SKUs, you can temporarily split:

~~~java
List<ParsedLine> parsed = importedLines.stream()
    .map(OrderPipeline::parseRawLine)
    .toList();

List<NormalizedLine> normalized = parsed.stream()
    .map(OrderPipeline::normalizeParsedLine)
    .toList();

List<ValidatedLine> valid = normalized.stream()
    .map(OrderPipeline::validateNormalizedLine)
    .toList();
~~~

You can inspect intermediate collections in a debugger/test. However, production code can return to the direct `map` chain once the bug is understood to reduce intermediate memory.

### Avoid Logging in Every `map` “Just to Be Sure”

`peek` and side effects in intermediate operations have no contract guaranteeing invocation count or order across all terminal operations or parallel execution. If mandatory tracing is needed, model **trace data** (e.g., `ValidationReport`, `ProcessingOutcome`) and log/audit at the boundary, or place logging explicitly around calls.

### Preserving Line Context and Error Origin

When importing files, `lineNumber`/`sourceId` should travel with data or reports so you know which record failed. You do not have to embed line numbers into every domain type — use a wrapper:

~~~java
record Located<T>(int lineNumber, T value) {}
~~~

When a stage fails, `Located<RawLine>` lets the boundary build `line 12: INVALID_QUANTITY` without a global mutable counter. **Source metadata and domain data can be organized as two clean layers.**

## 36. Complete Java 17 Program: A Runnable Pipeline

Snippets in earlier sections may span multiple contexts. The code below is **one self-contained Java file**, named `OrderPipeline.java`. It includes:

1. Five data types from raw to priced and one summary type.
2. Pure functions for each stage.
3. A `Function.andThen` composition.
4. A multi-line processing pipeline using `Stream`.
5. Total amount checks, source immutability, and boundary error checks.

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public final class OrderPipeline {
    private OrderPipeline() {}

    record RawLine(
        String sku,
        String quantityText,
        String unitPriceCentsText
    ) {}

    record ParsedLine(
        String sku,
        int quantity,
        long unitPriceCents
    ) {}

    record NormalizedLine(
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        NormalizedLine {
            sku = Objects.requireNonNull(sku, "sku")
                .strip()
                .toUpperCase(Locale.ROOT);
        }
    }

    record ValidatedLine(
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        ValidatedLine {
            Objects.requireNonNull(sku, "sku");
            if (!sku.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException(
                    "invalid SKU"
                );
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

    record PricedLine(
        String sku,
        int quantity,
        long subtotalCents,
        long discountCents,
        long payableCents
    ) {}

    record LineSummary(
        String sku,
        int quantity,
        long payableCents
    ) {}

    static ParsedLine parseRawLine(RawLine raw) {
        Objects.requireNonNull(raw, "raw");

        int quantity = Integer.parseInt(
            Objects.requireNonNull(
                raw.quantityText(), "quantityText"
            ).strip()
        );
        long price = Long.parseLong(
            Objects.requireNonNull(
                raw.unitPriceCentsText(),
                "unitPriceCentsText"
            ).strip()
        );

        return new ParsedLine(raw.sku(), quantity, price);
    }

    static NormalizedLine normalizeParsedLine(
        ParsedLine parsed
    ) {
        Objects.requireNonNull(parsed, "parsed");
        return new NormalizedLine(
            parsed.sku(),
            parsed.quantity(),
            parsed.unitPriceCents()
        );
    }

    static ValidatedLine validateNormalizedLine(
        NormalizedLine normalized
    ) {
        Objects.requireNonNull(normalized, "normalized");
        return new ValidatedLine(
            normalized.sku(),
            normalized.quantity(),
            normalized.unitPriceCents()
        );
    }

    static PricedLine calculatePricedLine(
        ValidatedLine valid
    ) {
        Objects.requireNonNull(valid, "valid");

        long subtotal = Math.multiplyExact(
            (long) valid.quantity(),
            valid.unitPriceCents()
        );
        long discount = subtotal >= 100_000L
            ? subtotal / 10L
            : 0L;
        long payable = Math.subtractExact(
            subtotal, discount
        );

        return new PricedLine(
            valid.sku(),
            valid.quantity(),
            subtotal,
            discount,
            payable
        );
    }

    static LineSummary toLineSummary(PricedLine priced) {
        Objects.requireNonNull(priced, "priced");
        return new LineSummary(
            priced.sku(),
            priced.quantity(),
            priced.payableCents()
        );
    }

    static PricedLine priceImportedLine(RawLine raw) {
        ParsedLine parsed = parseRawLine(raw);
        NormalizedLine normalized =
            normalizeParsedLine(parsed);
        ValidatedLine validated =
            validateNormalizedLine(normalized);
        return calculatePricedLine(validated);
    }

    static long sumPayableCents(
        List<LineSummary> lines
    ) {
        return lines.stream()
            .mapToLong(LineSummary::payableCents)
            .reduce(0L, Math::addExact);
    }

    private static void require(
        boolean condition,
        String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<RawLine> importedLines = List.of(
            new RawLine(" a-1 ", "2", "60000"),
            new RawLine("B-2", "1", "10000")
        );

        List<LineSummary> summaries =
            importedLines.stream()
                .map(OrderPipeline::parseRawLine)
                .map(OrderPipeline::normalizeParsedLine)
                .map(OrderPipeline::validateNormalizedLine)
                .map(OrderPipeline::calculatePricedLine)
                .map(OrderPipeline::toLineSummary)
                .toList();

        long total = sumPayableCents(summaries);
        require(total == 118_000L, "payable total");

        require(
            summaries.get(0).equals(
                new LineSummary("A-1", 2, 108_000L)
            ),
            "line A-1"
        );
        require(
            summaries.get(1).equals(
                new LineSummary("B-2", 1, 10_000L)
            ),
            "line B-2"
        );

        // Input data remains unchanged.
        require(
            importedLines.get(0).sku().equals(" a-1 "),
            "input must stay unchanged"
        );

        // Composition via Function gives the same result.
        Function<RawLine, ParsedLine> parse =
            OrderPipeline::parseRawLine;

        Function<RawLine, PricedLine> composite = parse
            .andThen(OrderPipeline::normalizeParsedLine)
            .andThen(OrderPipeline::validateNormalizedLine)
            .andThen(OrderPipeline::calculatePricedLine);

        require(
            composite.apply(importedLines.get(0))
                .equals(priceImportedLine(importedLines.get(0))),
            "composition must equal direct pipeline"
        );

        boolean rejectedZeroQuantity = false;
        try {
            priceImportedLine(
                new RawLine("A-1", "0", "10000")
            );
        } catch (IllegalArgumentException expected) {
            rejectedZeroQuantity = true;
        }
        require(
            rejectedZeroQuantity,
            "quantity zero must be rejected"
        );

        System.out.println("summaries = " + summaries);
        System.out.println("payableTotalCents = " + total);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac --release 17 OrderPipeline.java
java OrderPipeline
~~~

Expected output:

~~~text
summaries = [LineSummary[sku=A-1, quantity=2, payableCents=108000], LineSummary[sku=B-2, quantity=1, payableCents=10000]]
payableTotalCents = 118000
ALL CHECKS PASSED
~~~

### Key Observations in the Program

- Every stage is declared separately, easy to test, and typed between steps.
- No database or server needs to be opened.
- `Stream.toList()` returns a list unmodifiable via API.
- `RawLine` does not change after processing.
- `Function.andThen` result equals the direct orchestrating function.
- Invalid quantity input is rejected **before pricing**.
- If a line overflows at the calculate step, the exception must still be handled at an appropriate boundary; the demo program does not convert overflow into a `Result`.

**Limitation:** this is a practice exercise to understand composition, not a complete production product. It does not fully handle quoted CSVs, authorization, currencies, multi-line error imports, transactions, or payment flows. Those require separate policies and boundaries.

## 37. Designing an Error Policy for Data-Import Pipelines

Suppose importing from CSV requires **not dropping invalid lines**, with two modes:

- **All-or-nothing:** if any line has an error, commit no lines.
- **Best-effort:** accept valid lines, return a report for invalid lines.

A pure `Result`-based pipeline can retain both data and errors:

~~~java
record Located<T>(int lineNumber, T value) {}

record LineFailure(int lineNumber, String code) {}

record ImportReport(
    List<LineSummary> accepted,
    List<LineFailure> rejected
) {
    ImportReport {
        accepted = List.copyOf(accepted);
        rejected = List.copyOf(rejected);
    }
}
~~~

**Decision needed at the collection level:** take a list of `Result<LineSummary,LineFailure>`, then partition into accepted and rejected. `ImportReport` does not save to the database yet; it only represents the computed result.

### All-or-Nothing

~~~text
parse all rows
    │
    ├─ any error ──► return report, do not commit
    │
    └─ no errors ──► commit inside transaction
~~~

### Best-Effort

~~~text
parse all rows
    │
    ├─ accepted ───► commit in batch per policy
    └─ rejected ───► send report to importer
~~~

**The two modes cannot be swapped merely by changing `filter`.** They differ in side effects, transactions, retries, and promises to callers.

### Transaction Boundaries and Network Errors

If validation succeeds yet saving to the database fails, that is an **infrastructure error**, not to be lumped with `INVALID_SKU`. A DB transaction can roll back changes in the DB, yet cannot roll back emails or messages already sent. When high reliability is needed, consider outbox/idempotency per real architecture.

## 38. Design Scenario: Multiple Sources and Dependent Steps

Suppose an order also needs promotion and inventory data:

~~~text
RawLine
   │ parse / normalize / validate (pure)
   ▼
ValidatedLine
   │ load stock / promotion (I/O)
   ▼
ReferenceDataSnapshot
   │ calculate allocation and price (pure)
   ▼
Decision
   │ persist / publish (I/O)
   ▼
Confirmation
~~~

A pure pipeline must not call `stockRepository.reserve` inside `calculatePricedLine`, because reservation is a **state-contended command** that may require a transaction. One approach:

1. Parse and validate data.
2. Load snapshots of stock, promotions, and currency policy through contracted ports.
3. Pass stable values into a pure function `calculateDecision`.
4. Check concurrency/version conditions before committing.
5. Persist/reserve within a transaction with retry/idempotency mechanisms.
6. Publish events via a failure-designed mechanism.

### Combining Potentially Missing Data

If a promotion does not exist, that may mean **no promotion**; if a stock record does not exist, that may mean **invalid SKU**; if the repository times out, it must be an **infrastructure error**. The same `Optional` type must not conflate all three under one vague policy.

### Composition Does Not Automatically Solve Concurrency

`Function.andThen` can clarify pure flows, yet **it does not provide transactions, locks, backpressure, cancellation, or schedulers**. When a step is asynchronous, `CompletableFuture.thenCompose` or an effect/reactive type with a different contract may be needed. Choose abstractions by **data-flow semantics**, not merely to keep the appearance of a method chain.

## 39. Common Mistakes When Designing Pipelines

| Mistake | Why dangerous? | How to fix |
| --- | --- | --- |
| Using `f`, `g`, `processData` for every step | Business rules are obscured | Name `parse`, `validate`, `calculate` by output |
| Merging parse, validate, persist in one lambda | Syntax, domain, I/O errors mix | Separate by contract |
| Using one mutable object with many status flags | Can produce invalid states | Stage-specific data types |
| Creating records without invariant checks | `ValidatedLine` becomes just a label | Constructors/factories enforce invariants |
| Using `filter` to drop invalid import lines | Loses data and failure reasons | Return Result/ValidationReport |
| Using `Optional.empty()` on DB timeout | Confuses system failure with absence | Clear error type or exception |
| Using `map` when mapper returns Optional/Result/Stream | Unintended nested contexts | Consider `flatMap` per contract |
| Using `flatMap` to flatten batches too early | Loses lineNumber, batchId, transaction scope | Keep wrapper metadata |
| Swapping normalize and validate for convenience | May change validity decisions | Test policy order |
| Swapping discount/tax without checking rounding | Wrong money calculations per policy | Define business order |
| Using `double` for money without rounding policy | Floating-point and scale errors | Cents/BigDecimal/value objects |
| Adding `long` without checked arithmetic when overflow must be caught | Result can silently wrap | `Math.addExact`/`multiplyExact` |
| Writing audit inside `peek` or `map` | Lazy/short-circuit/optimizations may skip callback | Separate effect boundaries |
| Using `findFirst` then assuming all lines were validated | Terminal operation can stop early | Process whole collection/report when needed |
| Reusing a Stream after a terminal operation | Stream is single-use | Create new Stream or materialize |
| Calling repository per element inside `map` | Can cause N+1 I/O and hard-to-manage errors | Batch load where appropriate |
| Parallel stream adding to shared `ArrayList` | Data race and wrong element count | Proper collectors and pure transforms |
| Believing `parallelStream` is always faster | Overhead depends on size and workload | Benchmark realistically |
| Materializing Lists at every stage unnecessarily | Increases allocation/memory | Chain directly; checkpoint when debugging |
| One helper for every tiny accessor | Adds indirection without meaning | Extract only when there is a policy/contract |
| Assuming composition via `andThen` guarantees purity | Callbacks can still mutate state/I/O | Inspect behavior of each stage |
| Using `Result` while mappers still throw unchecked domain exceptions | Two undeclared error channels | Define clear error boundaries |
| Using fail-fast for forms needing all errors | Users have to fix one error at a time | Accumulating validation for independent checks |
| Using Validation to mix infra errors and form errors | Users cannot fix infrastructure errors | Classify errors by responsibility |
| Putting publish/payment inside a retryable updater | Risk of executing effects repeatedly | Pure transitions + idempotent shell |
| Writing tests only for happy paths | Misses invalid input and overflow | Test thresholds, errors, immutability |
| Changing contracts when refactoring pipelines | Introduces bugs disguised as “cleanup” | Characterization tests and policy review |
| Assuming more operators means better FP design | Clean syntax does not guarantee sound model | Evaluate data model and effects |

**Function composition is a method for organizing responsibilities; it does not absolve you from designing error handling, resources, concurrency, and correctness.**

## 40. Practice Exercises

Exercises use **Java 17**. For each exercise, identify **inputs, outputs, errors, and side effects** before implementing; when refactoring, preserve all observable behaviors requested. Isolated snippets may require appropriate class/import wrappers; the program in section 36 is a self-contained starting point.

### Exercise 1 — Draw the Data Path

Given `RawLine -> ParsedLine -> NormalizedLine -> ValidatedLine -> PricedLine -> LineSummary`. Draw an arrow diagram noting the purpose and errors of each stage. Why shouldn't `calculatePricedLine` accept `RawLine` directly when import rules are complex?

### Exercise 2 — Implement the Parse Stage

Implement `parseRawLine` for `quantityText` and `unitPriceCentsText`. Test `"2"`, `" 002 "`, `"abc"`, empty string, and a string larger than `Long.MAX_VALUE`. Distinguish **syntax errors** from negative numbers that **parse yet are invalid**.

### Exercise 3 — Normalize by Policy

Suppose SKUs are case-insensitive. Write `normalizeParsedLine` and test `" a-1 " -> "A-1"`. Check idempotence of the normalization rule. Then invert the assumption: SKUs are case-sensitive; explain why the old implementation is no longer correct.

### Exercise 4 — Validation Enforcing Invariants

Write the compact constructor of `ValidatedLine` rejecting SKUs containing `!`, quantity `<=0`, and negative unit prices. Write tests for each error individually. Why does the type name `ValidatedLine` offer no protection if the constructor allows creating invalid instances?

### Exercise 5 — Pricing and Threshold Checks

Write `calculatePricedLine` per the example's policy. Test subtotals 99,999, 100,000, and 100,001 cents; check discount amounts under integer division. Try `Long.MAX_VALUE × 2`, confirming it does not silently wrap around to another monetary value.

### Exercise 6 — Separating Projection From Publication

Write `toLineSummary(PricedLine)` keeping only SKU, quantity, and payable. Design a separate interface `SummaryPublisher` with a send operation. Explain why `toLineSummary` should be easy to unit-test without network access.

### Exercise 7 — Reading `andThen` and `compose`

Given `f(x)=x+2` and `g(x)=3x` as `Function<Integer,Integer>`. Compute:

~~~java
f.andThen(g).apply(4);
g.compose(f).apply(4);
f.compose(g).apply(4);
~~~

Results are `18`, `18`, and `14`, respectively. Explain using arrow diagrams; why can't you swap call order just because both accept and return Integer?

### Exercise 8 — Typed Composition

Create `Function<RawLine,ParsedLine>`, then use `andThen` to chain normalize, validate, and calculate. Write an equivalent method using intermediate variables. Compare results across at least five valid `RawLine` inputs.

### Exercise 9 — One Value vs. Many Values?

Write `priceImportedLine(RawLine)` without using a single-element Stream. Then use it in `List<RawLine>.stream().map(...)`. Distinguish a **single-line orchestration function** from a **collection pipeline**.

### Exercise 10 — `Optional.map` and `flatMap`

Given `Optional<Profile>` and `Profile(Optional<String> nickname)`. Write a `map` call creating a nested Optional, then fix it with `flatMap`. State the mapper null case to avoid and when empty is semantically valid.

### Exercise 11 — Parse Errors as Result

Build a `Result<Integer,LineIssue>` with `Ok`/`Err`. Turn `parseQuantityText` into a Result-returning function and chain `requirePositive` via `flatMap`. Test `"abc"`, `"0"`, and `"2"`; verify the next step does not run when already Err.

### Exercise 12 — Accumulating Independent Errors

An input form has SKU, quantity, and unit price. Write a validation step returning **all independent field errors** in an immutable list. Compare with fail-fast `Result.flatMap` stopping at the first error. Explain which checks need parsed values first and therefore cannot run unconditionally.

### Exercise 13 — `filter` Cannot Replace All Validation

Given 100 imported lines, 7 of which are invalid. Design an `accepted`/`rejected` report carrying source line numbers and error codes. Why does calling `filter(isValid)` fail to satisfy the reporting requirement? When is `filter` still the right choice?

### Exercise 14 — Flattening Batches

Given three `OrderBatch` instances, each with multiple `RawLine` items. Write a pipeline using `flatMap` to get all lines; compare with `map(OrderBatch::lines)`. Then preserve `batchId`/`lineNumber` using a `Located<T>` wrapper. Why might metadata matter when needing per-batch rollback?

### Exercise 15 — Summing and Grouping

Write `sumPayableCents` with `Math.addExact`, then group `LineSummary` by SKU and sum payable amounts per SKU. On an empty list, the sum must be `0L`. Create a test with two lines sharing the same SKU and verify the grouped sum.

### Exercise 16 — Stage Order Can Change Results

Place `validateSku` before and after `normalizeSku` on `" a-1 "`. Write a test showing the difference. Find another example with tax/discount or rounding demonstrating two non-commutative transformations.

### Exercise 17 — Lazy Evaluation and Short-Circuiting

Create a Stream with `map` incrementing a local counter for observation **in an illustrative test**, then try `findFirst` and `toList`. Explain why that counter must not be used as production auditing; try `count` on an appropriate pipeline and discuss optimizations eliding the mapper.

### Exercise 18 — Extracting From a Large Lambda

A 30-line `map` combines parse, normalize, validate, price, and logging. Split it into named helpers, move logging to the boundary, and write characterization tests. Clearly state which changes are refactoring and which modify business rules.

### Exercise 19 — Batching I/O

A service loads customers via JDBC inside `map` for each order, causing N+1 queries. Design a pipeline: collect customer IDs, batch-load, create an immutable snapshot, then perform pure enrichment and projection. Explain how missing customers and DB timeouts are handled **differently**.

### Exercise 20 — Is a Parallel Stream Safe?

Compare `parallelStream().map(pureTransform).toList()` with `parallelStream().forEach(x -> sharedArrayList.add(x))`. Analyze data races, output order, and overhead. Write tests comparing sequential/parallel results on valid inputs; do not draw conclusions from one random run's speed.

### Exercise 21 — Debugging With Checkpoints

For a bug occurring only when SKU has whitespace and lowercase letters, split the pipeline into `parsed`, `normalized`, `validated`, and `priced` to inspect each step. After fixing, weigh whether to keep intermediate collections in production based on data size.

### Exercise 22 — All-or-Nothing Transactions vs. Best-Effort

Design two import modes:

1. **All-or-nothing:** if any line has an error, commit nothing.
2. **Best-effort:** commit valid lines, return error list for rejected lines.

Clearly classify **input errors**, **reference-data errors**, and **I/O/transaction errors**. Why can't the two modes differ merely by inserting a `filter`?

### Exercise 23 — Separating Core and Shell

An ordering workflow needs `Clock`, a repository, and an event publisher. Design a pure function `calculateOrderDecision(validated,policy,checkedAt)` taking explicit inputs, then a service orchestrating reads and writes. State where optimistic locking and idempotency are handled to avoid duplicate event publishing.

### Exercise 24 — Reviewing Pipeline Architecture

Given:

~~~java
var result = rows.stream()
    .map(this::convert)
    .filter(this::check)
    .map(this::process)
    .peek(this::log)
    .toList();
~~~

Ask the author: what data is `rows`, how can `convert` fail, is `check` subset selection or validation, does `process` do I/O, is `log` mandatory? Propose names/types for each stage and at least six tests. Without knowing policy, **do not invent business rules just to make the code look cleaner**.

## 41. Checklist Before Designing or Refactoring a Pipeline

1. **Is the target output clear?** A single result, list, error report, or command?
2. **Does each stage have a named responsibility?** Parse, normalize, validate, calculate, project, or publish?
3. **Can you state the input/output types of each step?**
4. **Are preconditions and post-step invariants enforced?**
5. **Are raw values confused with validated data?**
6. **Is the order of normalize/validate/tax/discount an explicit policy?**
7. **Can data be missing?** How does empty differ from error?
8. **Can any step fail?** Do exceptions/Result/Validation have a consistent contract?
9. **If using `Result.flatMap`, do any steps still silently throw expected errors?**
10. **If all form errors are needed, are checks truly independent?**
11. **Is `filter` hiding invalid data that should be reported?**
12. **Can element counts change after a stage?** Should it be `map` or `flatMap`?
13. **Does flattening batches lose batch ID/line number?**
14. **Is there I/O or mutable shared state in mappers?** Can it move to the boundary?
15. **Does the computation layer secretly read Clock/random/global config?** Can they be passed as inputs?
16. **Are source data and intermediate values kept suitably immutable?**
17. **If using Stream, are laziness and single-use understood?**
18. **Could a terminal operation short-circuit and skip auditing/validation?**
19. **Are side effects guaranteed to execute properly by the shell?**
20. **Are there N+1 queries or per-row repeated I/O?** Batch when beneficial?
21. **Is per-row or batch-wide processing required?** Transactions, reports, cross-row constraints?
22. **If switching to parallel, are callbacks independent and reductions valid?**
23. **Are overflow/rounding/units controlled in aggregations?**
24. **Do individual steps have tests for success, boundaries, and errors?**
25. **Does the full pipeline have independent expected results and input immutability tests?**
26. **Are checkpoints stored solely for debugging?** Is memory cost acceptable?
27. **Are helpers extracted just for trivial accessors?**
28. **Are all steps hidden behind an overly broad name like `process`?**
29. **Is overhead measured on large workloads after correctness is established before optimizing?**
30. **Does refactoring preserve error contracts and effect ordering?**
31. **Does the I/O boundary handle transactions, retries, cancellation/idempotency per policy?**
32. **Can a newcomer read the pipeline end-to-end as a business workflow?**

## 42. Key Takeaways

**A data pipeline is a composition of steps with clear responsibilities.** A chain `parse → normalize → validate → calculate → project` is valuable because readers understand which state data transitions from and to, which step can fail, and which step protects invariants — not because it contains many `map` calls.

**Data types, function names, and processing order must go together.** `RawLine` is not equivalent to `ValidatedLine`; `filter` selects a subset rather than replacing validation semantics; `map` turns one element into one value while `flatMap` handles contexts already containing results; `andThen` and `compose` are only valid when both types and business order match. For failures, decide between fail-fast, independent error accumulation, or per-line reporting.

**Pure functions and immutable data make the core easy to test and compose**, yet systems still need to read files, query databases, persist state, and emit events. Those side effects belong at **clear boundaries** with proper transactions, retries, resources, and idempotency; do not hide them in `map` or `peek` assuming Streams guarantee execution.

In **FUNCTIONAL_PROGRAMMING**, the most useful design approach is not splitting code apart at all costs, but **separating rules that can be reasoned about independently, then connecting them into a data flow whose contracts are clear enough to debug, test, extend, and optimize safely**.
