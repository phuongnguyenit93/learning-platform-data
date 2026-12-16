# Self-Evaluating Designs Using Explicit Models, Tests, and Execution Metrics

## Learning Objectives

A software design can **look sound**, using pure functions, immutable data, and elegant composition, yet still fail at arithmetic boundaries, prove hard for the operating team to evolve, or run slowly on real workloads. Conversely, a simple loop can be easy to verify, easy to debug, and completely pure in the sense of mutating no externally observable state.

Therefore, in the **Design Evaluation** chapter of the **FUNCTIONAL_PROGRAMMING** module, the question should never be merely *“Is the code functional enough?”* but rather:

> **What does the model express? Which contracts do tests verify? What do execution metrics under representative conditions show? And which design choice holds up after weighing all three forms of evidence?**

This lesson guides self-evaluating a design through the cycle **model → hypotheses → tests → metrics → recorded decision → re-evaluation**. We use a quoting scenario to compare pure implementations: a loop using local variables vs. Java Streams. The goal is **not proving Streams are always better** or “functional is always faster”, but learning to pick solutions using verifiable engineering reasoning.

After this lesson, you will be able to:

1. Specify input, output, invariants, and boundary conditions of a business decision.
2. Separate **mandatory correctness** from **tradable quality attributes** like speed, readability, and change cost.
3. Clarify immutable data, object ownership, time/random sources, side effects, and I/O boundaries.
4. Propose at least two alternatives sharing **identical semantics** before comparing.
5. Build independent oracles, boundary cases, property tests, and regression tests across candidates.
6. Use *differential testing* without mistaking agreement between two implementations for proof that both are right.
7. Design Java benchmarks with warmup, forks, variance reporting, and work not eliminated by the JVM.
8. Interpret latency, throughput, CPU, allocations, and GC against workloads rather than guessing from syntax.
9. Assess team maintainability, abstraction complexity, and operational risk.
10. Write a **decision record** stating criteria, evidence, assumptions, trade-offs, and review triggers.
11. Identify when to **stop choosing an option** because contracts or correctness fail.
12. Apply this framework to pure cores, collection transformations, reductions, concurrency, Functor/Monad abstractions, and effectful systems.

> **Language and scope:** Examples use **Java 17+**. One complete program runs with zero external libraries; the JMH example is separate benchmark code requiring JMH dependencies/harness. Any timing tables or scores marked **hypothetical** serve solely to practice calculations; this lesson **does not report real measurements from your machine**. Do not perform Content QA in place of STEP 6.

## 1. Three Sources of Evidence and One Accountable Decision

Self-evaluating a design is not an intuition-driven review. Three sources of evidence complement one another:

| Source | Question | Evidence gathered |
| --- | --- | --- |
| **Explicit model** | What behavior is right? Where do data and side effects go? | Data types, invariants, state transitions, diagrams |
| **Testing** | On typical and edge cases, does code uphold its contract? | Independent expected values, test outcomes, counterexamples |
| **Execution metrics** | On realistic workloads, how much time/resources does it cost? | JMH, profiles, latency, throughput, allocations, GC |

All three still require **decision context**: the maintaining team, infrastructure limits, SLAs, change risks, sensitive data, and implementation cost.

### 1.1. Why Not Rely on Tests Alone?

A test suite can pass while missing maximum monetary values, concurrency races, or timing bugs. Furthermore, a design can be functionally accurate yet miss latency targets.

### 1.2. Why Not Rely on Benchmarks Alone?

Benchmarks can prove one computation runs faster **in one measurement setup**, without telling you whether results are right or lose data under concurrent access. Optimizing wrong answers is a design failure.

### 1.3. Why Is a Model Alone Insufficient?

An `Order → Quote` model can look clean and type-safe, yet still overflow `long` arithmetic or blow heap budgets at runtime. Models must be **checked with tests and measurements**.

### 1.4. The Quality Gate Principle

Before scoring speed or readability, candidates must clear **hard gates**:

- Conforms to specification and business rules.
- Violates no privacy, security, or safety requirements.
- Never mutates inputs if immutability is promised.
- Defines explicit error and overflow policies.
- Satisfies transaction/idempotency needs when I/O is involved.
- Has minimal test evidence on critical paths.

**A business-incorrect candidate cannot earn passing marks through raw speed.**

## 2. Start from Design Questions, Not Syntax Preferences

Suppose a service calculates a quote from order lines:

```text
Order
  id
  lines: [LineItem(sku, unitPriceCents, quantity), ...]
Policy
  discountPercent

Quote
  orderId
  grossCents
  discountCents
  payableCents
```

Illustrative example:

```text
BOOK: 2 × 12,000 cents = 24,000 cents
PEN:  1 ×  6,000 cents =  6,000 cents
Discount: 10%

gross    = 30,000 cents
discount = floor(30,000 × 10 / 100) = 3,000 cents
payable  = 27,000 cents
```

Two candidates:

- **Option A — pure loop:** accumulates `gross` in a local variable without mutating inputs.
- **Option B — pure Stream:** maps each line to line total and `reduce`s via overflow-checked addition.

Both share **the same input validation function** and **the same quote-finalizing function** so the experiment does not accidentally compare two different rules.

### 2.1. Turn Questions into Falsifiable Hypotheses

Do not write:

> Streams are modern so they must be easier to maintain.

Instead write testable hypotheses:

- **H1:** Both options return identical `Outcome` across all defined valid and invalid inputs.
- **H2:** Neither option mutates the caller's `Order` or `LineItem`.
- **H3:** For small line counts, latency difference is negligible or Stream overhead is slightly higher.
- **H4:** As per-line work grows more complex, runtime ratios may shift.
- **H5:** Team members can locate bugs and add a new rule at low cost in at least one option.

H1/H2 relate to correctness; H3/H4 need **benchmarks**; H5 needs structured reading/editing/debugging exercises rather than syntax guesses.

## 3. Input, Output, and Value-Domain Model

A clear model specifies both **what is accepted** and **what is rejected**.

### 3.1. Input Values

```java
record LineItem(String sku, long unitPriceCents, int quantity) {}

record Order(String id, List<LineItem> lines) {}

record DiscountPolicy(int discountPercent) {}
```

In implementation, add **defensive copying** for collections and null checks. A `record` is only shallowly immutable if its components hold mutable objects.

### 3.2. Validity Rules

In this lesson:

- `id` and `sku` are non-empty and non-whitespace.
- An order has **at least one line**.
- `quantity > 0` and `unitPriceCents ≥ 0`.
- `discountPercent` is an integer from `0` to `100`.
- All monetary multiplications and additions must stay within `long` bounds.
- Money uses **integer cents**, never `double` for general monetary amounts.
- Discount rounds **down** once at the order total level.

Multi-currency systems, taxes, refunds, or FX require extending the model. Do not treat this single-currency demo as a full production financial engine.

### 3.3. Outputs and Typed Failures

```java
enum ErrorCode {
    INVALID_ORDER,
    EMPTY_ORDER,
    INVALID_LINE,
    INVALID_POLICY,
    OVERFLOW
}

sealed interface Outcome permits Success, Failure {}

record Success(Quote quote) implements Outcome {}
record Failure(ErrorCode code) implements Outcome {}
```

Never use `null` to blur “empty order”, “bad price”, and “overflow”. When errors carry explicit names, callers and tests know why decisions occurred.

### 3.4. Calculations Must Respect Units

`unitPriceCents` and `payableCents` are both cents; `quantity` is a whole item count. Mixing cents with dollars or USD with VND can **type-check cleanly** yet be **domain-wrong**. In production, introduce `Money` value objects with explicit currency and conversion policies.

## 4. Write Invariants and Value Relationships

For a successful quote:

\[
gross = \sum_{i=1}^{n}(unitPriceCents_i \times quantity_i)
\]

\[
discount = \left\lfloor\frac{gross \times discountPercent}{100}\right\rfloor
\]

\[
payable = gross-discount
\]

Within valid, non-overflowing bounds:

\[
0 \le discount \le gross,\qquad 0 \le payable \le gross
\]

For non-negative unit prices, increasing one line's quantity (within bounds) **cannot decrease `gross`**. However, `payable` can jump stepwise due to rounding; never assume strict linearity under every rounding mode.

### 4.1. Overflow Control Is Part of the Contract

```java
long lineTotal = Math.multiplyExact(
    item.unitPriceCents(),
    (long) item.quantity()
);

long gross = Math.addExact(previousGross, lineTotal);
```

If `Math.multiplyExact` or `Math.addExact` throws `ArithmeticException`, implementations return `Failure(OVERFLOW)` per this lesson's policy.

An alternative could use `BigInteger` for a wider range; that is a **different design option** with its own costs and requirements to evaluate.

### 4.2. Watch Rounding Order Carefully

Applying `10%` per line then summing can differ from summing `gross` first and discounting `10%` once:

```text
Line A = 5 cents
Line B = 5 cents

Discount per line:
floor(5×10/100) + floor(5×10/100) = 0

Discount on total:
floor((5+5)×10/100) = 1
```

Only the second matches **the contract stated in this lesson**. If two compared candidates use different rounding positions, they no longer share the same semantics.

### 4.3. Preconditions for Property Tests

A property like `payable + discount == gross` applies only when `Outcome` is `Success` over valid inputs. On invalid or overflowing inputs, expected outcome is `Failure`; do not assert arithmetic properties over nonexistent quotes.

## 5. Draw Data Flows and Effect Boundaries

Pure core design:

```mermaid
flowchart TD
    A["Immutable Order + DiscountPolicy"] --> B["Validate data domain"]
    B --> C{"Valid?"}
    C -->|No| E["Failure(ErrorCode)"]
    C -->|Yes| D["Compute gross from LineItems"]
    D --> F["Check overflow"]
    F --> G["Compute discount and payable"]
    G --> H["Success(Quote)"]
```

A real service fetches orders and policies from DB, clock, or external APIs. Those sit in the outer layer:

```mermaid
flowchart TD
    R["HTTP request / Scheduled job"] --> S["Imperative shell"]
    S --> L["Load data + policy snapshot"]
    L --> P["Pure core: quote(order, policy)"]
    P --> Q["Success / Failure data"]
    Q --> W["Shell: log / persist / response"]
```

### 5.1. Purity Depends on the Entire Call Path

```java
orders.stream()
    .map(order -> {
        auditRepository.save(order.id());
        return calculate(order);
    })
    .toList();
```

Despite `stream().map`, the callback writes to the DB. The overall pipeline has side effects, is harder to test, and can alter effect counts or ordering if the pipeline changes.

### 5.2. Local Mutation Does Not Automatically Make a Function Impure

```java
long sum = 0L;

for (LineItem item : order.lines()) {
    sum = Math.addExact(sum, calculateLineTotal(item));
}
```

`sum` belongs solely to the current invocation and never leaks. Provided inputs and external state remain unmutated, this is an **implementation detail of a pure computation**.

### 5.3. Boundary Contracts Must Be Explicit

For an `Order` passed by a caller, clarify:

- Does `Order.lines()` perform a defensive copy?
- Does `LineItem` contain nested mutable objects?
- Does the core invoke clock, random, or logger?
- Does the core rely on global caches?
- Does a new result object retain mutable aliases from inputs?

A clean diagram cannot prevent hidden effects; inspect actual implementations and object construction.

## 6. Separate Tradable Decisions from Non-Negotiable Gates

Before scoring with a rubric, divide criteria into two tiers.

### 6.1. Hard Gates

| Gate | Example condition |
| --- | --- |
| Accuracy | Sample order computes `30,000 / 3,000 / 27,000` |
| Numeric safety | No silent `long` overflow |
| Meaningful errors | Bad inputs receive the right `ErrorCode` |
| Non-interference | Never mutates caller's input/aliases |
| Security | Never leaks sensitive data into logs |
| Architectural boundary | No DB/I/O inside the pure core |
| Equivalence | Both candidates obey the same rounding contract |

Every candidate **must pass all gates** before evaluating speed.

### 6.2. Tradable Criteria

- Team readability.
- Cost of rule changes.
- Cost of learning new abstractions.
- Single-call latency.
- Throughput under representative load.
- Allocation rate and GC.
- Implementation complexity.
- Ease of debugging and stack traces.
- Reusability / composability.
- Migration and rollback cost.

Do not force every criterion onto the same numerical scale as though they shared units. Some require benchmarks, some require structured review tasks, and some require documented risk assessments.

## 7. Three Design Candidates Worth Comparing

### 7.1. A — Pure Loop

```java
long gross = 0L;

for (LineItem item : order.lines()) {
    long lineTotal = Math.multiplyExact(
        item.unitPriceCents(),
        (long) item.quantity()
    );

    gross = Math.addExact(gross, lineTotal);
}
```

Strengths: minimal abstraction, straightforward breakpoints, local accumulator variable.

Limits: similar multi-step transforms may repeat loop boilerplate; complex aggregations require careful local state management.

### 7.2. B — Pure Stream

```java
long gross = order.lines().stream()
    .mapToLong(item -> Math.multiplyExact(
        item.unitPriceCents(),
        (long) item.quantity()
    ))
    .reduce(0L, Math::addExact);
```

Strengths: clearly reads “each line to line total → combine totals”; composes naturally with collection operations.

Limits: callbacks and terminals can feel less direct to debug for newcomers; Streams carry workload-dependent overhead.

### 7.3. C — Deeper `Result`/State Abstractions

You could build `Result`/`flatMap` pipelines for multi-step validation and error threading. That pays off when domains have **many `A → Result<B,E>` steps** backed by a reliable library.

Yet for a single sum, inventing a custom monad framework adds files, generics, and debugging friction. **Never score C higher merely for mentioning Functor/Monad.**

### 7.4. Only Identical Contracts May Be Benchmarked Against Each Other

Do not benchmark A returning a list against B returning a sum; do not let A validate inputs while B skips validation; do not discount per line in one and on gross in the other.

Section 19 intentionally shares `validate` and `finish` across both candidates to isolate **accumulation mechanics** without shifting semantics.

## 8. Design an Independent Oracle Before Implementing

An **oracle** produces expected outputs independently of the code under test. A weak oracle merely duplicates the same bug.

Good example:

```text
Order: BOOK (12,000×2), PEN (6,000×1)
Policy: 10%

Expected = Success(
    Quote("ord-1", 30_000, 3_000, 27_000)
)
```

This expected result is computed by hand, without running either loop or Stream.

### 8.1. Avoid Self-Referential Oracles

```java
Outcome expected = quoteWithLoop(order, policy);
Outcome actual = quoteWithStream(order, policy);

assertEquals(expected, actual);
```

If both candidates mistakenly discount per line instead of on gross, this test still passes. **Differential testing does not replace an independent oracle.**

### 8.2. Pick Small Cases Easy to Verify by Hand

A useful sample suite:

| Input | Expected |
| --- | --- |
| One line `10,000×1`, 0% off | Gross 10,000, discount 0, payable 10,000 |
| One line `10,000×1`, 100% off | Gross 10,000, discount 10,000, payable 0 |
| Two lines `5×1`, 10% off | Gross 10, discount 1, payable 9 |
| One line `0×2`, 10% off | Gross 0, discount 0, payable 0 |
| Two lines `12,000×2` and `6,000×1`, 10% off | Gross 30,000, discount 3,000, payable 27,000 |

These catch rounding, quantity, percentage, and zero bugs immediately.

### 8.3. Identical Inputs Do Not Imply Identical Object References

Two implementations can return two distinct `Quote` instances that are **equal via `equals`**. When evaluating value models, compare values; never require two functions to return the exact same physical object instance.

## 9. Testing Boundary Points and Failure Regions

Bugs frequently hide at **contract boundaries**, not typical mid-range values.

### 9.1. Boundary Table by Input Dimension

| Dimension | Edge cases | Expected outcome |
| --- | --- | --- |
| Order ID | `""`, whitespace | `INVALID_ORDER` |
| Line count | 0 | `EMPTY_ORDER` |
| SKU | `""` or whitespace | `INVALID_LINE` |
| Quantity | 0, negative | `INVALID_LINE` |
| Unit price | Negative | `INVALID_LINE` |
| Discount | -1, 101 | `INVALID_POLICY` |
| Discount | 0, 100 | Success if remaining data valid |
| Line product | `Long.MAX_VALUE × 2` | `OVERFLOW` |
| Multi-line sum | `Long.MAX_VALUE + 1` | `OVERFLOW` |
| Discount product | Large gross × 100 | `OVERFLOW` under exact intermediate policy |
| Zero-price line | `0 × 1` | Success; never silently drop line |

### 9.2. Specify Validation Precedence Intentionally

Suppose an order is both empty and has a bad policy. Which error should return? In the sample program, precedence is:

```text
INVALID_ORDER → EMPTY_ORDER → INVALID_POLICY → INVALID_LINE
```

when multiple errors occur simultaneously. If the API needs all errors accumulated instead of stopping at the first, **design a different result type** rather than altering contracts mid-refactor.

### 9.3. Intermediate Overflow Differs from Final-Result Overflow

If `gross = Long.MAX_VALUE` and discount is 10%, `gross × 10` overflows even though the mathematical discount fits in `long`. Using `Math.multiplyExact` returns `OVERFLOW`.

Another design could divide first or use `BigInteger` or exact decimals to widen the domain. **Comparing candidates is fair only when arithmetic policies match.**

## 10. Property-Based Testing and Metamorphic Laws

From the model, derive invariants that must hold across many valid inputs.

### 10.1. Properties of `Success`

```text
gross >= 0
discount >= 0
payable >= 0
discount <= gross
payable + discount == gross
```

Within this example's exact arithmetic domain, these must hold for every successful `Quote`.

### 10.2. Independence from Sum Grouping

When line totals are non-negative and `gross` fits in `long`, summing is associative over values:

```text
sum(all lines)
    = sum(first chunk) + sum(second chunk)
```

across contiguous splits. Note that `Math.addExact` is a **partial operation**. Grouping equivalence holds only when **all intermediate sub-sums stay valid**, such as non-negative line totals whose overall sum is `<= Long.MAX_VALUE`.

### 10.3. Permutation Property

When gross and discount calculations **do not depend on line order**, permuting valid lines leaves all numeric fields of `Quote` unchanged:

```text
quote([BOOK, PEN], p).payable
  = quote([PEN, BOOK], p).payable
```

This is a **metamorphic relation**: transform the input in a semantically defined way and verify the expected output relationship.

Do not assert this property in domains with order-dependent promotions, sequential transactions, or ordered event execution.

### 10.4. Split-Sum Properties and Idempotency Must Respect the Domain

`sum(xs ++ ys) = sum(xs) + sum(ys)` holds when no overflow occurs under the chosen definition. By contrast, `quote(xs ++ xs) = quote(xs)` is **not** a law of quoting because duplicating lines doubles gross. Never slap FP law names onto operations without verifying business semantics.

### 10.5. Properties Do Not Replace Hand-Calculated Expected Values

Two buggy functions sharing the same wrong formula can both satisfy `payable + discount == gross`. Thus property-based testing **complements** rather than replaces hand-computed examples.

## 11. Differential Testing, Mutation Testing, and Reproducibility

With two equivalent candidates, compare them directly:

```java
Outcome a = quoteWithLoop(order, policy);
Outcome b = quoteWithStream(order, policy);

if (!a.equals(b)) {
    throw new AssertionError("Candidates diverge");
}
```

This shines during refactoring: it catches inputs where two paths drift apart.

### 11.1. Seeded Input Generation

```java
Random random = new Random(2026L);
```

Generate line counts, unit prices, quantities, and discounts across valid bounds. On failure, log:

- Seed and iteration.
- Exact input.
- Outcome A and Outcome B.
- Hand-calculated expected result if an oracle case.
- Runtime/test configuration if relevant.

Fixed seeds give **reproducibility**; diverse generators plus edge cases give **broad coverage**.

### 11.2. Small Counterexamples Are Worth More

If a bug appears when gross = 10 cents at 10% off, shrinking a 200-line input down to two 5-cent lines exposes the **per-line vs. gross rounding** defect immediately.

Property-based frameworks offer *shrinking*, provided generators preserve invariants like positive quantities and valid bounds.

### 11.3. Mutation Testing Evaluates Test Strength

Deliberately inject faults:

- Change `quantity > 0` to `quantity >= 0`.
- Replace `Math.addExact` with plain `+`.
- Compute discount per line instead of on gross.
- Remove defensive copies.
- Change `percent > 100` to `percent >= 100`.

If tests pass despite a mutant, there may be a gap. **Mutation score is not the sole metric of quality**, since it depends on mutation operators and domain priorities.

## 12. Testing Immutability, Aliasing, and Non-Interference

A pure function must not only return the right number: it must not mutate any data observable by the caller.

### 12.1. Defensive Copying at Boundaries

```java
record Order(String id, List<LineItem> lines) {
    Order {
        Objects.requireNonNull(id);
        lines = List.copyOf(lines);
    }
}
```

`List.copyOf` creates a list disallowing mutation through the returned view and rejecting null elements. It **does not deep-copy elements**. Here `LineItem` is a record holding only `String` and primitives, so elements are value-stable.

### 12.2. Never Assume `record` Grants Deep Immutability

If a record holds `List<MutableLine>`, callers can mutate `MutableLine` via another alias. Add deeper defensive copies or replace mutable elements with immutable value objects.

### 12.3. Non-Interference Test

```java
List<LineItem> external = new ArrayList<>(List.of(
    new LineItem("BOOK", 12_000, 2),
    new LineItem("PEN", 6_000, 1)
));

Order order = new Order("ord-1", external);
external.clear();

if (order.lines().size() != 2) {
    throw new AssertionError("Order did not snapshot list");
}
```

When testing `quoteWithLoop` and `quoteWithStream`, also assert `order.lines()` stays untouched with identical contents.

### 12.4. Closures and Callbacks Can Break Purity

If an external mapper logs, updates globals, or reads the clock, a seemingly pure pipeline ceases to be pure. Reviews must check **actual call paths**, not just `Function<T,R>` signatures.

## 13. Evaluating Errors and Effects at the Service Level

Even with a spotless pure pricing core, real services involve:

- Repositories reading prices from databases.
- External pricing services.
- Clocks or dynamic configurations.
- Caches.
- Receipt persistence.
- Emails or domain events.
- Transactions and retries.

These live in the **imperative shell** and need matching tests.

### 13.1. Separate Responsibilities via Data

```text
Shell: load Order + Policy snapshots
          ↓
Core: quote(Order, Policy) → Outcome
          ↓
Shell: persist / log / respond / outbox
```

The core returns a **typed `Outcome`**, never calling `repository.save` or `email.send` mid-calculation.

### 13.2. Core Tests and Shell Tests Answer Different Questions

| Test layer | Question |
| --- | --- |
| Core unit test | Does this input compute the right fee and discount? |
| Shell unit test | Does rejection prevent committing? |
| DB integration test | Do transaction rollbacks and unique constraints work? |
| Concurrency test | Do two concurrent writes on one version lose updates? |
| Delivery integration test | Are retries/outbox observable without dropping intent? |
| Load test | Under concurrent traffic, do SLAs and resources hold? |

Never infer from “pure core passes unit tests” that system transactions and delivery guarantees are sound.

### 13.3. Idempotency and Snapshots

If a request arrives twice, `Outcome.equals` does not stop double DB writes. The shell must handle request IDs, transactions, and committed state. Replay policies must also decide whether to **return the prior stored result or recompute from a fresh snapshot**.

### 13.4. Risks That Cannot Be Traded for a Few Milliseconds

If an approach risks double-charging or leaking sensitive data in logs, minor speed gains never justify it. These belong to **hard gates**, not weighted averages trading speed against correctness.

## 14. Choose Execution Metrics from Goals, Not Available Tools

Different goals require observing different metrics for the same design:

| Goal | Metrics to observe |
| --- | --- |
| Speed of quoting function | `ns/op` or `µs/op` in benchmarks |
| Allocation cost | `B/op`, allocation rate, GC profile |
| Batch job over millions of rows | Wall-clock completion, CPU, peak heap |
| Web service under load | Throughput, p50/p95/p99 latency, error rate |
| Resource constraints | CPU quota, peak memory, GC pauses |
| Modifiability | Time to implement changes, regressions, mentoring friction |
| Debuggability | Time to reproduce and isolate controlled incidents |

You cannot answer “does the API meet p95?” from a `mapToLong` microbenchmark.

### 14.1. Report Measurements with Units and Conditions

Never write:

```text
Streams are 23% faster.
```

without stating which JDK, input size, iteration count, warmup, variance, and workload were measured.

A credible measurement log captures:

```text
environment: JDK vendor/version, flags, CPU quota, heap
workload   : N lines, percent distribution, object layout
measurement: tool, warmup, forks, iterations, unit
result     : average + error/variation or relevant percentiles
decision   : threshold and business target
```

### 14.2. Calculating Speedup

Across identical timing measurements:

\[
speedup = \frac{T_{\text{baseline}}}{T_{\text{candidate}}}
\]

**Hypothetical illustration (not real measurements):** baseline 10 ms, candidate 8 ms gives a speedup of `1.25×`. That is only a ratio; variance and workload representativeness still matter.

### 14.3. Speed and Allocations Can Trade Off

One candidate can run faster on tiny inputs while allocating more objects and triggering heavier GC under sustained load. Inspect **the application's real hot paths**, not a lone isolated average.

## 15. Common JVM Benchmarking Pitfalls

Java involves JIT compilation, class loading, inlining, escape analysis, GC, and runtime optimizations.

### 15.1. One `System.nanoTime()` Call Is Not Enough

```java
long start = System.nanoTime();
Outcome result = quoteWithLoop(order, policy);
long elapsedNanos = System.nanoTime() - start;
```

This helps rough local investigation, yet gets distorted by warmup, clock resolution, OS scheduling, GC, dead-code elimination, and tiny inputs.

### 15.2. JMH Fits Microbenchmarks Better

**JMH (Java Microbenchmark Harness)** manages warmup, measurement iterations, forks, proper result consumption (`Blackhole`/returns), and statistical summaries. Even so, JMH cannot make an unrealistic synthetic workload reflect production.

### 15.3. Never Benchmark Different Workloads

- A validates fully, B skips validation: unfair.
- A uses exact `long`, B wraps silently: different contracts.
- A discounts on gross, B discounts per line: different business rules.
- A processes 1,000 rows, B processes 100 rows: different inputs.
- A is JIT-warmed, B runs cold: different conditions.

### 15.4. Terminal Operations and Lazy Evaluation

A declared Stream pipeline has not executed yet. Measuring:

```java
Stream<Long> pipeline = values.stream().map(this::expensive);
```

does not measure mapping work. Certain terminals can also elide intermediate work that does not affect results — e.g., `count()` on a `SIZED` source may skip calling mappers. Ensure results are genuinely consumed.

### 15.5. Single-Request Load Differs from High Concurrency

A faster quoting function in JMH may leave API p99 unchanged when DB, network, or locks dominate total time. This is **Amdahl's Law** in practice: optimizing a small fraction yields limited end-to-end gain.

## 16. Designing Reproducible, Diagnostic Experiments

A sound experiment **holds unrelated variables constant**.

### 16.1. Workload Matrix

| Axis | Examples |
| --- | --- |
| Size `N` | 1, 10, 100, 1,000, 10,000 lines |
| Magnitudes | 0, small, near safe bounds |
| Discount | 0%, 10%, 100% |
| Distribution | Uniform, few huge lines |
| Data layout | Immutable `List`, identical object structures |
| Execution path | Loop, Stream, optional Parallel after proving laws |
| Environment | JDK, CPU quota, heap, GC |
| External load | Single job vs. concurrent requests |

Not every combination needs immediate benchmarking. Start with **decision-representative combinations**, then zoom in around crossover points.

### 16.2. Verify Correctness Before Measuring

Before benchmarking, run:

- Hand-calculated oracles.
- Error and overflow tests.
- Non-interference tests.
- Property/differential tests.
- Checks that implementation variants obey identical policies.

If a benchmark shows a candidate is faster while failing tests, speed cannot justify selecting it.

### 16.3. Record Environment Details

Template:

```text
Benchmark version:
Git revision:
JDK version/vendor:
CPU availability/quota:
Heap/GC settings:
Input generator & seed:
Warmup:
Measurement iterations:
Forks:
Metric unit:
Observed result + variation:
```

Never populate these fields with guessed numbers when measurements have not been run.

### 16.4. Repeatability Matters More Than One Win

If option A wins one run yet loses across subsequent noisy runs, there is no reliable evidence of superiority. Inspect variance, distributions, and realistic load rather than cherry-picking best runs.

## 17. Evaluating Readability, Modifiability, and Team Understanding

Not every quality metric is measured in microseconds.

A team with mixed FP familiarity might find:

- Pure loops easy to step through with breakpoints.
- Short Streams easy to read with familiar `map`/`filter`/`reduce`.
- `Result`/`flatMap` reduces boilerplate across many error branches.
- Custom Functor/Monad abstractions raise onboarding costs without solid documentation.
- Immutable data and clean I/O boundaries help both OOP and FP developers test logic more easily.

### 17.1. Test with Concrete Maintenance Tasks

Ask someone who did not write the original code to:

1. Explain the discount formula and overflow rules.
2. Add a 20,000-cent maximum discount cap under a new contract.
3. Spot an off-by-one bug changing `>` to `>=` at a boundary.
4. Add a negative-price error case.
5. Identify where logging belongs for an infrastructure outage.

Measure **completion accuracy and mistakes made**, not merely which syntax they “liked better”.

### 17.2. Reduce Bias and Never Rank People

- Group context by experience without labeling personal ability.
- Counterbalance presentation order (A/B).
- Use tasks of matched difficulty so the second option doesn't benefit from remembering answers.
- Provide identical IDEs, docs, and reading time.
- Collect qualitative feedback on friction points and missing docs.

The aim is **improving code and processes**, not turning a small study into individual KPIs.

### 17.3. Brevity Is Not a Sufficient Maintainability Metric

A one-line expression can hide tricky state; a clearly named 20-line function can be safer to change. Evaluate **comprehension time and modification risk per task**, not `LOC` or helper counts.

### 17.4. When Does an Abstraction Earn Its Keep?

A helper or combinator should have concrete justification:

- Encapsulates a repeated invariant.
- Eliminates duplicated error-handling logic.
- Improves domain naming and shared APIs.
- Has tests verifying abstraction laws.
- Is documented and maintainable by multiple team members.

Never turn a small problem into an abstract library just to appear “more functional”.

## 18. Scorecards, Decision Gates, and Decision Records

After passing hard gates, a scorecard helps structure discussion.

### 18.1. Illustrative Rubric (Purely Hypothetical Scores)

| Criterion | Weight | Pure Loop | Pure Stream |
| --- | ---: | ---: | ---: |
| Ease of verifying model & editing rules | 30% | 5 | 5 |
| Cost of common changes | 20% | 4 | 4 |
| Current team debugging ease | 15% | 5 | 3 |
| Familiarity / onboarding | 15% | 5 | 3 |
| Hypothetical performance outcome | 10% | 3 | 3 |
| Codebase consistency | 10% | 4 | 4 |

On a 1–5 scale:

\[
Score = \sum_i(weight_i\times rating_i)
\]

\[
Score_{\text{loop}}=4.50,\quad Score_{\text{stream}}=3.90
\]

**This is purely an arithmetic example**, reflecting no real team or JVM benchmark. If a team is fluent in Streams, or real benchmarks and domain traits differ, scores change accordingly.

### 18.2. Never Use Scores to Approve a Broken Candidate

If Stream accidentally skips negative-price validation, it **fails the accuracy gate**, even if a weighted table still gives 4.9/5. Fix and re-evaluate; never trade error safety for speed points.

### 18.3. Minimal Decision Record

```text
Decision ID:
Evaluation date:
Context and goal:
Candidates:
Data model and invariants:
Hard gates verified:
Oracle cases and tests:
Benchmark method / environment:
Metrics and variance:
Readability and operability:
Accepted trade-offs:
Unverified assumptions:
Chosen option and rationale:
Re-evaluation triggers:
Owner:
```

### 18.4. Re-Evaluation Triggers

Today's right decision may expire when:

- Data volume grows 100×.
- Discount rules grow significantly more complex.
- The service moves to tighter CPU quotas.
- Team skills, conventions, or frameworks shift.
- p95 SLAs are breached.
- A new bug exposes missing invariants or error cases.

Writing **triggers** upfront turns decisions into accountable engineering hypotheses rather than permanent dogma.

## 19. Complete Java 17+ Program to Self-Evaluate Two Implementations

Save the code below as `DesignSelfEvaluationDemo.java`. The program:

- Uses `record` for inputs and outputs.
- Copies input lists with `List.copyOf`.
- Uses typed `Outcome` for success and errors.
- Implements both `quoteWithLoop` and `quoteWithStream` under identical contracts.
- Runs hand-computed oracles, boundary tests, overflow tests, non-interference tests, properties, and seeded differential checks.
- **Does not benchmark timing inside `main`**, because tiny-input checks are never valid performance evidence.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.Random;

public class DesignSelfEvaluationDemo {

    record LineItem(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        LineItem {
            Objects.requireNonNull(sku, "sku");
        }
    }

    record Order(
        String id,
        List<LineItem> lines
    ) {
        Order {
            Objects.requireNonNull(id, "id");
            lines = List.copyOf(lines);
        }
    }

    record DiscountPolicy(int discountPercent) {}

    record Quote(
        String orderId,
        long grossCents,
        long discountCents,
        long payableCents
    ) {}

    enum ErrorCode {
        INVALID_ORDER,
        EMPTY_ORDER,
        INVALID_POLICY,
        INVALID_LINE,
        OVERFLOW
    }

    sealed interface Outcome permits Success, Failure {}

    record Success(Quote quote) implements Outcome {}

    record Failure(ErrorCode code) implements Outcome {}

    // Depends solely on passed-in values.
    static Optional<ErrorCode> validate(
        Order order,
        DiscountPolicy policy
    ) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(policy, "policy");

        if (order.id().isBlank()) {
            return Optional.of(ErrorCode.INVALID_ORDER);
        }

        if (order.lines().isEmpty()) {
            return Optional.of(ErrorCode.EMPTY_ORDER);
        }

        int percent = policy.discountPercent();

        if (percent < 0 || percent > 100) {
            return Optional.of(ErrorCode.INVALID_POLICY);
        }

        for (LineItem item : order.lines()) {
            if (item.sku().isBlank()
                || item.unitPriceCents() < 0
                || item.quantity() <= 0) {
                return Optional.of(ErrorCode.INVALID_LINE);
            }
        }

        return Optional.empty();
    }

    static Outcome finishQuote(
        Order order,
        DiscountPolicy policy,
        long gross
    ) {
        long scaled = Math.multiplyExact(
            gross,
            (long) policy.discountPercent()
        );

        long discount = scaled / 100L;
        long payable = Math.subtractExact(gross, discount);

        return new Success(new Quote(
            order.id(),
            gross,
            discount,
            payable
        ));
    }

    // A: loop with local accumulator.
    static Outcome quoteWithLoop(
        Order order,
        DiscountPolicy policy
    ) {
        Optional<ErrorCode> problem = validate(order, policy);

        if (problem.isPresent()) {
            return new Failure(problem.orElseThrow());
        }

        try {
            long gross = 0L;

            for (LineItem item : order.lines()) {
                long lineTotal = Math.multiplyExact(
                    item.unitPriceCents(),
                    (long) item.quantity()
                );

                gross = Math.addExact(gross, lineTotal);
            }

            return finishQuote(order, policy, gross);
        } catch (ArithmeticException overflow) {
            return new Failure(ErrorCode.OVERFLOW);
        }
    }

    // B: Stream sharing validation and finish.
    static Outcome quoteWithStream(
        Order order,
        DiscountPolicy policy
    ) {
        Optional<ErrorCode> problem = validate(order, policy);

        if (problem.isPresent()) {
            return new Failure(problem.orElseThrow());
        }

        try {
            long gross = order.lines().stream()
                .mapToLong(item -> Math.multiplyExact(
                    item.unitPriceCents(),
                    (long) item.quantity()
                ))
                .reduce(0L, Math::addExact);

            return finishQuote(order, policy, gross);
        } catch (ArithmeticException overflow) {
            return new Failure(ErrorCode.OVERFLOW);
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void checkBoth(
        Order order,
        DiscountPolicy policy,
        Outcome expected
    ) {
        Outcome loop = quoteWithLoop(order, policy);
        Outcome stream = quoteWithStream(order, policy);

        check(loop.equals(expected),
            "Loop: expected " + expected + ", got " + loop);
        check(stream.equals(expected),
            "Stream: expected " + expected + ", got " + stream);
    }

    static void checkProperties(Outcome outcome) {
        if (outcome instanceof Success success) {
            Quote q = success.quote();

            check(q.grossCents() >= 0L, "Negative gross");
            check(q.discountCents() >= 0L, "Negative discount");
            check(q.payableCents() >= 0L, "Negative payable");

            check(q.discountCents() <= q.grossCents(),
                "Discount exceeds gross");

            check(Math.addExact(
                q.discountCents(),
                q.payableCents()
            ) == q.grossCents(), "Sum invariant broken");
        }
    }

    public static void main(String[] args) {
        List<LineItem> external = new ArrayList<>(List.of(
            new LineItem("BOOK", 12_000L, 2),
            new LineItem("PEN", 6_000L, 1)
        ));

        Order baseline = new Order("ord-1", external);
        DiscountPolicy tenPercent = new DiscountPolicy(10);

        // Hand-computed oracle from specs, not from implementation.
        Outcome expected = new Success(
            new Quote("ord-1", 30_000L, 3_000L, 27_000L)
        );

        checkBoth(baseline, tenPercent, expected);

        // Verify input copy: mutating caller list does not alter Order.
        external.clear();

        check(baseline.lines().size() == 2,
            "Order did not snapshot input list");

        checkBoth(baseline, tenPercent, expected);

        // Discount and rounding boundaries.
        checkBoth(
            new Order("zero", List.of(
                new LineItem("A", 0L, 2)
            )),
            tenPercent,
            new Success(new Quote("zero", 0L, 0L, 0L))
        );

        checkBoth(
            new Order("round", List.of(
                new LineItem("A", 5L, 1),
                new LineItem("B", 5L, 1)
            )),
            tenPercent,
            new Success(new Quote("round", 10L, 1L, 9L))
        );

        checkBoth(
            new Order("all", List.of(
                new LineItem("A", 100L, 2)
            )),
            new DiscountPolicy(100),
            new Success(new Quote("all", 200L, 200L, 0L))
        );

        // Invalid cases.
        checkBoth(
            new Order("", List.of(
                new LineItem("A", 10L, 1)
            )),
            tenPercent,
            new Failure(ErrorCode.INVALID_ORDER)
        );

        checkBoth(
            new Order("empty", List.of()),
            tenPercent,
            new Failure(ErrorCode.EMPTY_ORDER)
        );

        checkBoth(
            baseline,
            new DiscountPolicy(101),
            new Failure(ErrorCode.INVALID_POLICY)
        );

        checkBoth(
            new Order("bad", List.of(
                new LineItem("A", -1L, 1)
            )),
            tenPercent,
            new Failure(ErrorCode.INVALID_LINE)
        );

        checkBoth(
            new Order("overflow-line", List.of(
                new LineItem("A", Long.MAX_VALUE, 2)
            )),
            tenPercent,
            new Failure(ErrorCode.OVERFLOW)
        );

        checkBoth(
            new Order("overflow-sum", List.of(
                new LineItem("A", Long.MAX_VALUE, 1),
                new LineItem("B", 1L, 1)
            )),
            tenPercent,
            new Failure(ErrorCode.OVERFLOW)
        );

        checkBoth(
            new Order("overflow-discount", List.of(
                new LineItem("A", Long.MAX_VALUE, 1)
            )),
            tenPercent,
            new Failure(ErrorCode.OVERFLOW)
        );

        // Fixed seed: compare both implementations and properties.
        Random random = new Random(2026L);

        for (int round = 0; round < 1_000; round++) {
            int count = random.nextInt(1, 21);
            List<LineItem> lines = new ArrayList<>();

            for (int i = 0; i < count; i++) {
                lines.add(new LineItem(
                    "SKU-" + i,
                    random.nextInt(0, 5_001),
                    random.nextInt(1, 9)
                ));
            }

            Order order = new Order("rnd-" + round, lines);
            DiscountPolicy policy =
                new DiscountPolicy(random.nextInt(0, 101));

            Outcome loop = quoteWithLoop(order, policy);
            Outcome stream = quoteWithStream(order, policy);

            check(loop.equals(stream),
                "Differential failed at round " + round
                + ": " + order);

            checkProperties(loop);
            checkProperties(stream);

            // Determinism on identical input.
            check(loop.equals(quoteWithLoop(order, policy)),
                "Loop not deterministic");
        }

        System.out.println(
            "PASS: model, oracle, errors, properties, differential"
        );
        System.out.println(expected);
    }
}
```

Expected output:

```text
PASS: model, oracle, errors, properties, differential
Success[quote=Quote[orderId=ord-1, grossCents=30000, discountCents=3000, payableCents=27000]]
```

### 19.1. What This Self-Evaluation Verified

- **Model:** typed `Order`, `LineItem`, `Policy`, `Quote`, and `ErrorCode`.
- **Oracle:** hand-computed quote independent of implementation.
- **Boundaries:** 0, 100%, small gross rounding, order errors, line errors, overflow.
- **Purity:** no DB/clock/network calls, local accumulators only.
- **Defensive copying:** mutating caller's list leaves `Order` unchanged.
- **Differential tests:** two candidates run on fixed-seed random inputs.
- **Properties:** gross/discount/payable bounds and reconciliation identity.
- **No conflation with performance:** `ns/op` and `B/op` remain unmeasured here.

### 19.2. Why Further QA and Tests Are Still Required

- Random generator used small numbers; may miss edge bugs near `long` extremes.
- Both implementations **share `validate` and `finish`**: a bug in shared helpers escapes differential testing.
- One thousand passing random inputs do not prove correctness for all inputs.
- No tests for transactions, emails, or payments; those live outside the pure core.
- No production benchmarks; a self-check program cannot claim which option is faster.

### 19.3. Applying a New Rule to Re-Evaluate the Design

Suppose a new rule caps discount at `20,000` cents. Before editing code:

1. Clarify whether discount computes percentage then caps, or caps per line.
2. Write expected values for gross 100,000 at 50% and values right at the cap.
3. Keep validation and numeric policy identical across both options.
4. Update one pure helper in `finishQuote` or extract a clearly named helper.
5. Re-run oracle and property tests; update properties if needed.
6. Assess review effort, not just diff line counts.

### 19.4. Beware Shared Helper Blind Spots

Sharing `validate`/`finishQuote` keeps loop vs. Stream comparisons fair on **accumulation cost**, yet makes bugs inside shared helpers **invisible to differential tests**. That is why independent oracles and boundary tests remain indispensable alongside A-vs-B comparison.

## 20. Illustrative JMH Benchmark and Interpretation

The class below is a **separate** example for projects with JMH configured. It does not belong inside section 19's demo file and will not compile with plain `javac` without JMH dependencies.

```java
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class QuoteDesignBenchmark {

    @Param({"10", "100", "10000"})
    public int size;

    private DesignSelfEvaluationDemo.Order order;
    private DesignSelfEvaluationDemo.DiscountPolicy policy;

    @Setup(Level.Trial)
    public void setup() {
        List<DesignSelfEvaluationDemo.LineItem> lines =
            IntStream.range(0, size)
                .mapToObj(i ->
                    new DesignSelfEvaluationDemo.LineItem(
                        "SKU-" + i,
                        100L + (i % 17),
                        1 + (i % 3)
                    )
                )
                .toList();

        order = new DesignSelfEvaluationDemo.Order(
            "bench", lines
        );

        policy = new DesignSelfEvaluationDemo.DiscountPolicy(10);
    }

    @Benchmark
    public DesignSelfEvaluationDemo.Outcome loop() {
        return DesignSelfEvaluationDemo.quoteWithLoop(
            order, policy
        );
    }

    @Benchmark
    public DesignSelfEvaluationDemo.Outcome stream() {
        return DesignSelfEvaluationDemo.quoteWithStream(
            order, policy
        );
    }
}
```

### 20.1. Reading This Benchmark Properly

- `@Param` varies line count `N` while keeping the same data formula.
- `@Setup` builds inputs outside timed regions at `Trial` level.
- Both methods return `Outcome` so JMH consumes results.
- `@Warmup`, `@Measurement`, and `@Fork` give far steadier readings than one stopwatch loop.
- It measures **the full call (validate + sum gross + finish)**, not `reduce` in isolation.

You cannot tell from benchmark source alone whether A or B runs faster. Execute the harness and record metrics with units.

### 20.2. Additional Measurements Worth Considering

- Allocation rate / `B/op` via JMH profilers when configured.
- CPU and GC behavior under concurrent requests.
- End-to-end API throughput and p95/p99 latency.
- Representative distributions of `N` and values.
- Cost of adding new validation rules.

### 20.3. Match the Candidate to the Real Workload

If requests average 3 lines, a benchmark at `N=10000` is unrepresentative. If a batch job processes large arrays with zero HTTP calls, core microbenchmarks matter more than web load tests.

Do not jump straight to **`parallelStream`** from microbenchmarks: associativity, split/merge overhead, and contention are separate issues. For non-negative amounts with overflow checks and bounded totals, valid merge trees agree in value, yet you must still test within that domain and measure real speedup.

### 20.4. Report Results Without Fabricating Numbers

Template for recording metrics **after actually running**:

| N | Loop, µs/op | Stream, µs/op | Variation | B/op | Assessment |
| ---: | ---: | ---: | ---: | ---: | --- |
| 10 | Not measured | Not measured | Not measured | Not measured | Inconclusive |
| 100 | Not measured | Not measured | Not measured | Not measured | Inconclusive |
| 10,000 | Not measured | Not measured | Not measured | Not measured | Inconclusive |

If unable to benchmark within a sprint, note that gap in the decision record and pick the conservative option based on correctness and maintainability; **never fill missing gaps with invented numbers**.

## 21. Common Misconceptions in Design Self-Evaluation

1. **“Code using lots of `map`/`flatMap` must be well-designed.”** False: inspect the model and actual behavior.
2. **“A loop with a local `sum` variable isn't pure.”** False if there are no observable side effects.
3. **“Records make every nested collection deeply immutable.”** False: defensive copies and element control are still needed.
4. **“Type-safe design guarantees right business logic.”** No: `long` does not prevent unit mix-ups or wrong rounding policies.
5. **“Normal valid inputs pass, so skip boundary tests.”** False: overflow, zero, and thresholds catch crucial bugs.
6. **“Two implementations returning identical values means both are right.”** False: both can share the same bug or faulty helper.
7. **“An oracle is just the legacy implementation's output.”** Insufficient: legacy code may carry bugs.
8. **“Property-based tests completely replace hand-calculated expectations.”** No: invariants can hold even on wrong formulas.
9. **“A thousand random cases prove the entire integer domain.”** No: generator distributions and boundaries matter.
10. **“Adding `@Benchmark` means we have performance data.”** No: run JMH and record environments and results.
11. **“One `System.nanoTime()` check is enough to pick a design.”** No: warmup, JIT, GC, and noise distort it.
12. **“`count()` always executes every Stream mapper.”** No: sized sources can optimize away intermediate steps.
13. **“Fewer allocations always yield lower end-to-end latency.”** Not necessarily: CPU, DB, network, and scheduling all contribute.
14. **“Faster at 10,000 rows means faster at 10 rows.”** No: crossover points can invert rankings.
15. **“Good JMH numbers mean DB transactions are safe.”** No: integration and concurrency tests are still essential.
16. **“A high rubric score offsets security or monetary bugs.”** No: hard gates cannot be compensated.
17. **“Decimal rubric scores mean objectivity.”** No: scores require concrete observations and stated assumptions.
18. **“A design decision stays right forever.”** No: data, teams, and infrastructure evolve.
19. **“A pure core means logs and traces aren't needed.”** No: the shell still needs observability.
20. **“Logging inside a pure mapper is harmless for debugging.”** False: it performs I/O and affects cost and security.
21. **“Swallow overflow exceptions and return `0`.”** Wrong unless the contract explicitly assigns meaning to `0`.
22. **“Use `double` for money because it is short and fast.”** Not by default; follow exact monetary precision policies.
23. **“Per-line discounts summed always equal discounting on gross.”** False when rounding applies.
24. **“A benchmark comparing different inputs is fair if element counts match.”** False: value distributions and branch frequencies also matter.
25. **“Picking the hardest abstraction helps the team grow.”** Not automatically: weigh real need and learning plans.
26. **“Maintainability equals LOC.”** No: bug fixes, contract clarity, operability, and regressions count.
27. **“Environment details aren't needed because speedup formulas don't change.”** False: real speedups vary by CPU, JVM, and workload.
28. **“Parallelism is always the next optimization step.”** No: overhead, memory, and reduction laws impose prerequisites.
29. **“Hypothetical numbers in teaching tables can be cited as empirical benchmarks.”** No: distinguish illustrations from real measurements.
30. **“Self-evaluation ends once an option is selected.”** No: track triggers and re-evaluate when conditions shift.

## 22. Practice Exercises

**Exercise 1 — Three Evidence Sources.** Give one example each of model evidence, test evidence, and runtime metric evidence for the quoting feature. Why is one source alone insufficient?

**Exercise 2 — Hard Gates.** A Stream candidate runs 20% faster yet silently overflows `long` on large orders. Can it win via a high scorecard? Explain.

**Exercise 3 — Data Model.** Write `Order`, `LineItem`, `DiscountPolicy`, and `Quote` types with at least four invariants. Mark where defensive copies belong.

**Exercise 4 — Hand Calculation.** BOOK costs 12,000, qty 2; PEN costs 6,000, qty 1; discount 10%. Compute gross, discount, and payable.

**Exercise 5 — Rounding.** Two lines at 5 cents each, 10% discount. Compute discount on gross vs. per line then summed. How do they differ?

**Exercise 6 — Overflow.** With `unitPriceCents=Long.MAX_VALUE` and quantity `2`, what is the expected outcome? Propose an arithmetic option if the product must support wider values.

**Exercise 7 — Alternative Implementations.** Write loop and Stream versions computing gross with exact arithmetic. Why not use Stream's result as the sole oracle for the loop?

**Exercise 8 — Failure Domain Testing.** Write expected outcomes for blank order ID, empty list, quantity `0`, negative unit price, and 101% discount.

**Exercise 9 — Invariants.** Write three property assertions for `Success(Quote)`. Which properties do not apply when the outcome is `Failure`?

**Exercise 10 — Metamorphic.** Swap two valid order lines: which quote fields stay invariant? When is this property invalid?

**Exercise 11 — Differential.** Run two versions on identical seeded random lists. When divergence occurs, what details must be logged to reproduce it?

**Exercise 12 — Mutation Testing.** Propose two mutants of validation/discount logic and the tests that catch each.

**Exercise 13 — Aliasing.** `Order` contains `List<LineItem>`. Why does `List.copyOf` help? If `LineItem` held a mutable list, what else would be needed?

**Exercise 14 — Side-Effect Boundary.** A service computes `Quote`, writes DB, and sends email in one method. Propose a functional-core/imperative-shell split and how to test each layer.

**Exercise 15 — Benchmarking.** Why is a single `nanoTime` measurement on an unwarmed JDK insufficient? State the roles of JMH forks, warmup, and measurement iterations.

**Exercise 16 — Interpreting Results.** In a hypothetical run, loop takes 10 ms and Stream takes 8 ms. Compute speedup; what extra evidence is needed before changing production?

**Exercise 17 — Multi-Objective Performance.** One option reduces `ns/op` while noticeably increasing `B/op`. What must you monitor in long-running or high-concurrency environments?

**Exercise 18 — Team Maintainability.** Design a small study comparing comprehension and rule-editing ease between loop and Stream versions without ranking individuals.

**Exercise 19 — Rubric Math.** Using the hypothetical scores and weights in section 18, compute both weighted totals. Why must they never be treated as measured data?

**Exercise 20 — ADR.** Draft a brief decision record with candidates, hard gates, tests, unmeasured benchmark status, and re-evaluation triggers.

**Exercise 21 — Reviewing Metric Claims.** A report claims “Stream is always 2× faster” while omitting JDK, `N`, variance, and seeds. Which fields will you demand?

**Exercise 22 — Capstone.** A project processes one million transactions requiring strict ordering, zero duplicate writes, low p95 latency, and frequent policy updates. Build an evaluation plan covering model, tests, runtime metrics, hard gates, and rollout.

### Answer Guidelines

- **Exercise 1:** Model: `payable = gross - discount`; test: BOOK/PEN yields `27000`; runtime: latency and allocations on identical workloads. Each answers a different question.
- **Exercise 2:** No. Silent overflow violates contract; fix or change numeric representation before evaluating speed.
- **Exercise 3:** Records for values; `Order` uses `List.copyOf`, non-blank `sku`/`id`, positive quantity, non-negative price, percent 0–100, no overflow.
- **Exercise 4:** Gross 30,000, discount 3,000, payable 27,000 cents.
- **Exercise 5:** On gross 10 cents: discount 1; per line 5 cents: 0 each, total 0; two distinct policies.
- **Exercise 6:** `Failure(OVERFLOW)` with `Math.multiplyExact`; switch to `BigInteger` or explicit domain limits per spec.
- **Exercise 7:** Loop accumulates with `Math.addExact`, Stream uses `mapToLong(...).reduce(0L, Math::addExact)`; independent oracle needed because both could share bugs.
- **Exercise 8:** Respectively: `INVALID_ORDER`, `EMPTY_ORDER`, `INVALID_LINE`, `INVALID_LINE`, `INVALID_POLICY`.
- **Exercise 9:** `gross ≥ 0`, `0 ≤ discount ≤ gross`, `payable + discount = gross`; arithmetic assertions do not apply to `Failure`.
- **Exercise 10:** Gross, discount, and payable stay invariant under order-independent contracts; inapplicable when sequence-dependent promos exist.
- **Exercise 11:** Seed, round, order input, policy, each candidate's outcome, relevant environment info.
- **Exercise 12:** Change `quantity <= 0` to `quantity < 0`: caught by `quantity = 0`; change gross rounding to per-line: caught by two 5-cent lines.
- **Exercise 13:** Isolates list structure from caller; for mutable elements, copy deeper or convert to immutable value objects.
- **Exercise 14:** Shell loads/persists/emails; core `quote(Order,Policy) → Outcome`; unit-test core, test shell with fake ports, integration-test transactions/emails.
- **Exercise 15:** JIT, GC, and scheduling skew one-off timings; JMH stabilizes warmup, sample counts, and JVM forks.
- **Exercise 16:** Speedup `10/8 = 1.25×`; still need variance, repeated benchmarks, production-like conditions, and correctness/maintainability verification.
- **Exercise 17:** Measure allocation rate, GC pauses, peak heap, p95/p99, throughput, and CPU under sustained load.
- **Exercise 18:** Identical domain/tests, swap A/B order, comprehension/edit/debug tasks, qualitative feedback, no personal KPIs.
- **Exercise 19:** Hypothetical totals `Loop = 4.50` and `Stream = 3.90`; purely illustrating weighted sums.
- **Exercise 20:** Record context, candidates, gate/test evidence, benchmark “not measured”, assumptions, and N/SLA/team triggers.
- **Exercise 21:** Request JDK vendor/version, JVM flags, CPU, heap, GC, `N`, input distribution, warmup, forks, iterations, units, variance, and benchmark source.
- **Exercise 22:** Model ordering/idempotency/transactions, oracle + concurrency + delivery tests, measure p95/throughput/CPU/GC, enforce zero data loss/duplication gates, roll out with canary/rollback/ADR.

## Conclusion

**Self-evaluating a design is an evidence-building process, not choosing a programming style by intuition.** Explicit models specify inputs, outputs, invariants, and effect boundaries; tests verify contracts via hand-computed examples, boundary cases, properties, and differential runs; execution metrics reveal costs on meaningful workloads. **No single form of evidence replaces the other two.**

In Functional Programming, pure functions, immutable data, composition, `Result`, and algebraic laws shrink the reasoning surface and boost testability — when applied to the right domain. Yet **loops with local accumulators can still be pure**, Streams carry overhead, Functor/Monad do not automatically make code maintainable, and benchmarks are meaningless if semantics diverge.

A mature decision **clears correctness and safety gates first**, then documents trade-offs in performance, resources, maintainability, and operations. Finally, record **measured data, test limits, and re-evaluation triggers** so designs evolve cleanly alongside products, data, and teams.
