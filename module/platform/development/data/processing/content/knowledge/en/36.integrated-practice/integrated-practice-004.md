# Joining Transactions with a Reference Catalog Containing Unmatched Records

## 1. Practice Context

In the **DATA_PROCESSING** module, pipelines typically receive transactions from business systems and **normalize, filter, transform, join, group, and aggregate** using Java Collections or the Stream API. When scaling to batch, streaming, or distributed processing, pipelines must also manage state, time windows, backpressure, errors, and result verification.

This practice exercise presents a very common scenario: the transaction source has product codes (`productCode`), while the reference catalog holds product names and categories. Not every transaction code exists in the catalog. Some codes are blank, differ in letter casing, have duplicate reference entries, or belong to products not yet updated in the catalog.

Using an `inner join` or `filter` without tracking dropped records can cause revenue from unmatched transactions to vanish from reports. Using a `Map` and arbitrarily overwriting when the catalog contains duplicate keys can assign different categories to the same transaction across runs. The goal is to design a flow that **never loses track of data** and lets operators handle every kind of anomaly.

After this lesson, learners will be able to:

- Define join key rules, catalog completeness, and uniqueness guarantees.
- Choose `inner join`, `left join`, `anti join`, or split matched/unmatched streams according to requirements.
- Build a self-contained Java 17 pipeline using Collections/Stream API that handles unmatched records and duplicate references.
- Compute group totals **only from validly matched records**, while reconciling counts, revenue, and reasons for failed joins.
- Extend the design to batch, streaming, temporal joins, pending state, replay, and checkpointing.

## 2. Inputs and Business Requirements

Assume two input sets:

**Transactions** (`transactions`):

| transactionId | productCode | amountCents | eventTime |
| --- | --- | ---: | --- |
| T01 | ` p-01 ` | 1.000 | 2026-01-10T09:00:00Z |
| T02 | P-02 | 2.000 | 2026-01-10T09:01:00Z |
| T03 | P-404 | 3.000 | 2026-01-10T09:02:00Z |
| T04 | P-03 | 4.000 | 2026-01-10T09:03:00Z |
| T05 | empty | 5.000 | 2026-01-10T09:04:00Z |
| T06 | P-01 | -1 | 2026-01-10T09:05:00Z |
| T07 | P-02 | 500 | 2026-01-10T09:06:00Z |

**Catalog** (`product_catalog`):

| productCode | productName | category |
| --- | --- | --- |
| P-01 | Keyboard | Hardware |
| P-02 | Cake | Food |
| P-03 | Shirt | Fashion |
| ` p-03 ` | New Style Shirt | Other |

Rules for this exercise:

1. `productCode` is normalized via trim and uppercase with `Locale.ROOT` on **both sources**; meaning ` p-01 ` and `P-01` produce the same key.
2. `transactionId` must be non-blank, `eventTime` must be present, and `amountCents` must be non-negative. This is the contract for the **purchase stream** in this exercise; refunds/chargebacks requiring negative amounts need their own business model and rules.
3. A catalog key is valid only when it has **exactly one** valid reference record. Rows `P-03` and ` p-03 ` collide after normalization and therefore form an **ambiguous reference**; neither the first nor the last row may be picked arbitrarily.
4. Transactions with nonexistent keys go to the **unmatched** stream; transactions with blank keys or ambiguous reference keys also need explicit reasons.
5. Contract-violating transactions such as `T06` go to **rejected**, separate from unmatched: that is a record validation error, not a reference lookup failure.
6. Revenue by category is aggregated only from **matched**. Reports must also state the count and monetary total of uncategorized items so matched revenue is not mistaken for total input revenue.

For the data above, expected results are:

| Stream | Transactions | Reason |
| --- | --- | --- |
| Matched | T01, T02, T07 | Unique match on P-01/P-02 |
| Unmatched | T03 | UNKNOWN_PRODUCT_CODE |
| Unmatched | T04 | AMBIGUOUS_REFERENCE |
| Unmatched | T05 | MISSING_PRODUCT_CODE |
| Rejected | T06 | INVALID_TRANSACTION (negative amount) |

Matched revenue: **Hardware = 1.000 cents**, **Food = 2.500 cents**. Total matched = **3.500 cents**. Total amount of valid unmatched = **12.000 cents** (3.000 + 4.000 + 5.000); negative amounts from rejected are not added to revenue. This represents **categorized revenue** only, not total revenue across all seven records.

## 3. Understanding Join Types Properly

A join combines two sources on a defined key or relationship. With transactions on the left (L) and the catalog on the right (R):

| Join operation | Result when transaction code is absent from catalog | When to use |
| --- | --- | --- |
| **Inner join** | Transaction does not appear in output | When only matched records are needed; must track dropped counts |
| **Left outer join** | Transaction appears with null/missing catalog attributes | When all transactions must be preserved and exceptions analyzed |
| **Left anti join** | Keeps only transactions with **no** partner on the right | Building the missing-reference stream |
| **Left semi join** | Keeps only transactions with at least one partner, without right-side columns | Existence checks, filtering input against a catalog |

Not every engine, API, or query language provides `anti join` or `semi join` keywords; the table describes *semantics*. With Java Collections, equivalents are implemented via `Map` lookups and record routing.

For instance, SQL illustrating preserving transactions and flagging non-matches:

~~~sql
SELECT
  t.transaction_id,
  t.product_code,
  p.category,
  CASE WHEN p.product_code IS NULL THEN 'UNMATCHED'
       ELSE 'MATCHED'
  END AS join_status
FROM transactions AS t
LEFT JOIN product_catalog AS p
  ON UPPER(TRIM(t.product_code)) = UPPER(TRIM(p.product_code));
~~~

**Cardinality warning:** the SQL above **does not check for duplicate catalog keys**. If P-03 has two reference rows, one P-03 transaction becomes **two rows after the join**, potentially doubling revenue. This exercise requires handling duplicates before joining.

A catalog validation query:

~~~sql
SELECT UPPER(TRIM(product_code)) AS normalized_code, COUNT(*) AS row_count
FROM product_catalog
GROUP BY UPPER(TRIM(product_code))
HAVING COUNT(*) > 1;
~~~

This query illustrates finding duplicate keys. In practice, you must also determine which reference row is effective at the transaction time, since catalogs often carry historical versions.

## 4. Pipeline Architecture and Output Branches

~~~text
                      +---------------------------+
Product catalog ----->| Validate + normalize code |
                      | Unique index / duplicates |
                      +-------------+-------------+
                                    |
                                    v
Transactions -> Validate -> Normalize -> Lookup by product code
               |                    |
               v                    +------ MATCHED ------> Enriched -> Aggregate
          REJECTED                  |
                                    +------ UNMATCHED ----> Reason + processing queue
                                                |
                                                +--> Catalog stewardship / backfill

                         Reconciliation + metrics + controlled sink
~~~

The **unmatched** stream should not silently assign `category = OTHER`, as that can mask catalog quality issues. Use a default group only when it is an **approved business policy**, with a missing-data flag, and without turning uncategorized transactions into validly categorized ones.

The **rejected** stream also requires protection and handling: record error code, source, allowed technical IDs, and input position; avoid writing raw payloads containing sensitive data directly into logs. Never lump missing-reference errors, parser errors, and negative-amount errors under a single label that hides root causes.

### Practice Completion Criteria

- Every input transaction is routed to **exactly one** branch: matched, unmatched, or rejected.
- Catalogs with duplicate normalized keys are flagged; no transaction is multiplied due to duplicate references.
- Unmatched transactions remain traceable for catalog remediation or backfill.
- Group revenue sums only matched; reports also publish unmatched and rejected volumes.
- Rerunning with the same inputs, rules, and catalog snapshot yields identical results.

## 5. Java 17 Implementation: Validation, Indexing, Joining, and Aggregation

The example below uses Java 17 and standard APIs. The sequence is **normalize catalog → check uniqueness → validate transaction → route → aggregate**. The code demonstrates in-memory batch logic; it does not provide transactional sink commits, checkpoints, or sink exactly-once guarantees on its own.

~~~java
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public final class TransactionCatalogJoin {
    public record Transaction(
            String transactionId, String productCode,
            long amountCents, Instant eventTime) {}

    public record Product(
            String productCode, String productName, String category) {}

    public record EnrichedTransaction(
            String transactionId, String productCode,
            String productName, String category,
            long amountCents, Instant eventTime) {}

    public enum UnmatchedReason {
        MISSING_PRODUCT_CODE, UNKNOWN_PRODUCT_CODE, AMBIGUOUS_REFERENCE
    }

    public record UnmatchedTransaction(
            Transaction original, UnmatchedReason reason) {}

    public record RejectedTransaction(
            Transaction original, String reason) {}

    public record Outcome(
            List<EnrichedTransaction> matched,
            List<UnmatchedTransaction> unmatched,
            List<RejectedTransaction> rejected,
            Map<String, Long> revenueByCategory,
            List<String> referenceProblems) {
        public Outcome {
            matched = List.copyOf(matched);
            unmatched = List.copyOf(unmatched);
            rejected = List.copyOf(rejected);
            revenueByCategory = Map.copyOf(revenueByCategory);
            referenceProblems = List.copyOf(referenceProblems);
        }
    }

    private record CatalogIndex(
            Map<String, Product> byCode,
            Set<String> ambiguousCodes,
            List<String> problems) {}

    private static String code(String raw) {
        return raw == null ? "" : raw.trim().toUpperCase(Locale.ROOT);
    }

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    private static CatalogIndex createIndex(List<Product> catalog) {
        Map<String, Product> unique = new HashMap<>();
        Set<String> ambiguous = new HashSet<>();
        List<String> problems = new ArrayList<>();

        for (Product product : catalog) {
            if (product == null || blank(product.productCode())
                    || blank(product.productName())
                    || blank(product.category())) {
                problems.add("INVALID_REFERENCE_ROW");
                continue;
            }

            String key = code(product.productCode());
            if (ambiguous.contains(key)) {
                continue;
            }
            Product normalized = new Product(
                    key, product.productName().trim(), product.category().trim());

            Product previous = unique.putIfAbsent(key, normalized);
            if (previous != null) {
                unique.remove(key);
                ambiguous.add(key); // Do not arbitrarily pick one of the records.
                problems.add("DUPLICATE_REFERENCE_CODE:" + key);
            }
        }

        return new CatalogIndex(
                Map.copyOf(unique), Set.copyOf(ambiguous), List.copyOf(problems));
    }

    public static Outcome execute(
            List<Transaction> transactions, List<Product> catalog) {
        Objects.requireNonNull(transactions);
        Objects.requireNonNull(catalog);
        CatalogIndex index = createIndex(catalog);

        List<EnrichedTransaction> matched = new ArrayList<>();
        List<UnmatchedTransaction> unmatched = new ArrayList<>();
        List<RejectedTransaction> rejected = new ArrayList<>();

        for (Transaction transaction : transactions) {
            if (transaction == null || blank(transaction.transactionId())
                    || transaction.eventTime() == null
                    || transaction.amountCents() < 0) {
                rejected.add(new RejectedTransaction(
                        transaction, "INVALID_TRANSACTION"));
                continue;
            }

            String key = code(transaction.productCode());
            if (key.isEmpty()) {
                unmatched.add(new UnmatchedTransaction(transaction,
                        UnmatchedReason.MISSING_PRODUCT_CODE));
                continue;
            }
            if (index.ambiguousCodes().contains(key)) {
                unmatched.add(new UnmatchedTransaction(transaction,
                        UnmatchedReason.AMBIGUOUS_REFERENCE));
                continue;
            }

            Product product = index.byCode().get(key);
            if (product == null) {
                unmatched.add(new UnmatchedTransaction(transaction,
                        UnmatchedReason.UNKNOWN_PRODUCT_CODE));
                continue;
            }

            matched.add(new EnrichedTransaction(
                    transaction.transactionId(), key,
                    product.productName(), product.category(),
                    transaction.amountCents(), transaction.eventTime()));
        }

        Map<String, Long> totals = matched.stream().collect(
                Collectors.toMap(
                        EnrichedTransaction::category,
                        EnrichedTransaction::amountCents,
                        Math::addExact,
                        TreeMap::new));

        return new Outcome(matched, unmatched, rejected,
                totals, index.problems());
    }
}
~~~

Key decisions in the code:

1. `code()` applies **the same normalization rule** to both transactions and the catalog, avoiding mismatches caused by whitespace or casing.
2. `createIndex()` uses a `Map` for fast lookups while detecting duplicate keys via `putIfAbsent`. When a key has multiple reference rows, it removes the key from `unique` and adds it to `ambiguousCodes`: lookups will not arbitrarily pick a row based on input order.
3. Contract-violating transactions are routed to `rejected` **before lookup**; valid records with missing/unmatched/ambiguous codes go to `unmatched`.
4. `Collectors.toMap(..., Math::addExact, TreeMap::new)` aggregates revenue by category and throws on `long` overflow; the example refuses to silently ignore overflow.
5. `Outcome` returns unmodifiable outer lists/maps, simplifying testing and preventing accidental mutation of results.

**Illustrative scope:** this index skips invalid catalog rows, logs errors in `referenceProblems`, and detects duplicates only among valid rows. If an organization needs to block the entire job whenever any reference row is invalid, inspect `referenceProblems` at a **publication gate**; the example returns results for analysis without publishing to a downstream production system.

Production code must also check duplicate transaction IDs if the source uses at-least-once delivery; currency, signs on refund/reversal transactions, amount limits; schema version; Unicode whitespace trimming contracts (if needed); and historical reference-state policies.

## 6. JUnit 5 Testing with Unmatched Records and Duplicate Catalog Entries

Unit tests must assert **output branches, reasons, and aggregates simultaneously**; asserting only the matched count is insufficient.

~~~java
import org.junit.jupiter.api.Test;
import java.time.Instant;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;

class TransactionCatalogJoinTest {
    @Test
    void keepsUnmatchedTransactionsAndDoesNotDuplicateRevenue() {
        Instant now = Instant.parse("2026-01-10T09:00:00Z");
        List<TransactionCatalogJoin.Transaction> transactions = List.of(
                new TransactionCatalogJoin.Transaction("T01", " p-01 ", 1000, now),
                new TransactionCatalogJoin.Transaction("T02", "P-02", 2000, now),
                new TransactionCatalogJoin.Transaction("T03", "P-404", 3000, now),
                new TransactionCatalogJoin.Transaction("T04", "P-03", 4000, now),
                new TransactionCatalogJoin.Transaction("T05", " ", 5000, now),
                new TransactionCatalogJoin.Transaction("T06", "P-01", -1, now),
                new TransactionCatalogJoin.Transaction("T07", "P-02", 500, now));

        List<TransactionCatalogJoin.Product> catalog = List.of(
                new TransactionCatalogJoin.Product("P-01", "Keyboard", "Hardware"),
                new TransactionCatalogJoin.Product("P-02", "Cake", "Food"),
                new TransactionCatalogJoin.Product("P-03", "Shirt", "Fashion"),
                new TransactionCatalogJoin.Product(" p-03 ", "New Shirt", "Other"));

        TransactionCatalogJoin.Outcome result =
                TransactionCatalogJoin.execute(transactions, catalog);

        assertEquals(3, result.matched().size());
        assertEquals(3, result.unmatched().size());
        assertEquals(1, result.rejected().size());
        assertEquals(7, result.matched().size()
                + result.unmatched().size() + result.rejected().size());

        assertEquals(Map.of("Hardware", 1000L, "Food", 2500L),
                result.revenueByCategory());
        assertEquals(List.of(
                TransactionCatalogJoin.UnmatchedReason.UNKNOWN_PRODUCT_CODE,
                TransactionCatalogJoin.UnmatchedReason.AMBIGUOUS_REFERENCE,
                TransactionCatalogJoin.UnmatchedReason.MISSING_PRODUCT_CODE),
                result.unmatched().stream()
                        .map(TransactionCatalogJoin.UnmatchedTransaction::reason)
                        .toList());
        assertTrue(result.referenceProblems().stream()
                .anyMatch(problem ->
                        problem.startsWith("DUPLICATE_REFERENCE_CODE:")));
    }
}
~~~

Total matched = 3.500 cents, and `T04` is not duplicated despite the duplicate P-03 catalog entry. `T03` and `T05` remain in unmatched; `T06` does not leak into aggregates. This provides a foundation for adding tests for batch, streaming, or recovery.

### Invariants to Verify

Let `N` be total input transactions (including invalid ones), `M` be matched, `U` be unmatched, and `R` be rejected:

\[
N = M + U + R
\]

In this exercise, where each transaction enters exactly one branch, this reconciliation equation must always hold. For monetary totals:

\[
\text{matchedAmount} =
\sum_{\text{each matched record}} \text{amountCents}
= \sum_{\text{each category}} \text{revenueByCategory}
\]

Do not compare total input amount with total matched when unmatched or rejected records exist; the difference is **inherent to branching** and must be reported as separate items.

When the catalog contains duplicate keys, an additional invariant is that each transaction produces at most **one** enriched record in matched; transactions with ambiguous codes route to unmatched for reference quality remediation.

## 7. Designing Policies for Unmatched Records

No single policy fits every system; choose based on business criticality and catalog backfill capability.

| Situation | Recommended handling | What to avoid |
| --- | --- | --- |
| Blank transaction code | Route to unmatched and alert source | Picking an arbitrary product code |
| Code absent from catalog | Retain record, flag UNKNOWN, route to queue/backfill | Silently dropping the transaction |
| Duplicate catalog key | Quarantine ambiguous key or fail job per policy | Picking first/last row without a rule |
| Schema/amount violation | Rejected, report validation error | Labeling UNKNOWN and masking source errors |
| Slow catalog update | Bounded retry/backfill by version | Waiting indefinitely in state |
| Catalog store or network failure | Retry with backoff, circuit breaker, raise technical error | Turning infra errors into "nonexistent code" |
| Reference data changes over time | *As-of* join using effective timestamps | Using latest version for old events by default |

For the unmatched stream, useful metadata includes permitted transaction ID, normalized key (with sensitive-data controls), reason, catalog version, first-seen timestamp, and retry count. Model processing states: `PENDING`, `RESOLVED`, `EXPIRED`, `MANUAL_REVIEW`. Every retry must be idempotent so it never produces multiple revenue entries for the same transaction.

A **bounded unmatched** retention policy needs a TTL and post-expiry action: controlled long-term quarantine, alerting, manual classification, or contract-approved expiry. Never auto-delete valid transactions on TTL expiry when legal/process rules require keeping them; conversely, do not retain unbounded state that balloons memory and cost.

## 8. Practice with Streaming: Changing Catalogs and Late References

In batch, we can snapshot a fixed catalog version and join it with all transactions. Streaming is harder: a transaction may arrive before its corresponding reference record; the catalog may also be updated, corrected, deleted, or recategorized.

Two common approaches:

| Design | Advantages | Risks |
| --- | --- | --- |
| **Broadcast/versioned reference state** | Fast local lookup on worker, no external call per event | Requires ordered update propagation and state checkpointing |
| **Async lookup to reference service** | Single centrally managed catalog | Network failures, timeouts, quotas, backpressure; same event may read different versions |

### Deciding *Which Point in Time* of the Catalog to Use

Suppose P-02 changes category from "Food" to "Promotional Goods" at 11:00.

- **Current snapshot join:** uses the catalog value at processing time. Replaying a 09:00 transaction in the afternoon may place it in the new category.
- **As-of/event-time join:** uses the catalog version effective at `transaction.eventTime`, e.g., intervals `validFrom <= eventTime < validTo`. Replays reproduce the old category if full catalog history is retained.

These two choices serve different goals. Accurate historical reporting typically requires a **versioned catalog with validity intervals**, plus a rule for missing versions. If the business intentionally reports under the latest classification, document current-snapshot join clearly so readers are not surprised when historical reports shift.

~~~text
Transaction T08 (P-02, eventTime 09:00)
                  |
                  v
     Lookup catalog version
         at eventTime = 09:00
                  |
                  v
           P-02 -> Food

Transaction T09 (P-02, eventTime 12:00)
                  |
                  v
     Lookup catalog version
         at eventTime = 12:00
                  |
                  v
       P-02 -> Promotional Goods
~~~

For temporal joins, also check **non-overlapping validity intervals**, **no unintended gaps**, **time zones and timestamp formats**, **late records**, **reference deletions**, and **catalog update latency**. Watermarks coordinate event time, but do not fill missing catalog entries on their own.

### State, Timeouts, and Watermarks

If waiting for a late-arriving reference, each unmatched transaction can be held in keyed state by `productCode` with a timer expiring after an agreed interval. You must:

- Define conditions for retry or rejoin when the catalog updates.
- Bound pending record counts and retention time; apply backpressure/throttling when backlogs grow.
- Test idempotency when a reference arrives right at timeout or on event replay.
- Include pending state and source offsets in consistent checkpoints; test recovery after failures.
- Distinguish **truly unknown** from **transient lookup errors**; never mark service timeouts as nonexistent codes.

With event-time data, choose policies for allowed lateness, watermarks, and reference-version retention. Events arriving after window closure may require corrections or side outputs depending on sink guarantees, rather than arbitrarily altering already-published totals without an update model.

## 9. Batch, Distributed Processing, and Result Guarantees

### Batch and Reruns

When reading two source files or tables, store `catalogSnapshotId` and `inputBatchId` alongside results. If the catalog changes mid-job, some partitions might read the prior version and others the new version. A **consistent snapshot** makes results reproducible.

For large batches, use hash join, sort-merge join, or broadcast join when the catalog is small enough, depending on engine and memory capacity. The business problem remains identical: normalize keys, enforce a 1–1 catalog relationship per version, and preserve exceptions.

### Distributed Processing

When changing partitions or worker counts:

- Broadcast catalogs must be consistent or carry observable versions per task.
- Transaction data and reference state sharing a key must route consistently; hot keys can overload a single worker.
- Measure backpressure separately across the join, unmatched queue, and sink.
- Matched/unmatched/rejected outputs need retry-safe writes matching the system's at-least-once or exactly-once guarantees.

Do not confuse state/checkpoint `exactly-once` with end-to-end exactly-once in external destination systems. For append-only sinks, replays can duplicate rows without transactions or idempotent keys. An idempotent key can be built from `sourceSystem`, `transactionId`, and `joinPolicyVersion` (depending on business rules); avoid poorly scoped or non-unique values.

### Performance of Java Collections and Stream API

With `T` transactions and `C` catalog rows, building a hash index `Map` by normalized code generally costs **O(C + T)** expected lookups and roughly O(C) memory plus outputs, assuming reasonable hashing and in-memory fit. Nested loops over transactions and catalog degrade to O(T × C).

Do not use `parallelStream()` to directly mutate a shared unsynchronized `ArrayList` or `HashMap` during routing. If parallelism is needed, favor independent partitions, thread-safe collectors with sound semantics, or appropriate collectors, then reconcile results. Performance must always accompany consistency.

## 10. Monitoring Data Quality and Observability

Besides matched counts, measure unmatched rates and causes:

\[
\text{matchRate} = \frac{M}{N - R}
\quad\text{when } N-R>0
\]

\[
\text{unmatchedRate} = \frac{U}{N - R}
\quad\text{when } N-R>0
\]

\[
\text{rejectedRate} = \frac{R}{N}
\quad\text{when } N>0
\]

For the example: N = 7, M = 3, U = 3, R = 1. `matchRate = 3/6 = 50%` and `rejectedRate = 1/7 ≈ 14.3%`. The first two rates use **structurally valid** transactions as their denominator, while the rejected rate uses total input. When a denominator is 0, report **undefined** rather than an arbitrary 100% or 0%.

| Metric | Meaning |
| --- | --- |
| `join_input_transactions_total` | Transactions ingested |
| `join_matched_transactions_total` | Uniquely matched transactions |
| `join_unmatched_transactions_total{reason=...}` | Breakdown by missing code, unknown code, ambiguous reference |
| `join_rejected_transactions_total{reason=...}` | Input data errors |
| `join_reference_duplicate_keys` | Duplicate reference keys found in snapshot |
| `join_unmatched_pending_records` | Records awaiting rejoin/retry |
| `join_unmatched_oldest_age_seconds` | Age of the oldest pending unmatched record |
| `join_reference_lookup_latency_seconds` | Lookup latency when calling a reference service |
| `join_sink_pending_commits` | Unacknowledged/uncommitted output batches |

Metric labels should include only low-cardinality dimensions such as `pipeline`, `reason`, and `referenceVersion`. **Do not** place `transactionId`, account numbers, emails, or sensitive data into metric labels.

Alerts should distinguish catalog problems from infrastructure outages. If `UNKNOWN` spikes right after new products launch, inspect catalog synchronization. If lookup timeouts rise while `UNKNOWN` stays low, check the reference service. If `AMBIGUOUS_REFERENCE` spikes after an upgrade, key normalization may have changed or effective-time filters may be missing.

## 11. Advanced Testing and Incident Handling

### Test Cases to Add

| Group | Scenario | Expected |
| --- | --- | --- |
| Normalization | `" p-01 "` and `"P-01"` | Map to the same normalized key |
| Null/blank key | Null, whitespace only | Unmatched: MISSING_PRODUCT_CODE |
| Missing key | `P-404` | Unmatched: UNKNOWN_PRODUCT_CODE |
| Duplicate catalog | `P-03` and ` p-03 ` | No transaction duplication; AMBIGUOUS_REFERENCE |
| Invalid data | `amountCents < 0` per exercise contract | Rejected, excluded from revenue |
| Partitioning | Same code across multiple workers | Merged totals equal sequential execution |
| Replay | Transaction redelivered | Idempotent per contract, no double billing |
| Reference update | Old transaction, new catalog | Current/as-of join matches policy |
| Lookup service error | Lookup timeout/network error | Retry or technical error, not mislabeled UNKNOWN |
| State restore | Crash with pending unmatched items | Recovers and rejoins without loss or duplication |
| Overflow | Category total exceeds `long` | Raises error or uses a wider/decimal money type |
| Security | Payload contains PII | Logs, DLQ, metrics do not expose sensitive values |

Use property-based testing to generate diverse combinations of transactions and catalogs: for all valid inputs, `N = M + U + R` must hold and no valid transaction may appear in both matched and unmatched. Generate catalogs with colliding normalized keys to catch bugs that pick one row arbitrarily.

### Recovery Drill

1. Run a deterministic source to establish a baseline for all three streams and monetary totals.
2. Complete a checkpoint while unmatched records are still pending retry.
3. Inject a worker failure immediately after partial output writes.
4. Restore state and source progress from the valid checkpoint; replay the remainder.
5. Verify pending state, retry history, committed sink results, and final totals against the baseline.

If the sink lacks transactions, design an idempotent upsert keyed by a stable business key or appropriate deduplication mechanism. Never inspect only processed event counts while ignoring actual external sink contents.

## 12. Extension Exercises

1. **Requirement change:** allow refund transactions with negative `amountCents`; add `transactionType` and define explicit sign rules before aggregating.
2. **Catalog quality:** test a catalog containing the same code with two completely identical rows. Decide whether to deduplicate or quarantine; explain the audit implications.
3. **Temporal join:** add `validFrom` and `validTo` to the catalog; implement an algorithm selecting the version covering `eventTime` and detecting overlaps.
4. **Pending references:** build a pending queue with TTL and rejoin when new catalog entries arrive; test timeouts and duplicate delivery.
5. **Correctness:** aggregate daily revenue in a specified time zone. Test day-boundary events, time zones, late events, and corrections.
6. **Operations:** define an SLO for unmatched rate, monitor pending-record age, and simulate slow catalog updates causing backlog growth.

### Pre-Publication Checklist

- [ ] Key normalization, null/blank handling, and schema rules are explicitly defined.
- [ ] Catalog uniqueness is verified by key and effective period.
- [ ] No record is lost; every transaction enters exactly one branch.
- [ ] Unmatched records capture reason, catalog version, and next handling steps.
- [ ] Rejected separates source data errors, with PII/logging controls.
- [ ] Group totals and counts reconcile with inputs without reference-join duplication.
- [ ] Sink and replay/idempotency mechanisms are verified for streaming runs.
- [ ] Metrics, alerts, and backfill procedures exist for catalog fixes.
- [ ] Historical data behavior is tested after schema upgrades or mapping changes.

## 13. Self-Check Questions

1. Why can an `inner join` underreport revenue without raising any error?
2. When two reference rows share the same key after normalization, what distortions can occur if one is picked arbitrarily?
3. Why should records with invalid amounts not be grouped together with records missing product codes?
4. If historical transactions must be replayed after a catalog recategorizes products, what must be stored to reproduce past results?
5. Why should `matchedAmount` be published alongside unmatched and rejected counts?
6. In streaming, when catalog entries arrive after transactions, how can pending state be processed without duplicating outputs on restore?

The practice closes with one principle: **a responsible join not only produces matched records, but preserves and explains unmatched ones**. Consistent key normalization, duplicate-reference detection, matched/unmatched/rejected routing, reconciliation, and replay-safe design keep Java pipelines and scaled data systems trustworthy and traceable.
