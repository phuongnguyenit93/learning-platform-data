# Distinguishing Confirmation Testing from Regression Testing

When a defect is reported and a developer fixes the code, the team needs to answer two different questions. First, has the specific defect been resolved? Second, has the change used to fix the defect broken any currently working functionality? These two questions correspond to **confirmation testing** (often called retesting) and **regression testing**.

Confirmation testing focuses on reproducing the known defect under appropriate conditions to verify that the incorrect behavior no longer occurs and the expected result has been restored. Regression testing focuses on finding unintended impacts of the change on related behaviors, components, or flows that previously worked. Both activities are often performed together after a bug fix, but they have different objectives, scopes, and evidence.

## 1. What Is Confirmation Testing?

Confirmation testing directly verifies the documented issue. The tester uses the reproduction steps, data, conditions, and expected results from the bug report to verify the build containing the fix.

Primary objectives:

- Confirm that the original defect is reproducible on the defective version or that there is reliable evidence of the pre-fix behavior.
- Re-run the failed case against the version containing the fix.
- Verify that the actual result now matches the expected result.
- Check conditions directly related to the defect cause, such as boundary values, states, or triggering roles.
- Record the version, environment, data, and evidence so that the decision is traceable.

Confirmation testing is usually narrow and focused in scope. If the defect is "users with the Viewer role can still delete orders", confirmation testing must re-run the delete request as a Viewer and verify that the operation is rejected and the data is not modified. Simply checking that another page still loads does not prove the authorization defect has been fixed.

### Conditions for Meaningful Confirmation

The confirmation case must preserve the conditions that triggered the defect. If the original report occurred when a discount code expired in the store's time zone, re-running with a still-valid code or a different time zone may fail to test the actual defect.

Before running, you need to understand:

- Which version had the defect and which version contains the fix.
- The minimum steps to reproduce.
- The required data, initial state, roles, and configuration.
- The actual result before the fix and the expected result.
- Special conditions such as timing, load, concurrency, or event ordering.
- The scope of technical changes related to the defect.

If the defect is no longer reproducible on the old version because the environment or data has changed, document the limitation clearly. Do not conclude that the fix succeeded just because the defect could not be reproduced under different conditions.

## 2. What Is Regression Testing?

Regression testing evaluates whether a new change causes adverse effects on functionality that previously worked. The change may be a bug fix, a new feature, a refactoring, a library upgrade, a configuration change, a data migration, or an infrastructure change.

Regression testing looks for issues such as:

- Existing functionality no longer works.
- A related flow returns a different result than before.
- An API contract or message schema changed unexpectedly.
- Data is incorrect, lost, duplicated, or inconsistently updated.
- Access permissions, state, or business rules are affected.
- Integrations with other components are broken.
- Performance, reliability, or compatibility degrades.

Regression scope is typically broader than confirmation test cases. It is selected based on the potential impact of the change and the risk level of related features. It is not necessary to re-run every test for every fix; you need to select a test set strong enough to provide evidence commensurate with the risk.

For example, when fixing how discount code expiration dates are calculated, regression testing may include applying valid codes, expired codes, codes not yet active, combining multiple promotions, calculating order totals, payment, and revenue reporting. The goal is to detect whether the date/time fix breaks other behaviors in the ordering workflow.

## 3. Direct Comparison of the Two Test Types

| Criterion | Confirmation testing (retesting) | Regression testing |
| --- | --- | --- |
| Primary question | Has the specific defect been resolved? | Did the change break any working behavior? |
| Starting point | Bug report, reproduction steps, and expected result | Change scope, dependencies, and risk |
| Scope | Focused on the defect and triggering conditions | Covers affected features and related flows |
| Data | Prioritizes original defect reproduction data and variants close to the root cause | Data representing existing behavior, related branches, and boundary conditions |
| Timing | After a testable fix is available | After a change; may run before, during, and after integration depending on the pipeline |
| Result to prove | The defective behavior no longer occurs; the specific requirement is met | Existing behavior continues to work properly within the tested scope |
| Failure scope | The original defect remains or evidence is insufficient | A new defect exists or existing behavior is impacted |

Brief example:

- Confirmation testing: send an order deletion request using a Viewer account and verify a rejection response is received and the order still exists.
- Regression: verify that Admin can still delete orders per the workflow; Viewer can still read orders; Editor can still update permitted fields; related APIs and reports still work.

You cannot use the result of one type as a complete substitute for the other. A passing confirmation case only proves the specific defect was tested; it does not prove the change did not break other functionality. A passing regression suite also does not prove the original defect was properly reproduced and confirmed fixed, unless that suite contains the appropriate confirmation case.

## 4. Distinguishing from Re-running After a Failed Run

In practice, the word "retest" is sometimes used to mean re-running a test after any failure is handled. To avoid confusion, teams should use clear names and statuses:

- **Confirmation testing:** re-running the case for a defect that has been fixed.
- **Test rerun:** re-executing a test to determine whether a failure is repeatable or caused by the environment, flakiness, or data.
- **Regression testing:** checking whether existing behaviors are impacted by a change.

Re-running a test is not automatically confirmation testing. If a test fails because the runner lost connection and then passes on the next run, the team needs to triage the failure rather than closing a defect. Similarly, re-running the entire suite does not mean the team has performed deliberate regression analysis.

## 5. Workflow After Receiving a Bug Fix

A repeatable workflow helps teams avoid skipping confirmation or regression steps.

1. **Read and clarify the defect:** confirm the conditions, actual result, expected result, impact severity, and reproduction steps.
2. **Inspect the fix:** identify the commit/build containing the change, the modified components, and the developer's notes.
3. **Prepare environment and data:** restore the initial state, correct roles, configuration, and dependencies.
4. **Run confirmation testing:** execute the original reproduction steps and variants directly related to the root cause.
5. **Assess impact:** inspect modified files, modules, APIs, schemas, configurations, data, and dependent components.
6. **Select regression tests:** prioritize behaviors in the same component, related business flows, and risks that may be affected.
7. **Run regression tests:** execute at the appropriate levels, record results, and triage failures.
8. **Verify newly discovered defects:** if a new defect appears, create or link a defect, determine scope, and check whether it relates to the fix.
9. **Update status:** clearly record whether confirmation testing and regression passed, failed, or lack sufficient evidence.
10. **Make integration/release decision:** base it on quality criteria, risk level, and missing evidence.

The workflow may vary depending on severity and release cadence. For urgent defects, the team may run a high-risk test set first, then expand checks according to an approved plan. Clearly document what was run and what remains pending.

## 6. Impact Analysis to Select Regression Scope

Do not select regression tests based solely on the names of recently modified files. A small change in a shared library or domain rule can affect many flows. Conversely, a large change inside an isolated component may have a narrower impact scope than expected.

### Sources of Information for Analysis

- **Source code and dependencies:** classes, functions, modules, libraries, and components calling the modified part.
- **Requirements and business rules:** behaviors sharing rules or related data.
- **APIs and contracts:** endpoints, schemas, events, messages, and related consumers/providers.
- **Data and storage:** tables, queries, migrations, transactions, caches, and indexes.
- **Configuration and infrastructure:** feature flags, permissions, environment variables, runtime, brokers, and external services.
- **Defect history:** similar defects, past regression bugs, and components with high instability.
- **Usage level and impact:** number of users, transactions, data, or dependent operations.

### Nearby Scope vs. Wider Scope

**Nearby regression** checks behaviors directly within the component or code area that just changed. **Wider/system regression** checks flows across other components that may be indirectly affected.

For example, changing a fee calculation rule may require:

- Unit tests for formulas, rounding, and boundary values.
- Integration tests for storing amounts, taxes, and discount codes.
- API tests for total amount and fee breakdown responses.
- E2E tests for cart, payment, and invoice flows.

Scope must be chosen according to risk and actual relationships. Not every change needs to run every layer.

## 7. Risk-Based Regression Test Selection

When the test suite is large, the team needs to prioritize execution order and select a set suited to the available time.

Prioritization factors:

1. Severity if the behavior breaks.
2. Likelihood that the modified component affects that behavior.
3. Usage frequency and number of affected users.
4. Defect history and stability of the area.
5. Difficulty of detection or recovery after release.
6. Cost and execution time of the tests.

The regression set can be divided as follows:

| Test set | Content | Appropriate timing |
| --- | --- | --- |
| Smoke/sanity | Quick check of essential functions and startup capability | After build or test deployment |
| Selective regression | Tests directly related to the change and nearby dependencies | Every pull request or after a fix |
| Extended regression | Related flows, integrations, and high-risk areas | Before major merges, release candidates, or on a CI schedule |
| Full regression | Selected suite for the entire product or release scope | Before major releases, nightly, or when changes are broad |

Names and contents of each set may differ across organizations. What matters is that selection criteria, owners, and execution timing are clear.

Do not select tests merely because they run fast. A slow test protecting a critical transaction may need priority in a release gate. The pipeline can be tiered to provide early feedback and then continue running deeper sets.

## 8. Detailed Example: Fixing an Expired Discount Code Defect

Suppose a user can apply an expired discount code when the store operates in a different time zone from the server. The bug report contains:

- Code `SAVE10` expires at 00:00 on June 1 in the store's time zone.
- The user submits an order at 00:15 on June 1 in store time.
- The API still applies the discount and returns the discounted total.
- Expected result: the expired code must be rejected and the total must not be discounted.

### Confirmation Testing

Re-run the original reproduction conditions on the build containing the fix:

1. Create a discount code with a known expiration timestamp and a specified store time zone.
2. Set the clock or time data according to the reproduction conditions.
3. Send a request applying the code after the expiration time.
4. Verify that the API rejects the code with the appropriate business error code.
5. Verify that the total is not discounted and no code-usage record is created.

Add direct variants around the root cause:

- Submit right at the expiration timestamp according to the agreed inclusive/exclusive rule.
- Submit immediately before the expiration timestamp.
- Submit after the expiration timestamp in a store time zone different from UTC.
- Submit a code whose start time has not yet arrived.

This is confirmation testing because each case directly targets the code validity rule and the reported timing defect.

### Regression Testing

Next, select existing behaviors that may be affected by the date/time change:

| Area | Required regression tests | Reason |
| --- | --- | --- |
| Valid codes | Valid codes are still applied and discounts are calculated accurately | Avoid falsely rejecting valid codes |
| Minimum conditions | Orders meeting the minimum value receive the discount; orders below the threshold are rejected | Verify combined rules |
| Usage limits | Single-use or exhausted codes cannot be applied again | Protect state and usage counts |
| Promotion combinations | Stacking or exclusion rules remain accurate | Changes may affect pricing calculation order |
| Payment | Amount sent to the payment gateway matches the post-discount total | Protect transactions |
| Invoices and reports | Discount amount, tax, and total are recorded accurately | Protect downstream data |
| Multi-timezone | Users in other time zones still see consistent validity periods | Detect impact outside the initial scope |

The confirmation cases answer "is the expired code rejected properly?". The regression set answers "do existing discount code rules and billing flows still work properly?".

## 9. Authorization Example: Defect Confirmation and Role Regression

Suppose a defect allows the Viewer role to call the order deletion API.

**Confirmation testing:**

- Use a logged-in Viewer account.
- Send a delete order request to the affected endpoint.
- Verify the rejection response per the API contract.
- Verify the order still exists and no deletion event is emitted.

**Regression:**

- Admin can still delete orders per the permitted workflow.
- Viewer can still read permitted fields.
- Editor can still update fields within their permissions.
- Users cannot access orders belonging to another tenant.
- Other APIs sharing the same authorization middleware still work.
- Audit logs record the correct user and action.

This example shows that an authorization fix can affect other roles or endpoints sharing the permission-checking mechanism.

## 10. Designing and Maintaining the Regression Suite

The regression suite must be managed as a product asset. Each test should have a clear purpose, conditions, and links so the team knows when to run it and why.

### Information to Store for Each Test

- Test ID and behavior description.
- Requirement, risk, or defect that the test protects.
- Related components, APIs, data, and roles.
- Required test level and environment.
- Input conditions, initial state, and expected results.
- Priority, execution time, and stability.
- Owner and last review date.

### Avoiding Duplicate or Obsolete Tests

Many similar tests can slow down the suite without significantly increasing evidence. Review:

- Are multiple tests checking the exact same rule with similar data?
- Does a higher-level test already cover the behavior checked by a lower-level test?
- Are any tests tied to removed or changed requirements?
- Do tests have strong enough assertions to catch incorrect behavior?
- Can repetitive checks be moved to a faster and more stable layer?

Do not delete a test simply because it rarely fails. A test protecting a severe risk may rarely catch a defect yet still remain valuable. Removal should be based on scope analysis, substitute evidence, and a traceable decision.

### Managing Unstable Tests

Flaky tests can erode trust in regression results. When detected:

1. Preserve the original failure result.
2. Collect logs, traces, data, and environment conditions.
3. Distinguish transient product defects from test or infrastructure errors.
4. Fix root causes such as fixed waits, shared data, ordering dependencies, or concurrency.
5. If temporary quarantine is necessary, record the owner, reason, due date, and alternative verification measures for critical risks.

Do not automatically ignore a failed test after a successful rerun. Triage and history are needed so decision-makers understand the initial signal.

## 11. Automating Confirmation Testing and Regression

Both types of testing can be automated, but each must be tied to its specific purpose.

### Automating Confirmation Testing

When a defect is fixed, the reproduction steps can be turned into an automated test to prevent recurrence. The test needs to:

- Recreate the conditions that caused the defect.
- Check the expected result at the appropriate boundary.
- Not depend on production data or out-of-scope external services.
- Have a name and link to the defect for traceability.
- Run in the appropriate pipeline after related changes.

For example, an automated test checking expired codes in the store's time zone can be added to the unit or integration suite depending on where the rule is enforced. When kept long-term to detect recurrence, the test becomes part of the regression suite.

### Automating Regression

The pipeline can organize steps as follows:

```mermaid
flowchart TD
    A[New commit or fix] --> B[Build and fast checks]
    B --> C[Run defect confirmation test]
    C --> D{Original defect fixed?}
    D -- No --> E[Keep defect open and investigate]
    D -- Yes --> F[Change impact analysis]
    F --> G[Select regression tests by risk]
    G --> H[Run selective regression]
    H --> I{Existing behavior affected?}
    I -- Yes --> J[Triage and create/link defect]
    I -- No --> K[Update evidence and status]
    K --> L[Evaluate merge/release criteria]
```

Separating steps in the pipeline allows reports to show whether the original defect remains unfixed or another behavior was affected. If it only displays "regression suite failed", readers struggle to know which part needs attention.

### Choosing the Appropriate Layer

- Unit tests are usually suitable for calculation rules, boundary value handling, and local state.
- Integration tests are suitable for databases, APIs, brokers, transactions, and contracts.
- System/E2E tests are suitable for selected critical business journeys spanning multiple components.
- Targeted manual testing remains necessary when behavior is hard to simulate, depends on user experience, or involves strong exploratory elements.

Not all confirmation testing requires E2E. Test at the lowest layer capable of proving the defect is fixed, then supplement with higher layers when risk lies in component interactions.

## 12. Handling Failed or Inconclusive Results

When confirmation testing fails, the defect may still exist, the reproduction steps may no longer be accurate, the build may not contain the change, or the environment may not meet conditions. Check before concluding:

- Has the correct build/commit been deployed?
- Are the data and initial state correct?
- Do roles, permissions, time zones, and configuration match the report?
- Is the fix enabled via the required feature flag or configuration?
- Did external dependencies or environment errors skew the result?

If confirmation passes but regression fails, the fix may have resolved the original defect while introducing side effects. Open or link a new defect, determine the scope, and evaluate rollback options.

Reporting statuses should distinguish:

| Status | Meaning |
| --- | --- |
| Pass | Test conditions met with valid evidence |
| Fail | Actual result does not meet criteria |
| Blocked | Cannot run due to missing environment, data, permissions, or dependencies |
| Not run | Not yet executed |
| Inconclusive | Executed but evidence is insufficient to conclude |
| Flaky / Unstable | Unstable results currently under investigation |

Do not turn Blocked or Inconclusive into Pass. Missing evidence must be explicitly stated in the release decision.

## 13. Reporting Evidence and Traceability

A post-fix report should help others understand both confirmation and regression results. At a minimum, record:

1. Defect ID and original defect description.
2. Build/commit containing the fix.
3. Environment, configuration, data, and roles.
4. Confirmation cases executed and results.
5. Regression scope, selection rationale, and results.
6. New failures, not-run statuses, or blocked items.
7. Required logs, screenshots, traces, data, or artifact links.
8. Conclusion, remaining risks, and next responsible owner.

Report template:

```text
DEFECT: BUG-4821
SUMMARY: Expired coupon accepted in store timezone
FIX BUILD: checkout-4.8.2+build.193
ENVIRONMENT: QA / store timezone Asia/Ho_Chi_Minh
FIX CONFIRMATION:
  - Original reproduction: PASS
  - Expired boundary case: PASS
  - Valid-before-expiry case: PASS
REGRESSION SCOPE:
  - Coupon eligibility: PASS
  - Minimum order value: PASS
  - Payment amount mapping: PASS
  - Invoice total: PASS
NOT RUN:
  - Full cross-browser E2E: scheduled in release candidate
BLOCKERS: None for selected scope
EVIDENCE: test run 193, report link, sanitized request IDs
CONCLUSION: Fix confirmed; selected regression passed
```

The template only illustrates presentation format. Statuses must reflect actual results; do not record PASS for tests not run or run under different conditions.

## 14. Completion Criteria Before Closing a Defect

Before moving a defect to verified or closed status, review:

- The original reproduction case ran on the exact build containing the fix.
- Expected results were verified directly, including related state or data.
- Variants near the root cause were tested where appropriate.
- Failures during confirmation were triaged and explained.
- Risk-based regression scope was executed or has a clear approved plan.
- New regression defects were created or linked.
- Evidence is traceable to the build, environment, and data.
- Unchecked risks or scope are documented for decision-makers.

Closing a defect and accepting a release can be two separate decisions. A defect may be confirmed fixed while the release remains blocked by a new regression bug. Conversely, an organization may have a risk acceptance process for a limited scope, provided that decision is recorded under proper authority.

## 15. Common Mistakes

- **Running only the original test:** confirmation passes but impact on related functionality is missed.
- **Running only the regression suite:** the suite passes without containing the original defect's reproduction conditions.
- **Confusing rerun with retesting:** a test passes on rerun without identifying the cause of the initial failure.
- **Selecting regression by intuition:** missing indirect dependencies or high risks.
- **Running all tests without tiering:** slow pipelines and delayed critical feedback.
- **Using data different from defect conditions:** failing to reproduce the issue properly yet concluding the fix passed.
- **Not checking data state:** the API returns the expected error, but data was already mutated beforehand.
- **Ignoring quarantined tests:** creating untracked evidence gaps.
- **Not saving build and environment details:** results cannot be reproduced or compared.
- **Closing defects based only on verbal confirmation:** lacking concrete evidence or execution results.

## 16. Post-Fix Execution Checklist

**Confirmation testing**

- [ ] Understood the defect's reproduction steps, actual result, and expected result.
- [ ] Correct build containing the fix is deployed to the test environment.
- [ ] Data, roles, configuration, and initial state are appropriate.
- [ ] Re-ran the original reproduction case.
- [ ] Tested boundary values or variants directly tied to the root cause.
- [ ] Verified both the response and state/data impacts where needed.

**Regression testing**

- [ ] Analyzed affected components, dependencies, APIs, data, and configuration.
- [ ] Selected tests based on risk level and change scope.
- [ ] Critical existing behaviors and related flows were tested.
- [ ] Test levels were selected appropriately for defect boundaries.
- [ ] New failures, unstable tests, and not-run items are clearly categorized.

**Reporting and decision**

- [ ] Confirmation and regression results are reported separately.
- [ ] Build, environment, data, and evidence are traceable.
- [ ] New defects are created or linked when side effects occur.
- [ ] Gaps and remaining risks are clearly documented.
- [ ] Responsible decision-makers have sufficient evidence to close the defect, merge, or release.

## 17. Key Takeaways

- Confirmation testing answers whether the specific defect has been resolved.
- Regression testing answers whether the change broke any already-working behavior.
- Confirmation testing focuses on the defect's reproduction steps, conditions, and expected results.
- Regression is selected by change impact, dependencies, and risk; running every test on every fix is not always necessary.
- Re-running (rerun) to investigate a failure is not synonymous with confirmation testing.
- A fix can pass confirmation yet still cause regression bugs; report both results separately.
- Automating confirmation tests brings fixed defects into the regression suite to prevent recurrence.
- Conclusions must be tied to specific builds, environments, data, scope, and evidence.

## Self-Check Questions

1. What two different questions do confirmation testing and regression testing answer?
2. Why is re-running just the single failed test insufficient to conclude that a change is safe?
3. When confirming an authorization defect, besides the API response, what data states or impacts should be checked?
4. Analyze the impact of changing a fee calculation rule and select appropriate regression testing layers.
5. Distinguish confirmation testing, test rerun, and regression testing using an example.
6. If the confirmation test passes but a regression test fails, how should the team investigate and report it?
7. Why is it necessary to record the build, environment, data, and separate results for both activities?
8. Create a confirmation and regression plan for a defect you have encountered, clearly stating scope and completion criteria.
