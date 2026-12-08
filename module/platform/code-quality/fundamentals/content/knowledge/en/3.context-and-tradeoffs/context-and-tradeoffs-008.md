# Trading Off Performance Against Clarity and Verifiability

## 1. Lesson Objectives

In the **Context and Trade-Offs** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine a common situation: how can code run fast enough while still remaining understandable, testable, and safe to change? This is part of the broader goal: **understanding the properties that determine whether source code is reliable, understandable, and changeable**.

After this lesson, you can:

- Explain why improving runtime or memory usage sometimes increases code complexity.
- Distinguish measured performance issues from assumptions that one style “looks faster”.
- Compare two Java implementations by **behavior, time cost, memory cost, and verifiability**.
- Make optimization decisions based on real requirements, evidence, and acceptable risk levels.

## 2. What Are Performance, Clarity, and Verifiability?

**Performance** reflects how well a system meets resource and time requirements. Depending on the problem, a team may care about single-request latency, requests processed per second, batch job completion time, CPU usage, memory usage, or garbage collection (GC) pressure.

**Clarity** is how easily a reader understands which rule the code executes, how data flows through steps, which conditions produce results, and which assumptions apply. Good names, followable control flow, and well-scoped responsibilities typically improve clarity.

**Verifiability** is the ability to produce credible evidence that behavior meets requirements: writing deterministic tests, reproducing edge cases, checking invariants, measuring performance under suitable conditions, and observing incidents. Automated testing is an important tool, though not the only source of evidence.

These three attributes are not always in conflict. Picking a better algorithm is sometimes **both faster and easier to understand**. Trade-offs emerge when an optimization introduces extra data structures, caches, shared state, parallel execution, or special-case branches. Those mechanisms can cut runtime yet increase the number of conditions to understand and test.

> **Principle:** Accept additional complexity only when the performance gain relates to a system requirement and has credible evidence. The goal is meeting performance constraints with the lowest reasonable complexity, not maximizing one metric at any cost.

## 3. Java Example: Price Lookup by Product SKU

Suppose a service receives a list of pricing rules by `sku` and must look up prices during order processing. To focus on the lookup operation, we specify:

- Each rule has a non-`null` `sku` and a non-negative integer price in VND.
- If multiple rules share the same `sku`, **the rule appearing first in the list** takes precedence.
- If the `sku` is not found, the result is `OptionalLong.empty()`.
- The list used for one processing pass is treated as a **data snapshot**; price updates must build new data and a new index.

The examples use **Java 17** to take advantage of `record`.

### Approach A: List Scan, Easy to Follow

```java
import java.util.List;
import java.util.Objects;
import java.util.OptionalLong;

public final class LinearPriceLookup {
    public record PriceRule(String sku, long priceVnd) {
        public PriceRule {
            Objects.requireNonNull(sku, "sku");
            if (priceVnd < 0) {
                throw new IllegalArgumentException("priceVnd must be >= 0");
            }
        }
    }

    public static OptionalLong findPrice(List<PriceRule> rules, String sku) {
        Objects.requireNonNull(rules, "rules");
        Objects.requireNonNull(sku, "sku");

        for (PriceRule rule : rules) {
            if (rule.sku().equals(sku)) {
                return OptionalLong.of(rule.priceVnd());
            }
        }
        return OptionalLong.empty();
    }
}
```

The advantage here is direct intent: scan sequentially, find the first matching code, return its price. No state or preparation step is needed. Traversal order also directly expresses the first-element precedence rule.

The drawback is that in the worst case, each lookup inspects all `n` elements—**O(n)** time. If the same large list is queried tens of thousands of times, repeated work can become significant.

### Approach B: Build an Index Before Repeated Lookups

Instead of scanning the list on every lookup, we can build a `Map` from `sku` to price. This adds index-building cost and memory usage in exchange for faster average lookups.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalLong;

public final class IndexedPriceLookup {
    public record PriceRule(String sku, long priceVnd) {
        public PriceRule {
            Objects.requireNonNull(sku, "sku");
            if (priceVnd < 0) {
                throw new IllegalArgumentException("priceVnd must be >= 0");
            }
        }
    }

    public static Map<String, Long> buildIndex(List<PriceRule> rules) {
        Objects.requireNonNull(rules, "rules");
        Map<String, Long> result = new HashMap<>();
        for (PriceRule rule : rules) {
            // Keep the price of the first occurrence when SKUs duplicate.
            result.putIfAbsent(rule.sku(), rule.priceVnd());
        }
        return Map.copyOf(result); // Read-only snapshot.
    }

    public static OptionalLong findPrice(Map<String, Long> index, String sku) {
        Objects.requireNonNull(index, "index");
        Objects.requireNonNull(sku, "sku");
        Long price = index.get(sku);
        return price == null ? OptionalLong.empty() : OptionalLong.of(price);
    }
}
```

Responsibilities are clearly separated: `buildIndex` constructs the index, `findPrice` performs only lookup. `putIfAbsent` preserves the **duplicate SKU takes first occurrence** rule; using `put` would silently flip it to take the last occurrence. `Map.copyOf` produces an unmodifiable map through the returned API, preventing callers from mutating the index mid-flight.

Approach B's benefits come with things to watch closely:

- Must decide **when to build and swap the index**; an old index does not auto-update when price tables change.
- Requires extra memory for the hash table and preparation cost before lookups begin.
- Must guarantee duplicate-SKU and input-validation rules stay unchanged across implementations.
- Must verify that one processing pass queries **the same data version**, especially under concurrent updates.

This is a real trade-off: a more efficient algorithm for repeated lookups, yet data modeling and index lifecycles demand extra thought, documentation, and testing.

## 4. Cost Evaluation: Look Beyond a Single Lookup

Suppose the list has `n` rules and `m` lookups are needed. With standard hash-table indexing, we can estimate:

| Criterion | List scan (A) | Build index (B) |
| --- | --- | --- |
| Preparation | No index needed: **O(1)** overhead | Traverse and index: **O(n)** average |
| Single lookup | **O(n)** worst case | **O(1)** average with suitable hash distribution |
| `m` lookups | Up to **O(m × n)** | **O(n + m)** average, including index build |
| Extra memory | **O(1)** for lookup operation | **O(n)** for the index |
| When data changes | Query on new list per current call | Must rebuild or update index properly |
| Rule clarity | Traversal order shown directly | Must explain lifecycle and duplicate-SKU handling |

The complexities above are a comparative model, **not actual runtime measurements**. Execution time also depends on data size, target position, hashing and string-comparison cost, memory load, JVM, GC, and access patterns. For a very short list or a single lookup, building a `Map` can make Approach B slower. When the same snapshot is queried many times, index build cost has a chance to pay off.

Thus, before optimizing ask: **how many times** is a list queried, **how large** is the data, **how frequently** does it change, is the goal **latency or throughput**, and **how much memory** is available?

## 5. Verifiability Must Accompany Optimization

When changing implementations, the first goal is **preserving contract behavior**. In the example above, invariants to protect include: non-negative prices, first-match precedence for duplicate SKUs, empty return when not found, invalid inputs handled per spec, and the index accurately reflecting the chosen snapshot.

Some JUnit 5 test cases can be written as follows. Because the two classes declare two separate `record` types, each approach uses a list of its matching type with identical contents:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.OptionalLong;
import org.junit.jupiter.api.Test;

class PriceLookupTest {
    @Test
    void preservesFirstMatchAndMissingSku() {
        var linearRules = List.of(
            new LinearPriceLookup.PriceRule("A", 12_000),
            new LinearPriceLookup.PriceRule("A", 14_000),
            new LinearPriceLookup.PriceRule("B", 0)
        );
        var indexedRules = List.of(
            new IndexedPriceLookup.PriceRule("A", 12_000),
            new IndexedPriceLookup.PriceRule("A", 14_000),
            new IndexedPriceLookup.PriceRule("B", 0)
        );

        var index = IndexedPriceLookup.buildIndex(indexedRules);

        assertEquals(OptionalLong.of(12_000),
            LinearPriceLookup.findPrice(linearRules, "A"));
        assertEquals(OptionalLong.of(12_000),
            IndexedPriceLookup.findPrice(index, "A"));
        assertEquals(OptionalLong.of(0),
            IndexedPriceLookup.findPrice(index, "B"));
        assertEquals(OptionalLong.empty(),
            IndexedPriceLookup.findPrice(index, "UNKNOWN"));
    }

    @Test
    void newDataRequiresNewIndex() {
        var oldRules = List.of(new IndexedPriceLookup.PriceRule("A", 12_000));
        var oldIndex = IndexedPriceLookup.buildIndex(oldRules);
        var newRules = List.of(new IndexedPriceLookup.PriceRule("A", 18_000));

        assertEquals(OptionalLong.of(12_000),
            IndexedPriceLookup.findPrice(oldIndex, "A"));
        assertEquals(OptionalLong.of(18_000),
            IndexedPriceLookup.findPrice(
                IndexedPriceLookup.buildIndex(newRules), "A"));
    }
}
```

These tests confirm **several important cases**, though they do not prove equivalence in every scenario. To raise confidence, generate varied valid datasets and compare results from both algorithms for the same `sku` (differential testing), especially with empty lists, duplicate SKUs, zero prices, missing codes, and large lists.

For multi-threaded systems or data changing over time, you must also test behavior when the **snapshot is swapped**. For example, keeping a versioned immutable `Map` and swapping the reference atomically is easier to reason about than having multiple threads mutate a shared `HashMap`. Map immutability alone does not guarantee the entire publishing and version-switching mechanism is right; the full update lifecycle must be designed and verified.

## 6. Measuring Performance Reliably

Merely reading code or measuring once with `System.nanoTime()` is rarely enough to conclude one approach is faster. The JVM performs JIT compilation, runtime optimizations, and GC; measurements also depend on environment, inputs, and test design.

A sound process includes:

1. **Set goals with units:** e.g., p95 lookup latency must meet a defined bound, or an entire batch must finish within time and memory budgets. Pick thresholds from real requirements, not after seeing measurements.
2. **Find bottlenecks first:** gather profiler, metrics, or tracing data in a representative environment to see whether cost sits in data queries, computation, memory allocation, or I/O. Optimizing the wrong spot rarely improves user experience.
3. **Design representative benchmarks:** use list sizes, lookup counts, hit/miss ratios, and update frequencies resembling the target environment. Measure index build time as well if the app actually pays that cost.
4. **Compare under equivalent conditions:** use the same JDK, JVM flags, hardware, and data; run multiple iterations. For Java microbenchmarks, **JMH** can control warm-up, forking, and result consumption to avoid common measurement biases.
5. **Check system-wide impact:** monitor throughput, latency percentiles (p95/p99 as appropriate), memory, allocations, and GC. A micro-optimization in one method may not improve end-to-end latency and might even increase memory pressure.
6. **Verify behavior after changes:** run regression tests, check invariants, and compare outputs before accepting the new approach.

For instance, if a batch has 100,000 rules yet looks up only **one** SKU, indexing the whole list is likely unwarranted. If the same data is queried **very many times**, indexing is worth testing. Those two scenarios only establish **hypotheses**; final conclusions rest on measurements.

### Distinguishing Three Types of Evidence

| Evidence | Question answered | What cannot be concluded from it alone |
| --- | --- | --- |
| Functional tests | Are outputs right for the tested cases? | Does the approach meet performance goals? |
| Benchmarks / profiling | What is the execution cost under specific test conditions? | Are all business cases correct? |
| Operational metrics | Does the live system meet goals under real load? | Is an algorithm branch right for every input? |

A reliable performance change needs evaluation from **both correctness and measured metrics**, aligned with service goals.

## 7. Optimization Types That Readily Create Trade-Offs

Not all speed-up techniques carry the same maintenance cost:

| Technique | Potential benefit | Risks to clarity and verifiability | Risk mitigation |
| --- | --- | --- | --- |
| Indexes / hash tables | Cuts repeated lookup cost | Extra memory, index build step, key-collision/duplicate rules | Separate build and lookup; define snapshot lifecycle; test duplicate keys |
| Result caching | Avoids repeated compute or I/O | Stale data, cache invalidation, time-dependent bugs hard to reproduce | Define TTL/invalidation rules, monitor hit/miss, test expired data |
| Parallel processing | Boosts throughput if tasks are independent | Race conditions, unpredictable result order, flaky tests | Limit shared state; specify independence and ordering; concurrency tests |
| Batching | Reduces per-operation I/O overhead | Higher wait latency, partial failures, complex retry logic | Define batch sizes, idempotency, per-item error handling |
| Micro-optimization | Cuts small overhead in very hot code | Hard-to-read expressions, JVM-detail coupling, gains lost on upgrades | Use only when profiler pinpoints hot spot; benchmark and document rationale |

What matters is not only *“Is it faster?”* but also *“When a discrepancy is spotted or requirements change, can the team find the root cause and fix it safely?”*. A cache with a high hit rate that returns stale data during checkout can cause far worse damage than being slightly slower.

## 8. Making Decisions in a Project

The questions below can guide code reviews or design discussions:

1. **What is the concrete performance requirement?** Which response time, throughput, or memory limit is needed, and how badly is it violated today?
2. **Has the bottleneck been identified?** Does the code slated for optimization meaningfully affect end-to-end metrics?
3. **What is the simplest approach meeting requirements?** Can we reduce calls, skip redundant work, or change data structures before adding complex state?
4. **Which behaviors must stay unchanged?** Especially ordering, empty cases, duplicates, invalid-input errors, and update semantics.
5. **What are the new costs?** Memory, startup, update delay, reduced observability, harder testing, and maintenance effort.
6. **Can the optimization be isolated?** Clean APIs and pure functions make testing and swapping implementations easier.
7. **Is the evidence sufficient?** Are regression tests, representative benchmarks, and operational metrics confirming effectiveness?

### Three Reasonable Choices in Three Contexts

| Context | Decision to consider | Rationale |
| --- | --- | --- |
| Small list, queried a few times, no latency issue | Keep linear scan | Simple to read, avoids index construction and maintenance cost. |
| Large list, queried very many times on same snapshot | Try immutable index, measure total cost | Likely reduces repeated scan time, while snapshots ease verification. |
| Continuously updated data requiring latest prices | Clarify consistency model before caching or indexing | Correctness and update mechanics may outweigh single-lookup speed. |

Decisions can change when scale, load, or requirements shift. Recording **choice rationale**, applicability conditions, and key measurements helps future maintainers know when to re-evaluate.

## 9. Self-Check

1. Why does an average O(1) `Map` lookup not mean using `Map` is always faster overall than scanning a list?
2. If `putIfAbsent` is replaced with `put` in the example, what behavior changes with duplicate SKUs? Why is this a correctness bug even if benchmark numbers look great?
3. A cache cuts p95 latency yet occasionally returns stale prices. What else do you need to know before accepting it?
4. Is 100% test coverage enough to prove an optimization preserves behavior and meets performance goals?

**Hints:** (1) You must include index creation cost, memory, lookup count, and data updates. (2) `put` overwrites earlier prices, flipping first-match precedence to last-match; speed does not compensate for violating the specification. (3) Data consistency requirements, impact of wrong prices, invalidation mechanism, and measurements under real load. (4) No; you need risk-targeted test cases, behavioral differential checks, and representative performance measurements.

## 10. Key Takeaways

**Performance is a quality attribute, yet it does not stand apart from correctness, clarity, and verifiability.** Prefer clear solutions that meet requirements; when a measured bottleneck exists, pick optimizations with substantial gains, preserve behavioral contracts, and isolate complexity for testability. A system remains sustainable long-term only when the team can both **trust the results** and **understand and change the code** safely.
