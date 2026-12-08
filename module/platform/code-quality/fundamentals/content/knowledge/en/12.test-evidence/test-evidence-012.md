# Reading Failure Results as Evidence Needing Explanation

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to understand the properties that make source code **reliable, understandable, and easy to change**. In the **Test Evidence** chapter, testing is not merely a step executed to get a green or red badge. Every outcome is information about **an observed behavior under specific conditions**. When a test fails, that information must be explained before concluding production code has a defect.

For example, a CI screen shows:

```text
OrderPricingTest.appliesDiscountAtThreshold FAILED
org.opentest4j.AssertionFailedError:
expected: <450000> but was: <500000>
    at ... OrderPricingTest.java:24
```

From this message we know **an expectation in the test did not match the obtained value**. We do *not yet* know the definite root cause: whether the discount rule was implemented wrongly, the expectation is outdated, input data is wrong, tests ran with different configuration, or an external dependency failed. The job of someone reading a failure is to turn the initial symptom into **testable hypotheses**, seek evidence supporting or refuting each hypothesis, and fix the true cause.

After this lesson, learners will be able to:

- Distinguish **observation**, **expectation**, **conclusion**, and **root-cause hypothesis**.
- Systematically read test names, assertions, stack traces, input data, logs, and CI context.
- Classify failures caused by product behavior, test contracts, environments, data, execution order, and concurrency.
- Construct minimal reproductions, determine impact scope, and verify fixes.
- Avoid evidence-destroying reactions such as ignoring tests, loosening assertions, or infinite retries.
- Write failure reports containing enough information for others to verify.

## 1. Test results are scoped evidence

A test typically involves the following components:

| Component | Question to answer | Example |
| --- | --- | --- |
| **System under test (SUT)** | Which component is being evaluated? | `discountedTotal` method in pricing service |
| **Conditions and inputs** | Which state did the test put the system into? | Order 500,000 VND, customer type `REGULAR` |
| **Action** | Which behavior was triggered? | Invoking post-promo total calculation |
| **Oracle/expectation** | Who or what decides the right outcome? | Rule “10% off from 500,000 VND upward” |
| **Actual observation** | Which outcome or error actually occurred? | Returned 500,000 VND instead of 450,000 VND |
| **Execution context** | Which conditions could influence observation? | JDK, config, database, timezone, code version |

From there, separate three statements:

1. **Observation:** “Given input X, `appliesDiscountAtThreshold` returned 500,000 VND.”
2. **Expectation:** “Per confirmed rules, the value must be 450,000 VND.”
3. **Hypothesis:** “The condition might be using `>` instead of `>=`.”

Only the third statement is a **root-cause** hypothesis. Before inspecting the code or testing boundary values, do not report a hypothesis as proven fact.

### When a test passes, it likewise proves only what was checked

A passing test means its assertions held in that run. It does **not** prove all inputs, all interleavings, or all environments are correct. Similarly, a failing test does not automatically prove the product is wrong: the test might assert a wrong expectation, lag behind a valid requirement change, or depend on an unstable environment.

Therefore, reading results must pair with **describing evidence scope**. “Green test suite” is a good signal yet does not replace checking test-case suitability; “one red test” is a signal to investigate, not a verdict on the whole system.

## 2. Distinguishing failure states and forms

Do not lump every non-green result into one bucket:

| Status/phenomenon | What is actually known | Helpful next step |
| --- | --- | --- |
| **Assertion failure** | Observed value violated what the test asserted | Check expectation, inputs, SUT behavior, calculations |
| **Exception before assertion** | Test never reached comparison or an operation threw | Inspect exception type, stack trace, error-triggering conditions |
| **Timeout** | Task did not finish within configured limit | Inspect what it is waiting on, timing, locks, network, load |
| **Skipped/disabled test** | Behavior was not verified in this run | Check removal reason and scope needing restored verification |
| **Compilation/setup failure** | Code or tests never reached intended execution phase | Fix build, data setup, or dependencies first |
| **Flaky/intermittent** | Same test yields differing results without intentional changes | Investigate time, test ordering, shared data, concurrency |
| **Aborted test run or lost CI agent** | Unclear whether tests reached execution conclusions | Check runner logs, environment status, executed command |

Terms like “failure” and “error” are sometimes presented differently across tools. For example, a framework might group assertion failures and unexpected exceptions under the same `FAILED` label. Rely on **the exact cause in traces**, not merely dashboard colors.

### Assertion failure differs from root cause

An error such as:

```text
expected: <PAID> but was: <PENDING>
```

could stem from status not updating, or from the test **reading too early** before async processing finished. Loosening the assertion to `assertNotEquals(FAILED, status)` easily turns the test green while losing the ability to check whether the order was truly paid.

Key principle: **never weaken expectations just to hide unexplained evidence**.

## 3. Reading a failure report in order

A good test report contains more signals than its first line. Read it in this sequence.

### Step 1 — Identify the exact test, code version, and execution scope

Record suite/test name, commit or version run, OS/JDK, configuration profile, dataset, test invocation command, and timestamp. Check whether failure hits a **single test**, a **group of tests**, or the **entire pipeline**.

For instance, “`OrderPricingTest.appliesDiscountAtThreshold` failed at commit A on JDK 21, after passing on the prior commit” suggests investigating the change scope; it does not prove commit A is the sole cause. CI configuration, libraries, or test data could have changed simultaneously.

### Step 2 — Read the first meaningful assertion or exception message

For assertions, read carefully:

- **Expected:** expectation from the test or contract.
- **Actual:** observation returned by the SUT.
- **Discrepancy:** unit, type, precision, boundary value, element order, or state?

For exceptions, check **type**, **message**, and the **`caused by` chain**. Wrappers like `CompletionException` or `ExecutionException` hold the real error inside; stopping at the wrapper misses the cause.

### Step 3 — Use the stack trace to find where it was observed, not automatically where it was caused

Stack traces point to the assertion line in the test where failure was *detected*. That is **not** necessarily where production code went wrong. For exceptions, stack frames near application code or a `Caused by` usually help localize faster.

```text
org.opentest4j.AssertionFailedError:
  expected: <450000> but was: <500000>
    at ... Assertions.assertEquals(...)
    at ... OrderPricingTest.appliesDiscountAtThreshold(OrderPricingTest.java:24)
```

Read the trace alongside test data, then follow calls into the pricing rule. Avoid concluding “fix line 24” merely because the trace points to that test line.

### Step 4 — Inspect setup, dependencies, and events prior to failure

Check data built in `@BeforeEach` or fixtures, mock/stub return values, clocks and randomness used, DB resets, transaction commits/rollbacks, and completion of async tasks.

In logs, prioritize lines sharing the same **request ID, transaction ID, or trace ID**. A log saying “HTTP 200” only proves protocol-level success status, not valid business contents. Many defects require correlating what was sent, what was received, and what state was saved.

### Step 5 — State certainty level and record gaps

If you verified a faulty condition by inspecting code and testing boundaries, report “root cause identified”. If you have only observed a mismatch between expected and actual, report “suspected” along with next checks. Anything absent from logs or unmeasured by tests must not be assumed to have happened.

```mermaid
flowchart TD
    A["Test fails"] --> B["Collect results and context"]
    B --> C["Classify: assertion, exception, timeout, setup..."]
    C --> D["Reproduce and isolate influencing factors"]
    D --> E["Form testable hypotheses"]
    E --> F{"Evidence supports?"}
    F -->|Not yet| G["Revise hypothesis / gather more data"]
    G --> E
    F -->|Yes| H["Fix appropriate root cause"]
    H --> I["Run regression and related checks"]
    I --> J["Document conclusions, limits, and remaining risks"]
```

This is an investigation cycle, not a mandate to go through every step for tiny bugs. When a defect is obvious with direct tests, resolution is quick; when bugs refuse to reproduce or span services, more evidence loops are needed.

## 4. Java example: from failed assertion to root cause

Suppose the store's confirmed requirement is: **orders with pre-discount subtotal of 500,000 VND or more receive a 10% discount; orders below threshold get none; amounts are whole VND with no fractional part**.

### 4.1. Code with a boundary bug

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class OrderPricing {
    private static final BigDecimal THRESHOLD =
            new BigDecimal("500000");
    private static final BigDecimal RATE =
            new BigDecimal("0.10");

    BigDecimal discountedTotal(BigDecimal subtotal) {
        if (subtotal == null || subtotal.signum() < 0
                || subtotal.stripTrailingZeros().scale() > 0) {
            throw new IllegalArgumentException("Invalid subtotal");
        }

        // Bug: exact threshold 500000 is not discounted.
        if (subtotal.compareTo(THRESHOLD) > 0) {
            BigDecimal discount = subtotal.multiply(RATE)
                    .setScale(0, RoundingMode.DOWN);
            return subtotal.subtract(discount);
        }
        return subtotal;
    }
}
```

### 4.2. Test showing a specific discrepancy

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderPricingTest {
    private final OrderPricing pricing = new OrderPricing();

    @Test
    void appliesDiscountAtThreshold() {
        BigDecimal actual =
                pricing.discountedTotal(new BigDecimal("500000"));

        assertEquals(new BigDecimal("450000"), actual);
    }
}
```

Observed value is **500,000**; the test expects **450,000**. After checking business rules, the `> 0` condition becomes a concrete hypothesis. Test it with cases:

| `subtotal` | Correct per requirement | Output from buggy code | Takeaway |
| ---: | ---: | ---: | --- |
| 499,999 | 499,999 | 499,999 | Below threshold still right |
| 500,000 | 450,000 | 500,000 | Wrong specifically at boundary |
| 500,001 | 450,001 | 450,001 | Above threshold right under floor rounding |

Here, changing `subtotal.compareTo(THRESHOLD) > 0` to `subtotal.compareTo(THRESHOLD) >= 0` includes the boundary point. Yet **do not rely on just one test after fixing**: keep near-boundary cases protecting both below and above. This turns failure evidence into useful regression coverage.

### 4.3. When the test expectation itself is the problem

Suppose new business documentation confirms: “Discount applies only when order is **strictly greater than** 500,000 VND.” Now the code in Section 4.1 matches the new rule; the test expecting 450,000 at exact threshold is wrong. Same `expected: 450000, actual: 500000` output, yet a **completely different** fix decision.

This is why you must verify the *oracle*—the source of truth—instead of blindly “changing code to satisfy tests”. If requirements conflict, record the discrepancy and confirm the contract before altering code or tests.

### 4.4. Do not turn wrong results into accepted results

Reactions that destroy evidence:

- Deleting `assertEquals` or switching to `assertNotNull` just because actuals mismatched.
- Inserting `Thread.sleep` into a pure calculation test with no evidence of async issues.
- Catching all exceptions and ignoring them so tests pass.
- Changing `expected` to `actual` without checking business contracts.

These can turn pipelines green without **proving the system meets requirements**. Instead, every expectation change needs a documented and verified business or technical rationale.

## 5. Distinguishing product bugs from test and environment issues

A single test failure often has several candidate causes. Form **hypotheses**, find discriminating checks, and update confidence as new evidence arrives:

| Hypothesis group | Common clues | Check to distinguish |
| --- | --- | --- |
| **Product behavior bug** | Expected and actual differ under known inputs | Cross-check spec, probe boundaries, inspect calculation steps and state |
| **Wrong oracle/expectation** | Old test misses new requirement or assumes wrong rounding/types | Check agreed contract, inspect requirement change history |
| **Wrong test setup** | Missing seed data, unexpected mock returns, incomplete fixture state | Inspect setup, transaction boundaries, test object lifecycle |
| **Run order or shared state** | Passes solo, fails in suite or parallel | Controlled reruns, reversed ordering, inspect shared `static`/DB/cache |
| **Time and randomness dependence** | Fails only at certain hours, days, timezones, or rare branches | Use `Clock.fixed`, controlled RNG, log seeds when relevant |
| **Infrastructure/environment** | CI fails while local passes; timeouts under low resources or outages | Compare JDK, OS, dependency versions, configs, CPU, service logs |
| **Async/concurrency bug** | Outcome shifts with execution schedules, thread counts, or load | Check wait boundaries, invariants, correlated logs, contention tests |
| **Flaky test** | Repeated runs without code changes give differing results | Log rate, conditions, differences; investigate causes above |

These groups are **not mutually exclusive**: a test might fail to wait properly for an async task while also running on slower CI hardware. In that case, slow CI is not the sole “root cause”; the test lacked an explicit synchronization contract.

### Flaky is a symptom, not yet a diagnosis

A **flaky test** refers to a test yielding inconsistent results when code and known inputs have not intentionally changed. Passing on rerun is **evidence of variability**, not evidence that the first failure was meaningless.

Example:

```java
@Test
void exportEventuallyFinishes() throws Exception {
    exportService.startExport();
    Thread.sleep(200);
    assertEquals("DONE", exportService.status());
}
```

If the task normally finishes under 200 ms yet occasionally needs 250 ms, the test fails randomly with machine load. Is “task must finish under 200 ms” a product requirement? If **no**, fixed-duration waiting is the wrong observation mechanism. The test should use a conditional completion signal, like `Future`/`CompletionStage`, a latch, or polling with an overall timeout and clear stop criteria. Timeouts help avoid hanging forever, without turning machine speed fluctuations into false business conclusions.

A cleaner approach when the API provides `CompletionStage`:

```java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

CompletionStage<String> completed = exportService.startExportAsync();
String result = completed.toCompletableFuture()
        .get(5, TimeUnit.SECONDS);
assertEquals("DONE", result);
```

Here, `startExportAsync()` is an illustrative API, not a built-in method from any standard library. The test waits for **actual completion**, bounded by 5 seconds to catch hangs or excessive delays. If a performance requirement sets a tighter SLA, write dedicated performance tests under stable measurement conditions.

### When a failure does not reproduce

“Works on my machine” is a data point to record, not an excuse to dismiss. What might be missing:

- Data, schema version, or pre-run state.
- Random seeds and timezone/clock at failure time.
- Worker count, parallel settings, test ordering, or resource speed.
- Connection/timeout configs, dependent service state.
- Distributed event sequences: who wrote first, which data committed, and which messages replayed.

When unreproduced, retain logs and test artifacts, isolate changing factors, improve observability, and report uncertainty explicitly. Never claim “no bug” merely because a few reruns turned green.

## 6. Using evidence to separate concurrency, time, and external-dependency failures

### 6.1. Time dependency

A test relying on `LocalDate.now()` may fail only on the first of the month or when CI runs in UTC while local machines use local time. Key evidence includes **timestamp used**, **timezone**, local-date-to-`Instant` conversion, and boundary conditions.

For example, “expires at 00:00 on Feb 1 Vietnam time” is not equivalent to “expires at 00:00 UTC on Feb 1”. When verifying, use `Clock.fixed` with explicit `ZoneId` and timestamp. A test setting `Clock.fixed` while internal logic still calls `Instant.now()` directly still lacks control over time.

### 6.2. Randomness

A bug like “occasionally picks an invalid promotion” may surface when a generator hits a rare value, or when a list changes between counting elements and accessing them. Logging seeds helps reproduce simulation tests, while **fakes returning exact indices** check boundaries 0 and `size-1`. Fixed seeds do not prove algorithms are universally right or that randomness is cryptographically secure.

### 6.3. Shared state and execution order

A test calling `System.setProperty(...)` without restoring the old value, or mutating shared DB rows without cleanup, can break subsequent tests. If a failing test passes when run alone, check **what preceding tests altered** instead of fixing only the victim test.

Tests can fail either because production code uses unsafe globals or because test fixtures share state improperly. Identify **who owns the state** and **who is responsible for test isolation**.

### 6.4. External services and timeouts

When an integration test fails with HTTP 503, that is evidence of an external failure observed in that specific call. It does not yet prove whether the bug sits in the calling app or the provider; inspect requests, timing, network configs, retry policies, and responses on both sides when accessible.

For operations with side effects, **a timeout does not prove the remote operation did not succeed**. Before retrying a payment creation or order write, require an idempotency key or a mechanism checking committed outcomes to prevent duplicate actions.

### 6.5. A test failing under high load

Suppose two threads simultaneously order the last unit of a product. The test expects **exactly one** success yet observes **two**. Direct evidence is an invariant violation in that scenario; the root cause still must be found: check-then-act, wrong lock scope, separate locks across two JVMs, or DB transactions failing to preserve allocation conditions.

To investigate, record product ID, initial quantity, request IDs, confirmed counts, post-commit database rows, and handling threads/instances. Never log only `available >= 0` because the final count can read 0 even after granting more units than existed.

## 7. Controlled reproduction and hypothesis verification

An effective investigation changes **one group of factors at a time** and checks whether outcomes shift as predicted by the hypothesis.

### Step 1 — Reproduce under original conditions

Record the exact test command, inputs, configuration, and version. If failure happens only in CI, preserve detailed logs and environment metadata. A “repro command” must select the exact test and matching configs; never assume running solo uses the same database or services as running in the suite.

### Step 2 — Minimize the failing case

Trim data and steps down to the minimum that **still fails**. For example, shrink 100 order lines down to the two causing contention; shrink a 1,000-item list down to two items triggering the boundary bug.

Minimizing does not mean dropping essential factors. If a race happens only with two threads, shrinking to one thread erases the exact phenomenon under investigation.

### Step 3 — Create tests discriminating hypotheses

| Hypothesis | Discriminating experiment | Supporting evidence |
| --- | --- | --- |
| Uses `>` instead of `>=` | Run below, at, and above threshold | Only exact-threshold value fails |
| Test depends on timezone | Run same `Instant` with explicit timezones | Result varies by local-date interpretation |
| Test ordering bug | Run test solo, then pair with suspected predecessor | Outcome changes with leftover state |
| Concurrency bug | Run two concurrent operations, assert success count and invariant | Violation appears only under interleaving |
| Adapter hides network errors as empty data | Stub 503 response, inspect output and logs | System reports “no data” instead of infra error |
| Outdated test expectation | Check new acceptance criteria and inspect inputs | Valid requirement changed expected meaning |

A useful experiment must be able to **falsify** a hypothesis. If any outcome can be explained away by the same claim, that hypothesis is too vague.

### Step 4 — Confirm root cause with a small edit

Once evidence is strong, make a narrow edit eliminating the root cause. Keep the original failing case and add boundary/risk-group cases. Re-run under exact repro conditions, then run broader related suites to catch unintended regressions.

An edit making tests pass without explaining **why** it prevents the bug is unlikely to be a reliable fix. For example, bumping a timeout from 100 ms to 10 seconds may hide a performance or synchronization bug rather than proving events are properly awaited.

### Step 5 — State negative evidence and unknowns

If a test failed 1 in 100 runs pre-fix and fails 0 in 100 runs post-fix, that is encouraging yet **does not prove failure probability is 0**. For high-risk bugs, combine mechanism reasoning, tests forcing contention, and post-change monitoring.

For unreproduced tests or external infra glitches, state clearly what was observed, what is hypothesized, and plans for gathering further evidence. That preserves the integrity of technical reporting.

## 8. Reading results across multiple test levels

The meaning of a failure depends on the **system boundary the test measures**. The same symptom “cannot create order” can be caught at different layers:

| Test layer | Evidence on failure | Conclusion limits |
| --- | --- | --- |
| **Unit test** | Calculation or data-handling rule failed under configured inputs and fakes | Does not prove network/DB adapters or deployment configs work |
| **Integration test** | Interaction among a group of components missed expectations | Does not necessarily describe full user journeys |
| **Contract test** | Provider or consumer broke committed communication structure or behavior | Contract may still omit an important business rule |
| **End-to-end test** | An end-to-end journey failed expected outcomes | Many candidate causes; usually needs lower-layer signals to isolate |
| **Performance test** | Latency, throughput, or resources exceeded bounds under specific load | Does not pinpoint root cause or guarantee identical results in all envs |
| **Security test** | A request or state violated a tested security property | Test scope does not mean all vulnerabilities are eliminated |

For example, a `discountedTotal` unit test failing at exact threshold is narrow evidence pointing to the comparison expression. Conversely, an E2E test “user receives no confirmation email” could involve send rules, outbox, queues, email service, address data, wait timeouts, or test assertions. **Wider-layer tests generally need more telemetry to localize causes**.

Never dismiss a failing E2E test as a “frontend bug” simply because the browser was the final place observing the discrepancy. Nor edit a mock to make a unit test pass when real external service output breaks the contract.

### A red build does not mean every test ran

When a pipeline stops at compilation, dependency installation, or environment provisioning, you **cannot conclude** unexecuted tests passed or failed. Explicitly report status:

- `FAIL`: test ran and failed.
- `PASS`: test ran and its checks succeeded.
- `SKIPPED`: test did not run due to conditions or configuration.
- `NOT RUN / BLOCKED`: an earlier stage prevented execution or result collection.

Exact labels vary by framework. What matters is separating **observed results** from **unobserved areas**.

## 9. Writing failure reports others can verify

A good report is concise enough to skim quickly and detailed enough for others to reproduce or verify evidence. Avoid pasting huge logs when only one snippet matters; attach artifacts and quote key excerpts.

Report template:

| Field | Content to fill |
| --- | --- |
| **Identifier** | Test/suite name, code version, timestamp, CI run or environment |
| **Scenario** | Inputs, fixtures, data, and trigger conditions |
| **Expected (source)** | Specific expectation with doc/contract or acceptance criteria |
| **Actual (evidence)** | Value/exception/trace, screenshot, or observed event |
| **Frequency and scope** | Once or repeated; one test or many; which environments |
| **Hypotheses** | Candidate causes, marked verified vs. unverified |
| **Discriminating checks** | Conditions to run next to rule out or confirm hypotheses |
| **Conclusion and fix** | Proven root cause, code or configuration changes |
| **Post-fix verification** | Regression case, related tests, outcomes, and verification limits |

### Short example report for a threshold bug

> **Observation:** `OrderPricingTest.appliesDiscountAtThreshold` received 500,000 VND for subtotal 500,000 VND; assertion expected 450,000 VND.  
> **Contract:** Confirmed orders *of 500,000 VND or more* get 10% off.  
> **Reproduction:** Cases 499,999 and 500,001 VND pass; only 500,000 VND fails.  
> **Verified root cause:** Condition uses `compareTo(THRESHOLD) > 0`, excluding exact threshold.  
> **Change:** Use `>= 0`, add tests covering all three sides of threshold.  
> **Limits:** Results verify the rule on tested cases; integration with payment, other promos, or deployment config has not been evaluated here.

The example above is a study scenario; real systems also require recording exact code versions and run artifacts. If the root cause is not yet confirmed, replace “Verified root cause” with “Hypothesis under investigation”.

### Keeping evidence without leaking sensitive data

When saving logs, error screenshots, or request/response payloads, keep secrets such as API keys, auth tokens, payment card details, or unnecessary personal data out of reports. Replace them with masked IDs or synthetic equivalents. The goal is preserving **technical events sufficient for diagnosis**, not copying raw production data.

For distributed incidents, helpful fields include request/trace IDs, app version, timestamps with explicit timezones, transaction status, retry count, and failure point. When correlating logs across machines, never assume perfectly synchronized clocks; verify causal relationships and transaction data as well.

## 10. Risk-based fix and verification decisions

Not all red tests carry equal consequences. Prioritize by **affected behavior**, **reproducibility**, **likelihood**, **severity**, and **blast radius**.

Examples:

- A failure proving the system can double-charge or bypass authorization checks: highest priority even if only reproduced under load or a rare config.
- A test showing a wrong UI label while core functionality remains sound: fix it, though impact classification differs from data loss.
- A CI worker disconnect preventing tests from running: fix the pipeline/environment to restore evidence; never assume the product is right or wrong.
- Quarantining a flaky test can temporarily unblock unrelated changes, **provided it has a reason, owner, and remediation plan**; never remove it from verification scope without recording the gap.

After fixing, verify across multiple layers of evidence:

1. **Original case moves from fail to pass** under reproducible conditions.
2. **Boundary and control cases** remain right; do not merely patch one single input.
3. **Related tests** suffer no unintended regressions.
4. **Integration or operational scenarios** are checked when fixes involve network, data, concurrency, or permissions.
5. **Root cause matches evidence:** explains both pre-fix and post-fix behavior, rather than relying solely on the test changing color.

For rare non-deterministic bugs, add monitoring to confirm the fix continues protecting invariants post-release. Passing 100 runs describes only 100 measurements under those conditions; it does not prove failure is impossible.

### Reactions to avoid

| Reaction | Why dangerous | Alternative |
| --- | --- | --- |
| “CI glitched, just rerun” | Loses first-failure data and ignores flaky or race signs | Keep failure logs, track frequency, analyze instability factors |
| “Change expected to match actual” | Can legitimize buggy behavior | Check contract and update expectations only with sound justification |
| “Add sleep to stabilize” | Depends on machine speed, fails to set right wait condition | Await completion event/condition with explicit timeout |
| “Remove red test from pipeline” | Masks unverified area | Temporary tracked quarantine; prioritize fix and restoration |
| “Logs say HTTP 200 so system is fine” | Protocol success does not guarantee business correctness | Inspect payload, saved state, and end-to-end outcome |
| “Test failed, so bug must be on assertion line” | Assertion line is usually only the detection point | Trace data and execution flow back to root cause |
| “Increase timeout to fix it” | Can mask bottlenecks, deadlocks, or missing sync | Determine performance requirements and proper wait mechanisms |
| “Tests pass so any change is safe” | Suite has finite scope and may miss key cases | Combine review, related tests, and operational monitoring |

## 11. Practice scenarios

### Exercise 1 — Separating observation and hypothesis

Given log `expected: <10>, actual: <9>` from a loyalty points calculation. Write three distinct sentences: **what was observed**, **contract to confirm**, and **two root-cause hypotheses**. Propose an experiment to distinguish each hypothesis.

### Exercise 2 — Locating a boundary bug

Based on `OrderPricing` in Section 4, write tests for 499,999, 500,000, and 500,001 VND. Identify which case fails under `> 0`. Propose a minimal fix preserving rounding rules and distinguish refactoring from behavior change.

### Exercise 3 — Red CI without any failing test

A CI job halts at dependency download due to a repository connection timeout before running JUnit. Describe the evidence status of this run. Can we claim the product has a business bug? What information should be collected to fix the environment without hiding the fact that tests did not run?

### Exercise 4 — Passes solo, fails in suite

Test `B` fails only after running `A`. `A` sets a global JVM property without restoring it. Propose how to prove the relationship between the two tests, isolate the data, and verify order independence.

### Exercise 5 — Intermittent async test

A test starts an export, sleeps 200 ms, and asserts status `DONE`. It fails on slow CI yet usually passes locally. Rewrite the check using a completion signal; clarify when a timeout represents a product bug vs. a test environment condition.

### Exercise 6 — Data contention

Stock has one item; two order commands run concurrently. The test records two successes, yet final stock reads 0. State the **violated invariant**, diagnostic data to log, and hypotheses across JVM locks, DB queries, or duplicate request handling.

### Exercise 7 — External service failure evidence

An integration test intermittently receives HTTP 503 from a partner. Distinguish the observed technical error from root-cause conclusions; propose stubbing responses, checking retries, setting timeouts, and recording uncertain status when requests carry side effects.

### Exercise 8 — Writing a verifiable report

Pick one exercise above and write a report using Section 9's template: test, environment, inputs, expected, actual, frequency, hypotheses, discriminating checks, verification outcome, and remaining limits. Could someone else reproduce it without asking missing context questions?

**Self-assessment criteria:** learners must separate facts from inference; pick experiments capable of refuting hypotheses; understand why a failure does not automatically prove a product bug; and preserve enough evidence to assess both the fix and remaining risks.

## Key takeaways

**A test failure is a signal needing explanation, not an automatic verdict.** Read observations accurately, confirm expectations from contracts, record execution conditions, reproduce and minimize scenarios, and test root causes with discriminating experiments. Never delete assertions, rerun blindly, or tweak expectations merely to keep pipelines green. A trustworthy conclusion must explain **why the test failed**, **why the fix eliminates the cause**, **what was verified**, and **what remains unknown**. This mindset ensures every test run contributes to code reliability, understandability, and safe changeability.
