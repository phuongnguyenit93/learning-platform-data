# Combining Static Evidence with Execution Evidence

## Learning Objectives

A single program run shows how software behaved under specific conditions. Examining requirements, designs, source code, or configurations can catch issues even before the program is run. These two kinds of activities produce different evidence. Relying solely on execution results risks missing contradictory requirements, design flaws, or unexecuted paths. Examining only documents and source code leaves unknown how the software actually behaves in concrete environments and data.

After this lesson, learners will be able to:

- Distinguish static testing and dynamic testing, while explaining the type of evidence each approach produces.
- Identify evidence from reviewing requirements, designs, source code, configurations, and from software execution results.
- Combine static findings with dynamic test cases to verify risks, investigate bugs, and verify fixes.
- Build traceability from requirements to review findings, test conditions, test cases, run results, and defects.
- Evaluate the limits of each evidence type, avoiding over-extrapolation from one warning or one passing run.
- Choose the scope of combining static and dynamic testing by risk, test level, and development lifecycle.

## 1. Why Combine Two Types of Evidence?

Consider a shipping fee rule: orders worth 500,000 VND or more receive free shipping; orders below the threshold pay 30,000 VND. The team can read requirements and source code to see if the comparison condition matches the rule. The team can also run the function with values 499,999, 500,000, and 500,001 VND to observe outputs.

The two activities answer two different questions:

- **Static evidence:** do requirements, designs, or source code show signs of ambiguity, missing conditions, contradictions, or rule violations?
- **Execution evidence:** when software runs with chosen inputs and environments, does actual behavior match expectations?

If code review spots a potentially wrong comparison operator, that is a finding worth investigating. If running at the exact threshold yields 30,000 VND when 0 VND was expected, that is dynamic evidence of a failure. When combined, the team links the faulty behavior to the suspicious code, fixes the root cause, and re-runs to verify.

Combining does not mean reviewing every document and testing every line of code. Teams choose checks based on objectives, risks, costs, and required evidence. A requirement can be reviewed before code exists; a build may need dynamic testing once environments are ready; an operational finding may demand log analysis, change review, and controlled reproduction.

## 2. Distinguishing Static Testing and Dynamic Testing

### 2.1. Static Testing

**Static testing** evaluates a work product without executing that product itself. Subjects can be requirements, acceptance criteria, designs, diagrams, source code, configurations, test scripts, or user guides.

Common practices:

- Reviewing requirements for ambiguity, omissions, contradictions, or unverifiable statements.
- Reviewing designs and architectures to identify dependencies, failure points, security risks, or missing recovery mechanisms.
- Reviewing source code to check logic, readability, coding standards, and error handling.
- Tool-based static analysis to spot dangerous code patterns, unused variables, incompatible data types, error-prone paths, or rule violations.
- Reviewing test cases and data to spot unjustified expected results, missing boundaries, or unrepeatable steps.

A static analysis tool still runs as a program, yet it inspects the target artifact without running the application or function being evaluated. Thus, executing the tool does not turn that activity into dynamic testing of the application.

### 2.2. Dynamic Testing

**Dynamic testing** evaluates software by executing it under chosen conditions, observing outputs, and comparing against expectations or acceptance criteria.

Examples:

- Calling a function with specific input data and comparing return values.
- Sending requests to an API and inspecting status, schema, data, and side effects.
- Interacting with a UI and verifying messages, states, or user journeys.
- Running integration tests to observe data across multiple services.
- Measuring response times under defined load and environments.

Dynamic results can include outputs, responses, logs, traces, metrics, database changes, transaction states, or observed failures. A single run only provides evidence for the executed conditions; it does not automatically represent all data, devices, or paths.

### 2.3. Comparison Table

| Aspect | Static Testing | Dynamic Testing |
| --- | --- | --- |
| Common subjects | Requirements, designs, code, configurations, testware | Running program or system |
| Is the target object executed? | No | Yes |
| Primary question | What issues, gaps, or contradictions exist in the artifact? | Is actual behavior right under these conditions? |
| When it can be done | From draft requirements or design onward | Once executable software or components exist |
| Techniques | Reviews, walkthroughs, inspections, static analysis | Unit, API, UI, integration, system, performance tests |
| Evidence | Findings, comments, analysis warnings, review decisions | Execution results, outputs, responses, logs, traces, data states |
| Limitations | Does not prove actual runtime behavior | Does not cover every possible path and state |

### 2.4. Distinguishing "Static Findings" from "Failures"

A review finding can indicate code risks being wrong, without always representing an observed failure yet. For example, an error-handling branch missing validation could cause an error under rare conditions; if those conditions have not been executed, the team lacks dynamic evidence of that failure.

Conversely, a dynamic test case can fail without yet knowing the root cause. Software can return wrong results due to code defects, bad data, configuration, environment, or wrong test oracles. Investigation is required before concluding.

## 3. Sources of Static Evidence

### 3.1. Requirements and Acceptance Criteria Reviews

Requirements reviews catch issues before investing in design and implementation. Requirements can be examined with questions:

- Are actors, conditions, and required behaviors clearly stated?
- Are observable or verifiable expected results present?
- Are boundary values, rejection conditions, or exception flows missing?
- Are there contradictions with other requirements or business rules?
- Are data definitions, units, timezones, precision, and rounding specified when needed?
- Is behavior stated for dependency timeouts, invalid data, or repeated actions?

For example, "large orders get free shipping" is not clear enough. How much is "large"? Compared before or after discounts? Including tax? How is the exact threshold handled? Reviews turn vague phrasing into questions for Product to confirm before writing tests.

### 3.2. Design and Architecture Reviews

Design reviews examine how components collaborate to fulfill requirements. Teams can look for:

- Unclear component ownership for a business rule.
- Interfaces missing input validation or error responses.
- Data flows capable of creating inconsistent states.
- Missing timeout, retry, idempotency, or rollback handling.
- Integration points carrying permission, trust, or security risks.
- Insufficient observability to investigate failures.

An architecture diagram might show an order created before payment verification. That signals a need to clarify intermediate states and handling when payment is declined. Dynamic tests can later verify actual states, while design review surfaces the question early.

### 3.3. Source Code and Configuration Reviews

Code reviews find wrong conditional logic, missing boundary checks, improper exception handling, unused variables or branches, mishandled sensitive data, and convention violations. Configuration reviews spot endpoints pointing to the wrong environment, overly broad permissions, unsuitable timeouts, or misconfigured feature flags.

A review finding should specify location, relevant condition or rule, risk, and suggested verification. A comment like "this looks off" is less actionable than: "Requirement specifies free shipping from 500,000 VND upward; current condition uses greater-than, so exact threshold fails to enter the free-shipping branch."

### 3.4. Tool-Based Static Analysis

Static analysis tools can check numerous code patterns consistently and repeatedly, such as:

- Type errors or paths using uninitialized values.
- Unused variables, imports, or branches.
- Nullability issues or empty-value handling.
- Potentially unsafe query or operation patterns.
- Coding standard or architectural rule violations.
- Dependencies with known vulnerabilities per tool databases.

Tool outputs must be inspected. A warning can be a **false positive** because the tool lacks full context; or a true warning whose actual risk is lower than assumed. Teams must classify, confirm, log exclusion rationales if ignored, and tune tool rules appropriately.

### 3.5. Testware Reviews

Test cases, test data, scripts, and test plans are also work products eligible for static review. Teams should check:

- Do test cases trace back to requirements or risks?
- Do expected results come from a trustworthy basis?
- Are steps clear enough for someone else to execute?
- Does data represent the partitions and boundary values needing checks?
- Could test scripts accidentally always pass or test the wrong condition?
- Do suites secretly depend on execution order or shared data?

Reviewing testware prevents automating a flawed check. A green test run holds little value if it compares output against actual output or uses an expected result copied from the logic under test.

## 4. Sources of Execution Evidence

### 4.1. Test Case Results

Execution results should link to test ID, version, environment, data, timestamp, executor/worker, and status. PASS means observed results match criteria under executed conditions. FAIL means a discrepancy from criteria was observed. BLOCKED means evaluation could not proceed due to a blocker. NOT RUN means not yet executed.

Never fold BLOCKED and NOT RUN into PASS. Nor blame every infrastructure failure on the product under test without evidence.

### 4.2. Outputs and Responses

For functions or APIs, outputs and responses show values, status codes, schemas, headers, and payloads. Cross-check against contracts or independent rules. HTTP 200 does not guarantee body values are right; a UI showing "success" does not guarantee the transaction persisted properly.

### 4.3. States and Side Effects

Some behaviors can only be verified by inspecting post-action state: records created, inventory reserved, login sessions issued, transactions recorded, or events emitted. Choose reliable and authorized observation points.

### 4.4. Logs, Metrics, and Traces

Logs, metrics, and traces add context to run results. They help pinpoint involved components, timing, retry counts, and cross-service paths. However, link them via request ID or correlation ID and interpret alongside execution conditions. A warning log alone does not prove users saw a failure; an aggregate metric does not always explain root cause.

### 4.5. Execution Conditions

Every dynamic result must be interpreted alongside:

- Running version or build.
- Environment and relevant configuration.
- Input data and initial state.
- Actor roles and permissions.
- Device, browser, or platform if impactful.
- Status of dependent services.
- Timing and load if tests involve performance or time.

Without these details, the team cannot reproduce results or may miscompare two runs taken under different conditions.

## 5. How Do Both Types of Evidence Complement Each Other?

| Situation | What Static Evidence Contributes | What Execution Evidence Contributes |
|---|---|---|
| Ambiguous requirements | Detects missing thresholds, units, exceptions, or expected results | Verifies behavior after requirements are clarified |
| Calculation logic | Reviews formulas, operators, data types, and rounding | Runs representative and boundary data and verifies outputs |
| Authorization | Reviews permission design and access check points | Tests authorized and unauthorized roles |
| Dependency fault handling | Reviews timeouts, retries, rollbacks, and intermediate states | Simulates timeouts or failures and observes actual state |
| Performance | Reviews architecture, queries, and potential bottlenecks | Measures latency and resources under defined load |
| Security | Reviews code, configs, and data flows | Verifies behavior in authorized environments and real configs |
| Test automation | Reviews assertions, fixtures, data, and independence | Runs scripts to observe pass/fail and stability |

Static testing finds bugs early and helps pick high-value dynamic cases. Dynamic testing confirms real impact and exposes things reviews missed. Combining both raises decision confidence without turning them into absolute proof of zero defects.

## 6. Workflow for Combining Evidence

A practical workflow can follow these steps. Teams may iterate or run steps in parallel depending on context.

### Step 1: Identify Objective and Risks

State the behavior, requirement, or quality attribute to verify. Identify consequences of failure, user scope, and trigger conditions. This guides which artifacts to review and which dynamic cases to run.

### Step 2: Review the Test Basis

Read requirements, acceptance criteria, business rules, and related contracts. Record questions, contradictions, and assumptions. Do not turn an unconfirmed assumption into an expected result.

### Step 3: Review Relevant Design, Code, or Configs

Pick artifacts directly tied to the risk. Log findings with location, basis, and potential impact. If no code exists yet, review design or contracts; if code exists, review diffs and run static analysis.

### Step 4: Convert Findings into Test Conditions

Each significant finding can prompt dynamic questions: what conditions trigger the risk? What data activates it? Which outputs or states must be observed? If a finding is a definite bug in an artifact yet un-reproduced, state what was verified statically and what awaits execution.

### Step 5: Design and Prepare Dynamic Tests

Select techniques, data, environment, test oracle, and evidence-collection methods. Ensure expected results are independent of the implementation under test. Prepare reproducible data and avoid unwanted impact on live systems.

### Step 6: Execute and Compare

Run tests, log statuses, save evidence, and compare against expectations. On discrepancies, document symptoms first before blaming a static finding as the cause.

### Step 7: Cross-Check Both Evidence Sources

Verify whether the static finding explains the failure. If not, broaden investigation: data, environment, config, dependencies, oracle, and execution path. A failure may stem from a different cause than initially suspected.

### Step 8: Fix, Re-Review, and Retest

After changes, review the diff or config to verify the fix addresses the root cause without introducing new risks. Re-run failed cases and select regression scope by impact. Record evidence before and after changes.

### Step 9: Synthesize Conclusions and Residual Risks

Clearly state which requirements were reviewed, which findings were resolved, which cases ran, which passed or failed, what was blocked, and conclusion limits. Never merge static finding counts and dynamic test counts into one coverage percentage if the two metrics measure different things.

## 7. Running Example: Shipping Fee Calculation at Threshold

Suppose a requirement is confirmed:

> For valid orders with no promotions applied and in standard delivery zones, item value of 500,000 VND or more gets free shipping. Below the threshold pays 30,000 VND.

### 7.1. Static Evidence from Requirements Review

Reviewers verify whether the requirement specifies:

- Whether comparison value is item total before or after discounts.
- Whether tax counts toward the threshold value.
- Whether the 500,000 VND threshold is inclusive.
- Whether the rule applies to all delivery zones.
- Whether cancelled or invalid orders are in scope.

In this example, conditions are clearly bounded. If the initial requirement only read "orders from 500,000 free," the review must log questions for Product confirmation.

### 7.2. Static Evidence from Code Review

Illustrative code has a threshold operator bug:

~~~python
def shipping_fee(order_total_vnd: int) -> int:
    if order_total_vnd > 500_000:
        return 0
    return 30_000
~~~

The review can log a finding:

~~~text
Finding: F-PRICE-01
Location: comparison condition in shipping_fee
Basis: requirement states 500,000 VND or more gets free shipping
Static observation: code uses > operator, excluding exact 500,000
Risk: orders right at threshold get charged 30,000 VND
Recommendation: verify rule and use an inclusive threshold condition
~~~

This is a source-code finding. It shows a discrepancy between implementation and requirement; the team still needs to verify behavior in an appropriate runtime environment.

### 7.3. Designing Dynamic Tests from the Finding

Select values around the threshold:

| Test ID | Input (VND) | Selection Rationale | Expected (VND) |
| --- | ---: | --- | ---: |
| PRICE-01 | 499,999 | Just below threshold | 30,000 |
| PRICE-02 | 500,000 | Exact threshold | 0 |
| PRICE-03 | 500,001 | Just above threshold | 0 |

Executing the original function:

~~~python
cases = [
    (499_999, 30_000),
    (500_000, 0),
    (500_001, 0),
]

for amount, expected in cases:
    actual = shipping_fee(amount)
    result = "PASS" if actual == expected else "FAIL"
    print(amount, expected, actual, result)
~~~

Expected output with the buggy code:

| Input | Expected | Actual | Result |
| ---: | ---: | ---: | --- |
| 499,999 | 30,000 | 30,000 | PASS |
| 500,000 | 0 | 30,000 | FAIL |
| 500,001 | 0 | 0 | PASS |

Case PRICE-02 produces dynamic evidence that behavior at the exact threshold is wrong. This matches finding F-PRICE-01, narrowing down the root cause. Two passing cases do not prove all shipping fee cases are right; they only confirm the two executed values.

### 7.4. After Fixing, Combine Review and Re-Execution

Illustrative fix:

~~~python
def shipping_fee(order_total_vnd: int) -> int:
    if order_total_vnd >= 500_000:
        return 0
    return 30_000
~~~

After fixing, the team:

1. Reviews the change to confirm the condition includes the threshold without altering other rules accidentally.
2. Re-runs PRICE-01, PRICE-02, and PRICE-03.
3. Runs additional related cases if totals can be affected by discounts, taxes, or delivery zones.
4. Logs the new version, results, and evidence.
5. Closes the finding once sufficient basis shows the cause is resolved within verification scope.

Reviewing the fix is static evidence of the code change; re-running is dynamic evidence of behavior. Both together support a stronger conclusion.

## 8. Second Example: Access Control Verification

Suppose a requirement specifies only admin roles can view organization-wide revenue reports.

### Static Evidence

Design or code review can check:

- Whether permission checks live server-side or merely hide a UI button.
- Which trusted auth source supplies roles.
- Which endpoints return report data.
- Whether alternate routes or endpoints bypass checks.
- Whether logs record denied access without leaking sensitive data.

A finding may indicate the API only checks that a user is logged in without checking admin role. This is a review risk; verify in an authorized environment.

### Dynamic Evidence

Prepare test accounts with admin and regular employee roles:

| Role | Action | Expected |
| --- | --- | --- |
| Admin | Call report API | Permitted and receives scoped data |
| Employee | Call same API | Denied per contract, receives no report data |
| Unauthenticated | Call API | Prompted for auth or denied per policy |

Testing the API directly matters because hiding a UI button does not guarantee endpoint protection. If an employee receives data, that is an observed failure requiring resolution via proper security procedures.

### Combining Both Sources

Reviews uncover paths likely missing checks; dynamic tests verify real permissions via UI/API. If dynamic tests fail, the team uses static findings to guide investigation. If dynamic tests pass, the team should still consider unchecked endpoints/paths and limits of the tested role set.

## 9. Traceability from Requirements to Conclusions

To combine evidence systematically, link artifacts using stable IDs. An illustrative trace chain:

~~~text
REQ-PRICE-01
    |
    +--> REV-REQ-04: Review clarifies threshold includes 500,000
    |
    +--> F-PRICE-01: Code review spots comparison operator excluding threshold
              |
              +--> TC-PRICE-02: Dynamic test at 500,000 VND
                        |
                        +--> RUN-2026-014: FAIL on build 1.8.0
                        |
                        +--> FIX-238: Change comparison condition
                                  |
                                  +--> REV-FIX-07: Review fix
                                  |
                                  +--> RUN-2026-019: PASS on build 1.8.1
~~~

This chain answers:

- Which requirement generated the check?
- Which review finding led to the dynamic case?
- On which build and environment did the case run?
- Which fix addressed the finding?
- What evidence confirms the fix?
- Which requirements or risks still lack evidence?

### 9.1. Example Traceability Matrix

| Requirement / Risk | Static Evidence | Dynamic Testing | Conclusion |
| --- | --- | --- | --- |
| Free shipping at threshold | Review requirements and code condition | Values below, at, and above threshold | Verifies threshold rule for selected values |
| Employees cannot view reports | Review API permission checks | Call API with admin, employee, and guest roles | Verifies authorization behavior for tested roles |
| Timeout does not create duplicate transactions | Review idempotency design and transaction states | Simulate timeout and resend same request | Verifies retry handling in simulated scenario |

Not every row needs a finding. A review may find zero issues; record that outcome along with scope and participants too. One finding can lead to multiple dynamic cases, and one dynamic case can support verifying multiple related conditions as long as expected results remain distinct.

## 10. When Two Evidence Sources Disagree

Reviews and executions do not always give identical signals. Consider these cases:

| Observation | Interpretation and Next Step |
| --- | --- |
| Review warns of risk, dynamic test PASSES | Check whether the trigger condition actually executed; the test may not have hit the risky path. Keep finding until disproven with basis. |
| Review found no issue, dynamic test FAILS | Check oracle, data, environment, and state; expand review along the actual execution path. |
| Static analyzer warns, yet review judges false positive | Document reason, context, and decision; consider updating rules or controlled suppression. |
| Dynamic test FAILS yet cannot be reproduced | Keep initial evidence; examine timing, load, data, and stability; do not delete results just because the next run passed. |
| Review finding fixed yet test still FAILS | Fix may have missed root cause, missed another branch, or test oracle/environment is flawed; keep investigating. |
| Tests PASS yet production metrics degrade | Check differences in data, load, configs, users, and environments; expand testing or monitoring appropriately. |

### 10.1. Do Not Force Both Sources to Confirm Each Other

Reviews and executions can catch independent issues. A review finding about maintainability may have no corresponding dynamic test. A failure appearing only under production load may not be obvious in code review. The goal is combining insights when related, not forcing an execution test for every review comment or discarding findings because some tests passed.

### 10.2. Handling False Positives and False Negatives

- **False positive:** a tool or reviewer reports an issue, yet inspection shows that condition does not pose the claimed risk. Document exclusion rationale clearly; never delete warnings just to look clean.
- **False negative:** a check fails to detect an existing problem. Zero findings do not prove an artifact flawless; review scope, rules, reviewer skills, and untested risks.

In dynamic testing, a test can pass because data failed to trigger the defect or assertions were too weak. Thus, test oracles and data designs also require static reviews.

## 11. Integrating into the Development Lifecycle and CI

Combining evidence does not happen only right before release day. Place activities across milestones:

| Milestone | Static Activities | Dynamic Activities |
| --- | --- | --- |
| Requirements creation | Review clarity, completeness, verifiability | Prototypes or interaction checks if validating assumptions |
| Design | Review architecture, data flows, and risks | Proofs of concept or early component tests where feasible |
| Development | Code reviews, linting, static analysis, config reviews | Unit/component tests, API tests on builds |
| Integration | Review contracts, migrations, and configurations | Integration tests, contract tests, system tests |
| Pre-release | Review results, open findings, and residual risks | Regression, smoke, acceptance, and planned non-functional tests |
| Post-release | Review incidents, changes, and contributing factors | Monitoring, controlled production checks, post-fix verification |

### 11.1. Pipeline Example

~~~mermaid
flowchart TD
    CHANGE[Pull request / change] --> STATIC[Review + lint + static analysis]
    STATIC --> GATE{Critical finding?}
    GATE -->|Yes| REVIEW[Investigate / fix / re-review]
    REVIEW --> STATIC
    GATE -->|No| BUILD[Build artifact]
    BUILD --> DYNAMIC[Unit / API / integration tests]
    DYNAMIC --> RESULT{Results pass?}
    RESULT -->|No| DEBUG[Investigate failure and update tests]
    DEBUG --> CHANGE
    RESULT -->|Yes| REPORT[Synthesize evidence and risks]
    REPORT --> RELEASE[Release step decision]
~~~

This is an organizational example—not every static warning must block builds. Teams must define thresholds, finding types, exceptions, and approvers. Critical warnings or security risks may require upfront resolution; others can be logged and tracked per policy.

### 11.2. Do Not Reduce a Pipeline to a Single Green Metric

A pipeline should report separately:

- Review outcomes and finding counts by severity.
- Static analysis results, enabled rules, and approved exceptions.
- Which test suites actually ran vs. were skipped.
- PASS, FAIL, BLOCKED, and NOT RUN.
- Requirement/risk coverage and remaining limits.
- Artifact versions, environments, and evidence links.

A "green" status is meaningful only when decision-makers understand what checks it includes and what it excludes.

## 12. Evaluating Evidence Quality

Useful evidence needs source, context, relevance, and re-verifiability.

### 12.1. Relevance

Evidence must answer the specific question asked. A homepage screenshot does not verify persisted order data. An unused-variable finding does not directly prove fee logic is wrong. Select evidence by objective and criterion.

### 12.2. Traceability

Link evidence to requirements, artifacts, test IDs, findings, builds, and environments. Without reference IDs or sources, others cannot tell which run produced it.

### 12.3. Reproducibility

Record conditions, data, versions, and steps clearly enough to re-verify when needed. Reviews should also record artifact location, version, or commit examined.

### 12.4. Independence of Expected Results

Expected results must come from requirements or reliable oracles, not copied from the software under test's own outputs. If the same bug lives in both code and test oracle, tests can pass while the product is wrong.

### 12.5. Completeness and Limitations

State what was checked, what was not, excluded conditions, and open assumptions. Never equate "no findings found" with "no defects," or "all executed tests passed" with "defect-free product."

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Static analysis passing means bug-free code" | Tools only check rules and patterns they know; scope and configs have limits |
| "Review found nothing so no need to run tests" | Reviews do not verify actual behavior under execution conditions |
| "Dynamic tests passed so code review is unnecessary" | Tests only cover executed conditions; reviews spot risks in unexecuted paths |
| "Every static finding is a realized defect" | Findings can be latent risks or false positives; verification and classification are needed |
| "A dynamic failure proves code is the cause" | Data, environment, dependencies, configs, or oracles can also be wrong |
| "Adding more tests alone suffices for confidence" | Right test oracles, suited data, traceability, and risk-based scope are needed |
| "High code coverage proves requirements are verified" | Code coverage does not show whether assertions check right behavior |
| "Static and dynamic evidence must always agree" | They can detect independent problem classes; discrepancies need explanation |

## 14. Template for Combined Evidence Recording

Use this template for a requirement or risk needing verification:

~~~
Requirement / risk ID:
Objective to verify:
Basis and expected result:

Static evidence:
- Artifact and version/commit:
- Review method or tool:
- Findings / comments:
- Risk level and decision:

Dynamic evidence:
- Test ID / build:
- Environment and data:
- Execution steps or conditions:
- Expected result:
- Actual result:
- PASS / FAIL / BLOCKED / NOT RUN:
- Logs / traces / states / evidence links:

Link between finding and test:
Changes or fixes:
Fix review:
Retest and regression results:
Untested areas / assumptions / residual risks:
Scoped conclusion:
~~~

Not every field must be filled for every activity. The template's purpose is clarifying sources and boundaries of evidence so others can review decisions.

## 15. Checklist Before Concluding

Before stating a requirement is verified, ask:

1. **Basis:** Are requirements and expected results clear, consistent, and sourced?
2. **Static review:** Which related artifacts were examined? Which versions? Which findings remain open?
3. **Static analysis:** Which tools ran, which rules were enabled, and which exceptions were approved?
4. **Dynamic testing:** Which cases actually ran on which build and environment?
5. **Data:** Do inputs cover partitions, boundary values, and risky states?
6. **Observation:** Were necessary outputs, states, and side effects verified?
7. **Cross-check:** Does any static finding relate to a failure? Are there alternate hypotheses to check?
8. **Fixes:** Were changes re-reviewed and retested?
9. **Traceability:** Can requirements, findings, tests, builds, and results be linked by ID or link?
10. **Limitations:** Are blocked cases, untested areas, and residual risks clearly stated?

## 16. Self-Check Exercise

A reporting service permits only admin users to view revenue data. The team performs these activities:

**Scenario A.** Code review detects an endpoint only checks whether the user is logged in, with no admin role check visible.

**Scenario B.** A test calls the endpoint with an employee account and receives HTTP 403; the test is marked PASS per contract.

**Scenario C.** A static analysis tool flags an unreachable code branch, yet the team verifies build config conditions prevent that branch from compiling in the current build.

**Scenario D.** All existing tests pass, yet no case tests direct endpoint access when users call the API bypassing the UI.

**Scenario E.** After a fix, review confirms the role check was added to the API; tests with employee and admin accounts both pass.

Classify each evidence type, state what was verified, and identify conclusion limitations.

<details>
<summary>Answer hints</summary>

- **A — Static evidence from code review.** This is a finding about missing authorization risk; alone it does not prove an unauthorized user actually accessed data.
- **B — Dynamic evidence.** Results show the employee account was denied under tested case conditions. Must still verify endpoint, build, data, and whether expected result is accurate.
- **C — Static analysis result requiring build-config verification.** Can be recorded as inapplicable to the current artifact if backed by compilation-condition evidence; still check configs or branches in other relevant builds.
- **D — Insufficient evidence scope.** Existing tests do not check the endpoint directly, so server-side protection boundary remains unverified. Add API tests with varying roles and auth states.
- **E — Complementary static and dynamic evidence.** Review confirms the change resides in the API; execution tests verify two roles under chosen conditions. Still state untested roles, endpoints, and paths if any remain.

</details>

## Key Takeaways

Static testing detects issues in requirements, designs, code, configs, and testware without executing the target object. Dynamic testing shows actual behavior when software runs with concrete data and environments. Use reviews and static analysis to clarify bases, spot risks, and guide test cases; use execution to verify behavior, capture failures, and verify fixes. Linking both types of evidence to requirements, findings, test IDs, versions, and results lets teams draw grounded conclusions while clearly stating what remains unverified.
