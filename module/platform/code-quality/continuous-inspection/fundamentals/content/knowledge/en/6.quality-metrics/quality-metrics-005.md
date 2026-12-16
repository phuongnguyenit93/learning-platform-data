# Coverage, Duplication, and Complexity

In continuous code quality inspection, coverage, duplication, and complexity are three metric groups that help teams observe different facets of source code. Coverage shows which parts of the code were executed by tests; duplication highlights repeated code segments that can raise maintenance costs; complexity reflects control-flow intricacy or the effort needed to understand and test a unit of code.

No single metric proves code is good or bad on its own. High coverage can coexist with weak tests, low duplication can be achieved via confusing abstractions, and high complexity sometimes reflects inherently complex business rules. Their value lies in combining them with diffs, tests, reviews, warnings, and business context to decide which changes need improvement.

## 1. Roles of the Three Metric Groups

The three metrics answer three distinct questions:

- **Coverage:** Which parts of the code were executed by tests? Were critical branches and edge cases exercised?
- **Duplication:** Is logic repeated in multiple places, forcing changes across multiple copies or risking inconsistent behavior?
- **Complexity:** Does a function or module have excessive branches, nested conditions, or dependencies that make it hard to understand, test, and modify?

In a continuous inspection platform, these metrics are typically collected from analyses on commits, pull requests (PRs), and CI runs. They can be displayed in reports, compared against baselines, or enforced in quality gates to detect changes that degrade new-code quality.

| Metric | Focus | Review Question |
|---|---|---|
| Coverage | Extent of execution by tests | Are critical outcomes and branches tested? |
| Duplication | Repeated logic or code structure | Will a change require editing multiple similar places? |
| Complexity | Number and structure of code paths | Can this function be easily understood and tested? |

These metrics must be read together. A complex function with low coverage is a priority for review because it is both hard to follow and lacks test evidence. A complex yet thoroughly tested function may still warrant refactoring to lower maintenance costs. Duplicated code in two branches with different business rules may be kept separate if merging creates an obscure abstraction.

## 2. Coverage: Measuring Code Executed by Tests

Coverage measures how much source code is executed during a test run. Tools typically use instrumentation or runtime data collection to record which lines, statements, branches, or functions ran.

Coverage helps identify untested code regions or scenarios missed by tests. It does not directly verify whether test assertions are correct or whether outcomes satisfy business requirements.

### 2.1. Common Types of Coverage

| Coverage Type | What It Measures | Example |
|---|---|---|
| Line coverage | Percentage of executable lines run | The total-calculation line executed at least once |
| Statement coverage | Percentage of statements executed | Assignment, function call, or return statement ran |
| Function coverage | Percentage of functions called during tests | Whether `validateInput` was invoked |
| Branch coverage | Percentage of decision branches traversed | Both true and false outcomes of a condition |
| Condition coverage | Percentage of sub-expressions evaluated to both true and false | For `A && B`, each condition `A` and `B` evaluated to both values |

How tools define and count each type varies by language, framework, and coverage engine. When comparing reports, verify which coverage type is used and which files make up the denominator.

**Line coverage** is useful for spotting unexecuted regions, though one line may contain multiple expressions or decisions. Executing a line does not guarantee every branch within it was tested.

**Branch coverage** goes deeper by inspecting decision outcomes. For an `if` condition, tests must traverse both the true branch and false branch when both are reachable.

**Condition coverage** helps with compound boolean expressions. For example, `isActive && hasPermission` has two sub-conditions; tests should exercise each sub-condition as both true and false. However, condition coverage alone does not prove every combination was executed. Certain testing standards require stricter criteria like modified condition/decision coverage (MC/DC), especially in safety-critical environments.

### 2.2. Calculating Coverage

General formula:

\[
\text{Coverage} =
\frac{\text{Executed elements}}
{\text{Total executable elements}}
\times 100\%
\]

Elements can be lines, statements, functions, or branches depending on coverage type.

For example, a module has 80 executable lines and tests execute 64 lines:

\[
\text{Line coverage} = \frac{64}{80}\times 100\% = 80\%
\]

The 80% figure only shows the proportion of lines run per the tool's measurement. It does not mean 80% of business requirements are verified or that bug probability is 20%.

For branch coverage, if the tool records 16 executable branch outcomes and tests traverse 12:

\[
\text{Branch coverage} = \frac{12}{16}\times 100\% = 75\%
\]

A useful report pinpoints which branches went unexecuted so developers can add targeted tests.

### 2.3. Example: High Line Coverage Missing a Branch

Consider a discounted-fee calculation function:

~~~javascript
function calculateFee(amount, isMember) {
  if (amount <= 0) {
    throw new RangeError("amount must be positive");
  }

  if (isMember) {
    return amount * 0.9;
  }

  return amount;
}
~~~

If tests only call the function for members and non-members:

~~~javascript
import assert from "node:assert/strict";

assert.equal(calculateFee(100, true), 90);
assert.equal(calculateFee(100, false), 100);
~~~

Tests exercise both outcomes of `isMember`, yet never enter the `amount <= 0` branch. The throw line remains unexecuted and invalid input handling goes unverified.

We can add:

~~~javascript
assert.throws(
  () => calculateFee(0, false),
  RangeError
);
~~~

This additional test checks the invalid-input branch. When reading coverage reports, inspect uncovered branches and their corresponding business questions rather than just the overall percentage.

### 2.4. Coverage Does Not Measure Assertion Quality

A test can call a function, execute every line, and check nothing:

~~~javascript
test("calls calculateFee", () => {
  calculateFee(100, true);
});
~~~

This test raises coverage yet fails to catch a wrong return value. A test with an explicit assertion is clearer:

~~~javascript
test("applies member discount", () => {
  assert.equal(calculateFee(100, true), 90);
});
~~~

Beyond assertions, test quality depends on:

- Whether test inputs represent realistic scenarios and edge cases.
- Whether expected outcomes are derived independently of the logic under test.
- Whether tests verify errors, side effects, and post-operation state.
- Whether tests are deterministic, repeatable, and independent of execution order.
- Whether integration tests verify interactions across modules and external systems.

Mutation testing is a complementary technique: a tool intentionally introduces small mutations in code—such as flipping conditions or operators—and checks whether tests catch the change. If many mutants survive, tests may lack effective assertions. Mutation scores also have limitations, should be interpreted by mutation type, and do not replace reviews.

### 2.5. Measurement Scope and Exclusions

Before setting coverage targets, the team must clarify:

- Whether coverage measures application code only, or includes tests, generated code, and vendored libraries.
- Whether adapters, migrations, generated code, or untestable glue code are excluded.
- Whether reports aggregate across the whole repository, per module, or only new code in PRs.
- How unit, integration, E2E, and specialized tests are combined.
- Whether reports are tied to the exact commit and matching artifact version.

Do not exclude code solely to boost percentages. Every exclusion needs clear rationale and scope, and should be reviewed when code structure changes.

## 3. Duplication: Identifying Repeated Code

Duplication describes code blocks with similar structure or content per tool criteria. Duplicated code often arises when the same rule is copy-pasted across multiple functions, modules, or services.

The issue is not merely two blocks sharing a few similar lines. Major risk arises when one business behavior is implemented in multiple places and copies diverge over time.

### 3.1. Types of Code Clones

Some tools classify duplicated blocks into types:

- **Type 1 clones:** identical blocks, possibly differing in whitespace or comments.
- **Type 2 clones:** structurally identical blocks with different variable names, function names, or literals.
- **Type 3 clones:** structurally similar blocks with added, deleted, or modified statements.
- **Semantic clones:** blocks written differently that perform the same behavior. These are hard to detect automatically and usually require deeper analysis or review.

Tools may use tokens, abstract syntax trees (ASTs), fingerprinting, or other techniques to detect clones. Consequently, findings and detection thresholds are not strictly equivalent across tools.

### 3.2. Why Duplication Raises Maintenance Cost

Suppose validation logic is duplicated across three APIs. When policy changes, developers must locate and update all three places. Updating only two can leave inconsistent system behavior.

Common consequences include:

- **Incomplete fixes:** one copy is missed and continues enforcing old rules.
- **Duplicated tests:** the same behavior must be verified in multiple locations.
- **Behavioral drift:** copies gradually accumulate different conditions or error handling.
- **Unclear source of truth:** developers do not know which version is canonical.
- **Higher review cost:** reviewers must inspect multiple copies and check if they remain equivalent.

Duplication can also inflate codebase size and require more edits for simple changes. Still, not all similar code blocks should be unified.

### 3.3. Measuring Duplication

A common metric is the duplicated-lines ratio:

\[
\text{Duplication rate} =
\frac{\text{Lines classified as duplicated}}
{\text{Total lines in measurement scope}}
\times 100\%
\]

For example, within 2,000 lines of code, the tool flags 120 lines inside duplicated blocks:

\[
\text{Duplication rate} = \frac{120}{2000}\times100\% = 6\%
\]

Tools may measure by blocks, tokens, statements, or lines. Some tools omit very short blocks, comments, or generated code. Always check the tool's metric definition before comparing reports.

Beyond percentages, inspect:

- New duplicated blocks introduced in a PR.
- Total new duplicated lines.
- Modules or components with concentrated clones.
- Spread of a shared logic group across the codebase.
- Duplicated blocks touching security, access control, or critical business rules.

### 3.4. Example: Duplicated Validation Logic

Two APIs might both validate email addresses:

~~~javascript
function createAccount(email) {
  if (!email || !email.includes("@")) {
    throw new Error("Invalid email");
  }

  return saveAccount(email);
}

function inviteMember(email) {
  if (!email || !email.includes("@")) {
    throw new Error("Invalid email");
  }

  return sendInvitation(email);
}
~~~

If validation rules change, both places need updating. Shared validation can be extracted:

~~~javascript
function validateEmail(email) {
  if (!email || !email.includes("@")) {
    throw new Error("Invalid email");
  }
}

function createAccount(email) {
  validateEmail(email);
  return saveAccount(email);
}

function inviteMember(email) {
  validateEmail(email);
  return sendInvitation(email);
}
~~~

This extraction fits because both APIs share the same input validation rule. In real systems, email validation may involve normalization, policy-driven format checks, and structured error handling; extraction should preserve the behavioral contract of both APIs.

### 3.5. When Should Similar Code Remain Separate?

Creating a shared abstraction is not always the right choice. Keep two code segments separate when:

- They are syntactically similar yet carry different business meanings.
- The two modules have independent change lifecycles.
- Merging introduces inappropriate dependencies across layers or bounded contexts.
- A shared abstraction requires too many parameters or branches to handle differing cases.
- The snippet is tiny, stable, and extraction harms readability.

The rule of thumb is to look for duplication of **intent and reason to change**, not just identical lines. If two segments change for the same business rule, sharing logic helps. If they merely resemble each other by coincidence today, forcing reuse can make the design harder to maintain.

## 4. Complexity: Measuring Code Intricacy

Complexity reflects the number of paths, conditions, or nesting depth a developer must grasp when reading and testing code. The more branches and state a function has, the harder it is to cover all scenarios.

There are multiple ways to measure complexity. Two common measures are cyclomatic complexity and cognitive complexity.

### 4.1. Cyclomatic Complexity

Cyclomatic complexity measures the number of linearly independent paths through a program's control flow. For a control-flow graph, the general formula is:

\[
M = E - N + 2P
\]

Where:

- \(E\) is the number of edges in the control-flow graph.
- \(N\) is the number of nodes in the graph.
- \(P\) is the number of connected components.

For a single function or connected graph, it can be approximated as:

\[
M \approx D + 1
\]

Where \(D\) is the number of decision points such as `if`, `for`, `while`, `case`, `catch`, or conditional operators as defined by the tool.

Example:

~~~javascript
function shippingFee(weight) {
  if (weight <= 0) {
    throw new RangeError("Invalid weight");
  }

  if (weight > 20) {
    return 100;
  }

  return 30;
}
~~~

There are two decision points here, so simple cyclomatic complexity is 3. There are three main paths to consider: invalid weight, weight over 20, and valid weight not exceeding 20.

Cyclomatic complexity can suggest how many tests are needed to cover basic control-flow paths. However, it does not automatically dictate the minimum tests for all criteria, since data combinations, compound conditions, and external state can expand actual test scenarios.

Tools vary in how they count logical operators, `switch` cases, exception handlers, and language constructs. When setting thresholds, rely on the definition of the specific tool in use.

### 4.2. Cognitive Complexity

Cognitive complexity targets the mental effort required for a reader to understand control flow. Beyond counting decision points, it penalizes nesting depth and breaks in linear reading flow.

Example:

~~~javascript
function canMerge(pullRequest, user) {
  if (pullRequest.isOpen) {
    if (pullRequest.ciPassed) {
      if (user.role === "maintainer") {
        return true;
      }
    }
  }

  return false;
}
~~~

Nested conditionals force the reader to keep multiple assumptions in mind simultaneously. It can be rewritten using guard clauses:

~~~javascript
function canMerge(pullRequest, user) {
  if (!pullRequest.isOpen) return false;
  if (!pullRequest.ciPassed) return false;
  if (user.role !== "maintainer") return false;

  return true;
}
~~~

Both versions may have identical cyclomatic complexity because they share the same number of decision points. However, guard clauses eliminate nesting and make the flow easier to read, resulting in lower cognitive complexity under models that penalize nesting.

Cognitive complexity depends on tool rules and remains an approximation. A low-scoring function is not guaranteed to be easy to understand if variable names are vague, abstractions are obscure, or business logic goes unexplained.

### 4.3. Complexity Exists Beyond Single Functions

Complexity can appear at several levels:

- **Function/method complexity:** many branches, conditions, and exception handlers within one function.
- **Class/module complexity:** a component holding too many responsibilities or dependencies.
- **Dependency complexity:** modules depending on many others, creating cascading changes.
- **Domain complexity:** business rules themselves containing numerous states, conditions, and exceptions.
- **Concurrency complexity:** behavior depending on execution order, locks, retries, or concurrent events.

Common metrics capture only part of the picture—mostly control-flow structure. Architecture reviews and domain understanding remain essential for assessing dependency and domain complexity.

### 4.4. Signals That Warrant Refactoring Review

A high-complexity function deserves inspection when accompanied by one or more of these signs:

- It is hard to explain concisely what the function is responsible for.
- Deeply nested conditionals or error-handling branches are difficult to trace.
- A small change requires modifying multiple unrelated branches.
- Tests require heavy setup and complex fixtures to achieve coverage.
- Multiple state variables are mutated across different locations.
- The function mixes business logic, data access, logging, and output formatting.
- Reviewers repeatedly miss edge cases.

Do not refactor solely to lower a number. Look for the root cause: is the function doing too much, can conditions be given meaningful names, can state be modeled more clearly, or can a rule be extracted into an independent component?

## 5. Comparing and Reading All Three Metrics Together

| Scenario | Coverage | Duplication | Complexity | Review Direction |
|---|---|---|---|---|
| New function with many branches and few tests | Low | Low | High | Add branch tests, then consider splitting responsibilities |
| Multiple APIs repeating the same rule | May be high or low | High | May be low | Check whether they share a reason to change before extracting shared logic |
| Simple function lacking tests | Low | Low | Low | Add tests for normal behavior and edge cases |
| Module with many clones and branches | Not decisive | High | High | Clarify module boundaries and shared rules before refactoring |
| Good overall metrics yet recurring production bugs | May be high | May be low | May be low | Inspect assertion quality, test data, requirements, and integration tests |

Examples of reading combined results:

- Coverage rises yet business bugs persist: check assertions, boundary tests, and data representativeness.
- Duplication drops yet complexity spikes: a new abstraction may be stuffing too many distinct cases together.
- Complexity drops yet coverage also drops: refactoring may have dropped tests or altered measurement scope; re-verify scope and behavior.
- Low coverage on a high-complexity function: high priority because many execution paths lack test evidence.
- New duplication in authorization or security code: review promptly, as missing one copy during a fix creates inconsistent enforcement.

Metrics should help teams ask the right questions. Avoid summing them into a single composite score without an explicit weighting model and clear purpose.

## 6. Using Metrics Across Commits, PRs, and CI

Placing measurements at the right stage delivers fast feedback without slowing down pipelines.

| Stage | Appropriate Measurements | Purpose |
|---|---|---|
| Coding | Local test coverage for relevant tests, IDE/linter complexity warnings | Spot hard-to-test functions immediately while editing |
| Pre-commit | Fast tests and analysis of modified files | Catch missing tests or notable structural issues before sharing |
| PR | Coverage on new code, new duplication, complexity of modified functions | Evaluate diff impact prior to merge |
| Main-branch CI | System-wide coverage and duplication, complexity trends | Track baselines and detect quality regression |
| Scheduled | Full analysis, module-level reports, long-term trends | Plan technical debt remediation |

PRs are usually the right stage to enforce conditions on **new code**. In systems carrying heavy legacy debt, forcing every change to clean up all pre-existing duplication or complexity can stall incremental progress.

### 6.1. Quality Gates for New Code

A quality gate can combine conditions such as:

- New-code coverage meets the team's target.
- No new duplicated blocks exceed agreed criteria.
- No new function exceeds the complexity threshold requiring mandatory review.
- Required tests succeed.
- Any exceptions are documented with rationale and an owner.

Thresholds must reflect the project's language, framework, risk level, module type, and testability. No single coverage, duplication, or complexity threshold suits all systems.

A helpful quality gate identifies which condition failed, the affected files or functions, measured values, and remediation guidance. Returning only a red status forces developers to hunt for causes and erodes trust in the gate.

### 6.2. Baselines and Trends

For repositories with substantial legacy code, establish a baseline to separate pre-existing issues from new ones introduced by a PR.

- Apply strict criteria to new or modified code.
- Monitor overall metrics so legacy quality debt is not forgotten.
- Prioritize high-risk, frequently changed, or defect-prone modules.
- Re-evaluate baselines when tools, rules, or scope change.
- Note whether metric shifts stem from refactoring, file exclusions, or configuration updates.

A baseline is not an excuse to ignore old problems. When a legacy module is modified or becomes a bug hotspot, teams can bring that area into improvement scope.

## 7. Choosing Meaningful Targets and Thresholds

Good targets tie directly to decisions the team wants to improve.

### 7.1. Coverage Targets

Instead of setting only a global coverage target, clarify:

- What testing level critical modules require.
- Whether branches handling money, permissions, data integrity, and errors are covered.
- Whether new code has tests for success, failure, and boundary cases.
- Whether tests assert actual outcomes and side effects.
- Which areas require integration or specialized testing.

Overall coverage can mask an untested critical module. Track both overall figures and per-module or new-code metrics.

### 7.2. Duplication Targets

Do not focus solely on driving the ratio down. Determine:

- Do new duplicated blocks contain critical business rules?
- Do copies share the same reason to change?
- Does extraction yield a clean abstraction?
- Are generated code and third-party libraries handled under separate policies?
- Does reduced duplication come with improved readability and testability?

Some boilerplate follows standard patterns and is not worth abstracting. Duplicated authorization checks deserve far more concern than a few similar data-formatting lines.

### 7.3. Complexity Targets

Complexity thresholds should act as prompts for inspection. Teams can set warning thresholds for new functions and higher thresholds requiring extra review. Before splitting a function, examine whether the resulting pieces still express coherent responsibilities.

Combine complexity with:

- Function size and parameter count.
- Number of module responsibilities.
- Nesting depth.
- Ability to name business conditions clearly.
- Difficulty of writing isolated unit tests.
- Change frequency and defect history.

### 7.4. Avoiding Mechanical Metric Optimization

| Wrong Optimization | Resulting Problem | Better Evaluation |
|---|---|---|
| Adding tests just to run lines | Coverage increases without verifying behavior | Require meaningful assertions and boundary tests |
| Copying code to avoid a clumsy abstraction | Duplication rises and rules risk drifting | Confirm shared reason to change before extracting |
| Splitting functions purely to drop complexity scores | Logic fragments and names lose clarity | Evaluate responsibilities and overall reading flow |
| Excluding low-coverage files | Ratios look better while risky areas vanish from reports | Maintain justified, reviewed exclusion lists |
| Measuring only the full repository | New-code quality can degrade while overall metrics look fine | Measure both new code and baselines |
| Enforcing one threshold across all languages | Metrics are not equivalent across tools and languages | Calibrate to technology and risk |

## 8. Workflow When a Metric Fails

When a quality gate flags a failure, developers should work through these steps:

1. **Check measurement scope:** confirm the commit, files, modules, and tool configuration.
2. **Inspect evidence:** locate uncovered lines/branches, duplicated blocks, or high-complexity functions.
3. **Identify root cause:** missing tests, copied logic, overly broad responsibility, or generated code distorting metrics.
4. **Choose action:** add tests, extract shared logic, split responsibilities, or document a controlled exception.
5. **Re-run measurements:** confirm behavior remains intact and metrics improve for the right reason.
6. **Record decisions:** document rationale for accepted exceptions or follow-up technical debt tasks.

Not every warning must block a merge. High complexity in a high-risk area may need fixing upfront; similar code in two independent modules may stay separate if a shared abstraction increases coupling. Decisions should rest on evidence and clear ownership.

## 9. Example Combining All Three Metrics in a Pull Request

Suppose a PR adds alert-severity classification by score. After analysis, CI reports:

- New-code coverage is low because boundary scores are untested.
- Classification conditions are copied across two APIs.
- The classification function has deeply nested conditionals.

The team can address these step by step:

**Step 1 — Add boundary tests.**

~~~javascript
function severity(score) {
  if (score >= 90) return "critical";
  if (score >= 70) return "high";
  if (score >= 40) return "medium";
  return "low";
}
~~~

Tests should check just below, exactly at, and just above thresholds:

~~~javascript
import assert from "node:assert/strict";

assert.equal(severity(39), "low");
assert.equal(severity(40), "medium");
assert.equal(severity(69), "medium");
assert.equal(severity(70), "high");
assert.equal(severity(89), "high");
assert.equal(severity(90), "critical");
~~~

These tests verify exact business boundaries. If the function must also handle negative values, null, or non-numeric inputs, add tests and specify expected behavior explicitly.

**Step 2 — Check whether duplication shares meaning.**

If both APIs share the same severity rule, extract `severity` into a shared module. If each API follows an independent classification policy, keep distinct names and contracts to avoid coupling unrelated rules.

**Step 3 — Review complexity.**

If the classification function keeps growing branches per customer or alert type, the team might externalize thresholds into validated configuration data. This approach fits only when thresholds genuinely represent configuration; avoid building a generic rule engine purely to lower complexity scores.

**Step 4 — Re-run CI.**

Inspect coverage, duplication, and complexity reports after changes. Verify tests assert real outcomes, shared code preserves identical behavior, and the updated function is clearer. Passing the gate is a positive signal, while human review still confirms business rules and unmeasured cases.

## 10. Tracking Quality Over Time

A single measurement captures only one commit. Trends across multiple changes reveal whether quality is improving.

Useful trends to track include:

- New-code coverage and per-module coverage.
- Number of critical untested branches.
- New duplication, overall duplication, and clone hotspots.
- Functions exceeding complexity thresholds and trend over time.
- Rate of PRs requiring rework due to missing tests or quality warnings.
- Production bugs linked to modules with poor metrics.
- Tool feedback time and rate of dismissed warnings.

Combine technical metrics with operational data such as change frequency, defect history, and recovery time. A high-complexity module that rarely changes and causes few bugs may rank lower in priority than a module that is both complex and frequently causes incidents.

Never use these metrics to rank individual developers. They reflect properties of code, measurement scope, and test suites; turning them into personal productivity targets incentivizes superficial tests, mechanical splitting, or avoiding hard tasks.

## 11. Checklist for Using Coverage, Duplication, and Complexity

- [ ] Coverage type and included code scope are clearly defined.
- [ ] Tests cover critical branches, edge cases, and error behaviors.
- [ ] Assertions verify outcomes, state, and side effects.
- [ ] Exclusions have documented rationale, scope, and owners.
- [ ] Duplication is evaluated by blocks and business intent.
- [ ] Code is extracted only when blocks share a reason to change and abstractions stay clear.
- [ ] Complexity is measured under an explicit tool definition.
- [ ] Complex functions are reviewed for nesting, responsibilities, and testability.
- [ ] PRs are measured on new code and compared against baselines.
- [ ] Quality gates surface failing conditions and linked evidence clearly.
- [ ] Exceptions carry rationale, ownership, and review deadlines.
- [ ] Metrics are tracked by module and trend, not used alone to evaluate individuals.
- [ ] Metric results are cross-checked against actual defects and review feedback.

Coverage, duplication, and complexity illuminate three vital dimensions of code quality: testing evidence, logic repetition, and control-flow readability. When measured over proper scopes, read in context, and enforced primarily on new code via quality gates, teams can improve PR by PR without being paralyzed by legacy debt. The ultimate goal is code that is testable, adaptable, and reliable; metrics only matter when they serve that goal.
