# Mutation Testing as a Way to Evaluate Fault-Detection Power of Tests

> **Learning Objectives:** After this lesson, learners can (1) explain mutation testing and why a test suite can achieve high code coverage yet still miss bugs; (2) distinguish mutant, mutation operator, killed, survived, equivalent, invalid, and no-coverage; (3) calculate mutation score and explain the exact denominator and exclusions; (4) read a surviving mutant to identify missing tests, weak assertions, unexecuted paths, or out-of-contract differences; (5) design tests that distinguish the right implementation from a small intentional change; (6) apply mutation testing based on risk and change scope; (7) avoid running mutation testing on unstable suites or misinterpreting results; and (8) plan test improvements grounded in mutant evidence.

This lesson belongs to the **Coverage and Metrics** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing foundations from distinguishing *error – defect – failure* and *verification – validation*, test levels, and test types to designing test cases, preparing data and environments, selecting manual or automated testing, logging defects, and evaluating coverage by risk. This lesson focuses on a question that statement-execution percentages cannot answer: **do the tests actually detect small changes that could break program behavior?**

## 1. Why Is Code Coverage Not Enough?

Code coverage shows which parts of a program tests executed according to a chosen measurement criterion. For example:
- Line coverage: which code lines ran.
- Statement coverage: which statements executed.
- Branch coverage: which decision branches were traversed.
- Condition coverage: how sub-conditions evaluated to true/false.

These metrics help find unexecuted code regions. However, running through a line does not mean the test can tell whether that line calculates wrongly.

Example:

~~~ts
function shippingFee(orderTotal: number): number {
  if (orderTotal >= 500_000) {
    return 0;
  }
  return 30_000;
}
~~~

A test calling the function only with `orderTotal` equal to 600,000 will:
- execute the condition;
- traverse the free-shipping branch;
- receive result 0;
- potentially make line and branch coverage for the function look adequate.

Yet that test has not proven the 500,000 boundary condition is handled properly. If the code changed from `>=` to `>`, the 600,000 test still passes. The boundary defect goes undetected.

**Mutation testing** helps evaluate a suite's fault-detection power by introducing small, intentional changes in code and running the tests to check whether they catch those changes.

### 1.1. Questions That Mutation Testing Answers

Mutation testing asks not only “did tests execute the code?” but:

- If a comparison operator changes, does a test fail?
- If an addition operator changes to subtraction, do tests catch it?
- If a condition is negated, do tests recognize wrong behavior?
- If a return value changes, are assertions strong enough?
- If a key call is removed, do tests verify side effects?

When tests still pass despite a meaningful change, the test suite may be missing test cases or assertions may lack discriminating power.

### 1.2. Mutation Testing Is a Test for the Test Suite Itself

In mutation testing:
- the original program is the baseline;
- a mutant is a version with a small change generated automatically or under control;
- the test suite runs against the mutant;
- the outcome shows whether the suite detected that change.

Mutation testing does not prove every real-world defect will be caught. It supplies a representative set of fault scenarios to evaluate and strengthen test detection capability.

## 2. Mutant and Mutation Operator

### 2.1. What Is a Mutant?

A **mutant** is a version of the program created by altering a piece of code according to a specific mutation rule.

Original code example:

~~~ts
if (balance >= amount) {
  return "approved";
}
return "declined";
~~~

Operator-mutated mutant:

~~~ts
if (balance > amount) {
  return "approved";
}
return "declined";
~~~

The difference lies solely at the boundary condition. For `balance` greater than `amount`, both versions give the same output. For `balance` equal to `amount`, they differ.

A mutant represents a hypothetical mistake that could arise during coding, review, or refactoring. It is not necessarily a bug previously seen in production.

### 2.2. What Is a Mutation Operator?

A **mutation operator** is the rule that creates a change. Mutation tools typically provide operators tailored to languages and frameworks.

| Operator group | Illustrative change | Simulated defect type |
|---|---|---|
| Relational operator | `>=` to `>`, `<` to `<=` | Boundary error |
| Arithmetic operator | `+` to `-`, `*` to `/` | Wrong formula |
| Logical operator | `&&` to `\|\|`, condition inversion | Wrong compound logic |
| Boolean literal | `true` to `false` | Wrong flag or branch |
| Return value | `0` to `1`, `true` to `false` | Wrong output |
| Conditional removal | Remove a condition | Missing check rule |
| Unary operator | Add/remove minus or negation | Wrong sign, wrong predicate |
| Collection boundary | Alter index or loop bound | Off-by-one element |
| Method call | Remove or replace call | Missing side effect |
| String/constant | Alter constant or string | Wrong code, message, or config |

Actual operators depend on the tool. An operator valid in one language may not apply in another.

### 2.3. First-Order and Higher-Order Mutants

- **First-order mutant:** each mutant contains only one mutation change.
- **Higher-order mutant:** one mutant contains multiple changes simultaneously.

First-order mutants are easier to analyze because the team can tie one change to test outcomes. Higher-order mutants can simulate interactions among multiple bugs but are harder to interpret, so they are usually an advanced topic.

In foundational practice, start with first-order mutation.

## 3. Outcomes of a Mutant

When the test suite runs against a mutant, tools categorize outcomes. Understand each status accurately.

### 3.1. Killed Mutant

A mutant is **killed** when at least one test detects the change and fails in a meaningful way.

Example:
- original code returns fee 0 at threshold 500,000;
- mutant changes `>=` to `>`;
- test with `orderTotal = 500,000` expects 0;
- mutant returns 30,000;
- assertion fails.

The test distinguished original behavior from the mutant. This is positive evidence of the suite's fault-detection power for that change.

A failure caused merely by broken test setup or an unavailable environment should not automatically count as killing the mutant. Confirm the failure relates to the mutated change.

### 3.2. Survived Mutant

A mutant **survived** when the test suite runs and all relevant tests still pass, leaving the change undetected.

This signals an investigation into:
- missing test cases;
- missing boundary values;
- weak assertions;
- tests checking only partial output;
- unchecked side effects;
- mutant lying on an unexecuted path;
- difference appearing only outside valid input domains.

Survived does not automatically mean the test suite is poor. A mutant may be equivalent or meaningless under the contract. Analyze before concluding.

### 3.3. Equivalent Mutant

An **equivalent mutant** is a mutant that does not alter observable behavior within the input domain and conditions covered by the contract.

For instance, the system specifies `orderTotal` is always non-negative. A mutant adds an `orderTotal < 0` guard on a branch valid data can never reach. If the input domain is genuinely guaranteed, the change may be equivalent relative to the contract.

Equivalent mutants are challenging because no valid test can distinguish them from original code. Proving equivalence generally is hard; it usually requires analyzing the data domain and semantics.

Do not label a mutant equivalent merely because you have not thought of a test to kill it. Record rationale grounded in the contract or confirmed invariants.

### 3.4. Invalid or Uncompilable Mutant

Some mutations produce code that:
- fails to compile;
- fails type checking;
- has invalid syntax;
- cannot start up.

These are typically invalid mutants and should be reported separately per tool rules. Never treat compilation errors as tests detecting runtime bugs.

### 3.5. No-Coverage Mutant

No-coverage means no test executed the mutated code location during the measured run.

This signals a reachability/coverage issue:
- tests never entered that code region;
- preconditions were not set up;
- test selection skipped the module;
- test runner configuration is incomplete.

No-coverage differs from survived-with-execution: never reaching code versus running through it without noticing a difference demand different investigations.

### 3.6. Timeouts and Runtime Errors

Tools may report timeouts or runtime errors. Classification depends on tool and context:
- a timeout caused by a mutant creating an infinite loop can be evidence the mutation was caught;
- a timeout caused by CI overload is not reliable evidence;
- exceptions due to test setup or environment unavailability should be categorized separately.

Always inspect logs and baseline runs. Do not lump every abnormal status into killed.

## 4. Mutation Score and How to Calculate It

**Mutation score** measures the percentage of valid, non-equivalent mutants detected by the test suite.

A common formula:

\[
Mutation\ Score =
\frac{Killed\ Mutants}
{Valid\ Mutants - Equivalent\ Mutants}
\times 100\%
\]

Where:
- Killed Mutants: mutants detected by tests;
- Valid Mutants: validly generated mutants within evaluation scope;
- Equivalent Mutants: mutants confirmed equivalent per contract.

Tools differ in how they handle no-coverage, timeouts, runtime errors, and invalid mutants. Therefore, reports must state the convention and per-category counts, not just a percentage.

### 4.1. Mutation Score Calculation Example

Suppose the tool generates 12 mutants:

| Status | Count |
|---|---:|
| Killed | 6 |
| Survived with execution | 2 |
| No coverage | 1 |
| Confirmed equivalent | 2 |
| Invalid/uncompilable | 1 |
| Total | 12 |

If the evaluation convention treats unexecuted valid mutants as unkilled:
- Valid mutants = 6 + 2 + 1 + 2 = 11;
- Equivalent mutants = 2;
- Denominator = 11 - 2 = 9;
- Killed = 6.

\[
Mutation\ Score = \frac{6}{9}\times100\% \approx 66.7\%
\]

The report must also state:
- 2 survived mutants with execution;
- 1 no-coverage mutant;
- 2 equivalent;
- 1 invalid.

If the tool excludes no-coverage from the denominator, the score changes. Never compare two scores if classifications and denominators differ.

### 4.2. Mutation Score Is Not Percentage of Real Defects Caught

An 80% mutation score does not mean the system will detect 80% of all real-world defects. Mutants represent only a set of synthetic changes per chosen operators and code.

Score depends on:
- operator types;
- mutation locations;
- input domains;
- test suite;
- handling of equivalent/no-coverage mutants;
- environment stability;
- oracle quality.

Treat the score as an analytical signal, not an absolute quality certificate.

## 5. Practical Example: Mutation at the Shipping-Fee Boundary

### 5.1. Business Rule

A store has these rules:
- orders of 500,000 VND or more receive free shipping;
- orders below the threshold pay 30,000 VND;
- input order total is non-negative.

Implementation:

~~~ts
function shippingFee(orderTotal: number): number {
  if (orderTotal >= 500_000) {
    return 0;
  }
  return 30_000;
}
~~~

### 5.2. Insufficient Initial Test Suite

~~~ts
describe("shippingFee", () => {
  it("waives fee for a large order", () => {
    expect(shippingFee(600_000)).toBe(0);
  });
});
~~~

The test executes the condition and the free-shipping branch. However, it fails to check the 500,000 boundary.

A mutation operator changes `>=` to `>`:

~~~ts
function shippingFee(orderTotal: number): number {
  if (orderTotal > 500_000) {
    return 0;
  }
  return 30_000;
}
~~~

The 600,000 test still passes. The mutant survived. The test suite failed to distinguish the two rules.

### 5.3. Adding Boundary Tests to Kill the Mutant

~~~ts
describe("shippingFee", () => {
  it("charges fee below the threshold", () => {
    expect(shippingFee(499_999)).toBe(30_000);
  });

  it("waives fee at the threshold", () => {
    expect(shippingFee(500_000)).toBe(0);
  });

  it("waives fee above the threshold", () => {
    expect(shippingFee(500_001)).toBe(0);
  });
});
~~~

The test at 500,000 fails on the mutant because the mutant returns 30,000. The mutant is killed.

### 5.4. Each Test Protects Part of the Rule

| Input | Correct result | Mutant `>=` to `>` | Can test detect? |
|---:|---:|---:|---|
| 499,999 | 30,000 | 30,000 | Does not distinguish versions |
| 500,000 | 0 | 30,000 | Yes, mutant killed |
| 500,001 | 0 | 0 | Does not distinguish versions |

This example demonstrates how a test can traverse a branch yet miss a boundary defect. Mutation testing pinpoints that exact gap.

## 6. Example: Mutation in Compound Conditional Logic

Suppose only active members with orders meeting a threshold get a discount:

~~~ts
function isEligible(activeMember: boolean, orderTotal: number): boolean {
  return activeMember && orderTotal >= 200_000;
}
~~~

A mutation operator can replace AND with OR:

~~~ts
function isEligible(activeMember: boolean, orderTotal: number): boolean {
  return activeMember || orderTotal >= 200_000;
}
~~~

If tests only use `activeMember = true` and `orderTotal = 300,000`, both versions return `true`. The mutant survives.

To distinguish them:
- `activeMember = false`, `orderTotal = 300,000`: original `false`, mutant `true`;
- `activeMember = true`, `orderTotal = 100,000`: original `false`, mutant `true`;
- `activeMember = true`, `orderTotal = 300,000`: both `true`;
- `activeMember = false`, `orderTotal = 100,000`: both `false`.

The two mixed cases—one condition true and the other false—catch replacing AND with OR.

### 6.1. Decision Table

| Active member | Order meets threshold | Correct result |
|---|---|---|
| false | false | false |
| false | true | false |
| true | false | false |
| true | true | true |

Decision tables both help design tests from logic and explain why mutants survive.

## 7. How Does Mutation Testing Differ from Code Coverage?

The two techniques complement each other while measuring different things.

| Aspect | Code coverage | Mutation testing |
|---|---|---|
| Question | Which code did tests execute? | Do tests detect meaningful changes in code? |
| Measurement unit | Lines, statements, branches, conditions | Mutants generated per operator |
| Output | Ratio of executed code | Ratio of killed mutants per convention |
| Strength | Finds unexecuted regions | Finds tests that execute code with weak assertions |
| Limitation | Does not directly measure fault-detection power | Depends on operators and has high execution cost |
| Use case | Expand reachability | Strengthen oracles, boundaries, and assertions |

A test suite may have:
- high coverage, low mutation score: lots of code runs, yet outputs are under-checked;
- low coverage, high mutation score on covered slices: covered areas are thoroughly checked, yet much code never runs;
- both high: stronger signal, though still inspect risks, test basis, and defect types not modeled by mutations.

Neither metric should replace the other.

## 8. Reading Surviving Mutants to Improve Tests

A surviving mutant is an investigation starting point. Inspect each mutant against the contract, input domain, and existing tests.

### 8.1. Missing Test Cases

Examples:
- no test at threshold;
- negative or maximum values unchecked;
- missing error branch;
- empty input unchecked;
- conflicting conditions unchecked.

Actions:
- find inputs distinguishing original code from the mutant;
- add tests with independent expected results;
- rerun the mutant and test suite.

### 8.2. Weak Assertions

Examples:
- checking only HTTP 200;
- checking only object existence;
- checking only list non-emptiness;
- checking only generic status;
- ignoring monetary amounts, state, or side effects.

Actions:
- verify exact values per contract;
- verify invariants;
- verify record counts and contents;
- verify required or forbidden events/side effects;
- verify no duplicate data is created.

### 8.3. Tests Did Not Execute the Mutated Region

For no-coverage mutants:
- inspect test selection;
- check preconditions;
- verify whether the module or branch belongs in the suite;
- add fixtures to reach the code path;
- do not rush to tweak assertions when tests never reached the code.

### 8.4. Equivalent or Out-of-Domain Mutants

If a change is unobservable within the contract domain:
- document the input domain;
- cite invariants or validation enforcing that domain;
- verify no other side effects exist;
- explain why the mutant is equivalent;
- mark it per the tool's workflow.

If a mutant appears equivalent only because current test data lacks a distinguishing case, it is not equivalent—it may be a test gap.

### 8.5. Tests Fail for Unrelated Reasons

A mutant may make a test fail due to:
- setup exceptions;
- environment timeouts;
- test execution ordering;
- invalid fixture data;
- assertions in unrelated tests;
- mutation causing compilation failure.

Verify which test killed the mutant and confirm a causal link to the mutation. Never count accidental failures as solid evidence.

## 9. Mutation Testing Workflow

A practical workflow may include:

1. **Select scope:** module, function, package, or newly changed code.
2. **Confirm baseline:** original test suite must pass stably.
3. **Select operators:** matched to language, code, and risk.
4. **Generate mutants:** each mutant gets location, operator, and ID.
5. **Select relevant tests:** prioritize tests that can execute the mutated area.
6. **Run tests:** save logs, timings, outcomes, and mutant statuses.
7. **Classify:** killed, survived, equivalent, no coverage, invalid, timeout, or infrastructure error.
8. **Analyze survivors:** spot test gaps, oracle gaps, or meaningless mutants.
9. **Improve tests:** add cases/assertions or refine test design.
10. **Rerun:** confirm key mutants are killed and baseline tests pass.
11. **Report:** score, denominator, equivalent, no coverage, runtime, and residual risks.

### 9.1. Baseline Must Be Stable

If the original test suite is flaky, mutation results are unreliable:
- a random failure may falsely kill a mutant;
- retries may mask genuine failures;
- slow environments may cause timeouts;
- cross-run comparisons break down.

Before mutation testing:
- run the baseline;
- verify tests are independent and stable;
- pin configurations and seeds;
- triage existing failures;
- ensure tests do not rely on shared mutable data.

### 9.2. Selecting Relevant Tests to Reduce Runtime

Running the full suite per mutant can be very expensive. Tools can use a coverage map to run only tests able to reach the mutated line.

However:
- test selection must be accurate;
- integration behavior can span multiple modules;
- run the full suite periodically to verify completeness;
- never omit critical tests merely because dependency analysis missed them.

### 9.3. Parallel Execution and Isolation

Mutation testing produces many independent mutants. Parallel runs speed up execution, but require:
- workspace or process isolation;
- isolated test data;
- preventing one worker from modifying binaries/sources while another runs;
- CPU/memory limits;
- collecting outcomes by mutant ID;
- isolated timeout handling.

If the suite shares state, parallel runs can make mutation scores erratic.

## 10. Mutation Testing by Risk and Test Layer

You do not need mutation testing on every line and commit. Because cost can be high, target scope by risk.

### 10.1. Prioritize Critical Code

Examples:
- fees, taxes, discounts;
- authorization and access control;
- transactions and idempotency;
- state transitions;
- data validation;
- retries and error handling;
- permission rules;
- sensitive data handling logic.

A mutant in payment logic matters far more than many mutants in low-impact formatting code.

### 10.2. Prioritize Changed Code

When a pull request modifies a module:
- run mutation on the modified module or diff;
- focus on new conditional lines and calculations;
- inspect whether related tests are strong enough;
- expand across dependencies when logic crosses boundaries;
- run broader suites at scheduled milestones.

Incremental execution gives teams faster feedback without paying whole-repository cost for small edits.

### 10.3. Mutation Testing Across Layers

| Layer | Purpose | Considerations |
|---|---|---|
| Unit/domain | Check logic fault-detection power | Usually fast and easy to analyze |
| Component/API | Check behavior across interfaces | Needs stable data and dependencies |
| Integration | Check adapters, transactions, side effects | Mutants can make tests run longer |
| UI/system | Check cross-system behavior | High cost; apply selectively |
| Security-critical | Check authorization/validation logic | Needs matching operators and test basis |

Mutation testing is easiest to apply at the unit/domain layer, though not restricted to it. Choose layers based on goals and interpretability.

## 11. Mutation Testing Is Not Fault Injection or Chaos Engineering

These techniques all introduce abnormal situations to observe behavior, yet operate at different layers.

| Technique | Change or intervention | Goal |
|---|---|---|
| Mutation testing | Intentionally edits source code via mutation operators | Assess fault-detection power of the test suite |
| Fault injection | Injects errors in dependencies or runtime | Check error handling and recovery |
| Chaos engineering | Introduces controlled disruptions in running systems | Check resilience under realistic conditions |
| Fuzz testing | Generates diverse or malformed inputs | Find crashes, parser bugs, unexpected behavior |
| Property-based testing | Generates many inputs to verify invariants/properties | Find cases violating general properties |

Examples:
- changing `>=` to `>` is mutation testing;
- forcing an HTTP dependency timeout is fault injection;
- terminating a node in a test environment to observe recovery is a chaos experiment;
- generating random strings to test a parser is fuzz testing.

These techniques complement each other and are not substitutes.

## 12. Limitations and Risks When Interpreting Mutation Scores

### 12.1. Operators Do Not Represent All Defect Classes

Mutation operators typically model small syntactic edits. They may poorly represent:
- architectural flaws;
- wrong requirements;
- configuration mistakes;
- distributed race conditions;
- cross-service schema mismatches;
- trust-boundary security flaws;
- migration data corruption;
- operational bugs.

A high mutation score does not prove the system lacks these defects.

### 12.2. Equivalent Mutants Complicate Interpretation

Equivalent mutants cannot be killed by valid tests within the contract domain. Classifying them demands expertise and time.

Do not:
- automatically drop every survivor from the denominator;
- mark a mutant equivalent merely because writing a test is hard;
- alter production code solely to kill a meaningless mutant;
- compare scores across teams using different equivalence rules.

### 12.3. Tests Can Kill Mutants for the Wrong Reasons

Tests may kill mutants due to:
- assertions checking implementation details;
- meaningless snapshot diffs;
- tests failing from unrelated secondary exceptions;
- expected values copied from code;
- tests sensitive to ordering or environment.

Mutation score is meaningful only when tests are stable and failures reflect broken required behavior.

### 12.4. High Score Targets Can Incentivize Wrong Behavior

If a team sets a 100% target:
- they may write trivial tests just to kill mutants;
- spend excessive time analyzing equivalent mutants;
- increase coupling to implementation details;
- neglect risks unmodeled by operators;
- add assertions with zero business value.

The goal is stronger evidence on critical risks, not chasing an absolute number.

### 12.5. Execution and Maintenance Cost

Mutation testing can:
- generate hundreds or thousands of variants;
- execute tests repeatedly;
- consume significant CPU/memory;
- lengthen CI times;
- require equivalence analysis;
- generate large reports.

Select scope, test filtering, parallelism, and schedules thoughtfully. Run on PRs for critical logic, nightly for wider scopes, and pre-release for high-risk areas.

## 13. Setting Targets and Reporting Mutation Testing

A meaningful report should include:

| Field | Content |
|---|---|
| Scope | Mutated module/package/file |
| Commit/build | Baseline code version |
| Tool/operator set | Tool and mutation types |
| Total generated | Total mutants generated |
| Invalid | Uncompilable or invalid mutants |
| Killed | Mutants detected by tests |
| Survived | Mutants run where tests passed |
| No coverage | No test executed the mutated location |
| Equivalent | Mutants confirmed equivalent |
| Timeout/error | Status classified separately |
| Mutation score | Specific formula and denominator |
| Runtime | Duration and resources |
| Findings | Test gaps, assertion gaps, oracle gaps |
| Actions | Added tests, owners, and status |

### 13.1. Do Not Report Only a Single Number

Good report example:

- Scope: `PricingPolicy`.
- Valid mutants: 40.
- Killed: 30.
- Survived with execution: 5.
- No coverage: 2.
- Confirmed equivalent: 3.
- Mutation score (counting no-coverage as unkilled): 30/37 = 81.1%.
- Key survivors: missing boundary test for discount tier, unchecked `null` branch, and missing assertion for audit-log side effect.
- Actions: add boundary tests, verify `null` contract, and assert audit event.

This gives reviewers both the score and what remains missing.

### 13.2. Setting Thresholds by Baseline and Risk

No universal mutation score threshold fits all projects. You can:
- measure a module's baseline;
- set incremental improvement targets;
- prevent major score drops in critical code when operator sets and formulas remain unchanged;
- focus on high-risk survivors;
- avoid blocking releases over an unclassified equivalent mutant with no real risk, while documenting it clearly.

If you change tools, operator sets, or denominator conventions, note it because scores are no longer directly comparable.

## 14. End-to-End Example: Testing Coupon Application Logic

### 14.1. Requirement

A coupon:
- applies only to active members;
- requires order total of at least 200,000 VND;
- grants a 10% discount;
- caps discount at 50,000 VND;
- yields 0 discount if ineligible.

Illustrative implementation:

~~~ts
type Customer = { activeMember: boolean };

function couponDiscount(
  customer: Customer,
  orderTotal: number
): number {
  if (customer.activeMember && orderTotal >= 200_000) {
    return Math.min(orderTotal * 0.1, 50_000);
  }
  return 0;
}
~~~

### 14.2. Initial Test Suite

~~~ts
expect(couponDiscount({ activeMember: true }, 300_000)).toBe(30_000);
expect(couponDiscount({ activeMember: false }, 300_000)).toBe(0);
~~~

These two tests cover some branches yet miss:
- exact 200,000 threshold;
- just below threshold;
- discount hitting the 50,000 cap;
- values above the cap;
- active member with insufficient order total;
- condition combinations.

### 14.3. Potential Mutants Generated

| Mutation | Behavior change | Test able to detect |
|---|---|---|
| `>=` to `>` | Alters threshold condition | Test `orderTotal = 200,000` |
| `&&` to `\|\|` | Either condition alone applies discount | Test false member/sufficient order and true member/insufficient order |
| `0.1` to `0.01` | Wrong discount percentage | Test checking exact discount amount |
| `Math.min` to `Math.max` | Removes discount cap | Test large order exceeding cap |
| `50_000` to `5_000` | Wrong cap limit | Test at and above cap |
| `return 0` to `return 1` | Ineligible orders still get discount | Test ineligible cases |

### 14.4. Improved Test Suite

~~~ts
describe("couponDiscount", () => {
  it("rejects an inactive member", () => {
    expect(couponDiscount({ activeMember: false }, 300_000)).toBe(0);
  });

  it("rejects an order below the threshold", () => {
    expect(couponDiscount({ activeMember: true }, 199_999)).toBe(0);
  });

  it("applies discount at the threshold", () => {
    expect(couponDiscount({ activeMember: true }, 200_000)).toBe(20_000);
  });

  it("calculates ten percent", () => {
    expect(couponDiscount({ activeMember: true }, 300_000)).toBe(30_000);
  });

  it("caps the discount", () => {
    expect(couponDiscount({ activeMember: true }, 1_000_000)).toBe(50_000);
  });
});
~~~

In real monetary systems, define numeric types, currency, and rounding rules carefully. Using `number` here only illustrates mutation; production may use integer minor units or decimals per contract.

### 14.5. Interpreting Results After Adding Tests

After running mutation testing:
- `>=` to `>` mutant is killed by the threshold test;
- `&&` to `||` mutant is killed by tests isolating each condition;
- `0.1` to `0.01` mutant is killed by exact discount assertions;
- cap-removal mutant is killed by the large-order test;
- no-coverage mutants prompt checking test selection or code paths;
- equivalent mutants must be analyzed against the input domain.

The test suite improved because the new tests carry clear expected values and protect specific rules—not simply because the mutation score went up.

## 15. Practice Exercise: Assessing Fault Detection of an Authorization Function

### Context

An API allows a user to read a profile when:
- the user is authenticated;
- the user is the profile owner or holds role `ADMIN`;
- the profile exists.

Illustrative implementation:

~~~ts
type Principal = {
  authenticated: boolean;
  userId: string;
  roles: string[];
};

type Profile = {
  id: string;
  ownerId: string;
};

function canReadProfile(
  principal: Principal,
  profile: Profile | null
): boolean {
  if (!principal.authenticated || profile === null) {
    return false;
  }

  return principal.userId === profile.ownerId ||
    principal.roles.includes("ADMIN");
}
~~~

### 15.1. Tasks

1. List applicable mutation operators.
2. Predict which mutants would survive if only an owner user is tested.
3. Design a test for a non-owner user with `ADMIN`.
4. Design a test for a non-owner user without `ADMIN`.
5. Design a test for an unauthenticated principal.
6. Design a test when the profile does not exist.
7. Calculate mutation score given hypothetical results:
   - 8 valid mutants;
   - 5 killed;
   - 1 survived;
   - 1 no coverage;
   - 1 confirmed equivalent.
8. State how to report no-coverage and equivalent mutants.

### 15.2. Suggested Answer

Possible mutations include:
- `OR` to `AND`;
- inverting `authenticated`;
- removing the `profile null` check;
- inverting the owner equality check;
- changing `"ADMIN"` to another role;
- returning `true` instead of `false`.

If only an authenticated owner is tested:
- a mutant removing the `ADMIN` role check may survive;
- an `OR` to `AND` mutant might still survive depending on the test;
- a mutant removing the `null` guard is untested;
- tests do not verify denying unauthorized users.

Required cases:
- owner + authenticated + existing profile → `true`;
- non-owner + `ADMIN` + authenticated → `true`;
- non-owner + non-admin + authenticated → `false`;
- unauthenticated owner → `false`;
- authenticated + `null` profile → `false`.

Under the convention counting no-coverage as unkilled:
- valid mutants = 8;
- equivalent = 1;
- denominator = 7;
- killed = 5;
- mutation score = 5/7 ≈ 71.4%.

Report the 1 survived-with-execution and 1 no-coverage separately. Equivalent requires rationale tied to the input domain/contract. Never merge no-coverage into equivalent.

### Self-Check Questions

1. What does mutation testing evaluate?
2. How do a mutant and a mutation operator differ?
3. What does a killed mutant mean?
4. Why must a surviving mutant be analyzed?
5. How does an equivalent mutant differ from no-coverage?
6. Why should a compile-error mutant not automatically count as killed?
7. What is the mutation score formula and why must the denominator be stated?
8. How can high code coverage coexist with a low mutation score?
9. Why must the test baseline be stable?
10. When should mutation testing run on changed code?
11. Why should 100% mutation score not be chased at any cost?
12. How does mutation testing differ from fault injection?
13. Can a test kill a mutant for unrelated reasons?
14. Why must the input domain be analyzed when judging equivalence?
15. What must a mutation testing report contain besides the score?

**Answer Guide:** (1) Test sensitivity to small code changes representing defects. (2) A mutant is the modified code version; an operator is the rule producing the edit. (3) At least one test detected a meaningful difference. (4) It could indicate missing tests, weak assertions, or an equivalent/out-of-contract mutant. (5) Equivalent does not alter behavior within the contract domain; no-coverage means code was never executed by tests. (6) Because unrunnable code does not prove tests detected behavioral errors. (7) Killed divided by valid non-equivalent mutants; handling of no-coverage must be disclosed. (8) Tests walk through lines without asserting outputs strongly enough. (9) To avoid flaky failures corrupting mutant classification. (10) When modifying critical code and needing fast feedback. (11) Because equivalent mutants, high costs, and implementation-coupled tests can inflate scores while hurting quality. (12) Mutation edits source code; fault injection introduces errors in dependencies/runtime. (13) Yes, if setup or environment fails independently of the mutation. (14) Equivalence is meaningful only relative to the contract and input domain. (15) Scope, tool/operators, counts per category, denominator, runtime, survivors, and follow-up actions.

## 16. Checklist for Applying Mutation Testing

**Preparation**
- [ ] Does the baseline test suite pass stably?
- [ ] Are test basis and input domains clear?
- [ ] Is mutation scope selected by risk?
- [ ] Are operator set and tool version recorded?
- [ ] Is baseline build/commit pinned?
- [ ] Are test data and environment reproducible?

**Execution**
- [ ] Does each mutant have a clear ID and location?
- [ ] Does test selection cover the mutated region?
- [ ] Are per-mutant outcomes stored?
- [ ] Is killed recorded only when tests fail due to the mutation?
- [ ] Are timeouts/runtime/infrastructure errors categorized separately?
- [ ] Does parallel execution maintain isolation?

**Analysis**
- [ ] Are surviving mutants reviewed against the contract?
- [ ] Is no-coverage separated from survived-with-execution?
- [ ] Do equivalent mutants have rationale and reviewer approval?
- [ ] Are invalid mutants reported separately?
- [ ] Are assertions/test cases improved from real gaps?
- [ ] Is production code not altered just to kill meaningless mutants?

**Reporting and Improvement**
- [ ] Does mutation score include formula and denominator?
- [ ] Are counts for killed, survived, equivalent, no-coverage, and invalid reported?
- [ ] Are scores compared under consistent operator sets and conventions?
- [ ] Are runtime and resource costs recorded?
- [ ] Do critical survivors have owners and actions?
- [ ] Are results read alongside coverage, risk, and defect history?

---

**Key Takeaways:** Code coverage shows where tests executed; mutation testing checks whether tests detect meaningful small changes in those regions. Understand mutants, operators, killed, survived, equivalent, and no-coverage before computing mutation scores. A survivor can reveal a test gap or weak assertion, or be equivalent/out-of-contract; analyze rather than killing blindly. Keep baselines stable, scope by risk, report denominators and per-status counts, and use findings to improve tests with independent expected results. **Mutation score is a signal of a suite's detection power for the chosen mutation set, not a certificate that software is defect-free.**
