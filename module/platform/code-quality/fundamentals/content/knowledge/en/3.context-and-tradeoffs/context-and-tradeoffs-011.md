# Avoiding Applying a Rigid Rule Set to Every Kind of Code

## Learning Objectives

After this lesson, you can:

1. Explain why the same design rule or coding style can be helpful in one context yet costly or risky in another.
2. Distinguish **core principles that must be protected** from **conventions and heuristics to apply flexibly**.
3. Evaluate trade-offs among correctness, understandability, modifiability, performance, safety, and development cost.
4. Select organization, testing, and review practices suited to business logic, integration code, hot-path performance code, one-off tools, and generated code.
5. Explain and document exceptions to shared conventions responsibly.

In the **CODE_QUALITY_FUNDAMENTALS** module, code quality is examined through the properties that determine whether source code is reliable, understandable, and changeable. A common mistake is turning advice like “functions should be as short as possible”, “never duplicate code”, “every class must have an interface”, or “test coverage must reach a fixed number” into universal mandates everywhere.

Such advice often captures useful experience, yet **its value depends on the task and risks the code handles**. The question is not whether a slogan is obeyed; the question is whether that decision helps or hinders actual quality.

## 1. Why Is There No Single Quality Formula for All Code?

Place four kinds of code side by side:

- **Order price calculation:** one wrong boundary condition can overcharge or undercharge customers. Correctness, testability, and explicit money representation are top priorities.
- **Large-data processing on a hot path:** one extra allocation can repeat millions of times. Correctness stays mandatory, yet measured performance can justify less abstract code.
- **One-off data migration script:** the goal is safe, verifiable, recoverable conversion. Designing for dozens of future extension options may add no value.
- **Tests describing business rules:** repeating a little setup data can make each test self-explanatory. Lumping everything into a generic helper sometimes obscures the meaning the test needs to convey.

All four still need accurate code that is clear enough to their maintainers. However, **priorities, lifespan, change frequency, incident cost, and verification methods** differ.

### Context-Defining Questions

| Question | Why does it matter? | Example |
| --- | --- | --- |
| What purpose does the code serve? | Identifies outcomes to protect | Billing, display, data sync, performance measurement |
| Who uses and maintains the code? | Shapes naming, docs, and structure | Multiple teams calling an API vs. one team owning an internal tool |
| How long will the code live? | Guides investment in extensibility and abstraction | Multi-year business flow vs. deployment-only migration |
| Where does the code change often? | Pinpoints what to isolate and what to keep simple | Monthly-changing promotion policies |
| What are the consequences if wrong? | Sets testing depth, safety checks, and monitoring | Display glitch vs. transferring wrong funds |
| Are there measurable limits? | Prevents optimizing by intuition | p99 latency, memory budget, query budget |
| Does it have external contracts? | Structural changes may break compatibility | Public APIs, persisted data, event schemas |

Merely saying “this is best practice” does not answer those questions. A technical decision must state the **risk to reduce**, **incurred cost**, and **evaluation evidence**.

## 2. Heuristics Are Decision Tools, Not Ends in Themselves

A helpful rule usually describes a sensible default. When context changes, check whether the original benefit still exists.

| Common advice | When is it valuable? | What can mechanical application cause? | Better question to ask |
| --- | --- | --- | --- |
| **Functions must be very short** | Function mixes responsibilities or confusing branches | Splitting a cohesive algorithm into tiny pass-through functions that break reading flow | Does the function have one clear purpose and can readers follow the flow? |
| **Don't Repeat Yourself (DRY)** | Multiple places truly share one rule and the same reason to change | Merging two coincidentally similar flows so changing one breaks the other | Is this shared business knowledge or merely syntactic similarity? |
| **Always create an interface per class** | Multiple real implementations, module boundaries, or clear swap needs | Adding extra indirection, empty names, and unneeded wiring | Does the interface express a stable contract or isolate a dependency? |
| **All data must be immutable** | State should not mutate, sharing needs safety, simpler reasoning needed | Repeatedly copying large structures inside hot loops with little payoff | Which invariant does immutability protect, and what is the allocation cost? |
| **Always use Streams** | Linear, readable data-transformation expressions | Tangled pipelines hard to debug or unnecessary allocations on hot paths | Does Stream or loop express intent clearer and meet measured performance? |
| **Catch every error locally** | Recovery action or contract translation belongs at that boundary | Swallowing exceptions, duplicate logging, or reporting false success | Which layer actually knows how to handle or add context to the error? |
| **Coverage must hit 100%** | Small, ultra-critical logic fully coverable | Tests execute lines without verifying behavior; integration checks ignored | Do tests catch critical bugs and boundary conditions? |
| **Never write comments** | Comments merely repeat code or went stale | Losing non-obvious business reasons, invariants, or key trade-offs | Does the comment explain “why” that syntax cannot state clearly? |
| **Everywhere must follow one architectural template** | Components share role and change requirements | Forcing small tasks or simple data through needless layers | Which parts truly share boundaries, contracts, and responsibilities? |

Some principles support one another: **KISS** (keep solutions sufficiently simple), **YAGNI** (don't build unneeded features yet), and **DRY** (avoid duplicating knowledge). Yet applying DRY by creating abstractions before requirements are clear can violate KISS and YAGNI. No single slogan can serve as an absolute arbiter in all cases.

## 3. Distinguishing Mandatory Standards from Flexible Choices

“Flexibility” must not mean arbitrarily ignoring all standards. There are at least two distinct groups:

**Group A — Conditions that must be met.** For example: calculations must match business contracts; access control must not be bypassed; secrets must not be leaked; committed API compatibility must not be broken without a migration plan; critical data operations must satisfy defined safety requirements. These are quality requirements or system constraints. Teams must meet them, even if implementations vary.

**Group B — How to implement to reach the goal.** Examples: function length limits, class count, package layout, Stream vs. loop, shared helper vs. inline clarity, comment style. These are engineering choices or conventions; exceptions can be accepted when justified and Group A remains satisfied.

An internal standard may be mandatory by project policy. Changing it should go through team consensus; developers should not bypass rules unilaterally. What to avoid is **equating a design preference with an eternal truth** and ignoring contrary evidence.

### Example of Review Communication

An unclear comment:

> This method is 35 lines long. Clean code says we must split it.

A better-grounded comment:

> This method validates requests, calculates pricing, and writes to the database. Testing pricing rules requires setting up a DB connection. Can we extract the price calculation from I/O so it can be tested independently with fewer side effects?

The second comment identifies **mixed responsibilities**, **observable consequences**, and a **direction for improvement**. If a 35-line method simply executes a linear algorithm with clear variable names, the conclusion might differ.

## 4. Same Standards, Different Kinds of Code Need Different Decisions

| Code type | Typical priorities | Suitable investment | What to avoid |
| --- | --- | --- | --- |
| **Core business logic** | Contract accuracy, verifiability, easy policy updates | Clear data models; boundary tests; isolating rules from I/O | Copying rules across channels; implicit conditions |
| **APIs and integration layers** | Compatibility, error handling, security, observability | Contract/integration tests, timeouts, semantically safe retries, clear error codes | Hiding errors; retrying unsafe ops and duplicating side effects |
| **High-performance hot paths** | Correct results, latency, resources | Profile/benchmark first; optimize bottlenecks; regression tests | Optimizing what “looks fast” at the expense of clarity without numbers |
| **Data migrations** | Safety, integrity, verifiability, recoverability | Dry runs, backups/checkpoints, count and invariant checks, logged outcomes | Focusing on reusable frameworks while ignoring partial-run failure states |
| **Tests and fixtures** | Clear intent, reliability, fast feedback | Meaningful test names; behavioral assertions; transparent fixtures | Over-generic helpers hiding key data; order-dependent tests |
| **Small internal tools** | Fit for purpose, safe within usage scope, just-enough editability | Simple interface, essential error checks, runbook docs | Mimicking large-system architecture for small, stable needs |
| **Generated code** | Matches source schema/contract, regenerates cleanly | Validate templates/schemas and outputs; edit at the source | Hand-editing generated files only to lose edits on regeneration |
| **Security or payment code** | Correctness, authorization, auditability, data protection | Strict boundary design, failure and abuse tests, deep reviews | Relaxing checks just for simplicity or speed |

These are **priorities for analysis**, not exemptions. One-off code can still corrupt entire datasets; high-performance code must still guard correctness and inputs; tests must still be trustworthy.

## 5. Java Example 1: DRY Does Not Mean Merging Similar-Looking Calculations

Suppose an application has two shipping fee policies:

- **Retail:** free if subtotal is at least 500,000 VND; otherwise 30,000 VND.
- **Wholesale:** 20,000 VND per package, with separate rules on package counts.

Both policies calculate a “shipping fee” yet have **different inputs and reasons to change**. Forcing them together with flags can make code hard to read:

~~~java
// Approach prone to accumulating branches as policies keep changing.
// Illustrates a design issue, not a recommended pattern.
BigDecimal shippingFee(
        BigDecimal subtotal,
        boolean wholesale,
        int packageCount,
        boolean priority) {

    if (wholesale) {
        BigDecimal base = new BigDecimal("20000")
                .multiply(BigDecimal.valueOf(packageCount));
        return priority ? base.multiply(new BigDecimal("2")) : base;
    }
    return subtotal.compareTo(new BigDecimal("500000")) >= 0
            ? BigDecimal.ZERO
            : new BigDecimal("30000");
}
~~~

A function like this easily grows **branches by sales channel, customer tier, location, and time**. Someone editing retail rules has to read unrelated wholesale branches. If the business context calls for two separate policies, express them directly:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

final class RetailShippingPolicy {
    private static final BigDecimal FREE_THRESHOLD =
            new BigDecimal("500000");
    private static final BigDecimal STANDARD_FEE =
            new BigDecimal("30000");

    BigDecimal fee(BigDecimal subtotal) {
        Objects.requireNonNull(subtotal, "subtotal");
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("subtotal must be non-negative");
        }
        return subtotal.compareTo(FREE_THRESHOLD) >= 0
                ? BigDecimal.ZERO
                : STANDARD_FEE;
    }
}

final class WholesaleShippingPolicy {
    private static final BigDecimal FEE_PER_PACKAGE =
            new BigDecimal("20000");

    BigDecimal fee(int packageCount) {
        if (packageCount <= 0) {
            throw new IllegalArgumentException("packageCount must be positive");
        }
        return FEE_PER_PACKAGE.multiply(
                BigDecimal.valueOf(packageCount));
    }
}
~~~

The example uses Java 17 or modern versions with **BigDecimal**. Fee figures here are purely instructional assumptions, omitting taxes, currencies, or real rounding policies.

Separating the two policies makes sense **when the business confirms they can evolve independently**. If multiple channels later share a truly stable policy, the team can extract shared components once evidence suffices. Not creating an abstraction today does not stop us from improving tomorrow.

### Tests Expressing Intentional Differences

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    @Test
    void retailBecomesFreeAtExactThreshold() {
        var policy = new RetailShippingPolicy();

        assertEquals(BigDecimal.ZERO,
                policy.fee(new BigDecimal("500000")));
        assertEquals(new BigDecimal("30000"),
                policy.fee(new BigDecimal("499999")));
    }

    @Test
    void wholesaleUsesNumberOfPackages() {
        var policy = new WholesaleShippingPolicy();

        assertEquals(new BigDecimal("60000"), policy.fee(3));
        assertThrows(IllegalArgumentException.class,
                () -> policy.fee(0));
    }
}
~~~

The two tests do not need identical structure. Both uphold the principle of **verifying contracts and boundary cases**, while testing different business rules. That is consistency in quality goals paired with flexibility in execution.

## 6. Java Example 2: Readability and Performance Both Matter, but Measure the Bottleneck

Advice to “prefer declarative Stream expressions” often makes list processing easier to read. However, on a path executing millions of times per second, avoiding allocations and intermediate steps can matter. The reverse is also true: replacing every Stream with a loop out of belief that “loops are always faster” is an unsubstantiated conclusion.

Suppose we need to sum non-negative execution latency samples in milliseconds. A direct approach:

~~~java
final class LatencySamples {
    private LatencySamples() {}

    static long totalMillis(int[] samples) {
        long total = 0L;
        for (int sample : samples) {
            if (sample < 0) {
                throw new IllegalArgumentException("negative latency");
            }
            total = Math.addExact(total, (long) sample);
        }
        return total;
    }
}
~~~

Here, a loop is convenient because:
- Invalid data can be checked directly at each element.
- Accumulating into **long** and using **Math.addExact** fails on overflow instead of silently producing wrong totals.
- No intermediate collections are created.

A semantically equivalent Stream version can be written; which is better depends on **clarity, data characteristics, and measurements in a representative environment**. For a small list on a rarely called path, a few nanoseconds' difference (if any) is rarely worth sacrificing readability. For a profiler-confirmed bottleneck, changing traversal can be worthwhile if benchmarks and tests prove the benefit.

When optimizing, record:
1. **Metrics:** mean latency, p95/p99, throughput, memory allocation, or CPU utilization.
2. **Baseline before change:** measured with representative data and configuration.
3. **Behavioral invariants:** results, order, invalid-value handling, and edge conditions must stay intact.
4. **Result after change:** improvement meaningful relative to added complexity.

In Java, **JMH** supports microbenchmarking; avoid measuring code optimized away by JIT, skipping JVM warm-up, or using unrepresentative data. Microbenchmarks also do not replace measuring inside the real application, which involves I/O, GC, concurrency, and caching.

## 7. Example 3: One-Off Code Still Needs Correctness, Not Necessarily a Generic Architecture

Consider a tool run only during a migration of **customerCode** to a new format. Someone might propose a framework with plug-ins, factories, and abstraction layers to “ensure extensibility”. Before investing, verify whether the tool will genuinely be reused.

In a one-off scenario, higher-value investments are typically:

- **Precondition checks:** schema version, record counts, and input data match expectations.
- **Dry runs on representative copies:** decide how anomalous, duplicate, or missing-field records are handled.
- **Safe re-runnability:** if the job stops mid-way, it can resume or recover without duplicating side effects.
- **Progress observability:** log counts of read, updated, skipped, and failed records; do not log sensitive data.
- **Postcondition verification:** check data invariants and reconcile record totals.
- **Recovery plan:** prepare backups, rollbacks, or recovery options before modifying real data.

One clear Java file with well-separated steps, input checks, and result reporting can serve the goal better than a multi-layer architecture. However, if the tool becomes a monthly migration platform, investing in libraries, tests, and reusable structure becomes justified. **Lifespan and change frequency** alter the decision.

## 8. Example 4: Tests Need Understandability, Not Extreme DRY

In production code, copying promotional rules across many places risks divergence. In tests, repeating a bit of concrete data sometimes makes intent clearer:

~~~java
@Test
void rejectsOrderWhenQuantityIsZero() {
    var line = new OrderLine("SKU-01", 0, new BigDecimal("100000"));

    assertThrows(IllegalArgumentException.class,
            () -> orderValidator.validate(line));
}

@Test
void acceptsOrderWhenQuantityIsOne() {
    var line = new OrderLine("SKU-01", 1, new BigDecimal("100000"));

    assertDoesNotThrow(() -> orderValidator.validate(line));
}
~~~

**OrderLine**, **orderValidator**, **assertThrows**, and **assertDoesNotThrow** here illustrate JUnit Jupiter test structure; assume **OrderLine** allows constructing invalid inputs and the validator checks them. If `OrderLine`'s constructor already rejected quantity 0, tests would assert on the constructor rather than the validator.

In this example, repeating data construction lets readers immediately see the difference between **quantity = 0** and **quantity = 1**. Extracting an 8-parameter helper or creating a fixture with hidden state can make tests harder to understand.

Conversely, if complex test-connection setup is repeated across hundreds of tests, consolidating into a clearly named fixture or factory cuts maintenance effort. The question to ask is **does the helper reveal test intent or obscure it?**.

Neither “tests must always duplicate” nor “tests must never duplicate” holds: both extremes miss the point.

## 9. Trade-Offs Across Quality Dimensions

In practice, improving one property can increase cost on another. Never label code “clean” solely by one metric or writing style.

| Decision | Potential benefit | Potential cost / risk | How to verify |
| --- | --- | --- | --- |
| Extract more classes and interfaces | Isolate dependencies, swap implementations | More indirection, wiring complexity | Check if at least one clear change/test boundary exists |
| Consolidate shared logic | Edit one rule in one place | Couples business flows that change independently | Compare contracts and change history/requests |
| Prefer immutable data | Easier state reasoning, avoids some sharing bugs | Extra copying/allocation in certain cases | Concurrency tests, profiler, resource metrics |
| Add detailed logging | Easier incident diagnosis | Storage cost, noise, data exposure risk | Data policies, sample logs, traceability |
| More end-to-end tests | Verifies cross-system flows | Slow, environment-sensitive, harder fault localization | Weigh risk covered against feedback time |
| Write decision-explaining comments | Clarifies context hard to infer from code | Can turn stale if unmaintained | Do comments explain useful reasons, invariants, or exceptions? |
| Optimize hot paths | Cuts CPU, memory, or latency | May reduce clarity and raise edit cost | Benchmarks, profiler, regression tests |
| Standardize all legacy APIs | More uniform interfaces | Breaks existing clients, migration effort | Contract tests, client analysis, versioning plan |

Sound trade-offs never mean sacrificing correctness or safety. Protect **mandatory requirements** first; then choose among options that all satisfy them.

### Watch “Future Cost” vs. “Current Cost”

Sometimes a design looks complex because it anticipates numerous unrequested extensions. The current cost is time spent writing, reading, editing, and testing those abstraction layers. Future benefits materialize only if the prediction actually comes true.

Conversely, dumping all logic inside a controller may be cheap upfront yet very expensive when multiple UIs need the same rule. Therefore, analyze **change likelihood, consequences, and reversibility**, rather than always picking the “fewest classes” or “most generic” design.

## 10. A Context-Based Decision Framework

When disagreements about code quality arise, teams can follow this short process.

### Step 1 — Describe the Task and Contract

Write one or two sentences stating what problem the code solves and which conditions must hold. For example: “The function returns shipping fees under retail policy; subtotal is non-negative; free at the 500,000 VND threshold.”

The clearer the contract, the easier it becomes to spot rules that are merely stylistic preferences.

### Step 2 — Identify Risks and Operational Characteristics

List factors that actually matter:
- Who is affected by a wrong result and how severely?
- Is the path called frequently or subject to measured resource limits?
- Who maintains it and how many places call it?
- Does the contract sit on a public boundary or long-lived persisted data?
- Is the change easy to revert, or does it affect existing data?

Prioritize high-consequence or hard-to-recover risks. Avoid turning every tiny change into a lengthy evaluation.

### Step 3 — State at Least Two Options Meeting the Contract

For example: keep two separate fee policies sharing a money type; or unify under a common interface if multiple real implementations exist. Describe strengths, reading overhead, testability, and coupling risks.

Never present only one option and call it “best practice”.

### Step 4 — Pick Matching Evidence

- **Correctness:** boundary unit tests, business tests, contract/integration tests where interactions exist.
- **Performance:** profiling and benchmarks under representative load, not guessing from syntax aesthetics.
- **Understandability:** code review with maintainers, clarity of names and responsibilities.
- **Modifiability:** edit footprint when one rule changes, dependency coupling between parts.
- **Safety:** authorization checks, sensitive data handling, failure and recovery testing.

Evidence does not need to be complex metrics; sometimes one boundary test and a small diff suffice to justify a decision.

### Step 5 — Choose a Good-Enough Option and Record Rationale for Exceptions

If a decision diverges from team conventions, state clearly **which convention is adjusted, why, applicability scope, evidence, and when to revisit**. Use a short pull request note or an ADR for long-lasting decisions.

Example:

> **Decision:** Keep a loop in the latency sample processor, even though the rest of the codebase prefers Streams.  
> **Rationale:** Profiler identified this as a hot spot; benchmarks on representative data showed the loop version sharply reduced allocations and met latency bounds.  
> **Safeguards:** Tests verify results, negative inputs, and overflow; code review checked invariants.  
> **Scope:** Only this sample-processing method. Re-measure if the algorithm or JVM version changes.

This illustrates **how to record a decision**; it is not a claim that every loop always beats Streams or that benchmark results in one environment apply to all systems.

### Step 6 — Re-Evaluate When Context Changes

A tool initially run once can become a weekly process. A policy that once had one implementation can spawn multiple variants. A micro-optimization can lose effect after a JVM upgrade. Conventions should be revisited when **actual usage** changes.

## 11. Signs of Overly Rigid Rule Application

The following situations signal a need to review how decisions are made:

1. **Counting lines to judge clarity:** every method over a fixed threshold is split, even when sub-methods just pass data through and obscure the flow.
2. **Creating interfaces out of habit:** a class with one implementation and no swap boundary still goes through interfaces, factories, and adapters with no concrete benefit.
3. **Merging every duplicate block:** two business rules are forced into one helper with flags and branches; one team's edit accidentally breaks another's.
4. **Optimizing coverage numbers:** tests execute more lines without assertions catching wrong outcomes, while critical flows lack integration tests.
5. **Applying identical rules to generated and handwritten code:** formatters or manual refactors edit generated files, only for edits to be overwritten upon regeneration.
6. **Optimizing performance by intuition:** code is made terser or trickier solely on a speed claim, without measurements or preserved contracts.
7. **Ignoring compatibility:** changing error schemas or field names to look “cleaner” without checking existing clients.
8. **Treating exceptions as failures:** teams hide justified exceptions instead of explaining context and providing verification criteria.

When spotting a sign, you do not automatically discard the convention. Go back to the question: **which risk does this convention mitigate, and is there a better way to meet that goal in this context?**

## 12. Synthesis Scenario: Three Changes in an Ordering System

A team needs to complete three tasks in the same sprint:

**A. Fix shipping fee bug:** orders right at the free-shipping threshold are being charged a fee. This is critical business logic affecting customer money.

**B. Speed up statistics reading flow:** profiler shows a loop transforming millions of records creates excessive intermediate objects, causing GC pressure.

**C. Write migration updating legacy identifiers:** a script run during one deployment on valuable data requiring recoverability.

If an absolute rule set like “every change must have an interface, formatter, 100% coverage, and Streams” is enforced, many critical needs remain unaddressed.

| Task | Key quality questions | Reasoned execution direction |
| --- | --- | --- |
| A — Shipping fee | Is the threshold contract understood accurately? Which boundary condition failed? Do all channels share the rule? | Lock down “at or above threshold” spec, test below/at/above; place rule under clear ownership |
| B — Statistics read | How much do latency and memory allocation change? Are results, errors, and precision preserved? | Profile, benchmark, optimize locally, keep result tests and before/after measurements |
| C — Migration | If it stops midway, what state is the data in? Can it re-run, reconcile, and recover? | Dry run, before/after checks, backup/restore, safe progress logging |

All three still need code with clear intent, no known bugs, and adherence to project constraints. Yet **identical formal checklists** cannot replace identifying the specific risks of each task.

## 13. Practice Exercises

### Exercise 1 — DRY or Keep Two Implementations?

Two modules, **refund** and **discount**, contain percentage calculations using the same multiply-and-divide formula. Someone proposes moving everything into a shared **PercentageBusinessService**.

Answer:
1. What business information must be asked before deciding?
2. When does consolidating logic yield real benefit?
3. When is similarity merely syntactic, meaning two separate boundaries should remain?
4. If sharing a small math operation, how do you avoid merging refund and discount rules together?

**Hint:** Consider rounding rules, authorization, statuses, currency units, refund caps, and reasons to change. A small math function with a clear contract can be shared while keeping the two business policies independent.

### Exercise 2 — High-Performance Code

A teammate replaces readable code with a more complex algorithm and says: “This is faster because it doesn't use Streams.”

Propose how to review this. **Hint:** Ask for the identified bottleneck, representative load, before/after metrics, and tests protecting outcomes. Without performance evidence or an actual problem to solve, the simpler approach is usually easier to maintain.

### Exercise 3 — Evaluating an Absolute Rule

A team sets a criterion: “Every method over 20 lines must be split.” A 28-line method handles a linear date-time conversion algorithm with full tests; a 12-line method checks permissions, sends an email, and writes money to the database.

Answer:
1. Which method needs review first, and why?
2. What does line count tell you, and what does it not tell you?
3. What review guideline would you replace the current rule with?

**Hint:** Responsibilities, side effects, branch complexity, test difficulty, and risk must take precedence over a fixed line threshold.

### Exercise 4 — Writing a Short Technical Decision

Pick a plausible exception in your Java project—such as using a loop on a hot path, keeping slight duplication in tests, or separating policies for two business flows. Write at most 6 sentences stating: **context, current convention, decision, rationale, verification, and revisit trigger**.

## 14. Knowledge Self-Check

**Question 1.** Without an absolute rule set, does every quality choice become subjective?

*Answer:* No. Contracts, safety requirements, data, incident costs, and test/measurement results provide objective criteria. Flexibility lies in how goals are achieved, not in permission to abandon goals.

**Question 2.** Should test coverage be lowered because a script runs only once?

*Answer:* You cannot conclude that from short lifespan. A migration can cause severe damage; integrity verification, testing against representative data, and recovery plans can matter more than formal coverage targets.

**Question 3.** If two pieces of code share the same four lines of computation, should they definitely be merged?

*Answer:* Not necessarily. Check whether they share the same contract and same reason to change. Syntactic duplication does not necessarily equal duplicated business knowledge.

**Question 4.** When is less readable code acceptable for performance?

*Answer:* When real performance limits exist, the bottleneck has been measured, the new approach yields a meaningful gain, and correctness, safety, and testability remain protected. Rationale and optimization scope must be recorded for maintainers.

**Question 5.** Which code review comment is more useful: “Do not use loops” or “Is this on a hot path or handling small data? Without special performance requirements, a Stream may express intent more clearly; if benchmark numbers exist, share them so we can evaluate together”?

*Answer:* The second comment. It connects the suggestion to context, benefits, and evidence, grounding the decision instead of relying on slogans.

## Key Takeaways

**Source code quality depends on usage context and justifiable trade-offs.** Rules like DRY, KISS, YAGNI, splitting methods, using interfaces, immutability, or coverage targets are guiding tools; apply them according to responsibility, risk level, lifespan, and actual behavior of each type of code. Requirements for correctness, safety, and contracts must always be protected. Good decisions explain **the problem being solved, expected benefits, accepted costs, and verification methods**, while staying ready to be revisited when context changes.
