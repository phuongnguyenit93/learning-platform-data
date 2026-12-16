# Distinguishing Syntax Checks, Tool Warnings, and Conclusions About User Needs

> **Chapter:** Static and Dynamic Testing  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — software testing foundations from distinguishing error, defect, and failure to verification, validation, testing levels and types; test case design, data and environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage evaluation.

## 1. Why Distinguish Three Types of Results?

A team is building a seat-holding feature for a ticket booking application. Before submitting a build, the pipeline runs syntax checks, a linter, and a static analyzer. Results:

- Zero syntax errors.
- Linter warns about an unused variable and a suspicious conditional branch.
- Static analyzer warns about a potentially null value.
- All existing unit tests pass.

Can we conclude the seat-holding feature satisfies user needs yet? **No.** Those results answer different questions:

1. **Syntax check:** can the code be parsed according to language/structural rules?
2. **Tool warning:** did a tool detect a noteworthy pattern or situation per its rule set?
3. **Conclusion about requirements/needs:** does evidence show the product delivers what users and the business need within the defined scope?

Code can be syntactically valid yet logically wrong. A warning can be a real bug, a false alarm, or a risk needing further evaluation. Zero warnings also do not prove requirements are met. Conversely, an unclassified warning does not automatically mean the product failed.

This lesson helps testers, developers, and quality evaluators read tool results accurately, turn findings into appropriate actions, and draw evidence-based conclusions.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish syntax checks, compilation/type checks, linting, static analysis, and dynamic testing.
- Explain that a tool warning is a finding requiring triage, not automatically a confirmed defect.
- Classify true positives, false positives, accepted risks, duplicates, and findings needing investigation.
- Distinguish issue severity from finding confidence and resolution priority.
- Connect test basis, acceptance criteria, test oracle, findings, and test results into an evidence chain.
- Avoid over-extrapolating from "zero syntax errors," "zero warnings," or "all existing tests pass."
- Write verification/validation conclusions with clear scope, conditions, and limitations.

## 2. Three Different Questions

| Result Needed | Primary Question | Common Evidence | What Cannot Yet Be Concluded |
|---|---|---|---|
| Valid syntax | Does code/document follow structure accepted by parser/compiler? | Parsing, compiling, syntax checking. | Is business logic right? |
| Tool warning | Did the tool detect a code pattern or risk per enabled rules? | Linter, static analyzer, scanner, compiler warnings. | Is the finding definitely a defect or already causing failures? |
| Meets requirements | Does actual behavior meet criteria and needs under tested conditions? | Requirements review, test cases, dynamic results, reconciliation, UAT, observations. | Are all out-of-scope scenarios guaranteed right? |

All three result types can appear in the same pipeline without replacing one another.

For example, syntax checking may pass while seat-holding logic is wrong. A static analyzer may flag a suspicious conditional branch; the developer investigates and discovers a real bug. After fixing, unit/integration tests confirm the no-double-holding rule. Finally, user testing confirms users understand that holding status differs from ticket purchase.

## 3. Syntax Checking: Does Code Parse Validly?

**Syntax checking** verifies whether code structure adheres to language or format grammar. Parsers typically catch missing brackets, wrong delimiters, misplaced keywords, or invalid structures.

Python example with a syntax error:

~~~python
if seat_status = "AVAILABLE":
    allow_hold()
~~~

In a conditional expression, single assignment is invalid in Python syntax. The parser reports an error before the program runs.

Fixed to:

~~~python
if seat_status == "AVAILABLE":
    allow_hold()
~~~

The code is now syntactically valid. However, that **does not prove** the logic fully meets business rules. The program might still overlook HELD, EXPIRED, or SOLD states, user permissions, or concurrency conditions.

### 3.1. Syntax Checking Applies to Many Artifact Types

- Source code: parser or compiler checks structure.
- Config files: checking JSON, YAML, XML, or equivalent format validity.
- API schemas: checking documents against schema syntax.
- Queries: checking statement structure per supported dialect.
- Specifications: checking structure or formatting if supported by tools.

A syntactically valid YAML config file can still hold wrong key names, wrong environment values, or settings failing requirements. Parsers only answer structural questions.

### 3.2. Parsing, Compiling, and Type Checking Are Not Identical

| Activity | Purpose | Example Detections |
|---|---|---|
| Parse/syntax check | Check structure against grammar. | Missing brackets, malformed statements. |
| Compile/build | Translate code or produce artifacts per toolchain. | Nonexistent symbol, unresolved dependency, build error. |
| Type checking | Check type compatibility per type system. | Passing a string into a numeric parameter. |
| Linting | Check style rules and suspicious patterns. | Unused variables, naming conventions, potentially redundant branches. |
| Static analysis | Analyze structure/data flow for latent bugs or risks without executing normal test cases. | Potential null dereferences, resource leaks, dangerous data-flow paths. |

Some compilers integrate type checking and warnings; some linters perform deep analysis. Boundaries depend on tools and configs. When reporting, record the **exact steps run** rather than labeling everything "syntax pass."

## 4. Syntactically Valid Code Can Still Be Business-Wrong

Consider the code:

~~~python
def can_hold(seat_status):
    if seat_status == "AVAILABLE" or seat_status != "SOLD":
        return True
    return False
~~~

The code is syntactically valid. Yet the logic condition is flawed: for HELD or EXPIRED states, the expression can still return `True`. The right rule in a simple example may allow only `AVAILABLE`; in a real system, expiration times, permissions, and concurrency also apply.

Preliminary fix:

~~~python
def can_hold(seat_status):
    return seat_status == "AVAILABLE"
~~~

This fix clarifies the simple state rule, yet still leaves unhandled:
- Two concurrent requests reading `AVAILABLE` simultaneously.
- Expired seats not yet updated by background jobs.
- Users lacking permission to hold seats.
- Transaction failure after checking status.
- Retries creating two holds.

This is a key example: **syntax passing is a baseline prerequisite, not sufficient proof of correctness.** Boundary testing, business rule reviews, and data invariant checks are needed.

## 5. Tool Warnings Are Findings Requiring Triage

A **finding** is output from a tool or review indicating a pattern, condition, or risk worth examining. Depending on the tool, findings may be called warnings, diagnostics, issues, alerts, or violations.

A finding is not automatically a confirmed defect. Determine:
- Does it apply to the exact code/version under evaluation?
- Is the rule properly configured and relevant to the project?
- Can the problematic path be reproduced or proven?
- What is the consequence if true?
- Are there other controls mitigating the risk?
- Should it be fixed, covered by added tests, documented as an exception, or investigated further?

### 5.1. Finding Classification Options

| Classification | Meaning | Action |
|---|---|---|
| **True positive** | Finding reflects a real issue/risk in scope. | Log defect or action item, assess severity, and fix/address. |
| **False positive** | Finding does not apply in real context or tool inferred wrongly. | Record basis, tune rules/scope, or suppress with rationale per process. |
| **Accepted risk** | Risk is real, yet an authorized person accepts it under defined conditions. | Record approver, reason, scope, mitigations, and review date. |
| **Duplicate** | Finding duplicates an existing record. | Link to original record; avoid double counting. |
| **Needs investigation** | Insufficient info to judge correctness or impact. | Collect logs, trace data flows, run tests, or ask owner. |
| **Out of scope** | Finding belongs outside the current evaluation scope. | State boundary clearly and route appropriately; do not pretend the risk does not exist. |

A finding can change classification as evidence grows. For instance, it may start as Needs investigation; after tracing data flows, it becomes True positive or False positive.

### 5.2. Example: A Null Warning Can Be Right or Wrong

A static analyzer warns that a variable may be null before a method call.

It may be a **true positive** if an external API truly returns null and code omits checks; runtime could throw an exception.

It may be a **false positive** if before the call site, validation guarantees an invariant that the tool cannot infer. However, trustworthy evidence is required: contracts, type refinements, upstream checks, or appropriate tests. Never dismiss a warning merely because "current tests haven't hit it."

Good practice is recording:
- Relevant lines/paths.
- Input conditions under which null can occur.
- Existing control mechanisms.
- Review/test evidence.
- Conclusion rationale and exception approver if applicable.

## 6. Severity, Confidence, and Priority Are Three Different Dimensions

Never slap one "High" label on every dimension.

| Dimension | Question | Example |
|---|---|---|
| **Severity** | If the issue occurs, how severe is the consequence? | Could double-sell seats or double-charge customers. |
| **Confidence** | How strong is the evidence that the finding is true? | Did the tool just spot a suspicious pattern or prove a reachable path? |
| **Priority** | How urgently must it be resolved in current context? | Bug could impact tomorrow's release, requiring immediate fix. |

Examples:
- A security finding with high severity yet low confidence may need urgent investigation.
- A formatting warning with high confidence yet low severity can go to the backlog.
- A medium finding in a rarely used module may carry lower priority than a milder bug affecting all users.

Do not let warning counts dictate quality. A thousand stylistic warnings do not equal one bug capable of losing data; at the same time, do not ignore rising new warnings in a critical module.

## 7. Static Testing and Dynamic Testing Complement Each Other

**Static testing** evaluates artifacts without executing software against dynamic test cases. Activities include reviews, walkthroughs, static analysis, linting, type checking, and document analysis.

**Dynamic testing** executes software with concrete data/conditions and observes outcomes. Activities include unit, integration, system, acceptance, performance, and execution-based security tests.

| Characteristic | Static Testing | Dynamic Testing |
|---|---|---|
| Executes program per test cases? | No. | Yes. |
| When it can begin | From requirements, design, code, and config onward. | Once executable artifacts or suitable environments exist. |
| What issues it finds | Ambiguity, contradictions, coding rule violations, suspicious data paths, structural flaws. | Runtime failures, wrong states, performance, integration, and UX issues. |
| Evidence | Review comments, rule IDs, locations, path analyses. | Inputs, expected/actual, logs, traces, states, and environments. |
| Limitations | May lack full knowledge of real behavior and runtime conditions. | Only checks executed conditions; does not cover every possibility. |

Never think static testing means only running a linter. Requirements and design reviews are high-value static activities. Similarly, dynamic testing is not only running UI tests; unit tests and API tests are dynamic testing too.

### 7.1. Combined Example

For the requirement "a customer cannot hold a seat already held by another customer":

- **Static requirements review:** clarify whether "held" expires by server time and how concurrency is handled.
- **Static design review:** examine transactions, unique constraints, and retry handling.
- **Static analysis:** find suspicious conditional branches or exception handling.
- **Unit tests:** verify state transition rules.
- **Integration tests:** send two concurrent requests to the service and check the database.
- **System tests:** verify two customers' end-to-end journeys on the integrated system.
- **Validation:** observe whether users understand holding status and know the next payment step.

Each activity provides one type of evidence. Combining them reduces gaps without claiming every case was tried.

## 8. Tool Warnings Are Not Conclusions About Requirements

Suppose a tool reports:
- State variable initialized yet unused.
- Conditional branch may always be true.
- Function does not validate input values.
- A dependency has a flagged risky version.
- An endpoint may lack authorization checks.

These findings suggest issues, yet to conclude whether requirements are met, they must connect to the test basis.

Example:

**Requirement REQ-HOLD-02:** A validly held seat must not be granted to another customer.

**Finding:** Static analyzer detects a conditional expression that could allow the HELD state through.

**Investigation:** Logic and state model review confirms that branch actually permits holding the seat a second time.

**Test case:** Create a hold for customer H1, then send a request from H2 before H1's hold expires.

**Expected result:** H2 fails to acquire a hold; H1's hold remains active; final data contains no two active holds.

**Actual result:** If H2 succeeds and two holds exist, the test fails.

**Conclusion:** Defect exists violating REQ-HOLD-02 in the tested build/environment. Fix, retest, and run regression.

The warning helped locate a suspect region, while the conclusion rests on requirements, analysis, and testing evidence.

## 9. Zero Warnings Does Not Mean Zero Bugs

A tool only finds issues within its rules, version, configuration, and analytical capability.

Reasons zero findings can occur despite existing defects:
- Relevant rules were not enabled.
- Language/framework or pattern unsupported by the tool.
- Data flows through dependencies were not fully analyzed.
- Bugs depend on timing, concurrency, or runtime environments.
- Business requirements are not encoded into rules.
- Test basis is missing or flawed.
- Tool false negatives.

Similarly, a passing test suite only proves actual matched expected for the executed tests and conditions. Without a duplicate-callback test, passing happy-path runs cannot conclude retries are safe.

### 9.1. Accurate Phrasing

| Avoid Saying | Say Instead |
|---|---|
| "Zero warnings so code has zero bugs." | "Tool reported no findings within executed rules and config scope; analysis limits remain." |
| "Syntax passed so feature works." | "Code is syntactically valid; logic and business behavior must be checked via suitable reviews/tests." |
| "All tests passed so all requirements are fully met." | "Tests in executed scope met expected results; state coverage, environment, and untested scenarios." |
| "High warning means release must stop." | "High-labeled finding requires triage by severity, confidence, impact, scope, and release policy." |
| "Warning suppressed so no issue remains." | "Finding suppressed with rationale and approver; associated risk must be documented and revisited." |

## 10. Evidence Chain from Requirements to Conclusions

To draw reliable conclusions, the team must trace:

1. **Needs/requirements:** what users or business require.
2. **Acceptance criteria:** observable acceptance conditions.
3. **Test basis:** reference documents, contracts, rules, and models.
4. **Static findings:** warnings, review comments, or analysis results.
5. **Triage:** finding classifications and rationales.
6. **Test design:** test conditions, data, environments, oracles, and expected results.
7. **Execution:** actual results, states, logs, and traces.
8. **Evaluation:** conclusion with scope, limits, and residual risks.

~~~mermaid
flowchart TD
    A["Needs / requirements"] --> B["Acceptance criteria and test basis"]
    B --> C["Review / syntax / lint / static analysis"]
    C --> D["Triage findings: true, false, investigate, risk"]
    D --> E["Test design: conditions, data, oracle"]
    E --> F["Dynamic tests and collecting actuals"]
    F --> G["Compare expected / actual"]
    G --> H["Conclusion by scope and risk"]
    D --> I["Fix / record exception / investigate"]
    I --> C
    H --> J["Next decision"]
~~~

A finding does not always need a new test; some issues are verified via review or analysis. Yet when requirements involve runtime behavior, suitable dynamic evidence is needed to avoid concluding solely from code.

## 11. Real-World Example: Reading Warnings and Assessing Requirement Fulfillment

### 11.1. Context

A ticket booking application has acceptance criteria:

- AC-01: Only AVAILABLE seats can begin a hold.
- AC-02: One seat cannot have two active holds simultaneously.
- AC-03: Holds expire by server time.
- AC-04: Users clearly see hold status and expiration time.

A test-build pipeline reports:

| Check | Result | Initial Meaning |
|---|---|---|
| Syntax/compile | Pass | Code parses/builds in current toolchain. |
| Lint | 2 warnings | Two code patterns need rule review. |
| Static analysis | 1 warning on conditional branch | Logic path worth checking. |
| Unit tests | 24/24 pass | Existing unit tests meet expected. |
| Concurrency integration test | 1 fail | Observed two requests both confirmed. |
| UI usability check | 2 testers confused states | Validation signal needing deeper investigation. |

### 11.2. Triaging Each Finding

| Finding | Investigation | Classification / Interim Conclusion |
|---|---|---|
| Unused variable | Check if missed code or leftover from refactor. | Likely code smell/cleanup; not automatically a business failure. |
| Suspicious conditional branch | Compare against state model and HELD-state test case. | If permitting second hold, true positive—file defect. |
| Potential null | Check contract and input data paths. | Needs investigation until basis confirms. |
| Concurrency integration test fail | Cross-check request IDs, final state, and AC-02 oracle. | Confirmed failure under tested conditions. |
| Users confused states | Observe tasks, understanding, and UI copy. | Validation finding; may need acceptance criteria updates. |

### 11.3. Appropriate Conclusion

We cannot conclude AC-01 through AC-04 all pass just because syntax, linting, or unit tests passed.

- AC-01 needs input-state and conditional-branch tests.
- AC-02 failed in the concurrency integration test.
- AC-03 needs boundary-timestamp and server-behavior tests, not just UI clock checks.
- AC-04 has a validation signal showing copy is not clear enough; design review and re-testing needed.

Conclusions must specify build, environment, data, test IDs, and limitations. After fixing AC-02, the team runs confirmation tests for the failure and regression tests for valid holding flows; after revising UI copy, the team re-checks both UI assertions and user validation.

## 12. Reading Tool Results in Light of Config and Scope

A static analysis report is only meaningful when knowing:
- Tool and version.
- Rule set/profile used.
- Directories, modules, and files in scope.
- Excluded files and reasons.
- Whether dependencies or generated code were analyzed.
- Severity thresholds configured to fail the pipeline.
- Whether findings are new or from a legacy baseline.
- Whether suppressions/waivers have approvers and expiration dates.

If a pipeline scans only one directory, "zero findings" applies solely to that directory. If security rules are disabled, you cannot claim security static analysis is complete.

### 12.1. Baselines and New Findings

Some projects carry extensive historical findings. A baseline distinguishes:
- Findings existing prior to the change.
- New findings introduced by the current commit.
- Findings closed after fixes.
- Reopened findings.
- Suppressed/accepted-risk findings.

This prevents historical debt from stalling pipelines, yet baselines must never become permanent dumping grounds. Owners, debt-reduction plans, and review dates are needed.

### 12.2. Responsible Suppression

When suppressing a warning:
1. State finding ID/rule and location.
2. Document why it does not apply or why risk is accepted.
3. Attach evidence if available.
4. Assign approver/owner.
5. Set expiration date or re-review trigger.
6. Re-evaluate when code, dependencies, or requirements change.

Never bulk-suppress just to turn pipelines green. Unjustified suppressions destroy signal and can mask real defects.

## 13. Designing Test Cases to Verify Requirements, Not Just Warnings

When a finding relates to a requirement, design independent tests from the test basis. Do not write tests merely to silence a tool warning.

Example AC-02: one seat has no two active holds.

| Test ID | Condition / Data | Expected Result |
|---|---|---|
| TC-01 | Seat AVAILABLE; H1 holds seat. | One valid hold for H1. |
| TC-02 | Seat HELD unexpired; H2 requests hold. | H2 rejected; H1's hold remains active. |
| TC-03 | Two requests arrive concurrently when seat AVAILABLE. | At most one succeeds; final data has no two active holds. |
| TC-04 | Hold H1 expired; H2 requests hold. | Behavior follows expiration rules; no invalid hold ID reuse. |
| TC-05 | H1 resends same request after timeout. | No duplicate hold created; result honors idempotency contract. |

Expected results should check both responses and final persisted state when risk warrants. An HTTP 409 or 200 alone is insufficient if the database still records bad state.

### 13.1. Choosing Tests by Risk

Prioritize tests capable of catching:
- Loss of uniqueness or data consistency.
- Double charges or duplicate ticket issuance.
- Unauthorized access.
- Wrong deadline handling.
- Lost events or states on timeouts.
- Misunderstood states causing unsafe actions.

Style or formatting checks can be automated for code quality, yet must not be equated with business-requirement evidence.

## 14. Choosing Appropriate Tools and Methods

| Method / Tool | Good at Detecting | Do Not Use as Sole Evidence For |
|---|---|---|
| Parser/syntax checker | Invalid syntax structure. | Business logic and requirements. |
| Compiler/type checker | Build, symbol, and type errors per type system. | Runtime behavior across all scenarios. |
| Linter | Conventions, code smells, and rule-defined suspicious patterns. | Defects already causing failures. |
| Static analyzer | Data paths/latent risks per analytical model. | Whole-system correctness. |
| Dependency/security scanner | Dependency versions, vulnerabilities, or configs per tool data/rules. | Real exposure without evaluating usage. |
| Unit/integration/system tests | Dynamic failures under executed conditions. | All out-of-scope conditions. |
| Reviews/workshops | Ambiguity, contradictions, gaps in requirements/design/code. | All runtime behaviors. |
| UAT/usability testing | Fitness for goals, workflows, and representative users. | Comprehensive technical security. |

Select tools based on language, framework, architecture, risk, and rule maintainability. Tool configurations also require review and version control.

## 15. Reporting Results Without Over-Extrapolating

A good conclusion distinguishes:
- **What was checked:** tools, rules, test cases, versions.
- **Observed results:** pass/fail/warnings/findings.
- **How findings were classified:** true/false/accepted/needs investigation.
- **Which requirements have evidence:** IDs and scope.
- **Conditions used:** build, environment, data, dependencies.
- **Remaining limitations:** out-of-scope files, disabled rules, blocked tests, differences from production.
- **Next actions:** fixes, added tests, reviews, risk acceptance, or investigation.

### 15.1. Short Report Template

~~~text
STATIC AND DYNAMIC TEST SUMMARY

BUILD / SCOPE:
- Build/commit: [...]
- Module/file/service: [...]
- Tool + version + profile/rules: [...]

SYNTAX / BUILD:
- Parse/compile: Pass / Fail
- Scope and limitations: [...]

TOOL FINDINGS:
- Total new findings: [...]
- True positive: [...]
- False positive: [...]
- Needs investigation: [...]
- Accepted risk/suppression: [...]
- Owner and deadline: [...]

DYNAMIC TEST:
- Test cases: pass [...] / fail [...] / blocked [...] / not run [...]
- Test basis / acceptance criteria: [...]
- Related defects: [...]

REQUIREMENT CONCLUSION:
- Requirements with passing evidence: [...]
- Requirements unmet/insufficient evidence: [...]
- Environment and data used: [...]
- Residual risks/out of scope: [...]

NEXT ACTION / DECISION:
- Fix or investigate: [...]
- Retest/regression: [...]
- Decision maker and review date: [...]
~~~

Tailor this template to team workflows. Never write "0 bugs" when the reality is merely "0 findings from one specific rule set."

## 16. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Treating syntax pass as correct code. | Logic and business bugs slip through. | Review and test against requirements/oracles. |
| Treating every warning as a defect. | Creates noisy tickets, loses focus. | Triage by validity, severity, confidence, and impact. |
| Treating every warning as a false positive. | Real risks ignored. | Require evidence when dismissing findings. |
| Treating zero warnings as zero bugs. | Disabled rules, false negatives, and uncoded requirements missed. | State tool scope and combine other methods. |
| Fixing just to make pipelines green. | Masks findings or weakens rules without basis. | Preserve history, suppression reasons, and approvers. |
| Using warning count as sole quality metric. | Fails to distinguish type and impact. | Track new findings, true positives, bug age, and risk coverage. |
| Checking only UI outputs. | Persisted state and side effects missed. | Cross-check API, data, and impacts by risk. |
| Using passing tests to conclude all needs are met. | Over-generalizes beyond test conditions. | Tie conclusions to requirements, coverage, and limits. |
| Failing to record tool/rule versions. | Results cannot be reproduced. | Log tool version, profile, scope, and configs. |

## 17. Practice Exercise

### Scenario

A team builds a promo-code feature. The pipeline reports:

- Syntax/compile: pass.
- Linter: warning about a declared yet unused variable.
- Static analyzer: warning that discount value could become negative.
- Unit tests: 18/18 pass.
- API integration tests: not yet run because payment sandbox is unavailable.

Approved acceptance criteria:
- AC-01: Valid promo code applies per configured rate.
- AC-02: Invalid or expired codes are rejected.
- AC-03: Total amount sent to payment matches confirmed order total.

**Tasks:**

1. State what can be concluded from syntax/compile passing.
2. Classify or determine next steps for the two warnings.
3. Explain why 18/18 passing unit tests do not suffice to prove AC-01 through AC-03.
4. Propose test cases and expected results for negative discount and expired code.
5. Write a brief conclusion stating what is known and what lacks evidence.

### Suggested Solution

- Syntax/compile pass indicates code parses/builds with the executed toolchain and config; it does not prove the discount formula is right.
- Unused variable warning needs review to check for leftover code or missing logic. Negative discount warning needs investigation of test basis, data flow, and input validation; it could be a true positive if negative values actually reach calculation.
- Unit tests only evidence the cases and oracles written. AC-03 requires reconciling amounts across API/services between orders and payment; integration tests are blocked so evidence is missing.
- Negative discount test: pass negative values via supported API/function; expected is rejection per contract, unchanged total, and no payment request sent. Expired code test: use server time past expiry; expected is rejection and unchanged total.
- Conclusion: "Source code parsed/compiled and 18 existing unit tests passed. Two findings require triage; API integration has not run due to sandbox unavailability, so insufficient evidence exists that payment amounts match orders. Resolve findings, restore environment, and run integration tests before concluding AC-03."

## 18. Checklist Before Drawing Conclusions

### Syntax and Build Results

- [ ] Recorded parser/compiler, version, and scope?
- [ ] Distinguished syntax, compile, and type-check?
- [ ] Clearly stated uninspected modules/files?

### Tool Warnings

- [ ] Do findings have ID, rule, location, and tool version?
- [ ] Triaged into true positive, false positive, duplicate, accepted risk, or needs investigation?
- [ ] Distinguished severity, confidence, and priority?
- [ ] Do suppressions have reason, owner, approver, and review conditions?

### Conclusions About Requirements

- [ ] Are requirements/acceptance criteria and test basis clear?
- [ ] Do expected results have concrete oracles?
- [ ] Does appropriate dynamic/review evidence exist for each requirement type?
- [ ] Are pass/fail/blocked/not run distinguished?
- [ ] Are conclusions tied to build, environment, data, and scope?
- [ ] Are residual risks and unverified items explicitly stated?

## 19. Key Takeaways

**Syntax checking** answers whether code is structurally valid. **Tool warnings** are findings per rules and analytical capability, requiring contextual and evidenced triage. **Conclusions about requirements/needs** must rest on test basis, acceptance criteria, oracles, actual results, and tested scope limits.

Code can be syntactically valid yet logically wrong; warnings can be right or wrong; zero warnings do not prove zero defects; passing tests do not prove every need is met. Keep the chain **requirements → criteria → findings/tests → evidence → conclusions** clear, and conclude only as far as evidence supports.
