# Inner Join, Left Join, Full Outer Join, and the Meaning of Unmatched Records

A payment transaction may store only `customerId`, while a report requires the customer's `segment` from another source. To enrich the data, we **join** transactions with the customer table using the corresponding key. But if a transaction finds no customer, should it disappear, be retained with missing fields, or be quarantined? If the customer table has records that never generated a transaction, should they appear in the output? Those questions define the differences between an **inner join**, a **left outer join**, and a **full outer join**.

This lesson belongs to the **Joining and Enrichment** chapter of the **DATA_PROCESSING** module. Learners connect join operations with normalization, filtering, transformation, grouping, and aggregation using Java Collections and the Stream API; they also examine the meaning of unmatched records across batch, streaming, and distributed processing—where state, time windows, backpressure, replay, errors, and result verification must also be managed.

## 1. Illustrative Problem: Transactions on the Left, Customers on the Right

Suppose we have normalized and deduplicated `PAID` payment events. The transaction dataset (denoted **L**, left side) consists of:

| Row | `eventId` | `tenantId` | `customerId` | `amountVnd` |
| --- | --- | --- | --- | ---: |
| L1 | E1 | T1 | C1 | 100.000 |
| L2 | E2 | T1 | C2 | 80.000 |
| L3 | E3 | T1 | C9 | 40.000 |
| L4 | E4 | T1 | C1 | 20.000 |
| L5 | E5 | T2 | C1 | 50.000 |

The customer reference table (denoted **R**, right side) consists of:

| Row | `tenantId` | `customerId` | `segment` |
| --- | --- | --- | --- |
| R1 | T1 | C1 | VIP |
| R2 | T1 | C2 | NEW |
| R3 | T1 | C3 | TRIAL |
| R4 | T2 | C1 | NEW |
| R5 | T2 | C5 | VIP |

The **join key** is **`(tenantId, customerId)`**, not merely `customerId`. `T1/C1` and `T2/C1` are two distinct customers in two tenants. This is an illustrative dataset following the convention that each key in the customer table appears **exactly once**. All events have passed contract validation and belong to Vietnam reporting date `2026-11-29`.

Observe three critical facts:

1. **L3** (`T1/C9`) has no matching customer in R: this is an **unmatched left record**.
2. **R3** (`T1/C3`) and **R5** (`T2/C5`) are not referenced by any transaction: these are **unmatched right records**.
3. **L1** and **L4** both join with **R1**. This is not an error: multiple transactions can belong to one customer. One R row can join with multiple L rows, even though customer keys in R remain unique.

In the example, the original total amount in L is **290.000 VND**. This will help verify how many transactions a join strategy retains and whether joining duplicates revenue.

## 2. Which Records Do the Three Join Types Keep?

### 2.1. Inner join — keeps only matched pairs

An **inner join** emits one result row for each **pair** of left/right records satisfying the join condition. Without a counterpart, a record does not appear in the inner join output.

```text
INNER JOIN = (L,R) pairs with matching keys
```

Output on the illustrative dataset:

| Left transaction | Right customer | Segment | Amount VND |
| --- | --- | --- | ---: |
| L1 / E1 | R1 / T1-C1 | VIP | 100.000 |
| L2 / E2 | R2 / T1-C2 | NEW | 80.000 |
| L4 / E4 | R1 / T1-C1 | VIP | 20.000 |
| L5 / E5 | R4 / T2-C1 | NEW | 50.000 |

**4 matched pairs**, totaling **250.000 VND**. L3 has no customer so it is absent; R3 and R5 are also absent. Inner join is useful when metrics **should only be published for successfully enriched data**, but you must not silently present 250.000 VND as total source revenue if the unmatched 40.000 VND is left unexplained.

### 2.2. Left outer join — keeps every record on the left

A **left join** retains every L record. If an R counterpart exists, matched pairs are produced; otherwise, a row is emitted keeping L intact with fields from R in an **absent/missing value** state (in SQL, typically `NULL`).

```text
LEFT JOIN = matched (L,R) pairs + unmatched L with empty R
```

Result:

| Left transaction | Right customer | Segment | Amount VND | Status |
| --- | --- | --- | ---: | --- |
| E1 | T1-C1 | VIP | 100.000 | MATCHED |
| E2 | T1-C2 | NEW | 80.000 | MATCHED |
| E3 | — | — | 40.000 | LEFT_ONLY |
| E4 | T1-C1 | VIP | 20.000 | MATCHED |
| E5 | T2-C1 | NEW | 50.000 | MATCHED |

There are **5 result rows** here because R has unique keys: four matched pairs and one unmatched left row. The total amount from L remains **290.000 VND** when summing the amount column across these rows. However, revenue by **segment** cannot yet assign E3's 40.000 VND accurately; a policy is needed for the missing-information group.

**A left join does not automatically imply that the output data is completely valid.** It only preserves the left side relationally. Post-join, a business step may decide to quarantine `LEFT_ONLY`, label it "unclassified" if allowed, or hold the record pending reference arrival.

### 2.3. Full outer join — keeps matched and unmatched from both sides

A **full outer join** emits all matched pairs, all unmatched L rows, and all unmatched R rows:

```text
FULL OUTER JOIN
  = MATCHED_PAIRS + LEFT_ONLY + RIGHT_ONLY
```

Result:

| Left transaction | Right customer | Segment | Amount VND | Status |
| --- | --- | --- | ---: | --- |
| E1 | T1-C1 | VIP | 100.000 | MATCHED |
| E2 | T1-C2 | NEW | 80.000 | MATCHED |
| E3 | — | — | 40.000 | LEFT_ONLY |
| E4 | T1-C1 | VIP | 20.000 | MATCHED |
| E5 | T2-C1 | NEW | 50.000 | MATCHED |
| — | T1-C3 | TRIAL | — | RIGHT_ONLY |
| — | T2-C5 | VIP | — | RIGHT_ONLY |

There are **7 result rows**: four matched pairs, one unmatched left, and two unmatched right. The two `RIGHT_ONLY` rows merely indicate customers with no transactions in the referenced source set; **there is no transaction to add to revenue**, and you should not replace the missing amount with a synthetic `0 VND` transaction.

Full outer join is especially useful for **two-source reconciliation, comparing data coverage, and finding remainders on both sides**. It does not mean "every row must be counted into monetary metrics".

### 2.4. Quick Comparison Table

| Property | INNER | LEFT | FULL OUTER |
| --- | --- | --- | --- |
| Produces key-matched L–R pairs | Yes | Yes | Yes |
| Keeps L records without R | No | Yes | Yes |
| Keeps R records without L | No | No | Yes |
| Can R values be missing on an L row? | No | Yes | Yes |
| Can rows contain only R, without L? | No | No | Yes |
| Typical purpose | Keep only linked data | Enrich while preserving the entire primary source | Reconcile/audit both sources |

The terms **left/right depend on position in the query**, not an inherent property of a table. Swapping the two tables while still using LEFT JOIN changes which record set is preserved.

## 3. Does "Unmatched" Mean "Bad Data"?

You cannot decide merely because `join` returned `NULL`. **An unmatched record is a technical relational observation**, whereas an "error" is a conclusion based on the **contract and source completeness**.

| Situation | Plausible interpretation | Appropriate handling |
| --- | --- | --- |
| A `PAID` transaction points to `T1/C9`, yet a complete customer snapshot lacks the key | Referential violation or source emitted wrong ID | `REJECTED/UNKNOWN_CUSTOMER`, retain raw and sourceRef |
| Transaction arrives before customer-creation event in streaming | **Temporarily** missing reference | `PENDING_REFERENCE`, bounded wait and reprocess |
| Customer `T1/C3` has no transactions in the period under review | Simply a customer who hasn't purchased; completely normal | `RIGHT_ONLY` for reconciliation, do not auto-flag as error |
| Customer has transactions, but segment attribute is `null` | Key pair still **matched**, only an attribute is missing | Validate `segment` constraint separately; do not confuse with customer not found |
| Customer table recently changed key/tenant while transactions still use old ID | Key mapping issue or requires version/alias | Trace source and apply key-compatibility policy |
| Customer lookup service returns HTTP 503 | Unknown whether the customer exists or not | Retry/halt at infrastructure layer, do not assign `UNKNOWN_CUSTOMER` |

A useful classification on the left side:

```text
VALID_INPUT
  -> MATCHED                    # matched exactly one reference record
  -> LEFT_ONLY_PENDING          # may wait for late-arriving reference
  -> LEFT_ONLY_REJECTED         # missing reference violating finalized contract
  -> MULTIPLE_MATCHES           # violates many-to-one join contract

INVALID_INPUT                    # bad key, schema, timestamp, ...
TECHNICAL_RETRY                 # join service or sink failing
```

Note: `MULTIPLE_MATCHES` is a *multiplicity-check* branch; a relational join may still emit multiplied pairs before the check runs. You must define dimension conflict-resolution rules rather than simply calling `distinct()` at the end to erase the evidence.

## 4. Relationship Types and Join Multiplicity: Root Cause of Doubled Revenue

Join output is not a set of unique keys. SQL and list-based implementations typically have **bag/multiset semantics**: rows with duplicate values can appear multiple times, and every pair of rows satisfying the join condition is produced.

For a key `k`:

- `L(k)`: number of left rows with key `k`;
- `R(k)`: number of right rows with key `k`;
- `matchedPairs(k) = L(k) × R(k)` when both counts are positive.

| Left rows with same key | Right rows with same key | INNER pairs | LEFT rows for that key | Remarks |
| ---: | ---: | ---: | ---: | --- |
| 2 | 1 | 2 | 2 | Many-to-one, typically transactions → customer |
| 1 | 2 | 2 | 2 | One-to-many, can duplicate transaction |
| 2 | 2 | 4 | 4 | Many-to-many, multiplicative growth |
| 1 | 0 | 0 | 1 | One `LEFT_ONLY` row |
| 0 | 1 | 0 | 0 | Appears only in FULL as `RIGHT_ONLY` |

In the main example, `T1/C1` has **2 transactions** and only **1 customer row**, producing 2 valid pairs. If the customer table accidentally has a second row `T1/C1, VIP-ALT`, those same two transactions produce **4 pairs** instead of 2. Total inner pairs jump from 4 to **6**; `SUM(amountVnd)` post-join would add an extra **120.000 VND** even though source amounts never changed.

Before joining to enrich a transaction with **one customer segment**, the contract must check:

1. Is `(tenantId,customerId)` in the reference table **unique** at the applicable version/point-in-time?
2. Is each transaction expected to match **0 or 1** reference row, or can it match many?
3. If there are multiple customer versions, has **one effective version** at `eventTime` been selected?
4. If the source contains replayed payment events, have they been deduplicated by **logical identity**?
5. If the system intentionally joins many-to-many (e.g., orders–categories), what allocation principle ensures amounts are not double-counted?

The **general row-count formula** over valid keys is:

```text
matchedPairs = sum_k (L(k) * R(k))
leftOnly     = sum_k (L(k) if R(k) = 0)
rightOnly    = sum_k (R(k) if L(k) = 0)

innerRows = matchedPairs
leftRows  = matchedPairs + leftOnly
fullRows  = matchedPairs + leftOnly + rightOnly
```

When table R is key-unique, `leftRows = number of L rows` provided no secondary filter drops rows. When R is not unique, **LEFT JOIN still retains all L rows, but the output row count can exceed L's row count**.

## 5. SQL: Expressing the Three Joins and Inspecting Unmatched Records

Suppose we have two tables `paid_events p` and `customer_snapshot c` with key pair `tenant_id, customer_id`. Join conditions in every query include tenant to prevent cross-tenant customer mismatches.

### Inner join

```sql
SELECT p.event_id, p.tenant_id, p.customer_id,
       p.amount_vnd, c.segment
FROM paid_events AS p
INNER JOIN customer_snapshot AS c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id;
```

### Left outer join

```sql
SELECT p.event_id, p.tenant_id, p.customer_id,
       p.amount_vnd, c.segment
FROM paid_events AS p
LEFT JOIN customer_snapshot AS c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id;
```

To find unmatched left events:

```sql
SELECT p.event_id, p.tenant_id, p.customer_id, p.amount_vnd
FROM paid_events AS p
LEFT JOIN customer_snapshot AS c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id
WHERE c.customer_id IS NULL;
```

This is standard practice **when the right key is guaranteed non-`NULL` in a valid match**. If table R has optional key fields or special `ON` conditions, redefine the check column or use `NOT EXISTS` to avoid misclassification.

### Full outer join

```sql
SELECT p.event_id,
       COALESCE(p.tenant_id, c.tenant_id) AS tenant_id,
       COALESCE(p.customer_id, c.customer_id) AS customer_id,
       p.amount_vnd,
       c.segment
FROM paid_events AS p
FULL OUTER JOIN customer_snapshot AS c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id;
```

`COALESCE` in the example displays the shared key when only one side is present; **do not use `COALESCE(amount_vnd, 0)` to turn a `RIGHT_ONLY` customer into a 0 VND transaction** if business logic must distinguish "no transaction" from "zero-value transaction". Not all SQL engines support `FULL OUTER JOIN` syntax directly: check the dialect, or compose an equivalent using appropriate join/anti-join parts.

### Beware of `WHERE` After LEFT JOIN

```sql
SELECT p.event_id, c.segment
FROM paid_events p
LEFT JOIN customer_snapshot c
  ON p.tenant_id = c.tenant_id
 AND p.customer_id = c.customer_id
WHERE c.segment = 'VIP';
```

`WHERE c.segment = 'VIP'` filters out rows where `segment IS NULL`, causing `LEFT_ONLY` events to **vanish from the result**. This query works if you want **only events matched to the VIP segment**, but it no longer preserves all left records as in the original left join requirement.

Moving `c.segment = 'VIP'` into `ON` **keeps L rows** while treating any non-VIP customer as *not matching the new join condition*. Both forms mean different things; choose based on the analytical goal rather than habit.

### `NULL` Keys: Java Map and SQL Can Differ

With standard `p.customer_id = c.customer_id` comparison in SQL, `NULL = NULL` does not evaluate to true, so two missing keys never match each other. A Java `Map` can hold a `null` key or a composite key object with `null` components, and `equals` may consider two such keys equal. Therefore, when simulating SQL with Collections, define an **explicit rule for missing keys**: quarantine, treat as unmatched, or apply null-safe comparison per contract. The Java example below **rejects empty/null keys before joining** to prevent accidental matches.

## 6. Java 17: Implementing INNER, LEFT, and FULL with Collections

For data that fits in RAM, you can build a **hash index on the R side** by `CustomerKey`, then iterate L to find counterparts. To support FULL JOIN, you must track **which specific R rows matched**, even if R contains multiple rows with identical contents. Therefore, the example assigns a **row position** to each R row rather than using `Set<Customer>` (which could collapse identical rows).

Rules and boundaries of the example:

- All events in list L have already been validated as `PAID`, with non-negative VND amounts and stable, unique `eventId`. Grouping date uses `eventTime` in `Asia/Ho_Chi_Minh`.
- `CustomerKey = (tenantId, customerId)`. If a key component is blank/`null`, the program **halts with a data error** rather than attempting a match.
- The join algorithm **preserves all key-matching pairs**, even when table R has duplicate keys; the step enriching revenue by a single segment checks **R uniqueness** before publishing results.
- `JoinRow` may lack `payment` or `customer` in outer joins. `MatchType` indicates why; never access the missing side without checking its type.

Save the file as `JoinTypesDemo.java` to run standalone in a Java 17 environment:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class JoinTypesDemo {
    record CustomerKey(String tenantId, String customerId) {}

    record Payment(String eventId, String tenantId, String customerId,
                   BigDecimal amountVnd, Instant eventTime) {
        CustomerKey key() { return new CustomerKey(tenantId, customerId); }
    }

    record Customer(String tenantId, String customerId, String segment) {
        CustomerKey key() { return new CustomerKey(tenantId, customerId); }
    }

    record IndexedCustomer(int position, Customer customer) {}

    enum JoinKind { INNER, LEFT, FULL }
    enum MatchType { MATCHED, LEFT_ONLY, RIGHT_ONLY }

    record JoinRow(Payment payment, Customer customer, MatchType type) {}

    record GroupKey(LocalDate day, String tenantId, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            if (byDay != 0) return byDay;
            int byTenant = tenantId.compareTo(other.tenantId);
            return byTenant != 0
                    ? byTenant : segment.compareTo(other.segment);
        }
    }

    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static void requireKey(CustomerKey key) {
        if (key.tenantId() == null || key.tenantId().isBlank()
                || key.customerId() == null || key.customerId().isBlank()) {
            throw new IllegalArgumentException("INVALID_JOIN_KEY");
        }
    }

    // Call only when the contract requires one dimension row per key.
    static void requireUniqueDimension(List<Customer> customers) {
        Set<CustomerKey> seen = new HashSet<>();
        for (Customer customer : customers) {
            requireKey(customer.key());
            if (!seen.add(customer.key())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_CUSTOMER_KEY: " + customer.key());
            }
        }
    }

    // Hash join with bag semantics: every key-matching pair is one row.
    static List<JoinRow> join(
            List<Payment> payments,
            List<Customer> customers,
            JoinKind kind) {

        Map<CustomerKey, List<IndexedCustomer>> rightIndex =
            new HashMap<>();
        for (int i = 0; i < customers.size(); i++) {
            Customer customer = customers.get(i);
            requireKey(customer.key());
            rightIndex.computeIfAbsent(
                customer.key(), ignored -> new ArrayList<>()
            ).add(new IndexedCustomer(i, customer));
        }

        boolean[] matchedRight = new boolean[customers.size()];
        List<JoinRow> result = new ArrayList<>();

        for (Payment payment : payments) {
            requireKey(payment.key());
            List<IndexedCustomer> matches =
                rightIndex.getOrDefault(payment.key(), List.of());

            if (matches.isEmpty()) {
                if (kind != JoinKind.INNER) {
                    result.add(new JoinRow(
                        payment, null, MatchType.LEFT_ONLY));
                }
                continue;
            }

            for (IndexedCustomer match : matches) {
                result.add(new JoinRow(
                    payment, match.customer(), MatchType.MATCHED));
                matchedRight[match.position()] = true;
            }
        }

        // FULL JOIN adds exactly those R rows that participated in no pairs.
        if (kind == JoinKind.FULL) {
            for (int i = 0; i < customers.size(); i++) {
                if (!matchedRight[i]) {
                    result.add(new JoinRow(
                        null, customers.get(i), MatchType.RIGHT_ONLY));
                }
            }
        }
        return result;
    }

    static long countType(List<JoinRow> rows, MatchType type) {
        return rows.stream().filter(row -> row.type() == type).count();
    }

    static BigDecimal totalPayments(List<Payment> payments) {
        return payments.stream()
            .map(Payment::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        Instant time = Instant.parse("2026-11-28T17:05:00Z");
        List<Payment> payments = List.of(
            new Payment("E1", "T1", "C1", new BigDecimal("100000"), time),
            new Payment("E2", "T1", "C2", new BigDecimal("80000"), time),
            new Payment("E3", "T1", "C9", new BigDecimal("40000"), time),
            new Payment("E4", "T1", "C1", new BigDecimal("20000"), time),
            new Payment("E5", "T2", "C1", new BigDecimal("50000"), time)
        );
        List<Customer> customers = List.of(
            new Customer("T1", "C1", "VIP"),
            new Customer("T1", "C2", "NEW"),
            new Customer("T1", "C3", "TRIAL"),
            new Customer("T2", "C1", "NEW"),
            new Customer("T2", "C5", "VIP")
        );

        // Each customer has one segment in this snapshot.
        requireUniqueDimension(customers);

        List<JoinRow> inner = join(payments, customers, JoinKind.INNER);
        List<JoinRow> left = join(payments, customers, JoinKind.LEFT);
        List<JoinRow> full = join(payments, customers, JoinKind.FULL);

        long matched = countType(full, MatchType.MATCHED);
        long leftOnly = countType(full, MatchType.LEFT_ONLY);
        long rightOnly = countType(full, MatchType.RIGHT_ONLY);

        // Take only rows with both payment and customer to compute revenue
        // by segment; do not fabricate 0 VND transactions for RIGHT_ONLY.
        Map<GroupKey, BigDecimal> revenueByGroup = inner.stream()
            .collect(Collectors.groupingBy(
                row -> new GroupKey(
                    row.payment().eventTime()
                       .atZone(REPORT_ZONE).toLocalDate(),
                    row.payment().tenantId(),
                    row.customer().segment()
                ),
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    row -> row.payment().amountVnd(),
                    BigDecimal::add
                )
            ));

        BigDecimal sourceAmount = totalPayments(payments);
        BigDecimal matchedAmount = revenueByGroup.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal missingReferenceAmount = full.stream()
            .filter(row -> row.type() == MatchType.LEFT_ONLY)
            .map(row -> row.payment().amountVnd())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Because the dimension is unique, each payment appears once
        // in LEFT JOIN (matched or LEFT_ONLY).
        if (inner.size() != 4 || left.size() != payments.size()
                || full.size() != 7
                || matched != 4 || leftOnly != 1 || rightOnly != 2
                || sourceAmount.compareTo(
                       matchedAmount.add(missingReferenceAmount)) != 0) {
            throw new IllegalStateException("JOIN_RECONCILIATION_FAILED");
        }

        System.out.printf("INNER=%d LEFT=%d FULL=%d%n",
            inner.size(), left.size(), full.size());
        System.out.printf("MATCHED_PAIRS=%d LEFT_ONLY=%d RIGHT_ONLY=%d%n",
            matched, leftOnly, rightOnly);
        revenueByGroup.forEach((key, value) ->
            System.out.printf("%s | %s | %s | %s VND%n",
                key.day(), key.tenantId(), key.segment(),
                value.toPlainString()));
        System.out.printf(
            "SOURCE_AMOUNT=%s MATCHED_AMOUNT=%s LEFT_ONLY_AMOUNT=%s%n",
            sourceAmount.toPlainString(), matchedAmount.toPlainString(),
            missingReferenceAmount.toPlainString());

        // Test dimension data with wrong cardinality to see pair explosion risk.
        List<Customer> duplicatedDimension = new ArrayList<>(customers);
        duplicatedDimension.add(new Customer("T1", "C1", "VIP-ALT"));
        int inflatedRows = join(
            payments, duplicatedDimension, JoinKind.INNER).size();
        if (inflatedRows != 6) {
            throw new IllegalStateException("UNEXPECTED_JOIN_MULTIPLICITY");
        }
        System.out.println("DUPLICATE_DIMENSION_INNER_ROWS=" + inflatedRows);
        try {
            requireUniqueDimension(duplicatedDimension);
            throw new IllegalStateException("DUPLICATE_NOT_DETECTED");
        } catch (IllegalArgumentException expected) {
            System.out.println("DUPLICATE_DIMENSION_REJECTED=true");
        }
    }
}
```

Expected output:

```text
INNER=4 LEFT=5 FULL=7
MATCHED_PAIRS=4 LEFT_ONLY=1 RIGHT_ONLY=2
2026-11-29 | T1 | NEW | 80000 VND
2026-11-29 | T1 | VIP | 120000 VND
2026-11-29 | T2 | NEW | 50000 VND
SOURCE_AMOUNT=290000 MATCHED_AMOUNT=250000 LEFT_ONLY_AMOUNT=40000
DUPLICATE_DIMENSION_INNER_ROWS=6
DUPLICATE_DIMENSION_REJECTED=true
```

**Interpretation:** `INNER` has 4 pairs because E3 finds no customer; `LEFT` has 5 rows because it retains E3; `FULL` adds 2 customers not referenced by any transaction. The three post-inner-join revenue groups sum to **250.000 VND**; E3's 40.000 VND goes to the `LEFT_ONLY` route. Adding a duplicate customer record `T1/C1` causes both transactions E1/E4 to match an extra time, raising inner pairs from 4 to **6**. `requireUniqueDimension` detects and rejects reference data that violates the contract.

### Limitations of the Example

This is an **in-RAM hash join**: the right-side index, pair lists, and all three join outputs are held in memory. With large sources or very large reference tables, the design needs partitioning, spilling, sort-merge join, or an engine supporting external joins. Expected time complexity of a hash join with well-distributed hashing is roughly `O(|L| + |R| + output_pairs)`, while RAM depends on index and result sizes; many-to-many joins can make pair counts very large.

The program does not implement parsers, durable quarantine, checkpoints, replay, or database transactions. It assumes both sources are normalized, the customer table is a deterministic snapshot, and event IDs in L are deduplicated. The `null/blank` checks halt on invalid keys to avoid mis-joining; production systems may **quarantine records with source and reason codes** instead of failing the entire batch, depending on the contract.

## 7. Reconciling Counts and Values After Joining

To distinguish unmatched records from lost data, you must measure in the **right units**: left rows, right rows, matched pairs, and business values.

### 7.1. Counts on Each Side

In the sample dataset with unique dimension R:

```text
leftInputRows = 5
rightInputRows = 5

matchedLeftRows = 4
unmatchedLeftRows = 1
matchedRightRows = 3     # R1, R2, R4
unmatchedRightRows = 2   # R3, R5

matchedPairs = 4         # R1 participates in two pairs L1-R1 and L4-R1
innerRows = 4
leftRows = 4 + 1 = 5
fullRows = 4 + 1 + 2 = 7
```

Two reconciliation equations **must not be conflated**:

```text
leftInputRows  = matchedLeftRows  + unmatchedLeftRows
rightInputRows = matchedRightRows + unmatchedRightRows

fullOutputRows = matchedPairs + unmatchedLeftRows + unmatchedRightRows
```

`matchedRightRows=3` is the number of distinct R rows that **participated in at least one pair**, not the pair count `matchedPairs=4`. Never assume these two figures are equal when multiple transactions share a customer.

### 7.2. Preserving Monetary Totals in Many-to-One Joins

When each transaction matches **at most one** customer and every transaction contributes once to either `MATCHED` or `LEFT_ONLY`:

```text
sourceAmount = matchedAmount + unmatchedLeftAmount
290000       = 250000       + 40000
```

If an inner join drops E3 yet a dashboard still labels it "total source revenue 290.000", the result is missing **40.000 VND**. How to handle this depends on metric semantics: publish "successfully enriched revenue: 250.000", keep the 40.000 error route and a completeness rate; or block publication until reconciliation passes.

If R has duplicate keys, `matchedAmount` computed from **matched pairs** can be **greater than** the sum of left transactions. In that case, you cannot use the equality above to validate the result; you must inspect or resolve join multiplicity before aggregating. Never blindly apply `SELECT DISTINCT` on output: two real transactions can share the same amount and segment, while duplicated join pairs can carry differing data.

### 7.3. Recommended Metrics

| Metric | Meaning | Anomaly signal |
| --- | --- | --- |
| `left_input_count` | Valid events entering the join | Mismatch against finalized source set |
| `right_snapshot_count` | Dimension rows in snapshot | Changes without a version bump |
| `matched_left_count` | L events finding at least one R | Sudden drop after customer table update |
| `left_only_count` | L events without R | Source sending unknown customer IDs, delayed dimension |
| `right_only_count` | R rows without L | Often normal: customers without transactions |
| `matched_pair_count` | Actual matched pairs | Exceeds L count when many-to-one is expected |
| `duplicate_right_key_count` | R keys violating uniqueness | Risk of doubling totals |
| `left_only_amount` | Value of unenriched transactions | Amount of unsegmented revenue |
| `retry_count`, `pending_age` | Progress handling missing references | Prolonged pending records or technical errors |

Metrics should carry `sourceVersion`, `referenceSnapshot`, `joinRuleVersion`, and appropriate data ranges/offsets to compare equivalent scopes. A new dimension snapshot can alter match rates **without** any new payment events arriving.

## 8. Temporal Joins: Same Key, Different Versions

In real systems, customers can change segments over time. Joining `(tenantId, customerId)` against the current table alone is insufficient to define historical reports.

Suppose customer `T1/C1` was `NEW` before Nov 20 and `VIP` starting Nov 20:

| Customer | Effective from | Effective to (exclusive) | Segment |
| --- | --- | --- | --- |
| T1/C1 | 2026-11-01T00:00Z | 2026-11-20T00:00Z | NEW |
| T1/C1 | 2026-11-20T00:00Z | — | VIP |

A transaction on Nov 15 and one on Nov 25 share the same customer key but have **different segments at event time**. There are two valid metrics answering different questions:

1. **Join against current snapshot:** all transactions of C1 can be tagged `VIP` because at reporting time C1 is VIP.
2. **Temporal/as-of join:** each transaction is assigned the customer record **effective at the event's timestamp**.

For a temporal join, the conceptual condition is:

```sql
ON p.tenant_id = c.tenant_id
AND p.customer_id = c.customer_id
AND p.event_time >= c.valid_from
AND (p.event_time < c.valid_to OR c.valid_to IS NULL)
```

Effective intervals must **not overlap** for the same key if each event is to match at most one customer version. `eventTime`, `validFrom`, and `validTo` must share the same instant semantics, never mixing local time with UTC. If the dimension table only stores dates without times, define the timezone as well as start/end-of-day boundaries.

In streaming, reference tables can arrive late or be retroactively corrected. The system must choose between **keeping results per the finalized snapshot**, **waiting for sufficient reference data**, or **emitting updates** for prior transactions/groups. If an update changes a segment, it must **retract the contribution from the old group and add it to the new group**; never merely add another amount.

## 9. Batch, Streaming, and Distributed Processing

### 9.1. Batch: Finalizing Both Inputs and Reconciling

In batch, both L and R can be finalized snapshots. You can run a hash join (when R fits in RAM), a sort-merge join (when both are sorted by key), or a partitioned/disk-backed join. Afterward, reconcile:

- Pre/post-join L row counts and amounts;
- Matched pair counts and unmatched L/R row counts;
- Duplicate R keys and records missing reference data;
- Reference table version, filter rules, and result calculation method;
- Whether re-running the same snapshot yields identical results without duplicate sink writes.

If R is very large, `Map<CustomerKey,...>` may exceed RAM. You can **externally sort both sides by key and merge-join**, or use an engine with spilling/partitioned hash join. With sorted data, take special care to handle **duplicate key groups** properly so pairs are neither dropped nor duplicated.

### 9.2. Streaming: An "Unmatched" Record May Not Be Final

In streaming, an L event can arrive before its corresponding R record. An event-time, windowed **left outer join** can only finalize `LEFT_ONLY` after satisfying policies for **window, watermark, lateness, and completeness**. If `LEFT_ONLY` is emitted immediately before seeing R, a later R may force the system to **retract or revise** previously emitted output.

Example:

```text
10:03  L: payment E1 for T1/C1 arrives
10:05  No effective R seen in window: provisional pending state
10:08  R: customer T1/C1 arrives late
10:09  Join E1 with R, enrich segment; close pending state per policy
```

If a user saw row E1 with `segment=NULL` at 10:05, the system must replace/re-account the old record upon successful match rather than treating `E1 LEFT_ONLY` and `E1 MATCHED` as **two independent transactions**. Finalization conditions depend on watermarks and allowed lateness; watermarks are progress signals based on assumptions and **do not strictly prove no older data remains**.

In a **full outer streaming join**, either side can appear first or later. You must store **state for both L and R**, track which rows have matched, and decide when to emit `LEFT_ONLY`/`RIGHT_ONLY`. An unbounded stream without time boundaries or suitable completion assumptions cannot determine that a row "will never have a counterpart".

### 9.3. State, TTL, Replay, and Backpressure

Hash state for streaming joins can grow rapidly with key count and unmatched waiting events. A **TTL** that is too short loses the ability to match late data; an infinite TTL consumes memory/disk uncontrollably. Contracts must define allowed lateness, time boundaries, TTL, and how to backfill data arriving past the deadline.

If a worker processes an L–R pair and crashes before committing offsets, the event may be replayed. You must combine **event IDs, checkpoints, state, and idempotent/transactional sink writes** to avoid duplicating output records. An in-RAM `HashSet` of IDs does not guarantee exactly-once across restarts.

If the source outpaces the join rate or R stops updating, backlogs can grow. Use **backpressure**, bounded buffers, persistent storage for pending data, timeouts/throttling, and appropriate worker scaling. Never drop waiting records and report them as final `LEFT_ONLY` when the system actually lacked the ability to determine them.

### 9.4. Distributed Processing: Routing Related Keys to the Right Place

In distributed joins, so that pairs sharing `(tenantId,customerId)` can meet, engines typically:

1. **Broadcast** a small side (usually the dimension) to all workers; or
2. **Shuffle/repartition** both sides by the **same join key**; or
3. **Sort-merge join** across compatibly organized partitions.

If L is hash-partitioned by `eventId` while R is hash-partitioned by `customerId`, a worker cannot inspect only local data and conclude a customer does not exist. **A local non-match does not mean a global non-match**; full distribution/synchronization must occur before classification.

A distributed full outer join must also determine which R records matched on **any worker** before emitting `RIGHT_ONLY`; emitting `RIGHT_ONLY` independently per shard without coordination can produce extra records or miss matches. Under key *skew*, a customer with excessive transactions can create a bottleneck. Sub-partitioning, broadcasting, or engine-supported skew techniques can be used, provided multiplicity and reconciliation remain intact.

## 10. Testing Joins and Catching Incorrect Results

A good test suite does not just verify that result rows exist: it must cover **matched, single-side unmatched, duplicate keys, missing keys, reference versions, and errors**.

| Case | Expectation |
| --- | --- |
| One L matches one R | One INNER/LEFT/FULL row carrying both sides |
| One L without R | Absent in INNER; `LEFT_ONLY` in LEFT and FULL |
| One R without L | `RIGHT_ONLY` only in FULL |
| Two L sharing key, one R | Two matched pairs, not just one |
| One L, two R sharing key | Two pairs per bag semantics; violation detected if unique dimension required |
| Two tenants with same `customerId` | No cross-tenant matching |
| `NULL` or blank key | Per contract: quarantine or no match; never match two missing keys |
| Matching R row with `segment=NULL` | Key pair matches; validate missing attribute separately |
| `WHERE` filtering R column after LEFT JOIN | Check whether unmatched L rows are accidentally dropped |
| Temporal join with two overlapping effective intervals | Detect multiple versions matching same event time |
| L arrives before R in streaming | Wait per policy; do not conclude missing reference prematurely |
| Worker crashes and replays event | No duplicate pairs or inflated final totals |
| Duplicate source events or many-to-many join | Verify pair counts and output values adhere to contract |

For batch, maintain a small **golden dataset** like the L/R tables at the beginning of this lesson, hand-calculate pair counts and amounts, and compare against Java/SQL. For streaming, test across checkpoints/offsets and specific windows, including late events and outputs requiring revision. For distributed execution, test keys residing on different workers and retry scenarios.

## 11. Practice Exercises

**Exercise 1 — Result Classification.** Using the exact L and R tables from Section 1: list which events lack a customer, which customers have never had a transaction, and the row counts of inner/left/full joins. Explain why the number of matched pairs does not equal the number of matched customers.

**Exercise 2 — Cardinality.** Add a row `(T1,C1,VIP-ALT)` to table R. How many INNER pairs, LEFT rows, and FULL rows result? What is INNER revenue if summing `amountVnd` across all pairs, and by which amounts was it multiplied?

**Exercise 3 — Choosing Join Types.** (a) A report showing only successfully enriched transactions; (b) a reconciliation table retaining all transactions and flagging missing customers; (c) an audit of both transactions lacking customers and customers lacking transactions. Choose inner, left, or full for each goal, and name one quality check that join type alone cannot replace.

**Exercise 4 — SQL and `NULL`.** Why can `WHERE c.segment='VIP'` after a LEFT JOIN drop L records that found no customer? If `p.customer_id=NULL` and `c.customer_id=NULL`, does standard `p.customer_id = c.customer_id` in SQL produce a match? Compare this with using key objects in a Java `HashMap`.

**Exercise 5 — Temporal Join.** Customer `T1/C1` has segment `NEW` before Nov 20 and `VIP` afterward. One transaction occurs on Nov 15 and another on Nov 25. When do both land in `VIP`, and when do they land in different segments? What condition prevents a transaction from matching two versions?

**Exercise 6 — Late Arrival in Streaming.** Payment event E1 arrives at 10:03, the corresponding customer arrives at 10:08, and the system emitted `LEFT_ONLY` at 10:05. Identify the risk if a dashboard sums `LEFT_ONLY` and `MATCHED` as two transactions; design a correction approach using stable keys, watermarks, and result updates.

**Reference Answers:** Exercise 1 has `L3` unmatched left, `R3/R5` unmatched right, row counts `INNER=4, LEFT=5, FULL=7`; three distinct R rows participate in four pairs. Exercise 2 yields `INNER=6, LEFT=7, FULL=9` because both `T1/C1` transactions match an extra time; pair-summed revenue is `250.000 + 120.000 = 370.000 VND`, higher than the original matched transaction revenue. Exercise 3 uses inner, left, full respectively; multiplicity and unmatched rates still require explicit checks. Exercise 4: `WHERE` drops rows with `c.segment=NULL`; SQL `NULL = NULL` does not return `TRUE`. Exercise 5: current snapshot can give `VIP` to both, while event-time temporal join picks `NEW` then `VIP`; non-overlapping effective intervals prevent double matches. Exercise 6 requires retracting/upserting the provisional output so E1 is never counted twice.

### Takeaways

- **Inner join** retains only **matched pairs**; **left join** additionally keeps **unmatched left records**; **full outer join** also keeps **unmatched right records**.
- **Unmatched does not necessarily mean error**. Transactions lacking customers depend on the contract and dimension completeness; customers without transactions can be completely normal.
- **Multiplicity is decisive:** a key with `m` rows in L and `n` rows in R produces `m×n` pairs. Verify uniqueness and reference versioning before summing.
- **Two-sided reconciliation and value reconciliation are distinct checks:** matched pair count is not matched R row count; left join directly preserves monetary totals only when transactions are not multiplied.
- In batch, streaming, and distributed pipelines, control **snapshots, event time, temporal joins, state, watermarks, checkpoints, backpressure, retries, and idempotency**. A completed join execution alone does not prove complete or accurate results.
