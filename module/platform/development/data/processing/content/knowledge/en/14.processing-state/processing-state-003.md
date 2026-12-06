# Accumulating Results Across Multiple Records

> **Chapter:** Processing State  
> **Module:** DATA_PROCESSING  
> **Focus:** Understand and design accumulated state so multiple records contribute to a single result; define update invariants; and ensure correctness across filtering, deduplication, out-of-order arrivals, branching, and recovery.

## Learning Objectives

After this lesson, you can:

1. Distinguish **independent per-record transformations** from **stateful processing** that depends on results from prior records.
2. Model accumulation with an **initial state, an update function, and a new state**; design state per key, per window, and across the entire stream.
3. Accumulate `count`, `sum`, `min`, `max`, and compute averages from `(sum,count)` pairs; avoid summing or averaging pre-aggregated values with broken semantics.
4. Use **Java 17, Collections, and the Stream API** to update `Map<key, state>`, write state merge functions, and cross-check results via independent recomputation.
5. Recognize how **ordering, duplicate records, compensating updates, overflow, associativity, and commutativity** affect results.
6. Design state for **batch, streaming, and distributed processing**, accounting for time windows, TTL, checkpoints, retries, backpressure, failures, and output correctness.

## 1. When Does a Pipeline Need to Remember Prior Results?

A **stateless transformation** takes one record and returns a result derived purely from that record:

~~~java
long amount = Math.multiplyExact(quantity, unitPriceVnd);
~~~

By contrast, **accumulation** requires results processed from earlier records. For example, sales events:

~~~text
E-01: PEN, 2 units, 5,000 VND/unit   → 10,000 VND
E-02: BOOK, 1 unit, 20,000 VND/unit → 20,000 VND
E-03: PEN, 3 units, 5,000 VND/unit   → 15,000 VND
~~~

To know the current revenue for `PEN`, we must combine **10,000 + 15,000 = 25,000 VND**. From E-03 alone, it is impossible to determine **PEN's total since the start of the batch**.

~~~mermaid
flowchart LR
    A["Normalized / validated events"] --> B["Dedup + condition checks"]
    B --> C["Build per-event contribution"]
    C --> D["Lookup state by SKU"]
    D --> E["Combine old state + new contribution"]
    E --> F["Updated state by SKU"]
    F --> G["Report / controlled sink"]
    F -->|Next event| D
    B -->|Contract violation| Q["Quarantine + reason"]
    B -->|Replay| R["Do not re-add"]
~~~

In **DATA_PROCESSING**, accumulation usually sits after **reading, normalization, filtering, transformation, or joining**, and before **final aggregation and publishing**. Even simple addition can produce wrong answers if group keys, scope, ordering, idempotency, or recovery state are left undefined.

**Central design question:** "Which state does each record modify, by what rule, and what condition proves the updated state remains valid?"

## 2. Mathematical Model: Initial State and Update Function

Let:

- \(e_i\) be the \(i\)-th accepted record;
- \(S_i\) be the state after processing \(i\) records;
- \(S_0\) be the initial state;
- \(f\) be the update function.

Then:

\[
S_{i+1}=f(S_i,e_{i+1})
\]

For the example computing revenue of a single SKU:

\[
S_0=0,\qquad f(S_i,e)=S_i+e.quantity\times e.unitPrice
\]

After three `PEN` events contributing 10,000, 15,000, and 5,000 VND:

\[
S_1=10000,\quad S_2=25000,\quad S_3=30000
\]

This is a **running total**. A **final aggregate** is \(S_n\) at the contract's closing boundary, such as batch completion or when a streaming window finalizes. These two results are not identical:

- A running total changes with every applied event and may be emitted provisionally.
- A final aggregate is bound to a clearly defined scope; if late data or corrections arrive, a version/revision policy is required.

### 2.1. One State Can Hold Multiple Metrics

Instead of holding only total money, define:

\[
S=(count,\ units,\ revenue,\ minAmount,\ maxAmount)
\]

When a valid event has `quantity=q`, `unitPrice=p`, `amount=q×p`, update:

\[
\begin{aligned}
count' &= count+1 \\
units' &= units+q \\
revenue' &= revenue+amount \\
minAmount' &= \min(minAmount,amount) \\
maxAmount' &= \max(maxAmount,amount)
\end{aligned}
\]

Starting from an **empty group**, there is no real `minAmount` or `maxAmount` yet. You can represent this with `Optional`, a `count==0` flag, or by initializing state from the first contribution. **Never implicitly initialize min=0** when all amounts are positive.

From this state:

\[
averageAmount=\frac{revenue}{count}\quad\text{when }count>0
\]

The average is a **value derived at output time**, not necessarily a number updated and rounded after every single event.

### 2.2. Stream-Wide, Per-Key, and Windowed State

| State Scope | State Key | Example |
| --- | --- | --- |
| **Entire batch** | One shared state | Total transactions and revenue in a file |
| **By business key** | `sku`, `customerId`, `orderId` | Revenue per SKU; score per user |
| **By key and window** | `(sku,windowStart,windowEnd)` | Revenue per SKU every 5 minutes |
| **By entity and version** | `(accountId,sequence)` or latest state per account | Ordered balance updates |
| **By branch/partition** | Intermediate `(partition,key)` | Partial aggregate before fan-in |

In streaming, the number of active keys and windows dictates state size. **Do not automatically equate "latest timestamp" with "correct final state"** when records can arrive late, be replayed, or be amended.

## 3. Choosing State Contents: Enough to Merge, Nothing Excess

When designing an accumulator, ask: **What does the final output need, and can it be derived from the state being kept?**

| Requirement | Usually Sufficient State | Merge Rule |
| --- | --- | --- |
| Count valid records | `count` | Sum the counts |
| Total quantity | `units` | Sum the units |
| Total revenue | `revenueVnd` | Sum amounts in the same currency |
| Minimum / maximum | `min`, `max`, empty-group flag | `min(minA,minB)`, `max(maxA,maxB)` |
| Average amount/transaction | `(sum,count)` | Sum `sum` and `count`, then divide |
| Success rate | `(successCount,totalCount)` | Sum each counter, divide on output |
| p95 percentile | Raw values, histogram, or suitable sketch | Merge data or compatible sketch state |
| Exact distinct key count | Set of keys or exact structure | Set union; cost grows with key count |
| Top-k | Top-k candidates and tie-break rule | Merge candidates, re-select top-k |
| Balance with SET/ADD commands | State and order/version | Cannot arbitrarily sum local results |

### 3.1. Never Average Averages Arbitrarily

Suppose branch A has **2 transactions** worth 10,000 and 20,000, so its average is 15,000 VND. Branch B has **1 transaction** worth 40,000 VND, so its average is 40,000 VND.

Wrong:

\[
\frac{15000+40000}{2}=27500
\]

Right:

\[
\frac{(15000\times2)+(40000\times1)}{2+1}
=\frac{70000}{3}\approx23333.33\ \text{VND}
\]

Keeping **`(sum,count)`** state is sufficient to merge accurately, whereas keeping only `average` is insufficient without group sizes.

### 3.2. Identity Elements and Empty Groups

For addition on `sum` state:

\[
0+x=x+0=x
\]

For `count` and `units`, 0 is likewise the identity element. For `min` and `max`, handle empty groups intentionally; never emit sentinel min/max values into reports.

For example, a `Metric` structure can be initialized from the group's **first contribution**, then use `plus()` to combine subsequent contributions. That avoids fabricating a "dummy" transaction carrying extreme boundary values.

## 4. Sequential Accumulation, Grouping, and Prefix Scans

### 4.1. Per-Event Transformation vs. Fold

~~~java
// Stateless: each event yields an independent amount.
List<Long> amounts = acceptedSales.stream()
    .map(s -> Math.multiplyExact(
        s.quantity(), s.unitPriceVnd()))
    .toList();

// Stateful reduction: multiple events produce one final total.
long totalVnd = amounts.stream()
    .reduce(0L, Math::addExact);
~~~

This is an **illustrative snippet**; `acceptedSales` is a post-validation/dedup list exposing `quantity()` and `unitPriceVnd()`. `reduce` maintains an accumulated value and sequentially folds contributions according to the merge semantics. `Math.addExact` throws on `long` overflow instead of publishing a wrapped-around value.

### 4.2. Grouping with `Map.merge`

~~~java
Map<String, Long> revenueBySku = new TreeMap<>();
for (Sale sale : acceptedSales) {
    long amount = Math.multiplyExact(
        sale.quantity(), sale.unitPriceVnd());
    revenueBySku.merge(
        sale.sku(), amount, Math::addExact);
}
~~~

`Map.merge(key, value, remappingFunction)` inserts `value` when the key is absent, or combines the existing value with the new value when present. It is convenient when maintaining **per-key state**.

With `HashMap`, iteration order when printing reports is unspecified. `TreeMap` sorts keys, which is helpful when deterministic output order is desired; operational costs differ from `HashMap`. Display order is **not** the business invariant of summation.

### 4.3. `Collectors.toMap` and `groupingBy`

The final result can be expressed without writing an explicit loop:

~~~java
Map<String, Long> bySku = acceptedSales.stream()
    .collect(Collectors.toMap(
        Sale::sku,
        s -> Math.multiplyExact(
            s.quantity(), s.unitPriceVnd()),
        Math::addExact,
        TreeMap::new
    ));
~~~

When you need to retain all records per group:

~~~java
Map<String, List<Sale>> grouped = acceptedSales.stream()
    .collect(Collectors.groupingBy(Sale::sku));
~~~

**Trade-off:** `groupingBy` into a `List` keeps many records in memory; if only totals and counts are needed, maintaining **compact aggregated state** is preferable. An unbounded streaming system normally cannot retain every element of every group forever.

### 4.4. Running Totals vs. Final Summary Reports

To display state after **each individual event**, you need a **scan** or loop updating state in a defined order. `Stream.reduce()` directly returns only the **final result**, not the sequence of intermediate states.

~~~java
long runningTotal = 0L;
for (Sale sale : acceptedSales) {
    long amount = Math.multiplyExact(
        sale.quantity(), sale.unitPriceVnd());
    runningTotal = Math.addExact(runningTotal, amount);
    System.out.printf(
        "after=%s total=%d VND%n",
        sale.eventId(), runningTotal);
}
~~~

If events are traversed in a different order, the **final total** may match while the **running total sequence** and emission timing differ. When outputs require ascending event-time order, sort or enforce ordering before scanning.

## 5. Conditions for Merging State Across Branches

Distributed batch jobs often look like:

~~~mermaid
flowchart LR
    A["Validated + deduped input"] --> B["Partition A"]
    A --> C["Partition B"]
    B --> D["Partial state by SKU"]
    C --> E["Partial state by SKU"]
    D --> F["Merge compatible states"]
    E --> F
    F --> G["One result per SKU"]
    G --> H["Reconcile and publish"]
~~~

### 5.1. Associativity and Commutativity

For **mathematical** integer addition:

\[
(a+b)+c=a+(b+c),\qquad a+b=b+a
\]

These two properties are respectively:

- **Associativity:** merges can be regrouped arbitrarily.
- **Commutativity:** contributions can be reordered.

For a state containing `count`, `units`, `revenue`, `min`, and `max` over the same unit and event set, partial states merge via:

~~~text
merge(A,B):
    count   = A.count + B.count
    units   = A.units + B.units
    revenue = A.revenue + B.revenue
    min     = min(A.min, B.min)
    max     = max(A.max, B.max)
~~~

**Preconditions:** The two partial states must represent **disjoint event sets**, use the same group key, period, currency, and rule version, and operate within a non-overflowing numeric domain. Adding the same partition's result **twice** due to a retry is not a valid merge.

### 5.2. Idempotency Is a Separate Requirement

An idempotent operation satisfies:

\[
f(f(S,e),e)=f(S,e)
\]

**Revenue addition** is usually **not idempotent**: applying a 10,000 VND event twice adds 20,000 VND. Thus, associativity and commutativity of addition **do not guarantee** safety during replay.

To avoid double-counting:

- Deduplicate by business/event key within the appropriate scope.
- Or write to a sink with an idempotency key / unique constraint in the same transaction.
- Or recompute from the authoritative source and **replace** a versioned aggregate rather than adding onto old results.

### 5.3. When Ordering **Cannot** Be Changed Arbitrarily

Balance updates often mix `SET` and `ADD` commands:

~~~text
Initially: balance = 0
SET(100) → ADD(20) → balance = 120
ADD(20) → SET(100) → balance = 100
~~~

This is **order-dependent**. You cannot split `SET`/`ADD` commands arbitrarily across workers and sum their "local results" as with sum/count.

Similar cases:

- `last-write-wins` depending on version/timestamp and tie-break rules.
- Computing order state transitions `PENDING → PAID → REFUNDED`.
- Computing inventory across conditional, non-negative-bounded commands.
- Time-ordered session analysis.

For such algorithms, you need a **per-key ordering contract, sequence numbers, gap handling, and late-event rules**. Parallel branches in a DAG do not permit bypassing business ordering dependencies.

### 5.4. Floating-Point Numbers and Overflow Complicate Merging

With `double`, addition order can introduce differing rounding errors:

~~~java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

Thus, under parallel floating-point merging, **mathematical** associativity does not guarantee bit-for-bit identical results. For currency, prefer integer minor units with overflow checks or `BigDecimal`.

With `long` integers, `Math.addExact` catches overflow. If contributions mix negative and positive numbers, an intermediate sum can overflow `long` even when the final total fits. When order-independent results are required over very large values, consider **`BigInteger`** during merging and narrow via `longValueExact()` only at the target boundary.

## 6. Example Problem: Accumulating Revenue by SKU

**Requirement:** From a batch of sales events already decoded/parsed into Java types, normalize SKUs, validate quantity and price, deduplicate by `eventId`; then **accumulate per SKU in arrival order** and cross-check the final result via an independent grouping pass.

### 6.1. Data Contract

- `eventId` is unique across the **entire two-SKU batch**, case-sensitive; if multiple source systems can collide on IDs, include `source` in the key.
- `sku` is trimmed and uppercased using `Locale.ROOT`; only `PEN` and `BOOK` belong to this example catalog.
- `quantity > 0`; `unitPriceVnd >= 0`; each line amount is `quantity × unitPriceVnd` and must fit in `long`.
- `occurredAt` is a valid `Instant` from a verified source. Windows are not used in this example.
- Same `eventId` with **identical normalized content** is a replay; same ID with a different payload is `EVENT_ID_CONFLICT`.
- The aggregation branch receives only **valid, unique** events. Accumulated state must check overflow on both multiplication and addition.
- The batch runs in RAM; preserving results across restarts or multiple batches requires durable state and an idempotent sink.

### 6.2. Sample Dataset

| Row | Event ID | SKU | Qty | Unit Price VND | Meaning |
| --- | --- | --- | ---: | ---: | --- |
| R-01 | E-01 | ` pen ` | 2 | 5,000 | Accepted; SKU normalized to PEN |
| R-02 | E-02 | BOOK | 1 | 20,000 | Accepted |
| R-03 | E-03 | PEN | 3 | 5,000 | Accepted |
| R-04 | E-02 | BOOK | 1 | 20,000 | Duplicate of R-02, do not re-add |
| R-05 | E-04 | BOOK | 2 | 20,000 | Accepted |
| R-06 | E-05 | PEN | 1 | 5,000 | Accepted |
| R-07 | E-06 | PEN | **−1** | 5,000 | INVALID_QUANTITY |
| R-08 | E-01 | PEN | **4** | 5,000 | EVENT_ID_CONFLICT |
| R-09 | E-07 | BOOK | 1 | 20,000 | Accepted |

R-04 shares the same timestamp and post-normalization content as R-02. R-08 shares the same timestamp as R-01 but has a different quantity, making it a **conflict**.

### 6.3. Manual Accumulation Walkthrough

Arrival order of accepted events: `E-01, E-02, E-03, E-04, E-05, E-07`.

| After Event | Event Revenue | PEN Total | BOOK Total | Running Batch Total |
| --- | ---: | ---: | ---: | ---: |
| E-01 | 10,000 | 10,000 | 0 | 10,000 |
| E-02 | 20,000 | 10,000 | 20,000 | 30,000 |
| E-03 | 15,000 | 25,000 | 20,000 | 45,000 |
| E-04 | 40,000 | 25,000 | 60,000 | 85,000 |
| E-05 | 5,000 | 30,000 | 60,000 | 90,000 |
| E-07 | 20,000 | 30,000 | 80,000 | **110,000** |

Final results:

| SKU | Events | Total Units | Revenue | Min / Max per Transaction | Avg / Transaction |
| --- | ---: | ---: | ---: | --- | ---: |
| PEN | 3 | 6 | 30,000 VND | 5,000 / 15,000 VND | 10,000.00 VND |
| BOOK | 3 | 4 | 80,000 VND | 20,000 / 40,000 VND | 26,666.67 VND |
| **Total** | **6** | **10** | **110,000 VND** | 5,000 / 40,000 VND | 18,333.33 VND |

**Input reconciliation:**

\[
9_{\mathrm{received}}
=6_{\mathrm{accepted}}
1_{\mathrm{duplicate}}
2_{\mathrm{invalid/conflict}}
\]

**Value reconciliation:**

\[
110000
=30000_{\mathrm{PEN}}
+80000_{\mathrm{BOOK}}
=\sum_{\mathrm{accepted}}amount(e)
\]

This is the sum of the **six accepted events**, not proof that all external source transactions are reflected if errors or unarrived records remain.

## 7. Java 17: Immutable State, Per-Key Updates, and Verification Aggregation

The following program uses:

- `record Sale`: typed record prior to aggregation.
- `record Metric`: **immutable accumulated state** holding count, units, revenue, min, and max.
- `Metric.of(sale)`: converts one event into a **contribution**.
- `Metric.plus(other)`: merges two states using `Math.addExact`.
- `Map<String,Metric>`: per-SKU state.
- `Collectors.toMap`: **independent recomputation** to cross-check record-by-record updates.

### 7.1. Complete Program

Save as **AccumulatedStateDemo.java**, run on **Java 17 or newer**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class AccumulatedStateDemo {
    record Sale(
        String eventId, String sku,
        long quantity, long unitPriceVnd, Instant occurredAt
    ) {}

    record Issue(int rowNo, String reasonCode) {}

    // An immutable state: the result of multiple accepted events.
    record Metric(
        long events,
        long units,
        long revenueVnd,
        long minLineVnd,
        long maxLineVnd
    ) {
        static Metric of(Sale s) {
            long amount = Math.multiplyExact(
                s.quantity(), s.unitPriceVnd());
            return new Metric(
                1L, s.quantity(), amount, amount, amount
            );
        }

        Metric plus(Metric other) {
            return new Metric(
                Math.addExact(events, other.events),
                Math.addExact(units, other.units),
                Math.addExact(revenueVnd, other.revenueVnd),
                Math.min(minLineVnd, other.minLineVnd),
                Math.max(maxLineVnd, other.maxLineVnd)
            );
        }

        BigDecimal averageLineVnd() {
            if (events == 0L) {
                throw new IllegalStateException("NO_DATA");
            }
            return BigDecimal.valueOf(revenueVnd).divide(
                BigDecimal.valueOf(events),
                2,
                RoundingMode.HALF_UP
            );
        }
    }

    static Sale normalize(Sale raw) {
        if (raw == null) return null;
        return new Sale(
            raw.eventId() == null ? null : raw.eventId().trim(),
            raw.sku() == null ? null :
                raw.sku().trim().toUpperCase(Locale.ROOT),
            raw.quantity(),
            raw.unitPriceVnd(),
            raw.occurredAt()
        );
    }

    static String validationError(Sale s) {
        if (s == null) return "NULL_RECORD";
        if (s.eventId() == null || s.eventId().isBlank()) {
            return "MISSING_EVENT_ID";
        }
        if (s.sku() == null ||
            !Set.of("PEN", "BOOK").contains(s.sku())) {
            return "UNKNOWN_SKU";
        }
        if (s.quantity() <= 0L) return "INVALID_QUANTITY";
        if (s.unitPriceVnd() < 0L) return "INVALID_PRICE";
        if (s.occurredAt() == null) return "MISSING_EVENT_TIME";
        try {
            Math.multiplyExact(s.quantity(), s.unitPriceVnd());
        } catch (ArithmeticException ex) {
            return "AMOUNT_OVERFLOW";
        }
        return null;
    }

    public static void main(String[] args) {
        Instant t0 = Instant.parse("2026-11-01T10:00:00Z");
        List<Sale> input = List.of(
            new Sale("E-01", " pen ", 2, 5_000, t0),
            new Sale("E-02", "BOOK", 1, 20_000, t0.plusSeconds(1)),
            new Sale("E-03", "PEN", 3, 5_000, t0.plusSeconds(2)),
            new Sale("E-02", "BOOK", 1, 20_000, t0.plusSeconds(1)),
            new Sale("E-04", "BOOK", 2, 20_000, t0.plusSeconds(4)),
            new Sale("E-05", "PEN", 1, 5_000, t0.plusSeconds(5)),
            new Sale("E-06", "PEN", -1, 5_000, t0.plusSeconds(6)),
            new Sale("E-01", "PEN", 4, 5_000, t0),
            new Sale("E-07", "BOOK", 1, 20_000, t0.plusSeconds(8))
        );

        // Step 1: normalize/validate; dedup before aggregate.
        Map<String, Sale> firstById = new LinkedHashMap<>();
        List<Issue> issues = new ArrayList<>();
        int duplicates = 0;
        for (int i = 0; i < input.size(); i++) {
            Sale sale = normalize(input.get(i));
            String error = validationError(sale);
            if (error != null) {
                issues.add(new Issue(i + 1, error));
                continue;
            }

            Sale first = firstById.putIfAbsent(
                sale.eventId(), sale);
            if (first != null) {
                if (first.equals(sale)) {
                    duplicates++;
                } else {
                    issues.add(new Issue(
                        i + 1, "EVENT_ID_CONFLICT"));
                }
            }
        }
        List<Sale> accepted = List.copyOf(firstById.values());

        // Step 2: fold each event into per-key state.
        Map<String, Metric> stateBySku = new TreeMap<>();
        Metric runningAll = null;
        for (Sale sale : accepted) {
            Metric delta = Metric.of(sale);
            Metric before = stateBySku.get(sale.sku());
            Metric nextGroup =
                before == null ? delta : before.plus(delta);
            Metric nextAll =
                runningAll == null ? delta : runningAll.plus(delta);

            // Compute both new values before replacing state.
            // On overflow, do not publish half-updated state.
            stateBySku.put(sale.sku(), nextGroup);
            runningAll = nextAll;
            System.out.printf(
                Locale.ROOT,
                "after=%s total=%d VND%n",
                sale.eventId(), runningAll.revenueVnd());
        }

        // Step 3: recompute via Stream API to cross-check.
        Map<String, Metric> recomputed = accepted.stream()
            .collect(Collectors.toMap(
                Sale::sku,
                Metric::of,
                Metric::plus,
                TreeMap::new
            ));

        Metric finalAll = stateBySku.values().stream()
            .reduce(Metric::plus)
            .orElseThrow(() ->
                new IllegalStateException("NO_ACCEPTED_SALES"));

        if (!stateBySku.equals(recomputed)
            || !finalAll.equals(runningAll)
            || input.size() !=
                accepted.size() + duplicates + issues.size()
            || accepted.size() != 6
            || duplicates != 1 || issues.size() != 2
            || !new Metric(3, 6, 30_000, 5_000, 15_000)
                .equals(stateBySku.get("PEN"))
            || !new Metric(3, 4, 80_000, 20_000, 40_000)
                .equals(stateBySku.get("BOOK"))
            || finalAll.events() != 6
            || finalAll.units() != 10
            || finalAll.revenueVnd() != 110_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        // Step 4: publish only after reconciliation succeeds.
        stateBySku.forEach((sku, m) ->
            System.out.printf(
                Locale.ROOT,
                "%s events=%d units=%d revenue=%d"
                    + " min=%d max=%d avg=%s%n",
                sku, m.events(), m.units(),
                m.revenueVnd(), m.minLineVnd(), m.maxLineVnd(),
                m.averageLineVnd().toPlainString())
        );
        System.out.printf(
            Locale.ROOT,
            "input=%d accepted=%d duplicates=%d quarantined=%d%n",
            input.size(), accepted.size(), duplicates, issues.size());
        System.out.printf(
            Locale.ROOT,
            "all events=%d units=%d revenue=%d avg=%s%n",
            finalAll.events(), finalAll.units(),
            finalAll.revenueVnd(),
            finalAll.averageLineVnd().toPlainString());
        issues.forEach(issue ->
            System.out.printf(
                Locale.ROOT, "issue.row=%d reason=%s%n",
                issue.rowNo(), issue.reasonCode()));
        System.out.println("recomputedStateCheck=PASS");
    }
}
~~~

Run:

~~~bash
javac AccumulatedStateDemo.java
java AccumulatedStateDemo
~~~

Expected output:

~~~text
after=E-01 total=10000 VND
after=E-02 total=30000 VND
after=E-03 total=45000 VND
after=E-04 total=85000 VND
after=E-05 total=90000 VND
after=E-07 total=110000 VND
BOOK events=3 units=4 revenue=80000 min=20000 max=40000 avg=26666.67
PEN events=3 units=6 revenue=30000 min=5000 max=15000 avg=10000.00
input=9 accepted=6 duplicates=1 quarantined=2
all events=6 units=10 revenue=110000 avg=18333.33
issue.row=7 reason=INVALID_QUANTITY
issue.row=8 reason=EVENT_ID_CONFLICT
recomputedStateCheck=PASS
~~~

### 7.2. Why Use an Immutable `Metric`?

Each `plus()` call returns a **new** `Metric`, without mutating old state during computation. Benefits:

- Easy to reason about updates as a function from two input values to one result.
- `nextGroup` and `nextAll` can both be computed before swapping values in the Map.
- When `Math.addExact` detects overflow during an addition, the old state object is not left corrupted.
- Associativity of the merge operation can be unit-tested cleanly within the supported numeric domain.

This provides **in-memory fault control**, not a database or sink transaction. If writing externally mid-loop, using immutable records alone **does not guarantee** rollback or exactly-once behavior.

### 7.3. `Metric.plus()` Can Merge Partial State

For per-SKU state:

~~~java
Metric merged = partialA.plus(partialB);
~~~

Provided the two branches processed **disjoint event sets** under the same unit contract, `merged` accurately represents their combined sum. This property underpins partial aggregation in distributed batch processing.

**Never directly combine `averageLineVnd()` from separate branches.** `Metric` stores `revenueVnd` and `events`, allowing the correct weighted average to be computed after merging.

### 7.4. Limitations of the Demo Code

- This is a **finite batch**; `LinkedHashMap` and `TreeMap` live solely in RAM and do not checkpoint or deduplicate across restarts.
- Input records already carry `Instant` and `long`; real data must be decoded, parsed, and schema/unit-validated first.
- `eventId` is assumed unique across both SKUs; if each source maintains its own ID namespace, construct an appropriate composite key.
- Comparing `Sale` objects to detect replays checks all fields, including event time. If delivery metadata such as `receivedAt` varies, exclude it from business-payload comparison.
- This scenario assumes **independent SALE events with non-negative amounts**. Refunds/corrections require separate business rules rather than arbitrary sign flips or ad-hoc handling.
- The `issues` list keeps only row numbers and reason codes in RAM; production requires durable storage, source references, access control, and error-handling lifecycles.
- Output prints to the console after reconciliation; production must coordinate sink writes, versioning, retries, and idempotency.
- The program contains no event-time window state; the next section outlines what must be added.

## 8. Deduplication, Event Corrections, and Aggregation Overflow

### 8.1. A Replay Is a Delivery, Not a New Contribution

If `E-02` is redelivered verbatim, the **delivery count** rises while the **unique business event count** stays unchanged. Because addition is not idempotent, replays must be handled **before** the update step:

~~~text
First arrival E-02 → accepted → BOOK +20,000
Replay E-02        → duplicate → BOOK +0
~~~

"+0" here means **skipping the update entirely**, not inserting a zero-amount transaction. Merely feeding `amount=0` into state would increment `events` and skew the average.

### 8.2. Same Key with Different Payload Needs a Correction Rule

`E-01` initially had quantity 2; later, the same ID arrived with quantity 4. There are at least two possibilities:

1. **Conflicting emission:** quarantine `EVENT_ID_CONFLICT` and investigate.
2. **Authoritative correction:** require `revision` or `correctionOf`, replacement rules, and reconciliation against prior impact.

If a contributed amount is revised from 10,000 to 20,000 VND, an event-driven update model might apply:

\[
\Delta=20000-10000=10000\ \text{VND}
\]

However, applying deltas works only when the source confirms it is a **valid revision of the same event**, state retains the old value, and the replacement is applied exactly once. Adjustments to `min`, `max`, `distinct count`, or percentiles require care: subtracting sums is **not enough** to restore every statistic.

For example, if the current minimum is 5,000 VND and the record that produced it is retracted, you cannot derive the new minimum from a **single min scalar** without additional state or historical recomputation.

### 8.3. Overflow During Updates

Individual events may have `quantity × price` fitting inside `long`, yet the group's cumulative revenue still overflows `long` as events accumulate. Check at **both boundaries**:

~~~java
long line = Math.multiplyExact(quantity, price);
long nextTotal = Math.addExact(currentTotal, line);
~~~

If an aggregate overflows:

- Do not silently drop the last event to fit the bound.
- Do not publish wrapped-around state.
- Consider `BigInteger` for totals or adjust the numeric type contract.
- Report **aggregation errors** separately from single-record validation errors.

In parallel processing, merge orders can vary. With large positive and negative numbers, an intermediate sum may overflow even though the final total fits in `long`; to avoid order dependence, accumulate in a wider type and narrow with checked conversion at the destination.

## 9. State in Streaming: Windows and Late Data

For continuous streams, "total revenue since startup" can grow without bound. Instead, businesses usually want:

- **Windowed totals** every 5 minutes / 1 hour / daily.
- **Continuous per-entity totals** with controlled state and retention.
- **Session totals** with a defined inactivity gap.

Example half-open event-time windows:

\[
[10{:}00,10{:}05),\quad[10{:}05,10{:}10)
\]

State can be keyed by:

~~~text
key = (sku, windowStart, windowEnd)
state = (events, units, revenueVnd, minAmount, maxAmount)
~~~

### 9.1. Event Time Differs from Processing Time

A transaction occurred at **10:04** but arrived at **10:08**:

- Using **event time**, it belongs to window **[10:00,10:05)**.
- Using **processing time**, it would be counted into a later window.

Time-bucketing rules must be locked down in the contract, never left to individual workers' discretion.

~~~mermaid
flowchart TD
    A["Event with eventTime"] --> B["Validate eventTime + dedup"]
    B --> C["Compute windowId"]
    C --> D["Lookup state (sku, windowId)"]
    D --> E["Update metric"]
    E --> F{"Allowed to publish window?"}
    F -->|Provisional| G["Upsert PROVISIONAL + version"]
    F -->|Ready to finalize| H["Upsert FINAL + version"]
    B -->|Late past policy| I["Late-event policy / quarantine"]
~~~

### 9.2. Watermarks and Allowed Lateness

A **watermark** estimates event-time progress across the stream; it is **not an absolute guarantee** that all older events have arrived.

Contracts must specify:

| Topic | Question to Answer |
| --- | --- |
| **Window** | Tumbling, sliding, or session? What timezone governs `[start,end)` boundaries? |
| **Watermark** | Which sources/partitions drive it; how are idle sources handled? |
| **Allowed lateness** | Until what threshold are late events still allowed to amend a window? |
| **Revision** | When a late event arrives, emit updates/upserts/retractions or hold for a final emit? |
| **State retention** | When are `(sku,window)` and related dedup state evicted? |
| **Late beyond policy** | Drop per contract, quarantine, or require batch backfill? |

If a window already published 100,000 VND and receives another valid 10,000 VND event, never emit **110,000 as an additive record** if downstream consumers sum published outputs. The sink must interpret it as a **replacement version** of `(sku,window)`, or receive an explicit **delta** under a different contract.

### 9.3. TTL Is a Trade-Off Between Memory and Correctness

Per-key and window state must be retained long enough to handle retries, late arrivals, or committed backfills. If evicted too early:

- A replay can be counted as a brand-new event.
- A window whose state was evicted cannot be updated accurately.
- A correction may lack the previous value needed to compute a delta.

Keeping all state forever is also impractical for unbounded streams. You can combine **TTL + checkpoints + durable storage + sink idempotency**, while explicitly documenting which layer guards correctness up to which point.

## 10. State, Checkpointing, and Exactly-Once in Distributed Systems

A single record typically touches at least three targets:

1. **Source read progress:** offsets/checkpoints tracking how far we have read.
2. **Internal state:** per-key metrics and seen dedup entries.
3. **External results:** databases, report tables, downstream messages.

If these three are uncoordinated, a crash can lose results or apply them twice.

### 10.1. Crash After Updating State/Sink Before Checkpointing

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant C as Consumer
    participant S as Sink
    P->>C: E-01
    C->>C: state PEN += 10,000
    C->>S: Write PEN=10,000
    S-->>C: Write succeeded
    Note over C: Crash before checkpoint/ack
    P->>C: Replay E-01
    C->>C: Restored state may not know E-01
    C->>S: Risk of double-counting if write is non-idempotent
~~~

**Checkpointing state** does not by itself prove the sink achieved exactly-once writes. When recovering from a crash, ensure:

- Checkpoints and source offsets are consistent with saved state.
- Per-key dedup relies on durable state across the replay horizon.
- Sinks write via **upsert/versioning**, unique constraints, or suitable transactions.
- If the sink receives **deltas** instead of **snapshot values**, each change needs explicit idempotency.
- If using a transactional sink, verify how transactions coordinate with source progress and state per the framework's guarantees.

The term **"exactly-once"** must always state its **scope**: exactly-once in internal processing, in the state store, or in final business effects? Java Collections and the Stream API themselves **provide neither checkpointing nor exactly-once delivery to external sinks**.

### 10.2. Keyed State Across Multiple Workers

In distributed systems, records sharing the same `sku` typically route to the **same state partition** or combine through a well-defined protocol:

| Concern | Design Requirement |
| --- | --- |
| **Partition key** | Choose a key matching the grouping goal; normalize before partitioning |
| **Keyed state** | Each key has a coordinated update owner or concurrency-safe store |
| **Partial aggregate** | Merge via compatible functions over non-overlapping data |
| **Rebalance** | Migrate state safely when scaling workers up or down |
| **Hot key** | High-volume SKUs can overload a single partition |
| **Backpressure** | When state store/sink slows down, throttle sources or bound buffers |
| **Checkpoint/recovery** | State, dedup, and offsets recover consistently |
| **Version/contract** | All workers share identical unit, key, and window definitions |

Never split records of the same key across two workers, give **each worker its own `HashMap`**, and pretend that forms global state. Proper partitioning or fan-in is required.

### 10.3. Hot Keys, Large State, and Backpressure

State entry count typically scales as:

\[
N_{\mathrm{state}}\approx
N_{\mathrm{activeKeys}}\times
N_{\mathrm{activeWindowsPerKey}}
\]

This is an **estimate**, not an exact byte formula: keys, indexes, state backends, checkpoints, buffers, and replicas all add overhead.

If one SKU runs extremely hot, it can bottleneck even while other SKUs stay evenly distributed. Consider:

- **Local/partial aggregation** followed by merging, only when the merge is valid.
- Sub-key salting with fan-in for the same window/version, ensuring no double-counting.
- Queue/buffer quotas, backpressure, worker scaling, or tuning the state backend.
- Monitoring update latency, checkpoint duration, heap/GC, I/O, and consumer lag.

Adding workers **cannot fix** an order-dependent update on a single entity, nor does it solve missing, duplicate, or incompatible state.

## 11. Separating Internal State from Published Results

An accumulator may change thousands of times before a result is published. Distinguish:

- **Working state:** mutable/active state being updated, possibly still awaiting pending data.
- **Snapshot:** state captured at a defined offset, batch, or window boundary.
- **Provisional result:** interim output subject to future revisions.
- **Final result:** output marked finalized per contract—though not necessarily immune to backfills if business rules allow historical corrections.

Example sink payload:

~~~json
{
  "sku": "PEN",
  "windowStart": "2026-11-01T10:00:00Z",
  "windowEndExclusive": "2026-11-01T10:05:00Z",
  "version": 3,
  "status": "PROVISIONAL",
  "events": 3,
  "units": 6,
  "revenueVnd": 30000,
  "sourceCheckpoint": "partition-2:offset-240"
}
~~~

This is an **illustrative result shape**, not a mandatory framework schema. The key point is including fields that state **which key/period this belongs to, what source boundary it covers, which version it represents, and whether readers may treat it as final**.

### 11.1. Upserting Snapshots vs. Appending Deltas

| Write Mode | Meaning | Requirements |
| --- | --- | --- |
| **Upsert snapshot** | Replaces the current total for `(key,window)` | Version and idempotency so old writes never overwrite newer ones |
| **Append delta** | Emits incremental changes in amount or count | Unique delta ID, exactly-once delivery, order checks if required |
| **Append-only final** | One final record per `(key,window)` | Never publish prematurely; backfills require explicit rules |

If consecutive events emit `PEN=10000` and then `PEN=25000`, and downstream **adds both snapshots together**, it arrives at 35,000 when true state is 25,000. **The sink contract must explicitly state whether emitted records are snapshots or deltas.**

### 11.2. When to Recompute Instead of Applying Deltas

Some statistics update easily via deltas (`count`, `sum`), while others are hard to adjust after retracting a record (`min`, `max`, distinct, p95). If the business allows corrections, consider:

- Retaining raw records within a window to **recompute**.
- Maintaining auxiliary state such as value multisets/counters.
- Using sketches that support deletions/retractions, if the framework and algorithm carry suitable guarantees.
- Allowing corrections within a horizon, followed by versioned batch backfills.

Not every aggregation has an **inverse operation** capable of cleanly undoing a contribution.

## 12. Testing Accumulation and Reconciliation

### 12.1. Per-Event Invariants

For valid, non-negative SALE events:

1. Group `events` increases by **exactly 1** for each newly accepted event.
2. `units` increases by `quantity`.
3. `revenueVnd` increases by `quantity × unitPriceVnd`.
4. `minLineVnd` never increases when adding elements; `maxLineVnd` never decreases.
5. Verbatim replays **do not mutate any state**.
6. Invalid records **never enter the accumulator**.
7. When every event belongs to one SKU, the sum of revenue across SKUs equals the sum of revenue across all accepted events.

In domains with refunds or non-monotonic operations, some invariants shift: revenue can decrease, min/max may require recomputation, and counts may vary by event type. Tests must mirror the **actual contract** rather than forcing non-negative SALE invariants onto every stream.

### 12.2. Scenarios to Test

| Scenario | Expected Outcome |
| --- | --- |
| Empty batch | No per-SKU state; never divide average by 0 |
| Single SKU, single event | State initialized from the first contribution |
| Interleaved SKUs | Each state receives only records matching its key |
| Exact duplicate record | Does not increase count/units/revenue |
| Same ID with different payload | Conflict quarantined; no unversioned overwrite |
| `quantity=0` or negative when positive required | Flagged invalid; excluded from metrics |
| Each line fits `long`, multi-line sum overflows | Throws error; never publishes wrapped-around state |
| Averaging groups of different sizes | Merges `(sum,count)`, never averages averages |
| Reordering independent events | Final sum/count/min/max remain identical within valid domain |
| Swapping `SET` and `ADD` | State diverges; enforces per-key ordering |
| Two disjoint partitions | Partial merge equals direct full aggregation |
| Same eventId across two partitions | Cross-partition dedup before or during merge |
| Retry after crash | Same event never applied twice at sink |
| Late event for same window | Version/result updated per allowed lateness |
| State eviction via TTL | Replay/correction behavior honors retention contract |
| Scaling workers up/down | State migrated/restored without omissions |
| High load on a hot key | Monitor lag, state size, backpressure, and fan-in |

### 12.3. Operational Metrics

| Metric | Meaning |
| --- | --- |
| `input_count`, `accepted_count` | Input scope and contributing event count |
| `duplicate_count`, `conflict_count` | Replays and key conflicts |
| `invalid_count_by_reason` | Data quality prior to state updates |
| `active_keys`, `active_windows`, `state_bytes` | Current state footprint |
| `state_update_duration_p95` | Per-update processing latency |
| `aggregate_overflow_count` | Aggregates exceeding representable bounds |
| `checkpoint_duration`, `recovery_time` | State recovery capability |
| `consumer_lag`, `backpressure_events` | Whether processing keeps pace with sources |
| `late_event_count`, `revision_count` | Report churn caused by late arrivals |
| `sink_upsert_failure`, `idempotency_conflict_count` | Risk of missing or duplicate publication |
| `reconciliation_mismatch_count` | Detects divergence between output state and accepted-data totals |

**Reconciliation note:** compare counts across the **same batch/window, rule version, and snapshot state**. Comparing cumulative `accepted_count` across retries against `input_count` from a different offset range does not by itself prove data loss.

## 13. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`map()` and `reduce()` are both stateless." | `map` is usually per-record; `reduce` folds multiple records into state. |
| "Running total and final total are identical at all times." | Running total is intermediate step-by-step state; final total binds to a completed scope. |
| "The average of two averages is the overall average." | Only if group weights/sizes match; merge `(sum,count)` instead. |
| "A single `min` scalar suffices to undo deletion of the minimum record." | No; extra state or recomputation is required. |
| "Addition is associative, so retries cannot double-count." | Associativity is not idempotency; replays still add again. |
| "Same `eventId` with different payload? Just keep the latest arrival." | Needs a correction/version contract or conflict quarantine. |
| "Two workers with separate `HashMap`s already form system-wide keyed state." | Partition routing, merging, and consistent checkpoints are required. |
| "`parallelStream()` is safe with a shared mutable `HashMap`." | Side effects on non-thread-safe Maps fail; use proper collectors or synchronized design. |
| "Every stateful operation can be merged arbitrarily." | `SET/ADD`, last-write-wins, and sessions are order-dependent. |
| "Checkpointing state guarantees exactly-once in the database." | Sink, source offsets, and state must coordinate via a supported mechanism. |
| "If only final values are emitted, versioning is unnecessary." | Late events, backfills, and corrections can still revise outputs; define a publishing contract. |
| "`LongStream.sum()` always throws on overflow." | No; use exact reductions or wider numeric types. |
| "Keeping state forever avoids all bugs." | Consumes unbounded resources and still fails on wrong keys, multi-source replays, or sink errors. |
| "Expired TTL means old events are no longer valid." | TTL is only a state retention policy; lateness/replays are business decisions. |

## 14. Self-Check

### Questions

1. Describe \(S_{i+1}=f(S_i,e_{i+1})\) for per-SKU revenue state. Why is this **stateful** processing?
2. Three PEN events have amounts 10,000, 15,000, and 5,000 VND. What are the running totals after each event and the final total?
3. Branch A has 2 transactions totaling 30,000 VND; branch B has 1 transaction totaling 40,000 VND. What is the true combined average?
4. Why does associativity of addition not imply idempotency?
5. Two workers update the same SKU while sharing a duplicate event. Is simply adding their two partial totals valid?
6. Do `SET(100) → ADD(20)` and `ADD(20) → SET(100)` yield the same result? How does this affect partition design?
7. `Math.multiplyExact` guards line amounts. Why is `Math.addExact` still needed when aggregating per SKU and across the whole batch?
8. Can you obtain the running total after each event directly from the final result of `Stream.reduce()`?
9. When using an in-memory `Map<String,Metric>`, what can happen upon restarting before a checkpoint?
10. An event with event time 10:04 arrives at 10:08—which window should it enter under an event-time contract? What rules are needed to update already-published outputs?
11. A PEN result emits `10000`, then `25000`. Downstream sums both to 35,000. What type of bug is this?
12. The record that set `min=5000` is retracted. Why is keeping only `min=5000` insufficient to compute the new minimum?
13. Given the example batch with 9 arrivals—6 accepted, 1 duplicate, 2 invalid/conflict—what is the reconciliation equation and total revenue by SKU?
14. Why should you avoid sharing a mutable `HashMap` inside `parallelStream().forEach(...)`?

### Suggested Answers

1. For each event of SKU \(k\), read current state \(S_k\), add the amount to revenue, and update count/units; because the outcome depends on prior events, it is **stateful**.
2. **10,000 → 25,000 → 30,000 VND**, final total **30,000 VND**.
3. \((30000+40000)/(2+1)=23333.33\) VND; never take the unweighted mean of two averages when group sizes differ.
4. Because adding a contribution twice doubles its effect, even though regrouping additions does not change the mathematical sum.
5. **No**, if the same event was counted on both workers. Deduplication or a duplicate-preventing merge/sink contract is required.
6. **120 and 100**; you must preserve per-entity order/versions and never perform additive merges on order-dependent updates.
7. Because summing many lines can overflow `long` even when every individual line fits.
8. **Not directly.** `reduce` returns only the final value; producing the prefix sequence requires a scan, loop, or stateful operator.
9. Updated state can be lost and then **replays get applied a second time**; checkpoints, sources, and sinks must be coordinated.
10. Window **[10:00,10:05)**; watermarks, allowed lateness, state TTL, and explicit upsert/revision or late-event policies are required.
11. Downstream **summed two snapshots** instead of replacing the older one. A snapshot-vs-delta contract, versioning, and an idempotent sink are needed.
12. Because a single minimum scalar does not tell you the second-smallest element; extra data or structures are needed to recompute.
13. **9 = 6 + 1 + 2**; PEN **30,000 VND**, BOOK **80,000 VND**, grand total **110,000 VND**.
14. `HashMap` is not thread-safe for concurrent writes, and results can depend on execution scheduling. Use an appropriate collector/keyed partitioning and valid merge operations.

## Key Takeaways

- **Accumulation is updating state across multiple records**; define initial state, keys, update functions, emission timing, and invariants.
- **Retain enough state to merge properly:** averages need `(sum,count)`, while min/max and complex statistics need special care under edits or deletes.
- **Associativity and commutativity are not idempotency.** Replays can inflate totals; deduplicate or use duplicate-safe sinks.
- **Running totals depend on update order; final aggregates of associative/commutative operations can be order-independent.** `SET/ADD` states and versioned sequences must respect ordering.
- **Java Collections and the Stream API** express folds, `Map.merge`, `Collectors.toMap`, and `groupingBy` in batches, yet provide no built-in state checkpoints, backpressure, watermarks, or exactly-once guarantees.
- **Batch, streaming, and distributed pipelines** must add state backends, windows/TTL, late-event policies, checkpoints, retries, idempotency, overflow guards, and output reconciliation.

In **DATA_PROCESSING**, accumulating results is more than adding numbers. A trustworthy pipeline must track **which records contributed, under which key and period, how state evolved, when partial merges are safe, and how to recover and publish results without dropping or duplicating data**.
