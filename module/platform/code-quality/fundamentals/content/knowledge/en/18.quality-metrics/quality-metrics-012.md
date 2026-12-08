# Combining Metrics With Qualitative Reviews and Behavioral Evidence

A development team declares its shipping-fee calculation "meets quality" because **100% of lines were executed by tests**. Yet customers placing orders right at the free-shipping threshold still get charged. Another team shows relatively high complexity scores, yet those methods cleanly model explicit business state transitions backed by thorough transition tests. Looking only at a single number can mislead reviewers about both teams.

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **Quality Metrics** chapter, this lesson focuses on using **quantitative metrics**, **qualitative reviews**, and **behavioral evidence** as three complementary sources of insight, rather than turning one metric into the sole yardstick for "good code."

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **desired quality outcomes** from **proxy metrics** used to observe one aspect of quality.
- Read common metrics: test coverage, complexity, duplication, change frequency, static analysis warnings, and escaped production defects.
- Recognize conclusions that **cannot** be drawn from scores or percentages alone.
- Use code/design reviews to explain causes, impacts, and modifiability of code.
- Use tests with independent expectations, boundary checks, integration tests, and operational telemetry to verify critical behaviors.
- Build a **traceable** improvement decision from goal → metric → hypothesis → verification → action → outcome.

## 1. Why Does Quality Lack a Single Representative Number?

Code quality spans multiple attributes that interact and sometimes trade off: **correctness, readability, modifiability, testability, security, performance, reliability, and compatibility**. A feature may be crystal clear yet mishandle concurrency; a fast function may be fragile to edit or lack input validation.

Metrics make certain phenomena observable and comparable. Yet every metric **selects one narrow measurement scope**:

| Attribute of interest | Supporting metrics | What the metric does not prove on its own |
| --- | --- | --- |
| Testability | Line/branch coverage, mutation score | Test expectations match business rules; all states were considered |
| Understandability | Cyclomatic/cognitive complexity, method size | Naming and domain model clarity; soundness of design rationale |
| Modifiability | Duplication, coupling, change frequency, fix time | True cost of upcoming edits or architectural fit |
| Defect risk | Static-analysis findings, production bugs, recurring incidents | Every warning is a real bug; zero warnings means safe |
| Performance | Latency, throughput, memory allocations | Correct results or contract compliance across inputs |
| Operational reliability | Error rates, incident counts, recovery times | Absence of latent bugs or full feature exercise |

A metric has value only when you can state: **what it measures, in what scope, by what formula, and which decision it informs**.

### Metrics Are Signals, Not Verdicts

Think of reasoning across three layers:

~~~text
METRICS                 QUALITATIVE REVIEW          BEHAVIORAL EVIDENCE
"Is anything unusual?" -> "Why might it happen?" -> "What does the system actually do?"
         |                         |                         |
         +-------------------------+-------------------------+
                                   |
                                   v
                      CONTEXT-AWARE DECISION
                   (what to fix, why, how to verify)
~~~

For example, **low branch coverage** prompts the hypothesis "error-handling paths lack tests." A reviewer reading the code learns whether those branches represent critical business conditions. Then tests simulating infrastructure failures verify whether the system actually rolls back and surfaces the right error.

Stopping at the raw number gives you **a signal**, never sufficient **behavioral evidence**.

## 2. Read Metrics Alongside Definitions and Measurement Scope

Never compare two reports before confirming **denominators, scope, and measurement timing**.

| Metric | General meaning | What else to inspect |
| --- | --- | --- |
| **Line coverage** | Fraction of measurable lines executed by tests | How the tool counts lines; which files are included/excluded |
| **Branch coverage** | Fraction of decision branches executed in the tool's model | Which branches stayed unexecuted; `if`, `switch`, boolean logic |
| **Mutation score** | Fraction of tool-generated code mutants caught by tests | Equivalent mutants, timeouts, exclusions, tool rules |
| **Cyclomatic complexity** | Control-flow graph traits and independent paths | Specific methods, business decisions, tool counting rules |
| **Cognitive complexity** | Estimate of reading effort, typically weighting nesting | Naming semantics, responsibilities, rule clarity |
| **Duplication** | Code similarity detected by tool heuristics | Harmful logic duplication vs. intentional distinct examples/defs |
| **Change frequency / churn** | Rate or volume of edits over a period | Active feature work vs. repeated bug-fix churn |
| **Static-analysis findings** | Warning counts per active ruleset and scan scope | Severity, confidence, verification status, configuration |
| **Escaped production bugs** | Bugs found post-release within tracking scope | Usage volume, observation window, classification, detection |

### Example on Denominators

Suppose a tool measures **90 out of 100 lines** and reports "90% line coverage." That does not mean "90% of requirements tested" or "90% of the program is correct." The 10 unexecuted lines may hold critical error paths; the 90 executed lines may calculate wrong answers that tests never asserted.

Similarly, "cutting warnings in half" does not mean cutting bugs in half if rules changed, directories were excluded, or warnings moved into a baseline. **Metrics are comparable only when definitions and scopes stay fairly stable**, or measurement changes are explicitly annotated.

## 3. Coverage Answers "Was It Executed?", Not "Is It Correct?"

This is the most commonly misunderstood limit of test metrics.

A test like this **executes the method** while barely checking anything:

~~~java
@Test
void invokesShippingPolicy() {
    FreeShippingPolicy.isEligible(600_000, false);
}
~~~

Lines inside the method get marked executed, yet the test has zero assertions checking expected behavior.

Even when branches execute and assertions exist, **boundary values** can still be missed. You must check business requirements directly.

### Java Example: Off by One Comparison Operator

Suppose the shipping policy **confirmed by the product team for this example** is:

- Standard-delivery orders with subtotal **from 500,000 VND and up** get free shipping.
- Express orders do **not** qualify for this free-shipping rule.
- Negative subtotals are invalid input.
- The method only decides eligibility; it neither charges money nor mutates the order.

This implementation contains a subtle flaw right at the boundary:

~~~java
public final class FreeShippingPolicy {
    private static final long THRESHOLD_VND = 500_000;

    private FreeShippingPolicy() {
    }

    public static boolean isEligible(long subtotalVnd, boolean express) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        if (express) {
            return false;
        }
        return subtotalVnd > THRESHOLD_VND; // BUG: misses exact threshold.
    }
}
~~~

Suppose the test suite covers only these scenarios:

| Test case | Subtotal | Express? | Expected | Code output above |
| --- | ---: | --- | --- | --- |
| Standard above threshold | 600,000 | No | `true` | `true` |
| Standard below threshold | 400,000 | No | `false` | `false` |
| Express above threshold | 600,000 | Yes | `false` | `false` |
| Negative subtotal | -1 | No | Throws `IllegalArgumentException` | Throws exception |

These tests can execute **every statement and basic decision outcome** in the method depending on the coverage tool's rules. Yet they **never check exactly 500,000 VND**. High coverage—even maximum measurable coverage—can still coexist with a real business bug.

One new test exposes the discrepancy:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class FreeShippingBoundaryTest {
    @Test
    void standardDeliveryIsFreeAtExactThreshold() {
        assertTrue(FreeShippingPolicy.isEligible(500_000, false));
    }
}
~~~

Against the `>` implementation, this test **fails**. The rule requires `>=`:

~~~java
return subtotalVnd >= THRESHOLD_VND;
~~~

This is a tiny one-character edit, yet critical to the contract. Coverage could never tell you `>` was wrong; **requirements and boundary-value tests** catch that.

### Testing After the Fix

A self-contained JUnit 5 table can lock down the key cases:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class FreeShippingPolicyTest {
    @ParameterizedTest
    @CsvSource({
        "499999, false, false",
        "500000, false, true",
        "500001, false, true",
        "600000, true,  false"
    })
    void followsFreeShippingPolicy(
            long subtotalVnd, boolean express, boolean expected) {
        assertEquals(
            expected,
            FreeShippingPolicy.isEligible(subtotalVnd, express)
        );
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(
            IllegalArgumentException.class,
            () -> FreeShippingPolicy.isEligible(-1, false)
        );
    }
}
~~~

Note: for this suite to pass, **the `>=` fix must be applied to `FreeShippingPolicy` above**. The snippets show the sequence "spot bug → write test → fix → verify"; do not run post-fix tests against the buggy code expecting all tests green.

Example limitations: in a real system, check whether `subtotalVnd` is pre- or post-tax/discounts, what express delivery variants exist, and whether upstream totals can overflow. Those require **semantic review**, which coverage tools cannot perform.

## 4. Mutation Testing Strengthens Verification Without Defining Truth

**Mutation testing** applies small code mutations—changing `>=` to `>`, tweaking constants, flipping conditions—and checks whether tests detect the behavioral shift.

A mutant is **killed** when tests fail appropriately on the change. A **survived** mutant signals that tests did not distinguish that variant across tested scenarios.

In our shipping policy, without an exact-threshold test, flipping the comparison operator can survive. Adding the boundary test kills it.

Illustrative report with **35 detected mutants**, **5 surviving mutants**, and **10 excluded due to timeouts or documented rules**:

| Outcome | Count |
| --- | ---: |
| Killed | 35 |
| Survived | 5 |
| Excluded / no valid outcome | 10 |

If the tool computes `killed / (killed + survived)` across the **40 valid mutants**, mutation score is **87.5%**. The ten excluded mutants must be tracked separately; **never silently drop tough cases and treat the remaining percentage as complete**.

Caveats:

- Some mutants are **observationally equivalent** under the contract, so no valid test can distinguish them.
- Tools differ on how they generate and filter mutants.
- High mutation scores only prove tests react to tool-generated edits; **they never prove expected outputs match business requirements**.
- Mutation testing is computationally expensive, so target **critical logic areas** instead of enforcing one threshold everywhere.

**Coverage and mutation scores complement each other:** one tells what ran, the other asks whether tests notice faulty logic changes. Both still depend on an independent oracle.

## 5. Complexity and Duplication Are Signals for Targeted Reviews

A tool might report:

~~~text
OrderService.approve(): cognitive complexity = 28
InvoiceCalculator.calculate(): 43 lines
PaymentHandler: duplicated blocks = 3
~~~

These figures help prioritize reading closely, without prescribing the right design automatically.

### What to Ask When Complexity Is High?

- Do branches represent **genuinely distinct business rules**?
- How many conditions must a reader juggle simultaneously? Is nesting deep?
- Are there control flags altering behavior subtly?
- Could rules read cleaner as a **decision table**, named states, or intention-revealing methods?
- If split, will maintainers trace the main flow more easily or jump across too many tiny helpers?

A multi-state handler can score high cyclomatic complexity because **the domain problem itself is complex**. Splitting it purely to cut per-method scores can raise overall comprehension effort. Review responsibilities and model coherence before refactoring.

### What to Ask When Duplication Appears?

Two similar blocks may:

- Express **one shared rule** duplicated needlessly, risking edits updating one spot and missing another.
- Share surface syntax while serving **two policies that evolve independently**, where merging creates unwanted coupling.

Therefore, duplication metrics should **pick places to inspect**, never serve as the sole reason to merge code. Reviewers must answer *do both blocks share the same responsibility and reason to change?*

## 6. Change Frequency and Incidents Show Where Attention Pays Off

Frequently edited code may simply be **under active feature development**, not necessarily poor quality. Yet if high churn overlaps with high complexity, recurring regressions, and tangled dependencies, it may be a **maintenance hotspot**.

Illustrative metrics across an **explicitly defined observation window**:

| Component | Line coverage | Max cognitive complexity | Edits in 30 days | Incidents in 90 days |
| --- | ---: | ---: | ---: | ---: |
| Payments | 95% | 29 | 18 | 2 |
| Internal config UI | 72% | 8 | 2 | 0 |

Do not jump to concluding:

> "Payments is higher quality because coverage is higher."

Nor say:

> "Internal config UI is safe because it had zero incidents."

Clarify:

1. **Impact:** payments affect money and critical data far more severely than an internal UI.
2. **Edit context:** were 18 edits planned feature growth or repeated fixes for the same bug?
3. **Measurement scope:** does coverage include error handling and concurrent paths?
4. **Incident reliability:** did both incidents originate inside Payments? Is Internal config UI observed enough to know it is bug-free?
5. **Design:** does score 29 reflect mixed responsibilities or legitimate domain states cleanly handled in one place?

Here, a team would rightly **prioritize reviewing and testing high-risk payment paths** despite higher coverage. That decision combines **impact + change signals + missing behavioral evidence**, not a scoreboard contest.

### Do Not Compare Incidents Without Denominators

If one API handles a million requests and another handles a hundred, "one incident" means very different things. Record when appropriate:

- Relevant request or usage volume.
- Timeframe and deployed versions.
- Definition of a defect/incident.
- Severity and user impact.
- Detection capability and telemetry completeness.

"Zero reported bugs" can simply mean **too few users or blind spots in monitoring**.

## 7. Qualitative Reviews Must Produce Testable Findings

Good code reviews go beyond "bad code," "too long," or "extract a function." They link **observed code traits**, **concrete risks**, and **verification steps**.

Unhelpful review comment:

> "Method is too complex. Refactor this."

More actionable comment:

> "This method checks authorization and records payment in the same branch while returning early before audit logging. If rejected on the third path, no audit event is written. Confirm whether auditing is mandatory for rejected attempts; if so, add a test for that path and separate responsibilities so it cannot be skipped."

The second comment:

- Pinpoints **location and failure mechanism**.
- Does not assume an unverified rule.
- Proposes a concrete test to confirm or refute the hypothesis.
- Ties refactoring to **behavior to protect**, not just scores.

### Qualitative Review Checklist

| Perspective | Question to answer |
| --- | --- |
| **Intent** | Do names and structure express domain concepts clearly? |
| **Correctness** | Are invariants, boundaries, and error paths protected? |
| **Dependencies** | Are time, I/O, config, and shared state explicit? |
| **Encapsulation** | Can callers bypass rules via getters, setters, or mutable collections? |
| **Boundaries** | Do authorization, transactions, data, and errors sit in the right layers? |
| **Testability** | Can tests control nondeterminism and assert meaningful outcomes? |
| **Modifiability** | If a policy changes, where must edits land; is drift likely? |
| **Decision rationale** | Are non-obvious choices documented via comments or ADRs? |

Conduct reviews **with context and concrete goals**, avoiding long lists of cosmetic nits that neither help users nor reduce maintenance cost.

## 8. What Does Behavioral Evidence Add Beyond Metrics?

**Behavioral evidence** consists of verifiable observations of the system performing or rejecting behaviors under defined conditions.

| Evidence type | What it verifies | Limits to note |
| --- | --- | --- |
| **Unit tests with assertions** | Small rules return right values on chosen inputs | Does not prove real adapters or full flows |
| **Boundary / decision-table tests** | Specified thresholds and combinations | Tables may miss rules; finite inputs cannot cover infinite spaces |
| **Property-based testing** | Invariants hold across generated inputs | Requires valid invariants and appropriate generators |
| **Mutation testing** | Tests catch selected logic edits | Covers only generated mutants; never validates oracles |
| **Integration/contract tests** | Real layers communicate per contract | Test configs/data may differ from production |
| **Concurrency tests** | Selected interleavings/races exercised | Does not exhaustively prove all possible schedules |
| **Production canary/telemetry** | Live behavior and errors under real traffic slices | Limited to logged events; subject to lag, sampling, noise |
| **User review / requirement reconciliation** | Outputs satisfy real needs and scenarios | Requires clear participants, methods, and expectations |

### Evidence Needs Full Context

Never log just "tests passed." Record:

~~~text
Requirement: Standard delivery free when subtotal >= 500000 VND
Scope: FreeShippingPolicy.isEligible()
Test inputs: 499999, 500000, 500001; express=true
Expected: false, true, true; express stays paid
Revision: <verified commit>
Environment: declared JDK/test runner
Outcome: Passed after fixing boundary condition
Not yet tested: subtotal calculation, discounts, end-to-end API
~~~

This is an **illustrative record**. What matters is separating **what is proven** from **what remains unproven**. When tests fail, expected/actual logs, inputs, and traces help teams fix bugs instead of staring at a shifting coverage number.

## 9. Triangulation: Combining Three Sources to Decide

**Triangulation** here means inspecting one question through relatively independent lenses: metrics flag suspects, reviews explain plausibility, and tests/telemetry test the hypothesis.

Step-by-step example:

| Step | Observation | Next question |
| --- | --- | --- |
| 1. Metrics | Refund method has many branches and 12 edits | Which scenarios change often and carry high impact? |
| 2. Review | A retry branch writes the refund before saving the idempotency key | Can post-timeout retries issue duplicate refunds? |
| 3. Behavioral evidence | Integration test simulates post-write timeout plus retry | Does it create two actual transactions? |
| 4. Conclusion | If reproduced, add constraint and recovery flow | Where should fixes go to protect state consistency? |
| 5. Re-verification | Regression tests, error checks, post-release telemetry | Is the root bug gone without new side effects? |

Counts like "12 edits" or "high complexity" explain **why to look**. **Scenarios and behavioral evidence** determine what actually needs changing.

When a suspected bug cannot yet be reproduced, do not declare it non-existent. Mark **insufficient evidence**, narrow scope, gather traces, and prioritize by potential impact if stakes are high.

## 10. Separate "Certainty" From "Impact"

Static tools can emit `HIGH severity / LOW confidence` warnings alongside `LOW severity / HIGH confidence` unused-import notices.

These are two separate axes:

- **Severity / impact:** if real, how severe are the consequences?
- **Confidence / evidence:** how sure is the tool or team that the finding is real?
- **Priority:** how urgently should we investigate/fix, factoring impact, exposure, usage, risk, and release dates?

Never add or multiply qualitative labels into an automated "priority score." A low-confidence data-exposure risk warrants early checks, while a high-confidence unused import can wait for auto-formatting without jumping ahead of data-protection work.

After review, record explicit statuses:

| Status | Meaning |
| --- | --- |
| `CONFIRMED` | Solid evidence confirms a defect or contract violation |
| `FALSE_POSITIVE` | Evidence refutes the finding within evaluated scope |
| `NEEDS_MORE_EVIDENCE` | Insufficient data yet to confirm or refute |
| `FIXED_AND_VERIFIED` | Fixed with matching verification |
| `ACCEPTED_RISK` | Evaluated and formally accepted by authorized owner |

**A warning vanishing after disabling a rule is not a fixed defect.** Fewer "open warnings" counts as progress only when you know how findings were resolved.

## 11. Risk-Based Quality Gates Over Rigid Quotas

A **quality gate** defines conditions deciding whether a change needs fixes, deeper review, or can ship. Good gates clarify **minimum evidence** for high-stakes edits without turning metrics into score-gaming contests.

An **illustrative policy**, not a universal mandate:

| Situation | Appropriate handling |
| --- | --- |
| New payment logic lacks boundary or key failure tests | Require contract-backed assertion tests before merging |
| Confirmed high-impact security flaw | Block release until fixed or mitigated per risk policy |
| High-severity warning lacking evidence | Require assigned triage; never auto-mark "fixed" |
| Small coverage dip from adding a routing adapter | Review scope and test type instead of blocking blindly |
| Formatter spots minor layout nits | Auto-fix without heavy approval overhead |
| Complexity rises due to confirmed new business rules | Review decision table and testability before forcing refactors |

Enforcing "at least 90% coverage everywhere" tempts teams into dummy invocation tests, excluding tricky files, or avoiding untested modules—classic **optimizing a metric for its own sake**, drifting away from real quality.

Gates need **evidence-backed exceptions**, explicit scopes, owners, and threshold reviews. High risks must never be waived simply because another metric looks green.

## 12. Establishing a Measurable Improvement Loop

A practical engineering loop:

1. **Pick a meaningful goal.** E.g., "eliminate boundary pricing errors" or "cut fix time on refunds," not "raise quality score."
2. **Select relevant metrics.** Branch coverage, policy mutation score, regression bugs, or review time—skip collecting metrics just because tools emit them.
3. **Record baselines and scope.** Lock commit, window, rules, exclusions, tools, and formulas for fair comparison.
4. **Inspect risk signals.** Read code, confirm rules, check complexity, side effects, dependencies, and missing tests.
5. **Write testable hypotheses.** E.g., "refund retry after timeout can hit the gateway twice for one request."
6. **Produce behavioral evidence.** Boundary, integration, controlled concurrency tests, or operational data—with requirements-based expectations.
7. **Make scoped edits and document choices.** Fix root causes instead of silencing warnings; record impacts and residual risks.
8. **Re-measure consistently and check context.** Lower complexity fails if latency or live bugs rise; watch across multiple releases.
9. **Learn from results.** Drop or swap metrics that fail to guide decisions or invite gaming; strengthen oracles and realism if tests miss bugs.

Throughout, "before and after numbers" are **clues**, never standalone causal proof. Fewer bugs could come from lower traffic, less usage, or changed logging. Cross-check context before claiming victory.

## 13. Balanced Report Template

Instead of a bare score table, a short component report can record:

| Field | Illustrative entry |
| --- | --- |
| **Goal** | Prevent miscalculating shipping fees at the free threshold |
| **Existing metrics** | High line/branch coverage, yet zero tests at exact 500,000 VND |
| **Qualitative review** | Code uses `>`, whereas contract specifies "from ... and up" |
| **Behavioral evidence** | Test at 500,000 VND failed pre-fix and passed after switching to `>=` |
| **Changed** | Updated operator; added below, exact, and above-threshold cases |
| **Verified** | Policy unit tests; upstream subtotal integration not yet verified |
| **Residual risks** | Subtotal computation, discount stacking, multiple currencies |
| **Next action** | Confirm subtotal contract and add checkout integration tests |

This report takes more lines than "Coverage: 100%," yet is **far more useful for engineering decisions**: it separates what is known, what was fixed, and what stays unverified.

In larger projects, link PRs, test reports, dashboards, and ADRs rather than duplicating everything. The heart of it is **traceability**.

## 14. Case Study Exercise

A team owning three Java modules provides illustrative figures:

| Module | Line coverage | Max cognitive complexity | Edits in 30 days | Production bugs in 90 days |
| --- | ---: | ---: | ---: | ---: |
| A — Refund processing | 96% | 31 | 16 | 2 |
| B — Order history view | 70% | 9 | 3 | 0 |
| C — Partner data sync | 82% | 22 | 11 | 1 |

Additional observations:

- Module A lacks concurrency tests for two simultaneous refund commands on one request; recent edits fixed retry bugs.
- Module B receives tiny traffic as a newly piloted internal feature.
- Module C has integration tests against a mock partner, yet never tests timeouts occurring *after* the partner finished processing.

**Question A.** Can you rank quality across A, B, and C using coverage alone? Why or why not?

**Question B.** For A, what risk hypothesis needs checking, and what behavioral evidence is needed?

**Question C.** For B, does "zero production bugs in 90 days" prove the module is reliable?

**Question D.** For C, if a mocked partner returns an immediate timeout without simulating completed partner processing, is that test enough to prove retries are safe?

**Question E.** Draft a short report for a lead or reviewer distinguishing **signals**, **hypotheses**, **evidence**, and **next decisions**.

### Suggested Answers

**A.** No. Coverage tracks executed code, not correctness, business impact, or untested scenarios. A has the highest coverage yet carries urgent concurrent-refund risk; B has too little traffic to infer safety from zero bugs; C has integration failure gaps.

**B.** Hypothesis: concurrent execution or post-timeout retries can record **duplicate refunds**. Review idempotency, transactions, and gateway boundaries; build integration/concurrency tests ensuring one logical request never creates two transactions, deriving expectations from confirmed transaction policy.

**C.** No. Low-usage features often show zero logged bugs without proving safety. Inspect real behavioral tests, test data, observability, and traffic exposure before concluding.

**D.** Insufficient. If the partner completed work before the response dropped, a client retry risks duplicate side effects. Tests must simulate **partner success followed by caller timeout** and verify deduplication or status reconciliation.

**E.** A concise report might say: "A: 96% coverage, complexity 31, 16 edits/30d—review signal; hypothesis of duplicate refunds on retries; concurrency tests missing; prioritize verifying idempotency pre-release." Similarly state B needs observation as traffic grows and C needs post-success timeout tests. **Never equate missing evidence with proven safety or proven bugs.**

## Key Takeaways

**Quality metrics are signals, qualitative reviews explain why, and behavioral evidence checks what the system actually does.** High coverage never proves rules right; low complexity never guarantees maintainability; zero incidents never means zero risk.

To use metrics responsibly, always ask **what is measured, in what scope, what assumptions the tool makes, which vital behaviors lack verification, and which decision changes once evidence arrives**. The real goal is never maximizing a scoreboard, but **lowering real risks, improving comprehension and editability, and honoring behavioral promises users depend on**.
