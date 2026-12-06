# Short-Circuiting with match, findFirst, or findAny

> **Chapter:** Java Stream  
> **Module:** DATA_PROCESSING — Designing data processing pipelines across normalization, filtering, transformation, grouping, joins, and aggregation, combining Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while managing state, time windows, load throttling, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **short-circuiting terminal operations** in Java Streams: which operations can return a result **before traversing the entire** data source.
2. Choose appropriately among `anyMatch`, `allMatch`, `noneMatch`, `findFirst`, and `findAny` based on the business question.
3. Understand **laziness** of intermediate operations, how traversal begins only upon a terminal operation, and why a Stream **can be consumed only once**.
4. Analyze the behavior of the three `match` operations on an **empty stream**, including vacuous truth for `allMatch`.
5. Distinguish **stream encounter order** from **business chronological order**; know when `findFirst` is deterministic and when `min`/`sorted` with an explicit comparator is required.
6. Handle `Optional` safely when `findFirst`/`findAny` finds no element; avoid blind `.get()`, `null`, and wrong assumptions about the selected element.
7. Understand that `findAny` can select **any matching element**, especially when parallel/unordered, and why business logic must not depend on a specific `eventId`.
8. Evaluate costs of `filter`, `map`, `sorted`, `distinct`, `limit`, `flatMap`, and **`parallelStream`**, especially with large or unbounded sources.
9. Write, read, and verify a **complete Java 17** example searching for CAPTURED payments, detecting large amounts, checking validity, and reconciling outputs.
10. Separate in-JVM short-circuit queries from **ACKs/checkpoints, event-time windows, dedup, sink commits, and result guarantees** in batch/streaming/distributed pipelines.

## 2. Practical Scenarios in DATA_PROCESSING

A pipeline reads payment lists, filters statuses, validates data contracts, and groups by tenant/account/UTC minute. Before expensive aggregation steps, however, we sometimes only need to ask:

- **Is there at least one CAPTURED transaction of 300,000 VND or more?**
- **Do all source records have a valid `eventId`?**
- **Are there strictly no negative amounts?**
- **Which CAPTURED transaction for account `T1/A01` appears first in list order?**
- **Is there any CAPTURED transaction for that account to verify existence?**
- **Is the transaction with the earliest `occurredAt`** for that account actually the first element in the list?

These questions **do not require computing the full aggregate**. Using `anyMatch` or `findFirst` allows **stopping traversal early**. Conversely, to obtain exact per-account totals or exact CAPTURED event counts, you still must process all valid contributions within scope.

### 2.1. Running dataset

The example has 8 source events on **2026-11-29 UTC**, with unique `eventId`s and VND amounts:

| List position | eventId | tenant/account | Status | `occurredAt` UTC | amountVnd |
| ---: | --- | --- | --- | --- | ---: |
| 1 | E01 | T1/A01 | CAPTURED | 10:00:20 | 100000 |
| 2 | E02 | T1/B01 | FAILED | 10:00:01 | 40000 |
| 3 | E03 | T1/A01 | CAPTURED | 10:00:05 | 70000 |
| 4 | E04 | T2/C01 | CAPTURED | 10:00:50 | 500000 |
| 5 | E05 | T1/A01 | CAPTURED | 10:00:40 | 20000 |
| 6 | E06 | T1/B01 | CAPTURED | 10:01:05 | 30000 |
| 7 | E07 | T1/A01 | FAILED | 10:01:10 | 10000 |
| 8 | E08 | T2/D01 | CAPTURED | 10:01:11 | 15000 |

There are 8 source events, **6 CAPTURED** and **2 FAILED**. The total of CAPTURED events is:

\[
100000+70000+500000+20000+30000+15000=735000\;\text{VND}.
\]

By tenant:

- `T1`: 4 CAPTURED, total **220000 VND**.
- `T2`: 2 CAPTURED, total **515000 VND**.

The three CAPTURED events for `T1/A01` are **E01, E03, E05** in `List` encounter order. Yet by `occurredAt`:

\[
E03\ (10{:}00{:}05)
\lt E01\ (10{:}00{:}20)
\lt E05\ (10{:}00{:}40).
\]

Therefore:

- `findFirst()` after filtering on the original list returns **E01**.
- `min(Comparator.comparing(Payment::occurredAt))` returns **E03**.
- `findAny()` only promises one of **E01, E03, E05** if present; no specific ID is guaranteed.

These are three distinct questions. **Never use `findFirst` to mean "earliest event time" when the source is not sorted by event time.**

## 3. What is a short-circuiting terminal operation?

### 3.1. Intermediate vs terminal operations

A typical pipeline:

~~~java
boolean found = payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .map(Payment::amountVnd)
    .anyMatch(amount -> amount >= 300_000L);
~~~

Steps:

1. `payments.stream()` creates a stream from the collection.
2. `filter` declares an intermediate operation; no need to read all elements immediately.
3. `map` declares the next intermediate step.
4. `anyMatch` is a **terminal operation**: it starts pulling elements from the pipeline and can stop once the outcome is determined.

Stream pipelines typically execute **lazily and on demand**: with basic stateless operations, elements flow through stages as requested by the terminal operation, without necessarily building intermediate lists between `filter` and `map`.

**A Stream is not a data-storing collection.** It is a description of traversing and transforming a source. Once consumed by a terminal operation, the same Stream object must not be reused for another terminal operation.

### 3.2. Why can it stop early?

To compute a `boolean` existence answer, we do not need every record once sufficient evidence is seen:

- `anyMatch(P)`: seeing **one element with P=true** guarantees **true**.
- `allMatch(P)`: seeing **one element with P=false** guarantees **false**.
- `noneMatch(P)`: seeing **one element with P=true** guarantees **false**.
- `findFirst()`: once the first element **in encounter order** is found, no remaining pipeline elements need traversal under that strategy.
- `findAny()`: once any matching element is found, it can return immediately without enforcing "first."

This is an **early-stopping capability**, not a contract that "the predicate is invoked exactly N times" in every scenario.

Especially in a **parallel Stream**, other workers may have already processed extra elements before cancellation propagates. Some intermediate stages may also read/buffer multiple elements before the terminal returns.

### 3.3. Operations that cannot be determined from one match

To return an exact `count()`, we usually need to know every qualifying element; to return an exact `sum()`, we must examine every contribution in scope. `collect(groupingBy(...))`, `reduce(...)`, and `max(...)` likewise typically require all data in scope.

Note that Java Streams can **optimize certain cases** (e.g., `SIZED` sources with cardinality-preserving pipelines), so never rely on `peek`/side effects to assert exact intermediate stage call counts. Claiming "`count` necessarily invokes every predicate/map" is overly broad.

**Rule:** pick the terminal operation by **result semantics**, then consider traversal optimizations. Never replace `count() > 0` with `anyMatch` if business actually needs **how many**, or use `findAny` to fetch the "latest record."

### 3.4. Stream API is not continuous event streaming

`Collection.stream()` and `parallelStream()` build processing pipelines **inside the current JVM**. They provide no Kafka offsets, ACKs, checkpoints, watermarks, state backends, or multi-machine distribution.

When the source is a finite `List`, short-circuiting describes **traversal of this List/Stream pipeline**. In a distributed streaming engine, one worker finding an event might only stop **one local lookup/query**, without proving all source partitions were read or a business window finished.

## 4. `anyMatch`: does at least one element satisfy the condition?

### 4.1. Definition and stopping point

For predicate \(P(x)\):

\[
\operatorname{anyMatch}(P)
\equiv \exists x \in S:P(x).
\]

If a matching element exists, `anyMatch` can return **true immediately upon finding it**. If none exists, a finite stream typically must traverse to the end to conclude **false**.

~~~java
boolean hasLargeCapture = payments.stream()
    .anyMatch(p ->
        p.status() == Status.CAPTURED
        && p.amountVnd() >= 300_000L
    );
// true because E04 = 500000 VND.
~~~

It can also be written using `filter`:

~~~java
boolean hasLargeCapture = payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .anyMatch(p -> p.amountVnd() >= 300_000L);
~~~

Both expressions share the same logical result on immutable data with pure checks. Still, **do not assume** they always incur identical stage call counts, performance, or side-effect behavior.

### 4.2. Using `anyMatch` instead of collecting an entire list

Memory-wasteful anti-pattern when only asking about existence:

~~~java
List<Payment> large = payments.stream()
    .filter(p -> p.amountVnd() >= 300_000L)
    .toList();

boolean found = !large.isEmpty();
~~~

If you only want "exists or not," `anyMatch` avoids materializing the full list of large items:

~~~java
boolean found = payments.stream()
    .anyMatch(p -> p.amountVnd() >= 300_000L);
~~~

However, if the consumer **needs the list** of all large amounts for investigation, `filter(...).toList()` expresses the true need; optimization must never drop required business data.

### 4.3. Do not treat `anyMatch` as full-pipeline validation

`anyMatch(validPayment) == true` only proves **at least one** payment is valid. It **does not** prove all records are valid, the source is complete, no duplicates exist, totals are accurate, or anything committed to a sink.

If the requirement is "all records valid," use `allMatch` or validate the entire source per contract; if detailed error lists are required, **collect** errors rather than short-circuiting on the first failure.

## 5. `allMatch` and `noneMatch`: when do they return false early?

### 5.1. `allMatch`: every element satisfies P

\[
\operatorname{allMatch}(P)
\equiv \forall x \in S:P(x).
\]

~~~java
boolean everyIdPresent = payments.stream()
    .allMatch(p ->
        p.eventId() != null
        && !p.eventId().isBlank()
    );
~~~

When **one** element fails the predicate, `allMatch` can return **false**. When every element matches on a finite source, the entire source is generally required to conclude true (barring valid source/pipeline optimizations).

**Note:** `allMatch(p -> p.status() == CAPTURED)` on the sample set returns **false** because E02 and E07 are FAILED. That does not mean other data was lost; it strictly answers "are all events CAPTURED?"

### 5.2. `noneMatch`: no element satisfies P

\[
\operatorname{noneMatch}(P)
\equiv \forall x \in S:\neg P(x).
\]

~~~java
boolean noNegativeAmount = payments.stream()
    .noneMatch(p -> p.amountVnd() < 0L);
~~~

Upon spotting a negative amount, `noneMatch` can **return false early**. To prove no negative records exist across a finite set, the complete in-scope source is required; checking only the first 20 records cannot prove the entire period lacks negatives.

### 5.3. Logical equivalences among match operations

For a **pure and deterministic** predicate:

\[
\operatorname{noneMatch}(P)=\neg\operatorname{anyMatch}(P).
\]

\[
\operatorname{allMatch}(P)=\neg\operatorname{anyMatch}(\neg P).
\]

\[
\operatorname{noneMatch}(P)=\operatorname{allMatch}(\neg P).
\]

Example:

~~~java
boolean noFailed = payments.stream()
    .noneMatch(p -> p.status() == Status.FAILED);

boolean noFailedEquivalent = !payments.stream()
    .anyMatch(p -> p.status() == Status.FAILED);
~~~

Both return **false** on the sample set (E02 and E07 are FAILED). Each expression creates a **new stream**, since a terminal-consumed Stream cannot be reused.

If a predicate reads changing global variables, wall-clock time, or mutates state at runtime, these logical identities cease to hold reliably for side-effecting code; keep predicates **stateless/non-interfering**.

### 5.4. The empty stream case

The table below is essential whenever using `match`:

| Empty stream | Result | Explanation |
| --- | --- | --- |
| `anyMatch(P)` | `false` | No element exists satisfying P |
| `allMatch(P)` | `true` | No counterexample exists; vacuous truth |
| `noneMatch(P)` | `true` | No element exists satisfying P |
| `findFirst()` | `Optional.empty()` | No element |
| `findAny()` | `Optional.empty()` | No element |

~~~java
List<Payment> none = List.of();

boolean any = none.stream().anyMatch(p -> true);  // false
boolean all = none.stream().allMatch(p -> false); // true
boolean zero = none.stream().noneMatch(p -> true);// true
~~~

**Business trap:** if "all payments are valid" is acceptable only when at least one payment exists, `allMatch(valid)` **is not enough**, because an empty stream returns true. Check **non-emptiness** explicitly per contract:

~~~java
boolean hasRecordsAndAllValid =
    !payments.isEmpty()
    && payments.stream().allMatch(Payment::isValid);
~~~

If the source is not a `Collection`, find a way to verify presence or total read record count **without consuming the same stream twice**.

### 5.5. Returning boolean vs collecting all errors

`allMatch` returns a boolean; it gives no list of malformed records. If data pipelines must **quarantine all invalid records**, use a validation/routing pass reading full data, collecting bounded errors, and writing contracted outputs. Never use `allMatch` relying on predicate side effects to build an error list—short-circuiting can skip the rest.

## 6. `findFirst`: first element by encounter order

### 6.1. Returning Optional instead of null

~~~java
Optional<Payment> first = payments.stream()
    .filter(p ->
        p.tenantId().equals("T1")
        && p.accountId().equals("A01")
        && p.status() == Status.CAPTURED
    )
    .findFirst();
~~~

On an ordered `List`, `first` contains **E01**. Its type is `Optional<Payment>`:

- Match present: `Optional.of(E01)`.
- No match: `Optional.empty()`.
- Never assume Optional is always present and call `first.get()` blindly when missing.

`Optional` represents **one element or absence**, not "a record containing null." If the chosen element itself is `null`, `findFirst`/`findAny` may throw `NullPointerException`; validate and keep null elements out of sources.

### 6.2. Encounter order comes from source and pipeline

| Source/pipeline | Encounter order | Meaning of `findFirst` |
| --- | --- | --- |
| `List.stream()` | Yes, list order | First matching element in the list |
| `Arrays.stream(...)` | Yes, array order | First matching element in the array |
| `LinkedHashSet.stream()` | Yes, insertion order | First match in insertion order |
| `HashSet.stream()` | No guaranteed encounter order | Cannot be interpreted as "first inserted" |
| `stream.sorted(comparator)` | Ordered by comparator | First match by sort key |
| `stream.unordered()` | Removes encounter-order constraint | No promise of "first" as in original source |
| `parallelStream()` on `List`, still ordered | Retains encounter-order constraint | `findFirst` must preserve the first matching element |

Never treat `HashMap`/`HashSet` iteration order as business ordering. When needing records by timestamp or priority, establish an **explicit order**.

### 6.3. "First received" differs from "earliest event time"

In our sample set, E01 appears first in the `List` for T1/A01, yet:

- E01 `occurredAt=10:00:20`.
- E03 `occurredAt=10:00:05`.

If the requirement is **earliest by event time**, use:

~~~java
Optional<Payment> earliest = payments.stream()
    .filter(p ->
        p.tenantId().equals("T1")
        && p.accountId().equals("A01")
        && p.status() == Status.CAPTURED
    )
    .min(Comparator.comparing(Payment::occurredAt));
~~~

The result is **E03**. An alternative:

~~~java
Optional<Payment> earliest = payments.stream()
    .filter(predicate)
    .sorted(Comparator.comparing(Payment::occurredAt))
    .findFirst();
~~~

However, `sorted` is stateful and may collect/sort **all upstream finite elements** before yielding the first. `min` is usually more efficient when only the minimum is needed, scanning linearly in small memory—though it still **does not short-circuit** without a known lower bound.

With event-time ties, add a tie-breaker when deterministic output is required:

~~~java
Comparator<Payment> order =
    Comparator.comparing(Payment::occurredAt)
        .thenComparing(Payment::eventId);

Optional<Payment> earliest = payments.stream()
    .filter(predicate)
    .min(order);
~~~

**The comparator must match the contract** (timezone, event time, tie-breakers, nulls, versions). Never mistake source encounter order for real time.

### 6.4. `findFirst` on parallel streams

~~~java
Optional<Payment> first = payments.parallelStream()
    .filter(predicate)
    .findFirst();
~~~

On an ordered `List` with a stateless predicate, the result must still be **E01** in our problem. To preserve "first," the implementation may need to coordinate partitions and wait on earlier slices, incurring higher cost than `findAny`. Parallel does not automatically mean faster.

## 7. `findAny`: when existence matters more than which specific item

### 7.1. The contract is "some matching element"

~~~java
Optional<Payment> some = payments.parallelStream()
    .filter(p ->
        p.tenantId().equals("T1")
        && p.accountId().equals("A01")
        && p.status() == Status.CAPTURED
    )
    .findAny();
~~~

On the sample set, the result **if present** must be one of **E01, E03, E05**. Never assert `some.get().eventId().equals("E01")` or declare E03 is always returned based on a few runs.

`findAny` is intentionally nondeterministic in element choice so the JVM can optimize **parallel operations**. Even on sequential streams, the specification does not mandate picking the first element, though implementations often do.

### 7.2. `findAny` is not random sampling

`findAny` guarantees neither uniform randomness, fairness, nor independence across repeated calls. Do not use it to:

- Pick a "representative random customer" for a report.
- Load-balance work fairly across tenants.
- Pick a payment to settle/refund without a business selection rule.
- Ensure every event eventually gets picked once across repeated calls.

If the problem genuinely requires **sampling**, use a proper sampling algorithm with defined probability, seeds/reproducibility, and statistical verification.

### 7.3. When is `findAny` appropriate?

- Only need **any qualifying example** for safe debugging display.
- Confirming a matching object exists for processing **independent of which identity is chosen**.
- Probing a candidate where **all matching elements are interchangeable per contract**.
- Large datasets where relaxing encounter order benefits parallel execution.

If only a boolean existence check is needed, **`anyMatch` expresses intent clearer than `filter(...).findAny().isPresent()`**, avoiding unnecessary payload retrieval.

### 7.4. When must you use `findFirst` or a comparator?

- Picking **the first element in a meaningfully ordered List**: `findFirst`.
- Picking **the earliest event by event time**: `min(comparator)` or controlled sorting.
- Picking **highest priority / latest revision**: `max/comparator` per business policy.
- Picking **a payment to trigger external effects**: needs ID/ordering/selection rules and idempotency; arbitrary `findAny` is usually inadequate.

Never label a `findAny` result "first" merely because tests happened to return the same ID a few times.

## 8. Decision table for terminal operations

| Question | Operation | What can prevent early stopping |
| --- | --- | --- |
| Is there **at least one** matching event? | `anyMatch(P)` | No P found; huge/infinite source |
| Do **all** events satisfy condition? | `allMatch(P)` | All match; must scan full finite scope |
| Do **no** events violate condition? | `noneMatch(P)` | No counterexample; must scan full scope |
| Give the first element by encounter order | `filter(P).findFirst()` | Ordered parallel, stateful upstream |
| Give **any** matching element | `filter(P).findAny()` | Sparse matches, slow source, stateful upstream |
| Give event with smallest occurredAt | `filter(P).min(comparator)` | Usually must examine full input |
| Give **all** matching events | `filter(P).toList()` | Cannot short-circuit and still collect all |
| Give exact **count** | `filter(P).count()` | Needs every contribution in scope |
| Give exact **total amount** | `filter(P).mapToLong(...).sum()` | Must inspect all valid contributions |

**Verification rule:** if an API returns a boolean or an Optional, it almost certainly provides no proof of **full-source completeness** required by period-end reports. Short-circuiting is a valid optimization when the business question **is already fully answered**, never an excuse to ignore the rest of the source.


## 9. Java 17: complete example for match, findFirst, and findAny

### 9.1. Example scope

`ShortCircuitStreamExample.java` below:

1. Builds a finite `List<Payment>` with **8 records**, **6 CAPTURED**, **2 FAILED**.
2. Uses `anyMatch` to detect E04 as a CAPTURED payment with `amountVnd >= 300000`.
3. Uses `allMatch` to verify all `eventId`s are non-blank; `noneMatch` to verify no negative amounts.
4. Demonstrates `allMatch(status==CAPTURED)` returns `false` due to FAILED records.
5. Filters `T1/A01/CAPTURED` and compares sequential `findFirst`, parallel `findFirst`, parallel `findAny`, and `min` by `occurredAt`.
6. Tests `Optional.empty` when an account does not appear.
7. Tests the semantics of all three match operations on an empty stream.
8. Computes full CAPTURED count, total VND, and per-tenant grouping to contrast **short-circuit queries** with **full-source reconciliation**.
9. Verifies results using `require(...)` assertions without assuming a fixed `findAny` ID.

The example **does not perform HTTP, DB, file I/O, or broker ACKs**. Thus deterministic in-JVM results do not pretend to prove durability/checkpointing of a real DATA_PROCESSING system.

### 9.2. Complete program

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class ShortCircuitStreamExample {

    enum Status {
        CAPTURED, FAILED
    }

    record Payment(
        String eventId,
        String tenantId,
        String accountId,
        Status status,
        Instant occurredAt,
        long amountVnd
    ) {
        Payment {
            if (eventId == null || eventId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || accountId == null || accountId.isBlank()
                    || status == null || occurredAt == null
                    || amountVnd < 0L) {
                throw new IllegalArgumentException(
                    "Invalid payment"
                );
            }
        }

        boolean hasValidId() {
            return !eventId.isBlank();
        }
    }

    static List<Payment> sample() {
        return List.of(
            new Payment(
                "E01", "T1", "A01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:00:20Z"),
                100_000L
            ),
            new Payment(
                "E02", "T1", "B01", Status.FAILED,
                Instant.parse("2026-11-29T10:00:01Z"),
                40_000L
            ),
            new Payment(
                "E03", "T1", "A01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:00:05Z"),
                70_000L
            ),
            new Payment(
                "E04", "T2", "C01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:00:50Z"),
                500_000L
            ),
            new Payment(
                "E05", "T1", "A01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:00:40Z"),
                20_000L
            ),
            new Payment(
                "E06", "T1", "B01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:01:05Z"),
                30_000L
            ),
            new Payment(
                "E07", "T1", "A01", Status.FAILED,
                Instant.parse("2026-11-29T10:01:10Z"),
                10_000L
            ),
            new Payment(
                "E08", "T2", "D01", Status.CAPTURED,
                Instant.parse("2026-11-29T10:01:11Z"),
                15_000L
            )
        );
    }

    static void require(
        boolean condition,
        String description
    ) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        List<Payment> payments = sample();

        Predicate<Payment> eligibleT1A01 =
            payment -> payment.tenantId().equals("T1")
                && payment.accountId().equals("A01")
                && payment.status() == Status.CAPTURED;

        boolean anyLargeCaptured = payments.stream()
            .anyMatch(payment ->
                payment.status() == Status.CAPTURED
                    && payment.amountVnd() >= 300_000L
            );

        boolean allIdsValid = payments.stream()
            .allMatch(Payment::hasValidId);

        boolean noneNegative = payments.stream()
            .noneMatch(payment -> payment.amountVnd() < 0L);

        boolean allCaptured = payments.stream()
            .allMatch(payment ->
                payment.status() == Status.CAPTURED
            );

        Optional<Payment> firstEligible =
            payments.stream()
                .filter(eligibleT1A01)
                .findFirst();

        // List has encounter order. Even in parallel,
        // findFirst must still pick the first element.
        Optional<Payment> firstEligibleParallel =
            payments.parallelStream()
                .filter(eligibleT1A01)
                .findFirst();

        // findAny can pick E01, E03, or E05.
        Optional<Payment> anyEligibleParallel =
            payments.parallelStream()
                .filter(eligibleT1A01)
                .findAny();

        // Earliest event time is NOT the first element
        // in the list; E03 occurred before E01.
        Comparator<Payment> eventTimeOrder =
            Comparator.comparing(Payment::occurredAt)
                .thenComparing(Payment::eventId);

        Optional<Payment> earliestByEventTime =
            payments.stream()
                .filter(eligibleT1A01)
                .min(eventTimeOrder);

        Optional<Payment> missing =
            payments.stream()
                .filter(payment ->
                    payment.tenantId().equals("T9")
                )
                .findFirst();

        Set<String> eligibleIds =
            Set.of("E01", "E03", "E05");

        boolean anyCandidateValid =
            anyEligibleParallel
                .map(payment ->
                    eligibleIds.contains(payment.eventId())
                )
                .orElse(false);

        // Three match operations on an empty stream.
        List<Payment> empty = List.of();

        boolean emptyAny = empty.stream()
            .anyMatch(payment -> true);

        boolean emptyAll = empty.stream()
            .allMatch(payment -> false);

        boolean emptyNone = empty.stream()
            .noneMatch(payment -> true);

        boolean emptyFirstPresent = empty.stream()
            .findFirst()
            .isPresent();

        boolean emptyAnyPresent = empty.stream()
            .findAny()
            .isPresent();

        long capturedCount = payments.stream()
            .filter(payment ->
                payment.status() == Status.CAPTURED
            )
            .count();

        long failedCount = payments.stream()
            .filter(payment ->
                payment.status() == Status.FAILED
            )
            .count();

        long capturedTotal = payments.stream()
            .filter(payment ->
                payment.status() == Status.CAPTURED
            )
            .mapToLong(Payment::amountVnd)
            .reduce(0L, Math::addExact);

        Map<String, Long> byTenant = payments.stream()
            .filter(payment ->
                payment.status() == Status.CAPTURED
            )
            .collect(Collectors.groupingBy(
                Payment::tenantId,
                TreeMap::new,
                Collectors.reducing(
                    0L,
                    Payment::amountVnd,
                    Math::addExact
                )
            ));

        // Reconcile branches against expected values.
        require(payments.size() == 8, "Source size");
        require(capturedCount == 6L && failedCount == 2L,
            "Status routing");
        require(capturedTotal == 735_000L,
            "CAPTURED total");
        require(byTenant.equals(
            Map.of("T1", 220_000L, "T2", 515_000L)
        ), "Tenant totals");

        require(anyLargeCaptured, "Large capture exists");
        require(allIdsValid, "Every ID valid");
        require(noneNegative, "No negative amount");
        require(!allCaptured, "FAILED events exist");

        require(firstEligible.map(Payment::eventId)
            .orElse("").equals("E01"),
            "Sequential findFirst");

        require(firstEligibleParallel.map(Payment::eventId)
            .orElse("").equals("E01"),
            "Ordered parallel findFirst");

        require(anyCandidateValid,
            "findAny result must belong to matches");

        require(earliestByEventTime.map(Payment::eventId)
            .orElse("").equals("E03"),
            "Earliest event time");

        require(missing.isEmpty(), "Missing account");
        require(!emptyAny && emptyAll && emptyNone,
            "Empty match semantics");
        require(!emptyFirstPresent && !emptyAnyPresent,
            "Empty find semantics");

        System.out.printf(
            "source=%d captured=%d failed=%d totalVnd=%d%n",
            payments.size(), capturedCount,
            failedCount, capturedTotal
        );
        System.out.printf(
            "anyLargeCaptured=%s allIdsValid=%s "
                + "noneNegative=%s allCaptured=%s%n",
            anyLargeCaptured, allIdsValid,
            noneNegative, allCaptured
        );
        System.out.printf(
            "firstEligible=%s parallelFirst=%s "
                + "earliestEventTime=%s%n",
            firstEligible.orElseThrow().eventId(),
            firstEligibleParallel.orElseThrow().eventId(),
            earliestByEventTime.orElseThrow().eventId()
        );
        System.out.printf(
            "findAnyWithinCandidates=%s missingPresent=%s%n",
            anyCandidateValid, missing.isPresent()
        );
        System.out.printf(
            "empty any=%s all=%s none=%s "
                + "firstPresent=%s anyPresent=%s%n",
            emptyAny, emptyAll, emptyNone,
            emptyFirstPresent, emptyAnyPresent
        );
        System.out.println("tenantTotals=" + byTenant);
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

### 9.3. How to run

Save as `ShortCircuitStreamExample.java` and run in a Java 17 environment:

~~~text
javac ShortCircuitStreamExample.java
java ShortCircuitStreamExample
~~~

**Expected** output:

~~~text
source=8 captured=6 failed=2 totalVnd=735000
anyLargeCaptured=true allIdsValid=true noneNegative=true allCaptured=false
firstEligible=E01 parallelFirst=E01 earliestEventTime=E03
findAnyWithinCandidates=true missingPresent=false
empty any=false all=true none=true firstPresent=false anyPresent=false
tenantTotals={T1=220000, T2=515000}
RECONCILIATION=PASS
~~~

The program **does not print the ID chosen by `findAny`**, because a specific ID is outside the operation's contract. Tests check **membership in the eligible set** rather than pinning E01/E03/E05.

### 9.4. Why does searching stop early while reconciliation needs full traversal?

`anyLargeCaptured=true` because E04 is a 500000 VND CAPTURED event. Once E04 is seen, the question "is there a large amount?" is answered.

However, if you stopped reading the source at E04 and summed only events seen so far, you would drop E05, E06, and E08. `capturedTotal=735000` in the code is **a separate pipeline** reading all CAPTURED events. Never feed the elements visited by a short-circuit query into a period-end report.

### 9.5. Why does `findFirst` return E01 while `min` returns E03?

`List.of(...)` preserves encounter order as constructed. E01 is the first CAPTURED event for T1/A01 in the `List`. E03 has the earliest `occurredAt` in that group.

`findFirst` solves **first in encounter order**, not **earliest timestamp**. `min(eventTimeOrder)` solves the time requirement, examining all candidates so earlier events are not missed.

### 9.6. Why is parallel `findFirst` still accurate?

On an ordered `List`, `parallelStream().filter(...).findFirst()` must preserve encounter order. Even as workers evaluate different slices concurrently, the terminal cannot arbitrarily return E05 ahead of E01 when E01 also matches and precedes it.

To enforce that, the parallel implementation may coordinate/cancel tasks with added overhead; thus **never assume parallel `findFirst` is faster**.

### 9.7. Limitations of the example

- `List` already contains all records with no duplicate deliveries; production also needs source cuts, dedup, and event-time contracts.
- `Payment` uses `record` with immutable components. Absence of nulls in `List` is an assumption here.
- `reduce(0L, Math::addExact)` is used to detect overflow in VND summation when needed; `Math.addExact` throws if data exceeds `long` bounds.
- `byTenant` aggregates per tenant for reconciliation, not replacing a full `GroupKey` report that may include account and minute.
- The code verifies logical output only; it **does not benchmark** speed or predicate call counts. Do not infer multi-machine distributed processing from `parallelStream`.
- Production reconciling CAPTURED statuses must handle business revisions, refunds, units, and source consistency; this lesson intentionally uses a small source snapshot.

## 10. Laziness, filter placement, and impact on early stopping

### 10.1. How does an element flow through a pipeline?

Given the pipeline:

~~~java
boolean found = payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .map(Payment::amountVnd)
    .anyMatch(amount -> amount >= 300_000L);
~~~

On a sequential `List` source with no stateful stages, you can approximate it as:

~~~text
E01 -> filter CAPTURED -> map 100000 -> anyMatch false
E02 -> filter FAILED   -> skipped map
E03 -> filter CAPTURED -> map 70000  -> anyMatch false
E04 -> filter CAPTURED -> map 500000 -> anyMatch true
=> answer determined; remaining elements need not be traversed in this model
~~~

This is a **logical interpretation**, not a real-time or call-count guarantee across all implementations. With `parallel()`, extra evaluations may still occur after one worker finds a match.

### 10.2. Place `filter` before expensive operations

If searching only for CAPTURED payments with large amounts, filter status before an expensive lookup/transform when unnecessary for FAILED records:

~~~java
boolean found = payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .map(p -> expensivePureEnrichment(p))
    .anyMatch(enriched -> enriched.riskScore() >= 80);
~~~

Conditions:

- `expensivePureEnrichment` must be well-defined and produce no mandatory external side effects for all payments.
- If reference data changes over time, pin the reference snapshot/rule version for reproducible retries.
- If enrichment throws on a record prior to a match, the pipeline can still fail; short-circuiting is not an error-suppression mechanism.
- If enrichment must run on **every record** for auditing, do not place it in a short-circuiting pipeline and assume full coverage.

### 10.3. `limit` is a short-circuiting intermediate operation

`limit(n)` caps the number of elements **emitted past this stage**, in encounter order when ordered.

~~~java
boolean largeInFirstThree = payments.stream()
    .limit(3)
    .anyMatch(p ->
        p.status() == Status.CAPTURED
        && p.amountVnd() >= 300_000L
    );
// false: E04 sits at position four.
~~~

While full-source `anyMatch` returns **true**, `limit(3)` narrows **the scope of the question** to "within the first three elements." This is a **semantic change**, not merely a speedup.

If written:

~~~java
payments.stream()
    .filter(p -> p.status() == Status.CAPTURED)
    .limit(3)
    .findFirst();
~~~

`limit(3)` counts **three elements passing the filter**, not three raw source records. Intermediate operation order matters.

### 10.4. `skip` and `limit` in parallel ordered streams

On ordered parallel streams, `skip(n)`/`limit(n)` must enforce order constraints, sometimes incurring coordination/buffering overhead. If encounter order is genuinely unneeded, `unordered()` can allow optimizations, yet only when business semantics allow choosing **any** element or subset.

Never add `unordered()` for speed while still claiming you are taking "the first three records from the source."

### 10.5. `sorted` can nullify downstream early-stopping benefits

~~~java
Optional<Payment> firstByTime = payments.stream()
    .sorted(Comparator.comparing(Payment::occurredAt))
    .findFirst();
~~~

To know the smallest element in sort order, `sorted` on a finite source may need to process/buffer the entire input before emitting its first item. Thus downstream `findFirst` **does not necessarily stop upstream early**.

When only the minimum is needed, prefer `min(comparator)` over `sorted(...).findFirst()`, as `min` is typically linear without buffering all elements. Yet `min` still needs proof that **no earlier element remains**—normally requiring scanning the entire scope.

### 10.6. `distinct` is stateful and depends on equality

`distinct()` must track seen elements via `equals`/`hashCode`. It can hold seen-value state with memory proportional to stream cardinality. On parallel ordered streams, preserving encounter order for distinct can cost more.

If a pipeline runs:

~~~java
payments.stream()
    .distinct()
    .findAny();
~~~

that does not mean dedup by `eventId`, because `Payment` records compare equal across **all components**. Two deliveries sharing `eventId` with differing payloads remain two distinct `Payment` records.

For payments, use an **`eventId`/business revision ledger** or contract-compliant canonicalization; never rely on default `distinct()` as a promise of "no duplicate transactions" when equality does not reflect business identity.

### 10.7. `flatMap` and multi-output fan-out

A payment can expand into multiple line items:

~~~java
boolean hasHighRiskItem = payments.stream()
    .flatMap(payment -> expandItems(payment).stream())
    .anyMatch(item -> item.isHighRisk());
~~~

Once an item matches, the pipeline can stop before expanding/processing remaining payments. However, if `expandItems` calls HTTP APIs or makes durable mutations, short-circuiting leaves some external effects unexecuted. Stream operations should be **non-interfering**, with side effects isolated into stages with dedicated commit/recovery contracts.

## 11. Unbounded Sources, Large Sources, and Termination Conditions

### 11.1. Short-circuiting is useful with unbounded sources

An infinite Stream in Java can be created with `Stream.iterate`:

~~~java
boolean found = Stream.iterate(0, n -> n + 1)
    .anyMatch(n -> n == 42);
// Can terminate upon finding 42.
~~~

This snippet only illustrates a lazy in-JVM Stream; there are no brokers or durability. To run standalone, import `java.util.stream.Stream`.

Conversely:

~~~java
Stream.iterate(0, n -> n + 1)
    .allMatch(n -> n >= 0);
~~~

If every generated number matches, `allMatch` **has no counterexample to stop** on an unbounded source (ignoring `int` wraparound to negative). The mathematical example is cleaner conceptually with non-overflowing integers or an unbounded non-negative stream; in Java `int`, wraparound eventually hits negatives, so do not conclude this exact snippet loops forever.

A Java example guaranteed to lack a counterexample because the predicate is always true:

~~~java
Stream.generate(() -> "ok")
    .allMatch(s -> true);
// No stopping point based on predicate outcome.
~~~

### 11.2. Not every short-circuit operation guarantees termination

- `anyMatch(P)` on an infinite stream **with no match** may never terminate.
- `noneMatch(P)` on an infinite stream **with no element satisfying P** may never terminate.
- `allMatch(P)` on an infinite stream **with no element violating P** may never terminate.
- `filter(P).findFirst()` may never terminate if no element passes the filter.
- `sorted(...).findFirst()` on a genuinely infinite source cannot establish a global ordering to emit the first element.

These operations **support early stopping**, not "automatic timeouts."

### 11.3. Guard large sources with scopes and budgets

For DATA_PROCESSING pipelines, set **business-driven bounds**:

- Fixed source snapshots or offset ranges for batches.
- Windows/keys and watermarks/allowed lateness for streaming engines.
- Deadlines/cancellation, bounded queues, and backpressure to prevent hangs.
- If asking "did an anomalous event occur in 5 minutes?", define whether **5 minutes means event time or processing time**, and which source set is observed.
- If a query could run indefinitely, add cancellation, checkpoints, or `UNKNOWN/PENDING` status per SLA—never turn "not yet seen" into "never exists."

A `false` from `anyMatch` on **a completed finite List** is not equivalent to "that event will never appear" in a continuous event stream.

## 12. Parallel Streams: early stopping can save or increase cost

### 12.1. Mechanistic differences

On a sequential stream with stateless stages, a terminal can stop almost immediately upon a match. On a parallel stream:

- Multiple tasks can process different slices **concurrently**.
- When one task finds a match, other tasks may already be queued or running.
- Cancellation is **cooperative**, not an instant halt to running callbacks.
- `findFirst` on ordered sources must enforce order; `findAny` drops that constraint.
- Task splitting, combining, and contention overhead can outweigh gains on small inputs.

Never assert `parallel().anyMatch` always invokes fewer predicates or runs faster.

### 12.2. `findAny` can benefit from dropping ordering constraints

An application needing only **one qualifying CAPTURED payment** across a large set can use:

~~~java
Optional<Payment> some = payments.parallelStream()
    .filter(eligibleT1A01)
    .findAny();
~~~

Using `findFirst` instead requires proving no qualifying element **precedes** the found item in encounter order, potentially increasing wait times.

Still, results depend on data: if the very first List element matches and the predicate is cheap, sequential execution can beat parallel by avoiding task scheduling overhead.

### 12.3. When is `unordered()` safe?

If the question is strictly `anyMatch(P)`, encounter order does not alter the logical answer when `P` is pure and the source is fixed. `unordered()` can be considered in some pipelines to relax constraints.

However, if `limit`, `skip`, `findFirst`, or source-ordered publication follows, `unordered()` can alter outputs or selections. Prove order independence from **business contracts**, never from a single benchmark.

### 12.4. Never use side effects in predicates to measure "fully processed"

Anti-pattern:

~~~java
List<String> audited = new ArrayList<>();

boolean found = payments.parallelStream()
    .anyMatch(payment -> {
        audited.add(payment.eventId()); // wrong: not thread-safe
        return payment.amountVnd() >= 300_000L;
    });
~~~

This combines **unsafe shared mutable state** with misunderstanding short-circuiting: the predicate is not guaranteed to run on every payment. Swapping in `ConcurrentLinkedQueue` fixes the structural race yet still **does not guarantee full-source auditing**.

To audit all inputs, use a dedicated pipeline, durable state, and source progress; never bury mandatory side effects inside a short-circuiting terminal.

### 12.5. Do not assert fixed callback counts

In a sequential `List.stream().anyMatch` demo, one can observe predicate calls prior to a match. Yet proper unit tests should assert **outputs and identity contracts**, not "the predicate runs exactly 4 times," which breaks under parallelism, `sorted`, or stream optimizations.

For benchmarking, measure **throughput/latency/CPU/allocated bytes** across warmed iterations and representative data; never conflate statistical side effects with business output.


## 13. Optional, Nulls, and Proper Error Handling

### 13.1. Optional is part of the API contract

`findFirst()` and `findAny()` return `Optional<T>`. Never write:

~~~java
Payment payment = payments.stream()
    .filter(predicate)
    .findFirst()
    .get(); // May throw NoSuchElementException.
~~~

Instead, choose an explicit strategy:

~~~java
Optional<Payment> candidate = payments.stream()
    .filter(predicate)
    .findFirst();

if (candidate.isPresent()) {
    Payment payment = candidate.orElseThrow();
    // Handle candidate per contract.
} else {
    // No matching element in traversed scope.
}
~~~

Or when "missing" is a business error:

~~~java
Payment required = payments.stream()
    .filter(predicate)
    .findFirst()
    .orElseThrow(() ->
        new IllegalStateException(
            "No eligible payment in source snapshot"
        )
    );
~~~

Or when a valid default exists:

~~~java
Payment chosen = candidate.orElseGet(
    () -> createApprovedFallback()
);
~~~

`orElseGet` invokes the supplier only when Optional is empty; `orElse(value)` evaluates `value` eagerly before the call. If fallback construction is costly or has side effects, respect this distinction.

### 13.2. `Optional.empty` does not always mean the business source lacks events

`Optional.empty()` only states **no element was returned by the defined pipeline**. Causes can include:

- Source/collection is empty.
- `filter` eliminated all elements.
- `limit`/`skip` or source cut excluded the target record.
- The record resides on another partition not loaded in this JVM.
- Late-arriving data after snapshot cut (streaming), or unrestored state.

Never translate `Optional.empty()` into "no payments exist anywhere in the system" when scanning only one page, one source partition, or one micro-batch.

### 13.3. Never feed null elements into search pipelines

~~~java
List<String> names = new ArrayList<>();
names.add(null);

// Do not treat null as a valid element for findFirst.
Optional<String> first = names.stream().findFirst();
~~~

`findFirst`/`findAny` may throw `NullPointerException` if the selected element is `null`. If sources permit missing values, establish a policy:

- Validate/reject null records.
- Filter `Objects::nonNull` if the contract permits dropping them.
- Convert into a value object carrying `MISSING`/`INVALID` state.
- Quarantine with source offset and reason.

Using `Optional.empty()` for "no match" **does not make it safe** to carry null records in a dataset.

### 13.4. A predicate throwing an exception does not mean "no match"

~~~java
boolean exists = payments.stream()
    .anyMatch(p -> callRemoteValidation(p));
~~~

If `callRemoteValidation` throws on a visited element, the terminal **fails** rather than returning `false`. Unchecked elements due to short-circuiting or failure remain unverified.

Never catch all exceptions and return false to report "no valid payment," as that conflates **not found** with **dependency unavailable**. Distinguish outcomes:

- `FOUND`: valid match exists.
- `NOT_FOUND_IN_COMPLETED_SCOPE`: full scope scanned, no match.
- `ERROR/UNKNOWN`: query incomplete due to error, timeout, or incomplete source.

For side effects or whole-set checks, dedicated error handling, DLQ/quarantine, and reconciliation may be required.

### 13.5. `allMatch` checks do not replace full validation reports

A source validation pipeline can encounter many error types: missing tenant, wrong currency, timestamp parse failure, duplicate ID, out-of-range amount. `allMatch(Payment::isValid)` yields only a boolean. To build a complete error report, traverse the source with error aggregation or explicit routing, bounded resources, and source progress; never assume `allMatch` visited every record after encountering one bad record.

In the main program, the constructor rejected some invalid inputs upfront so `allIdsValid` is expected true. That is an **illustration of `allMatch` semantics**, not a complete validation pipeline for production CSV/JSON/broker payloads.

## 14. Integration with Batch, Streaming, and Distributed Processing

### 14.1. Batch: use match as a precheck, do not confuse with job outcome

Suppose a batch pinned `sourceSnapshot=S42`. You can check:

~~~java
boolean hasUnsupportedCurrency = payments.stream()
    .anyMatch(p -> !p.currency().equals("VND"));
~~~

If `true`, a job can abort before aggregation because the contract forbids multi-currency. Yet if you must export **every violating record**, `anyMatch` will not collect that list. The pipeline needs full-record validate/quarantine or SLA-compliant error reporting.

For huge inputs, stream files/chunks sequentially instead of materializing a `List`. Even though short-circuiting may skip downstream work, **always close file/stream resources properly**.

### 14.2. Short-circuiting does not replace source ACK/commit

Suppose a consumer reads offsets 0..99 and `anyMatch` spots a suspicious payment at offset 10. That **does not prove offsets 11..99 were processed or durably written**.

Never commit source position up to 99 merely because a boolean search returned true. When source progress requires the whole range processed/routed:

- Process all records in the commit unit.
- Guard dedup/event identity.
- Write durable sinks or error routes per contract.
- Only then checkpoint/ACK the contiguous partition frontier.

If the business rule is "halt job immediately on critical error," the state is **FAILED/QUARANTINED JOB**, not "finished processing 100 records."

### 14.3. Streaming: finite queries vs continuous event streams

In an event system, a worker may buffer 1,000 events and run:

~~~java
boolean dangerInCurrentBatch = batch.stream()
    .anyMatch(p -> p.amountVnd() >= threshold);
~~~

`false` here applies only to the **current batch**. It does not guarantee:

- Future micro-batches lack large events.
- Other source partitions were checked.
- No older event sits in a delayed retry queue.
- The event-time window is complete.

If the requirement spans a **10-minute window**, define time semantics, watermarks/allowed lateness, and progress across all input partitions. `Stream API anyMatch` maintains no window state and performs no distributed termination.

### 14.4. `allMatch` in continuous streaming may never finish

Asking "are all future events valid?" over an unbounded source **has no natural ending**. Upon encountering one bad event, it can conclude **false** immediately; if none appear yet, it can never guarantee **true forever**.

Replace with a bounded contract:

- "All events in snapshot S42 are valid."
- "Zero FAILED records in offsets `[100,1000)` of partition 2."
- "All records received for event-time window W under policy passed validation."
- "Up to checkpoint C42, no errors were detected within received scope."

In continuous dashboards, **PENDING/PROVISIONAL** is more honest than claiming "zero errors" before watermarks or source cuts close.

### 14.5. Distributed: local results vs system-wide results

With 3 source partitions:

~~~text
P0: no CAPTURED >= 300000
P1: has E04 = 500000
P2: no CAPTURED >= 300000
~~~

To answer system-wide:

\[
\operatorname{anyGlobal}=\operatorname{OR}
(\operatorname{any}(P0),\operatorname{any}(P1),\operatorname{any}(P2)).
\]

If one partition returns true, you can conclude **global true** when partition scope and semantics match. Yet to return **global false**, you need proof **every partition in the source cut** was fully evaluated and returned false.

Similarly:

\[
\operatorname{allGlobal}=\operatorname{AND}
(\operatorname{all}(P0),\operatorname{all}(P1),\operatorname{all}(P2)).
\]

One false partition suffices for global `allMatch=false`; global true requires results from every partition. To find the **first element globally**, you need a **global order** or priority comparator; one worker's local `findFirst` is not globally first.

### 14.6. Choosing `findAny` in distributed settings requires truly meaning "any"

Each worker can emit a candidate and the coordinator picks one. If the contract only needs **any single example** and candidates are interchangeable, this can be valid. However, if business needs:

- Earliest event by event time.
- Latest-revision event.
- Priority payment by amount/risk.
- Fair selection across tenants.

then a **comparator/selection protocol** and completeness/ordering guarantees are required. Running `findAny` on each worker and "picking whichever arrives first" only picks the **fastest responder**, not the business-first result.

### 14.7. Side-effect correctness and retries do not come from short-circuiting

If a predicate calls a database to **record a payment**, early stopping leaves remaining payments unwritten. If a worker crashes and replays, already-sent calls can duplicate effects unless the sink is idempotent.

Distinguish:

- **Pure query:** match/find returning Boolean/Optional; produces no mandatory business effects.
- **Business processor:** handles/writes every record in commit scope with checkpoints, idempotency, and error routing.
- **Report publisher:** reconciles counts/sums, source cuts, and output revisions before publishing.

Using a single short-circuit pipeline for all three roles easily causes **lost or duplicated outcomes**. Separate stages per contract.

## 15. Performance, Resources, and Observability

### 15.1. There is no rule that "findAny is always faster"

Execution duration depends on:

- **Match position and density** in data.
- Per-element cost of `filter/map/predicate`.
- Encounter order and how the source splits.
- `sequential` vs `parallel`, input size, and CPU count.
- Stateful stages like `sorted`/`distinct`, materialization costs, and memory.
- File/network sources, I/O latency, and cancellation behavior.
- Partition skew/hotspots and GC.

With only 8 records as in the example, parallel overhead exceeds sequential traversal. If the match sits at the end of a huge set, `anyMatch` scans almost everything; if absent, a finite source must scan the full scope to return false.

### 15.2. Metrics worth measuring

| Metric | Question answered |
| --- | --- |
| `queryType` (any/all/none/first/any) | Which query is running? |
| `sourceCut/partitionRange` | Over which scope was the query evaluated? |
| `result/stopReason` | FOUND, COMPLETED_NO_MATCH, ERROR, TIMEOUT? |
| `endToEndLatencyMs` | How long to return the answer? |
| `predicateCpuTime`/allocations | How expensive is the check function? |
| `recordsReadFromSource` | Is source I/O the bottleneck? |
| `bytesReadFromSource` | Did it reduce real I/O or only downstream CPU? |
| `parallelTasks/workerUtilization` | Is parallelism helping? |
| `heapPeak/GC` | Are sorted/distinct/materialization consuming state? |
| `queryCancellationCount` | Did it stop early and close resources? |
| `lateEvents/sourceLag` | Are streaming results covering the full scope? |
| `reconciliationMismatch` | Was a query misused to publish KPIs? |

**Never** rely on an `AtomicInteger` increment inside a predicate as the pipeline's "records fully processed" count. Callback counts are skewed by short-circuiting, parallelism, and optimizations. For reliable source metrics, read from **source readers/checkpoints/manifests** with defined semantics, not side effects in potentially skipped stages.

### 15.3. File I/O: early stopping does not auto-close resources

Example scanning file lines for a marker:

~~~java
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {

    boolean found = lines.anyMatch(
        line -> line.contains("ERROR")
    );

    // Remaining lines may not have been read,
    // yet try-with-resources still closes the stream.
}
~~~

The snippet requires `java.nio.file.Files`, `java.nio.file.Path`, `java.nio.charset.StandardCharsets`, `java.util.stream.Stream`, and `IOException` handling as appropriate.

I/O-backed streams require closing. `anyMatch` halting traversal does not guarantee files/sockets close promptly without resource management. Likewise, parallel I/O cancellation needs explicit policy; an in-flight blocking read may not abort instantly when another worker finds a match.

### 15.4. Meaningful benchmarks

A solid benchmark should:

1. Construct datasets with controlled **match rates** and match positions.
2. Measure small `List`s, large Lists, and real I/O sources separately.
3. Compare `anyMatch`, `filter(...).findAny()`, `findFirst`, and `min` for the **same business question**; never swap algorithms answering different questions as if equivalent.
4. Repeat across iterations, warm up the JVM, inspect GC/allocations, and keep source data constant across runs.
5. Run both sequential and parallel with appropriate CPU/thread-pool sizing.
6. Verify result correctness before reporting performance numbers; prevent dead-code elimination when results go unused.
7. Use JMH or a reliable profiler/harness for fine-grained latency comparisons rather than a couple of `System.nanoTime()` calls in a cold JVM.

**The goal is reducing latency for an accurately defined question**, not chasing minimal milliseconds for a different question.

## 16. Invariants and Test Matrix

### 16.1. Foundational invariants

**Invariant 1 — Empty source match semantics.**

\[
anyMatch(\varnothing,P)=false,\quad
allMatch(\varnothing,P)=true,\quad
noneMatch(\varnothing,P)=true.
\]

**Invariant 2 — Stopping on sufficient witness.** Once `anyMatch` sees one true witness, `allMatch` sees one false counterexample, or `noneMatch` sees one true counterexample, the logical outcome is determined.

**Invariant 3 — Do not assume exact predicate call counts.** Correctness must not depend on a callback running exactly N times under parallelism or stateful stages.

**Invariant 4 — Encounter order.** On the ordered `List` in the example, `findFirst` returns E01 in both sequential and parallel streams.

**Invariant 5 — Business time.** `min(occurredAt,eventId)` picks E03, never mistaking E01 as earliest just because E01 sits first in the List.

**Invariant 6 — `findAny` membership.** Under filter `T1/A01/CAPTURED`, any present result must belong to `{E01,E03,E05}`; never hardcode one ID.

**Invariant 7 — Safe Optional.** When no match exists, `findFirst` and `findAny` return empty; never call `.get()` unchecked.

**Invariant 8 — Single-use Stream.** After any terminal operation, create a fresh stream for the next query rather than reusing the same Stream object.

**Invariant 9 — Example source dataset.** 8 events = 6 CAPTURED + 2 FAILED; CAPTURED total 735000 VND.

**Invariant 10 — Separate search from aggregation.** A boolean/Optional from short-circuiting does not replace counts/sums or proof of source completeness.

**Invariant 11 — No business side effects.** Short-circuit predicates/filters/maps are not the place for mandatory writes or source ACKs.

**Invariant 12 — Version/time correctness.** Queries over source cuts/partitions, event times, and rule versions must be explicit when used in batch/streaming.

**Invariant 13 — Parallel correctness.** With pure predicates and immutable sources, parallel and sequential return identical booleans; `findAny` identity may vary within the valid match set.

**Invariant 14 — Resource cleanup.** File/IO-backed streams close properly even when traversal stops early.

### 16.2. Test matrix

| Scenario | Expected result | Bug caught |
| --- | --- | --- |
| Empty + `anyMatch(true)` | false | Falsely assumes match exists |
| Empty + `allMatch(false)` | true | Misses vacuous truth |
| Empty + `noneMatch(true)` | true | Mistakenly expects false |
| Empty + `findFirst`/`findAny` | `Optional.empty` | Blind `.get()` |
| Set with E04=500000 CAPTURED | anyLarge=true | Wrong filter/status |
| Set with E02/E07 FAILED | allCaptured=false | Missing status check |
| Set with all IDs valid | allIdsValid=true | Broken ID check |
| Set with no negative amounts | noneNegative=true | Broken predicate |
| T1/A01/CAPTURED ordered List | findFirst=E01 | Confused with earliest event time |
| Same filter on parallel ordered List | findFirst=E01 | Dropped order requirement |
| Same filter + `findAny` | ID in E01/E03/E05 | Asserts fixed ID |
| T1/A01 by `min(occurredAt)` | E03 | Confuses encounter order |
| Nonexistent T9 | Optional.empty | Broken missing-match handling |
| `limit(3).anyMatch(amount>=300000)` | false | Forgets `limit` changes scope |
| Full source `anyMatch(amount>=300000)` | true | Confuses prefix with whole |
| `HashSet.stream().findFirst()` | Does not promise insertion-first | Relies on nonexistent order |
| `sorted(...).findFirst()` | Smallest by comparator | Assumes upstream reads little |
| `parallel().findAny()` repeated runs | Each ID in match set | Wrong nondeterminism test |
| `allMatch` with side-effect audit | Audit incomplete on early false | Lost records |
| `Stream.of(null).findFirst()` | May throw NPE | Confuses null with empty |
| Predicate throws exception | Query errors, not false | Swallows data errors |
| Infinite source with no match | Query may never terminate | Missing deadline |
| Multi-partition source | Global false needs all partitions | Concludes from single worker |
| File source with `anyMatch` | try-with-resources closes stream | Resource leak |
| Redelivered event retry | Query doesn't auto-dedup | Double output effect |
| Daily report needing full SUM | 735000 VND in sample | Stops aggregating after match |

### 16.3. Testing with data mutations and altered encounter order

To differentiate `findFirst` and `findAny` practically:

1. Create `List.of(E01,E03,E05)` in that order; `findFirst` must pick E01.
2. Reorder to `List.of(E03,E01,E05)`; `findFirst` must pick E03.
3. Keep `occurredAt` immutable; `min(occurredAt)` still picks E03 on both sources.
4. Run `parallelStream().findAny()` repeatedly, checking **membership** without demanding outputs vary or stay fixed.
5. Test empty, single-element, all-true, all-false, and last-position-match cases.
6. Insert `limit`/`skip` and re-test **the altered query scope**.
7. Add a `sorted` step before `findFirst`; measure/observe cost after correctness is confirmed.
8. Inject source errors to ensure exceptions classify as `ERROR` rather than `NOT_FOUND`.

Never use the arbitrary result of one `findAny` run as an oracle. An implementation can return E01 every time in a given environment and still be 100% compliant with the spec.

### 16.4. Full business testing when short-circuiting appears in a pipeline

Suppose `anyMatch(highRisk)` returns true and the system rejects report publication. Verify:

- Job is marked **FAILED/QUARANTINED** or appropriate failure status, not **COMPLETED**.
- Unprocessed source positions/partitions are not ACKed as committed.
- Once fixed and retried, no data was lost because a boolean check returned true.
- If events replay, sinks produce no duplicate effects (idempotency/revisions).
- Full count/sum reports reconcile by tenant/account/window, not just existence checks.
- If only an anomaly alert is needed, the message/alert also carries an identity and retry dedup policy.

A short query can halt a job **per contract**, yet source/output state must remain accurate for resumption or investigation.

## 17. Practice Exercises with Answers

**Exercise 1 — Choosing an operation.** You only need to ask "is there any CAPTURED transaction above 300,000 VND?". Use `count` or `anyMatch`?

**Answer:** `anyMatch(p -> p.status()==CAPTURED && p.amountVnd()>300000)` expresses the existence question accurately. `count` is for when you need **how many**.

**Exercise 2 — `allMatch` on empty.** What does `Stream.<Payment>empty().allMatch(p -> false)` return?

**Answer:** `true`; no element violates the universal condition. If the requirement is "at least one record and all valid," also check non-emptiness.

**Exercise 3 — `noneMatch` on empty.** What does `noneMatch(p -> true)` return?

**Answer:** `true`; no element exists matching the predicate.

**Exercise 4 — `anyMatch` on empty.** What does `anyMatch(p -> true)` return?

**Answer:** `false` because no elements exist.

**Exercise 5 — `allCaptured`.** With the 8 sample events where E02 and E07 are FAILED, what does `allMatch(status==CAPTURED)` return?

**Answer:** `false`.

**Exercise 6 — `noneNegative`.** With all sample `amountVnd` non-negative, what does `noneMatch(amountVnd<0)` return?

**Answer:** `true`.

**Exercise 7 — `findFirst`.** Why does `filter(T1/A01/CAPTURED).findFirst()` choose E01?

**Answer:** E01 is the first matching element **in List encounter order**.

**Exercise 8 — Earliest.** E03 occurred at 10:00:05, E01 at 10:00:20. To get the earliest timestamp, what should you do?

**Answer:** `filter(...).min(Comparator.comparing(Payment::occurredAt))`; yields E03. Add `eventId` as a tie-breaker if desired.

**Exercise 9 — Parallel `findFirst`.** On the same ordered List, can `parallelStream().findFirst()` arbitrarily return E05?

**Answer:** No, because E01 precedes it and also matches; `findFirst` must preserve encounter order on ordered sources.

**Exercise 10 — `findAny`.** Which IDs can `parallelStream().filter(T1/A01/CAPTURED).findAny()` return?

**Answer:** Any of **E01/E03/E05**. No specific ID is promised, nor is it uniform random sampling.

**Exercise 11 — Empty Optional.** When filtering tenant T9 yields no matches, is calling `.get()` directly safe?

**Answer:** No. Use `isPresent/map/orElseGet/orElseThrow` per business contract.

**Exercise 12 — `limit`.** E04 has amount 500000 at position four. What does `payments.stream().limit(3).anyMatch(amount>=300000)` return?

**Answer:** `false` on the sample, since E04 lies outside the first three records; full-source returns true.

**Exercise 13 — `sorted`.** Why can `sorted(byTime).findFirst()` still read the entire source?

**Answer:** `sorted` is stateful and normally must collect/sort the entire finite upstream before knowing the first element; `findFirst` does not eliminate that work.

**Exercise 14 — `allMatch` and audits.** An `allMatch` predicate both validates and writes an audit entry. When the third record fails, are remaining records guaranteed to be audited?

**Answer:** No. `allMatch` can return false early. Move full auditing to a dedicated pipeline.

**Exercise 15 — Parallel calls.** Can you assert `parallel().anyMatch` calls the predicate exactly four times when the match sits fourth?

**Answer:** No. Parallel tasks may already have run further, and the API promises no fixed callback count.

**Exercise 16 — `HashSet`.** Does `hashSet.stream().findFirst()` identify the first inserted element?

**Answer:** No; `HashSet` does not guarantee insertion encounter order. Use `LinkedHashSet`/`List` or sort by comparator if needed.

**Exercise 17 — Infinite input.** Does `Stream.generate(() -> "ok").allMatch(s -> true)` have a natural stopping point?

**Answer:** No, because no violating element occurs. Unbounded queries require scope/deadline limits or partial/unknown outcomes.

**Exercise 18 — Global match.** P0 and P2 have no large amounts; P1 has E04. What is global `anyMatch`?

**Answer:** `true`, because only one partition needs a match. Global `false` requires proof across all partitions.

**Exercise 19 — Summing.** In the sample set of 6 CAPTURED events, what is the total?

**Answer:** **735000 VND**, comprising T1=220000 and T2=515000. The two FAILED events are excluded.

**Exercise 20 — Closing sources.** `Files.lines(path).anyMatch(...)` returned true early. Is the file always closed without try-with-resources?

**Answer:** No. I/O-backed Streams hold resources needing closing; use try-with-resources or guaranteed closing mechanisms.

**Exercise 21 — Source progress.** A worker reads a 100-record batch and `anyMatch` spots an error at record 11. Can all 100 be ACKed as finished?

**Answer:** No if the contract requires remaining records to be safely processed/routed. An early-stopping query is not a business checkpoint.

**Exercise 22 — `findAny` for payments.** To pick one payment to call a payment API without selection rules or idempotency, is `findAny` acceptable?

**Answer:** No. You need deterministic business selection rules, stable operation IDs, retry/transaction contracts, and reconciliation.

## 18. Summary and Application Checklist

### 18.1. Right-choice checklist

1. **Goal is purely boolean existence?** Use `anyMatch`.
2. **Need to prove every element satisfies condition?** Use `allMatch` and account for empty sources.
3. **Need to prove zero elements violate condition?** Use `noneMatch`.
4. **Need first element in source order?** Use `findFirst` on an ordered source.
5. **Need only any matching element?** Use `findAny` without asserting a fixed ID.
6. **Need earliest/latest by business time?** Use `min/max` with comparator and tie-breaker.
7. **Is the source scope complete?** Pin source cuts/offsets/window policies before treating `false` or `empty` as system-wide truth.
8. **Does the predicate have side effects?** If so, separate them from short-circuit queries.
9. **Does the pipeline contain stateful stages?** Check whether `sorted/distinct/skip/limit` alters cost or semantics.
10. **Is `parallelStream` worthwhile?** Benchmark, verify ordering, and never depend on callback counts.
11. **Is `Optional` handled safely?** Avoid blind `.get()`; distinguish no-match from error/unknown.
12. **Are resources closed?** `Files.lines` and I/O-backed streams require clear ownership/cleanup.
13. **Batch/stream/distributed?** Stopping a search does not replace durable state/ACKs/checkpoints/reconciliation.
14. **Final aggregate results?** Reconcile counts/sums by GroupKey/source revision rather than counting events glimpsed by a predicate.

### 18.2. Quick reference sheet

| You need... | Choose... | Do NOT infer... |
| --- | --- | --- |
| At least one valid record | `anyMatch` | All records are valid |
| All records are valid | `allMatch` | Source is non-empty |
| Zero violating records | `noneMatch` | Unread partitions are error-free |
| First element in List order | `findFirst` | Earliest business timestamp |
| Any matching element | `findAny` | Fair randomness or deterministic choice |
| Extremum by time | `min(comparator)` | Early stopping on incomplete sources |
| Total amount | `sum/reduce` | Stopping once one large amount is seen |
| Safe output | Commit/idempotency/checkpoint | A single terminal operation suffices |

**Conclusion:** `anyMatch`, `allMatch`, `noneMatch`, `findFirst`, and `findAny` allow Java Streams to **answer questions early once sufficient evidence exists**, yet each carries distinct guarantees regarding logic, empty sources, encounter order, and chosen identity. In DATA_PROCESSING, **phrase the business question accurately → choose the terminal operation → keep predicates pure → check Optional/ordering → define source cuts → reconcile outputs**. Short-circuiting saves traversal work; it **never replaces** source completeness, checkpoints, safe retries, or pipeline result guarantees.
