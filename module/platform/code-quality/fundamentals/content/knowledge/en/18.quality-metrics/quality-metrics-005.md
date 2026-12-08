# Test Coverage and Assertion Quality

A project can announce **95% code coverage** while still letting a billing bug slip through right at the free-shipping threshold. A test suite can execute nearly every line of code while asserting only that "the result is not `null`." Conversely, a few carefully chosen tests can catch critical bugs that hundreds of superficial tests miss.

In the **Quality Metrics** chapter of **CODE_QUALITY_FUNDAMENTALS**, this lesson explains how to read **test coverage** alongside **assertion quality**. The topic serves the module's goal: understanding the properties that determine whether source code is **reliable, understandable, and easy to change**. Coverage tells you which parts of the program were executed under a measurement model; assertions verify whether the observed outcome actually matches the contract.

**Core thesis:** *Executing a line of code does not mean verifying the behavior of that line.*

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **line, instruction, branch, condition, and path coverage** along with each measurement's limits.
2. Explain why high coverage alone proves neither high test quality nor program correctness.
3. Write assertions verifying **return values, exceptions, invariants, side effects**, and contract boundaries.
4. Spot tests with weak assertions, assertions mirroring the implementation, or assertions that miss the failure the test name claims to check.
5. Understand **mutation testing**, how to interpret a mutation score, and nuances such as equivalent mutants.
6. Combine coverage reports, risk analysis, and assertion quality into a workflow for improving testing in Java projects.

## 1. What Does Coverage Measure?

**Code coverage** comprises metrics describing which portions of code were executed by a test suite, according to how a tool defines a "portion of code." A simple percentage takes the form:

```text
coverage = number of covered units / total number of eligible units × 100%
```

A "unit" can be a statement, source line, bytecode instruction, branch, or another element. Therefore, **two reports both showing 90%** using different coverage types **are not necessarily equivalent**.

| Metric | Question answered | What cannot be inferred directly |
| --- | --- | --- |
| **Line coverage** | How many executable source lines ran at least once? | That every execution path through the line is right. |
| **Statement coverage** | How many statements were executed? | That all decisions inside conditions were exercised. |
| **Instruction coverage** | How many instructions, typically bytecode, were executed? | That business contracts are satisfied. |
| **Branch coverage** | Which branches of decision points were traversed? | All condition combinations and all execution paths. |
| **Condition coverage** | Did each sub-condition take both true and false, per the model? | That each sub-condition independently affected the final decision. |
| **Path coverage** | Which distinct execution paths were tested? | That all paths in a program with loops were tested. |
| **Method/function coverage** | Which methods were called at least once? | That every scenario of each method works. |

These names appear widely in testing literature, though exact computation depends on the tool. For example, **JaCoCo** analyzes Java bytecode and reports instruction, branch, line, and method/class coverage among others. JaCoCo does not automatically turn every Boolean combination into full MC/DC or complete path coverage.

### Example of Two Very Different Checks

```java
int result = calculator.add(2, 3);
assertTrue(result >= 0);
```

This assertion executes the call `add(2, 3)`, yet **fails to catch** wrong answers like `4` or `100`. Compare with:

```java
assertEquals(5, calculator.add(2, 3));
```

Both produce similar coverage figures for `add`. Only the second assertion verifies the exact expected result for this example. Hence, **coverage is about execution paths; assertion strength is about which wrong behaviors a test actually rejects**.

## 2. Running Example: Shipping Fee Policy

Suppose an application has the following illustrative rules:

- Cart subtotal `basketMinor` must be non-negative.
- From **500,000** currency units upward, shipping is free.
- Below that threshold, standard shipping fee is **30,000**.
- With express delivery `express=true` below the threshold, the fee is **55,000**.
- Free shipping above threshold applies to both standard and express delivery.

This is a **hypothetical contract for the lesson**, not a real fee schedule. The suffix `Minor` indicates amounts stored in the system's smallest currency unit; the sample code does not address multi-currency logic or conversion.

**`ShippingFeePolicy.java`:**

```java
public final class ShippingFeePolicy {
    private static final long FREE_FROM = 500_000L;
    private static final long STANDARD_FEE = 30_000L;
    private static final long EXPRESS_FEE = 55_000L;

    public long feeMinor(long basketMinor, boolean express) {
        if (basketMinor < 0) {
            throw new IllegalArgumentException(
                    "Basket amount must be non-negative");
        }

        if (basketMinor >= FREE_FROM) {
            return 0L;
        }

        return express ? EXPRESS_FEE : STANDARD_FEE;
    }
}
```

This method has three key decisions: **negative or not**, **meets free threshold or not**, and **express or not** below threshold. Those conditions define the scenario classes that must be verified.

### One Very Misleading Test

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class WeakShippingTest {
    @Test
    void feeLooksValid() {
        ShippingFeePolicy policy = new ShippingFeePolicy();
        long fee = policy.feeMinor(100_000L, false);
        assertTrue(fee >= 0L);
    }
}
```

This test exercises one real execution path, generating some line/instruction coverage. Yet it stays green even if standard shipping returns 1, 50,000, or 100,000. It also skips express shipping, free-shipping orders, and negative inputs.

Better tests derive expected values from the **business rule table**, not from whatever happened to return on the first run.

## 3. Reading Line Coverage and Branch Coverage Together

From `ShippingFeePolicy`, a minimal test matrix should cover:

| Scenario | `basketMinor` | `express` | Expected outcome | Meaning |
| --- | ---: | --- | ---: | --- |
| Invalid input | -1 | false | Throws `IllegalArgumentException` | Rejects negative values. |
| Standard delivery | 100,000 | false | 30,000 | Below threshold, standard branch. |
| Express delivery | 100,000 | true | 55,000 | Below threshold, express branch. |
| Exact threshold | 500,000 | false | 0 | Distinguishes `>=` from `>`. |
| Above threshold, express | 500,001 | true | 0 | Confirms free shipping overrides express option. |
| Zero amount | 0 | false | 30,000 | Lowest value in valid domain. |

### Line Coverage Is Not Enough to See Conditional Logic

A line containing a ternary operator can be marked executed even when only one side ran:

```java
return express ? EXPRESS_FEE : STANDARD_FEE;
```

If you only test `express=false`, the line still counts as covered under line metrics, while the **`express=true` branch remains untested**. Check branch coverage alongside line coverage, especially in decision-heavy methods.

### Branch Coverage Still Does Not Cover All Combinations

Consider:

```java
if (customer.isVip() && order.totalMinor() >= 500_000L) {
    return freeShipping();
}
return standardShipping();
```

The `if` statement's overall outcome can take either the free-shipping branch or standard branch. Yet there are four cases:

| `isVip()` | `totalMinor >= 500000` | Decision |
| --- | --- | --- |
| false | false | Not free. |
| false | true | Not free. |
| true | false | Not free. |
| true | true | Free. |

Because `&&` short-circuits, the right-hand side **is not evaluated** when the left-hand side is false. Distinguish **decision outcomes**, **condition outcomes**, and **evaluated condition combinations**. Branch coverage tools may reflect short-circuit bytecode branches, yet that metric alone does not prove every desired semantic combination was tested.

**MC/DC (Modified Condition/Decision Coverage)** imposes stricter requirements in domains that need it: demonstrating each condition independently affects the decision outcome under its specific definition and constraints. JaCoCo does not guarantee MC/DC by default when reporting branch coverage.

### Why Does Path Coverage Rapidly Become Impractical?

With sequential branches, possible paths grow rapidly. With loops, varying iteration counts yield an unbounded number of potential paths. Therefore, never demand "100% of all paths" across general Java applications.

Instead, select paths **by risk, boundary conditions, state transitions, interactions, and contracts**, then use coverage to spot unverified code.

## 4. Writing Tests With Sufficiently Strong Assertions

A JUnit 5 suite can express the business table directly:

**`ShippingFeePolicyTest.java`:**

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(30_000L, policy.feeMinor(100_000L, false));
    }

    @Test
    void chargesExpressFeeBelowThreshold() {
        assertEquals(55_000L, policy.feeMinor(100_000L, true));
    }

    @Test
    void includesExactlyTheFreeShippingThreshold() {
        assertEquals(0L, policy.feeMinor(500_000L, false));
    }

    @Test
    void freeShippingOverridesExpressFeeAboveThreshold() {
        assertEquals(0L, policy.feeMinor(500_001L, true));
    }

    @Test
    void zeroAmountUsesStandardFee() {
        assertEquals(30_000L, policy.feeMinor(0L, false));
    }

    @Test
    void rejectsNegativeBasketAmount() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.feeMinor(-1L, false));
    }
}
```

The improvement is not merely having more tests. Each test expresses **one independently explainable rule** with an assertion specific enough to catch violations of that rule.

### Characteristics of a Good Assertion

1. **Right source of expectation:** compares against the agreed contract or requirements, never copying potentially buggy formulas from the implementation.
2. **Sensitive enough to bugs that matter:** if the fee wrongly returns 50,000 instead of 30,000, the assertion must fail.
3. **Observes what actually needs guaranteeing:** return values, exceptions, state, dependency calls, or external side effects.
4. **Clear boundary context:** exact threshold, just below/above threshold, empty inputs, or invalid state.
5. **Independent of arbitrary internal details:** renaming local variables or behavior-preserving refactors should not break the test.
6. **Diagnostic clarity:** test names and assertion messages make it clear which rule broke.

Assertions overly coupled to uncommitted details are harmful too. Comparing an exact raw JSON string when field order is not part of the contract breaks tests on harmless changes. **Strict on promised behavior, flexible on unpromised details** is the key balance.

## 5. "Tests With Assertions" Can Still Be Weak Tests

Compare these pairs:

| Weak or misdirected assertion | Problem | More valuable assertion |
| --- | --- | --- |
| `assertTrue(fee >= 0)` | Many wrong fee values pass. | `assertEquals(30_000L, fee)` when the contract requires that exact fee. |
| `assertNotNull(result)` | Returned object may hold wrong data. | Verify fields consumers rely on and cross-field invariants. |
| `assertDoesNotThrow(() -> service.save(order))` | Does not guarantee data was saved properly. | Verify persisted state, records, and promised side effects. |
| Only `verify(repository).save(any())` | Ignores whether saved contents are right or wrong. | Verify values/IDs inside the saved object. |
| `assertEquals(actual, actual)` | Compares against itself, rejecting no bugs. | Derive expected values from rules, tables, or an independent oracle. |
| `assertTrue(list.contains(item))` | List may have extras, duplicates, or wrong order. | Verify collection contents, size, and order if part of contract. |
| Checking only HTTP `200` | Body may be wrong, incomplete, or semantically invalid. | Verify status, essential fields, and error payloads per contract. |

**No single assertion type is always best.** When a contract only requires a non-negative value, `assertTrue(value >= 0)` fits. When the contract mandates a specific fee, checking non-negativity is too weak. Assertion quality can only be judged against **what must be guaranteed**.

### Avoid Tautologies and Oracles Sharing the Implementation's Bugs

Example:

```java
long actual = policy.feeMinor(500_000L, false);
long expected = policy.feeMinor(500_000L, false);
assertEquals(expected, actual); // Does not test an independent rule.
```

This test calls the same method twice and compares the output to itself. If the implementation fails at 500,000, both sides agree on the wrong value and the test passes.

A meaningful comparison needs an **oracle**: an independent source defining the right result. Here, the oracle is the approved fee schedule, not the method under test.

## 6. Assertions Must Protect Error Paths and Side Effects

A program can return the right value while executing the wrong side effect. For example, a rejected request accurately returns `false` yet still sends an email; checking only the return value misses the bug.

Suppose account activation requires: only approved requests trigger notifications; email must be non-blank.

**`ActivationService.java`:**

```java
import java.util.Objects;

interface NotificationSender {
    void send(String destination, String message);
}

final class ActivationService {
    private final NotificationSender sender;

    ActivationService(NotificationSender sender) {
        this.sender = Objects.requireNonNull(sender);
    }

    boolean activate(String email, boolean approved) {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Email is required");
        }
        if (!approved) {
            return false;
        }
        sender.send(email, "Activated");
        return true;
    }
}
```

**`ActivationServiceTest.java` — recording actions with a fake:**

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ActivationServiceTest {
    static final class FakeSender implements NotificationSender {
        final List<String> destinations = new ArrayList<>();
        final List<String> messages = new ArrayList<>();

        @Override
        public void send(String destination, String message) {
            destinations.add(destination);
            messages.add(message);
        }
    }

    @Test
    void rejectedActivationDoesNotSendNotification() {
        FakeSender sender = new FakeSender();
        ActivationService service = new ActivationService(sender);

        assertFalse(service.activate("customer@example.test", false));
        assertTrue(sender.destinations.isEmpty());
    }

    @Test
    void approvedActivationSendsExactlyOneExpectedMessage() {
        FakeSender sender = new FakeSender();
        ActivationService service = new ActivationService(sender);

        assertTrue(service.activate("customer@example.test", true));
        assertEquals(List.of("customer@example.test"),
                sender.destinations);
        assertEquals(List.of("Activated"), sender.messages);
    }

    @Test
    void invalidEmailFailsBeforeSending() {
        FakeSender sender = new FakeSender();
        ActivationService service = new ActivationService(sender);

        assertThrows(IllegalArgumentException.class,
                () -> service.activate(" ", true));
        assertTrue(sender.destinations.isEmpty());
    }
}
```

Here assertions check both **return value** and **side-effect count and payload**. The fake clarifies `ActivationService`'s contract, though it does not prove a real external email gateway succeeds. Integration tests belong at the transport boundary if that matters.

### Exception Assertions at the Right Level

`assertThrows(IllegalArgumentException.class, ...)` is valuable when the **exception type** is part of the contract. Asserting exact error message text should only happen when messages are committed API (such as public error codes). Debug messages may change during refactoring without breaking contracts.

Never catch all exceptions and count any throw as success:

```java
// Weak: any unintended error passes too.
assertThrows(Exception.class,
        () -> policy.feeMinor(-1L, false));
```

Check the right exception type and—when relevant—post-error state: no partial database writes, no emails sent, existing state uncorrupted.

## 7. Code Coverage Is Not Requirement Coverage

A feature may span controller, service, repository, and adapter classes. Coverage of `ShippingFeePolicy` only reports lines/branches run in that class, without proving:

- Controller maps money units properly and rejects bad payloads.
- API returns contract-compliant status codes and JSON.
- Database transactions execute atomically.
- Concurrent requests do not corrupt state.
- Retries do not duplicate side effects.
- Production configuration sets the right thresholds.

Distinguish these perspectives:

| Perspective | What does it check? | Example evidence |
| --- | --- | --- |
| **Code coverage** | How much code ran during tests. | JaCoCo line/branch report. |
| **Requirement coverage** | Which rules or requirements have linked tests. | Requirement → scenario → test matrix. |
| **Behavioral assertion quality** | Whether tests catch meaningful violations. | Oracle review, negative cases, mutation testing. |
| **Integration coverage** | Which real boundaries were exercised together. | HTTP, DB, queue, filesystem, external providers. |
| **Failure-scenario coverage** | Which failures/concurrency races were verified. | Post-commit timeouts, duplicate requests, malformed data. |

A test can cover huge swaths of production startup code while having zero assertions checking core behavior. **Lines executed and requirements verified are different quantities.**

## 8. Mutation Testing: Do Tests Catch Deliberately Planted Bugs?

**Mutation testing** introduces small intentional changes into production code (*mutants*)—flipping comparison operators, altering constants, negating conditions, or removing calls—and runs the test suite to see if tests detect them.

Suppose original code is:

```java
if (basketMinor >= FREE_FROM) {
    return 0L;
}
```

A mutant replaces `>=` with `>`:

```java
if (basketMinor > FREE_FROM) {
    return 0L;
}
```

If tests only check `basketMinor=600_000` and `basketMinor=100_000`, this mutant **survives**: all tests pass even though the contract at 500,000 is broken. The test `includesExactlyTheFreeShippingThreshold` checking 500,000 fails against the mutant, so the mutant is **killed**.

### Mutation Score

A common calculation:

```text
mutation score = number of detected mutants /
                 number of eligible evaluated mutants × 100%
```

However, **denominator definitions vary by tool and reporting style**. Unrunnable, uncovered, or filtered mutants may be handled differently. Whenever reporting a score, state the tool, configuration, operators, code scope, and how equivalent mutants were handled.

Illustrative example: out of 100 meaningful mutants, if 82 are killed and 18 survive, the score is 82%. Yet **82% is not an "82% probability the software is bug-free,"** nor does it prove the surviving 18% are real bugs.

### What Can Surviving Mutants Tell You?

| Situation | Possible meaning | Action |
| --- | --- | --- |
| Changing `>=` to `>` still passes tests. | Missing exact-boundary case. | Add boundary test per specification. |
| Changing fee 30,000 to 31,000 still passes. | Assertion only checks non-negativity. | Assert exact expected fee. |
| Removing notification call still passes. | Missing side-effect assertion. | Assert send count and payload. |
| Mutant cannot produce different observable output. | Possibly an *equivalent mutant*. | Verify equivalence; skip pointless tests. |
| Mutant sits in generated or dead code. | Scope needs review. | Classify code or set explicit exclusion policies. |

An **equivalent mutant** is a syntactic edit that cannot change observable behavior under the contract. No valid test can distinguish it if truly equivalent. Detecting equivalence automatically is generally hard; in practice it relies on review and exception management.

### Tools in the Java Ecosystem

**PIT (PITest)** is a popular Java mutation testing tool. It integrates into builds to generate mutants and run relevant tests. Activation, mutators, and reporting depend on project version/configuration. **Do not run heavy mutation testing across the whole repository on every keystroke**; tier it across local runs, module-level CI, and periodic deep scans.

Mutation testing still lacks full business understanding: a mutant killed because a test failed for an unrelated reason does not prove the assertion targeted the right rule. Treat it as a **signal about fault-detection sensitivity**, paired with test and oracle review.

## 9. JaCoCo: Reading Reports in Scope

For JVM projects, **JaCoCo** collects Java coverage by instrumenting bytecode and producing HTML/XML reports showing line, instruction, branch, and other metrics for teams or CI.

### Example Gradle Kotlin DSL Configuration

The snippet below illustrates a **Gradle/Kotlin DSL** project configured for JUnit Jupiter; it does not assume the current repository uses this setup:

```kotlin
plugins {
    java
    jacoco
}

tasks.test {
    useJUnitPlatform()
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        html.required.set(true)
        xml.required.set(true)
    }
}
```

Running the tasks generates coverage data per plugin config. Check your project's actual build scripts to see where reports live, which test tasks are attached, and which modules enter the denominator.

### Why Can Coverage Reports Be Misread?

1. **Wrong test scope:** running only unit tests yet presenting the report as proving full integration coverage.
2. **Wrong production scope:** inconsistent modules, generated classes, configs, or exclusions shift percentages even with unchanged tests.
3. **Failed or skipped tests:** coverage data is incomplete or stale; never cite old reports as fresh results.
4. **Bytecode mismatch with source:** different compiler builds or bytecode processors complicate line/branch mapping.
5. **Compiler-generated executable code:** compilers and frameworks emit instructions/branches not directly visible as source statements.
6. **Exception paths:** JaCoCo branch coverage on `if`/`switch` does not mean every exception path was measured; exception handling is not counted as branches the same way conditional statements are.

A test calling a method without entering error branches can still turn most lines green. Never read report colors as a substitute for inspecting logic and scenarios.

### Reporting a Metric With Enough Context

Instead of saying "coverage 91%," a more useful report says:

```text
Scope: billing-core module, designated production classes
Build: tested commit / version
Test source: JUnit unit tests, excluding integration tests
Metrics: JaCoCo line 91%; branch 78%
Exclusions: generated classes per reviewed exclusion list
Risk areas: refund logic and timeout handling still have untested branches
Action: add threshold tests and post-commit failure tests
```

These percentages are **illustrative examples**, not measurements from this module. The goal is letting readers see what a number represents and **what it does not represent**.

## 10. Assertion Count Does Not Equal Assertion Quality

A test with 40 assertions is not automatically stronger than one with 4. All 40 may check trivial properties or repeat each other while missing a critical bug.

### Example: Many Assertions Missing the Rule

```java
long fee = policy.feeMinor(500_000L, false);
assertTrue(fee >= 0);
assertTrue(fee <= 100_000);
assertNotEquals(-1, fee);
assertFalse(fee < 0);
```

All four pass if the fee wrongly returns 30,000, even though **exact threshold must be free**. One assertion suffices:

```java
assertEquals(0L, policy.feeMinor(500_000L, false));
```

This single assertion detects violations of the threshold free-shipping contract far better.

### What to Check on Multi-Field Objects?

If the output is a `Receipt` with ID, amount, currency, and status, verify:

- Fields **consumers actually rely on**.
- **Cross-field invariants**, such as total equaling settled amount.
- Post-operation state and **what must not occur**.
- Failure cases affecting transactions or safety.

You do not need to assert every internal field outside the contract; avoid brittle snapshots that fail on harmless behavior-preserving refactors.

## 11. Selecting Boundary Values and Properties to Strengthen Tests

Branch coverage can be satisfied by countless datasets, yet **not all datasets offer equal verification value**.

For a 500,000 threshold:

```text
499_999  → just below threshold
500_000  → exact threshold
500_001  → just above threshold
```

These three values are especially useful because they distinguish `<`, `<=`, `>`, and `>=` bugs. Testing 100,000 and 200,000 exercises the same path twice, adding test count without much new evidence.

### General Properties

Beyond fixed examples, you can state general properties:

```text
For all basketMinor >= 500000:
    feeMinor(basketMinor, false) == 0
    feeMinor(basketMinor, true) == 0

For all 0 <= basketMinor < 500000:
    feeMinor(basketMinor, false) == 30000
    feeMinor(basketMinor, true) == 55000

For all basketMinor < 0:
    feeMinor(...) rejects input
```

Property-based testing generates many inputs per domain, catching bugs beyond hand-picked examples. Still, running a property finitely many times **does not prove** correctness for all `long` values. Moreover, if the property borrows the same flawed formula from production code, test and implementation agree on the bug.

### Combining Multiple Oracle Types

| Oracle type | Question asked | Example |
| --- | --- | --- |
| Exact output | What must the exact value be? | Fee at exact threshold must be 0. |
| Invariant | What must always hold? | Fee is non-negative for valid inputs. |
| Relational/metamorphic | How should two runs relate? | Once already free, enabling express must not raise the fee. |
| State and side effects | Which actions must/must not happen? | Send no notification when activation is rejected. |
| Contracted error | How must bad inputs be handled? | Negative subtotal is rejected before processing. |

Not every property holds in every domain. "Fee never rises as subtotal rises" only holds if the fee table guarantees monotonicity. With shipping zones, weights, or extra surcharges, restate properties with the added conditions.

## 12. Test Quality Metrics Must Be Used Together

A dashboard can combine:

| Information | What it helps assess | What not to do |
| --- | --- | --- |
| Line coverage | Find unexecuted code areas. | Treat line percentage as probability of correctness. |
| Branch coverage | Find decisions missing branch execution. | Assume all condition combinations were tested. |
| Mutation score | Assess whether tests catch planted faults. | Assume every surviving mutant is a production bug. |
| Requirement–test mapping | Check which critical rules have evidence. | Count "has a test" without reviewing assertions. |
| Test duration / flakiness | Know whether feedback is stable and timely. | Delete vital tests just because they run slowly. |
| Production defects | Spot trends and escaped scenarios. | Blame a single metric as the sole root cause. |
| Test data and failure scenarios | Understand the verified domain. | Run only happy paths and declare sufficient coverage. |

Metrics should drive **engineering decisions**. If branch coverage in payments is low and mutation testing shows error-handling conditions lack checks, write tests for real failure paths rather than adding empty assertions elsewhere to polish numbers.

### Should Coverage Thresholds Be Enforced?

CI thresholds help catch sudden regressions, provided you:

- Define clear **scope and coverage type**.
- Prevent teams from dropping useful tests or writing dummy tests just to hit quotas.
- Prioritize **new or changed code** and high-risk areas alongside a plan for legacy debt.
- Review coverage exclusions so critical classes are not quietly dropped from the denominator.
- Never use one generic percentage to certify safety for payments, authorization, or concurrency logic.

**100% line coverage** can be feasible in a small function; it still does not prove every behavior is right. **100% branch coverage** can still miss spec mistakes, unmodeled conditions, boundary values, or concurrency interleavings.

## 13. A Systematic Workflow for Reading Reports and Improving Tests

Suppose after a change cycle, a module reports **92% line coverage but 66% branch coverage**. Do not blindly add tests to push the number up; follow these steps:

1. **Verify report validity:** did tests actually pass, is the report fresh, and are sources/builds/scopes right?
2. **Locate untested areas:** open class/method views to see which branches are missing, not just top-level totals.
3. **Check against contracts:** does an uncovered branch handle invalid input, boundaries, I/O errors, retries, missing permissions, or impossible states?
4. **Assess risk:** what is the impact on money, data, permissions, resources, and users?
5. **Write tests with targeted assertions:** take expectations from specs, include boundary/negative cases, and verify side effects when needed.
6. **Run mental or tool-based mutations:** if you flip an operator or drop a call, does a test fail for the right reason?
7. **Do not mask gaps with dummy tests:** avoid tests that merely execute code without verifying outcomes.
8. **Keep tests resilient:** isolate data, remove random time dependencies, use fakes at the right layer, and write integration tests when needed.
9. **Re-measure and explain changes:** which coverage rose, which mutants died, and which business rules gained protection?

A PR may barely budge line coverage while adding exact payment-threshold tests or post-commit disconnect handling. The **protective value of those tests** can far exceed the percentage gain.

### When a Branch Is Hard or Impossible to Reach

Not all uncovered code merits forced tests. A branch may be defensive yet nearly unreachable under upstream invariants, dead code, or suited for integration rather than unit tests. In those cases:

- Prove the path unreachable from verified preconditions, **if genuinely impossible**.
- Remove dead code if unnecessary.
- Keep defensive branches with documented rationale if protecting a key boundary.
- Test at the proper level, such as filesystem/DB errors in integration tests.

Never feed illegal inputs violating lower-layer contracts just to force a branch green and celebrate a higher percentage.

## 14. Common Misconceptions

**"95% coverage means 95% of business cases work."** No. Coverage only reflects code executed under the tool's model.

**"If every line is green, there are no bugs left."** A single line can hold two branches or compute the wrong value while running. Assertions might also be too weak.

**"A test with at least one assertion is high quality."** An assertion comparing actual to itself, checking non-null, or checking an unrelated field does not guard the contract.

**"Adding more assertions is always better."** Duplicate assertions or assertions tied to internal details create brittle suites without catching more bugs.

**"Higher mutation score proves software is correct."** Mutation testing checks only synthetic edits. Scores depend on operators, equivalent mutants, and scope; it never proves requirements right.

**"Unit tests alone suffice for a service."** Invariants across databases, networks, security, and concurrency are not protected by plain Java fakes.

**"Exercising error paths breaks code."** No. Contracted failure paths need tests using fakes, controlled fault injection, or isolated integration setups.

**"Block PRs whenever coverage drops, regardless of relevance."** Thresholds work when paired with scope, context, and review—never as targets optimized instead of quality.

**"Coverage reports from two environments naturally match."** Different JDKs, test scopes, tool versions, generated bytecode, and exclusions alter numbers. Document measurement conditions.

## 15. Code Review Checklist

When reviewing a PR adding or updating tests:

1. **Which requirement does the test protect?** Does it state a clear scenario and independent expected result?
2. **Do inputs cover boundaries and rejected cases?** Are `<`, `<=`, `>`, and `>=` distinguished?
3. **Are assertions strong enough?** If you swap the right output for a plausible wrong value, does the test fail?
4. **Are side effects and "must-not-happen" behaviors verified?** Especially notifications, DB writes, payments, and events.
5. **Where are coverage gaps?** Are critical error branches skipped, or only irrelevant generated code?
6. **Are tests independent of implementation and environment?** Avoid reusing production logic for expected values or relying on execution order.
7. **Are there brittle test signs?** Matching exact debug text, logs, internal ordering, or timing outside the contract.
8. **Does any metric report include full context?** Tool, code scope, test suite, commit, and exclusions.
9. **Is there a separate verification plan for issues unit tests cannot catch?** Integration, concurrency, real time, and external providers.

A good test does not have to be long. It must **explain why this state is right and which discrepancy makes it fail**.

## 16. Self-Check Questions

**Question 1.** A class achieves 100% line coverage but only 70% branch coverage. Is that a contradiction?

*Hint:* No. A single line can execute without exercising every outcome of a condition or branching operator on that line.

**Question 2.** A test checks `assertTrue(fee >= 0)` for a 500,000 order. Why hasn't it verified free shipping?

*Hint:* A fee of 30,000 is also non-negative. The exact-threshold contract requires 0, so the assertion must check that exact value.

**Question 3.** A mutant changing `basketMinor >= 500000` to `basketMinor > 500000` survives. Which test is missing?

*Hint:* A test with input **exactly 500,000** expecting fee 0. Inputs far from the threshold cannot distinguish those operators.

**Question 4.** A test only asserts `activate(...) == false` when unapproved. Does it guarantee no email was sent?

*Hint:* No. You need a fake/mock or integration test verifying send count equals 0 on the rejected path.

**Question 5.** Why can an API have high branch coverage yet return JSON with the wrong currency unit?

*Hint:* Coverage does not inspect data semantics; tests must assert exact values and units at the HTTP/serialization boundary.

**Question 6.** A mutant survives, yet under the contract it cannot alter observable behavior. Should you force a test to kill it?

*Hint:* Not if it is genuinely an equivalent mutant. Review and account for it in your analysis instead of asserting non-contract internals.

**Question 7.** Two projects both have 90% line coverage. Can we conclude their test suites have equal quality?

*Hint:* No. Code scope, risk level, assertion quality, branch rates, mutation scores, and tested defect classes can differ completely.

## Key Takeaways

- **Coverage tells which code ran**, not whether every behavior in that code is correct.
- **Line, branch, condition, and path coverage** carry distinct meanings; read the exact metric type and tool rules.
- **Valuable assertions need a contract-based oracle**, catch wrong values, and protect boundaries, errors, and key side effects.
- **Mutation testing** exposes areas insensitive to faulty changes, yet is not absolute proof of correctness.
- **Assessing test quality requires multiple forms of evidence:** coverage, requirement–test mapping, assertions, mutation, integration tests, and real defect data.
- **Do not chase percentages for pretty dashboards.** Prioritize tests that stop critical business bugs and let maintainers change code confidently.

**The core question when inspecting any test:** "If the implementation still executes these lines yet returns the wrong value, wrong state, or an unwanted side effect, which assertion will catch it?"
