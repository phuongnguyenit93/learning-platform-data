# Reconciling Counts, Aggregated Values, and End-of-Pipeline Invariants

## 1. A Successful Job Does Not Prove Accurate Results

In **DATA_PROCESSING**, pipelines read data, normalize, filter, transform, group, join, and aggregate via Java Collections, Stream API, or batch, streaming, and distributed frameworks. Beyond computation, pipelines manage state, time windows, backpressure, checkpoints, retries, and publication.

Suppose a job reports revenue by `(tenantId,region)`. Workers finish with zero exceptions, the sink writes cleanly, and the scheduler marks `SUCCESS`. Yet the job can still be wrong:

- A source partition was missed without any worker throwing an error.
- An event redelivered after a retry and was added a second time.
- Joining against a multi-version dimension turned one order into two rows.
- A zero-value order was dropped, leaving `sum` intact yet making `count` wrong.
- An aggregation step rounded `average` prematurely.
- Two workers applied different rules for choosing active revisions.
- A stale attempt overwrote a newly published correction report.
- Late events landed in the wrong event-time window.
- Source offsets committed while outputs existed only in RAM.

**Reconciliation** compares produced results against **contracts and required independent evidence**, rather than merely checking that code ran to completion. An **invariant** is a relationship that must always hold within a defined scope—for instance, total classified records equals total scanned records, or summed group counts equal eligible orders.

**An invariant holding over the wrong data subset is still insufficient.** If a reader skipped a partition before counting began, arithmetic equations over the remaining data can still balance perfectly. Therefore, this lesson always separates **internal consistency** from **source completeness**.

### 1.1. Objectives

After this lesson, learners will be able to:

1. Define **snapshot, source cut, rule version, and data grain** before comparing counts.
2. Build a non-overlapping `scanned/invalid/duplicate/filtered/eligible` ledger.
3. Verify `sum/count` by partition, group key, and global total.
4. Identify checks dependent on **join cardinality, revisions, nulls, windows, and currencies**.
5. Build a Java 17 example that catches errors instead of silently ignoring them.
6. Design quality gates, checkpoint/sink commits, and versioned outputs.
7. Test failures including missing parts, duplicate partials, replays, data drift, and late publication.

## 2. Five Dimensions of Result Guarantees

| Dimension | Question | Evidence Type |
| --- | --- | --- |
| **Completeness** | Were all mandatory inputs read? | Manifests, file/range/partition counts, offsets, checksums |
| **Uniqueness** | Was any business contribution counted twice? | Event IDs/entity keys, dedup state, commit registries |
| **Validity** | Where did invalid records go and why? | Validation rules, quarantine, reason codes |
| **Numeric consistency** | Do sums/counts conserve across groups and partitions? | Ledgers, aggregate state, reference calculations |
| **Publication consistency** | Do consumers read exact committed data, un-duplicated and non-stale? | Result versions, transactions, fencing, readbacks |

Streaming also adds **timeliness**: which event-time window, watermark, source cut, allowed lateness, and report version do results belong to? A report with accurate monetary sums tagged to the **wrong business day** is wrong.

Never compare `raw row count` to `aggregate row count` when they have different grains. One million orders producing ten regional summary rows does not mean 999,990 orders disappeared. Compare the **sum of group `count`s** against eligible orders when each order contributes to one group.

## 3. Reconciliation Contract: Freeze Before Running

Example contract:

| Field | Illustrative Value | Why Needed |
| --- | --- | --- |
| Job | `daily-confirmed-orders` | Defines computation |
| `businessDate` / `ZoneId` | `2026-11-29` / `Asia/Ho_Chi_Minh` | Exact business period |
| Event-time bounds | `[dayStart,nextDayStart)` | Prevents double counting at boundaries |
| `sourceSnapshotId` | `orders-2026-11-29-cut-0215` | Immutable input |
| `manifest` | `P0,P1,P2` | Verifies full partition coverage |
| `ruleVersion` | `confirmed-revenue-v3` | Filter/dedup/normalize rules |
| Input grain | One current state per `(tenantId,orderId)` | Prevents summing all revisions |
| Output grain | `(tenantId,region)` | One row per group |
| Money | `amountCents: long`, same currency | Exact addition |
| Invalid | Quarantine or block, with reason | Prevents silent drops |
| Duplicates | Select one current-state image | Prevents double counting |
| Output | Conditional commit after quality gate | Avoids partial tables |
| Late data | Separate correction/version | Distinct from technical input retries |

**Do not force this grain onto every source.** Reading immutable payment events keys uniqueness by `eventId`; two payments on one order are two valid events. Reading order changelogs requires selecting the **authoritative revision** or applying before/after deltas to build state before aggregating active order revenue.

### 3.1. Snapshot/Cut Is Part of Every Comparison

Example for the same business day:

~~~text
Cut A, 00:30: 9,800 orders observed
Cut B, 02:15: 9,930 orders observed
~~~

Both reports can be accurate if Cut B includes late-arriving data. Proper reconciliation follows:

- **Retry same cut/rule/reference version:** business results must match.
- **Different cut:** account for additions, edits/deletions, and publish a new version if needed.
- **Different rule version:** audit changes rather than mistaking them for technical retries.
- **Same cut yet different results:** verify whether inputs were truly immutable or sources/serializers/clocks drifted.

Never simply write a timestamp into YAML and call it a snapshot. The source must **genuinely support traceable cuts** or authoritative cursors/manifests.

## 4. Record Classification Ledger

Order processing for a snapshot:

~~~mermaid
flowchart TD
    A["Read all partitions per manifest"] --> B["Validate + normalize"]
    B -->|Invalid| I["INVALID / quarantine"]
    B -->|Valid| C["Dedup by authoritative grain"]
    C -->|Identical duplicate| D["DUPLICATE / no contribution"]
    C -->|Conflicting duplicate| X["CONFLICT / BLOCK"]
    C -->|Unique record| F["Filter per report rules"]
    F -->|Excluded from report| E["FILTERED"]
    F -->|Included in report| G["ELIGIBLE -> aggregate"]
    G --> H["Per-partition / global reconciliation"]
    H --> J["Quality gate -> publication"]
~~~

When every scanned record enters **exactly one terminal bucket**:

\[
R_{\mathrm{scanned}}
=R_{\mathrm{invalid}}+
 R_{\mathrm{duplicate}}+
 R_{\mathrm{filtered}}+
 R_{\mathrm{eligible}}.
\]

Because validation precedes deduplication:

\[
R_{\mathrm{valid}}
=R_{\mathrm{duplicate}}+
 R_{\mathrm{filtered}}+
 R_{\mathrm{eligible}}.
\]

These equations hold only under **those exact classification semantics**. If a system separates "late beyond grace" or "skipped by policy" into extra categories, add those terms or explicitly document hierarchical relationships. Never add **overlapping** metrics and claim row conservation.

### 4.1. Invalid Differs from Filtered

- `amountCents=-1` in our current-order example is defined as **INVALID**, because the contract permits only non-negative amounts.
- `status=CANCELED` with valid fields is **FILTERED**, not a data error.
- `amountCents=0` and `status=CONFIRMED` is **ELIGIBLE**: `sum` adds 0 while `count` increments by 1.
- An identical copy of an already-recorded current state is **DUPLICATE** if the contract coalesces copies.
- Two records sharing an entity key with differing payloads are not "safe duplicates." Without authoritative revisions, **BLOCK or quarantine conflicts**.

In refund flows, negative amounts can be valid contributions. Treating negatives as invalid belongs strictly to **this example's contract**; never copy that rule blindly to delta financial transactions.

### 4.2. Rejected Records Need Storage

When permitted to continue past bad records, persist `sourceId/partition/offset/rawId`, error type, rule version, timestamp, and a safe representation for investigation. For audit requirements, **quarantine must commit durably** before source checkpoints advance past the record. Never just `catch(Exception ignored)` and increment success counters.

When policy demands **zero invalid** (such as ledgers), even one invalid record may block publishing entirely even if remaining aggregations balance.

## 5. End-to-End Sample Dataset

We have a current-state snapshot across 3 partitions with **12 physical rows**. `rawId` identifies the source row, `OrderKey` is `(tenantId,orderId)`. R06 is an identical copy of R02 that must be coalesced.

| Part | rawId | Tenant | Order | Region | amountCents | Status | Branch |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| P0 | R01 | A | O01 | HCM | 1000 | CONFIRMED | ELIGIBLE |
| P0 | R02 | A | O02 | HN | 2000 | CONFIRMED | ELIGIBLE |
| P0 | R03 | A | O03 | HCM | 500 | CANCELED | FILTERED |
| P0 | R04 | A | O04 | HCM | -1 | CONFIRMED | INVALID |
| P1 | R05 | B | O01 | HN | 3000 | CONFIRMED | ELIGIBLE |
| P1 | R06 | A | O02 | HN | 2000 | CONFIRMED | DUPLICATE R02 |
| P1 | R07 | A | O05 | HCM | 0 | CONFIRMED | ELIGIBLE |
| P1 | R08 | B | O02 | HN | 4000 | CONFIRMED | ELIGIBLE |
| P2 | R09 | B | O03 | HCM | 1500 | CONFIRMED | ELIGIBLE |
| P2 | R10 | A | O06 | HN | 1000 | CONFIRMED | ELIGIBLE |
| P2 | R11 | B | O04 | HN | 2500 | CANCELED | FILTERED |
| P2 | R12 | A | O07 | HCM | 500 | CONFIRMED | ELIGIBLE |

### 5.1. Per-Partition Ledger

| Partition | Scanned | Invalid | Duplicate | Filtered | Eligible | Eligible Sum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 | 4 | 1 | 0 | 1 | 2 | 3000 |
| P1 | 4 | 0 | 1 | 0 | 3 | 7000 |
| P2 | 4 | 0 | 0 | 1 | 3 | 3000 |
| **Total** | **12** | **1** | **1** | **2** | **8** | **13000** |

Verification:

\[
12=1+1+2+8,\qquad
8=2+3+3,\qquad
13000=3000+7000+3000.
\]

To place R06 in P1's duplicate bucket, the example scans partitions in `P0→P1→P2` order. Production may route ownership by entity key or follow different source orders, yet must use deterministic rules. **Unique entity counts do not depend on partition order** for an identical snapshot; which partition gets tagged as holding the duplicate can depend on representative selection order.

### 5.2. Aggregates by GroupKey

| GroupKey | Contributing Rows | Sum | Count |
| --- | --- | ---: | ---: |
| (A,HCM) | R01, R07, R12 | 1500 | 3 |
| (A,HN) | R02, R10 | 3000 | 2 |
| (B,HCM) | R09 | 1500 | 1 |
| (B,HN) | R05, R08 | 7000 | 2 |
| **Total** | 8 orders | **13000** | **8** |

Overall average:

\[
\frac{13000}{8}=1625\ \text{cents/order}.
\]

Taking an **unweighted** average of the four regional averages yields a wrong number. To merge accurately, maintain intermediate `(sum,count)` pairs and divide only when needed and when count is nonzero.

## 6. Count Invariants Must Respect Grain

### 6.1. Between Raw and Eligible

When every physical record receives one terminal decision, the ledger forms a **partition** of inputs. Verify per partition and globally. An empty partition can be valid if the manifest says it is empty; never assume every `scanned=0` is an error.

### 6.2. Between Eligible and Groups

When each eligible record **belongs to exactly one group**:

\[
\sum_g count_g=R_{\mathrm{eligible}}.
\]

If a pipeline `explode`s records into multiple contributions, track `contributionCount` and verify `sum(group.count)=contributionCount`. Never compare directly against pre-explode record counts.

### 6.3. 1:N Joins Can Be Intentional or Bugs

For example, an order using three valid promotions produces three order–promotion join rows. If output counts **pairs**, three join rows are right. If output counts **unique orders**, calling `COUNT(*)` post-join triples the count.

Track `leftInputRows`, `rightInputRows`, `matchedPairs`, `unmatched`, `fanoutDistribution`, key uniqueness, and post-join grain. For `LEFT JOIN`, moving right-table filter predicates from `ON` to `WHERE` silently drops unmatched rows.

### 6.4. Versioned Data Must Not Sum All Snapshots

~~~text
DH01 v1: CONFIRMED, amount=100
DH01 v2: CONFIRMED, amount=130
DH01 v3: CANCELED
~~~

If reports track **current** values, DH01 contributes zero after v3. Summing `100+130` is wrong. Before grouping, build state by `OrderKey`, pick the right revision, or apply `-old/+new` deltas under proper transactions/checkpoints.

## 7. Value Invariants: Exact Sums by Unit and Group

For eligible set `E` and non-overlapping groups `G`:

\[
ExpectedSum=\sum_{r\in E}amount(r)
=\sum_{g\in G}GroupedSum_g.
\]

For non-overlapping, fully covering partitions `P`:

\[
ExpectedSum=\sum_{p\in P}PartialSum_p
=\sum_g GlobalSum_g.
\]

Check per **partition, tenant, currency, region, businessDate/window**, and globally where helpful. A bug shifting money from HCM to HN leaves **global sums unchanged** while corrupting regional numbers.

### 7.1. Why Checking Sums Alone Is Insufficient

- Dropping a record with amount=0: sum unchanged, count wrong.
- Dropping one 100 record while double-counting another 100 record: sum matches, uniqueness fails.
- Misallocating between two regions: global sum matches, per-region totals fail.
- Canceling one order and adding another of equal value: sum matches, counts and statuses differ.
- Reading cents as whole currency units: self-referential sum checks miss unit errors.

Combine **sums, counts, uniqueness, group coverage, source lineage, and independent references**.

### 7.2. Exact Arithmetic and Overflow

For money in the smallest integer unit of a single currency:

~~~java
long nextSum = Math.addExact(currentSum, amountCents);
long nextCount = Math.addExact(currentCount, 1L);
~~~

`Math.addExact` throws on `long` overflow instead of wrapping around. When totals exceed `long`, use `BigInteger`/`BigDecimal`. Across multiple currencies, **never add USD and VND directly**; group by currency or apply pinned FX rates/as-of versions.

### 7.3. Floating Point and Reproducibility

~~~java
double a = (1e16 + (-1e16)) + 1.0; // 1.0
double b = 1e16 + ((-1e16) + 1.0); // 0.0
~~~

`double` merge order alters rounding error. For scientific measurements, define tolerances by unit and calculation rules; for exact monetary sums, use integer cents or fixed-scale decimals. Never adopt an arbitrary "±1%" tolerance for financial audits.

### 7.4. Nulls and Other Aggregations

| Metric | State to Maintain | Notes |
| --- | --- | --- |
| `SUM(amount)` | Sum, scale, currency, null policy | Null does not default to 0 |
| `COUNT(*)` | Eligible row count | Rows with amount=0 still count |
| `COUNT(amount)` | Non-null amount count | May differ from `COUNT(*)` |
| `AVG(amount)` | Valid sum + count | Never average worker averages |
| Error rate | ErrorCount + TotalCount | Never take unweighted averages of rates |
| Distinct count | ID set / mergeable sketch | Never sum counts across overlapping sets |
| Min/max | Extremum, tie-breaker | Deletions of extrema need extra state |
| Top-K | K candidates + total comparator | Needs deterministic tie-breaker |

When the denominator is 0, averages/rates can be **undefined**. Never turn `0/0` into 0 unless the contract specifies that presentation explicitly.

## 8. Internal Consistency Differs from Source Completeness

Suppose a reader accidentally skips P2. The pipeline running on P0 and P1 satisfies:

~~~text
scanned = invalid + duplicate + filtered + eligible
sum(group.count) = eligible
sum(group.amount) = eligibleSum
~~~

Everything balances **over the read portion**, yet P2 is missing. Thus three verification layers are needed:

1. **Internal checks:** ledger conservation, sums/counts, zero overflows.
2. **Source coverage:** manifests, expected partition IDs, row counts, source offset ranges, checksums, snapshots/cuts.
3. **Independent reference:** reconciliation against authoritative sources or alternate computation paths to catch shared pipeline bugs.

Hashes/checksums catch differing files/ranges or transit corruption when canonicalization/encoding is pinned, yet **do not prove business data is accurate**. A valid-checksum manifest can hold duplicate rows, and a buggy join can yield a "stable" output checksum.

## 9. Java 17 Example: Ledger, Aggregation, and Quality Gate

The example runs inside **one JVM**, simulating the three source partitions from Section 5. It:

1. Validates `expectedPartitions` and rejects duplicate partition IDs.
2. Iterates partitions sorted by ID for deterministic representative selection.
3. Classifies every raw record into one bucket.
4. Halts if two differing images exist for the same current `OrderKey`.
5. Computes `eligibleSum/eligibleCount` and `GroupKey→Totals` via `Math.addExact`.
6. Verifies per-partition and global ledgers against expected groups.
7. Does not claim real sink transactions or source checkpoints.

### 9.1. Self-Contained Java 17 Code

~~~java
import java.util.*;

public final class ResultReconciliationExample {
    private ResultReconciliationExample() {}

    public enum Status { CONFIRMED, CANCELED }

    public record RawOrder(
            String rawId,
            String tenantId,
            String orderId,
            String region,
            long amountCents,
            Status status) {}

    public record Partition(
            String id, List<RawOrder> rows) {
        public Partition {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Blank partition ID");
            }
            rows = List.copyOf(Objects.requireNonNull(rows));
        }
    }

    public record Snapshot(
            String id,
            String ruleVersion,
            List<Partition> partitions) {
        public Snapshot {
            if (id == null || id.isBlank()
                    || ruleVersion == null || ruleVersion.isBlank()) {
                throw new IllegalArgumentException("Invalid snapshot");
            }
            partitions = List.copyOf(
                    Objects.requireNonNull(partitions));
        }
    }

    public record OrderKey(String tenantId, String orderId) {}
    public record GroupKey(String tenantId, String region) {}
    public record OrderValue(
            String region, long amountCents, Status status) {}

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            Objects.requireNonNull(other);
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    public record Counters(
            long scanned, long invalid, long duplicate,
            long filtered, long eligible, long eligibleSum) {

        public Counters plus(Counters other) {
            return new Counters(
                    Math.addExact(scanned, other.scanned()),
                    Math.addExact(invalid, other.invalid()),
                    Math.addExact(duplicate, other.duplicate()),
                    Math.addExact(filtered, other.filtered()),
                    Math.addExact(eligible, other.eligible()),
                    Math.addExact(eligibleSum, other.eligibleSum()));
        }

        public void checkConservation() {
            long classified = Math.addExact(
                    Math.addExact(invalid, duplicate),
                    Math.addExact(filtered, eligible));
            if (scanned != classified) {
                throw new IllegalStateException(
                        "Ledger does not conserve row counts");
            }
        }
    }

    public record PartitionResult(
            String id,
            Counters counters,
            Map<GroupKey, Totals> groups,
            List<String> invalidRawIds) {
        public PartitionResult {
            groups = Map.copyOf(groups);
            invalidRawIds = List.copyOf(invalidRawIds);
        }
    }

    public record Report(
            String snapshotId,
            String ruleVersion,
            List<PartitionResult> partitions,
            Counters counters,
            Map<GroupKey, Totals> groups) {
        public Report {
            partitions = List.copyOf(partitions);
            groups = Map.copyOf(groups);
        }
    }

    private static final Totals ZERO_TOTALS =
            new Totals(0L, 0L);
    private static final Counters ZERO_COUNTS =
            new Counters(0L, 0L, 0L, 0L, 0L, 0L);

    private static boolean nonBlank(String s) {
        return s != null && !s.isBlank();
    }

    private static boolean valid(RawOrder r) {
        return r != null
                && nonBlank(r.rawId())
                && nonBlank(r.tenantId())
                && nonBlank(r.orderId())
                && nonBlank(r.region())
                && r.amountCents() >= 0
                && r.status() != null;
    }

    private static final class PartBuilder {
        long scanned, invalid, duplicate;
        long filtered, eligible, sum;
        final Map<GroupKey, Totals> groups = new HashMap<>();
        final List<String> invalidIds = new ArrayList<>();

        void addEligible(RawOrder row) {
            eligible = Math.addExact(eligible, 1L);
            sum = Math.addExact(sum, row.amountCents());
            GroupKey group = new GroupKey(
                    row.tenantId(), row.region());
            groups.merge(
                    group, new Totals(row.amountCents(), 1L),
                    Totals::plus);
        }

        Counters freezeCounters() {
            return new Counters(
                    scanned, invalid, duplicate, filtered,
                    eligible, sum);
        }
    }

    private static void verifyAggregate(
            Counters counters,
            Map<GroupKey, Totals> groups) {
        counters.checkConservation();
        Totals observed = groups.values().stream()
                .reduce(ZERO_TOTALS, Totals::plus);

        if (observed.count() != counters.eligible()
                || observed.sumCents() != counters.eligibleSum()) {
            throw new IllegalStateException(
                    "Grouped sum/count contradict ledger");
        }
    }

    public static Report reconcile(
            Snapshot snapshot,
            Set<String> expectedPartitions) {

        Objects.requireNonNull(snapshot);
        Objects.requireNonNull(expectedPartitions);
        if (expectedPartitions.isEmpty()) {
            throw new IllegalArgumentException(
                    "Expected manifest is empty");
        }

        List<Partition> source =
                new ArrayList<>(snapshot.partitions());
        source.sort(Comparator.comparing(Partition::id));

        Set<String> actualIds = new HashSet<>();
        for (Partition part : source) {
            if (!actualIds.add(part.id())) {
                throw new IllegalStateException(
                        "Repeated partition " + part.id());
            }
        }
        if (!actualIds.equals(expectedPartitions)) {
            throw new IllegalStateException(
                    "Missing/unexpected source partitions");
        }

        // Current state must be unique per OrderKey.
        // Conflicting images must not arbitrarily pick last.
        Map<OrderKey, OrderValue> selected = new HashMap<>();
        List<PartitionResult> perPart = new ArrayList<>();
        Map<GroupKey, Totals> allGroups = new HashMap<>();
        Counters all = ZERO_COUNTS;

        for (Partition part : source) {
            PartBuilder b = new PartBuilder();
            for (RawOrder row : part.rows()) {
                b.scanned = Math.addExact(b.scanned, 1L);

                if (!valid(row)) {
                    b.invalid = Math.addExact(b.invalid, 1L);
                    b.invalidIds.add(
                            row == null ? "<null>"
                                    : String.valueOf(row.rawId()));
                    continue;
                }

                OrderKey key = new OrderKey(
                        row.tenantId(), row.orderId());
                OrderValue value = new OrderValue(
                        row.region(), row.amountCents(), row.status());

                OrderValue previous =
                        selected.putIfAbsent(key, value);
                if (previous != null) {
                    if (!previous.equals(value)) {
                        throw new IllegalStateException(
                                "Conflicting entity state: " + key);
                    }
                    b.duplicate = Math.addExact(
                            b.duplicate, 1L);
                    continue;
                }

                if (row.status() != Status.CONFIRMED) {
                    b.filtered = Math.addExact(
                            b.filtered, 1L);
                    continue;
                }

                b.addEligible(row);
            }

            Counters partCounters = b.freezeCounters();
            verifyAggregate(partCounters, b.groups);

            PartitionResult result = new PartitionResult(
                    part.id(), partCounters,
                    b.groups, b.invalidIds);
            perPart.add(result);

            all = all.plus(partCounters);
            for (var entry : result.groups().entrySet()) {
                allGroups.merge(
                        entry.getKey(), entry.getValue(),
                        Totals::plus);
            }
        }

        verifyAggregate(all, allGroups);
        return new Report(
                snapshot.id(), snapshot.ruleVersion(),
                perPart, all, allGroups);
    }

    private static RawOrder r(
            String id, String tenant, String orderId,
            String region, long cents, Status status) {
        return new RawOrder(
                id, tenant, orderId, region, cents, status);
    }

    private static Snapshot sample() {
        return new Snapshot(
            "orders-2026-11-29-cut-0215",
            "confirmed-revenue-v3",
            List.of(
                new Partition("P0", List.of(
                    r("R01","A","O01","HCM",1000,
                        Status.CONFIRMED),
                    r("R02","A","O02","HN",2000,
                        Status.CONFIRMED),
                    r("R03","A","O03","HCM",500,
                        Status.CANCELED),
                    r("R04","A","O04","HCM",-1,
                        Status.CONFIRMED))),
                new Partition("P1", List.of(
                    r("R05","B","O01","HN",3000,
                        Status.CONFIRMED),
                    r("R06","A","O02","HN",2000,
                        Status.CONFIRMED),
                    r("R07","A","O05","HCM",0,
                        Status.CONFIRMED),
                    r("R08","B","O02","HN",4000,
                        Status.CONFIRMED))),
                new Partition("P2", List.of(
                    r("R09","B","O03","HCM",1500,
                        Status.CONFIRMED),
                    r("R10","A","O06","HN",1000,
                        Status.CONFIRMED),
                    r("R11","B","O04","HN",2500,
                        Status.CANCELED),
                    r("R12","A","O07","HCM",500,
                        Status.CONFIRMED)))));
    }

    public static void main(String[] args) {
        Report report = reconcile(
                sample(), Set.of("P0","P1","P2"));

        System.out.println(
                "COUNTS=" + report.counters());

        report.partitions().forEach(part ->
                System.out.println(
                    part.id() + ": " + part.counters()
                    + ", invalidIds=" + part.invalidRawIds()));

        Comparator<GroupKey> keyOrder =
                Comparator.comparing(GroupKey::tenantId)
                          .thenComparing(GroupKey::region);

        report.groups().entrySet().stream()
                .sorted(Map.Entry.comparingByKey(keyOrder))
                .forEach(e -> System.out.println(
                        e.getKey() + " => " + e.getValue()));

        Map<GroupKey, Totals> expected = Map.of(
                new GroupKey("A", "HCM"),
                    new Totals(1500, 3),
                new GroupKey("A", "HN"),
                    new Totals(3000, 2),
                new GroupKey("B", "HCM"),
                    new Totals(1500, 1),
                new GroupKey("B", "HN"),
                    new Totals(7000, 2));

        Counters c = report.counters();
        if (c.scanned() != 12
                || c.invalid() != 1
                || c.duplicate() != 1
                || c.filtered() != 2
                || c.eligible() != 8
                || c.eligibleSum() != 13000
                || !report.groups().equals(expected)) {
            throw new AssertionError(
                    "Reference reconciliation failed");
        }

        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

### 9.2. Expected Output

~~~text
COUNTS=Counters[scanned=12, invalid=1, duplicate=1, filtered=2, eligible=8, eligibleSum=13000]
P0: Counters[scanned=4, invalid=1, duplicate=0, filtered=1, eligible=2, eligibleSum=3000], invalidIds=[R04]
P1: Counters[scanned=4, invalid=0, duplicate=1, filtered=0, eligible=3, eligibleSum=7000], invalidIds=[]
P2: Counters[scanned=4, invalid=0, duplicate=0, filtered=1, eligible=3, eligibleSum=3000], invalidIds=[]
GroupKey[tenantId=A, region=HCM] => Totals[sumCents=1500, count=3]
GroupKey[tenantId=A, region=HN] => Totals[sumCents=3000, count=2]
GroupKey[tenantId=B, region=HCM] => Totals[sumCents=1500, count=1]
GroupKey[tenantId=B, region=HN] => Totals[sumCents=7000, count=2]
RECONCILIATION=PASS
~~~

### 9.3. Meaning of the Code's Quality Checks

- **Row conservation:** every `scanned` record terminates in one of the four states. Any branch forgetting a counter is caught.
- **Group conservation:** `sum(group.count) = eligible` and `sum(group.sum)=eligibleSum` per partition and across the whole snapshot.
- **Source manifest:** missing P2 or repeating P1 is rejected even when internal counts still balance.
- **Current-state uniqueness:** conflicting content for the same entity is blocked; identical copies coalesce.
- **Source evidence:** `invalidIds` illustrates tying raw records to exclusion reasons.
- **Reference:** expected groups derive independently from the example table, catching errors that swap amounts across groups without altering grand totals.

**Limitations:** a global `HashMap` for dedup grows large and is non-distributed; production partitions by entity key or uses uniqueness-enforced current-state sources. `invalidIds` sits in RAM rather than durable quarantine. The code omits source offsets, sinks, checkpoints, transactions, currency metadata, joins, and time windows.

## 10. Batch: Manifests and Per-Partition Partials

For finite batches, freeze a manifest:

~~~yaml
run:
  job: daily-confirmed-orders
  business_date: "2026-11-29"
  snapshot_id: orders-2026-11-29-cut-0215
  rule_version: confirmed-revenue-v3
  expected_partitions: [P0, P1, P2]
partial:
  partition_id: P1
  attempt_id: attempt-2
  scanned: 4
  invalid: 0
  duplicate: 1
  filtered: 0
  eligible: 3
  eligible_sum_cents: 7000
  status: VALIDATED_NOT_PUBLISHED
~~~

This structure is illustrative, not a standard schema of any specific engine. Each partial needs `snapshotId`, `partitionId`, and `ruleVersion`, plus checksums/manifests or range coverage.

### 10.1. Retrying the Same Partition Is Not a New Contribution

If worker A writes partial P1 and dies before ACK, the scheduler reruns P1. Worker B produces a partial with identical figures. The reducer must never do:

~~~text
P1 attempt-1: (sum=7000, count=3)
P1 attempt-2: (sum=7000, count=3)
Wrong: summed to (sum=14000, count=6)
~~~

Select **one committed partial** for logical key `(job,sourceSnapshot,partitionId,ruleVersion)`. Attempt IDs support staging and retry reconciliation rather than creating new business obligations. Enforce selection via transactions, conditional commits, or verified engine protocols.

### 10.2. Staging, Quality Gates, and Publishing

1. Freeze snapshot/source cut, rule/reference versions, and required manifest.
2. Each partition processes into **attempt-scoped staging**, recording input counts, output count/sum, checksums, and errors.
3. Confirm each partition has **one chosen partial** matching the exact source cut and rules.
4. Verify ledgers, row coverage, contribution grain, and group counts/sums.
5. Compare against control totals or independent references if required.
6. Only upon PASS, publish the complete output via authoritative commit/version.
7. Store the reconciliation report with result version/commit ID and sink readback proof.
8. On FAIL, **never** publish FINAL; retain staging and lineage for investigation.

A scheduler marking a job `SUCCESS` does not substitute for steps 3–7. A sink may ACK a few written files while the report still lacks remaining files/partitions.

## 11. Streaming: Reconciling at a Consistent Boundary

Continuous streams have no finite "final total of all events." Reconciliation must pick:

- A committed `source offset range` or micro-batch.
- An `event-time window` and explicit watermark/grace policy.
- A `snapshot/version` of keyed current state.
- A `checkpoint epoch` aligning source positions and operator state.
- A `PRELIMINARY/FINAL/CORRECTION` result version.

### 11.1. Incremental Updates and Retractions

If DH01 in HCM changes from 10000 to 13000:

\[
\Delta sum= -10000 + 13000 = +3000,\quad
\Delta count=0
\]

while the order stays active. If it moves from HCM → HN:

\[
HCM: (-oldAmount,-1),\qquad
HN: (+newAmount,+1).
\]

If canceled, retract the old contribution and preserve tombstones/version guards per retention. Final reconciliation compares current entity states against aggregate state—**never** summing update events as if every update were a new order.

### 11.2. Watermarks Differ from Offsets

- `source offset` indicates which source data was read/committed.
- `checkpoint` saves consistent state and source positions for recovery.
- `watermark` signals event-time progress allowing windows to emit/evict per policy.

An event at a newer offset can still belong to an older event-time window. Once the watermark crosses the allowed-lateness cutoff, events go to side outputs, quarantine, or corrections per contract. Never push watermarks ahead merely because queue lag is high.

### 11.3. Comparing Two Aggregates at Unaligned Points

One worker reached offset 1200 while another reached 900. Sampling counters right then and comparing against a source snapshot frozen at offset 1200 **on both partitions** shows spurious mismatches even when the pipeline runs cleanly. Use **consistent cuts/checkpoints** or snapshot reads sharing the same epoch/source positions.

## 12. Distributed Execution: Full Coverage, Zero Overlap, and Fencing

With `D` as the snapshot's eligible set and `D_p` belonging to partition p:

\[
D=\bigcup_{p\in P}D_p,\quad
D_p\cap D_q=\varnothing\ (p\ne q).
\]

Then:

\[
GlobalCount_g=\sum_p PartialCount_{p,g},
\quad
GlobalSum_g=\sum_p PartialSum_{p,g}.
\]

**Associative addition is not idempotent.** \(S+S \ne S\) for nonzero S. Hence mathematically sound merges still fail when adding two retry copies.

### 12.1. When Scaling Worker Counts

If P1 splits into P1a/P1b on scale-out, ensure **the two new parts cover P1 exactly without overlapping**. Never merge an old partial P1 together with P1a/P1b when they cover overlapping rows. Manifests/partition generations must participate in reconciliation.

### 12.2. Stale Owners Coming Back Alive

Worker A holds lease/epoch 41 and pauses. Worker B takes epoch 42 and commits. A wakes up and writes its stale output. Even though A's ledger balances internally, it **no longer owns publish authority**. Sinks/state stores or commit layers need fencing/conditional versioning to reject deposed writers.

### 12.3. Hot Keys and Partial Sums

If one region carries 90% of events, local pre-aggregation cuts shuffle traffic. Yet never split revisions of the same entity across uncoordinated owners. Protect dedup/state by `OrderKey` before emitting deltas/aggregates by `GroupKey`.

## 13. Correctness, Freshness, and SLAs Are Separate Metrics

A result with accurate numbers published at 04:00 instead of before 03:00 **breaks SLA**. A result published on time from an incomplete upstream snapshot **breaks completeness**.

| Property | Check |
| --- | --- |
| Correctness | Are sums/counts/grain/rules accurate? |
| Completeness | Are all source partitions and cuts included? |
| Freshness | Which checkpoint/source watermark was reached? |
| Timeliness | Published within deadline? |
| Availability | Can consumers read the committed version? |
| Reproducibility | Do retries on the same snapshot/rules yield identical results? |

If broker retention expired for segments needed during recovery after downtime, a balanced ledger over remaining readable rows does not prove complete inputs. Report **unable to recover completely** and trigger backfill from an authoritative source or blocker workflow.

## 14. Quality Gates and Acceptance Thresholds

| Check | Recommended Action |
| --- | --- |
| Missing mandatory partition | BLOCK publish |
| Imbalanced ledger | BLOCK, inspect error branches |
| `sum(group.count) != eligible` | BLOCK |
| `sum(group.sum) != eligibleSum` | BLOCK |
| Same-payload duplicate deduped | Record metric, may PASS |
| Conflicting same current entity | Deliberate BLOCK/quarantine |
| Invalid records in input | Per rule: BLOCK or WARN+durable quarantine |
| Event arriving within grace | Update window and publish per rule |
| Event beyond grace | Side output or correction |
| `double` drift within contracted tolerance | May PASS for suitable measurement domains |
| Writer uses older result version | Reject commit |
| Job past deadline | Flag separate SLA fail/warning |

**Never slap an arbitrary mismatch percentage onto strict invariants.** "Accept 1% missing partitions" can wipe out 90% of revenue if the largest partition dropped. In finance, even one unit off may require BLOCK; in statistical telemetry, tolerances may differ yet must follow approved policies.

When computing `invalidRate=invalid/scanned` with `scanned=0`, dividing by zero is **undefined**. An empty partition may be valid per manifest; if the source expected records, zero requires investigation.

## 15. Reconciliation Metadata and Operational Metrics

A reconciliation report:

~~~yaml
reconciliation:
  job_id: daily-confirmed-orders
  business_date: "2026-11-29"
  input_snapshot_id: orders-2026-11-29-cut-0215
  manifest_version: manifest-42
  rule_version: confirmed-revenue-v3
  result_version: 7
  expected_partitions: 3
  committed_partitions: 3
  scanned_rows: 12
  invalid_rows: 1
  duplicate_rows: 1
  filtered_rows: 2
  eligible_rows: 8
  eligible_sum_cents: 13000
  aggregate_sum_cents: 13000
  aggregate_group_count_sum: 8
  failed_invariants: []
  publication_status: VALIDATED_NOT_PUBLISHED
~~~

`VALIDATED_NOT_PUBLISHED` means checks passed, **not** that the sink committed. On publish, record `commitId, publishedAt, ownerEpoch` or matching proof plus consumer readback verification.

| Metric | Meaning |
| --- | --- |
| `source_partitions_expected/seen/committed` | Coverage |
| `source_rows_expected/scanned` | Reader omissions? |
| `invalid/duplicate/filtered/eligible_count` | Why did counts change? |
| `quarantine_persisted_count` | Were error records preserved? |
| `eligible_sum_by_currency` | Accepted monetary total |
| `group_count_diff` / `group_sum_diff` | Per-group discrepancies |
| `join_fanout_distribution` | Unexpected join multiplication? |
| `distinct_entity_count` | Actual unique entities |
| `late_within_grace/late_beyond_grace` | Late policy applied? |
| `checkpoint_age` / `source_lag` | Committed progress scope |
| `retry_partials_rejected` | Were partition retries blocked from doubling? |
| `fencing_rejections` / `latest_result_version` | Were stale writers blocked? |
| `reconciliation_duration` | Is the quality gate a bottleneck? |

Never use `orderId` or `eventId` directly as high-cardinality metric labels. Use access-controlled logs/traces/quarantines with defined retention for per-record tracing.

## 16. End-of-Pipeline Test Matrix

| Scenario | PASS Condition |
| --- | --- |
| 12 sample rows | Ledger 12=1+1+2+8 |
| P0/P1/P2 | Eligible 2/3/3, sums 3000/7000/3000 |
| Four groups | Sum 13000, count 8 |
| Amount=0 | Count increases, sum unchanged |
| Same orderId across different tenants | Kept separate |
| Identical copy of same entity | Coalesced, not added again |
| Conflicting content for same entity | Rejected instead of random selection |
| Valid CANCELED status | FILTERED, not INVALID |
| Negative amount in example | INVALID; never silently coerced to 0 |
| Missing source P2 | Reject manifest |
| Duplicate partition P1 | Reject or pick one committed attempt |
| Different source/rule versions | Never merged |
| Invalid/quarantine persistence fails | Do not advance checkpoint if policy requires persistence |
| Reader skips rows before counting | Source manifest comparison catches it |
| Unexpected 1:N join | Fanout check catches it |
| GroupKey missing tenant | Isolation check catches it |
| Global sum matches, region wrong | Per-group reference check catches it |
| Sum matches, count short | Count invariant catches it |
| `long` overflow | Throws error, blocks publish |
| `double` merge tree changes | Passes only within contracted tolerance |
| Late within grace | Window/correction updates cleanly |
| Late beyond grace | Audited side output or correction |
| Boundary at endExclusive | Assigned to next window |
| Retry same snapshot/rule | Equivalent result |
| Sink commits before checkpoint | Replay produces zero double side effects |
| Source checkpoints before sink | Detected and prevented to avoid record loss |
| Stale worker runs past lease expiry | Fencing blocks publish |
| Repartition on scale | Zero gaps or overlaps in coverage |
| Source retention expired | Never falsely claims complete report |
| Output staging uncommitted | Consumers never see FINAL |
| Truly empty source partition | Valid when manifest matches |

### 16.1. Conflict-Detection Test in Java

An illustrative test alongside Section 9 code:

~~~java
var conflicting = new ResultReconciliationExample.Snapshot(
    "cut-test", "rule-test", java.util.List.of(
        new ResultReconciliationExample.Partition(
            "P0", java.util.List.of(
                new ResultReconciliationExample.RawOrder(
                    "R1","A","O1","HCM",100,
                    ResultReconciliationExample.Status.CONFIRMED))),
        new ResultReconciliationExample.Partition(
            "P1", java.util.List.of(
                new ResultReconciliationExample.RawOrder(
                    "R2","A","O1","HN",200,
                    ResultReconciliationExample.Status.CONFIRMED)))));

boolean conflictDetected = false;
try {
    ResultReconciliationExample.reconcile(
            conflicting, java.util.Set.of("P0","P1"));
} catch (IllegalStateException expected) {
    conflictDetected = true;
}
if (!conflictDetected) {
    throw new AssertionError(
            "Conflicting current-state rows were accepted");
}
~~~

This sample snippet was not executed separately while authoring. To truly test distributed systems, simulate crashes when a worker computes a partial without committing, when a sink writes before checkpoint fails, when a stale owner stays active, under prolonged backpressure pauses, and when source retention expires.

### 16.2. Property-Based and Metamorphic Tests

1. **Partition invariance:** identical unique entity sets across differing partition splits yield identical sums/counts.
2. **Permutation invariance:** permuting record order after freezing revisions/dedup preserves exact sums/counts.
3. **Merge identity:** merging an empty partial leaves results unchanged.
4. **Associativity:** `(A⊕B)⊕C = A⊕(B⊕C)` within valid numeric domains.
5. **Conservation:** `sum(group.count)=eligible` for single-group contributions.
6. **Idempotent retry:** reprocessing events/partitions never increases committed outputs.
7. **Version safety:** older result versions cannot overwrite newer ones.
8. **Tenant isolation:** adding B's records never alters A's groups absent cross-tenant rules.
9. **Numerical safety:** overflows are caught.
10. **Window boundaries:** events right at `endExclusive` belong to the next window.
11. **Quarantine lineage:** rejected records leave evidence rather than vanishing silently.
12. **Reference stability:** retrying with identical cuts/rules/dimensions yields identical results.

Property generators must produce duplicates, nulls, zero values, overflows, skew, missing partitions, late events, and join errors; generating only clean data fails to verify critical invariants.

## 17. Investigation Workflow for Discrepancies

### 17.1. Root-Cause Categories

| Category | Symptoms | Where to Inspect |
| --- | --- | --- |
| Input coverage | Missing parts or low row counts | Manifests/source cursors, retention |
| Data quality | Unusual invalid spikes | Schemas, normalization, quarantine |
| Duplicate/revision | Counts rise after retries | Event IDs, entity keys, state TTLs |
| Joins | Counts jump after enrichment | Cardinality, dimension versions |
| Numerics | Off sums, overflows | Currencies, scales, rounding, nulls |
| Time/windows | Right totals on wrong dates | Event times, timezones, watermarks |
| Partition merges | One part counted twice | Attempt/commit registries |
| Publication | Old data replaces new | Versions, fencing, sink transactions |
| Reference drift | Reference sources disagree | Cuts and reference versions |

### 17.2. Remediation Steps

1. **Block FINAL publication** whenever mandatory invariants FAIL.
2. Preserve staging, input manifests, partial ledgers, and failed invariant details.
3. Confirm comparisons share the same snapshot/cut, rule, schema, currency, and dimension version.
4. Narrow the diff down through partition → tenant → group → time window.
5. Inspect missing sources, duplicate entities/attempts, join fanout, drift/tombstones.
6. Inspect ownership/fencing, source checkpoints, and sink commits.
7. Fix root cause and rerun identical inputs to confirm reproducibility.
8. If inputs/rules changed, emit a **new result version/correction** rather than disguising it as an old retry.
9. Conditionally publish, verify readbacks, and log commit evidence.

### 17.3. Reconciliation Must Scale Acceptably Too

At large scale, you don't need to pull **every record** to one coordinator just to check counts. Build local ledgers/sums/checksums, merge them, cross-check source manifests, and drill down into discrepant groups/partitions. Yet **cost cutting** must never skip mandatory checks like partition coverage, uniqueness, and versions.

## 18. Worked Practice with Answers

A reporting pipeline shows:

~~~text
Scanned:                    10,000
Invalid:                       120
Duplicate:                      80
Filtered:                    1,800
Eligible:                    8,000
Group count sum:             7,999
Group amount sum:      125,000,000 cents
Eligible amount sum:   125,000,000 cents
~~~

**Q1.** Does the raw ledger balance? — **Yes**: `120+80+1800+8000=10000`.

**Q2.** Can FINAL be published? — **No**: `sum(group.count)=7999` differs from `eligible=8000` even though monetary sums match.

**Q3.** How can monetary sums match while counts are short? — Dropping an order with `amount=0` leaves sum unchanged while decreasing count.

**Q4.** Does fixing group count to 8,000 prove the full source was read? — **Not yet**. Independent proof such as manifests, row counts, or source offset ranges is still needed.

**Q5.** Can joining one order with three promotions raise output rows? — Yes, when output grain is order–promotion pairs. If counting orders, never treat post-join row counts as one row per order.

**Q6.** Can two partials from retrying the same source partition be summed? — **No**, unless they cover genuinely disjoint input ranges. Pick one committed partial per logical partition.

**Q7.** Is late data arriving the next day a retry of the same input? — No if the source cut changed; handle via correction/backfill or a new result version.

**Q8.** A worker returns late results after lease expiry whose internal ledger passes. May it publish? — No; stale owners must be fenced or rejected by result version.

**Q9.** When is `double` tolerance acceptable? — When domain accuracy allows it and tolerances are soundly justified; never use it to mask monetary discrepancies in finance.

**Q10.** Is `Scanned=0` an error? — Not necessarily if the partition is genuinely empty per manifest; if the source reports records exist, it is a coverage error. `invalid/scanned` is undefined then.

## 19. Pre-Release Reconciliation Checklist

- **Source:** immutable snapshot/cut, manifest, source positions, independent row counts/checksums?
- **Grain:** physical events, unique entities, contributions, and output groups clearly separated?
- **Classification:** disjoint ledger branches satisfying conservation equations?
- **Bad data:** invalid/quarantined items include reasons and persist durably per policy?
- **Dedup/revisions:** duplicates and stale records blocked from re-adding; same-key payload conflicts caught?
- **Joins:** fanout and pre/post-join grain verified?
- **Counts:** `sum(group.count)` equals eligible contributions?
- **Values:** sums by group/partition/tenant/currency match expectations?
- **Arithmetic:** overflow, nulls, average denominators, rounding/tolerances controlled?
- **Distributed:** all partitions present with one committed attempt each?
- **Windows:** event time, watermarks, grace, late corrections, and cuts aligned?
- **Recovery:** source checkpoints, state, and sink commits consistent?
- **Publication:** result versions/commits block stale attempts; readers see only complete data?
- **Independent checks:** verified against source manifests/independent references, not just internal sums?
- **Observability:** per-partition/per-tenant/per-window metrics and failed invariant details exposed?
- **Testing:** tested missing/duplicate partitions, amount=0, nulls, overflows, join fanout, late events, retries, crashes, and scaling?

**Conclusion:** **Reconciling counts, aggregated values, and end-of-pipeline invariants** is a separate discipline from simply letting a job finish. In DATA_PROCESSING, trustworthy results require **the right snapshot, the right grain, auditable classification ledgers, conserved sums and counts, full partition coverage, consistent checkpoint/sink commits, and authoritative published versions**. Only when those conditions are verified across batch, streaming, and distributed execution can Java Collections/Stream API pipelines rerun and scale without silently dropping, double-counting, or publishing wrong results.
