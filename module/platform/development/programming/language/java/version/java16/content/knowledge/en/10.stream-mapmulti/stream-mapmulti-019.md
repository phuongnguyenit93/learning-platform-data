# Handling null, Exceptions, and Emitted Data Contracts

`Stream.mapMulti` lets a mapper emit zero, one, or many output elements for each source element. When designing a mapper, clearly define how null data is handled, which errors fail the pipeline, and what conditions emitted values must satisfy.

`mapMulti` does not automatically filter nulls, does not automatically turn exceptions into error elements, and does not guarantee transactional emission for a group of results. The mapper must implement the application's data policy accurately and emit results synchronously through the Consumer within the current invocation.

## 1. Null in Source Elements

Reference Streams can contain null elements if the source permits them. Therefore, the mapper may receive null in the source element parameter.

For example, `Arrays.asList` allows nulls:

```java
import java.util.Arrays;
import java.util.List;

List<String> names = Arrays.asList("An", null, "Binh");
```

Before calling methods on a source element, decide the null policy. There are three common options:

- Skip the null element if it means missing data and business rules allow skipping it.
- Reject the data with an exception if null violates the input contract.
- Convert null into an explicit domain representation if business logic needs to retain the missing-data state.

Avoid accidentally invoking a method on a null reference and letting a `NullPointerException` surface in an unclear location.

## 2. Explicitly Skipping Null Source Elements

If null is treated as an element without data and can be skipped, check before processing:

```java
import java.util.Arrays;
import java.util.List;

List<String> names = Arrays.asList("An", null, "Binh");

List<String> normalized = names.stream()
    .<String>mapMulti((name, emit) -> {
        if (name == null) {
            return;
        }

        String value = name.trim();

        if (!value.isEmpty()) {
            emit.accept(value);
        }
    })
    .toList();
```

The mapper emits no results for null elements or empty strings. Valid names are normalized and emitted synchronously.

Inside a block-lambda mapper, `return;` ends only the current mapper invocation. It does not terminate the entire Stream and does not stop processing subsequent source elements.

If the goal is merely skipping null and transforming one value into one value, `filter` and `map` can express it more simply:

```java
List<String> normalized = names.stream()
    .filter(name -> name != null)
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .toList();
```

Use `mapMulti` when, in addition to skipping elements, a single source element can also emit multiple values.

## 3. Rejecting Null with Fail-Fast

If null violates the input contract, report an error right at the processing boundary:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

List<String> names = Arrays.asList("An", null, "Binh");

List<String> normalized = names.stream()
    .<String>mapMulti((name, emit) -> {
        Objects.requireNonNull(name, "name must not be null");
        emit.accept(name.trim());
    })
    .toList();
```

`Objects.requireNonNull` returns the reference if non-null and throws `NullPointerException` if null. Using a clear message helps identify the offending data field.

Factories such as `List.of` reject null right when creating the source. For sources coming from APIs, files, or external data that may contain null, checking at the ingestion boundary catches violations early.

Fail-fast fits when continuing to process missing data could produce wrong results or mask data errors. If you need a more specific business error, you can throw an application-specific unchecked exception.

## 4. Emitting null Differs from Emitting Nothing

With a reference Stream, `emit.accept(null)` is an emission of an element whose value is null. It is not equivalent to not calling `emit.accept`.

```java
import java.util.List;
import java.util.stream.Stream;

List<String> values = Stream.of("A", "B")
    .<String>mapMulti((value, emit) -> {
        emit.accept(value);
        emit.accept(null);
    })
    .toList();
```

Each source element emits two elements: the original value and a null reference. The result of `Stream.toList()` can contain null.

This can cause failures in subsequent steps if they do not accept null. For example:

- `value.length()` throws `NullPointerException` when `value` is null.
- `findFirst()` throws `NullPointerException` if the selected element is null because `Optional` cannot represent a null value.
- `List.of(...)` and `Collectors.toUnmodifiableList()` do not accept null elements.

If the meaning of null is "no result", do not call the Consumer. If null represents a business state that must be preserved, consider an explicit result type such as a status-bearing record or `Optional` rather than emitting an ambiguous null.


## 5. Using Optional to Represent Potentially Absent Results

`Optional` clearly expresses that a transformation may not produce a value. The mapper can emit an element when the Optional has a value and emit nothing when it is empty:

```java
import java.util.List;
import java.util.Optional;

List<String> inputs = List.of("  Java  ", "", " Stream ");

List<String> normalized = inputs.stream()
    .<String>mapMulti((input, emit) -> {
        Optional<String> result = Optional.of(input.trim())
            .filter(value -> !value.isEmpty());
        result.ifPresent(emit);
    })
    .toList();
```

In the example, `Optional.filter` yields `Optional.empty()` for empty strings and keeps the value for valid strings. `ifPresent(emit)` invokes the Consumer synchronously when a value is present.

If a method returns a null `Optional` reference itself, that violates the method's contract; validate with `Objects.requireNonNull` rather than calling `ifPresent` on a null reference.

For a relationship where one input yields at most one output, `flatMap` with Optional may express it more naturally:

Assume `MyNormalizer.normalize(String)` returns a non-null `Optional<String>`:

```java
List<String> normalized = inputs.stream()
    .map(MyNormalizer::normalize)
    .flatMap(Optional::stream)
    .toList();
```

`Optional.stream()` has been available since Java 9 and remains current API. Use the style that best fits the transformation shape and pipeline readability.

## 6. Null with Primitive Output and Unboxing

The `mapMultiToInt`, `mapMultiToLong`, and `mapMultiToDouble` variants emit primitive types via `IntConsumer`, `LongConsumer`, and `DoubleConsumer`. Primitives cannot hold null.

If the source consists of wrappers such as `Integer` or `Long`, passing null to a primitive Consumer triggers unboxing and causes `NullPointerException`.

Unsafe example:

```java
import java.util.Arrays;
import java.util.List;

List<Integer> values = Arrays.asList(10, null, 30);

int[] numbers = values.stream()
    .mapMultiToInt((value, emit) -> {
        emit.accept(value);
    })
    .toArray();
```

When the mapper receives the null element, Java cannot unbox it to `int` to call `accept(int)`.

Safe approach if null is allowed to be skipped:

Continuing with the `values` list declared in the example right above:

```java
int[] numbers = values.stream()
    .mapMultiToInt((value, emit) -> {
        if (value != null) {
            emit.accept(value);
        }
    })
    .toArray();
```

If null violates the contract, import `java.util.Objects` and use `Objects.requireNonNull(value, "...")` before unboxing to report the error right at validation.

Primitive Streams such as `IntStream`, `LongStream`, and `DoubleStream` do not contain null elements. Null can appear only in a reference source before converting to a primitive Stream or in another reference type in the pipeline.

## 7. Defining the Contract for Emitted Data

A mapper should have a clear contract for its output shape. For each source element, determine:

| Property | Question to answer |
|---|---|
| Cardinality | Can it emit 0, 1, or many elements? Is there a maximum bound? |
| Nullability | Is null allowed in the output? |
| Data type | Do all emitted values share the same type and meaning? |
| Value domain | Are there min/max bounds, formats, or units? |
| Ordering | Does emission order within a group matter? |
| Duplicates | Are duplicate values valid? |
| Errors | Is invalid data skipped, turned into an error value, or does it fail the pipeline? |

For example, an order line can emit one event per unit of item:

```java
import java.util.Objects;
import java.util.List;

record OrderLine(String sku, int quantity) {}

List<OrderLine> lines = List.of(
    new OrderLine("BOOK-01", 2),
    new OrderLine("PEN-02", 3)
);

List<String> unitIds = lines.stream()
    .<String>mapMulti((line, emit) -> {
        String sku = Objects.requireNonNull(line.sku(), "sku must not be null");

        if (line.quantity() < 0) {
            throw new IllegalArgumentException("quantity must be non-negative");
        }

        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }

        for (int index = 0; index < line.quantity(); index++) {
            emit.accept(sku + "#" + (index + 1));
        }
    })
    .toList();
```

Contract of the example:

- A negative quantity is invalid data and fails the pipeline.
- Zero quantity emits zero elements.
- A positive quantity emits that exact number of unit IDs.
- Each ID is emitted in ascending index order.
- SKU must not be null or blank under application data rules.

If SKU can be null, validate it before string concatenation. Never let `"null#1"` become valid data unintentionally.


## 8. Validating Data Before Emitting

When a single source element can produce multiple outputs, check the necessary conditions before calling the Consumer. This prevents emitting partial results only to discover later that the remaining data is invalid.

For example, each batch contains a list of numeric strings. The policy is that the entire batch must be valid before its numbers are emitted:

```java
import java.util.ArrayList;
import java.util.List;

record Batch(String id, List<String> tokens) {}

List<Batch> batches = List.of(
    new Batch("B-01", List.of("10", "20", "30")),
    new Batch("B-02", List.of("5", "invalid", "15"))
);

List<Integer> values = batches.stream()
    .<Integer>mapMulti((batch, emit) -> {
        List<Integer> parsed = new ArrayList<>();

        for (String token : batch.tokens()) {
            parsed.add(Integer.parseInt(token));
        }

        for (Integer value : parsed) {
            emit.accept(value);
        }
    })
    .toList();
```

`Integer.parseInt` throws `NumberFormatException` if a token is not a valid integer. For a faulty batch, the parsing loop fails before the mapper emits any value from that batch.

This approach creates a temporary list per batch. In return, it cleanly separates two phases: validating all data of one source element, then emitting results. Earlier batches may already have been processed; Streams do not provide transactional rollback for the entire pipeline.

If batches are very large, consider validating at the data ingestion boundary or using a separate result model to avoid holding an extra full temporary list in memory.

## 9. Unchecked Exceptions Propagate Out of the Mapper

The `mapMulti` mapper's functional interface declares no checked exceptions. Unchecked exceptions such as `IllegalArgumentException`, `NumberFormatException`, or `NullPointerException` can be thrown directly.

For example, if a token is invalid and a fail-fast policy is chosen:

```java
import java.util.List;

List<String> tokens = List.of("10", "20", "not-a-number", "40");

int[] numbers = tokens.stream()
    .mapMultiToInt((token, emit) -> {
        int value = Integer.parseInt(token);
        emit.accept(value);
    })
    .toArray();
```

`Integer.parseInt` throws `NumberFormatException` upon encountering a bad token. The terminal operation `toArray()` does not complete normally and the exception propagates to the caller of the terminal operation.

Because Streams are lazy, the mapper usually executes only when the terminal operation begins consuming the pipeline. Therefore, data errors can surface at `toArray()`, `sum()`, or another terminal operation rather than necessarily on the line creating the Stream.

Do not catch every `RuntimeException` and ignore it. Doing so can hide programming bugs such as unexpected nulls, invalid indices, or invariant violations.

## 10. Skipping Invalid Data When Business Rules Permit

There are input flows where one bad record should not fail the entire batch. When business policy permits skipping malformed records, catch the exact exception type in a narrow scope:

```java
import java.util.List;

List<String> tokens = List.of("10", "20", "not-a-number", "40");

int[] validNumbers = tokens.stream()
    .mapMultiToInt((token, emit) -> {
        int parsed;
        try {
            parsed = Integer.parseInt(token);
        } catch (NumberFormatException ignored) {
            // Policy of this example: skip non-integer tokens.
            return;
        }

        emit.accept(parsed);
    })
    .toArray();
```

The result is `[10, 20, 40]`. The exception is caught only for integer-parsing errors. Other errors still propagate out.

Do not use this skipping approach if invalid data must be reported to the sender or requires auditing. When both successes and failures need to be recorded, emit a result type that explicitly represents both states instead of silently dropping errors.

## 11. Retaining Error Information Using an Explicit Result Type

If the application needs to continue processing valid records while keeping details about failed records, represent the result with a dedicated data type:

```java
import java.util.List;
import java.util.Optional;
import java.util.OptionalInt;

record ParseResult(
    String input,
    OptionalInt value,
    Optional<String> error
) {}

List<String> tokens = List.of("10", "bad", "30");

List<ParseResult> results = tokens.stream()
    .mapMulti((token, emit) -> {
        ParseResult result;
        try {
            int value = Integer.parseInt(token);

            result = new ParseResult(
                token,
                OptionalInt.of(value),
                Optional.empty()
            );
        } catch (NumberFormatException exception) {
            result = new ParseResult(
                token,
                OptionalInt.empty(),
                Optional.of(exception.toString())
            );
        }

        emit.accept(result);
    })
    .toList();
```

Each token produces exactly one `ParseResult`. Valid results have `OptionalInt.of(value)`; error results have an empty value and error details. Do not use null to distinguish the two cases.

If a token may legitimately produce no result under business rules, the mapper can choose not to emit. However, when an error needs to be reported, keep the error inside the data or send it to a dedicated error-recording mechanism rather than conflating errors with skipping.

## 12. Checked Exceptions Must Be Converted Explicitly

The functional interfaces used by Streams such as `BiConsumer` declare no checked exceptions. Therefore, a mapper cannot directly throw a checked exception like `IOException` without handling it.

If a method called inside the mapper can throw a checked exception, you can catch and wrap it in an appropriate unchecked exception:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.List;

record RawRecord(String content) {}

List<RawRecord> records = List.of(
    new RawRecord("record-1"),
    new RawRecord("record-2")
);

List<ParsedRecord> parsed = records.stream()
    .<ParsedRecord>mapMulti((record, emit) -> {
        try {
            emit.accept(parseRecord(record));
        } catch (IOException exception) {
            throw new UncheckedIOException(
                "Cannot parse record: " + record.content(),
                exception
            );
        }
    })
    .toList();
```

In the example, `parseRecord` is an application method declared to throw `IOException`, and `ParsedRecord` is a defined result type. `UncheckedIOException` preserves the original exception as its cause so callers can inspect the root cause.

If the work actually involves reading files or making network calls, it is usually better to perform I/O in a separate layer with clear retry, timeout, and error-handling policies. Do not turn a Stream mapper into a coordinator for asynchronous I/O or complex side effects.


## 13. If the Mapper Emits Partially and Then Throws an Exception

`mapMulti` provides no transaction mechanism for `accept` calls. If a mapper emits one or more values and then throws an exception, the pipeline may already have forwarded those earlier values to downstream steps.

Example:

```java
import java.util.List;

List<String> values = List.of("first", "second");

List<String> result = values.stream()
    .<String>mapMulti((value, emit) -> {
        emit.accept(value);

        if (value.equals("second")) {
            throw new IllegalStateException("invalid second value");
        }

        emit.accept(value.toUpperCase());
    })
    .toList();
```

The terminal operation fails and does not return a normal result list. There is no rollback guarantee for downstream side effects that already occurred before the exception was thrown.

This is especially important if downstream includes `forEach` writing files, sending messages, or updating external systems. Partial side effects may already have happened before the error fails the pipeline.

If you need to ensure all values from a source element are valid before emitting, validate and prepare results in a local variable first, then call the Consumer. If atomicity is needed for an entire batch or workflow, use transactions or appropriate commit mechanisms at the business layer; Streams do not provide transactions themselves.

## 14. Do Not Swallow Exceptions Thrown by Downstream

The call `emit.accept(value)` passes the value into the rest of the pipeline. A downstream operation may throw an exception while processing that value.

Do not wrap the entire mapper in a broad catch block and ignore all errors:

Assume `stream`, `transform`, and related types are declared in the application class:

```java
stream.mapMulti((input, emit) -> {
    try {
        emit.accept(transform(input));
    } catch (RuntimeException ignored) {
        // Do not swallow all errors here.
    }
});
```

The catch block can accidentally catch exceptions thrown by downstream operations through the Consumer call. This hides errors at later stages and leaves the pipeline in an unpredictable state.

Place try/catch around only the operation that can fail and define a specific handling policy:

The following example also assumes `stream`, `parse`, `Result`, and `InvalidInputException` are already declared:

```java
stream.mapMulti((input, emit) -> {
    Result result;

    try {
        result = parse(input);
    } catch (InvalidInputException exception) {
        return;
    }

    emit.accept(result);
});
```

Here only input-parsing errors are handled. If downstream throws an exception while `emit.accept` runs, that error is not mistakenly caught by the catch block.

## 15. Exceptions in Parallel Streams

With a parallel Stream, multiple mapper invocations may be running when one mapper throws an exception. The terminal operation will not complete normally, but do not assume all running tasks are immediately cancelled or that no side effects occurred.

Do not rely on a fixed order to determine which mapper runs first, which exception appears first, or how many elements were processed. Those details can depend on how the pipeline is split and executed.

Therefore, a mapper running in parallel should:

- Validate data independently per element.
- Avoid updating shared mutable state.
- Not perform external side effects without appropriate idempotency or transaction mechanisms.
- Not swallow exceptions outside the defined business policy.
- Not rely on all elements being processed after an error occurs.

If you need to aggregate multiple errors from many records, you can turn each record into a success/failure result and collect them, then handle the error list in a separate step.

## 16. Contracts for Order, Cardinality, and Duplicates

Each `emit.accept` call emits one element in the exact order statements execute in the mapper. With an encounter-ordered source and an order-preserving pipeline, output elements are combined according to source order and emission order within each mapper.

However, mappers of a parallel Stream are not necessarily invoked in source order. If business order matters, rely on the pipeline's encounter order and order-preserving terminal operations, not on when mappers start or finish.

Beyond order, specify:

- Maximum emissions per source element.
- Whether duplicate values are permitted.
- Whether output values must be unique by key.
- Whether values share the same unit, value domain, and normalization rules.

`mapMulti` does not remove duplicate values automatically. If uniqueness is required, use `distinct()` when the output type's equality definition fits, or apply key-based uniqueness using a collector or domain logic.

## 17. Null and Exception Handling Checklist

Before finalizing a mapper, check:

1. **Can the source be null?** If so, decide whether to skip, reject, or convert to an explicit data state.
2. **Is null allowed in the output?** If not, validate before calling the Consumer.
3. **Can primitive outputs receive null wrappers?** Check for null before unboxing to int, long, or double.
4. **Can the mapper emit 0..n values?** Document the meaning of emitting zero elements and bound fan-out.
5. **Which exceptions can occur?** Distinguish expected data errors from programming bugs and system failures.
6. **What is the policy when an element is invalid?** Fail-fast, deliberate skipping, or emitting an explicit error result.
7. **Is it emitting before validation finishes?** If partial results per input must be avoided, prepare and validate locally before emitting.
8. **Are there downstream side effects?** Do not assume the pipeline rolls back when an exception occurs.
9. **Does it run in parallel?** Do not rely on error order or the number of mappers executed.
10. **Is exception catching too broad?** Catch only the error types the application can actually handle.

## 18. Common Mistakes

**Calling methods on source elements without checking for null.** The mapper can receive null if the source permits it. Define the null policy before processing.

**Thinking emitting nothing and emitting null are the same.** Not calling the Consumer yields zero output; calling `accept(null)` creates a null element in a reference Stream.

**Passing null wrappers into a primitive Consumer.** Unboxing null throws `NullPointerException`. Check before calling `IntConsumer`, `LongConsumer`, or `DoubleConsumer`.

**Catching every RuntimeException and ignoring it.** This can mask programming bugs and downstream exceptions. Catch only data errors that have a specific handling policy.

**Letting checked exceptions escape directly from the mapper.** Functional interfaces do not declare checked exceptions. Handle or wrap them in an appropriate unchecked exception such as `UncheckedIOException`.

**Emitting results and only then validating the rest of the data.** The mapper may already have sent partial output before hitting an error. If the whole group must be validated, prepare results locally before emitting.

**Assuming exceptions roll back the pipeline.** Streams do not provide transactions. Side effects that happened before the error are not automatically undone.

**Silently dropping bad records when business logic needs auditing.** Emit a result type representing success/failure or record errors through a suitable mechanism.

**Assuming parallel Streams process errors in source order.** Mappers can run concurrently; do not rely on exception order or the count of processed elements.

## 19. Key Takeaways

- Explicitly define null policies on both input and output.
- Emitting no result differs from emitting a null element.
- Check nullable wrappers before unboxing into primitive Consumers.
- Use `Optional` or an explicit result type when potentially absent data must be represented.
- Mappers can throw unchecked exceptions; errors typically surface when the terminal operation executes the pipeline.
- Checked exceptions must be handled or converted into unchecked exceptions preserving the cause.
- Catch only specific exceptions the application can handle; avoid swallowing downstream exceptions.
- `mapMulti` provides neither rollback nor transactions for emitted values.
- If a whole group must be validated before emitting, prepare results locally and only then call the Consumer.
- Clearly define cardinality, nullability, value domain, ordering, and duplicate rules for the output.
- With parallel Streams, do not rely on mapper order or exception order.

A reliable `mapMulti` mapper has clear null and exception policies, validates data before emitting when needed, and obeys contracts for output count, type, order, and value domain. That makes pipelines easier to test, avoids unintended nulls, and handles errors according to business rules.
