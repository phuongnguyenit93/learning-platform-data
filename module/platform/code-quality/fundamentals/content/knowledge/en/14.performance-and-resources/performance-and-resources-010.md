# Balancing Optimization Against Clarity and Correctness

In the **Performance and Resources** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we examine a situation that arises constantly in software engineering: **a change makes a program run faster, yet may make code harder to understand, harder to test, or alter its behavior**.

The goal of **CODE_QUALITY_FUNDAMENTALS** is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. Performance is part of quality: slow responses or excessive resource consumption can keep a system from meeting requirements. Yet performance does not stand alone. An optimization that miscalculates money, drops records, or makes it unsafe for maintainers to fix bugs **is not an overall improvement**.

> **An optimization is valuable when it solves a confirmed performance problem, backed by appropriate measurement evidence, while preserving the behavioral contract and keeping maintenance costs acceptable.**

This lesson does not discourage caring about performance; it helps you choose the right **timing**, **point of leverage**, and **level of complexity** for an optimization, especially in Java applications.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **correctness**, **clarity**, **execution time**, **resource usage**, and **scalability**.
2. Explain why a change that is faster in a microbenchmark does not guarantee better user experience or whole-system gains.
3. Propose an optimization grounded in targets, measured data, and a bottleneck hypothesis.
4. Recognize trade-offs: algorithmic complexity vs. memory, caching vs. stale data, concurrency vs. consistency, and terseness vs. understandability.
5. Preserve outputs, exceptions, ordering, side effects, and transactional semantics when optimizing Java code.
6. Design regression tests and before–after measurements to evaluate real impact.
7. Decide when to keep a simple implementation and when a more complex data structure or mechanism is justified.
8. Justify an optimization in code review using **measured gains, risks, and conclusion bounds**.

## 2. Which Attribute Is the Optimization Targeting?

There is no single metric called "performance". Common targets include:

| Attribute | Concrete Question | Example |
| --- | --- | --- |
| **Latency** | How long does a single request take to complete? | Time for a search API to return results. |
| **Throughput** | How much work does the system process per unit time? | Orders processed per second. |
| **CPU** | How much compute capacity is required? | Repeated calculations, encryption, data serialization. |
| **Memory** | How much heap and live data does the app retain? | Creating many intermediate collections, unbounded caches. |
| **I/O & network** | How many reads/writes, round trips, or bytes are transferred? | N+1 database queries, chained sequential API calls. |
| **Disk & storage** | How much data must be stored/read and for how long? | Temporary files, buffers, indexes, logs. |
| **Scalability** | How does the system respond as load grows? | 100 vs. 10,000 concurrent requests behave differently. |

A single change can improve one metric while hurting another. For example, using a `HashSet` to speed up membership checks can cut CPU time for large lookups while adding memory and set-construction overhead. Keeping a cache cuts network round trips while adding memory cost, invalidation complexity, and stale-data risk.

State explicitly **what needs optimizing** and **what must never be traded away**. A payment system generally cannot sacrifice correctness to save a few milliseconds.

### 2.1. Average Latency Does Not Describe the Full Experience

Suppose two implementations have nearly identical average latency, yet one regularly exhibits unusually slow outlier requests. For interactive apps, users can be heavily impacted by those slow requests.

Therefore, depending on goals, track **percentiles** such as p50, p95, or p99 alongside averages. p95 is the threshold not exceeded by roughly 95% of observations under a defined dataset and measurement setup; it **does not guarantee** every single request stays below that mark.

If a requirement says "95% of requests complete within a set duration", measurements must use representative data and identical calculation rules before and after. Never rely on one fast run on a developer laptop.

### 2.2. Resource Cost Is Not Automatically a Bug

An algorithm that uses an extra 20 MB to save significant CPU can be entirely sensible on servers with ample memory. The exact same algorithm can cause memory pressure in a multi-instance service running under tight heap limits.

**Good or bad depends on resource budgets and operational context**, not a blanket rule that "fewest allocations is always best".

## 3. Three Questions Before Optimizing

### 3.1. Is There an Actual Problem to Solve?

A method that "looks slow" is not evidence. Investigate first:

- What is the latency or throughput target?
- Is there an incident, alert, SLO breach, or specific user complaint?
- Is time spent in CPU, database, network, locks, GC, or somewhere else?
- At what data scale and load does the issue appear: 10 items or 1 million items; one user or many concurrently?
- Is an immediate fix needed, or is the change purely speculative?

You do not always need a production outage before optimizing. Where large data scales or tight time budgets are known upfront, early algorithmic analysis is valuable. Even then, **state assumptions and targets explicitly** rather than optimizing on gut feel.

### 3.2. Where Is the Bottleneck?

Request duration can span several segments:

~~~text
Receive request
    |
    v
Authenticate ──> Query database ──> Java logic ──> External API call
                      |                |                  |
                    160 ms            4 ms              120 ms
    |
    v
Return response
~~~

Numbers are illustrative only. If Java processing takes 4 ms while the database and external API dominate, doubling Java speed saves roughly 2 ms along this path, assuming everything else stays constant. That can be far less valuable than fixing queries, cutting round trips, or adjusting integrations.

**Amdahl's Law** reminds us that overall speedup is capped by the share of work improved. Speeding up a small fraction of total time cannot accelerate the whole system at the same ratio.

### 3.3. What Are the Behavioral Risks?

An optimization can affect:

- **Outputs:** element ordering, edge cases, currency units, precision, and rounding rules.
- **Exceptions:** errors previously thrown now get swallowed or change type.
- **State:** stale caches, shared mutable objects, lost updates.
- **Side effects:** logging, events, or API calls duplicated or skipped.
- **Consistency:** operations once atomic split into separate steps.
- **Maintainability:** logic turns into obscure structures or relies on fragile runtime details.

Every optimization proposal should pair a **performance hypothesis** with a **list of behaviors that must be preserved**.

## 4. A Trade-Off Model Across Speed, Clarity, and Correctness

An optimization option can be evaluated via a comparison table:

| Criterion | Simpler Implementation | More Complex Optimization |
| --- | --- | --- |
| Readability & modifiability | Fewer concepts, state, and dependencies. | May introduce extra data structures, caches, threads, or parameters. |
| Correctness | Contracts and execution paths are easier to see. | Must preserve contracts and test newly introduced cases. |
| Execution time | Often fast enough for small datasets. | May run faster at larger scales or specific load shapes. |
| Memory | Few auxiliary structures. | May increase due to indexes, buffers, or snapshots. |
| Operational cost | Few mechanisms to monitor. | May require cache limits, metrics, invalidation, or contention handling. |

Do not turn this table into a mechanical scoring formula. **Correctness and mandatory requirements are hard constraints**, never items freely traded off for speed. Only among options that satisfy all constraints do we weigh performance gains against complexity costs.

A practical rule:

> **Keep the simplest design that meets measurable requirements; add complexity only when gains are clear and sustainably verifiable.**

## 5. Java Example: Changing the Algorithm Rather Than Tersening Syntax

Suppose a system must check whether an order contains **any product code from a blocked list**.

Requirements for this example:

- Neither list may be `null`.
- Product codes are `String`s; comparison is case-sensitive.
- Lists may be empty or contain duplicate codes.
- Output is solely `boolean`; no need to preserve matched order or return the first blocked item.
- Inputs must not be mutated.
- All codes are strings; the example does not handle Unicode normalization or other domain rules.

### 5.1. Direct, Easy-to-Follow Implementation

~~~java
import java.util.List;
import java.util.Objects;

public final class BlockedProducts {
    private BlockedProducts() {}

    public static boolean hasBlockedProductSimple(
            List<String> productCodes,
            List<String> blockedCodes) {
        Objects.requireNonNull(productCodes, "productCodes");
        Objects.requireNonNull(blockedCodes, "blockedCodes");

        for (String code : productCodes) {
            if (blockedCodes.contains(code)) {
                return true;
            }
        }
        return false;
    }
}
~~~

Pros: concise, easy to trace, allocates no extra collection; for very small lists, it can be plenty fast.

If `productCodes` has \(n\) items and `blockedCodes` has \(m\) items, `List.contains` may scan up to \(m\) items per iteration. Worst-case comparison count for typical lists is **O(n × m)**.

That algorithmic cost can matter when both lists grow large.

### 5.2. Set-Based Version for Repeated Lookups

~~~java
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class BlockedProductsFast {
    private BlockedProductsFast() {}

    public static boolean hasBlockedProduct(
            List<String> productCodes,
            List<String> blockedCodes) {
        Objects.requireNonNull(productCodes, "productCodes");
        Objects.requireNonNull(blockedCodes, "blockedCodes");

        Set<String> blocked = new HashSet<>(blockedCodes);
        for (String code : productCodes) {
            if (blocked.contains(code)) {
                return true;
            }
        }
        return false;
    }
}
~~~

For ordinary `String` codes with reasonable hash distribution, building the `HashSet` takes roughly O(m) average time; each `contains` lookup averages near O(1). Average runtime becomes roughly **O(n + m)**, in exchange for **O(m)** auxiliary memory.

This is neither a fixed-time guarantee for all inputs nor proof that the Set version always wins. When the blocked list has only one or two entries, allocating and hashing into `HashSet` can cost more than scanning the list.

**Value of the change:** the scaling behavior changes as size grows, while names and structure remain clear. This is a far better-grounded optimization than compressing a loop into an obscure one-liner.

### 5.3. Tests Guard the Contract, Not Internal Structure

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class BlockedProductsFastTest {
    @Test
    void detectsBlockedCode() {
        assertTrue(BlockedProductsFast.hasBlockedProduct(
                List.of("SKU-1", "SKU-2"),
                List.of("SKU-9", "SKU-2")));
    }

    @Test
    void reportsFalseWhenNoneBlocked() {
        assertFalse(BlockedProductsFast.hasBlockedProduct(
                List.of("SKU-1", "SKU-2"),
                List.of("SKU-9")));
    }

    @Test
    void handlesEmptyAndDuplicateCodes() {
        assertFalse(BlockedProductsFast.hasBlockedProduct(
                List.of(),
                List.of("SKU-1", "SKU-1")));
        assertTrue(BlockedProductsFast.hasBlockedProduct(
                List.of("SKU-2", "SKU-2"),
                List.of("SKU-2")));
    }

    @Test
    void preservesCaseSensitiveComparison() {
        assertFalse(BlockedProductsFast.hasBlockedProduct(
                List.of("sku-1"),
                List.of("SKU-1")));
    }

    @Test
    void rejectsNullCollections() {
        assertThrows(NullPointerException.class,
                () -> BlockedProductsFast.hasBlockedProduct(
                        null, List.of()));
        assertThrows(NullPointerException.class,
                () -> BlockedProductsFast.hasBlockedProduct(
                        List.of(), null));
    }
}
~~~

These JUnit 5 unit tests protect key contract cases. To confirm behavioral equivalence across wider inputs, add tests comparing **same input → same result/exception** over representative data, including empty lists, duplicates, and differing letter cases.

The unit tests do not prove the Set version is faster. **Correctness is verified by behavioral tests; performance requires separate measurements.**

### 5.4. A Catch When "Reusing the Set" to Avoid Allocation

It is tempting to build the `HashSet` once and cache it across requests. This is safe only if the blocked list has explicit lifecycle and refresh rules.

If blocked codes change after the Set is built, a cached Set returns wrong answers from **stale data**. If multiple threads concurrently mutate a shared Set without synchronization, consistency breaks as well.

Avoiding allocation costs immediately raises questions about **who owns state, when it refreshes, and who reads/writes it**. Never "optimize further" by stashing a mutable Set in a `static` field without a clear contract.

## 6. Algorithmic & Data Structure Choices Usually Outweigh Micro-Tricks

Picking the right data structure makes a major difference as scale increases:

| Problem | Simple Approach | Option Worth Considering With Evidence |
| --- | --- | --- |
| Check whether codes belong to a large set | `List.contains` in a loop. | `HashSet` or appropriate index. |
| Look up records by key repeatedly | Scan the whole list. | Keyed `Map` when duplicate-key contracts are clear. |
| Filter rows by criteria in a database | Fetch all rows then filter in Java. | Filtered query with suitable indexes. |
| Repeated searches on mostly static data | Scan and recompute every call. | Precompute or bounded cache with clear invalidation. |
| Concatenate strings in a huge loop | Repeated `result = result + piece`. | Locally scoped `StringBuilder`. |

**Be careful:** every data structure carries distinct semantics. Converting a `List` to a `Set` drops duplicates and loses positional order under general `Set` contracts. If order matters, pick `LinkedHashSet` or another model when suitable; if occurrence counts matter, a `Set` cannot silently replace a list.

Meaningful optimization means **picking the right structure for the required operations**, while preserving every data property the requirements depend on.

## 7. Optimize Computation Without Corrupting Results: Especially Money

A common bug source is swapping data types or formulas to trim CPU/allocation without checking arithmetic exactness.

### 7.1. Floating-Point Numbers Are Often Unsuitable for Money

Example:

~~~java
double price = 0.1;
double fee = 0.2;
System.out.println(price + fee); // May print 0.30000000000000004
~~~

Binary `double` cannot represent many decimal fractions accurately. When calculating money with explicit rounding rules, prefer **integer minor currency units** where appropriate or `BigDecimal` with an explicit `scale` and `RoundingMode`.

Never swap `BigDecimal` for `double` just because a microbenchmark shows faster addition if doing so violates arithmetic requirements.

### 7.2. Integer Types Can Overflow Too

~~~java
long priceCents = Long.MAX_VALUE / 2;
long quantity = 3;

long total = priceCents * quantity; // Overflows long silently without throwing
~~~

To catch multiplication overflow:

~~~java
long total = Math.multiplyExact(priceCents, quantity);
~~~

`Math.multiplyExact` throws `ArithmeticException` if the product exceeds `long` range. That behavior matters to business logic: rejecting an overflowed transaction or widening the numeric type beats silently producing negative amounts.

Adding `multiplyExact` can also **change the exception behavior** of legacy code. If the current task is strictly a "behavior-preserving refactor", confirm and separate the overflow bug fix rather than treating it as a pure optimization.

### 7.3. Rounding and Operation Order Are Part of the Contract

Two calculations:

~~~java
// Discount per line, then sum:
long totalDiscountByLine =
        (item1Cents / 10) + (item2Cents / 10);

// Sum amounts, then discount:
long totalDiscountOnSum =
        Math.addExact(item1Cents, item2Cents) / 10;
~~~

These can yield different results because integer division truncates per line vs. once after summing. For two lines of 9 units: the first gives 0, while the second gives 1.

Never "combine arithmetic to run faster" before confirming whether rounding applies per line or per order. **Correctness cannot be inferred merely because two expressions look algebraically equivalent.**

## 8. Caching: Less Computation, More State to Manage

Caching is an appealing optimization: compute once, save the result, skip recomputing. Yet caching creates a **copy with its own lifecycle**, raising the question **when that copy stops being valid**.

### 8.1. Example Risk of an Incomplete Cache Key

Suppose shipping cost depends on `postalCode`, `shippingMethod`, and `policyVersion`. If the cache keys solely on `postalCode`, two requests in the same postal code using different shipping methods can receive the wrong fee.

Even with a high hit rate and lower latency, a cache **violates requirements** whenever its key omits any factor affecting the output.

### 8.2. Minimum Questions Before Adding a Cache

1. Where is the **source of truth**?
2. Does the cache key capture every input affecting the result?
3. Who updates the origin, and when does the cache learn of it?
4. Is stale data acceptable for any time window?
5. Does the cache bound capacity and lifetime?
6. Could shared keys leak data across users or tenants?
7. If the cache fails or empties, does functionality stay accurate or degrade safely?

TTL (*time to live*) limits how long entries live yet **does not guarantee freshness during the TTL window**. For inventory, authorization, or financial transactions, critical decisions may still require validation against an authoritative, consistently updated source.

### 8.3. Concrete Trade-Offs

| Cache Benefit | Cost and Risk |
| --- | --- |
| Cuts repeated queries or computation. | Increases memory and requires eviction. |
| Lowers read latency on hits. | Adds complexity for misses, stampedes, or refreshes. |
| Relieves downstream dependencies. | Can serve stale values or cross user scopes. |
| Improves experience over slow networks. | Requires monitoring hit ratio, staleness, errors, and expirations. |

Add a cache only when **consistency characteristics are acceptable** and **measured gains outweigh state-management costs**.

## 9. Concurrency and Async: Higher Throughput Can Introduce New Bugs

Running work in parallel is another common optimization. Yet parallelism is not free: scheduling overhead, contention, synchronization, and downstream limits all come into play.

### 9.1. `parallelStream` Is Not Automatically Faster

~~~java
long count = items.parallelStream()
        .filter(this::isEligible)
        .count();
~~~

This can run faster when each check is heavy, items are numerous, checks are independent, and CPU cores are available. It can run **slower** when datasets are small, splitting/coordination overhead dominates, or the real bottleneck is I/O or external systems.

If `isEligible` has side effects, depends on order, or mutates shared state, parallelizing can also change behavior. Keep predicates pure, measure on representative data, and respect resource caps.

### 9.2. Check-Then-Act Bugs When Optimizing Concurrent Updates

~~~java
if (inventory.available(sku) >= quantity) {
    inventory.reserve(sku, quantity);
}
~~~

This works for a single isolated request. When two requests read available stock concurrently and both proceed to reserve, they can oversell inventory.

Adding concurrency to raise throughput exposes the bug faster, yet the root cause is **non-atomic check-and-update at the data owner**.

A sound fix may require database transactions, conditional updates, or locking aligned with the data store and consistency contract. Java `synchronized` on one instance does not provide atomicity across multiple application instances.

### 9.3. Async Does Not Make Work Disappear

Offloading work via `CompletableFuture` frees request-handling threads from waiting, yet the underlying work still needs CPU, I/O, and memory. Admitting unlimited async tasks without bounded queues or rejections can raise latency, exhaust resources, or lose in-flight tasks on shutdown.

Evaluate:

- Bounded queues, worker counts, and concurrency limits.
- Timeouts, retries, idempotency, and error handling.
- Whether execution order still matters.
- Whether results must be durably persisted before returning "success".
- How tasks are observed and protected under heavy load.

In practice, **a short method returning a future** is not necessarily simpler than a clear synchronous method if error paths and resource lifecycles become hard to trace.

## 10. I/O and Databases: Often Worth Optimizing Before Java Loops

A classic example is the N+1 query problem:

~~~text
1 query fetches 100 orders
       |
       +--> 100 separate queries fetch each order's customer
       |
       v
Total: 101 queries
~~~

Even when the Java loop takes microseconds, database round trips can dominate total latency.

Consider:

- Fetching needed data with proper queries, batch fetching, or joins where semantics match.
- Selecting only needed columns rather than loading huge object graphs.
- Indexing columns matching critical filters and query patterns.
- Cutting network round trips via batching where API contracts permit.
- Paginating or streaming large result sets instead of holding everything on heap.

**Trade-off:** pulling too much via a join can duplicate rows and bloat memory; batching can raise single-item wait latency; pagination complicates ordering and consistency over mutating data.

Never blame Java algorithms when measurements show most time happens outside the JVM.

## 11. Before–After Measurement: Separating Real Gains from Noise

Useful measurements answer the same question before and after a change under sufficiently comparable conditions.

### 11.1. Define Targets and Datasets

Before measuring:

1. Pick a specific operation: e.g., checking blocked codes across two lists.
2. Pick representative sizes and distributions: `n`, `m`, hit rate, string lengths, duplicate rates.
3. Pick metrics: per-operation time, throughput, latency distribution, allocated bytes.
4. Record environment: JDK, CPU, load level, JVM flags, heap, external dependencies.
5. Define pass criteria and constraints: meaningful speedup, memory within budget, zero test failures.

For `List.contains` vs. `HashSet`, measure both **very small lists** and **large lists**. Measuring only million-element inputs can push an optimization that hurts the common case of a few elements.

### 11.2. Why One-Off Manual Timing Easily Misleads in Java

A quick timing snippet using `System.nanoTime()` is heavily skewed by:

- JIT compilation and JVM warm-up.
- Garbage collector activity.
- CPU frequency scaling, competing processes, and OS scheduling.
- CPU cache, allocation, and memory state differences.
- Dead-code elimination or constant folding in poorly designed loops.
- I/O, logging, or object setup noise inside the timed block.

`System.nanoTime()` is right for elapsed durations in appropriate contexts, yet one manual call cannot validate micro-optimizations.

### 11.3. Microbenchmarks and Production Systems Answer Different Questions

A **microbenchmark** isolates one operation to compare one slice of cost. In Java, **JMH** is a standard tool supporting warm-up, multi-iteration runs, result consumption, and avoidance of common measurement pitfalls.

Yet microbenchmarks do not replace:

- Profiling to identify what consumes real system resources.
- Load tests to observe latency under concurrent requests.
- Integration tests to verify queries, connections, and transactions.
- Production monitoring to evaluate live traffic and failures.

A 20% speedup in a microbenchmark may leave API p95 untouched if network or database dominates.

### 11.4. Recording Template for an Optimization

| Field | Example Information to Record |
| --- | --- |
| Goal | Reduce latency of checking blocked products on large lists. |
| Observed bottleneck | Significant CPU spent in repeated `List.contains` scans. |
| Hypothesis | Building a Set once cuts total comparisons when list sizes are large. |
| Test inputs | Sizes of both lists, match rate, code formats, and distributions. |
| Metrics | Time per run, memory allocation, service p95 if applied end-to-end. |
| Constraints | Preserve outputs, exceptions, and case sensitivity. |
| Trade-offs | Adds O(m) memory and Set construction cost. |
| Conclusion | Keep/drop optimization across evaluated real-world data ranges. |

**Note:** this table illustrates reporting structure; it does not claim any specific benchmark run or speedup occurred.

## 12. A Sound Optimization Must Pass Two Separate Verification Suites

Correctness and performance need **two kinds of evidence** because they answer different questions.

### 12.1. Evidence Preserving Behavior

Before and after the change, verify:

- Do valid cases return identical outputs?
- Do error cases, exceptions, and boundary inputs preserve the contract?
- Does output ordering matter? Did traversal or processing order change?
- Did rounding rules, data units, or numeric ranges change?
- Do side effects (DB writes, emitted events, audit logs) fire the right number of times in the right order?
- Under concurrency, do invariants and post-operation states hold?
- Are tests independent of private implementation details rather than coupled to the new structure?

Not every optimization needs new tests if existing coverage is already thorough. Yet every risky change deserves proportional behavioral evidence.

### 12.2. Evidence Meeting Performance Goals

Once behavior is protected, evaluate:

- Does the measurement scenario match the original problem?
- Are gains larger than measurement noise and stable across repeated runs?
- Did memory, GC, or I/O costs stay within budget?
- Do gains hold as load scales up?
- Did new latency spikes or contention appear?
- Does the speedup justify creating and maintaining the new mechanism?

Never write unit tests asserting "method must run under 5 ms on every CI runner" for a tiny operation without environment control. Performance checks require proper thresholds and harnesses instead of turning host noise into flaky builds.

## 13. Optimizations That Commonly Cause Harm When Applied Too Early

### 13.1. Shaving Lines While Raising Cognitive Load

~~~java
// Example of compressed conditionals, not a guaranteed improvement:
return a ? b ? x : y : c ? z : w;
~~~

Terse expressions are often harder to follow than clear `if/else` blocks. Fewer lines do not prove fewer CPU instructions, branches, or bugs.

### 13.2. Over-Reusing Mutable Objects

Holding a mutable object in a singleton to skip allocations can make requests bleed into each other. Avoiding tiny allocations often costs less than synchronizing or fixing race conditions.

Measure before turning a stateless, easy-to-test design into shared mutable state just to save a few allocations.

### 13.3. Stripping Validation or Error Handling

Removing input checks, dropping `Math.addExact`, or swallowing exceptions can make a microbenchmark look faster while silently changing contracts or hiding corrupted data.

If validation has meaningful cost, measure **the exact check**, remove redundant duplicate checks, and validate at appropriate boundaries. Never remove correctness safeguards solely to trim execution time.

### 13.4. Caching Everything

Unbounded caches cause growing memory, stale reads, and invalidation complexity. Not every calculation merits caching; for cheap math or rapidly changing data, caches add more complexity than benefit.

### 13.5. Adding Concurrency to Non-CPU-Bound Work

Adding threads can increase contention, context switching, and database load. When a constrained data store is the bottleneck, raising concurrent requests often worsens p95/p99.

### 13.6. Hand-Rolling Fragile Algorithms Over Mature Libraries

Custom implementations of sorting, parsing, or collection logic introduce edge-case bugs, harder code, and security risks. Before replacing a well-understood library API, prove it is the bottleneck and verify the replacement preserves the full contract.

## 14. When Should Clarity Take Priority?

Prefer the simpler solution when:

- Latency and resource usage already meet requirements with safe headroom.
- No evidence indicates the code in question is a bottleneck.
- Datasets are small or infrequent, so setup overhead of optimized structures outweighs gains.
- Optimizing requires shared state, complex caching, or hard-to-test branches.
- The code handles high-risk business logic while measured gains are tiny compared to complexity cost.
- Rules change often, and an optimized structure would slow down every future change.

**Prioritizing clarity does not mean writing sluggish code.** Simple algorithms with clean boundaries and clear data flows are usually the best foundation for evidence-based optimization later.

### 14.1. When Is Added Complexity Warranted?

A more complex mechanism is worth considering when:

- Critical performance targets or resource budgets are currently missed.
- Profiling/measurements point directly to the bottleneck the mechanism resolves.
- Strong tests cover both outputs and error paths.
- The new mechanism has a clear name, contract, ownership boundary, and cleanup strategy.
- Measured gains are substantial under realistic load and resilient across normal variations.
- The team can monitor, disable, or roll back the optimization if operational behavior diverges.

A good optimization need not be the shortest code, yet **you must be able to explain why the extra complexity is necessary**.

## 15. Real-World Scenario: Speeding Up Price Lookups While Returning the Wrong Policy

A quote service handles an API called many times per second. Seeing that pricing-policy queries take time, the team adds an in-memory cache. After release, average response times drop, yet some orders receive wrong prices during a promotional policy change.

### 15.1. Root-Cause Analysis

Suppose prices depend on:

- Product code.
- Customer tier.
- Delivery region.
- Currently active policy version.

The cache keyed only on product code. Requests from different customer tiers could receive the same cached price when they should have differed.

This is a classic case of **higher speed with lower correctness**. Never declare an optimization successful solely because average latency improved.

### 15.2. Resolution Steps

1. **Confirm pricing specification:** which inputs affect the price, and when do policies take effect?
2. **Fix the cache key:** include all factors distinguishing price outcomes, or change cache structure.
3. **Define invalidation policy:** versions, change events, TTLs, and appropriate consistency semantics.
4. **Enforce access boundaries:** never share tenant- or customer-specific prices out of scope.
5. **Add regression tests:** same product across different tiers, regions, and policy versions must produce distinct correct results.
6. **Measure both sides:** query time, cache memory, hit rate, pricing error rate, and behavior during policy switches.
7. **Prepare rollback:** can caching be toggled off to fall back to origin queries if mismatches appear?

Only after securing correctness can the team evaluate net performance gains of caching.

## 16. Proposing Optimizations in Code Review

A six-step workflow to follow:

**Step 1 — State a measurable problem.** "Policy queries account for a major share of request latency under load pattern X", rather than "this looks slow".

**Step 2 — Define the behavioral contract.** Inputs, outputs, ordering, exceptions, side effects, atomicity, and edge cases that must remain unchanged.

**Step 3 — Pick the least complex fix for the bottleneck.** E.g., replacing repeated `List.contains` with a Set, tuning queries, or cutting round trips before reaching for complex caches or parallelism.

**Step 4 — Write and run regression tests.** Cover normal cases, boundary values, infrastructure failures, and state transitions as needed.

**Step 5 — Measure on representative data and load.** Record environment, versions, timings, CPU, heap, or relevant latency. Check noise and stability.

**Step 6 — Document trade-offs and decide.** Keep the optimization if gains are clear, contracts hold, and maintenance cost is acceptable. Otherwise, revert to the simpler approach.

### 16.1. Sample Pull Request Rationale

> "Profiling showed repeated `List.contains` checks against the blocked-code list consumed significant CPU when tens of thousands of codes were present. I switched to building a `HashSet` once per call to cut scan count. Unit tests confirm both implementations match on duplicate codes, empty lists, and case sensitivity. The new version adds O(m) memory; I did not cache the Set across requests because the blocked list can change. We will compare runtime and allocations on representative datasets before deciding to keep the change."

This clearly states **evidence, expected benefit, preserved contracts, and new costs**, instead of simply claiming "faster code".

## 17. Self-Assessment Exercises

### Scenario A: Stream or Loop?

A developer replaces a regular loop with `stream().filter().map().toList()`, claiming Java Streams are always faster.

**Question:** Is that conclusion valid? What should be measured?

**Hint:** There is no rule that "Streams are always faster". Results depend on data, JVM, pipeline, allocations, and runtime optimizations. Verify before–after outputs, ordering, and exceptions, then measure on representative data if this is genuinely a bottleneck. Prefer whichever maintainers understand best when performance is equivalent.

### Scenario B: Inventory Cache

A team caches remaining stock counts for 60 seconds to reduce database queries. Inventory changes continuously and orders must never oversell available stock.

**Question:** Can you rely on that cache to confirm sales?

**Hint:** Caching may support display or estimates within defined staleness tolerances, yet critical reservation decisions must be enforced via consistent updates at the authoritative data store. A 60-second TTL does not ensure accuracy within that window.

### Scenario C: Optimizing Monetary Multiplication

Code uses `Math.multiplyExact(unitPrice, quantity)`. To speed it up, someone replaces it with `unitPrice * quantity`, and all normal tests pass.

**Question:** How did the contract change?

**Hint:** Plain multiplication can overflow silently; `multiplyExact` throws an exception on overflow. Test boundary values, clarify valid numeric domains, and change behavior only if explicitly intended and approved.

### Scenario D: Microbenchmark Improved, API Unchanged

A microbenchmark shows a Java method is many times faster. Full API load tests barely move, and p99 remains high.

**Question:** What possibilities should be investigated?

**Hint:** The method may occupy only a tiny share of time; the bottleneck may be database, network, locks, or GC. Inspect request profiling, latency distributions, contention, and load; do not automatically assume the microbenchmark was wrong or immediately pile more optimizations onto the same method.

### Scenario E: Optimizing via Parallelism

A team switches order processing to `parallelStream`. Single-threaded tests pass, yet some orders get created twice under load.

**Question:** Where should investigation start?

**Hint:** Inspect side effects and shared state; verify whether order recording has idempotency and atomic guards at persistence. Raising throughput while creating duplicate orders violates correctness.

## 18. Checklist Before Accepting an Optimization

- [ ] I clearly stated whether latency, throughput, CPU, memory, or another resource needs improvement.
- [ ] Data or analysis proves the edited code relates to the bottleneck.
- [ ] Test datasets, loads, environment, and metrics match realistic usage.
- [ ] I understand how the change alters algorithmic and memory complexity.
- [ ] Outputs, exceptions, ordering, and edge cases still adhere to the contract.
- [ ] Monetary calculations, timestamps, arithmetic, and rounding were checked carefully.
- [ ] No shared state or cache was introduced without clear ownership and invalidation.
- [ ] Parallelism did not break atomicity or introduce race conditions.
- [ ] Behavioral tests verify correctness; performance measurements verify gains—both kinds of evidence are kept distinct.
- [ ] Metrics are not extrapolated beyond measured scope, especially from small benchmarks or unrepresentative inputs.
- [ ] Effects on GC, I/O, databases, and other resources were evaluated.
- [ ] Added complexity yields sufficient benefit and remains maintainable by others.
- [ ] Monitoring or rollback paths exist if the optimization causes unexpected regressions.
- [ ] I can justify the choice in code review using evidence rather than syntax preference.

## 19. Conclusion

**Performance optimization** helps software meet time, throughput, and resource requirements. However, a change has value only when it **preserves correctness** and avoids imposing comprehension, testing, or operational costs disproportionate to the gain.

In **CODE_QUALITY_FUNDAMENTALS**, high-quality code is neither the fastest code in an isolated benchmark nor the shortest or most heavily abstracted code. Good code **fulfills its contract, remains understandable enough to modify safely, and uses resources appropriately for real goals**.

Always **measure first, locate the real bottleneck, pick the smallest valuable optimization, verify behavior, and re-measure**. When backed by solid evidence, added complexity can be completely worthwhile. When gains remain unconfirmed, simple and correct solutions remain the most dependable foundation.
