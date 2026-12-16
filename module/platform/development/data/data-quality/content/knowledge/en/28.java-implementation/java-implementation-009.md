# Grouped Metric Aggregation and Memory Control

## Lesson Objectives

In the **DATA_QUALITY** module, writing a Java rule to validate a single value is relatively straightforward; however, when aggregating results across **millions of records, thousands of tenants, multiple time windows, multiple business groups, and multiple rule versions**, a system can miscount or run out of memory even though every individual predicate is correct. For instance, calling `Collectors.groupingBy(..., toList())` builds a full list of records per group; as data grows continuously, **RAM grows proportionally to total records**, not just the number of reported groups.

This lesson belongs to the **Java Implementation** chapter and covers **“Grouped Metric Aggregation and Memory Control”**. We construct a **Java 17** model using explicit group-key types, mergeable accumulators, **rule outcomes PASS/FAIL/UNKNOWN/NOT_APPLICABLE**, tenant/window/segment breakdowns, independent source manifest controls, and a **quality gate**. A synthetic dataset of 32 orders verifies the numbers before scaling out to memory budgeting, spill/external-state strategies, uniqueness handling, late data, replay, and CDC corrections. **PostgreSQL** serves as a semantic cross-check, while Java remains the core implementation focus.

After completing this lesson, you will be able to:

1. Distinguish **record counts**, **rule evaluation counts**, **violation finding counts**, and **affected logical records**, along with their respective denominators.
2. Write **grouped aggregation** across multiple dimensions without retaining all event objects inside `List` collections.
3. Use `record` for immutable group keys, `long`/`Math.addExact` to catch overflow, and check invariants when merging accumulators.
4. Separate `PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`, plus **unexecuted rules**, so missing evidence never masquerades as “high quality”.
5. Compute **weighted rule pass rate**, **all-rules-clean record rate**, and **source completeness** accurately.
6. Evaluate seven rules spanning six data dimensions; separate hard errors from soft monitoring.
7. Explain why **uniqueness** requires per-business-key state, prepass/sorting/DB unique constraints, and cannot be derived from aggregated group counters.
8. Estimate heap usage from **group-key cardinality**, measurement overhead, and peak memory; enforce **budgets, backpressure, conditional eviction, and spilling**.
9. Choose safe merge strategies for parallel or partitioned aggregation; prevent data races, double counting, and lost retractions.
10. Design metrics/tracing, benchmarks, golden tests, and runbooks when a Java job gets denominators wrong or hits OOM.

**Assumptions:** Java 17; source code in this lesson is a **standalone example that can be saved as a single Java file**. Source manifests, IDs, ledger amounts, customer references, policy thresholds, and memory estimates are **illustrative fixtures**, not production benchmarks or universally valid business policies. Any Java/SQL comparisons must be signed off by source and rule owners.

---

## 1. Set the Right “Grain” Before Choosing `groupingBy`

A report stating “92% quality for tenant A in W1” must specify **92% of what**:

- **Logical event:** an order or revision with a defined business identity.
- **Rule observation:** the result of applying one rule to one eligible event.
- **Failed finding:** one rule violation on one event; a single event can emit multiple findings.
- **Affected event:** a logical event with **at least one** finding across the required rule set.
- **Eligible population:** events within a rule’s applicability scope, which can vary across rules.
- **Source population:** events that **should exist**, anchored to an independent manifest/offset rather than inferred from events entering the Java job.
- **Group:** the aggregation slice, such as `(window_id,tenant_id)` or `(window_id,tenant_id,segment)`.

For example, an order with `amount=-20` and ledger=100 has **two errors**: invalid amount and ledger mismatch. If its group records `failFindings=2` while `affectedEvents=1`, **both numbers are correct**—they simply answer different questions.

### 1.1. Three Ratios That Must Never Be Collapsed into an Arbitrary “Quality Score”

| Metric | Numerator / Denominator | Meaning |
| --- | --- | --- |
| **Rule pass share** | PASS rule observations / (PASS+FAIL+UNKNOWN) eligible rule observations | Fraction of verified PASS across rule evaluation units. |
| **Observed pass rate** | PASS / (PASS+FAIL) | Across classified outcomes only, **excluding UNKNOWN**; insufficient for a full quality gate when evidence is missing. |
| **All-rules-clean record rate** | Publish-scope records with all required verdicts and no FAIL/UNKNOWN / logical records in publish scope | How many business records are clean across the full rule set. |
| **Source completeness** | Expected IDs received and reconciled / expected IDs from source manifest | Did the pipeline receive the full source properly? |

An `AVG(perTenantRate)` differs from `SUM(pass)/SUM(eligible)` whenever tenants have differing denominators. A **macro-average** can serve specific fairness goals (equal weight per tenant), but must never be labeled “overall PASS rate across all rule observations”.

### 1.2. Four Verdict States and the Meaning of UNKNOWN

| Status | Eligible | Counted in PASS | Counted as Finding |
| --- | --- | --- | --- |
| `PASS` | Yes | Yes | No |
| `FAIL` | Yes | No | Yes |
| `UNKNOWN` | Yes, but lacks source truth/evidence to verify | No | **Not a verified FAIL** |
| `NOT_APPLICABLE` | No | No | No |

**NOT_EVALUATED** is even more dangerous: a rule that should have run produced no verdict at all. You cannot detect it using a `Map<Rule,Counter>` populated solely from **rules that actually ran**; you need an independent **expected rule assignment/manifest** checking coverage per `event×rule`.

### 1.3. Safe Additive Model

Assuming no duplicate result rows, each event yields exactly one outcome per required rule:

\[
N_{\mathrm{outcomes}}
=N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}
+N_{\mathrm{UNKNOWN}}+N_{\mathrm{NA}}.
\]

And simultaneously:

\[
N_{\mathrm{eligible\ observations}}
=N_{\mathrm{PASS}}+N_{\mathrm{FAIL}}+N_{\mathrm{UNKNOWN}}.
\]

A group with `eligible=0` must report **`NO_ELIGIBLE`/NULL rate**, never 100% PASS. If the source manifest is not final, even a group with 0 FAILs must not be declared sufficiently high quality.

For a group containing \(N\) business records in publish scope and \(A\) unique affected IDs (each with at least one FAIL), **do not** infer `clean=N-A` if any `UNKNOWN` outcomes exist or required rules failed to run. Only derive `clean` after **verifying that every record has complete verdicts with zero UNKNOWNs**.

---

## 2. A 32-Event Model to Verify Grouped Aggregation

### 2.1. Grouping and Eligibility

The fixture generates **32 logical orders** across two windows (W1/W2) and two tenants (A/B). Each `(window,tenant)` pair contains **8 event IDs**. Odd sequence numbers arrive via `API`, even numbers via `BATCH`. One event at the end of each group is `CANCELLED` (n=8,16,24,32).

| Window | Tenant | n in fixture | Total events | SETTLED | CANCELLED | Segment split |
| --- | --- | --- | ---: | ---: | ---: | --- |
| W1 | A | 1–8 | **8** | **7** | **1** | API 4 + BATCH 4 |
| W1 | B | 9–16 | **8** | **7** | **1** | API 4 + BATCH 4 |
| W2 | A | 17–24 | **8** | **7** | **1** | API 4 + BATCH 4 |
| W2 | B | 25–32 | **8** | **7** | **1** | API 4 + BATCH 4 |
| **Total** | | 1–32 | **32** | **28** | **4** | API 16 + BATCH 16 |

The seven rules below apply only to **SETTLED** orders under the fixture contract. `CANCELLED` orders still require their own source/identity checks in real systems; never assume they are universally exempt from quality checks.

### 2.2. Seven Rules Across Six Quality Dimensions

| Rule | Dimension | Applicability Condition | FAIL Condition | Criticality |
| --- | --- | --- | --- | --- |
| `CUSTOMER_REQUIRED` | Completeness | SETTLED | `customer_id` NULL/blank | P1 |
| `AMOUNT_POSITIVE` | Validity | SETTLED | `amount` NULL or ≤0 | **P0 hard** |
| `CURRENCY_ALLOWED` | Validity | SETTLED | `currency` NULL or not in VND/USD | P1 |
| `LEDGER_MATCH` | Accuracy | SETTLED, final ledger truth | `amount` differs from `ledger_amount` | **P0 hard** |
| `CUSTOMER_FK` | Consistency | SETTLED and `customer_id` present | Parent missing in master for tenant/event-time | P1 |
| `ORDER_KEY_UNIQUE` | Uniqueness | SETTLED | Duplicate business order key within window/tenant | P1 |
| `RECEIVED_ON_TIME` | Timeliness | SETTLED, event/received timestamps evidenced | `received_at > event_time + 10 minutes` | P1 |

`CUSTOMER_FK` returns `NOT_APPLICABLE` for SETTLED rows lacking `customer_id` because **there is no key to look up**, while `CUSTOMER_REQUIRED` returns FAIL. When reference master data is not finalized, a present key must return `UNKNOWN` rather than inventing PASS/FAIL. Missing ledger truth must likewise return `UNKNOWN` instead of assuming amounts match.

### 2.3. Intentional Fault Cases in the Source Data

| Case | Event IDs | FAIL Observations |
| --- | --- | ---: |
| Missing customer ID | E003, E012, E019, E027 | **4** |
| Amount ≤0 | E005, E014, E022, E030 | **4** |
| Disallowed currency | E007, E015, E026 | **3** |
| Amount differs from ledger | E005, E010, E014, E022, E029, E030 | **6** |
| Broken customer reference | E011, E021, E028 | **3** |
| Duplicate business key | E001/E002, E013/E014, E025/E026 | **6** (3 duplicate groups) |
| Late arrival > 10 minutes | E004, E018, E031 | **3** |
| **Total** | | **29 rule findings** |

Several events fail **multiple rules**: E005, E014, E022, and E030 fail both amount validity and ledger match; E014 also fails uniqueness; E026 fails both duplicate key and currency. Consequently, **29 findings occur across 23 distinct affected event IDs**. Exactly **5 SETTLED events** are completely clean across all seven rules: **E006, E009, E017, E020, E023**.

### 2.4. Expected Totals for Cross-Verification

| Item | Result |
| --- | ---: |
| Source logical events | **32** |
| SETTLED / CANCELLED | **28 / 4** |
| Rule families | **7** |
| Rule verdict rows | **32×7=224** |
| NOT_APPLICABLE | **32** (28 from 4 CANCELLED×7 + 4 missing-ID FK) |
| Eligible rule observations | **192** |
| PASS | **163** |
| FAIL / findings | **29** |
| UNKNOWN | **0** |
| Distinct affected SETTLED events | **23** |
| All-rules-clean SETTLED events | **5** |
| Hard-rule finding occurrences | **10** |

Hence:

\[
\text{Rule-observation verified PASS share}
=\frac{163}{192}\times100\%\approx84{.}90\%.
\]

\[
\text{All-rules-clean record rate}
=\frac{5}{28}\times100\%\approx17{.}86\%.
\]

The two figures do not contradict one another: **a record can PASS several rules while FAILING one or more others**.

### 2.5. Expectations by Window × Tenant

| Window/Tenant | Source | Eligible rule outcomes | PASS | FAIL | N/A | Distinct affected | Clean SETTLED | P0 findings |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **W1/A** | 8 | 48 | **41** | **7** | 8 | **6** | **1** | **2** |
| **W1/B** | 8 | 48 | **40** | **8** | 8 | **6** | **1** | **3** |
| **W2/A** | 8 | 48 | **43** | **5** | 8 | **4** | **3** | **2** |
| **W2/B** | 8 | 48 | **39** | **9** | 8 | **7** | **0** | **3** |
| **Total** | **32** | **192** | **163** | **29** | **32** | **23** | **5** | **10** |

Each scope has **7 SETTLED** orders; every SETTLED order is eligible for 6 rules, and **6/7** are eligible for FK because exactly one SETTLED order lacks a customer ID: `7×6+6=48`. One CANCELLED order adds 7 N/A and one missing customer ID adds 1 FK N/A: **8 N/A out of 56 verdict rows per scope**.

### 2.6. Splitting API and BATCH Segments to Detect Mix Shift

| Segment | Source | SETTLED | Eligible rule observations | PASS | FAIL | N/A | Verified PASS share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **API** (odd n) | **16** | **16** | **109** | **95** | **14** | **3** | **87.16%** |
| **BATCH** (even n) | **16** | **12** | **83** | **68** | **15** | **29** | **81.93%** |
| **Total** | **32** | **28** | **192** | **163** | **29** | **32** | **84.90%** |

API has 16 SETTLED events and 3 missing `customer_id` records so FK eligible=13: `16×6+13=109`. BATCH has 12 SETTLED events and 1 missing `customer_id`: `12×6+11=83`. Simply averaging `(87.16+81.93)/2=84.545%` does **not** equal the population pass rate of 84.90% because the two segments have unequal denominators.

---

## 3. From `groupingBy(toList())` to Additive Accumulators

### 3.1. A Pattern That Exhausts Memory Easily

~~~java
// Anti-pattern for very large sources:
Map<String,List<Order>> byTenant = orders.stream()
    .collect(Collectors.groupingBy(Order::tenant));

// Every Order per tenant stays pinned in the heap.
// If orders is already a large List, you retain both the source
// List and the grouped reference Lists, inflating object overhead.
~~~

Growing streams cause `toList()` to hold **O(N) record references** when the business only needs **counters per group key**. When each record retains a large JSON payload, holding record objects keeps entire payload object graphs alive, driving GC pressure.

Do not use `parallelStream().collect(groupingBy(toList()))` to fix this; parallelism does not shrink retained data in the heap and can increase allocation and merge overhead.

### 3.2. Replace with Per-Group-Key Accumulators

~~~java
record GroupKey(
    String windowId,String tenantId
) {}

final class CountAccumulator {
    long total;
    long settled;
    long pass;
    long fail;
    long unknown;
    long notApplicable;

    void onEvent(boolean eligible) {
        total = Math.addExact(total,1);
        if (eligible) settled = Math.addExact(settled,1);
    }

    void onVerdict(Verdict verdict) {
        switch (verdict) {
            case PASS ->
                pass = Math.addExact(pass,1);
            case FAIL ->
                fail = Math.addExact(fail,1);
            case UNKNOWN ->
                unknown = Math.addExact(unknown,1);
            case NOT_APPLICABLE ->
                notApplicable = Math.addExact(
                    notApplicable,1
                );
        }
    }
}

// Keep one counter accumulator per group key, not List<Order>.
Map<GroupKey,CountAccumulator> metrics = new HashMap<>();
GroupKey key = new GroupKey(order.window(),order.tenant());
metrics.computeIfAbsent(
    key,ignored->new CountAccumulator()
).onEvent(order.isSettled());
~~~

`CountAccumulator` accepts verdicts and summarizes per `(window,tenant)`. However, **never** increment `affectedEvents` on every individual rule FAIL: one event can FAIL multiple rules. Compute a **record-level flag** once all required rules for that event have run, and increment `affectedEvents` **at most once**.

### 3.3. Cardinality Dictates Map Size

With `G` distinct group keys, a `Map→Counter` design retains O(G) state rather than O(N) once each event is processed and discarded. Yet if the key is `(event_id,rule_id)` or groups by email or millisecond timestamp, `G≈N`, so **the Map still grows linearly with data size**. Keys must come from the metric contract rather than blindly slicing by every available column.

Enforce two separate limits:

- **Logical group budget:** maximum group keys permitted by business contract and policy (tenant/window/segment combinations).
- **Heap budget:** runtime memory usage spanning key strings, entries, object headers, hash tables, transient buffers, queues, GC headroom, and stream iterators.

Capping records per group does **not** bound total state if group-key count is unbounded. Conversely, capping at 100 groups is insufficient if a single group builds unbounded **key-frequency state** for uniqueness checking.

### 3.4. Immutable Keys and Mutable Values

A Java `record GroupKey` implements field-based `equals/hashCode`, making it safe as a `Map` key when fields are immutable. Never use a mutable `List` or an object whose fields mutate after insertion as a map key: changing `hashCode` breaks lookups. Accumulator values may be mutable during single-threaded aggregation; under concurrent execution, use **thread-confined maps + merge**, `ConcurrentHashMap` with properly atomic compound operations, or synchronization—never share an unguarded mutable accumulator across threads.

### 3.5. Combining Multiple Axes Without an Unbounded Cartesian Product

Reports often require rollups at several levels:

- `(window,tenant)`: 4 groups in the fixture.
- `(window,tenant,segment)`: 8 groups.
- `(window,tenant,rule_id)`: 4×7=28 rule metrics.
- `(window)`: 2 groups, aggregated from raw counts or merged child groups.
- `(all)`: 1 group.

Avoid materializing arbitrary combinations of dynamic labels unnecessarily. Above all, **never place `event_id`, `customer_id`, or `source_record_ref` into metric labels**: this explodes cardinality and risks leaking PII through telemetry. Dynamic source labels require allowlists, normalization, and rate limits.

---

## 4. Accurate, Memory-Bounded Processing Architecture

~~~mermaid
flowchart TD
    A["Independent source manifest / expected keys"] --> B["Snapshot identity and dedup/version check"]
    S["Replayable source events"] --> B
    B --> C["Prepass uniqueness group state or DB index"]
    C --> D["Stream each logical event and rule outcomes"]
    D --> E["Record-level flags once per event"]
    E --> F["Bounded group + rule accumulators"]
    E --> G["Optional bounded triage sample"]
    F --> H["Raw counters and denominator reconciliation"]
    G --> I["Investigation only, not population counts"]
    A --> H
    H --> J{"Rule coverage / memory / source evidence valid?"}
    J -->|No| K["HOLD_EVIDENCE / spill or rebuild"]
    J -->|Yes| L{"Verified hard-rule failures?"}
    L -->|Yes| M["BLOCK_PUBLISH"]
    L -->|No| N["Soft-failure/quarantine policy"]
    N --> O["Controlled release and audit"]
~~~

### 4.1. Why Must Uniqueness Run as a Separate Stage?

Rules such as `AMOUNT_POSITIVE` or `CUSTOMER_REQUIRED` evaluate **each event independently** in O(1) memory per predicate. `ORDER_KEY_UNIQUE`, however, depends on **other events in the same namespace**. Reading E001 before seeing E002 (which collides on key) makes emitting PASS on E001 wrong. Three valid designs exist:

1. **Two-pass scan:** pass 1 counts `(snapshot,tenant,window,business_key)`; pass 2 emits per-event verdicts from group sizes.
2. **External indexed state:** use a DB unique constraint, RocksDB/state store, or retraction-aware KV store to query group membership without keeping every key in JVM heap.
3. **External sorting/partitioning:** sort/partition by business key and emit verdicts cleanly as each key group closes.

Never claim a `(window,tenant)` counter map suffices for uniqueness. Even a prepass `HashMap<business_key, count>` consumes **O(K)** memory where `K` is distinct business keys; if `K` grows too large, move to external state, sorting, or spilling.

### 4.2. Keeping Memory Truly Bounded

- **Stream records once per pass** without retaining all event objects in a `List`.
- **Enforce group-key budgets** in `computeIfAbsent` with an explicit fallback path on overflow.
- **Cap investigation samples** (e.g., top-K by severity in a size-K heap); never buffer all findings in memory.
- **Externalize uniqueness/reference state** when cardinality cannot be capped in heap.
- **Flush/evict** only once a window is genuinely final per source manifest, watermark, and correction policy.
- **Support retractions** on snapshots, revisions, and CDC rather than only appending new FAILs.
- **Apply backpressure** based on ingest rate, map cardinality, heap occupancy, and downstream sink throughput.
- **Persist intermediate state transactionally/outbox** when spilling or replaying; never wipe state before commit.
- **Verify source coverage**, rule coverage, and exact identity parity once aggregation completes.

### 4.3. Findings Evidence Must Live Separately from Counters

Reporting `pass=163` and `fail=29` alone reveals neither faulty IDs nor remediation paths. This lesson bounds **heap usage of the Java metric aggregator**: full findings stream into a **persistent evidence sink** (such as an idempotent versioned DB table/outbox), while group counters and **bounded risk samples** remain in heap. “Do not keep findings in RAM” never means “drop findings from the system”.

## 5. Java 17: Grouped Aggregation Program with Budget Enforcement

This program generates the section 2 fixture synthetically with zero JDBC, Spring, or external library dependencies. The **main aggregation pass** holds no `List<Event>`; each event streams once. Uniqueness uses a **replayable prepass** backed by `Map<UniqueKey,Long>` across the fixture’s 25 business keys. For larger datasets, **replace the in-heap prepass with external indexing, sorting, or a state store** instead of raising heap limits blindly.

**Intentional demo shortcut:** the program holds a small expected event-ID set in RAM to verify exact receipt of all 32 source IDs. That is an **O(N) fixture verifier**, *not* a manifest strategy for billions of records. At scale, exact identity reconciliation belongs in partitioned authoritative storage or external key stores. The O(G) goal here applies to **metric aggregation**, not every stage in the pipeline.

### 5.1. Complete Java 17 Program

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.TreeMap;
import java.util.function.Supplier;

public class BoundedGroupedDataQuality {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    enum Rule {
        CUSTOMER_REQUIRED(false),
        AMOUNT_POSITIVE(true),
        CURRENCY_ALLOWED(false),
        LEDGER_MATCH(true),
        CUSTOMER_FK(false),
        ORDER_KEY_UNIQUE(false),
        RECEIVED_ON_TIME(false);

        private final boolean hard;
        Rule(boolean hard) {
            this.hard = hard;
        }
        boolean hard() {
            return hard;
        }
    }

    record Event(
        int n,String id,String window,String tenant,
        String segment,String status,String customerId,
        BigDecimal amount,BigDecimal ledger,
        String currency,String businessKey,
        Instant eventAt,Instant receivedAt
    ) {
        boolean settled() {
            return "SETTLED".equals(status);
        }
    }

    record Scope(String window,String tenant) {}

    record SegmentScope(Scope scope,String segment) {}

    record RuleScope(Scope scope,Rule rule) {}

    record UniqueKey(
        String window,String tenant,String businessKey
    ) {}

    record Outcome(Verdict verdict,String reasonCode) {}

    record Problem(
        String eventId,boolean hasHard,
        int findingCount,List<String> reasonRuleIds
    ) {}

    interface FindingSink {
        void emit(Event source,Rule rule,String reason);
    }

    static final int MAX_SCOPES=64;
    static final int MAX_SEGMENT_SCOPES=128;
    static final int MAX_RULE_SCOPES=512;
    static final int MAX_UNIQUE_KEYS=1000;
    static final int SAMPLE_LIMIT_PER_SCOPE=2;

    // Ordered by severity and finding count:
    // comparator places the WORSE item later (higher) so heap.peek()
    // tracks the least-severe retained item to evict.
    static final Comparator<Problem> WORST_FIRST =
        Comparator.comparing(Problem::hasHard)
            .thenComparingInt(Problem::findingCount)
            .thenComparing(
                Problem::eventId,
                Comparator.reverseOrder()
            );

    static void require(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    static long increment(long value) {
        return Math.addExact(value,1L);
    }

    static <K,V> V getOrCreate(
        Map<K,V> map,K key,int maxGroups,
        Supplier<V> factory
    ) {
        V value=map.get(key);
        if (value!=null) return value;
        if (map.size()>=maxGroups) {
            throw new IllegalStateException(
                "GROUP_CARDINALITY_LIMIT"
            );
        }
        return map.computeIfAbsent(key,k->factory.get());
    }

    static class Counts {
        long pass,fail,unknown,na;

        void add(Verdict verdict) {
            switch (verdict) {
                case PASS -> pass=increment(pass);
                case FAIL -> fail=increment(fail);
                case UNKNOWN -> unknown=increment(unknown);
                case NOT_APPLICABLE -> na=increment(na);
            }
        }

        long eligible() {
            return Math.addExact(
                Math.addExact(pass,fail),unknown
            );
        }

        long total() {
            return Math.addExact(eligible(),na);
        }

        void merge(Counts other) {
            pass=Math.addExact(pass,other.pass);
            fail=Math.addExact(fail,other.fail);
            unknown=Math.addExact(
                unknown,other.unknown
            );
            na=Math.addExact(na,other.na);
        }
    }

    static final class ScopeCounts extends Counts {
        long sourceEvents,settledEvents;
        long affectedEvents,cleanEvents,hardFindings;

        void onSource(Event e) {
            sourceEvents=increment(sourceEvents);
            if (e.settled()) {
                settledEvents=increment(settledEvents);
            }
        }

        void onEventResult(
            Event e,boolean hasFail,
            boolean hasUnknown,long hardCount
        ) {
            if (!e.settled()) return;
            if (hasFail) {
                affectedEvents=increment(affectedEvents);
            }
            if (!hasFail && !hasUnknown) {
                cleanEvents=increment(cleanEvents);
            }
            hardFindings=Math.addExact(
                hardFindings,hardCount
            );
        }

        void merge(ScopeCounts other) {
            super.merge(other);
            sourceEvents=Math.addExact(
                sourceEvents,other.sourceEvents
            );
            settledEvents=Math.addExact(
                settledEvents,other.settledEvents
            );
            affectedEvents=Math.addExact(
                affectedEvents,other.affectedEvents
            );
            cleanEvents=Math.addExact(
                cleanEvents,other.cleanEvents
            );
            hardFindings=Math.addExact(
                hardFindings,other.hardFindings
            );
        }
    }

    // "Source manifest" declared independently rather than
    // built by counting events already read.
    static Map<Scope,Set<String>> manifest() {
        Map<Scope,Set<String>> expected=new HashMap<>();
        expected.put(
            new Scope("W1","A"),
            Set.of(
                "E001","E002","E003","E004",
                "E005","E006","E007","E008"
            )
        );
        expected.put(
            new Scope("W1","B"),
            Set.of(
                "E009","E010","E011","E012",
                "E013","E014","E015","E016"
            )
        );
        expected.put(
            new Scope("W2","A"),
            Set.of(
                "E017","E018","E019","E020",
                "E021","E022","E023","E024"
            )
        );
        expected.put(
            new Scope("W2","B"),
            Set.of(
                "E025","E026","E027","E028",
                "E029","E030","E031","E032"
            )
        );
        return Map.copyOf(expected);
    }

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    static Event event(int n) {
        String window=n<=16 ? "W1" : "W2";
        String tenant=(n<=8 || n>=17 && n<=24)
            ? "A" : "B";
        String segment=n%2==1 ? "API" : "BATCH";
        String status=Set.of(8,16,24,32).contains(n)
            ? "CANCELLED" : "SETTLED";
        String id=String.format(
            Locale.ROOT,"E%03d",n
        );

        String customerId=
            Set.of(3,12,19,27).contains(n)
                ? null
                : n==11 ? "B999"
                : n==21 ? "A999"
                : n==28 ? "B999"
                : tenant.equals("A") ? "A001" : "B001";

        BigDecimal amount=
            n==5 ? money("-20.00")
            : n==14 || n==30 ? money("0.00")
            : n==22 ? money("-10.00")
            : n==10 ? money("90.00")
            : n==29 ? money("110.00")
            : money("100.00");

        String currency=
            n==7 ? "XXX"
            : n==15 ? null
            : n==26 ? "EUR"
            : "VND";

        String businessKey=
            n==1 || n==2 ? "DUP-W1-A"
            : n==13 || n==14 ? "DUP-W1-B"
            : n==25 || n==26 ? "DUP-W2-B"
            : "ORD-"+id;

        String date=window.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        Instant eventAt=Instant.parse(
            date+"T02:00:00Z"
        );
        String receiveTime=
            n==4 ? "02:17:00Z"
            : n==18 ? "02:13:00Z"
            : n==31 ? "02:25:00Z"
            : "02:06:00Z";

        return new Event(
            n,id,window,tenant,segment,status,
            customerId,amount,money("100.00"),
            currency,businessKey,eventAt,
            Instant.parse(date+"T"+receiveTime)
        );
    }

    // Source stream can be read twice in this fixture.
    // Production needs a replayable source snapshot, or
    // external sort/state instead of 2-pass heap scanning.
    static void replaySource(
        java.util.function.Consumer<Event> consumer
    ) {
        for (int n=1;n<=32;n++) {
            consumer.accept(event(n));
        }
    }

    static UniqueKey uniqueKey(Event e) {
        return new UniqueKey(
            e.window(),e.tenant(),e.businessKey()
        );
    }

    static Map<UniqueKey,Long> prepassUniqueKeys() {
        Map<UniqueKey,Long> frequencies=new HashMap<>();
        replaySource(e->{
            if (!e.settled()) return;
            UniqueKey key=uniqueKey(e);
            if (!frequencies.containsKey(key)
                && frequencies.size()>=MAX_UNIQUE_KEYS) {
                throw new IllegalStateException(
                    "UNIQUE_STATE_EXCEEDS_HEAP_BUDGET"
                );
            }
            frequencies.merge(
                key,1L,(a,b)->Math.addExact(a,b)
            );
        });
        return frequencies;
    }

    static Outcome outcome(
        Event e,Rule rule,
        Map<UniqueKey,Long> frequencies,
        boolean masterFinal
    ) {
        if (!e.settled()) {
            return new Outcome(
                Verdict.NOT_APPLICABLE,"ORDER_CANCELLED"
            );
        }

        return switch (rule) {
            case CUSTOMER_REQUIRED -> {
                boolean missing=e.customerId()==null
                    || e.customerId().trim().isEmpty();
                yield missing
                    ? new Outcome(
                        Verdict.FAIL,"REQUIRED_ID_MISSING"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case AMOUNT_POSITIVE -> {
                boolean invalid=e.amount()==null
                    || e.amount().signum()<=0;
                yield invalid
                    ? new Outcome(
                        Verdict.FAIL,"AMOUNT_NOT_POSITIVE"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case CURRENCY_ALLOWED -> {
                boolean invalid=e.currency()==null
                    || !Set.of("VND","USD")
                        .contains(e.currency());
                yield invalid
                    ? new Outcome(
                        Verdict.FAIL,"CURRENCY_NOT_ALLOWED"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case LEDGER_MATCH -> {
                if (e.ledger()==null) {
                    yield new Outcome(
                        Verdict.UNKNOWN,
                        "LEDGER_EVIDENCE_MISSING"
                    );
                }
                boolean mismatch=e.amount()==null
                    || e.amount().compareTo(
                        e.ledger()
                    )!=0;
                yield mismatch
                    ? new Outcome(
                        Verdict.FAIL,
                        "AMOUNT_LEDGER_MISMATCH"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case CUSTOMER_FK -> {
                if (e.customerId()==null
                    || e.customerId().trim().isEmpty()) {
                    yield new Outcome(
                        Verdict.NOT_APPLICABLE,
                        "NO_PARENT_KEY_TO_CHECK"
                    );
                }
                if (!masterFinal) {
                    yield new Outcome(
                        Verdict.UNKNOWN,
                        "REFERENCE_NOT_FINAL"
                    );
                }
                boolean valid=e.tenant().equals("A")
                        && "A001".equals(e.customerId())
                    || e.tenant().equals("B")
                        && "B001".equals(e.customerId());
                yield valid
                    ? new Outcome(Verdict.PASS,"CHECK_OK")
                    : new Outcome(
                        Verdict.FAIL,"PARENT_NOT_FOUND"
                    );
            }

            case ORDER_KEY_UNIQUE -> {
                if (e.businessKey()==null) {
                    yield new Outcome(
                        Verdict.FAIL,"ORDER_KEY_MISSING"
                    );
                }
                long members=frequencies.getOrDefault(
                    uniqueKey(e),0L
                );
                yield members>1
                    ? new Outcome(
                        Verdict.FAIL,"DUPLICATE_ORDER_KEY"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }

            case RECEIVED_ON_TIME -> {
                if (e.eventAt()==null
                    || e.receivedAt()==null) {
                    yield new Outcome(
                        Verdict.UNKNOWN,
                        "TIME_EVIDENCE_MISSING"
                    );
                }
                boolean late=e.receivedAt().isAfter(
                    e.eventAt().plus(
                        Duration.ofMinutes(10)
                    )
                );
                yield late
                    ? new Outcome(
                        Verdict.FAIL,"SLA_LATE_ARRIVAL"
                    )
                    : new Outcome(Verdict.PASS,"CHECK_OK");
            }
        };
    }

    static void offerSample(
        PriorityQueue<Problem> heap,Problem candidate
    ) {
        if (heap.size()<SAMPLE_LIMIT_PER_SCOPE) {
            heap.offer(candidate);
        } else if (
            WORST_FIRST.compare(candidate,heap.peek())>0
        ) {
            heap.poll();
            heap.offer(candidate);
        }
    }

    static String rate(long pass,long eligible) {
        if (eligible==0) return "N/A";
        return BigDecimal.valueOf(pass)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(eligible),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    static ScopeCounts mustFind(
        Map<Scope,ScopeCounts> map,Scope key
    ) {
        ScopeCounts c=map.get(key);
        if (c==null) {
            throw new AssertionError(
                "MISSING_GROUP_"+key
            );
        }
        return c;
    }

    static void expectScope(
        Map<Scope,ScopeCounts> groups,
        Scope key,
        long pass,long fail,long affected,
        long clean,long hard
    ) {
        ScopeCounts c=mustFind(groups,key);
        require(
            c.sourceEvents==8
            && c.settledEvents==7
            && c.pass==pass
            && c.fail==fail
            && c.unknown==0
            && c.na==8
            && c.total()==56
            && c.eligible()==48
            && c.affectedEvents==affected
            && c.cleanEvents==clean
            && c.hardFindings==hard,
            "SCOPE_METRICS_MISMATCH_"+key
        );
    }

    static void expectRule(
        Map<Rule,Counts> counters,Rule rule,
        long pass,long fail,long na
    ) {
        Counts c=counters.get(rule);
        require(
            c!=null && c.pass==pass
            && c.fail==fail && c.unknown==0
            && c.na==na && c.total()==32,
            "RULE_COUNTER_MISMATCH_"+rule
        );
    }

    public static void main(String[] args) {
        Map<Scope,Set<String>> expected=manifest();

        // Fixture verifier: small expected IDs in RAM.
        // Large sources must externalize exact ID-set checks.
        Map<Scope,Set<String>> unmatched=new HashMap<>();
        expected.forEach(
            (key,ids)->unmatched.put(
                key,new HashSet<>(ids)
            )
        );

        Map<UniqueKey,Long> duplicateSizes=
            prepassUniqueKeys();

        // Retain counters only, not historical List<Event>.
        Map<Scope,ScopeCounts> byScope=new HashMap<>();
        Map<SegmentScope,ScopeCounts> bySegmentScope=
            new HashMap<>();
        Map<RuleScope,Counts> byRuleScope=new HashMap<>();
        Map<Rule,Counts> byRule=new EnumMap<>(Rule.class);
        Map<Scope,PriorityQueue<Problem>> triage=
            new HashMap<>();

        Counts grand=new Counts();
        ScopeCounts overall=new ScopeCounts();

        // Console output is DEMO only; production must send
        // findings to a durable idempotent evidence sink.
        FindingSink sink=(e,rule,reason)->
            System.out.printf(
                "FINDING %s/%s/%s %s %s%n",
                e.window(),e.tenant(),e.id(),
                rule,reason
            );

        replaySource(e->{
            Scope scope=new Scope(
                e.window(),e.tenant()
            );
            SegmentScope segmentScope=
                new SegmentScope(scope,e.segment());

            Set<String> remaining=unmatched.get(scope);
            require(
                remaining!=null && remaining.remove(e.id()),
                "SOURCE_KEY_MISSING_OR_DUPLICATED"
            );

            ScopeCounts scopeCounts=getOrCreate(
                byScope,scope,MAX_SCOPES,
                ScopeCounts::new
            );
            ScopeCounts segmentCounts=getOrCreate(
                bySegmentScope,segmentScope,
                MAX_SEGMENT_SCOPES,
                ScopeCounts::new
            );

            scopeCounts.onSource(e);
            segmentCounts.onSource(e);
            overall.onSource(e);

            boolean hasFail=false;
            boolean hasUnknown=false;
            long hardCount=0;
            List<String> reasonRules=new ArrayList<>(7);

            for (Rule rule:Rule.values()) {
                Outcome result=outcome(
                    e,rule,duplicateSizes,true
                );
                Verdict verdict=result.verdict();

                scopeCounts.add(verdict);
                segmentCounts.add(verdict);
                grand.add(verdict);
                overall.add(verdict);

                getOrCreate(
                    byRuleScope,new RuleScope(scope,rule),
                    MAX_RULE_SCOPES,Counts::new
                ).add(verdict);

                byRule.computeIfAbsent(
                    rule,k->new Counts()
                ).add(verdict);

                if (verdict==Verdict.FAIL) {
                    hasFail=true;
                    if (rule.hard()) {
                        hardCount=increment(hardCount);
                    }
                    reasonRules.add(rule.name());
                    sink.emit(e,rule,result.reasonCode());
                } else if (verdict==Verdict.UNKNOWN) {
                    hasUnknown=true;
                }
            }

            scopeCounts.onEventResult(
                e,hasFail,hasUnknown,hardCount
            );
            segmentCounts.onEventResult(
                e,hasFail,hasUnknown,hardCount
            );
            overall.onEventResult(
                e,hasFail,hasUnknown,hardCount
            );

            if (hasFail) {
                PriorityQueue<Problem> heap=getOrCreate(
                    triage,scope,MAX_SCOPES,
                    ()->new PriorityQueue<>(WORST_FIRST)
                );
                offerSample(
                    heap,new Problem(
                        e.id(),hardCount>0,
                        reasonRules.size(),
                        List.copyOf(reasonRules)
                    )
                );
            }
        });

        // Never substitute target counts for expected manifest.
        for (Set<String> missing:unmatched.values()) {
            require(
                missing.isEmpty(),
                "EXPECTED_SOURCE_KEYS_NOT_RECEIVED"
            );
        }

        require(
            byScope.size()==4
            && bySegmentScope.size()==8
            && byRuleScope.size()==28
            && duplicateSizes.size()==25,
            "CARDINALITY_FIXTURE_MISMATCH"
        );

        expectScope(
            byScope,new Scope("W1","A"),
            41,7,6,1,2
        );
        expectScope(
            byScope,new Scope("W1","B"),
            40,8,6,1,3
        );
        expectScope(
            byScope,new Scope("W2","A"),
            43,5,4,3,2
        );
        expectScope(
            byScope,new Scope("W2","B"),
            39,9,7,0,3
        );

        expectRule(
            byRule,Rule.CUSTOMER_REQUIRED,24,4,4
        );
        expectRule(
            byRule,Rule.AMOUNT_POSITIVE,24,4,4
        );
        expectRule(
            byRule,Rule.CURRENCY_ALLOWED,25,3,4
        );
        expectRule(
            byRule,Rule.LEDGER_MATCH,22,6,4
        );
        expectRule(
            byRule,Rule.CUSTOMER_FK,21,3,8
        );
        expectRule(
            byRule,Rule.ORDER_KEY_UNIQUE,22,6,4
        );
        expectRule(
            byRule,Rule.RECEIVED_ON_TIME,25,3,4
        );

        require(
            overall.sourceEvents==32
            && overall.settledEvents==28
            && overall.affectedEvents==23
            && overall.cleanEvents==5
            && overall.hardFindings==10,
            "RECORD_METRIC_TOTALS"
        );

        require(
            grand.total()==224
            && grand.pass==163
            && grand.fail==29
            && grand.unknown==0
            && grand.na==32
            && grand.eligible()==192,
            "RULE_OBSERVATION_TOTALS"
        );

        // API/BATCH segments summed from raw additive
        // counters, NEVER averaged from percentages.
        Map<String,ScopeCounts> bySegment=new TreeMap<>();
        for (Map.Entry<SegmentScope,ScopeCounts> entry
                :bySegmentScope.entrySet()) {
            ScopeCounts c=bySegment.computeIfAbsent(
                entry.getKey().segment(),
                k->new ScopeCounts()
            );
            c.merge(entry.getValue());
        }

        ScopeCounts api=bySegment.get("API");
        ScopeCounts batch=bySegment.get("BATCH");
        require(
            api.sourceEvents==16
            && api.settledEvents==16
            && api.pass==95 && api.fail==14
            && api.na==3 && api.eligible()==109,
            "API_SEGMENT_COUNTS"
        );
        require(
            batch.sourceEvents==16
            && batch.settledEvents==12
            && batch.pass==68 && batch.fail==15
            && batch.na==29 && batch.eligible()==83,
            "BATCH_SEGMENT_COUNTS"
        );

        Map<Scope,List<String>> sampleIds=new HashMap<>();
        for (Map.Entry<Scope,PriorityQueue<Problem>> e
                :triage.entrySet()) {
            List<Problem> sample=new ArrayList<>(
                e.getValue()
            );
            sample.sort(WORST_FIRST.reversed());
            sampleIds.put(
                e.getKey(),
                sample.stream()
                    .map(Problem::eventId).toList()
            );
        }

        require(
            sampleIds.get(
                new Scope("W1","A")
            ).equals(List.of("E005","E001"))
            && sampleIds.get(
                new Scope("W1","B")
            ).equals(List.of("E014","E010"))
            && sampleIds.get(
                new Scope("W2","A")
            ).equals(List.of("E022","E018"))
            && sampleIds.get(
                new Scope("W2","B")
            ).equals(List.of("E030","E029")),
            "BOUNDED_RISK_SAMPLE"
        );

        System.out.printf(
            "SOURCE=%d SETTLED=%d CANCELLED=%d "
            +"SCOPES=%d SEGMENT_SCOPES=%d "
            +"RULE_SCOPES=%d UNIQUE_KEYS=%d%n",
            overall.sourceEvents,overall.settledEvents,
            overall.sourceEvents-overall.settledEvents,
            byScope.size(),bySegmentScope.size(),
            byRuleScope.size(),duplicateSizes.size()
        );

        System.out.printf(
            "VERDICTS=%d PASS=%d FAIL=%d "
            +"UNKNOWN=%d N_A=%d ELIGIBLE=%d "
            +"PASS_SHARE=%s%n",
            grand.total(),grand.pass,grand.fail,
            grand.unknown,grand.na,grand.eligible(),
            rate(grand.pass,grand.eligible())
        );

        System.out.printf(
            "AFFECTED=%d CLEAN=%d HARD=%d "
            +"CLEAN_RATE=%s%n",
            overall.affectedEvents,overall.cleanEvents,
            overall.hardFindings,
            rate(overall.cleanEvents,overall.settledEvents)
        );

        for (Map.Entry<String,ScopeCounts> e
                :bySegment.entrySet()) {
            ScopeCounts c=e.getValue();
            System.out.printf(
                "%s PASS=%d FAIL=%d ELIGIBLE=%d "
                +"RATE=%s%n",
                e.getKey(),c.pass,c.fail,c.eligible(),
                rate(c.pass,c.eligible())
            );
        }

        System.out.println(
            "ALL_BOUNDED_GROUP_FIXTURE_CHECKS_PASS"
        );
    }
}
~~~

### 5.2. Observed Output to Expect

The program prints **29 `FINDING ...` lines** containing synthetic IDs and reason codes, followed by the summary:

~~~text
SOURCE=32 SETTLED=28 CANCELLED=4 SCOPES=4 SEGMENT_SCOPES=8 RULE_SCOPES=28 UNIQUE_KEYS=25
VERDICTS=224 PASS=163 FAIL=29 UNKNOWN=0 N_A=32 ELIGIBLE=192 PASS_SHARE=84.90%
AFFECTED=23 CLEAN=5 HARD=10 CLEAN_RATE=17.86%
API PASS=95 FAIL=14 ELIGIBLE=109 RATE=87.16%
BATCH PASS=68 FAIL=15 ELIGIBLE=83 RATE=81.93%
ALL_BOUNDED_GROUP_FIXTURE_CHECKS_PASS
~~~

**The ordering of `FINDING` lines** comes from sequential fixture streaming and enum declaration order; do not treat it as an API contract when switching to a parallel executor. Printing `FINDING` proves only that the stream **does not buffer all findings in RAM**, **not** durable storage: production must replace `FindingSink` with a **transactional append-only findings store/outbox** keyed by run–event–rule–version, with retry/idempotency and source/consumer access checks.

### 5.3. Correctness Safeguards Built into the Code

- `Scope`, `SegmentScope`, `RuleScope`, and `UniqueKey` are immutable Java records.
- `getOrCreate` enforces a **cardinality budget**; exceeding it fails loudly rather than silently dropping groups.
- `Counts` stores **raw integers**, computing percentages only when formatting reports.
- `Math.addExact` detects `long` overflow instead of wrapping counters negative.
- `onEventResult` updates `affectedEvents` **once after all seven rules run**, not on each FAIL.
- `ScopeCounts.merge` sums both rule counters and event-level counters; merging is valid strictly across **disjoint partitions at logical record grain**.
- `CUSTOMER_FK` separates missing ID (N/A) from missing authority (`UNKNOWN`).
- `ORDER_KEY_UNIQUE` reads group size from the **prepass** per namespace rather than guessing from arrival order.
- `sampleIds` retains at most two records per scope prioritized by hard findings, while every finding flows to the sink.
- Fixture `manifest()` supplies expected IDs **independently of observed events**, catching source gaps or duplicates in the demo.
- Assertions verify **four scopes, seven rules, two segments**, clean event count, hard findings, key cardinality, and sample ranking.

### 5.4. Limitations of the Sample Program

**Never infer from `ALL_BOUNDED_GROUP_FIXTURE_CHECKS_PASS` that a production pipeline is production-ready.** This demo assumes:

1. A replayable two-pass source snapshot with **no late arrivals mid-run**.
2. `manifest()` keeps 32 IDs in RAM strictly for testing; production requires an external authoritative expected-ID set or checksum.
3. The uniqueness `Map<UniqueKey,Long>` holds just **25 unique keys**; production may have millions or billions of keys.
4. Customer master and ledger truth are synthetic constants rather than calls to real authority systems.
5. A single thread evaluates events without concurrent mutations or retries.
6. `FindingSink` writes to stdout without transactional commits, source lineage, security, or retention.
7. Missing whole events are caught while the exact manifest verifier holds the full ID set; ingestion completeness for unmanifested partitions is not measured.
8. Java `String.trim()` and SQL `BTRIM` are not identical across all Unicode whitespace; golden tests per normalization contract are required.
9. Hard quality gates and partial publication policies are not yet enforced as downstream actions; later gates handle release policy.

Core principle: **metric aggregator heap can stay O(G)**, yet **the overall pipeline** still requires durable data architecture for source identity, duplicates, references, findings, and corrections. Never push unbounded RAM cost to an unchecked component and call it optimization.

## 6. PostgreSQL: Semantic Cross-Check Matching Java

The PostgreSQL queries below let learners cross-verify **group totals and key sets** without replacing Java. They create **TEMP VIEW**s inside a single PostgreSQL 14+ session, touching no external tables, PII, or production systems.

### 6.1. Generating the 32 Logical Events Independently

~~~sql
CREATE TEMP VIEW dq_java_source AS
WITH n AS (
    SELECT
        i,
        'E'||LPAD(i::text,3,'0') AS event_id,
        CASE WHEN i<=16 THEN 'W1' ELSE 'W2' END
            AS window_id,
        CASE
            WHEN i BETWEEN 1 AND 8
              OR i BETWEEN 17 AND 24 THEN 'A'
            ELSE 'B'
        END AS tenant_id
    FROM GENERATE_SERIES(1,32) AS x(i)
),
base AS (
    SELECT
        n.*,
        CASE WHEN MOD(i,2)=1
             THEN 'API' ELSE 'BATCH' END AS segment,
        CASE WHEN i IN (8,16,24,32)
             THEN 'CANCELLED' ELSE 'SETTLED'
        END AS order_status,
        CASE WHEN i<=16 THEN DATE '2026-12-09'
             ELSE DATE '2026-12-10'
        END AS event_date
    FROM n
)
SELECT
    b.i,b.event_id,b.window_id,b.tenant_id,
    b.segment,b.order_status,
    CASE
        WHEN b.i IN (3,12,19,27) THEN NULL::text
        WHEN b.i=11 THEN 'B999'
        WHEN b.i=21 THEN 'A999'
        WHEN b.i=28 THEN 'B999'
        WHEN b.tenant_id='A' THEN 'A001'
        ELSE 'B001'
    END AS customer_id,
    CASE
        WHEN b.i=5 THEN -20::numeric
        WHEN b.i IN (14,30) THEN 0::numeric
        WHEN b.i=22 THEN -10::numeric
        WHEN b.i=10 THEN 90::numeric
        WHEN b.i=29 THEN 110::numeric
        ELSE 100::numeric
    END AS amount,
    100::numeric AS ledger_amount,
    CASE
        WHEN b.i=7 THEN 'XXX'
        WHEN b.i=15 THEN NULL::text
        WHEN b.i=26 THEN 'EUR'
        ELSE 'VND'
    END AS currency,
    CASE
        WHEN b.i IN (1,2) THEN 'DUP-W1-A'
        WHEN b.i IN (13,14) THEN 'DUP-W1-B'
        WHEN b.i IN (25,26) THEN 'DUP-W2-B'
        ELSE 'ORD-'||b.event_id
    END AS business_order_key,
    (b.event_date::text||' 09:00:00+07')
        ::timestamptz AS event_time,
    CASE
        WHEN b.i=4 THEN
            TIMESTAMPTZ '2026-12-09 09:17:00+07'
        WHEN b.i=18 THEN
            TIMESTAMPTZ '2026-12-10 09:13:00+07'
        WHEN b.i=31 THEN
            TIMESTAMPTZ '2026-12-10 09:25:00+07'
        ELSE
            (b.event_date::text||' 09:06:00+07')
                ::timestamptz
    END AS received_at
FROM base b;
~~~

### 6.2. Checking Scope Populations Before Evaluating Rules

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS source_events,
    COUNT(DISTINCT event_id) AS unique_event_ids,
    COUNT(*) FILTER (
        WHERE order_status='SETTLED'
    ) AS settled_events,
    COUNT(*) FILTER (
        WHERE order_status='CANCELLED'
    ) AS cancelled_events
FROM dq_java_source
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;

SELECT
    segment,
    COUNT(*) AS events,
    COUNT(*) FILTER (
        WHERE order_status='SETTLED'
    ) AS settled
FROM dq_java_source
GROUP BY segment
ORDER BY segment;
~~~

Each scope should return `8 source events, 7 SETTLED, 1 CANCELLED`. API yields **16 events / 16 SETTLED**, and BATCH yields **16 events / 12 SETTLED**. In production, `COUNT(DISTINCT event_id)` must use **composite identity** scoped by tenant/source/version if IDs are not globally unique.

### 6.3. Computing the Uniqueness Feature Within Namespace

~~~sql
CREATE TEMP VIEW dq_java_features AS
SELECT
    s.*,
    COUNT(*) FILTER (
        WHERE order_status='SETTLED'
    ) OVER (
        PARTITION BY
            window_id,tenant_id,business_order_key
    ) AS settled_group_size
FROM dq_java_source s;
~~~

In the fixture, three duplicate groups have size 2. Each group produces **two failing records**, giving `ORDER_KEY_UNIQUE` **6 FAIL** outcomes rather than **3 FAIL**. If a parent join fans out rows **before** the window function runs, group size gets artificially inflated; verify source grain and join cardinality first.

### 6.4. Evaluating Seven Rules in Long Form

~~~sql
CREATE TEMP VIEW dq_java_rule_verdicts AS
SELECT
    s.window_id,s.tenant_id,s.segment,
    s.event_id,s.order_status,
    v.rule_id,v.verdict
FROM dq_java_features s
CROSS JOIN LATERAL (
    VALUES
    (
        'CUSTOMER_REQUIRED'::text,
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'AMOUNT_POSITIVE',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.amount IS NULL OR s.amount<=0
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'CURRENCY_ALLOWED',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.currency IS NULL
              OR s.currency NOT IN ('VND','USD')
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'LEDGER_MATCH',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.ledger_amount IS NULL
                THEN 'UNKNOWN'
            WHEN s.amount IS DISTINCT FROM s.ledger_amount
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'CUSTOMER_FK',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN
                (
                    s.tenant_id='A'
                    AND s.customer_id='A001'
                )
              OR (
                    s.tenant_id='B'
                    AND s.customer_id='B001'
                )
                THEN 'PASS'
            ELSE 'FAIL'
        END
    ),
    (
        'ORDER_KEY_UNIQUE',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.business_order_key IS NULL
              OR s.settled_group_size>1
                THEN 'FAIL'
            ELSE 'PASS'
        END
    ),
    (
        'RECEIVED_ON_TIME',
        CASE
            WHEN s.order_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.event_time IS NULL
              OR s.received_at IS NULL
                THEN 'UNKNOWN'
            WHEN s.received_at >
                 s.event_time+INTERVAL '10 minutes'
                THEN 'FAIL'
            ELSE 'PASS'
        END
    )
) AS v(rule_id,verdict);
~~~

This assumes **final customer master verification and final ledger truth** just like the Java demo. When evidence is not final, emit `UNKNOWN` per rule contract rather than hardcoding a literal whitelist without an authoritative snapshot.

### 6.5. Reconciling All Counts in SQL

~~~sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS na_count
FROM dq_java_rule_verdicts
GROUP BY rule_id
ORDER BY rule_id;

SELECT
    window_id,tenant_id,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (WHERE verdict='PASS') AS passes,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS failures,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS na,
    COUNT(DISTINCT event_id) FILTER (
        WHERE verdict='FAIL'
    ) AS affected_events,
    ROUND(
        100.0*COUNT(*) FILTER (WHERE verdict='PASS')
        /NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('PASS','FAIL','UNKNOWN')
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_java_rule_verdicts
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;
~~~

Expect **7 rule rows** and **4 scope rows**, matching section 2’s tables: **224 verdict rows, 163 PASS, 29 FAIL, 32 N/A, 0 UNKNOWN**; each scope has **56 verdicts and 8 N/A**.

### 6.6. Verifying Rule-Execution Coverage Against Expected Source IDs

~~~sql
WITH expected_scopes(window_id,tenant_id,expected) AS (
    VALUES
      ('W1'::text,'A'::text,8),
      ('W1','B',8),
      ('W2','A',8),
      ('W2','B',8)
),
source_counts AS (
    SELECT window_id,tenant_id,
           COUNT(*) AS source_rows
    FROM dq_java_source
    GROUP BY window_id,tenant_id
),
outcome_counts AS (
    SELECT window_id,tenant_id,
           COUNT(*) AS outcome_rows
    FROM dq_java_rule_verdicts
    GROUP BY window_id,tenant_id
)
SELECT
    e.window_id,e.tenant_id,e.expected,
    COALESCE(s.source_rows,0) AS source_rows,
    COALESCE(v.outcome_rows,0) AS outcome_rows,
    CASE
        WHEN COALESCE(s.source_rows,0)<>e.expected
            THEN 'BLOCK_SOURCE_COVERAGE'
        WHEN COALESCE(v.outcome_rows,0)<>e.expected*7
            THEN 'HOLD_RULE_EXECUTION'
        ELSE 'COUNTS_RECONCILED'
    END AS state
FROM expected_scopes e
LEFT JOIN source_counts s
  ON s.window_id=e.window_id
 AND s.tenant_id=e.tenant_id
LEFT JOIN outcome_counts v
  ON v.window_id=e.window_id
 AND v.tenant_id=e.tenant_id
ORDER BY e.window_id,e.tenant_id;
~~~

All four scopes return `COUNTS_RECONCILED`. Yet **count equality never proves exact IDs or exact `event×rule` keys**: one missing and one extra record can cancel out. Full auditing requires an independent manifest ID set, exact key-set diffs, version/revision tracking, and uniqueness per `event×rule`. A manifest built from `dq_java_source` is not independent.

### 6.7. Multi-Level Rollup Using `GROUPING SETS`

~~~sql
SELECT
    CASE WHEN GROUPING(window_id)=1
         THEN '(ALL_WINDOWS)'
         ELSE window_id
    END AS window_scope,
    CASE WHEN GROUPING(tenant_id)=1
         THEN '(ALL_TENANTS)'
         ELSE tenant_id
    END AS tenant_scope,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE verdict IN ('PASS','FAIL','UNKNOWN')
    ) AS eligible_count
FROM dq_java_rule_verdicts
GROUP BY GROUPING SETS (
    (window_id,tenant_id),
    (window_id),
    ()
)
ORDER BY window_scope,tenant_scope;
~~~

Grand total gives `pass_count=163, fail_count=29, eligible_count=192`. Java `ScopeCounts.merge` matches `GROUPING SETS` only when merged partitions have **non-overlapping logical event IDs**, identical rule versions/policies, and no missing rule measurements.

---

## 7. Memory Sizing: Count Groups and Measure Runtime, Not Just Rows

### 7.1. First-Order Cost Model

Let:

- `N`: events processed in one snapshot.
- `G`: live metric group keys.
- `K`: business keys held for uniqueness state.
- `R`: active rule IDs/versions at evaluation time.
- `S`: total sample events retained in heap.
- `B`: events currently buffered in an input batch/queue.

An order-of-magnitude JVM heap estimate is:

\[
M_{\mathrm{heap}}
\approx G \cdot m_{\mathrm{group}}
+K\cdot m_{\mathrm{uniqueness}}
+S\cdot m_{\mathrm{sample}}
+B\cdot m_{\mathrm{event}}
+M_{\mathrm{runtime}}.
\]

`m_group` and `m_uniqueness` are **not simply `sizeof(long)`**. A map entry includes hash/node/table array slots, key objects, String/byte arrays, alignment/padding, value objects, load factor overhead, plus transient allocations, allocator fragmentation, and GC headroom.

Illustrative arithmetic only: assuming **200 bytes per group state** across **2,000,000 group keys**, linear multiplication alone gives **400 MB** before JVM overhead or auxiliary structures. That is **not a measured JVM footprint** and must never serve as a capacity commitment. Always benchmark with your target JDK, compressed oops, GC collector, key lengths, skew distribution, and concrete code.

### 7.2. The Trap of Budgeting by Events per Group

If tenant A has 10 million orders and tenant B has 10, holding **two counters** stays tiny. Conversely, if each event creates a unique `session_id` and you group by `session_id`, a few million events create millions of map entries.

Expanding group axes from `(window,tenant)` to `(window,tenant,source,domain,rule,region,device_type,producer_id)` pushes potential group count toward the **Cartesian product** of dimensions. Real data may be sparse, yet unknown cardinality remains a **resource hazard**.

**Measure and protect:**

- `distinct_group_keys_current` and its growth rate.
- `distinct_business_keys_current` in uniqueness state.
- Heap used/committed/max, old-gen occupancy, allocation rate.
- `GC pause p95/p99`, full GC counts, safepoint pauses.
- Buffer sizes, queue depths, spilled bytes, off-heap/direct memory.
- Top heavy-hitter groups (skew) and records/group histogram.
- Reference/manifest state footprint, sample K size, and sink write backlog.
- `expected_groups_for_policy` and newly approved limits.

### 7.3. Measuring Java Heap with `MemoryMXBean`

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

public class HeapObservation {
    public static void reportHeap(String stage) {
        MemoryUsage heap=ManagementFactory
            .getMemoryMXBean()
            .getHeapMemoryUsage();

        long used=heap.getUsed();
        long committed=heap.getCommitted();
        long max=heap.getMax();

        System.out.printf(
            "%s heap_used=%d heap_committed=%d heap_max=%d%n",
            stage,used,committed,max
        );
    }
}
~~~

**`heap_max=-1` can indicate an undefined max** in certain environments, so never divide `used/max` when `max<=0`. Point-in-time `used` **does not measure a single Map’s exact footprint**; GC timing, JIT warmup, and buffers skew readings. Likewise, `Runtime.totalMemory()-freeMemory()` reflects only heap occupancy rather than container RSS, direct buffers, mmaps, or external stores.

**Never call `System.gc()` repeatedly to “save RAM”.** It cannot cure unbounded O(G)/O(K) growth and harms latency and throughput. Hunt memory leaks with heap histograms/profilers and compare retained bytes across repeated runs.

### 7.4. Budgets Require Headroom

Illustrative design policy:

- `group_key_limit=500_000` sized to expected scale; exceeding it must **spill/externalize or HOLD**, never silently drop.
- `max_inflight_batches=8`, `batch_size=1000`; budget objects and payload weight per batch.
- `sample_limit_per_scope=2` while also budgeting total scope count.
- `heap_pressure_soft_threshold=70%`: throttle intake and flush safely.
- `heap_pressure_hard_threshold=85%`: apply backpressure, close scopes, or trigger controlled spill.
- `full_reconcile_cadence` tuned to criticality and state drift.

These thresholds are **illustrative design examples**, not universal optimal defaults. Measure in target environments accounting for non-heap memory, GC overhead, and scheduler activity. **Never keep ingesting once state turns unverified and then report PARTIAL results as FULL.**

### 7.5. Spotting Code Patterns That Cause State Explosion

| Code pattern | Typical memory complexity | Issue |
| --- | --- | --- |
| `groupingBy(key,toList())` | O(N) references + object graphs | Retains every event. |
| `collect(toMap(eventId,event))` | O(N) | Retains one record per ID. |
| `stream.distinct()` | O(unique keys) | Must remember every seen key. |
| `stream.sorted().limit(K)` | Potentially O(N) | `sorted` buffers/sorts full input before limiting. |
| Continuously updated `PriorityQueue(K)` | O(K) | Bounded top-K, yet sample ≠ full findings. |
| `groupingBy(key,counting())` | O(G) | Group-key cardinality can still approach O(N). |
| `HashMap<businessKey,count>` uniqueness | O(K) | Fails when business keys grow huge without spilling. |
| `ConcurrentHashMap<Key,LongAdder>` | O(G), heavy objects | Thread-safe counter increments only; enforces neither invariants nor budgets. |
| External sort/partitioned aggregation | Bounded by buffer/chunk RAM | Trades RAM for I/O latency; requires retry and skew handling. |

Do not replace `List<Event>` with `HashMap<EventId,Event>` and claim memory is bounded. Changing container types without reducing retained object count can increase heap usage.

---

## 8. Chunking, Spilling, and External State at Scale

### 8.1. Stream in Chunks Without Turning Chunks into Long-Lived State

Pseudo-Java batch reading pattern:

~~~java
// Pseudocode: repository and Aggregator represent real interfaces.
while (repository.hasNextPage()) {
    List<Event> chunk=repository.nextPage(1_000);
    for (Event e:chunk) {
        aggregator.accept(e);
    }
    // Release chunk reference once results have been
    // flushed/committed according to contract.
}
~~~

**Chunking bounds B**, not `G` or `K`. If `aggregator.accept(e)` keeps inserting new `GroupKey` entries forever, the Map still grows without bound. And if `aggregator` retains `List<Event>` internally, paging achieves nothing.

DB chunk queries require **stable snapshot isolation** or keyset/CDC pagination; `OFFSET/LIMIT` over live tables skips or duplicates rows. When sources are non-replayable, replace **two-pass uniqueness** with durable external keyed state or persistent snapshots.

### 8.2. Spilling Without Losing Exactness

Recommended design:

1. Pick a **stable partition function** over canonical business keys, e.g., `hash(key) mod P`.
2. Route events/group contributions to partition owners so **every member needed for uniqueness** lands on the same partition.
3. Write **immutable spill chunks** carrying source/offset/checksum metadata, applying backpressure when disk fills.
4. Sort or aggregate per partition within a strict memory budget.
5. Persist partial counters alongside manifest/chunk IDs; deduplicate retries by chunk ID/sequence.
6. Merge partial counters only across **disjoint source records under identical rule policies**, checking full population invariants.
7. When one key exhibits extreme skew, subpartition safely for associative metrics, **never splitting a uniqueness group to decide in isolation**.
8. Clean up spill files only after final outputs, source checkpoints, and audit logs commit.

### 8.3. External Uniqueness via Database Constraints

If the business contract permits **at most one active order key** per tenant/window, enforce a unique constraint table:

~~~sql
CREATE TEMP TABLE dq_unique_key_state (
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    business_order_key text NOT NULL,
    event_id text NOT NULL,
    source_revision bigint NOT NULL,
    PRIMARY KEY (
        window_id,tenant_id,business_order_key
    )
);
~~~

This illustrates the **state required when duplicates are disallowed**; because the fixture intentionally contains collisions, **you cannot insert all 32 rows straight into it and PASS**. On conflict, preserve **both the original record and the duplicate candidate** in findings/quarantine—never overwrite the key silently and declare data valid.

When detecting **existing duplicates** rather than blocking writes, use source-snapshot `GROUP BY` queries or external state counting group members. A table holding one row per key cannot emit verdicts for **both colliding members** without a reverse index.

### 8.4. When Are Approximate Statistics Acceptable?

Sketches can estimate distinct key counts for **exploratory profiling** on non-critical populations if error bounds are stated alongside an independent audit source. Using HyperLogLog or Bloom filters as **proof of zero P0 duplicates**, however, is wrong: false positives or approximation error can hide or misflag business identities. Hard uniqueness requires exact constraints, state, or contract validation.

---

## 9. Parallel Aggregation: Never Trade Correctness for Throughput

### 9.1. Data Races with Mutable Accumulators

~~~java
Map<Scope,ScopeCounts> shared=new HashMap<>();

// NEVER do this across threads without synchronization:
// shared.computeIfAbsent(key,k->new ScopeCounts()).add(PASS);
//
// HashMap is not thread-safe, and ScopeCounts.add() lacks atomic
// compound invariants across concurrent writers.
~~~

Even with `ConcurrentHashMap`, updating `pass` and `fail` inside a shared mutable accumulator risks lost updates across threads. `LongAdder` reduces per-field contention yet solves neither **cross-counter snapshot consistency**, missing rule coverage, nor cardinality budgets.

### 9.2. Preferred Pattern: Thread-Local Accumulators Then Merge

~~~java
// Skeleton: each worker owns a private Map;
// each logical source event belongs to exactly one worker.
Map<Scope,ScopeCounts> workerA=new HashMap<>();
Map<Scope,ScopeCounts> workerB=new HashMap<>();

// Once both workers finish and no writers remain:
for (Map.Entry<Scope,ScopeCounts> e
        :workerB.entrySet()) {
    workerA.computeIfAbsent(
        e.getKey(),k->new ScopeCounts()
    ).merge(e.getValue());
}
~~~

**Correctness precondition:** partitioned record streams must be **disjoint by business identity/revision** so every `event×rule` verdict is counted once. If a retry of the same source event hits both workers before merging, `SUM` **double-counts**. Deduplicate or fence by transaction/revision prior to aggregation.

### 9.3. Mathematical Properties of Counters

Over **disjoint raw record groups**, the counter vector:

\[
C=(N_{\mathrm{source}},N_{\mathrm{settled}},
N_{\mathrm{pass}},N_{\mathrm{fail}},
N_{\mathrm{unknown}},N_{\mathrm{NA}},
N_{\mathrm{affected}},N_{\mathrm{clean}},
N_{\mathrm{hard}})
\]

combines component-wise associatively: `merge(merge(A,B),C)=merge(A,merge(B,C))` absent overflow. However, **never merge pre-rounded rates** to compute global rates: sum raw numerators and denominators instead.

Furthermore, **uniqueness verdicts are not additive across key-split partitions**. Two workers each observing an `order_key` once may both return PASS locally, whereas globally the size-2 group must FAIL both events. Run a **global prepass**, partition by business key, or query shared authoritative state before issuing verdicts.

### 9.4. Preventing Integer Overflow and Floating-Point Drift

- A 32-bit `int` caps near 2.1 billion; long-running jobs exceed it—use `long` for counters.
- `long` also overflows eventually; `Math.addExact` fails loudly rather than wrapping.
- Use `BigDecimal` for money and reported percentages with explicit rounding; never mix currencies.
- `double` may suffice for non-critical telemetry with documented precision limits, **never** as truth for money or critical thresholds.
- Evaluate thresholds on **raw counts or exact numerics**, rounding solely for display.
- When merging partial states, assert bounds, non-negativity, `pass+fail+unknown+na=expected observations`, and non-duplicated source identities.

---

## 10. Window Lifecycle, Watermarks, and Late Data

### 10.1. Do Not Evict a Group Immediately on a Preliminary Watermark

Suppose W1 closes at 09:00 event time with a 10-minute SLA, yet a late event arrives the next day. Evicting `byScope[W1,A]` at wall clock 09:10 means the correction spawns a fresh W1 group missing prior history, corrupting W1/A counts from zero.

Enforce an **evidenced lifecycle**:

1. Have W1’s source manifest and partition offsets finalized?
2. Until what horizon do consumers accept late arrivals, backfills, and CDC corrections?
3. Is the watermark an **event-time completeness guarantee** or merely a heuristic?
4. Has external uniqueness and reference state been durably snapshotted?
5. Are group counters persisted with source/rule/evaluator versions and checksums?
6. Have downstream consumers received a final release requiring restatement if reopened?
7. Does state eviction obey retention and replay contracts?

**Eviction saves memory without sacrificing correctability.** If a late arrival lands post-eviction, **reopen or rebuild from source snapshots** or update versioned external state—never patch up incomplete counts.

### 10.2. Persist Snapshot Revisions Without Overwriting History

Store:

| Field | Illustrative Value | Meaning |
| --- | --- | --- |
| `scope_id` | W1/A | Group unit. |
| `source_snapshot_id` | src-W1-A-v1 | Evaluated source snapshot. |
| `rule_policy_version` | dq-v1 | Applicability and predicate contract. |
| `reference_snapshot_id` | customer-master-v2 | Truth snapshot as-of evaluation. |
| `evaluation_id` | eval-20261209-1 | Specific execution run. |
| `group_revision` | 1 | Increment to 2 on corrections. |
| `source_expected_ids_checksum` | source-attested | Never self-attested from target. |
| `pass/fail/unknown/na` | raw counts | Never percentages alone. |
| `hard_rule_failures` | 2 | Quality gate count. |
| `publication_decision` | BLOCK | Distinct from job execution status. |

When a correction turns `amount=-20→100`, retract the old FAIL contributions for `AMOUNT_POSITIVE` and `LEDGER_MATCH` before adding the new PASSes. Appending PASS alone leaves old FAILs intact, inflating verdict observations even though record count never changed.

### 10.3. CDC UPDATE/DELETE Impacts Other Keys Too

- An `UPDATE` modifying `customer_id` flips requiredness and FK; updating reference master data affects children **whose own payloads never changed**.
- `DELETE` on one member of a size-2 duplicate pair flips the **surviving member** from FAIL to PASS.
- `UPSERT` with a lower source revision than current state must never overwrite the newer revision.
- `DELETE tombstones` require sufficient retention so replayed older logs never resurrect deleted business keys.
- `LATE INSERT` belonging to W1 received during W2 updates W1 counters while preserving its historical timeliness breach.

Accurate incremental maintenance therefore requires **per-record state, reverse dependency indexes, group-level invalidation, source checkpoints, and periodic full reconciliation**. A single `(window,tenant)→counter` Map cannot retract prior verdicts on updates without old verdict/lineage state in an external store.

### 10.4. Memory Retention and Eviction Rules by Window State

| State | Action |
| --- | --- |
| **OPEN** | Ingest and update; do not publish as final. |
| **WATERMARK_REACHED** | Provisional reporting allowed; do not drop late backlog. |
| **SOURCE_FINALIZED** | Reconcile manifest/offsets, exact IDs, and required rules. |
| **RECONCILED** | Persist snapshot outcomes, checksums, and dependency state. |
| **PUBLISHED** | Consumer ACK per version; correction window may remain active. |
| **EVICTABLE** | Durable evidence suffices for replay/reopen, or correction window closed legitimately. |
| **REOPENED** | Open new revision, reconcile old/new verdict keys, notify consumers. |

Losing group state without reliable recovery must become **`HOLD_EVIDENCE`**, never `PASS_FULL`.

## 11. Bounding Investigation Samples Without Truncating Violation Evidence

### 11.1. Severity-Ranked Top-K Differs from Full Counts

The Java sampler uses a **`PriorityQueue` capped at two `Problem`s per scope**, prioritizing P0 hard violations first, then more findings, then ascending `event_id`:

| Scope | Sample #1 | Sample #2 | Sample-linked findings | Full findings |
| --- | --- | --- | ---: | ---: |
| **W1/A** | E005 (amount + ledger) | E001 (duplicate) | **3** | **7** |
| **W1/B** | E014 (amount + ledger + duplicate) | E010 (ledger) | **4** | **8** |
| **W2/A** | E022 (amount + ledger) | E018 (late) | **3** | **5** |
| **W2/B** | E030 (amount + ledger) | E029 (ledger) | **3** | **9** |
| **Total** | | **8 sampled events** | **13 sample-linked findings** | **29 full findings** |

Samples exclude E002, E026, and other faulty items **without losing full findings**. If `FindingSink` fails to persist every FAIL, counting 29 FAILs in the accumulator does not prove evidence was preserved.

### 11.2. Independent SQL Ranking Cross-Check

~~~sql
WITH affected AS (
    SELECT
        window_id,tenant_id,event_id,
        COUNT(*) AS failed_rules,
        BOOL_OR(
            rule_id IN (
                'AMOUNT_POSITIVE','LEDGER_MATCH'
            )
        ) AS has_hard
    FROM dq_java_rule_verdicts
    WHERE verdict='FAIL'
    GROUP BY window_id,tenant_id,event_id
),
ranked AS (
    SELECT
        a.*,
        ROW_NUMBER() OVER (
            PARTITION BY window_id,tenant_id
            ORDER BY
                has_hard DESC,failed_rules DESC,event_id
        ) AS sample_rank
    FROM affected a
)
SELECT
    window_id,tenant_id,sample_rank,
    event_id,has_hard,failed_rules
FROM ranked
WHERE sample_rank<=2
ORDER BY window_id,tenant_id,sample_rank;
~~~

Expect **8 rows** matching the IDs in section 11.1. Deterministic tie-breakers guarantee identical samples on replay. In production, `event_id` should be an opaque identifier with no PII in logs or URLs.

### 11.3. Choosing the Right Structure for the Goal

| Goal | Solution | Limitation |
| --- | --- | --- |
| Top 10 severe issues to triage first | Per-scope heap `PriorityQueue(10)` | Not statistically representative of the population. |
| Balanced examples across tenants | Quota K/tenant or stratified sampling | Needs inclusion probabilities to estimate prevalence. |
| Exact count of **all** errors | Counters across every FAIL/verdict | Does not replace detailed findings storage. |
| Look up all errors for a given ID | Indexed persistent findings store | Needs ACLs, versioning, and retention. |
| Prove zero P0 duplicates | Exact group constraints/indexes | Approximate sketches are insufficient. |
| Confirm fixes resolved findings | Reconcile old vs new finding sets | Needs source, rule, and reference versions. |

**Never treat `sorted().limit(K)` over a full stream as O(K) RAM**: sorting can buffer the entire input. A bounded O(K) heap bounds only the sample; scope count and persistent findings still require dedicated architecture.

---

## 12. Quality Gates Must Combine Counts with Evidentiary Coverage

### 12.1. Two Decision Layers

**Execution/reconciliation layer:** is the source manifest final? Are exact IDs and expected rules complete? Were there source revisions, CDC gaps, UNKNOWN verdicts, uncommitted results, or dropped group states due to budget overflow?

**Quality layer:** among verified controls, are there hard-rule FAILs? Must soft findings be quarantined? Has the consumer approved scoped partial publication?

A run can be **RECONCILED yet `BLOCK_PUBLISH`** due to P0 violations. Conversely, 0 FAILs with missing evidence or skipped rules must yield **`HOLD_EVIDENCE`**, never `PASS_FULL`.

### 12.2. SQL Illustrating Scope Gates

~~~sql
WITH gate_counts AS (
    SELECT
        window_id,tenant_id,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
        ) AS failures,
        COUNT(*) FILTER (
            WHERE verdict='UNKNOWN'
        ) AS unknown,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
              AND rule_id IN (
                  'AMOUNT_POSITIVE','LEDGER_MATCH'
              )
        ) AS hard_failures
    FROM dq_java_rule_verdicts
    GROUP BY window_id,tenant_id
)
SELECT
    window_id,tenant_id,
    failures,unknown,hard_failures,
    CASE
        WHEN hard_failures>0
            THEN 'BLOCK_PUBLISH'
        WHEN unknown>0
            THEN 'HOLD_EVIDENCE'
        WHEN failures>0
            THEN 'HOLD_RECORD_QUARANTINE'
        ELSE 'PASS_FULL'
    END AS outcome_only_gate
FROM gate_counts
ORDER BY window_id,tenant_id;
~~~

Once **source and rule coverage are confirmed separately**, all four scopes result in **`BLOCK_PUBLISH`** due to P0 counts **2, 3, 2, 3**. The column name `outcome_only_gate` intentionally emphasizes that this query does not verify manifests or rule completeness on its own; never use it alone as a full production gate.

### 12.3. Store Raw Numerators/Denominators and Provenance

~~~text
DATA_QUALITY / JAVA_GROUP_METRIC
dataset=orders_fixture
scope=W2/tenant_A
source_snapshot_id=fixture-W2-A-v1
rule_policy_version=dq-v1
reference_snapshot_id=customer-ref-v1
evaluator_version=java17-lesson-v1
grain=logical_order_event
manifest_expected_events=8
source_events=8
settled_events=7
cancelled_events=1
rule_observation_count=56
rule_eligible=48
pass=43
fail=5
unknown=0
not_applicable=8
distinct_affected_events=4
all_rules_clean_settled=3
hard_findings=2
verified_pass_share_pct=89.58
execution_state=RECONCILED
publication_gate=BLOCK_PUBLISH
triage_sample_count=2
full_finding_count=5
~~~

Even **43/48 ≈ 89.58%** PASS rule observations cannot authorize publishing W2/A when E022 carries two P0 findings. **3/7 clean SETTLED records** is a separate metric—never calculate it by subtracting 5 rule findings from 7 records.

### 12.4. Do Not Turn Telemetry into a Secondary OOM or PII Leak

Never attach customer_id, email, phone number, source_record_ref, raw payload, or arbitrary request IDs as metric labels. They trigger cardinality explosions and expose sensitive data. Restrict dashboards to allowlisted dimensions and RBAC; store sensitive evidence encrypted under opaque refs and ACLs. When tenant count is huge, avoid emitting millions of tenant labels for “fine-grained observability”; build controlled drilldowns instead.

## 13. Benchmarking and Measuring Scaling Properly

### 13.1. Measure Both Correctness and Resource Footprint

| Category | Metrics | Rationale |
| --- | --- | --- |
| **Correctness** | Source ID-set parity, expected rule×event coverage, exact finding-set parity | Optimizations must never corrupt results. |
| **Cardinality** | Active `Scope`/`RuleScope`/`UniqueKey`, growth rate | Predicts heap trajectory. |
| **Heap** | Used/committed/max, allocations/s, retained bytes, GC pause p99 | Pinpoints retained objects and GC pressure. |
| **Non-heap** | Direct buffers, external store cache, RSS, spill disk | Low heap can still container-OOM via RSS/native memory. |
| **Throughput** | Events/s, rule observations/s, external state IOPS | Quantifies real processing cost. |
| **Latency** | p50/p95/p99 ingest-to-quality-gate, query/sink delays | Captures tail spikes beyond mean CPU. |
| **Recovery** | Rebuild time, checkpoint lag, duplicate retries | Validates post-crash behavior. |
| **Economics** | Cost per million events, bytes read/spilled, storage retention | Compares viable architectures. |

The **32-event** fixture verifies logic only—it is **not a scale benchmark** for millions of rows. Valid benchmarks fix source snapshot, rule policy, JDK, heap/GC flags, key sizes, cardinality distribution, tenant skew, concurrency, and output sink across repeated runs.

### 13.2. Recommended Load-Test Matrix

| Scenario | Scale / Condition | What to Verify |
| --- | --- | --- |
| A: Few groups | 10M events, tens of groups | Counters stay near O(G); throughput scales with N. |
| B: Many groups | 10M events, millions of group keys | Budget enforcement, spill, heap p99. |
| C: High uniqueness keys | Tens of millions of business keys | In-heap prepass vs external index? |
| D: Skew | One tenant sends 90% of events | Hotspots, queue latency, fairness. |
| E: Late corrections | UPDATE/DELETE post-watermark | Retractions, rebuilds, and parity. |
| F: Source gaps | Missing manifest partition | `HOLD_EVIDENCE`, never fake PASS. |
| G: Retry storm | Duplicate deliveries + slow sink | Idempotency, zero double-counting, bounded backlog. |
| H: Missing authority | Ledger/reference unavailable | `UNKNOWN`, never fake 100% pass. |

These numbers describe **test scenarios**, not throughput claims. Measure peak memory/GC, group growth, spilled bytes, sink latency, and cold/warm caches while verifying exact output parity under identical policies.

### 13.3. Parallel Benchmarks Must Measure More Than Speed

Scaling workers from 1 to 4 to 16 can:

- Temporarily hold **workers × active group states** prior to merge.
- Increase merge overhead, allocations, and GC churn.
- Duplicate source events if partition/retry identity is flawed.
- Break uniqueness when identical business keys span multiple workers.
- Saturate the external findings sink, growing backlogs.
- Require checkpoint fencing and idempotent downstream effects.
- Still require global HOLD if even one worker misses required rules.

Choose concurrency levels only after confirming **per-event/rule parity, distinct affected IDs, and source manifests** at every worker setting.

### 13.4. Strategy by Risk Profile

| Condition | Candidate Approach | What Must Be Proven |
| --- | --- | --- |
| Bounded group cardinality | `HashMap<GroupKey,Counters>` | Stable heap and complete coverage. |
| High key cardinality | External state/sort/partitioning | Exactness and crash recovery. |
| Frequent window reopens | Versioned durable snapshots | No lost correction history. |
| Top-K triage | Per-scope `PriorityQueue` | Bounded K while full findings persist off-heap. |
| High core count | Local counters + safe merge | Disjoint identities and global uniqueness. |
| Distribution profiling | Sampling/sketches with stated error bounds | Never substitutes for hard controls. |
| Critical data publish | Full logical rule coverage + manifest gate | No missed rare P0 defects. |

---

## 14. Golden Tests and Mutation Tests

### 14.1. Golden Fixture Test Cases

| Case | Input / Operation | Expected Invariant |
| --- | --- | --- |
| G01 | Generate n=1..32. | **32 logical events**, unique IDs. |
| G02 | Split by window. | **16 events per W1/W2**. |
| G03 | Split by tenant. | **8 events per window/tenant**. |
| G04 | Split odd/even segments. | **16 API, 16 BATCH**. |
| G05 | CANCELLED n=8,16,24,32. | **28 SETTLED, 4 CANCELLED**. |
| G06 | 7 rules across 32 events. | **224 verdict rows**. |
| G07 | 4 CANCELLED events. | **28 N/A** across 7 rules. |
| G08 | Missing IDs n=3,12,19,27. | Required FAIL 4, plus 4 FK N/A. |
| G09 | Customer FK authority. | **21 PASS, 3 FAIL, 8 N/A**. |
| G10 | Amount validity. | **24 PASS, 4 FAIL, 4 N/A**. |
| G11 | Currency validity. | **25 PASS, 3 FAIL, 4 N/A**. |
| G12 | Ledger accuracy. | **22 PASS, 6 FAIL, 4 N/A**. |
| G13 | Uniqueness across 3 groups. | **22 PASS, 6 FAIL, 4 N/A**. |
| G14 | Timeliness. | **25 PASS, 3 FAIL, 4 N/A**. |
| G15 | Customer required. | **24 PASS, 4 FAIL, 4 N/A**. |
| G16 | Count conservation. | **163 PASS + 29 FAIL + 0 UNKNOWN + 32 N/A = 224**. |
| G17 | Eligible rule observations. | **192**. |
| G18 | Distinct affected SETTLED. | **23**, not 29. |
| G19 | Clean SETTLED IDs. | **E006,E009,E017,E020,E023**, total 5. |
| G20 | W1/A. | PASS 41, FAIL 7, N/A 8, affected 6, clean 1, hard 2. |
| G21 | W1/B. | PASS 40, FAIL 8, N/A 8, affected 6, clean 1, hard 3. |
| G22 | W2/A. | PASS 43, FAIL 5, N/A 8, affected 4, clean 3, hard 2. |
| G23 | W2/B. | PASS 39, FAIL 9, N/A 8, affected 7, clean 0, hard 3. |
| G24 | RuleScope Map. | **28 entries**. |
| G25 | SegmentScope Map. | **8 entries**. |
| G26 | Uniqueness keys. | **25 distinct keys** across 28 SETTLED. |
| G27 | API aggregate. | PASS 95, FAIL 14, N/A 3, eligible 109. |
| G28 | BATCH aggregate. | PASS 68, FAIL 15, N/A 29, eligible 83. |
| G29 | Manifest exact keys. | Every expected ID received exactly once. |
| G30 | E014. | **3 findings, 1 affected event**. |
| G31 | E026. | **2 findings, 1 affected event**. |
| G32 | Top-K W1/A. | E005 then E001. |
| G33 | Top-K W1/B. | E014 then E010. |
| G34 | Top-K W2/A. | E022 then E018. |
| G35 | Top-K W2/B. | E030 then E029. |
| G36 | Bounded samples. | 8 events, 13 linked findings, full 29. |
| G37 | Missing ledger truth. | `LEDGER_MATCH UNKNOWN`, not PASS. |
| G38 | Non-final reference master. | `CUSTOMER_FK UNKNOWN` when key is present. |
| G39 | Eligible=0. | Rate `NO_ELIGIBLE`, not 100%. |
| G40 | Exceeding `MAX_SCOPES`. | Fail/fallback cleanly, never drop. |
| G41 | `Math.addExact` overflow. | Throw explicitly, never wrap negative. |
| G42 | Source event retry. | Detect/dedup, zero double-counting. |
| G43 | Two workers read same event. | Merge without inflating population. |
| G44 | Duplicate key split across partitions. | Still 6 uniqueness FAILs after global reconciliation. |
| G45 | Late event post-eviction. | Reopen/rebuild/hold cleanly. |
| G46 | Reference change without child CDC. | Dependency invalidation triggers recompute. |
| G47 | Unfinalized source manifest. | `HOLD_EVIDENCE`. |
| G48 | Skipped rule execution. | Coverage FAILs even with 0 findings. |
| G49 | `sorted().limit(K)` over full input. | Never claim memory is O(K). |
| G50 | P0 finding + high pass share. | **`BLOCK_PUBLISH`**. |

G01–G36 derive their oracles directly from the fixture, SQL, and Java code; G37–G50 represent **fault-injection and production integration test specs**, not claims that an automated suite already executed them at runtime.

### 14.2. Mutations That Tests Must Catch

1. Incrementing `affectedEvents` on every FAIL ⇒ E014 gets counted three times.
2. Dropping CANCELLED N/A rows ⇒ total outcomes wrong.
3. Forgetting `IS NULL` in currency check ⇒ E015 escapes FAIL.
4. Checking missing ID only with `==""` ⇒ misses NULL.
5. Emitting FK FAIL when `customer_id` is absent ⇒ double-counts completeness.
6. Inferring accuracy from validity ⇒ misses E010/E029.
7. Changing `isAfter(deadline)` to `>=` ⇒ shifts 10-minute boundary.
8. Omitting `window` or `tenant` from `UniqueKey` ⇒ false collisions.
9. Evaluating uniqueness on first occurrence seen ⇒ E001 falsely PASSES.
10. Splitting duplicate groups across workers without global reconciliation.
11. Removing Map budgets when group dimensions multiply.
12. Changing bounded heap K to an unbounded append `List<Problem>`.
13. Mutating a shared `ScopeCounts` from parallel streams unsynchronized.
14. Merging the same source partition twice after a retry.
15. Replacing `Math.addExact` with unchecked addition.
16. Treating `UNKNOWN` as `PASS` when ledger/master is unavailable.
17. Evicting W1 before its correction window closes.
18. Using `AVG(scopeRate)` as the global PASS share.
19. Reporting sampled findings (13) as full finding count (29).
20. Comparing source counts without checking exact ID sets.
21. Dropping expected rule coverage yet claiming `PASS_FULL` on 0 FAILs.
22. Putting source customer IDs in metric labels or sample URLs.
23. Calling `System.gc()` instead of fixing unbounded O(G)/O(K) retained state.
24. Loosening hard rule thresholds automatically during CPU spikes.

## 15. Operational Runbook for Java Metric Job Incidents

### 15.1. Incident A — Heap Grows Steadily After Events Finish Processing

**Symptoms:** heap used and old-gen occupancy climb hourly, GC pauses lengthen, while downstream only reads a handful of percentages.

1. Check `distinct_group_keys`, `distinct_uniqueness_keys`, and active window counts.
2. Take a heap histogram/profiler dump where authorized to inspect retained `List<Event>` or Map entries.
3. Hunt for `groupingBy(toList())`, `distinct()`, `sorted()`, or unbounded queues.
4. Audit dynamic dimension cardinalities and key normalization.
5. Compare `MAX_SCOPES`/`MAX_UNIQUE_KEYS` against expected source distributions.
6. If uniqueness state grows too large, switch to external indexing/sorting/state store rather than dropping the rule.
7. Retire active windows using verified finality and reopen policies, not wall clock alone.
8. Apply backpressure, controlled spill, or HOLD on budget overflow; never drop metric records silently.
9. Check sink retry backlogs: slow I/O pins transient objects longer.
10. Re-run against a fixed snapshot and reconcile **exact finding IDs, counters, and source manifest** before promoting changes.

### 15.2. Incident B — FAIL Findings Match Yet Affected Events Are Wrong

**Symptoms:** Java reports 29 FAILs, yet `affectedEvents=29` or `cleanEvents` turns negative.

1. Verify business grain per event inside each window/tenant.
2. Confirm `onEventResult` executes **after** all seven rules and **once per event**.
3. Check E005, E014, E022, E030 (amount+ledger failures; E014 also fails uniqueness).
4. Check E026 (invalid currency + duplicate; must count as one affected event, not two).
5. Reconcile against SQL `COUNT(DISTINCT event_id) FILTER (WHERE FAIL)` per namespace.
6. Check event retry deduplication against source revisions and checkpoints.
7. Confirm clean count includes only **SETTLED events completing all rules with zero FAIL/UNKNOWN**.
8. Publish three distinct metrics: `ruleFindings=29`, `affectedEvents=23`, `cleanSettled=5`.
9. Add multi-rule and correction/retraction cases to CI.
10. Never “fix” the mismatch by dividing findings by average rules failed.

### 15.3. Incident C — Parallel Executor Runs Faster Yet Under-Reports Uniqueness

**Symptoms:** scaling workers causes uniqueness FAILs to drop from 6 to 2 or 0.

1. Verify whether all members sharing a business key land on the same partition/state store.
2. Check whether workers return PASS prematurely before seeing global group sizes.
3. `HOLD` publication on affected scopes instead of relaxing gates to hit latency targets.
4. Compute membership via full snapshot reconciliation or indexed group-state queries.
5. Re-evaluate **all members** in duplicate groups under uniform policy/source versions.
6. Compare exact `event×rule` outcomes, not total FAIL counts alone.
7. Check whether source partition retries double-count events during aggregate merging.
8. Test hot-key skew, shard resizes, rebalances, and worker crashes.
9. Adopt key-partitioning or two-phase external state.
10. Release gates only after full parity, source coverage, and finding evidence reconcile.

### 15.4. Incident D — BATCH Exhibits Lower PASS Rate Than API

**Symptoms:** API reports 87.16%, BATCH reports 81.93%.

1. Verify eligible denominators rather than forcing 16 source events as every rule’s denominator.
2. BATCH contains four CANCELLED orders while API has none, shifting population composition.
3. Inspect rule-level contributions—BATCH carries more amount/ledger failures.
4. Verify segment mapping from authoritative source attributes rather than guessing odd/even in real systems.
5. Stratify by window/tenant/producer to isolate compositional bias.
6. Never jump to “BATCH pipeline is worse”; trace source truth and upstream root causes.
7. If a macro-average fairness view is desired, document the business weighting policy explicitly.
8. Track hard findings independently; never let an average mask P0 defects.
9. Assign remediation by owner and consumer contract rather than global thresholds alone.
10. Persist numerator, denominator, scope, and rule version alongside every report.

### 15.5. Incident E — Correction Arrives After a Window Was Evicted

**Symptoms:** a CDC UPDATE hits W1 after W1 was evicted from `byScope`; incoming processing creates a sparse new W1 group with tiny counts.

1. Halt publication and emit **`HOLD_EVIDENCE`** for the affected revision.
2. Verify source change sequence, old/new event revision, tombstones, and original event time.
3. Locate durable W1 snapshots/manifests and matching rule/reference versions.
4. Reopen or rebuild the entire affected scope; never add one correction into an empty group and call it final.
5. Retract old verdict contributions before adding new verdicts with proper applicability.
6. For uniqueness or FK rules, invalidate affected peers/children even when their own payloads are unchanged.
7. Reconcile source counts and exact `event×rule` sets against a full-snapshot oracle.
8. Preserve historical timeliness breaches; a late correction never retroactively becomes on-time.
9. Persist the updated group revision, notify consumers, and capture ACKs.
10. Re-evict only once closure and retention policies confirm complete evidence.

---

## 16. Common Java Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| `groupingBy(...,toList())` on large datasets | O(N) retained heap | O(G) counters and bounded input chunks. |
| `HashMap` with unbounded group-key cardinality | Group count ≈ event count | Budgets, spilling, or external grouping. |
| Storing raw `Event` objects in samples | PII leak and object-graph retention | Opaque refs and bounded top-K. |
| Calling `sorted().limit(10)` O(10) memory | Sort may buffer entire stream | `PriorityQueue(K)` or external top-K. |
| Using 32-bit `int` for long-lived counters | Silent overflow wrap-around | `long` and `Math.addExact`. |
| Using `double` for currency or threshold truth | Precision/rounding drift | `BigDecimal` and explicit currency contracts. |
| Averaging pre-rounded scope rates | Wrong global pass rate | Merge raw counts before dividing. |
| Counting each FAIL as one affected event | Overstates multi-rule failures | Event-level flag once per record after all required rules. |
| Counting CANCELLED N/A as PASS | Inflated quality rate | Explicit applicability separation. |
| Treating missing ledger/reference as PASS | Masks evidence gaps | `UNKNOWN` / `HOLD_EVIDENCE`. |
| Letting skipped rules emit zero alarms | Silent coverage loss behind green UI | Expected `rule×event` matrix checks. |
| Assuming `String.trim()` matches all Unicode rules | SQL/Java diverge on whitespace | Cross-engine normalization golden tests. |
| Comparing `BigDecimal` with `equals` or `==` | Scale/identity differences break equality | `compareTo` per numeric contract. |
| Sharing mutable `HashMap` across parallel threads | Races and lost updates | Thread-confined maps and safe merges. |
| `ConcurrentHashMap` with non-atomic accumulators | Lost increments | Partition ownership or atomic state updates. |
| Merging the same source partition twice | Double-counting | Idempotent chunk IDs and checkpoints. |
| Evaluating uniqueness in stream arrival order | First duplicate member falsely PASSES | Global key-group state before emitting verdicts. |
| Evicting state purely by wall clock | Corrupts late corrections | Manifest finality, reopen flow, and durable snapshots. |
| Adding customer/email to metric labels | Cardinality blowup and PII exposure | Strict allowlisted dimensions. |
| Monitoring only `heap used`, ignoring RSS/off-heap | Unexplained container OOM | Combine JVM + OS metrics and profiling. |
| Calling `System.gc()` to fight OOM | Leaves O(G)/O(K) retention unfixed | Fix state ownership, budgets, and lifecycle. |
| Timeout with 0 FAILs ⇒ PASS | Publishes with incomplete evidence | Enforce rule execution coverage. |
| Dropping groups silently on budget overflow | Metrics lose records quietly | Fail fast, spill, or rebuild and reconcile. |
| Proving zero P0 duplicates via sketches | False negatives/positives on identities | Exact hard constraints/state. |
| Reporting bounded sample count K as full findings | Under-reports findings | Stream full findings to external persistent store. |
| Comparing only total FAIL count with SQL | Same sum over wrong event IDs | Exact `event×rule` verdict parity. |
| Submerging hard P0 errors under average scores | Unsafe records slip into publish | Independent P0 hard veto and audit trail. |

## 17. Practice Exercises

Use `BoundedGroupedDataQuality` and the SQL TEMP views from sections 5–6. Experiment on a **test copy** or learner workspace without modifying production data. Restore the original fixture before checking numbers against the answer key.

1. **Definitions:** distinguish source event, rule observation, failed finding, and affected event.
2. **Grain:** why does `COUNT(*)` of findings differ from `COUNT(DISTINCT event_id)`?
3. **Eligibility:** how do `PASS`, `FAIL`, `UNKNOWN`, and `N/A` enter denominators?
4. **NOT_EVALUATED:** why won’t missing executions show up as rows in persisted verdict tables?
5. **GroupKey:** choose the composite grain for tenant/window reporting and explain how Java `record` implements `equals/hashCode`.
6. **Mutation:** what fails if a field of an object used as a Map key mutates after insertion?
7. **Completeness:** give an example showing why `COUNT(received)` never proves source completeness.
8. **Source manifest:** why must expected IDs never be derived from the target dataset just read?
9. **SQL NULL:** is `NULL NOT IN ('VND','USD')` TRUE? Why is `IS NULL` required?
10. **BigDecimal:** why use `compareTo` instead of `equals` when comparing `100.0` and `100.00`?
11. **Invalid data:** why does an event missing `customer_id` fail `CUSTOMER_REQUIRED` yet return `N/A` for FK?
12. **Unknown:** if ledger truth is absent, should it emit mismatch FAIL or PASS?
13. **Data generation:** how many events belong to each `(window,tenant)` in the fixture?
14. **Segments:** how are API and BATCH assigned from sequence numbers?
15. **Status:** list all four CANCELLED event IDs and total SETTLED count.
16. **Rules:** list all seven rule IDs and six DATA_QUALITY dimensions.
17. **Customer required:** which IDs lack customer IDs, and how many FAIL?
18. **Amount validity:** which IDs have amount ≤0?
19. **Currency validity:** which IDs have disallowed or NULL currency?
20. **Ledger mismatch:** list all six failing event IDs and explain how accuracy differs from validity.
21. **Reference FK:** which event IDs point to nonexistent parents?
22. **Uniqueness:** list the three duplicate groups and six affected IDs.
23. **Timeliness:** which event IDs arrive past the 10-minute deadline?
24. **Output conservation:** verify 32 events × 7 rules = 224 verdicts.
25. **N/A:** verify why N/A totals 32 across CANCELLED rows and missing FK keys.
26. **Eligible:** prove eligible observations equal 192.
27. **Global pass:** calculate rule-observation pass share as `163/192`.
28. **Distinct affected:** why do 29 findings touch only 23 events?
29. **Clean records:** list all five clean SETTLED IDs and their rate out of 28.
30. **P0 gate:** how many total hard findings occur in the fixture?
31. **Scope W1/A:** verify PASS 41, FAIL 7, N/A 8, affected 6, clean 1, hard 2.
32. **Scope W1/B:** verify PASS 40, FAIL 8, N/A 8, affected 6, clean 1, hard 3.
33. **Scope W2/A:** verify PASS 43, FAIL 5, N/A 8, affected 4, clean 3, hard 2.
34. **Scope W2/B:** verify PASS 39, FAIL 9, N/A 8, affected 7, clean 0, hard 3.
35. **Window totals:** how many PASS and eligible counts belong to W1 vs W2?
36. **Segments:** why does API have 109 eligible observations while BATCH has 83?
37. **Segments:** compute `95/109` and `68/83`; why doesn’t their average equal `163/192`?
38. **Cardinality:** why are `byScope.size()=4`, `bySegmentScope.size()=8`, and `byRuleScope.size()=28`?
39. **Unique state:** why do 28 SETTLED events produce only 25 distinct `UniqueKey` entries?
40. **Memory:** compare `groupingBy(key,toList())` against `Map<Key,Counters>` for retained heap.
41. **Budget:** when `getOrCreate` hits max capacity, how should you respond instead of dropping events?
42. **Overflow:** what does `Math.addExact` catch, and why doesn’t `LongAdder` enforce correctness invariants?
43. **Samples:** why prefer a size-K heap over `sorted().limit(K)`?
44. **Sample W1/A:** which two IDs are picked, and how many linked findings do they hold?
45. **Sample W1/B:** which two IDs are picked, and how many linked findings do they hold?
46. **Sample W2/A:** which two IDs are picked, and how many linked findings do they hold?
47. **Sample W2/B:** which two IDs are picked, and how many linked findings do they hold?
48. **Full vs sample:** how many sampled events, sample-linked findings, and full findings exist?
49. **Sample bias:** can severity-ranked samples estimate whole-population error prevalence?
50. **Parallelism:** why can splitting colliding business keys across two workers break uniqueness even if counters merge cleanly?
51. **Safe merge:** under what preconditions is summing local `ScopeCounts` valid?
52. **Checkpoint:** what bugs emerge after a crash occurring halfway through writing results before checkpoint commit?
53. **Late event:** when an UPDATE arrives for an evicted window, how should it be handled?
54. **DELETE:** if one member of a duplicate pair is deleted, can the surviving member’s verdict change?
55. **Reference change:** how does deactivating a parent record affect children whose payloads never changed?
56. **Memory measurement:** compare JVM `heap used` vs OS `RSS`, and explain why both need monitoring.
57. **Benchmark:** design two workloads with equal event volume but radically different group cardinality.
58. **Security:** why exclude customer IDs from metric labels and raw payloads from triage samples?
59. **Quality gate:** W2/A achieves ~89.58% PASS share—should it receive `PASS_FULL`?
60. **Capstone design:** architect a Java 17 pipeline for 100M events/day with per-tenant/window/rule metrics, exact source manifest verification, uniqueness, bounded sampling, source corrections, memory budgets, checkpoints, and publication gates—explicitly stating which states must be externalized.

### Quick Answer Key and Reference Benchmarks

**Source and groups:** 32 events, W1=16, W2=16; each `(window,tenant)` has **8**, with 7 SETTLED and 1 CANCELLED. API (odd IDs) has **16 SETTLED**; BATCH (even IDs) has **12 SETTLED / 4 CANCELLED**. There are **4 scope groups**, **8 scope–segment groups**, **28 scope–rule groups**, and **25 unique business keys** in the prepass.

**Seven rules by observation counts:**

| Rule | PASS | FAIL | UNKNOWN | N/A | Eligible |
| --- | ---: | ---: | ---: | ---: | ---: |
| CUSTOMER_REQUIRED | **24** | **4** | 0 | **4** | 28 |
| AMOUNT_POSITIVE | **24** | **4** | 0 | **4** | 28 |
| CURRENCY_ALLOWED | **25** | **3** | 0 | **4** | 28 |
| LEDGER_MATCH | **22** | **6** | 0 | **4** | 28 |
| CUSTOMER_FK | **21** | **3** | 0 | **8** | **24** |
| ORDER_KEY_UNIQUE | **22** | **6** | 0 | **4** | 28 |
| RECEIVED_ON_TIME | **25** | **3** | 0 | **4** | 28 |
| **Total** | **163** | **29** | **0** | **32** | **192** |

N/A sums **4 CANCELLED × 7 rules = 28**, plus **4 missing customer IDs causing FK N/A**, totaling **32**. **`163/192 ≈ 84.90%`** is the verified rule-observation PASS share. There are **23 affected SETTLED IDs** and just **E006, E009, E017, E020, E023** clean across every rule; **`5/28 ≈ 17.86%`** is the all-rules-clean SETTLED rate. These two percentages **are not interchangeable**.

**By window and tenant:**

| Scope | PASS / eligible | Fail findings | Affected | Clean SETTLED | Hard |
| --- | --- | ---: | ---: | ---: | ---: |
| W1/A | **41/48 = 85.42%** | 7 | 6 | 1 | 2 |
| W1/B | **40/48 = 83.33%** | 8 | 6 | 1 | 3 |
| W2/A | **43/48 = 89.58%** | 5 | 4 | 3 | 2 |
| W2/B | **39/48 = 81.25%** | 9 | 7 | 0 | 3 |

W1 totals **81 PASS / 96 eligible = 84.38%**; W2 totals **82 PASS / 96 eligible = 85.42%**. API is **95/109 = 87.16%** and BATCH is **68/83 = 81.93%**; never average the two percentages to form a global rate. Across the fixture, **10 hard findings** trigger `BLOCK_PUBLISH` in all four scopes under the fixture policy.

**Faulty event IDs:**

- Required missing: E003, E012, E019, E027.
- Amount ≤0: E005, E014, E022, E030.
- Invalid currency: E007, E015, E026.
- Ledger mismatch: E005, E010, E014, E022, E029, E030.
- Orphan customer FK: E011, E021, E028.
- Duplicate order keys: E001/E002, E013/E014, E025/E026.
- Late receipt: E004, E018, E031.

**Bounded triage:** K=2 per scope picks W1/A (E005, E001), W1/B (E014, E010), W2/A (E022, E018), W2/B (E030, E029). **8 sample events account for 13 finding links**, while the full external sink must still persist all **29 findings**. Severity-ranked samples are non-random and cannot estimate prevalence.

**Memory rules:** counter maps consume O(G) state in group keys, whereas uniqueness prepasses consume O(K) keyed state and the demo manifest verifier holds O(N) IDs to illustrate exact reconciliation. At scale, externalize manifests/indexes, use external sorting/state stores or key-partitioning with spill; calling `System.gc()` never fixes unbounded O(G)/O(K) retention. Never evict windows before finality/replay contracts allow, and never parallel-merge partitions that split overlapping business identities.

**Correctness rules:** missing sources/references or skipped rules yield `UNKNOWN`/`NOT_EVALUATED`/`HOLD_EVIDENCE` per applicability; any P0 hard failure triggers `BLOCK_PUBLISH`; neither clean samples nor high pass percentages ever substitute for source manifests, exact rule coverage, or source truth.

## Key Takeaways

**Grouped metric aggregation in Java demands strict adherence to both denominators and memory budgets.** Use immutable group keys, raw `long` counters, `Math.addExact`, event-level flags, safe additive merges, and crisp separation among `PASS/FAIL/UNKNOWN/NOT_APPLICABLE`. **Never retain all source events via `groupingBy(toList())` when you only need counters**, yet never assume a bare `HashMap` stays bounded if group-key cardinality grows unchecked. Uniqueness, referential integrity, and source manifests require dedicated state and evidence via two-pass scans, external indexes, spilling, or durable source snapshots. Size-K bounded samples aid **triage**, never replacing full persistent findings; neither eviction nor parallelism may drop corrections or rule coverage. In **DATA_QUALITY**, optimization only matters when Java outputs remain **true to logical grain, reproducible, auditable, and protective of quality gates**.
