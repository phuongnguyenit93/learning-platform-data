# Code Coverage and Why Percentages Do Not Prove Quality

## 1. The problem: how much code was executed, and what was actually verified?

In software testing, **coverage** is a family of metrics indicating how much of a target artifact has been executed or exercised by tests. That target can be statements, control branches, logical conditions, business requirements, or a defined set of scenarios.

For example, a report showing *90% line coverage* generally means that within the measured scope, 90% of executable source lines ran at least once during the test run. This number is helpful: it locates code that **has never been executed in tests**. However, it does not tell you whether tests caught wrong outputs, checked data boundaries, or protected critical requirements.

Distinguish three questions:

1. **Was that code executed?** Execution coverage helps answer this.
2. **Was the right behavior observed and verified?** Requires result checks (*assertions*), specifications, and meaningful test data.
3. **If the code has a bug, can tests detect it?** Requires evaluating fault-detection strength via boundaries, negative cases, mutation testing, and other techniques.

A test can run through a function without asserting anything. Coverage still rises even if the function returns garbage. Therefore:

> **Coverage measures code execution within an observed scope; coverage does not by itself prove program correctness or test-suite quality.**

In computer science fundamentals, this bridges **control flow** in algorithms with **behavioral evidence**: traversing a path in a control-flow graph does not prove every input along that path behaves properly.

## 2. Common types of coverage

### 2.1. Statement and line coverage

- **Statement coverage:** proportion of executable statements run at least once.
- **Line coverage:** proportion of executable source lines run at least once, according to how the tool defines and maps lines.

General formula:

```text
Coverage (%) = (Covered units / Coverable units) × 100
```

Here, a "unit" may be a line, statement, branch, or requirement depending on the metric. The denominator also depends on configured scope: project source files, excluded paths, generated code, and how tools treat non-executable lines.

Line and statement coverage are close, yet **do not always match**: one line can hold several statements, while a single statement can span multiple lines.

### 2.2. Branch coverage

**Branch coverage** measures whether each outcome of control-flow branches has executed, such as both the true and false paths of an `if`. It exposes gaps that line counts alone obscure.

```python
def category(score):
    if score >= 50:
        return "pass"
    return "fail"
```

Testing only `category(80)` runs the `True` path, leaving the `False` path untested. Testing both `80` and `30` covers both branches of this decision. Still, running both branches does not show whether the boundary at `49`/`50` was tested.

### 2.3. Condition coverage

A decision can combine multiple sub-conditions:

```python
if account_active and (email_verified or is_admin):
    allow_login()
```

**Condition coverage** checks whether each boolean sub-expression took both true and false values during testing. Because `and` and `or` use *short-circuit* evaluation (stopping once the outcome is known), not every sub-condition is evaluated on every run. Tools differ in definitions and support levels.

**MC/DC** (*Modified Condition/Decision Coverage*) goes further: each sub-condition must be shown to **independently affect** the overall decision outcome across suitable pairs of cases. This technique matters in high-assurance domains, though exact definitions and tool rules must be understood before interpreting numbers.

### 2.4. Path coverage

**Path coverage** considers execution paths through the control-flow graph. With many branches, loops, and function calls, path counts grow explosively; loops can theoretically generate infinitely many paths. Consequently, "100% of all paths" is rarely a feasible target in real programs.

| Coverage type | Question answered | What remains unguaranteed |
| --- | --- | --- |
| Line/statement | Which code executed? | Whether outputs were verified properly |
| Branch | Were control-flow turns traversed? | All input combinations and boundary values |
| Condition | Did each sub-expression take true/false? | Independent impact or business correctness |
| MC/DC | Did each sub-condition show independent effect? | Spec quality, integration, or system behavior |
| Path | Which decision sequences ran? | Exhaustive feasibility and data-driven bugs |
| Requirement/scenario | Which requirements/scenarios link to tests? | Strength of linked tests and spec completeness |

**Note:** A report stating "100% coverage" without specifying the metric type, code scope, configuration, and executed test suite cannot be properly interpreted.

## 3. Example: 100% branch coverage while violating business rules

Suppose a store has shipping fee rules:

- **Non-members** get free shipping for orders from **500,000 VND**.
- **Members** get free shipping for orders from **300,000 VND**.
- All other orders pay **30,000 VND**.
- `total` is a non-negative order amount; `member` is a Boolean.

A developer accidentally writes:

```python
# shipping.py — buggy version
def shipping_fee(total: int, member: bool) -> int:
    if total >= 500_000 or member:
        return 0
    return 30_000
```

With `or member`, **every member gets free shipping**, even on a 100,000 VND order. This violates the 300,000 VND threshold rule.

An initial test suite:

```python
from shipping import shipping_fee

def test_free_shipping_for_large_order():
    assert shipping_fee(600_000, False) == 0

def test_shipping_for_small_nonmember_order():
    assert shipping_fee(200_000, False) == 30_000
```

Measuring only `shipping_fee` in this version, these two tests execute **every executable statement** and **both outcomes of the `if` branch**. Thus, line, statement, and branch coverage tools can report **100%** for this function. Both `assert` statements pass.

Yet an essential case is missing:

```python
def test_small_member_still_pays_shipping():
    assert shipping_fee(100_000, True) == 30_000
```

This third test **fails** against the buggy code because the function returns `0`. Notice: adding this test may **not increase line or branch coverage at all**, since all corresponding lines and branches already executed. Still, it makes the test suite **markedly better** by catching a real business defect.

Fixed version:

```python
# shipping.py — compliant with rules and input validation
def shipping_fee(total: int, member: bool) -> int:
    if total < 0:
        raise ValueError("total must be non-negative")

    if total >= 500_000 or (member and total >= 300_000):
        return 0
    return 30_000
```

The free-shipping condition now expresses two independent cases: total reaches 500,000 VND, **or** customer is a member **and** total reaches 300,000 VND. Checking `total < 0` clarifies the function's precondition: if negative inputs are valid in some system context, a different policy may be chosen, but specification and tests must match consistently.

### 3.1. Designing tests from rules and boundaries

| Input: total | Member? | Expected fee | What to verify |
| ---: | :---: | ---: | --- |
| 0 | No | 30,000 | Lowest valid value |
| 299,999 | Yes | 30,000 | Immediately below member threshold |
| 300,000 | Yes | 0 | Exactly at member threshold |
| 300,001 | Yes | 0 | Immediately above member threshold |
| 499,999 | No | 30,000 | Immediately below regular threshold |
| 500,000 | No | 0 | Exactly at regular threshold |
| 500,001 | No | 0 | Immediately above regular threshold |
| 100,000 | Yes | 30,000 | Catches the `or member` bug |
| -1 | Any | Raises `ValueError` | Invalid input |

These cases can be written as a parameterized table:

```python
import pytest
from shipping import shipping_fee

@pytest.mark.parametrize(
    "total,member,expected",
    [
        (0, False, 30_000),
        (299_999, True, 30_000),
        (300_000, True, 0),
        (300_001, True, 0),
        (499_999, False, 30_000),
        (500_000, False, 0),
        (500_001, False, 0),
        (100_000, True, 30_000),
    ],
)
def test_shipping_fee_rules(total, member, expected):
    assert shipping_fee(total, member) == expected

def test_shipping_fee_rejects_negative_total():
    with pytest.raises(ValueError):
        shipping_fee(-1, False)
```

The example illustrates three techniques that complement coverage:

1. **Equivalence partitioning:** choose representatives of input groups handled identically (member/non-member, below/at threshold).
2. **Boundary value analysis:** test just below, at, and above each threshold.
3. **Negative testing:** verify behavior on invalid inputs or abnormal states.

More test cases are not automatically better. Quality comes from selecting cases capable of distinguishing a correct implementation from plausible faulty ones.

## 4. Why a high percentage still does not prove quality

### 4.1. Execution differs from result verification

```python
def test_user_creation():
    create_user("mai@example.com")  # Only calls the function; asserts nothing
```

If the call throws no exception, the test may be marked passing. It proves nothing about whether the user was saved, email normalized, password protected, transaction committed, or notification sent exactly once.

A test needs a **test oracle** to define correctness: expected values, system state, invariants, API contracts, or observable events. Without a reliable oracle, executing many lines still yields weak evidence.

### 4.2. One branch can hold infinitely many data cases

The condition `age >= 18` has two branches, yet each branch covers many inputs. Covering both branches with `age=20` and `age=15` leaves boundaries `17` and `18`, missing data, wrong types, negative numbers, and huge values untested. A test suite built on proper **equivalence classes** and **boundaries** catches bugs missed by dozens of ordinary cases.

### 4.3. State, data, and interactions do not live inside individual lines

Bugs often surface only under combined conditions: missing user permissions, expired sessions, different timezones, Unicode input, database lag, retried jobs, stale caches, or two concurrent requests. Unit coverage in isolation does not verify component interactions.

For instance, a balance-deduction function may work in every individual call, yet when two concurrent requests read the same initial balance, unsynchronized updates cause a **lost update**. Both executions traverse similar lines; coverage proves neither atomicity nor consistency.

### 4.4. Uncovered code is not always high priority, and covered code is not always safe

A rare error-logging branch might temporarily remain uncovered, while a payment flow is executed yet lacks currency, rounding, and duplicate-transaction checks. Risk assessment requires examining **failure impact**, **likelihood**, and **detection strength**, not just overall percentages.

### 4.5. Denominators can differ

Two teams both reporting `85%` may measure completely different scopes:

- Team A measures only new business code; Team B measures integration and legacy code too.
- Team A excludes many files or branches; Team B keeps them.
- Team A measures lines; Team B measures branches.
- Team A runs unit tests; Team B combines unit and integration tests while some code runs uninstrumented.

Always inspect **measurement configuration and exclusions** before comparing numbers. Never assume percentages across two projects or tool versions are equivalent.

### 4.6. Tests and reports themselves can be flawed

Possibilities include: mocks misrepresenting real systems, tests asserting values produced by the code under test itself, test environments diverging from production, *flaky* tests, stale reports, or coverage collectors missing child processes. Distinguish **measurement data quality** from **test quality**.

## 5. Testing approaches that complement coverage

Coverage should be used as a map pointing to untested areas; the following techniques add evidence of correctness and fault tolerance.

| Technique | How it is used | Gaps it helps uncover |
| --- | --- | --- |
| Requirements-based testing | Turn rules into input/output examples and acceptance criteria | Omitted or misunderstood business rules |
| Equivalence partitioning & BVA | Select input groups and lower/upper boundary points | Wrong comparison operators, wrong thresholds |
| Property-based testing | Check invariants over many generated inputs | Broken input-output relations, overlooked edge cases |
| Mutation testing | Deliberately alter code to see if tests fail | Weak test suites despite high coverage |
| Integration & contract tests | Test communication across services, DBs, queues, APIs | Contract mismatches, config, transactions, event order |
| Fault & recovery testing | Inject timeouts, disconnects, retries, crashes | Missing error handling and recovery |
| Performance, load & security | Measure under load; probe access control and malicious input | Slowness, bottlenecks, data leaks, privilege bypasses |
| Targeted manual exploration | Probe unexpected behaviors and user perspectives | Implicit assumptions never codified in tests |

### 5.1. Property-based testing

You do not need to enumerate every subtotal to verify consistency of `shipping_fee`. From business rules, deduce **invariants**:

- Fee always belongs to `{0, 30_000}` for valid inputs.
- For the same order, switching from non-member to member **must never increase the fee**.
- For a fixed membership status, increasing subtotal **must never increase the fee**.
- Orders of 500,000 VND or more always ship free for both customer tiers.

Invariants strengthen testing across large input domains. Still, they must reflect real specifications: a wrong invariant causes tests to enforce mistakes consistently.

### 5.2. Mutation testing: measuring fault-detection strength

In *mutation testing*, a tool generates small deliberate code variations called **mutants**: changing `>=` to `>`, `and` to `or`, altering threshold constants, or changing return values. Running the test suite against each mutant:

- A mutant is **killed** when at least one test fails due to the change.
- A mutant **survived** when the suite still passes—a sign of missing cases or weak assertions.
- Some mutants are **equivalent**: syntactically changed yet behaviorally identical on the valid domain; tests cannot be expected to distinguish them from the original program.

A common metric is:

```text
Mutation score = Killed mutants
                 / Valid non-equivalent mutants × 100%
```

In practice, tools differ in how they count timeouts, compile errors, uncovered mutants, and equivalent mutants. Check a tool's scoring rules before comparing numbers.

In the shipping-fee example, mutating `total >= 300_000` to `total > 300_000` is killed by a test at **exactly 300,000**; tests at 100,000 and 400,000 cannot tell the two versions apart. Mutation testing highlights why hitting **exact boundaries** matters more than merely executing lines.

Mutation score is also **not absolute proof** of quality: mutant quality, specs, measurement scope, and defect realism all impose limits.

## 6. Using coverage tools effectively

In Python, `pytest` with `pytest-cov` can measure line and branch coverage. Illustrative example for `shipping.py` and its tests:

```bash
python -m pytest --cov=shipping --cov-branch --cov-report=term-missing
```

This command requires `pytest` and `pytest-cov` in the environment. It prints percentages and lists unexecuted lines or branches. `coverage.py` can also be invoked directly:

```bash
coverage run --branch -m pytest
coverage report -m
```

These are **illustrative commands**, not actual measurements from this lesson. Reports depend on source code, test suite, tool version, and configuration at runtime.

Read reports in order:

1. **Scope:** Which modules/files are measured? Is critical code excluded?
2. **Unit:** Is the percentage line, statement, or branch? Are compound-expression branches tracked?
3. **Uncovered regions:** What risks do missing lines/branches carry? Are there unreachable paths, dead code, or error handlers?
4. **Assertions and scenarios:** Were executed lines checked for outcomes? Are boundaries, invalid states, and side effects tested?
5. **Reliability:** Are tests isolated, stable, run in a representative environment, and accurately instrumented?

When a branch is uncovered, check whether a test scenario is missing or the branch is unreachable due to an invariant enforced upstream. If genuinely unreachable, document why or simplify the design instead of writing fake tests just to boost numbers.

### 6.1. Reading two sample reports

Suppose two modules show the following illustrative numbers (not real measurements):

| Module | Line coverage | Branch coverage | Mutation score | Investigation notes |
| --- | ---: | ---: | ---: | --- |
| A | 96% | 65% | 30% | Many branches untested; many faulty edits undetected by tests |
| B | 84% | 80% | 76% | Lower line percentage, yet inspect test quality and uncovered code |

Do not jump to "B is higher quality than A," because complexity, risk, scope, and mutants can differ. Still, these figures show **96% line coverage** in A is no reason to skip inspecting branches and assertion effectiveness.

## 7. Building a meaningful coverage strategy

To put coverage to proper use, organize testing around behavior and risk:

**Step 1 — Identify critical requirements.** Document business rules, input/output contracts, error cases, data-safety conditions, and non-functional requirements. For shipping fees, thresholds 300,000 and 500,000 are must-test points.

**Step 2 — Analyze control and data flow.** Examine branches, conditions, loops, states, and inputs for overlooked paths. For compound booleans, test cases isolating each condition's effect.

**Step 3 — Write strong assertions.** Verify return values and required side effects: saved data, emitted event counts, error responses, access permissions. Avoid merely calling functions or asserting outputs generated by the same logic under test.

**Step 4 — Measure coverage to spot gaps.** Inspect newly changed code (*diff coverage*) and critical uncovered areas. Use coverage thresholds as hygiene alerts if helpful, never treating a fixed percentage like 80% or 100% as a certificate of quality.

**Step 5 — Strengthen fault detection.** Add boundary, property, mutation, contract, and integration tests matching risk. A new test that catches a bug without raising coverage is still major progress.

**Step 6 — Evaluate in operations.** Combine test outcomes with escaped production defects, runtime telemetry, flaky-test rates, and incident root-cause analysis. Automated test coverage does not replace live system monitoring.

Practical principles:

- **Prioritize high-consequence code:** payments, authorization, data consistency, core algorithms.
- **Track trends over a consistent scope:** dropping coverage after a change signals missing tests for new code.
- **Do not game metrics:** writing assertion-free tests just to touch lines, excluding files arbitrarily, or mocking away core logic makes reports look nice while lowering real value.
- **Document justified exclusions:** unreachable or hard-to-instrument code should be explained so readers understand metric limits.
- **Keep measurement tools and configs consistent:** if settings change, note it to avoid misleading run-to-run comparisons.

## 8. Computer science perspective: control flow and limits of observation

A program can be represented by a **control-flow graph (CFG)**: nodes represent basic blocks, and edges represent possible transfers of control. Branch coverage corresponds to traversing relevant edges; path coverage observes edge sequences.

Yet the same CFG path can be triggered by vastly different data states. For example, `total >= 500_000` is taken by both `500_000` and `10_000_000`, while overflow, rounding, or currency conversion bugs may occur only on extreme values or specific types. A CFG primarily describes **how control moves**, not **data semantics** or **external requirements**.

Likewise, testing is finite sampling over inputs, states, and environments; a high execution percentage does not convert a finite sample into a formal proof over all behaviors. Certain properties can be proved via static analysis, model checking, or formal methods under specified assumptions, though those techniques carry their own assumptions and limits.

The essential bridge between computer science and software engineering is: **coverage describes what structures were observed; specifications and checks determine what that observation means.**

## 9. Checking comprehension

**Scenario A.** A team adds 10 tests; line coverage stays at 92%, yet they catch a currency rounding boundary bug. Was that work valuable?

**Answer:** Yes. Test quality improved by catching an important defect. The lines had executed before, yet never with data capable of exposing the flaw.

**Scenario B.** A module has 100% branch coverage and all tests pass. Can we conclude every input produces the right result?

**Answer:** No. One branch covers many data cases; tests may also lack assertions, have wrong oracles, or misrepresent operational conditions. Revisit rules, boundaries, invariants, and related risks.

**Scenario C.** An uncovered section is the database disconnect error handler. What should the team do?

**Answer:** Assess risk, define expected behavior on disconnect, add fault-injection/integration tests if feasible, and verify error messages, rollbacks, retries, and recovery. The goal is proving failure behavior, not just turning report lines green.

**Scenario D.** How can adding `assert shipping_fee(300_000, True) == 0` help even when branch coverage does not change?

**Answer:** It tests the exact member boundary and catches replacing `>=` with `>`. This illustrates the value of specification-based testing and mutation testing beyond coverage percentages.

## 10. Key takeaways

**Coverage is a diagnostic tool for finding test gaps, not a certificate of quality.** Read exact metric names and scopes, use them to locate unexecuted lines/branches, then pair them with requirements, assertions, boundary values, mutation testing, integration tests, operational defects, and risk analysis. The most useful question is not only "what percentage did we hit?", but **"which behaviors has the suite proved, and which critical bugs could still slip through?"**
