# Pipelines with Empty Sources, Nulls, Duplicates, and Boundary Data

## 1. Why design pipelines for anomalous data?

A data processing pipeline typically receives input from an API, file, database, message broker, or an upstream processing step. Real-world data can contain:

- A source with no records at all.
- A null or uninitialized source reference.
- A null element in the middle of a list.
- A record that exists, but has one or more null fields.
- Empty strings, whitespace-only strings, or malformed IDs.
- Two records sharing the same business key.
- Numbers near data-type limits where addition overflows.
- Timestamps on day, month, year boundaries, or daylight-saving transitions.
- Unicode data, differing precision/scale, or out-of-range values.

If a pipeline is only tested with small, complete, clean lists, these bugs often surface late in production. A reliable pipeline must **clearly define its data contract**, distinguish anomalous cases, enforce a consistent handling policy, and have tests proving boundary behavior.

This article belongs to the parent topic **"Testing and Optimization"**, covering **"Pipelines with Empty Sources, Nulls, Duplicates, and Boundary Data"**. The content uses Java 17+ and current Java APIs; the examples run standalone without a database or external libraries. The focus is on how to test and optimize pipelines according to data semantics rather than masking errors with default values.

### Learning objectives

1. Distinguish between a null source, empty source, null row, and null field.
2. Establish clear contracts for valid data, rejected data, and source-level errors.
3. Choose deterministic duplicate keys and duplicate-handling rules.
4. Handle integer boundaries, overflow, decimal precision, and temporal data.
5. Preserve result order and determinism.
6. Write a single-pass pipeline with appropriate complexity.
7. Test using boundary cases, invariants, and input variants.
8. Isolate single-record errors from errors that fail the entire batch.
9. Understand the limits of parallel processing and distributed deduplication.
10. Measure performance using representative data before optimizing.
11. Produce accepted/rejected reports to observe data source quality.
12. Build a runnable Java 17+ program with tests.

## 2. First: distinguish source states

Do not lump all "no data" cases into a single state.

| State | Example | Meaning | Contract to define |
| --- | --- | --- | --- |
| Null source | `source == null` | No collection to process | Usually a contract violation; throw an exception |
| Empty source | `source.isEmpty()` | Valid source with zero records | Return an empty result |
| Null row | List contains a null element | A record does not exist | Reject/skip with a reason |
| Null field | `row.id() == null` | Record exists but lacks a required field | Validate and reject, or apply a business rule |
| Blank field | `""` or whitespace-only string | String exists but has no meaningful content | Reject if field is required |
| Duplicate row | Two records with the same business key | Multiple records represent the same identifier | Apply the duplicate policy |
| Boundary value | `Long.MAX_VALUE` | Valid value at the data-type limit | Accept or reject per domain range |

**A null source and an empty source are not equivalent.** An API accepting `List<T>` may specify that null is a caller contract violation, whereas an empty list is a valid query result with zero rows. Silently converting null into an empty list can mask configuration bugs, mapping errors, or missing upstream data.

### 2.1. Conventions for the examples in this article

The demonstration program processes a list of measurements:

- Null source: throw `NullPointerException` with a clear message.
- Empty source: return an empty result, sum of 0, and absent min/max.
- Null record: reject with `NULL_RECORD`.
- Null ID: reject with `NULL_ID`.
- Empty/whitespace ID: reject with `BLANK_ID`.
- Null value: reject with `NULL_VALUE`.
- Duplicate ID: reject with `DUPLICATE_ID`.
- IDs are trimmed with `String.strip()`; comparison is case-sensitive.
- For valid duplicates, **the first valid record wins**.
- An invalid record does not claim an ID; a subsequent valid record is still accepted.
- `long` values are accepted across the full range; the sum uses `BigInteger` to avoid overflow.
- Results preserve input order and return unmodifiable lists.

This is an **intentional sample policy**, not a universal rule for every domain. Production pipelines must choose policies that match their data semantics.

## 3. Design the data contract before writing code

A pipeline should clearly describe its inputs, transformation steps, and outputs.

```text
Raw source
   |
   v
Source contract check
   |
   v
Record validation
   |
   v
Field normalization
   |
   v
Duplicate detection
   |
   v
Accepted records -----> Aggregate / transform
   |
   +-------------------> Rejected records + reasons
   |
   v
Immutable result / next stage
```

Step ordering matters greatly. For instance, if a record has a valid ID but a null value, should the pipeline mark that ID as already seen? In the sample policy, **validation happens before duplicate detection**. Thus, an invalid record does not cause a later valid record to be treated as a duplicate.

### 3.1. Source-level errors vs. record-level errors

There are two distinct error scopes:

**Source/batch-level errors** prevent the pipeline from continuing per contract, such as a null source, unreadable source, invalid schema, or failed transaction. These errors typically throw an exception or fail the batch.

**Record-level errors** affect only a single element, such as a null row, missing ID, null value, or duplicate key. If the business allows partial acceptance, the record can be placed in a rejected list while processing continues for other records.

Do not automatically turn every exception into a rejected row. Database connection failures, deserialization errors caused by schema mismatches, or programming bugs should not be swallowed like ordinary invalid records.

### 3.2. Reject with a reason, do not just filter out

Easy to write, hard to operate:

```java
List<Record> accepted = source.stream()
        .filter(Objects::nonNull)
        .filter(record -> record.id() != null)
        .toList();
```

This code silently drops null records and records missing an ID. After running, the system has no idea how many records were dropped, why they were dropped, or which data needs fixing.

A better testable/production pipeline returns all of:

- The list of valid records.
- The list of rejected records.
- The record's source position.
- A stable enum/code rejection reason.
- Needed aggregate metrics.

Do not log raw records if they contain PII or secrets; you can record the source index, reason, correlation ID, and an identifier protected according to policy.

### 3.3. Partial acceptance or all-or-nothing?

Both policies can be valid:

| Policy | Behavior | When to use |
| --- | --- | --- |
| Partial acceptance | Accept valid records, reject invalid ones, return report | Batch imports where lines can be processed independently |
| All-or-nothing | Commit only if every record is valid | Business transactions requiring atomicity |
| Quarantine | Route invalid records to a separate area | Data needs inspection/fixing/replay |
| Fail-fast | Stop immediately on severe contract violation | Untrusted schema/config/source |

If a batch is a financial transaction that must be atomic, do not take the partial-acceptance example from this article and apply it directly without business approval. Choosing the policy is part of the contract, not just a technical detail.

## 4. Nulls: test each layer separately

### 4.1. Null source

```java
List<Measurement> source = null;
process(source); // Example contract: throws NullPointerException
```

Fail fast at the boundary with `Objects.requireNonNull(source, "...")`. Do not wait until `source.size()` or an iterator triggers a cryptic NPE.

If the API is intended to treat null as empty, document it clearly in Javadoc and test it separately. Do not leave callers guessing.

### 4.2. Empty source

```java
Result result = process(List.of());

assert result.accepted().isEmpty();
assert result.rejected().isEmpty();
assert result.sum().equals(BigInteger.ZERO);
assert result.min().isEmpty();
assert result.max().isEmpty();
```

An empty source is a valid outcome. When there are no accepted records, min/max must express "no value", such as `OptionalLong.empty()`. Do not return 0 for min/max because 0 can be an actual data value.

### 4.3. Null row

```java
List<RawMeasurement> rows = Arrays.asList(
        new RawMeasurement("A", 10L),
        null,
        new RawMeasurement("B", 20L)
);
```

`List.of(...)` does not accept null elements; use `Arrays.asList` or a collection capable of holding nulls when building test fixtures like this.

A null row is not the same as a null field. In the report, distinguish `NULL_RECORD` from `NULL_ID` so upstream teams can fix the right layer.

### 4.4. Null fields and blank fields

```java
new RawMeasurement(null, 10L);  // null ID
new RawMeasurement("   ", 10L); // blank ID
new RawMeasurement("A", null);  // null value
new RawMeasurement("A", 0L);    // zero is a valid value in the demo
```

Do not use `Objects.toString(value, "0")` or `Optional.ofNullable(value).orElse(0L)` to silently turn null into 0 unless the domain specifies it. Null can mean missing data, not yet computed, not applicable, or an upstream bug; these meanings are distinct.

### 4.5. Distinguishing null, empty, and whitespace in Strings

- `null`: no String object.
- `""`: String of length 0.
- `" "`: contains a space character.
- `"\t\n"`: contains whitespace characters.
- `" A "`: has content surrounded by whitespace.

`String.isBlank()` checks whether a string is empty or contains only whitespace. `String.strip()` removes leading and trailing whitespace according to Java's Unicode definition. These APIs have been available since Java 11.

In the demo, `strip()` is applied and then `isEmpty()` is checked. Do not mechanically trim every text field: whitespace can be significant in passwords, opaque identifiers, user content, or protocol payloads.

## 5. Duplicates: define identity and policy clearly

Deduplication is not as simple as calling `distinct()`. First, you must answer: **by what criteria are two records considered the same record?**

### 5.1. Choosing the duplicate key

Example:

```java
record CustomerEvent(
        String eventId,
        String customerId,
        long sequence,
        String payload) {}
```

If `eventId` is the unique event identity, deduplicate by `eventId`. Deduplicating by `customerId` could accidentally drop distinct events for the same customer. Do not rely on full-record equality if business identity is defined by a single field.

### 5.2. Normalize keys before comparing

In the demo, `" A "` and `"A"` both normalize to `"A"`, so they are duplicates. `"a"` remains a distinct key because the policy is case-sensitive.

If the business requires case-insensitivity, define it explicitly and use locale-independent normalization, such as `toUpperCase(Locale.ROOT)` or `toLowerCase(Locale.ROOT)`. Do not use the server's default locale to build keys, as results may vary across environments.

For Unicode IDs, Unicode normalization (e.g., NFC) may be needed if two strings can represent the same characters with different code-point sequences. Apply this only when the identifier contract requires it; do not normalize arbitrary payloads.

### 5.3. Common duplicate policies

| Policy | Outcome | Question to decide |
| --- | --- | --- |
| First valid wins | Keep the first valid record | Is source ordering reliable? |
| Last valid wins | Keep the last valid record | Should the original or last position be preserved? |
| Reject all duplicates | If a key repeats, drop the whole group | Does the first record also need rejecting once a repeat is detected? |
| Aggregate | Merge records with the same key | Is the merge operation associative/commutative? |
| Conflict | Duplicates with differing payloads are errors | Which source/version needs reconciliation? |

No single policy fits all data. For event ingestion, first-wins may fit if the source has a reliable ordering; for snapshot imports, last-wins may be right if there is clear version/time ordering.

### 5.4. Duplicate checks must happen after validation

Suppose the input is:

```text
index 0: ID=A, value=null
index 1: ID=A, value=10
```

If duplicate detection runs before validation and marks ID `A` at index 0, the valid record at index 1 will be rejected. In this example, an invalid record does not claim a key; the valid record at index 1 is accepted.

If the business requires any occurrence of a repeated key to reject the entire group, a different design is needed, possibly requiring two passes or grouping. That policy cannot be achieved with single-pass first-valid-wins without changing the logic.

### 5.5. Why stream distinct may not be enough

```java
source.stream().distinct().toList();
```

`distinct()` relies on the object's `equals/hashCode`. It does not inherently know which business key to deduplicate on. Records with different fields but the same ID might not be eliminated. Overriding `equals` solely by ID to serve one pipeline can also cause unwanted side effects elsewhere in the domain.

Using a `Set` keyed by the business key usually expresses the policy more clearly.

## 6. Boundary data: valid values at limits and out-of-bounds values

### 6.1. Integer and Long

Values to test:

| Type | Minimum value | Maximum value |
| --- | ---: | ---: |
| `int` | `Integer.MIN_VALUE` | `Integer.MAX_VALUE` |
| `long` | `Long.MIN_VALUE` | `Long.MAX_VALUE` |

Do not test only 0, 1, and -1. Overflow bugs often surface only near the limits.

```java
long max = Long.MAX_VALUE;
long overflow = max + 1;
System.out.println(overflow);
```

Primitive `long` addition **wraps around** in two's complement; it does not throw an exception on overflow. If overflow must be an error:

```java
long total = Math.addExact(a, b);
```

If the sum can exceed `long` range while remaining a valid result, use `BigInteger`:

```java
BigInteger total = BigInteger.valueOf(a)
        .add(BigInteger.valueOf(b));
```

The demo chooses `BigInteger` for an exact sum without having to reject a batch merely because the aggregate exceeds `long`.

### 6.2. Decimals and currency

For data requiring exact decimal numbers, test `BigDecimal` for both value and scale:

```java
BigDecimal a = new BigDecimal("10.20");
BigDecimal b = new BigDecimal("10.2");

System.out.println(a.compareTo(b) == 0); // true
System.out.println(a.equals(b));         // false
```

`compareTo` compares numerical value; `equals` also considers scale. If scale is part of the contract (e.g., 2 decimal places for currency), test exact scale. Avoid `new BigDecimal(0.1)` because `double` already holds an approximate binary representation; use strings or integer minor units per domain rules.

Check:
- Values 0 and -0 if the source format distinguishes them.
- Negative/positive values near precision limits.
- Scales smaller than, equal to, and larger than the allowed scale.
- Rounding/truncation per business policy.
- Malformed decimal strings, exponents, or locale-specific decimal separators.
- Values exceeding database column precision.

### 6.3. Dates and times

Useful boundaries:

- Last day of a month and first day of the next month.
- Leap years: Feb 29 and non-leap years.
- End of year / start of year.
- Midnight and end of day.
- Timestamps with fractional seconds near storage precision.
- Time zone transitions and DST gaps/overlaps when the domain is zone-aware.
- Values outside the range supported by the database or protocol.

Use `LocalDate` for calendar dates, `Instant` for absolute points in time, `OffsetDateTime` when an offset is needed, and `ZonedDateTime` when zone rules are needed. Do not convert `LocalDateTime` into `Instant` without a zone policy.

### 6.4. Strings, Unicode, and size limits

Test these cases:
- Empty strings, whitespace-only, leading/trailing spaces.
- Strings at the exact length limit and one character over.
- Vietnamese characters with diacritics.
- Supplementary Unicode characters using surrogate pairs.
- Two visually equivalent Unicode encodings.
- Control characters and characters disallowed by the protocol.

Do not truncate strings by byte count if the limit is defined in Unicode code points or UTF-16 units. Identify the limit unit before validating.

### 6.5. Out-of-range parsing

When receiving numeric strings:

```java
long value = Long.parseLong(input);
```

`Long.parseLong` throws `NumberFormatException` if the input is null, empty, malformed, or outside `long` range. Categorize parse failures clearly. Do not catch the exception and default to 0.

If input is JSON, distinguish an absent field from a field with value `null` and a field with value `0`. The deserialization layer must preserve this distinction if the business requires it.

## 7. Single-pass pipeline: validation, normalization, dedup, and aggregation

An efficient implementation for small/medium lists:

1. Verify source is non-null.
2. Iterate over each element once.
3. Validate the record and required fields.
4. Normalize the business key per contract.
5. Check for duplicate keys using a `Set`.
6. If valid and unseen, add to accepted.
7. Update aggregates in the same pass.
8. If invalid/duplicate, append a rejection with its reason.
9. Return an immutable result.

Expected complexity:
- Time: `O(n)` with a `HashSet` having proper hash distribution.
- Space: `O(u + r)`, where `u` is the number of accepted unique keys and `r` is the number of rejected rows.

The accepted list preserves source order because the code appends in input order; `HashSet` is used only for lookup, not to produce output.

### 7.1. Why not use indexed get on any List?

`ArrayList.get(index)` has near-constant access cost, whereas `LinkedList.get(index)` must traverse nodes. A loop `for (int i=0; i<list.size(); i++) list.get(i)` on a `LinkedList` can degrade to `O(n²)`.

Using enhanced-for/iterator as in the example provides linear traversal for both `ArrayList` and `LinkedList`.

### 7.2. Avoid creating unnecessary intermediate collections

A chain like `filter().map().distinct().sorted().collect()` can allocate extra objects/collections and perform multiple passes. The Stream API remains very useful when a pipeline is clear and profiling confirms efficiency; however, when stateful deduplication, rejection diagnostics, and aggregation are needed in one pass, an explicit loop can be simpler and more efficient.

Do not optimize based solely on line count. Measure on a representative dataset.

## 8. Complete Java 17+ program

The example uses a measurement pipeline. Chosen policies:

- Null source is a contract violation.
- Empty source is a valid outcome.
- Null rows/fields and blank IDs are rejected.
- IDs are stripped and case-sensitive.
- First valid duplicate wins.
- Invalid rows do not claim duplicate keys.
- `Long.MIN_VALUE` and `Long.MAX_VALUE` are accepted.
- Sum uses `BigInteger`.
- Accepted/rejected lists are immutable.
- Source index is zero-based.

Create **`DataPipelineDemo.java`**:

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalLong;
import java.util.Set;

public class DataPipelineDemo {
    record RawMeasurement(String id, Long value) {}

    record Measurement(String id, long value, int sourceIndex) {}

    enum RejectReason {
        NULL_RECORD,
        NULL_ID,
        BLANK_ID,
        NULL_VALUE,
        DUPLICATE_ID
    }

    record RejectedRow(
            int sourceIndex,
            String id,
            RejectReason reason) {}

    record Result(
            List<Measurement> accepted,
            List<RejectedRow> rejected,
            BigInteger sum,
            OptionalLong min,
            OptionalLong max) {
        Result {
            accepted = List.copyOf(accepted);
            rejected = List.copyOf(rejected);
            Objects.requireNonNull(sum);
            Objects.requireNonNull(min);
            Objects.requireNonNull(max);
        }
    }

    static Result process(List<RawMeasurement> source) {
        Objects.requireNonNull(source, "source must not be null");

        List<Measurement> accepted = new ArrayList<>();
        List<RejectedRow> rejected = new ArrayList<>();
        Set<String> seenIds = new HashSet<>();

        BigInteger sum = BigInteger.ZERO;
        long min = Long.MAX_VALUE;
        long max = Long.MIN_VALUE;
        int index = 0;

        for (RawMeasurement row : source) {
            int sourceIndex = index++;

            if (row == null) {
                rejected.add(new RejectedRow(
                        sourceIndex, null, RejectReason.NULL_RECORD));
                continue;
            }

            if (row.id() == null) {
                rejected.add(new RejectedRow(
                        sourceIndex, null, RejectReason.NULL_ID));
                continue;
            }

            String id = row.id().strip();
            if (id.isEmpty()) {
                rejected.add(new RejectedRow(
                        sourceIndex, id, RejectReason.BLANK_ID));
                continue;
            }

            if (row.value() == null) {
                rejected.add(new RejectedRow(
                        sourceIndex, id, RejectReason.NULL_VALUE));
                continue;
            }

            if (!seenIds.add(id)) {
                rejected.add(new RejectedRow(
                        sourceIndex, id, RejectReason.DUPLICATE_ID));
                continue;
            }

            long value = row.value();
            accepted.add(new Measurement(id, value, sourceIndex));

            sum = sum.add(BigInteger.valueOf(value));
            min = Math.min(min, value);
            max = Math.max(max, value);
        }

        return new Result(
                accepted,
                rejected,
                sum,
                accepted.isEmpty()
                        ? OptionalLong.empty()
                        : OptionalLong.of(min),
                accepted.isEmpty()
                        ? OptionalLong.empty()
                        : OptionalLong.of(max));
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void expectThrows(
            Class<? extends Throwable> type,
            Runnable action,
            String label) {
        try {
            action.run();
        } catch (Throwable error) {
            if (type.isInstance(error)) {
                return;
            }
            throw new AssertionError(
                    label + ": wrong exception " + error, error);
        }

        throw new AssertionError(
                label + ": expected " + type.getSimpleName());
    }

    static void runTests() {
        // 1. Null source violates the method contract.
        expectThrows(
                NullPointerException.class,
                () -> process(null),
                "null source is distinct from empty source");

        // 2. Empty source is valid and has no min/max.
        Result empty = process(List.of());
        check(empty.accepted().isEmpty(), "empty accepted");
        check(empty.rejected().isEmpty(), "empty rejected");
        check(empty.sum().equals(BigInteger.ZERO), "empty sum");
        check(
                empty.min().isEmpty() && empty.max().isEmpty(),
                "empty bounds");

        // 3. Mixed records cover null, blank, duplicate and boundaries.
        List<RawMeasurement> mixed = Arrays.asList(
                null,
                new RawMeasurement(null, 1L),
                new RawMeasurement("  ", 2L),
                new RawMeasurement("bad-value", null),
                new RawMeasurement(" A ", 7L),
                new RawMeasurement("A", 99L),
                new RawMeasurement("B", Long.MIN_VALUE),
                new RawMeasurement("C", Long.MAX_VALUE),
                new RawMeasurement("a", 3L)
        );

        Result result = process(mixed);

        check(result.accepted().size() == 4, "accepted count");
        check(result.rejected().size() == 5, "rejected count");
        check(result.accepted().get(0).id().equals("A"), "trimmed id");
        check(result.accepted().get(0).value() == 7L, "first valid wins");
        check(result.accepted().get(0).sourceIndex() == 4, "source index");
        check(
                result.accepted().get(1).value() == Long.MIN_VALUE,
                "long min");
        check(
                result.accepted().get(2).value() == Long.MAX_VALUE,
                "long max");
        check(result.accepted().get(3).id().equals("a"), "case-sensitive ids");

        check(
                result.sum().equals(BigInteger.valueOf(9L)),
                "overflow-safe sum");
        check(
                result.min().orElseThrow() == Long.MIN_VALUE,
                "minimum");
        check(
                result.max().orElseThrow() == Long.MAX_VALUE,
                "maximum");

        check(
                result.rejected().get(0).reason() == RejectReason.NULL_RECORD,
                "null record");
        check(
                result.rejected().get(1).reason() == RejectReason.NULL_ID,
                "null id");
        check(
                result.rejected().get(2).reason() == RejectReason.BLANK_ID,
                "blank id");
        check(
                result.rejected().get(3).reason() == RejectReason.NULL_VALUE,
                "null value");
        check(
                result.rejected().get(4).reason() == RejectReason.DUPLICATE_ID,
                "duplicate");

        // 4. An invalid row must not reserve an ID.
        Result invalidThenValid = process(Arrays.asList(
                new RawMeasurement("X", null),
                new RawMeasurement("X", 10L)
        ));
        check(
                invalidThenValid.accepted().size() == 1,
                "invalid row does not reserve id");
        check(
                invalidThenValid.accepted().get(0).value() == 10L,
                "valid after invalid");

        // 5. Aggregate can exceed long without wrapping.
        Result overflowSafe = process(List.of(
                new RawMeasurement("max", Long.MAX_VALUE),
                new RawMeasurement("one", 1L)
        ));
        check(
                overflowSafe.sum().equals(
                        BigInteger.valueOf(Long.MAX_VALUE)
                                .add(BigInteger.ONE)),
                "sum exceeds long without overflow");

        // 6. Returned collections cannot be modified.
        expectThrows(
                UnsupportedOperationException.class,
                () -> result.accepted().add(
                        new Measurement("Z", 1L, 99)),
                "accepted list immutable");
        expectThrows(
                UnsupportedOperationException.class,
                () -> result.rejected().clear(),
                "rejected list immutable");

        System.out.println("nullSourceRejected=true");
        System.out.println("emptySourceAccepted=0");
        System.out.println("accepted=" + result.accepted().size());
        System.out.println("rejected=" + result.rejected().size());
        System.out.println("firstValidDuplicatePolicy=first-wins");
        System.out.println("normalizedId=A");
        System.out.println("sum=" + result.sum());
        System.out.println("min=" + result.min().orElseThrow());
        System.out.println("max=" + result.max().orElseThrow());
        System.out.println("longOverflowSafe=true");
        System.out.println("immutableResults=true");
        System.out.println("ALL CHECKS PASSED");
    }

    public static void main(String[] args) {
        runTests();
    }
}
```

Compile and run with JDK 17+:

```bash
javac DataPipelineDemo.java
java DataPipelineDemo
```

Verified stdout:

```text
nullSourceRejected=true
emptySourceAccepted=0
accepted=4
rejected=5
firstValidDuplicatePolicy=first-wins
normalizedId=A
sum=9
min=-9223372036854775808
max=9223372036854775807
longOverflowSafe=true
immutableResults=true
ALL CHECKS PASSED
```

### 8.1. Design explanation

`RawMeasurement` holds a nullable ID and value. Using `Long` instead of primitive `long` allows representing null from the source.

`Measurement` is a valid record after normalizing the ID. `sourceIndex` allows tracing back to the position in the input batch.

`RejectReason` is an enum so downstream code can aggregate statistics or handle rejections by stable codes. Avoid storing arbitrary exception messages as reason codes.

`HashSet` stores seen IDs. `seenIds.add(id)` returns `true` on the first occurrence and `false` if the ID has already appeared. `HashSet` is used solely for lookup; the accepted list is appended in input order.

`BigInteger` adds accurately across the full `long` range. `OptionalLong` represents absent min/max when the accepted list is empty.

`List.copyOf` creates lists that cannot be modified externally. The elements in the example are immutable records with immutable fields.

### 8.2. Why does the loop use enhanced-for?

Enhanced-for uses an iterator. For a `List` like `LinkedList`, it avoids repeated `get(index)` calls that could increase complexity to `O(n²)`. The `index` variable is used only to record the source position, not for indexed list access.

### 8.3. Why not parallelStream?

The first-valid-wins policy depends on source order. Sharing a `HashSet` in a parallel stream is unsafe; using a concurrent set can make the winning record depend on thread timing. If parallelism is needed, partitioning and merge policies must be designed so the outcome remains deterministic.

## 9. Test matrix for empty sources, nulls, duplicates, and boundaries

A test matrix should record the input, expected behavior, and rationale. Example:

| Category | Input | Expected outcome |
| --- | --- | --- |
| Null source | source = null | Throws exception per contract |
| Empty source | empty list | accepted/rejected empty, sum 0, min/max empty |
| Null row | null element | Reject `NULL_RECORD` |
| Null ID | record.id null | Reject `NULL_ID` |
| Blank ID | `""`, `" "`, `"\t"` | Reject `BLANK_ID` |
| Null value | value null | Reject `NULL_VALUE` |
| Zero | value = 0 | Accept if domain allows |
| Negative | value < 0 | Accept/reject per domain range |
| Duplicate exact | same ID twice | Per duplicate policy |
| Duplicate normalized | `" A "` and `"A"` | Duplicate in demo |
| Case variant | `"A"` and `"a"` | Distinct in demo |
| Invalid then valid | ID X/null value, then X/10 | Valid record accepted |
| Long lower bound | `Long.MIN_VALUE` | No overflow on read |
| Long upper bound | `Long.MAX_VALUE` | No overflow on read |
| Aggregate overflow | `Long.MAX_VALUE + 1` | `BigInteger` preserves exact value |
| No accepted rows | all rows rejected | min/max empty, sum 0 |
| Result immutability | modify accepted/rejected | `UnsupportedOperationException` |

Do not check only accepted/rejected counts. Verify **which records** were accepted, **which records** were rejected, and their corresponding reasons and indices.

### 9.1. Duplicate tests must verify ordering

With first-valid-wins:

```text
[A:10, A:20] -> keeps A:10
[A:20, A:10] -> keeps A:20
```

Two inputs with the same set of records in different orders can produce different results. This is the policy's semantics and must be tested explicitly. If results must be independent of input order, use a deterministic tie-breaker like version or event timestamp rather than letting thread scheduling decide.

### 9.2. Testing aggregate boundaries

With primitive `long`:

```java
long a = Long.MAX_VALUE;
long b = 1L;
long total = Math.addExact(a, b); // ArithmeticException
```

If using `Math.addExact`, tests must verify that overflow is reported per contract. If using `BigInteger` as in the demo, tests must verify sums larger than `Long.MAX_VALUE` are preserved intact.

### 9.3. Testing empty and null separately

Do not write a single "no data" test and pass both null and empty. The two states may carry different operational meanings. Test them separately to prevent silent contract changes.

## 10. Property-based and invariant testing

Beyond fixed examples, a pipeline can check invariants that must always hold for any input.

### 10.1. Unique accepted IDs

After normalization:

```java
Set<String> ids = new HashSet<>();
for (Measurement row : result.accepted()) {
    check(ids.add(row.id()), "accepted IDs must be unique");
}
```

### 10.2. Accepted/rejected must account for all input

If the policy classifies every source position exactly once:

```text
acceptedCount + rejectedCount == sourceCount
```

No record disappears from the report. If the pipeline has additional states like ignored or deferred, include them in separate accounting so the total still matches.

### 10.3. Aggregate must match accepted rows

```java
BigInteger expected = result.accepted().stream()
        .map(row -> BigInteger.valueOf(row.value()))
        .reduce(BigInteger.ZERO, BigInteger::add);

check(expected.equals(result.sum()), "aggregate invariant");
```

This is an independent check comparing the pipeline's aggregate against a reference calculation. Even if the main implementation uses a loop, the test can use a different expression to reduce the risk of repeating the same bug.

### 10.4. Stability and determinism

Given the same input and policy, results must remain identical:
- accepted IDs/order.
- rejected indices/reasons.
- aggregate.
- min/max.
- normalized keys.

If results vary between runs, inspect `HashMap` iteration order, parallel processing, current time, default locale, random values, or external state.

### 10.5. Metamorphic tests

You can verify relations when transforming inputs:

- Appending a null row: accepted stays unchanged, rejected increases by one with `NULL_RECORD`.
- Appending a valid duplicate at the end: accepted stays unchanged, rejected increases by one with `DUPLICATE_ID`.
- Appending a valid record with a new ID: accepted increases by one and aggregate changes by that exact value.
- Appending an invalid record with an ID matching a valid record: per demo policy, it is rejected by validation and does not replace the valid record.
- Swapping the order of two duplicates: first-wins picks the record appearing earlier in the new order.

These invariants often uncover bugs missed by a handful of example tests.

## 11. Integrating with a test framework

The demo program uses custom assertions so it runs on JDK 17+ without dependencies. In real projects, each case can be turned into unit tests using the project's maintained test framework compatible with the target JDK.

Split tests by responsibility:
- `process_nullSource_throws`.
- `process_emptySource_returnsEmptyResult`.
- `process_nullRow_recordsRejectReason`.
- `process_duplicateId_keepsFirstValidRecord`.
- `process_longBoundaries_usesExactAggregate`.
- `process_resultLists_areImmutable`.

Each test should verify one primary behavior. When a failure occurs, the test name and assertion should pinpoint which policy was violated.

### 11.1. Unit tests do not replace integration tests

Unit tests verify pipeline logic with controlled inputs. Integration tests must verify real boundaries:
- How the database returns nulls, duplicates, or numeric boundaries.
- How the JSON/CSV parser distinguishes missing/null/empty.
- Whether message broker redelivery produces duplicates.
- Transaction commit/rollback when a batch partially fails.
- Encoding, timezone, and decimal scale of external sources.

If the source is a database, test queries and ordering must be deterministic. If the source does not guarantee order, first-wins may be non-deterministic across queries; a tie-breaker such as sequence/version is needed.

### 11.2. Fixtures must allow nulls

`List.of` does not permit null elements. For tests needing null rows, use `Arrays.asList` or an appropriate mutable list. This small detail often prevents tests from constructing the intended case.

### 11.3. Do not rely on Java assert for default testing

The Java `assert` keyword only executes when the JVM enables assertions with `-ea`. The demo uses a `check` helper throwing `AssertionError` so all tests always run when invoking `java DataPipelineDemo`. In JUnit or a similar test framework, use the framework's assertion APIs.

## 12. Optimizing pipelines properly

### 12.1. Single-pass traversal

When possible, validate, normalize, deduplicate, and aggregate within the same loop. Avoid:
1. Iterating to filter.
2. Iterating again to normalize.
3. Iterating again to distinct.
4. Iterating again to aggregate.
5. Iterating again to compute statistics.

Multiple passes are not always wrong—sometimes they are required for all-or-nothing or sort/group policies—but there should be a reason.

### 12.2. Choose data structures based on semantics

| Need | Suitable structure |
| --- | --- |
| Check if key was seen | `HashSet` |
| Map key → winning record | `HashMap`/`LinkedHashMap` depending on order requirements |
| Keep accepted in input order | `ArrayList` appended during traversal |
| Queue with backpressure | `BlockingQueue` or appropriate reactive mechanism |
| Large integer sum | `BigInteger` |
| Exact decimal numbers | `BigDecimal` |
| Potentially absent min/max | `OptionalLong` or `Optional<T>` |

Do not use `TreeSet` solely for deduplication if sorting is not required; operations are typically `O(log n)` rather than `HashSet`'s expected `O(1)`. However, if sorted order is a real requirement, `TreeSet` or sorting may be more appropriate.

### 12.3. Pre-size only with a reliable estimate

If the source has a known, reasonable size, `ArrayList`/`HashSet` can be initialized with an appropriate capacity to reduce resizing. Do not allocate a huge array just because metadata reports a potentially large batch; over-pre-sizing increases memory pressure.

Capacity optimization should account for load factor, actual unique key count, and heap budget. Without metrics, start with defaults and measure.

### 12.4. Avoid unnecessary object creation

Rejection/measurement objects clarify diagnostics, though at very high throughput they can increase allocation. Before removing them:
- Measure allocation rate with a profiler/JFR.
- Determine whether the report needs record-level details or just reason counts.
- If only counts are needed, consider a metrics-only mode.
- If quarantine/replay is needed, retain sufficient record information per policy.

Do not sacrifice data diagnosability just to save a few objects without measuring first.

### 12.5. Use primitive specialization when backed by evidence

Primitive collections or specialized libraries can reduce boxing, but only add dependencies if a bottleneck has been measured. In the demo, `Long` is a wrapper because it must represent null. If the schema guarantees non-null, a validated layer can use primitive `long`.

### 12.6. Avoid sorting if unnecessary

If the goal is merely keeping the first record in input order, a `HashSet` + append list suffices. Sorting the entire input before deduplication increases time and memory, and can alter semantics. Sort only when the domain requires a specific order.

## 13. Parallel and distributed pipelines

### 13.1. Stateful deduplication is not automatically parallel-safe

This pattern is unsafe when sharing a mutable `Set` in a parallel stream:

```java
Set<String> seen = new HashSet<>();

source.parallelStream()
        .filter(row -> seen.add(row.id()))
        .toList();
```

`HashSet` is not thread-safe. Even if replaced with a concurrent set, the winning record can depend on thread scheduling and no longer follow first-wins in input order.

### 13.2. When parallelism is needed, partition and merge deterministically

A general approach:

1. Normalize and validate within each partition.
2. Compute the duplicate key along with the source sequence/index.
3. Group by key.
4. Select the winner using a deterministic comparator, such as lowest sequence or latest version.
5. Merge results and sort in the required output order.
6. Compute aggregates using associative, overflow-safe operations.

Account for memory and shuffle costs; parallel is not faster than a linear loop by default.

### 13.3. Deduplicating across multiple batches

A `HashSet` inside a single `process` call only deduplicates within that batch. If the same event ID arrives in the next batch, a new pipeline run will not know about it.

Ways to handle this:
- Persistent unique constraint in the database.
- Idempotency keys stored for the business retention period.
- A durable deduplication store.
- Windowed deduplication if the domain only requires uniqueness within a time window.
- Partition key + sequence if the source is ordered and has a clear contract.

Do not claim "deduplicated" if deduplication actually happens only within a single batch.

### 13.4. Idempotency and duplicates are related but distinct issues

Duplicate detection spots the same identity appearing multiple times. Idempotency ensures re-running the same operation does not produce repeated side effects. A pipeline can deduplicate input and still create duplicate output if a database write is retried after a timeout. Use appropriate idempotency keys, unique constraints, or transactions at the side-effect boundary.

### 13.5. Backpressure and bounded memory

If the source exceeds RAM:
- Read in pages/batches or stream with backpressure.
- Do not materialize the entire source unnecessarily.
- Keep deduplication state scoped to business needs; if global, that state can also grow very large.
- Write accepted/rejected batches with clear transactions and retries.
- Ensure batch retries do not duplicate side effects.
- Monitor queue depth and processing lag.

Chunking reduces memory for records, but does not by itself solve global deduplication if a `Set` still has to hold every seen key.

## 14. Common mistakes and how to avoid them

### Mistake 1. Treating a null source and an empty source as identical

Can mask upstream errors. **Fix:** define null as an exception or empty per API contract and test separately.

### Mistake 2. Using List.of to build fixtures containing null

`List.of` throws `NullPointerException` immediately when creating the fixture. **Fix:** use `Arrays.asList` or an appropriate collection.

### Mistake 3. Filtering null rows without recording them

Records vanish from the report. **Fix:** reject with a reason and source index.

### Mistake 4. Coercing null fields to default values

Null can signify missing data. **Fix:** validate, or apply defaults only when allowed by business rules.

### Mistake 5. Using isEmpty instead of isBlank

Strings containing only spaces/tabs pass the check. **Fix:** use `strip`/`isBlank` when the contract treats whitespace-only as blank.

### Mistake 6. Trimming every String

Can alter payloads, passwords, or opaque identifiers. **Fix:** normalize only fields with explicit rules.

### Mistake 7. Using the default locale to lowercase IDs

Results can differ across environments. **Fix:** use `Locale.ROOT` if the policy is truly case-insensitive.

### Mistake 8. Deduplicating by full-record equality

Records with the same business ID but different fields may fail to be treated as duplicates. **Fix:** use an explicit business key.

### Mistake 9. Deduplicating before validation

An invalid record can claim a key and cause a later valid record to be dropped. **Fix:** define stage ordering per policy; the demo validates first.

### Mistake 10. Not defining first-wins/last-wins

Results depend on implementation or unexpected input order. **Fix:** document the policy and test with reversed input order.

### Mistake 11. Using HashSet iteration to produce output

`HashSet` makes no guarantee about input-order output. **Fix:** keep accepted records in a list or ordered collection per contract.

### Mistake 12. Using parallelStream with a mutable HashSet

Data races and nondeterministic winners. **Fix:** use a sequential pipeline or design deterministic partitioning and merging.

### Mistake 13. Using get(i) on a LinkedList

Can turn the loop into `O(n²)`. **Fix:** use an iterator or enhanced-for.

### Mistake 14. Adding longs without overflow checks

Primitive overflow does not throw automatically. **Fix:** `Math.addExact` or `BigInteger`.

### Mistake 15. Using double for currency

Binary floating point cannot accurately represent many decimal fractions. **Fix:** `BigDecimal` or integer minor units.

### Mistake 16. Returning min/max = 0 when there are no records

0 can be real data. **Fix:** `OptionalLong.empty` or `Optional.empty`.

### Mistake 17. Not keeping source indices

Makes it hard to trace bad data in files or batches. **Fix:** store index, line number, offset, or source correlation ID.

### Mistake 18. Catching every exception and continuing

Can mask bugs, lost connections, or infrastructure failures. **Fix:** only convert classified record-level errors into rejections; propagate batch/system errors.

### Mistake 19. Testing only the accepted count

The wrong records might be kept while the count still matches. **Fix:** assert identity, value, source index, rejection reason, and order.

### Mistake 20. Testing only one duplicate order

First-wins and last-wins can produce the same result in one case. **Fix:** test reversed order and test invalid-before-valid.

### Mistake 21. Deduplicating within one batch while assuming it is global

Duplicates in subsequent batches slip through. **Fix:** persistent idempotency/deduplication state matching the scope.

### Mistake 22. Chunking while resetting the seen set per chunk

Duplicates across two chunks go undetected. **Fix:** maintain state across the proper window/global scope or use durable storage.

### Mistake 23. Using timestamp as a tie-breaker without handling ties

Two events with the same timestamp still have no deterministic order. **Fix:** add a sequence number or stable secondary key.

### Mistake 24. Benchmarking with a single System.nanoTime

JIT warmup, GC, and other host processes can skew measurements. **Fix:** use a benchmark framework like JMH with multiple forks/warmups and representative datasets.

### Mistake 25. Optimizing before profiling

May optimize something that is not the bottleneck. **Fix:** measure CPU, allocation, GC, I/O, and latency first.

## 15. Measuring performance and verifying optimizations

A pipeline needs evaluation for both correctness and performance. A meaningful benchmark should vary data characteristics:

- Small/medium/large batches.
- Rates of null rows and null fields.
- Low/high duplicate rates.
- Short/long IDs and varying hash distributions.
- Mostly valid records vs. mostly rejected records.
- Normal and boundary numeric values.
- `ArrayList` and `LinkedList` if the API accepts both.
- Cold start and steady state.

### 15.1. Metrics to track

| Metric | Meaning |
| --- | --- |
| Input rows/sec | Read/processing rate |
| Accepted rows/sec | Valid record throughput |
| Rejected rows by reason | Data quality and upstream issues |
| Duplicate rate | Rate of repeated events/records |
| p50/p95/p99 latency | Percentile latency |
| Allocation rate | Bytes/objects allocated |
| GC pause/time | Garbage collection overhead |
| Heap/retained set size | Memory held by deduplication state and output |
| Queue depth/lag | Backpressure and pipeline delay |

Do not look solely at average total time. p99 can suffer due to batches with large duplicate state or inputs with long strings.

### 15.2. JMH and profiling

Use JMH to microbenchmark choices like loops vs. streams, `HashSet` sizing, normalization, or aggregation strategies. Benchmarks should include warmup, measurement iterations, and forks; do not write a single `nanoTime` loop and draw production conclusions.

Use Java Flight Recorder (JFR) or an appropriate profiler to locate allocations, CPU hot spots, lock contention, and GC. Microbenchmarks do not replace integration/performance tests in the deployment environment.

### 15.3. Optimizations must preserve the contract

After changing an implementation, re-run:
- Null/empty tests.
- Duplicate policy tests.
- Boundary/overflow tests.
- Ordering/determinism tests.
- Rejection accounting tests.
- Immutability tests.
- Idempotency tests if side effects exist.

If an optimization changes the winner or drops a rejection, that is a behavior change rather than an equivalent optimization.

## 16. Practice exercises and answers

**Exercise 1.** How do a null source and an empty source differ?  
**Answer:** A null source has no collection and usually violates the contract; an empty source is a valid collection with zero elements.

**Exercise 2.** Why can `List.of(null)` not be used to create a test fixture?  
**Answer:** `List.of` does not allow null elements and throws `NullPointerException` immediately upon list creation.

**Exercise 3.** How does a null row differ from a null field?  
**Answer:** A null row is a non-existent element; a null field is an existing record missing a value.

**Exercise 4.** Why should there be a `RejectReason` enum?  
**Answer:** Stable reason codes aid reporting, testing, and upstream handling without parsing exception messages.

**Exercise 5.** If IDs are stripped, are `" A "` and `"A"` duplicates?  
**Answer:** Yes, under the demo policy, because both normalize to `A`.

**Exercise 6.** Are `"A"` and `"a"` duplicates in the demo?  
**Answer:** No; the policy is case-sensitive.

**Exercise 7.** A record with ID=`X` and null value appears before a record with ID=`X` and value=`10`. Which record is accepted?  
**Answer:** The second record, because validation occurs before deduplication and invalid records do not claim IDs.

**Exercise 8.** Does first-valid-wins depend on input order?  
**Answer:** Yes. Reordering valid duplicates can change which record wins.

**Exercise 9.** Does `HashSet` preserve input order?  
**Answer:** It has no ordering contract; the demo uses the `Set` only for lookup and keeps output in an `ArrayList`.

**Exercise 10.** Why is enhanced-for better than indexed `get` on a `LinkedList`?  
**Answer:** An iterator traverses linearly; calling `get(index)` repeatedly can produce `O(n²)`.

**Exercise 11.** Does primitive `long` overflow throw an exception automatically?  
**Answer:** No; it can wrap around. Use `Math.addExact` or `BigInteger`.

**Exercise 12.** When is `BigInteger` suitable for an aggregate?  
**Answer:** When the sum may exceed `long` range while still requiring an exact result.

**Exercise 13.** Why is `BigDecimal("10.20").equals(BigDecimal("10.2"))` false?  
**Answer:** `equals` checks scale as well; `compareTo` compares numerical value.

**Exercise 14.** What should min/max of an empty result be?  
**Answer:** `OptionalLong.empty`, because there is no actual min/max value.

**Exercise 15.** Should a null amount be replaced with 0 by default?  
**Answer:** Only when the business contract defines null as equivalent to 0; otherwise it hides missing data.

**Exercise 16.** Is deduplicating by the entire record always right?  
**Answer:** No. You must use the business key matching the data's identity.

**Exercise 17.** Is `parallelStream` with a mutable `HashSet` safe?  
**Answer:** No. `HashSet` is not thread-safe; even a concurrent set does not guarantee deterministic first-wins.

**Exercise 18.** Does deduplicating within a single batch guarantee deduplication across multiple batches?  
**Answer:** No. Persistent state, unique constraints, idempotency keys, or a window policy is needed.

**Exercise 19.** How should appending a null row to the end of input affect the demo?  
**Answer:** Accepted remains unchanged, rejected increases by one with reason `NULL_RECORD`.

**Exercise 20.** Why verify output immutability?  
**Answer:** So callers cannot mutate computed results and break downstream invariants.

**Exercise 21.** Should every `RuntimeException` be caught and turned into a rejected row?  
**Answer:** No. That can mask programming or system bugs; classify only defined record-level errors.

**Exercise 22.** What data should be used to benchmark a pipeline?  
**Answer:** Representative datasets in terms of size, null/duplicate rates, key distribution, string lengths, and boundary values.

**Exercise 23.** Does chunking automatically solve global duplicates?  
**Answer:** No. If the seen set is reset per chunk, duplicates across chunks slip through.

**Exercise 24.** If input order is unstable, is first-wins appropriate?  
**Answer:** Not necessarily. A sequence/version or business-defined deterministic tie-breaker is needed.

## 17. Production checklist

- [ ] Define whether a null source throws an exception or counts as empty per contract.
- [ ] Define what an empty source returns.
- [ ] Distinguish null row, null field, blank string, and zero.
- [ ] Provide reason codes for each type of rejected record.
- [ ] Specify partial acceptance or all-or-nothing.
- [ ] Define the duplicate business key.
- [ ] Define key normalization: whitespace, case, and Unicode.
- [ ] Explicitly document first-wins, last-wins, reject-all, or aggregate.
- [ ] Keep validation/normalization/deduplication stages in a clear order.
- [ ] Ensure invalid records do not claim keys if required by policy.
- [ ] Preserve source index/correlation ID for traceability.
- [ ] Test null/empty/duplicate and boundary cases separately.
- [ ] Test `Long.MIN_VALUE`, `Long.MAX_VALUE`, and aggregate overflow.
- [ ] Use `Math.addExact` or `BigInteger` per contract.
- [ ] For decimals, define precision, scale, and rounding.
- [ ] For time, define timezone, precision, and boundary transitions.
- [ ] Keep output order deterministic if downstream needs it.
- [ ] Return immutable results or a clear ownership contract.
- [ ] Ensure `accepted + rejected` accounting matches input.
- [ ] Do not use null-to-default coercion to hide missing data.
- [ ] Do not use parallel deduplication without designing deterministic partitioning/merging.
- [ ] Define duplicate scope: single batch, multi-batch, or system-wide.
- [ ] Have an idempotency strategy for side effects and retries.
- [ ] For large sources, use bounded batches/backpressure and properly scoped deduplication state.
- [ ] Benchmark with realistic data; use JMH/profiler when needed.
- [ ] Measure throughput, tail latency, allocation, GC, and reject rates.
- [ ] Re-run the correctness suite after every optimization.

## 18. Current official documentation and references

1. [Oracle Java SE 26 — List: size, iteration, immutable factory/copy APIs](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/List.html)
2. [Oracle Java SE 26 — String: isBlank, strip, and Unicode whitespace](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html)
3. [Oracle Java SE 26 — Objects: requireNonNull and null checks](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html)
4. [Oracle Java SE 26 — HashSet: uniqueness and hash-based lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/HashSet.html)
5. [Oracle Java SE 26 — BigInteger: arbitrary-precision integer arithmetic](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html)
6. [Oracle Java SE 26 — BigDecimal: decimal arithmetic, scale and comparison](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html)
7. [Oracle Java SE 26 — Math.addExact: checked integer arithmetic](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html)
8. [Oracle Java SE 26 — OptionalLong: optional primitive long result](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/OptionalLong.html)
9. [Oracle Java SE 26 — Stream: ordering, stateful operations and parallel pipelines](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html)
10. [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh)
11. [Oracle Java SE 26 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/module-summary.html)

**Takeaway:** A good pipeline distinguishes **null sources**, **empty sources**, **null records**, **null fields**, **duplicates**, and **boundary values**. Choose clear policies, record rejected items, keep duplicate handling deterministic, and check overflow/precision. Optimize with a single pass and suitable data structures when semantics allow; for large datasets or distributed runs, account for memory, backpressure, deduplication scope, and idempotency. Measure with representative data and re-run all invariant tests after each change.
