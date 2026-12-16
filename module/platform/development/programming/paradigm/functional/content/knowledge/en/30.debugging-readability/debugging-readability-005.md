# Splitting Long Pipelines into Functions with Clear Input–Output Types

A functional-style pipeline often describes work as a chain of data transformations: **read → filter → map → validate → aggregate**. APIs like `Stream`, `Optional`, and higher-order functions such as `map`, `flatMap`, and `filter` keep Java code concise, yet a pipeline stretching across dozens of chained calls with nested lambdas can become harder to understand than an ordinary loop. When something fails, readers do not know **which step's input went wrong**, **what intermediate types exist**, or **where data was discarded**.

The answer is neither abandoning functional thinking nor turning every single line into a method. We need to identify **meaningful transformation boundaries**, name them, and express **input–output types** explicitly, including absent or failing cases. Done right, a long pipeline becomes a composition of small functions that can be read, tested, breakpointed, and replaced independently.

This lesson belongs to the **Debugging and Readability** chapter of the **FUNCTIONAL_PROGRAMMING** module. Its content connects pure functions, immutable data, higher-order functions, composition, error handling, lazy evaluation, and trade-offs between abstraction, correctness, and performance in Java software design.

> **Java Scope:** Most examples use Java 17 or later to leverage `record` and `sealed interface`; `Stream.toList()` has existed since Java 16. Short code blocks may stand alone as examples; the complete case study example is placed inside a single class. “Anti-pattern” code highlights poor readability or incorrect behavior, not production implementation guidance.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Spot signs that a long pipeline is eroding **readability, debuggability, and type contracts**.
2. Decompose a transformation chain into **single-responsibility stages** with signatures `A -> B` or `A -> Result<B,E>`.
3. Name processing steps after **business semantics** rather than generic technical operations.
4. Distinguish `map`, `flatMap`, `filter`, and `collect` when splitting pipelines without altering semantics.
5. Use `record` or named data types to represent **data states across stages**.
6. Keep three cases separate: **valid data**, **contractually absent data**, and **errors with causes**.
7. Move I/O, logging, and mutable state out of transformation functions meant to stay pure.
8. Set breakpoints, build intermediate snapshots, and write unit/property tests per stage intentionally.
9. Avoid accidental changes to **ordering, laziness, traversal count, error policies, and parallel behavior** during refactoring.
10. Balance concise pipelines, named functions, clear loops, and practical performance.

## 2. A Pipeline Is a Composition of Transformations

A pipeline can be described as:

\[
A \xrightarrow{f} B \xrightarrow{g} C \xrightarrow{h} D.
\]

Where:

- `A` is the **input data type**.
- `B` and `C` are **meaningful intermediate states**.
- `D` is the **result type**.
- `f`, `g`, `h` are transformations with individual contracts.

In Java:

~~~java
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> lower =
    value -> value.toLowerCase(java.util.Locale.ROOT);
Function<String, Integer> length = String::length;

Function<String, Integer> pipeline =
    trim.andThen(lower).andThen(length);

System.out.println(pipeline.apply("  ABC  ")); // 3
~~~

Each step's output must **match the next step's input type**. The Java compiler checks this condition whenever we write out full signatures.

### Composition is not just textual chaining

`Function<A,B>.andThen(Function<B,C>)` composes **plain functions**. Yet if a stage returns `Optional<B>` or `Result<B,E>`, chaining may require `flatMap` to handle the absence/error context. Never reflexively apply `andThen` to every signature and overlook failure branches.

## 3. When Has a Pipeline Become Unreadable?

There is no magic threshold like “split after 7 calls”. More reliable warning signs are:

- A long lambda packing multiple `if`s, `try/catch` blocks, assignments, and business rules.
- Repeated use of `Map<String,Object>`, casts, or `Object[]`, erasing data meaning.
- Variable names like `x`, `it`, `tmp` reused across consecutive types.
- Readers must mentally track whether a mapper receives `RawRow` or `ParsedOrder`.
- A single `null` or `Optional.empty()` can represent several unrelated causes.
- `filter` silently drops records when the business needs rejection reasons.
- Multiple I/O calls, logs, or mutable state updates sit inside `map`/`peek`.
- Debugging a mid-pipeline value requires injecting `println` inside a complex lambda.
- Only the entire workflow can be tested—parsing or validation cannot be invoked standalone.
- The pipeline depends implicitly on sorting/filtering order without stating it.

**Practical question:** can a teammate new to the project immediately answer “after this call, what type is each element and which invariants hold?” If not, find a boundary to name.

## 4. Anti-Pattern: One Pipeline Doing Everything

Suppose the input consists of order rows imported from CSV, each having an order ID, a string amount, and an approval status.

~~~java
import java.util.List;

record RawRow(int line, String id, String cents, String status) {}
record InvoiceLine(int line, String orderId, long cents) {}

List<RawRow> rows = List.of(
    new RawRow(1, "O-1", "1200", "APPROVED"),
    new RawRow(2, "O-2", "oops", "APPROVED"),
    new RawRow(3, "O-3", "500", "PENDING")
);

List<InvoiceLine> invoices = rows.stream()
    .filter(row -> row.id() != null && !row.id().isBlank())
    .filter(row -> "APPROVED".equals(row.status()))
    .filter(row -> {
        try {
            return Long.parseLong(row.cents()) > 0;
        } catch (NumberFormatException e) {
            return false;
        }
    })
    .map(row -> new InvoiceLine(
        row.line(), row.id(), Long.parseLong(row.cents())
    ))
    .toList();
~~~

This example filters out some valid records, yet hides multiple decisions:

1. Rows with blank IDs are dropped **with no reason**.
2. Non-`APPROVED` statuses are dropped, leaving callers unable to tell **ineligible** from **malformed**.
3. Malformed amounts have exceptions caught and turned into `false`.
4. `Long.parseLong` is invoked **twice** on valid rows.
5. If `row.cents() == null`, `Long.parseLong(null)` throws `NumberFormatException` per the JDK API; classifying nulls should be an explicit decision rather than accidental behavior.
6. No intermediate types denote “parsed” or “validated”.
7. If line 2 must be reported as `INVALID_AMOUNT`, the pipeline has already **lost that information**.

This is not just a code-formatting issue. Business policies on **rejected data** and **errors** were buried inside the call chain structure.

## 5. Reading a Pipeline Left-to-Right via a Type Table

Before editing code, write out the desired type transition table:

| Stage | Input | Output | Primary contract |
|---|---|---|---|
| Ingest data | `List<RawRow>` | `Stream<RawRow>` | Each row keeps its source line number |
| Parse | `RawRow` | `Result<ParsedOrder,OrderError>` | Must not hide syntax errors |
| Business validation | `ParsedOrder` | `Result<ApprovedOrder,OrderError>` | Order has valid positive amount and is approved |
| Produce output | `ApprovedOrder` | `InvoiceLine` | Map into invoice line record |
| Aggregate | `Stream<Result<InvoiceLine,E>>` | `List<Result<InvoiceLine,E>>` | Preserve outcomes for **every row** |

In a single pipeline row, the matching semantics are:

~~~text
RawRow
  └─ parse ──────────────> Result<ParsedOrder,OrderError>
       └─ flatMap(validate) -> Result<ApprovedOrder,OrderError>
            └─ map(toInvoice) -> Result<InvoiceLine,OrderError>
~~~

Keeping `Result` per row lets orchestration decide whether to **report all errors**, **stop on the first error**, or **export only valid orders**. Crucially, that policy decision happens **after information is gathered**, rather than being forced prematurely by a reasonless `filter`.

## 6. Function Signatures Are Both Documentation and Verification Tools

Consider the signatures:

~~~text
parse:
  RawOrderRow -> Result<ParsedOrder, OrderError>

validate:
  ParsedOrder -> Result<ApprovedOrder, OrderError>

toInvoice:
  ApprovedOrder -> InvoiceLine
~~~

They communicate:

- `parse` can fail with a format error.
- `validate` receives **successfully parsed** data, not raw strings.
- `toInvoice` accepts only an order that has **passed business checks**.

If someone tries to call:

~~~java
// Invalid by type:
// InvoiceLine output = toInvoice(new RawRow(...));
~~~

the compiler rejects it because `RawRow` is not `ApprovedOrder`. Type names make boundaries **compile-time verifiable**.

### Common signature shapes

| Signature | Meaning | Composition choice |
|---|---|---|
| `A -> B` | Transformation always returns B on valid domain | `map`, `andThen` |
| `A -> boolean` | A condition/predicate | `filter` when discarding data intentionally |
| `A -> Optional<B>` | B may be absent | `flatMap` on Optional |
| `A -> Result<B,E>` | Success B or error E | `flatMap` on Result |
| `A -> List<B>` | One A produces many B | `flatMap` on Stream |
| `A -> void` | Side-effecting or value-less operation | Orchestration boundary, not data mapping |

**Note:** Java has no direct `A -> B` method signature syntax; the notation above describes function types conceptually.

## 7. Split by Meaning, Not by Line Count

Two contrasting ways to split code:

~~~java
// Mechanical names: do not help understand rules.
static String step1(String s) { return s.trim(); }
static String step2(String s) { return s.toUpperCase(); }

// Business name: tells the reader the intent.
static String normalizeCustomerCode(String raw) {
    return raw.trim().toUpperCase(java.util.Locale.ROOT);
}
~~~

Do not create a separate method for every `trim()` or `toUpperCase()` call if it adds no meaningful boundary. Conversely, `normalizeCustomerCode` has value because it encapsulates a **domain rule** that can evolve and be tested independently.

Prefer names like:

- `parseRawOrder` instead of `map1`.
- `verifyInvoiceEligibility` instead of `check`.
- `calculateNetCents` instead of `processAmount`.
- `toInvoiceLine` instead of `convert`.
- `collectRowOutcomes` instead of `finish` when it encodes an error-aggregation policy.

A step should have **one primary reason to change**, not necessarily just one statement.

## 8. Naming Intermediate Data Types

A pipeline might pass around `Map<String,String>` or unnamed tuples:

~~~java
// Hard to know each key's meaning when the type checker sees only String.
java.util.Map<String, String> row = java.util.Map.of(
    "id", "O-1",
    "amount", "1200"
);
~~~

Better:

~~~java
record RawOrderRow(int lineNumber, String idText,
                   String centsText, String statusText) {}

enum OrderStatus { APPROVED, PENDING, CANCELLED }

record ParsedOrder(int lineNumber, String id,
                   long cents, OrderStatus status) {}

record ApprovedOrder(int lineNumber, String id, long cents) {}

record InvoiceLine(int lineNumber, String orderId, long cents) {}
~~~

`ParsedOrder` may hold an ineligible status, yet has already resolved **numeric amount and enum syntax**. `ApprovedOrder` represents only records valid under selection rules.

### Intermediate types eliminate redundant checks

When `toInvoiceLine` receives `ApprovedOrder`, it does not need to re-parse the amount or re-check approval status. Readers know those invariants were established **at an earlier step**.

**Do not create a custom type for every trivial projection:** `map(String::length)` returning `Integer` is already clear; inventing `LengthOfNormalizedString` only complicates code when the domain does not need that name.

## 9. Place Invariants at the Right Boundary

Some constraints belong to the data structure itself:

~~~java
import java.util.Objects;

record CustomerId(String value) {
    CustomerId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("blank customer id");
        }
    }
}
~~~

Other constraints belong to contextual business logic:

~~~java
// Logic example: only approved orders generate invoices.
static boolean approved(OrderStatus status) {
    return status == OrderStatus.APPROVED;
}
~~~

**Separate two kinds of validation:**

- **Value object invariants:** states an object must **never** represent, such as a blank ID.
- **Contextual business rules:** states that may legitimately exist in the system yet are **ineligible** for a specific action, such as a `PENDING` order.

To give good error feedback on user input, parse/validate at the boundary **before** calling a throwing constructor, or use a `Result<CustomerId,Error>` factory. Never let constructor exceptions accidentally turn every user input mistake into an unhandled system error.

## 10. Distinguish Valid Filtering from Dropping Errors

`filter` fits when discarding elements **is the explicit business goal**:

~~~java
import java.util.List;

record Product(String sku, boolean inStock) {}

List<Product> products = List.of(
    new Product("A", true),
    new Product("B", false)
);

List<Product> available = products.stream()
    .filter(Product::inStock)
    .toList();
~~~

Here the goal is fetching **in-stock products**; dropping out-of-stock products matches the contract.

When importing data, however:

~~~java
// Anti-pattern:
// rows.stream()
//     .filter(row -> parseAmount(row).isPresent())
//     .toList();
~~~

If invalid rows must be reported to the user, `filter` discards line numbers and failure reasons. Return per-row outcomes with `Ok`/`Err` branches and let the aggregation layer decide how to report them.

**Question:** “Is an element missing from the output data I *wanted to exclude*, or a *failure* I need to explain?” This is a vital boundary when splitting pipelines.

## 11. `map` and `flatMap`: Read the Mapper's Type

With `Stream<A>`:

~~~java
import java.util.List;

List<String> words = List.of("a b", "c d");

List<Integer> lengths = words.stream()
    .map(String::length)
    .toList();
~~~

A mapper `String -> Integer` calls for `map`.

A mapper `String -> Stream<String>` produces multiple elements:

~~~java
List<String> tokens = words.stream()
    .flatMap(line ->
        java.util.Arrays.stream(line.split(" "))
    )
    .toList(); // [a, b, c, d]
~~~

With `Optional<A>`, a mapper returning `Optional<B>` uses `Optional.flatMap`:

~~~java
import java.util.Optional;

static Optional<Integer> parsePositive(String text) {
    try {
        int value = Integer.parseInt(text);
        return value > 0
            ? Optional.of(value)
            : Optional.empty();
    } catch (NumberFormatException ex) {
        return Optional.empty();
    }
}

Optional<String> raw = Optional.of("42");
Optional<Integer> value = raw.flatMap(
    text -> parsePositive(text)
);
~~~

`parsePositive` above chooses **only to care whether a positive integer exists**; if you need to distinguish a parse failure from a non-positive number, return a labeled error type instead of `Optional.empty()`.

Do not mistake `flatMap` on Stream, Optional, and Result for identical detailed APIs. They share the idea of **flattening one layer of context**, yet their input/output types and drop/failure semantics **differ**.

## 12. `Result` Clarifies the Failure Branch Type

Standard Java lacks a built-in generic `Result<T,E>` like some functional libraries. We can model one in Java 17:

~~~java
import java.util.Objects;
import java.util.function.Function;

sealed interface Result<T, E> permits Ok, Err {
    <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    );

    default <U> Result<U, E> map(
        Function<? super T, ? extends U> function
    ) {
        return this.<Result<U, E>>fold(
            value -> new Ok<U, E>(function.apply(value)),
            error -> new Err<U, E>(error)
        );
    }

    default <U> Result<U, E> flatMap(
        Function<? super T, ? extends Result<U, E>> function
    ) {
        return this.<Result<U, E>>fold(
            value -> Objects.requireNonNull(
                function.apply(value), "flatMap result"
            ),
            error -> new Err<U, E>(error)
        );
    }
}

record Ok<T, E>(T value) implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value, "value");
    }

    public <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    ) {
        return onOk.apply(value);
    }
}

record Err<T, E>(E error) implements Result<T, E> {
    Err {
        Objects.requireNonNull(error, "error");
    }

    public <R> R fold(
        Function<? super T, ? extends R> onOk,
        Function<? super E, ? extends R> onErr
    ) {
        return onErr.apply(error);
    }
}
~~~

Semantics:

\[
\operatorname{map}(\operatorname{Ok}(x),f)=\operatorname{Ok}(f(x))
\]

\[
\operatorname{map}(\operatorname{Err}(e),f)=\operatorname{Err}(e)
\]

\[
\operatorname{flatMap}(\operatorname{Ok}(x),f)=f(x)
\]

\[
\operatorname{flatMap}(\operatorname{Err}(e),f)=\operatorname{Err}(e).
\]

`Result.flatMap` chains failable steps while **preserving the failure reason**. It does not automatically accumulate multiple independent errors: this chain typically **stops at the first error per element**.

## 13. An Important Rule: Avoid Pointless `Result` Nesting

~~~java
// Place this snippet inside OrderPipelineExample in section 15.
RawOrderRow raw = new RawOrderRow(
    1, "O-1", "1200", "APPROVED"
);
Result<ParsedOrder, OrderError> parsed = parseRawOrder(raw);

Result<Result<ApprovedOrder, OrderError>, OrderError> nested =
    parsed.map(OrderPipelineExample::verifyInvoiceEligibility);
~~~

This is what `map` produces when the mapper already returns `Result`. Usually we want:

~~~java
Result<ApprovedOrder, OrderError> flat =
    parsed.flatMap(OrderPipelineExample::verifyInvoiceEligibility);
~~~

When a mapper **only transforms the value**:

~~~java
Result<InvoiceLine, OrderError> output =
    flat.map(OrderPipelineExample::toInvoiceLine);
~~~

`map` is the right choice.

**Read it as a sentence:** “If parsing succeeds, validate; if validation succeeds, build an `InvoiceLine`; if any step fails, keep that error.” The types express this far more clearly than a `try/catch` buried inside `filter`.

## 14. Case Study: Defining the Data and Error Domain

Let us design an order import job:

~~~text
CSV adapter
   |
   v
RawOrderRow(lineNo, idText, centsText, statusText)
   |
   | parseRawOrder
   v
Result<ParsedOrder,OrderError>
   |
   | flatMap(verifyInvoiceEligibility)
   v
Result<ApprovedOrder,OrderError>
   |
   | map(toInvoiceLine)
   v
Result<InvoiceLine,OrderError>
   |
   | collect, keeping every row
   v
List<Result<InvoiceLine,OrderError>>
~~~

Each stage asks a single question:

1. **Parse:** are ID, amount, and status enum syntax valid?
2. **Eligibility:** is the amount positive and the order `APPROVED`?
3. **Projection:** extract the fields needed for invoicing from an eligible order?
4. **Reporting:** output successes and error list according to policy?

We use **named error codes** to avoid vague messages:

~~~java
enum ErrorCode {
    MISSING_ID,
    INVALID_CENTS,
    INVALID_STATUS,
    NON_POSITIVE_AMOUNT,
    ORDER_NOT_APPROVED
}

record OrderError(int lineNumber, ErrorCode code, String detail) {}
~~~

To support accurate debugging, errors store the **source line number**. In real systems, you may also need field, column, correlation ID, and display-safe data; **do not** automatically store sensitive payload data in logs.

## 15. Complete Java Code: Named Stages

The following example is a **standalone class**, runnable on Java 17+. It uses the minimal `Result` from earlier declared as a nested type so the entire example is self-contained.

~~~java
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.function.Function;

public class OrderPipelineExample {
    enum Status { APPROVED, PENDING, CANCELLED }
    enum ErrorCode {
        MISSING_ID, INVALID_CENTS, INVALID_STATUS,
        NON_POSITIVE_AMOUNT, ORDER_NOT_APPROVED
    }

    record RawOrderRow(
        int lineNumber, String idText,
        String centsText, String statusText
    ) {}

    record ParsedOrder(
        int lineNumber, String id, long cents, Status status
    ) {}

    record ApprovedOrder(int lineNumber, String id, long cents) {}
    record InvoiceLine(int lineNumber, String orderId, long cents) {}
    record OrderError(
        int lineNumber, ErrorCode code, String detail
    ) {}

    sealed interface Result<T, E> permits Ok, Err {
        <R> R fold(
            Function<? super T, ? extends R> onOk,
            Function<? super E, ? extends R> onErr
        );

        default <U> Result<U, E> map(
            Function<? super T, ? extends U> function
        ) {
            return this.<Result<U, E>>fold(
                value -> new Ok<U, E>(function.apply(value)),
                error -> new Err<U, E>(error)
            );
        }

        default <U> Result<U, E> flatMap(
            Function<? super T, ? extends Result<U, E>> function
        ) {
            return this.<Result<U, E>>fold(
                value -> Objects.requireNonNull(function.apply(value)),
                error -> new Err<U, E>(error)
            );
        }
    }

    record Ok<T, E>(T value) implements Result<T, E> {
        Ok { Objects.requireNonNull(value); }

        public <R> R fold(
            Function<? super T, ? extends R> onOk,
            Function<? super E, ? extends R> onErr
        ) {
            return onOk.apply(value);
        }
    }

    record Err<T, E>(E error) implements Result<T, E> {
        Err { Objects.requireNonNull(error); }

        public <R> R fold(
            Function<? super T, ? extends R> onOk,
            Function<? super E, ? extends R> onErr
        ) {
            return onErr.apply(error);
        }
    }

    static Result<ParsedOrder, OrderError> parseRawOrder(
        RawOrderRow raw
    ) {
        if (raw.idText() == null || raw.idText().isBlank()) {
            return new Err<>(
                new OrderError(raw.lineNumber(),
                    ErrorCode.MISSING_ID, "Blank ID")
            );
        }

        final long cents;
        try {
            if (raw.centsText() == null) {
                return new Err<>(
                    new OrderError(raw.lineNumber(),
                        ErrorCode.INVALID_CENTS, "Missing amount")
                );
            }
            cents = Long.parseLong(raw.centsText().trim());
        } catch (NumberFormatException e) {
            return new Err<>(
                new OrderError(raw.lineNumber(),
                    ErrorCode.INVALID_CENTS, "Malformed amount")
            );
        }

        final Status status;
        try {
            if (raw.statusText() == null) {
                return new Err<>(
                    new OrderError(raw.lineNumber(),
                        ErrorCode.INVALID_STATUS, "Missing status")
                );
            }
            status = Status.valueOf(
                raw.statusText().trim().toUpperCase(Locale.ROOT)
            );
        } catch (IllegalArgumentException e) {
            return new Err<>(
                new OrderError(raw.lineNumber(),
                    ErrorCode.INVALID_STATUS,
                    "Unsupported status")
            );
        }

        return new Ok<>(
            new ParsedOrder(raw.lineNumber(),
                raw.idText().trim(), cents, status)
        );
    }

    static Result<ApprovedOrder, OrderError>
    verifyInvoiceEligibility(ParsedOrder parsed) {
        if (parsed.cents() <= 0) {
            return new Err<>(
                new OrderError(parsed.lineNumber(),
                    ErrorCode.NON_POSITIVE_AMOUNT, "Amount must be positive")
            );
        }
        if (parsed.status() != Status.APPROVED) {
            return new Err<>(
                new OrderError(parsed.lineNumber(),
                    ErrorCode.ORDER_NOT_APPROVED, "Order not approved")
            );
        }
        return new Ok<>(
            new ApprovedOrder(
                parsed.lineNumber(), parsed.id(), parsed.cents()
            )
        );
    }

    static InvoiceLine toInvoiceLine(ApprovedOrder approved) {
        return new InvoiceLine(
            approved.lineNumber(),
            approved.id(),
            approved.cents()
        );
    }

    static Result<InvoiceLine, OrderError> processRow(
        RawOrderRow raw
    ) {
        return parseRawOrder(raw)
            .flatMap(OrderPipelineExample::verifyInvoiceEligibility)
            .map(OrderPipelineExample::toInvoiceLine);
    }

    static List<Result<InvoiceLine, OrderError>> processAll(
        List<RawOrderRow> rows
    ) {
        return rows.stream()
            .map(OrderPipelineExample::processRow)
            .toList();
    }

    public static void main(String[] args) {
        List<RawOrderRow> rows = List.of(
            new RawOrderRow(1, "O-1", "1200", "APPROVED"),
            new RawOrderRow(2, "O-2", "oops", "APPROVED"),
            new RawOrderRow(3, "O-3", "500", "PENDING"),
            new RawOrderRow(4, "", "100", "APPROVED")
        );

        List<Result<InvoiceLine, OrderError>> results =
            processAll(rows);

        results.forEach(result -> {
            String message = result.fold(
                ok -> "OK " + ok.orderId()
                    + " cents=" + ok.cents(),
                error -> "ERROR line=" + error.lineNumber()
                    + " code=" + error.code()
            );
            System.out.println(message);
        });
    }
}
~~~

With the sample data:

~~~text
OK O-1 cents=1200
ERROR line=2 code=INVALID_CENTS
ERROR line=3 code=ORDER_NOT_APPROVED
ERROR line=4 code=MISSING_ID
~~~

**Scope of the example:** Business statuses, amount rules, and CSV strings were simplified. Real systems need locale policies, currency units, value bounds, ID validation, date formats, duplicate-order checks, and tailored error reporting. The focus here is **stages with clear signatures**, not a complete invoicing system.

## 16. How to Read `processRow`

~~~java
static Result<InvoiceLine, OrderError> processRow(RawOrderRow raw) {
    return parseRawOrder(raw)
        .flatMap(OrderPipelineExample::verifyInvoiceEligibility)
        .map(OrderPipelineExample::toInvoiceLine);
}
~~~

The reader no longer has to keep **how** amounts are parsed or **eligibility** rules in mind. You only need to see:

1. `parseRawOrder` turns `RawOrderRow` into `Result<ParsedOrder,OrderError>`.
2. `flatMap` calls `verifyInvoiceEligibility` **only when** parsing succeeded.
3. `map` builds the invoice line **only when** both prior steps succeeded.
4. The `Err` branch preserves the first error raised for **the current row**.

### Signatures clarify skipped branches

For row 2 containing `"oops"`:

~~~text
parseRawOrder(row2)  -> Err(INVALID_CENTS)
verifyInvoiceEligibility -> not called
toInvoiceLine -> not called
processRow -> Err(INVALID_CENTS)
~~~

This contract is much easier to verify than producing a temporary `null` and relying on `filter(Objects::nonNull)` to skip it.

## 17. Splitting Does Not Mean Replacing One Line with Ten Pointless Wrappers

Anti-pattern:

~~~java
static String stepA(String value) { return value.trim(); }
static String stepB(String value) { return value.toLowerCase(); }
static String stepC(String value) { return "ID-" + value; }
~~~

These three functions are valid, yet if used in only one spot and tied to no domain invariant, jumping across methods can be **less clear** than one named normalization function:

~~~java
static String canonicalOrderId(String raw) {
    return "ID-" + raw.trim().toLowerCase(Locale.ROOT);
}
~~~

Create a **named function** when it:

- Establishes a meaningful invariant.
- Is reused in multiple places with the same rule.
- Needs dedicated tests for boundary values or error branches.
- Lets high-level pipelines speak in **business terms** rather than low-level operations.
- Forms a good boundary for setting breakpoints and observing data.

Do not create helpers just to obey “every helper at most three lines”. The goal is **reducing cognitive load**, not multiplying symbols in the IDE.

## 18. Pure Functions Make Reliable Stage Boundaries

A stage of type `A -> B` **is not automatically pure**. The Java type checker does not know whether it reads a clock, mutates a global variable, or writes logs.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

List<Integer> results = List.of(1, 2, 3).stream()
    .map(value -> {
        calls.incrementAndGet();
        return value * value;
    })
    .toList();
~~~

With a side-effecting mapper, invocation order and counts become concerns. A pure transformation:

~~~java
static int square(int value) {
    return value * value;
}

List<Integer> results = List.of(1, 2, 3).stream()
    .map(value -> square(value))
    .toList();
~~~

In the second snippet, `square` and the caller are assumed to be in the same class; if the function sits in a separate `PipelineHelpers` class, use method reference `PipelineHelpers::square`.

**Note:** pure functions require **stable observed inputs**. A stage that only reads `List<MutableItem>` while another thread mutates items can still yield nondeterministic results.

## 19. Keep I/O Out of Pure Parse or Validate Functions

~~~java
// Anti-pattern, hypothetical application dependencies:
// static ApprovedOrder validate(ParsedOrder order) {
//     database.updateStatus(order.id(), "CHECKED");
//     logger.info("validated " + order.id());
//     return ...;
// }
~~~

`validate` both mutates the database and returns a value. Testing requires a DB; retries can apply updates multiple times; under `parallelStream`, side-effect ordering is unpredictable.

Alternative design:

~~~text
Shell reads I/O data
         |
         v
Core: parse → validate → project
         |
         v
Decision / command values
         |
         v
Shell: persist DB, log, send notifications
~~~

If validation policy requires DB data, the shell can fetch a necessary **snapshot value** first and pass it into the decision stage. This does not mean every flow becomes completely pure: reading and writing I/O still require error, transaction, and concurrency management.

## 20. When Outputs Differ Semantically: Name the Errors

Avoid APIs like:

~~~java
// A null could mean blank, malformed, or insufficient permissions.
static InvoiceLine processOrNull(RawOrderRow raw) { /* ... */ return null; }
~~~

Consider three cases:

- Missing amount: `INVALID_CENTS`.
- Unapproved order: `ORDER_NOT_APPROVED`.
- Lookup service timed out: `REPOSITORY_TIMEOUT`.

They are **not equivalent**. A parse error asks the user to fix CSV; an unapproved order may need waiting; a timeout may warrant retrying or alerting ops.

Typing it as `Result<InvoiceLine,OrderError>` retains this information. If also handling infrastructure failures, extend `OrderError` with a named variant or use a boundary-appropriate error type—**never blindly catch exceptions and return `Optional.empty()`**.

A readable pipeline is not only a **happy-path** signature. It also explains **failure paths**.

## 21. Set Breakpoints at Stage Boundaries

Deeply nested lambdas make variable names and states hard to inspect:

~~~java
// Anti-pattern that hinders debugging:
// items.stream()
//     .map(x -> transform(normalize(parse(x))))
//     .filter(v -> validate(v) && canPublish(v))
//     .map(v -> project(v))
//     .toList();
~~~

After naming:

~~~java
// Example using stages in OrderPipelineExample:
return rows.stream()
    .map(OrderPipelineExample::processRow)
    .toList();
~~~

A debugger can stop at:

- `parseRawOrder`: inspect verbatim raw input, line number, and parse branches.
- `verifyInvoiceEligibility`: inspect the **parsed** object, amount, and status.
- `toInvoiceLine`: inspect **eligible** data, free of syntax-error handling.
- `processRow`: inspect the final outcome for a row, including `Err`.

The benefit goes beyond IDE tooling. A small function with named parameters is a **unit of reasoning** that can be called directly in unit tests.

### When are conditional breakpoints useful?

On large datasets, set conditions by ID or line number:

~~~text
raw.lineNumber() == 423
parsed.id().equals("O-431")
~~~

These two expressions belong to **different stages**: `raw` exists only in parsing, while `parsed` exists only in validation. Separating stages makes breakpoint conditions readable and avoids casting from `Object`.

## 22. Explicitly Typed Intermediate Variables Are Legitimate Debug Tools

You do not have to cram every workflow into a single expression.

~~~java
static Result<InvoiceLine, OrderError> processRowVerbose(
    RawOrderRow raw
) {
    Result<ParsedOrder, OrderError> parsed =
        parseRawOrder(raw);

    Result<ApprovedOrder, OrderError> checked =
        parsed.flatMap(OrderPipelineExample::verifyInvoiceEligibility);

    Result<InvoiceLine, OrderError> invoice =
        checked.map(OrderPipelineExample::toInvoiceLine);

    return invoice;
}
~~~

This example has identical semantics to `processRow` when stages are pure and unchanged. Yet it gives the IDE three direct observation points:

1. `parsed`: parsed value or parse error.
2. `checked`: eligible order or business error.
3. `invoice`: invoice line or preserved error.

Once debugging finishes, keep this style if it improves readability. **A single short line is not automatically better than three lines with clear types and names.**

### Do not force variables for every single operation

If two simple operations read cleanly as `stream.filter(...).map(...)`, keeping them chained is fine. Choose the form that lowers **cognitive load**, not the one maximizing line count.

## 23. Lazy Evaluation Has a Debugging Pitfall

Java Streams are lazy for most intermediate operations. For example:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pending = List.of(1, 2, 3).stream()
    .map(value -> value * 2);

// No terminal operation yet;
// mapping has generally not happened yet.

List<Integer> result = pending.toList();
System.out.println(result); // [2, 4, 6]
~~~

A breakpoint inside the `map` lambda will not hit when you merely **construct** the pipeline. It stops only when a terminal operation needs the mapper computed.

### Intermediate callbacks are not exact logs

~~~java
long count = List.of(1, 2, 3).stream()
    .map(value -> {
        System.out.println("mapped " + value);
        return value * 2;
    })
    .count();

System.out.println(count); // 3
~~~

With a sized source, the runtime can compute `count` **without executing `map`**. Do not treat `println` or `peek` counts as proof of how elements traversed a stage.

**Better debugging approach:** unit-test `mapStage(value)` directly on deterministic data, or inspect data after an appropriate terminal. When **mandatory** business logging is required, place it at an orchestration boundary with its own contract.

## 24. Creating Intermediate Snapshots Deliberately

When hunting a bug between two halves of a pipeline, you can temporarily materialize:

~~~java
import java.util.List;

List<RawOrderRow> rawRows = loadRows(); // Illustrative I/O boundary.

List<Result<ParsedOrder, OrderError>> parsedRows =
    rawRows.stream()
        .map(OrderPipelineExample::parseRawOrder)
        .toList();

// Here you can inspect every row's parse success or failure.

List<Result<ApprovedOrder, OrderError>> approvedRows =
    parsedRows.stream()
        .map(result -> result.flatMap(
            OrderPipelineExample::verifyInvoiceEligibility
        ))
        .toList();
~~~

Here `loadRows()` is a hypothetical dependency at the data-reading boundary; the block illustrates **inserting a materialization boundary**, not a standalone program.

**Benefits:** inspect stage data, compare row counts, set breakpoints, verify errors.

**Costs and conditions:**

- Allocates extra intermediate lists, using more heap.
- Can shift **when** callbacks execute.
- If callbacks perform I/O, randomness, or mutation, splitting can alter **observable behavior**.
- `toList()` preserves encounter order on ordered sources, yet does not deep-copy mutable payloads.
- For huge or infinite sources, full materialization may be infeasible.

Use snapshots **deliberately** and remove or bound them after locating the cause, rather than automatically dropping `toList()` after every `map` in production.

## 25. Do Not Reuse a Consumed Stream

A Stream is not a collection storing data for multiple passes.

~~~java
import java.util.stream.Stream;

Stream<Integer> values = Stream.of(1, 2, 3);
long count = values.count();

// Wrong: values was already consumed by a terminal.
// List<Integer> again = values.map(x -> x * 2).toList();
~~~

If you need multiple aggregations:

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 3);

long count = values.stream().count();
long sum = values.stream().mapToLong(Integer::longValue).sum();
~~~

Create a **fresh stream from a stable collection** per terminal, or use a single-pass collector/reduction when traversal cost is high.

### Use `Supplier` when you genuinely need a source abstraction

~~~java
import java.util.function.Supplier;
import java.util.stream.Stream;

Supplier<Stream<Integer>> source =
    () -> List.of(1, 2, 3).stream();

long size = source.get().count();
long sum = source.get().mapToLong(Integer::longValue).sum();
~~~

`Supplier` creates a new stream; it **does not reuse an old stream**. For I/O sources, each `source.get()` can open a new resource; manage closing and costs separately rather than treating it like an in-RAM collection.

## 26. Preserve Ordering When Splitting Pipelines

Stream operations **cannot always be reordered**.

~~~java
import java.util.List;

List<Integer> xs = List.of(9, 4, 7, 1, 3);

List<Integer> smallestTwo = xs.stream()
    .sorted()
    .limit(2)
    .toList(); // [1, 3]

List<Integer> firstTwoSorted = xs.stream()
    .limit(2)
    .sorted()
    .toList(); // [4, 9]
~~~

Swapping `sorted` and `limit` **changes semantics**.

Similarly:

- `filter` before `map` differs from `map` before `filter` when predicates check different types/values.
- `distinct` after string normalization can drop more elements than `distinct` before normalization.
- `findFirst` on an ordered source differs from `findAny` in selection guarantees.
- `sorted` and `forEachOrdered` have different costs/ordering from `forEach`.
- `skip`/`limit` depend on preceding element positions and counts.

### Split functions while preserving equivalence laws

A safe refactoring step requires verifying:

\[
\operatorname{oldPipeline}(input)
\equiv
\operatorname{newPipeline}(input)
\]

across **every observation required by contract**: values, ordering, errors, and effects. Equal element sets are insufficient if callers depend on ordering.

## 27. When Can `map` and `filter` Be Reordered?

Consider a list of integers:

~~~java
List<Integer> xs = List.of(1, 2, 3, 4);

List<Integer> a = xs.stream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * n)
    .toList(); // [4, 16]
~~~

To map first and then filter while **still keeping only squares of even numbers**, adjust the predicate to the new type:

~~~java
List<Integer> b = xs.stream()
    .map(n -> n * n)
    .filter(square -> square % 4 == 0)
    .toList(); // [4, 16] for int inputs in this example.
~~~

Both pipelines yield the same result **on the considered data**, yet never generalize from one example to all mappers and domains. If a mapper loses information, has side effects, throws exceptions, or uses arithmetic with overflow rules, reordering can break correctness.

State a **transformation law** and prove/test it over the contracted domain before optimizing or reordering stages.

## 28. Exceptions: Concise Pipelines Must Not Hide Failure Paths

~~~java
// Avoid arbitrary try/catch inside lambdas:
// rows.stream().map(row -> {
//     try {
//         return Long.parseLong(row.centsText());
//     } catch (Exception any) {
//         return 0L; // Wrong if 0 is also a valid value.
//     }
// }).toList();
~~~

Dedicated parse helper:

~~~java
static Result<Long, OrderError> parseCents(RawOrderRow row) {
    if (row.centsText() == null) {
        return new Err<>(
            new OrderError(row.lineNumber(),
                ErrorCode.INVALID_CENTS, "Missing amount")
        );
    }
    try {
        return new Ok<>(Long.parseLong(row.centsText().trim()));
    } catch (NumberFormatException error) {
        return new Err<>(
            new OrderError(row.lineNumber(),
                ErrorCode.INVALID_CENTS, "Not an integer")
        );
    }
}
~~~

The return type exposes **the failure branch too**. Extracting a named helper lets you test `null`, blank strings, negative signs, whitespace, `Long.MIN_VALUE`, `Long.MAX_VALUE`, and out-of-range strings independently.

### Checked exceptions in higher-order functions

`java.util.function.Function<T,R>.apply` declares no checked exceptions. Therefore:

~~~java
// DOES NOT COMPILE directly because readString throws IOException:
// paths.stream().map(java.nio.file.Files::readString).toList();
~~~

Separate I/O from the core where appropriate; if errors must be handled inside the pipeline, use an adapter with an explicit `throws` or `Result` contract. Never catch `Exception` and return `null` just to let code continue “cleanly”.

## 29. Carry Source Position and Correlation IDs Across Stages

In long pipelines, data often loses its origin context:

~~~java
List<String> ids = rawRows.stream()
    .map(RawOrderRow::idText)
    .toList();
~~~

The output contains only IDs; when a bad ID appears, it is hard to tell which line it came from. Therefore:

~~~java
record IdentifiedValue<T>(
    int lineNumber, String correlationId, T value
) {}
~~~

You can carry provenance along:

~~~java
IdentifiedValue<ParsedOrder> tagged =
    new IdentifiedValue<>(10, "req-123", parsedOrder);
~~~

This snippet assumes `parsedOrder` from application context; the focus is carrying **lineNumber/correlationId** across stages. With sensitive data, `correlationId` must be a log-safe identifier containing no tokens or PII from requests.

### Do you always need a generic wrapper?

No. The case study keeps `lineNumber` directly on domain records. A generic `IdentifiedValue<T>` wrapper is only worthwhile when multiple unrelated workflows share common metadata.

**Trade-off:** every intermediate wrapper adds verbosity. Carry only metadata **actually used** for debugging, auditing, or error reporting.

## 30. Aggregating Results Without Losing Errors

After `processAll`, we have:

~~~java
List<Result<InvoiceLine, OrderError>> outcomes =
    OrderPipelineExample.processAll(rows);
~~~

At the reporting layer, we can build two lists:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<InvoiceLine> accepted = outcomes.stream()
    .flatMap(outcome -> outcome.fold(
        invoice -> Stream.of(invoice),
        error -> Stream.<InvoiceLine>empty()
    ))
    .toList();

List<OrderError> rejected = outcomes.stream()
    .flatMap(outcome -> outcome.fold(
        invoice -> Stream.<OrderError>empty(),
        error -> Stream.of(error)
    ))
    .toList();
~~~

This is an **explicit reporting policy**:

- Keep full `outcomes` when per-row traceability is needed.
- Build `accepted` to export valid data.
- Build `rejected` so users can fix invalid rows.

**Crucially:** `Stream.empty()` appears only at the **policy-driven aggregation step**, after `Err(error)` was preserved in intermediate outcomes. It does not erase errors during parsing.

### Is two-pass traversal a problem?

`outcomes` is already a materialized `List`, so opening two streams is valid. For huge datasets, use a single-pass collector with local accumulators and a snapshot-building finisher. Never optimize by dropping errors or pushing into a shared mutable list inside `parallelStream().forEach(...)`.

## 31. Data Immutability Makes Stage Splitting Trustworthy

A Java record only has `final` fields—it is **not automatically deep-immutable**:

~~~java
import java.util.ArrayList;
import java.util.List;

record Batch(List<String> rows) {}

List<String> mutable = new ArrayList<>(List.of("A"));
Batch batch = new Batch(mutable);
mutable.add("B");

System.out.println(batch.rows()); // [A, B]
~~~

If an early stage creates `Batch` and a later stage assumes it is a frozen snapshot, mutating the original list changes inputs unexpectedly.

~~~java
record SafeBatch(List<String> rows) {
    SafeBatch {
        rows = List.copyOf(
            java.util.Objects.requireNonNull(rows)
        );
    }
}
~~~

Since `String` is immutable, `SafeBatch`'s `rows` is structurally and element-wise stable under normal usage. For mutable elements, `List.copyOf` is a **shallow copy**; a true snapshot requires protecting each element per contract.

**For debugging:** an intermediate value with stable invariants lets you reproduce a failure at a single stage independently of how other stages ran.

## 32. Avoid Modeling Every Stage with `Object` or `Map`

A dynamic pipeline:

~~~java
// Weakly typed anti-pattern:
// Object parse(Object raw) { ... }
// Object verify(Object parsed) { ... }
// Object format(Object value) { ... }
~~~

throws away compile-time type checking. Readers must remember “what does this `Object` hold right now?”. Casts can fail late at runtime.

If data genuinely has multiple variants, use an ADT/`sealed interface` with named cases:

~~~java
sealed interface ImportEvent
    permits ParsedEvent, RejectedEvent {}

record ParsedEvent(ParsedOrder value) implements ImportEvent {}
record RejectedEvent(OrderError error) implements ImportEvent {}
~~~

When each stage already has a concrete domain type, plain `record`s directly are simpler.

**Do not overuse generics:** `Pipeline<A,B,C,D,E>` with five type parameters is not clearer than three functions with direct signatures. Prefer just enough abstraction for the domain.

## 33. When to Use `Function.andThen` and `compose`?

For two pure functions returning plain values:

~~~java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> upper =
    s -> s.toUpperCase(Locale.ROOT);

Function<String, String> canonical =
    trim.andThen(upper);

System.out.println(canonical.apply(" ab ")); // AB
~~~

`andThen` means **run the first function, then the second**; `compose` runs the argument function **first**:

~~~java
Function<String, String> same =
    upper.compose(trim);
~~~

For two functions returning `Result`:

~~~text
parse: Raw -> Result<Parsed,E>
verify: Parsed -> Result<Approved,E>
~~~

`parse.andThen(verify)` does not type-check, because `verify` expects `Parsed`, not `Result<Parsed,E>`. We need:

~~~java
Function<RawOrderRow, Result<ApprovedOrder, OrderError>> combined =
    raw -> OrderPipelineExample.parseRawOrder(raw)
        .flatMap(OrderPipelineExample::verifyInvoiceEligibility);
~~~

**Internalize the types rather than memorizing syntax:** `flatMap` is how stages producing an error context compose, not functional decoration.

## 34. Laziness, Caching, and Evaluation Timing

Splitting a stage can shift evaluation timing if materialization is added:

~~~java
// Form A: lazy evaluation until terminal.
List<Integer> a = source.stream()
    .map(this::expensiveMapping)
    .filter(this::eligible)
    .toList();

// Form B: compute all mappings before filtering.
List<Integer> intermediates = source.stream()
    .map(this::expensiveMapping)
    .toList();

List<Integer> b = intermediates.stream()
    .filter(this::eligible)
    .toList();
~~~

This snippet **illustrates inside an instance possessing `expensiveMapping` and `eligible` methods**, not a standalone class.

If mapper and predicate are pure, all elements are visited, and rules stay identical, both produce the same output in source order. Still:

- Form B allocates an intermediate list and runs two pipelines.
- With short-circuiting like `findFirst`, Form A may process fewer elements; Form B maps the entire source up front.
- If the source or callbacks have side effects or changing state, splitting can alter observable behavior.
- If a mapper is very expensive, caching helps only when **intermediate results are actually reused**.

**Rule:** before inserting `toList()` mid-pipeline, check whether you are changing **laziness semantics**, **memory usage**, or **execution counts**.

## 35. Trade-Off Between Single Pass and Multiple Materialized Stages

A pipeline over 1 million elements can read cleanly when decomposed into **referenced functions**, while still executing in **a single pass**:

~~~java
List<InvoiceLine> invoices = rows.stream()
    .map(OrderPipelineExample::processRow)
    .flatMap(result -> result.fold(
        invoice -> java.util.stream.Stream.of(invoice),
        error -> java.util.stream.Stream.<InvoiceLine>empty()
    ))
    .toList();
~~~

This chooses **only valid invoice lines**. If errors must be reported, keep `Result` or record errors in another contracted step. Do not copy this pattern when requirements demand reporting every rejected row.

**Splitting functions** does not require **splitting traversal passes**. You can extract `parseRawOrder`, `verifyInvoiceEligibility`, and `toInvoiceLine` and still stream them sequentially per element in one lazy pipeline.

Materialize intermediates only when needed to:

- Debug a concrete result set.
- Reuse data across multiple terminals.
- Branch into independent downstream processing.
- Persist snapshots/batches per requirement.
- Bound retry or I/O scopes.

Each need brings memory, backpressure, and lifecycle costs to weigh.

## 36. When Switching to Parallel Streams, Contracts Must Be Stronger

Decomposing pipelines into pure functions enables safer parallelism, yet **does not automatically guarantee** every pipeline can run `parallel()` or will be faster.

~~~java
List<Result<InvoiceLine, OrderError>> outcomes =
    rows.parallelStream()
        .map(OrderPipelineExample::processRow)
        .toList();
~~~

With a stable `List` source, pure mappers, and no mutated shared state, `toList()` preserves source encounter order in the returned list. **However**:

- Execution order of `processRow` across threads is unguaranteed.
- If any stage reads mutable config, a clock, or the network, outcomes can vary.
- If a stage updates a shared mutable accumulator, data races can occur.
- Exceptions and effectful callbacks may be observed in different order.
- Small datasets or cheap stages can run **slower** in parallel due to overhead.

Incorrect example:

~~~java
import java.util.ArrayList;
import java.util.List;

List<OrderError> errors = new ArrayList<>();

rows.parallelStream().forEach(row -> {
    Result<InvoiceLine, OrderError> result =
        OrderPipelineExample.processRow(row);

    result.fold(
        invoice -> null,
        error -> {
            errors.add(error); // WRONG: ArrayList shared across threads.
            return null;
        }
    );
});
~~~

Even replacing `errors` with a thread-safe collection still leaves insertion order dependent on thread scheduling. It is far better to keep `List<Result<...>>` in input order and aggregate afterward with a clear rule.

### Correctness vs. determinism vs. performance

When evaluating parallelization, verify **three axes**:

1. **Thread safety:** is shared state mutated outside contract?
2. **Determinism:** are guaranteed outputs identical across runs?
3. **Speedup:** do measurements on realistic workloads show parallelism actually helps?

Never swap `stream()` for `parallelStream()` as an optimization just because the pipeline looks concise.

## 37. Test Each Stage Before Testing the Full Pipeline

Our case study produces small **testable units**:

~~~java
// Placed inside OrderPipelineExample to access nested types.
static void testParse() {
    RawOrderRow raw = new RawOrderRow(
        7, " O-7 ", " 2500 ", " approved "
    );

    Result<ParsedOrder, OrderError> result = parseRawOrder(raw);

    boolean correct = result.fold(
        order -> order.lineNumber() == 7
            && order.id().equals("O-7")
            && order.cents() == 2500L
            && order.status() == Status.APPROVED,
        error -> false
    );

    assert correct;
}
~~~

Another test focuses solely on validation:

~~~java
static void testEligibility() {
    ParsedOrder pending = new ParsedOrder(
        9, "O-9", 500L, Status.PENDING
    );

    Result<ApprovedOrder, OrderError> result =
        verifyInvoiceEligibility(pending);

    assert result.fold(
        approved -> false,
        error -> error.code() == ErrorCode.ORDER_NOT_APPROVED
            && error.lineNumber() == 9
    );
}
~~~

We do not need CSV files, databases, or HTTP mocks to test `parseRawOrder` and `verifyInvoiceEligibility`.

> **Test execution note:** Examples using Java `assert` only check conditions when `-ea` is enabled. In real projects, JUnit assertions are clearer for CI; examples use `assert` to keep focus on the logic.

## 38. Test Error Branches and Ordering Too

A correct pipeline must not only produce valid outputs. It must also **preserve error positions and error codes**:

~~~java
// Placed inside OrderPipelineExample.
static void testAllRows() {
    List<RawOrderRow> rows = List.of(
        new RawOrderRow(1, "A", "100", "APPROVED"),
        new RawOrderRow(2, "B", "xyz", "APPROVED"),
        new RawOrderRow(3, "C", "200", "PENDING"),
        new RawOrderRow(4, "D", "-1", "APPROVED")
    );

    List<Result<InvoiceLine, OrderError>> actual =
        processAll(rows);

    assert actual.size() == 4; // Failed rows are not dropped.

    assert actual.get(0).fold(
        invoice -> invoice.orderId().equals("A"),
        error -> false
    );

    assert actual.get(1).fold(
        invoice -> false,
        error -> error.lineNumber() == 2
            && error.code() == ErrorCode.INVALID_CENTS
    );

    assert actual.get(2).fold(
        invoice -> false,
        error -> error.code() == ErrorCode.ORDER_NOT_APPROVED
    );

    assert actual.get(3).fold(
        invoice -> false,
        error -> error.code() == ErrorCode.NON_POSITIVE_AMOUNT
    );
}
~~~

This test catches two defect classes:

- **Value bugs:** parse or validation returns the wrong error code.
- **Pipeline structure bugs:** a `filter` drops rows or reorders elements, breaking alignment with input.

**Suggestion:** on critical systems, write dedicated example tests for every error category, then add property-based or model-based tests with randomized inputs.

## 39. Property-Based Testing for Pure Transformations

Stages with clear signatures make stating properties straightforward:

~~~text
For all valid raw rows:
  parse(raw) = Ok(parsed) => parsed.id is non-blank.

For all parsed orders:
  validate(parsed) = Ok(approved)
    => approved.cents > 0.

For all approved orders:
  toInvoiceLine(approved).lineNumber
    == approved.lineNumber.
~~~

Simple illustration:

~~~java
// Placed inside OrderPipelineExample.
static void verifyProjectionLaw(ApprovedOrder approved) {
    InvoiceLine invoice = toInvoiceLine(approved);

    assert invoice.lineNumber() == approved.lineNumber();
    assert invoice.orderId().equals(approved.id());
    assert invoice.cents() == approved.cents();
}
~~~

With a generator of valid `ApprovedOrder` instances, hundreds of cases can be verified without spinning up the full workflow.

**Domain caveat:** in the illustrative snippet, Java `record ApprovedOrder` lacks constructor validation, so a test generator could build an `ApprovedOrder` with negative cents. The **field-preservation** property still holds, whereas “every `ApprovedOrder` has positive cents” only holds when constructed via `verifyInvoiceEligibility` or when the constructor enforces the invariant. Distinguish **invariants implied by type names** from **invariants enforced by compiler/constructors**.

### Verifying equivalence laws before and after refactoring

On small datasets with an independent oracle, compare:

\[
\operatorname{behaviorBefore}(rows)
=\operatorname{behaviorAfter}(rows)
\]

across all meaningful observations. If the old version **was already broken** (e.g., swallowing errors), document the behavioral change as a **bug fix**, rather than mislabeling it a pure “semantics-preserving refactor”.

## 40. Measuring Clarity and Performance After Splitting a Pipeline

Extracting functions does not inherently allocate extra collections or loops; runtime cost can stay close to the original, and the JVM may inline small methods depending on context. Still, never claim every wrapper is **free**.

| Criterion | Evaluation question |
|---|---|
| **Signature clarity** | Are input/output and failure paths clear at each stage? |
| **Responsibility focus** | Does each stage have one primary reason to change? |
| **Call-jump depth** | How many files/helpers must be opened to understand routine tasks? |
| **Debuggability** | Can breakpoints be set or stages unit-tested independently? |
| **Allocation** | Are unnecessary `Result`, record, or intermediate lists allocated? |
| **Pass count** | Were multiple terminal operations accidentally run over large sources? |
| **Laziness** | Did materialization occur upstream of short-circuiting operations? |
| **Ordering** | Are encounter order and desired error order preserved? |
| **Effects** | Did DB, log, HTTP, or counter invocation counts change? |
| **Testability** | Can stages run without I/O using immutable data? |

When performance matters, measure on representative inputs and two workloads:

1. **Mostly valid rows:** parsing, validation, output construction.
2. **Mostly invalid rows:** `Err` creation and report aggregation.

Observe throughput, allocation rate, live heap, and CPU time. Use proper benchmarks (such as JMH) instead of a single `System.nanoTime()` run. **Never sacrifice required error reasons just to save a few allocations** if the contract demands error reporting.

## 41. Refactoring a Long Pipeline in Small Incremental Steps

To avoid breaking behavior in one giant edit:

1. **Step 1:** Document the existing contract.
2. **Step 2:** Identify stage order and intermediate types.
3. **Step 3:** Extract one lambda into a named function.
4. **Step 4:** Write unit tests for that function and for the whole pipeline.
5. **Step 5:** Repeat for the next stage.
6. **Step 6:** Clarify dropped data and failure branches.
7. **Step 7:** Move I/O and side effects to boundaries if architectural changes are permitted.
8. **Step 8:** Verify equivalence, ordering, and performance.

### Step 1: Capture current input–output behavior

Keep a set of baseline examples:

~~~text
Valid input -> right output.
Missing data input -> specified behavior.
Malformed input -> expected error code.
Ineligible input -> dropped or error reported?
Empty input -> what result list?
Huge input -> what time/memory limits?
~~~

If the old implementation swallowed errors, **explicitly mark that as a bug to fix**, rather than forcing the new version to reproduce the bug.

### Step 2: Sketch the type diagram

~~~text
RawRow
  -> Result<Parsed,E>
  -> Result<Validated,E>
  -> Result<Output,E>
~~~

If stages use different error types `E`, **design an explicit error mapping** (e.g., lifting `ParseError` and `RuleError` into a shared `PipelineError`). Never use `Object` or casts to force distinct error types together.

### Steps 3–5: Extract and verify incrementally

Extract `parseRawOrder` first, run parse and pipeline tests; extract `verifyInvoiceEligibility` next and re-run; finally extract `toInvoiceLine`. If any step breaks something, the investigation scope stays tiny and easy to trace.

### Steps 6–8: Treat architectural decisions honestly, not as formatting

Replacing an error-swallowing `filter` with `Result` **is a contract change**, not mere style cleanup. Moving I/O or changing retries can alter side-effect counts. Verify and document these as intentional behavioral changes.

## 42. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
|---|---|---|
| 30-line lambda with nested `if`/`catch` | Hard to identify responsibilities or set breakpoints | Split stages by business semantics |
| Helpers named `step1`, `transform2` | Adds methods without adding meaning | Name invariants or rules |
| `Map<String,Object>` between every step | Runtime casts and runtime errors | Typed `record`s / ADTs |
| Returning `null` for all errors | Hides failure causes | `Result<T,E>` with error codes |
| `filter` dropping malformed rows | Loses failure positions and reasons | Preserve `Err` until reporting step |
| `map` with `Result`-returning mapper nesting layers | Awkward composition | `flatMap` on `Result` |
| `flatMap` for mapper returning plain `B` | Type contract mismatch | `map` |
| `peek` for mandatory audits | Callbacks may not run reliably | Orchestrate I/O separately |
| `toList()` after every single stage | Extra memory and traversal passes | Materialize only when needed |
| Reusing a `Stream` after a terminal | `IllegalStateException` or API misuse | Create fresh stream from source |
| Swapping `sorted` and `limit` | Changes selected subset/ordering | Preserve ordering laws |
| Shared mutable `ArrayList` in parallel `forEach` | Data races, dropped items | Contract-compliant `collect`/`toList` |
| Type name makes a promise without checking invariants | “Approved” objects can be invalid | Enforce invariants in factory/constructor |
| Reading clock/config in “pure” helpers | Hard-to-reproduce varying outputs | Pass snapshots as parameters |
| Complex generic wrapper around a simple addition | Harder to read than original code | Keep simple operations direct |
| Comparing only happy-path outputs after refactoring | Misses error and ordering regressions | Test failure paths and provenance |

## 43. Practice Exercises

**Exercise 1 — Reading signatures.** Given `parse: Raw -> Result<Parsed,E>`, `check: Parsed -> Result<Valid,E>`, and `project: Valid -> Output`, write the result type after composing each step.

**Exercise 2 — Signs of an unreadable pipeline.** List at least four signs a pipeline needs splitting and explain how each impedes debugging.

**Exercise 3 — `map` or `flatMap`?** `Optional<User>` has `User::profile` returning `Optional<Profile>`. What types do `map` and `flatMap` produce respectively?

**Exercise 4 — Wrong `map` usage.** Given `Result<Parsed,E>` and `validate: Parsed -> Result<Approved,E>`, what type does `map(validate)` produce? Why does `flatMap` fit better?

**Exercise 5 — Naming functions.** Choose meaningful names for three steps: normalizing customer codes, checking invoice eligibility, and building invoice lines.

**Exercise 6 — Data boundaries.** Why should `ParsedOrder` be distinct from `RawOrderRow`? Why might `ApprovedOrder` need to be distinct from `ParsedOrder`?

**Exercise 7 — Invariants.** A record named `PositiveAmount(long cents)` has no validation. Is the type name alone enough to guarantee positive cents? How do you fix it?

**Exercise 8 — Errors filtered away.** An import pipeline uses `filter(row -> parse(row).isPresent())`. When requirements demand reporting every bad row, what is wrong? Design an appropriate output.

**Exercise 9 — Preserving provenance.** When line 47 fails amount parsing, how do you preserve `lineNumber` through to the final report?

**Exercise 10 — Breakpoints.** In the case study, where should you place a breakpoint to see why order `O-12` was not invoiced?

**Exercise 11 — Intermediate snapshots.** When is inserting `toList()` between two stages helpful? Name two costs or semantic changes it can introduce.

**Exercise 12 — Single-use Streams.** Why is calling `count()` then `map(...).toList()` on the same `Stream` wrong? Give two valid ways to run multiple terminals.

**Exercise 13 — Ordering.** On `[9,4,7,1,3]`, evaluate `sorted().limit(2)` and `limit(2).sorted()`. Why do they differ?

**Exercise 14 — Ordering and parallelism.** With an ordered `List`, does `parallelStream().map(pureFn).toList()` guarantee result ordering? What about callback execution order?

**Exercise 15 — Unifying errors.** The parse stage returns `ParseError` while validation returns `BusinessError`. How do you compose them without casting both to `Object`?

**Exercise 16 — Checked exceptions.** Why does `Stream.map(Files::readString)` fail to match `Function<Path,String>`? Propose an alternative design.

**Exercise 17 — Classifying `filter`.** How do filtering out-of-stock products and dropping malformed CSV lines differ in information requirements?

**Exercise 18 — Error testing.** Write four test cases for `processAll`: success, bad amount, unapproved, and blank ID. Which fields must be asserted?

**Exercise 19 — Properties.** Write at least three properties for `parseRawOrder`/`toInvoiceLine`, specifying the input domain generators must cover.

**Exercise 20 — Functional core.** A pipeline reads DB, computes discounts, writes a file, and sends emails. Which steps belong in pure functions and which belong in the shell?

**Exercise 21 — Logging.** Why should `peek` never be used for mandatory notifications or unlosable audits?

**Exercise 22 — Performance.** Compare splitting into three functions invoked inside **one Stream** against adding two intermediate `toList()` calls. What differences should be measured?

**Exercise 23 — Refactor or bug fix?** The old version swallowed `INVALID_CENTS`; the new version returns `Err`. Is this purely a behavior-preserving refactor?

**Exercise 24 — Design judgment.** A short, readable pipeline over 20 elements consists only of pure `filter`, pure `map`, and `toList`. Does it need to be split across multiple helper classes? Explain.

### Reference Answers

1. `parse` gives `Result<Parsed,E>`; `flatMap(check)` gives `Result<Valid,E>`; `map(project)` gives `Result<Output,E>`.
2. Long lambdas hinder breakpoints; dynamic types need casts; `filter` drops errors; hidden I/O resists testing; deeply nested `map`/`flatMap` obscure type layers.
3. `map` gives `Optional<Optional<Profile>>`; `flatMap` gives `Optional<Profile>`.
4. `Result<Result<Approved,E>,E>`, whereas `flatMap` chains the success path and preserves `Err`.
5. E.g., `normalizeCustomerCode`, `verifyInvoiceEligibility`, `toInvoiceLine`.
6. `ParsedOrder` guarantees numeric and status formats are parsed; `ApprovedOrder` signifies eligibility rules passed, avoiding re-parsing strings or re-checking status flags everywhere.
7. No. Add a compact constructor checking `cents > 0` or a factory returning `Result<PositiveAmount,Error>` on invalid input.
8. `filter` deletes the row and reason. Return `List<Result<Parsed,E>>` or a report retaining successes and provenance-tagged failures.
9. Include `lineNumber` in `RawRow`, intermediate records, and `Error` payloads; never strip it during mapping.
10. Set conditional breakpoints by ID in `parseRawOrder`/`verifyInvoiceEligibility`, and inspect any `Err` returned from `processRow`.
11. Helpful for inspecting or reusing a snapshot. Trade-offs include RAM allocation, extra traversal, and potential shifts in execution timing or loss of short-circuiting.
12. Streams are single-use. Create a fresh stream from a stable collection or use a `Supplier<Stream<T>>` producing a fresh stream each time; manage resources for I/O sources.
13. `[1,3]` and `[4,9]`; `limit` before vs. after sorting selects different subsets.
14. `toList()` preserves encounter order when the source stream is ordered; mapper execution timing and order are not guaranteed.
15. Define a `PipelineError` with `ParseError`/`BusinessError` variants or use `mapError` to lift both into one named shared error type.
16. `Function.apply` does not declare checked `IOException`. Read files in the shell and pass contents to the core, or use an adapter returning `Result` or a checked functional interface.
17. Filtering out-of-stock items satisfies the business query. Malformed CSV lines usually need line numbers and causes reported rather than silent deletion.
18. Assert `Ok(InvoiceLine)` or exact `Err(code,lineNumber)`, output size matching input size, and preserved correspondence.
19. E.g., `parse Ok => non-blank id`; `parse Ok => cents equals parsed integer per policy`; `toInvoiceLine` preserves ID, cents, and lineNumber. Generators must deliberately produce both valid and invalid inputs.
20. DB reads, file writes, and email sending belong in the shell; discount math and decisions on immutable snapshots belong in the core; the shell owns transaction/retry policies.
21. `peek` is lazy and intermediate and may skip elements or short-circuit; mandatory effects need contracted orchestration.
22. Splitting helpers adds no extra traversal passes. Two `toList()` materializations increase heap, shift evaluation time, and may forfeit short-circuiting; benchmark on realistic inputs.
23. Not purely. It is an **intentional change in failure behavior**; document it and verify callers adapt properly.
24. Not necessarily. When a pipeline is already short, clear, and testable, extracting extra helpers can add indirection rather than clarity.

## 44. Checklist Before Completing a Pipeline Split

1. **Problem statement:** Are the pipeline name and business goal documented?
2. **Type diagram:** Are `A -> B -> C` and boundary error types clear?
3. **Stage names:** Do names state responsibilities rather than `step1`/`process2`?
4. **Contracts:** Which stages establish invariants, and which only reshape representations?
5. **Map/flatMap:** Does the mapper return a plain value or an `Optional`/`Result`/`Stream` context?
6. **Dropped data:** Does any `filter`/`flatMap(Stream.empty())` discard reportable information?
7. **Errors:** Are syntax, business, and infrastructure errors distinctly labeled?
8. **Provenance:** Are source lines, request IDs, or debug IDs preserved across stages?
9. **Immutability:** Do records/collections hold mutable aliases that could mutate inputs unexpectedly?
10. **Side effects:** Do I/O, logging, clock, randomness, or mutation hide inside “pure” stages?
11. **Breakpoints:** Can start/end states of each stage be inspected without casting `Object`?
12. **Unit tests:** Does each stage have success, boundary, and error tests?
13. **End-to-end tests:** Does the output list preserve row count, ordering, and error codes?
14. **Stream order:** Were `sorted`, `filter`, `distinct`, `limit`, or `findFirst` reordered safely?
15. **Laziness:** Did added terminals/materialization alter timing or callback invocation counts?
16. **Single-use Streams:** Is any stream reused after a terminal operation?
17. **Parallelism:** Is there shared mutable state or false assumptions about callback order?
18. **Performance:** Were pass counts, allocations, and memory measured for large workloads?
19. **Abstraction level:** Do new helpers lower cognitive load or just increase file-jumping?
20. **Contract changes:** Were previously swallowed errors that are now preserved marked as bug fixes?

## 45. Summary

**A readable pipeline is not measured by the count of `map` calls or lambda lines.** It is measured by whether readers can tell **what each stage accepts, what transformation it promises, how it can fail, and what type it returns**. Splitting long pipelines into named functions with clear input–output types exposes boundaries previously hidden inside one expression: parsing, validation, decision-making, and output projection.

In Java, combining `record`/domain types with `Function`, `Stream`, `Optional`, and `Result.flatMap` yields code that is **both concise and semantically rich**. Nevertheless, **data ordering, laziness, failure behavior, and side effects** must be preserved when refactoring; named helpers do not automatically make code pure or thread-safe. When debugging, rely on **signatures, breakpoints, intermediate variables, and per-stage tests** before materializing whole pipelines. The ultimate goal is **a transformation flow that can be reasoned about and verified**, not more abstraction layers for their own sake.
