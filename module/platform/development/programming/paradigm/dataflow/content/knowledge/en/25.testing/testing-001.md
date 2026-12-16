# Testing Each Transformation Independently of the Executor

In a dataflow program, data typically passes through multiple transformations before reaching a sink: schema normalization, record filtering, splitting one record into multiple records, field mapping, computation, or aggregation. These transformations determine the meaning of the output data. If the result is wrong, we need to determine whether the bug lies in the transformation logic or in the executor, queue, scheduler, or connector.

A testable design separates **data transformation logic** from the **execution mechanism**. A transformation receives data and explicitly specified dependencies, and returns a result or error according to its contract. The runtime is responsible for fetching packets, invoking the transformation, managing concurrency, forwarding outputs, and handling lifecycle. By separating this boundary, we can test transformations with concrete input data without standing up a thread pool, a message broker, or the entire graph.

This lesson belongs to the **Testing** chapter of the **DATAFLOW_PROGRAMMING** module. It covers the boundary between transformation and execution runtime; pure function design, determinism, and input/output contracts; testing map/filter/flatMap/aggregate; boundary data, null, errors, and arithmetic; controlling time, locale, and reference data; testing stateful transformations; and property-based, metamorphic, and differential testing. The Java 17 examples use `OrderTransforms` together with JUnit 5 to test each transformation independently.

## 1. Separating transformations from the execution runtime

A dataflow operator typically has two distinct areas of responsibility:

- **Transformation logic:** decides how an input packet is converted into output data, whether it is dropped, or how many results are emitted.
- **Execution runtime:** decides when to invoke the logic, which thread it runs on, where packets are read from, and how backpressure, retries, and delivery to outputs are handled.

~~~mermaid
flowchart LR
    A["Input packet"] --> R["Runtime adapter"]
    R --> T["normalize(order)"]
    T --> R2["Runtime adapter"]
    R2 --> B["Output packet"]
    R --> E["Error handling"]
~~~

`normalize(order)` can be tested by passing in a `RawOrder` and comparing the output `Order`. There is no need to run a real network just to verify that whitespace is trimmed or currency is normalized.

### 1.1. What belongs to a transformation

A transformation typically answers the following questions:
- Which fields are kept, dropped, or renamed?
- By which rules are values normalized?
- Which records are kept or dropped?
- Does one input produce zero, one, or many outputs?
- How are fields combined or computed?
- Which conditions produce a validation error?
- Is output ordering guaranteed?

### 1.2. What belongs to the runtime

The runtime handles the following concerns:
- Scheduling and executors.
- Queues, buffers, and backpressure.
- Threading and concurrency.
- Source offsets, checkpoints, and replay.
- Operation-level retries.
- Connections and resource lifecycle.
- Delivery to an output port/sink.

If a transformation unit test has to start a broker or wait for an executor, the design boundary may be too tightly coupled. Consider extracting the computation logic into a standalone function/class and having the runtime adapter invoke it.

## 2. Defining a transformation's contract

Before writing tests, write a short contract for the transformation. The contract serves as the oracle for determining which output is correct.

| Property | Question |
| --- | --- |
| Input schema | Which record and version does it accept? |
| Required/null | Which fields are required, and which are nullable? |
| Output schema | Which data type does it return? |
| Cardinality | Does one input produce zero, one, or many outputs? |
| Ordering | Is input order preserved? |
| Key/identity | Are event ID and business key preserved? |
| Time | Are timestamps preserved or transformed? |
| Error | Are invalid inputs rejected, returned as errors, or thrown as exceptions? |
| Determinism | Do the same input and dependency version yield the same result? |
| Mutation | Does the function modify the input object? |

Example contract for `normalizeOrder`:
- Accepts `RawOrder`.
- Trims `orderId`, `customerId`, and SKU.
- Normalizes currency to uppercase using `Locale.ROOT`.
- Preserves quantity and line-item order.
- Does not mutate the input list.
- Returns an `Order` with an immutable list.
- A null required field causes the transformation to fail with an identifiable error.

A contract does not need to be long. It must be specific enough that tests do not have to guess the author's intent.

### 2.1. Distinguishing transformation from validation

Normalization changes representation without necessarily deciding whether a record is valid from a business perspective.

For example:
- Trimming `" order-7 "` to `"order-7"` is normalization.
- Deciding that `orderId` must not be blank is validation.
- Converting `"usd"` to `"USD"` is normalization.
- Checking whether `"USD"` is in the set of supported currencies is validation.

Both steps can be composed inside one operator, but separating the functions makes it easier to test each contract and reuse them.

### 2.2. Defining cardinality

One input can:
- Produce exactly one output: map/normalize.
- Produce zero or one output: filter.
- Produce zero or many outputs: flatMap/split.
- Contribute to a combined output: aggregate/join.

Tests must check the output count, not just the content of a single element. For example, flatMap might return the right content while duplicating a line item twice.

## 3. Designing testable transformations

Prefer functions with explicit inputs and outputs:

~~~java
Order normalize(RawOrder input);

boolean isEligible(Order order);

List<OrderLine> expandLines(Order order);

long calculateTotalMinor(
    List<OrderLine> lines,
    Map<String, Long> unitPrices
);
~~~

These functions do not need to know whether they are invoked by `CompletableFuture`, Reactive Streams, or a worker thread.

### 3.1. Preferring pure functions

A pure function has two properties:
1. Its result depends only on its inputs and passed-in dependencies.
2. Calling the function produces no externally observable side effects.

Good example:

~~~java
long total = calculateTotalMinor(lines, priceSnapshot);
~~~

Hard-to-isolate example:

~~~java
long total = repository.loadPrices()
    .stream()
    .mapToLong(this::calculate)
    .sum();
~~~

The second example mixes an external lookup with computation. We can separate the lookup into an adapter and pass a loaded price snapshot into the computation function.

### 3.2. Passing dependencies as data

If a transformation needs:
- Current time: pass an `Instant` or `Clock` read at the boundary.
- Exchange rates: pass a versioned immutable rate snapshot.
- Feature flags: pass resolved configuration.
- Locale: pass an explicit locale or standardize on `Locale.ROOT`.
- Randomness: pass a seed or a value generated upstream.

That way, tests can supply fixed dependencies and reproduce the exact same result.

### 3.3. Avoiding implicit environment dependencies

Do not let transformations directly read:
- `System.currentTimeMillis()` or `Instant.now()`.
- The machine's default timezone.
- The process's default locale.
- Environment variables.
- Static mutable configuration.
- External APIs or databases.

Implicit dependencies make tests depend on the host machine and execution time. If logic needs them, turn them into parameters or a separate adapter.

## 4. Testing map, filter, and flatMap

### 4.1. Map

Map turns one input into one output. Verify:
- Target fields are transformed properly.
- Unrelated fields are preserved.
- Null/optional fields are handled properly.
- Identity/key and timestamp are preserved.
- Input is not mutated.

### 4.2. Filter

Filter decides whether to keep or drop a record. Verify:
- Records matching the condition are kept.
- Records failing the condition are dropped.
- Condition boundaries (`<`, `<=`, `>`, `>=`) are accurate.
- Null/unknown values have an explicit policy.
- The filter does not modify the record.

For example, if the condition is `amountMinor >= minimum`, test `minimum - 1`, `minimum`, and `minimum + 1`.

### 4.3. FlatMap/split

FlatMap can turn one record into multiple records. Verify:
- Output count.
- Output order.
- No missing or duplicated elements.
- Whether an empty input produces an empty output or an error per contract.
- Whether one invalid element fails the whole input or produces a separate error item.
- Metadata is copied or newly created properly.

### 4.4. Aggregate

Aggregate depends on multiple inputs or state. When testing an aggregate function independently:
- Pass state/inputs explicitly.
- Check the initial value (identity).
- Check the result after one and multiple elements.
- Check ordering if the aggregate operation is non-associative.
- Check overflow and precision.
- Do not rely on non-guaranteed collection iteration order.

If an aggregate depends on windows, watermarks, or checkpoints, separate the aggregation calculation from runtime windowing; test the calculation using a supplied list of records and time metadata.

## 5. Test data and test fixtures

Test fixtures should be small, readable, and contain only the fields needed for the scenario under test.

~~~java
RawOrder order = new RawOrder(
    " order-7 ",
    " customer-3 ",
    "usd",
    List.of(new RawLine(" sku-9 ", 2))
);
~~~

Do not create one giant fixture with dozens of default fields for every test. Oversized fixtures make it hard for readers to see which fields determine the outcome.

### 5.1. Minimal test dataset

For each transformation, you should have:
- Typical valid input.
- Smallest or empty input if allowed.
- Boundary values.
- Missing/null fields.
- Invalid values.
- Multiple elements to verify ordering/cardinality.
- Large data or overflow cases if numeric calculations exist.

### 5.2. Test data should express intent

Test names should describe the condition and outcome:
- `normalizesCurrencyUsingRootLocale`
- `preservesLineOrderWhenExpandingOrder`
- `rejectsMissingUnitPrice`
- `returnsNoLinesForEmptyOrder`
- `doesNotMutateInputList`

Names like `test1`, `works`, or `normalCase` do not help diagnose failures.

### 5.3. Avoiding inter-test dependencies

Each test should construct its own inputs and assertions. Never rely on a previously executed test to set up state or fixtures. Order-independent tests allow parallel execution and running a single test in isolation while debugging.

## 6. Checking output, errors, and immutability

A transformation can fail in several ways:
- Throwing an exception for uninterpretable input.
- Returning a list of violations when multiple errors need to be collected.
- Returning `Optional` when having no output is a normal outcome.
- Returning a `Result`/`Either` type when errors are part of the contract.

Do not let the same situation sometimes return `null` and other times throw an exception without a rule.

### 6.1. Checking exceptions

Exception tests should verify:
- Exception type.
- Triggering condition.
- Whether a useful message/error code is present if part of the contract.
- No unintended partial side effects.

Do not assert the entire stack trace or implementation-dependent message text unnecessarily.

### 6.2. Checking immutability and mutation

If a transformation promises not to modify its input:
- Keep a copy of the input before calling it.
- Call the function.
- Verify the input remains unchanged.
- Verify whether the output may be mutated or must be immutable per contract.

For immutable output collections, attempt add/remove operations and confirm they are rejected. Do not rely solely on Java records, because a record does not automatically make an inner list immutable; copy the collection in the constructor or function.

### 6.3. Checking identity and metadata

When transforming a payload, you usually need to preserve:
- Event ID.
- Correlation ID.
- Tenant/business key.
- Event timestamp.
- Schema lineage/version if required by the contract.

Testing metadata separately helps catch a common bug: the payload maps correctly, but event identity is lost, breaking deduplication or tracing.

## 7. Boundary values, null, and arithmetic

Bugs often cluster at boundaries.

| Group | Values to test |
| --- | --- |
| String | null, empty, whitespace, Unicode characters, very long |
| Integer | negative, zero, one, max/min |
| Decimal/money | zero, different scales, rounding, overflow |
| Collection | null, empty, one element, duplicate, many elements |
| Timestamp | exact boundary, before/after boundary, different timezone |
| Identifier | missing, duplicate, wrong format, different casing |
| Enum/status | every valid state and unsupported values |

### 7.1. Null is not empty

`null` may mean a field was not provided. An empty collection means it was provided with zero elements. Do not automatically convert null to empty if the contract distinguishes the two states.

### 7.2. Overflow and precision

For money or counters, test overflow:
- `Math.addExact`.
- `Math.multiplyExact`.
- Rounding mode.
- Scale and unit.

Do not use `double` for money if the contract requires exact decimals. Tests must verify the result in the smallest unit and the rounding rule.

### 7.3. Locale and Unicode

Use `Locale.ROOT` for technical normalization such as currency codes or language-independent tokens. If business logic genuinely depends on locale, pass the locale explicitly and test the relevant locales.

Do not assume `toLowerCase()` or `toUpperCase()` always produces the same result across all default locales.

## 8. Time and reference data

A time-dependent transformation needs deterministic tests.

Instead of:

~~~java
boolean isExpired(Token token) {
    return token.expiresAt().isBefore(Instant.now());
}
~~~

Write:

~~~java
boolean isExpired(Token token, Instant now) {
    return token.expiresAt().isBefore(now);
}
~~~

Tests can pass a fixed instant and verify:
- Before expiry.
- At the exact expiry time.
- After expiry.

For reference data such as exchange rates, product catalogs, or customer tiers, pass an explicit snapshot/version. Test the same event with two different versions if business rules allow different outcomes.

Do not call real services in calculation unit tests. Adapters/services are tested separately in integration tests.

## 9. Testing stateful transformations

Not every operator is a pure function. Some operators maintain state by key, window, or session.

To test independently:
- Encapsulate state in an object that can be instantiated fresh for each test.
- Model the transition: `(state, input) -> (newState, output)`.
- Specify whether state is mutated or a new copy is returned.
- Test input sequences in an explicit order.
- Test duplicates, late events, and resets.
- Test snapshot/restore separately if state serialization is part of the contract.

Model example:

~~~java
record CounterState(long count) {}

record Transition(CounterState state, long emittedValue) {}

Transition addOne(CounterState state) {
    CounterState next = new CounterState(state.count() + 1);
    return new Transition(next, next.count());
}
~~~

A test can initialize `CounterState(0)`, call `addOne`, and assert that the new state equals 1. A runtime checkpoint is not needed just to test addition. Checkpoint serialization and restore behavior belong to a different test layer.

### 9.1. Keyed state

For keyed transformations:
- Use two independent keys.
- Interleave inputs from both keys.
- Verify state does not leak across keys.
- Check null or malformed keys per contract.
- Check reset/migration if applicable.

### 9.2. Windowed state

If a function takes window metadata, pass start/end, watermark, or allowed lateness as inputs. Unit tests can verify computation inside a defined window. Separate runtime tests are responsible for proving events are assigned to the right windows and triggered at the right time.

## 10. Property-based and metamorphic testing

Example-based tests check specific inputs. Property-based testing generates many inputs within a domain and checks invariants.

Useful properties include:
- The same input and dependency snapshot must yield equal outputs across repeated calls.
- Changing whitespace around trimmed text fields does not change the normalized output.
- Filter creates no new records.
- Expand preserves total item count: output count equals total valid lines.
- Total amount equals the sum of `quantity × unitPrice`.
- Input remains unchanged after transformation.
- Output contains no nulls if the contract forbids null.

Property-based tools such as jqwik can generate controlled random data and shrink failing cases down to minimal inputs.

### 10.1. Metamorphic testing

When exact outputs are hard to know for every input, test relationships between multiple runs.

Examples:
- Adding whitespace around order ID/SKU before normalization does not change canonical values.
- Reordering input lines reorders expanded outputs identically while leaving total amount unchanged.
- Adding an unrelated metadata field leaves total calculation unchanged.
- Calling the same transformation twice with the same input and same reference-data version yields equal outputs.

Metamorphic relations must match the contract; do not assume every aggregate is order-invariant if the operation is non-associative.

### 10.2. Differential testing

When replacing an old implementation with a new one:
- Run the same input suite through both.
- Compare outputs/errors.
- Document expected differences.
- Use production fixtures stripped of sensitive data if authorized.
- Do not treat the old implementation as an absolute oracle if it has known bugs.

## 11. Testing independently does not mean ignoring the runtime

Unit tests confirm the transformation is correct for supplied inputs. They do not prove:
- The runtime invokes the right transformation.
- Packets are not lost or duplicated.
- Cross-thread ordering is correct.
- Backpressure works.
- Retries/checkpoints do not cause duplicate side effects.
- Port wiring and schema compatibility are valid.

Additional test layers:

| Test layer | Scope |
| --- | --- |
| Unit test | Transformation functions, contracts, edge cases |
| Component/adapter test | Mapping between packets/ports and transformations |
| Integration test | Connectors, executors, queues, and real or simulated dependencies |
| Graph/system test | Ordering, concurrency, backpressure, recovery, and end-to-end behavior |

Keep unit tests fast and focused. Escalate tests to integration only when you need to prove runtime or external boundary behavior.

## 12. Java 17: separating order transformations into functions

The example below defines three transformations:
1. `normalize`: normalizes fields and produces an immutable output.
2. `validate`: returns a list of business violations.
3. `expandLines` and `calculateTotalMinor`: expands an order into lines and computes the total amount.

These functions have no knowledge of executors, queues, or graph runtimes.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class OrderTransforms {
    private OrderTransforms() {}

    public record RawLine(String sku, int quantity) {}

    public record RawOrder(
        String orderId,
        String customerId,
        String currency,
        List<RawLine> lines
    ) {}

    public record Line(String sku, int quantity) {
        public Line {
            Objects.requireNonNull(sku, "sku is required");
        }
    }

    public record Order(
        String orderId,
        String customerId,
        String currency,
        List<Line> lines
    ) {
        public Order {
            Objects.requireNonNull(orderId, "orderId is required");
            Objects.requireNonNull(customerId, "customerId is required");
            Objects.requireNonNull(currency, "currency is required");
            lines = List.copyOf(lines);
        }
    }

    public record Violation(String field, String code) {}

    public record OrderLine(
        String orderId,
        int lineNumber,
        String sku,
        int quantity
    ) {
        public OrderLine {
            Objects.requireNonNull(orderId, "orderId is required");
            Objects.requireNonNull(sku, "sku is required");
        }
    }

    public static Order normalize(RawOrder raw) {
        Objects.requireNonNull(raw, "raw order is required");
        Objects.requireNonNull(raw.lines(), "lines are required");

        String orderId = requiredText(raw.orderId(), "orderId");
        String customerId = requiredText(raw.customerId(), "customerId");
        String currency = requiredText(raw.currency(), "currency")
            .toUpperCase(Locale.ROOT);

        List<Line> lines = raw.lines().stream()
            .map(line -> {
                Objects.requireNonNull(line, "line is required");
                return new Line(
                    requiredText(line.sku(), "sku"),
                    line.quantity()
                );
            })
            .toList();

        return new Order(
            orderId,
            customerId,
            currency,
            lines
        );
    }

    private static String requiredText(String value, String field) {
        if (value == null) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value.trim();
    }

    public static List<Violation> validate(
            Order order,
            Set<String> supportedCurrencies) {
        Objects.requireNonNull(order, "order is required");
        Set<String> supported = Set.copyOf(supportedCurrencies);
        List<Violation> violations = new ArrayList<>();

        if (order.orderId().isBlank()) {
            violations.add(new Violation("orderId", "BLANK"));
        }
        if (order.customerId().isBlank()) {
            violations.add(new Violation("customerId", "BLANK"));
        }
        if (order.currency().isBlank()
                || !supported.contains(order.currency())) {
            violations.add(new Violation("currency", "UNSUPPORTED"));
        }
        if (order.lines().isEmpty()) {
            violations.add(new Violation("lines", "EMPTY"));
        }

        for (int i = 0; i < order.lines().size(); i++) {
            if (order.lines().get(i).quantity() <= 0) {
                violations.add(
                    new Violation("lines[" + i + "].quantity", "NON_POSITIVE")
                );
            }
        }

        return List.copyOf(violations);
    }

    public static List<OrderLine> expandLines(Order order) {
        Objects.requireNonNull(order, "order is required");

        List<OrderLine> result = new ArrayList<>();
        for (int i = 0; i < order.lines().size(); i++) {
            Line line = order.lines().get(i);
            result.add(new OrderLine(
                order.orderId(),
                i + 1,
                line.sku(),
                line.quantity()
            ));
        }
        return List.copyOf(result);
    }

    public static long calculateTotalMinor(
            List<OrderLine> lines,
            Map<String, Long> unitPricesMinor) {
        List<OrderLine> input = List.copyOf(lines);
        Map<String, Long> prices = Map.copyOf(unitPricesMinor);
        long total = 0;

        for (OrderLine line : input) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive for " + line.sku()
                );
            }

            Long unitPrice = prices.get(line.sku());
            if (unitPrice == null) {
                throw new IllegalArgumentException(
                    "Missing unit price for " + line.sku()
                );
            }
            if (unitPrice < 0) {
                throw new IllegalArgumentException(
                    "Unit price must be non-negative for " + line.sku()
                );
            }

            long lineTotal = Math.multiplyExact(
                unitPrice,
                line.quantity()
            );
            total = Math.addExact(total, lineTotal);
        }

        return total;
    }
}
~~~

### 12.1. Why are these functions independent?

`normalize` only takes a `RawOrder` and returns an `Order`. `validate` takes an `Order` and a snapshot set of supported currencies. `expandLines` depends only on the order. `calculateTotalMinor` depends only on the order lines and a unit price snapshot.

None of the functions create threads, submit tasks, read from a broker, or query a database. Consequently, tests can verify results directly, quickly, and deterministically.

`Order` copies the list in its constructor; `normalize` also creates new `Line` instances. The output does not depend on whether the caller subsequently mutates the input list.

### 12.2. Distinguishing normalization errors from validation errors

`normalize` rejects null fields because a nonexistent value cannot be normalized. Empty or whitespace-only strings are trimmed to empty strings; `validate` decides that this is a `BLANK` violation.

This separation makes the contract clear to test:
- A representation cannot be constructed if a required field is null.
- A representation can be constructed and then multiple business errors collected at once.
- Callers can display all violations instead of stopping at the first error.

## 13. JUnit 5: testing each transformation

The following test example invokes functions directly. It does not start an executor or graph runtime.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Map;
import java.util.Set;

import org.junit.jupiter.api.Test;

class OrderTransformsTest {
    @Test
    void normalizeTrimsFieldsAndUppercasesCurrency() {
        var raw = new OrderTransforms.RawOrder(
            " order-7 ",
            " customer-3 ",
            "usd",
            List.of(new OrderTransforms.RawLine(" sku-9 ", 2))
        );

        var actual = OrderTransforms.normalize(raw);

        assertEquals("order-7", actual.orderId());
        assertEquals("customer-3", actual.customerId());
        assertEquals("USD", actual.currency());
        assertEquals(
            List.of(new OrderTransforms.Line("sku-9", 2)),
            actual.lines()
        );
    }

    @Test
    void normalizeDoesNotMutateInputList() {
        var inputLines = new java.util.ArrayList<>(
            List.of(new OrderTransforms.RawLine(" sku-1 ", 1))
        );
        var raw = new OrderTransforms.RawOrder(
            "order-1",
            "customer-1",
            "USD",
            inputLines
        );
        var before = List.copyOf(inputLines);

        OrderTransforms.normalize(raw);

        assertEquals(before, inputLines);
        assertEquals(" sku-1 ", raw.lines().get(0).sku());
    }

    @Test
    void normalizeRejectsNullRequiredField() {
        var raw = new OrderTransforms.RawOrder(
            null,
            "customer-1",
            "USD",
            List.of()
        );

        var error = assertThrows(
            IllegalArgumentException.class,
            () -> OrderTransforms.normalize(raw)
        );

        assertEquals("orderId is required", error.getMessage());
    }

    @Test
    void validateReturnsAllBusinessViolations() {
        var order = new OrderTransforms.Order(
            " ",
            "",
            "XXX",
            List.of(new OrderTransforms.Line("sku-1", 0))
        );

        var violations = OrderTransforms.validate(
            order,
            Set.of("USD", "EUR")
        );

        assertEquals(
            List.of(
                new OrderTransforms.Violation("orderId", "BLANK"),
                new OrderTransforms.Violation("customerId", "BLANK"),
                new OrderTransforms.Violation("currency", "UNSUPPORTED"),
                new OrderTransforms.Violation("lines[0].quantity", "NON_POSITIVE")
            ),
            violations
        );
    }

    @Test
    void validateAcceptsSupportedOrder() {
        var order = new OrderTransforms.Order(
            "order-1",
            "customer-1",
            "USD",
            List.of(new OrderTransforms.Line("sku-1", 2))
        );

        assertTrue(
            OrderTransforms.validate(order, Set.of("USD")).isEmpty()
        );
    }

    @Test
    void expandLinesPreservesOrderAndNumbersLinesFromOne() {
        var order = new OrderTransforms.Order(
            "order-9",
            "customer-2",
            "VND",
            List.of(
                new OrderTransforms.Line("sku-a", 2),
                new OrderTransforms.Line("sku-b", 1)
            )
        );

        var actual = OrderTransforms.expandLines(order);

        assertEquals(
            List.of(
                new OrderTransforms.OrderLine("order-9", 1, "sku-a", 2),
                new OrderTransforms.OrderLine("order-9", 2, "sku-b", 1)
            ),
            actual
        );
    }

    @Test
    void expandLinesReturnsEmptyListForEmptyOrder() {
        var order = new OrderTransforms.Order(
            "order-empty",
            "customer-2",
            "VND",
            List.of()
        );

        assertEquals(List.of(), OrderTransforms.expandLines(order));
    }

    @Test
    void calculateTotalUsesMinorCurrencyUnits() {
        var lines = List.of(
            new OrderTransforms.OrderLine("order-1", 1, "sku-a", 2),
            new OrderTransforms.OrderLine("order-1", 2, "sku-b", 3)
        );
        var prices = Map.of(
            "sku-a", 125L,
            "sku-b", 80L
        );

        assertEquals(
            490L,
            OrderTransforms.calculateTotalMinor(lines, prices)
        );
    }

    @Test
    void calculateTotalRejectsMissingPrice() {
        var lines = List.of(
            new OrderTransforms.OrderLine("order-1", 1, "sku-x", 1)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> OrderTransforms.calculateTotalMinor(lines, Map.of())
        );
    }

    @Test
    void calculateTotalRejectsNonPositiveQuantity() {
        var lines = List.of(
            new OrderTransforms.OrderLine("order-1", 1, "sku-a", 0)
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> OrderTransforms.calculateTotalMinor(
                lines,
                Map.of("sku-a", 100L)
            )
        );
    }

    @Test
    void calculateTotalDetectsArithmeticOverflow() {
        var lines = List.of(
            new OrderTransforms.OrderLine("order-1", 1, "sku-a", 2)
        );

        assertThrows(
            ArithmeticException.class,
            () -> OrderTransforms.calculateTotalMinor(
                lines,
                Map.of("sku-a", Long.MAX_VALUE)
            )
        );
    }

    @Test
    void normalizedOrderLinesAreImmutable() {
        var raw = new OrderTransforms.RawOrder(
            "order-1",
            "customer-1",
            "USD",
            List.of(new OrderTransforms.RawLine("sku-1", 1))
        );

        var normalized = OrderTransforms.normalize(raw);

        assertThrows(
            UnsupportedOperationException.class,
            () -> normalized.lines().add(new OrderTransforms.Line("sku-2", 1))
        );
    }
}
~~~

### 13.1. Reading the tests

The tests verify one transformation at a time:
- The normalize test compares each field and the output list.
- The mutation test confirms the input list is not modified by the function.
- The validation test confirms multiple violations are returned in a deterministic order.
- The expand test checks cardinality, line numbers, and ordering.
- The total test checks minor currency units, missing prices, quantities, and overflow.
- The immutability test confirms the output list cannot be mutated.

If a test fails, the defect scope is isolated to the transformation being called. There is no need to hunt for the root cause in a scheduler or queue.

### 13.2. Assertions should verify the contract

Compare full records/lists when ordering and all fields are part of the contract. If ordering is not guaranteed, compare by key or an appropriate set. Avoid overly weak assertions such as merely checking that the output is non-null; that can miss field or cardinality bugs.

## 14. Table-driven and property-based testing

For rules with many boundaries, use parameterized tests to avoid code duplication:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class AmountBoundaryTest {
    @ParameterizedTest
    @CsvSource({
        "99, false",
        "100, true",
        "101, true"
    })
    void minimumAmountBoundary(long amountMinor, boolean expected) {
        assertEquals(expected, amountMinor >= 100);
    }
}
~~~

The snippet above uses JUnit Jupiter parameterized tests from the `junit-jupiter-params` module. Property-based tests can check a wider input domain. For instance, for any list of order lines with positive quantities and non-negative prices, the total is non-negative; expand must emit exactly as many lines as input elements.

A property must be stated accurately according to the contract. If inputs may contain negative quantities, the property "total is always non-negative" does not hold until validation rejects those inputs.

## 15. Common testing pitfalls

| Poor practice | Why it causes problems | How to improve |
| --- | --- | --- |
| Standing up the entire graph to test a map | Slow tests and hard to pinpoint bugs | Invoke the transformation directly |
| Mocking everything including value objects | Tests reflect mock setup rather than logic | Use real records/values |
| Testing only the happy path | Misses null, empty, boundary, and overflow | Build a test suite from the contract |
| Using system time inside functions | Tests depend on execution time | Pass `Instant`/`Clock` |
| Using the default locale | Results vary by machine | `Locale.ROOT` or an explicit locale |
| Incomplete output comparison | Misses dropped fields | Assert the full required contract |
| Not checking cardinality | Outputs may be missing or duplicated | Assert count and ordering |
| Mutating input to build fixtures for later tests | Tests become order-dependent | Create separate immutable fixtures |
| Using unseeded randomness | Failures are hard to reproduce | Fixed seed or property framework |
| Treating the old implementation as an absolute oracle | May reproduce old bugs | Verify expected behavior first |
| Mixing validation and normalization unclearly | Hard to tell which contract failed | Separate functions or categorize errors |
| Assuming unit tests prove backpressure | Runtime/queue is never exercised | Write separate integration tests |

## 16. When do you need adapter or runtime tests?

Transformation tests answer: "Given this input, does the logic produce the right output?"

Adapter/component tests answer: "Are packets from the input port mapped properly to function arguments, and are outputs/errors emitted to the right ports?"

Integration/system tests answer:
- Does the runtime invoke the transformation the right number of times?
- When a callback throws an exception, where does the packet go?
- On retry, does the transformation receive the same event identity?
- When two branches run concurrently, are ordering and state correct?
- Does a full queue propagate backpressure?
- Do checkpoint/replay cause duplicate side effects?

Do not put these runtime questions into pure unit tests. Choosing the right test layer keeps the test suite fast, stable, and meaningful.

## 17. Checklist for writing transformation unit tests

Before considering a transformation tested, check:

1. Are input and output contracts clearly documented?
2. Are required/null/empty semantics tested?
3. Are field mappings, units, and precision verified?
4. Are cardinality and ordering asserted?
5. Are event ID, key, and timestamp preserved properly?
6. Is the input free from mutation?
7. Are error paths and error types clear?
8. Have boundary, overflow, and Unicode/locale cases been considered?
9. Are time/reference data passed deterministically?
10. Is the function deterministic for a given dependency version?
11. Does stateful logic have isolated state per test?
12. Do unit tests run without an executor, network, or broker?
13. Do adapters/runtime have a separate test layer for wiring and scheduling?

## 18. Self-practice exercises

**Exercise 1 — Separating logic.**

A component reads a database, normalizes customer names, and emits messages. Which part can be extracted into a pure transformation?

*Hint:* Name normalization should be a function taking a string and returning a string. Database lookup and message emission belong to the adapter/runtime.

**Exercise 2 — Filter boundary.**

A rule keeps an order when `amountMinor >= 100`. Which three values should be tested around the boundary?

*Hint:* 99, 100, and 101.

**Exercise 3 — FlatMap cardinality.**

An order has three line items. How many outputs should `expandLines` return? What should be asserted besides count?

*Hint:* Three lines; assert line numbers, SKUs, quantities, and ordering.

**Exercise 4 — Null and empty.**

Should inputs `lines=null` and `lines=[]` have the same semantics?

*Hint:* Only if the contract says so. Null may mean a missing field; empty means a provided list containing no line items.

**Exercise 5 — Determinism.**

A function uses `Instant.now()` to mark items as expired. Why is it hard to test reliably and how do you fix it?

*Hint:* Pass `Instant now` or `Clock` into the function so tests control time.

**Exercise 6 — Mutation.**

A transformation receives a mutable list and sorts that list in place. What test catches this side effect?

*Hint:* Save a snapshot of the input before calling and verify the input did not change; if the contract permits mutation, state it explicitly and test separately.

**Exercise 7 — Overflow.**

A line has unit price `Long.MAX_VALUE` and quantity 2. How should the result be handled?

*Hint:* Multiplication must detect overflow, e.g., via `Math.multiplyExact`, instead of silently wrapping around.

**Exercise 8 — Unit or integration?**

You need to verify that when the queue is full, the producer blocks. Should this be checked in the `normalizeOrder` unit test?

*Hint:* No. That is runtime/connection behavior requiring a component or integration test.

## Conclusion

Testing transformations independently of the executor begins by separating data logic from scheduling, queues, and connectors. A transformation with clear input/output contracts, minimal side effects, and explicitly passed dependencies is straightforward to test with fast, deterministic unit tests.

Verify values, cardinality, ordering, identity, metadata, errors, immutability, and boundaries. Use property-based or metamorphic testing when invariants must be verified across broad inputs. Unit tests prove transformation logic; adapter, integration, and graph tests go on to verify runtime wiring, concurrency, backpressure, and recovery.
