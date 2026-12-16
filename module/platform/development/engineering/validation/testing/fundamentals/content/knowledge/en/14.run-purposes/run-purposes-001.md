# Confirmation Testing and Regression Testing

## Learning Objectives

When a defect is fixed, the testing team needs to answer two different questions. First, has the reported problem actually been resolved under the conditions that reproduced it? Second, did that change break other functionality or rules that were previously working properly? The first question belongs to **confirmation testing**; the second belongs to **regression testing**.

If you only re-run the case that previously failed, the team may confirm the fix while missing side effects. If you only run a broad regression suite without re-checking the exact conditions of the defect, the team may overlook confirming the fix objective. The two purposes need to be distinguished and coordinated within a post-change test run.

After this lesson, learners can:

- Explain the purpose of and distinguish between confirmation testing and regression testing.
- Identify the test basis, data, environment, and conditions needed to confirm that a defect has been fixed.
- Analyze change impact to select regression scope based on risk.
- Organize a test run in an appropriate order and record PASS, FAIL, BLOCKED, or NOT RUN.
- Handle cases where a defect cannot be reproduced, a test is flaky, a fix only partially resolves the issue, or regression uncovers a new defect.
- Link defects, fixes, test cases, builds, and evidence to decide whether to close a defect or continue investigation.

## 1. Two Questions After a Change

Suppose a user reports that when resetting their password, they can still use the recovery link a second time. The team verifies the defect, logs a ticket, and assigns it to a developer to fix. After a new build is available, the tester needs to check:

1. **Has the defect been fixed?** Use a valid recovery link, complete the password change, then try reusing that same link. The system must reject the subsequent attempt as required. This is confirmation testing.
2. **Did the change affect related functionality?** Check logging in with the new password, that the old password is rejected, that expired links are still rejected, that new recovery requests still work, and that another user cannot use this account's link. This is regression testing.

A fix might make the defect reproduction case pass while causing new links to also be rejected. In that case, the confirmation objective may pass in one scenario, but the password recovery feature still has a regression. Therefore, do not merge the two questions into a single conclusion such as "tested after fix."

## 2. What Is Confirmation Testing?

**Confirmation testing** is the activity of testing again to confirm that a defect has been resolved. In many teams, this activity is also called *retesting* or defect re-verification. The terminology may vary, but the goal is to verify the exact behavior that previously failed after the change is included in a build or test environment.

Confirmation testing usually starts from the defect report:

- Which conditions caused the defect to appear?
- Which steps reproduced the defect?
- What was the actual result before the fix?
- What is the expected result according to the requirements?
- Which change is believed to address the root cause?
- Which build, configuration, and data contain the fix?

### 2.1. Confirming the Right Defect Under the Right Conditions

A confirmation test case should reuse the documented reproduction conditions, or clearly explain why conditions were adjusted. If the defect only appeared with an account having an employee role, you cannot use only an administrator account to conclude that the defect has been fixed.

For example, a shipping fee calculation defect only appears when the merchandise value is exactly 500,000 VND. The confirmation case must keep that value, along with the delivery zone and promotion conditions recorded in the ticket. Changing the data to 600,000 VND may make the test pass without checking the point where the defect occurred.

### 2.2. Comparing Expected and Actual Results

The expected result must be based on requirements, business rules, or confirmed criteria. Do not mechanically use the program's new output as the baseline.

| Component | Before the Fix | After the Fix to Confirm |
| --- | --- | --- |
| Conditions | Data and state that reproduced the defect | Kept unchanged or changes explicitly documented |
| Actual result | Observed failure | Behavior matching requirements |
| Evidence | Ticket, logs, screenshots, request ID | New result, build, data, and execution trace |
| Conclusion | Defect is reproducible | Confirmed fixed within the executed scope, or still failing |

### 2.3. When Can a Defect Be Closed?

A defect should only be closed when:

- The fix is present in the right build and target test environment.
- The confirmation case is executed under appropriate conditions.
- The actual result meets the expected result.
- Evidence is saved and linked to the ticket.
- There are no remaining uncertainties that push the conclusion beyond the tested scope.

If the defect cannot be reproduced after the fix, but the initial conditions no longer exist or the environment differs significantly, there is not yet enough basis to state it is resolved. Document the limitations and request additional information or an appropriate environment.

## 3. What Is Regression Testing?

**Regression testing** is testing performed after a change to detect adverse impacts on functionality, rules, or components that previously worked. A change can be a defect fix, a new feature, a refactor, a library update, a configuration change, a data migration, or an infrastructure adjustment.

Regression answers the question: "After this change, what other parts might have been affected, and do they still work properly?"

Even a small change can have a wide impact:

- Fixing a total-price calculation function can affect discounts, taxes, shipping fees, invoices, and refunds.
- Changing token authentication can affect login, logout, password change, password recovery, and multi-device sessions.
- Updating a database schema can affect queries, reports, background jobs, and integrations.
- Changing a timeout configuration can affect retries, transaction states, and duplicate request handling.

Regression testing does not mean running the entire test suite after every change. The team needs to select scope based on impact and risk, while clearly documenting which parts were run and which were not.

## 4. Distinguishing Confirmation Testing and Regression Testing

| Criterion | Confirmation Testing | Regression Testing |
| --- | --- | --- |
| Purpose | Verify that a reported defect has been resolved | Detect side effects caused by a change |
| Question | Does the specific defect still occur? | Does previously working related functionality still behave correctly? |
| Starting point | Defect report and reproduction steps | Change impact analysis and risk |
| Scope | Focused on failure-triggering conditions and necessary variants | Covers features, flows, and components that may be affected |
| Test cases | Defect reproduction case, corresponding data, and expected result | Existing or new cases selected based on impact |
| Desired outcome | The reported failure no longer occurs under confirmation conditions | No new failures appear within the regression scope |
| Traceability | Defect → confirmation case → build → result | Change → impact analysis → regression cases → result |

The two activities complement each other. A post-fix test run can include both confirmation and regression, but the purpose of each case must be clearly categorized so the report does not mislead readers.

## 5. Workflow for a Post-Fix Test Run

A practical workflow may consist of the following steps:

### Step 1: Receive the Fix and Change Information

Identify the ticket, defect description, known root cause, commit or version containing the fix, changed components, and developer notes. Do not begin testing on a build that does not yet contain the fix or whose version cannot be identified.

### Step 2: Check Readiness Conditions

Verify that the build is deployed to the right environment, configurations and dependent services are operational, required data can be prepared, and accounts have the right permissions. If the environment is not ready, record BLOCKED instead of inferring software results.

### Step 3: Execute Confirmation Testing

Run the defect reproduction case and necessary variants. Compare against the expected result. If it still FAILS, save the evidence and return it to the handling team. If it PASSES, record clearly under what conditions it was confirmed.

### Step 4: Analyze Impact

Examine the fixed component, contracts, data, call flows, states, and dependent features. Identify areas that may be directly or indirectly affected. Refer to defect history and feature risk.

### Step 5: Select and Execute Regression Testing

Select cases by risk level, proximity to the changed area, business criticality, and resources. You can start with a smoke test, followed by targeted cases, and expand to a broader regression suite when needed.

### Step 6: Investigate Results and Classify Issues

If a regression case FAILS, verify whether it is a new failure caused by the fix, a pre-existing defect, an environment issue, or a faulty test script. Link a new ticket or related ticket; do not automatically blame every failure on the latest commit.

### Step 7: Summarize and Decide

Record confirmation results, regression results, blocked cases, untested risks, and limitations. Propose closing the defect, continuing fixes, opening a new defect, or deferring the release decision according to team process.

## 6. Selecting Regression Scope by Impact and Risk

Running more tests does not automatically produce better decisions. The regression set should focus on areas likely to be impacted and where failures carry significant consequences.

### 6.1. Analyzing Change Impact

Start from:

- Files, modules, services, or configurations that changed.
- Functions, APIs, schemas, events, or contracts affected.
- Callers and downstream dependencies invoked.
- Business flows using that component.
- Data and state that could be altered.
- Related roles or permissions.
- External integrations and background jobs.

For example, changing the total-price calculation function can affect the shopping cart, order confirmation, payment, invoicing, refunds, and revenue reports. Simply re-running unit tests for the total function is not enough if the change can affect how other components consume the result.

### 6.2. Categorizing Impact Areas

| Area | Meaning | Example |
| --- | --- | --- |
| Direct | Component or rule that was modified | Shipping fee calculation function |
| Adjacent | Component exchanging data directly with the fixed part | Order creation service receiving the shipping fee |
| By business flow | End-to-end feature using the changed output | Customer confirming an order and viewing total amount |
| Broad risk | Critical feature that may be indirectly affected | Invoicing, refunds, reporting, and reconciliation |
| Currently out of scope | No evidence of relation or insufficient testing resources | Other features not using the changed data or component |

Categorizing impact areas is an evidence-based hypothesis, not an absolute guarantee. If architecture or dependencies are unclear, expand the scope or document the risk.

### 6.3. Prioritizing by Risk

Evaluate at least the following factors:

- Impact severity if the feature fails.
- Likelihood that the change affects that feature.
- Usage frequency and user reach.
- Defect history in the related area.
- Complexity and number of dependencies.
- Detectability and recoverability when a failure occurs.
- Financial, security, data, or compliance obligations.

A defect on a rarely used screen may still be high priority if it exposes sensitive data. A change in pricing logic usually requires broader testing than a change that only edits help text. Priority needs to be explained in context, not solely by a single score.

### 6.4. Multi-Layered Scope Selection

Regression can be organized in layers:

1. **Smoke test:** quick check of core flows to determine whether the build and environment are fit for deeper testing.
2. **Targeted regression:** checking components, APIs, rules, and flows close to the change.
3. **Broader regression:** checking business flows and integrations with indirect risk.
4. **Full or near-full regression:** used for wide-ranging changes, high risk, before major release milestones, or when required by policy.

Smoke tests do not replace confirmation testing. They only indicate whether basic flows work well enough to proceed. Likewise, do not call a test run "full regression" if many parts were skipped without documentation.

## 7. End-to-End Example: Fixing a Shipping Fee Calculation Defect

Suppose business requirements specify:

- Eligible orders in the standard delivery zone with merchandise value of 500,000 VND or more receive free shipping.
- Orders below the threshold incur a 30,000 VND fee.
- Discount codes do not change the value used to evaluate the threshold in this example.

Ticket DEF-241 records that an order with merchandise value of exactly 500,000 VND is still charged 30,000 VND. The defect was reproduced on build 3.2.0.

### 7.1. Confirmation Testing

The confirmation case must preserve the conditions of the defect:

| Field | Value |
| --- | --- |
| Test ID | CONF-SHIP-01 |
| Defect | DEF-241 |
| Build before fix | 3.2.0 |
| Build with fix | 3.2.1 |
| Merchandise value | 500,000 VND |
| Delivery zone | Standard |
| Promotion | None |
| Expected | Shipping fee 0 VND |
| Actual before fix | 30,000 VND |
| Actual after fix required | 0 VND |

After running on build 3.2.1, if the fee is 0 VND and all conditions are fully recorded, the confirmation case passes within that scope.

### 7.2. Regression Testing

Impact analysis shows that the fee logic is called when calculating cart totals and confirming orders. Select the following cases:

| Test ID | Scenario | Expected |
| --- | --- | --- |
| REG-SHIP-01 | Order of 499,999 VND | Fee 30,000 VND |
| REG-SHIP-02 | Order of 500,000 VND | Fee 0 VND |
| REG-SHIP-03 | Order of 500,001 VND | Fee 0 VND |
| REG-SHIP-04 | Order in another delivery zone | Policy of that zone is applied |
| REG-CART-01 | Updating quantity brings total below threshold | Fee is recalculated accurately |
| REG-CART-02 | Updating quantity brings total to threshold | Fee is recalculated accurately |
| REG-ORDER-01 | Reviewing total at confirmation step | Total and fee match the rules |
| REG-ORDER-02 | Reloading page or resubmitting request | Old fee is not retained and duplicate order is not created |

CONF-SHIP-01 confirms the specific defect. The REG cases check related areas and potentially affected behaviors. Running only CONF-SHIP-01 leaves the team without evidence on cart updates or other delivery zones.

### 7.3. Interpreting Results

| DEF-241 Confirmation | Regression | Interpretation |
| --- | --- | --- |
| PASS | PASS | There is evidence the specific defect is fixed and all executed regression cases passed within the selected scope |
| FAIL | PASS | The reported defect remains; do not close DEF-241 even though other cases passed |
| PASS | FAIL | The specific defect may be fixed, but the change introduced or exposed another failure; regression needs investigation |
| BLOCKED | PASS | Cannot yet confirm the defect; passing regression cases do not substitute for a blocked confirmation case |
| PASS | BLOCKED | Specific defect is confirmed; risk remains due to unexecuted regression scope |

The conclusion must state the scope and build clearly. Do not write "all shipping functionality tested" if only the cases above were executed.

## 8. Confirmation Testing at Different Levels

A confirmation case can be executed at the level appropriate to where the defect occurs:

| Level | How to Confirm | Example |
| --- | --- | --- |
| Component | Call the function or test the module with reproduction data | Fee calculation function returns 0 at threshold |
| Component integration | Check exchange between modules | Cart Service receives new fee and calculates total accurately |
| API | Send request to endpoint and check response/state | API reports 0 fee and saves accurate order total |
| System | Execute flow through UI or complete system | User sees accurate total before confirming |
| System integration | Check interaction with external services | Shipping service receives accurate value and zone |
| Acceptance | Confirm against business criteria | Business representative confirms fee policy is met |

If a defect is detected in the UI but the root cause lies in the API, it may need confirmation at both the API level and the UI flow. Choose the level based on failure conditions and risk, not only where the user sees the symptom.

## 9. When Confirmation Fails or Cannot Be Reproduced

### 9.1. The Defect Still Appears

If the confirmation case still FAILS:

1. Check whether the right build and fix have been deployed.
2. Verify that data and preconditions match the original ticket.
3. Check whether the expected result and measurement method are accurate.
4. Save the actual result and evidence.
5. Update the ticket with the build, reproduction steps, and post-fix differences.
6. Return it to the handling team; do not close the defect.

If the defect only remains in one variant, state clearly which part passed and which part still fails. Do not mark the entire defect as fixed just because one simple scenario passed.

### 9.2. Unable to Reproduce

This may happen because data changed, the environment differs, the defect is time-dependent, or the issue occurs intermittently. In that case:

- Preserve the original evidence.
- Compare builds, configurations, data, and dependencies.
- Inspect historical logs/traces if available and permitted.
- Retry under controlled conditions or using equivalent data.
- Record an unverified status if there is insufficient evidence.

Unable to reproduce is an investigation outcome, not automatic proof that the defect has been fixed.

### 9.3. Flaky Confirmation Tests

If under the same conditions a case sometimes PASSES and sometimes FAILS, examine:

- Shared data or state.
- Unstable external dependencies.
- Clocks, timezones, or timeouts.
- Race conditions or concurrent operations.
- Test scripts with insufficient waits or inaccurate assertions.
- Inconsistent environments and builds.

Record the number of runs and conditions. Do not retry until you get one PASS and discard the FAIL runs.

## 10. When Regression Testing Uncovers a New Defect

Regression can detect a failure caused by the fix, or it can expose an old defect or an environment issue.

When a regression case FAILS:

1. Confirm whether the case passed before the change, if historical data is available.
2. Check current version, data, configuration, and execution conditions.
3. Look for a connection to the recently changed component or contract.
4. Reproduce under controlled conditions and save evidence.
5. Create a new defect or link to an existing defect per convention.
6. Assess impact and update the regression scope.

Do not automatically blame a developer or new commit just because a failure appeared after deployment. Temporal correlation is an investigation lead, not proof of root cause.

### 10.1. Distinguishing New Defects from Pre-Existing Defects

If results from a previous build are available, compare the same test, data, and environment. If the old build also FAILED, it may be a pre-existing defect or an environment change. If the old build PASSED and the new build FAILED under equivalent conditions, the likelihood of regression increases, though investigation is still needed.

## 11. Organizing Execution Order

Execution order depends on cost, stability, and risk level. A reference sequence:

1. **Verify build and environment:** confirm the right artifact, configuration, and data.
2. **Smoke test:** check minimal flows to avoid running deep test suites on a broken build.
3. **Confirmation testing:** run the defect reproduction case and directly related variants.
4. **Targeted regression:** run tests for components, APIs, and flows close to the change.
5. **Broader regression:** check areas with indirect risk or critical business flows.
6. **Acceptance or final checks:** perform when required by release scope.
7. **Summarize:** update results, blocked items, new defects, and remaining risks.

For critical defects or emergency fixes, the team can adjust the order to verify the most critical flows quickly. Any scope changes must be documented so decision-makers understand what has evidence.

## 12. Preparing Environment and Data for the Run

A post-fix run is only meaningful if the team knows which version they are testing and under what conditions.

### 12.1. Version and Configuration

Record:

- Build or commit containing the fix.
- Execution environment.
- Relevant feature flags and configuration.
- Versions of dependent services.
- Applied schemas or migrations.
- Pipeline status and deployed artifacts.

Do not run tests on one build and attach the results to another build.

### 12.2. Data

Prepare reproducible data, including:

- Appropriate accounts and roles.
- Required initial states.
- Failure-triggering values and boundary/neighboring values.
- Data for related flows.
- Transaction codes or unique IDs for traceability.
- Clean data to run regression without depending on earlier cases.

For payment, email, or notification transactions, prefer sandboxes and test data. Do not create unnecessary real-world side effects just to confirm a fix.

### 12.3. Isolation and Cleanup

If cases run in parallel, ensure they do not concurrently modify the same order, account, or transaction. Use dedicated fixtures, unique identifiers, or a data allocation mechanism. After execution, clean up per process and record the state if data must be preserved as evidence.

## 13. Automating Confirmation and Regression Tests

Automation is especially useful for confirmation and regression cases that run frequently and have stable data and expected results.

### 13.1. Confirmation Cases Can Become Automated Regression Tests

After a defect is fixed and confirmation passes, consider adding that case to the regression suite. This helps check that the defect does not return in subsequent changes. Before adding, ensure:

- The case is stably reproducible.
- The expected result has an independent basis.
- Data is cleanly created and cleaned up.
- Assertions check the right behavior and state.
- There is no dependency on execution order or shared data.

### 13.2. Choosing the Right Automation Level

| Case Type | Typically Suitable Automation Approach |
| --- | --- |
| Calculation logic with clear inputs/outputs | Unit or component tests |
| API contracts | API tests or contract tests |
| Multi-service flows | Integration or system tests |
| Critical user journeys | Selected end-to-end tests |
| Experience observations hard to assert | Supplemental manual testing |

You do not need to automate every scenario at the UI layer if logic can be checked at a lower layer while keeping a few representative end-to-end cases. This reduces execution time and maintenance cost.

### 13.3. Managing Flaky Tests

An unstable test can erode the team's trust in the regression suite. Categorize causes, track flaky rates, fix data/environment/scripts, and do not hide them with unlimited retries. If a test must be temporarily disabled, document the reason, owner, and restoration plan.

### 13.4. Maintaining the Regression Suite

The test suite must be reviewed when requirements change or features are removed:

- Remove duplicate cases while maintaining necessary risk coverage.
- Update expected results according to newly confirmed requirements.
- Fix outdated data and fixtures.
- Mark cases that are no longer applicable rather than letting them run silently.
- Add tests for occurred defects and newly identified risks.
- Track runtime and stability of each group.

## 14. Run Results and Post-Test Decisions

Confirmation and regression results should be reported separately:

| Status | Meaning | Next Action |
| --- | --- | --- |
| PASS | Case met expected result under executed conditions | Save evidence and continue scope |
| FAIL | Deviation observed | Create/update defect, investigate, and assess impact |
| BLOCKED | Unable to evaluate due to environment, data, or dependencies | Resolve blocking condition and reschedule rerun |
| NOT RUN | Not yet executed | Record reason and unverified risk |

### 14.1. Example Decision Table

| Confirmation Testing | Regression | Interpretation |
| --- | --- | --- |
| PASS | PASS | Evidence confirms defect fix and selected regression scope passed |
| FAIL | PASS | Original defect is not confirmed as fixed |
| PASS | FAIL | Fix may meet its specific target, but other failures remain to address |
| BLOCKED | PASS | Cannot close defect because confirmation case could not be evaluated |
| PASS | BLOCKED | Specific defect passed, but untested regression risk remains |
| FAIL | FAIL | Both original defect and failures in related scope need investigation |

### 14.2. Defect Closure Criteria vs. Release Criteria

Closing a defect and making a release decision are two related but non-identical decisions. A defect may be confirmed fixed within a specific scope while some regression cases remain BLOCKED. Conversely, a low-impact defect might be accepted to exist temporarily under a risk decision by an authorized person, even if unfixed.

Reports need to distinguish:

- Defects confirmed fixed.
- Defects still open or reopened.
- New failures found via regression.
- Cases blocked or not run.
- Accepted risks and the decision-maker.
- Limitations of the test scope.

## 15. Post-Fix Test Run Plan Template

The following template can be used to plan or record results:

~~~
Run ID:
Objective:
Related defect / change:
Build / commit:
Environment and configuration:

PART A — CONFIRMATION TESTING
- Initial reproduction conditions:
- Test ID:
- Data:
- Expected result:
- Actual result:
- Status:
- Evidence:

PART B — REGRESSION TESTING
- Impact analysis:
- Risk areas:
- Selected test suite / Test IDs:
- Excluded parts and reasons:
- Per-case results:
- New defects / related tickets:

Conclusion:
- Original defect:
- Regression:
- BLOCKED / NOT RUN:
- Remaining risks:
- Confirmer / decision:
~~~

This template helps readers avoid confusing a run that only confirmed a defect with one that completed regression testing. When a project uses a test management tool, equivalent fields can be stored in the test run and linked to tickets instead of creating a separate document.

## 16. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Only re-running the defect case and calling it regression | Misses impact on related features | Analyze impact and select regression cases |
| Running regression suite but forgetting the defect reproduction case | No evidence the specific defect was fixed | Mark confirmation case and result separately |
| Replacing reproduction data with easy-to-pass data | May mask the defect | Keep original conditions or explain changes |
| Running on an unidentified build | Unknown whether the fix was tested | Record build, commit, and environment |
| Closing a defect after one non-reproducible PASS | Unreliable conclusion | Save evidence and verify required conditions |
| Treating timeout as failed payment | May create duplicate transactions | Reconcile state before retrying |
| Running all tests without risk analysis | Wastes time, hard to interpret results | Select scope by impact and risk level |
| Ignoring BLOCKED tests | Reports artificially inflated coverage | Explicitly disclose untested areas and reasons |
| Retrying until PASS and discarding FAILs | Hides flaky tests or intermittent defects | Record all runs and investigate stability |
| Blaming every new failure on the fix | Leads to unfounded root cause conclusions | Compare builds, data, environment, and history |

## 17. Pre-Closure Checklist for a Test Run

1. **Fix:** Were the right build and commit containing the change deployed?
2. **Conditions:** Does the confirmation case reproduce the exact defect conditions?
3. **Oracle:** Is the expected result well-grounded and confirmed?
4. **Confirmation:** Have the original defect case and necessary variants been run?
5. **Impact:** Have related components, APIs, data, states, and flows been analyzed?
6. **Regression:** Do the selected cases represent the main risks?
7. **Environment:** Have build, configuration, dependencies, and data been recorded?
8. **Results:** Are PASS, FAIL, BLOCKED, and NOT RUN clearly distinguished?
9. **New failures:** Have they been verified and linked to appropriate tickets?
10. **Evidence:** Is there traceability from defect to test run and results?
11. **Limitations:** Are blocked cases, unexecuted areas, and remaining risks stated?
12. **Decision:** Does defect closure or release recommendation have an accountable owner and rationale?

## 18. Self-Check Exercise

A simulated banking application has a defect: after a user successfully changes their PIN, the old PIN can still be used to authenticate in another feature. The development team fixes the credential update logic. A new build has been deployed to the test environment.

Identify which cases are confirmation testing and which are regression testing; state the evidence to collect.

**Scenario A.** Change to a new PIN, then use the old PIN to authenticate again in the exact feature that reproduced the defect.

**Scenario B.** Log in and authenticate successfully with the new PIN across supported features.

**Scenario C.** Try an incorrect PIN; the account locks according to policy after the specified number of failed attempts.

**Scenario D.** Recover the account through another workflow and verify the PIN state after recovery.

**Scenario E.** The confirmation test is BLOCKED because the test environment failed to synchronize the authentication service; other regression tests all PASS.

<details>
<summary>Suggested Answers</summary>

- **A — Confirmation testing.** This is the direct condition reproducing the defect. Expected: the old PIN is rejected after a successful PIN change; record test account, build, before/after state, and authentication result.
- **B — Regression.** Verify the new PIN still works in related features, ensuring the fix did not accidentally lock out all authentication.
- **C — Regression.** Verify invalid-PIN handling and account lockout rules are unaffected.
- **D — Regression.** Check the account recovery flow and credential state after the change.
- **E — Cannot yet conclude the defect is fixed.** Passing other regression tests does not substitute for a BLOCKED confirmation case. Fix environment synchronization and re-run case A; the report must clearly highlight what remains unverified.

</details>

## Key Takeaways

Confirmation testing focuses on whether a specific defect has been resolved under its reproduction conditions. Regression testing examines whether other functions and rules were affected by the change. Distinguish both purposes in plans and reports; keep data, build, and expected results traceable; and select regression scope based on impact analysis and risk. A trustworthy test run must clearly show which cases passed, which failed, which were blocked, and which parts still lack evidence.