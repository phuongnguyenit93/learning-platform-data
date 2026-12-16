# Randomizing Execution Order to Detect Inter-Test Dependencies

A reliable test suite must produce the same result when test collection or execution order changes, provided each test runs with the same input conditions. If a test only succeeds after another test has created data, initialized global variables, or cleaned up resources, the suite contains an **implicit execution-order dependency**. These dependencies are often hidden when every run uses the default order.

Randomizing execution order is a technique for proactively changing test order to uncover such implicit assumptions. This technique checks test independence, data isolation quality, and result reproducibility during suite operations. It is especially useful before enabling parallel execution or when a failure only appears in CI.

## 1. What Is an Inter-Test Dependency?

A test has an order dependency when its outcome depends on another test having run before it. The dependency can reside in process memory, persisted data, environment configuration, or external resources.

The following example uses a module-scoped list. The test that adds an item mutates the shared list; the test asserting an empty cart only passes when it runs before the add-item test.

```python
# cart_tests.py — buggy example
cart_items = []

def test_add_item():
    cart_items.append("book")
    assert cart_items == ["book"]

def test_cart_starts_empty():
    assert cart_items == []
```

With the default order `test_cart_starts_empty` followed by `test_add_item`, both tests can pass. When the order is reversed, `test_cart_starts_empty` fails because of leftover state from the preceding test. The bug lies in two tests sharing mutable state, not in the order-shuffling algorithm.

The fix is to create fresh state for each test:

```python
import pytest

@pytest.fixture
def cart_items():
    return []

def test_add_item(cart_items):
    cart_items.append("book")
    assert cart_items == ["book"]

def test_cart_starts_empty(cart_items):
    assert cart_items == []
```

The fixture defaults to `function` scope, so each test receives a new list. For persisted data or resources, apply the same principle via transaction rollback, separate namespaces, or reliable cleanup.

## 2. Common Sources of Order Dependency

| Shared state source | Symptom when order is shuffled | Remediation approach |
| --- | --- | --- |
| Global variables, singletons, static fields, or in-process caches | A test reads values left behind by a previous test | Initialize state per test; provide an explicit reset API if fresh creation is not possible |
| Database records or shared seed data | Tests encounter duplicate records, modified data, or missing initial data | Use transaction rollback, per-test unique data keys, or fixtures that create and delete data |
| Files, directories, object storage, or queues | Tests read stale files, receive stale messages, or overwrite another test's output | Use temporary directories and unique resource names; delete resources after the test |
| Environment variables, process config, or working directory | A test inherits configuration from a previous test | Save original values, configure in setup, and restore in teardown |
| Shared servers, ports, accounts, or services | A test depends on an already-started service or logged-in session | Provision resources per test, allocate dynamic ports, and close connections after use |
| Clocks, random numbers, or time-dependent data | Results vary with time or RNG state | Inject controlled clocks/seeds and log input values |
| Fixture or hook initialization order | A test only works after an undeclared hook | Declare dependencies explicitly in fixtures or setup; avoid relying on accidental order |

Not all ordering means the same thing. A business scenario with mandatory sequential steps—such as creating an order and then paying for it—may require that sequence. In that case, those steps belong within the same integration test or an explicitly declared workflow. Another independent test must not implicitly rely on that workflow having run beforehand.

## 3. A Reproducible Order-Randomization Process

### Step 1: Establish a Baseline Run

Before changing the order, run the suite in a clean environment with the current configuration. Record the commit, runtime version, dependencies, configuration, dataset or snapshot, results, and duration. If the suite already fails in the standard order, fix the baseline failures first to avoid confusing pre-existing bugs with order-induced failures.

Define the scope to inspect: the full suite, a package, a test class, or a group of tests sharing a resource. Starting with a small scope makes tracing state leaks easier; then expand to uncover dependencies across groups.

### Step 2: Shuffle Order in a Sequential Process

Run tests in randomized order while remaining sequential. This isolates leftover-state issues between tests without introducing variables from concurrent resource contention.

With Python and pytest, you can use the `pytest-randomly` plugin:

```bash
python -m pip install pytest-randomly
pytest --randomly-seed=20261211 -vv
```

Replace `20261211` with the seed for the check. The plugin reorders tests and uses the seed so the run can be reproduced. When a seed exposes a failure, re-run that exact seed with the same commit, dependencies, and input data:

```bash
pytest --randomly-seed=20261211 -vv
```

If the project uses another framework, choose the random-order mechanism supported by that framework or plugin. Check documentation for the exact version in use to understand the shuffled scope (method, class, module, or full suite) and how the seed is recorded. Do not write a custom shuffler that alters execution order without complete runner reporting.

### Step 3: Try Multiple Seeds and Preserve Traces

One seed tests only one permutation. Run multiple seeds to increase the chance of placing dependent tests in different relative positions. You can start with one or a few fixed seeds on pull requests and expand to many seeds in nightly schedules. Balance seed count against suite duration; scale gradually based on runtime and actual defect detection rates.

Each run should record at least:

- Commit and branch under test.
- Framework version, runtime, runner OS, and dependency lockfile.
- Seed, random-order scope, and actual execution order if provided by the runner.
- Environment configuration, container/image version tags, and data snapshot identifier.
- Per-test outcomes, logs, stack traces, reports, and execution timestamp.

A seed without the corresponding commit or data may be insufficient to reproduce a failure. For tests depending on external services, also record the endpoint/environment, service version, and relevant test data identifiers.

### Step 4: Distinguish Order Dependencies from Concurrency Bugs

If a failure appears in a sequential randomized run, the prime suspects are state leaked between tests or incomplete setup/teardown. If it only fails when running in parallel, also investigate race conditions, shared resources, connection limits, and data naming collisions. A suite can contain both types of issues.

Only after sequential verification should you re-run with your standard parallel configuration. Comparing results helps determine whether the failure originates from order, concurrent execution, or a combination of both.

## 4. Tracing an Order-Induced Failure

When a seed causes the suite to fail, keep the seed and environment intact before attempting a fix. Proceed step by step:

1. **Run the failing test alone in a clean process.** If it still fails, the cause likely lies in the test itself, its configuration, or its input data. If it passes, state from an earlier test likely affected it.
2. **Re-run the full suite with the exact seed.** Confirm the failure reproduces consistently and save the list of tests preceding the failing test.
3. **Narrow the preceding test group.** Run the failing test after small subsets or progressively trim the order prefix to find the first test that alters state. You can bisect the group if the suite is large enough and the failure reproduces reliably.
4. **Inspect shared resources.** Compare database, files, caches, environment variables, queues, and service state before and after the suspected group.
5. **Verify the fix with multiple seeds.** Re-run the failing seed to prove the old failure is gone, then run additional seeds to verify the test does not merely happen to fit a new order.

Common observations:

| Observation | Possibility to check |
| --- | --- |
| Test fails when run alone | The test's own assertions, setup, data, or configuration |
| Test passes alone but fails after a specific test | Shared state or teardown of the preceding test |
| Same seed, same environment, but passes sometimes and fails others | Nondeterminism, race conditions, timing, or external services |
| Passes in sequential random order, fails in parallel | Resource contention or lack of isolation between workers |
| Failure only appears in CI | Environment differences, collection order, leftover data, or runner config |

Do not simply re-run a failing test until it passes. Preserve the initial failing run and prove that the failure condition has been eliminated.

## 5. Fixing Dependencies at the Root

Choose the remediation according to the resource lifecycle:

- **In-memory state:** create fresh objects per test; use function-scoped fixtures; restore global or static state in teardown if the design cannot be changed.
- **Database:** create separate data with unique keys per test; use transactions and rollback where appropriate; avoid depending on seed order or fixed auto-increment IDs.
- **Files and directories:** use separate temporary directories; name outputs per test; close file handles and clean up data even when assertions fail.
- **Configuration and environment:** set configuration directly within the test/fixture; save and restore old values; avoid altering process-wide config without cleanup.
- **Services and connections:** initialize servers or clients in fixtures with explicit lifecycles; close sockets, connections, and consumers; use dynamic ports to avoid collisions.
- **Time and randomness:** inject clocks and random generators; pass seeds as inputs; do not depend on system wall time or implicit seeds.

Setup and teardown must remain safe when a test fails mid-execution. Place cleanup in `finally` blocks, fixture teardowns, or equivalent framework hooks so resources are still released when an assertion throws. For expensive resources, module- or session-scoped fixtures may be used, provided you prove tests do not mutate state relied upon by other tests.

If a test genuinely requires the outcome of a preceding step, express the sequence within the same test or create a fixture/workflow with an explicit dependency. Do not use order-enforcing markers across the suite to hide isolation bugs; doing so couples results to runner configuration and degrades parallelizability.

## 6. Integrating Order Randomization into CI/CD

A practical workflow can combine three layers:

| Trigger | How to run | Purpose |
| --- | --- | --- |
| Every pull request | Standard suite plus one or a few fixed seeds | Fast feedback, reproducible from CI logs |
| Scheduled (e.g., nightly) | Multiple seeds, optionally expanding suite scope | Explore more permutations without slowing every PR |
| On failure | Re-run the saved seed and order on an equivalent environment | Verify root cause and fix |

An example CI job command can accept a seed from a configuration variable:

```bash
TEST_ORDER_SEED="${TEST_ORDER_SEED:-20261211}"
pytest --randomly-seed="$TEST_ORDER_SEED" \
  --junitxml="test-results.xml" -vv
```

The job must print the seed to logs and save reports alongside run artifacts. If a seed is auto-generated, log the actual value rather than only noting that tests ran in random order. When retrying, preserve the exact seed and key inputs; a retry with a new seed does not reproduce the same condition.

Do not let a failing random run automatically retry and report green without preserving the first failure. Retries can help classify intermittent issues, but the initial result must be kept for investigation. Track failure rates by seed, test, runner, and environment to spot groups of tests that frequently cause noise.

## 7. Completion Criteria

Order-randomization verification can be considered complete when:

- The suite passes in the standard order and across representative seeds in the recorded environment.
- Tests can run independently or explicitly declare multi-step workflows.
- Data, files, configuration, and shared resources are initialized, isolated, and cleaned up under defined lifecycles.
- Detected failures have sufficient seeds, commits, logs, and reports to reproduce; fixes are verified against the failing seed and additional seeds.
- CI retains evidence from failing runs and provides a way to re-run under identical conditions.

Randomizing order does not prove complete test independence: the number of permutations can be huge, and some dependencies only surface with specific data or environments. Therefore, combine random order with fixture audits, shared-resource reviews, controlled parallel execution, and CI failure tracking. The goal is for every test to have explicit inputs, state, and outcomes so execution order never becomes a hidden condition of test quality.
