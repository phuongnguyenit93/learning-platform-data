# Distinguishing confirmation testing from regression testing

After fixing a defect, the team needs to answer two different questions. **Confirmation testing** (often called retesting) verifies that the specific bug has been fixed and that the behavior described in the defect now works properly. **Regression testing** verifies that the change made to fix the bug has not broken previously working functionality or flows.

The two activities are often performed in the same fix verification cycle, but they cannot replace each other. Re-running the exact test that failed and seeing it PASS does not prove that related functional areas were unaffected. Conversely, running a broad regression suite without re-running the original defect-inducing condition does not prove that the bug has been fixed.

This lesson explains the goals, scope, and test selection for each activity; guides the execution order after a fix is available; clarifies build, environment, data, and oracle conditions; and presents how to record results, handle failures, and maintain regression suites in CI/CD.

## 1. Definitions and goals

| Aspect | Confirmation testing | Regression testing |
|---|---|---|
| Core question | Has the defect been fixed? | Did the change cause side effects in other functionality? |
| Goal | Verify that previously failing behavior now meets the expected result | Detect new bugs or degraded behavior caused by the change |
| Scope | The defect, reproduction conditions, and direct variants of the bug | Functions, components, integrations, and flows at risk of being affected |
| Test selection | Based on the defect report and reproduction steps | Based on impact analysis, dependencies, and risk |
| Expected result | Result described in the defect/requirement | Previously accepted contract and behavior |
| Key outcome | Defect fixed, still reproducible, or inconclusive | Regression pass/fail, executed scope, and residual risk |

Confirmation testing is usually more focused and narrower. Regression testing can be very small or very broad depending on the impact of the change. There is no rule that regression must always run the entire suite; scope must be based on risk and release policy.

## 2. Simple example

A defect describes: when a user with the SUPPORT role updates a profile, the API returns 403 even though the policy permits the operation.

Confirmation testing needs to re-run the condition that caused the defect:

1. Use the build containing the fix.
2. Create or select a user with the SUPPORT role in the right tenant.
3. Send the profile update request following the reproduction steps.
4. Verify the response and profile state.
5. Verify that unauthorized roles are still rejected if that is part of the defect/acceptance criteria.

Regression testing examines related behaviors that might be affected:

- ADMIN can still update profiles.
- USER can only update permitted fields.
- SUPPORT cannot access unauthorized fields.
- Profile read still works.
- Audit events are still recorded.
- Other APIs sharing the authorization policy still work.

Only testing that SUPPORT succeeds is not enough to conclude that other roles were not unintentionally granted permissions.

## 3. Confirmation testing re-checks a specific defect

A confirmation test must be directly tied to the defect ID and the condition that caused the bug to appear. It usually uses the same test case that failed before the fix, or a new test that reproduces it more clearly if the old test was unstable.

A good confirmation test specifies:

- Defect ID and pre-fix state.
- Build/commit containing the fix.
- Initial conditions and required data.
- Steps to reproduce.
- Expected behavior.
- Actual behavior after the fix.
- Evidence sufficient for confirmation.
- Variants close to the bug condition if needed.

Do not change reproduction steps just to make the test pass. If changes are needed because the defect description was wrong or the test harness changed, record the reason and link it to the original defect.

## 4. Regression testing checks impact beyond the defect

Regression testing stems from changes in code, configuration, dependencies, schema, or environment. The team identifies areas that might be affected and selects tests to check existing behaviors.

Information sources for selecting regression scope:

- Changed files/modules/components.
- Callers and dependencies of the component.
- API contracts and event schemas.
- Database schemas, migrations, and queries.
- Shared libraries or common services.
- Permissions, feature flags, and configurations.
- Defect history and error-prone areas.
- Test coverage and business criticality.
- Release risk and impact severity if a bug escapes.

Regression testing is not just "re-running old tests." When a change introduces new behavior or alters an accepted contract, the suite needs test updates to reflect the newly reviewed baseline.

## 5. Why doesn't confirmation replace regression?

A fix can make a specific case work properly while creating bugs elsewhere.

For example, a developer fixes authorization by adding the SUPPORT role to the allowlist. The confirmation test for SUPPORT may PASS. However, if the new condition applies to every endpoint or bypasses tenant boundaries, other roles or resources might be granted incorrect permissions.

A confirmation test proves the defect case has been handled according to the expected result. A regression test checks that related behaviors still adhere to the contract. Both are needed when the risk of the change extends beyond the exact defect condition.

## 6. Why doesn't regression replace confirmation?

A regression suite can run general flows while missing the exact condition that caused the defect.

For example, a regression test only checks that ADMIN updates a profile successfully. It PASSes after the fix, yet the SUPPORT defect remains. A green suite does not prove a specific defect is fixed if the relevant case was not run.

Therefore, when a defect has reproduction steps or a test case, that exact condition must be re-verified. If it could not be reproduced before the fix, clearly record the limitations of the confirmation evidence and use an appropriate independent oracle.

## 7. Relationship between retesting, confirmation, and regression

In many workflows, "retesting" is used synonymously with confirmation testing: re-running a failed test after a fix. Some organizations use "confirmation" for defect verification and "retest" more broadly for re-executing cases. Internal terminology may differ, so the test plan or defect workflow needs consistent definitions.

Regardless of naming, keep two distinct goals:

- Confirm that the specific defect is no longer reproducible.
- Confirm that the change does not break existing behavior.

Do not let a "retest passed" label obscure the fact that regression has not run or is still blocked.

## 8. Workflow after a developer hands over a fix

A typical operational flow:

~~~text
Defect reported
      |
      v
Reproduce and capture baseline failure
      |
      v
Developer implements fix
      |
      v
Build and deploy fixed artifact
      |
      v
Preflight environment and test data
      |
      v
Confirmation testing
      |
      +---- FAIL ----> Reopen defect / investigate
      |
      v
Regression scope selection
      |
      v
Execute selected regression suites
      |
      +---- FAIL ----> New or related defect
      |
      v
Review evidence and residual risk
      |
      v
Sign-off / release decision
~~~

In practice, some regression tests can run in parallel with confirmation if the build and data are isolated, but the step of verifying the right build and conditions must not be skipped. For high-risk changes, it is usually best to confirm the defect first to avoid wasting time running a broad suite on a fix already known to be inadequate.

## 9. Confirming the baseline before fixing

When possible, retain evidence of the failing run before the fix:

- Defect ID.
- Test case ID.
- Old commit/build.
- Environment and runtime.
- Test data version/seed.
- Reproduction steps.
- Expected and actual results.
- Stacktrace, request/trace ID, and related logs.
- Conditions under which the error appeared.

This baseline helps verify that the test reproduces the right defect. Without a baseline, the test might be checking a different behavior, or the original error might have disappeared due to an environment change.

Do not reproduce a dangerous failure in the production environment just to get a baseline. Use an authorized environment and data appropriate for the scope.

## 10. Verifying the right build containing the fix

Both confirmation and regression must run on the artifact that received the fix. Record clearly:

- Commit SHA.
- Build ID and artifact checksum.
- Branch/tag.
- Dependency lock/version.
- Configuration/feature flag.
- Deployment ID.
- Runtime/toolchain.
- Database schema/migration version.

Do not rely solely on a version string that could be reused. If a test report belongs to an old build or test results come from an invalid cache, the results do not prove the current fix.

If the artifact is deployed across multiple nodes, verify that traffic actually reaches the right version on the nodes being tested. With rolling deployments, test mixed-version behavior if it falls within scope.

## 11. Preparing environment and data for confirmation tests

Execution conditions need to match reproduction:

- Environment and service dependencies.
- User role, permissions, and tenant.
- Initial data.
- Feature flags.
- Locale/timezone if affected.
- Cache state if relevant.
- Queue/message state.
- Account status or transaction state.
- External dependency/mock behavior.

Use synthetic or masked data. Create a dedicated namespace to prevent other tests from mutating state. If the defect depends on boundary data, explicitly record the boundary values and preserve those conditions.

Do not change multiple variables simultaneously compared to the reproduction baseline. If a condition must be changed, document the reason and assess whether the test still properly confirms the defect.

## 12. Designing confirmation tests from defect reports

Translate a defect report into an executable test:

| Component | Details to specify |
|---|---|
| Defect | ID and bug description |
| Preconditions | State, role, data, and configuration |
| Trigger | Action or request causing the error |
| Expected | Behavior per requirement |
| Previous actual | Incorrect result before the fix |
| Post-fix actual | Observed result after the fix |
| Evidence | Report, log, trace, state reference |
| Variants | Directly related boundary/negative cases |

Tests should assert at the right business point. If the defect is that data is not persisted, merely asserting HTTP 200 is not enough; read back the state or verify events/side effects per the contract.

## 13. Confirmation tests for UI defects

For UI defects, specify:

- Page/component and route.
- Browser/device/version.
- User role and session state.
- Viewport and responsive breakpoint.
- Displayed data.
- Reproduction actions.
- Expected visual/interaction behavior.
- Accessibility/keyboard behavior if relevant.

If fixing CSS, a confirmation test can check the specific layout; regression can check breakpoints and shared components. If fixing validation, the confirmation test checks the previously failing input; regression checks valid, invalid, and other boundary inputs.

Screenshots need to be linked to the build and viewport. Do not use before/after screenshots from different viewports to conclude a fix succeeded.

## 14. Confirmation tests for API and integration

For API defects, record:

- Method and route template.
- Required sanitized headers.
- Payload fixture.
- Authentication role.
- Status code and response schema.
- Error code/message per contract.
- Database/event side effects.
- Request ID and trace ID.
- Retry/idempotency if applicable.

If the defect is in a downstream integration, confirmation needs to verify response mapping and side effects in the related service. Regression may include timeouts, retries, error mapping, duplicate messages, circuit breakers, and contract compatibility depending on impact analysis.

Do not put tokens or personal data into test reports.

## 15. Selecting regression scope via impact analysis

Start from the change and expand along dependencies:

1. Identify changed files/classes/services/schemas/configs.
2. Identify callers, consumers, and downstream dependencies.
3. Find impacted APIs, events, tables, or shared contracts.
4. Identify relevant roles, tenants, and feature flags.
5. Review defect history and test coverage.
6. Assess severity if behavior breaks.
7. Select representative suites/cases for each risk.
8. Record what was not run and why.

A change in a shared authorization library can affect many endpoints; a copy text change may have a smaller scope but still require localization/accessibility checks if relevant.

## 16. Regression test selection techniques

Multiple selection approaches can be combined:

- **Change-based selection:** select tests directly related to changed files/modules.
- **Dependency-based selection:** select callers, consumers, and dependent components.
- **Requirement-based selection:** select tests covering related requirements.
- **Risk-based selection:** prioritize critical functionality, failure probability, and impact severity.
- **History-based selection:** look at tests that previously caught defects in this area.
- **Coverage-based selection:** use code/branch/requirement coverage to assist selection.
- **Full regression:** run the entire regression suite per policy or when impact cannot be reliably isolated.

No single technique guarantees sufficient selection. Coverage shows that code was executed, not that assertions can catch every bug. Change-based selection can miss indirect behavior via reflection, configuration, or data contracts.

## 17. Regression testing across layers

| Layer | Goal after change | Examples |
|---|---|---|
| Unit | Adjacent logic remains correct | Boundary, validation, calculation |
| Component/service | Contract within a service remains correct | Role, state transition, mapping |
| Integration | Dependency interactions remain correct | Database, queue, cache, HTTP client |
| API/contract | Schema and behavior compatibility | Status, payload, error mapping |
| UI/E2E | Critical user journeys still work | Login, update profile, checkout |
| System/regression | Cross-system flows | Order-to-payment-to-notification |
| Non-functional | Quality attributes do not degrade | Performance, security, accessibility |

There is no need to run the same test at every layer. Choose the appropriate layer for fast bug detection and reserve end-to-end for cross-system risks.

## 18. Regression after database or migration changes

If a fix modifies schema, queries, or transactions:

- Verify migration from supported versions.
- Check existing data and new data.
- Check nullability, indexes, constraints, and foreign keys.
- Check query plans or latency if affected.
- Check rollback/forward-fix strategy per policy.
- Check transaction isolation and concurrency.
- Check backup/restore if within impact.

Confirmation tests need to reproduce the data-related defect. Regression should include read/write paths, reporting, batch jobs, and other services sharing the schema.

Do not run migrations only on an empty database if production has legacy data or high volume.

## 19. Regression after authorization or security changes

Permission changes often have a wide blast radius. Besides confirmation for the buggy role, regression needs to check:

- Authorized roles still have required permissions.
- Unauthorized roles are still denied.
- Tenant boundaries are preserved.
- Object-level authorization is not bypassed.
- API and UI enforce policy consistently.
- Session/token refresh does not grant improper permissions.
- Audit logs are still recorded.
- Error responses do not leak data.

Test both positive and negative permission cases. A test proving only that an authorized user can act might miss that other users are also unintentionally allowed.

## 20. Regression after shared library or dependency changes

When changing a shared library, framework, or dependency version, identify consumers:

- Modules using changed APIs.
- Serialization/deserialization.
- Logging/metrics/tracing integration.
- Authentication/authorization adapters.
- Database drivers/ORM.
- HTTP clients and retry behavior.
- Build/runtime compatibility.

Check compile-time and runtime compatibility. A successful build does not prove compatible behavior. If a dependency changes serialization or default timeouts, regression must verify contracts and runtime behavior across critical consumers.

## 21. Confirmation and regression for performance defects

Confirmation tests for performance defects must reproduce the workload that exposed the bug: the same load model, dataset, topology, and appropriate measurement window. Compare against the approved baseline and thresholds.

Regression may expand to:

- Endpoints sharing the database/queries.
- Throughput and latency of related flows.
- CPU, memory, connection pools, and queue lag.
- Cache hit/miss if caching changed.
- Background jobs or batches.
- Autoscaling and saturation.
- Error rates under load.

Do not conclude a performance fix from a single short measurement. Record warm-up, steady-state, percentiles, iteration counts, and variance across runs.

## 22. Confirmation and regression for asynchronous defects

For event/queue defects:

Confirmation must verify that the failing event or message is processed properly, and that the expected final state and side effects appear.

Regression may check:

- Duplicate delivery.
- Retry and backoff.
- Dead-letter queues.
- Ordering/key partitioning.
- Idempotency.
- Consumer restarts.
- Poison messages.
- Timeouts and late completions.
- Transaction/outbox consistency.

Wait using conditions or polling with deadlines instead of fixed sleeps. Save message IDs, correlation IDs, and attempt counts. Do not mark confirmation PASS just because the API returned 202 if the consumer has not finished and the defect relates to processing outcomes.

## 23. Should confirmation tests keep the original test case?

If the original test case clearly reproduces the defect and has good assertions, re-run that exact test to preserve continuity and history.

If the old test:

- Is unstable.
- Has assertions that do not check the right behavior.
- Has fixtures that do not recreate the bug condition.
- Only checks symptoms at too high a layer.
- Cannot run in the current environment.

then it can be improved or a new test created, but link the new test to the defect and document the reason for change. Maintain independent reproduction steps to confirm the new test truly covers the same defect.

When possible, retain an automated regression test to prevent the defect from reappearing in future changes.

## 24. Confirmation test cases can become regression tests

Once a defect is confirmed and the test is stable, that test case should usually be added to the regression suite if the behavior has long-term protection value.

Before adding, verify:

- Is the test deterministic and isolated?
- Can data be prepared reliably?
- Does runtime cost fit the suite?
- Which layer does the test belong to?
- Is there duplicate coverage?
- Who is the owner and maintenance responsibility?
- Is the requirement/defect link recorded?
- When behavior legitimately changes, who updates the oracle?

Do not put every exploratory check or temporary test into the automated suite. Keep only tests with clear goals, reliable oracles, and appropriate maintenance cost.

## 25. Execution order and result classification

One way to organize:

1. Preflight build, environment, data, and dependencies.
2. Run the confirmation test for the defect.
3. If it fails, stop and return the defect to investigation status per workflow.
4. If it passes, run the selected regression scope.
5. Analyze independent failures and cascading failures.
6. Aggregate coverage, evidence, and residual risk.
7. Sign off or block release per policy.

Regression may run earlier or in parallel in some pipelines, but confirmation results must be reported separately. If a fix has not passed confirmation, do not present a green regression run as proof that the defect is fixed.

## 26. Confirmation testing outcomes

Commonly used statuses:

| Outcome | Meaning |
|---|---|
| PASS / FIX CONFIRMED | Defect condition was tested and is no longer reproducible; expected behavior achieved |
| FAIL / STILL REPRODUCIBLE | Defect still reproduces or expected behavior not achieved |
| BLOCKED | Cannot test due to build, environment, data, or dependency |
| INCONCLUSIVE | Insufficient evidence or test cannot prove the outcome |
| NOT RUN | Not yet executed |

If a test fails because the environment is unavailable, do not record "defect still exists." If a test PASSes with data differing from the reproduction condition, explicitly note the limitation and do not confirm the full defect if core conditions are missing.

## 27. Regression testing outcomes

A regression report needs to show:

- Selected suites and test cases.
- Selection rationale and impact areas.
- Tests executed, skipped, blocked, or reused.
- Pass/fail per case.
- New or resurfaced defects.
- Build/environment/data versions.
- Coverage and unexecuted parts.
- Residual risk.
- Reviewer/sign-off.

A regression PASS means the executed tests met their oracles within the reported scope. It does not prove the entire system is defect-free. State the scope clearly to avoid over-interpretation.

## 28. Handling when confirmation passes but regression fails

This is a possible outcome and requires separate analysis:

- The original defect has been fixed.
- The change caused a side effect in other functionality.
- The regression test has an unstable fixture or environment.
- The regression test exposed an unrelated pre-existing defect.
- The regression test has expectations no longer matching the new contract.

Do not automatically reopen the original defect if the new failure does not share the same root cause. Create or link an appropriate defect, assess release impact, and keep confirmation results independent.

## 29. Handling when confirmation fails but regression passes

The regression suite may not cover the defect condition, or the relevant test case was skipped. When confirmation fails:

- Keep the defect in unconfirmed-fix status.
- Check whether the right build was deployed.
- Verify reproduction data and steps.
- Check the test oracle and environment.
- Inspect logs/traces and actual state.
- Record evidence of the post-fix failure.

A regression pass does not replace confirmation. Do not close a defect just because the rest of the suite is green.

## 30. Flaky tests in confirmation and regression

A flaky confirmation test leaves defect status unclear. A flaky regression test reduces gate reliability.

When encountering flakiness:

- Save all attempts, not just the final attempt.
- Record seed, order, parallelism, and environment.
- Check shared state and background work.
- Check external dependencies and timeouts.
- Reproduce in a controlled manner.
- Distinguish harness issues from product race conditions.
- Assign an owner and quarantine deadline if policy permits.

Do not mark FIX CONFIRMED just because a subsequent retry PASSed if the first attempt failed and the cause remains unexplained. For quarantined tests, reports must clearly show the lost coverage.

## 31. Defect workflow and traceability

A defect may have statuses such as:

~~~text
NEW
 |
 v
TRIAGED
 |
 v
IN_PROGRESS
 |
 v
FIX_READY
 |
 v
CONFIRMATION_TESTING
 |              |
 | PASS         | FAIL
 v              v
REGRESSION   REOPENED
TESTING
 |
 v
VERIFIED / READY_FOR_RELEASE
~~~

Status names depend on the defect tool/process. What matters is storing the links:

- Defect ID.
- Original failing run.
- Fix commit/build.
- Confirmation run and result.
- Regression run and scope.
- New defect if any.
- Evidence/report.
- Owner and approval.

Do not move a defect to verified based solely on a developer's announcement that it is fixed. Evidence from tests matching the acceptance criteria is required.

## 32. Example report distinguishing the two activities

~~~yaml
verification:
  defect_id: DEF-2381
  fix_build: build-4.8.2
  commit: 4a81d9c

  confirmation:
    test_case_id: CASE-AUTH-017
    result: PASS
    expected: SUPPORT can update permitted profile fields
    actual: SUPPORT can update permitted profile fields
    evidence: confirmation-report-42

  regression:
    suite_id: SUITE-AUTH-REGRESSION
    selected_cases:
      - CASE-AUTH-003
      - CASE-AUTH-008
      - CASE-AUTH-021
      - CASE-TENANT-004
    result: PASS
    skipped_cases:
      - CASE-AUTH-099
    skip_reason: Not applicable to changed policy path

  residual_risk:
    statement: Full cross-region compatibility suite not run
    owner: release-test-lead
~~~

This example shows confirmation and regression have separate results, scopes, and evidence. Values are illustrative only; actual data must come from run reports. If a suite has skipped cases, document the reason and corresponding risk.

## 33. Defect closure criteria and release gates

Before closing a defect or allowing a release, verify:

- Confirmation test PASSed on the right build.
- Regression scope was selected based on impact/risk.
- Regression failures have been triaged and handled.
- New defects have owners and severities.
- Skipped/blocked tests have reasons and approvals.
- Evidence is saved and linked.
- Build/environment/data versions are clear.
- Residual risk is accepted by an authorized person.
- Required full regression or non-functional suites are complete per release policy.

Do not assume every defect requires full regression. However, defects with a large blast radius, changes to shared components, security boundaries, schemas, or critical workflows may require a broader scope.

## 34. Maintaining confirmation and regression in CI/CD

A pipeline can be layered:

- **Per-commit:** fast unit/component tests and relevant confirmation tests when fixing defects.
- **Pull request:** change-based regression and contract tests.
- **Nightly:** broad regression suites, integration, and data validation.
- **Pre-release:** critical user journeys, compatibility, security, and non-functional suites based on risk.
- **Scheduled:** soak, recovery, performance trends, and time-consuming suites.

Test selection should have traceability and be reviewed. Pipelines need to report confirmation results and regression results separately. Caches or skipped tasks must be visible; do not count reused test results as newly executed tests.

Keep test cases stable, data isolated, environments versioned, and reports linked to builds. Track regression duration, failure rate, flaky rate, coverage by requirement, and reopened defect count.

## 35. Checklist after receiving a fix

~~~markdown
# Confirmation and regression checklist

## Before execution
- [ ] Defect ID and reproduction steps confirmed
- [ ] Build/commit containing the fix verified
- [ ] Environment, data, role, and configuration appropriate
- [ ] Expected behavior sourced from requirement/contract
- [ ] Regression impact area and selection rationale recorded

## Confirmation testing
- [ ] Re-run the condition that caused the defect
- [ ] Verify expected and actual at the right business point
- [ ] Check directly related variants if needed
- [ ] Save evidence and request/trace references
- [ ] Record PASS, FAIL, BLOCKED, or INCONCLUSIVE accurately

## Regression testing
- [ ] Select tests by change/dependency/risk/coverage
- [ ] Check callers, consumers, and shared components
- [ ] Check related positive and negative behaviors
- [ ] Record executed, skipped, blocked, and reused tests
- [ ] Triage new failures or resurfaced defects

## Closure and release
- [ ] Confirmation result reported separately
- [ ] Regression scope and residual risk reported
- [ ] New defects have owners and severities
- [ ] Evidence linked to build and run
- [ ] Required sign-off completed
- [ ] Appropriate new tests added to the regression suite
~~~

Checklists should be adapted to the team's defect workflow, product type, and release policy.

## 36. Concluding principles

Confirmation testing verifies that a fix resolved a specific defect under the described conditions and expected behavior. Regression testing checks other behaviors that might be affected by the change. One activity focuses on the known bug; the other focuses on side effects and the risk of the change.

After receiving a fix, verify the right build, recreate the defect condition, run confirmation, and then execute the regression scope based on impact analysis. Results must remain separate: confirmation PASS does not mean regression PASS; regression PASS does not prove the defect is fixed if confirmation has not run or failed.

The traceability chain should be maintained from **original failure → defect/reproduction → fix commit/build → confirmation result → impact analysis → regression selection/result → evidence → residual risk/sign-off**. By keeping the two goals and two outcomes separate, the team can verify fixes accurately, detect side effects, and make evidence-based release decisions.