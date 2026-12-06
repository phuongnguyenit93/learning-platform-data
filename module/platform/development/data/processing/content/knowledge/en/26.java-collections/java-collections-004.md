# Designing Group Keys with equals and hashCode

> **Chapter:** Collections in Java  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguish batch, streaming, and distributed processing while managing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how `HashMap`, `HashSet`, and `Collectors.groupingBy` use `hashCode()` and `equals()` to determine whether elements belong to the **same logical group**.
2. Distinguish **business key**, **group key**, **partition key**, and **event delivery ID**; understand why a key missing tenant, time, or currency easily produces wrong results.
3. Follow the contract of `Object.equals` and `Object.hashCode`: reflexive, symmetric, transitive, consistent, non-null; equal objects must have equal hashes.
4. Design **immutable composite keys** using Java 17 `record`s or manual classes, using the exact attributes and normalization rules dictated by the data contract.
5. Recognize common mistakes: missing `hashCode` override, using `==` instead of `equals` on `String`, mutable keys, relying on mutable arrays/lists, comparing `BigDecimal` across different scales, unclear `null` handling, and using wrong time zones.
6. Write a Java 17 pipeline filtering, deduplicating, and applying `groupingBy` on `(tenantId, accountId, minuteStartUtc)`, reconciling results across `HashMap.merge`, `Collectors.groupingBy`, and `groupingByConcurrent`.
7. Understand the difference between **equality for grouping** and a **cross-process stable partitioner/hash**, especially during scale-out, state recovery, checkpoints, or mixed schema/rule versions.
8. Build contract tests, property-based tests, bad-data matrices, and **per-key count/sum checks** to catch accidental group merging or erroneous group splitting.

## 2. The Problem: When Two Seemingly Identical Records Do Not Group as Expected

A DATA_PROCESSING pipeline receives payment events and computes **transaction count and total VND amount by tenant, account, and UTC minute**.

The source may contain:

- `" a01 "` and `"A01"` representing the same account if the contract allows **trimming leading/trailing whitespace and case-insensitivity**.
- `"T1/A01"` and `"T2/A01"` as **two customers in different tenants**, despite identical account IDs.
- `"T1/A01"` at **10:00** and **10:01** belonging to **two different reporting windows**.
- An event redelivered due to retry, where the same event ID must yield **one business contribution** per the dedup policy.
- A `FAILED` event excluded from the `CAPTURED` KPI per the example contract.

Two relations must be kept distinct:

1. **Duplicate-event relation:** same `(sourceNamespace, eventId)` and same canonical payload, used to prevent redeliveries from double-counting.
2. **Same-group relation:** same `(tenantId, canonicalAccountId, minuteStartUtc)`, used for `count/sum`.

Two events E01 and E02 with different IDs but the same account and minute **must be summed into the same group**. Two deliveries of E01 with the same ID must not be treated as **two new transactions** merely because they share a GroupKey.

### 2.1. Running Dataset

All timestamps fall on **2026-11-29 UTC**:

| Delivery | eventId | tenant | raw account | UTC time | Status | VND |
| ---: | --- | --- | --- | --- | --- | ---: |
| 1 | E01 | T1 | `" a01 "` | 10:00:10 | CAPTURED | 100000 |
| 2 | E02 | T1 | `"A01"` | 10:00:25 | CAPTURED | 50000 |
| 3 | E03 | T1 | `"A02"` | 10:00:40 | CAPTURED | 70000 |
| 4 | E04 | T2 | `"A01"` | 10:00:47 | CAPTURED | 90000 |
| 5 | E05 | T1 | `"A01"` | 10:01:02 | CAPTURED | 30000 |
| 6 | E06 | T1 | `"a02"` | 10:01:06 | CAPTURED | 20000 |
| 7 | E07 | T2 | `"A01"` | 10:01:14 | CAPTURED | 10000 |
| 8 | E08 | T1 | `"A01"` | 10:00:55 | FAILED | 40000 |
| 9 | E01 (replay) | T1 | `" a01 "` | 10:00:10 | CAPTURED | 100000 |
| 10 | E10 | T1 | `"A02"` | 10:00:58 | CAPTURED | 5000 |

There are **10 deliveries**, **1 FAILED**, **1 exact duplicate CAPTURED replay**, and **8 distinct CAPTURED events**. Correct total:

\[
100000+50000+70000+90000+30000+20000+10000+5000
=375000\;\text{VND}.
\]

Baseline result:

| GroupKey (tenant/account/UTC minute) | count | sumVnd |
| --- | ---: | ---: |
| T1 / A01 / 10:00 | 2 | 150000 |
| T1 / A01 / 10:01 | 1 | 30000 |
| T1 / A02 / 10:00 | 2 | 75000 |
| T1 / A02 / 10:01 | 1 | 20000 |
| T2 / A01 / 10:00 | 1 | 90000 |
| T2 / A01 / 10:01 | 1 | 10000 |
| **All 6 groups** | **8** | **375000** |

Forgetting `tenantId` mixes `T1/A01` and `T2/A01`. Using unnormalized raw accounts splits `" a01 "` and `"A01"` into two keys. Forgetting the minute adds 10:01 transactions into 10:00. These mismatches **do not necessarily change the grand total**, so every GroupKey must be reconciled individually.

## 3. A Group Key Defines “Two Records Belong to the Same Group”

### 3.1. Business Equivalence Relation

Definition:

\[
k(e)=
\big(\operatorname{tenant}(e),\,
\operatorname{canonicalAccount}(e),\,
\operatorname{minuteStartUtc}(e)\big).
\]

Two events belong to the same group iff:

\[
e_1\sim e_2
\iff k(e_1).equals(k(e_2)).
\]

Here `GroupKey.equals` is designed to reflect the **business meaning** of those three fields. Grouping is never defined by “objects sharing a memory address,” “having the same hash,” or “identical raw JSON text.”

When the contract requires adding `currency`, `businessType`, `schemaVersion`, or `dimensionEffectiveDate` to the grain, **GroupKey must change too**. Never add or drop attributes arbitrarily just to shrink map size.

### 3.2. What Should and Should Not Go into GroupKey?

| Field | Belongs in Example GroupKey? | Reason |
| --- | --- | --- |
| `tenantId` | **Yes** | Isolates account namespace |
| `canonicalAccountId` | **Yes** | Identifies customer group |
| `minuteStartUtc` | **Yes** | Event occurrence minute by event time |
| `eventId` | **No** | Used for dedup; adding it splits every event into its own group |
| `amountVnd` | **No** | Quantity being aggregated; adding it partitions by amount |
| `processingTime` | **No** | Retries would alter GroupKey if processing time were used |
| `deliveryAttempt` | **No** | Same business event may be redelivered |
| `workerId`/`partitionNumber` | **No** | Execution infrastructure, not business grain |
| `currency` | If source is multi-currency | Must group by currency or convert via versioned FX rate |
| `ruleVersion` | Per output contract | May namespace snapshot/output, not part of GroupKey by default |

**GroupKey does not replace filtering/dedup.** Deduplication uses event identity or business revision, whereas group-by aggregates multiple valid events into one group.

### 3.3. Do Not Pick a Group Key Based Only on Sample Data

It is tempting to write:

~~~java
Map<String, Long> byAccount = ...;
~~~

Yet this design is **under-scoped** if an account ID can exist across multiple tenants or windows. The fact that current sample input has only one tenant **is no reason** to omit tenant from the key when the contract allows multiple tenants.

Sound design starts from the **grain**, not from small test datasets.

## 4. How Does HashMap Use `hashCode` and `equals`?

### 4.1. Two Steps with Distinct Roles

Conceptually, when calling:

~~~java
map.merge(groupKey, partial, Summary::merge);
~~~

`HashMap` performs roughly these steps:

1. Obtain `groupKey.hashCode()` and transform the hash internally to locate a slot/bucket.
2. Among potentially matching entries, use `equals` to determine whether it is the **same logical key**.
3. If the key exists, merge into that entry's value; otherwise, create a new entry.
4. For `get`, `containsKey`, and `remove`, rely on corresponding hash/equality checks.

This describes **semantics**, not a guarantee of bucket layout, iteration order, or complexity across all implementations.

### 4.2. Equal `hashCode` Does Not Imply `equals` Is True

A hash is an `int`; you cannot uniquely encode every possible tuple of Strings and Instants into 32 bits. **Hash collisions are normal**, not proof that two keys are equal.

~~~text
k1.hashCode() == k2.hashCode()
    DOES NOT imply k1.equals(k2).

k1.equals(k2) == true
    REQUIRES k1.hashCode() == k2.hashCode().
~~~

Example of two distinct `String`s with the same hash:

~~~java
System.out.println("FB".hashCode() == "Ea".hashCode()); // true
System.out.println("FB".equals("Ea"));                  // false
~~~

`HashMap` still separates those two keys via `equals`. **Never** use `hashCode` alone as a record ID or group identifier.

### 4.3. Why Is Overriding equals Without Overriding hashCode a Bug?

Here is a **counterexample**:

~~~java
final class BrokenKey {
    final String account;

    BrokenKey(String account) {
        this.account = account;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof BrokenKey that
            && account.equals(that.account);
    }

    // Wrong: inherits identity-based Object.hashCode().
}

Map<BrokenKey, Integer> totals = new HashMap<>();
totals.put(new BrokenKey("A01"), 1);
Integer seen = totals.get(new BrokenKey("A01"));
~~~

Two `BrokenKey("A01")` instances are considered equal by `equals`, yet can have **different hashes** under `Object.hashCode`. `HashMap.get` may return `null` even though the corresponding business entry is present.

This is a **contract violation**, not merely a performance issue. Whenever you override `equals`, you must override `hashCode` over the **exact same set of fields defining equality**.

### 4.4. Why Doesn't `==` Replace `equals` for String?

~~~java
String a = new String("A01");
String b = new String("A01");

System.out.println(a == b);      // false: object identity
System.out.println(a.equals(b)); // true: string content
~~~

String literal interning occasionally makes `==` “appear to work” in a quick test, yet it is not String's equality contract. For account IDs read from CSV, JSON, databases, or APIs, always use `String.equals` after business-rule canonicalization.

## 5. Standard Contract of equals and hashCode

### 5.1. Five Properties of equals

For non-null objects `x,y,z`:

1. **Reflexive:** `x.equals(x) == true`.
2. **Symmetric:** if `x.equals(y)` then `y.equals(x)`.
3. **Transitive:** if `x.equals(y)` and `y.equals(z)` then `x.equals(z)`.
4. **Consistent:** if fields participating in equality do not change, repeated calls to `equals` must yield consistent results.
5. **Non-null:** `x.equals(null) == false`.

Furthermore:

\[
x.equals(y)\Rightarrow x.hashCode()=y.hashCode().
\]

The converse is not required.

### 5.2. Consistency of hashCode

By contract, an object whose equality-defining fields remain unchanged must return the same `hashCode` across calls within the same execution. Java **does not guarantee** arbitrary hashes stay identical across JVMs or library versions.

A `hashCode` returning a constant value for every object is **valid under the equality contract** yet performs poorly due to heavy collisions. A `hashCode` with great distribution that uses fields different from `equals` **violates the contract**.

### 5.3. Never Modify Equality Fields After Becoming a Map Key

`HashMap` stores entries based on the key's hash at insertion time. Modifying `key.accountId` or `key.windowStart` afterward without rebuilding the map causes `get`/`remove` to **fail to locate the entry**, leading to erratic map behavior.

Invariant:

> **Throughout the time an object serves as a key in a hash-based collection, the values used by `equals` and `hashCode` must remain stable.**

Even if `HashMap` does not immediately fail on every input, lookups are no longer trustworthy. Use **immutable keys** instead of mutating and “hoping the hash map reindexes itself.”

## 6. Designing Immutable Composite Keys with Java 17 Records

### 6.1. Why Are Records Well Suited?

In Java 17, a `record` automatically generates:

- Private final fields for components.
- Public accessors such as `tenantId()`, `accountId()`.
- `equals` and `hashCode` derived from **all record components**.
- `toString` helpful for observability/logging.

Example:

~~~java
record GroupKey(
    String tenantId,
    String accountId,
    Instant minuteStartUtc
) {}
~~~

Two `GroupKey` instances with matching components under component equality are treated as equal, even if constructed separately.

**However, a record only guarantees final field references**, not automatic immutability of nested objects. If a component is a mutable `List` or `byte[]`, the record can still hold data mutated after becoming a map key.

### 6.2. Canonicalization Must Happen Before Key Creation

Assume the account contract states:

- Strip Unicode whitespace recognized by Java at **leading/trailing** ends.
- Case-insensitive account codes.
- Tenant codes are also uppercase.
- Do not strip **internal** whitespace inside account codes, and do not apply NFKC Unicode rewriting unless the contract permits it.

An illustrative helper:

~~~java
static String canonicalId(String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("Missing ID");
    }
    String result = raw.strip().toUpperCase(Locale.ROOT);
    if (result.isEmpty()) {
        throw new IllegalArgumentException("Blank ID");
    }
    return result;
}
~~~

`Locale.ROOT` avoids dependence on the worker's default locale; for example, Turkish locale case-conversion rules can produce different outputs. `strip()` handles broader Unicode whitespace than `trim()`, though it does not remove **every** whitespace-like glyph; check against the data contract.

**Important:** normalization **changes equality semantics**. If account IDs are case-sensitive, never blindly uppercase them. This lesson's example **explicitly assumes** the contract allows strip + uppercase.

### 6.3. Validate Invariants at Key Construction Time

~~~java
record GroupKey(
    String tenantId,
    String accountId,
    Instant minuteStartUtc
) {
    GroupKey {
        tenantId = canonicalId(tenantId);
        accountId = canonicalId(accountId);

        Objects.requireNonNull(
            minuteStartUtc, "minuteStartUtc"
        );

        if (!minuteStartUtc.equals(
                minuteStartUtc.truncatedTo(
                    ChronoUnit.MINUTES
                ))) {
            throw new IllegalArgumentException(
                "Key must start at a UTC minute"
            );
        }
    }
}
~~~

With a record's **compact constructor**, Java assigns the normalized parameter values directly to the final fields. `Instant` is immutable and represents an absolute UTC point, preventing two workers with different local time zones from interpreting `LocalDateTime` differently.

Never use `Instant.now()` when creating a payment key when KPIs are based on `occurredAt`; a retry at 10:06 must not shift a 10:00 event into the 10:06 group.

### 6.4. Which Record Components Participate in Equality?

**Every record component** participates in generated `equals`/`hashCode`, including fields added later. Adding `debugLabel` or `sourceFile` as a component of `GroupKey` can **alter grouping logic** and split one group into many.

Attributes purely for observability belong in the **event record**, summary metadata, or another structure—never in the key record unless they genuinely belong to the grain.

### 6.5. HashMap Allows Collisions; Records Do Not Automatically Create Cluster-Wide Partitioners

`GroupKey.hashCode()` supports lookups inside the **running JVM**, not a versioned sharding protocol. Distributed systems need consistent hashing/serialization/partitioners across workers and rescales; Java records do not supply that automatically.

## 7. Mutable Keys: Hard-to-Reproduce Bugs in Data Processing

### 7.1. Counterexample: Changing Account After put

~~~java
final class MutableKey {
    String accountId;

    MutableKey(String accountId) {
        this.accountId = accountId;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey that
            && Objects.equals(accountId, that.accountId);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(accountId);
    }
}

MutableKey key = new MutableKey("A01");
Map<MutableKey, Long> map = new HashMap<>();
map.put(key, 100_000L);

key.accountId = "A02"; // dangerous: changed hash/equality
Long found = map.get(key); // may be null: result cannot be trusted
~~~

Even though the object remains inside the map, lookup may probe a different bucket because its hash changed. Some cases might work by accident due to collisions or unchanged bucket indices, yet there is **no guarantee**.

**Correct approach:** construct a new immutable `GroupKey` and update state under the new key with explicit business operations (possibly retracting the contribution from the old group and applying it to the new one).

### 7.2. Records Containing a List or Array Still Carry Risk

~~~java
record ListKey(List<String> parts) {}

List<String> parts = new ArrayList<>();
parts.add("T1");
parts.add("A01");

ListKey key = new ListKey(parts);
Map<ListKey, Long> totals = new HashMap<>();
totals.put(key, 1L);

parts.add("10:00"); // Key's List.hashCode/equals changes
~~~

`record` does not automatically defensive-copy `parts`. You can write a compact constructor:

~~~java
record SafeListKey(List<String> parts) {
    SafeListKey {
        parts = List.copyOf(parts);
    }
}
~~~

You must still ensure **elements inside the list** are immutable or have stable equality. With `byte[]`, records do not deep-copy; arrays default to reference-identity `equals/hashCode` and mutable elements. If an array key is truly required, build an immutable wrapper with properly scoped `Arrays.equals/hashCode` instead of assuming records compare array contents.

### 7.3. Mutable Records in Stream Pipelines

A stream pipeline like:

~~~java
events.parallelStream()
    .collect(Collectors.groupingBy(
        event -> event.getMutableGroupKey()
    ));
~~~

can fail if the key object is mutated by another thread or by the pipeline itself while the collector runs. `groupingByConcurrent` **does not make mutable keys safe**; it only addresses map/collector concurrency in part.

Ideally follow **normalize → build immutable key → aggregate**, without mutating records or keys during grouping.

## 8. Selecting Key Fields and Normalizing Per Contract

### 8.1. Nulls and Missing Values

`HashMap` permits one `null` key and `null` values, yet in Java 17, `Collectors.groupingBy(classifier)` **rejects a classifier returning null** and may throw `NullPointerException`. `Map.of` also rejects nulls.

Instead of defaulting `null → ""` or `"UNKNOWN"`, choose an explicit policy:

- **Reject/quarantine:** if the ID is mandatory.
- **Dedicated unknown group:** only if business rules require aggregating all missing IDs together, using a typed sentinel/enum that cannot collide with real IDs.
- **Derived key:** only under deterministic, auditable rules.
- **Separate missing-reason groups:** if `MISSING`, `INVALID`, and `UNRESOLVED` must stay distinct.

Using a bare String `"UNKNOWN"` without a namespace can collide with a real account ID named UNKNOWN.

### 8.2. Tenant and Namespace

Two tenants can both have `accountId="A01"`. Without tenant in GroupKey, `HashMap` merges them erroneously; a “high-quality” `hashCode` cannot fix a broken domain model.

When source namespaces, regions, or ledgers differ, verify the true **identity domain**. An event with `eventId="E01"` in two sources is not necessarily a duplicate if event IDs are only unique per source.

### 8.3. Currency and Numeric Types

In the example all amounts are VND as `long`. If inputs are multi-currency:

- Include `currency` in GroupKey; or
- Convert to a target currency using a **versioned exchange rate and rounding policy** pinned prior to grouping.

Never add 100 USD and 100 VND directly and label the sum VND. Never use `double` for monetary sums requiring decimal precision; use integer minor units (`long`) with `Math.addExact`, or `BigDecimal` per contract.

### 8.4. BigDecimal in Keys: equals Checks Scale

~~~java
new BigDecimal("1.0").compareTo(
    new BigDecimal("1.00")) == 0; // true

new BigDecimal("1.0").equals(
    new BigDecimal("1.00"));      // false
~~~

`BigDecimal.equals` distinguishes **scale**. If business rules consider 1.0 and 1.00 the same group, canonicalize values explicitly—such as `stripTrailingZeros()` or `setScale` per currency precision. Do not implicitly rely on a numeric comparator as hash equality.

Conversely, if scale carries meaningful data semantics, do not strip it blindly. Better yet, keep **amount** out of GroupKey when the goal is aggregating amounts.

### 8.5. Floating-Point Numbers and Equality Edge Cases

`Double`/`Float` have NaN and negative zero (`-0.0`), causing equality/hash behavior to diverge from standard arithmetic expectations. Floating-point keys can also destabilize groups due to rounding drift.

For sensor data, consider quantizing/defining range buckets **before key creation**, with explicit bucket boundaries. Never use approximate floating-point calculations as group identities without a tolerance/bucketing contract.

### 8.6. LocalDateTime, Instant, and Time Zones

For event time, grouping by UTC minute should use:

~~~java
Instant minute =
    event.occurredAt().truncatedTo(
        ChronoUnit.MINUTES
    );
~~~

`Instant` is an absolute timestamp. `LocalDateTime` lacks timezone/offset; two machines configured in different zones can interpret the same local time string as two different instants. If grouping by **tenant local business date**, specify the business `ZoneId` and DST/cutoff rules rather than calling `ZoneId.systemDefault()`.

### 8.7. Unicode, Case-Folding, and Canonical Versions

Two strings that “look identical” can have different Unicode code points (precomposed vs. decomposed characters, confusables, whitespace). `String.equals` compares string code units without applying business Unicode normalization.

You may apply `Normalizer.normalize(..., Form.NFC)` if the contract permits; NFKC, case folding, and accent stripping can collapse **distinct** identifiers and require prior approval. Record **normalizationVersion** in rule/output metadata whenever normalization changes so backfills remain accurate.

If one worker runs rule v1 and another runs rule v2, the same input can yield **two different GroupKeys** that fail to merge properly. Reproducibility requires pinned schema, rule, and reference versions.


## 9. Java 17: Grouping by Composite Key with Collections and Stream API

### 9.1. Purpose, Scope, and Assumptions

`GroupingKeyExample.java` uses **Java 17** with **no external libraries**. It performs:

1. Reading a finite `List<Event>` of 10 deliveries.
2. Basic schema validation, `VND` currency check, and `Instant` event time.
3. Filtering only `CAPTURED`.
4. Deduplicating `CAPTURED` events sharing `eventId` and **identical payload**; same ID with a different payload fails rather than silently acting as a revision.
5. Normalizing tenant/account via `strip().toUpperCase(Locale.ROOT)` per the **example's** contract, creating immutable `GroupKey` instances of tenant, account, and UTC minute.
6. Grouping in three ways: `HashMap.merge` in a loop, `Collectors.groupingBy`, and `parallelStream().collect(groupingByConcurrent(...))`.
7. Comparing all three maps against a `Map.of` oracle containing six groups.
8. Printing count/sum in **deterministic order** via a comparator; never relying on `HashMap` iteration order.

**Limitations:** This is a **single-JVM finite-source** demo, not simulating network shuffles, distributed checkpoints, state stores, or sink commits. `LinkedHashMap` deduplication retains every eventId in the sample set and is **not a memory-bounded algorithm for unbounded streams**.

### 9.2. Complete Java 17 Program

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class GroupingKeyExample {

    enum Kind { CAPTURED, FAILED }

    record Event(
        String eventId,
        String tenantId,
        String rawAccountId,
        String currency,
        Kind kind,
        Instant occurredAt,
        long amountVnd
    ) {
        Event {
            if (eventId == null || eventId.isBlank()
                    || tenantId == null || tenantId.isBlank()
                    || rawAccountId == null
                    || rawAccountId.isBlank()
                    || !Objects.equals(currency, "VND")
                    || kind == null || occurredAt == null
                    || amountVnd < 0L
                    || (kind == Kind.CAPTURED
                        && amountVnd == 0L)) {
                throw new IllegalArgumentException(
                    "Invalid event"
                );
            }
        }
    }

    // In this example tenant/account are case-insensitive
    // with leading/trailing whitespace stripped.
    static String canonicalId(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException(
                "Missing identifier"
            );
        }
        String canonical =
            raw.strip().toUpperCase(Locale.ROOT);
        if (canonical.isEmpty()) {
            throw new IllegalArgumentException(
                "Blank identifier"
            );
        }
        return canonical;
    }

    // All components participate in record equals/hashCode.
    // Use only immutable types: String + Instant.
    record GroupKey(
        String tenantId,
        String accountId,
        Instant minuteStartUtc
    ) {
        GroupKey {
            tenantId = canonicalId(tenantId);
            accountId = canonicalId(accountId);
            Objects.requireNonNull(
                minuteStartUtc, "minuteStartUtc"
            );
            if (!minuteStartUtc.equals(
                    minuteStartUtc.truncatedTo(
                        ChronoUnit.MINUTES
                    ))) {
                throw new IllegalArgumentException(
                    "Expected minute boundary"
                );
            }
        }

        static GroupKey from(Event event) {
            return new GroupKey(
                event.tenantId(),
                event.rawAccountId(),
                event.occurredAt().truncatedTo(
                    ChronoUnit.MINUTES
                )
            );
        }
    }

    record Summary(long count, long totalVnd) {
        static final Summary ZERO =
            new Summary(0L, 0L);

        static Summary one(Event event) {
            return new Summary(1L, event.amountVnd());
        }

        static Summary merge(Summary left, Summary right) {
            return new Summary(
                Math.addExact(left.count(), right.count()),
                Math.addExact(
                    left.totalVnd(), right.totalVnd()
                )
            );
        }
    }

    // Dedup by eventId is a DIFFERENT step from group-by.
    // Applied only to CAPTURED for this sample contract.
    static List<Event> uniqueCaptured(
        List<Event> deliveries
    ) {
        Map<String, Event> byEventId =
            new LinkedHashMap<>();

        for (Event event : deliveries) {
            if (event.kind() != Kind.CAPTURED) {
                continue;
            }

            Event previous = byEventId.putIfAbsent(
                event.eventId(), event
            );
            if (previous != null
                    && !previous.equals(event)) {
                throw new IllegalStateException(
                    "Conflicting eventId: "
                    + event.eventId()
                );
            }
        }

        return List.copyOf(byEventId.values());
    }

    static Map<GroupKey, Summary> imperative(
        List<Event> canonical
    ) {
        Map<GroupKey, Summary> result = new HashMap<>();

        for (Event event : canonical) {
            result.merge(
                GroupKey.from(event),
                Summary.one(event),
                Summary::merge
            );
        }
        return Map.copyOf(result);
    }

    static Map<GroupKey, Summary> streamGrouping(
        List<Event> canonical
    ) {
        return Map.copyOf(
            canonical.stream().collect(
                Collectors.groupingBy(
                    GroupKey::from,
                    Collectors.reducing(
                        Summary.ZERO,
                        Summary::one,
                        Summary::merge
                    )
                )
            )
        );
    }

    static Map<GroupKey, Summary> parallelGrouping(
        List<Event> canonical
    ) {
        return Map.copyOf(
            canonical.parallelStream().collect(
                Collectors.groupingByConcurrent(
                    GroupKey::from,
                    Collectors.reducing(
                        Summary.ZERO,
                        Summary::one,
                        Summary::merge
                    )
                )
            )
        );
    }

    static List<Event> sample() {
        return List.of(
            new Event("E01", "T1", " a01 ", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:10Z"),
                100_000L),
            new Event("E02", "T1", "A01", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:25Z"),
                50_000L),
            new Event("E03", "T1", "A02", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:40Z"),
                70_000L),
            new Event("E04", "T2", "A01", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:47Z"),
                90_000L),
            new Event("E05", "T1", "A01", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:02Z"),
                30_000L),
            new Event("E06", "T1", "a02", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:06Z"),
                20_000L),
            new Event("E07", "T2", "A01", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:01:14Z"),
                10_000L),
            new Event("E08", "T1", "A01", "VND",
                Kind.FAILED,
                Instant.parse("2026-11-29T10:00:55Z"),
                40_000L),
            // E01 redelivered with identical payload.
            new Event("E01", "T1", " a01 ", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:10Z"),
                100_000L),
            new Event("E10", "T1", "A02", "VND",
                Kind.CAPTURED,
                Instant.parse("2026-11-29T10:00:58Z"),
                5_000L)
        );
    }

    static void require(boolean check, String description) {
        if (!check) {
            throw new AssertionError(description);
        }
    }

    public static void main(String[] args) {
        List<Event> deliveries = sample();
        List<Event> canonical =
            uniqueCaptured(deliveries);

        long filtered = deliveries.stream()
            .filter(e -> e.kind() == Kind.FAILED)
            .count();
        long duplicates =
            deliveries.size() - filtered - canonical.size();

        Instant minute10 =
            Instant.parse("2026-11-29T10:00:00Z");
        Instant minute11 =
            Instant.parse("2026-11-29T10:01:00Z");

        GroupKey key1 =
            new GroupKey("T1", " a01 ", minute10);
        GroupKey key2 =
            new GroupKey("t1", "A01", minute10);
        GroupKey differentTenant =
            new GroupKey("T2", "A01", minute10);
        GroupKey differentMinute =
            new GroupKey("T1", "A01", minute11);

        require(key1.equals(key2),
            "Equivalent canonical key");
        require(key1.hashCode() == key2.hashCode(),
            "Equal keys require equal hash");
        require(!key1.equals(differentTenant),
            "Tenant isolation");
        require(!key1.equals(differentMinute),
            "Window isolation");
        require(!key1.equals(null),
            "Non-null equality");

        Map<GroupKey, Summary> expected = Map.of(
            new GroupKey("T1", "A01", minute10),
                new Summary(2L, 150_000L),
            new GroupKey("T1", "A01", minute11),
                new Summary(1L, 30_000L),
            new GroupKey("T1", "A02", minute10),
                new Summary(2L, 75_000L),
            new GroupKey("T1", "A02", minute11),
                new Summary(1L, 20_000L),
            new GroupKey("T2", "A01", minute10),
                new Summary(1L, 90_000L),
            new GroupKey("T2", "A01", minute11),
                new Summary(1L, 10_000L)
        );

        Map<GroupKey, Summary> fromMap =
            imperative(canonical);
        Map<GroupKey, Summary> fromStream =
            streamGrouping(canonical);
        Map<GroupKey, Summary> fromParallel =
            parallelGrouping(canonical);

        require(deliveries.size() == 10,
            "Source deliveries");
        require(filtered == 1 && duplicates == 1
                && canonical.size() == 8,
            "Filter and dedup");
        require(expected.equals(fromMap)
                && expected.equals(fromStream)
                && expected.equals(fromParallel),
            "Group totals differ");
        require(expected.size() == 6,
            "Unexpected group cardinality");

        Summary grand = fromMap.values().stream()
            .reduce(Summary.ZERO, Summary::merge);
        require(grand.equals(new Summary(8L, 375_000L)),
            "Grand reconciliation");

        System.out.printf(
            "deliveries=%d filtered=%d duplicates=%d accepted=%d%n",
            deliveries.size(), filtered, duplicates,
            canonical.size()
        );
        System.out.println("keysEquivalent=true");
        System.out.printf(
            "imperativeGroups=%d streamGroups=%d parallelGroups=%d%n",
            fromMap.size(), fromStream.size(),
            fromParallel.size()
        );

        Comparator<Map.Entry<GroupKey, Summary>> order =
            Comparator.comparing(
                (Map.Entry<GroupKey, Summary> entry) ->
                    entry.getKey().tenantId()
            ).thenComparing(
                entry -> entry.getKey().accountId()
            ).thenComparing(
                entry -> entry.getKey().minuteStartUtc()
            );

        fromMap.entrySet().stream()
            .sorted(order)
            .forEach(entry -> {
                GroupKey key = entry.getKey();
                Summary value = entry.getValue();
                System.out.printf(
                    "%s/%s/%s count=%d totalVnd=%d%n",
                    key.tenantId(), key.accountId(),
                    key.minuteStartUtc(), value.count(),
                    value.totalVnd()
                );
            });

        System.out.printf(
            "grandCount=%d grandTotalVnd=%d%n",
            grand.count(), grand.totalVnd()
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
~~~

Save as `GroupingKeyExample.java`. In a **Java 17** environment, run:

~~~text
javac GroupingKeyExample.java
java GroupingKeyExample
~~~

### 9.3. Expected Output

~~~text
deliveries=10 filtered=1 duplicates=1 accepted=8
keysEquivalent=true
imperativeGroups=6 streamGroups=6 parallelGroups=6
T1/A01/2026-11-29T10:00:00Z count=2 totalVnd=150000
T1/A01/2026-11-29T10:01:00Z count=1 totalVnd=30000
T1/A02/2026-11-29T10:00:00Z count=2 totalVnd=75000
T1/A02/2026-11-29T10:01:00Z count=1 totalVnd=20000
T2/A01/2026-11-29T10:00:00Z count=1 totalVnd=90000
T2/A01/2026-11-29T10:01:00Z count=1 totalVnd=10000
grandCount=8 grandTotalVnd=375000
RECONCILIATION=PASS
~~~

Output numbers are **expected based on the program's data**, not confirmation of an executed machine run. The code demonstrates the same logical result across three strategies; do not infer from this output that `parallelStream` is faster or provides distributed fault-tolerant checkpointing.

### 9.4. Why Must All Three Grouping Approaches Produce the Exact Same Map?

- **`Map.merge` loop:** each event builds a `GroupKey`, and HashMap uses record `equals/hashCode` to locate existing entries.
- **`groupingBy`:** the collector partitions canonical events using the exact same `GroupKey.from` and `Summary.merge`.
- **`groupingByConcurrent`:** can organize parallel reduction inside one JVM; immutable record keys and per-key results must match when combination is valid.
- **`Summary.merge`:** sums `count`/`totalVnd` via `Math.addExact`. On deduplicated CAPTURED events, exact integer addition is associative in the **non-overflow** domain, so merge order does not change the final value.

`HashMap`/`groupingBy` do not guarantee iteration order. Output printing uses a `Comparator` on tenant/account/Instant purely for **stable display**; never treat map iteration order as business order.

### 9.5. Why Not Put eventId into GroupKey?

E01 and E02 are **two real CAPTURED events** for the same T1/A01 in minute 10:00; they must produce **count=2, sum=150000**. If GroupKey included eventId, E01/E02 would create two separate groups. Conversely, grouping by account alone without tenant/minute would wrongly merge distinct real groups.

Deduplication is a prior step using `eventId` **before grouping**, not an abuse of group-key equality to prevent duplicates.

### 9.6. What the Demo Does Not Prove

The code does not prove:

- Durable idempotency across a real JVM crash.
- Ability to handle unbounded inputs without exhausting heap.
- State synchronization across multiple JVMs/nodes.
- Correctness of currency conversion, CDC UPDATE/DELETE, or late-event corrections.
- Deterministic output order if the comparator is removed.
- Better performance from `groupingByConcurrent` on every workload.

Production systems also require source contracts, checkpoints/offsets, state TTL, sink modes, retries, output revisions, and reconciliation.

## 10. Implementing equals/hashCode Manually Without Records

### 10.1. Immutable Class Pattern

For codebases requiring a regular class, a proper implementation looks like:

~~~java
final class LegacyGroupKey {
    private final String tenantId;
    private final String accountId;
    private final Instant minuteStartUtc;

    LegacyGroupKey(
        String tenantId,
        String accountId,
        Instant minuteStartUtc
    ) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.accountId = Objects.requireNonNull(accountId);
        this.minuteStartUtc =
            Objects.requireNonNull(minuteStartUtc);
    }

    @Override
    public boolean equals(Object object) {
        if (this == object) {
            return true;
        }
        if (!(object instanceof LegacyGroupKey other)) {
            return false;
        }
        return tenantId.equals(other.tenantId)
            && accountId.equals(other.accountId)
            && minuteStartUtc.equals(
                other.minuteStartUtc
            );
    }

    @Override
    public int hashCode() {
        return Objects.hash(
            tenantId, accountId, minuteStartUtc
        );
    }
}
~~~

This snippet assumes the caller already canonicalized IDs and minute **before constructing** `LegacyGroupKey`. In a strict implementation, the constructor should **validate/canonicalize itself** so no other path can construct an invalid key, matching `record GroupKey` in the main example.

Specifically:

- `equals` compares **the exact three fields**.
- `hashCode` also uses **the exact three fields**.
- Fields are `private final` with immutable `String/Instant` types.
- The class is `final`, avoiding symmetry/transitivity bugs if a subclass adds equality state.
- Uses `instanceof` pattern matching valid in Java 17.

### 10.2. Do Not Add “Convenience” Fields to equals Outside the Grain

Suppose `sourceFile` is added for logging. If `equals`/`hashCode` starts comparing `sourceFile` too, two events for the same account/minute from two input files split into two groups. Metadata outside group identity belongs outside the key or inside value/lineage fields.

### 10.3. Why Is Subclassing Key Classes Often Troublesome?

A base key comparing tenant/account can consider two objects equal, while a subclass adding currency or window uses different equality. That easily breaks **symmetry** or **transitivity** between base and subclass.

Prefer **final immutable classes/records**, or composition with a dedicated key type per grain, rather than complex inheritance hierarchies for hash keys.

### 10.4. Changing a Key Schema Also Changes Equality

Adding a record component or changing canonicalization can alter grouping semantics after deployment. When backfilling or merging state across versions, you must:

- Version the `GroupKey`/normalization contract.
- Migrate/recompute state or run batch backfills pinned to a source cut.
- Never arbitrarily merge state built under rule v1 with state built under v2.
- Verify totals and cardinalities before/after migration per tenant/key.
- Maintain rollback/output publication versioning when changing grouping rules.

## 11. HashMap, HashSet, groupingBy, and TreeMap: Choices That Affect Semantics

### 11.1. HashMap and HashSet

`HashMap<K,V>` uses K's hash/equality; `HashSet<K>` normally shares the same semantics since it is built on hash-based set mechanics.

~~~java
Set<GroupKey> keys = new HashSet<>();
keys.add(new GroupKey("T1", "A01", minute));
keys.add(new GroupKey("T1", " a01 ", minute));
// If constructor canonicalizes as shown, size is 1.
~~~

**Note:** this illustrates `GroupKey` from the main example; `Set/HashSet` imports must be added when running standalone. Adding two equal keys does not create two entries.

### 11.2. groupingBy Returns a Map Based on Key Equality

~~~java
Map<GroupKey, Long> counts =
    events.stream().collect(
        Collectors.groupingBy(
            GroupKey::from,
            Collectors.counting()
        )
    );
~~~

This snippet assumes `events` has already passed filtering/dedup if KPIs require it. `Collectors.counting()` counts **stream elements**, unaware if an element is a redelivery of the same event.

Default `groupingBy(classifier)` creates an implementation-chosen `Map`; do not rely on a specific map type or iteration order unless configured. To require a specific map type, use the `mapFactory` overload—yet **map type cannot fix a classifier with the wrong grain**.

### 11.3. groupingByConcurrent Is In-Process Parallelism

~~~java
Map<GroupKey, Long> counts =
    events.parallelStream().collect(
        Collectors.groupingByConcurrent(
            GroupKey::from,
            Collectors.counting()
        )
    );
~~~

`groupingByConcurrent` uses a concurrent map and coordinates downstream collectors, yet does not mean “every key runs completely lock-free in parallel.” Hot keys, combiner costs, contention, and overhead can make it slower than a sequential loop.

**Never mutate keys/records serving as classifiers**, never share an unsynchronized `HashMap` across threads for manual `merge`, and never assume this collector provides cross-JVM checkpoints or replays.

### 11.4. TreeMap Uses Comparator Instead of hashCode

`TreeMap` orders and determines “same key in the map” via comparator/natural order: if `compare(k1,k2)==0`, two keys are considered equivalent by the map's ordering even when `equals` says otherwise.

Therefore a `TreeMap` comparator should be **consistent with equals** whenever standard `Map` semantics are expected. If a comparator compares only `accountId` while omitting tenant/time, `TreeMap` can **overwrite/collapse** keys that `HashMap` keeps separate.

`TreeMap` is not a “fix for hash collisions”; choose it when sorted traversal/range queries are needed and the comparator reflects the **entire grain**.

### 11.5. Do Not Use toString as a Key Out of Convenience

~~~java
String key = tenantId + "|" + accountId + "|" + minute;
~~~

String concatenation carries risks:

- Without delimiter escaping, a component containing `|` can make two different tuples produce the same string.
- Time/timezone formatting changes across versions.
- Hard to enforce null/canonicalization rules.
- Serialization format gets entangled with business equality.

Prefer a typed `record GroupKey`; when a byte/String key is genuinely required for cache/partition/network use, specify **schema/length-prefix/escaping and version** explicitly.

## 12. Evaluating and Optimizing Group Key Costs

### 12.1. Memory Depends on Key Count, Not Just Row Count

With \(N\) records and \(K\) open GroupKeys:

- A `Map<GroupKey, Summary>` grows state by **group count K**.
- `Collectors.groupingBy(key, toList())` retains **all events** per group, growing memory toward N.
- `Collectors.groupingBy(key, counting()/summingLong())` keeps only **one accumulator per group**, saving memory when individual input rows are not needed.

The example uses `Summary(count,sum)` so logical aggregate state scales with groups, while `uniqueCaptured` still keeps a **dedup ledger proportional to event IDs**—in long-lived streams that can be many times larger than the aggregate map.

### 12.2. Hash Collisions, Hash Quality, and CPU

Expected average complexity of hash map operations is typically near `O(1)` given good hashing/distribution, though not a worst-case guarantee for every data pattern/implementation. Heavy collisions slow maps down and burn CPU in `equals`, especially when keys hold long Strings or nested structures.

Never replace `hashCode` with a function reading only the **first character of the account**; that causes massive collisions when many accounts share prefixes. `Objects.hash` or record auto-generation is a safe correctness baseline; benchmark afterward on real data.

### 12.3. Create GroupKey Once or Multiple Times?

In complex streams, classifiers may run across multiple stages. You can normalize events and build keys upfront:

~~~java
record KeyedEvent(GroupKey key, Event event) {}

List<KeyedEvent> keyed = canonical.stream()
    .map(e -> new KeyedEvent(
        GroupKey.from(e), e
    ))
    .toList();
~~~

This example uses type names from the main program. In production, balance **avoiding repeated canonicalization** against **retaining extra wrapper objects/records**. Never keep all of `keyed` on the heap for large sources; process sequentially/streaming and retain only required accumulators/state.

### 12.4. If Cardinality K Is Too Large

When group key count reaches tens of millions, even perfect immutable keys cannot bypass single-JVM memory ceilings. Consider:

- Sorting by GroupKey and streaming group-by-group aggregation.
- External sort or hash partitioning/spilling to disk.
- Embedded keyed state store with eviction/TTL and checkpoints.
- Splitting computation/state across workers or multiple nodes.
- Closing windows/watermarks to release state when the contract allows.
- Measuring peak RSS/heap/GC/spill and state bytes, not just record counts.

**Switching to a “clever” hashCode to force keys together is never a valid way to save RAM.** It breaks grain semantics.


## 13. From In-JVM Group Keys to Distributed Keyed State

### 13.1. Four Distinct Identity Types to Separate

In a pipeline:

~~~mermaid
flowchart LR
    I["Event source"] --> V["Validate + normalize"]
    V --> D["Dedup by event/business ID"]
    D --> K["Immutable GroupKey"]
    K --> P["Partition/shuffle"]
    P --> S["Keyed aggregate/window state"]
    S --> O["Versioned sink + reconciliation"]
~~~

Four related yet distinct concepts:

1. **Event identity:** `eventId` or `(sourceNamespace,eventId)` determines whether an event has already been delivered.
2. **Group identity:** `GroupKey` determines which contributions are summed together.
3. **Partition/owner identity:** `partitionId` or owner epoch indicates which worker holds state for a set of keys.
4. **Output identity:** `(GroupKey,outputRevision)` or change ID determines whether a sink result has already been published.

You cannot replace all four IDs with `groupKey.hashCode()`. Different events can share a GroupKey; different GroupKeys can share a hash; two attempts of the same event can run on different workers.

### 13.2. Java hashCode Is Not a Durable Partitioning Protocol

An illustration splitting groups across P partitions:

~~~java
int partition =
    Math.floorMod(groupKey.hashCode(), partitionCount);
~~~

This formula works for **discussing hash partitioning inside a single program**, yet as a long-lived cross-node protocol you also need:

- Canonical field encoding: field order, types, charset, Unicode, nulls, and delimiters/length prefixes.
- Specified hash/partitioner algorithm and version.
- Rules for when `partitionCount` or key schema changes.
- State migration/checkpoints when keys change owners.
- Hash collision protection: store the **full key**, not only a 32-bit hash.

A formal model:

\[
owner(k)=\operatorname{floorMod}
\big(\operatorname{stableHash}(\operatorname{encodeVersioned}(k)),P\big).
\]

**Never assume a record's auto-generated hashCode is a stable on-disk/cluster partition key across runtimes or schema versions.** The Java Collections hash contract is not a network serialization contract.

### 13.3. Hash Collision Differs from Wrong Equality

Two keys can share a hash yet still belong to two groups if `!k1.equals(k2)`. A state store or DB indexing solely by hash as primary key without storing the full GroupKey risks **merging accounts/tenants** on collision.

Conversely, if a classifier omits tenant or normalizes wrongly, two groups collapse right at **`GroupKey.equals`**. Even the best hash algorithm cannot repair a flawed equality model.

### 13.4. Partition by Full GroupKey or by Account?

There are at least two strategies:

- **Hash by full GroupKey:** different minutes of one account can land on different workers; works well when windows are independent, though cross-window/session ops need care.
- **Hash by tenant+account:** every minute of an account shares an owner; good for timeline/session state, though a very hot account can become a bottleneck.

For append-only group-by, a correct partitioner guarantees **all contributions of the same logical GroupKey are eventually merged**. If a hot key is temporarily split into subkeys for partial sums, it must **merge back under the original GroupKey** before final publication.

**GroupKey is a business contract; the partitioner is an execution choice.** Never inject shard numbers into business group results merely for load balancing.

### 13.5. State Migration and CDC Group Changes

Payment P1 at revision 1 belongs to T1/A01, minute 10:00, amount 100000. Revision 2 moves it to T1/A02, same minute, amount 80000:

~~~text
P1 rev1: GroupKey(T1,A01,10:00) -> +1 / +100000
P1 rev2: GroupKey(T1,A02,10:00) -> desired new state

Correction:
    A01/10:00 -> count -= 1, sum -= 100000
    A02/10:00 -> count += 1, sum += 80000
~~~

You must retain the business key/revision/before-image to know the old group. If the two keys live on different owners, both updates require suitable transactions/changelogs/output revisions; isolated `ConcurrentHashMap.merge` per worker does not provide cross-key transactions.

When a worker crashes and keys change owners, you must restore keyed state, dedup ledgers, source offsets, window timers, and ownership epochs consistently. Correct in-JVM `equals/hashCode` does not automatically guarantee durable checkpoints or exactly-once sink effects.

### 13.6. Event Time and State Cardinality

An event occurring at 10:00:58 but delivered at 10:06 still belongs to minuteStartUtc=10:00. Using `Instant.now()` inside GroupKey makes replays shift groups.

In streaming with millions of open GroupKeys/windows, state can exceed heap even with immutable keys and valid hashes. You need watermarks/lateness policies, TTLs, spill/state stores, bounded queues, and backpressure. Never use weak hashes to collapse groups just to shrink state, as that corrupts data.

## 14. Identifying Common Mistakes

### 14.1. Root Cause, Consequence, and Fix Table

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Override `equals` without `hashCode` | Equal keys lack equal hashes | Use exact same fields in both methods |
| Use `==` to compare `String` | Splits equal-content keys | `String.equals` |
| Store only `hashCode` as group ID | Hash collisions merge groups | Store full key |
| Mutable key object | `get/remove` erratic after field edit | Record/final immutable class |
| Record holding mutable List/array | Equality shifts indirectly | Defensive copy/immutable nested data |
| Missing `tenantId` | Mixes account IDs across tenants | Namespaced composite key |
| Missing `minuteStartUtc` | Mixes 10:00 and 10:01 | Exact event-time grain |
| Putting `eventId` in GroupKey | Splits each payment into a separate group | Dedup separately by event ID |
| Putting `amount` in key | Splits groups by summed value | Put amount in accumulator |
| Missing canonicalization | `" a01 "` and `"A01"` split groups | Normalize per business contract |
| Over-normalizing beyond contract | Distinct real accounts merge | Lock down case/Unicode policy |
| Relying on default Locale/timezone | Keys differ across machines | `Locale.ROOT`, `Instant`/business zone |
| `groupingBy` returning null key | NPE in Java 17 | Validate/quarantine/typed sentinel |
| `BigDecimal` in key with varying scale | Unintended split of 1.0 vs. 1.00 | Numeric canonicalization per contract |
| `TreeMap` comparator omitting a field | Map treats distinct keys as one | Comparator consistent with equals |
| Parallel Stream over mutable keys | Races, corrupted grouping | Immutable keys and safe collectors |
| Aggregating FAILED | Inflates CAPTURED KPI | Filter before grouping |
| Missing redelivery dedup | Same event summed twice | Ledger/idempotent sink |
| Inconsistent v1/v2 key rules | Replay/state merge breaks | Pin normalization/schema version |
| Checking grand total only | Misses cross-tenant misattribution | Reconcile per GroupKey |
| Unbounded K | OOM under high cardinality | External sort/state store/TTL/spill |

### 14.2. Three Separate Fault Classes

- **Data contract error:** group grain or normalization rules do not match business reality.
- **Java equality error:** `equals/hashCode` violates its contract, keys mutate, or reference equality is used.
- **Pipeline error:** filtering, dedup, joins, windows, sink revisions, or checkpoints inflate/deflate contributions.

A program with a spotless `record GroupKey` is still **business-wrong** if the selector omits tenant, sources are wrongly deduped, or event time turns into processing time. Never restrict debugging solely to `HashMap`.

### 14.3. Why Do Simple Unit Tests Easily Miss Bugs?

- Single tenant cannot detect missing tenant.
- Single minute cannot detect missing minuteStartUtc.
- String literals alone hide `==` bugs due to interning.
- No replays cannot detect missing dedup.
- No distinct account IDs sharing a hash cannot catch using hashes as IDs.
- ASCII-uppercase-only tests skip normalization/Locale/Unicode bugs.
- Checking only the grand total misses shifts between groups.
- Sequential-only runs hide shared mutation/unsafe concurrent collectors.

Proactively write tests for **key scope**, **malformed records**, and **retries** rather than happy-path-only checks.

## 15. Verifying equals/hashCode and Reconciling Results

### 15.1. Invariants to Verify

**Invariant 1 — Reflexive:** `k.equals(k) == true`.

**Invariant 2 — Symmetric:** `a.equals(b) == b.equals(a)`.

**Invariant 3 — Transitive:** if `a.equals(b)` and `b.equals(c)`, then `a.equals(c)`.

**Invariant 4 — Non-null:** `k.equals(null) == false`.

**Invariant 5 — Equal hash:** if `a.equals(b)` then `a.hashCode() == b.hashCode()`.

**Invariant 6 — Stable hash:** when equality components do not change, hash stays stable within the same execution.

**Invariant 7 — Canonicalization:** `new GroupKey("t1"," a01 ",m)` equals `new GroupKey("T1","A01",m)` per example policy.

**Invariant 8 — Tenant isolation:** T1/A01 and T2/A01 are not equal.

**Invariant 9 — Minute isolation:** T1/A01 at 10:00 and 10:01 are not equal.

**Invariant 10 — Dedup vs. grouping:** redelivered E01 does not increment count; distinct E02 in the same group must be added.

**Invariant 11 — Source:** 10 deliveries = 1 FAILED + 1 duplicate + 8 accepted CAPTURED.

**Invariant 12 — Totals:** 6 groups, grand count=8, total=375000 VND.

**Invariant 13 — Order-independence:** permuting accepted events does not alter the map under non-overflowing integer addition.

**Invariant 14 — Parallel equality:** loop, sequential stream, and `groupingByConcurrent` produce the same map under the example contract.

**Invariant 15 — Key version:** workers on the same source cut use the same key normalization/encoding version.

### 15.2. Test Matrix

| Scenario | Expected | Bug Caught |
| --- | --- | --- |
| `" a01 "` and `"A01"` in T1, same minute | One group | Missing canonicalization |
| T1/A01 and T2/A01 | Two groups | Missing tenant |
| T1/A01 10:00 and 10:01 | Two groups | Missing time |
| Identical E01 redelivery | One contribution | Missing dedup |
| E01 duplicate ID, different amount | Conflict per contract | Dropped/multiplied contribution |
| Two real eventIds in same group | Count=2 | Confusing grouping with dedup |
| FAILED 40000 | Excluded from KPI | Wrong filter |
| Null or whitespace account | Reject/quarantine | Null/blank key |
| Currency other than VND | Controlled reject/route | Mixing units |
| `new String("A01")` | Equal by content | `==` comparison |
| `"FB"` and `"Ea"` | Hash collision does not merge | Hash used as ID |
| Mutating key after `put` | Prohibited | Lost lookup |
| Record with mutable array | Needs immutable wrapper | Broken equality expectation |
| BigDecimal 1.0/1.00 | Per canonical policy | Scale semantics |
| Different Unicode forms | Per normalization policy | Key drift |
| Event time on minute boundary | Exact minute group | Off-by-one |
| Parallel stream | Matches oracle | Shared mutation/combiner |
| TreeMap comparator missing tenant | Must fail contract test | Comparator inconsistency |
| Very large group cardinality K | Bound/spill/state store | Heap OOM |
| CDC changing account | Retract old/apply new | Half-correction |
| Worker partition changing owner | Identity unchanged | Wrong state restore |
| Rule v1 differs from v2 | Clear version/rollback | Corrupted state merge |

### 15.3. Property-Based and Metamorphic Tests

Beyond expected tables, generate input variants and verify:

1. Multiple representations of `"A01"` with contract-allowed whitespace and casing produce the same key/hash.
2. Changing any component genuinely belonging to the grain (tenant/account/minute) yields a distinct key.
3. Construct distinct String identities (`new String(...)`) with identical content to test `equals`.
4. Generate three equal objects and verify reflexive/symmetric/transitive/hash rules.
5. Permute source input; after filter/dedup/group, results produce the exact same map.
6. Duplicate deliveries 0–3 times with the same eventId/payload; summary stays unchanged.
7. Split accepted events across P partitions, combine locally, then merge by full GroupKey; map matches oracle.
8. Generate many keys/collisions to measure GC/CPU and verify correctness.
9. Inject nulls, blanks, BigDecimal scales, Unicode, and timestamps near minute boundaries.
10. Use a dataset with hot keys under `parallelStream`, verifying correctness before throughput.

**The oracle must be independent of the implementation under test.** If “expected” uses the exact same buggy classifier as production code, property tests can pass while business groups remain wrong.

### 15.4. Canonical Reconciliation Table for the Example

~~~text
SOURCE:
  deliveries=10
  filtered FAILED=1
  duplicate E01=1
  accepted CAPTURED=8

GROUPS:
  T1/A01/10:00 -> count=2, sum=150000
  T1/A01/10:01 -> count=1, sum=30000
  T1/A02/10:00 -> count=2, sum=75000
  T1/A02/10:01 -> count=1, sum=20000
  T2/A01/10:00 -> count=1, sum=90000
  T2/A01/10:01 -> count=1, sum=10000

GROUP COUNT=6
GRAND COUNT=8
GRAND TOTAL=375000 VND
~~~

If T1/A01 is over by 10000 and T2/A01 is short by 10000, the grand total still equals 375000. To catch this, compare **per-group count/sum**, source IDs, rule/schema versions, and output revisions.

### 15.5. Cross-Checking Java Against SQL

~~~sql
SELECT
    tenant_id,
    account_id_canonical,
    minute_start_utc,
    COUNT(*) AS transaction_count,
    SUM(amount_vnd) AS total_vnd
FROM canonical_captured_events
GROUP BY
    tenant_id,
    account_id_canonical,
    minute_start_utc;
~~~

SQL `GROUP BY` is also affected by **collation, null grouping, timezone conversion, and data types**, which can differ from Java `GroupKey.equals`. To reconcile two systems, enforce identical canonicalization/time/rounding policies and the same source cut. Never compare SQL over raw accounts against Java over normalized accounts and conclude Java is broken.


## 16. Pre-Implementation Checklist for Group Key Design

### 16.1. Data, Java, and Operations Checklist

1. **Is the grain clear?** Does a group represent tenant/account/minute or other dimensions?
2. **Is the namespace sufficient?** Can account IDs collide across tenants, sources, or regions?
3. **Is normalization contracted?** Do strip, case-folding, Unicode, currency, and timezone have rule versions?
4. **Is the key immutable?** Are all record components immutable or defensively copied?
5. **Equality contract?** Do `equals`/`hashCode` use identical fields and satisfy reflexive/symmetric/transitive/consistent rules?
6. **Extraneous fields?** Did eventId, amount, attemptId, source file, or worker ID accidentally slip into GroupKey?
7. **Collisions handled properly?** Are full keys stored/compared instead of treating a hash integer as business identity?
8. **Null policy?** Can a `groupingBy` classifier return null? Are missing values rejected or routed explicitly?
9. **Exact arithmetic?** Are VND longs using `Math.addExact`, currency/version checks, overflow, and scale verified?
10. **Correct event time?** Is the minute derived from `occurredAt`/`Instant`, not processing time or default timezone?
11. **Separate dedup?** Is business event identity/revision handled before aggregation?
12. **Consistent combiners?** Do `Map.merge`, `groupingBy`, and parallel collectors apply the same operation?
13. **No key mutation?** Are all threads and callbacks prevented from modifying fields used in hashing?
14. **Proper comparator?** When using `TreeMap`, is ordering consistent with equality and full grain?
15. **State cardinality?** Have K keys, dedup IDs, window retention, and heap/GC/spill been estimated?
16. **Distributed key encoding?** Are partition hashes, serialization, schemas, and migrations versioned?
17. **Replay/CDC?** Do duplicate deliveries avoid double-counting, and do corrections retract old groups/add to new ones?
18. **Diverse bad-data tests?** Are cross-tenant ID collisions, nulls, whitespace, hash collisions, Unicode, and mutable objects tested?
19. **Per-key reconciliation?** Are count/sum verified per tenant/account/window rather than grand total alone?
20. **Versioned publication?** Are source cut, rule version, and output revision recorded for reproducibility/rollback?

### 16.2. Step-by-Step Verification Flow

~~~mermaid
flowchart TD
    A["Lock grain/source contract"] --> B["List exact key fields"]
    B --> C["Normalization and null policy"]
    C --> D["Immutable record/final class"]
    D --> E["Test equals/hashCode"]
    E --> F["Filter + dedup event/business ID"]
    F --> G["Map.merge / groupingBy + correct combiner"]
    G --> H["Reconcile per GroupKey"]
    H --> I{"Matches oracle?"}
    I -->|No| B
    I -->|Yes| J["Benchmark K/heap/parallelism"]
    J --> K["Pin versions + output/checkpoint contract"]
~~~

When changing canonicalization or fields of GroupKey after state/outputs already exist, never just deploy new code over old checkpoints. You must **version the key schema, migrate or recompute state, reconcile before/after, and publish a new report revision**, with a rollback path if validation fails.

## 17. Practice Exercises and Answers

**Exercise 1 — Group count.** The sample set has 10 deliveries, one FAILED, and one duplicate E01 delivery. How many distinct CAPTURED events and how many groups exist?

**Answer:** **8 distinct CAPTURED** events and **6 groups**.

**Exercise 2 — Total amount.** What is the total valid CAPTURED amount after dedup?

**Answer:** **375000 VND**: T1 has 275000 VND and T2 has 100000 VND.

**Exercise 3 — Same canonical key.** Are `("T1"," a01 ",10:00)` and `("t1","A01",10:00)` equal under the example contract?

**Answer:** Yes. After `strip()+uppercase(Locale.ROOT)` they share identical components; record `equals` is true and `hashCode` must match.

**Exercise 4 — Different tenants.** Are T1/A01/10:00 and T2/A01/10:00 merged?

**Answer:** No. Tenant is a mandatory component of GroupKey.

**Exercise 5 — Different minutes.** Same T1/A01, one event at 10:00:59 and another at 10:01:00. Same group?

**Answer:** No. `minuteStartUtc` values are 10:00 and 10:01 respectively.

**Exercise 6 — Dedup vs. grouping.** E01 and E02 have two event IDs yet share a GroupKey. Are they treated as one payment?

**Answer:** No. Together they contribute **count=2**, total **150000 VND** to T1/A01/10:00; only E01 *replay* is deduplicated.

**Exercise 7 — Collision.** Does `k1.hashCode() == k2.hashCode()` imply `k1.equals(k2)`?

**Answer:** No. Distinct keys can collide in hash; maps must apply full equality.

**Exercise 8 — Missing hashCode.** A class overrides `equals` on account without overriding `hashCode`. Does it obey the key contract?

**Answer:** No. Equal objects can get different hashes, breaking lookups/grouping.

**Exercise 9 — Mutable key.** After `map.put(key,value)`, `key.accountId` is mutated. Can `map.get(key)` reliably return the old value?

**Answer:** No. Hash/equality changed, and the map does not automatically reindex.

**Exercise 10 — Array in record.** Does `record Key(byte[] bytes)` automatically deep-copy and compare byte array contents?

**Answer:** No. Arrays are mutable and default to reference equality; use a wrapper/defensive copy/content equality when needed.

**Exercise 11 — Normalization.** Can all account IDs always be uppercased without checking the contract?

**Answer:** No. A case-sensitive system will wrongly merge distinct identifiers.

**Exercise 12 — Null classifier.** In Java 17, is a `groupingBy` classifier returning `null` safe for grouping missing values?

**Answer:** No. The collector rejects null keys from classifiers; validate, quarantine, or use a contracted sentinel.

**Exercise 13 — BigDecimal.** Do `new BigDecimal("1.0")` and `new BigDecimal("1.00")` satisfy `equals` true?

**Answer:** No; `equals` checks scale, even though `compareTo` returns 0.

**Exercise 14 — TreeMap.** A comparator omits tenant/minute while record equals uses all three fields. What is the risk?

**Answer:** TreeMap can treat two distinct business keys as one because comparator returns 0; comparators must match the grain.

**Exercise 15 — Parallelism.** Does `groupingByConcurrent` automatically distribute across multiple machines or run faster in all cases?

**Answer:** No. It runs inside one JVM, and speed depends on skew, contention, downstream collectors, and source size.

**Exercise 16 — Hot key.** 80% of events belong to one account. Does hashing by account guarantee balanced load across 100 workers?

**Answer:** No. One owner can be overloaded; consider local combine/two-tier merge with proper dedup and final GroupKey.

**Exercise 17 — CDC.** P1 moves from A01/100000 to A02/80000 in a new revision. Can you simply add 80000 to A02?

**Answer:** Not if the revision replaces prior data. You must retract the contribution from A01, add to A02, and handle ordering/replay.

**Exercise 18 — Wrong groups, right grand total.** T1/A01 is over by 10000 and T1/A02 is short by 10000, leaving grand total 375000. Acceptable?

**Answer:** No. You must compare count/sum for every GroupKey.

**Exercise 19 — String interning.** Why can tests with literals make `==` “seem to work”?

**Answer:** Some String literals are interned to the same object. Test with `new String(...)`/external input data and always use `equals`.

**Exercise 20 — Schema change.** After changing Unicode normalization, can v1 and v2 checkpoint state be treated as equivalent immediately?

**Answer:** No. You must assess/migrate/recompute state by version, reconcile, and publish a new result.

## 18. Summary: Correct Group Keys Are a Condition for Correct Results

Four layers must be protected:

1. **Business meaning:** GroupKey contains the exact namespace, entity, time window, and grain dimensions.
2. **Java Collections:** consistent `equals/hashCode`, immutable keys, and proper canonicalization; hash collisions never automatically equate keys.
3. **Algorithms:** separate event filtering/dedup, followed by `Map.merge` or `groupingBy` with exact accumulators, without mutating keys in active maps.
4. **Operations:** batch/streaming/distributed execution requires versioned keys/partitioners, source cuts, state, checkpoints, corrections, backpressure, and reconciliation.

**Conclusion:** `equals` and `hashCode` are not merely two methods “to make HashMap work.” They help define **when two records are treated as belonging to the same group**. Omitting tenant, forgetting minute truncation, normalizing wrongly, putting eventId in GroupKey, or mutating a key after `put` can corrupt reports **without throwing any exception**. The safe workflow is **lock the grain → normalize per contract → build immutable GroupKey → verify equals/hashCode → group → reconcile per GroupKey** before optimizing for parallelism or distribution.
