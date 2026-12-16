# Verifying Test Discovery, Counts, and Results After Upgrades

After upgrading a test runner, framework, runtime, or plugin, a pipeline can still display green even if a portion of tests is no longer discovered or executed. A minor configuration change can cause a test directory to be ignored, markers to stop being recognized, plugins to fail to load, or test naming conventions to shift. Therefore, post-upgrade verification must check the discovered test list, selected count, executed count, and final outcomes.

You cannot conclude an upgrade is safe merely because the test command exits with status zero. Compare against the pre-upgrade baseline, explain every test ID change, and break down pass, fail, skip, xfail, deselected, and collection errors. Results must tie to commits, configurations, tool versions, and artifacts for traceability.

## 1. Goals of Post-Upgrade Verification

The verification workflow answers these questions:

- Which tests were discovered before and after the upgrade? Did any tests vanish or appear unexpectedly?
- Did the number of selected tests change due to markers, filters, tags, or configuration?
- Does the number of actually executed tests match the plan?
- How did pass, fail, skip, xfail, xpass, deselected, and collection error counts change?
- Did parameterized tests change case counts or node ID identifiers?
- Do plugins, hooks, fixtures, reporters, and CI integrations behave as before?
- Are there differences caused by runtime, OS, dependency, or environment changes rather than the runner upgrade itself?
- Is there enough evidence to approve the upgrade, investigate further, or roll back?

Scope can include upgrading pytest/JUnit/TestNG, IDE test adapters, plugins, SDKs, Python/Java/Node.js runtimes, container images, test libraries, or CI configurations. For each change, identify which parts can affect discovery and execution.

## 2. Distinguishing Discovery, Selection, and Execution

These three stages must be measured separately. A test can be discovered yet not selected; selected yet never started; or started and then skipped during setup.

| Stage | Meaning | Example Issue |
|---|---|---|
| Discovery/collection | Runner locates files, modules, classes, functions and builds the test list | Pattern change causes a directory to stop being scanned |
| Selection | Filters decide which tests belong to the current run | Marker, tag, expression, or path filter drops tests unexpectedly |
| Execution | Runner executes setup, test body, teardown, and records outcome | Fixture error, timeout, runtime skip, or test failure |

For example, before upgrading, 1,200 tests were discovered, 900 selected, and 880 ran to completion; after upgrading, 1,050 were discovered, 900 selected, and 880 ran. Selected and executed counts look identical, yet 150 tests vanished from discovery. Looking only at pass/fail outcomes of the 880 tests misses this gap.

Conversely, discovered count may stay constant while selected count drops because a marker expression or workflow filter changed. Reports must display all three stages rather than a single total figure.

## 3. Preparing a Pre-Upgrade Baseline

A baseline is reference data gathered from the working version. Whenever possible, capture the baseline immediately before making changes using the same source commit, data, config, and environment for a fair comparison.

Store the following details:

- Source commit SHA and branch.
- Versions of the test runner, framework, plugins, and runtime.
- Lockfile or resolved dependency list.
- OS, container image digest, and runner architecture.
- Test configuration files, markers/tags, test paths, and full command line.
- Relevant environment variables with secrets sanitized.
- List of discovered test IDs and list of selected tests.
- Result reports, collection logs, durations, and artifacts.
- Counts of pass, fail, skip, xfail, xpass, deselected, and errors as reported by the runner.

Do not store only total counts. A per-test identifier list catches missing tests, renamed tests, moved modules, or parameterization shifts. If the runner generates unstable IDs, define how to normalize them for comparison.

Baselines should be saved as versioned artifacts—such as `test-discovery-baseline.json`—alongside an environment manifest. Never overwrite a baseline already used to evaluate an upgrade; create a new baseline after each major change is approved.

## 4. Recording Versions and Upgrade Scope

Before running comparisons, pinpoint exactly which components are upgraded. A PR might upgrade pytest, plugins, Python, and CI images simultaneously; if results shift, the team will struggle to tell which variable caused the difference.

Recommendations:

1. Record old and new versions of every involved package.
2. Identify changed configurations, plugins, hooks, or deprecated APIs.
3. Check release notes and migration guides for the upgraded tools.
4. Keep the source commit and data identical when comparing old and new runners.
5. Where possible, upgrade dependency groups separately to isolate impact.
6. Save the exact command and environment for each side.

Never use mutable container tags without saving digests. If using package ranges instead of lockfiles, record the actual resolved versions. A run with "the same config" where dependencies auto-updated may be non-reproducible.

## 5. Verifying Discovery with pytest

With pytest, collection mode prints the test list without running test bodies:

```bash
# Discover tests and print node IDs
pytest --collect-only -q

# Discover within a specific test directory
pytest --collect-only -q tests/

# Discover with the same marker expression as the pipeline
pytest --collect-only -q -m "not slow"
```

Save output before and after upgrading. Use the same directory, configuration, marker expression, and environment variables. If the collection command fails, do not treat it as "0 tests"; it is a collection error requiring investigation.

Discovery options in `pytest.ini`, `pyproject.toml`, or `tox.ini` can affect results, including:

- `testpaths`: default directories to search for tests.
- `python_files`: filename patterns recognized as test modules.
- `python_classes`: class name patterns discovered.
- `python_functions`: function/method name patterns discovered.
- `norecursedirs`: directories skipped during test search.
- `addopts`: default options applied to every run.
- `markers`: declared markers and their descriptions.

Configuration example:

```ini
# pytest.ini
[pytest]
testpaths = tests
python_files = test_*.py *_test.py
python_classes = Test*
python_functions = test_*
markers =
    slow: tests requiring longer execution time
    integration: tests requiring external services
```

After upgrading, check whether the runner reads the intended configuration file. Multiple config files in a repository or a changed CI working directory can make pytest pick a different config than on a local machine.

## 6. Checking Plugins, Hooks, and Fixtures

Plugins can alter how tests are discovered, parameterized, marked, run in parallel, or reported. After upgrading, verify:

- Are plugins installed and loaded at the expected versions?
- Were any plugins disabled or auto-loaded differently than before?
- Did collection hooks alter node IDs or test types?
- Do fixtures keep the same scope, `autouse`, and dependencies?
- Are custom markers still registered and applied properly?
- Do parallel runner plugins distribute tests and report complete results?
- Do reporters still emit JUnit XML, coverage, and artifacts to expected locations?

In pytest, `pytest --trace-config` inspects loaded plugins and configurations. `pytest --fixtures` lists available fixtures. Use these commands when collection or fixture behavior shifts; you do not need to dump the entire output into reports if only part is relevant.

A plugin can load cleanly yet change hook behavior. Therefore, checking versions does not replace running sample tests covering fixtures, markers, parametrization, retries, and reporting.

## 7. Reconciling Test IDs Before and After

Matching total counts do not guarantee the same set of tests. For example, one test dropping out while one new test is discovered leaves the total unchanged. Compare identifiers.

Classify comparison results:

- **Unchanged:** test ID appears in both baselines.
- **Added:** test ID exists only after the upgrade.
- **Removed:** test ID existed before but is missing after the upgrade.
- **Renamed/moved:** old test disappeared and a new test appears to be the same case under a different ID.
- **Parametrization changed:** count or values of parameterized cases changed.
- **Collection error:** module or test failed to load.

In pytest, node IDs typically include file path, class/function, and parameter ID. When tests are moved or renamed, confirm the change is intentional rather than a dropped test. If parameter IDs contain dynamic values, stabilize IDs or normalize before diffing.

Example diff:

```text
UNCHANGED:
  tests/test_user.py::test_create_user

ADDED:
  tests/test_user.py::test_create_user_with_locale

REMOVED:
  tests/test_user.py::test_create_user_legacy

REVIEW_REQUIRED:
  tests/test_order.py::test_total[case-17]
  -> tests/test_order.py::test_total[case-18]
```

Do not automatically assume Added is good or Removed is bad. Every change must tie to a commit or test-update rationale; Removed entries require explanations such as renaming, merging, deleting obsolete tests, or approved scope changes.

## 8. Properly Understanding Outcome Categories

Runners use different names and counting rules. Reports must define each category according to the active tool.

| Category | General Meaning | What to Verify |
|---|---|---|
| Passed | Test completed and assertions passed | Did the test body actually run? |
| Failed | Test executed, but assertions failed | Genuine regression, flaky failure, or test bug? |
| Skipped | Test did not run checks due to condition or skip directive | Does skip have a reason and remain valid? |
| Xfailed/expected failure | Test marked expected-to-fail and failed as expected | Is the linked issue still open and does the marker have an expiry? |
| Xpassed | Test marked expected-to-fail yet passed | Should `xfail` be removed so it becomes a mandatory check? |
| Deselected | Test was discovered but excluded from the run by filters/selection | Matches pipeline intent? |
| Collection error | Runner could not import, parse, or collect tests | Must be handled as config/discovery failure |
| Setup/teardown error | Test failed to complete normally due to fixture or cleanup | Must never be counted as pass |
| Cancelled/interrupted | Run halted by timeout, runner, or cancellation | Explicitly record unexecuted portion |

Do not sum categories using a generic formula when runners count setup failures, skipped-at-setup, or retries under tool-specific conventions. Preserve raw reports and define aggregation rules. In particular, discovered-but-deselected tests are not executed tests; collection errors are not ordinary test failures.

## 9. Comparing Counts Across Layers

A post-upgrade report should show at minimum:

1. **Discovered count:** test cases discovered by the runner.
2. **Selected count:** tests selected after markers, tags, paths, and filters.
3. **Started/executed count:** tests that began execution per runner definition.
4. **Outcome counts:** pass, fail, skip, xfail, xpass, and error.
5. **Deselected count:** discovered tests not selected.
6. **Collection error count:** errors occurring before test execution.

Example before/after table:

| Metric | Before Upgrade | After Upgrade | Delta |
|---|---:|---:|---:|
| Discovered | 1,200 | 1,184 | -16 |
| Selected | 900 | 900 | 0 |
| Started/executed | 898 | 898 | 0 |
| Passed | 872 | 865 | -7 |
| Failed | 4 | 7 | +3 |
| Skipped | 18 | 20 | +2 |
| Xfailed | 6 | 5 | -1 |
| Xpassed | 0 | 1 | +1 |
| Deselected | 300 | 284 | -16 |
| Collection errors | 0 | 0 | 0 |

These numbers are illustrative. Two tests were selected yet did not start execution in either run—for example, due to a job interrupted after selection completed; real reports need a separate category for this if supported by the runner. Confirm whether runner-reported categories are mutually exclusive before summing or comparing. In the example, discovered dropped by 16 and deselected also dropped by 16 while selected stayed flat, suggesting some previously filtered tests may have disappeared from discovery. Diff test IDs to know for sure.

Do not report only repository-wide totals. Breaking down by suite, module, marker, shard, platform, and job highlights where changes concentrate.

## 10. Root-Cause Analysis When Counts Shift

When tests are added, lost, or change outcomes, check systematically:

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Discovered drops | `testpaths`, patterns, working directory, or ignored folders | Compare config, collection output, and CI paths |
| A module vanishes | Import error, missing dependency, or changed package layout | Inspect collection errors and try importing in the same image |
| Selected drops | Marker/tag expression or `addopts` changed | Compare command line, config, and deselected report |
| Bulk test ID shifts | Framework changed node IDs, renamed classes/functions, or parametrization | Compare old/new test mapping and release notes |
| Skips increase | Environment condition, platform marker, or missing dependency | Check skip reasons and environment variables |
| Xfail drops / xpass rises | Marker lost or expected bug fixed | Check issue, marker, and actual test outcome |
| Failures increase | Runner/runtime change exposed a bug or altered timing | Reproduce on same commit with old/new versions |
| Duration spikes | Plugin, fixture, discovery, or parallel behavior changed | Measure per stage and compare workers/shards |
| JUnit report missing tests | Reporter or artifact upload step changed | Inspect report file, job conditions, and paths |

Do not edit tests mechanically just to match baseline numbers. The baseline is an investigative reference, not a quota to preserve if test scope changed intentionally.

## 11. Running and Saving Reports with pytest

A reference workflow can capture discovery and execution outcomes as separate artifacts:

```bash
# 1. Save discovered test list
pytest --collect-only -q > reports/collected-tests.txt

# 2. Run tests with exact pipeline filters and emit JUnit XML
pytest -q -ra --junitxml=reports/junit.xml

# 3. When investigating config/plugins during collection
pytest --trace-config --collect-only -q
```

The `reports` directory must exist beforehand or be created by the pipeline. Collection and execution commands must use identical config, working directory, environment, and marker expressions when comparing the same test set. If the pipeline uses `-m`, `-k`, `--ignore`, `--deselect`, or `addopts`, pass those same options during collection.

For parallel tests with `pytest-xdist`, save aggregated results and per-worker evidence if plugins or reporters support it. Never let multiple workers overwrite the same log file. When comparing counts, use the merged report and count unique node IDs rather than summing duplicate individual reports if each contains the aggregate summary.

## 12. Example: Diffing Test Lists in Python

Given two text files containing one node ID per line, compare test sets with a small script:

```python
from pathlib import Path

before = set(Path("reports/before-tests.txt").read_text().splitlines())
after = set(Path("reports/after-tests.txt").read_text().splitlines())

added = sorted(after - before)
removed = sorted(before - after)
unchanged = sorted(before & after)

print(f"Unchanged: {len(unchanged)}")
print(f"Added: {len(added)}")
print(f"Removed: {len(removed)}")

Path("reports/added-tests.txt").write_text("\n".join(added) + "\n")
Path("reports/removed-tests.txt").write_text("\n".join(removed) + "\n")
```

This script assumes each line is a clean, stable test ID without summary lines or extra output. Before running, produce clean lists from collection output. If node IDs contain unstable characters or parameter IDs changed, build manual mappings or normalize using reviewed rules; never auto-match tests solely by similar names.

## 13. Verifying Parameterization Changes

Parameterized tests can generate many test cases from one function. After upgrading, plugins or parameter ID formatting may alter case counts and names.

Verify:

- Number of parameter sets generated before and after.
- Whether any boundary cases vanished due to filtered parameter data.
- Whether duplicate IDs caused the runner to skip or overwrite results.
- Whether IDs depend on dictionary ordering, time, or random seeds.
- Whether new cases genuinely represent new requirements or are duplicates.
- Whether test data factories altered record counts or input combinations.

If parameterization generates dynamic data from APIs or databases, pin snapshots/seeds during comparison. If case counts changed intentionally, document the reason and link to test data or requirement changes.

## 14. Checking Skips, Xfails, and Deselection

Skips, xfails, and deselections all reduce normal pass/fail counts, yet carry distinct meanings:

- **Skip:** test did not run due to a condition or directive. Inspect reason, condition, and triggering environment.
- **Xfail:** test is expected to fail due to a known issue. Link the issue, owner, and review date.
- **Xpass:** test expected to fail actually passed; the bug may be fixed or the marker outdated.
- **Deselected:** test was discovered but excluded by filters; verify whether intended.

In pytest, `-ra` prints an extra summary of skips/xfails and notable outcomes. Strict xfail can be enabled per project policy so unexpected xpasses fail the suite, surfacing stale markers. Do not enable strict mode globally before auditing existing markers and agreeing on handling.

Every long-lived skip/xfail needs a clear reason and issue reference. A test skipped because a dependency was unavailable in CI may signal a pipeline defect rather than a justification for permanent skipping.

## 15. Checking Results Across Platforms and CI Configurations

An upgrade can impact operating systems, runtimes, or runners differently. If the repository supports multiple platforms, verify an appropriate matrix:

| Axis | What to Reconcile |
|---|---|
| Operating system | Linux, Windows, macOS, or target container images |
| Runtime | Python/JDK/Node.js version and architecture |
| Dependencies | Lockfile, package manager, plugin versions |
| Execution mode | Sequential, parallel, sharded, and retry policy |
| Trigger | Pull request, push, nightly, release |
| Filters | Markers, tags, test paths, and expressions |
| Reporting | JUnit XML, coverage, artifact upload, and status checks |

You do not have to run the entire matrix for every small change. Select configurations exposed to upgrade risk while keeping at least one representative job for mandatory gates. If only one platform suffers a test drop, report that platform explicitly instead of masking it inside combined totals.

Confirm workflows actually execute test steps and upload reports when tests fail. Skipped, cancelled, or untriggered jobs cannot count as passing suites.

## 16. Upgrade Acceptance Criteria

Before running, set acceptance criteria aligned with the change scope. Examples:

- Zero collection errors aside from explained and approved cases.
- Every Removed test has a rationale, owner, and change reference.
- Added tests are confirmed valid, not duplicate discovery or out of scope.
- Selected/Deselected shifts match approved filters.
- Skip/xfail/xpass counts do not rise unexpectedly; every change has a reason.
- No new untriaged regressions.
- JUnit XML, logs, and artifacts are generated and uploaded completely.
- Mandatory gates executed on target platforms.
- Durations and flaky rates stay within agreed operational thresholds.
- Rollback path exists if the upgrade breaks test execution or reporting.

Do not require discovered counts to remain strictly constant forever. Counts validly change when new tests are added, old tests merged, or coverage adjusted. What matters is that every change is explained without losing quality control.

## 17. Investigation Workflow When an Upgrade Loses Tests

When test counts drop or test IDs disappear:

1. Preserve collection output, logs, and manifests from the new run.
2. Diff before/after test IDs to build the Removed list.
3. Group missing tests by file, module, class, marker, or parameter group.
4. Check collection errors, import errors, and ignored warnings.
5. Compare loaded configs, working directories, test paths, and command lines.
6. Check changed/deprecated plugins, hooks, fixtures, and APIs.
7. Run collection with both old and new runners on the same commit/environment if possible.
8. Create a minimal reproducer or inspect release notes to narrow scope.
9. Fix config/tests or roll back dependencies based on evidence.
10. Re-run discovery and execution, storing diffs with the new report.

Do not broaden test paths or drop filters just to restore baseline numbers. Doing so can pull in tests outside the job's scope or run tests meant for different environments. Fix the actual discovery/selection rules identified.

## 18. Archiving Before/After Records and Upgrade Decisions

The final report should include:

- Old/new versions and change scope.
- Commit, environment, runner, and command line.
- Discovered/selected/executed counts.
- Pass/fail/skip/xfail/xpass/deselected/collection error counts.
- Lists of Added, Removed, Renamed, and parameterization-changed tests.
- Results by platform, shard, and trigger.
- Durations, flaky failures, retries, and artifacts.
- Explained differences, open issues, and remaining risks.
- Decision: accept, accept with follow-up, hold, or rollback.
- Reviewer and decision timestamp.

Example decision table:

| Item | Outcome | Decision |
|---|---|---|
| Discovery | Dropped by 12 tests; all are renamed legacy tests with mapping | Accept after mapping review |
| Selection | Unchanged | Accept |
| Skips | Increased by 3 due to a new platform marker | Investigate and link issue before accepting |
| Failures | Increased by 2 on Windows runner | Hold upgrade until triaged |
| Reporting | JUnit XML missing test cases in one shard | Fix reporter/merge before accepting |

This is an illustrative example. Do not approve an upgrade just because most items pass if a critical gate failed to run or result reporting is incomplete.

## 19. Post-Upgrade Verification Checklist

- [ ] Pre-upgrade baseline saved with test IDs, counts, and outcomes.
- [ ] Runner, framework, plugin, runtime, and dependency versions recorded.
- [ ] Commit, data, config, and command line held constant during comparison.
- [ ] Discovery/collection verified separately from selection and execution.
- [ ] Test IDs diffed to detect Added, Removed, Renamed, and parameterization changes.
- [ ] Collection/import errors and loaded plugins/hooks inspected.
- [ ] Pass, fail, skip, xfail, xpass, deselected, and error counts compared.
- [ ] All unexpected count and status shifts explained.
- [ ] Results checked across relevant platforms, shards, triggers, and filters.
- [ ] JUnit XML, logs, and artifacts generated, uploaded, and linked to runs.
- [ ] No mandatory tests skipped or dropped from gates unintentionally.
- [ ] Accept/hold/rollback decision and owners assigned for remaining issues.

## Conclusion

Post-upgrade verification must inspect the entire pipeline from discovery through execution and reporting. Save baselines containing test IDs, tool versions, configurations, and environments; compare discovered, selected, and executed counts alongside outcome categories separately. Every added, missing, renamed, skipped, or outcome-changed test must be explained with evidence. By auditing plugins, markers, parameterization, CI matrices, and artifacts, teams catch lost tests or skewed reporting early and decide whether to accept or roll back based on reliable data.
