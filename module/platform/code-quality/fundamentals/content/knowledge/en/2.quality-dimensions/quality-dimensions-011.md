# Choosing Signals and Evidence for Each Quality Dimension

A development team notices that their billing service has long methods, many conditionals, and occasionally spiking response times. Which problem should the team fix first? Does a long method necessarily cause bugs? Is one slow API call enough to prove the system has a performance problem? To answer, the team needs to know **which quality dimension is affected**, identify **noteworthy signals**, and choose **appropriate evidence** to test their claim.

Within the scope of **Code Quality Fundamentals**, source code quality is viewed through the attributes that make software **reliable, understandable, and easy to change**. Each attribute requires different forms of observation. Lines of code do not measure correctness; passing functional tests do not automatically prove good performance; high test coverage does not guarantee tests catch critical flaws.

This lesson guides selecting checks for specific questions, distinguishing signals from evidence, and interpreting results cautiously. Metrics in this lesson are examples of **how to measure**, not mandatory thresholds for every project.

## 1. Distinguishing Quality Dimension, Signal, Evidence, and Assessment

When discussing quality, four concepts are often conflated:

| Concept | Meaning | Billing service example |
| --- | --- | --- |
| **Quality dimension** | Attribute to ensure or improve | Correctness, maintainability, performance |
| **Signal / indicator** | Observation suggesting a quality dimension warrants inspection | A discount rule is written in three places |
| **Evidence** | Contextualized, checkable observation or test result | Three code paths use different boundary conditions; tests reproduce two different outputs for the same rule |
| **Assessment** | Bounded conclusion grounded in evidence | Scattered rules risk drift during edits; centralize the decision point and add tests |

For example, **"this method is 150 lines long"** is a descriptive observation. It may be a signal regarding readability, yet is insufficient to conclude the method is wrong or must be split. To conclude there is a problem, look at how many responsibilities a maintainer must grasp, whether execution paths are independent, where bugs have appeared, and how upcoming changes will impact it.

Similarly, **"95% code coverage"** measures how much code executed during tests. It does not say return values were asserted accurately, boundary cases were chosen properly, or business rules were thoroughly verified.

Useful evidence should answer: **What was measured? Under what conditions? By what method? What was the result? How far can we conclude?**

## 2. Map for Choosing Signals and Evidence by Quality Dimension

The dimensions in the table relate to one another and are not mutually exclusive buckets. For instance, *readability* and *testability* both contribute to *maintainability*. When evaluating, name the specific attribute needing improvement rather than vaguely saying "poor quality."

| Quality dimension | Signals worth noting | More convincing evidence | Pitfalls to avoid when interpreting |
| --- | --- | --- | --- |
| **Correctness** | Unexpected outputs, boundary bugs, inconsistent rules | Reproducible case with inputs, expected result per requirements, and actual output; regression tests | "Green tests" only confirm the scenarios that were tested |
| **Reliability** | Intermittent errors, failures under rising load, recurring incidents | Error rate over request count, correlated logs, failure-path tests, recovery time | Never generalize from one incident lacking scope and conditions |
| **Security** | Unvalidated inputs, incomplete permission checks, potential sensitive data leaks | Access-control test cases, data-flow reviews, verified analysis reports | Tool alerts are starting points, not automatic proof of an exploitable vulnerability |
| **Performance** | Slow responses, growing memory, redundant queries | Latency distribution, throughput, CPU/memory, execution profiles under defined load and environment | Never compare timings measured on differing configs or workloads |
| **Readability / understandability** | Cryptic names, tangled conditions, unclear ownership, many special cases | Reviews highlighting misunderstandings, time and steps to trace a request, hard-to-explain paths | Fewer lines or fewer functions do not automatically mean easier to read |
| **Modifiability / maintainability** | One change requires editing many places; circular dependencies; regressions after edits | Impact scope of a real change, duplicated rule sites, related bug history, change review results | Edited file count or static complexity are only indirect indicators |
| **Testability** | Real DB needed for every test, time dependence, flaky tests | Ability to run tests independently, dependency isolation, flakiness rate, input/output clarity | Having many tests does not guarantee a testable design |
| **Observability / diagnosability** | Cannot identify failing transactions or root causes | Contextual logs, traces, metrics tied to transactions, ability to reconstruct a flow | Lots of logs do not guarantee diagnosability; logs also carry data-leak risks |

For specific products, you may also examine compatibility, portability, usability, or scalability. These dimensions often require system-level or user-experience evidence beyond a single source file. **Evaluation scope must match evidence scope.**

## 3. Correctness: Start from the Behavioral Contract

**Question:** Given the same inputs and system state, does the program produce results matching requirements?

Common signals include monetary discrepancies, boundary conditions handled differently, unexpected exceptions, and features working only on typical inputs. For this dimension, strong evidence is a **reproducible** scenario containing inputs, initial conditions, expected rule, and actual output.

Example hypothetical discount rule: customers get 10% off item subtotal, capped at 50,000 VND, and subtotal must be non-negative. When testing, pick normal cases alongside boundary and out-of-bounds cases:

| Subtotal (VND) | Expected discount (VND) | Reason for selection |
| ---: | ---: | --- |
| 0 | 0 | Smallest valid value |
| 100,000 | 10,000 | Normal case |
| 500,000 | 50,000 | Exact cap threshold |
| 500,001 | 50,000 | Just over cap threshold |
| -1 | Input error | Invalid case |

Using Java and JUnit 5, the contract can be captured as parameterized tests (assuming class `DiscountPolicy` and method `discountVnd(long)` exist):

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @ParameterizedTest
    @CsvSource({
        "0, 0",
        "100000, 10000",
        "500000, 50000",
        "500001, 50000"
    })
    void respectsDiscountRules(long subtotalVnd, long expectedDiscountVnd) {
        assertEquals(expectedDiscountVnd, policy.discountVnd(subtotalVnd));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.discountVnd(-1));
    }
}
```

The test code above is only a description of expected behavior; **it is not yet evidence of a passing test run**. In a real project, run it against a specific code version and record the results. If currency allows fractional units, rounding and data types must also be agreed; the illustrative rule here uses whole VND.

To conclude improvement occurred, compare the same test suite before and after the fix, and verify the case that triggered the original bug. Adding many similar tests without expanding key scenarios does not strengthen evidence proportionally.

## 4. Reliability: Look at Behavior Over Time and Under Failures

**Question:** Does the feature operate steadily under conditions the system actually encounters?

A feature may pass an isolated test yet fail when networks jitter, downstream services slow down, requests are retried, or concurrent requests update the same data. Therefore, reliability generally requires observing **repeated behavior over time** and testing failure paths.

Example with an order-creation API:

- **Signal:** Customers occasionally receive an error message, and after retrying there are two identical orders.
- **Evidence to seek:** Requests carrying the same idempotency key, response codes, timestamps, data-write transactions, and actual count of created orders.
- **Checks:** Simulate retries after timeouts, send concurrent requests, verify transactions and deduplication constraints.
- **Conclusion limit:** One trial producing no duplicate orders does not prove every concurrent interleaving is safe.

For operational figures, always include **denominator and time window**. For example, "12 errors out of 20,000 requests over 24 hours" conveys far more than "12 errors today." Still examine whether requests were of the same type, what percentage of traffic was affected, and severity. During investigation, separate bugs in your code from external dependencies and environment config.

Checking failure recovery, safe retries, and consistent data handling typically delivers greater value than a method complexity metric when the goal is cutting production incidents.

## 5. Security: Check Trust Boundaries and Permissions

**Question:** Does the component reject unauthorized actions and protect data against untrusted inputs?

Signals worth inspecting include concatenating user inputs into queries, missing server-side permission checks, logging tokens, or dependencies with disclosed vulnerabilities. However, a static analysis warning can be a false positive; you cannot count alerts and conclude an app is secure or insecure.

For a get-invoice-by-ID API, evidence scenarios can be designed as follows:

| Case | Expected outcome | Evidence |
| --- | --- | --- |
| Invoice owner accesses | Permitted data returned | API test with valid login session |
| Different user accesses same ID | Denied per policy; invoice details not leaked | Server-side access-control test |
| Unauthenticated user accesses | Cannot access protected data | Authentication test |
| Sensitive data appearing in logs | Forbidden content not logged or masked | Log inspection in test env and data-flow review |

When spotting an issue, document the **entry path, protected asset, actor permissions, triggering conditions, and impact**. For sensitive data, use synthetic dummy data in evidence and restrict log sharing. The tests above assess a targeted group of risks, not a blanket certification of whole-system security.

## 6. Performance: Pick Measurements Matching Real Experience

**Question:** Does the system meet time and resource targets under defined workloads?

Signals may be latency spikes, high query durations, redundant reads, or steadily climbing memory. Suitable evidence includes **latency distributions**, **throughput**, **resource consumption**, and execution *profiling* under repeatable conditions.

A measurement must specify:

1. **Subject:** Which API, code path, query, or job?
2. **Workload:** Concurrent users/requests, data sizes, request-type mix.
3. **Environment:** Hardware specs, JVM, database, cache state, app version.
4. **Metrics:** p50/p95/p99 latency, throughput, CPU, memory, query count; pick only metrics serving the goal.
5. **Methodology:** Trial count, warm-up time, data collection and comparison method.

Hypothetical example: if an API's p95 rises during peak hours, the team can re-measure with equivalent load and data, inspect traces, and find a database call dominating time. **p95** is the value not exceeded by roughly 95% of observations in the examined sample; it does not describe the worst-case experience and can fluctuate wildly if the sample is too small. Only optimize code when data shows it contributes substantially to the problem.

Manual `System.nanoTime()` around a single call can aid initial exploration, yet cannot prove a Java change is faster: JIT, warm-up, GC, and environment jitter skew results. For Java micro-performance, use a dedicated tool like JMH; for API experience, measure at the request level with real dependencies. Do not extrapolate directly from a microbenchmark to whole-system efficiency.

## 7. Readability: Draw Evidence from the Code-Comprehension Process

**Question:** Can someone else explain a rule, find the right edit spot, and check impact without excessive guesswork?

Cryptic variable names, deeply nested branches, unclear units, or mixed business steps are **signals**. To ground an assessment, try a concrete task: "Find where the maximum discount is enforced and explain behavior at the threshold."

Compare two expressions:

```java
// Hard to read: units and role of 50000 are unclear.
long d = Math.min(amount * 10 / 100, 50000);

// Easier to trace intent (still requires verifying real requirements).
long discountVnd = Math.min(
        subtotalVnd * DISCOUNT_PERCENT / 100,
        MAX_DISCOUNT_VND);
```

Better naming does not automatically prove correctness; the snippet above also assumes integer division is appropriate. To check readability, a reviewer can note points requiring clarification, error-prone spots, and time taken to locate a rule for the same task. This evaluation has qualitative elements; provide concrete examples instead of merely writing "cleaner code."

Metrics like method length, nesting depth, or cyclomatic complexity help **target where to review**, yet should not become sole objectives. Two methods with equal branch counts can differ sharply in understandability if one reflects clearer business concepts.

## 8. Modifiability and Maintainability: Trace the Cost of a Real Change

**Question:** When a rule changes, how many responsibilities and places must be edited, and where lies the biggest hurdle?

Common signals: duplicated rules, changes rippling through unrelated classes, bidirectional dependencies, scattered business logic, or repeated regressions in the same area. To evaluate, pick **one real change request** and trace its path:

```mermaid
flowchart LR
    A[Rule to change] --> B[Locate rule owner]
    B --> C[Identify impacted sites]
    C --> D[Update code and tests]
    D --> E[Review and verify]
    E --> F[Record impact and remaining risks]
```

For example, if changing the free-shipping threshold requires updating three independent checks across web, API, and order processing, the **count of places holding the same rule** is evidence of change scope. When consolidating a rule into one clearly owned component, verify dependent flows still receive exact behavior. Avoid blindly merging every similar condition into one function: they might only share a value coincidentally while belonging to different policies.

Supporting metrics can include edit sites per rule change, post-edit defects in the same area, dependency clarity, and impact reviews. Metrics like PR *lead time* must be read in context: changes vary in size and difficulty, so one isolated number cannot prove architecture improved.

## 9. Testability: Check Isolation and Predictable Outcomes

**Question:** Can you set up inputs, control dependencies, and verify outputs deterministically?

A method depending simultaneously on real time, network, database, and global state is typically harder to test than one explicitly receiving needed dependencies. Signals include tests passing only on the author's machine, flaky failures, reliance on fixed run order, or booting the entire system for a small rule.

Example with a time dependency:

```java
import java.time.Clock;
import java.time.LocalDate;

public class SubscriptionPolicy {
    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isActive(LocalDate expirationDate) {
        return !LocalDate.now(clock).isAfter(expirationDate);
    }
}
```

Passing `Clock.fixed(...)` in tests fixes the evaluation date instead of depending on the CI runner's current clock. Example:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class SubscriptionPolicyTest {
    @Test
    void isActiveOnExpirationDate() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-16T08:00:00Z"), ZoneOffset.UTC);
        SubscriptionPolicy policy = new SubscriptionPolicy(clock);
        assertTrue(policy.isActive(LocalDate.of(2026, 11, 16)));
    }
}
```

This illustrates **making inputs controllable**, not recommending abstractions for every method. Evidence of improvement can be tests running without network access, stable time-boundary tests, or fewer environment-induced failures. For behavior involving databases or transactions, integration tests remain necessary at appropriate layers; mocking everything can hide real interaction bugs.

## 10. Observability: Prove You Can Pinpoint Causes

**Question:** When a feature misbehaves in production, does the team have enough data to identify which request and step failed?

A million log lines without correlation IDs can be less useful than a handful of records carrying `requestId`, operation name, error code, and timestamp. Pick a simulated incident and try tracing from the error response back to the root cause in the involved service.

| Signal | Verification evidence | Limitations to remember |
| --- | --- | --- |
| Cannot correlate logs across services | One request ID appears consistently across processing steps | Without propagating context across services, the trail still breaks |
| Errors show only generic messages | Logs/traces pinpoint error type and failing step | Avoid logging personal info, tokens, or payment details |
| Unclear when error spikes began | Time-series metrics tagged with release version | Aggregate metrics can mask issues affecting small user groups |

Good observability helps verify other dimensions: production correctness, actual performance, recovery capability, and fault causes. Yet logs and metrics remain **indirect observations**; conclusions must tie them back to verified execution paths and behaviors.

## 11. Process for Selecting Measurements Under Time and Resource Limits

You do not need to measure everything at once. To gather sufficient evidence, proceed step-by-step:

1. **State the impact to address.** Example: "Customers sometimes receive two orders after retrying" is clearer than "poor service quality."
2. **Identify primary and supporting dimensions.** Here, reliability and correctness take priority; observability helps trace root causes.
3. **Pick a checkable signal.** Example: duplicate requests within a short window, two data-write transactions for the same operation ID.
4. **Prioritize direct evidence first, indirect metrics second.** Start with a scenario reproducing duplicate orders, then use error stats and logs to gauge scope.
5. **Establish baseline and comparison conditions.** Record code version, data, config, trigger steps, and pre-fix results.
6. **Fix within controlled scope and re-verify.** Keep the old scenario for regression checks; add tests for the newly discovered case.
7. **State limitations and continue monitoring.** Conclude only within tested scenarios, loads, and environments; define post-release metrics to watch.

### Choosing Evidence Across Three Tiers

| Evidence tier | Examples | What is it for? |
| --- | --- | --- |
| **Initial observation** | Static warnings, long methods, user slowness reports | Identifying where to investigate |
| **Direct verification** | Repro tests; permission checks; load benchmarks; change reviews | Confirming specific problems and evaluating edits |
| **Live monitoring** | Error rates, latency distributions, post-release incidents, maintenance feedback | Checking whether impact persists over time |

Normally you need at least one form of direct verification for the issue at hand. Operational metrics illuminate scale, yet do not replace behavioral verification. For high-risk decisions, combine independent forms of evidence, such as failure-path tests alongside production monitoring data.

## 12. Comprehensive Example: Evaluating a Change in Promotions

**Hypothetical context:** A team is adding promo codes to checkout. Existing code scatters discount logic across several spots, and the payment API sometimes slows down during peak hours. The team cannot conclude all quality dimensions are poor from those two signals alone.

### 12.1. Building a Hypothesis Table Before Editing

| Dimension | Verification question | Priority evidence | Agreed success criteria |
| --- | --- | --- | --- |
| Correctness | Does combining promo codes with shipping fees yield the exact amount? | Tests for combinations, thresholds, and expired codes | All required scenarios pass, including boundaries |
| Modifiability | How many places apply discount rules and need syncing? | Call-flow diagram and diff of a single rule change | One component owns policy decisions, without circular dependencies |
| Testability | Can billing be tested without calling the payment gateway? | Isolated tests with suitable fake dependencies | Runs deterministically without external services for pure logic |
| Performance | Is latency mainly in billing math or external service calls? | Traces and p95 under identical load distribution | Within team-defined latency targets |
| Reliability | When a user resends a request, are duplicate transactions created? | Retry scenarios, correlated logs, transaction records | Identical requests handled safely per API contract |
| Security | Can promo codes be applied beyond authorization or reused illegally? | Access-control tests, usage limits, server-side validation | Unauthorized cases are rejected |

### 12.2. Evidence Template to Accompany a Pull Request

```text
Problem:
  Discount rules are checked across multiple code paths;
  adding a new promo type risks inconsistent results.

Hypothesis:
  Consolidating promo-eligibility decisions into one component
  clarifies edit points and allows isolated boundary testing.

Baseline to collect:
  - Current input/output cases and business requirements.
  - Locations deciding discount eligibility.
  - Pre-change test status.

Post-change verification:
  - Test results on the same suite plus tests for the new promo type.
  - Diff showing responsibility scope and affected callers.
  - Review confirming no unintended behavior expansion.

Limitations:
  Unit tests do not replace real payment-transaction tests;
  performance measurement requires dedicated load scenarios.
```

This template outlines **what to collect**, without claiming measurements or fixes are already done. Once real project data exists, replace descriptions with results, code versions, environments, and traceable report links.

### 12.3. When Two Metrics Give Conflicting Signals

Suppose after refactoring, a method has fewer lines yet tests must initialize more dependencies and occasionally fail flakily. Here, **readability may have improved in one aspect**, while **testability worsened**. Never cite one favorable metric to claim all dimensions improved. Re-examine goals, practical tasks, and incurred costs.

Similarly, a caching change may cut p95 yet serve stale data, harming correctness or reliability. Quality dimensions trade off against each other, so acceptance criteria must include non-negotiable constraints.

## 13. Common Mistakes When Selecting Metrics

| Evaluation mistake | Risk | Correction |
| --- | --- | --- |
| Treating line count as an overall quality gauge | May favor terse but cryptic or buggy code | Pair with maintenance tasks and behavioral tests |
| Treating every tool warning as a real bug | Wastes effort fixing the wrong priorities | Check real execution path, impact, and reproducibility |
| Relying solely on coverage percentage | Misses assertionless tests or critical scenarios | Inspect test content, boundaries, and protected rules |
| Measuring once or comparing different environments | Noise gets mistaken for improvement | Hold conditions steady, run enough samples, note variance |
| Picking metrics just because they are easy to collect | Optimizes numbers without resolving impact | Start from quality questions, then choose measurements |
| Failing to separate code vs. infrastructure faults | Fixes target the wrong cause | Combine logs, traces, isolated tests, and dependency observation |
| Applying universal "good/bad" thresholds to every project | Ignores differing loads, risks, and SLAs | Agree on thresholds tailored to system goals |
| Claiming causation from two co-moving metrics | Overstates conclusions beyond evidence | Form hypotheses, control confounders, verify directly |

## 14. Practice Exercises

### Scenario A — Frequent Complexity Warnings

A tool flags `calculateInvoice()` for high complexity, yet the system has recorded no billing bugs. Next month a new tax type will be added.

Answer: (1) what else to observe besides complexity; (2) which quality dimensions take priority; (3) what evidence shows refactoring made adding taxes safer?

**Reference hints:** Focus on correctness, understandability, and modifiability. Map rules/execution paths, test inputs and boundaries per requirements, measure edit scope when adding the tax, and compare before/after. Complexity metrics help pick places to inspect, not replace business verification.

### Scenario B — API Alternately Fast and Slow

An API shows low average response time, yet users occasionally complain of slowness.

Choose at least three pieces of data to collect and explain why the average is insufficient.

**Reference hints:** Collect p95/p99 distributions by request group, load and timestamps, dependency call traces, timeout rates, data sizes, and runtime config. Averages mask the slow tail of the distribution. Do not blame Java code before knowing which step consumes the time.

### Scenario C — CI Green Yet Production Incidents Persist

After every release, CI passes, yet errors appear when many users place orders simultaneously.

Identify relevant quality dimensions and design a check more useful than boosting coverage with simple tests.

**Reference hints:** Examine correctness under contention and reliability. Use concurrency tests, request-retry scenarios, and data invariant checks (e.g., no duplicate orders, non-negative inventory), combined with production error monitoring. Aim to reproduce real scenarios missing from the test suite.

## 15. Quick Checklist Before Concluding on Quality

- [ ] I stated clearly which quality dimension is being evaluated and its related impacts.
- [ ] I distinguished initial signals from verification evidence.
- [ ] I know which requirements or criteria define right/good outcomes.
- [ ] I recorded measurement conditions, data, version, and collection method.
- [ ] I have a proper baseline if aiming to prove improvement.
- [ ] I checked quality dimensions that might be negatively impacted.
- [ ] I did not extrapolate beyond the scope of tests, metrics, or review findings.
- [ ] I can explain the conclusion with an example or result others can verify independently.

**Key takeaway:** Signals help **pick where to investigate**; evidence helps **confirm or refute a concrete claim**. Selecting the right evidence for each quality dimension enables evidence-based code improvements while avoiding optimizing easy-to-measure numbers unrelated to software reliability, understandability, and modifiability.
