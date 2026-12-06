# Determinism of Processing When Running Across Multiple Nodes

> **Chapter:** Distributed Processing  
> **Module:** DATA_PROCESSING  
> **Objective:** Understand when identical data and rules yield identical results across varying workers, partitions, and completion orders; design reproducible normalization, filtering, dedup, joins, grouping, aggregation, and publishing; distinguish determinism from exactly-once, convergence, associativity, and order control.

An order-processing pipeline on one JVM reads sequentially and sums revenue by product. Scaling out to 10 workers splits the source into partitions, processes concurrently, ships intermediate results over the network, and merges them. Fast vs. slow workers, event arrival order, partition placement, retries, and rebalances can all vary between runs.

A critical requirement: **Given an unchanged input snapshot and processing contract, final business results must be equivalent even when work distribution changes.**

This is **determinism** of processing under a defined equivalence semantics. Never equate it with identical output file bytes or assume tasks always finish in the same thread schedule.

## 1. Scope of Determinism

Given locked logical input \(I\), rule version \(V\), and dependencies \(D\), an ideal pipeline can be written:

\[
O = F(I,V,D).
\]

Where:

- **I:** Snapshot or logical event set, including identifying keys and source data versions.
- **V:** Code build, business config, normalization, schema, timezone, rounding, and processing rules.
- **D:** Dimension/reference snapshots, FX rates, catalogs, and any dependencies affecting output.
- **O:** Contract-normalized result, e.g., a Map `(day, product) → total amount and transaction count`.

With identical \(I,V,D\), business determinism requires:

\[
\operatorname{canonical}(F_{P_1}(I,V,D))
=
\operatorname{canonical}(F_{P_2}(I,V,D))
\]

where \(P_1,P_2\) are any two partitionings, worker counts, or execution orders **permitted** by the contract.

**Not every pipeline must emit identical raw bytes.** Compressed files with timestamp headers or JSON objects with reordered keys can hold equivalent business results. If byte-for-byte hashes/signatures are required, add a canonical serialization contract and pin all formatting dependencies.

### Three Equivalence Levels to Separate

| Level | What Is Compared | Example |
| --- | --- | --- |
| **Business/semantic determinism** | Values by business key, rules, and scope | Daily total 395.00 USD, unique events 9 |
| **Canonical representation determinism** | Normalized form with explicit ordering | Output rows sorted by `(day, productId)`, fixed money scale |
| **Bit-for-bit reproducibility** | Exact identical output bytes | Fixed UTF-8, newlines, field order, compressor metadata |

Pick the appropriate criterion and codify it in acceptance tests. In financial reporting, a 0.01 discrepancy is never "roughly equivalent" if the contract specifies exact two-decimal precision.

## 2. Stateless Does Not Guarantee Deterministic; Deterministic Does Not Guarantee Exactly-Once

| Property | Question Answered | Example |
| --- | --- | --- |
| **Stateless** | Must prior event history be retained? | Trim and parse each event |
| **Deterministic** | Do identical input, config, and dependencies yield identical output? | Compute fee using pinned rate |
| **Idempotent effect** | Does retrying the same logical operation multiply effects? | Upsert payment by `eventId` |
| **Associative** | Can merge grouping/parenthesization change? | Integer sum within bounds |
| **Commutative** | Does reordering merge inputs change the result? | Sum of exact monetary amounts |
| **Convergent** | Do replicas applying updates eventually match? | State merge with sound conflict resolution |
| **Exactly-once effect** | How many committed effects does a logical event cause within scope? | One payment counted once across redeliveries |

A stateless function can call `Instant.now()` and emit different results on replay. Conversely, a stateful aggregation stays deterministic if state recovers cleanly, input identities are fixed, and merge laws hold.

A deterministic map applied twice to E01 emits two identical outputs. If the sink appends both, **business results double**. Thus separate **computation determinism** from **effect idempotency and transactions**.

## 3. Why Multi-Node Execution Exposes Non-Determinism

~~~mermaid
flowchart TD
    A["Immutable input snapshot"] --> B["Normalize + validate"]
    B --> C["Partition / shuffle"]
    C --> W1["Worker 1"]
    C --> W2["Worker 2"]
    C --> W3["Worker 3"]
    W1 --> P["Partial results"]
    W2 --> P
    W3 --> P
    P --> M["Merge + dedup + aggregate"]
    M --> V["Validate canonical result"]
    V --> O["Versioned sink / publish"]
~~~

Sources of non-determinism arise from:

1. **Arrival order:** Brokers preserve order within a partition, not across an entire topic.
2. **Completion order:** Workers/threads vary in speed, network jitter, and GC pauses.
3. **Repartitioning:** Changing worker counts alters shard assignments.
4. **Retries/replays:** One logical event undergoes multiple delivery attempts.
5. **Racing writes:** Two tasks write to the same key without ownership/version checks.
6. **External side effects:** Live FX lookups, external APIs, wall clocks, or unseeded randomness.
7. **Arithmetic:** Floating-point and rounding placement sensitive to merge order.
8. **Schema/serialization:** Nulls, locales, timezones, collations, and Unicode normalization differences.
9. **State/windows:** Watermarks, TTLs, and finality timing can alter which late events are accepted.
10. **Publication:** Readers may observe mixed revisions during non-atomic pointer swaps.

**A deterministic scheduler is not the primary answer.** Keeping thread schedules or network timing identical across runs is impractical. Good design makes outputs **schedule-independent** within contracted bounds.

## 4. Lock Down Input Units and Logical Keys Upfront

Each data record carries at least three distinct identity dimensions:

| Identity | Purpose | Example |
| --- | --- | --- |
| Source position | Track read progress and recovery | `(topic, partition, offset)` |
| Logical event key | Identify the same event across redeliveries | `(tenantId, eventId)` |
| Business entity/version | Distinguish entity states or mutations | `(orderId, orderVersion)` |

Two messages at two offsets can represent **the same event** on replay. Conversely, two separate transactions sharing an amount or `productId` **are not duplicates**.

### Canonicalization Contract

Example payment contract:

- Trim leading/trailing whitespace on `eventId` if the source treats outer spaces as insignificant.
- Uppercase `productId` using `Locale.ROOT` **if** the source defines it case-insensitively.
- Parse `eventTime` in UTC or explicit-offset timestamps.
- Parse `amount` as `BigDecimal` normalized to scale 2 with no silent uncontracted rounding.
- Handle blank `eventId`, invalid amounts, or bad schemas per policy with explicit reasons.
- Same `eventId` with differing canonical payloads must **flag a conflict**, never pick whichever reached a worker first.

Independent per-event normalization is usually stateless and deterministic under fixed rules/configs. However, **changing ID normalization** changes partitioning and dedup—version it explicitly.

### Snapshots Have Bounded Scope

In batch, pin file checksums/`inputSnapshotId` and reference snapshots. In streaming, specify source offset ranges, event-time cutoffs, and state/checkpoints for snapshot reconciliation. Unbounded streams have no natural end, so "identical input" requires a **pinned scope**.

## 5. Associativity and Commutativity of Merges

Across multiple nodes, partials merge:

\[
S_{\mathrm{final}} = S_1 \oplus S_2 \oplus \cdots \oplus S_n.
\]

For any merge tree to yield identical answers, operator \(\oplus\) needs:

- **Associativity:** \((a\oplus b)\oplus c=a\oplus(b\oplus c)\).
- **Commutativity:** \(a\oplus b=b\oplus a\) when partial order can vary.
- **Identity:** an identity element \(e\) such that \(e\oplus a=a\).
- **Duplicate rule:** if the same logical event appears in two partials, never count it twice.

**Non-overflowing integer sums** or **exact `BigDecimal` without precision truncation via `MathContext`** satisfy these laws when inputs share the same unit.

| Operation | Safe to Merge Partials in Any Tree? | Notes |
| --- | --- | --- |
| Count | Yes, via bounded integer addition | Duplicates inflate counts |
| `BigDecimal` money sum | Yes, with consistent scale/rounding policy | Never mix USD and EUR |
| Value Min/Max | Yes | Needs tie-breaker if returning **the winning record** |
| Average | Yes if keeping `(sum,count)` | Never take unweighted average of averages |
| Top-K | Yes with valid merge operator and stable tie-breaker | Never pick K by arbitrary order |
| Set union | Yes with canonical identity | Memory growth risk |
| String concatenation | Associative yet usually non-commutative | Order affects result |
| Subtraction | Neither associative nor commutative | Depends on merge tree |
| Floating-point sum | Not bit-exact associative in hardware | Merge order alters output bits |
| Percentile/median | Cannot merge medians by averaging | Needs raw data or compatible mergeable sketches |
| Distinct count | Exact sets or sketches | Sketches require version/accuracy and merge contracts |

### Why Average-of-Averages Fails

Given three values \(10,20,90\). One node sees 10 and 20, averaging 15. Another sees 90, averaging 90.

Averaging both node averages:

\[
\frac{15+90}{2}=52.5,
\]

whereas the true mean of all three events is:

\[
\frac{10+20+90}{3}=40.
\]

Retain **(sum,count)** and merge:

\[
(\mathrm{sum}_1,\mathrm{count}_1)
\oplus
(\mathrm{sum}_2,\mathrm{count}_2)
=
(\mathrm{sum}_1+\mathrm{sum}_2,\mathrm{count}_1+\mathrm{count}_2).
\]

Divide `totalSum / totalCount` with the rounding policy only after merging. Per-node rounding can alter the final result.

### Floating-Point Arithmetic Is a Special Case

Under IEEE 754 `double`, addition is not bit-for-bit associative. At large magnitudes:

\[
(10^{16}+(-10^{16}))+1=1,
\]

yet:

\[
10^{16}+((-10^{16})+1)\approx0
\]

because `1` vanishes against \(10^{16}\). Two reduction trees yield different bits.

For money, use **integer minor units with overflow checks** or exact `BigDecimal` contracts. For scientific `double` data, specify tolerances, fixed reduction trees, or compensated summation; never claim byte-for-byte identity on unstable parallel float reductions.

## 6. Order Is Data When Operations Are Order-Sensitive

Some merges cannot reorder unconditionally:

~~~text
Event O01 v1: status=CREATED, eventTime=09:00
Event O01 v2: status=PAID,    eventTime=09:03
~~~

"Keep whichever finishes processing last" lets slow workers overwrite newer states and replays regress status back to `CREATED`.

Define a **meaningful total order**, such as:

~~~text
(orderVersion, sourceSequence, eventId)
~~~

and take **max under that order**, after checking same-key/version payloads for conflicts. If sources provide `eventTime` at coarse 1-second resolution, two updates can tie in timestamp; use explicit tie-breakers or conflict policies instead of `Map` iteration order.

**Never use `eventId` arbitrarily as a business tie-breaker** if `eventId` does not reflect mutation order. Use it only for stable display ordering or *contract-approved tie-breaks*. State order must come from an authoritative source field.

### Top-K Also Needs Tie-Breakers

If two products tie in revenue, top-1 picks A or B depending on reduction order when comparing revenue alone. A complete comparator might be:

1. Revenue descending.
2. `productId` ascending (when contract permits this tie-break).

Then reordering input data leaves top-K invariant.

## 7. Distributed Fixture: Same Data, Multiple Topologies

Suppose snapshot `S42` holds **11 raw messages**: 9 logical events and 2 payload-identical replays. Currency is USD, `eventId` is stable across retries, and business dates are resolved.

| Message | `eventId` | UTC Date | Product | Amount | Interpretation |
| ---: | --- | --- | --- | ---: | --- |
| 1 | E01 | 2026-11-26 | A | 100.00 | Unique |
| 2 | E02 | 2026-11-26 | A | 40.00 | Unique |
| 3 | E03 | 2026-11-26 | B | 30.00 | Unique |
| 4 | E04 | 2026-11-27 | B | 50.00 | Unique |
| 5 | E05 | 2026-11-27 | A | 20.00 | Unique |
| 6 | E06 | 2026-11-27 | C | 10.00 | Unique |
| 7 | E07 | 2026-11-28 | C | 70.00 | Unique |
| 8 | E08 | 2026-11-28 | B | 60.00 | Unique |
| 9 | E09 | 2026-11-28 | A | 15.00 | Unique |
| 10 | E03 | 2026-11-26 | B | 30.00 | Replay of E03 |
| 11 | E09 | 2026-11-28 | A | 15.00 | Replay of E09 |

Canonical totals by `(day, product)`:

| Day | A (USD) | B (USD) | C (USD) | Total |
| --- | ---: | ---: | ---: | ---: |
| 26/11 | 140.00 | 30.00 | 0.00 | 170.00 |
| 27/11 | 20.00 | 50.00 | 10.00 | 80.00 |
| 28/11 | 15.00 | 60.00 | 70.00 | 145.00 |
| **Total** | **175.00** | **140.00** | **80.00** | **395.00** |

\[
11\ \mathrm{raw}=9\ \mathrm{unique}+2\ \mathrm{replay}.
\]

If dedup resets per partition/chunk and replays hit different branches, totals inflate. Correct systems rely on **logical event identity** and verified merging.

### Varying Work Splits

- Topology A: 2 worker partitions.
- Topology B: 3 worker partitions.
- Topology C: 4 worker partitions.
- Topology D: 5 worker partitions.
- Within each topology, shuffle the arrival order of the same 11 messages.

Canonical output must always be **9 unique events, 2 replays, totaling 395.00 USD**, with each day/product cell preserved. Worker completion order must never enter monetary calculations.

## 8. Java 17: Deterministic Dedup and Aggregation Across Partitions

The example below uses **Java Collections and the Stream API** to simulate 2–5 nodes. Each partition processes independently via `parallelStream`, returns a local `Map`, and merges at a verified boundary.

**Pinned assumptions:**

- Same raw message list with no external additions/mutations.
- `eventId` is logical identity in the snapshot; replays sharing an ID must share **identical canonical payloads**.
- USD amounts have exact scale 2 with no undeclared rounding.
- Business dates parse from ISO 8601 `LocalDate`.
- `productId` normalizes to A/B/C per contract.
- Result map sorts by `(day,productId)` with a total comparator.
- Each worker creates local state; none writes to a shared global `HashMap`.
- Merge uses associative/commutative `(exact sum, count)` over valid inputs.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class DistributedDeterminismDemo {
    record Raw(
        String eventId,
        String dayText,
        String productId,
        String amountText
    ) {}

    record Payment(
        String eventId,
        LocalDate day,
        String productId,
        BigDecimal amount
    ) {}

    record GroupKey(
        LocalDate day, String productId
    ) implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            if (byDay != 0) {
                return byDay;
            }
            return productId.compareTo(other.productId);
        }
    }

    record Aggregate(BigDecimal sum, long count) {
        Aggregate {
            Objects.requireNonNull(sum);
            if (count < 0) {
                throw new IllegalArgumentException(
                    "Negative count"
                );
            }
        }

        Aggregate plus(Aggregate other) {
            return new Aggregate(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }

        static Aggregate of(Payment payment) {
            return new Aggregate(payment.amount(), 1L);
        }
    }

    record Summary(
        SortedMap<GroupKey, Aggregate> groups,
        int rawCount,
        int uniqueCount
    ) {
        Summary {
            groups = Collections.unmodifiableSortedMap(
                new TreeMap<>(groups)
            );
        }

        int replays() {
            return rawCount - uniqueCount;
        }

        BigDecimal grandTotal() {
            return groups.values().stream()
                .map(Aggregate::sum)
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );
        }
    }

    static String required(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException(
                "Missing required value"
            );
        }
        return input.trim();
    }

    static Payment normalize(Raw raw) {
        Objects.requireNonNull(raw);

        String id = required(raw.eventId());
        LocalDate day = LocalDate.parse(
            required(raw.dayText())
        );
        String product = required(raw.productId())
            .toUpperCase(Locale.ROOT);

        if (!Set.of("A", "B", "C").contains(product)) {
            throw new IllegalArgumentException(
                "Unknown product: " + product
            );
        }

        BigDecimal amount = new BigDecimal(
            required(raw.amountText())
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be positive"
            );
        }

        return new Payment(id, day, product, amount);
    }

    // Valid duplicates must match canonical payload identically.
    // This merge never picks an arbitrary first-arriving record.
    static Payment sameOrFail(Payment a, Payment b) {
        if (!a.equals(b)) {
            throw new IllegalStateException(
                "Conflicting eventId: " + a.eventId()
            );
        }
        return a;
    }

    static Map<String, Payment> localDedup(
            List<Payment> shard) {
        return shard.stream().collect(
            Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                DistributedDeterminismDemo::sameOrFail,
                TreeMap::new
            )
        );
    }

    static Summary execute(
            List<Raw> input, int nodeCount) {
        if (nodeCount <= 0) {
            throw new IllegalArgumentException(
                "nodeCount must be positive"
            );
        }

        // Normalize before choosing shards: canonical identity.
        List<Payment> canonical = input.stream()
            .map(DistributedDeterminismDemo::normalize)
            .toList();

        List<List<Payment>> partitions =
            new ArrayList<>();
        for (int i = 0; i < nodeCount; i++) {
            partitions.add(new ArrayList<>());
        }

        // In-Java demo routing, not a network shuffle.
        for (Payment payment : canonical) {
            int shardId = Math.floorMod(
                payment.eventId().hashCode(), nodeCount
            );
            partitions.get(shardId).add(payment);
        }

        // Each worker processes local state only.
        List<Map<String, Payment>> partials =
            partitions.parallelStream()
                .map(DistributedDeterminismDemo::localDedup)
                .toList();

        // Global reconcile: validates duplicates even across shards.
        TreeMap<String, Payment> unique =
            new TreeMap<>();
        for (Map<String, Payment> partial : partials) {
            partial.forEach(
                (id, payment) ->
                    unique.merge(
                        id, payment,
                        DistributedDeterminismDemo::sameOrFail
                    )
            );
        }

        // Mergeable aggregate = (exact sum, count).
        SortedMap<GroupKey, Aggregate> grouped =
            unique.values().stream().collect(
                Collectors.toMap(
                    payment -> new GroupKey(
                        payment.day(), payment.productId()
                    ),
                    Aggregate::of,
                    Aggregate::plus,
                    TreeMap::new
                )
            );

        return new Summary(
            grouped, input.size(), unique.size()
        );
    }

    static Raw r(
            String id, String day,
            String product, String amount) {
        return new Raw(id, day, product, amount);
    }

    public static void main(String[] args) {
        List<Raw> source = List.of(
            r("E01","2026-11-26","A","100.00"),
            r("E02","2026-11-26","A","40.00"),
            r("E03","2026-11-26","B","30.00"),
            r("E04","2026-11-27","B","50.00"),
            r("E05","2026-11-27","A","20.00"),
            r("E06","2026-11-27","C","10.00"),
            r("E07","2026-11-28","C","70.00"),
            r("E08","2026-11-28","B","60.00"),
            r("E09","2026-11-28","A","15.00"),
            r("E03","2026-11-26","B","30.00"),
            r("E09","2026-11-28","A","15.00")
        );

        Summary baseline = execute(source, 2);

        // Vary partition counts and permute input order:
        // Canonical business result must remain unchanged.
        List<Raw> shuffled = new ArrayList<>(source);
        Collections.shuffle(shuffled, new Random(37));

        for (int nodes : List.of(2, 3, 4, 5)) {
            Summary direct = execute(source, nodes);
            Summary reordered = execute(shuffled, nodes);

            if (!baseline.equals(direct)
                    || !baseline.equals(reordered)) {
                throw new AssertionError(
                    "Different result with nodes=" + nodes
                );
            }
        }

        // Same ID with differing canonical payload must fail,
        // never using arrival-order first-wins.
        List<Raw> conflict = new ArrayList<>(source);
        conflict.add(
            r("E03","2026-11-26","B","31.00")
        );
        boolean conflictRejected = false;
        try {
            execute(conflict, 3);
        } catch (IllegalStateException ex) {
            conflictRejected = true;
        }
        if (!conflictRejected) {
            throw new AssertionError(
                "Conflicting duplicate was accepted"
            );
        }

        // Product totals to cross-check daily sums.
        SortedMap<String, BigDecimal> byProduct =
            baseline.groups().entrySet().stream()
                .collect(Collectors.toMap(
                    entry -> entry.getKey().productId(),
                    entry -> entry.getValue().sum(),
                    BigDecimal::add,
                    TreeMap::new
                ));

        if (baseline.rawCount() != 11
                || baseline.uniqueCount() != 9
                || baseline.replays() != 2
                || baseline.grandTotal().compareTo(
                    new BigDecimal("395.00")
                ) != 0) {
            throw new AssertionError(
                "Expected fixture totals not met"
            );
        }

        System.out.println(
            "raw=" + baseline.rawCount()
            + " unique=" + baseline.uniqueCount()
            + " replays=" + baseline.replays()
        );
        baseline.groups().forEach(
            (key, value) -> System.out.println(
                key.day() + "/" + key.productId()
                + "=" + value.sum()
                + " count=" + value.count()
            )
        );
        System.out.println("byProduct=" + byProduct);
        System.out.println(
            "grandTotal=" + baseline.grandTotal()
        );
        System.out.println("testedNodes=2,3,4,5");
        System.out.println(
            "conflictingDuplicateRejected="
            + conflictRejected
        );
    }
}
~~~

Expected main output:

~~~text
raw=11 unique=9 replays=2
2026-11-26/A=140.00 count=2
2026-11-26/B=30.00 count=1
2026-11-27/A=20.00 count=1
2026-11-27/B=50.00 count=1
2026-11-27/C=10.00 count=1
2026-11-28/A=15.00 count=1
2026-11-28/B=60.00 count=1
2026-11-28/C=70.00 count=1
byProduct={A=175.00, B=140.00, C=80.00}
grandTotal=395.00
testedNodes=2,3,4,5
conflictingDuplicateRejected=true
~~~

### Understanding the Example's Boundaries

- This is an in-JVM partitioning simulation. **`parallelStream` does not provide distributed shuffles, broker offsets, checkpoints, or exactly-once sinks**.
- Java's `String.hashCode` is spec-defined for Java strings; modulo by `nodeCount` is only demo routing. Production must pin hash/serialization/partition versions and plan state migration when changing partition counts.
- Because normalization happens **before routing**, contract-equivalent IDs hit the same logical partition. Routing on raw IDs while deduping on normalized IDs can send equivalent records to separate workers.
- Each shard keeps only a local `Map`. Never write to an unsynchronized shared `HashMap` inside `parallelStream`.
- Aggregation runs on the **9 unique events** post-dedup; never use raw delivery totals as business metrics.
- Results sort via `TreeMap` instead of treating `HashMap` iteration order as a serialization standard.
- Testing shuffles across 2–5 topologies is **property testing** on a fixture, not proof every production workload is deterministic.
- Code omits durable state, watermarks, fault injection, and transactional publishing; those belong to real distributed engineering.

## 9. Why Dedup and Reduce Placement Must Be Right

A common bug is summing money on each worker first, then having the coordinator add partial sums:

~~~text
Worker 1: E03=30 → sum(B)=30
Worker 2: E03 replay=30 → sum(B)=30
Coordinator: sum(B)=60
~~~

Once reduced to **two plain numbers `30`**, the coordinator cannot tell whether they came from two distinct payments or one replayed event. When sources allow redeliveries:

1. **Dedup before aggregating** where full identity scope exists; or
2. Record contributions keyed by `eventId` and merge on unique keys before summing; or
3. Use a state/sink protocol ensuring each event applies at most once in business scope.

Commutative addition cannot repair a sum that already lost event identity. **Sum is associative and commutative over money, yet not idempotent when the same payment adds twice.**

### Valid Duplicate Merging Is an Assertion Check

Given two copies with identical `eventId` and canonical payload, merging produces that same record regardless of order:

\[
\mathrm{merge}(e,e)=e.
\]

If two records share a key yet differ in payload, **never silently pick first or last** unless the contract defines an authoritative version and comparator. For immutable events, that is a conflict to flag.

A first-wins rule depends on worker timing, easily flipping outputs across runs. Picking the largest `eventTime` still breaks if two differing records share the same timestamp.

### Do Not Confuse Retaining One Event With Handling Valid Updates

In CDC, the same `entityId` with increasing `sourceVersion` is a **valid update**, not a replay. Dedup keys may be `(entityId, changeSequence)`, while the current view picks the highest version with conflict rules. Dropping all subsequent records after seeing `entityId` once erases business updates.

## 10. Stream API: Ordering, Side Effects, and Parallel Reduction

The Java Stream API separates two concepts:

- **Encounter order:** logical source order, e.g., in an ordered `List`.
- **Execution order:** actual order lambdas execute across threads.

In parallel streams, execution order varies freely. Terminal ops like `forEach` can fire callbacks out of encounter order. When deterministic presentation order is needed, use comparators or explicit ordering ops.

### Anti-Pattern: Writing Into a Shared Mutable Map

~~~java
// Do NOT do this: HashMap is not thread-safe
Map<String, BigDecimal> totals = new HashMap<>();
payments.parallelStream().forEach(payment -> {
    BigDecimal old = totals.getOrDefault(
        payment.productId(), BigDecimal.ZERO
    );
    totals.put(
        payment.productId(),
        old.add(payment.amount())
    );
});
~~~

This loses updates, races, or corrupts memory—non-deterministic. Swapping to `ConcurrentHashMap` alone still fails if using non-atomic `get` + `put`, aside from missing duplicate-identity checks.

### Proper Approach: Collectors With Explicit Merge Laws

~~~java
Map<String, BigDecimal> totals =
    uniquePayments.parallelStream().collect(
        Collectors.toMap(
            Payment::productId,
            Payment::amount,
            BigDecimal::add,
            TreeMap::new
        )
    );
~~~

Applied only on `uniquePayments` (post-dedup), sharing one currency, with normalized `BigDecimal`s; the sum merge is exact and the collector manages thread-local partial maps with zero shared-Map side effects.

### `findAny`, `findFirst`, and Record Selection

- **`findAny`:** free to return any matching element; never use to pick an authoritative candidate among multiples.
- **`findFirst`:** relies on encounter order if ordered; real distributed topologies often lack stable encounter order.
- **`min/max`:** deterministic only when the comparator is total and ties/conflicts follow contract rules.
- **`limit/skip`:** on unordered or repartitioned streams, "first 100 rows" can shift sets. For stable sampling, use deterministic hashing/ranking by `(eventId, seed, algorithmVersion)`.

Never call `System.currentTimeMillis`, unseeded random, or live external services inside lambdas and claim reproducibility. If sampling is part of business logic, pin a deterministic hash on `(eventId, seed, algorithmVersion)`.

## 11. Joins Can Alter Results Even When Sums and Dedup Are Right

Joining a time-varying reference table breaks determinism when workers query **current live values** at different moments.

Example:

~~~text
Payment P01:
  eventTime=2026-11-26T09:00:00Z
  productId=SKU-7
  amount=100.00 USD

Category history:
  SKU-7 = A, valid [2026-11-01, 2026-11-28)
  SKU-7 = B, valid [2026-11-28, ... )
~~~

If worker 1 looks up the catalog on Nov 26 and worker 2 on Nov 29, P01 gets different categories even though the payment never changed.

### Contracted Temporal / As-Of Joins

For event time \(t\) and non-overlapping dimension validity intervals:

\[
\mathrm{dimension}(key,t)
=
\mathrm{row}\ \text{where } validFrom\leq t<validTo.
\]

Pin **reference snapshots/versions** and valid-time selection rules. If a dimension updates retroactively in a warehouse, reprocessing must identify affected facts and update downstream aggregates.

~~~sql
SELECT p.event_id, p.amount, d.category
FROM payments p
JOIN product_category_history d
  ON p.product_id = d.product_id
 AND p.event_time >= d.valid_from
 AND p.event_time <  d.valid_to
WHERE p.input_snapshot_id = :snapshot_id
  AND d.reference_snapshot_id = :ref_snapshot_id;
~~~

Illustrative SQL only. Handle open-ended null `valid_to` explicitly; overlapping intervals in the dimension multiply rows and inflate sums.

### Join Cardinality Is an Invariant

If each payment must match **exactly one** dimension row by `productId + eventTime`, assert match count per event before summing.

Two dimension rows matching P01 emit two `100.00` rows, turning `SUM` into `200.00` even though `BigDecimal` addition is completely deterministic. **Determinism does not mean business correctness** if data models or references are broken.

### Network Lookups Can Be Impure

If a remote lookup returns a newer snapshot on retry, the same event yields a different category without code changes. Require as-of/versioned APIs or persist enrichment decisions by key/version so replays reuse identical values.

## 12. Windowing: Determinism Requires Explicit Cutoffs, Watermarks, and Finality

An event with:

~~~text
eventId=E50
eventTime=09:04:20
processingArrival=09:07:30
amount=20.00
~~~

belongs semantically to window **[09:00,09:05)**. Yet if that window finalized before arrival, streaming policies may route it to a late side output instead of adding it to the window.

Separate two distinct goals:

1. **Deterministic window assignment:** compute `windowStart` from `eventTime`, timezone, and fixed window spec.
2. **Deterministic accepted set/output:** which events land before finality depends on watermark progression, grace/allowed lateness, source order, and replay cutoffs.

Pinning only the *set of event IDs* without pinning arrival order and watermark traces lets two streaming runs under "drop after final" produce different accepted sets. That is not necessarily a bug—it reflects the chosen **operational time semantics**.

### Scoping Replay Tests Properly

A streaming replay test must pin:

- Input records and source positions.
- Event time inside each record.
- Processing/arrival order or trigger schedule if policy depends on it.
- Watermark trace, idle partition policy, and allowed lateness.
- Window spec, timezone, and state TTL.
- `ruleVersion`, reference snapshot, and output revision semantics.

Once pinned, compare state/output at identical boundaries; never compare a full batch recompute over all events directly against a finalized stream that intentionally routed overly late rows to a side output and declare the code broken.

### Revised Outputs Must Still Be Revision-Deterministic

A window might emit `provisional=100`, `correction=120`, `final=120`. These are three **snapshots/revisions**, not three transactions summing to 340.

Sinks need keyed upserts or changelogs/retractions with clear `operationId`s and semantics. If the network delivers revision 2 before revision 1, readers must never let revision 1 overwrite newer state; compare revisions/epochs under contract comparators.

## 13. Partitioning, Shuffles, and Scale-Out: State Moves, Values Must Not Change

In distributed processing, mapping events to partitions is:

\[
p(e)=\mathrm{partition}(\mathrm{canonicalKey}(e)).
\]

Worker count decides where an event executes, yet **must never change that event's monetary value**.

### Stable Partitioning Does Not Mean Static Placement

Scaling partitions from 2 to 5 remaps most keys under modulo. Per-business-key outputs must remain identical after state/chunks migrate or rebuild cleanly.

Production requires defining:

- Hash algorithm and version, canonical serialized bytes, and pinned seed.
- Logical partitions / key groups distinct from physical worker counts.
- Epoch-tagged mappings from logical partition → worker.
- State migration and aligned source offsets.
- Ownership, leases, and fencing blocking dual writers per key.
- Readiness conditions before new workers serve live traffic post-restore.

**A stable hash does not mean owners never change.** Consistent hashing / key-group mapping cuts state movement without automatically solving dedup or late commits.

### Pick Partition Keys to Serve State

| Key | Benefit | Risk |
| --- | --- | --- |
| `eventId` | Replays of same ID hit same shard | Product aggregation needs another shuffle |
| `productId` | Easy product grouping | Hot products cause skew |
| `(day,productId)` | Fits daily aggregates | Hot groups still overload |
| Random | Roughly balanced row counts | Dedup must reconcile across shards |
| Source partition | Easy offset tracking | Business keys split across partitions |
| Canonical business key | Contract-aligned routing | Changing normalization/hash forces migration |

If two workers share a business key with separate state, local sums stay fine while global sums break if the coordinator misses a partial or overwrites improperly.

### Hot Keys and Local Combine

If one product holds 80% of transactions, one owner handling every contribution bottlenecks. You can split partial aggregates by `(productId, shardId)` and combine, provided merging is associative over the domain and inputs are deduplicated. **Shard splitting must never inflate revenue from replays.**

### Global Ordering Has a Cost

Multiple partitions have no natural global order. If business requires a single sequence, use an authoritative sequencer or full-information keyed merge, often needing buffers and cutoffs. For commutative sums/counts, avoid forcing global ordering that crushes throughput.

## 14. Stateful Processing, Checkpoints, and Deterministic Replay

A windowed operator's state may retain:

~~~text
key=(productId, windowStart)
sum=...
count=...
seenEventIds=...
lastAppliedSourceSequence=...
windowFinality=...
outputRevision=...
~~~

On worker failure, checkpoints must restore **both state and matching source progress**. Saving only the total Map without dedup/offsets risks double-counting; saving only offsets without computed sums loses money.

### Consistent Cut

Checkpoints must capture a valid cut across operators, in-flight messages, and source positions—whether via aligned barriers, unaligned checkpoints with in-flight buffers, or transactional snapshots. Never use "highest fetched offset" as the recovery point.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant W as Keyed worker
    participant C as Checkpoint store
    participant O as Sink
    S->>W: Event E05 at source offset 200
    W->>W: Normalize, dedup, update state
    W->>C: State + consistent source position
    C-->>W: Checkpoint durable
    W->>O: Commit output using engine sink protocol
    O-->>W: Confirm sink effect
    Note over S,O: Commit ordering depends on engine and sink
~~~

This diagram shows the coordinating components **without mandating one fixed commit order for all engines**. Some sinks require checkpoint-coupled transactions to avoid gaps between state and output.

| Crash Point | Risk | Recovery Requirement |
| --- | --- | --- |
| Post-fetch, pre-compute | Event redelivered | Progress not yet advanced |
| Post-RAM update, pre-checkpoint | New state lost | Replay from checkpoint |
| Post-checkpoint, pre-sink commit | State exists while output is missing | Coordinated sink/checkpoint protocol |
| Post-sink commit, pre-ACK | Source replays | Idempotent/transactional sink effect |
| Post-revision 2, pre-notify | Consumer receives old revision | Version checks and ordering |
| Rebalance while old worker runs | Dual writers | Leases/epochs/fencing |
| Incompatible state schema | Corrupt restore | Verified migration or rebuild |

**Deterministic transforms do not guarantee exactly-once sinks.** Appending on every attempt still inflates totals on replay.

### Versioned State Migration

Changing state from `(sum)` to `(sum,count)` leaves old checkpoints missing counts needed for averages. Write invariant-checked migrations or rebuild from raw/changelog data instead of feeding old state into new code and calling it deterministic.

Record `stateSchemaVersion`, `sourceSnapshotId`, `ruleVersion`, `referenceVersion`, and `checkpointId`, checking compatibility on restore.

## 15. Side Effects, Consistency, and Out-of-Order Results

An old worker can emit outputs after a new worker:

~~~text
Worker A, epoch=10: total(A)=140.00, revision=3
Worker B, epoch=11: total(A)=175.00, revision=4
Network delivers B first, then A
~~~

If the sink uses "last arrival wins," final output regresses to `140.00`. Sinks must enforce ownership epochs, revisions, and lineage rather than wall-clock timestamps across skewed machines.

### Explicit Output Version Boundaries

~~~text
datasetId
logicalKey=(day, productId, currency)
inputSnapshotId
ruleVersion
referenceSnapshotId
writerEpoch
outputRevision
value
validationStatus
~~~

Sinks can perform conditional upserts accepting only newer revisions with valid lineage. Same `(logicalKey,revision)` with differing payload must raise a conflict instead of picking first arrival.

### Three Non-Interchangeable Concepts

1. **At-least-once delivery:** one event may process across multiple attempts.
2. **Exactly-once effect within sink scope:** one logical operation causes one committed effect via transactions/idempotency/coordination.
3. **Deterministic calculation:** identical inputs, rules, and dependencies yield identical outputs.

A Stream `map` computing fees and sending emails can be deterministic in fee math yet send duplicate emails on replay. Separate **pure transformations** from side-effect executors carrying `operationId`s.

### Staging and Full-Batch Publication

Shards write staging by `(runId,taskKey,outputRevision)`. The coordinator waits for all required shards and validation before atomically publishing one revision. If shard C fails while A/B succeed, never publish a C-less report as final. On retry, reuse existing staging only if input snapshot, schema, rules, and dependencies match.

### Transactional Outbox

When updating a DB and emitting downstream events, write the business change and outbox row inside one DB transaction. Publishers deliver with retries/idempotency keys; consumers still deduplicate against lost ACKs. Never hold DB transactions open across long HTTP retries.

## 16. Reproducibility Manifest: Never Let Hidden Dependencies Decide Results

Auditable, reproducible runs should persist these metadata dimensions:

~~~yaml
runId: sample-run-S42-v3
dataset: daily-payment-summary
inputSnapshotId: S42
inputFingerprint: sha256-canonical-input-manifest
logicalIdentityContract: tenantId-eventId-v1
schemaVersion: payment-clean-v3
normalizationVersion: normalize-v2
algorithmVersion: daily-sum-v3
codeBuild: example-build-revision
referenceSnapshotId: catalog-C17
eventTimeZone: UTC
windowSpecVersion: day-utc-v1
dedupPolicy: identical-payload-or-conflict
decimalPolicy: USD-scale-2-exact
partitionHashVersion: key-hash-v1
outputRevision: R7
publishPolicy: validate-then-swap
~~~

This is an **illustrative manifest**, not a framework-specific schema. Versions must point to immutable, retrievable artifacts/snapshots.

| Dependency | If Unpinned | Control |
| --- | --- | --- |
| Input | Files/CDC shift mid-run | Snapshot ID, checksums, source ranges |
| Algorithm | Rounding/dedup code changes | Build and semantic rule versions |
| Config | Feature flags/thresholds shift | Config snapshots |
| Reference | Joins read varying current rows | As-of / reference snapshots |
| Timezone/locale | Dates/money parse differently | `ZoneId`, `Locale`, canonical form |
| Precision | Reduction order shifts bits | Exact math or tolerance contracts |
| Sampling | Random draws vary | Stable hash + seed/version |
| Partition scheme | State placement moves | Hash/serializer versions and migrations |
| Window policy | Accepted late set shifts | Watermark traces/cutoffs/lateness |
| State schema | Checkpoints fail to restore | Migration versions |
| Sink | Stale revision overwrites newer | Conditional writes + fencing |

**An `algorithmVersion` label alone is insufficient** if dimensions or input snapshots update retroactively. Identical version names with differing \(I\) or \(D\) are no longer the same computation.

### Canonical Fingerprinting

To compare hashes across runs:

1. Select the exact logical output fields.
2. Normalize decimals, timestamps, nulls, and Unicode per contract.
3. Sort records by full composite key.
4. Fix field order and UTF-8 encoding.
5. Fix newlines, escaping, and `BigDecimal` formatting.
6. Hash the published **canonical bytes**.
7. Retain counts/sums, manifests, and digests to investigate mismatches.

Never hash arbitrary `HashMap` serializations or timestamped file headers as proof of semantic determinism. When bytes differ, first separate **wrong data** from **formatting differences**.

## 17. When Performance Optimizations Expose Non-Determinism

Multi-node pipelines balance throughput, latency, and reproducibility. Optimizations safe sequentially can diverge under partial execution.

| Optimization | Benefit | Risk | Safeguard |
| --- | --- | --- | --- |
| Parallel map/filter | Higher CPU throughput | Lambdas touch shared mutable state | Pure functions and isolated state |
| Parallel reduce | Faster aggregation | Non-associative merges or `double` | Valid merge laws; exact math/tolerances |
| Repartition | More workers | Keyed state moves wrongly; duplicates | Snapshots/migrations/fencing |
| Local pre-aggregation | Smaller shuffles | Premature dedup inflates counts | Aggregate only unique contributions |
| Speculative execution | Cuts straggler latency | Two attempts both emit output | Stable task keys, one logical commit |
| Reference caching | Cuts lookups | Worker caches hold mixed versions | Pinned reference snapshots |
| Async enrichment | Higher concurrency | Responses reorder; mutable lookups | Version/as-of queries, ordering policies |
| Micro-batching | Cuts sink overhead | Misaligned source progress | Committed ranges and idempotency |
| Early window triggers | Lower result latency | Stale revisions overwrite newer | Window keys/revisions + conditional sink updates |
| Approximate sketches | Smaller state | Incompatible merges; unpinned seeds | Pinned algorithm/seed/version/tolerances |
| Random sampling | Fewer rows processed | Different workers sample differently | Stable key-based sampling |

### Speculative Execution and Task Identity

A slow task runs twice on two workers, taking the faster attempt's output. Even when both compute identical values, **never append both** independently. Coordinator or sink must accept **one logical effect** by `taskKey/outputRevision` and proper fencing tokens.

### Cache Versioning and Non-Deterministic Enrichment

If worker 1 caches catalog C17 while worker 2 uses C18, dependencies diverge. Caching for lower latency is valid only when all workers pin **the same reference version**, or enrichment outputs store provenance with correction paths on version updates.

### Approximations Require Explicit Contracts

For cardinality or quantile sketches, differing topologies can yield slightly different estimates. Do not call expected variance a "non-determinism bug" when approximations are intentional, yet explicitly state:

- Error bounds, confidence levels, or tolerances.
- Stable seeds and hash algorithms if reproducibility is required.
- Merge compatibility across sketch instances.
- Duplicate-event handling.
- Serialization/checkpoint versions and reference changes.
- Acceptance tests matched to sketch semantics rather than faking exact-value oracles.

**Approximation is no license for silent data loss.** Input scope and completeness still require verification independent of sketch error bounds.

### Determinism and Backpressure

If sources emit 10,000 events/s while the sink commits 8,000 events/s, backlog grows by 2,000 events/s—roughly **120,000 lagging events** after 60 seconds in a simple model before buffering/retention limits.

To avoid arbitrarily altering the accepted set:

- Enforce bounded queues and upstream backpressure.
- Use retry budgets, timeouts, and in-flight request limits.
- Ensure queued/pending events remain durably replayable.
- Never push artificial watermarks just to purge state when downstream lags.
- If load shedding/sampling is permitted, record the policy and coverage in the manifest.

**Determinism does not erase capacity constraints.** A pipeline accurate on 100 test events will still drop data or time out under production load without proper queueing and checkpoints.

## 18. Verifying Determinism With Invariants and Fault Injection

Never just run twice and compare grand totals. QA must verify **per-key** values, input counts, duplicates, versions, and state boundaries.

### 18.1. Fixture Invariants

Raw input contains 11 messages:

\[
N_{\mathrm{raw}}=
N_{\mathrm{unique}}+N_{\mathrm{replays}}
=9+2=11.
\]

Unique events per day:

\[
N_{26/11}=3,\quad N_{27/11}=3,\quad N_{28/11}=3.
\]

Daily totals:

\[
T_{26/11}=170,\quad T_{27/11}=80,\quad T_{28/11}=145.
\]

Snapshot grand total:

\[
T=170+80+145=395\ \mathrm{USD}.
\]

By product:

\[
T_A=175,\quad T_B=140,\quad T_C=80,\quad
T_A+T_B+T_C=395.
\]

Every reconciliation must share identical snapshots, currencies, canonicalization, and `ruleVersion`. Never confuse **raw delivery** counts with **unique business event** counts in revenue reporting.

### 18.2. Functional Test Matrix

| Test | Intentional Variation | Expected Outcome |
| --- | --- | --- |
| 2-node topology | Hash partition by `eventId` | 9 unique, total 395.00 |
| 3, 4, 5-node topologies | Change partitioning | Identical per `(day,product)` |
| Permuted input order | Shuffle same multiset | Identical canonical `Summary` |
| Reordered shard merges | Reverse partial merge order | Equivalent results |
| Multi-threaded run | `parallelStream` with local state | Zero races or lost updates |
| Replay E03/E09 | Same ID/payload | No inflated sums/counts |
| Cross-partition replay | Change routing/version in test | Global dedup prevents duplicate effects |
| Same `eventId`, differing amount | `E03=31.00` instead of `30.00` | Conflict raised, never first-wins |
| Amounts `10.0` vs `10.00` | Contract normalizes scale 2 | Canonical equality holds |
| Amount `10.005` | No silent rounding | Invalid/quarantined per contract |
| Whitespace in `eventId` | Contract trims | Routing and dedup use canonical ID |
| Product case difference | `A` vs `a` per policy | Maps to single canonical product |
| Unknown product | Product `D` | Invalid; never silently merged into A/B/C |
| Multiple currencies | USD and EUR | Never summed together |
| Null fields | Missing ID or timestamp | Explicit policy decision; never silently lost |
| Tied A/B top-K totals | Top-K tie-breaker | Deterministic order/selection |
| Latest record timestamp tie | Two versions share timestamp | Uses authoritative sequence or conflict |
| Averages across uneven chunks | 10, 20, 90 | Merges sum/count to 40, never 52.5 |
| Non-associative `double` sum | Large magnitude gaps | Contract tolerance or exact strategy |
| Dimension version change on JOIN | C17 vs C18 | Distinct dependency runs; never compared as identical input |
| Overlapping temporal JOIN | Fact matches two rows | Data quality failure; money not doubled |
| Reordered `eventTime` | Same data timestamps | Stable window keys |
| Differing watermark trace | Different window closure | Never claim identical accepted set if trace-dependent |
| State schema upgrade | `sum → (sum,count)` | Clean migration/rebuild; no bogus restore |
| Sink gets rev2 before rev1 | Network reordering | Latest revision remains rev2 |
| Stale worker post-rebalance | Expired epoch | Late commit rejected |
| Replay after lost ACK | Identical logical event | Single sink effect |
| Speculative duplicate task | Two attempts for same `taskKey` | Single logical publication |
| Empty shard/partition | Zero events | Identity aggregate; no dummy payments |
| Sustained backpressure | Sink slower than source | Pending data replayable; lag monitored |

### 18.3. Property-Based / Metamorphic Tests

Instead of fixed fixtures alone, generate diverse valid payment sets using **recorded seeds**, unified identity contracts, and decimal rules. For each set:

1. Compute a sequential reference over unique events.
2. Split events into 1, 2, 3, 5, 8 partitions.
3. Shuffle input order and partial merge order.
4. Inject identical replays at varied source positions.
5. Compare per-key Maps `(day,productId,currency)`, counts, and sums.
6. Inject a conflicting same-`eventId` payload; assert failure with right reason.
7. When merges are associative/commutative, assert across random partial states:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

\[
a\oplus b=b\oplus a.
\]

8. Replay with identical seed, `ruleVersion`, and fixture so any failure reproduces cleanly.

**Never compare plain `Set`s when multiplicity matters**: `Set` collapses replays and hides ingest duplication bugs. Compare multisets of deliveries separately from unique business event Maps.

### 18.4. Fault Injection on State and Sinks

Recovery tests should inject crashes:

1. Post-fetch, pre-normalize.
2. Post-normalize, pre-state update.
3. Post-RAM update, pre-checkpoint.
4. Post-checkpoint, pre-sink commit.
5. Post-sink commit, pre-source ACK.
6. Mid-key-group migration to another worker.
7. While an expired-epoch worker attempts writes.
8. Mid-publication of an output revision.
9. When reference snapshots or serializers are missing.
10. Under simultaneous queue backpressure and late events.

At each fault point, log **source range**, **checkpoints**, **output revisions**, **attempts**, and **business results**. Post-recovery results must match the oracle for the input/policy—never merely check that the job restarted.

### 18.5. Comparing Batch and Streaming at the Right Scope

If a batch oracle reads all 11 raw rows and dedups to 9 unique, while a streaming window policy routes overly late events to a side output, the two paths have **different accepted sets**. To judge determinism fairly:

- Compare over **identical event IDs and cutoffs**; or
- Reconcile streaming main outputs plus late side decisions/corrections; or
- Apply matching time policies inside the batch oracle.

**Never blame reduce logic for batch-vs-stream differences** caused by input scope or finality policies.

## 19. Progressive Hands-On Exercises

### Exercise 1 — Defining Determinism Levels

Two outputs share the exact revenue Map yet differ in CSV row ordering. Distinguish business equivalence, canonical representation, and bit-for-bit reproducibility.

**Pass when:** You explain when sorting fields/records and pinning serialization versions are mandatory.

### Exercise 2 — Which Algebraic Laws Apply to Merges?

Examine sum, count, average, subtraction, string concatenation, max amount, and first-wins. Determine associativity, commutativity, identity elements, and tie rules for each.

**Pass when:** You demonstrate why average-of-averages fails and design `(sum,count)` state.

### Exercise 3 — Running Java 17 Across Topologies

Use `DistributedDeterminismDemo`. Run `nodeCount=2,3,4,5` and shuffle inputs repeatedly with varied seeds.

**Pass when:** Every `Summary` retains 9 unique, 2 replays, 8 group keys, and 395.00 USD, verified per day/product.

### Exercise 4 — Breaking Determinism Intentionally

Replace `sameOrFail` with `return a` (first-wins), create two differing `E03` amounts, and reverse input order. Observe how outputs shift.

**Pass when:** You explain how first-wins turns execution scheduling into a hidden tie-breaker and why conflicts must block.

### Exercise 5 — Floating-Point Reduction Test

Sum three `double` values \(10^{16},-10^{16},1\) across two grouping trees. Rewrite with `BigDecimal` or specify valid tolerances for that domain.

**Pass when:** You distinguish bit-level non-associativity from business-contract accuracy.

### Exercise 6 — Temporal JOIN and Reference Snapshots

Product SKU-7 changes category from A to B effective Nov 28, with a payment on Nov 26. Compare live lookup vs. as-of JOIN.

**Pass when:** You pin snapshots/as-of valid times and assert one-fact-to-one-dimension-row cardinality.

### Exercise 7 — Event-Time Windows and Late Policies

Event `E50` in window `09:00–09:05` arrives after provisional emission. Compare window assignment vs. accepted sets at `grace=0` and `grace=2 min` under watermark traces.

**Pass when:** You explain why window keys stay deterministic while accepted sets vary with lateness policy.

### Exercise 8 — Speculative Execution and Stale Workers

Two workers run the same `taskKey`; epoch=10 writes rev3 and epoch=11 writes rev4, yet the sink receives rev4 before rev3. Design conditional upserts and task ownership.

**Pass when:** Rev4 is never overwritten by rev3, preserving one logical effect and full provenance.

### Exercise 9 — State/Checkpoint Recovery

Simulate a worker updating aggregates and crashing before checkpoint and sink write. Restore from the prior checkpoint, replay events, and emit idempotent revisions.

**Pass when:** Post-restore outputs match the batch oracle on the same snapshot with zero double-counts or drops.

### Exercise 10 — Property-Based Testing and Scale-Out

Write a generator for 10,000 events with replays and skewed product keys. Compare 1, 2, 4, 8 partitions checking resources/backpressure and canonical output hashes.

**Pass when:** You compare per-key business results (not hashes/totals alone) and use seeds/manifests to reproduce bugs.

## 20. Pre-Deployment Checklist for Multi-Node Determinism

- [ ] Clarified semantic determinism, canonical representation, or bit-for-bit reproducibility.
- [ ] Pinned input snapshots/source ranges and logical event identity contracts.
- [ ] Pinned algorithm/config/schema/normalization/reference versions affecting output.
- [ ] Normalized amounts, currencies, timezones, and IDs before routing/dedup.
- [ ] Avoided unversioned randomness, wall clocks, or live lookups in replayable business output.
- [ ] Eliminated mutable shared Maps in `parallelStream` or unsynchronized callbacks.
- [ ] Selected merge operators whose associativity/commutativity fits work splitting.
- [ ] Verified overflow checks, decimal precision, and rounding policy across partial merges.
- [ ] Never computed unweighted average-of-averages.
- [ ] Never aggregated before resolving duplicate identities when replays are possible.
- [ ] Defined conflict/version resolution for same ID with differing payloads—never schedule-dependent first-wins.
- [ ] Equipped latest/top-K ops with source/business-approved comparators and tie-breakers.
- [ ] Never assumed parallel-stream encounter/execution order equals network order.
- [ ] Recorded partition hash/serializer versions and planned migrations for scaling.
- [ ] Handled hot keys via partial combines without overlapping logical events.
- [ ] Used pinned reference/as-of JOIN semantics with cardinality checks.
- [ ] Enforced event time, watermarks, lateness, and cutoffs on windows per stated policy.
- [ ] Restored state, checkpoints, and source positions at a consistent boundary.
- [ ] Protected rebalances/speculation with ownership, leases, and stale-writer fencing.
- [ ] Sinks enforce idempotent keys, revision ordering, or transactions.
- [ ] Separated staging from published revisions; published only post-validation.
- [ ] Used outbox/inbox or idempotent retry protocols for external side effects.
- [ ] Specified canonical output sorting, field order, decimal/time formats, and hash versions.
- [ ] Metrics separate attempts, raw deliveries, unique events, and committed effects.
- [ ] Backpressure/queues/TTLs never discard durably unprocessed events.
- [ ] Tested varied partitions, input permutations, partial merge orders, and replays.
- [ ] Tested conflicting duplicates, floating-point reductions, and reference/timezone drift.
- [ ] Fault-injected crashes across checkpoints/sinks/ACKs, rebalances, and publication.
- [ ] Reconciled batch oracles and streaming outputs on matching scopes or side outputs.
- [ ] Recorded manifests and validation summaries explaining any differences across runs.

**Core Point:** Multi-node determinism does not require workers to follow **the exact same execution schedule**. It requires business results to be independent of merge ordering or processing location once inputs, code, config, and references are pinned. In DATA_PROCESSING, combine **canonical identities, lawful merges, dedup, as-of JOINs, consistent arithmetic, checkpoints, fencing, idempotent sinks, and multi-topology verification**. When explicitly engineered, batch, streaming, and distributed pipelines can scale or recover from failures while keeping **identical results for identical data and processing contracts**.
