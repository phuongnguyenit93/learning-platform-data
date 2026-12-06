# Reproducible Sampling with a Deterministic Seed

> **Chapter:** Filtering and Routing  
> **Module:** DATA_PROCESSING  
> **Focus:** Selecting a subset of data via reproducible rules, understanding exactly what a seed guarantees, and preventing ingestion order, worker count, duplicate records, or contract changes from skewing the sample.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **sampling**, **seeds**, **pseudorandom number generators (PRNGs)**, and the difference between **reproducible** and **truly random**.
2. Distinguish **fixed-size sampling**, **probabilistic Bernoulli sampling**, **stable hash-based sampling**, and **stratified sampling**.
3. Explain why the same seed can still yield different samples when data order, filter conditions, keys, partitioning, algorithms, or generator call counts change.
4. Implement Java 17 examples using **Collections, the Stream API, `Random`, and `MessageDigest`**; verify deduplication and reproducibility invariants.
5. Design verifiable sampling contracts for batch, streaming, and distributed processing, covering state, time windows, errors, backpressure, resources, and result correctness.

## 1. Why Do Pipelines Need Sampling?

A system with millions of daily sales records may need a subset of data to:

- Test filtering, normalization, transformation, or join logic on a small, re-runnable dataset.
- Audit data quality via a methodical inspection sample.
- Analyze preliminary trends when processing budget is limited.
- Assign subjects stably into analysis/experimentation cohorts by a key.
- Capture traces, logs, or debug payloads at a set rate to control cost.

However, **sampling does not automatically make results representative of the entire dataset**. A 10% sample only supports statistical inferences matching how the sample was drawn; you cannot sum 10% of transactions and call that total system revenue.

Specifically, in **DATA_PROCESSING**, sampling is **an intentional routing/filtering decision** among **normalization, filtering, transformation, grouping, join, and aggregation** stages. It must never silently replace required data for financial reconciliation, inventory updates, or pipelines requiring complete event processing.

### 1.1. What Does "Reproducible" Mean?

A sampling result is **reproducible** when the exact same set of elements can be reconstructed under the same published input conditions:

\[
\operatorname{Sample}(D, C, A, s)=S
\]

Where:

- \(D\): dataset with fixed **version and contents**;
- \(C\): preprocessing contract, filter rules, keys, and sampling scope;
- \(A\): sampling algorithm, including traversal order and result merging;
- \(s\): fixed seed;
- \(S\): resulting sample.

Accurately put: **a seed is one component of a reproducibility contract, not the entire contract**.

## 2. How Does a Seed Work?

Most data-processing libraries use **pseudorandom** number generators: from an initial state, they generate a seemingly random sequence that follows a deterministic algorithm.

~~~mermaid
flowchart LR
    A["Seed = 20261129"] --> B["Deterministic PRNG"]
    B --> C["Draw 1: r1"]
    C --> D["Draw 2: r2"]
    D --> E["Draw 3: r3"]
    F["Data in fixed order"] --> G["Apply sequence to records"]
    C --> G
    D --> G
    E --> G
    G --> H["Reproducible sample"]
~~~

Example:

~~~java
long seed = 20261129L;
Random first = new Random(seed);
Random second = new Random(seed);

boolean sameFirstDraw =
    first.nextInt(1000) == second.nextInt(1000); // true
~~~

Two fresh `Random` instances with the same seed and the same **sequence of method calls** produce the exact same sequence of values under `java.util.Random`'s algorithm.

However, if a program calls `nextInt()` one extra time for an invalid record, every subsequent draw may hit a **different element in the sequence**. Likewise, pairing the same number sequence with records in a **different order** can select a different set of records.

**Never instantiate an unseeded `new Random()` when reproducibility is required.** And never instantiate `new Random(seed)` inside a per-record predicate: doing so gives every record the exact same first draw, producing broken sampling behavior.

### 2.1. A Seed Does Not Replace Selection Criteria

| Decision | Example | Does the Seed Decide This? |
| --- | --- | --- |
| **Selection unit** | A row, a unique event, a customer, or an order | **No** |
| **Eligible population** | Only valid and paid transactions | **No** |
| **Count/rate** | Exactly 100 records or expected 10% | **No** |
| **Algorithm** | Shuffle, Bernoulli, key hashing, reservoir | **No** |
| **Data order** | Sort by `eventId` before shuffling | **No** |
| **Draw outcomes** | Pseudorandom number sequence used to select items | **Directly affected** |

## 3. Three Common Sampling Approaches

### 3.1. Fixed-Size Sampling Without Replacement

Given \(N\) eligible items, select exactly \(k\) distinct items:

\[
0 \le k \le N,\qquad |S|=k
\]

For an ordered list, you can shuffle a **copy** with a seeded generator and take the first \(k\) items:

~~~java
static <T> List<T> sampleFixedSize(
        List<T> input, int k, long seed) {
    if (k < 0 || k > input.size()) {
        throw new IllegalArgumentException("INVALID_SAMPLE_SIZE");
    }
    List<T> copy = new ArrayList<>(input);
    Collections.shuffle(copy, new Random(seed));
    return List.copyOf(copy.subList(0, k));
}
~~~

With the **same list order, seed, algorithm, and compatible runtime version**, this code produces the same sample.

However:

~~~text
Run 1: data [A, B, C, D, E] → maps post-shuffle positions
Run 2: data [E, D, C, B, A] → same seed, yet elements sit at different positions
~~~

**The same seed does not guarantee the same IDs are selected** if input order differs. One fix for batch is to **deduplicate by key, normalize, and sort stably by key before shuffling**.

Example:

~~~java
List<Sale> canonical = new ArrayList<>(eligible);
canonical.sort(Comparator.comparing(Sale::eventId));
Collections.shuffle(canonical, new Random(seed));
List<Sale> sample = canonical.subList(0, k);
~~~

This is an illustrative snippet; `Sale` must have a uniquely defined and contract-normalized `eventId`. Adding new records or changing the eligible set can still change the **fixed-\(k\) sample**, even when the seed stays unchanged.

### 3.2. Bernoulli Sampling: Independent Selection Probability

Given probability \(p\) in \([0,1]\), each element is selected when a draw falls below \(p\):

~~~java
Random rng = new Random(seed);
List<Sale> sampled = eligible.stream()
    .filter(sale -> rng.nextDouble() < 0.25)
    .toList();
~~~

This snippet illustrates **sequential execution over a stably ordered list**. Avoid using a shared mutable generator like this in a **parallel stream**: call order and which random number pairs with which element vary with thread scheduling.

With \(N\) eligible items each drawn independently with probability \(p\):

\[
E[|S|]=Np
\]

Sample size is **not guaranteed to equal \(Np\)**. For example, 5 transactions at \(p=0.25\) have an **expected count of 1.25 transactions**, which does not mean every run picks one or two transactions.

Under ideal independent Bernoulli trials, the probability of selecting zero items is:

\[
P(|S|=0)=(1-p)^N
\]

At \(N=5,p=0.25\), this is \(0.75^5 \approx 23.73\%\). That is why proportional sampling should not be used when the business **strictly requires exact \(k\) records**.

### 3.3. Stable Hash-Key Sampling

Another approach turns **seed + stable record key** into a deterministic hash value:

\[
h(e)=H(\operatorname{encode}(s,e.key))
\]

Then select if the hash falls in a range of proportion \(p\). Using unsigned 64-bit values and \(p=25\%\):

\[
\text{select}(e) \iff
\operatorname{unsigned64}(h(e)) < 2^{62}
\]

With a well-distributed stable hash algorithm and fixed input encoding:

- The decision for **one key** does not depend on the arrival order of other keys.
- Same key, same seed, same encoding always yields the **same decision**.
- Repartitioning or adding workers does not change per-key selection decisions.
- At 25% probability, the selected count is **not guaranteed to equal 25%** on a small dataset.

**SHA-256 here produces stable scores**, not data security or user anonymization. If participants can choose keys to game selection, consider keyed hashes like HMAC with proper key management.

~~~mermaid
flowchart TD
    A["Validated + deduped event"] --> B["Stable business key"]
    B --> C["Encode (seed, key length, key bytes)"]
    C --> D["SHA-256"]
    D --> E["Take first 64 bits as unsigned"]
    E --> F{"Score below threshold?"}
    F -->|Yes| G["SAMPLED"]
    F -->|No| H["NOT_SAMPLED"]
~~~

### 3.4. Need Exactly \(k\) Records Yet Still Order-Independent?

Assign a stable hash score to each key, then pick the **\(k\) keys with lowest scores**, using the key as a tie-breaker:

~~~text
score = hash64(seed, canonicalKey)
order = (unsignedScore ascending, canonicalKey ascending)
take first k elements in order
~~~

Now the same **eligible dataset**, seed, algorithm, and keys produce the exact same **top-k** regardless of input order. Still, if **a new record arrives with a lower score than a currently selected item**, sample membership can change.

For large or distributed datasets, maintain a **bounded top-k heap** instead of sorting the entire set. Merging local top-k sets is valid only when partitions apply the **exact same scoring and tie-breaking rules** and duplicate keys have already been handled per contract.

## 4. Business Decisions to Lock Down Before Sampling

### 4.1. Sample of What: Rows, Events, Orders, or Customers?

Suppose each customer has multiple orders, and each order has multiple line items:

| Sampling Unit | Example Key | Consequence |
| --- | --- | --- |
| **Delivery (record/attempt)** | `sourcePosition` | An event retried many times gets higher chance of appearing |
| **Unique event** | `eventId` or `(source,eventId)` | Appropriate when every event needs equal chance |
| **Order** | `orderId` | All line items in an order share the same selection decision |
| **Customer** | `customerId` | Events from the same customer fall in the same sample group |
| **Window/group** | `(windowId, groupKey)` | Used when sampling by period or stratum |

**Do not sample by delivery count when the target is unique events**, because an event retried 10 times gets different weight from an event delivered once. For customer experiments, sampling independently by `eventId` can split one customer across multiple test groups; sample by a verified customer key instead.

### 4.2. Does Sampling Happen Before or After Validation/Filtering?

For a revenue pipeline, a sensible sequence is:

~~~mermaid
flowchart LR
    A["Input"] --> B["Decode + normalize"]
    B --> C{"Validate?"}
    C -->|Invalid| X["Quarantine + reason"]
    C -->|Valid| D["Dedup by eventId"]
    D --> E["Business filter"]
    E -->|Out of scope| F["OUT_OF_SCOPE"]
    E -->|In scope| G["Sample by key/seed"]
    G --> H["SAMPLED: auxiliary analysis"]
    G --> I["NOT_SAMPLED: count separately"]
~~~

**Important:** Stages computing official revenue requiring complete data must never **silently replace their input with the `SAMPLED` branch**. You can fork a sampled side branch for debugging or exploration while the main business path processes all valid events.

Switching from *business filter → sample* to *sample → business filter* can shrink the final sample and alter its distribution, especially when eligibility rates differ across groups. The contract must specify the **eligible population** and stage placement.

### 4.3. Seeds Do Not Fix Sampling Bias

A consistent sample can still be biased if the source already misses data, covers only certain channels, or has uneven key distribution. Clarify:

- Is the goal **reproducible testing**, **representative statistics**, **operational observability**, or **stable cohort assignment**?
- Do key subgroups (WEB/STORE channels, regions, transaction types) need **separate sampling rates**?
- Is there a mandatory minimum sample size per group?
- How will population metrics be estimated from the sample and with what weights?

When using **stratified sampling**, you can split by `channel` and take a separate count or rate per stratum. For reproducibility, pin **stratum order, per-stratum seeds or derived seeds, stratum definitions, and merge rules**.

## 5. Java 17: Three Reproducible Sampling Strategies

This program demonstrates a batch of sales transactions. We **normalize, contract-validate, deduplicate, and business-filter** first, then run three sampling methods:

1. **`seededFixedK`**: sort by `eventId`, shuffle with `Random(seed)`, pick exactly 2.
2. **`hashQuarter`**: sample each key with a hash threshold corresponding to 25%.
3. **`hashTopK`**: pick the 2 keys with lowest hash scores, independent of traversal order.

### 5.1. Dataset

| Record | Event ID | Channel | Amount (VND) | Preprocessing Outcome |
| ---: | --- | --- | ---: | --- |
| 1 | E-01 | WEB | 120,000 | Valid; eligible |
| 2 | E-02 | STORE | 240,000 | Valid; eligible |
| 3 | E-03 | WEB | 50,000 | Valid; out of scope |
| 4 | E-04 | STORE | 65,000 | Valid; out of scope |
| 5 | E-05 | WEB | 99,000 | Valid; out of scope |
| 6 | E-06 | STORE | 150,000 | Valid; eligible |
| 7 | E-07 | WEB | 130,000 | Valid; eligible |
| 8 | E-08 | STORE | 200,000 | Valid; eligible |
| 9 | E-02 | STORE | 240,000 | Duplicate of record 2 |
| 10 | E-09 | WEB | -1 | Invalid: negative amount |
| 11 | E-06 | STORE | 175,000 | Invalid: ID conflict |
| 12 | E-10 | STORE | 80,000 | Valid; out of scope |

**Example rules:** `eventId` is unique across the two-channel dataset; `amountVnd > 0`, `channel` in `{WEB, STORE}`; sample only valid, unique events with `amountVnd >= 100_000`. Sampling uses **event ID** as the unit. Not applied to official revenue requiring complete data.

Reconciliation:

\[
12 = 9_{\text{uniqueValid}} + 1_{\text{duplicate}} + 2_{\text{invalid}}
\]

Among the 9 unique valid events:

\[
9 = 5_{\text{eligible}} + 4_{\text{outOfScope}}
\]

### 5.2. Complete Java 17 Code

Save as **DeterministicSamplingDemo.java**:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.*;
import java.util.stream.Collectors;

public class DeterministicSamplingDemo {
    record Sale(String eventId, String channel, long amountVnd) {}

    static Sale normalize(Sale raw) {
        if (raw == null) return null;
        return new Sale(
            raw.eventId() == null ? null : raw.eventId().trim(),
            raw.channel() == null ? null :
                raw.channel().trim().toUpperCase(Locale.ROOT),
            raw.amountVnd()
        );
    }

    static boolean valid(Sale e) {
        return e != null
            && e.eventId() != null && !e.eventId().isBlank()
            && e.channel() != null
            && Set.of("WEB", "STORE").contains(e.channel())
            && e.amountVnd() > 0;
    }

    // Fixed k items, input-order-independent via sorting first.
    static List<Sale> seededFixedK(
            List<Sale> input, int k, long seed) {
        if (k < 0 || k > input.size()) {
            throw new IllegalArgumentException("INVALID_K");
        }
        List<Sale> copy = new ArrayList<>(input);
        copy.sort(Comparator.comparing(Sale::eventId));
        Collections.shuffle(copy, new Random(seed));
        return List.copyOf(copy.subList(0, k));
    }

    // Encode seed + key length + key bytes in big-endian and UTF-8.
    // SHA-256: take first 64 bits, compare as unsigned.
    static long stableScore(String key, long seed) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(
                ByteBuffer.allocate(Long.BYTES).putLong(seed).array()
            );
            byte[] keyBytes = key.getBytes(StandardCharsets.UTF_8);
            digest.update(
                ByteBuffer.allocate(Integer.BYTES)
                    .putInt(keyBytes.length).array()
            );
            digest.update(keyBytes);
            return ByteBuffer.wrap(digest.digest()).getLong();
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    // 25% of unsigned 64-bit space: score < 2^62.
    static boolean hashQuarter(Sale e, long seed) {
        return Long.compareUnsigned(
            stableScore(e.eventId(), seed), 1L << 62) < 0;
    }

    // Select exact k by hash score and tie-break by eventId.
    static List<Sale> hashTopK(
            List<Sale> input, int k, long seed) {
        if (k < 0 || k > input.size()) {
            throw new IllegalArgumentException("INVALID_K");
        }
        Comparator<Sale> byScore = (a, b) -> {
            int cmp = Long.compareUnsigned(
                stableScore(a.eventId(), seed),
                stableScore(b.eventId(), seed)
            );
            return cmp != 0 ? cmp :
                a.eventId().compareTo(b.eventId());
        };
        return input.stream().sorted(byScore).limit(k).toList();
    }

    static Set<String> ids(Collection<Sale> sales) {
        return sales.stream()
            .map(Sale::eventId)
            .collect(Collectors.toCollection(TreeSet::new));
    }

    public static void main(String[] args) {
        long seed = 20261129L;
        List<Sale> input = List.of(
            new Sale("E-01", "WEB",   120_000),
            new Sale("E-02", "STORE", 240_000),
            new Sale("E-03", "WEB",    50_000),
            new Sale("E-04", "STORE",  65_000),
            new Sale("E-05", "WEB",    99_000),
            new Sale("E-06", "STORE", 150_000),
            new Sale("E-07", "WEB",   130_000),
            new Sale("E-08", "STORE", 200_000),
            new Sale("E-02", "STORE", 240_000), // replay
            new Sale("E-09", "WEB",        -1), // invalid
            new Sale("E-06", "STORE", 175_000), // conflict
            new Sale("E-10", "STORE",  80_000)
        );

        Map<String, Sale> uniqueById = new LinkedHashMap<>();
        int duplicate = 0;
        int invalid = 0;

        // Normalize -> validate -> dedup by meaningful key.
        for (Sale raw : input) {
            Sale event = normalize(raw);
            if (!valid(event)) {
                invalid++;
                continue; // Production: quarantine with reason.
            }
            Sale first = uniqueById.putIfAbsent(
                event.eventId(), event
            );
            if (first != null) {
                if (first.equals(event)) {
                    duplicate++;
                } else {
                    invalid++; // EVENT_ID_CONFLICT.
                }
            }
        }

        List<Sale> eligible = uniqueById.values().stream()
            .filter(e -> e.amountVnd() >= 100_000)
            .toList();
        int outOfScope = uniqueById.size() - eligible.size();

        if (input.size() != uniqueById.size() + duplicate + invalid
            || uniqueById.size() != eligible.size() + outOfScope
            || uniqueById.size() != 9 || duplicate != 1
            || invalid != 2 || eligible.size() != 5
            || outOfScope != 4) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        List<Sale> reversed = new ArrayList<>(eligible);
        Collections.reverse(reversed);

        List<Sale> fixed = seededFixedK(eligible, 2, seed);
        List<Sale> fixedAgain = seededFixedK(eligible, 2, seed);
        List<Sale> fixedReordered = seededFixedK(reversed, 2, seed);

        Set<String> quarterIds = ids(eligible.stream()
            .filter(e -> hashQuarter(e, seed)).toList());
        Set<String> quarterReordered = ids(reversed.stream()
            .filter(e -> hashQuarter(e, seed)).toList());

        List<Sale> top = hashTopK(eligible, 2, seed);
        List<Sale> topReordered = hashTopK(reversed, 2, seed);

        if (fixed.size() != 2
            || !fixed.equals(fixedAgain)
            || !fixed.equals(fixedReordered)
            || !quarterIds.equals(quarterReordered)
            || top.size() != 2
            || !top.equals(topReordered)) {
            throw new IllegalStateException("SAMPLING_NOT_REPRODUCIBLE");
        }

        System.out.printf(
            "input=%d unique=%d duplicate=%d invalid=%d%n",
            input.size(), uniqueById.size(), duplicate, invalid);
        System.out.printf(
            "eligible=%d outOfScope=%d%n",
            eligible.size(), outOfScope);
        System.out.println("seededFixedK=" + ids(fixed));
        System.out.println("hash25Ids=" + quarterIds);
        System.out.println("hashTopK=" + ids(top));
        System.out.println("repeatAndReorderChecks=PASS");
    }
}
~~~

Run in Java 17 or later:

~~~bash
javac DeterministicSamplingDemo.java
java DeterministicSamplingDemo
~~~

Fixed reconciliation and verification output lines for the dataset:

~~~text
input=12 unique=9 duplicate=1 invalid=2
eligible=5 outOfScope=4
...
repeatAndReorderChecks=PASS
~~~

The three lines in the middle print **the actually selected IDs**. Given the same seed, dataset, Java code, compatible JDK/algorithm, and rules described, those lists are reproducible. The program **does not claim `hash25Ids` always contains exactly 1 or 2 records**; 25% is a selection threshold, not a guaranteed count.

### 5.3. Important Verifications

| Check | Why Needed |
| --- | --- |
| Same seed, data, and canonical order | `seededFixedK` must yield the exact same list |
| Reversed data order while still sorting by ID before shuffle | Fixed-\(k\) sample must stay identical |
| Reversed order before `hashQuarter` | Same **ID set**, even if traversal order differs |
| Reversed order before `hashTopK` | Exact same list because comparator determines total order |
| Re-sending E-02 intact | Unique event count does not change |
| Same E-06 with different amount | Marked conflict, not treated as a fresh draw |
| Negative amount E-09 | Out-of-contract record, excluded from eligible set |
| Changing seed | Sample **may** change, not guaranteed every element differs |

In `stableScore`, the seed is written as 8 big-endian bytes, followed by 4 bytes for key length and the UTF-8 bytes of `eventId`. Explicit encoding matters: if another language concatenates strings differently, even with the same seed and SHA-256 it could receive different scores.

**Example limitations:** code only counts errors without implementing real quarantine storage. `eventId` is assumed unique across both sources and non-null after validation; `hashTopK()` sorts all elements in memory and **is not optimal for very large datasets**. Illustrative outputs are not performance benchmarks.

## 6. Why the Same Seed Can Still Yield Different Results

| Changing Factor | Impact | Fix |
| --- | --- | --- |
| **Input order** | Same PRNG sequence pairs with different records | Sort by stable key or use hash-by-key |
| **Input record count** | Shuffle and top-k face different candidate sets | Pin dataset snapshot/version |
| **Business filters** | Eligible set and RNG call sequence change | Version rules, specify sampling position explicitly |
| **Normalization rules** | One ID may change or merge with another ID | Version canonicalization |
| **Sampling key** | By `eventId` differs from by `orderId` | Publish selection unit and namespace |
| **PRNG/hash algorithm** | Draw sequence or hash scores change | Record algorithm name, encoding, comparison method |
| **Parallel stream/thread scheduling** | Shared RNG call order can be non-deterministic | Never share stateful RNG across workers |
| **Partition/worker count** | Arrival order and local RNG differ | Hash per-key, or stable partitioning + derived seeds |
| **Duplicates and replays** | Same event evaluated multiple times | Dedup before sampling per contract |
| **Post-sampling data edits** | Cohorts and top-k samples can shift | Snapshots/versions or re-evaluation rules |
| **Timestamps and windows** | A record moves to a different period | Pin event-time/window/watermark |
| **Score tie-breaking** | Two elements with equal hash lack deterministic order | Tie-break with a stable key |

### 6.1. Why Not Put a Shared `Random` Inside `parallelStream()`?

A stateful generator called concurrently makes **which record receives which random value** depend on thread scheduling. Even if the generator is thread-safe, that **does not mean a stable mapping from each ID to an outcome**.

A better approach when needing independent per-record decisions is:

~~~java
List<Sale> sample = eligible.parallelStream()
    .filter(sale -> hashQuarter(sale, seed))
    .toList();
~~~

Here the decision for an item depends solely on **seed and `eventId`**, never on which worker processed it first. With ordered sources like `List`, `toList()` preserves encounter order per Stream rules; if the source is unordered, compare **ID sets** or sort when deterministic output order is required.

### 6.2. Why Doesn't a Fixed Seed Keep a Sample Invariant as Data Grows?

- **Fixed-k via shuffle:** adding records changes shuffle indices and selected members.
- **Fixed-k via hash top-k:** a new record with a lower hash score than a current sample member can push that member out.
- **Hash-threshold:** selection decisions for **existing keys stay unchanged** as long as seed/key/algorithm stay unchanged; new records may be selected and grow sample size.

Thus, when needing **long-lived stable test cohorts**, hash-threshold on a stable key is usually preferable to picking exact \(k\) records every time new data arrives.

## 7. Stratified Sampling, Weights, and Statistical Meaning

### 7.1. A Reproducible Sample Can Still Be Unrepresentative

Suppose data is 99% WEB transactions and 1% STORE transactions. If you take **exactly 100** random transactions from the whole set, STORE count in the sample could be tiny or 0. A fixed seed only makes that **reproducible**—it does not fix sampling skew.

To guarantee observing both channels, define **strata**:

| Stratum | Source Elements | Target Count (example) | Within-Stratum Selection Probability |
| --- | ---: | ---: | ---: |
| WEB | 9,900 | 90 | 90/9,900 |
| STORE | 100 | 10 | 10/100 |

Here STORE is sampled at a higher probability than WEB. To estimate population averages or totals, **you cannot treat every sampled element as having equal weight**. Use design weights or appropriate estimators confirmed by the analytics owner.

### 7.2. A 10% Sample Does Not Mean Multiplying Revenue by 10 Always Works

In uniform Bernoulli sampling with probability \(p\) over independent events by selection unit, a total estimator can use weight \(1/p\) under suitable statistical assumptions. Yet an **estimate** is not an **exact revenue total** and carries sampling error. If groups have different selection probabilities, use each **group/record's** selection probability.

For financial reporting or audits requiring full reconciliation, the main pipeline must retain complete data; sampling branches should serve only use cases approved by the business.

### 7.3. Sampling for Product Experiments

When an experiment affects **customers**, assign cohorts by a stable customer identifier rather than re-randomizing per transaction. Still, check:

- Can customer IDs change or accounts merge?
- Can one person hold multiple IDs?
- Do dependencies across groups violate independence assumptions?
- Must the seed be protected or HMAC used to keep participants from guessing or gaming cohort assignment?

These are experimental-design and privacy questions; **`Random(seed)` alone cannot solve them**.

## 8. Batch, Streaming, and Distributed Processing

### 8.1. Bounded Batch

For a fixed-scope batch:

1. Confirm schema, canonicalization, and validity rules.
2. Dedup by selection unit (may require cross-batch reconciliation).
3. Pin `datasetVersion`, time bounds, and `ruleVersion`.
4. Choose fixed-k, Bernoulli, or hash-top-k strategy.
5. Persist sample manifest and selected key list if strong auditability is required.
6. Reconcile source, valid, out-of-scope, duplicate, quarantined, and sampled counts.

When needing only a few thousand records out of billions of events, **sorting the entire dataset in RAM** does not fit. You can use reservoir sampling (roughly \(O(k)\) memory) over a deterministically ordered stream, or a heap keeping the \(k\) lowest hash scores (roughly \(O(k)\) memory, \(O(N\log k)\) time).

**Seeded reservoir sampling** is also not automatically order-independent: the decision sequence aligns with read position. Exact reproducibility requires pinning both stream order and draws.

### 8.2. Continuous Streaming

In streaming:

- **Keyed hash-threshold** can decide immediately per event without waiting for the entire source to finish.
- **All-time top-k across all events so far** requires holding state and can continuously change members; define result versioning rules.
- **Windowed top-k** must specify `eventTime`, windows, watermarks, allowed lateness, and how published results are updated.
- **Cross-time dedup** needs suitable state/TTL: retries after retention expires can appear as new events without other idempotency controls.
- **Backpressure** is still needed when sample analytics, quarantine, or sinks slow down; sampling only 25% does not guarantee bottlenecks disappear.
- Sample data freshness needs monitoring and reporting when the source emits nothing; do not mistake "no new samples" for the entire system having stopped.

A hash-threshold filter can make **key-invariant** decisions, yet windowed aggregates can still change due to late events or data corrections. Distinguish the **sampling decision** from **calculations over the sample**.

### 8.3. Distributed Processing

When multiple workers sample concurrently:

| Issue | Rule to Maintain |
| --- | --- |
| **Keys** | Identical records must be canonicalized identically on every worker |
| **Seeds** | Must use consistent seed/namespace or well-defined derived seeds |
| **Algorithm** | Every worker uses the same hash, byte order, and unsigned comparison |
| **Partitioning** | Never take 10 records per partition and claim it is a 10-record system-wide random sample |
| **Top-k** | Merge hash scores with a unified comparator; handle duplicate keys |
| **Dedup** | Same event appearing on two partitions is still one selection unit |
| **Watermark** | Windowed results need rules for slow partitions or late data |
| **Recovery** | Retries/checkpoints/idempotent sinks so samples or metrics are not duplicated |
| **Observability** | Count `eligible`, `sampled`, `invalid` over the same scope and point in time |

If every worker uses **the exact same PRNG seed** and starts from draw 1, workers can generate **correlated** decision sequences. That does not "increase reproducibility"; it introduces bias. Prefer **stable hash-key** decisions, or explicitly specify how independent PRNG substreams are split per partition when truly needed.

## 9. What Must a Sample Reproducibility Contract Record?

A trustworthy sample needs a **manifest** for reconstruction and reconciliation rather than just recording a single seed integer:

| Contract Field | Example Value | Why Needed |
| --- | --- | --- |
| `sampleId` | `audit-sample-2026-11-01` | Distinguish sampling runs |
| `datasetVersion` | `sales-snapshot-v3` | Ensure identical source data |
| `contractVersion` | `SALE_V1` | Know field semantics, units, and keys |
| `ruleVersion` | `paid-sales-100k-v2` | Know eligible scope |
| `sampleUnit` | `eventId` | Define what one item is |
| `keyNamespace` | `global-sale-event` | Avoid key collisions across sources |
| `canonicalization` | `trim eventId, case-sensitive` | Keep key construction stable |
| `algorithm` | `SHA-256 first64 unsigned threshold` | Reproduce selection scores |
| `seed` | `20261129` | Deterministic parameter |
| `threshold` or `k` | `2^62` or `k=2` | Define sample scale |
| `orderRule` | `sort eventId before shuffle` | Needed for order-dependent PRNG algorithms |
| `timeScope` | `[2026-11-01,2026-11-02) UTC` | Avoid mixing data periods |
| `dedupPolicy` | `same eventId+payload => one event` | Prevent replays from changing sample |
| `qualityPolicy` | `invalid/quarantine excluded, separately counted` | Sample reflects valid population only |
| `runVersion` | Java/JDK, implementation code version | Support cross-environment verification |
| `resultChecksum` | Hash of sorted sampled key list | Detect unexpected result drift |

Example manifest in YAML (illustrative, not a required file to generate for the lesson):

~~~yaml
sampleId: example-paid-sales-v1
datasetVersion: sales-2026-11-01-snapshot-v3
unit: eventId
seed: 20261129
selection:
  stage: after-validation-dedup-and-business-filter
  algorithm: sha256-first64-unsigned
  byteEncoding: utf8
  seedEncoding: signed-int64-big-endian
  keyEncoding: uint32-length-big-endian-then-utf8
  inclusion: "score < 2^62"
  expectedRate: 0.25
dataContract: SALE_V1
dedup: eventId-and-normalized-payload
invalidHandling: quarantine-and-count
status: proposed-example
~~~

The manifest should be **confirmed and persisted alongside results**, never silently mutated during re-runs or backfills. When dataset or rule versions change, a new sample can be right under the new contract even if it differs from the old sample; that is not necessarily a reproducibility bug.

## 10. Testing and Monitoring Reproducibility

### 10.1. Test Suite to Have

| Scenario | Invariant / Expected Outcome |
| --- | --- |
| Run twice with same seed and snapshot | Identical sample and checksum |
| Shuffle source order then sort by key before shuffle | Identical fixed-k sample |
| Shuffle source order with hash-by-key | Identical per-ID decision |
| Re-send one event multiple times | Does not change unique events or selection decision |
| Same ID with conflicting payload | Quarantine; do not arbitrarily keep later arrival |
| Invalid record | Does not enter eligible set, yet has reason and count |
| Intentional seed change | New `sampleId`/manifest; sample may differ |
| Change k or threshold | Sample shifts per rule and is logged |
| Add new records | Hash-threshold keeps decisions of old IDs unchanged |
| Change partition count | Hash-by-key keeps per-key decisions unchanged |
| Equal hash scores | Uses key as tie-breaker for top-k |
| Late data entering published window | Follows upsert/final/late policy |
| Sink failure after possible writes | Idempotent retries; no duplicate samples or metrics |
| Empty eligible set | Valid empty result; fixed-k allows only k=0 |

### 10.2. Reconciling Exact Sampling Semantics

Section 5's dataset has:

\[
12 = 9_{\mathrm{uniqueValid}} + 1_{\mathrm{duplicate}} + 2_{\mathrm{invalid}}
\]

For the 9 unique valid records:

\[
9 = 5_{\mathrm{eligible}} + 4_{\mathrm{outOfScope}}
\]

With fixed-size sample \(k=2\) over 5 eligible records:

\[
5 = 2_{\mathrm{sampled}} + 3_{\mathrm{notSampled}}
\]

With 25% hash-threshold, you must **count actually selected records**, never hardcode `sampled=1.25` or round and treat it as observed fact.

### 10.3. Useful Metrics

| Metric | Meaning |
| --- | --- |
| `input_count`, `unique_valid_count` | Source set and count of unique valid events |
| `duplicate_count`, `invalid_count` | Replays and data quality |
| `eligible_count`, `out_of_scope_count` | Which population the sample represents |
| `sampled_count`, `not_sampled_count` | Actual counts of the sampling branch |
| `sample_rate_observed` | Observed ratio on eligible set, subject to variance |
| `sample_count_by_channel` | Detect severely undersampled groups |
| `sample_checksum`, `sample_manifest_version` | Verify reproducibility |
| `sampling_latency_p95`, `consumer_lag` | Impact on data freshness |
| `cpu`, `heap`, `state_size`, `backpressure_events` | Operational cost of sampling |

**Do not treat an observed rate of 23% instead of 25% as an error in every batch**. With hash-threshold or Bernoulli, actual rates fluctuate; assessing deviation requires considering sample size, statistical assumptions, and acceptance bounds.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Same seed always gives the same sample." | Must also preserve dataset, algorithm, order, keys, and RNG call count. |
| "`new Random(seed)` per record gives independence." | Repeats the exact same first draw; bind decisions to keys or manage RNG streams properly. |
| "`parallelStream()` + shared Random is reproducible by ID." | Scheduling alters which ID gets which draw. |
| "25% means 25 records in every 100 records." | Bernoulli/hash-threshold yields variable sample sizes. |
| "Fixed-k via shuffle is order-independent." | Must fix encounter order or use hash top-k. |
| "Changing worker count does not affect order-based PRNG samples." | Partitions and scheduling can alter decisions. |
| "A retried event is a fresh sampling unit." | Must decide per attempt vs. per event, usually requiring per-event dedup. |
| "A reproducible sample is definitely representative of all data." | Must evaluate sampling frame, distribution, weights, and error. |
| "Since we sample, we can drop 75% of transactions from accounting pipelines." | Drop only if business permits; exact reporting needs complete data. |
| "SHA-256 with a seed is security/anonymization." | It is a deterministic hash; does not protect data or stop gaming if seed is public. |
| "Hash top-k keeps fixed members when new events arrive." | Lower scores can displace older items from top-k. |
| "Java Stream API is a distributed streaming engine." | It lacks built-in watermarks, checkpoints, state, or backpressure. |

## 12. Self-Check

### Questions

1. Why can two runs using `new Random(42)` select **two different sets of IDs** if list order differs?
2. A batch has 5 eligible events and requires **exactly 2** records. Should you pick fixed-k, Bernoulli 40%, or hash-threshold 40%? Why?
3. If using 25% hash-threshold on 20 events, can you assert exactly 5 will be selected?
4. The same event is replayed 10 times. If sampling by delivery, how can the result skew compared to sampling by unique event?
5. When worker count grows from 2 to 8 and message order shifts, which method keeps the selection decision stable for a given `eventId`?
6. Distinguish **hash-threshold** and **hash top-k** when a new event is added to the source set.
7. Why might a 10% transaction sample fail to include enough transactions from a rare channel?
8. If each channel is sampled at a different rate, can you compute the system-wide mean by taking a simple average across all sampled records?
9. A pipeline samples before validation and then reports "0% invalid data". Is that conclusion trustworthy for the **whole source**?
10. Beyond the seed number, what minimal information must be persisted to reproduce a sample?
11. Given 12 source records consisting of 9 unique valid, 1 duplicate, 2 invalid; among the 9 valid, 5 are eligible. If fixed-k picks 2, what are the corresponding reconciliation equations?
12. Why can SHA-256 of `seed + eventId` not be called "secure encryption" for publishing customer IDs?

### Suggested Answers

1. The same number sequence pairs with **different positions**; positions map to different IDs when the list is reordered.
2. **Fixed-k** or hash top-k, because only those two guarantee exactly 2 elements; Bernoulli/hash-threshold only guarantee probabilistic rates.
3. **No.** Sample size is random according to a distribution; 5 is only the expected value at 25% probability.
4. An event retried many times gets multiple chances to be selected and can be counted as multiple units; define event keys and deduplicate.
5. **Hash-by-key** with consistent seed, algorithm, encoding, and canonical ID; do not use message-order-dependent RNG state.
6. Hash-threshold preserves old ID decisions and only adds decisions for new IDs; hash top-k can **replace sample members** when a new ID's score is low enough.
7. Rare groups have very few source items, so a small sample may miss them; use stratification when observing that group is mandatory.
8. **Not by default.** Compute using per-stratum selection probabilities/weights and the target estimator.
9. **No.** Data was already sampled before checking, so absence of errors in the sample cannot support claims about whole-source quality.
10. Need **dataset snapshot/version, rule and contract versions, sampling unit/key, normalization, algorithm, order or encoding, threshold/k, time scope**, and runtime info if implementation-dependent.
11. `12 = 9 + 1 + 2`; `9 = 5 + 4`; for the eligible set alone `5 = 2 sampled + 3 notSampled`.
12. A deterministic hash does not automatically anonymize guessable IDs, is not keyed encryption, and is vulnerable to brute-force/guessing; dedicated privacy reviews and security mechanisms are needed.

## Key Takeaways

- **A seed lets a PRNG repeat its draw sequence**, yet does not guarantee identical samples if data, ordering, or RNG calls change.
- **Fixed-k** picks the exact desired count; **Bernoulli/hash-threshold** picks probabilistically with variable sample size.
- **Stable key hashing** makes per-object selection decisions independent of processing order and worker count when inputs/algorithms match uniformly.
- **Hash top-k** retains exact \(k\) items and is traversal-order-independent on a fixed source set, though members can change when the source set changes.
- **Validate, dedup, and business-filter before sampling** when the unit to sample is valid, unique, in-scope events; reconcile all other branches per contract.
- **Reproducible does not equal statistically representative or cryptographically secure**; examine goals, selection probabilities, rare strata, weights, and sensitive data.
- When moving to **batch, streaming, and distributed processing**, specify state, time/windows, partitioning, backpressure, retries, checkpoints, manifests, and end-to-end sample verification.

For **DATA_PROCESSING**, reproducible sampling is a **controlled filtering and routing** technique. Pin down **selection unit, eligible set, seed, algorithm, keys, data versions, and duplicate/error handling** before optimizing with **Java Collections and the Stream API** or scaling out to streaming and distributed processing.
