# Mutation Score and the Scope of Counted Data

Mutation testing evaluates a test suite's fault-detection capability by creating intentionally modified versions of a program. Each modified version is called a **mutant**. If tests detect a behavioral difference caused by a mutant, the mutant is "killed". If tests still pass despite the mutant, the mutant "survives" and may point to a gap in assertions or test data.

Mutation score summarizes the proportion of killed mutants within a defined mutant set. That number is meaningful only when the team specifies which mutants were generated, which were counted, which were excluded, and what code scope was analyzed. Two reports both showing 80% can reflect vastly different quality if one covers only critical business logic while the other includes auto-generated code, or if uncovered mutants are handled differently.

Within **VALIDATION_TESTING_TEST_DESIGN**, the objective is turning requirements and business rules into test cases with clear inputs, expected results, and traceability. Mutation score adds a lens on the strength of those tests: whether they catch small yet meaningful logic changes. This article explains how to determine the numerator, denominator, code and test scope, classify mutant outcomes, and interpret scores transparently.

## 1. What Does Mutation Testing Measure?

Mutation testing introduces small source code changes to simulate common programming mistakes. Examples:

- Changing `>` to `>=`.
- Changing `+` to `-` or `*`.
- Inverting a Boolean condition.
- Changing a constant or limit value.
- Deleting a function call or statement.
- Changing a return value.
- Skipping a processing branch or state update.

Suppose a requirement states members receive a discount when order total reaches at least 500,000 VND. Original code has `total >= 500000`. A mutant changing it to `total > 500000` alters behavior right at the threshold. If the test suite has a 500,000 VND test case verifying the discount amount, the test detects the mutant.

A mutant is not a real bug found in production. It is a simulated variant used to check whether the test suite detects the corresponding class of deviation.

### 1.1. When Does a Test Kill a Mutant?

A mutant is considered killed when one or more tests run on the mutant version and observe an outcome differing from expectations, per tool and project rules. Differences can appear as:

- Assertion failure.
- Wrong return value or response.
- Incorrect post-operation state.
- Wrong saved data or side effect.
- Exception, crash, or timeout that the test defines as disallowed.

Merely executing the mutated line is insufficient to kill. The test must observe the consequence of the change. Without verifying the result, a mutant can survive even though its line executed.

## 2. Mutant Statuses

Before calculating the score, classify each mutant's outcome. Status names differ across tools, so the team should map tool statuses to project reporting conventions.

| Status | Meaning | How to handle when calculating score |
|---|---|---|
| Killed | Tests detected difference caused by the mutant | Count in both numerator and eligible denominator |
| Survived | Mutant executed yet related tests still passed | Count in denominator, not in numerator |
| No coverage / Not reached | No test reached the mutant location | In classic scoring, remains an unkilled mutant in eligible denominator; report separately to show reachability gap |
| Equivalent | Mutant does not alter observable behavior in the considered domain | Exclude from denominator after evidence or grounded review |
| Non-viable / Invalid | Mutant yields uncompilable or unexecutable program per tool definition | Usually excluded from denominator, yet must be tracked separately |
| Timeout / Error | Mutant run ended due to timeout or error | Analyze cause; count as killed only when tests stably identify contractual violation |
| Flaky / Inconclusive | Unstable outcome or environmental noise | Undetermined; re-run and investigate before counting |

### 2.1. Killed and Survived

A mutant is killed when the test suite has evidence of detecting the deviation. For instance, a mutant changing `>=` to `>` is killed by a test right at the 500,000 VND threshold.

A mutant survived when it still produces outputs accepted by the test suite. This signals examining:

- Missing test for a branch or boundary value.
- Imprecise expected result or overly weak assertion.
- Test checking only status code without verifying data or side effects.
- Mutant lying outside the requirement scope verified by the test suite.
- Behavioral equivalence not yet identified.

Survived does not automatically mean a test is wrong. Analyze the mutant, input domain, and related requirements before adding tests.

### 2.2. No Coverage Is Not Equivalent

No coverage means current tests never reached the mutant location. There is no proof the mutant is equivalent; we only know tests never reached it. Equivalent means the change cannot produce an observable difference within the defined domain and conditions, even with appropriate tests.

Never mark a mutant equivalent just because you cannot find a test to kill it. If valid and lacking equivalence proof, keep it in the unkilled group per classic scoring rules and note the missing coverage.

### 2.3. Uncompilable Mutants

A mutation operator may produce invalid code in a specific context—for instance, altering types or deleting an expression so the program fails to compile. That is a non-viable mutant, not evidence that the test suite detects runtime errors. Track it separately to evaluate mutant set quality and operator applicability.

## 3. Mutation Score Formulas

A common formula is:

\[
\text{Mutation Score} = \frac{K}{M - E} \times 100\%
\]

Where:

- `K`: killed mutants.
- `M`: total viable mutants generated within selected scope; uncompilable or unexecutable mutants (non-viable/invalid) have already been separated from this number.
- `E`: mutants confirmed equivalent and excluded from denominator.

Under this convention, valid mutants that survived or have no coverage remain in the denominator and not in the numerator. Non-viable mutants are counted separately and excluded from `M`; clarify whether the tool excluded them prior to reporting or the project separated them afterward.

The eligible denominator can also be expressed as `N = K + S + U`, where `S` is survived and `U` is valid unkilled mutants due to lack of coverage or inconclusive runs. Then:

\[
\text{Mutation Score} = \frac{K}{K + S + U} \times 100\%
\]

This provides transparency when keeping unreached mutants in the unkilled count. Some tools or dashboards use a variant measuring only covered mutants, such as `K / (K + S)`. If using that variant, name and report it separately; never compare it directly against a score keeping no-coverage mutants in the denominator.

### 3.1. Score Calculation Example

Suppose a run generates 120 mutants:

| Category | Count | Handling |
|---|---:|---|
| Killed | 72 | Count in numerator and denominator |
| Survived | 18 | Count in denominator |
| No coverage | 10 | Count in denominator per classic convention, report separately |
| Confirmed equivalent | 12 | Exclude from denominator |
| Non-viable | 8 | Exclude from denominator, report separately |
| **Total** | **120** | |

Out of 120 raw mutants, 8 are non-viable, giving `M = 112` viable mutants. After excluding 12 equivalent mutants, the eligible denominator is `112 - 12 = 100`. Mutation score under the stated convention is:

\[
\frac{72}{100} \times 100\% = 72\%
\]

If a dashboard measures only covered mutants, the score becomes `72 / (72 + 18) = 80%`. Both metrics can be useful, yet they answer different questions. Reports must state the formula rather than simply saying "80% mutation score".

### 3.2. Report Both Counts and Percentages

Do not report only percentages. Always include:

- Total mutants generated.
- Non-viable or inapplicable mutants.
- Excluded equivalent mutants and rationale.
- Killed mutants.
- Survived mutants.
- No-coverage mutants.
- Timed-out or inconclusive mutants.
- Formula and denominator rules.

A 90% rate across 10 mutants does not carry the same weight as 90% across 10,000 mutants. Counts and scope allow readers to gauge confidence in the number.

## 4. Defining the Scope of Counted Mutants

Mutation score always depends on analysis scope. Before running, lock down these dimensions.

### 4.1. Source Code Scope

Specify:

- Modules, packages, directories, or components analyzed.
- Source version, commit, or build.
- Languages and file types supported by the tool.
- Excluded parts, such as auto-generated code, third-party libraries, or adapters outside team ownership.
- Exclusion rules and approver.

Never exclude a code area simply because its score is low or hard to test. Every exclusion needs clear technical or ownership justification, documented and maintained consistently across runs.

### 4.2. Mutation Operator Scope

Mutation operators determine which edits are generated. Examples:

| Operator group | Illustrative edit | Plausible simulated fault |
|---|---|---|
| Conditionals | Flip true/false or delete condition | Wrong authorization branch or business condition |
| Relational operators | `>=` to `>` or `<=` to `<` | Boundary-value bug |
| Arithmetic operators | `+` to `-`, `*`, or `/` | Wrong formula or pricing calculation |
| Constant values | Change threshold, constant, or status code | Wrong limit or default configuration |
| Return values | Change true to false or return default | Function reports wrong result |
| Calls / statements | Delete call or omit update | Missing side effect or state update |

One operator can produce many mutants across locations. Record the operator set and tool version so runs remain comparable.

### 4.3. Test Suite Scope

Mutation score is calculated against a specific test suite. Specify:

- Which unit, integration, API, or acceptance tests are included.
- Whether test groups execute together.
- Configuration, fixtures, data, and execution environment.
- Which tests were excluded from the campaign and why.
- Early-stopping rule once a mutant is killed.

If only module unit tests run, do not interpret results as the strength of the whole system suite. If a test runs only in a separate pipeline, state clearly whether it falls within score scope.

### 4.4. Input Data Scope

Mutants live in code, yet killing them depends on data supplied by tests. Reports should therefore document the reachable data scope:

- Equivalence classes and boundary values covered by tests.
- Valid parameter combinations and applied constraints.
- Initial states and event sequences.
- Actors, permissions, and feature configs.
- Fixtures, seeds, or corpora used.
- Data branches unproducible in the current environment.

Do not claim a mutant is tested merely because tests contain lots of data. Verify that the data actually reaches the mutant location and observes the altered outcome.

## 5. What Scope Should Be Included in the Score?

A good scoping policy balances comparability with business meaning. It can be categorized as:

| Scope | Example | How to report |
|---|---|---|
| Core business logic | Fee calculation, permissions, order status, payments | Primary module or release score |
| Validation / boundary logic | Schema checks, limits, boundary values | Separate score if analyzing validation quality |
| Adapter / integration code | Request mapping, calling external services | Report separately if tests depend on environment or stubs |
| Generated code | Code generated from schemas or compilers | Usually excluded if outside team-maintained logic; document exclusion |
| Third-party code | External libraries | Usually excluded from module ownership scope |
| Test utilities / scaffolding | Test-only helpers | Define per policy; avoid distorting production code score |

No single exclusion list fits all projects. What matters is defining the policy upfront, keeping it explainable, and applying it consistently. If scope changes between measurements, report it as a baseline change; never present the score delta as pure quality improvement or regression.

## 6. Equivalent Mutants and Denominator Exclusion Decisions

An equivalent mutant makes no difference to observable behavior within the considered input domain and environment. It cannot be killed by valid tests because the original program and mutant are equivalent under that definition.

Illustrative example: an expression is modified, yet a prior condition always makes the branch containing that expression unreachable in every valid state. If proven from the model and contract, the mutant may be equivalent within that scope.

However, proving equivalence is often hard. A survived mutant is not automatically equivalent. Before excluding:

1. Inspect the location and exact edit.
2. Identify input domain and reachable states.
3. Check whether any valid test or data creates a difference.
4. Review invariants, constraints, and dependent flows.
5. Record evidence, reviewer, and classification rationale.

If unproven, keep the mutant in survived or unresolved per project convention. Never use the equivalent label just to boost the score.

### 6.1. Distinguishing Equivalent from Unreachable

A mutant in unexecuted code may result from missing test paths, wrong setup conditions, or genuinely unreachable code. These have different root causes. Report no coverage first; classify as equivalent only after analysis proves behavior cannot differ in the valid domain.

### 6.2. Logging Excluded Mutants

Every mutant excluded from the denominator should have:

- Mutant ID and code location.
- Operator and generated edit.
- Reviewed input domain and states.
- Exclusion reason: equivalent, non-viable, or out of scope.
- Evidence or review link.
- Approver and decision date.

This log prevents excluding the same mutant under inconsistent rationales across runs.

## 7. Survived Mutants: Analysis and Conversion into Tests

Survived mutants are the richest source for improving a test suite. Never add assertions arbitrarily just to kill a mutant; identify the rule or behavior the mutant alters.

Analysis workflow:

1. Read the mutant diff to see precisely what changed.
2. Identify the related requirement or business rule.
3. Check whether existing tests reach the mutant location.
4. If unreached, find the required data, actor, or state.
5. If reached yet survived, check whether assertions verify the consequence.
6. Design a test with input distinguishing original program and mutant.
7. Run the test on both baseline and mutant; confirm baseline passes and mutant fails for the right reason.
8. Save the new test with requirement ID and evidence.

### 7.1. Boundary-Value Mutant Example

Requirement: members receive a discount when order total is 500,000 VND or higher.

Original code:

```text
if (isMember && total >= 500000) {
    discount = 10%
} else {
    discount = 0%
}
```

Mutant:

```text
if (isMember && total > 500000) {
    discount = 10%
} else {
    discount = 0%
}
```

If tests only use 600,000 VND, both original code and mutant apply the discount so the mutant survives. Add a test right at the threshold:

| Test ID | isMember | total | Expected result per requirement | Distinguishing capability |
|---|---|---:|---|---|
| MUT-BOUND-01 | true | 499,999 | No discount | Does not distinguish this mutant |
| MUT-BOUND-02 | true | 500,000 | 10% discount | Kills `>` mutant |
| MUT-BOUND-03 | true | 500,001 | 10% discount | Does not distinguish this mutant |
| MUT-BOUND-04 | false | 500,000 | No discount | Verifies membership condition |

Test MUT-BOUND-02 must check the discount amount or final charge, not merely confirm the API returns HTTP 200.

## 8. No Coverage and How to Handle It

No coverage indicates no test reached the mutant location. This signals a gap in test scope or code reachability.

Check:

- Is there a test for the feature containing that location?
- Were preconditions, actor, and state prepared?
- Does the data belong to the required equivalence class or branch condition?
- Is the code gated by a feature flag, configuration, or environment?
- Is that location dead code or unused within the release scope?

If the feature is in scope and reachable, add a black-box or appropriate test to traverse it. If genuinely unreachable, investigate the design or remove dead code via change management; never mark equivalent just to hide no coverage.

In classic scoring, no-coverage mutants remain unkilled and continue lowering the score. If a dashboard uses a separate metric over covered mutants only, report that metric alongside the no-coverage rate so readers are not misled.

## 9. Timeouts, Infrastructure Errors, and Flaky Tests

A mutant can cause infinite loops or slower execution. If tests have a clearly defined timeout and the mutant times out while baseline finishes, that can be a valid kill. Yet if the mutation runner host was overloaded, test services broke down, or baseline also timed out, evidence is insufficient to conclude the mutant was killed.

Distinguish:

- **Behavioral timeout:** mutant causes target to violate defined time limits while baseline does not; may count as killed if stably detected by tests.
- **Runner/infrastructure timeout:** tool fails to finish analysis due to resources or environment; mark inconclusive and re-run.
- **Flaky failure:** tests pass and fail inconsistently on the same baseline; resolve flakiness before trusting kills.
- **Expected exception:** contractually permitted exceptions should not automatically count as kills; tests must verify the right error type and context.

Always run the baseline test suite beforehand or within the same campaign to confirm suite stability. A mutant must never count as killed just because a test already failed on the original program.

## 10. Reading Mutation Score Alongside Other Metrics

Mutation score does not replace other measurements. Read alongside:

- Statement, branch, or condition coverage to see whether code is reached.
- Requirement coverage to see whether business rules have tests.
- Boundary and equivalence-class coverage to evaluate input data.
- State/transition coverage when behavior depends on state.
- Survived and no-coverage mutant counts by module or operator.
- Equivalent, non-viable, and out-of-scope mutant counts.

High line/branch coverage with low mutation score often suggests tests run code yet lack sufficiently strong assertions or distinguishing data. High mutation score with low requirement coverage may indicate the team tests chosen code well while other requirements remain unmodeled or unimplemented.

### 10.1. Per-Operator Analysis

Group mutants by operator type to spot weaknesses:

| Operator | If frequently survived, inspect for |
|---|---|
| Boundary/relational | Missing tests right at or on both sides of thresholds |
| Boolean/condition | Missing condition combinations or rejection-branch assertions |
| Arithmetic | Missing checks on computed values, rounding, or numeric relations |
| Return value | Tests failing to verify return values or subsequent state |
| Void call/removal | Missing verification of side effects, events, or dependency calls |
| Constant replacement | Missing tests for limits, configs, or defaults |

These are investigation hints, not automatic conclusions. Inspect each mutant and requirement specifically.

## 11. Mutation Score Thresholds and Target Setting

No single score threshold fits every module. Targets depend on:

- Criticality and consequence when defects occur.
- Maturity of test suite and codebase.
- Quality, scope, and suitability of mutation operators.
- Rate of equivalent or non-viable mutants.
- Cost of running and triaging mutants.
- Testability of external dependencies.

Do not set a percentage target and then exclude hard mutants just to hit it. Tiered targets can be used:

- Critical business modules have dedicated thresholds and mandatory survived-mutant review.
- Low-risk modules track trends across releases.
- Key operators like boundary, condition, and side effects carry dedicated targets.
- No coverage in critical code requires an action plan or documented risk acceptance.

If the project uses thresholds, state the accompanying formula, scope, tool version, and exclusion policy. Scores are comparable only when measurement conditions match closely enough.

## 12. Example Mutation Score Report with Clear Scope

A good report may present:

| Field | Illustrative value |
|---|---|
| Module | Order Pricing |
| Source baseline | Commit `a31c9f2` |
| Test suite | Unit + service-level tests, suite `pricing-regression-04` |
| Mutation tool | `mutation-tool` version `x.y` |
| Operator set | Boundary, condition, arithmetic, return value |
| Source scope | `pricing/discount` and `pricing/total`; auto-generated code excluded per policy |
| Input data scope | Guest/member, below/at/above threshold, valid/expired coupons |
| Generated mutants (raw) | 120 |
| Viable mutants (`M`) | 112 |
| Killed | 72 |
| Survived | 18 |
| No coverage | 10 |
| Equivalent | 12, reviewed |
| Non-viable | 8 |
| Score formula | `72 / (112 - 12) = 72%` |

Alongside the summary table, the report should list critical survived mutants, business-logic no-coverage cases, excluded equivalent mutants, and next actions. Full verbose logs need not clutter the summary, though detailed artifacts must be stored for traceability.

## 13. Tracing Mutants to Requirements and Test Cases

Each mutant can link to a code element, operator, requirement, and related tests. When a mutant survives, the team must determine which test should detect the deviation.

| Traceability field | Content |
|---|---|
| Mutant ID | Unique identifier from tool or management system |
| Source location | File, function, line, or code element identifier |
| Mutation operator | Type of generated edit |
| Original / mutated expression | Expressions before and after mutation |
| Requirement ID | Related rule or acceptance criterion |
| Test IDs | Tests executed, killing test, or test needing addition |
| Input class / boundary | Data class or threshold capable of distinguishing mutant |
| Mutant status | Killed, survived, no coverage, equivalent, non-viable, or inconclusive |
| Exclusion rationale | Reason and evidence if excluded from denominator |
| Follow-up | New test, assertion fix, code investigation, or risk acceptance |

This traceability chain turns mutation testing from an aggregate ratio into concrete test design actions. For instance, a mutant changing `>=` to `>` links to the threshold requirement, exact-threshold test, and expected discount result.

## 14. Mutation Testing Execution and Evaluation Workflow

1. **Lock baseline:** identify commit, build, test suite, config, and data.
2. **Confirm baseline tests:** run tests on original program and fix failing or flaky tests first.
3. **Lock scope:** select modules, packages, operators, test suite, and exclusions.
4. **Generate mutants:** run the tool with recorded version and config.
5. **Run tests on mutants:** save statuses, detecting tests, and evidence.
6. **Classify:** killed, survived, no coverage, equivalent, non-viable, or inconclusive.
7. **Review excluded mutants:** store reasons and evidence; never exclude just because killing is hard.
8. **Calculate score:** apply published formula alongside raw counts.
9. **Analyze survived/no coverage:** trace to requirements, data, and missing assertions.
10. **Update regression suite:** add tests with clear expected results and re-run baseline.
11. **Store report:** retain source hash, tool version, operator set, test suite, data, and manifest.

### 14.1. Pre-Publication Score Checklist

- Have commit and mutated code scope been identified?
- Have the mutation operator set and tool version been recorded?
- Do baseline tests pass stably?
- Have the actual executed test suite and data been identified?
- Are killed, survived, and no coverage classified separately?
- Do equivalent mutants have evidence and review?
- Are non-viable, timeout, and inconclusive handled transparently?
- Are numerator and denominator formulas clearly stated?
- Are raw counts published alongside percentages?
- Are exclusions justified and applied consistently?
- Do critical survived mutants have action plans?
- Is the score read alongside requirement coverage and other metrics?

## 15. Common Pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Publishing only a percentage | Mutant counts and denominator remain unknown | Report raw counts, formula, and scope |
| Excluding every hard-to-kill survived mutant | Artificially inflated score | Exclude only equivalent/non-viable/out-of-scope per policy with evidence |
| Treating no coverage as equivalent | Conceals missing test paths | Report no coverage separately and analyze reachability |
| Assuming executing a line equals killing | Overestimates assertion strength | Require tests to detect observable differences |
| Comparing scores using different formulas | False conclusions about quality | Use consistent conventions or state differences explicitly |
| Changing scope between runs unrecorded | Score trends become meaningless | Version scope and exclusions |
| Ignoring flaky tests | Mutants may get falsely killed | Verify baseline and re-run unstable outcomes |
| Writing tests solely to kill mutants | Tests fail to reflect requirements | Trace mutants to rules and expected results |
| Using score instead of requirement coverage | Unverified requirements go missed | Track test quality metrics together |

## 16. Conclusion

Mutation score measures the proportion of valid mutants detected by a test suite within a defined scope. For a score to be meaningful, teams must disclose the numerator, denominator, handling of equivalent and non-viable mutants, no-coverage counts, code scope, operators, test suite, and data used.

Survived and no-coverage mutants point to concrete test improvements: one shows tests failed to distinguish behavior, the other shows tests never reached the location under check. Equivalent mutants should be excluded only with evidence; scope changes must be documented; and percentages should always accompany raw counts and risk-based analysis. When each mutant traces back to requirements, data, and test cases, mutation testing becomes a practical instrument for strengthening a test suite's fault-detection power.
