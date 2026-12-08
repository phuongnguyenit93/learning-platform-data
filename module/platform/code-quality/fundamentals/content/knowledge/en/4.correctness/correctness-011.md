# Limits of Reasoning, Testing, and Automated Analysis

In the **Correctness** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore what makes source code **reliable, understandable, and easy to change**. When evaluating correctness, three common sources of evidence are **program reasoning**, **testing**, and **automated analysis**. Each catches different categories of defects, yet each carries its own assumptions and limitations.

A program that passes every test can still fail on an untested input. Code that looks reasonable on inspection can still fail from integer overflow, concurrent execution, or an unclarified requirement detail. Even an analyzer reporting “no issues found” can only make conclusions within the **scope of properties and models it actually checks**.

This lesson guides you in combining multiple sources of evidence for engineering decisions while avoiding the confusion between **“no bugs found yet”** and **“proven bug-free.”**

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain how program correctness is always bound to requirements, preconditions, and execution environment.
2. Distinguish what a logical argument, a test case, and an analysis tool can establish.
3. Explain limitations such as huge input spaces, the *test oracle* problem, overflow, path explosion, and gaps between models and real systems.
4. Interpret *coverage*, static analysis, property-based testing, and mutation testing results accurately.
5. Select multiple kinds of evidence for critical requirements, especially when Java code performs arithmetic, accesses databases, or handles concurrency.
6. Document assumptions and verification scope so others can review and maintain code safely.

## 2. First, What Does “Correct” Mean?

Correctness does not exist independently of a **specification**. To conclude a function is correct, answer at least:

- **Valid inputs:** which values and states may appear?
- **Outputs and side effects:** what must the function return, persist, or emit?
- **Boundary cases:** how are exact thresholds, zero, empty values, expiration instants, or limit overflows handled?
- **Environmental conditions:** can it be called concurrently, can data change between steps, can external dependencies fail?
- **Required scope:** are we verifying a single calculation, a transaction, an API, or an entire user journey?

For example, the requirement “disallow transactions exceeding the limit” is still unclear. Does the limit apply per transaction or daily total? In which time zone? Do pending transactions count toward the limit? What must happen when two requests arrive simultaneously?

If the specification is vague or misaligned with actual needs, a program can be **correct relative to the specification in use** while still failing product goals. This explains why checking correctness against a spec (*verification*) and checking whether the product solves the right need (*validation*) are related yet distinct questions.

### 2.1. Distinguishing Claim Strength

| Claim | What Can Be Concluded? | What Cannot Be Inferred Immediately? |
| --- | --- | --- |
| “I read the code and it looks reasonable.” | A logic review occurred, potentially spotting some oversights. | That all inputs and states work properly. |
| “All 10,000 tests passed.” | Those runs matched the checked expected outcomes. | That no failing cases exist among untested scenarios. |
| “Line coverage reached 100%.” | Every measured line executed during the test run. | That assertions were strong enough or all branches/values are right. |
| “Static analyzer reported zero warnings.” | The tool found no alerts within its current analysis scope and config. | That the code is completely bug-free. |
| “Proven property P under assumptions A.” | If the model, inference rules, and assumptions A hold, P is guaranteed accordingly. | That P still holds if assumptions break or system scope changes. |

A trustworthy technical conclusion explicitly states **target, property, conditions, and evidence**.

## 3. Program Reasoning: Where It Is Strong and Where It Stops

**Reasoning** uses logic, programming-language semantics, and known conditions to explain why a program must or cannot produce a given outcome. Reasoning can be informal (code review, explaining invariants) or more formal (specifications and proofs in a logical system).

### 3.1. Preconditions, Postconditions, and Invariants

Consider a function accepting only non-negative amounts. We can state:

- **Precondition:** `amount >= 0`.
- **Postcondition:** result is non-negative and does not exceed a defined limit.
- **Invariant:** total used never exceeds the limit after any valid update.

In Hoare logic, a compact notation is:

`{P} C {Q}`

Here `P` is the precondition, `C` is the code block, and `Q` is the postcondition. This usually expresses **partial correctness**: if `P` holds and `C` terminates, `Q` holds. Proving **total correctness** additionally requires arguing that execution terminates. For code calling APIs, reading unbounded streams, or waiting on locks, termination is non-trivial.

In everyday Java practice, stating invariants in plain language is already very valuable:

> “After every accepted transaction, the daily total is always non-negative and never exceeds the limit.”

This gives reviewers a concrete condition to protect, from which validation checks and high-value test cases follow.

### 3.2. Reasoning Must Rest on Accurate Assumptions

A mathematical argument over unbounded integers can fail when applied to Java `int` or `long` because machine integers have finite ranges. Example:

~~~java
long used = Long.MAX_VALUE - 5;
long incoming = 10;
long limit = Long.MAX_VALUE;

boolean allowed = used + incoming <= limit;
System.out.println(allowed); // true due to long overflow
~~~

In ordinary arithmetic, the sum exceeds `Long.MAX_VALUE` and cannot be accepted. Yet adding two `long` values wraps past the representable bound into a negative number, making the comparison return `true`. Java does not automatically throw an exception on ordinary `long` addition overflow.

If a reviewer applies only real-number arithmetic (“adding positive money increases the total”), that reasoning misses crucial assumptions about **value ranges and machine semantics**.

### 3.3. Reading Code and Proving Are Not the Same Activity

Code review catches logic flaws, edge cases, inconsistent exception handling, and confusing code. Yet reviewers rarely trace every execution path. As branches and states grow, missed paths become more likely.

Formal proofs can be much stronger for **explicitly modeled properties**, yet they still depend on trusting that:

- The specification truly expresses the desired behavior.
- Preconditions and environmental assumptions hold.
- Models of libraries, runtime, threads, and I/O match reality closely enough.
- The conclusion's scope covers the actual running code and deployment setup.

A valid proof for an isolated calculation helper does not automatically prove an entire database transaction calling that helper is correct.

### 3.4. Fundamental Limits of General Analysis

For sufficiently general programs, no algorithm exists that always terminates and accurately decides arbitrary behavioral properties for every program. The **Halting Problem** is the classic example: no general decider can rightly answer whether every arbitrary program halts on a given input.

This **does not mean** no program can be proven, or that automated analysis is useless. Over finite domains, restricted languages, or specific properties, complete checking or proving remains possible. The limit arises when demanding a universal perfect tool for **every program and every behavior**.

## 4. Testing: Concrete Execution Evidence and Its Gaps

**Testing** runs the program on chosen scenarios and compares observed behavior against **expectations**. A valid failing test pinpoints a concrete discrepancy; a passing test shows the checked conditions uncovered no discrepancy.

### 4.1. The State Space Often Dwarfs Test Counts

Even a function taking two `int` values has a huge number of input pairs. In real systems, outcomes also depend on database state, wall-clock time, thread scheduling, network behavior, configuration, and external service versions.

Testing typically selects representatives via techniques such as:

- **Equivalence partitioning:** choosing typical cases from input groups expected to behave alike.
- **Boundary value analysis:** checking at, just below, and just above thresholds.
- **Decision-table testing:** combining business conditions affecting the outcome.
- **State-transition testing:** prior state, incoming event, and resulting state.
- **Regression testing:** preserving scenarios that once caused bugs to catch recurrences.

These techniques systematize test selection, yet reliability still depends on **assumptions about equivalence classes** and **completeness of known rules**.

### 4.2. The Test Oracle Problem

The *test oracle* is the mechanism determining **what the right outcome must be**. If the oracle is wrong, tests can pass while the program violates real needs.

Example:

~~~java
int actualFee = shippingFee(500_000);
assertEquals(30_000, actualFee);
~~~

If the true requirement is “free shipping when subtotal is 500,000 or more,” this assertion reinforces a bug. Automated test runs cannot detect a mismatch between tests and specifications. You must review acceptance criteria with the business owner.

For systems where exact answers are hard to predict (optimization algorithms, simulations, big-data pipelines), you can test **properties** or **metamorphic relations across runs**—for instance, “adding a positively priced item never decreases the pre-discount total.” Yet these properties must also be right and may not cover the full specification.

### 4.3. Coverage Measures Execution, Not Correctness

Consider this example:

~~~java
int absolute(int x) {
    return x < 0 ? -x : x;
}
~~~

Tests with `x = -1` and `x = 1` cover both branches, yet miss `Integer.MIN_VALUE`. In Java, the positive magnitude of `Integer.MIN_VALUE` is unrepresentable in `int`; unary negation overflows and returns a negative value.

Line, branch, and condition coverage are useful metrics, yet they do not replace **assertion strength** and **meaningful input choices**. 100% coverage does not guarantee every case is right; low coverage signals unexecuted code without directly showing that the code has a bug.

### 4.4. Property-Based Testing, Fuzzing, and Mutation Testing

| Technique | Strengths | Limits |
| --- | --- | --- |
| **Property-based testing** | Generates diverse inputs under constraints; verifies general properties instead of listing every example. | Properties may be incomplete; generators may miss dangerous states. |
| **Fuzzing** | Feeds unusual, random, or coverage-guided inputs to find parsing errors, crashes, and invariant violations. | Cannot establish all business behavior is right; depends on generators and oracles. |
| **Mutation testing** | Intentionally alters code to see if tests catch behavioral changes. | Behaviorally equivalent mutants may survive; score does not equal proof of correctness. |
| **Integration / end-to-end testing** | Verifies multi-component interactions and flows closer to production. | Higher cost, harder environment control, still cannot cover every scenario. |

Results are most useful when teams understand which question each technique answers, rather than pursuing “push every metric to 100%” as a sole goal.

### 4.5. Stable Tests Can Still Miss Concurrency Bugs

A function can pass every sequential unit test yet fail when two requests mutate the same data concurrently. Isolated tests do not prove transaction atomicity; even multithreaded tests exercise only the schedules that happened to occur.

Likewise, mocks help isolate logic, yet overly idealized mocks can hide real API errors, timeouts, or malformed responses.

## 5. Automated Analysis: Tools Check Exactly What They Model

**Automated analysis** can run **without executing the program** (static analysis) or during/across executions (dynamic analysis). Here we focus on tools that uncover bugs or aid verification beyond hand-written test cases.

### 5.1. Compilers and Type Systems

The Java compiler catches many syntax errors, type mismatches, and language-rule violations before runtime. This provides strong evidence **within Java's type system**.

For instance, directly assigning a `String` to an `int` fails compilation. Yet cleanly compiling Java code can still:

- Implement the wrong discount or tax formula.
- Overflow `int` or `long` arithmetic.
- Dereference `null`, causing `NullPointerException` on some paths.
- Harbor race conditions across threads.
- Fail authorization, performance, or data-consistency requirements.

**Compiling cleanly is necessary, not equivalent to business correctness.**

### 5.2. Static Analysis and Warnings

A static analyzer can spot risky patterns such as:

- Resources opened and left unclosed on an analyzed path.
- Potentially null values later dereferenced.
- Unchecked parameters.
- Unreachable paths or infeasible conditions.
- Signs of unsafe security, data, or concurrency API usage.

Still, a warning is **a finding requiring contextual interpretation**, not always an actual bug. Likewise, zero warnings does not mean every property was checked.

### 5.3. Soundness and Completeness: Why False Positives and False Negatives Exist

For a defined defect class and model:

- A **sound** analysis for *proving absence of modeled defects* must account for all relevant behaviors; when the tool reports “safe,” it misses no defect within those assumptions.
- A **complete** analysis for *bug finding* reports no defects that do not exist under the model; in practice, exact meanings depend on how each tool defines findings or guarantees.

To stay fast and practical on large codebases, tools accept trade-offs:

| Tool Result | What May Be Happening | Appropriate Response |
| --- | --- | --- |
| **True positive**: reports real issue | An actual path violates the checked property. | Fix root cause and add regression evidence. |
| **False positive**: reports issue absent in real behavior | Conservative model unaware of a precondition or framework constraint. | Verify condition, add annotations, or suppress with justification. |
| **False negative**: misses real bug | Analysis lacks support for that bug class, hits resource limits, dynamic data, or incomplete model. | Use complementary checks: tests, reviews, boundary verification. |
| **No warnings** | No issues detected within analyzed scope. | Never extrapolate into proof of total absence of all bugs. |

One tool may prioritize soundness for certain properties and accept extra warnings; another prefers fewer warnings at the risk of misses. Do not generalize soundness or completeness to “all static analyzers.”

### 5.4. Symbolic Execution, Model Checking, and Resource Limits

**Symbolic execution** explores paths over symbolic inputs, accumulates constraints, and uses a solver to find concrete inputs triggering each path. It excels at finding concrete counterexamples, yet path counts explode across branches, loops, library calls, and environment interactions—often called **path explosion**.

**Model checking** verifies properties across a constructed state model. On a small finite model explored exhaustively, it yields strong guarantees for that model. When forced to bound trace length, state count, or abstract away system details, conclusions hold only within that bounded scope.

For example, exhaustively checking all states of a small state machine does not mean every behavior of a full Java application with database, thread scheduler, and network has been checked.

### 5.5. Dynamic Analysis Sees Real Execution, Only on Observed Runs

Profilers, race detectors, memory checkers, tracers, and runtime assertions detect problems along **executed paths**. They complement static analysis—especially for environment-dependent bugs—yet share testing's coverage limits.

## 6. Java Example: Three Perspectives on Overflow in a Limit Check

Consider a simple business requirement:

> A new amount is accepted when the daily amount already used plus the new amount **does not exceed** the daily limit.

Example assumptions:

- `usedCents` is daily amount used so far, `long` and non-negative.
- `incomingCents` is the new amount, `long` and **greater than 0**.
- `limitCents` is the daily limit, `long` and non-negative.
- If already used exceeds the limit, new transactions are rejected.
- We are checking **a pure decision function**, before performing concurrent state updates.

### 6.1. Version with a Hidden Bug

~~~java
public final class DailyLimit {
    private DailyLimit() {}

    public static boolean canAccept(long usedCents,
                                    long incomingCents,
                                    long limitCents) {
        if (usedCents < 0 || incomingCents <= 0 || limitCents < 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        return usedCents + incomingCents <= limitCents;
    }
}
~~~

The code is readable and works for many typical datasets:

- `usedCents = 90_000`, `incomingCents = 10_000`, `limitCents = 100_000` → `true`.
- `usedCents = 90_000`, `incomingCents = 10_001`, `limitCents = 100_000` → `false`.

Yet for `usedCents = Long.MAX_VALUE - 5`, `incomingCents = 10`, `limitCents = Long.MAX_VALUE`, `long` addition overflows into a negative number. The method returns `true` even though the mathematical sum exceeds the limit.

This defect is one that:

- **Reasoning** catches when examining the actual range of `long`.
- **Testing** catches if overflow boundary cases are chosen and asserted.
- **Automated analysis** may warn on if configured and capable of tracking arithmetic ranges. You cannot assume the Java compiler will warn about it.

### 6.2. Redesigning the Comparison to Avoid Addition Overflow

~~~java
public final class DailyLimit {
    private DailyLimit() {}

    public static boolean canAccept(long usedCents,
                                    long incomingCents,
                                    long limitCents) {
        if (usedCents < 0 || incomingCents <= 0 || limitCents < 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        return usedCents <= limitCents
                && incomingCents <= limitCents - usedCents;
    }
}
~~~

Why is this safer under the **stated preconditions**?

1. All inputs are non-negative, and `incomingCents` is positive.
2. If `usedCents > limitCents`, the first term is `false`; due to `&&` short-circuiting, Java skips the subtraction.
3. If `usedCents <= limitCents`, `limitCents - usedCents` lies in `[0, Long.MAX_VALUE]`, so it cannot overflow.
4. Comparing `incomingCents <= limitCents - usedCents` is equivalent to the mathematical sum not exceeding the limit, without computing a sum that risks overflow.

This reasoning **does not carry over unchanged** if non-negativity is removed or data types change. The preconditions themselves make the algebraic rearrangement safe in Java.

Another option is `Math.addExact(usedCents, incomingCents)`, which throws `ArithmeticException` on overflow and then handles the exception per contract. The subtraction form fits when we simply want `false` for over-limit amounts without needing the sum.

### 6.3. Unit Tests for Requirements and Dangerous Boundaries

In JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DailyLimitTest {
    @Test
    void acceptsExactlyAtLimit() {
        assertTrue(DailyLimit.canAccept(90_000, 10_000, 100_000));
    }

    @Test
    void rejectsOneUnitAboveLimit() {
        assertFalse(DailyLimit.canAccept(90_000, 10_001, 100_000));
    }

    @Test
    void rejectsOverflowingAddition() {
        assertFalse(DailyLimit.canAccept(
                Long.MAX_VALUE - 5, 10, Long.MAX_VALUE));
    }

    @Test
    void rejectsAlreadyExceededLimit() {
        assertFalse(DailyLimit.canAccept(110_000, 1, 100_000));
    }

    @Test
    void rejectsInvalidIncomingAmount() {
        assertThrows(IllegalArgumentException.class,
                () -> DailyLimit.canAccept(10_000, 0, 100_000));
    }
}
~~~

The third test catches the bug in the first version. The other tests verify exact limit, over limit, already-exceeded state, and input contract. They supply **execution evidence** for selected cases; the subtraction argument in the previous section explains why the solution holds across all other valid values.

### 6.4. Why “Correct at Function Level” Is Still Not Enough

Suppose two new transactions arrive simultaneously, each for 20,000, while `used` is 70,000 and `limit` is 100,000. If two threads both read 70,000 and independently call `canAccept(70_000, 20_000, 100_000)`, both receive `true`.

If both transactions are recorded, actual usage becomes 110,000 — exceeding the limit.

~~~text
Thread A                        Thread B
--------                        --------
Read used = 70,000              Read used = 70,000
Check +20,000 -> valid          Check +20,000 -> valid
Record +20,000                  Record +20,000
             \                  /
              Total recorded = 110,000
~~~

The bug lies in **atomicity and state-update coordination**, not in the isolated comparison. A production solution may require database transactions with locking, atomic conditional updates, or suitable isolation levels—depending on the DBMS and schema. Integration tests, concurrency analysis, and storage-layer verification are required.

Even if unit tests, static analysis, and reasoning on `DailyLimit` all pass, **the overall business operation can still fail** when the update site fails to enforce the same invariant.

## 7. Choosing Evidence Based on the Question to Answer

| Correctness Question | Evidence to Combine | Remaining Scope Limits |
| --- | --- | --- |
| Does the limit check avoid overflow? | Preconditions and reasoning over `long`; boundary tests; static analyzer checks if available. | Only within documented ranges and contract. |
| Can two concurrent requests exceed the limit? | Transaction and atomicity design review; concurrent integration tests; invariant monitoring. | Multithreaded tests do not exhaust all schedules; guarantees depend on DB and locking. |
| Does the API stay compatible for old clients? | Contract tests, schema validation, integration tests with supported client versions. | Only for specified versions, scenarios, and call patterns. |
| Does the discount rule match business policy? | Stakeholder acceptance criteria; decision tables; test oracle review; boundary cases. | A wrong or incomplete spec still lets tests pass for unwanted behavior. |
| Is code safe against malformed inputs? | Data contract checks, fuzzing, static analysis, exception and authorization tests. | Tools check specific bug classes; cannot infer universal safety. |
| Can an algorithm be proven to terminate? | Loop variant and precondition arguments; proof or analysis on an appropriate model. | Must account for unbounded waits like I/O and locks if in scope. |

### 7.1. More Tools Does Not Automatically Mean More Assurance

Five tools reporting a similar pattern do not necessarily provide five independent sources of evidence. Distinguish **property coverage**, **independence of assumptions**, and **verification quality**.

For example, a unit test written by the logic author may repeat the same wrong assumption. Acceptance-criteria review by a domain expert is an independent check capable of spotting discrepancies that adding more tests with the same oracle will never catch.

### 7.2. State the Exact Scope of Every Result

A useful report specifies:

- **Code version and config:** which commit, dependencies, and environment do results belong to?
- **Properties examined:** overflow freedom, null safety, limit enforcement, lost-update prevention, or something else?
- **Data and states:** which inputs, load levels, timestamps, or variants were checked?
- **Assumptions:** time zones, input validity, mock behavior, DB atomicity, tool settings?
- **What remains untested:** system boundaries, risk categories, or out-of-scope scenarios.

Presenting results this way makes conclusions easy to review and reuse as code evolves.

## 8. Common Misconceptions

### “With enough unit tests, no reasoning is needed”

False. Tests need oracles, input selection, and cannot cover the entire state space in non-trivial systems. Reasoning uncovers invariants, edge cases, and where transformations fail.

### “If the algorithm is proven, no tests are needed”

Proofs can be powerful, yet running software depends on implementation, config, libraries, connections, and environmental assumptions. Testing checks the model against reality and catches integration defects.

### “100% code coverage guarantees zero bugs”

False. Executed lines may lack strong assertions; coverage cannot prove correctness across all inputs, states, or execution schedules.

### “A silent static analyzer means the code is safe”

False. Check which defect classes the tool supports, analysis scope, exclusions, and known limits. Zero warnings may simply mean no bugs were found in the narrow classes checked.

### “Fuzzing means every weird input is tested”

False. Fuzzing exercises vast unusual inputs effectively, yet still depends on input generation, reaching deep paths, and having an oracle to detect failures.

### “A flaky test just needs to be rerun until it passes”

False. Flakiness often signals race conditions, time dependencies, or uncontrolled environments. Rerunning gathers traces; it never replaces root-cause investigation.

## 9. Practical Workflow to Raise Confidence When Changing Java Code

When receiving a requirement or bug report, follow this sequence:

1. **Clarify the specification:** write measurable acceptance criteria, preconditions, and out-of-scope cases.
2. **Identify invariants:** what must hold before and after the operation, even under errors or concurrent calls?
3. **Reason over risky paths:** examine numeric ranges, nulls, states, time, exceptions, contention, and external dependencies.
4. **Design purposeful tests:** pick normal, boundary, invalid-input, and past-incident cases; never execute code just to inflate coverage.
5. **Run appropriate tools:** compiler, linters, static analyzers, automated tests, and specialized checks for the defect classes of concern.
6. **Verify real boundaries:** use integration, contract, or end-to-end tests when verifying databases, APIs, permissions, time, or concurrency.
7. **Interpret results accurately:** which bugs were caught, which properties were protected, and where does evidence remain missing?
8. **Preserve regression evidence:** store tests, assumptions, and rationale for changes where future maintainers can inspect them.

Not every change needs every tool. Renaming a variable does not warrant formal modeling; changing monetary math and concurrency handling warrants deeper verification. **Investment should be proportional to risk and failure impact.**

## 10. Self-Assessment Exercises

### Scenario A: Find-Maximum Function

A team has a function returning the maximum value in an integer array. They wrote a test for a three-element positive array and it passed.

**Question:** which scenarios have evidence? What is missing?

**Hint:** clarify the contract for empty arrays, negative elements, duplicates, `Integer.MIN_VALUE`, `null`, and huge arrays. Specific handling depends on the API contract; never invent empty-array behavior without a requirement. You can reason via a loop invariant: after processing index `i`, `max` equals the maximum of the prefix already scanned.

### Scenario B: Tool Reports Safe

A static analyzer is enabled on a project and reports zero new warnings. In production, the app still fails when two requests update the same record.

**Question:** does the tool's result contradict the incident?

**Hint:** not necessarily. The tool may not analyze concurrent transaction behavior or lack a database model. Inspect the tool's supported scope, then analyze operation atomicity and write appropriate integration tests.

### Scenario C: Green Tests, Wrong Output

A developer receives “shipping fee is 0 for orders from 500,000 up.” Tests include only 200,000 and 600,000; all pass. Users complain orders of exactly 500,000 are still charged.

**Question:** what should be added and why?

**Hint:** add tests right on the threshold and adjacent to both sides. Review `>` vs. `>=` and confirm pre-/post-discount totals. New tests must come from clear business criteria, never copying the buggy version's behavior.

## 11. Checklist When Reviewing a “Code Is Correct” Claim

- [ ] I know which requirement “correct” refers to, and at which scope (function, module, or whole system).
- [ ] I have stated preconditions, postconditions, invalid inputs, and key boundary cases.
- [ ] Arithmetic operations were evaluated against actual Java type bounds.
- [ ] I know where the test oracle came from and had the right owner confirm it when needed.
- [ ] Tests contain behavioral assertions; coverage is not used as sole evidence.
- [ ] Automated analysis reports are interpreted according to defect class, configuration, and tool limits.
- [ ] External dependencies, transactions, concurrency, time, and environment failures were considered.
- [ ] Evidence is tied to a specific code version and test environment.
- [ ] Unproven or untested areas are documented clearly so future readers do not over-generalize.
- [ ] Verification effort is proportional to the real risk of the change.

## 12. Conclusion

**Reasoning** builds the explanation for why a property must hold under defined conditions. **Testing** provides concrete execution evidence and pinpoints counterexamples. **Automated analysis** broadens inspection scale, yet its guarantees depend on models, tools, configurations, and resources.

These three approaches complement one another. Toward the goal of **CODE_QUALITY_FUNDAMENTALS**—writing reliable, understandable, and easy-to-change code—what matters is accurately stating **properties to protect**, assembling appropriate evidence, and clarifying **assumptions and conclusion limits**. That way, maintainers can modify code with grounded confidence rather than relying on intuition or a single metric.
