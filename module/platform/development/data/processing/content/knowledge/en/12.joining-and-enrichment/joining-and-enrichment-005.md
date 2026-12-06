# Risk of Multiplying Record Counts After a Join

When enriching data, we frequently join transaction tables with customers, products, pricing policies, or catalogs. A `JOIN` statement may execute cleanly and return every needed column, yet **the post-join row count exceeds the original number of business records**. If each transaction repeats across multiple reference rows before running `SUM(amount)` or `COUNT(*)`, reports can overstate revenue, order counts, or processing volume.

In the **Joining and Enrichment** chapter of the **DATA_PROCESSING** module, learners must understand **data grain**, **match multiplicity**, and **join cardinality** before chaining normalization, filtering, transformation, grouping, and aggregation stages. This lesson uses Java Collections and the Stream API, illustrative SQL, and batch, streaming, and distributed scenarios to design, verify, and operate joins that never distort numerical meaning.

## 1. Core Problem: One Input Row Can Match Many Rows

Suppose three normalized, replay-deduplicated transactions are all denominated in **USD cents**:

| sourceId | eventId | customerId | amountCents |
|---|---|---|---:|
| GW | P01 | KH01 | 10000 |
| GW | P02 | KH01 | 20000 |
| GW | P03 | KH02 | 30000 |

**Before join:** 3 distinct transactions; the true total is `10000 + 20000 + 30000 = 60000 cents`.

Customer label reference table:

| customerId | label |
|---|---|
| KH01 | VIP |
| KH01 | PARTNER |
| KH02 | BASIC |

If the requirement is to attach **a single unique label** per transaction, this table **violates that assumption**: customer KH01 has two labels. Attempting a join:

```sql
SELECT p.source_id, p.event_id, p.customer_id,
       p.amount_cents, c.label
FROM payments AS p
JOIN customer_labels AS c
  ON p.customer_id = c.customer_id;
```

Result:

| eventId | customerId | amountCents | label |
|---|---|---:|---|
| P01 | KH01 | 10000 | VIP |
| P01 | KH01 | 10000 | PARTNER |
| P02 | KH01 | 20000 | VIP |
| P02 | KH01 | 20000 | PARTNER |
| P03 | KH02 | 30000 | BASIC |

**After join: 5 rows, yet still only 3 payment events.** Running `SUM(amount_cents)` over the join result yields **90000 cents**, inflated by **30000 cents** because every KH01 transaction is counted twice. No new source records were created; **the multiplicity of the join relationship** multiplied the data.

```text
                    customer_labels
                        KH01 -> VIP
P01 (KH01, 10000) ---+--> P01-VIP      (10000)
                    +--> P01-PARTNER  (10000)

                        KH01 -> PARTNER
P02 (KH01, 20000) ---+--> P02-VIP      (20000)
                    +--> P02-PARTNER  (20000)

P03 (KH02, 30000) --------> P03-BASIC (30000)

Source: 3 payments / 60000 cents
Join  : 5 rows     / 90000 cents (if SUMmed over post-join rows)
```

The diagram illustrates only two labels for KH01; in practice, a single key can match hundreds or thousands of rows. This bug rarely surfaces as an exception in logs: it is a **cardinality semantics error**, not necessarily a syntax or data-type error.

## 2. Cardinality: 1:1, N:1, 1:N, and N:M

When designing a join, first ask: **how many right-side records is one left-side record allowed to match?**

| Relationship between sets | Typical meaning | Impact when joining |
|---|---|---|
| **1:1** | One order matches one chosen canonical detail | No multiplication when keys and constraints are truly unique |
| **N:1** | N transactions match one canonical customer row | Each transaction is enriched at most once |
| **1:N** | One customer has multiple addresses/labels | One left row can produce multiple output rows |
| **N:M** | N left units and M right rows share a key | Row count can grow sharply as the product of multiplicities |

**Note:** `N:1` describes the key relationship across two tables; the critical safeguard in *enrichment* is usually that **the reference table must be unique on the join key**. Column names like `customerId` or calling something a "dimension table" does not prove uniqueness.

### Multiplicity Formula for Inner Joins

For each matching key `k`, let:

- `L(k)` be the number of left rows with key `k`.
- `R(k)` be the number of right rows with key `k`.

For an `INNER JOIN` using key equality, without extra predicates and following SQL where `NULL = NULL` is not true:

\[
\text{joinRows}=\sum_{k\text{ matched}} L(k)\times R(k).
\]

In the example above: `L(KH01)=2`, `R(KH01)=2`; `L(KH02)=1`, `R(KH02)=1`. Thus `2×2 + 1×1 = 5` rows.

With `LEFT JOIN`, each left row lacking a right match is retained once with `NULL` right fields; assuming no post-join filter alters results, a non-`NULL` left key contributes `L(k)×max(R(k),1)` rows. With `INNER JOIN`, unmatched rows are dropped, so output row count **can be smaller than, equal to, or larger than** the left side.

Another dangerous case is **chained joins**:

```text
1 payment
  × 2 customer labels
  × 3 qualifying promotions
  = 6 rows after two joins
```

Seeing 6 output rows does not mean there are six payments; it is the product of 1:N relationships. If tables lack valid join predicates (or predicates are overly broad), results can approach a **Cartesian product**.

## 3. Distinguishing Grain Before and After Joining

**Grain** is the unit that **each row** in a dataset represents. Examples:

| Dataset | Declared grain | Appropriate identity key |
|---|---|---|
| `payments` | One valid payment event | `(sourceId,eventId)` |
| `customer_labels` | One label belonging to a customer | `(customerId,label)` if rules allow |
| `enriched_payment_labels` | One transaction–label pair | `(sourceId,eventId,label)` |
| `customer_revenue` | One customer in a reporting period | `(customerId,period,currency)` |

After joining payments with **multiple labels**, the new grain is **payment–label**, no longer **payment**. Calling `COUNT(*)` on that result set and reporting it as "number of payments" silently shifts the counting unit. Likewise, `SUM(amountCents)` at payment–label grain **adds each transaction's money once per label**.

A 1:N join can be **completely valid** if the goal is listing every label per payment. The bug occurs when downstream consumers **assume the result is 1:1** or compute KPIs at an incompatible grain.

### "Unique Transaction" Does Not Mean "Unique Row"

In the example:

- `COUNT(*)` on source table: **3**.
- `COUNT(*)` post-join: **5**.
- `COUNT(DISTINCT event_id)` post-join: **3** **only because** every ID belongs to a single source in this example.
- `SUM(amount_cents)` post-join: **90000**, not the original revenue **60000**.

In multi-source systems, distinctness must use the **pair `(sourceId,eventId)`** if `eventId` is unique only within each source. Furthermore, **counting distinct events does not automatically fix a multiplied SUM**: duplicate rows remain in the set being summed. Never use `SUM(DISTINCT amount_cents)` to "cure" a join: two independent payments can have identical amounts, so deduplicating equal amounts **undercounts**.

## 4. Causes of Unexpected Row Multiplication

| Cause | Example | How to detect |
|---|---|---|
| Non-unique reference key | Two labels or two profiles for one customer | `GROUP BY key HAVING COUNT(*) > 1` |
| Narrowly scoped join key | `customerId` collides across two tenants | Check for missing `tenantId`/`sourceId` in join predicate |
| Multi-versioned SCD Type 2 | One customer has multiple history rows | Add effective interval at `eventTime` and check for overlaps |
| Overlapping effective intervals | Two price records valid simultaneously | Diagnostic query checking multiple matches per event |
| Unnormalized text key join | Case/whitespace differences; fixing inadvertently widens matches | Define uniform normalization rules and uniqueness constraints |
| Missing join condition | Joining only on `productId`, omitting `region`/`currency` | Compare pre/post row counts, verify full composite key |
| Chained 1:N joins | One order has 2 tags and 3 promotions | Monitor fan-out at **every** boundary |
| Source contains replays/duplicates | A payment resent with the same eventId | Deduplicate by event identity before joining per contract |
| Join predicate fails to pick one row | Price table holds both active and inactive rows | Filter by published status/version/effective time |
| Wrong entity assumption | One customer legitimately owns multiple accounts | Do not force 1:1; adjust grain or use a list structure |

You must distinguish **erroneous duplicate data** from **valid multi-valued relationships**. Two profile rows sharing a key may be a sync error, whereas two labels on KH01 are a valid 1:N relationship. Never delete rows solely to force post-join `COUNT(*)` to match expectations.

## 5. SQL: Measuring Multiplicity Before Summing Money

Before joining, check reference table cardinality:

```sql
SELECT customer_id, COUNT(*) AS reference_rows
FROM customer_labels
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

On the sample dataset, this returns `KH01, 2`. That **does not automatically mean bad data**, yet proves `customer_labels` is unfit for 1:N→1 enrichment without a rule selecting a single label.

To locate multiplied payments:

```sql
SELECT p.source_id, p.event_id,
       COUNT(*) AS joined_rows
FROM payments AS p
JOIN customer_labels AS c
  ON p.customer_id = c.customer_id
GROUP BY p.source_id, p.event_id
HAVING COUNT(*) > 1;
```

This returns `P01` and `P02`, each matching two reference rows. When using `LEFT JOIN`, distinguish **output row count** (`COUNT(*)` including unmatched rows) from **actual matches** (`COUNT(c.customer_id)` when the right column is non-null on matches).

Reconcile sums at source grain:

```sql
SELECT COUNT(*) AS source_rows,
       SUM(amount_cents) AS source_cents
FROM payments;

SELECT COUNT(*) AS joined_rows,
       SUM(p.amount_cents) AS joined_cents
FROM payments AS p
JOIN customer_labels AS c
  ON p.customer_id = c.customer_id;
```

These queries yield **(3, 60000)** and **(5, 90000)** respectively on the sample data. Read and label the metrics accurately: `joined_rows` is the count of **matched pairs**, not payments.

A job-level check might record:

```text
source_rows                = 3
source_unique_event_keys   = 3
joined_rows                = 5
matched_source_events      = 3
join_extra_rows            = joined_rows - matched_source_events = 2
source_amount_cents        = 60000
joined_amount_cents        = 90000
```

**Note:** `join_extra_rows` here measures rows beyond **matched source events**. If a join has unmatched records, duplicate inputs, or events matching zero records, redefine reconciliation equations per status rather than judging correctness from a single difference.

## 6. Java 17: Demonstrating Fan-Out and Blocking Broken N:1 Joins

Java Collections/Stream API lacks a built-in generic `join` operator like SQL, but you can build a lookup and use `map` or `flatMap`. **The choice between `map` and `flatMap` often expresses the cardinality contract**:

- When there is strictly **one** reference record per key, `Map<Key, Value>` with `map` fits.
- When a key has **multiple** reference rows, `Map<Key, List<Value>>` with `flatMap` can emit multiple records per payment.

### 6.1. Data and a Row-Multiplying Join

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Payment(
    String sourceId, String eventId,
    String customerId, long amountCents
) {}

record CustomerLabel(String customerId, String label) {}
record PaymentLabel(Payment payment, String label) {}

class JoinExamples {
    static List<Payment> payments() {
        return List.of(
            new Payment("GW", "P01", "KH01", 10000L),
            new Payment("GW", "P02", "KH01", 20000L),
            new Payment("GW", "P03", "KH02", 30000L)
        );
    }

    static List<CustomerLabel> labels() {
        return List.of(
            new CustomerLabel("KH01", "VIP"),
            new CustomerLabel("KH01", "PARTNER"),
            new CustomerLabel("KH02", "BASIC")
        );
    }

    static List<PaymentLabel> innerJoinMany(
            List<Payment> payments,
            List<CustomerLabel> labels) {
        Map<String, List<CustomerLabel>> byCustomer =
            labels.stream().collect(Collectors.groupingBy(
                CustomerLabel::customerId
            ));

        return payments.stream().flatMap(payment ->
            byCustomer.getOrDefault(
                payment.customerId(), List.of()
            ).stream().map(ref ->
                new PaymentLabel(payment, ref.label())
            )
        ).toList();
    }
}
```

Invocation:

```java
List<Payment> payments = JoinExamples.payments();
List<PaymentLabel> joined =
    JoinExamples.innerJoinMany(payments, JoinExamples.labels());

long sourceTotal = payments.stream()
    .mapToLong(Payment::amountCents)
    .reduce(0L, Math::addExact); // 60000

long joinedTotal = joined.stream()
    .mapToLong(row -> row.payment().amountCents())
    .reduce(0L, Math::addExact); // 90000

// payments.size() == 3
// joined.size()   == 5
```

`flatMap` emits one `PaymentLabel` for **each match**. Row growth is a natural consequence of 1:N; the `Stream API` does not know whether downstream stages may sum money across the new rows. Elements finding no label are dropped in `innerJoinMany`, closely matching `INNER JOIN`; a left join would emit a result with a missing label per contract.

### 6.2. When N:1 Is Required, Reject Duplicate Reference Keys

If the goal is adding **one** chosen profile per payment, the reference type must enforce that grain. **Never** use a merge function like `(first, second) -> first` to silently let duplicate keys pass without a rule.

```java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

record CustomerProfile(String customerId, String tier) {}
record EnrichedPayment(Payment payment, String tier) {}

class SafeEnrichment {
    static Map<String, CustomerProfile> uniqueProfiles(
            List<CustomerProfile> references) {
        return references.stream().collect(Collectors.toMap(
            CustomerProfile::customerId,
            Function.identity(),
            (first, second) -> {
                throw new IllegalStateException(
                    "Reference key is not unique: "
                        + first.customerId());
            }
        ));
    }

    static List<EnrichedPayment> enrich(
            List<Payment> source,
            Map<String, CustomerProfile> profiles) {
        return source.stream().map(payment -> {
            CustomerProfile ref = profiles.get(
                payment.customerId());
            if (ref == null) {
                throw new IllegalStateException(
                    "Missing customer profile: "
                        + payment.customerId());
            }
            return new EnrichedPayment(payment, ref.tier());
        }).toList();
    }
}
```

**Preconditions:** `CustomerProfile.customerId` is non-`null`, normalized identically to `Payment.customerId`, and unique within the reference version. `Payment` has passed validation, has a stable event identity, and has no unintended replays. **Postcondition:** for every valid payment with a profile, emit **exactly one** `EnrichedPayment`.

If the reference input contains two rows sharing a customerId, `uniqueProfiles` **throws an error** instead of picking arbitrarily; if a payment lacks a profile, `enrich` **throws an error** per the mandatory-match policy. Where business rules allow missing references, return a `Matched/Missing` type or `Optional` under a clear contract without silently inventing a fake tier.

To protect transaction counts in a verified batch, you can assert `out.size() == source.size()` after a stage **guaranteeing 1:1**; however, that is only a **count invariant**, not proof that each ID was preserved accurately or that enrichment data is meaningful. Test keys, payloads, absence, duplicate profiles, and ordering.

## 7. Handling Fan-Out According to Business Intent

The solution is not always "delete duplicates". Choose based on the **desired output grain**.

### 7.1. Want a Single Unique Profile: Enforce Uniqueness

If each customer has exactly one current profile, reference data needs a **unique** key for the current version/snapshot. One design creates a validated table or view `current_customer_profile` and applies:

```sql
SELECT p.source_id, p.event_id, p.amount_cents, c.tier
FROM payments AS p
JOIN current_customer_profile AS c
  ON p.customer_id = c.customer_id;
```

Contract of `current_customer_profile`: **at most one row per customerId**; invalid/conflicting profiles must be resolved before entering the view. Payments then match at most one profile without row multiplication. If every payment requires a match, also verify reference **completeness**.

### 7.2. Want to Keep Multiple Labels: Represent as a List

If KH01's multiple labels are real data, you can keep the **one payment** grain and attach labels as a list rather than expanding into multiple rows:

```text
Payment P01, amount=10000, labels=[VIP, PARTNER]
Payment P02, amount=20000, labels=[VIP, PARTNER]
Payment P03, amount=30000, labels=[BASIC]
```

In Java, after grouping labels into `Map<String,List<String>>`, `map` can construct an enriched record holding an unmodifiable copy of `List<String>`. `SUM` at payment grain no longer inflates with label count; reports **by label** must still decide how to allocate money.

When reporting revenue **by label**, any payment with two labels appears in two groups. Summing totals across label groups can **exceed** total payment amount. That may be valid for measuring "contribution associated with each label", provided you document that groups are **not additive**. If totals across labels must equal the source total, define a **weighted allocation** rule (e.g., equal split or business-approved weights) and verify weights per payment sum to 1 within agreed precision.

### 7.3. Only Need to Know Whether a Match Exists: Use Semi-Join/EXISTS

If the question is merely "does the transaction belong to a VIP customer?", do not multiply reference rows:

```sql
SELECT p.source_id, p.event_id, p.amount_cents
FROM payments AS p
WHERE EXISTS (
    SELECT 1
    FROM customer_labels AS c
    WHERE c.customer_id = p.customer_id
      AND c.label = 'VIP'
);
```

`EXISTS` checks whether **at least one match exists**, so each outer payment row is evaluated once without row expansion from inner matches. This fits existence filtering; if you need multiple attributes from the reference table, design proper enrichment instead.

### 7.4. Need to Pick One Row Among Many: Tie-Breaking Rules

Some reference tables hold multiple candidates per key where only one row **is allowed**. Select using **business-meaningful rules**, such as validity at transaction time, policy priority, and stable revision. Using `ROW_NUMBER()` with only `ORDER BY updated_at DESC` may be insufficient if two rows share a timestamp or overlap; add deterministic tie-breakers and conflict checks rather than silently hiding bugs.

**`SELECT DISTINCT` across the entire join result is not a universal fix.** If rows differ in `label`, `DISTINCT` still keeps both. Projecting only payment columns and applying `DISTINCT` to erase fan-out loses enrichment data and risks masking other input bugs. Resolve the cardinality contract right at the join boundary.

## 8. Effective-Time Joins: Risks from Multi-Versioned History

Lookup tables are often versioned over time (*slowly changing dimension type 2*, SCD2). Example:

| customerId | tier | validFrom | validTo |
|---|---|---|---|
| KH01 | SILVER | 2026-01-01 | 2026-07-01 |
| KH01 | GOLD | 2026-07-01 | *null* |

A May payment must use **SILVER**; a September payment uses **GOLD**. Joining solely on `customerId` makes **each KH01 payment match both versions** and multiplies rows. The proper predicate needs event time and the effective interval:

```sql
SELECT p.source_id, p.event_id,
       p.amount_cents, p.event_time, c.tier
FROM payments AS p
JOIN customer_tier_history AS c
  ON p.customer_id = c.customer_id
 AND p.event_time >= c.valid_from
 AND (c.valid_to IS NULL OR p.event_time < c.valid_to);
```

Here we use a **half-open interval `[validFrom, validTo)`**, preventing a payment right on the `2026-07-01` boundary from matching both old and new rows. Even so, if source data has **two overlapping effective intervals**, a payment can still match two rows. Enforce non-overlapping versions per `customerId` and monitor match counts per payment.

Questions to answer before an as-of join:

- Use `eventTime` or `processingTime`? The two can yield different tiers for late-arriving events.
- Are times stored as `Instant`/timestamp with time zone or business dates? Do they share UTC/timezone alignment?
- Can a key have gaps, overlapping intervals, or open-ended validity?
- If no version exists at `eventTime`, fail, quarantine, or use a default?
- If the reference table corrects history after a report ran, from which snapshot/version must it be recomputed?

**Reference snapshot consistency** also matters: if two scan pages read different profile versions during one batch, outputs become irreproducible even if each individual join looks right.

## 9. Nulls, Missing Matches, and Filtering After Outer Joins

A `LEFT JOIN` preserves left rows when no match exists; it does not ensure the left row appears only once if **multiple matches** exist. For example, KH03 with no profile is kept with `tier=NULL`, while KH01 still multiplies into two rows if it has two profiles.

A common mistake:

```sql
-- LEFT JOIN, yet WHERE on the right drops unmatched rows.
SELECT p.event_id, c.tier
FROM payments AS p
LEFT JOIN customer_profiles AS c
  ON p.customer_id = c.customer_id
WHERE c.tier = 'GOLD';
```

`WHERE c.tier = 'GOLD'` filters out rows with `c.tier=NULL`, so the output **no longer preserves** unmatched payments; in filtering effect, it behaves like an inner join with a tier filter here. If the intent is to keep every payment while attaching only GOLD profiles when available, place the predicate in `ON`:

```sql
SELECT p.event_id, c.tier
FROM payments AS p
LEFT JOIN customer_profiles AS c
  ON p.customer_id = c.customer_id
 AND c.tier = 'GOLD';
```

However, moving the condition to `ON` **does not cure fan-out** if a customer has multiple GOLD profiles. Proper uniqueness constraints are still required.

In SQL, `NULL = NULL` does not evaluate to TRUE under standard equality; engines may offer dedicated null-safe operators, yet **two missing keys must not automatically be treated as the same entity**. In Java, `HashMap` may allow one `null` key depending on structure, while `Collectors.groupingBy` rejects null classifiers; validate keys before grouping/joining. Empty keys and missing metadata need explicit rejection routes or policies.

## 10. KPI Errors When Joins Are Misplaced

Within a pipeline, the order of filtering, aggregation, and joining affects both cost and meaning:

```text
Transaction source (grain: one event)
       |
       v
[validate -> normalize -> deduplicate]
       |
       +----> [reconcile COUNT/SUM at source grain]
       |
       v
[Verified N:1 JOIN] ----> [group/aggregate] ----> report
       |
       +----> [check input/match/output + fan-out alerts]
```

When using `LEFT JOIN` and missing matches still produce one output row, `outRows == inRows` can pass even though enrichment failed. Therefore, check two separate conditions:

1. **No fan-out:** each event has **at most one** reference match (or intentionally permits multiple matches at a new grain).
2. **Sufficient matches:** each event has **exactly one** match when business rules require it.

Conversely, if an `INNER JOIN` simultaneously drops several unmatched events while multiplying several multi-matched events, **the output row count can coincidentally equal the input row count**. Checking overall `COUNT(*)` alone is inadequate. Measure per **event key** or per-key match multiplicity.

### Safer Ways to Compute Totals

For daily total revenue reports not needing reference attributes, sum **before joining** across unique payments. When revenue by customer attribute is needed, first produce a reference table honoring **one attribute at one point in time per payment**, then group by that attribute. Do not rely on `SUM(DISTINCT amount)` or a blanket `DISTINCT`.

If a payment carries multiple tags, metrics for "revenue with tag VIP" and "revenue with tag PARTNER" can **count the same payment in both groups**. Those are overlapping groups; summing across groups does not necessarily equal the source total. The KPI contract must declare group overlap or specify an allocation strategy.

### Distinguishing Fan-Out from Duplicate/Replay

An event delivered twice and an event matching two labels both produce two rows, but from different root causes:

- **Replay**: the same event identity appears multiple times in the input; handle via idempotency/deduplication policies.
- **Join fan-out**: one input event produces multiple output rows due to multiple matches; handle via cardinality/reference relationships.
- **Update/revision**: one entity has multiple valid event versions; use versioning and state updates rather than dropping by entityId.

Counting `unique event keys` before and after joining helps pinpoint the issue; looking at raw row counts alone cannot distinguish these three cases.

## 11. Batch, Streaming, and Distributed Processing

### 11.1. Batch

With pinned batch snapshots, check reference table uniqueness **before executing the full join**, then reconcile matches per event. For huge tables, run summary queries, index join keys, and sample hot keys; avoid loading everything into RAM when source-engine lookups suffice.

When joining across multiple files, ensure reference files belong to **one manifest/snapshot version**; source updates between read pages can cause some payments to see the old tier and others the new one. On re-runs, log `runId`, snapshot IDs, reference version, and join conditions to explain discrepancies.

### 11.2. Streaming

In streaming, joins typically **maintain state** for one or both streams. Match multiplicity can arise from:

- Multiple reference events sharing a key still residing in state.
- Two update versions of a dimension kept without resolving the current one.
- Time/window joins with overly broad bounds or lacking multiple-match resolution policies.
- Late or replayed events causing prior matches to re-emit.

For example, a payment stream joins a profile stream on `customerId`: if three profile records sit in state and the join operator emits **every matching pair**, a new payment can produce three outputs. If the intent is looking up the **latest effective** profile, you need a **temporal/as-of join** or keyed/versioned state updates, not a join over all retained versions.

The contract must specify:

| Streaming property | What must be defined |
|---|---|
| Keys and join type | Equality/temporal/window join; which fields form the full key |
| Event-time | Which timestamp is used; timezone and lateness bounds |
| Reference version | Snapshot, update ordering, as-of, and conflict policy |
| Cardinality | Max matches per event; emit 1 or N results |
| Late events | When a late arrival creates a new match, are old outputs updated |
| Changelog | Are `INSERT`, `UPDATE`, `DELETE`, or retractions emitted for prior outputs |
| State retention | How long to retain keys/matches; can eviction drop valid matches |
| Recovery | State and offset checkpoints, sink retry/idempotency |

Watermarks manage event-time progress; they **do not guarantee** each reference key has only one row. State TTL and allowed lateness must align with join bounds; evicting state too early drops matches, while retaining too broadly can cause output explosions.

### 11.3. Distributed

With multiple workers, distributed joins must route data so records needing to match can meet. Common patterns:

- **Hash-partition both sides by the same canonical join key**: rows with the same key land on the same processor; watch for skew/hot keys.
- **Broadcast small dimension**: send a version-pinned reference table to all workers; ensure every worker uses the **same version** and contract uniqueness.
- **Shuffle join**: transfer data across workers by key; monitor multiplicity and network overhead.

Hot keys are especially hazardous. If one key has `L(k)=100000` payments and `R(k)=20` profiles, that single key produces **2 million rows** in a standard inner join. The system burns CPU, RAM, network, and sink capacity despite modest input row counts. Distributing rows evenly across partitions does not fix fan-out semantics; examine **why 20 matches are allowed to exist**.

If workers use different normalization/locale/timezone settings, identical IDs can mismatch or produce differing match counts. Standardize schema versions, key canonicalization, reference snapshots, and version-selection comparators across all workers. Java's `parallelStream()` does not provide distributed joins, checkpoints, or streaming backpressure.

## 12. Observability, Alerting, and Reconciliation

Record **metrics at each boundary** of a join pipeline rather than watching only final row counts:

| Metric | Usage |
|---|---|
| `left_input_rows` / `right_reference_rows` | Understand sizes of both sides and snapshot scope |
| `left_unique_event_keys` | Count real events entering the join |
| `reference_distinct_join_keys` | Assess version/label density per key |
| `matched_left_events` | Events with at least one match |
| `unmatched_left_events` | Events missing reference data |
| `multi_matched_left_events` | Events with more than one match |
| `max_matches_per_event` | Identify the key causing worst fan-out |
| `join_output_rows` | Total rows emitted by the join |
| `join_fanout_ratio` | `join_output_rows / left_input_rows`, interpreted alongside join type and unmatched rate |
| `pre_join_amount_cents` / `post_join_amount_cents` | Reconcile sums, directly comparable only if grain/guarantees didn't change |
| `late_reference_updates` / `join_state_size` | Monitor streaming late updates and state pressure |

**Never use `fanout_ratio = 1` as sole proof that a "join is right"**: an inner join can drop some payments while multiplying others so the two effects cancel out in row count. Base alerts on per-**event** match distributions, source keys, reference versions, and business rules.

An example N:1 contract might specify:

```text
Input grain:          1 row / (sourceId, eventId)
Reference grain:      <= 1 row / customerId / selected version
Join type:            LEFT or INNER, explicitly handling missing matches
Join key:             normalized customerId, plus tenantId if required by namespace
Success postcondition:
  each source event gets exactly 1 enriched record when match is mandatory;
  no event fan-out;
  (sourceId,eventId) preserved;
  amountCents and currency unchanged;
Failure:
  missing reference -> rejected/unknown per policy;
  multiple reference matches -> conflict/quarantine, never pick arbitrarily
```

A **one-post-join-row-per-event** contract fits only when the business logic is truly N:1. For a 1:N join producing label lists, replace it with "each event produces one row per verified label"—never suppress valid fan-out and call it data cleaning.

## 13. Test Matrix to Prevent Post-Join Multiplication

| Test case | Scenario | Expectation |
|---|---|---|
| Single profile | One payment, one matching reference | One enriched row, amount unchanged |
| Multiple profiles same key | One payment, two references | Detect fan-out or uniqueness error if N:1 required |
| No match | Payment absent from reference | Inner drops row, left keeps one row with null; per contract |
| Same ID across tenants | Two tenants share customerId | Never cross-join if key requires tenantId |
| Two valid labels | One customer has VIP + PARTNER | Keep both at payment–label grain or as list; never inflate revenue |
| Two consecutive 1:N joins | 2 tags, 3 promotions | Expect 6 results per event, do not mistake for 6 events |
| SCD2 exact boundary | Payment exactly at old row's `validTo` | Matches only new version per `[from,to)` |
| SCD2 overlapping intervals | Two versions effective simultaneously | Report conflict; never silently pick last |
| Missing key | `customerId=null` | Reject or handle missing explicitly; never match null to null |
| Replay | Same event delivered twice | Dedup by source ID before join if contract requires |
| Join after filter | Paid transactions only | Do not include values from filtered-out transactions |
| Canceling fan-out and unmatched | One event dropped, one doubled | Check matches per event; do not rely solely on total row counts |
| Varying batch sizes | Same snapshot, different chunk sizes | Per-event output unchanged |
| Streaming late update | Reference arrives after payment | Output updated or rejected per explicit policy |
| Distributed hot key | One customer has many profiles | Monitor cardinality, state, backlog; no lost or fabricated events |

### Direct Verification in Java 17

Using the types from Section 6:

```java
List<Payment> source = JoinExamples.payments();
List<PaymentLabel> joined =
    JoinExamples.innerJoinMany(source, JoinExamples.labels());

long baseCents = source.stream()
    .mapToLong(Payment::amountCents)
    .reduce(0L, Math::addExact);

long fanoutCents = joined.stream()
    .mapToLong(row -> row.payment().amountCents())
    .reduce(0L, Math::addExact);

if (source.size() != 3 || joined.size() != 5
        || baseCents != 60000L || fanoutCents != 90000L) {
    throw new AssertionError("Join fan-out example changed");
}

boolean rejectedDuplicateProfile = false;
try {
    SafeEnrichment.uniqueProfiles(List.of(
        new CustomerProfile("KH01", "SILVER"),
        new CustomerProfile("KH01", "GOLD")
    ));
} catch (IllegalStateException expected) {
    rejectedDuplicateProfile = true;
}
if (!rejectedDuplicateProfile) {
    throw new AssertionError("Multiple profiles must be rejected");
}
```

The first test **demonstrates that fan-out occurs** in the multi-label case, not that `innerJoinMany` is buggy. The second tests a **different** contract: when unique profiles are required, duplicate reference keys must be rejected. That distinction prevents turning tests into a blanket rule that "every join must preserve row counts".

## 14. Self-Check Questions

1. Why do three payments totaling `60000 cents` produce five rows totaling `90000 cents` after joining labels?
2. How does the formula `L(k)×R(k)` explain fan-out? When can an inner join reduce row counts?
3. Does `COUNT(DISTINCT eventId)` after a join guarantee `SUM(amount)` is accurate? Why or why not?
4. When are two labels on one customer valid data, and when are multiple profiles sharing a key an error?
5. Why can't `SUM(DISTINCT amount)` or `SELECT DISTINCT *` fix all fan-out bugs?
6. To know whether a payment belongs to a VIP customer, why might `EXISTS` fit better than joining all labels?
7. Why can joining SCD2 on `customerId` without effective intervals multiply rows? How do `[from,to)` bounds help?
8. If an inner join drops one event and doubles another, why can pre- and post-join total row counts still match?
9. When a payment joins a multi-label table, can revenue KPIs **by individual label** be summed into system-wide revenue?
10. In streaming/distributed systems, what happens when multiple reference records sharing a key sit in state or workers use different snapshots?
11. What metrics and tests catch silent cardinality shifts when reference tables are updated?

**Conclusion:** every join is a decision about **grain and cardinality**. Do not inspect only output columns; check **how many rows one source event matches**, whether keys carry sufficient namespace and effective time, and whether downstream aggregations still operate on the proper business unit. By explicitly modeling N:1, 1:N, or N:M joins, enforcing uniqueness/match coverage, and reconciling per event, pipelines avoid inflating revenue, orders, and other metrics across multi-stage enrichment.
