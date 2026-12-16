# Handling reopened defects when a fix only partially resolves the issue

A defect may be marked fixed after a developer modifies code, yet subsequent verification shows the behavior is only correct under certain conditions. For example, a search bug disappears for admin accounts but persists for standard users; the screen no longer throws an error, yet the API still returns bad data; the main operation succeeds, yet retries or concurrent requests still produce duplicate results. If the team checks a single happy path and closes the defect, the remaining bug slips into release and is discovered much later.

**Handling reopened defects when a fix only partially resolves the issue** is the process of evaluating post-fix evidence, determining which behavior was restored and which still violates requirements, and choosing the appropriate defect status. When the original bug persists within the reported scope, the defect must be reopened with fresh evidence describing what remains unfixed. If the fix resolved the original defect properly yet introduced another bug, file a new defect and link its relationship to the fix.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, reopening decisions connect fix verification with regression testing and defect management. It prevents teams from mistaking a single passing test for satisfying all acceptance criteria, while preserving history from initial symptom, root cause, fix commit, retest rounds, and final evidence.

## 1. When should a defect be reopened?

A defect usually transitions to resolved/fixed when the development team believes changes address the issue. A tester or verifier then re-runs reproduction steps and checks related criteria. If outcomes still fall short of agreed expectations, the defect may need to be reopened.

Common scenarios:

- The fix handles one conditional branch while another branch still fails.
- The fix works for one role or tenant but fails for another role/tenant within defect scope.
- The UI displays properly while the API or persisted data remains wrong.
- The bug is gone for normal data but persists at boundaries or empty data.
- The fix handles the first operation but fails on retries, double submits, or concurrent requests.
- One client/platform was fixed while another supported platform still fails.
- The error message changed while wrong side effects still occur.
- The fix merely hides the symptom without restoring the invariant or business rule.
- The defect recurs on the exact build claimed to contain the fix.

Reopening is not a personal judgment on work quality. It is a verification outcome indicating the defect cannot yet transition to closed under agreed criteria.

## 2. Distinguishing resolved, verified, and closed

Status names depend on the defect tracker and organizational workflow. Align on meanings rather than relying solely on labels:

| Status | Common meaning | Required evidence |
|---|---|---|
| Open/New | Defect logged, not yet addressed | Description, expected/actual, reproduction steps |
| In progress | Under investigation or repair | Owner, analysis, and work status |
| Fixed/Resolved | Developer submitted a fix or believes it is resolved | Commit/build or release containing the change |
| Ready for retest | Fix is available in the test environment | Build, environment, and fix scope |
| Reopened | Verification shows the original defect remains or criteria unmet | Retest result and fresh evidence |
| Verified | Verifier tested and confirmed criteria are satisfied | Test results, build, and evidence |
| Closed | Defect lifecycle complete per policy | Valid resolution and verification record |
| Blocked/On hold | Cannot conclude due to missing build, dependency, or environment | Block reason and resumption criteria |

Some trackers use Resolved awaiting QA verification; others use Fixed, Ready for QA, or Done. Map status labels to the project's operational semantics.

Do not treat a developer's Fixed status as proof that tests passed. Likewise, one passing test case does not automatically mean a defect is closed if acceptance criteria, platforms, or regressions still need verification.

## 3. Reopen the same defect or create a new defect?

This is a key decision for preserving history and avoiding duplicates:

| Scenario | Typically appropriate handling | Reason |
|---|---|---|
| Same symptom and same requirement still fail after fix | Reopen the original defect | Original issue is not resolved |
| Fix resolves only part of the originally described scope | Reopen the original defect, update remaining parts | Original acceptance criteria not fully met |
| One path fixed while another path in same scope still fails | Reopen if same defect/rule and root cause; consider linked defect if independent | Keeps scope and root cause clear |
| Original defect is gone, yet fix broke another feature | Create a new defect and link as regression/caused by | New bug has distinct symptoms, tests, and impact |
| Requirements changed after the defect was closed | Create a change request or new defect per policy | New expectation differs from old contract |
| Build containing fix is absent from retest environment | Keep resolved/ready or blocked per workflow | Lacks conditions to verify fix |
| Test fails due to environment or test harness | Do not reopen immediately; verify test/infra cause | No proof product defect still exists |
| Same bug resurfaces in another release after once verified | Reopen or create new regression defect per workflow and history | Needs links to prior fix and current release |

Core rule: if the original behavior still violates the same requirement within the reported scope, continue on the same defect to preserve history. If the expectation or scope is an independent issue, create a new defect and link it to the prior defect/fix.

Never create a new defect merely to avoid a reopen or artificially improve metrics. Nor should you cram unrelated bugs into one defect simply because they appeared after the same release.

## 4. Verify the fix is actually present in the retest environment

Before concluding a fix only partially worked, confirm the right code and configuration were deployed. A retest on an old build does not prove a fix failed.

Check:

- Build number/version and commit SHA.
- Release or deployment ID.
- Branch/tag and pipeline run producing the artifact.
- Service/container image digest if using images.
- Whether feature flags or configurations enable the fixed code path.
- Whether database migrations or schema versions were applied.
- Whether client, backend, and worker run compatible versions.
- Whether caches, CDNs, or replicas serve an old version.
- Whether the test environment uses the right tenant, account, and dataset.

Record these details in the retest record. If the build cannot be verified, mark blocked or inconclusive per policy; do not conclude a fix is wrong based on an un-updated environment.

Example: the API service deployed the new version while the worker consumer still runs an old image. End-to-end tests may continue observing old behavior even though the fix commit is sound. Verify every component participating in the flow before reopening.

## 5. Re-read the original defect before retesting

The original defect is the verification contract for the retest. Before running, re-read:

1. Title and symptom.
2. Related requirements, acceptance criteria, or business rules.
3. Preconditions, actor/role, and test data.
4. Steps to reproduce.
5. Original expected result and actual result.
6. Platform, API, browser, tenant, or data scope.
7. Recorded severity, impact, and limitations.
8. Developer's root cause/implementation notes if present.
9. Fix version, commit, and deployment.
10. Approved comments or scope-change decisions.

Do not substitute a terse retest note like "check again" for the original defect. If a ticket was updated across multiple rounds, distinguish original content from subsequent additions so you do not inadvertently shrink verification scope.

## 6. Mapping the fix scope

A fix can affect multiple conditions. Translate the fix description into testable checks:

| Verification dimension | Question |
|---|---|
| Main flow | Does the original action work now? |
| Input conditions | Are valid, missing, empty, and boundary data handled? |
| Actor/permission | Do in-scope roles and tenants share the right behavior? |
| Platform/client | Which browsers, OSes, devices, or API versions are affected? |
| State | Are before/after states accurate? |
| Side effects | Are events, emails, audits, or records generated properly? |
| Timing | Are async, retries, timeouts, and concurrency handled? |
| Error paths | Are dependency errors or invalid inputs handled properly? |
| Compatibility | Are legacy behaviors or compatible clients affected? |

You do not need to test every combination if irrelevant. Select dimensions based on the original defect, root cause, modified code areas, and regression risk; state clearly what was verified and what lies outside scope.

## 7. Retest following exact initial reproduction steps

Start by reproducing the defect under identical conditions before expanding to variants:

1. Prepare the verified build.
2. Restore preconditions and test data.
3. Use the exact actor, role, tenant, and feature flags.
4. Execute the exact steps from the original defect.
5. Observe actual behavior at the right boundary.
6. Compare against agreed expectations.
7. Save new evidence bound to run/test/attempt.

If the original bug no longer reproduces, do not close right away. Check remaining acceptance criteria and scoped conditions. If the defect had a simple reproduction step and narrow scope, re-verify via an independent run proportional to risk.

Do not change multiple variables simultaneously—such as build, data, browser, and role—during a retest. If a condition must change to reproduce, record the difference.

## 8. Checking partial compliance when a fix is incomplete

Suppose the original defect stated users could not find orders by code. The developer updated the filter to handle uppercase codes. Retesting shows:

- Uppercase codes are found.
- Lowercase codes still fail even though the contract requires case-insensitive matching.
- Search results still leak orders from another tenant in one scenario.

Do not write simply "fixed partially." List each criterion and outcome:

| Original criterion | Retest outcome | Status |
|---|---|---|
| Find exact order by order reference | Passes for uppercase codes | Pass |
| Case-insensitive matching | Fails for lowercase codes | Fail |
| Return only current tenant's data | Not yet verified | Not tested |

If all three criteria belong to the original defect, the defect is not ready to close. Reopen and document both the failing part and untested part. This lets the developer fix the right scope rather than guessing.

## 9. Distinguishing remaining bugs from fix-induced regressions

After a fix, two kinds of problems can emerge:

- **Original defect remains:** original behavior is still wrong under in-scope conditions.
- **Regression introduced by fix:** other previously working behavior now fails due to the new change.

Example: fixing order access permissions enforces tenant isolation properly, yet prevents users within the same tenant from viewing their own orders. The original data leak defect may be resolved; the new access bug is a regression with its own impact.

Do the following:

1. Retest the original defect and clearly record the result.
2. Run regression tests on related flows.
3. If a new symptom is found, check against the baseline whether it existed before the fix.
4. File a separate defect for the regression if scope/expectations differ.
5. Link the new defect to the fixed defect via `caused by`, `introduced by`, or `relates to` per tracker conventions.
6. Keep both statuses independent.

Do not keep the original defect open solely to track every new regression if the original criteria are met. Doing so corrupts accuracy for tracking the original defect and complicates ownership.

## 10. Distinguishing partial fixes from new requirements

Sometimes users or product owners add expectations after seeing a fix. Determine whether it is a missing piece of the original requirement or a new change.

| Question | If yes | Handling |
|---|---|---|
| Was this behavior part of original expectations? | Yes | Reopen if retest proves unmet |
| Is this behavior a boundary case implied by the approved rule? | Yes | Reopen or add retest evidence |
| Did the new behavior originate from a post-fix change request? | Yes | File a change request/new defect |
| Was the original requirement ambiguous on this behavior? | Yes | Clarify with owner before deciding defect status |
| Is the new behavior a regression from the fix? | Yes | File a regression defect and link |

Example: the original requirement only specified searching by exact order reference. After the fix, stakeholders want search by buyer name. That is a new feature, not proof the old fix was incomplete.

Do not reopen a defect simply because new expectations emerged after acceptance criteria were locked. Log a separate change so scope, priority, and release plans can be evaluated.

## 11. When bugs do not reproduce consistently

A bug may appear once and fail to reproduce on the next run. That does not automatically prove the fix succeeded. Classify:

- **Reproducible:** repeats consistently under the same conditions.
- **Intermittent:** appears only in some runs or conditions.
- **Not reproduced:** not observed again within the performed checks.
- **Environment blocked:** unable to test due to environment/dependencies.
- **Test issue:** unreliable test or oracle.

For intermittent bugs:

1. Keep the initial failing run/attempt.
2. Record execution count, fail/pass counts, and per-run configurations.
3. Record seed, timestamp, request/message IDs, and concurrency level if applicable.
4. Check whether test data or resources were shared.
5. Collect logs/traces around failure timestamps.
6. Never erase history just because a later run passed.
7. Evaluate per project policy whether to reopen, hold pending, or open an investigation.

Example: 1 failure in 20 runs does not prove the defect is gone. It may indicate a race condition or low-probability bug. Reports must record observed rates, conditions, and sample limits; never invent an arbitrary statistical pass/fail threshold without agreement.

## 12. Do not use retries to hide reopened bugs

Retries help separate transient failures from recurring ones, but a final passing attempt must never erase earlier failures.

When retesting with retries:

- Keep each attempt and its evidence separate.
- Record the initial failing attempt and subsequent pass/fail attempts.
- Record worker, environment, seed, and data namespace.
- Record cleanup/resets between attempts.
- Determine final outcome per agreed policy.
- If an attempt fails with the exact original symptom, do not mark the defect verified just because another attempt passed.

An intermittent defect can still be a real defect. Analyze the instability and pinpoint triggering conditions rather than merely raising retry counts.

## 13. Confirming expected results remain valid

Before reopening, verify the expected result is still approved behavior:

- Requirement/acceptance criteria ID and revision.
- Business rule or API contract version.
- Effective date of the change.
- Product/business owner decision.
- Applicable release/feature flags.

If expectations legitimately changed, do not use an outdated test to conclude the fix fell short. Update tests under change control and record which revision the original defect was judged against.

Never alter expected results to match actual results just because the fix failed to achieve them. Changing expectations requires an authoritative source, owner, and decision history.

## 14. Gathering evidence when reopening

A reopen record needs enough evidence for the developer to see where the fix fell short:

- Defect ID and prior status.
- Build, commit, deployment ID, and retest environment.
- Related requirement/AC.
- Steps to reproduce and preconditions.
- Expected and actual results.
- Which criteria passed, failed, or remain untested.
- Exception/stack trace if any.
- Screenshots, videos, browser traces, API responses, or database/event evidence.
- Run ID, test ID, attempt ID, and timestamp.
- Correlation/request/message IDs if the bug spans services.
- Cleanup state and test data state.

Do not leave just a comment saying "still failing." Describe the exact steps and new actual result. If artifacts contain sensitive data, redact shared copies and keep raw evidence in appropriately restricted storage.

## 15. Structure of a useful reopen comment

Example:

~~~text
RETEST RESULT: FAIL — reopening BUG-214

Fix candidate:
- Build: 4.8.2-rc.3
- Commit: a1b2c3d4
- Environment: staging

Original acceptance criteria:
- AC-ORD-017-01: case-sensitive behavior follows the approved search rule
- AC-ORD-017-02: results remain scoped to the current tenant

Retest:
- AC-ORD-017-01: PASS for uppercase reference
- AC-ORD-017-01: FAIL for lowercase reference
- AC-ORD-017-02: NOT TESTED

Reproduction:
1. Sign in as a standard user in tenant A.
2. Search using the lowercase reference for an existing order.
3. Observe an empty result although the matching order exists.

Expected:
- The approved rule requires case-insensitive matching.

Actual:
- No result is returned for the lowercase reference.

Evidence:
- Run: run-8421
- Attempt: 1
- API response: artifact-search-02
- Trace: trace-search-441

Remaining work:
- Complete case-insensitive matching.
- Verify tenant isolation before resolving the defect.
~~~

Example content should be replaced with actual project IDs, versions, and links. A good reopen comment separates passed, failed, and untested parts; it does not assert untested criteria are broken.

## 16. Retesting across multiple layers

A fix might resolve only one layer of a flow:

| Layer | What to confirm |
|---|---|
| UI | Interactions, messages, focus, and display state |
| Client logic | Validation, state management, and request construction |
| API/gateway | Contracts, statuses, authorization, and mapping |
| Domain service | Business rules, invariants, and state transitions |
| Database | Persistence, constraints, transactions, and migrations |
| Event/queue | Schemas, delivery, ordering, idempotency, and consumers |
| External dependency | Requests, responses, timeouts, and fallbacks |
| Observability | Logs, metrics, traces, and audit events |

For instance, fixing a validation message in the UI does not prove the backend rejects invalid data. If requirements mandate both, verify each boundary. Similarly, an API returning the right response does not prove downstream events processed accurately.

Do not expand retesting infinitely. Choose layers to check based on the defect, root cause, changed components, and risk assessment; document verification scope clearly.

## 17. Checking variants at risk of being missed

Partial fixes often happen because original tests checked only one variant. After reproducing the base case, check related dimensions:

- Input: valid, invalid, empty, null, boundary, and Unicode/encoding.
- Identity: admin, standard user, service account, other tenant.
- State: new, existing, expired, deleted, concurrent updates.
- Operation: create, update, retry, cancel, duplicate submit.
- Timing: immediate, delayed, timeout, out-of-order events.
- Platform: browser, OS, mobile/desktop, API version.
- Configuration: feature flags, locale, timezone, permissions.
- Dependency: healthy, unavailable, slow, malformed response.

Include only variants belonging to the requirement or technically linked to the root cause. If a newly discovered case falls outside original scope, record the rationale and decide whether to expand or file a separate defect.

## 18. Regression testing after a fix

Retesting confirms the original defect is resolved; regression testing checks that the change did not break related behaviors. The two activities have distinct goals.

A reasonable regression scope typically includes:

1. The original defect reproduction test case.
2. Tests for acceptance criteria under the same requirement.
3. Tests for modified modules or components.
4. Tests for consumers/callers of affected APIs or contracts.
5. Tests for related boundaries and negative paths.
6. Tests for side effects or state transitions.
7. Smoke tests for critical end-to-end flows.

Do not mark a defect verified just because the overall regression suite passed if the original reproduction test was not run or lacks evidence. Conversely, do not hold a defect open solely because an unrelated regression failed; file or link a separate defect according to scope.

## 19. Checking whether the fix changed legacy behavior

A fix can resolve one condition while altering behavior elsewhere:

- Adding validation rejects previously valid data.
- Changing a query drops results when optional filters are set.
- Changing transactions introduces deadlocks or altered rollbacks.
- Changing retries sends duplicate requests.
- Changing cache keys serves stale data to users.
- Changing authorization blocks legitimate roles.
- Changing UI focus prevents keyboard users from proceeding.

Read diffs or implementation notes to identify impact areas, then select appropriate regression tests. Testers do not need to duplicate code review, but they must know which components and contracts face risk.

## 20. Checking data and state after retesting

A partial fix may look successful in the UI while underlying data is wrong. For tests with side effects, verify:

- Records are created/updated accurately.
- No duplicate records exist.
- Transactions commit/roll back as required.
- Event/audit logs match expected counts and contents.
- No data leaks across tenants.
- Caches or read models update per consistency guarantees.
- Cleanup does not erase data needed as evidence.

Do not use internal database tables as an oracle if requirements define behavior solely through public contracts and reading the DB might observe intermediate states. Pick observation points matching the contract and consistency model.

## 21. Handling fixes tied to feature flags or rollouts

A fix may be merged yet disabled in the retest environment, or a feature flag may target only a user cohort:

- Record flag name, value, and targeting rules.
- Verify which cohort the user/tenant belongs to.
- Record configuration service version if applicable.
- Check cache/config propagation.
- Retest both flag-on and flag-off states if compatibility is required.
- Distinguish un-deployed code fixes from deployed code with disabled flags.

If a test runs in a cohort not receiving the fix, the outcome does not prove the fix failed. Mark blocked due to configuration and coordinate proper setup. If the flag is on yet some requests still hit the old path, collect traces to inspect routing/caching.

## 22. When a fix depends on migrations or multiple services

A fix may require migrations, schema registry updates, worker rollouts, or API contract changes. Retesting must verify all dependencies:

- Migrations ran at the right version.
- Schemas are compatible between producers and consumers.
- All required replicas/workers were updated.
- Old message backlogs are handled per policy.
- Caches/indexes were rebuilt if needed.
- API gateways and downstream services share the contract.
- Rollouts left no stale instances in the pool if uniformity is required.

If only one component was updated, persistent symptoms may indicate incomplete deployment. Document deployment state instead of immediately blaming the code fix. If rollout is complete and symptoms persist, supply evidence to reopen.

## 23. Reopening across different environments

A defect may be verified on staging yet appear on production-like or another platform:

- Identify which environments belong to supported scope.
- Compare builds, configs, data, dependencies, and traffic profiles.
- Check differing feature flags, secret references, and policies.
- Record platform/browser/OS if client-dependent.
- Separate environment defects from product defects when evidence shows misconfiguration.

If requirements demand consistent behavior across all environments, a failure on a supported environment remains a defect. If the environment sits outside the support matrix, state the limitation and escalate to the owner for a decision.

Do not close a defect just because one environment passed if the original defect was reported in another environment that remains unverified.

## 24. Severity and priority when reopening

Severity reflects defect impact; priority reflects remediation order. When reopening, re-evaluate based on actual behavior and remaining scope:

- Does the remaining bug block a primary flow?
- Are there data-loss, security, or policy-violation risks?
- Is there a safe workaround?
- How many roles, tenants, platforms, or users are impacted?
- Did the partial fix make symptoms harder to notice?
- Does the bug affect an upcoming release?
- Are there new regressions or side effects?

Do not automatically retain old severity/priority if real scope shifted. Nor should you downgrade severity merely because some cases passed. Record reasons for changes and approvers per workflow.

## 25. Ownership after reopening

After reopening, clarify who owns the next step:

| Role | Responsibility |
|---|---|
| Tester/QA | Provide retest evidence, failing criteria, and untested scope |
| Developer | Analyze remaining cause, update fix scope, and produce build |
| Tech lead | Assess root cause, risk, and component impact |
| Product/business owner | Confirm expectations or decide on requirement changes |
| Release/deployment owner | Verify builds, migrations, rollouts, and environments |
| Defect triage owner | Set status, priority, duplicates, and ownership |

Do not reopen without sufficient handoff details. If blocked by missing access or environments, record the blocked owner and conditions needed to proceed.

## 26. Defect status and resolution fields

Some trackers separate the Resolution field from Status. When reopening, follow tool semantics:

- Transition status to Reopened/Open per workflow.
- Clear or update resolutions marked Fixed if policy requires.
- Preserve old resolution history in activity logs.
- Record the retest round and build containing the fix.
- Never delete old comments or evidence.
- Never overwrite the original report with retest notes.

If the tracker manages resolutions automatically, use valid transitions rather than editing fields directly. Status and resolution names vary across tools; follow organizational workflows.

## 27. Example: fix only resolves the bug in the UI

Original defect: users enter a quantity exceeding inventory, and the UI still lets them submit the order.

Approved requirements:

- Ordered quantity must not exceed available stock at confirmation time.
- The API must reject invalid operations.
- Inventory must not change when a request is rejected.

The developer added a UI check. Retesting shows:

- Entering excess quantity in the UI: the submit button is disabled.
- Calling the API directly with the same quantity: the API still creates a reservation.
- Inventory decreases after the direct request.

This is a partial fix because requirements include server-side enforcement and data invariants. Reopen the original defect, attaching request/response payloads and state snapshots. Do not close the defect based on the UI button being disabled.

## 28. Example: original fix is right but creates a regression

Original defect: Tenant A users can view Tenant B orders. The fix adds a tenant filter to the query.

Retest:

- Tenant A can no longer see Tenant B orders.
- Tenant A also cannot see its own orders because the query used the wrong tenant key.

Analysis:

- If Tenant B data is protected and original criteria passed, the original security defect may be verified.
- Inability to view Tenant A's own orders is a new symptom in the same access flow, needing verification against baseline.
- If caused by the fix, file a separate regression defect linked to the commit/fix and original ticket.
- If original tests also included viewing Tenant A's own orders and that criterion failed, consider keeping the original defect open per agreed scope.

Decisions depend on acceptance criteria and how the original defect was defined. State the rationale explicitly rather than relying solely on the ticket title.

## 29. Example: fix only handles common data

Original defect: total revenue report is wrong when refund transactions exist.

The developer updated the calculation and tested normal sales transactions. Retest:

| Dataset | Expected per rule | Actual | Result |
|---|---|---|---|
| Sales transactions only | 1,000,000 | 1,000,000 | Pass |
| With 200,000 refund | 800,000 | 1,000,000 | Fail |
| With partial refund | Per refund rule | Not run | Not tested |
| Cancelled transactions | Excluded from revenue | Not run | Not tested |

If refunds and cancellations belong to the original rule, reopen the defect and highlight missing cases. Do not treat passing common-data tests as proof the entire business rule is handled.

## 30. When testers and developers disagree on reopening

Disagreements usually stem from differing interpretations of scope or expectations:

- The developer thinks the ticket only described one narrow symptom.
- The tester thinks acceptance criteria cover multiple variants.
- The product owner altered behavior after the fix.
- The environment lacks the right fix build.
- The test does not reproduce stably.

Resolution workflow:

1. Bring out requirements/ACs and the original defect for reconciliation.
2. Compare expected vs actual with evidence.
3. Verify build/configuration.
4. Separate what belongs to original scope from what is a new change.
5. Ask the authorized owner to rule if requirements are ambiguous.
6. Record conclusions and rationale in the ticket.

Never resolve disputes by deleting tests or altering expected results to close tickets. If a test is wrong, update the test with review and documented reason; if requirements changed, log a decision/change record; if the fix is incomplete, reopen.

## 31. When to add child or linked defects

An original defect can uncover multiple related symptoms. Use child or linked defects when:

- Symptoms have different owners or components.
- Parts can be fixed/released independently.
- Severities/priorities differ.
- A new regression needs independent tracking.
- Multiple defects share a root cause yet require independent handling.

Keep the parent defect or original ticket as the traceability anchor to the original requirement. Set explicit relationships such as `blocks`, `caused by`, `duplicates`, `relates to`, or `regression of` per tracker capabilities.

Do not spawn excessive child tickets for every tiny assertion if they share one root cause and offer no independent management value. The goal is clear ownership and progress, not inflating ticket counts.

## 32. Updating the test suite after reopening

When discovering a fix missed a branch, evaluate whether the test suite needs an added regression case:

- Add tests for the missed condition.
- Name tests after behavior or ACs.
- Record requirement/AC IDs.
- Create isolated, resettable fixtures.
- Ensure independent oracles.
- Capture evidence on failure.
- Place tests in appropriate suites given runtime and cost.
- Run new tests on the fix build and in related regressions.

If an old test is overly broad, split it into smaller tests so failures pinpoint which criterion fell short. If shared helpers or fixtures caused issues, update them and check affected callers.

Do not add tests merely replicating an implementation detail. Tests must protect agreed behavior and survive valid refactors.

## 33. Preserving defect history

Defect history reveals:

- Initial symptoms and scope.
- Status transitions.
- Assignees and verifiers.
- Commits/builds/releases of each fix.
- Outcomes of each retest round.
- Reasons for reopening or closing.
- Regressions and related defects.
- Decisions changing requirements.

Never delete old retest comments or overwrite original expectations with new expectations without preserving history. If a ticket is edited for clarity, separate original content from clarifications.

Across multiple reopens, add a dedicated retest entry per round with timestamp, build, outcome, and evidence. Never overwrite previous rounds' outcomes.

## 34. Tracking reopen rates with context

Reopen rates can spotlight issues in fixing or verification workflows, yet should never be used as a standalone metric to judge individuals.

Metrics to track:

- Reopened defects by release/component.
- Reopen reasons: partial fix, wrong build, regression, requirement ambiguity, environment, or test issue.
- Average reopen rounds.
- Time from fixed to verified.
- First-retest confirmation rate.
- Rate of defects with complete requirements/ACs and evidence.
- Regressions introduced by fixes.

Analyzing by cause category helps identify appropriate improvements. Reopens due to stale environments differ from reopens due to symptom-only fixes. Never incentivize premature ticket closure to lower reopen rates.

## 35. Automating fix status checks

Pipelines or defect workflows can assist by:

- Requiring build/deployment references before transitioning to Ready for retest.
- Linking test runs and artifacts to defect IDs.
- Generating comments or evidence manifests post-retest.
- Blocking transition to Verified if mandatory tests have not run.
- Preserving attempt histories without overwriting artifacts.
- Alerting when retesting runs on a build missing the fix commit.
- Linking regression tests to requirements/ACs.

Automation only helps verify preconditions. It cannot decide root causes or requirement ambiguity when human authority is needed. Never auto-close defects just because a test job turns green when that job does not cover all acceptance criteria.

## 36. Anti-patterns to avoid

- **Closing defects after one happy path:** misses branches and boundary conditions.
- **Reopening on old builds:** false conclusions because the fix was not deployed.
- **Writing only "still broken":** lacks reproduction steps or fresh evidence.
- **Folding new bugs into the original defect:** blurs scope and ownership.
- **Filing new defects to dodge reopens:** breaks history and metrics.
- **Treating retry passes as verified fixes:** ignores intermittent failures.
- **Changing expected to match actual:** legitimizes unapproved behavior.
- **Skipping roles/tenants/platforms:** verifies only a single configuration.
- **Ignoring side effects:** UI/API looks right while data or events are wrong.
- **Not saving build/commit:** unknown which code was retested.
- **Deleting old evidence:** loses root-cause and fix history.
- **Keeping stale severity unreviewed:** priority may no longer fit.
- **Expanding scope without decisions:** turns defects into unplanned feature requests.
- **Closing defects while critical areas remain untested:** confuses `not tested` with `pass`.

## 37. Reopened defect handling checklist

**Before retesting**

- [ ] Read original defect and acceptance criteria.
- [ ] Confirm requirements/contracts remain valid.
- [ ] Verify build, commit, deployment, and feature flags.
- [ ] Confirm related environments, migrations, services, and workers are updated.
- [ ] Prepare exact preconditions, role, tenant, and test data.
- [ ] List all criteria needing verification.

**During retesting**

- [ ] Re-run exact initial reproduction steps.
- [ ] Check each criterion, not just the happy path.
- [ ] Record pass, fail, and not tested clearly.
- [ ] Check in-scope boundaries, negative paths, and side effects.
- [ ] Capture run/test/attempt IDs, timestamps, and evidence.
- [ ] Keep individual retry histories separate.

**When deciding status**

- [ ] Reopen if the original defect still violates in-scope expectations.
- [ ] File a new defect if the fix introduced an independent symptom.
- [ ] File a change request if new expectations exceed old requirements.
- [ ] Block if build or environment lacks verification conditions.
- [ ] Update severity/priority with rationale.
- [ ] Preserve comments, evidence, and resolution history.

**Before closing again**

- [ ] All in-scope acceptance criteria verified.
- [ ] Related regressions executed and results evaluated.
- [ ] Evidence tied to the right build/release.
- [ ] New tests added or updated if needed.
- [ ] Owner/approver confirmed per workflow.
- [ ] Defect and test suite maintain traceability links.

Handling reopens properly lets the team see clearly what a fix resolved and which behaviors still fall short. Verify the right build, re-read agreed expectations, retest each criterion, and preserve per-attempt evidence. Reopen the original defect when the initial issue persists; create linked defects when fixes cause independent bugs; use change requests when expectations shift. When history, ownership, and regression coverage are fully preserved, defects are closed only when solid grounds demonstrate committed behavior has genuinely been restored.