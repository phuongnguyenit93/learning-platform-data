# Preserving Error Information, Data Context, and Failure Locations

In a data-processing pipeline, errors can surface far away from where they originate: a record on line 418 of an import file has an invalid `quantity` field, and then passes through several `map`, `filter`, `flatMap`, or asynchronous steps. If the program leaves behind only a `null`, `Optional.empty()`, an “Invalid input” message, or a stack trace from an improperly wrapped exception, operators must guess **which data was corrupt, at which step, and why**.

Preserving error information does not mean logging every value at every stage. A good design retains **just enough context for diagnosis**, without losing the root cause, distorting outcome semantics, or accidentally logging sensitive data. Especially in functional programming, we express computations as chains of small transformations; therefore, we must design an **error-context propagation path** as deliberately as the happy path.

This lesson belongs to the **Debugging and Readability** chapter of the **FUNCTIONAL_PROGRAMMING** module, whose overarching goals cover pure functions, immutable data, higher-order functions, composition, recursion, lazy evaluation, Functor/Monad, and side-effect boundaries in software design. We use **Java 17** for concrete illustrations while connecting universal concepts such as `Result/Either`, `Validation`, *provenance*, *correlation IDs*, and *functional core – imperative shell*.

**After this lesson**, you will be able to: distinguish valid absence from errors; record error codes, sources, positions, and field paths; propagate errors through `map`/`flatMap` without discarding info; choose fail-fast or error accumulation; preserve `cause`/stack traces at I/O boundaries; debug lazy or parallel Streams; build a complete Java 17 import example retaining failure locations; and write tests proving errors retain sufficient context.

> **Core takeaway:** A useful error answers **“what failed?”, “at which step?”, “on which record/field?”, “what category of cause?”**. You do not need to dump whole payloads, secrets, or personal data into exceptions to answer those four questions.

## 1. Why Do Errors “Lose Their Location” in a Pipeline?

Suppose an application reads multiple rows of data and computes a total:

~~~text
Import file
  |
  +-- line 101: O-01,2,12000
  +-- line 102: O-02,abc,12000   <-- error in quantity
  +-- line 103: O-03,1,9000
  |
  v
parse -> validate -> calculate -> group -> persist
                                           |
                                           v
                                    "Invalid number"
~~~

If the error message is merely `Invalid number`, we do not know whether the fault was on line 102, in the quantity column, or in a different calculation. Users may have to re-run the entire import, while engineers sift through logs to piece together clues.

A minimal counter-example:

~~~java
import java.util.List;

List<String> quantities = List.of("2", "abc", "1");

int sum = quantities.stream()
        .mapToInt(Integer::parseInt)
        .sum();

// Throws NumberFormatException for "abc" at the terminal operation.
// The standalone message does not name the source file or line.
~~~

The exception carries a stack trace, yet a stack trace shows **Java execution path**—it cannot know “line 102 of the source file” unless we put that information into the program.

Those are two distinct coordinate systems:

| Coordinate | Example | Used to |
| --- | --- | --- |
| **Code location** | `OrderParser.parseQuantity(OrderParser.java:48)` | Pinpoint where the program threw/propagated the error |
| **Data location** | `upload-17 / line 102 / quantity` | Pinpoint the offending input data |
| **Processing step** | `parse.quantity` or `validate.price` | Identify the failing rule/operation |
| **Execution context** | `requestId` / `traceId` | Correlate logs or services within one request |

A design may need one or several coordinate systems. Never assume a *stack trace* replaces *data provenance*.

## 2. Error Context Must Travel with Data from the Start

Once a line is read, attach origin metadata before transforming it:

~~~java
record SourceLine(
        String sourceAlias,
        long lineNumber,
        String text
) {}
~~~

~~~java
SourceLine line = new SourceLine(
        "import-2026-12-07",
        102L,
        "O-02,abc,12000"
);
~~~

`SourceLine` retains **source and line number** to carry through the pipeline. `sourceAlias` can be a system-assigned upload ID, avoiding exposing file paths containing usernames or tokens.

If you read only `String text` and map to another type without keeping the line number, origin info is lost before errors happen. Attempting to recover “which line was that?” at the end of the pipeline is unreliable, especially after filtering, joining, sorting, or parallel execution.

In Java, you can assign stable locations while you still hold the source list:

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<String> rows = List.of(
        "O-01,2,12000",
        "O-02,abc,12000",
        "O-03,1,9000"
);

List<SourceLine> indexed = IntStream
        .range(0, rows.size())
        .mapToObj(i -> new SourceLine(
                "upload-17",
                i + 1L, // 1-based; adjust for headers if needed.
                rows.get(i)
        ))
        .toList();
~~~

If the file has a header line, define the first data row as line 2. What matters is **explicitly defining position**, rather than inventing a new “error line” after `filter` shifts element indices.

## 3. Absence, Bad Data, and Infrastructure Failures Do Not Mean the Same Thing

A readable API must distinguish at least three scenarios:

1. **Valid absence:** looking up an optional nickname yields no value; absence is a normal state.
2. **Invalid data:** quantity is `"abc"`; data was provided, yet violates the contract.
3. **System failure:** file read fails, database times out, or service connection is refused.

Common modeling patterns:

| Scenario | Appropriate representation | What not to do |
| --- | --- | --- |
| Result may not exist normally | `Optional<T>` / `Option<T>` | Use exceptions merely to signal absence |
| Input has errors needing detailed reporting | `Result<T,E>` / `Either<E,T>` | Turn every error into `Optional.empty()` |
| Multiple independent fields fail together | `Validation<List<E>,T>` | Keep only the last error when all should be reported |
| I/O error with stack/cause | Exception with cause or typed infrastructure error | Drop cause when wrapping or overwrite messages |
| System cannot continue | Exception/appropriate error boundary | Swallow errors and pretend success |

Information-losing counter-example:

~~~java
import java.util.Optional;

static Optional<Integer> parseQuantityBad(String raw) {
    try {
        return Optional.of(Integer.parseInt(raw));
    } catch (NumberFormatException ignored) {
        return Optional.empty();
    }
}
~~~

For a *mandatory* field, `empty` fails to say whether the field was missing, malformed, overflowed `int`, which record failed, or whether the caller intentionally skipped it. If the API exists specifically to test “can this parse?”, `Optional` may be fine, yet it is **insufficient** for a data import pipeline needing error feedback.

## 4. Preserve “What – Where – Why – When” Using Typed Data

An application error model might include:

~~~java
enum ErrorCode {
    MISSING_FIELD,
    INVALID_INTEGER,
    OUT_OF_RANGE,
    AMOUNT_OVERFLOW
}

record FailureLocation(
        String sourceAlias,
        long lineNumber,
        String recordId,
        String stage,
        String field
) {}

record ValidationIssue(
        ErrorCode code,
        FailureLocation location,
        String safeMessage
) {}
~~~

That structure enables displaying an error like:

~~~text
code   = INVALID_INTEGER
source = upload-17
line   = 102
record = O-02
stage  = parse.quantity
field  = quantity
detail = "Quantity must be an integer"
~~~

Key guidelines:

- **Error code** is far more stable than classifying by message text.
- **Stage** is a semantic step label: `parse.quantity`, `validate.order`, `calculate.total`.
- **Field path** points to a meaningful field: `items[3].quantity`, `billing.address.zip`.
- **Data location** should be a stable source coordinate: line number, record ID, JSON Pointer, event offset, etc.
- **Safe message** contains only display-permitted text; never concatenate raw inputs blindly.
- **Stack trace/cause** (if present) should be kept separately for technical troubleshooting.

Not every error needs every field populated. A whole-request timeout may not point to a specific field; a CSV parse error has line and column; a database error needs operation and trace. Use `Optional<String>` or dedicated error variants instead of forcing placeholder strings like `"unknown"` everywhere.

## 5. Defining “Location” by Data Source Kind

| Data source | Useful location identifier | Notes |
| --- | --- | --- |
| CSV/TSV | File alias, line, column, field name | Quoted CSV can contain newlines; use a compliant parser |
| JSON | JSON Pointer such as `/orders/2/quantity` | Arrays use indices from the original payload |
| Form | Form ID, field name | Repeatable fields require indices |
| Batch records | Batch ID, record ID, original index | Post-`filter` index is no longer original index |
| Event stream | Topic, partition, offset | Offsets do not replace correlation/request IDs |
| Compiler/DSL | Source file alias, line, column, span | May need start/end character offsets |
| HTTP API | Request ID, route, operation | Never put tokens/cookies in messages |
| Job workflow | Job ID, step, attempt | Retries change timing, not record identity |

**Location info must be captured before losing original structure.** For instance, a JSON parser can supply JSON Pointers, yet once values are extracted into a flat list, recovering original paths becomes difficult.

## 6. Classifying Business Errors, Validation Errors, and Infrastructure Failures

A clear error model avoids making “everything a `RuntimeException`”.

~~~text
Error
  |
  +-- Input / Parse
  |     +-- Missing field
  |     +-- Invalid format
  |     '-- Out of range
  |
  +-- Domain / Business
  |     +-- Quantity rejected
  |     +-- Policy conflict
  |     '-- Order expired
  |
  '-- Infrastructure
        +-- Database unavailable
        +-- File read failed
        '-- Network timeout
~~~

Two errors can occur on the exact same `quantity` field yet demand different handling:

- `"abc"` cannot parse as a number: **input format** error.
- `-3` parses as a number yet breaks sales rules: **business domain** error.
- Database fails to return catalog limits: **infrastructure** failure.

Clarifying failure categories helps callers pick the right response: ask the user to fix input, return a policy rejection, or retry safely on transient outages.

Do not assume all infrastructure errors are retryable. Permission denied or schema mismatches will not disappear on retry.

## 7. `Result`/`Either`: Typed Success or Failure Outcomes

Java 17 has no built-in standard `Result<T,E>` in its core library. We can model it cleanly with `sealed interface` and `record`:

~~~java
import java.util.Objects;

sealed interface Result<T, E>
        permits Ok, Err {}

record Ok<T, E>(T value)
        implements Result<T, E> {
    Ok {
        Objects.requireNonNull(value);
    }
}

record Err<T, E>(E error)
        implements Result<T, E> {
    Err {
        Objects.requireNonNull(error);
    }
}
~~~

Meaning:

\[
\operatorname{Result}(T,E)
= \operatorname{Ok}(T)\;|\;\operatorname{Err}(E).
\]

It is a **sum type** with two disjoint cases. Failures remain **structured values**, rather than becoming `null` or hiding in logs.

Example:

~~~java
static Result<Integer, String> positiveQuantity(int n) {
    if (n <= 0) {
        return new Err<>("quantity must be positive");
    }
    return new Ok<>(n);
}
~~~

This illustrates the type shape, not a final error design: replacing `String` with a `ValidationIssue` carrying error codes and context is much better.

### Do not equate `Result` with “zero exceptions anywhere”

`Result` models **expected business failures**. The system can still encounter `OutOfMemoryError`, `NullPointerException` bugs, or framework errors handled at other boundaries. Never automatically `catch (Throwable)` and wrap everything in `Err`: that masks severe JVM errors.

## 8. `map` and `flatMap` Must Preserve Error Context

On `Result<T,E>`, `map` transforms the **success branch** while leaving errors intact; `flatMap` sequences failable computations.

~~~java
import java.util.function.Function;

static <T, U, E> Result<U, E> map(
        Result<T, E> source,
        Function<? super T, ? extends U> f
) {
    if (source instanceof Err<?, ?> error) {
        @SuppressWarnings("unchecked")
        E e = (E) error.error();
        return new Err<>(e);
    }

    if (source instanceof Ok<?, ?> ok) {
        @SuppressWarnings("unchecked")
        T value = (T) ok.value();
        return new Ok<>(f.apply(value));
    }

    throw new IllegalStateException("Unsupported branch");
}

static <T, U, E> Result<U, E> flatMap(
        Result<T, E> source,
        Function<? super T, Result<U, E>> f
) {
    if (source instanceof Err<?, ?> error) {
        @SuppressWarnings("unchecked")
        E e = (E) error.error();
        return new Err<>(e);
    }

    if (source instanceof Ok<?, ?> ok) {
        @SuppressWarnings("unchecked")
        T value = (T) ok.value();
        return f.apply(value);
    }

    throw new IllegalStateException("Unsupported branch");
}
~~~

This verbose implementation illustrates sum types and Java 17 pattern matching. In a real codebase, place these methods on the `Result` interface and avoid casts via visitor/`fold` or a well-tested library implementation. More important than syntax is that **`Err` passes through without losing its payload**.

~~~text
Result<Order, Issue>
    |
    +-- Ok(order)  ---> map(f) ---> Ok(f(order))
    |
    '-- Err(issue) ---> map(f) ---> Err(issue)
                                         ^
                                preserves code, path, stage
~~~

When `flatMap` invokes the next step and it fails, return that step's new contextual error; never overwrite it with `Err("Processing failed")` stripping field and origin info.

**Necessary precondition:** callbacks passed to `map`/`flatMap` must not throw unexpected exceptions. If a callback can throw checked exceptions, build an adapter catching at the right boundary and converting to typed errors; do not assume `Result` catches arbitrary throws.

## 9. Build Contextual Errors Where Location Is Known Best

A pure function accepting context as a value:

~~~java
record RecordContext(
        String sourceAlias,
        long line,
        String recordId
) {}

record Issue(
        String code,
        RecordContext record,
        String field,
        String stage
) {}

static Result<Integer, Issue> parseQuantity(
        String raw,
        RecordContext context
) {
    try {
        int quantity = Integer.parseInt(raw.trim());

        if (quantity <= 0) {
            return new Err<>(new Issue(
                    "NON_POSITIVE",
                    context,
                    "quantity",
                    "validate.quantity"
            ));
        }

        return new Ok<>(quantity);
    } catch (NumberFormatException bad) {
        return new Err<>(new Issue(
                "INVALID_INTEGER",
                context,
                "quantity",
                "parse.quantity"
        ));
    }
}
~~~

The function returns `Err` carrying **original context**. Here the parser exception message is omitted from `Issue` to avoid copying untrusted input strings into user responses; for technical auditing, sanitized facts or internal causes may be recorded per logging policy.

For `null`, this example throws `NullPointerException` at `raw.trim()`. If sources can contain nulls, define an explicit representation for missing input (`MISSING_FIELD`) and check null before trimming. A parser **tasked with untrusted input** should cover expected invalid domain states too.

### Where should context be attached?

- **At the source adapter**: source alias, original offset, original line.
- **At the parser**: token/field/format and syntactic position.
- **At domain validation**: violated rule and related field path.
- **At the application boundary**: request/trace ID and operation.
- **At the infrastructure boundary**: cause, retryability, external dependency, without exposing internals to clients.

Do not force one component to know context from every layer. Each layer can **augment context safely**, as long as original provenance is not arbitrarily overwritten.

## 10. Standalone Java 17 Example: Preserving Source, Line, Field, and Failing Step

Let us build a **simple comma-separated** import pipeline with three columns: `orderId,quantity,unitCents`. The goal is showing how to retain context **even when a record fails in the middle of a list**. This is **not an RFC 4180 CSV parser**: it does not support quoted commas, escapes, or embedded newlines. Real CSV needs a compliant parser/library supplying tokenizer positions.

Save as `OrderFailureDemo.java` and run with Java 17:

~~~java
import java.util.List;
import java.util.Objects;

public class OrderFailureDemo {

    enum ErrorCode {
        WRONG_COLUMN_COUNT,
        MISSING_ORDER_ID,
        INVALID_QUANTITY,
        NON_POSITIVE_QUANTITY,
        INVALID_UNIT_PRICE,
        NEGATIVE_UNIT_PRICE,
        AMOUNT_OVERFLOW
    }

    record SourceLine(
            String sourceAlias,
            long lineNumber,
            String text
    ) {
        SourceLine {
            Objects.requireNonNull(sourceAlias, "sourceAlias");
            Objects.requireNonNull(text, "text");
            if (sourceAlias.isBlank() || lineNumber < 1) {
                throw new IllegalArgumentException(
                        "Source location must be valid"
                );
            }
        }
    }

    record FailureLocation(
            String sourceAlias,
            long lineNumber,
            String recordId,
            String stage,
            String field
    ) {}

    record Problem(
            ErrorCode code,
            FailureLocation location,
            String safeMessage
    ) {}

    record Order(
            String orderId,
            int quantity,
            long unitCents,
            long totalCents
    ) {}

    sealed interface Outcome<T>
            permits Success, Failure {}

    record Success<T>(T value)
            implements Outcome<T> {}

    record Failure<T>(Problem problem)
            implements Outcome<T> {}

    // Single helper building structured errors with source location.
    static <T> Failure<T> fail(
            SourceLine source,
            String recordId,
            String stage,
            String field,
            ErrorCode code,
            String safeMessage
    ) {
        FailureLocation location = new FailureLocation(
                source.sourceAlias(),
                source.lineNumber(),
                recordId,
                stage,
                field
        );
        return new Failure<>(
                new Problem(code, location, safeMessage)
        );
    }

    // Pure function on immutable SourceLine with explicit domain and errors.
    static Outcome<Order> parseLine(SourceLine source) {
        String[] columns = source.text().split(",", -1);

        if (columns.length != 3) {
            return fail(
                    source, "not-parsed",
                    "parse.columns", "row",
                    ErrorCode.WRONG_COLUMN_COUNT,
                    "Exactly 3 columns required"
            );
        }

        String orderId = columns[0].trim();

        if (orderId.isBlank()) {
            return fail(
                    source, "not-parsed",
                    "validate.orderId", "orderId",
                    ErrorCode.MISSING_ORDER_ID,
                    "Order ID must not be blank"
            );
        }

        int quantity;

        try {
            quantity = Integer.parseInt(columns[1].trim());
        } catch (NumberFormatException invalid) {
            // Intentionally do not copy raw input into message.
            return fail(
                    source, orderId,
                    "parse.quantity", "quantity",
                    ErrorCode.INVALID_QUANTITY,
                    "Quantity must be an integer"
            );
        }

        if (quantity <= 0) {
            return fail(
                    source, orderId,
                    "validate.quantity", "quantity",
                    ErrorCode.NON_POSITIVE_QUANTITY,
                    "Quantity must be greater than 0"
            );
        }

        long unitCents;

        try {
            unitCents = Long.parseLong(columns[2].trim());
        } catch (NumberFormatException invalid) {
            return fail(
                    source, orderId,
                    "parse.unitCents", "unitCents",
                    ErrorCode.INVALID_UNIT_PRICE,
                    "Unit price must be an integer"
            );
        }

        if (unitCents < 0) {
            return fail(
                    source, orderId,
                    "validate.unitCents", "unitCents",
                    ErrorCode.NEGATIVE_UNIT_PRICE,
                    "Unit price must not be negative"
            );
        }

        long total;

        try {
            total = Math.multiplyExact(
                    unitCents, (long) quantity
            );
        } catch (ArithmeticException overflow) {
            return fail(
                    source, orderId,
                    "calculate.total", "totalCents",
                    ErrorCode.AMOUNT_OVERFLOW,
                    "Total amount exceeds long range"
            );
        }

        return new Success<>(
                new Order(
                        orderId,
                        quantity,
                        unitCents,
                        total
                )
        );
    }

    static List<Outcome<Order>> process(
            List<SourceLine> lines
    ) {
        return lines.stream()
                .map(OrderFailureDemo::parseLine)
                .toList();
    }

    public static void main(String[] args) {
        List<SourceLine> lines = List.of(
                new SourceLine(
                        "upload-17", 101L, "O-01,2,12000"
                ),
                new SourceLine(
                        "upload-17", 102L, "O-02,abc,12000"
                ),
                new SourceLine(
                        "upload-17", 103L, "O-03,-1,1000"
                ),
                new SourceLine(
                        "upload-17", 104L,
                        "O-04,999999999,9223372036854775807"
                ),
                new SourceLine(
                        "upload-17", 105L, "O-05,1,2500"
                )
        );

        List<Outcome<Order>> outcomes = process(lines);

        for (Outcome<Order> outcome : outcomes) {
            if (outcome instanceof Success<?> success) {
                System.out.println("OK: " + success.value());
            } else if (outcome instanceof Failure<?> failure) {
                Problem p = failure.problem();
                FailureLocation at = p.location();

                System.out.printf(
                        "ERROR: code=%s source=%s line=%d "
                                + "id=%s stage=%s field=%s%n",
                        p.code(),
                        at.sourceAlias(),
                        at.lineNumber(),
                        at.recordId(),
                        at.stage(),
                        at.field()
                );
            }
        }
    }
}
~~~

Expected semantic output:

~~~text
OK: Order[orderId=O-01, quantity=2, unitCents=12000, totalCents=24000]
ERROR: code=INVALID_QUANTITY source=upload-17 line=102 id=O-02 stage=parse.quantity field=quantity
ERROR: code=NON_POSITIVE_QUANTITY source=upload-17 line=103 id=O-03 stage=validate.quantity field=quantity
ERROR: code=AMOUNT_OVERFLOW source=upload-17 line=104 id=O-04 stage=calculate.total field=totalCents
OK: Order[orderId=O-05, quantity=1, unitCents=2500, totalCents=2500]
~~~

### What was preserved?

- **Input origin:** `sourceAlias` and `lineNumber` are not lost across `stream().map(...)`.
- **Record identity:** identifies which order failed whenever order ID parsed successfully.
- **Failure stage:** distinguishes parse, validate, and total calculation.
- **Field name:** callers never guess which column failed.
- **Error code:** API/CLI/UI branch on enum values rather than string-matching messages.
- **Safe output:** never prints raw row strings or exceptions containing user text.
- **Parse purity:** identical `SourceLine` yields identical `Outcome`, reading no clock, RNG, or database.
- **Error isolation:** one bad row does not discard results for other rows in the batch.

The example uses `record` for data, `sealed interface` to prevent mixing `Success` and `Failure`, and `List.toList()` (Java 16+) to preserve source encounter order.

**Trade-off:** right now each row keeps **only its first error**. If one row has both invalid quantity and invalid price, the parser returns the quantity error before inspecting price. To report **multiple errors per record**, use the accumulation strategy in the next section.

## 11. Fail-Fast and Error Accumulation Serve Two Different Goals

### Fail-fast

In a pipeline whose steps **depend on prior results**, stopping on the first failure usually makes sense:

~~~text
parseId
   |
   v
loadOrder(id)  -> if id is invalid/order missing, stop
   |
   v
validateState(order)
   |
   v
calculateTotal(order)
~~~

`flatMap` on `Result` gives the standard behavior: if the preceding step is `Err`, skip calling the next step and **forward the error unchanged**. This *monadic* composition fits whenever subsequent steps cannot run without the previous step's value.

### Error accumulation

When checks are **independent**, users generally want all problems reported after a single submission:

~~~text
Registration input
  |
  +--> non-blank username -------+
  +--> valid email format -------+--> [username issue, email issue, age issue]
  '--> age >= 18 ----------------+
~~~

A Java 17 example:

~~~java
import java.util.ArrayList;
import java.util.List;

record RegistrationInput(
        String username,
        String email,
        int age
) {}

record FieldIssue(
        String field,
        String code
) {}

static List<FieldIssue> validate(
        RegistrationInput input
) {
    List<FieldIssue> issues = new ArrayList<>();

    if (input.username() == null
            || input.username().isBlank()) {
        issues.add(new FieldIssue(
                "username", "REQUIRED"
        ));
    }

    if (input.email() == null
            || !input.email().contains("@")) {
        // Illustrative rule check only;
        // not a full email validator.
        issues.add(new FieldIssue(
                "email", "INVALID_FORMAT"
        ));
    }

    if (input.age() < 18) {
        issues.add(new FieldIssue(
                "age", "BELOW_MINIMUM"
        ));
    }

    return List.copyOf(issues);
}
~~~

The function uses a **local** mutable list that **never escapes in mutable form**; allocating and mutating local memory **does not break observable purity**, because there are no external effects and the result is frozen before returning.

For an input with three mistakes, the caller receives all three `FieldIssue`s. With a `Validated<E,T>` or `Validation<List<E>,T>` type, combining independent checks can **accumulate errors applicatively**. By contrast, `flatMap` defaults to **stopping at the first `Err`** because later steps depend on prior outputs.

**Do not force dependent checks when preconditions failed.** For example, check “end date is after start date” only after both dates parsed validly. Error accumulation must still respect data dependencies.

## 12. Preserve Root Causes When Wrapping Exceptions

Technical failures need to preserve their **cause chain** and stack trace. For example, when `Files.readString` throws `IOException`:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.UncheckedIOException;

static String readDocument(
        Path file,
        String sourceAlias
) {
    try {
        return Files.readString(file);
    } catch (IOException cause) {
        throw new UncheckedIOException(
                "Failed reading source " + sourceAlias,
                cause
        );
    }
}
~~~

`UncheckedIOException(message, cause)` keeps `IOException` in `getCause()`, preserving the original call stack in technical logs. Writing only:

~~~java
// Wrong when root cause must be preserved:
//
// catch (IOException cause) {
//     throw new IllegalStateException(cause.getMessage());
// }
~~~

severs the link to the original exception and usually loses the original stack trace. Instead:

~~~java
// Preserve cause in a contextual exception:
throw new IllegalStateException(
        "Failed reading sourceAlias=" + sourceAlias,
        cause
);
~~~

Guidelines:

- **Catch at the right layer**: data parsers can map expected `NumberFormatException` into typed input errors; I/O boundaries should usually preserve `IOException` as cause.
- **Safe messages**: never put passwords, tokens, PII, or full private paths into public exceptions.
- **Never catch `Throwable` to swallow everything**: some `Error`s or severe VM failures are not recoverable business errors.
- **Do not log and rethrow at every layer**: creates duplicate noisy logs; propagate the cause up to the logging boundary.

### Stack trace and data location complement each other

`getCause()` explains execution flow and technical cause, yet does not necessarily give input row numbers. Conversely, `FailureLocation` gives the input row, yet does not replace stack traces when a database driver or I/O framework fails.

In an infrastructure exception, combine a safe message like `sourceAlias=upload-17 stage=read` with the original cause; for expected input errors, a typed issue does not even need to throw an exception.

## 13. Suppressed Exceptions and Resources That Must Close

Failures can happen both while **processing** and while **closing** a resource. Java's `try-with-resources` preserves an exception from `close()` as a **suppressed exception** on the primary error.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long countNonBlank(Path path) throws IOException {
    try (BufferedReader reader =
            Files.newBufferedReader(path)) {
        return reader.lines()
                .filter(line -> !line.isBlank())
                .count();
    }
}
~~~

If a read failure happens while the reader is open and closing also fails, Java uses suppressed exceptions to retain both failures instead of letting `close()` overwrite the initial error. When diagnosing exceptions, check `getSuppressed()` when secondary cleanup failures matter.

**Avoid putting `close()` in a manual `finally` where a close exception overwrites the primary exception** without preserving it. In workflows with resource-backed Streams, proper closing is just as important as keeping error info.

A `Stream` from `Files.lines` must be managed via `try-with-resources`. Lazy pipelines may only throw I/O/parse failures when the **terminal operation** begins, not when `map` is defined.

## 14. Streams Are Lazy: Exception Site Differs from Lambda Definition Site

A Stream pipeline's **intermediate operations** normally do not execute immediately:

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<Integer> pipeline = List.of(
        "12", "abc", "7"
).stream().map(Integer::parseInt);

// Pipeline is consumed only at the terminal operation:
int sum = pipeline.mapToInt(Integer::intValue).sum();
~~~

`NumberFormatException` surfaces **when `sum()` is called**, even though parsing was defined at `map`. The stack trace points to the `map` lambda and Stream machinery, yet source provenance still remains absent unless attached earlier.

When debugging:

1. Identify the **terminal operation** driving the pipeline.
2. Split into clearly named stages if the pipeline is too long.
3. Ensure sources carry original index/record IDs.
4. Convert expected failures into contextual `Result`s **at the stage where they arise**.
5. Log only at reporting boundaries, avoiding distorting pure pipelines.

### Why is `peek` not a primary verification mechanism?

`peek` aids observation/temporary debugging, yet never rely on it to **write audits, mutate state, or construct business error info**:

~~~java
List.of("1", "2", "3").stream()
        .peek(x -> System.out.println("seen=" + x))
        .count();
~~~

Some Stream optimizations skip traversing elements when the terminal result can be computed from source metadata; thus `peek` is not guaranteed to run as expected. Under parallel pipelines, callback order also need not follow encounter order.

`peek` supports temporary debugging—**it never replaces data provenance**.

## 15. Avoid Using `filter` to Make Errors Vanish

A pipeline like:

~~~java
// Anti-pattern: drops every Err, keeping only successes.
//
// Stream<Result<Order, Issue>> stream = ...;
// List<Order> orders = stream
//      .filter(result -> result instanceof Ok<?, ?>)
//      .map(...)
//      .toList();
~~~

can **silently discard invalid data** without telling users which rows were dropped. If implementing **partial batch acceptance**, retain error reports alongside valid outputs:

~~~text
BatchOutcome:
  accepted: [Order-1, Order-5]
  rejected: [Issue(line=102), Issue(line=103), ...]
  source:   upload-17
~~~

You can do this with a `collect` building both buckets, or process the materialized `List<Outcome<Order>>` from section 10. Never traverse a Stream once for successes and reuse **the same Stream instance** for failures: Java Streams are one-shot. If multiple views are needed, **materialize outcomes** into an immutable list and partition afterward.

A business filter like `filter(order -> order.active())` represents data selection, and **must not hide parse errors** when users need to know which records were rejected.

## 16. Preserve Original Indices During Parallel Execution or Reordering

Under `parallelStream()`, callback **execution order** is unguaranteed. Incrementing a counter inside a callback assigns line numbers based on thread scheduling:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.List;

AtomicInteger counter = new AtomicInteger();

List<String> raw = List.of("a", "b", "c");

// Wrong if you want each element's original line number:
// raw.parallelStream()
//     .map(s -> new SourceLine(
//         "source", counter.incrementAndGet(), s))
//     .toList();
~~~

`AtomicInteger` ensures atomic increments, yet **cannot guarantee which number pairs with which element**. Assign positions before splitting work:

~~~java
import java.util.stream.IntStream;

List<SourceLine> withOrigin = IntStream
        .range(0, raw.size())
        .mapToObj(i -> new SourceLine(
                "source",
                i + 1L,
                raw.get(i)
        ))
        .toList();

List<Outcome<Order>> outcomes = withOrigin
        .parallelStream()
        .map(OrderFailureDemo::parseLine)
        .toList();
~~~

Even when callbacks run across workers, each `SourceLine` carries the **original data line number**. For ordered sources, `toList()` preserves result encounter order per contract **without forcing `parseLine` to run sequentially in time**.

Note that `parseLine` is pure and mutates no shared state. Pushing errors into a shared global `ArrayList` via `forEach` invites races and corrupt results. Return **values** from tasks and aggregate using lawful operations.

## 17. Field Paths in Nested Structures

With JSON payloads or orders containing multiple line items, a bare field name `quantity` may be insufficient. Useful errors point to **which item's field failed**:

~~~text
source: order-import-55
record: O-100
path:   /items/3/quantity
code:   NON_POSITIVE_QUANTITY
~~~

A structured path type avoids ad-hoc string concatenation:

~~~java
import java.util.List;

sealed interface PathPart
        permits Property, Index {}

record Property(String name) implements PathPart {}

record Index(int position) implements PathPart {}

record DataPath(List<PathPart> parts) {
    DataPath {
        parts = List.copyOf(parts);
    }

    DataPath append(PathPart part) {
        var next = new java.util.ArrayList<>(parts);
        next.add(part);
        return new DataPath(next);
    }
}
~~~

A parser can build `Property("items"), Index(3), Property("quantity")`. Outer layers can prepend record locations without overwriting inner paths.

**Do not confuse RFC JSON Pointer with naive slash concatenation.** Standard JSON Pointer output requires escaping `~` as `~0` and `/` as `~1` inside tokens. Use a tested formatter instead of unescaped concatenation. Also note `Index(3)` is a **0-based** array index, unlike 1-based CSV line numbers; document the convention explicitly.

## 18. Enrich Context Without Overwriting Failure Origin

When an `Err` travels from parser to service to API handler, outer layers add knowledge such as `jobId` or `traceId`. Replacing the whole error with `"Import failed"` destroys the origin info needed to fix the data.

Two common design options:

~~~java
record FailureOrigin(
        String sourceAlias,
        long line,
        String field,
        String stage
) {}

record FailureReport(
        String errorCode,
        FailureOrigin origin,
        String jobId,
        String traceId
) {}
~~~

Or retain a **trail of frames** for traversed steps:

~~~java
import java.util.List;

record ErrorFrame(String component, String operation) {}

record ErrorTrail(
        String code,
        FailureOrigin origin,
        List<ErrorFrame> frames
) {
    ErrorTrail {
        frames = List.copyOf(frames);
    }

    ErrorTrail withFrame(ErrorFrame frame) {
        var next = new java.util.ArrayList<>(frames);
        next.add(frame);
        return new ErrorTrail(code, origin, next);
    }
}
~~~

~~~text
Origin: upload-17 / line 102 / quantity / parse.quantity
Frames:
  [0] import-worker / read-record
  [1] order-service / validate-batch
  [2] api-handler / respond
~~~

Stick to one consistent convention: frames ordered **inner-to-outer** or vice versa, never mixed across layers. `withFrame` returns a new value instead of mutating the old `ErrorTrail`; `origin` stays intact.

With `Either`/`Result`, `mapError` or `mapLeft` can transform errors, yet must never turn:

~~~text
Err(INVALID_QUANTITY, line=102, field=quantity)
   |
   v
Err("Data processing failed")    <-- original info lost
~~~

If errors must become a generic HTTP message, do that translation at the **public response boundary** alongside a stable error code and correlation ID; technical records retain full provenance per policy.

## 19. Async: A Failing Future Differs from a Future Returning a `Failure`

A `CompletableFuture<Outcome<Order>>` has **two result layers**:

1. The Future completes normally, carrying a `Failure<Order>` due to bad input data.
2. The Future completes exceptionally due to execution error, I/O failure, cancellation, or bug.

~~~java
import java.util.concurrent.CompletableFuture;

OrderFailureDemo.SourceLine source =
        new OrderFailureDemo.SourceLine(
                "upload-17", 102L, "O-02,abc,12000"
        );

CompletableFuture<
        OrderFailureDemo.Outcome<OrderFailureDemo.Order>
> task = CompletableFuture.supplyAsync(
        () -> OrderFailureDemo.parseLine(source)
);

var outcome = task.join();

// On this input, join() returns a value-level Failure.
// It does not throw CompletionException merely for parse errors.
~~~

If the Future's callback **throws an exception**, `join()` throws `CompletionException` wrapping the cause:

~~~java
import java.util.concurrent.CompletionException;

try {
    task.join();
} catch (CompletionException wrapper) {
    Throwable cause = wrapper.getCause();

    // Preserve cause alongside traceId at the boundary.
    // Never turn infrastructure failures into a valid Order.
}
~~~

`CompletableFuture.get()` has a different contract from `join()`: it throws `ExecutionException` and `InterruptedException`. Inside `exceptionally` or `handle`, never blindly replace all failures with `null` or a default result; any fallback requires an explicit policy.

When tasks switch threads, never assume `ThreadLocal<RequestContext>` transfers automatically to the executor. Capture required **immutable context** in the input or use the tracing framework's context propagation contract.

## 20. Trace ID, Batch ID, and Record Location Are Three Distinct Concepts

An error report may carry:

~~~text
traceId  = trace-abc
jobId    = import-2026-12-07-01
source   = upload-17
line     = 102
recordId = O-02
field    = quantity
code     = INVALID_QUANTITY
~~~

- **Trace ID** links calls spanning multiple services.
- **Job/batch ID** identifies a specific import run.
- **Source/line/path/record ID** identifies the exact failing data item.

A trace ID does not identify a CSV line; a line number does not identify which import run occurred. Retain the dimensions needed for investigation, subject to authorization and privacy policies for every field.

A `spanId` points to an operation in distributed tracing; to trace down to a data field, the application must **attach safe metadata** to events or error reports. Never assume tracing automatically captures full payloads.

## 21. Structured Logging Without Leaking Data

Keeping context does not mean logging entire inputs. A single row might contain emails, account numbers, tokens, or private data.

**Avoid:**

~~~text
ERROR invalid row: <raw record containing all personal fields>
~~~

**Log permitted structured fields instead:**

~~~text
level=INFO
errorCode=INVALID_QUANTITY
sourceAlias=upload-17
lineNumber=102
stage=parse.quantity
field=quantity
traceId=trace-abc
~~~

Rules to follow:

1. Use an **allowlist of loggable fields**, never calling `toString()` on raw input objects.
2. Never log passwords, tokens, cookies, private keys, or authorization headers.
3. Record IDs themselves can be PII; use internal IDs/aliases and proper access controls.
4. Escape control characters and newlines in user-controlled strings to prevent **log injection**.
5. Separate **internal logs** from **public responses**. Never return stack traces, SQL queries, or internal paths to clients.
6. Apply **sampling, retention, and log-access policies**; never let routine input errors generate unbounded log volume.
7. Hashing sensitive values is insufficient when the domain is small and brute-forceable; use proper tokenization or keyed hashes.

For expected input errors, `INFO` level or a metric counter may suffice; there is no need to log `ERROR` with stack traces at every layer. For infrastructure failures, log causes at the proper operational boundary.

## 22. Mapping Errors to API Responses

An API can return error codes and safe locations to callers authorized to view the source:

~~~json
{
  "code": "INVALID_QUANTITY",
  "message": "Quantity must be an integer",
  "source": "upload-17",
  "line": 102,
  "field": "quantity",
  "traceId": "trace-abc"
}
~~~

This is an **illustrative JSON shape**, not a mandatory standard for all APIs. `source`, `recordId`, and `field` should pass authorization checks before exposure.

Common HTTP status conventions:

| Failure | Common mapping |
| --- | --- |
| Body fails syntax parsing | 400 |
| Structurally valid data violates rules | 422 or 400 depending on API contract |
| Version/state conflict | 409 |
| Resource not found | 404 when permitted by authorization policy |
| Downstream service temporarily unavailable | 503, consider `Retry-After` |
| Unexpected programming error | 500 with safe generic message |

Never use HTTP status codes as a substitute for domain error codes. `422` does not say which field failed, and translated messages can change; **stable error codes** are how clients should branch behavior.

## 23. Traces as Values vs. Log Side Effects in Pipelines

A temporary debugging habit:

~~~java
lines.stream()
        .peek(System.out::println)
        .map(OrderFailureDemo::parseLine)
        .toList();
~~~

This easily prints entire lines holding sensitive info. Furthermore, `peek` is lazy, can be skipped by optimizer rules on certain terminals, and executes without ordering guarantees in parallel streams.

A safer approach returns **structured diagnostic data**:

~~~java
import java.util.List;

record Diagnostic<T>(
        T value,
        List<String> completedStages
) {
    Diagnostic {
        completedStages = List.copyOf(completedStages);
    }
}
~~~

Even so, do not attach `completedStages` to **every production object** unless genuinely needed; long trails consume RAM and bloat APIs. For most workflows, an `Outcome` carrying `errorCode + origin + stage` suffices for orchestrator logging.

In FP, a helper `tap(x -> logger.info(...))` may **leave the returned value unchanged**, yet logging remains a side effect. Never label a pipeline pure merely because its primary return value is unchanged.

## 24. Choosing Error Mechanisms by Boundary

| Mechanism | Best fit | Limitation to remember |
| --- | --- | --- |
| `Optional<T>` | Absence is normal | Cannot represent failure causes |
| `Result<T,E>` / `Either<E,T>` | Business logic with expected failure branches | Must carry codes and full context |
| Accumulating `Validation<E,T>` | Forms/batches with independent checks | Cannot run dependent checks when preconditions fail |
| Exception with cause | I/O, framework, technical stack errors | Never drop cause or leak internals |
| Error trail | Multi-step traceability | Do not overwrite origin; bound trail length |
| Structured logging | Operational observability | Privacy, sampling, access control, retention |
| Correlation ID | Multi-service / multi-task linking | Does not replace source line/path |
| Batch report | Partial batch acceptance | Keep both accepted and rejected items |

An application can use `Result` in the domain core, exceptions with causes in adapters, and a JSON error contract at the HTTP boundary. There is no contradiction; each layer owns a distinct class of information.

## 25. Testing Error Code and Location Preservation

For `OrderFailureDemo`, tests must verify **Failure contents**, not merely that a `Failure` was returned:

~~~java
var source = new OrderFailureDemo.SourceLine(
        "upload-17", 102L, "O-02,abc,12000"
);

var result = OrderFailureDemo.parseLine(source);

if (!(result instanceof OrderFailureDemo.Failure<?> failure)) {
    throw new AssertionError("Expected Failure");
}

var problem = failure.problem();

assert problem.code()
        == OrderFailureDemo.ErrorCode.INVALID_QUANTITY;
assert problem.location().lineNumber() == 102L;
assert problem.location().sourceAlias().equals("upload-17");
assert problem.location().recordId().equals("O-02");
assert problem.location().stage().equals("parse.quantity");
assert problem.location().field().equals("quantity");
~~~

Use JUnit in real projects or pass `-ea` when running Java `assert`. A test checking only `result instanceof Failure` would pass a regression that reset `lineNumber` to 0 or dropped `stage`.

The test matrix should include:

1. Wrong column count → `WRONG_COLUMN_COUNT`, field `row`.
2. Blank ID → `MISSING_ORDER_ID`, stage `validate.orderId`.
3. Unparseable quantity → `INVALID_QUANTITY`, stage `parse.quantity`.
4. Quantity ≤ 0 → `NON_POSITIVE_QUANTITY`.
5. Unparseable vs. negative unit price → two distinct error codes.
6. Total overflow → `AMOUNT_OVERFLOW`, stage `calculate.total`.
7. Two failing rows → each retains its own `lineNumber`.
8. Filtered/sorted rows → original indices remain unaltered.
9. File read error → `getCause()` preserves `IOException`.
10. Log/API reports → contain no raw row text or tokens.

## 26. Property-Based Testing for Error Context

Generators can produce arbitrary valid `SourceLine` inputs and verify invariants:

- Whenever parse returns Failure, `location.sourceAlias == source.sourceAlias`.
- Whenever parse returns Failure, `location.lineNumber == source.lineNumber`.
- When sources are numbered before `parallelStream()`, each failure still points to the **original line**, independent of thread scheduling.
- For `map(f, Err(issue))`, the error stays unchanged and callback `f` is never called.
- `ErrorTrail.withFrame(frame)` preserves `origin` and `code`.
- Reordering items in a batch does not alter the original position stored on each item.

Property-based testing exercises many samples, **without proving an infinite domain exhaustively**. Explicit boundary tests remain essential for `Long.MAX_VALUE`, quantity 0, strings with control characters, and missing columns.

## 27. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “A stack trace gives the data line number.” | Stack traces show code locations; data lines/paths must be carried explicitly. |
| “`Optional.empty` represents all failures.” | Valid absence differs from malformed input or I/O failure. |
| “Turning an exception into a message string is enough.” | Can lose cause, stage, and context. |
| “Attaching line numbers after `filter` works fine.” | Indices have shifted and no longer match source origin. |
| “`AtomicInteger` numbers lines accurately in parallel.” | Atomicity does not guarantee which item gets which number. |
| “`peek` always runs in encounter order.” | Laziness, short-circuiting, optimizations, and parallelism alter execution. |
| “Dropping every `Err` handles errors.” | Loses rejection reports users need. |
| “`flatMap` should replace any `Err` with a generic error.” | Destroys the original error payload. |
| “`Result` catches every thrown exception automatically.” | Callbacks can still throw unexpected exceptions. |
| “Accumulating all errors is always better.” | Dependent steps cannot run when preconditions fail. |
| “A Future returning `Failure` means exceptional completion.” | `Failure` can be a normal value completion. |
| “Trace ID replaces source line.” | Distributed tracing and data provenance serve different roles. |
| “Logging raw records makes debugging fastest.” | Risks leaking PII, tokens, and log injection. |
| “APIs should return raw internal exceptions.” | Public error contracts must stay safe. |
| “All infrastructure errors can be retried.” | Retryability depends on error kind and contract. |

## 28. Checklist for Building Debuggable Pipelines

1. **Attach source alias and original position** before transforming data.
2. **Separate** missing values, invalid input, domain errors, and infrastructure failures.
3. **Define typed error codes, fields, and stages**, not generic message strings.
4. **Thread `Result`/`Validation` through pipelines** so expected failures are never swallowed.
5. **Preserve `Err` across `map`/`flatMap`**, adding outer frames without erasing origin.
6. **Choose fail-fast or accumulation** based on check independence.
7. **Preserve cause/stack traces** for I/O errors via cause-taking constructors.
8. **Manage resources** with `try-with-resources` and inspect suppressed exceptions.
9. **Never rely on `peek`/`forEach` to save errors** in lazy or parallel Streams.
10. **Distinguish Future `Failure` values from exceptional completions** when async.
11. **Propagate correlation IDs per policy**, not blindly via `ThreadLocal`.
12. **Log by allowlist, avoiding payloads and secrets**, returning only authorized details to clients.
13. **Test error payloads**: code, source, record, field, stage, and cause where applicable.
14. **Add regression tests** for real incidents using minimized inputs retaining provenance.
15. **Evaluate diagnosability**: can someone pinpoint the exact record/field from the error report without guessing?

## 29. Applied Exercises

**Exercise 1 — Two kinds of location.** A stack trace points to `OrderParser.java:44`, yet users need to know the failure was on line 418 of the file. Explain both coordinate systems and how to retain both.

**Exercise 2 — `Optional` vs. `Result`.** Looking up an optional nickname vs. parsing a mandatory quantity. When should empty `Optional` be used? When are `ErrorCode` and `FailureLocation` needed?

**Exercise 3 — Typed errors.** Define an `Issue` record for `INVALID_QUANTITY` with source, line, field, stage, and `safeMessage`. Why should codes not merely be translated message strings?

**Exercise 4 — Provenance.** Given `["2","abc","1"]`, attach `SourceLine` carrying line numbers before calling `map(Integer::parseInt)`.

**Exercise 5 — Parsing numbers.** Write `parseQuantity(raw, context)` returning distinct codes for parse failure and non-positive integers.

**Exercise 6 — Functor law.** Describe `map(f, Err(issue))`. Why must `f` not run and `Err` remain intact?

**Exercise 7 — Fail-fast.** Why should you avoid querying the database to load an order when the order ID syntax itself is invalid?

**Exercise 8 — Accumulation.** A form has blank username, invalid email, and `age=15`. Write validation returning all three `FieldIssue`s.

**Exercise 9 — I/O cause.** Wrap an `IOException` during file reading so callers can still inspect `getCause()`.

**Exercise 10 — Suppressed.** When both reading and closing a resource fail, where does Java's `try-with-resources` place the close error?

**Exercise 11 — Streams.** Why should `peek` never be used for mandatory auditing? Propose returning `Outcome` and logging at the boundary.

**Exercise 12 — Parallelism.** Explain why `AtomicInteger` inside a parallel `map` does not capture original line numbers. Write index attachment using `IntStream.range` before going parallel.

**Exercise 13 — Partial batches.** From `List<Outcome<Order>>`, build a report holding accepted and rejected rows without dropping bad data.

**Exercise 14 — Nested paths.** An error occurs at `items[3].quantity`: design a path using `Property`/`Index`, explaining the 0-based convention.

**Exercise 15 — Futures.** When a Future completes normally with `Failure`, does `join()` throw `CompletionException`? Which cases become exceptional completions?

**Exercise 16 — Tracing.** Why do `traceId`, `jobId`, and source line complement one another? How do you protect details from unauthorized clients?

**Exercise 17 — Privacy.** A row contains an email and a token. Design a structured log sufficient to diagnose a quantity error without exposing the raw row.

**Exercise 18 — Testing.** Write a test for `OrderFailureDemo.parseLine` proving error code, source, line, stage, and field are preserved.

**Exercise 19 — Code review.** A PR has `catch(Exception e) { return Optional.empty(); }` in a parser. State the consequences and propose `Result`.

**Exercise 20 — Architecture.** Design a pipeline processing thousands of rows, parallelizing pure parsing while reporting all errors and persisting via transactions; what belongs in core vs. shell?

### Reference Solutions

1. Stack trace gives code location; data provenance gives source/line/field.
2. `Optional` fits valid absence; `Result` fits invalid input needing codes and context.
3. Codes stay machine-stable; messages are for presentation only.
4. Use `SourceLine` with original line numbers, never assigning indices after `filter`.
5. `INVALID_INTEGER` differs from `NON_POSITIVE` by error category.
6. `map` transforms only `Ok`; `Err` passes through unchanged.
7. Fail-fast because loading depends on a syntactically valid ID.
8. Collect all three independent checks into an immutable `List`.
9. Use `UncheckedIOException(message,cause)` or another cause-preserving constructor.
10. The close failure is attached to the primary exception's `getSuppressed()`.
11. `peek` has no audit contract; return `Failure` and log at the coordinator.
12. Assign indices via `IntStream.range(0,size)` before splitting work.
13. Materialize outcomes and partition, preserving both buckets.
14. `Property("items"),Index(3),Property("quantity")`; JSON Pointer formatting must escape tokens.
15. No; only exceptional completion causes `join` to throw the wrapper.
16. Trace tracks request, job tracks batch, line tracks record; enforce authorization checks.
17. Log code, `sourceAlias`, line, field, stage, and `traceId` via allowlist—no raw rows or tokens.
18. Assert every error field, not just `instanceof Failure`.
19. Broad catch swallows infrastructure/code bugs alongside input errors; use typed errors at appropriate boundaries.
20. Core handles pure parsing/validation without I/O; shell reads sources, schedules tasks, aggregates reports, runs transactions, and logs.

---

**Remember:** When building functional pipelines, failures easily lose **origin, data position, or failing step** if reduced to `null`, `Optional.empty()`, generic messages, or end-of-pipeline logs. Attach **origin** before transforming, use `Result`/`Either` or `Validation` fitting the semantics, preserve `Err` across composition, and **preserve cause** when wrapping infrastructure exceptions. Lazy Streams, parallelism, and Futures require distinguishing **execution order** from **source position**. Error reports must be detailed enough to fix data without blindly exposing payloads or secrets; keep structured error logic in the pure core and handle logging, API responses, and persistence in controlled orchestrators.
