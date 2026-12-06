# Independent Testing of Pure Transformations

> **Chapter: Testing — `DATA_PROCESSING` module.** A data pipeline typically goes through normalization, filtering, transformation, grouping, joining, and aggregation. In Java, many steps can be written with Collections and the Stream API. This lesson guides you on separating **each pure transformation** into a function with clear inputs, outputs, and contracts so it can be tested directly, quickly, and repeatably. This approach applies to business logic in batch, streaming, and distributed processing; interactions with sources, state, time windows, backpressure, and sinks still require additional testing layers.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify a pure transformation and separate it from data read/write operations, system time, and shared state.
2. Write **test contracts** for normalize, filter, map, group/aggregate, and join steps: inputs, outputs, invalid-data rules, invariants, and ordering.
3. Write unit tests using **JUnit 5** for each Java function, including standard, boundary, invalid, empty, and overflow cases.
4. Verify properties such as *determinism*, input immutability, normalization *idempotence*, and order invariance when the problem allows it.
5. Distinguish unit tests of pure functions from integration tests of pipelines with I/O, checkpoints, state, and output sinks.

## 2. Why Must Each Transformation Be Tested Separately?

Consider a pipeline that calculates the revenue of paid orders:

```mermaid
flowchart LR
    A[(File / queue / DB)] --> B[Read and decode]
    B --> C[Normalize]
    C --> D[Filter records]
    D --> E[Join customer info]
    E --> F[Group and aggregate]
    F --> G[(Sink)]
    classDef pure fill:#E8F4E9,stroke:#357B40,color:#173B21;
    class C,D,E,F pure;
```

In the diagram, the middle pipeline steps can be designed as pure functions, whereas reading from the source and writing to the sink are operations with *side effects*. If a single test reads a real file, connects to a DB, and then compares the final revenue, when the result is wrong it is very hard to know whether the bug is in normalization, filtering, joining, or aggregation. With small, independent functions, we pinpoint the bug directly at the violated rule.

A **pure function** has two fundamental properties:

- Given the same inputs and the same rules, the function always produces the same result or the same defined exception. It does not depend on the current clock, global variable state, environment variables, changing DB data, or an unpassed random source.
- The function creates no observable external changes: it does not write to a DB/file, does not emit messages, does not mutate collections/objects owned by the caller, and does not modify shared state.

```java
final class TransformExamples {
    // Pure: the value is determined by its parameters.
    static long addCents(long a, long b) {
        return Math.addExact(a, b);
    }

    // Impure: the result changes with the machine clock.
    static boolean isLate(java.time.Instant eventTime) {
        return eventTime.isBefore(java.time.Instant.now());
    }

    // Extract the dependency into an argument; easy to test at a fixed timestamp.
    static boolean isLate(java.time.Instant eventTime,
                          java.time.Instant deadline) {
        return eventTime.isBefore(deadline);
    }
}
```

Not every transformation using the Stream API is automatically pure. For example, `stream.peek(x -> externalList.add(x))` mutates an external collection; `map(x -> repository.findById(x.id()))` performs I/O; `parallelStream()` with an unsynchronized shared `HashMap` can make results non-deterministic. Conversely, a `for` loop that creates a new collection, does not mutate the input, and depends only on its arguments can still be pure.

## 3. Defining the Contract Before Writing Tests

A contract turns a vague description like “normalize orders” into statements that can be proven true or false:

| Step | Contract Example | What Needs Separate Testing |
| --- | --- | --- |
| Normalization (*normalize/map*) | `" acme " → "ACME"` for case-insensitive customer codes | `null`, blank strings, Unicode, `Locale`, monetary data, not mutating the original object |
| Filtering (*filter*) | Select only `PAID` orders with a positive amount | Zero value, unpaid statuses, negative amounts, values at the boundary |
| Grouping (*group*) | Same customer key forms one group | Normalized keys, empty groups, input ordering, group count |
| Aggregation (*aggregate*) | Sum amounts per customer in cents | Exact values, `long` overflow, reversed ordering, duplicate data |
| Join | Join orders with customer profiles by key | Match/no match, duplicate keys on lookup side, `inner` vs. `left` join |
| Window (*window*) | Determine the window from passed-in `eventTime`, timezone, and duration | Near boundaries, timezone offsets, event ordering, late arrival time |

Before writing the example, agree on the following business rules:

1. `eventId` is **case-sensitive**; only leading/trailing whitespace is stripped. Do not arbitrarily uppercase or alter source identifiers.
2. `customerId` is **case-insensitive** per the illustrative contract; it is `strip()`ped and uppercased using `Locale.ROOT`.
3. Input money is a **non-negative** decimal string with no thousands separators and at most two digits after the decimal point; converted to `long` in **cents** without implicit rounding.
4. Invalid records return `Optional.empty()`; this is a simple choice for the lesson. In production, a result type with an error reason and a quarantine branch is usually needed instead of silently dropping events.
5. Only status `PAID` with amount `> 0` participates in aggregation. The aggregation function assumes the input is already normalized and does **not** yet handle `eventId` deduplication.

Defining these clearly helps tests verify business rules rather than clinging to every line of code. For instance, if `eventId = "a1"` and `"A1"` are two different IDs, unit tests must protect that distinction.

## 4. Java 17 Code Example: Independent Transformations

Create `src/main/java/example/processing/OrderTransforms.java`. The functions do not access any DB, clock, file, or shared state. Inputs are immutable records; the aggregation function creates a new map and returns it as unmodifiable.

```java
package example.processing;

import java.math.BigDecimal;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class OrderTransforms {
    private OrderTransforms() {}

    public record RawOrder(String eventId, String customerId,
                           String amount, String status) {}

    public record Order(String eventId, String customerId,
                        long amountCents, String status) {}

    public record EnrichedOrder(Order order, String customerTier) {}

    // Contract: customerId is case-insensitive; null becomes an empty string.
    public static String canonicalCustomerId(String raw) {
        return raw == null ? "" : raw.strip().toUpperCase(Locale.ROOT);
    }

    // Converts raw data to normalized data without mutating RawOrder.
    public static Optional<Order> normalize(RawOrder raw) {
        Objects.requireNonNull(raw, "raw");

        String eventId = raw.eventId() == null
                ? "" : raw.eventId().strip();
        String customerId = canonicalCustomerId(raw.customerId());
        String status = raw.status() == null
                ? "" : raw.status().strip().toUpperCase(Locale.ROOT);

        if (eventId.isEmpty() || customerId.isEmpty()
                || raw.amount() == null) {
            return Optional.empty();
        }

        String amount = raw.amount().strip();
        // Example accepts 12, 12.3, 12.30; rejects 12,30, -1, and 1e3.
        if (!amount.matches("[0-9]+(?:\\.[0-9]{1,2})?")) {
            return Optional.empty();
        }

        try {
            long cents = new BigDecimal(amount)
                    .movePointRight(2).longValueExact();
            return Optional.of(new Order(eventId, customerId, cents, status));
        } catch (ArithmeticException overflow) {
            return Optional.empty();
        }
    }

    // Pure predicate, testable without starting the pipeline.
    public static boolean isPaidPositive(Order order) {
        Objects.requireNonNull(order, "order");
        return "PAID".equals(order.status()) && order.amountCents() > 0;
    }

    // Inner join with a passed-in lookup table, without querying a DB.
    public static Optional<EnrichedOrder> innerJoinCustomer(
            Order order, Map<String, String> tierByCustomer) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(tierByCustomer, "tierByCustomer");
        String tier = tierByCustomer.get(order.customerId());
        return tier == null ? Optional.empty()
                : Optional.of(new EnrichedOrder(order, tier));
    }

    // Aggregates by customerId; requires normalized input with no nulls.
    // Math.addExact makes integer overflow fail explicitly.
    public static Map<String, Long> paidTotalByCustomer(List<Order> orders) {
        Objects.requireNonNull(orders, "orders");
        Map<String, Long> result = orders.stream()
                .filter(OrderTransforms::isPaidPositive)
                .collect(Collectors.toMap(
                        Order::customerId,
                        Order::amountCents,
                        Math::addExact,
                        TreeMap::new));
        return Collections.unmodifiableMap(result);
    }
}
```

In Java, `record` provides value-based equality (`equals/hashCode`), suitable for checking DTOs. `TreeMap` keeps the result iteration order deterministic by key; the aggregation problem itself does not require the input to be ordered. The summation uses `Math.addExact` to **detect integer overflow** instead of silently producing a wrong result. If a range larger than `long` needs to be supported, the contract must be changed to `BigInteger`/`BigDecimal` accordingly.

For `innerJoinCustomer`, returning `Optional.empty()` when a customer is not found is the **inner join rule**. For a left join, an output type representing missing data must be designed and different tests written. The input `Map` is supplied upfront rather than calling a repository inside the function; loading, checking duplicate keys, and updating the lookup table are tested in another layer.

## 5. Writing Unit Tests for Each Function with JUnit 5

Create `src/test/java/example/processing/OrderTransformsTest.java` and use JUnit Jupiter (`org.junit.jupiter.api`). The following example tests expected values, error scenarios, input immutability, and fundamental properties of aggregation.

```java
package example.processing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import example.processing.OrderTransforms.RawOrder;
import example.processing.OrderTransforms.Order;
import example.processing.OrderTransforms.EnrichedOrder;

class OrderTransformsTest {

    @Test
    void canonicalizeIsDeterministicAndIdempotent() {
        assertEquals("ACME", OrderTransforms.canonicalCustomerId(" acme "));
        assertEquals("", OrderTransforms.canonicalCustomerId(null));
        assertEquals("", OrderTransforms.canonicalCustomerId("   "));

        for (String input : List.of(" acme ", "MiXeD", "")) {
            String once = OrderTransforms.canonicalCustomerId(input);
            assertEquals(once, OrderTransforms.canonicalCustomerId(once));
            assertEquals(once, OrderTransforms.canonicalCustomerId(input));
        }
    }

    @Test
    void normalizeParsesCentsAndKeepsOriginalEventIdCase() {
        RawOrder raw = new RawOrder(" e-01 ", " acme ", "12.30", " paid ");
        RawOrder snapshot = new RawOrder(" e-01 ", " acme ", "12.30", " paid ");

        Optional<Order> expected = Optional.of(
                new Order("e-01", "ACME", 1230L, "PAID"));
        assertEquals(expected, OrderTransforms.normalize(raw));
        assertEquals(expected, OrderTransforms.normalize(raw)); // repeated
        assertEquals(snapshot, raw);                            // no mutation

        assertEquals(Optional.of(new Order("A1", "ACME", 0L, "PAID")),
                OrderTransforms.normalize(
                        new RawOrder("A1", "ACME", "0.00", "PAID")));
        assertNotEquals(
                OrderTransforms.normalize(new RawOrder("a1", "ACME", "1", "PAID")),
                OrderTransforms.normalize(new RawOrder("A1", "ACME", "1", "PAID")));
    }

    @Test
    void normalizeRejectsInvalidRowsWithoutThrowingForBadFields() {
        List<RawOrder> invalid = List.of(
                new RawOrder("", "ACME", "1.00", "PAID"),
                new RawOrder("e2", "   ", "1.00", "PAID"),
                new RawOrder("e3", "ACME", "1.001", "PAID"),
                new RawOrder("e4", "ACME", "1,00", "PAID"),
                new RawOrder("e5", "ACME", "-1.00", "PAID"),
                new RawOrder("e6", "ACME", "1e3", "PAID"),
                new RawOrder("e7", "ACME", "92233720368547758.08", "PAID"),
                new RawOrder("e8", "ACME", null, "PAID"));

        for (RawOrder row : invalid) {
            assertTrue(OrderTransforms.normalize(row).isEmpty(),
                    () -> "Unexpected valid row: " + row);
        }
        assertThrows(NullPointerException.class,
                () -> OrderTransforms.normalize(null));
    }

    @Test
    void paidPredicateTestsBothStatusAndMoneyBoundary() {
        assertTrue(OrderTransforms.isPaidPositive(
                new Order("e1", "ACME", 1L, "PAID")));
        assertFalse(OrderTransforms.isPaidPositive(
                new Order("e2", "ACME", 0L, "PAID")));
        assertFalse(OrderTransforms.isPaidPositive(
                new Order("e3", "ACME", 500L, "PENDING")));
    }

    @Test
    void innerJoinTestsMatchAndMissingKey() {
        Order order = new Order("e1", "ACME", 120L, "PAID");
        Map<String, String> customers = Map.of("ACME", "GOLD");
        assertEquals(Optional.of(new EnrichedOrder(order, "GOLD")),
                OrderTransforms.innerJoinCustomer(order, customers));
        assertTrue(OrderTransforms.innerJoinCustomer(order, Map.of()).isEmpty());
        assertEquals(Map.of("ACME", "GOLD"), customers);
    }

    @Test
    void groupingIsCorrectOrderIndependentAndDoesNotMutateInput() {
        List<Order> rows = new ArrayList<>(List.of(
                new Order("e1", "ACME", 100L, "PAID"),
                new Order("e2", "ACME", 250L, "PAID"),
                new Order("e3", "ACME", 900L, "PENDING"),
                new Order("e4", "BETA", 700L, "PAID"),
                new Order("e5", "ACME", 0L, "PAID")));
        List<Order> original = List.copyOf(rows);
        Map<String, Long> expected = Map.of("ACME", 350L, "BETA", 700L);

        Map<String, Long> actual = OrderTransforms.paidTotalByCustomer(rows);
        assertEquals(expected, actual);
        assertEquals(original, rows);
        assertThrows(UnsupportedOperationException.class,
                () -> actual.put("OTHER", 123L));

        Collections.reverse(rows);
        assertEquals(expected, OrderTransforms.paidTotalByCustomer(rows));
    }

    @Test
    void emptyInputAndOverflowAreExplicit() {
        assertEquals(Map.of(), OrderTransforms.paidTotalByCustomer(List.of()));
        assertThrows(ArithmeticException.class, () ->
                OrderTransforms.paidTotalByCustomer(List.of(
                        new Order("e1", "ACME", Long.MAX_VALUE, "PAID"),
                        new Order("e2", "ACME", 1L, "PAID"))));
    }
}
```

Tests verify **observable results** according to the contract rather than using reflection on private methods or forcing code to call helper functions in a fixed order. For example, `groupingIsCorrectOrderIndependentAndDoesNotMutateInput()` verifies three useful properties: the sum is right, the input is not mutated, and reversing record order does not change the result map.

**Note on deduplication:** The `paidTotalByCustomer` function sums **all** `PAID` records passed in. If the same `eventId` appears twice, the function adds it twice. This is not a bug in the unit test: it reflects the function's contract. When the system requires idempotency, a deduplication step with clear conflict rules must be added and tested independently. Do not write assertions expecting “automatic duplicate skipping” when the code does not implement that behavior.

## 6. Choosing Test Cases Capable of Finding Bugs

Each transformation should at minimum test **typical, boundary, and invalid cases**. This specification table can serve as a source for writing tests:

| Transformation | Input | Expected Result / Requirement |
| --- | --- | --- |
| Normalize ID | `" acme "` | `"ACME"` |
| Normalize ID | `null`, `"  "` | Empty string per example contract |
| Normalize ID | `"a1"` and `"A1"` for **event ID** | Keep distinct; do not apply customer ID rule to event ID |
| Parse money | `"0"`, `"0.00"`, `"12.3"` | `0`, `0`, `1230` cents |
| Parse money | `"1.999"`, `"1,00"`, `"1e3"` | Reject; no silent rounding |
| Parse money | Exceeds `Long.MAX_VALUE` cents | Reject/return error per contract |
| Filter orders | `PAID, amount=1` | Selected |
| Filter orders | `PAID, amount=0` or `PENDING, amount=1` | Excluded from aggregation set |
| Group/sum | Multiple records for one customer | One key; exact sum in cents |
| Group/sum | Empty list | Empty map, not `null` |
| Join | Key exists in `tierByCustomer` | Result contains correct value from lookup table |
| Join | Key missing | `Optional.empty()` for inner join |

Several techniques that increase bug-detection power:

- **Equivalence partitioning:** Divide data into groups with similar behavior: valid / malformed / out of range; `PAID` / unpaid; join match / no match.
- **Boundary value analysis:** Test `0`, `1`, maximum allowed value, decimals with exactly two digits vs. invalid three digits; for windows, test timestamps immediately before, right at, and immediately after the boundary.
- **Negative testing:** Deliberately pass `null`, whitespace-only strings, invalid codes, unparseable numbers, and overflow; confirm errors are handled per the contract rather than relying only on the program “not crashing.”
- **Small independent oracle:** With a few records, compute the expected sum by hand or with a very simple independent method. Do not use the output of the function under test itself as expected.
- **Informative failure messages:** Name tests after behavior like `normalizeRejectsInvalidRows...` and include the failing input so developers can easily reproduce it.

Comparing only the grand total is not enough. For example, two customers assigned to each other's keys could still preserve the system-wide total; therefore, you must verify **per-key results**, group counts, valid record counts, and relevant invariants.

## 7. Property-Based Testing, Not Just Fixed Examples

As transformations become complex, testing **general properties** catches bugs that a few fixture rows miss. The following properties apply when the function's contract permits them:

| Property | Easily Testable Statement | Limitations |
| --- | --- | --- |
| Determinism | Calling `f(x)` twice produces the same result | Must not hide time/DB/random dependencies |
| Input immutability | Input after the call is equivalent to before the call | Ensure no mutable collections/DTOs leak through |
| Normalization idempotence | `normalizeKey(normalizeKey(x)) = normalizeKey(x)` | Allowed only if normalization rule is truly idempotent |
| Filter idempotence | `filter(P, filter(P, xs)) = filter(P, xs)` | Predicate has no side effects and does not depend on state |
| Permutation invariance of sums | `aggregate(xs) = aggregate(permutation(xs))` | Sum must be order-independent; not applicable to order-sensitive processing or inexact floating-point |
| Partitioned summation | `sum(xs ++ ys) = add(sum(xs), sum(ys))` | Same keys and rules, no overflow; merge must be correct |
| Empty as identity element | `sum([]) = 0`; `aggregate([]) = {}` | Follow the contract of each operation closely |

Example of testing a property without needing a property-based library:

```java
// Added to OrderTransformsTest, where List and assertEquals are already imported.
@Test
void totalCanBeComputedByMergingTwoPartitions() {
    List<OrderTransforms.Order> left = List.of(
            new OrderTransforms.Order("e1", "ACME", 100L, "PAID"));
    List<OrderTransforms.Order> right = List.of(
            new OrderTransforms.Order("e2", "ACME", 250L, "PAID"));

    long merged = Math.addExact(
            OrderTransforms.paidTotalByCustomer(left).get("ACME"),
            OrderTransforms.paidTotalByCustomer(right).get("ACME"));
    long fromWhole = OrderTransforms.paidTotalByCustomer(
            List.of(left.get(0), right.get(0))).get("ACME");

    assertEquals(merged, fromWhole);
}
```

This can be extended to property-based testing with **jqwik** or QuickTheories: generate lists of valid orders with a reproducible seed, check that sums are non-negative when inputs are non-negative, check summation after shuffling, check idempotence of normalization, and check results when partitioning/merging. Choose generators matching real data, produce the smallest failing example (*shrinking*), and avoid stating a property that does not match the contract. In particular, `double` addition has rounding errors and is not strictly associative; monetary problems should use integer cents or `BigDecimal` with an agreed rounding rule.

### 7.1. Metamorphic Testing When Full Expected Output Is Hard to Compute

For multi-key data, modify the input in a way whose effect on the output is known:

- Add a valid `PENDING` order: total `PAID` revenue **does not change**.
- Add a 100-cent `PAID` order to customer `ACME`: `ACME`'s total **increases by exactly 100** if there is no overflow, while other groups remain unchanged.
- Permute orders when aggregating by key: the totals map **does not change**.
- Add an unreferenced customer to the lookup table: current join results **do not change**.
- Replace `"acme"` with `" ACME "` in `customerId`: the normalized result **does not change** under the chosen contract.

This is a way to find bugs caused by wrong normalization, wrong group keys, or mistaken filters without writing hundreds of manual expected datasets.

## 8. How to Use the Stream API So Each Step Remains Independently Testable

Instead of putting all logic into one long lambda chain, call functions with clear descriptive names:

```java
List<OrderTransforms.RawOrder> input = List.of(
        new OrderTransforms.RawOrder("e1", " acme ", "12.30", "paid"),
        new OrderTransforms.RawOrder("e2", "acme", "3.00", "PENDING"),
        new OrderTransforms.RawOrder("e3", "beta", "7.00", "PAID"));

List<OrderTransforms.Order> clean = input.stream()
        .map(OrderTransforms::normalize)
        .flatMap(Optional::stream)
        .toList();

Map<String, Long> totals = OrderTransforms.paidTotalByCustomer(clean);
// {ACME=1230, BETA=700}
```

The snippet uses `Optional` from `java.util.Optional` and `Map` from `java.util.Map` (the corresponding imports are needed at the usage site). `.toList()` has been available since Java 16. Each function can be tested via explicit inputs; then add **a few integration tests** to confirm the order in which functions are wired together is correct. Dropping invalid rows via `.flatMap(Optional::stream)` is intentional in the example; in a real pipeline, collect rejection reasons, input/output counts, and handle quarantine according to business requirements.

**Separating transformation from orchestration:**

- `normalize`, `isPaidPositive`, `innerJoinCustomer`, `paidTotalByCustomer`: unit test with in-memory data, without a fake DB and without mocking `Stream` or `List`.
- Reading/decoding files, calling DBs, committing offsets, updating checkpoints, writing sinks: integration/contract tests with appropriate dependencies. These tasks have side effects and cannot be proven correct solely by unit tests of pure functions.
- In streaming applications, separate per-event computations from state management and watermark handling; test computations separately first, then test state transitions and runtime recovery logic.

## 9. Testing Transformations with Time or State Context

Having time windows, joins, or state does not mean the pure part cannot be separated. The key is **passing the required context via arguments**, avoiding reading from mutable sources inside the function.

### 9.1. Time Windows

For a fixed window `[10:00, 10:05)` in UTC, write a function taking `eventTime` and window specification, returning `windowStart`. Unit tests should check:

| `eventTime` UTC | Expected 5-Minute Window |
| --- | --- |
| `10:00:00.000` | `10:00` |
| `10:04:59.999` | `10:00` |
| `10:05:00.000` | `10:05` |
| `09:59:59.999` | `09:55` |

Late arrival time is a property of the source, watermark, and operational policy; the function assigning a record to a window only knows **event time**. To test late-event handling, you can write a pure function `isAcceptedLate(eventTime, watermark, allowedLateness)` and test at the boundaries, then verify state/sink updates at a higher layer. Avoid calling `Instant.now()` inside testable logic; pass a fixed `Instant` or `Clock` from outside.

### 9.2. Treating State as Input/Output Data

For a reducer, you can define:

```java
final class TotalReducer {
    record RunningTotal(long cents) {}

    static RunningTotal accumulate(RunningTotal oldState, long deltaCents) {
        return new RunningTotal(Math.addExact(oldState.cents(), deltaCents));
    }
}

// Unit test idea:
// accumulate(new RunningTotal(100), 250) == new RunningTotal(350)
// oldState remains RunningTotal(100)
```

The function above is pure because it takes the old state and returns a **new state**. Persisting state to RocksDB, Redis, checkpoints, or partitioning by key belongs to the orchestration layer. You still need to test restore, replay, duplicate events, checkpoints, and sink transactions; reducer unit tests do not replace those tests.

## 10. Common Mistakes

| Symptom | Why It Causes Problems | How to Fix |
| --- | --- | --- |
| Test runs through real files/DB to check normalize function | Depends on I/O, hard to isolate bugs | Call `normalize(raw)` directly with in-memory fixtures |
| Function takes a `List` and calls `sort()` in place | Mutates caller's input | Copy to a new list or use a stream and return a new result |
| `map()` makes HTTP calls or reads the clock | Result depends on external state | Pass needed data/time into the function; separate the adapter |
| Test uses production output as expected | Bugs in implementation also appear in oracle | Compute expected independently from business rules |
| Test asserts how many times `map()` was called instead of output | Tied to implementation details, fragile on refactoring | Verify values, cardinality, invariants, and contracted exceptions |
| Money uses `double`, compared with `==` | Binary rounding error; sums may depend on order | `long` cents / `BigDecimal` and explicit rounding rules |
| `parallelStream()` uses an unsynchronized shared accumulator | Race conditions, erratic results | Use proper collectors, avoid side effects; add concurrency tests if needed |
| Testing only normal inputs | Fails to catch null, overflow, duplicate, empty, boundary bugs | Add boundary cases and malformed data cases |
| Assuming every operation is order-independent | Join, top-N, sort, dedup picking “first record” can depend on order | Specify ordering or tie-breakers as part of the contract |
| Concluding pipeline is exactly-once because unit tests pass | Has not tested source/state/sink, retries, checkpoints | Write separate integration and failure-injection tests |

For joins, pay special attention to cardinality: if one customer code matches **multiple** records on the lookup side, an inner join in the relational model can multiply row counts. Using a `Map` implicitly enforces one value per key; uniqueness conditions and conflict handling must be defined **before** building the map. For deduplication, explicitly state whether to keep the first/last record or select by version/eventTime; permutation invariance no longer holds if “first” is the business rule.

## 11. Practice Exercises

**Exercise 1 — Testing a normalization function.** Write `canonicalSku(String)` under the contract: trim whitespace, uppercase with `Locale.ROOT`, reject blank strings. Write tests for `" ab-12 "`, `null`, whitespace, Unicode characters, and idempotence. Explain the difference between *rejecting* and *returning an empty string*.

**Exercise 2 — Testing grouping and aggregation.** Write `totalByCustomer(List<Order>)` taking only `PAID` orders; fixture must include at least two customers, a 0-cent record, a `PENDING` order, empty input, and an overflow case. Reverse input order to verify invariance.

**Exercise 3 — Testing an inner join.** Write a function joining orders with an immutable customer table. Test key present, key missing, empty table, unnormalized `customerId`, and keys with multiple values in source data. Explain how to record errors when customer data is duplicated.

**Exercise 4 — Testing transformations in streaming.** Separate `assignWindow(eventTime, windowSize)` from where watermarks are read. Use fixed `Instant` values to test timestamps right at the window boundary, 1 ms before, and 1 ms after. Then plan an integration test for checkpoints and late events.

## 12. Completion Checklist

- [ ] Each transform function has clear inputs/outputs, invalid-data contract, and ordering rules.
- [ ] Functions are tested directly without depending on real files/DB/network/clock.
- [ ] Unit tests have independent expected results, with at least one normal, empty, boundary, and appropriate invalid case.
- [ ] Tests ensure functions do not mutate inputs, are deterministic, and preserve relevant invariants.
- [ ] Monetary aggregation avoids rounding errors and explicitly specifies overflow, duplicate, and group key handling.
- [ ] Joins define cardinality and behavior for missing keys; windows clearly define event time, boundaries, and timezone.
- [ ] Tests exist for wiring pipeline steps together and integration tests cover I/O/state/checkpoint/sink where needed.

**Takeaway:** Independent testing of pure transformations helps catch data rule violations quickly and accurately. The greatest value comes from **clear contracts, small inputs, trustworthy expected results, and business-meaningful invariants**; once individual functions are verified, continue testing how they work together in a real pipeline.
