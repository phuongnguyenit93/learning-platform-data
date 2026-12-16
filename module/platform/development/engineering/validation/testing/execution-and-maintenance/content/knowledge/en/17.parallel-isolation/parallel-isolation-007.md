# Investigating Tests That Only Fail When Run Together in a Suite

A test that passes in isolation but fails when run with the full test suite indicates a hidden dependency between tests or between a test and the execution environment. The test may be reading state left behind by a preceding test, sharing data or resources, contending during parallel execution, or relying on global configuration that was altered. Failures can also stem from execution order, timing, background tasks, or external services.

In testing organization and operations, this type of failure must be investigated as an isolation and reproducibility problem. The goal is to identify the failing condition, collect sufficient evidence for traceability, fix the root cause, and verify that the test remains stable under actual CI/CD configurations.

## 1. Identifying the Symptom Accurately

Before fixing anything, identify the exact condition under which the test fails. Common symptoms include:

- Test `test_b` only fails after `test_a` runs in the same process.
- The test is stable when run sequentially but fails when parallel execution is enabled.
- The test fails inconsistently across runs, even when the commit and configuration are unchanged.
- The test passes on a local machine but fails in CI due to differences in OS, timezone, environment variables, service versions, or sharding.
- The test passes when run alone in a fresh process, but fails when run after other tests in the same process.

Distinguishing three primary dependency patterns helps select the right reproduction approach:

| Failure pattern | Symptom | Initial investigation direction |
| --- | --- | --- |
| Order dependency | Failure appears consistently after a specific test or group of tests | Preserve order and run the suspected tests sequentially in the same process |
| Concurrent contention | Failures increase with more workers; test order alone does not explain the outcome | Compare sequential vs. parallel runs; inspect shared resources and non-atomic operations |
| Environment or timing flakiness | Same command passes sometimes and fails other times; or fails only in one environment | Record seed, timing, configuration, data, dependent services, and iteration count |

These patterns can coexist. For instance, two tests that both share a database record and run in parallel can produce intermittent failures.

## 2. Common Sources of State Pollution

| Dependency source | How state leaks from one test to another | Example |
| --- | --- | --- |
| Global variables or singletons | A test modifies a value without restoring it | Feature flags, default configuration, registries, in-memory caches |
| Shared data | Tests read or write the same record, account, or unique key | Test A deletes a user that Test B needs |
| Files and directories | Multiple tests use the same path or do not clean temporary data | Two tests both write to `/tmp/report.json` |
| Network ports and local services | Tests assume a fixed port or that a service is ready | Another worker occupies the port before the test binds |
| Asynchronous tasks | A test finishes before background work completes or does not stop a worker | A queue retains messages from a previous run |
| Clocks and timezones | Tests depend on wall-clock time or host timezone | Tokens expire earlier than expected; dates shift between UTC and local time |
| Caches and process state | Data is retained in a module, class, or process | The first test populates a cache; the next test expects an empty cache |
| External services | External state, rate limits, or data changes | An API returns different data or request quota is exhausted |
| Environment configuration | Environment variables, locale, or working directory are modified | A test changes `FEATURE_FLAG` without restoring it |

Do not conclude that a failure is caused by parallelism simply because it occurs in CI. CI can differ from a local machine in initial data, test collection order, worker count, permissions, runtime version, or timeouts.

## 3. Preserving Evidence Before Reproducing

The first failing run often holds crucial clues. Before re-running, save the following information:

- Commit or build ID, application version, test runner, and plugins.
- Exact execution command, list of selected tests, execution order, and sharding scheme.
- Worker count, sequential/parallel mode, random seed if any, and iteration count.
- Operating system, runtime, timezone, locale, relevant environment variables, and working directory.
- Supporting service versions, database state, test data, and container configuration.
- Logs, stack traces, test reports, screenshots, or artifacts needed to understand the state at failure time.

Mask secrets such as tokens, passwords, and personal data before saving or sharing logs. If tests run in separate containers or workers, record the container/worker identifier and the names of resources used by the test. This information links logs to the exact run.

Do not save only the final error line. Preserve the failing test, the tests that ran immediately before it, background task logs, and timestamps. A failed assertion can be the consequence of an earlier write operation rather than the initial root cause.

## 4. Controlled Investigation Process

### Step 1: Confirm the Difference Between Running Alone and in the Suite

Run the failing test alone to verify its baseline state, then run it in the same command with suspected tests. Example with pytest:

```bash
# Run alone in a new process
pytest -q tests/test_api.py::test_reads_default_setting

# Run two tests in the same process, preserving the specified order
pytest -q tests/test_settings.py::test_changes_default_setting tests/test_api.py::test_reads_default_setting
```

If the second test only fails in the second command, the first test is a candidate state polluter. This is not yet conclusive proof: the test might depend on a shared fixture or external environment. Repeat and vary one condition at a time.

### Step 2: Separate Order Dependency from Parallel Contention

Keep the commit, data, and configuration constant, then compare:

1. Run the entire suite sequentially.
2. Run in parallel with the exact CI configuration.
3. Repeat multiple times under the same configuration to measure stability.
4. If order randomization is available, run with a fixed seed to reproduce and save that seed.

With `pytest-xdist`, you can use `pytest -n 0` to disable parallel workers and `pytest -n auto` to enable automatic worker count. Only use these options when the project has the corresponding plugin installed and configured. If sequential runs always pass while parallel runs fail, prioritize checking shared resources, read-modify-write operations, synchronization locks, and data with fixed identifiers.

If sequential runs still fail after a specific test, focus on order, fixtures, caches, and global state. One test might need to run first to create state that a later test inadvertently relies on; alternatively, an earlier test may have corrupted state that a later test needs.

### Step 3: Narrow Down the Influencing Group of Tests

Preserve the process and order of the test group while narrowing down. Start with the failing test and the tests that ran before it; split the suspected group into smaller subsets, re-run, and continue narrowing the subset that triggers the failure. Bisection is only useful when the failure-inducing condition is preserved; with multi-way interactions, you may need to test different pairs or subsets.

A simple approach is to run a sequence of tests directly in the suspected order:

```bash
pytest -q tests/test_cache.py::test_populates_cache tests/test_api.py::test_uses_default
```

Then replace the first test with each other candidate, or run each half of the preceding group. Once you find a likely influencer, try removing it from the sequence and confirm the failure disappears; then run it together with the failing test to confirm the failure reappears. This provides stronger causal evidence than simply observing that two tests tend to run near each other.

### Step 4: Inspect State Boundaries

For each suspected test, check the following points:

- **Setup:** Does the test create all the data and configuration it needs, or is it relying on data from another test?
- **Fixture scope:** Does a fixture have `module`, `class`, or `session` scope when state needs to be refreshed per test?
- **Cleanup:** Are all changes reverted when an assertion fails or an exception occurs?
- **Resources:** Are filenames, data keys, accounts, ports, or queues unique per test/worker?
- **Concurrency:** Are there read-then-write operations without proper transactions or locks? Can two tests overwrite each other's data?
- **Time:** Does the test use the real wall clock, `sleep`, deadlines, or default timezone?
- **Background tasks:** Does the test wait for tasks to finish and stop workers before exiting?
- **Cache and configuration:** Is there any global state that needs to be reset or restored?

Place logs at boundaries before and after reading/writing resources. Attach test ID, worker ID, and data identifiers to logs to pinpoint which test created or modified state. Avoid adding long `sleep` calls to "wait for stability": that usually just makes the bug harder to reproduce and masks race conditions.

## 5. Fixing by Making Each Test Self-Contained

An isolated test should create its own input state, use clearly scoped resources, verify outcomes, and clean up what it creates. Common remediation patterns include:

### Use Per-Test Data

Avoid fixed IDs like `customer-1` if multiple tests or workers can access the same database. Generate unique identifiers and clean up data using a fixture with teardown:

```python
import uuid
import pytest

@pytest.fixture
def customer_id(repository):
    value = f"test-{uuid.uuid4().hex}"
    yield value
    repository.delete_customer(value)

def test_customer_can_be_loaded(repository, customer_id):
    repository.create_customer(customer_id, name="Lan")

    customer = repository.get_customer(customer_id)

    assert customer.name == "Lan"
```

A `yield` fixture enables teardown after the test, even when the test ends with an assertion error. Cleanup must still be safe if data creation fails partway through. For database data, you can use transaction rollback or separate schemas/tenants; verify that background workers and other connections do not write outside that transaction.

### Use Separate Temporary Space for Files

Do not write to a shared path in the host's temp directory. With pytest, `tmp_path` provides a separate directory for each test:

```python
def test_report_is_written(tmp_path):
    report_path = tmp_path / "report.json"

    write_report(report_path)

    assert report_path.exists()
```

If a test needs to share files across multiple processes, create directories keyed by run ID and worker ID, and clearly define which process owns cleanup.

### Restore Configuration After Tests

Changes to environment variables or global configuration must be reverted. pytest's `monkeypatch` fixture automatically restores modified environment variables and attributes after the test:

```python
def test_feature_flag_enabled(monkeypatch):
    monkeypatch.setenv("FEATURE_FLAG", "true")

    assert read_feature_flag() is True
```

For caches, registries, or singletons, provide an explicit reset API or inject the dependency into the test. Do not rely on the test runner spawning a new process for every test, as many runners reuse processes to save time.

### Control Concurrency and Time

If multiple workers update the same resource, use locks, transactions, or atomic operations suited to the system. Better yet, design per-worker data when business logic permits. Do not use a test-side mutex to mask a race bug in the application itself if production can experience the same race.

For time-dependent logic, inject a clock into the component under test or use a time-mocking library with post-test restoration. For asynchronous tasks, wait for a bounded completion condition and check task errors; then cancel and wait for workers to stop. Do not use fixed wait durations instead of an observable completion signal.

## 6. Verifying the Fix and Maintaining the Test Suite

After fixing the root cause, verify at multiple levels:

1. Run the previously failing test alone to confirm expected behavior.
2. Run the test sequence that reproduced the failure to confirm the old dependency is gone.
3. Run the entire suite sequentially and under the CI parallel configuration.
4. Repeat sensitive test groups or run with different seeds if the system supports it.
5. Re-run in a representative CI environment, preserving reports, logs, and execution configuration.

Do not treat a single passing run as proof that a sporadic failure is resolved. For tests that failed inconsistently, run enough iterations to gain confidence and record the conditions of each run. If the failure still occurs, keep the defect open and add evidence rather than closing it just because the last run passed.

In CI/CD, maintain the following verification layers:

| Verification layer | Purpose | Evidence to preserve |
| --- | --- | --- |
| Individual test or small group | Fast feedback and fault isolation | Execution command, logs, assertion results |
| Full suite | Detect order dependencies and state pollution | Test list, order, summary report |
| Parallel run with CI configuration | Detect resource contention | Worker count, shard, worker ID, per-test logs |
| Repeated or seeded shuffled run | Detect flakiness and order dependencies | Seed, iteration count, pass/fail rate |
| Representative environment run | Detect configuration and service differences | Runtime versions, containers, configuration, and artifacts |

Track flaky tests as defects with an owner, impact severity, evidence, suspected cause, and remediation deadline. If a test must be temporarily quarantined from release gating, explicitly record the reason, impact scope, and criteria for restoring it. Automatic retries can help collect additional evidence, but must not be used to turn an unstable test into a trusted pass.

## 7. Investigation Checklist

- [ ] Saved the commit, execution command, configuration, order, seed, and logs from the failing run.
- [ ] Confirmed the test passes alone and reproduced the failure when run with a test group.
- [ ] Compared sequential vs. parallel execution where applicable.
- [ ] Narrowed down the involved tests or resources while keeping reproduction conditions constant.
- [ ] Checked fixtures, data, caches, global configuration, files, ports, clocks, and background tasks.
- [ ] Fixed the root cause and clarified resource ownership and lifetime scope.
- [ ] Re-ran the isolated test, reproduction group, full suite, and relevant CI configuration.
- [ ] Saved verification evidence and updated the defect/flaky-test record.

## Conclusion

Tests that only fail when run with the suite typically indicate unclear isolation boundaries or shared state in the execution environment. Effective investigation starts with preserving evidence, reproducing in a controlled way, distinguishing order dependency from concurrent contention, and narrowing down the influencing tests. A solid fix gives data, configuration, and resources explicit lifecycles, verified under realistic CI/CD execution conditions. As a result, test outcomes become reproducible, explainable, and traceable across runs.
