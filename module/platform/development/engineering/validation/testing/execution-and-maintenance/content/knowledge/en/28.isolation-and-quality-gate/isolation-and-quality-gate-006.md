# Preventing Green Pipelines When All Tests Are Skipped or Undiscovered

A pipeline can finish with a success status even when zero tests were actually executed. This happens when tests are skipped en masse, filters match no test names, test discovery locates no files, or the test execution step is never invoked. If a quality gate relies solely on the final exit code, the system can report green while changes remain untested.

A quality gate must verify that the expected set of tests was selected, the runner discovered them, mandatory tests actually executed, and valid reports were produced. A passing status is only meaningful when backed by evidence that tests ran and assertions succeeded. Cases where no tests need to run can be accepted under an explicit exception with justification and an approval trail; they must not be presented as a successful test execution.

Within the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, preventing false-green pipelines protects CI/CD trustworthiness, stops unverified changes from slipping through, and maintains traceability. This lesson covers distinguishing test states, designing discovery/execution contracts, validating reports, managing exceptions, and testing the quality gate itself.

## 1. Purpose of the quality gate

A quality gate is the set of conditions determining whether a change has sufficient evidence to advance through the pipeline. For test execution, the gate must verify at least four things:

1. The set of tests to run has been determined per test plan or selection policy.
2. The runner discovered the exact tests in the selected set.
3. Mandatory tests actually executed and produced outcomes.
4. Test reports are readable, reconcilable, and bound to the right run/revision.

The gate does not merely ask "did the test command return exit code 0?". It must answer "did the tests that needed to run actually execute and produce valid evidence?".

A green pipeline with zero executed tests is acceptable only if policy permits a no-tests case—such as documentation-only edits confirmed by impact analysis. In that case, the status must state "no tests required per policy," not "tests passed."

## 2. Distinguishing planned, selected, discovered, and executed

Test sets at different stages must be tracked separately:

| Concept | Meaning | Data source |
|---|---|---|
| Planned | Tests in the suite/test plan's inventory or expected scope | Test catalog, test plan |
| Selected | Tests chosen by selection policy for the current run | Impact analysis, tag/filter policy, selection manifest |
| Discovered | Tests actually found and registered by the runner before execution | Test framework discovery report |
| Started | Tests that began executing | Runner events/reports |
| Executed | Tests that started and reached a terminal testing outcome such as pass, fail, or error | Test results |
| Skipped | Tests discovered but not executed by the framework due to condition/assumption/disable | Test report |
| Not discovered | Tests expected or selected but not found by the runner | Comparison of manifest vs. discovery report |
| Not selected | Tests present in inventory but excluded by policy for this run | Selection manifest |
| Blocked | Tests selected but unable to start due to prerequisites | Execution record |
| Interrupted | Tests that started but stopped before a final outcome | Runner/CI events |

A skipped test was usually discovered and then bypassed by the framework. An undiscovered test may stem from an incorrect path, naming convention, module, profile, or filter. An unselected test can be entirely valid if selection policy intentionally excluded it from the run. These three states must be kept distinct in reports.

## 3. Ways a pipeline can produce a false green

Common causes include:

- Test filters fail to match current names or tags.
- Test source paths or test tasks are misconfigured.
- Build runs only compile/package without invoking the test task.
- Profiles or environment conditions accidentally disable all tests.
- All tests are annotated disabled, ignored, or skipped.
- Test discovery fails to scan a new module or directory.
- A shard receives zero tests yet returns success.
- Wrapper scripts swallow non-zero exit codes.
- CI steps misuse `continue-on-error` or `allow-failure`.
- Reports are never generated, yet the pipeline checks only exit code.
- A test job is conditionally skipped while the required check is still marked successful.
- Test report parsers read only partial reports or ignore empty suites.

Each case differs in root cause, yet all share the same gap: the gate fails to verify the link between expected tests and execution evidence.

## 4. Building a test inventory as a reference source

To detect missing tests, you need a source describing which tests exist and which need to run. That source can be a test catalog, test plan, suite manifest, or build-generated metadata.

The inventory should contain:

- Stable test ID.
- Owning suite/module.
- Protected capability or requirement.
- Test type and criticality.
- Tags or selection groups.
- Active/retired status.
- Required platform or configuration conditions.
- Owner responsible for maintenance.

Avoid relying on a fixed test count long-term if the suite evolves frequently. A versioned manifest of IDs detects tests vanishing from discovery even if total test count happens to stay identical.

Inventory must also separate active tests from retired tests. Retired tests require a reason and reviewed change; never silently drop them from the denominator to make a gate pass.

## 5. Recording a selection manifest for each run

Planned inventory does not mean every test must run in every pipeline. A selection policy may pick tests based on changed modules, tags, pipeline type, risk, or runtime.

Each run should save a selection manifest containing:

- Run ID and commit SHA.
- Test plan/inventory revision.
- Selection policy version.
- List of selected test IDs.
- List of unselected tests and reasons.
- Required suites or tags.
- Approved exceptions.
- Generation timestamp and source.

If policy selects 42 tests out of a 300-test inventory, the gate must verify all 42 selected tests. Do not demand all 300 tests on every pull request if policy does not require them; equally, never allow those 42 tests to turn into 0 and still report green.

## 6. Defining gate invariants

Gates need machine-verifiable conditions. Examples:

- Selection manifest exists and is valid.
- Discovery report exists and is parseable.
- Every mandatory test ID in the selection manifest was discovered.
- Every selected critical test has a terminal execution outcome.
- No critical test was skipped without an approved exception.
- No selected test is missing from the report.
- No unresolved failing test violates release policy.
- Reports bind to the exact run ID, commit SHA, and suite revision.
- Total tests in the report reconcile with selection/discovery.
- No required shard is missing.

A general expression:

~~~text
selected_required_ids ⊆ discovered_ids

critical_selected_ids ⊆ terminal_result_ids

discovery_report_valid = true
execution_report_valid = true

gate_pass =
    selection_valid
    AND discovery_valid
    AND execution_valid
    AND failure_policy_satisfied
    AND skip_policy_satisfied
    AND shard_policy_satisfied
~~~

Exact conditions vary by suite. What matters is that the gate inspects test identity and status, not merely report row counts.

## 7. Checking discovery completeness

Discovery completeness measures whether the runner found every selected test.

The most reliable check compares IDs:

~~~text
missing_ids = selected_required_ids - discovered_ids
unexpected_ids = discovered_ids - selected_ids
~~~

`missing_ids` must be empty unless an explicit exception applies. `unexpected_ids` may be permitted in certain suites, yet you should investigate why out-of-selection tests appeared.

If the framework lacks stable test IDs, use fully qualified test names or composite keys combining module, class, method, and parameter identity. Avoid mutable display names as sole identifiers when better options exist.

Total test counts are only a secondary check. Two distinct lists can share the same count, so equal counts do not prove accurate discovery.

## 8. Handling zero discovered tests

If the selection manifest contains required tests yet the discovery report shows 0 tests, the gate must fail or transition to inconclusive per policy. Never treat that as a suite pass.

Investigation steps:

1. Verify the test task was actually invoked.
2. Check working directory and module/project being built.
3. Check source sets or test source roots.
4. Check naming conventions and file extensions.
5. Check include/exclude patterns.
6. Check tags, groups, categories, and method filters.
7. Check profiles, feature flags, and environment conditions.
8. Check framework/plugin versions and test engines.
9. Check discovery logs and verify reports came from the right task.
10. Reconcile expected test IDs against tests found by the runner.

If the cause cannot be determined, keep the gate in fail/inconclusive and assign an owner to investigate. Never add flags allowing empty suites just to keep pipelines moving.

## 9. Handling all tests skipped

When tests are discovered yet all are skipped, verify why:

- Tests are disabled/ignored at class or method level.
- JUnit assumptions or conditions evaluated false.
- Pytest skip markers or runtime skips fired.
- Tests depend on missing environment variables or feature flags.
- Browsers/devices/platforms were not provisioned.
- Dependencies or fixtures are unavailable.
- Tests were skipped by policy due to missing credentials or licenses.
- Test selection accidentally kept only tests with skip conditions.

The gate should examine both the count and list of skipped tests along with skip reasons. If all critical tests are skipped, the gate must fail unless an approved exception and authorized risk acceptance exist.

When some tests are intentionally skipped, each requires a reason, owner, deadline, and impact scope. Never let a generic "skipped" message act as automatic acceptance.

## 10. Distinguishing intentional skips from unexpected skips

Skips can be legitimate under specific conditions, provided they are transparent.

Examples of intentional skips:

- Test applies only to an OS different from the current runner.
- Hardware test lacking the physical device in this job.
- Scenario excluded from pull-request pipelines by policy and executed by another suite pre-release.
- Test temporarily quarantined by a decision with owner and deadline.

Unexpected skips:

- Required environment variable missing.
- Test feature flag disabled due to misconfiguration.
- Test account was not provisioned.
- Assumption checking a dependency is wrong.
- Test suite accidentally disabled.
- Skip condition written too broadly, sweeping in all tests.

Reports should record `skip_reason`, `skip_source`, `owner`, `approved_by`, and `expires_at` when an exception applies. If the framework provides only a message, standardize message format or add a listener to collect metadata.

## 11. Not confusing unselected tests with skipped tests

Unselected tests normally never enter runner discovery or are filtered out by selectors prior to execution. Skipped tests were discovered by the runner and then bypassed at execution time.

Examples:

- A tag filter selects only smoke tests; regression tests are not selected.
- Runner locates smoke tests, but a browser assumption fails so the test is skipped.
- Selection manifest requires TC-LOGIN-001, yet a method rename prevents discovery: not discovered.
- Test started and the runner was killed: interrupted.

Reports showing only totals for tests, skipped, and failures may not distinguish all cases. Add selection manifests and discovery events.

## 12. Checking test runner commands and filters

Filters that frequently trigger zero discovery or drop suites unintentionally:

- Include/exclude patterns.
- Tags, groups, or categories.
- Test class/method selectors.
- Module/project paths.
- Build profiles or task names.
- OS/browser matrices.
- Environment variables.
- Test naming conventions.
- Packages/source sets.
- Generated test locations.

When modifying filters, test both positive and negative cases: an expected test must be selected, and an out-of-scope test must not. Record the actual command and effective configuration in run metadata.

In pytest, exit code 5 denotes no tests collected; avoid wrappers or configs that swallow this signal. In Jest, `--passWithNoTests` allows the command to succeed with zero tests; use it only when policy permits and another gate verifies selection. Other frameworks have their own rules, so verify semantics for your exact versions.

## 13. JUnit example: distinguishing discovered from skipped

In JUnit 5, a test can be discovered yet skipped due to annotations or conditions. Example:

~~~java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

class PaymentTests {

    @Test
    void processesValidPayment() {
        // assertions
    }

    @Disabled("Waiting for sandbox credentials")
    @Test
    void validatesProviderCallback() {
        // assertions
    }
}
~~~

`validatesProviderCallback` can still appear in reports as a skipped test depending on the reporter. It is not a passing test. The skip reason in the example may be valid short-term, yet requires an owner, ticket, and review deadline so missing credentials do not turn into an indefinite skip.

A quality gate may allow non-critical tests to be skipped under an active waiver, but must fail if a critical test is skipped outside policy.

## 14. Reading test reports instead of trusting exit codes alone

Test reports typically contain counts of discovered, started, or completed tests along with failure/skip groups. Field names and counting rules vary by framework and reporter.

When parsing reports, verify:

- Does the report file exist?
- Does the file belong to the right run/task/shard?
- Does the XML/JSON parse cleanly?
- Are there empty suites?
- Is test count equal to 0?
- Does skipped count equal total count?
- Are there failures or errors?
- Are any test IDs duplicated or missing?
- Could a stale report from a prior run be picked up by mistake?
- Does the report actually reflect that the test task ran?

Do not check file existence alone. An empty report or stale report can still exist and mislead the gate. Use clean per-run output directories or manifests carrying timestamps/run IDs to verify fresh artifacts.

## 15. Inspecting JUnit XML and count reconciliation

JUnit XML is a common interchange format, yet runners vary in how they represent suites, test cases, skips, and errors. Normalize parsers to your actual reporters.

A basic reconciliation equation:

~~~text
discovered = passed + failed + errors + skipped
~~~

This formula applies only when the framework's report defines mutually exclusive categories with no extra states. If reports include separate elements for aborted, disabled, flaky, or reruns, handle their exact semantics instead of forcing them into that equation.

For instance, a suite report has `tests=12, failures=0, errors=0, skipped=12`. Exit code may be 0, yet zero tests verified behavior. The gate must enforce skip policy and may reject the pipeline.

If `tests=0`, check against the selection manifest. If the manifest demands 12 tests, this is a discovery/execution gap. If a valid manifest states zero tests are required under change policy, record an explicit `no-tests-required` decision.

## 16. Checking wrapper scripts and CI status masking

Scripts can accidentally turn test failures into successes:

- Appending `|| true` after a test command.
- Catching exceptions without returning a non-zero exit code.
- Setting `continue-on-error` or `allow-failure` on mandatory jobs.
- Taking only the exit code of the last command in a piped chain.
- Using `tee` without preserving the test process exit code.
- Succeeding on report upload and forgetting to check test results.
- Conditionally skipping the test job while the aggregate job still succeeds.
- Using `if: always()` on an aggregation step without checking prior test step statuses.

`always()` is useful for collecting reports or uploading artifacts after failures. It never proves tests executed and must not override gate status. If a wrapper continues to gather evidence, it must preserve the original exit code and return the appropriate final status.

Never set `continue-on-error` on a mandatory test gate unless an explicit policy handles failures and creates a separate unbypassable check.

## 17. Multi-step gate design

An operational gate can be structured into steps:

1. Validate plan: verify test plan and selection manifest.
2. Run discovery: instruct runner to list tests before or during execution.
3. Compare inventory: reconcile selected IDs against discovered IDs.
4. Execute: run tests and preserve exit codes.
5. Parse results: check reports, counts, and statuses.
6. Apply skip policy: verify skip reasons and waivers.
7. Aggregate shards: confirm every required shard reported.
8. Evaluate failures: apply defect/release policy.
9. Publish gate result: emit a required check with explicit status.
10. Upload evidence: archive manifests, reports, logs, and diagnostics.

The gate should fail closed when mandatory evidence is missing. If reports cannot be parsed or it is unknown which tests ran, the verdict should be fail/inconclusive per policy—never default to pass.

## 18. Example quality gate policy

An illustrative policy:

~~~yaml
quality_gate:
  required_selection_manifest: true
  require_discovery_report: true
  fail_on_missing_selected_tests: true
  fail_on_invalid_report: true
  fail_on_zero_discovered_when_selection_nonempty: true
  fail_on_zero_executed_when_selection_nonempty: true

  skip_policy:
    allow_skips: true
    require_reason: true
    require_owner: true
    require_expiry: true
    fail_if_critical_test_skipped: true
    max_unapproved_skips: 0

  result_policy:
    fail_on_test_failure: true
    fail_on_interrupted_critical_tests: true
    require_all_shards: true

  no_tests_expected:
    allow_only_with_approved_selection_decision: true
    require_reason: true
    require_change_scope_evidence: true
~~~

Real policies must be versioned and reviewed. Never allow `allow_skips: true` to act as a global exemption; each skip must satisfy allowed conditions and scope.

## 19. Valid exceptions when no tests need to run

Some changes genuinely need no test suite run, such as fixing typos in documentation or metadata updates with no code impact. However, never let a runner infer that "no tests found" means "no tests needed."

A valid exception requires:

- Defined change scope.
- Explicit rules in selection policy.
- Evidence that the change does not affect executable behavior.
- A manifest recording an empty selected set.
- A reason code such as `DOCS_ONLY` or `NO_AFFECTED_COMPONENT`.
- Owner or approver per policy.
- A record stating the test gate was intentionally bypassed.
- Never using the exception to bypass critical tests or high-risk changes.

The status should be `NO_TESTS_REQUIRED` or equivalent. It must not be recorded as `TESTS_PASSED`, because no tests were executed.

## 20. Managing time-bound skip waivers

If a test cannot run due to dependencies, licenses, hardware, or environment, a temporary waiver may be required. A waiver must include:

- Specific test ID or group.
- Blocker reason and evidence.
- Affected risk/requirement.
- Accountable owner.
- Approver.
- Creation date and expiration date.
- Mitigation or alternative test.
- Criteria to lift the waiver.

Expired waivers must trigger gate re-evaluation and fail if unresolved. Never accept open-ended waivers or wildcards spanning the entire suite.

## 21. Handling dynamic test selection

Impact-based testing can vary the test set per commit. This is valid provided the selection algorithm is explainable and recorded.

Record:

- Input change set.
- Dependency graph or ownership map version.
- Selection algorithm/version.
- List of selected tests.
- List of excluded tests and reason codes.
- Critical tests that always run even outside the impact set.
- Fallback behavior if impact analysis fails.

If impact analysis fails to produce output, never automatically treat the selected set as empty. Fallback may run a broader suite or fail the gate and require investigation. Never let a failure in the selection engine turn into `no-tests-required`.

## 22. Aggregating results from parallel shards and matrix jobs

When suites run in parallel, each shard receives a subset of tests. An empty shard is not necessarily an error if the selection manifest assigns zero tests to it. However, missing a required shard or failing to upload its report must make the gate fail/inconclusive.

Check:

- Does the union of selected IDs across all shards match the selection manifest?
- Are any test IDs duplicated across shards outside policy?
- Does each required shard have a report with the exact run ID?
- Were any shards skipped, cancelled, or lost?
- Did aggregation wait for all shards?
- Does one passing shard mask another unexecuted shard?

Never take `max` or only the first report when aggregating. Merge results by test ID and attempt identity, then validate the merged set.

## 23. Ensuring reports belong to the right run and revision

A stale report lingering in the workspace can cause a new pipeline to read wrong results. Before every run:

- Use a dedicated output directory or safely clean old reports.
- Embed run ID, commit SHA, and test suite revision in report metadata.
- Verify timestamps and artifact manifests.
- Avoid overly broad globs that gather reports from other modules/runs.
- Verify expected report count per shard.
- Verify checksums or artifact IDs when required for audit.

If a report lacks revision metadata, generate a sidecar manifest emitted by the runner during the same run. Never infer revision from branch HEAD after the job completes.

## 24. Observing and alerting when suites suddenly empty

A suite normally containing hundreds of tests suddenly discovering only a handful warrants investigation even if the count is non-zero.

Monitor:

- Planned count and selected count.
- Discovered count.
- Started/executed count.
- Skipped count and skip ratio.
- Missing selected test count.
- Report file count.
- Number of shards with results.
- Delta against recent baseline.

Suite-level thresholds can be configured, yet count thresholds never replace ID reconciliation. If suites evolve regularly, compare against inventory revision and selection manifests to avoid false alarms from intentional additions or retirements.

## 25. Testing the quality gate itself

Gates are software too and can have bugs. Build negative tests proving the gate rejects unsupported outcomes:

1. Selection manifest demands tests, yet discovery returns 0.
2. A critical test is skipped.
3. All tests are skipped.
4. Report file is missing.
5. XML/JSON report fails to parse.
6. Report belongs to an old run or commit.
7. A selected test ID is missing from the report.
8. A required shard fails to upload results.
9. Test command fails, yet wrapper returns exit code 0.
10. Selection engine errors out and returns an empty set.
11. Waiver has expired.
12. `No-tests-required` decision lacks approval or evidence.

Positive tests are also needed: a valid test set is discovered, executed, and passes; a properly scoped approved skip; a docs-only change confirmed by policy as not needing tests. The gate must classify each case accurately.

## 26. Checking framework-specific behavior

Each framework has distinct semantics for discovery, skips, and exit codes. Re-verify those behaviors whenever upgrading runner or plugin versions.

Examples:

- **JUnit 5:** distinguishes registered tests from disabled or aborted tests due to assumptions/conditions; check whether XML reporters preserve skipped statuses and reasons.
- **pytest:** exit code 5 indicates no tests collected; check `testpaths`, `python_files`, `-k`, `-m`, `--ignore`, and plugins.
- **Jest:** `--passWithNoTests` allows commands to pass when no tests are found; use only if another gate validates selection and rationale.
- **Build tools:** verify the test task actually executed against the right module and source set; never infer tests ran from successful compilation.

These behaviors depend on version and configuration. Save effective commands, plugin versions, and discovery reports to troubleshoot behavior shifts.

## 27. Reporting gate outcomes clearly

A quality gate should produce actionable conclusions, not merely say `failed`.

Example:

~~~text
Gate: integration-test-discovery
Run: RUN-18420
Revision: 8f31a2c
Selection manifest: 42 required tests
Discovered: 42
Started: 38
Passed: 36
Failed: 2
Skipped: 4
Missing selected IDs: 0
Critical skipped: 1
Waived skipped: 0

Decision: FAIL
Reason: critical test TC-PAYMENT-009 was skipped without an approved waiver
Evidence:
- reports/integration/junit.xml
- manifests/selection.json
- manifests/discovery.json
Next action:
- restore required sandbox dependency or approve a time-bound mitigation
Owner: payment-integration
~~~

This report shows discovery succeeded while the execution gate failed because a critical test was skipped. That is far more accurate than "42 tests passed" or "pipeline failed."

## 28. Metrics for tracking discovery and gate quality

Useful metrics:

| Metric | Meaning |
|---|---|
| Discovery completeness | Percentage of selected test IDs found by the runner |
| Execution coverage | Percentage of selected tests that actually began executing |
| Skip rate | Percentage of discovered tests skipped |
| Critical skip count | Number of critical tests skipped |
| Zero-test run count | Number of runs with empty selected or discovered sets |
| Missing report rate | Percentage of runs missing mandatory reports |
| Shard completeness | Percentage of mandatory shards with results |
| Stale report rejection count | Number of stale reports rejected by the gate |
| No-tests-required rate | Percentage of runs using the no-tests-needed exception |
| Gate false-green incidents | Count of detected pipelines turning green without sufficient test evidence |

Define consistent denominators and group by suite, pipeline, branch policy, and selection mode. Never optimize metrics by lowering expected counts or raising skip allowances without review.

## 29. Common mistakes

**Checking only exit codes:** runners can return 0 with zero tests. Check selection, discovery, and reports.

**Treating skipped as passed:** artificially inflates pass rates. Keep skipped separate and apply skip policy.

**Lacking a test inventory:** impossible to know which tests vanished. Maintain a versioned manifest with stable IDs.

**Comparing total counts only:** test lists can be wrong even when counts match. Reconcile by test ID.

**Using overly broad or overly narrow filters:** drops required tests or picks the wrong suite. Log effective filters and verify discovery.

**Allowing empty suites globally:** misconfigurations slip through pipelines. Permit `no-tests-required` only via evidenced decisions.

**Ignoring missing or stale reports:** outcomes from other runs get accepted. Check run ID, revision, and artifact freshness.

**Using `always()` to turn jobs green:** report collection does not replace gates. Preserve original exit codes and test statuses.

**Not checking shards:** part of a suite vanishes while the overall job succeeds. Reconcile all required shards.

**Non-expiring waivers:** tests stay skipped permanently. Attach owner, expiry, and mitigation.

**Never testing the gate:** the gate itself can harbor logic bugs. Write negative tests for zero discovery, all skipped, and missing reports.

## 30. Checklist for preventing false-green pipelines

**Before execution**

- [ ] Test inventory or test plan revision exists.
- [ ] Selection manifest is generated with policy version recorded.
- [ ] Critical tests and exception criteria are defined.
- [ ] Effective command, module, filter, tag, and profile are saved.

**During discovery and execution**

- [ ] Runner invokes the right task and module.
- [ ] Discovery report exists and is parseable.
- [ ] Selected IDs are compared against discovered IDs.
- [ ] Not selected, not discovered, and skipped are kept distinct.
- [ ] Critical tests are verified to actually execute.
- [ ] Original exit codes and per-shard statuses are preserved.

**During aggregation**

- [ ] Reports belong to the exact run ID, commit, and suite revision.
- [ ] Counts and test IDs are reconciled.
- [ ] All skips carry valid reasons and satisfy policy.
- [ ] Zero-test cases have an approved `no-tests-required` decision.
- [ ] Missing, stale, or invalid reports make the gate fail/inconclusive.
- [ ] No wrapper or CI condition masks failures.

**Periodically**

- [ ] Run negative tests against the quality gate itself.
- [ ] Review expired waivers and quarantined tests.
- [ ] Monitor discovery completeness and skip rates.
- [ ] Re-verify framework behavior after version upgrades.
- [ ] Review changes to inventory, selectors, and impact analysis.

## 31. Operational principles

Preventing green pipelines when all tests are skipped or undiscovered requires upholding these principles:

1. **Maintain an expected test set:** planned and selected inventories must have sources and revisions.
2. **Reconcile by ID:** verify selected tests were actually discovered.
3. **Separate states:** not selected, not discovered, skipped, blocked, and interrupted are not passes.
4. **Fail closed on missing evidence:** empty, missing, or mismatched-revision reports must never default to success.
5. **Preserve original exit codes:** wrappers and CI steps must not mask failures.
6. **Controlled skips:** reason, owner, approval, and expiry must be explicit.
7. **Traceable exceptions:** `no-tests-required` is a distinct decision, not a test pass.
8. **Aggregate all shards:** never let an empty shard or lost report go unnoticed.
9. **Test the gate:** prove the gate fails on zero discovery, all skipped, and broken reports.
10. **Transparent reporting:** publish planned, selected, discovered, executed, skipped, and reasons.

A pipeline can emit a trustworthy green signal only when evidence shows the tests that needed to run were discovered and executed per policy. If zero tests ran, the system must explain why; without a valid, approved reason, the quality gate must block the pipeline.
