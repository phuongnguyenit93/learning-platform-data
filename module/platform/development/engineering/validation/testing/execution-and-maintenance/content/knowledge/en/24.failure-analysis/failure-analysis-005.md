# Comparing Isolated Runs, Full-Suite Runs, and CI Runs

A test can pass when run in isolation, yet fail when run as part of the full test suite or fail only on CI. These three outcomes indicate the test is executing across different contexts: process boundaries, execution order, data, resources, configuration, and environment. Finding the true cause requires controlled comparisons across those contexts rather than merely rerunning the test repeatedly.

In test operations, the comparison must answer: does the error reproduce in a fresh process, does it require another test to run first, is it tied to parallel execution, and what differences between a local machine and CI explain the failure? Investigation results must link to the commit, execution command, data, seed, configuration, and evidence so others can repeat the check.

## 1. Understanding the Three Execution Contexts

"Isolated run," "full-suite run," and "CI run" are not simply smaller or larger scopes. Each context can change one or more execution conditions.

| Context | Characteristics | What Can Cause a Test to Fail |
|---|---|---|
| Isolated run | Selects a single test; usually starts in a fresh process | Test lacks setup, data does not exist, external dependency not ready |
| Group or full-suite run | Multiple tests share a process or environment; ordering and shared state may exist | Preceding test leaves state behind, unreset fixtures, shared data/files/resources |
| CI run | Runs under pipeline workflows, runners, containers, shards, and CI configs | Different runtime, environment variables, permissions, network, data, worker count, checkout, or setup steps |

Distinguish two meanings of "isolated run":

- **Separate command, fresh process:** the test runner restarts, and in-memory modules and variables are reinitialized. State in databases, caches, filesystems, or external services may still persist.
- **Single test within an existing process:** only one test is selected in a command, but if the runner/plugin reuses a process or shared setup, state may differ from a fresh launch.

When investigating, document which type of isolated run was used. A test passing in a fresh process does not prove independence from other tests if out-of-process data or resources are still shared.

## 2. Freezing Conditions Before Comparing

Comparison is meaningful only when you know which variables stayed constant and which changed. Before the first trial, save:

- Commit SHA, branch, build ID, and artifact under test.
- Full run command, test selector, test order, and working directory.
- Versions of the test runner, plugins, runtime, dependency lockfile, and OS.
- Relevant environment variables, timezone, locale, and application configuration.
- Test data, snapshot/schema, random seeds, and cache state.
- Worker count, shard, concurrency, retry, and timeout settings.
- Supporting service versions, network settings, permissions, and runner status.
- Logs, stack traces, reports, timestamps, and run artifacts.

Never put secrets, tokens, passwords, or personal data into reports. Record environment variable names with sanitized values, configuration checksums, or enabled/disabled flags for comparison.

When a run fails, save evidence before resetting the environment or cleaning up data. Rerunning can destroy the initial state that triggered the failure.

## 3. Building a Reproduction Matrix

Proceed step by step, changing one factor at a time. The matrix below helps classify failures:

| Run | Scope | Process and Order | Purpose |
|---|---|---|---|
| A | Failing test | Fresh process | Verify whether the test passes standalone |
| B | Suspected test + failing test | Same command, exact order | Check influence from the preceding test |
| C | Small test group | Same process | Narrow down the involved subset of tests |
| D | Full suite sequentially | Single worker | Detect order dependencies and shared state |
| E | Full suite in parallel | Worker count matching CI | Detect resource and data contention |
| F | CI on exact commit | Actual runner and workflow | Detect configuration or infrastructure differences |

Not every failure requires all six steps. If the failure occurs only in CI, start by verifying the commit and exact command, then reproduce in an environment closest to CI. If it occurs after a specific test, focus on order and shared state.

## 4. Step A: Running the Failing Test Alone in a Fresh Process

Execute the test using its full selector and preserve logs and reports:

```bash
pytest -q tests/test_checkout.py::test_payment_timeout \
  --junitxml=isolated.xml
```

Record:

- Was the test collected and executed properly?
- Which fixtures were created and what data was prepared?
- Did the error occur in collection, setup, test body, or teardown?
- Did the test fail consistently or only intermittently across runs?
- Did any request time out, dependency appear unavailable, or data go missing?

If the test fails even when run alone, investigate test logic, setup/fixtures, data, and dependencies first. If it passes, do not yet conclude the test is bug-free; the trigger may require another action before it or parallel load.

If the failure is intermittent, repeat under identical commit and conditions. Record pass/fail counts, seeds, timestamps, and workers. Avoid keeping only the final run or using retries to flip a failure to pass.

## 5. Step B: Running a Suspected Test Alongside the Failing Test

When an isolated run passes yet the suite fails, pick a test likely to create or mutate related state. Execute them in the same process in the suspected order:

```bash
pytest -q \
  tests/test_settings.py::test_changes_default_setting \
  tests/test_checkout.py::test_payment_timeout
```

If the failing test breaks only when run after the first test, you have evidence of an ordering link. Next, reverse the order to verify directionality:

```bash
pytest -q \
  tests/test_checkout.py::test_payment_timeout \
  tests/test_settings.py::test_changes_default_setting
```

Interpreting results:

- **Fails only when test A runs first:** A may leave behind state that the failing test depends on or corrupts.
- **Fails regardless of order:** the two tests may contend over state, or the cause sits in a shared fixture/resource.
- **Does not reproduce as a pair:** widen the suspect group or inspect a third factor such as session fixtures, background data, or external services.

Check global variables, singletons, caches, configurations, databases, temp files, network ports, queues, and background tasks. Pay special attention to cleanup when a prior test fails: incomplete teardown can leave state that breaks subsequent tests.

## 6. Step C: Narrowing Down the Interfering Test Group

If you do not yet know which test leaks state, narrow it down systematically:

1. Extract the list of tests that ran before the failing test in the failing run.
2. Split the suspect group into smaller slices and run each slice with the failing test in the same process.
3. Preserve relative ordering and configuration so reproduction conditions do not shift unintentionally.
4. Keep subdividing the slice that reproduces the failure until one test or a minimal set remains.
5. Remove the suspected test from the sequence to verify the failure vanishes; add it back to confirm the failure returns.

For example, if 16 preceding tests reproduce the fault, split them into two groups of 8. If the first group reproduces it, keep splitting that group; if neither group reproduces alone yet all 16 together fail, a multi-test interaction or shared state is involved, requiring pair or resource checks.

When the runner picks test order automatically, log the actual collection/execution order. If an ordering randomization plugin is used, log its seed and plugin version. Enable shuffling only with a saved fixed seed; otherwise every run produces a new order and ruins comparability.

## 7. Step D: Comparing Sequential vs. Parallel Full-Suite Runs

Run the full suite sequentially to uncover order dependencies without concurrent contention. Then run in parallel with a worker count matching CI.

With `pytest-xdist` installed:

```bash
# Run sequentially in a single worker
pytest -q -n 0

# Run in parallel with four workers
pytest -q -n 4
```

If the sequential suite fails, prioritize investigating order, in-process state, fixtures, and retained data. If sequential passes while parallel fails, focus on:

- Multiple workers modifying the same record, account, tenant, or schema.
- Hard-coded filenames, ports, queue keys, or cache keys.
- Non-atomic read-modify-write operations or missing transactions/locks.
- Supporting resources unable to handle current concurrency.
- Tests relying on completion order of asynchronous tasks.
- Workers sharing mutated environment variables or working directories.

Never assume a parallel failure is a test runner bug. The application or database may be exposing a genuine race condition. Lowering worker count should only identify the reproduction threshold; the actual fix must resolve resource ownership and synchronization properly.

## 8. Step F: Comparing Against the CI Environment

When a test passes locally but fails on CI, first confirm CI is checking the exact same commit and source tree. For PRs, some platforms run against a temporary merge commit or simulated merge state, which differs from the developer's source branch commit.

Compare the following dimensions:

| Category | Local Machine | CI Verification Needed |
|---|---|---|
| Source code | Current branch and commit | Commit SHA, merge ref, checkout depth, and submodules |
| Runtime | Locally installed version | Runtime version inside runner/image |
| Dependencies | Local environment and cache | Lockfile, package index, cache, and install steps |
| Operating system | Windows/macOS/Linux | Runner image, kernel, filesystem, and case sensitivity |
| Configuration | Local files, shell vars | Secrets/variables, defaults, timezone, locale, and feature flags |
| Data | Local database/cache | Snapshots, migrations, seeds, tenants, and permissions |
| Resources | Local CPU, RAM, and network | Quotas, container limits, concurrency, disk, and network policies |
| Execution | Manually typed test command | Workflow, selectors, markers, shards, workers, timeouts, and retries |

Common discrepancies:

- **Path case sensitivity:** a path may work on one filesystem and fail on another.
- **Timezone and locale:** date math, number formatting, or string comparisons can change.
- **Test order:** local runs execute a single test; CI runs the full suite or shuffles order.
- **Permissions:** CI runs under a different user, lacking directory write access or secret access.
- **Resources:** runners have lower CPU/memory quotas, suffer throttling, or carry background load.
- **Network:** DNS, proxies, firewalls, TLS, or rate limits differ from local machines.
- **Data:** CI spins up a fresh database, while a local machine holds stale data or a warm cache.
- **Trigger and checkout:** the pipeline runs a merge commit, different branch, or different artifact than local.

Never dismiss a failure as "CI instability" before verifying these conditions. Save the environment manifest and exact command from CI logs.

## 9. Reproducing CI in a Near-Equivalent Environment

Once you know the CI image, runtime, dependencies, and command, reproduce inside a container or similarly configured environment. Example:

```bash
# Check runtime and test runner versions
python --version
pytest --version

# Install exact dependencies from the project's lockfile
pip install -r requirements.txt

# Run the exact selector/command recorded from CI
pytest -q tests/test_checkout.py::test_payment_timeout
```

These commands are illustrative; use your repository's actual package manager and lockfile. If CI uses a Docker image, prefer running the exact image digest rather than a mutable tag. If CI uses database/service containers, spin up matching versions and equivalent configurations.

A near-CI reproduction isolates many differences, though it cannot guarantee exact physical runner specs, network policies, or platform background load. If a failure occurs only on a specific runner, capture runner labels, image, region, timestamp, and infrastructure logs for operations review.

## 10. Classifying Causes from Outcome Patterns

This result matrix guides investigation:

| Isolated | Sequential Suite | Parallel | CI | Primary Suspected Direction |
|---|---|---|---|---|
| Fail | Fail | Fail | Fail | Test bug, setup, data, or core dependency failure |
| Pass | Fail | Fail | Fail | Order dependency, shared state, or unreset fixture |
| Pass | Pass | Fail | Fail | Race condition, shared data/resources, or overloaded dependency |
| Pass | Pass | Pass | Fail | Environment, permissions, network, commit, or CI config mismatch |
| Intermittent | Intermittent | Intermittent | Intermittent | Timing, shifting data, external dependency, or flaky test |
| Pass | Pass | Pass | Passes on rerun | Potentially transient fault; retain failure evidence and determine cause before closing |

This is an investigative heuristic, not an absolute rule. For instance, an external data defect might appear only on CI because CI uses a shared database; a race condition can also occur sequentially if a background job has not finished.

Final classification must state confidence level: confirmed cause, active hypothesis under test, or insufficient evidence. Never turn a correlation like "test A runs before test B" into a causal claim without removing A and re-adding A to confirm.

## 11. Collecting Evidence and Managing Defects

When uncovering a discrepancy, create a shareable investigation record containing at minimum:

- Test ID and exact execution commands per context.
- Commit SHA and artifact digest if applicable.
- Test order or shuffle seed, worker count, and shard.
- Runtime, OS/image, dependencies, config, and sanitized environment variables.
- Data/snapshot IDs, cache state, and shared resource identifiers.
- Stack traces, pre-failure logs, JUnit XML, request IDs/traces, and timestamps.
- Outcomes of every run, including retries and subsequent passing runs.
- Confirmed cause or hypothesis, reproduction steps, and next actions.

Defect tickets should state scope of impact: local only, full suite, parallel only, CI only, or multi-environment. Assign an owner, severity, relevant commit, and evidence. For flaky tests, track failure rate across runs and conditions; never close a defect merely because a later run passed.

If a test must be temporarily quarantined from required status checks, document the reason, owner, expiration date, and re-entry plan. Retries and quarantine do not replace fixing the cause.

## 12. Complete Investigation Workflow Example

Suppose `test_payment_timeout` passes alone yet fails in CI after `test_changes_default_timeout` runs.

1. Save run ID, commit, CI command, worker, logs, and timeout config before rerunning.
2. Run `test_payment_timeout` in a fresh process. If it passes, record this as the baseline.
3. Run both tests in the same command with `test_changes_default_timeout` first. If the error reproduces, repeat to confirm.
4. Reverse the test order. If the failure vanishes, suspect the first test modified global timeout config.
5. Inspect the first test's fixture and teardown; discover config is stored in a singleton or environment variable and never restored.
6. Fix the fixture to capture the old value and restore it in teardown, even if an assertion or exception occurs.
7. Rerun the test alone, the pair in both orders, the sequential suite, and the CI configuration.
8. Archive before/after reports and update the defect with the root cause and fix commit.

Illustrative pytest fixture restoring configuration:

```python
import pytest

@pytest.fixture
def default_timeout(settings):
    previous = settings.request_timeout
    settings.request_timeout = 3.0
    try:
        yield settings.request_timeout
    finally:
        settings.request_timeout = previous

def test_changes_default_timeout(default_timeout):
    assert default_timeout == 3.0
```

In real applications, prefer `monkeypatch`, dependency injection, or scoped configuration APIs rather than mutating a singleton directly. The key point is restoring state inside `finally`/teardown so subsequent tests remain order-independent.

## 13. Three-Context Comparison Checklist

- [ ] Commit, artifacts, run command, and config from the failing run saved.
- [ ] Clarified whether "isolated run" meant a fresh process or selecting one test in an existing runner.
- [ ] Ran the failing test alone and saved output and logs.
- [ ] Ran the suspected test together in exact order and reversed order.
- [ ] Narrowed down the interfering test group if source was unknown.
- [ ] Compared sequential full-suite execution against parallel execution matching CI config.
- [ ] Compared commit, runtime, dependencies, OS, data, permissions, and networking between local and CI.
- [ ] Checked fixtures, caches, global variables, files, databases, queues, and background tasks.
- [ ] Preserved seeds, workers, shards, retries, and logs per attempt.
- [ ] Classified cause as confirmed, hypothesis, or insufficient evidence.
- [ ] Executed post-fix verification at isolated, suite, and CI scopes as appropriate.
- [ ] Updated defect/flaky-test records with traceable evidence.

## Conclusion

Comparing isolated runs, full-suite runs, and CI runs pinpoints whether a failure stems from the test itself, shared state, concurrency, or environment differences. Hold commit and data constant, vary one condition at a time, check execution order, contrast sequential vs. parallel runs, and compare CI manifests. Evidence must capture commands, seeds, workers, configurations, logs, and results of all attempts. Only once the cause is confirmed and the fix is verified inside the context that triggered the fault can test outcomes be considered stable and traceable.
