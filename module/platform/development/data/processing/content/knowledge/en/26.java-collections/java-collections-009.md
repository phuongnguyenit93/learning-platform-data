# Using Priority Structures to Select Top K

A payment processing system needs to display the **3 largest PAID transactions** in a period, as well as the **3 largest transactions per tenant by business date**. The source may contain millions of records, including redeliveries, contract violations, CANCELLED transactions, and amounts arriving out of order. Calling `stream().sorted(...).limit(3)` can force the program to hold and sort **the entire dataset**, even though only the top few entries are needed.

Java provides `PriorityQueue<E>` to maintain a **priority-ordered heap**. For the largest top K, we maintain a **min-heap of maximum size K ordered by desired rank**: the **worst element among the K retained candidates** sits at the head of the heap. An incoming candidate is retained only when it **beats that worst element**. Thus, across N valid records, update cost is roughly **O(N log K)** instead of sorting all N candidates in **O(N log N)**.

This topic belongs to the **Collections in Java** chapter of the **DATA_PROCESSING** module. It connects to pipelines covering **normalization, filtering, transformation, grouping, joining, and aggregation** using Java 17, Java Collections, and the Stream API, while examining **batch, streaming, and distributed processing** alongside state, time windows, backpressure, errors, and result verification.

**First point to remember:** `PriorityQueue` is not a rank-sorted result list. It is a structure optimized for **extracting the highest-priority element per the heap's comparator**. For the largest top K, we deliberately place the **worst candidate inside top K at `peek()`** so it can be evicted quickly.

## 1. What Is the Top K Problem?

Given N candidates, a total ranking rule, and an integer `K ≥ 1`, the goal is to select up to K **best** candidates, without duplicate logical identities, ordered best-first.

```text
Input (amount VND): 100, 250, 320, 180, 600, 500, 75
K = 3
Desired top 3: 600, 500, 320
```

Distinctions to keep clear:

- **Top K records:** select the K highest-scoring events/transactions, e.g., by amount.
- **Top K groups:** first `groupBy(customer)` and sum revenue for **each group**, then pick the K highest-total groups.
- **Top K within each group:** keep the K largest events per tenant/day, requiring a separate heap per `GroupKey`.
- **Top K with ties:** requirements must state whether to take **exactly K records** or **all records tied at the Kth boundary**. Those are two different problems.
- **Current top K:** in streaming with revisions/retractions, top K can change when an event is cancelled or amended.

### 1.1. Example: Top K Transactions Differs from Top K Group Totals

```text
Tenant A: 100, 100, 100 -> total 300
Tenant B: 280           -> total 280
Tenant C: 150, 140      -> total 290
```

Top 2 **transactions**: `B/280` and `C/150`. Top 2 **tenants by total**: `A/300` and `C/290`. A heap of individual transactions cannot return top tenants by sum; you must **aggregate at the right unit** before ranking.

### 1.2. Locking Down the Top K Contract

A clear contract:

```text
eligible = status == PAID
logicalId = (tenantId, eventId)
score = amountVnd (non-negative integer)
groupKey = (businessDay, tenantId)
K = 3

Ranking:
  1. amountVnd descending
  2. tenantId ascending on equal amount
  3. eventId ascending on equal amount and tenant

Result:
  at most K candidates ordered by the ranking above
```

**Never let tie-breaking depend on thread execution order, `HashMap` iteration order, or batch position**, if outputs must reconcile across runs. Any change to `K` or the comparator changes **result semantics** and must be versioned upon publication.

## 2. How Does PriorityQueue Work in Java 17?

`PriorityQueue<E>` in `java.util` uses a **binary heap** ordered by natural ordering or a `Comparator`. Under that comparator, `peek()` returns the **least element**, and `poll()` removes and returns the least element.

| Operation | Effect | Typical Complexity in `PriorityQueue` |
| --- | --- | --- |
| `offer(e)` | Inserts element into heap | O(log M) where M is heap size |
| `peek()` | Inspects head without removing | O(1) |
| `poll()` | Removes and returns head | O(log M) |
| `size()` | Current heap size | O(1) |
| `contains(o)` | Finds an arbitrary element | O(M) |
| `remove(o)` | Removes an arbitrary element by equality | O(M) to locate, not O(log M) in general |
| `iterator()` / `stream()` | Traverses all elements | **Not guaranteed to follow ranking order** |
| `toArray()` | Copies elements | O(M), order is not ranking order |

`PriorityQueue`:

- **Does not automatically cap capacity at K**: `new PriorityQueue<>(3)` sets **initial capacity**, not a hard bound. Application logic must actively enforce `size() ≤ K`.
- **Disallows null**: inserting `null` is invalid.
- **Is not thread-safe**: concurrent writes from multiple threads require synchronization or per-owner state.
- **Is not stable when comparator returns 0**: ordering among tied candidates is unguaranteed.
- Fits **maintaining the worst element in top K**; poorly suited to repeatedly updating/deleting arbitrary older events without auxiliary indexing.

### 2.1. Min-Heap Producing the Largest Top K

We give the heap the `WORST_FIRST` comparator:

```text
Heap holding the 3 best numbers seen so far:
  {250, 320, 600}

peek() = 250  (worst candidate among the 3)

500 arrives:
  500 > 250 -> poll(250), offer(500)
  heap holds {320, 500, 600}
  peek() = 320

75 arrives:
  75 <= 320 -> skip incoming candidate
```

The heap does not need to keep `{320,500,600}` fully sorted after each step. When emitting output, sort **only those K elements** using the `BEST_FIRST` comparator.

### 2.2. Why Not Use a Max-Heap?

If you build a max-heap with the largest amount at the head, `peek()` returns the **best candidate**, whereas you need to evict the **worst candidate** when a better one arrives. To decide whether an incoming item enters top K, you need the **lowest qualifying rank threshold among the retained K**, so the useful structure is a **quality min-heap**, i.e., worst-first.

Max-heaps remain useful for a different problem: repeatedly extracting the largest item from an already-materialized collection of all candidates. Yet for top K over a long stream under tight RAM, retaining all N elements in a max-heap saves no memory compared to a bounded min-heap.

### 2.3. Decision Rules Must Resolve Ties Explicitly

Define `BEST_FIRST` sorting **better candidates earlier**:

```java
Comparator<Candidate> BEST_FIRST =
    Comparator.comparing(Candidate::amountVnd, Comparator.reverseOrder())
        .thenComparing(c -> c.key().tenantId())
        .thenComparing(c -> c.key().eventId());

Comparator<Candidate> WORST_FIRST = BEST_FIRST.reversed();
```

Under this comparator:

- Higher amount is **better**.
- On equal amount, lexicographically earlier tenant ID is **better**.
- On equal tenant and amount, earlier event ID is **better**.
- When logical keys are unique, two distinct candidates can never tie indistinguishably.

When the heap uses `WORST_FIRST`, the worst candidate sits at `peek()`. If `BEST_FIRST.compare(incoming, heap.peek()) < 0`, incoming **beats the current threshold** and must replace it.

## 3. Bounded-K Heap Algorithm

### 3.1. Pseudocode

```text
topK(stream, K):
    require K >= 1
    heap = PriorityQueue(WORST_FIRST)

    for candidate in stream:
        if heap.size < K:
            heap.offer(candidate)
        else if BEST_FIRST.compare(candidate, heap.peek) < 0:
            heap.poll()
            heap.offer(candidate)
        else:
            skip candidate

    return sort(heap.elements, BEST_FIRST)
```

**Checks required before the loop:** eligibility, duplicate business keys, join/reference validity, and exact monetary contracts. Feeding duplicates or REJECTED rows into the heap before filtering corrupts both top K and candidate counts.

### 3.2. Correctness Invariants

After processing i valid, unique candidates:

1. `heap.size() ≤ K`.
2. Every element in the heap comes from the i seen candidates.
3. The heap holds the exact `min(i,K)` **best** candidates by total ranking order.
4. When the heap is full, `heap.peek()` is the **worst candidate** in the top K of the processed prefix.

Inductive proof:

- While the heap is below capacity, adding the new candidate retains all seen candidates.
- Once full, if incoming **does not beat the threshold**, it cannot belong to the new prefix's top K.
- If incoming **beats the threshold**, replacing the worst element with incoming preserves the exact K best candidates.

The comparator must stay **stable and consistent throughout**, and events must never mutate rank-affecting fields while sitting in the heap. Modifying an object's amount after `offer` does not re-heapify it.

### 3.3. Complexity

For `N` post-filter candidates and `K ≤ N`:

| Approach | Time | Extra Selection Memory | When to Use |
| --- | --- | --- | --- |
| `sorted(BEST_FIRST).limit(K)` on finite set | O(N log N) overall | May require O(N) for sorting | Small N, data already in RAM |
| Full `PriorityQueue` of N items, then poll K times | O(N log N) sequential inserts | O(N) | Need subsequent ranked items beyond K |
| Bounded heap retaining K elements | **O(N log K + K log K)** | **O(K)** | Large N, small K |
| Top K per group across G group keys | O(N log K + sum of heap sorts) | **O(GK)** for heaps | Controlled group cardinality |
| Quickselect/selection on mutable array | Average O(N), implementation-dependent | Requires retaining data | Random-access batch, not unbounded streams |
| Distributed local top K + merge | Per worker O(nᵢ log K), merge ≤WK | O(K)/worker + merge | Score and comparator have global meaning |

**O(K) is only the selection structure's memory**, not the whole pipeline's: dedup maps, audits, pending joins, group state, Kafka buffers, or sources can still grow large. Calling `PriorityQueue.remove(object)` to amend an old entry also lacks any O(log K) guarantee.

### 3.4. Pitfalls for K=0, K>N, and Very Large K

- If a protocol treats `K=0` as empty output, **specify it explicitly**. In the sample code, `K≤0` is rejected as **invalid configuration** to prevent invalid heap capacities or inconsistent logic.
- If `K>N`, return all N valid candidates without padding placeholders.
- If `K=1`, the heap holds a single item, yet comparator logic must still resolve ties.
- When K approaches N, a heap may save little over a full sort; benchmark or pick another algorithm.
- Huge K can OOM. Enforce a business-configured `maxK` and byte budget rather than blindly trusting client query parameters.

## 4. Top K and Stream API: Strengths and Limits

### 4.1. Readable Baseline on Finite Data

```java
List<Candidate> top = finiteCandidates.stream()
    .sorted(BEST_FIRST)
    .limit(3)
    .toList();
```

Strength: very clear, ideal as a **baseline test** on finite, small datasets. Weakness: on unordered streams, `sorted` is a **stateful operation** that can buffer huge amounts of data. Writing `limit(3)` after `sorted` does not prove only 3 elements sit in RAM.

### 4.2. Maintaining Top K with PriorityQueue

```java
PriorityQueue<Candidate> heap =
    new PriorityQueue<>(3, WORST_FIRST);

for (Candidate candidate : finiteCandidates) {
    if (heap.size() < 3) {
        heap.offer(candidate);
    } else if (BEST_FIRST.compare(
            candidate, heap.peek()) < 0) {
        heap.poll();
        heap.offer(candidate);
    }
}

List<Candidate> top = heap.stream()
    .sorted(BEST_FIRST).toList();
```

Only the final sort runs on **at most 3 elements**. `heap.stream()` has no ranking order; never replace it with `heap.stream().limit(3)` assuming sorted results.

### 4.3. Never Write from `parallelStream()` into a Shared Heap

Concurrency bug:

```java
// UNSAFE: PriorityQueue is not thread-safe.
finiteCandidates.parallelStream().forEach(candidate ->
    heap.offer(candidate)
);
```

Even with `PriorityBlockingQueue`, swapping the queue type without guarding `size ≤ K` **atomically** lets multiple workers check size together and all offer, exceeding K. Multiple `peek/poll/offer` steps must be coordinated to preserve the invariant; it is simpler and far more testable to compute **per-task local top K**, then merge candidate lists.

### 4.4. PriorityQueue Is Not a Sorted Tree

`TreeSet` maintains elements in comparator order and supports first/last access, yet differs from `PriorityQueue`:

- `TreeSet` drops duplicate elements whenever the comparator considers them equal; risking **lost records** if comparing only amount without tie-breakers.
- `PriorityQueue` allows multiple candidates of equal rank; that **does not** replace business deduplication.
- `TreeMap` helps emit groups in key order, not necessarily to find top K.
- `ArrayList` with a full sort remains simpler when N is small or **full ranking** is needed.

Choose the collection by **access goal**: bounded top-K heap, sorted output list, keyed dedup map, or group-aggregate map; never force one collection to do everything.

## 5. Designing Tie-Breakers and Score Comparisons

### 5.1. Never Use Subtraction to Compare Large Scores

Wrong:

```java
Comparator<MyRecord> byMoney =
    (a, b) -> (int) (b.amountLong() - a.amountLong());
```

Subtraction can **overflow** integer types; casting `long` to `int` also corrupts ordering. Use `Long.compare(b.amountLong(), a.amountLong())` or `BigDecimal.compareTo` for monetary data.

### 5.2. `BigDecimal` and Score Equality

`BigDecimal.compareTo` compares **numeric value**: `2.0` and `2.00` rank equally. `BigDecimal.equals` checks scale as well. Standardize consistently:

- This lesson uses VND **non-negative integer strings**, so amounts have no differing scales.
- For decimal currencies, normalize precision/scale/rounding early and use `compareTo` for ranking.
- For payload dedup after normalization, never treat differing raw text formatting as evidence of two distinct logical events.
- Never use `double` for summing money or checking equality; use `BigDecimal` or integer minor units per contract.

### 5.3. When Requirements Ask to “Keep All Ties at Rank K”

Example: K=2, scores: 900, 700, 700, 700. **Exactly 2 rows** requires tie-breaking to return 900 and one 700. **With all ties** must return **4 rows**, exceeding K.

A K-bounded heap directly solves only **at most K with tie-breaking**. `WITH TIES` requires storing extra candidates matching the threshold or running two passes (find threshold score, then filter), which can take O(N) memory when **every record ties**. That is a contract and memory-budget change, not a `PriorityQueue` flaw.

## 6. Sample Dataset: Global Top 3 and Per-Day/Tenant Top 3

We fix **18 delivery attempts** across two tenants, including `PAID`, `CANCELLED`, duplicates, conflicts, and invalid inputs. Each delivery carries its own `sourceRef`; business key is `(tenantId,eventId)`. Matching business key and normalized payload is a **DUPLICATE**; matching key with differing payload is **REJECTED/CONFLICT**. Only valid, unique `PAID` events enter heaps.

Definitions:

```text
K = 3
businessZone = Asia/Ho_Chi_Minh
groupKey = (businessDay, tenantId)
rank = amount descending, tenant ascending, eventId ascending
eventTime parsed to Instant before duplicate check
```

| SourceRef | Business key | Status | Amount VND | Business Day | Meaning |
| --- | --- | --- | ---: | --- | --- |
| source#1 | T1/E1 | PAID | 100 | 29/11 | Valid |
| source#2 | T1/E2 | PAID | 250 | 29/11 | Valid |
| source#3 | T1/E3 | PAID | 250 | 29/11 | Tied with E2 |
| source#4 | T1/E4 | PAID | 320 | 29/11 | Valid |
| source#5 | T1/E5 | PAID | 180 | 29/11 | Valid |
| source#6 | T2/E6 | PAID | 600 | 29/11 | Valid |
| source#7 | T2/E7 | PAID | 250 | 29/11 | Valid |
| source#8 | T2/E8 | PAID | 500 | 29/11 | Valid |
| source#9 | T2/E9 | PAID | 500 | 29/11 | Tied with E8 |
| source#10 | T1/E10 | PAID | 900 | **28/11** | Globally largest |
| source#11 | T1/E11 | PAID | 700 | **28/11** | Valid |
| source#12 | T2/E12 | PAID | 800 | **28/11** | Valid |
| source#13 | T1/E13 | CANCELLED | 990 | 29/11 | Valid yet EXCLUDED |
| source#14 | T1/E2 | ` paid ` | 250 | 29/11 | DUPLICATE from other source, same Instant |
| source#15 | T2/E7 | PAID | 251 | 29/11 | CONFLICT: same key, different amount |
| source#16 | T1/E14 | PAID | -5 | 29/11 | REJECTED/INVALID_AMOUNT |
| source#17 | T2/E15 | PAID | 50 | Bad timestamp | REJECTED/INVALID_EVENT_TIME |
| source#18 | T1/E16 | PAID | 200 | 29/11 | Valid |

Summary counts:

```text
sourceDeliveries = 18
acceptedUnique = 14
includedPaid = 13
excludedCancelled = 1
duplicate = 1
rejected = 3

18 = 14 + 1 + 3
14 = 13 + 1
```

**Global Top 3:** `T1/E10:900`, `T2/E12:800`, `T1/E11:700`. A `CANCELLED 990` with a larger amount **never enters top K** because it is excluded from the PAID metric. Duplicate E2 does not occupy two slots.

### 6.1. Group Totals and Per-Group Top 3

| GroupKey | Unique PAID Count | Total PAID (VND) | Top 3 in Group |
| --- | ---: | ---: | --- |
| 2026-11-28 / T1 | 2 | 1,600 | E10:900, E11:700 |
| 2026-11-28 / T2 | 1 | 800 | E12:800 |
| 2026-11-29 / T1 | 6 | 1,300 | E4:320, E2:250, E3:250 |
| 2026-11-29 / T2 | 4 | 1,850 | E6:600, E8:500, E9:500 |
| **All Groups Total** | **13** | **5,550** | 9 items held across four group heaps |

The total elements across the top-3 lists is **2+1+3+3=9**, not 13: some groups have fewer than K events, while others exceed K and evict lower-ranked entries. The **5,550 VND** total sums **all valid PAID events**, **not** merely the top K elements.

### 6.2. Why Accurate Business Dates Matter

E10's raw timestamp is `2026-11-28T23:59:00+07:00`, belonging to **28/11** in Vietnam. Converted to UTC it reads `2026-11-28T16:59:00Z`, which is the **same Instant**; group keys must derive from `instant.atZone(Asia/Ho_Chi_Minh).toLocalDate()` rather than slicing the raw string's date.

Using `LocalDate.now()` when a consumer drains backlog pushes a late 28th transaction into the 29th. A heap can happily compute an accurate “top K” inside **the wrong group**; time normalization is therefore a prerequisite for grouped top K.

## 7. Java 17: Bounded PriorityQueue Reconciled Against Stream API

`BoundedTopKDemo` performs:

1. Normalizing `status`, `amountVnd`, and `eventTime`, isolating invalid inputs before heaps.
2. Deduplicating by `EventKey`, distinguishing identical duplicates from conflicts.
3. Maintaining **one global heap of size ≤K** and **one heap per GroupKey**.
4. Maintaining **count/sum across all valid PAID events** separately from top K for complete reporting.
5. Emitting top K ordered by `BEST_FIRST`, never relying on heap iteration order.
6. Computing a **full-sort baseline over the finite List** purely to verify heap correctness, alongside golden assertions for counts/sums and tie ordering.

### 7.1. Standalone Source Code

Save as `BoundedTopKDemo.java` for Java 17 practice:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.stream.Collectors;

public class BoundedTopKDemo {
    static final int K = 3;
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record EventKey(String tenantId, String eventId) {}
    record Raw(
        int sequence, String tenantId, String eventId,
        String status, String amountVnd, String eventTime
    ) {
        String sourceRef() {
            return "source#" + sequence;
        }
    }
    record Event(
        EventKey key, String status, BigDecimal amountVnd,
        Instant eventTime
    ) {}

    record GroupKey(LocalDate day, String tenantId)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            return byDay != 0
                ? byDay : tenantId.compareTo(other.tenantId);
        }
    }
    record Candidate(
        EventKey key, GroupKey group, BigDecimal amountVnd
    ) {}
    record Decision(
        String sourceRef, String category, String reason
    ) {}
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    // Rank 1: higher amount is better.
    // Rank 2,3: tenant, eventId ascending to break ties.
    static final Comparator<Candidate> BEST_FIRST =
        Comparator.<Candidate, BigDecimal>comparing(
                Candidate::amountVnd, Comparator.reverseOrder())
            .thenComparing(c -> c.key().tenantId())
            .thenComparing(c -> c.key().eventId());

    // Heap root is always the worst candidate inside top K.
    static final Comparator<Candidate> WORST_FIRST =
        BEST_FIRST.reversed();

    static final class DataProblem extends RuntimeException {
        DataProblem(String code) { super(code); }
    }
    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new DataProblem(code);
        }
        return value.trim();
    }

    static Event normalize(Raw raw) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String eventId = required(
            raw.eventId(), "MISSING_EVENT_ID");
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("PAID", "CANCELLED").contains(status)) {
            throw new DataProblem("INVALID_STATUS");
        }

        String text = required(
            raw.amountVnd(), "MISSING_AMOUNT");
        if (!text.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(text);

        Instant eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }
        return new Event(
            new EventKey(tenant, eventId),
            status, amount, eventTime);
    }

    static GroupKey groupOf(Event event) {
        LocalDate day = event.eventTime()
            .atZone(BUSINESS_ZONE).toLocalDate();
        return new GroupKey(day, event.key().tenantId());
    }

    // Better priority comes earlier in BEST_FIRST,
    // while worst element sits at peek() of WORST_FIRST.
    static void admitTopK(
            PriorityQueue<Candidate> heap,
            Candidate incoming, int k) {
        if (k <= 0) {
            throw new IllegalArgumentException(
                "K_MUST_BE_POSITIVE");
        }
        if (heap.size() < k) {
            heap.offer(incoming);
        } else if (BEST_FIRST.compare(
                incoming, heap.peek()) < 0) {
            heap.poll();
            heap.offer(incoming);
        }
    }

    static List<Candidate> ranked(
            PriorityQueue<Candidate> heap) {
        // Heap stream/iterator does not follow rank order.
        return heap.stream().sorted(BEST_FIRST).toList();
    }

    static String labels(List<Candidate> sorted) {
        return sorted.stream()
            .map(c -> c.key().tenantId() + "/"
                + c.key().eventId() + ":"
                + c.amountVnd().toPlainString())
            .collect(Collectors.joining(","));
    }

    static final class Processor {
        final int k;
        final Map<EventKey, Event> seen = new HashMap<>();
        final Map<GroupKey, Stats> allGroupStats =
            new TreeMap<>();
        final Map<GroupKey, PriorityQueue<Candidate>>
            topPerGroup = new TreeMap<>();
        final PriorityQueue<Candidate> topGlobal;
        final List<Decision> audit = new ArrayList<>();

        // Used only for full-sort verification on finite sample.
        // Do not retain this list in production top-K pipelines.
        final List<Candidate> baselineCandidates =
            new ArrayList<>();

        long acceptedUnique;
        long includedPaid;
        long excludedCancelled;
        long duplicate;
        long rejected;

        Processor(int k) {
            if (k <= 0) {
                throw new IllegalArgumentException(
                    "K_MUST_BE_POSITIVE");
            }
            this.k = k;
            this.topGlobal =
                new PriorityQueue<>(k, WORST_FIRST);
        }

        void consume(Raw raw) {
            Event event;
            try {
                event = normalize(raw);
            } catch (DataProblem problem) {
                rejected++;
                audit.add(new Decision(
                    raw.sourceRef(), "REJECTED",
                    problem.getMessage()));
                return;
            }

            Event previous =
                seen.putIfAbsent(event.key(), event);
            if (previous != null) {
                if (previous.equals(event)) {
                    duplicate++;
                    audit.add(new Decision(
                        raw.sourceRef(), "DUPLICATE",
                        "SAME_CANONICAL_EVENT"));
                } else {
                    rejected++;
                    audit.add(new Decision(
                        raw.sourceRef(), "REJECTED",
                        "CONFLICTING_EVENT_ID"));
                }
                return;
            }

            acceptedUnique++;
            if (event.status().equals("CANCELLED")) {
                excludedCancelled++;
                audit.add(new Decision(
                    raw.sourceRef(), "EXCLUDED",
                    "CANCELLED_NOT_IN_PAID_METRIC"));
                return;
            }

            includedPaid++;
            GroupKey group = groupOf(event);
            Candidate candidate =
                new Candidate(event.key(), group, event.amountVnd());

            // Two separate objectives:
            // group stats keep totals of ALL valid PAID events;
            // heaps keep at most the K strongest candidates.
            allGroupStats.merge(
                group, new Stats(1, event.amountVnd()),
                Stats::plus);
            admitTopK(topGlobal, candidate, k);
            PriorityQueue<Candidate> groupHeap =
                topPerGroup.computeIfAbsent(
                    group, ignored ->
                        new PriorityQueue<>(k, WORST_FIRST));
            admitTopK(groupHeap, candidate, k);

            // Used only in correctness test over the 18 inputs.
            baselineCandidates.add(candidate);
            audit.add(new Decision(
                raw.sourceRef(), "INCLUDED",
                "VALID_UNIQUE_PAID"));
        }

        long groupCount() {
            return allGroupStats.values().stream()
                .mapToLong(Stats::count).sum();
        }
        BigDecimal groupSum() {
            return allGroupStats.values().stream()
                .map(Stats::sum)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
        long decisions(String category) {
            return audit.stream()
                .filter(a -> a.category().equals(category))
                .count();
        }
    }

    // Golden baseline using full finite list for testing.
    // Production needs only bounded heaps; this reference is O(N).
    static void verifyAgainstFullSort(Processor processor) {
        List<Candidate> expectedGlobal =
            processor.baselineCandidates.stream()
                .sorted(BEST_FIRST)
                .limit(processor.k)
                .toList();
        List<Candidate> actualGlobal =
            ranked(processor.topGlobal);
        if (!actualGlobal.equals(expectedGlobal)) {
            throw new IllegalStateException(
                "GLOBAL_TOP_K_MISMATCH");
        }

        Map<GroupKey, List<Candidate>> fullByGroup =
            processor.baselineCandidates.stream()
                .collect(Collectors.groupingBy(
                    Candidate::group));

        if (!fullByGroup.keySet().equals(
                processor.topPerGroup.keySet())) {
            throw new IllegalStateException(
                "GROUP_KEY_MISMATCH");
        }
        for (Map.Entry<GroupKey, List<Candidate>> entry
                : fullByGroup.entrySet()) {
            List<Candidate> expected =
                entry.getValue().stream()
                    .sorted(BEST_FIRST)
                    .limit(processor.k)
                    .toList();
            List<Candidate> actual = ranked(
                processor.topPerGroup.get(entry.getKey()));
            if (!actual.equals(expected)) {
                throw new IllegalStateException(
                    "GROUP_TOP_K_MISMATCH:"
                        + entry.getKey());
            }
        }
    }

    static void checkGroup(
            Processor processor, String day, String tenant,
            long count, String sum, String expectedTopLabels) {
        GroupKey key = new GroupKey(
            LocalDate.parse(day), tenant);
        Stats actual = processor.allGroupStats.get(key);
        PriorityQueue<Candidate> heap =
            processor.topPerGroup.get(key);
        if (actual == null || heap == null
                || actual.count() != count
                || actual.sum().compareTo(
                    new BigDecimal(sum)) != 0
                || !labels(ranked(heap))
                    .equals(expectedTopLabels)
                || heap.size() > processor.k) {
            throw new IllegalStateException(
                "GROUP_GOLDEN_MISMATCH:" + key);
        }
    }

    static Raw raw(
            int seq, String tenant, String eventId,
            String status, String amount, String time) {
        return new Raw(
            seq, tenant, eventId, status, amount, time);
    }

    static List<Raw> source() {
        return List.of(
            raw(1, "T1", "E1", "PAID", "100",
                "2026-11-29T00:01:00+07:00"),
            raw(2, "T1", "E2", "PAID", "250",
                "2026-11-29T00:02:00+07:00"),
            raw(3, "T1", "E3", "PAID", "250",
                "2026-11-29T00:03:00+07:00"),
            raw(4, "T1", "E4", "PAID", "320",
                "2026-11-29T00:04:00+07:00"),
            raw(5, "T1", "E5", "PAID", "180",
                "2026-11-29T00:05:00+07:00"),
            raw(6, "T2", "E6", "PAID", "600",
                "2026-11-29T00:06:00+07:00"),
            raw(7, "T2", "E7", "PAID", "250",
                "2026-11-29T00:07:00+07:00"),
            raw(8, "T2", "E8", "PAID", "500",
                "2026-11-29T00:08:00+07:00"),
            raw(9, "T2", "E9", "PAID", "500",
                "2026-11-29T00:09:00+07:00"),
            raw(10, "T1", "E10", "PAID", "900",
                "2026-11-28T23:59:00+07:00"),
            raw(11, "T1", "E11", "PAID", "700",
                "2026-11-28T23:58:00+07:00"),
            raw(12, "T2", "E12", "PAID", "800",
                "2026-11-28T23:57:00+07:00"),
            raw(13, "T1", "E13", "CANCELLED", "990",
                "2026-11-29T00:13:00+07:00"),
            // Duplicate E2: same Instant and payload after normalize.
            raw(14, "T1", "E2", " paid ", "250",
                "2026-11-28T17:02:00Z"),
            // Same EventKey E7, amount differs from 250 -> CONFLICT.
            raw(15, "T2", "E7", "PAID", "251",
                "2026-11-29T00:07:00+07:00"),
            raw(16, "T1", "E14", "PAID", "-5",
                "2026-11-29T00:16:00+07:00"),
            raw(17, "T2", "E15", "PAID", "50",
                "2026-13-99"),
            raw(18, "T1", "E16", "PAID", "200",
                "2026-11-29T00:18:00+07:00")
        );
    }

    static void checkGolden(Processor processor, int sourceSize) {
        if (sourceSize != 18
                || processor.audit.size() != sourceSize
                || processor.acceptedUnique != 14
                || processor.includedPaid != 13
                || processor.excludedCancelled != 1
                || processor.duplicate != 1
                || processor.rejected != 3
                || processor.acceptedUnique
                    + processor.duplicate
                    + processor.rejected != sourceSize
                || processor.includedPaid
                    + processor.excludedCancelled
                    != processor.acceptedUnique
                || processor.decisions("INCLUDED") != 13
                || processor.decisions("EXCLUDED") != 1
                || processor.decisions("DUPLICATE") != 1
                || processor.decisions("REJECTED") != 3
                || processor.allGroupStats.size() != 4
                || processor.groupCount() != 13
                || processor.groupSum().compareTo(
                    new BigDecimal("5550")) != 0
                || processor.topGlobal.size() != 3
                || !labels(ranked(processor.topGlobal))
                    .equals("T1/E10:900,T2/E12:800,T1/E11:700")) {
            throw new IllegalStateException(
                "DEMO_GOLDEN_INVARIANT_FAILED");
        }
        checkGroup(processor, "2026-11-28", "T1",
            2, "1600", "T1/E10:900,T1/E11:700");
        checkGroup(processor, "2026-11-28", "T2",
            1, "800", "T2/E12:800");
        checkGroup(processor, "2026-11-29", "T1",
            6, "1300", "T1/E4:320,T1/E2:250,T1/E3:250");
        checkGroup(processor, "2026-11-29", "T2",
            4, "1850", "T2/E6:600,T2/E8:500,T2/E9:500");
        verifyAgainstFullSort(processor);
    }

    static void checkEdgeCases(List<Raw> source) {
        Processor one = new Processor(1);
        source.forEach(one::consume);
        if (!labels(ranked(one.topGlobal))
                .equals("T1/E10:900")) {
            throw new IllegalStateException(
                "TOP_ONE_MISMATCH");
        }
        verifyAgainstFullSort(one);

        Processor large = new Processor(50);
        source.forEach(large::consume);
        if (large.topGlobal.size() != 13) {
            throw new IllegalStateException(
                "K_GREATER_THAN_N_MISMATCH");
        }
        verifyAgainstFullSort(large);

        try {
            new Processor(0);
            throw new IllegalStateException(
                "K_ZERO_MUST_BE_REJECTED");
        } catch (IllegalArgumentException expected) {
            if (!expected.getMessage().equals(
                    "K_MUST_BE_POSITIVE")) {
                throw expected;
            }
        }
    }

    public static void main(String[] args) {
        List<Raw> input = source();
        Processor processor = new Processor(K);
        input.forEach(processor::consume);

        checkGolden(processor, input.size());
        checkEdgeCases(input);

        System.out.printf(
            "source=%d acceptedUnique=%d includedPaid=%d"
            + " excludedCancelled=%d duplicate=%d rejected=%d"
            + " groups=%d totalVnd=%s%n",
            input.size(),
            processor.acceptedUnique,
            processor.includedPaid,
            processor.excludedCancelled,
            processor.duplicate,
            processor.rejected,
            processor.allGroupStats.size(),
            processor.groupSum().toPlainString());
        System.out.printf(
            "globalTop%d=[%s]%n",
            K, labels(ranked(processor.topGlobal)));
        processor.allGroupStats.forEach((group, stats) ->
            System.out.printf(
                "%s | %s | count=%d sum=%s top=[%s]%n",
                group.day(), group.tenantId(),
                stats.count(), stats.sum().toPlainString(),
                labels(ranked(processor.topPerGroup.get(group)))));
        System.out.println("K_EDGE_CASES=PASS");
        System.out.println("FULL_SORT_RECONCILIATION=PASS");
    }
}
```

### 7.2. Compiling and Expected Output

On a machine with Java 17:

```text
javac BoundedTopKDemo.java
java BoundedTopKDemo
```

```text
source=18 acceptedUnique=14 includedPaid=13 excludedCancelled=1 duplicate=1 rejected=3 groups=4 totalVnd=5550
globalTop3=[T1/E10:900,T2/E12:800,T1/E11:700]
2026-11-28 | T1 | count=2 sum=1600 top=[T1/E10:900,T1/E11:700]
2026-11-28 | T2 | count=1 sum=800 top=[T2/E12:800]
2026-11-29 | T1 | count=6 sum=1300 top=[T1/E4:320,T1/E2:250,T1/E3:250]
2026-11-29 | T2 | count=4 sum=1850 top=[T2/E6:600,T2/E8:500,T2/E9:500]
K_EDGE_CASES=PASS
FULL_SORT_RECONCILIATION=PASS
```

### 7.3. Detailed Notes on Select Events

- `source#2` and `source#3` share amount **250** with different eventIds. `E2` precedes `E3` due to the ascending tie-breaker, **not** because it arrived earlier in the source.
- `source#8` and `source#9` share amount **500**; `E8` precedes `E9` in T2's top list for the 29th.
- `source#13` is `CANCELLED 990`, higher than even the PAID 900 event, yet is **EXCLUDED** before heaps; it can never appear in the PAID revenue list.
- `source#14` is duplicate **T1/E2** with a different UTC timestamp syntax yet the **same Instant** and amount; dropped before entering any heap.
- `source#15` also repeats EventKey `T2/E7` with amount **251** instead of 250; this is a **conflict**, not a valid update when the contract has no revisions.
- `source#16` has negative amount and `source#17` has an invalid timestamp; both are **REJECTED** without becoming top-K candidates.
- `source#10` belongs to 28/11 even though it arrives after many 29/11 entries. **Event time** determines grouping, not processing position.
- `source#18` amount 200 still contributes to **T1's 29/11 total revenue (1,300)**, yet misses **top 3** for that group because E4, E2, and E3 outrank it.

### 7.4. What Do the Checks Guarantee?

The program checks:

```text
source = acceptedUnique + duplicate + rejected
18     = 14 + 1 + 3

acceptedUnique = includedPaid + excludedCancelled
14             = 13 + 1

sum(group.count) = includedPaid = 13
sum(group.sum)   = 5,550 VND

globalTopHeap == fullSortedCandidates.take(3)
for every GroupKey:
    ranked(groupHeap) == fullSortedGroup.take(3)
```

The full sort uses **the same normalized input** and same comparator, so it catches **heap/merge logic bugs**; yet both paths could agree on a bug if **normalization rules or group definitions** are wrong. Therefore the lesson adds **golden counts/sums and expected top lists** per group, while also testing edge cases `K=1`, `K>N`, and `K=0`.

### 7.5. Intentional Code Limitations

1. **Single-threaded only.** `PriorityQueue`, `HashMap`, and `ArrayList` must not be shared for concurrent writes across workers.
2. `source()` and `baselineCandidates` keep the whole sample dataset in RAM. Heap selection takes **O(K)** global memory and **O(GK)** for group heaps, yet the full demo **is not end-to-end memory-bounded streaming**.
3. `seen` is a dedup map growing with event IDs; production needs a state backend/TTL/checkpoint matching replay windows, never evicting prematurely while duplicates can still arrive.
4. `audit` is an in-RAM `ArrayList`; production requires durable audit/quarantine and replayable sources before advancing offsets.
5. No dimension joins, revisions/corrections, window triggers, brokers, sink transactions, or checkpoints. Those are covered later and require explicit contracts alongside top K.
6. No payload/byte-size limits; capacity K bounds only **candidate count in the heap**, not string lengths or attached object sizes.
7. Input records assume valid `tenantId` and `eventId` after normalization. If an upstream stage routes by raw ID before validation, malformed routing keys must be handled independently.
8. `seen.putIfAbsent` runs prior to any durable sink write because the example computes purely in RAM with no crash simulated between steps. In production, **marking an event processed and committing its effect** require transactions/checkpoints or suitable replay/idempotency protocols; crashing after recording dedup yet before writing results causes replays to be misclassified as DUPLICATE and lose effects.

## 8. Top K Per Group: One Heap per GroupKey

With `groupKey=(businessDay,tenantId)`, instead of a single heap, store:

```text
Map<GroupKey, PriorityQueue<Candidate>> topPerGroup
```

Each valid record routes to its group's heap:

```java
PriorityQueue<Candidate> groupHeap =
    topPerGroup.computeIfAbsent(
        candidate.group(),
        ignored -> new PriorityQueue<>(K, WORST_FIRST));

admitTopK(groupHeap, candidate, K);
```

A `T1` event can never take a slot in `T2`'s top K. If many tenants share a day, group heap count grows with active tenants.

### 8.1. Estimating Memory for Per-Group Top K

Suppose:

```text
G = 20,000 active GroupKeys
K = 5
retainedCandidates <= G × K = 100,000

estimated 160 bytes/candidate:
payload roughly ~16 MB (decimal units)
```

**16 MB estimates candidate payloads only**, excluding object headers, individual `PriorityQueue`s, `GroupKey`s, `HashMap/TreeMap` nodes, references, Strings, `BigDecimal`, GC overhead, and checkpoints. If G climbs into millions due to high cardinality or overlapping windows, even K=5 becomes too large.

To keep it bounded:

- Measure `activeGroupKeys`, `topKHeapEntries`, and **bytes**, not just heap count.
- Set explicit retention for `GroupKey` once windows close or snapshots publish.
- Use a state store supporting checkpoints/spilling rather than keeping all group state in one JVM.
- Never evict state before late-event/replay/correction policies permit.
- When top K combines multiple sources, preserve partition keys and versions sufficient for late-arrival recomputation.

### 8.2. Top K Sum Cannot Substitute for Whole-Group Sum

In group T1 on the 29th:

```text
All PAID:
  100, 250, 250, 320, 180, 200

sum(ALL) = 1300
top3 = 320, 250, 250
sum(top3) = 820
```

**1,300** is the group's revenue; **820** sums only the top three candidates. If an API exposes `totalRevenue` by reducing only the top-K heap, that is a logic bug. Keep **`Stats(count,sum)` over all eligible inputs** separate from the selection `PriorityQueue`.

### 8.3. Top K Groups by Total: Must Aggregate First

A different problem: “Top 3 tenants by **total revenue**.” Picking top K transactions first can **drop smaller transactions** of a high-total tenant and skew tenant rankings.

Correct pipeline:

```mermaid
flowchart LR
    A["Source deliveries"] --> B["Normalize / validate / dedup"]
    B --> C["Filter PAID"]
    C --> D["Group and aggregate all eligible contributions"]
    D --> E["Create Candidate(groupKey, totalSum)"]
    E --> F["Bounded heap top K groups"]
    F --> G["Sort final K / publish"]
```

Distinguish keys and measures clearly:

| Objective | Candidate | `score` | Step Before Heap |
| --- | --- | --- | --- |
| Top K **transactions** | Logical PAID event | Event amount | Normalize, dedup, filter |
| Top K **transactions per tenant/day** | Event inside `GroupKey` | Event amount | Normalize, dedup, filter, group routing |
| Top K **tenants by revenue** | Tenant aggregate | Tenant PAID total | Aggregate all events per tenant |
| Top K **customers by count** | Customer aggregate | Customer count | Dedup + group/count |
| Top K **fastest-growing products** | Product aggregate | Two-period growth | Join two periods, define baseline and divide-by-zero |

### 8.4. Edge Cases for K When Groups Are Small or Empty

If a group has 2 events and K=3, return **2 events** without adding a “dummy candidate” of amount=0. If a group has zero eligible PAID events, it usually **does not appear in the top-K map**, unless reporting contracts require showing zero-activity groups by joining with a reference group list.

Groups containing only CANCELLED or REJECTED rows may appear in audits without having a PAID heap. Separate “zero qualifying transactions” from “pipeline dropped input” using **coverage and decision counters**.

## 9. Finite Batch: Choosing Between Full Sort and Heap

In batch mode, inputs have a clear end and may be a file or snapshot:

```text
Source snapshot S
  -> parse records in chunks
  -> validate/normalize/dedup
  -> filter eligible
  -> bounded heap top K
  -> sorted final top K
  -> verify against source counts/sums
  -> stage/publish outputVersion
```

### 9.1. When Full Sort Makes Sense

`stream().sorted(BEST_FIRST).limit(K)` fits when:

- The source already sits in RAM and N is relatively small;
- **Multiple different ranking queries** are needed, not just K;
- N is close to K or a fully ordered report is required;
- Readability outweighs performance and benchmarks still meet SLOs.

Do not over-optimize when N is only a few hundred records. The lesson is not “PriorityQueue is always faster,” but **choosing the structure to fit N, K, streaming requirements, and memory**.

### 9.2. When a Bounded Heap Fits

When scanning a billion-row file where K is only 100, sorting everything requires heavy disk spilling and network shuffling. A bounded heap retains at most 100 candidates **for final selection** and updates as lines/chunks stream past.

However:

- If **whole-source deduplication** is needed, dedup state can still be huge; rely on source logs with guaranteed identity or a dedicated state store.
- If dimension joins are required, ensure proper versioning/uniqueness and resolve pending lookups before finalizing top K.
- If top K is **per group**, group count may be huge; O(GK) is no longer as tiny as O(K).
- If the source emits corrections or revisions, a heap seeing only new events **cannot retract old contributions**.
- If K must grow dynamically after discarding candidates, shifting from K=3 to K=100 **cannot recover** candidates 4..100 from the old heap alone.

### 9.3. External Sort When Full Ordering Is Required

If the requirement is not merely top K, but:

```text
Export the list of all transactions,
sorted by amount descending then eventId.
```

Then a small K-bounded heap cannot produce the remaining tail. When N exceeds RAM, use **external merge sort**: write sorted runs to disk, merge them using a priority queue holding the head of each run, and emit in comparator order. That is a **different** use of heaps from keeping top K. Never equate:

- **Top K heap:** size K, retains the K best candidates.
- **K-way merge heap:** size equals number of sorted runs, picks the next record to merge the full dataset.

## 10. Streaming: Top K Shifts as Records Arrive, Update, or Retract

A bounded heap works smoothly on **append-only streams with immutable scores and identities**: each new candidate is evaluated, and evicted candidates never improve if ranking and eligibility stay constant.

Real streaming commonly adds:

- Duplicate event redeliveries on retry;
- Orders amending amounts or changing statuses;
- Sliding windows expiring older events;
- Late-arriving records belonging to already-emitted windows;
- Reference dimensions changing a customer's segment;
- Records invalidated after dashboard publication.

In those cases, holding **only the current K candidates** **lacks enough information to maintain exact top K after deletions or edits**.

### 10.1. Counterexample: Deleting a Candidate Currently in Top 3

A group has PAID events ordered by value:

```text
E4:320
E2:250
E3:250
E16:200
E5:180
E1:100

Heap K=3 holds: E4, E2, E3
E16:200 was dropped as outside top 3.
```

Then a correction arrives:

```text
E4 changes to CANCELLED.

New correct top 3:
  E2:250, E3:250, E16:200
```

If state holds only `E4,E2,E3` and forgot `E16`, deleting E4 from the heap **cannot know who rises into third place**. `PriorityQueue.remove(E4)` also takes O(K) in general and cannot recover dropped items.

**Append-only top-K invariants are insufficient for retractions.** Pick one of these designs:

1. Retain the **full eligible set** in a ranking-capable state store, rebuilding the heap on corrections.
2. Maintain an **ordered index** by score+business key to fetch the replacement candidate after deletion, plus a map from logical event ID to prior score.
3. Maintain two bounded tiers (winners/runner-ups) **while accepting that arbitrary deletion counts can exhaust any finite runner-up buffer**.
4. Run **full recompute/backfill** from durable source storage at locked snapshots/cutoffs.
5. If business rules accept *approximate* or hourly-snapshot top K, publish error margins/freshness rather than claiming exact real-time results.

### 10.2. Event-Time Window Top K

With a 10-minute window sliding every 5 minutes, an event at 10:07 belongs to:

```text
[10:00,10:10)
[10:05,10:15)
```

For top K **per window**, this event holds **two memberships** and enters **two heaps**. This is not a business duplicate: one valid logical event contributes exactly once **to each window it falls into**.

If backlog causes the event to arrive at 10:20 processing time, it still belongs to windows by **event time**. Watermark/allowed-lateness policies decide whether windows accept the update or route to late-event/backfill paths. Once a window is cleaned up, you cannot just call `heap.offer(event)` on a deleted heap assuming already-published outputs fix themselves.

### 10.3. Maintaining Top K State Under Corrections

A logical state model:

```text
entityStateByBusinessKey:
    eventKey -> latest eligible contribution

orderedCandidatesByGroup:
    groupKey -> sorted index(score, tieKey)

publishedTopByWindow:
    windowKey -> outputVersion, topK keys

sourceProgress:
    source partition offsets / checkpoint
```

When a correction changes `(group=A,amount=100)` to `(group=B,amount=150)`:

1. Look up the prior contribution from entity state.
2. Remove or retract the old candidate from A's index.
3. Insert the new candidate into B's index.
4. Recompute top K for **both A and B**, not merely inserting into B.
5. Emit **versioned upserts/retractions** keyed by output key and rule version.
6. Commit source/state/sink progress consistently so replays do not double-count.

Exact top K supporting corrections can require more than O(K) memory. That is an **information-theoretic limit of the problem**, not just a Java implementation limitation.

### 10.4. TTL Is Not Arbitrary Eviction

For event-time windows, clean up state only after watermarks/allowed lateness permit, and provide a path for late corrections if contracted. For dedup TTL, retain identities longer than source redelivery horizons; evicting early turns redeliveries into brand-new candidates.

Specifically, **top K over “the last 24 hours”** is not a simple append-only heap: as time advances, candidates both inside and outside the heap expire. Exactness requires structures supporting **expiry and next-best recovery**, or micro-batch/recompute from valid-window sources.

## 11. Distributed Processing: Local Top K and Global Top K

A cluster has four workers, each handling a subset of records. For **top K of individual records with fixed scores compared under one global rule**, you can:

1. Normalize, filter, and deduplicate by proper identity before producing logical candidates.
2. Have each worker keep a **local top K** over its owned records.
3. Send at most K candidates per worker to the merge step.
4. Apply the same `BEST_FIRST` and `WORST_FIRST` to select the **global top K** from the union of local top Ks.

```mermaid
flowchart LR
    S["Source snapshot"] --> D["Normalize / dedup / validate"]
    D --> P0["Partition 0"]
    D --> P1["Partition 1"]
    D --> P2["Partition 2"]
    D --> P3["Partition 3"]
    P0 --> L0["Local top K"]
    P1 --> L1["Local top K"]
    P2 --> L2["Local top K"]
    P3 --> L3["Local top K"]
    L0 --> M["Merge local top K"]
    L1 --> M
    L2 --> M
    L3 --> M
    M --> O["Global top K / sorted / publish"]
```

### 11.1. Why Merging Local Top K Is Exact for Record-Level Top K

Consider a candidate X **excluded from worker W's local top K**. Under a **total ordering and zero duplicate logical identities**, W locally holds at least K candidates **strictly better than X**. All K of those candidates belong to the global dataset as well. Hence X **cannot appear in the global top K**.

Therefore:

```text
topK(allCandidates)
    = topK(
        union(
            topK(worker0),
            topK(worker1),
            ...,
            topK(workerW)
        )
      )
```

Key preconditions:

- Each candidate has **exactly one logical identity/owner**, or global deduplication has already resolved duplicates.
- **Identical comparator** across every worker, including tie-break order and score normalization.
- Scores **do not depend on records held by other workers** (e.g., individual event amounts, not group totals split across workers).
- Candidates are neither mutated nor retracted after local top K emits, unless a rebuild/correction protocol exists.
- All local partials share the **same snapshot/cutoff, ruleVersion, and source scope**, never mixing across runs.

If two deliveries of the same business event can land on two different partitions, each worker could emit it as a separate candidate. **Heap merging does not replace global deduplication.** Route by business key, distribute dedup state properly, or reconcile candidate identities before final selection.

### 11.2. Java: Merging Local Lists with the Same Algorithm

Once workers emit validated `List<Candidate>` top-K lists, the coordinator can run:

```java
static List<Candidate> mergeLocalTopK(
        List<List<Candidate>> localResults, int k) {
    if (k <= 0) {
        throw new IllegalArgumentException("K_MUST_BE_POSITIVE");
    }
    PriorityQueue<Candidate> heap =
        new PriorityQueue<>(k, WORST_FIRST);
    for (List<Candidate> partial : localResults) {
        for (Candidate candidate : partial) {
            admitTopK(heap, candidate, k);
        }
    }
    return ranked(heap);
}
```

This snippet reuses `Candidate`, `BEST_FIRST`, `WORST_FIRST`, and `admitTopK` from the Java 17 code above; it is not a second standalone program. **`localResults` are already-validated inputs**, not a place to resolve duplicates on the fly. When merging results per `GroupKey`, execute this **separately per GroupKey** after establishing ownership.

### 11.3. Counterexample: Local Top Groups by Sum Can Fail

When the goal is **top 1 group by cluster-wide total revenue**, you cannot compute **local top 1 group by worker sum** and take the top 1 of those winners:

```text
Partition p0:
  group X sum=100
  group A sum=120
  local top1 group = A:120

Partition p1:
  group X sum=100
  group B sum=120
  local top1 group = B:120

Global:
  group X = 100+100 = 200
  group A = 120
  group B = 120

Correct top1 group = X:200
Yet X was evicted by both local top1s.
```

**Correct approach:** retain **partial aggregates for all required `GroupKey`s**, merge by key to obtain **global totals per group**, and only then select top K groups with a bounded heap.

```mermaid
flowchart LR
    A["Worker partial sums by GroupKey"] --> B["Shuffle / merge all group sums"]
    B --> C["Global GroupKey -> total"]
    C --> D["Top K among completed group aggregates"]
    D --> E["Publish"]
```

In summary, top K **pushes down to workers** for **independent record scores**; never push it down blindly when scores are **sums/functions spanning global data**.

### 11.4. Per-Group Top K Across Multiple Workers

For top K **transactions per GroupKey**, each worker keeps local top K **per group**. The coordinator then gathers local lists by `GroupKey` and re-selects top K. This optimization is exact because within any group, any candidate omitted from local top K has at least K better candidates from **that exact group and worker**.

However, network transfers can scale up to:

```text
candidateTransfers <= workerCount × activeGroupsPerWorker × K
```

With one million groups, shipping all small heaps' metadata and entries still grows huge. Route by `GroupKey` before maintaining state to avoid splitting groups across workers, or pre-combine before shuffling. Changing routing keys must also account for upstream **dedup/revision ownership**.

### 11.5. Distributed Retries and Double Counting

Suppose worker p2 computes local top K alongside partial count/sum, then crashes before committing source offsets. A replacement worker re-reads the same snapshot and emits partials again. If the coordinator merges both **old and new attempts**, rankings may duplicate entries and group totals **double**.

Each local result needs at least:

```text
sourceSnapshot / sourcePartition / offsetRange
groupKey or globalScope
K / rankingRuleVersion / filterRuleVersion
attemptId / logicalPartialId
checkpointId / commitStatus
candidate business IDs, score, tieKey
```

Merge only the **winning committed attempt** per logical partial; sink side effects/upserts require idempotency keys and versioning. On rebalances, enforce **fencing/owner epochs** so stale workers cannot write after ownership transfers.

### 11.6. Multiple Threads Within One JVM

More threads do not equate to independent data partitions. When using `ExecutorService` across independent chunks:

- Each task creates **its own local heap**, never sharing a mutable heap.
- The coordinator awaits all `Future`s and verifies chunk/offset completeness.
- Only then merge top K and numbers.
- Bound the executor queue; `newFixedThreadPool` bounds worker threads yet leaves **waiting task queues unbounded**.
- For business-keyed state, enforce ordering/ownership or transactions accordingly.

`parallelStream()` splits finite collections into tasks, yet **provides no broker partitions, durable checkpoints, or global dedup**. To compute parallel top K properly, use collectors combining local containers with carefully written combiners—never let tasks call `heap.offer()` concurrently on an ordinary `PriorityQueue`.

## 12. Combining Top K with Normalization, Joining, Grouping, and Aggregation

### 12.1. Place Filtering and Dedup Before Heaps

A typical monetary pipeline:

```mermaid
flowchart TD
    A["Raw event / sourceRef"] --> B["Parse + validate + normalize"]
    B -->|"Invalid"| Q["Durable rejected/quarantine"]
    B -->|"Valid"| C["Business identity / dedup / revision"]
    C -->|"Duplicate/conflict"| R["Audit decision"]
    C -->|"Eligible unique"| D["Filter PAID / metric rules"]
    D -->|"Excluded"| E["Audit excluded"]
    D -->|"Included"| F["Join dimension at pinned snapshot"]
    F -->|"Pending ref"| P["Durable pending / retry"]
    F -->|"Joined"| G["Map to GroupKey + Candidate score"]
    G --> H["Count/sum ALL included"]
    G --> I["Bounded heap top K"]
    H --> J["Reconcile + manifest"]
    I --> J
    J --> K["Stage / publish when complete"]
```

In the Java example there is no dimension join, so step `F` is omitted. In real applications computing “top K transactions per segment,” `segment` comes from joining:

- If a reference is absent due to source lag or 503 errors, keep records **PENDING** rather than dumping into `UNKNOWN` and publishing.
- If a dimension unexpectedly holds **3 rows for one customer**, one event multiplies into 3 candidates; enforce uniqueness/as-of joins.
- If dimensions change segments over time, use a **pinned reference snapshot / as-of eventTime** and define correction policies.
- When joins legitimately emit **multiple rows**, specify the ranking unit (per joined pair vs. per logical event).

### 12.2. Do Not Ignore Malformed Rows with Huge Amounts

A record with `amountVnd=-5` violates the contract and never enters top K, yet still needs a **reasonCode and sourceRef**. A record with malformed amount `"9O0"` (letter O instead of zero) must also be rejected rather than silently parsed into 900.

If a rejected record genuinely represented 9,000 yet failed because a new schema version isn't supported yet, excluding it leaves current top K **right for the accepted subset** yet **wrong for the true business source**. Publish completeness flags (preliminary vs. final) and retain data for replay/reconciliation.

### 12.3. Tie-Breakers Must Be Stable Across Replays

Wrong:

```java
Comparator<Candidate> unstable =
    Comparator.comparing(Candidate::amountVnd)
        .reversed()
        .thenComparing(c -> System.nanoTime());
```

Task execution timing is not a stable identity, and such a comparator can **vary across calls**, breaking heaps/sorts. Similarly, thread-scheduling arrival order is unsuitable when deterministic outputs are required.

Prefer canonical event IDs, tenant IDs, rule-defined revisions, and a unique key. If two distinct records tie across **every comparator field**, break ties by a deterministic source sequence (e.g., partition/offset) **only when business rules allow**; never replace business event IDs with source offsets.

### 12.4. Comparator and Identity Are Two Different Relations

`EventKey` determines whether two deliveries share the same logical event. `Comparator` determines whether one candidate outranks another for this metric. Two distinct meanings:

```text
E2/T1 = (amount 250)
E3/T1 = (amount 250)

Same score? YES
Same business event? NO
Tied in primary score? YES
Tie resolved by event ID: E2 before E3
```

Never use `amount` as a dedup key or turn a comparator into event identity. Using `TreeSet` with an amount-only comparator drops either E2 or E3; that is why this lesson separates `PriorityQueue` from `Map<EventKey,Event>`.

## 13. Memory, Backpressure, and Latency Bounds

A top-K bounded heap solves **one dimension** of resource usage: capping how many **candidates stay retained for ranking**. In real pipelines, other consumers of resources can remain unbounded.

### 13.1. Resource Map

| Structure or Work | What It Holds | Risk Under Load |
| --- | --- | --- |
| Global `PriorityQueue<Candidate>` | Up to K candidates | Huge K, candidates carrying bloated payloads |
| `Map<GroupKey,PriorityQueue>` | Up to K candidates **per group** | Huge G, per-heap overhead |
| Dedup `Map<EventKey,Event>` | Seen identities/payloads | Unbounded unique keys |
| `Map<GroupKey,Stats>` | Whole-group count/sum | High cardinality, hot keys |
| Input/output queues | Events and decisions awaiting workers/sinks | Producer outruns consumer |
| Pending join/window state | Events awaiting references/windows | Slow references, lagging watermarks |
| Audit/rejected/DLQ | Reasons and raw records | Memory/disk/retention growth |
| Staging/output history | Partials, manifests, and versions | Many attempts or blocked publication |
| Full-sort baseline list | All eligible candidates | O(N), for small demos/QA only |

Looking at `heap.size()==3` and concluding **the whole pipeline uses O(3) memory** is wrong. The demo holds `seen`, `audit`, and `baselineCandidates` for illustration/reconciliation, so **total memory scales with N**. Production must bound **every boundary**.

### 13.2. Bounded Work Queues Are Not Top-K PriorityQueues

A `PriorityQueue` selecting candidates **is not** a backpressured work queue:

```text
Source -> bounded work queue -> normalize/dedup -> top K state
                                             |
                                             +-> sink / checkpoint
```

An `ArrayBlockingQueue<Raw>` with explicit capacity and `offer`/`put` APIs for producer–consumer plays a different **role** from `PriorityQueue<Candidate>`. Capping top ranking at K=3 **never** throttles the source or limits queued executor tasks.

When the work queue fills up:

- On pull sources, slow down polling/prefetching or pause partitions so durable sources hold backlog.
- On push sources, enforce admission control and contract-compliant retry responses; never ACK success before durable persistence if required.
- For pending lookups, enforce deadlines/retry budgets instead of unbounded pending `CompletableFuture`s.
- When sinks lag, throttle concurrency or controlled batch writes—never spin up extra threads simply because the top-K heap is small.
- If best-effort dropping is allowed, record **loss policies, dropped counts, and ranking impact**.

### 13.3. Dropping a High-Score Record Breaks Top K

Suppose the pipeline receives the 18 sample deliveries yet loses `T1/E10:900` **before entering the handler**. The heap executes accurately and emits:

```text
T2/E12:800, T1/E11:700, T2/E6:600
```

That is top 3 **of the processed subset**, not top 3 of the full snapshot. Therefore official top-K reports must check **source coverage, dedup decisions, pending counts, and checkpoint/source cutoffs** beyond the heap itself.

A valid checksum over the subset's top-K list never proves **full-source top-K completeness**.

### 13.4. Payload Size and TTL

A candidate should retain only fields **needed for ranking and retrieving details**: stable event key, score, group key, output version—never entire 100 KB JSON blobs inside heaps.

For per-window top K, bound `activeWindows×activeGroupKeys×K`, while never evicting state still needed for allowed lateness or replays. Too-short TTL loses late valid updates for older windows; too-long TTL bloats state stores. Measure:

```text
activeGroupKeys
topKRetainedEntries
retainedCandidateBytes
oldestEventTimeInState
watermarkLag
pendingReferenceBytes
checkpointDuration
sourceRetentionRemaining
```

## 14. Result Guarantees and Publishing Top K

Top-K lists can mutate continuously in RAM, yet users and downstream systems should observe only versions with **defined scope and completeness**.

### 14.1. Batch Snapshot

Workflow:

```text
1. Pin sourceSnapshot + offset/file manifest.
2. Pin schema, filterRule, scoreRule, K, tieBreakRule, timezone.
3. Pin dimension/reference snapshot if joining.
4. Normalize, dedup, filter; compute top K and group stats.
5. Verify coverage, count/sum, and top-K baseline/golden tests.
6. Stage immutable result and manifest/checksums.
7. Publish outputVersion via transaction/CAS if checks pass.
```

Manifest should record:

```text
outputVersion
sourceSnapshot / offsetVector
schemaVersion / ruleVersion / K / tieBreakerVersion
businessZone / eventTimeWindowConfig
referenceSnapshot
included / excluded / duplicate / rejected / pending
groupCount / allEligibleCount / allEligibleSum
topKCandidateIDs + scores + groupKeys
outputChecksum / commitStatus
```

If `PENDING` items remain due to an unrecovered lookup, never label top K **FINAL** while an unevaluated candidate might hold a score high enough to shift ranks. Either emit **PRELIMINARY** clearly flagging missing scope or wait until publication gates pass.

### 14.2. Materialized Streaming Top K

When top K updates in a stream:

```text
Version 11:
  group G top3 = [E4:320,E2:250,E3:250]

Version 12 (E4 CANCELLED):
  group G top3 = [E2:250,E3:250,E16:200]
```

Downstream must know this **replaces the ranking snapshot**, not “adds three new transactions.” Options:

- Versioned upserts for `(windowKey,groupKey)`, carrying the full current top-K list at that version;
- Changelogs with old/new membership or retractions plus stable effect IDs;
- Immutable snapshots with a current/version pointer and pinned readers;
- Final-only emission once watermarks/allowed lateness close.

**Never use `System.currentTimeMillis()` for tie-breaking or as event-time truth.** On replays, identical data must yield identical rankings unless **rules or inputs genuinely changed**.

### 14.3. Exactly-Once Effect Is Not Single Delivery

A producer retries E2 after a timeout, the source assigns a new offset, the consumer sees two deliveries, yet business-key dedup yields **one contribution**. If a sink retries writing the top-K list after already committing without versioning/idempotency, it may overwrite out of order or create invalid duplicate history.

Use explicit output identities:

```text
reportKey = (reportType, businessDay, groupKey)
outputVersion = (sourceCutoff, scoreRuleVersion, correctionVersion)
publishAttemptId != logicalOutputVersion
```

In distributed streaming, checkpointed state, source progress, and output publication must match actual guarantees. **`PriorityQueue` itself knows nothing about retries, durability, or ACKs**.

### 14.4. Missing Groups Do Not Mean Valid Top K

If a job outputs only 3 groups because one source partition never finished, `groups.size()==3` and global top K may appear reasonable. Ranking output alone never proves full source coverage: you need an independent reference count, offset/chunk manifest vectors, and per-record decisions across the whole scope.

## 15. Testing Top K: Correctness Before Speed Benchmarks

### 15.1. Edge-Case Matrix

| Scenario | Expected |
| --- | --- |
| `K=1` | Returns single best element under full comparator |
| `K=N` or `K>N` | Returns all eligible candidates (no placeholders) |
| `K≤0` per demo contract | Rejects configuration with `IllegalArgumentException` |
| Empty source | Empty top list, count/sum = 0, no synthetic candidates |
| All rows CANCELLED/REJECTED | Empty top list, full audit preserved |
| Tied amounts | Tie-breaker yields deterministic order |
| Redelivered event with same identity/payload | Single candidate, duplicate counter increments |
| Same identity, different amount | Conflict; never arbitrarily pick higher amount |
| Negative amount | REJECTED before heap |
| Invalid or offsetless timestamp | REJECTED/INVALID_EVENT_TIME |
| Events near 23:59 and 00:00 boundary | Grouped under business timezone |
| Reordered **independent events** | Top K remains identical |
| Group with fewer than K events | Returns exact available count, no placeholders |
| Hot group with 90% of events | Right top list, monitor skew/partition lag |
| K raised after append-only pass | Requires replay/recompute; old heap lacks 4..100 |
| Correction cancels a winner | Recovers (K+1)th candidate from state/index/rebuild |
| Event in two sliding windows | Two window memberships, not a business duplicate |
| Cross-partition duplicates | Global dedup/ownership before merging |
| Retried partial after crash | Only one committed attempt merged |
| Merged local record-level top K | Matches global full sort with same comparator |
| Local top K **groups by total** before summing | Detected and rejected as wrong |
| `PriorityQueue.iterator()` | Never assumed sorted by rank |
| Shared heap under concurrency | No races; use local heaps + merge or proper synchronization |
| Source has PENDING at FINAL publish | Gate blocks or enforces explicit PRELIMINARY |

### 15.2. Reconciling Against Full Sort

On finite test sets, the reliable way to verify heap algorithms is:

```java
List<Candidate> expected = eligibleUniqueCandidates.stream()
    .sorted(BEST_FIRST)
    .limit(K)
    .toList();

List<Candidate> actual =
    heap.stream().sorted(BEST_FIRST).toList();

if (!actual.equals(expected)) {
    throw new AssertionError("TOP_K_MISMATCH");
}
```

This tests small/materialized datasets, **never a production replacement** for massive N. For per-group top K, verify both the `GroupKey` set and each group's ranked list. For BigDecimal scores, compare via `compareTo` per contract; the sample uses VND integers so normalized record `equals` is safe.

### 15.3. Property-Based Testing

Generate many small random inputs and assert:

1. `topK(heap, input) == sorted(input).take(K)` after candidate normalization.
2. Permuting **independent candidates** leaves results unchanged when the comparator defines a total order.
3. `heap.size() ≤ K` after **every offer**.
4. Every candidate in the heap came from seen, eligible inputs.
5. `ranked(heap)` is properly sorted under `BEST_FIRST`.
6. `topK(union(partitions)) == topK(union(localTopK(partitions)))` for immutable data, unique identities, and matching comparators.
7. Across all groups, `sum(group.count)==eligibleUniqueCount` in non-overlapping window models.
8. On equal scores, varying arrival order never flips output order.

Explicitly test **values near `long` bounds**, negatives, nulls, Unicode key strings, and tied amounts. Subtraction-based comparators or uncanonicalized keys pass small tests yet break at boundaries.

### 15.4. Benchmark After Correctness Is Proven

Test across combinations:

```text
N = 10^3, 10^5, 10^7
K = 1, 10, 100, 10000
G = 1, 100, 100000
Distributions: uniform, hot key, heavy ties
Workloads: append-only, duplicate-heavy, high-cardinality
```

Measure:

- **Eligible events/s** throughput, not merely raw rows read;
- p50/p95/p99 candidate evaluation time and heap operation counts;
- Heap/GC pressure, retained bytes, `GroupKey` counts, and state bytes;
- Source lag, retry/pending counts, and DB/reference lookup latency;
- Shuffle byte reduction from local top K;
- Publication latency and completeness at the same cutoff.

Never claim “heap is X times faster” without measuring on **identical input, comparator, dedup/join work, and output quality**. Timing `offer` alone while skipping normalization/dedup/IO misrepresents end-to-end speed.

## 16. Common Mistakes and How to Fix Them

| Mistake | Why Dangerous? | Correct Approach |
| --- | --- | --- |
| Using `PriorityQueue` natural order for largest top K without reversing | `peek` holds least element, producing inverted results | Explicitly define `BEST_FIRST`/`WORST_FIRST`, test on small inputs |
| Using `new PriorityQueue<>(K)` assuming heap caps at K | Argument is **initial capacity**, not a cap | Explicitly enforce `size<K` and threshold replacement |
| Using a max-heap and `peek` as eviction threshold | `peek` gives best, not worst among K | Quality min-heap |
| Calling `heap.iterator()` expecting sorted results | Iterator guarantees no rank order | `heap.stream().sorted(BEST_FIRST)` at output |
| Comparing score without tie-breakers | Non-deterministic rank order on ties | Score + stable business key |
| Breaking ties by thread completion time | Retries/concurrency flip order | Canonical ID and version |
| Subtracting integers in comparator | Overflow breaks ordering | `Long.compare`, `BigDecimal.compareTo` |
| Using `TreeSet` on amount uniqueness | Drops distinct events sharing an amount | Full comparator and separate business dedup |
| Selecting top K from raw data before validation/dedup | CANCELLED, bad rows, and duplicates steal slots | Validate + filter + dedup first |
| Equating score with logical identity | Equal-amount events mistaken for duplicates | Separate `EventKey` and comparator |
| Ranking PAID and CANCELLED together before filtering | True top candidates get pushed out | Filter eligible before heap |
| Using `stream().sorted().limit(K)` assuming O(K) RAM | Stateful sort may retain N | Bounded heap when N is huge and K is small |
| Calling `parallelStream().forEach(heap::offer)` | Races and heap corruption | Local heaps + merge, or proper synchronization |
| Multiple threads checking size+offer non-atomically | Heap exceeds K | Atomic bounded update / single owner |
| Treating `PriorityBlockingQueue` as bounded by K | Blocking queue does not cap at K | Separate admission/backpressure |
| Summing only top K as group revenue | Omits lower-ranked events | Separate `Stats` across all eligible events |
| Picking local top K **groups by sum** before merging sums | Global winner evicted locally on every shard | Merge all group partials before ranking |
| Merging two attempts of the same partition | Double-counting and duplicate candidates | Winning logical partial per snapshot |
| Increasing K from 3 to 100 on a size-3 heap | Candidates 4..100 were already discarded | Replay/recompute or retain source/index |
| Deleting cancelled winner without backfilling next best | Corrupted post-correction top K | Full state/index or rebuild |
| Bucketing late events by processing time | Wrong event-time window membership | Event time, watermarks/lateness |
| Assuming `O(GK)` is always small | G can grow massive | Cardinality budget and state backend |
| Assuming size-3 heap means O(3) total system RAM | Dedup, audits, queues, and state still scale | End-to-end resource budgeting |
| Publishing FINAL top K with pending lookups | Pending items could reorder ranks | Publication gate or explicit PRELIMINARY |
| Treating matching grand total as sufficient | Groups can cancel errors out | Check every GroupKey, count/sum/top list |
| Benchmarking speed without reconciliation | Fast code may pick wrong records on ties/retries | Golden baselines + failure injection |

## 17. Hands-On and Reasoning Exercises

**Exercise 1 — Heap mechanics.** On stream `100,250,320,180,600,500,75` with K=3, trace the bounded heap's logical contents after each step. What is `peek()` at the end, and what is the final sorted output?

**Exercise 2 — Max-heap or min-heap?** Why does finding the **largest top K** require keeping the **worst element of the retained set** at the root? Show what happens when incoming=500 hits a heap holding 250, 320, 600.

**Exercise 3 — Tie-breaker.** Three events on tenant T1 are E2:250, E3:250, E4:320. K=2, amount descending then eventId ascending. What is the result list? Does `WITH TIES` on amount at rank 2 differ?

**Exercise 4 — Messy inputs.** Across the 18 deliveries in the lesson, compute `acceptedUnique`, `includedPaid`, `excludedCancelled`, `duplicate`, and `rejected`. Why can't CANCELLED 990 top the PAID top-3 list?

**Exercise 5 — Global top 3.** From the 18 records, list the global top 3 unique valid PAID transactions by `(amount DESC,tenant ASC,eventId ASC)`. Which event ranks fourth?

**Exercise 6 — Per-day/tenant top.** On 29/11, T1 has six PAID events: 100, 250, 250, 320, 180, 200. Compute count, sum, top 3, and top-3 sum. Why don't the two sums match?

**Exercise 7 — Boundary K.** Given 13 unique PAID candidates, how many candidates must be returned for K=1, K=13, K=50, and K=0 (per demo contract)? Should null placeholders ever be added?

**Exercise 8 — Comparator overflow.** A comparator subtracts two `long`s and casts to `int` to rank money. Why is this dangerous for large scores? Rewrite it for long and BigDecimal.

**Exercise 9 — PriorityQueue iteration.** Why might `heap.peek()==320` while the iterator prints `320,600,500` or another unranked order? How do you output `600,500,320`?

**Exercise 10 — Tied scores are not duplicate records.** E2 and E3 both have amount 250 with different event IDs; E2 also has a redelivery with the same Instant. How many logical candidates exist, and why not use amount as the dedup key?

**Exercise 11 — Record-level distribution.** Partition A has `900,250,50`; partition B has `800,700,600`. K=2. Compute local top 2s and merged global top 2. Explain why discarded local values are not needed under valid comparators and unique identities.

**Exercise 12 — Group-aggregate counterexample.** Partition p0 has X:100, A:120; p1 has X:100, B:120. Why does merging local top-1 **groups by sum** miss the true global top-1? Design the correct pipeline.

**Exercise 13 — Corrections.** T1 29/11 top 3 is E4:320, E2:250, E3:250; outside the heap was E16:200. If E4 becomes CANCELLED, what is the new top 3? Why can't a 3-element winner heap solve this once E16 was discarded?

**Exercise 14 — Sliding windows.** Which 10-minute windows sliding every 5 minutes contain an event at 10:07? If retried at 10:20 processing time, does membership change? What is needed for accurate corrections once a window was cleaned up?

**Exercise 15 — Memory.** A system has 20,000 GroupKeys, K=5, and an estimated 160 bytes per candidate. At most how many heap candidate entries and roughly how many decimal MB of payload are retained? Why is that not total pipeline memory?

**Exercise 16 — Backpressure.** A source emits 12,000 events/s while the sink finishes 8,000 events/s. After one minute, roughly how much backlog builds if the source does not throttle? Why doesn't a K=3 heap prevent backlog or OOM elsewhere?

**Exercise 17 — Group table or top list?** Tenant A has transactions 100, 100, 100 and B has 280. What are the top 1 **transaction** and top 1 **tenant by sum**? For top tenant by sum, what step must precede the heap?

**Exercise 18 — Cross-partition duplicates.** Two workers both observe logical E2 at different source offsets. Each keeps a local top K and the coordinator merges. What breaks without global deduplication? Propose routing by `EventKey` or handling identity prior to merge.

**Exercise 19 — Publishing with PENDING rows.** Ten million events are processed, yet one PAID event awaits a lookup with a huge amount and unknown group. Why can't current top 3 be labeled FINAL for the full source? What metadata and gates are needed for responsible publication?

**Exercise 20 — Correctness testing.** Propose invariants and automated tests comparing a bounded heap against full sorting on small data. Cover ties, duplicates, reordering, K>N, high cardinality, and corrections.

**Exercise 21 — Network optimization.** Twelve workers each process one million independent events and emit local top 100. Before merging, at most how many candidates cross the network if every worker has ≥100 eligible events? Why might that still represent fewer than 1,200 unique business events if cross-worker dedup is flawed?

**Exercise 22 — Atomic bounding.** A worker reads a new event while two threads concurrently see `heap.size()==K-1` and both call `offer`. What can go wrong? Why does switching to `PriorityBlockingQueue` without guarding the compound size+admit check still break the top-K invariant?

### 17.1. Self-Check Hints

1. After seven values, the retained three are `320,500,600`, `peek=320`, and sorted output `600,500,320`. Trace each prefix as an **element set** instead of assuming heap array order.
2. You need to test the **lowest threshold inside top K**; incoming 500 beats 250 so it replaces 250, not 600.
3. K=2: `E4:320, E2:250`. Under `WITH TIES` on boundary amount, E3:250 must also be returned (3 rows).
4. `18=14+1+3`, `14=13+1`; CANCELLED is excluded prior to ranking regardless of score.
5. `T1/E10:900, T2/E12:800, T1/E11:700`; fourth is `T2/E6:600`.
6. Count=6, sum=**1,300**, top3 `320,250,250`, top3 sum=**820**; a top-K heap never replaces full-group aggregation.
7. K=1 → 1; K=13 → 13; K=50 → 13; K=0 → exception per demo; never pad with nulls.
8. Subtraction/casting can overflow; use `Long.compare(b.amount,a.amount)` or `a.amount.compareTo(b.amount)` per direction.
9. Iterator guarantees no rank ordering; use `heap.stream().sorted(BEST_FIRST).toList()`.
10. **2 logical candidates** E2 and E3; redelivered E2 must dedup by `(tenantId,eventId)` and canonical payload.
11. A top2 `900,250`, B top2 `800,700`, global top2 `900,800`. Any item omitted from local top K already lost to at least K better items in the same partition.
12. X totals 200 > A/B at 120 each, yet lost both local top-1s. Merge partials of **every group** before choosing top K by total.
13. New top3 `E2:250,E3:250,E16:200`; E16 was discarded, requiring a full index or recomputation.
14. `[10:00,10:10)` and `[10:05,10:15)`; use event time, lateness policies, and versioned updates/backfills.
15. **100,000 candidates**, payload roughly **16 MB** decimal; excludes heap/map overhead, dedup, audit, state, queues, and checkpoints.
16. Backlog ≈ `(12,000-8,000)×60=240,000` events; a bounded ranking heap caps only ranking entries.
17. Top transaction `B:280`; top tenant by total `A:300`. Aggregate per tenant before applying the heap.
18. E2 could appear twice in top K or produce two side effects; route/dedup by stable logical identity and merge winning attempts.
19. A pending event can alter ranks/groups. Track scope/offsets, pending counts, rule/ref/window versions, and emit FINAL only past publication gates—or explicitly tag PRELIMINARY.
20. Compare heap to `sorted.limit(K)`, check `size≤K`, golden IDs, per-group count/sum, random permutations, ties, and post-delete corrections.
21. At most `12×100=1,200 candidates`, yet cross-worker duplicates can reduce unique business events; dedup and scope properly.
22. Two threads can exceed K, corrupt heap invariants, or lose updates; use exclusive owners/local heaps + merge or atomic compound updates rather than per-op thread safety alone.

## 18. Practical Application Checklist

| Question | What Must Be Locked Down |
| --- | --- |
| **Rank what?** | Event, entity, group total, or window membership? |
| **What is K?** | `K≥1` or is `K=0` valid? Is K capped by resource budgets? |
| **Score** | Post-normalization amount/metric, exact numeric type, ascending/descending |
| **Tie-break** | Deterministic total order, stable across replays and distribution |
| **Eligibility** | Status filters, validation, explicit rejected/excluded tracking |
| **Logical identity** | Dedup key, conflict/revision policy, never equate amount with identity |
| **GroupKey** | Timezone, tenant, segment/window, and valid join keys |
| **Collection** | Worst-first PriorityQueue, bounded K, sorted output |
| **Aggregates** | Count/sum over all eligible kept separate from top K |
| **Concurrency** | Never share unsynchronized PriorityQueue; local heaps + merge |
| **Distributed merge** | Local top K valid for independent-score records; group sums merge before ranking |
| **Streaming corrections** | Cancelled winners pull replacements from index/rebuild |
| **Window state** | Watermarks, allowed lateness, expiry/retention, and output corrections |
| **Source completeness** | Partition/offset coverage; pending items never silently dropped |
| **Checkpoint/retry** | Logical IDs, attempt/partial IDs, sink idempotency |
| **Memory** | O(K) global, O(GK) per group, byte limits, and auxiliary state budgets |
| **Backpressure** | Bounded input/output work queues, replayable sources |
| **Publication** | Versioned snapshots, stage/check, checksums, PRELIMINARY/FINAL/CORRECTED |
| **Testing** | Full-sort oracle, golden ties/group sums, random permutations, fault injection |
| **Observability** | Active groups, topK heap entries, source lag, reconciliation diffs |

### Key Takeaways

- **Use a quality min-heap for largest top K**: `peek()` holds the **worst** among the K retained items; replace it only when an incoming item is better. Selection memory is **O(K)**, update time **O(N log K)** across N candidates.
- **Define a complete, stable comparator**: exact score, business-ID tie-breakers, no overflow-prone subtraction, and never rely on `PriorityQueue` iteration order. When emitting reports, **sort the remaining heap elements**.
- **Rank the right unit**: top K transactions differ from top K groups by sum. Rank events after normalize/dedup/filter; to rank groups by sum/count, **aggregate full groups before picking top K**.
- **Top K never replaces aggregate totals**: track count/sum of all eligible inputs separately. Per-group top K retains up to K entries **per group**, scaling ranking state to O(GK) before dedup/queues/windows.
- **Streaming with deletions, revisions, or expirations is harder than append-only**: holding only K winners cannot recover the (K+1)th item once a winner is retracted. You need ordered state/indexes or full recomputes/backfills for exact top K.
- Across **batch, streaming, and distributed execution**, merging local top K of **independent-score records** is exact when dedup and comparators match; **top K groups by total** must merge aggregates first. Checkpoints, retries, source coverage, and publication gates are indispensable so top K reflects **complete, accurate source data**.
