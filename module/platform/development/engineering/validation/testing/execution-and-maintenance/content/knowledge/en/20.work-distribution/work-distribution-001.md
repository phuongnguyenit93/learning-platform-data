# Sharding a Suite by Layer, Group, or Data

As a test suite grows, running all tests may exceed the feedback time the team wants. One way to handle this is to split the suite into smaller parts called *shards*, then run the shards concurrently across multiple jobs or runners. Each shard is responsible for a defined set of tests; once all shards complete, the system aggregates the results to determine the status of the test run.

There are three common splitting approaches: splitting by test layer such as unit, integration, and end-to-end; splitting by functional group or component; and splitting by data or test case identifier. The right splitting approach depends on the suite structure, test duration, level of independence, shared data, and CI/CD capabilities. The goal is not merely to create many jobs, but to shorten completion time while keeping results complete, stable, and traceable.

## 1. What Is a Shard and How Does It Differ from a Worker?

A shard is a logical partition of the test set. A pipeline can create multiple jobs, with each job receiving one shard. Within a job, the test runner can also use multiple workers to execute that shard's tests.

| Concept | Scope | Example |
|---|---|---|
| Test suite | The entire set of tests to be executed | 1,200 tests for the product |
| Shard | A portion of tests assigned to one job or runner | Shard 0 runs 300 tests, shard 1 runs 300 tests |
| Worker | An execution process or thread inside one test runner invocation | Shard 0's job uses 4 workers |
| Matrix job | A job created by CI according to matrix values | 3 jobs corresponding to unit, integration, and e2e |

For example, a suite with 900 tests can be split into 3 shards of about 300 tests each, and then each job uses 2 workers. In that case, there are 3 CI jobs and 6 workers in total. Having the same number of tests does not necessarily result in the same runtime because each test has a different duration.

Job-level sharding is suitable when tests need to run across multiple machines, containers, or independent environments. Worker-based distribution is suitable when you want a single test runner to coordinate tests within the same job. Both can be combined, but the total number of processes must be controlled so as not to overload the database, test services, or runners.

## 2. Choosing a Sharding Strategy

Before choosing a technique, identify the primary goal: fast feedback for PRs, increasing test coverage, limiting load on a shared environment, or running a large suite in parallel. The three strategies below solve different problems.

| Strategy | How to Split | Suitable When | Risks to Manage |
|---|---|---|---|
| By test layer | Unit, integration, API, UI, or end-to-end | Layers have different environment requirements, durations, and frequencies | One layer may be much larger than the others |
| By functional group | Component, domain, service, package, or business group | Ownership and failures need to be isolated by product area | Groups have unbalanced sizes and durations |
| By data or test case | ID, tenant, partition key, parameter set, or stable hash | Many tests share the same structure but run on independent datasets | Data may be duplicated, missing, or skewed in distribution |

There is no rule forcing you to pick only one dimension. You can split by layer first, then split the integration layer into shards by duration; or split large data-driven tests by hash within the API group. However, each test must have a clear assignment rule to avoid duplicate runs or omissions.

## 3. Splitting by Test Layer

Test layers typically differ in speed, environment reliability, and the types of defects they detect. Unit tests usually run fast with few dependencies; integration tests require a database, queue, or supporting services; end-to-end tests require a deployed application and can take much longer.

One way to organize this is to attach a marker to each layer. For example, with pytest:

```ini
# pytest.ini
[pytest]
markers =
    unit: unit tests
    integration: integration tests
    e2e: end-to-end tests
```

Each test is tagged with the appropriate marker:

```python
import pytest

@pytest.mark.unit
def test_calculate_total():
    assert calculate_total([10, 20]) == 30

@pytest.mark.integration
def test_order_is_saved(repository):
    order = create_order(repository, items=["book"])
    assert repository.get_order(order.id) == order

@pytest.mark.e2e
def test_customer_can_complete_checkout(browser):
    # Execute the checkout flow through the application UI
    ...
```

Each layer can be run separately:

```bash
pytest -m unit
pytest -m integration
pytest -m e2e
```

In CI, a matrix can create one job per layer:

```yaml
strategy:
  fail-fast: false
  matrix:
    test-layer: [unit, integration, e2e]

steps:
  - name: Run test layer
    run: pytest -m "${{ matrix.test-layer }}"
```

This is an example of the job configuration portion; a real workflow still needs to check out the code, install dependencies, and prepare the corresponding services. If integration tests need a database while e2e tests need a browser and a running application, configure separate environments per layer instead of installing every service for all jobs.

**Advantages:** easy to understand, easy to assign ownership, able to select scope based on change risk, and able to apply different policies to each layer. Unit tests can run on every PR; a broad e2e suite can run on the main branch or on a schedule.

**Limitations:** test layers are often unbalanced. For example, unit tests may finish in a few minutes while e2e tests take tens of minutes. If each layer has only one job, adding runners does not automatically balance runtime across layers. In that case, a long layer can be split further into multiple sub-shards.

A test can carry multiple markers—for instance, being both integration and belonging to the payments group. If sharding by layer, specify which layer marker determines assignment. Do not use overlapping selectors that cause the same test to run in multiple jobs unintentionally.

## 4. Splitting by Functional Group or Component

Splitting by group ties results to the product structure and responsible teams. A group can be a service, package, business domain, module, API, or user flow. For example, an e-commerce platform has catalog, orders, payments, and identity groups.

With pytest, group markers can be used:

```ini
[pytest]
markers =
    catalog: catalog feature tests
    orders: order tests
    payments: payment tests
    identity: authentication and account tests
```

CI jobs run by group:

```bash
pytest -m catalog
pytest -m orders
pytest -m payments
pytest -m identity
```

Group splitting is useful when a development team owns a product area and needs to receive failure notifications directly. It also helps run the set of tests relevant to the changed code area. However, cross-component tests must be assigned intentionally. For example, a checkout flow may involve catalog, orders, and payments; do not attach all three group markers to that test and let three jobs run the same test. You can create a dedicated group such as `checkout_e2e` or designate one primary owning group.

To avoid unbalanced groups, track the duration of each group and subdivide overly large groups. A practical approach is to keep the domain-based structure for ease of management, then split long groups into shards based on test duration. Do not create too many small groups just to increase the job count: the overhead of provisioning runners, installing dependencies, and preparing environments may exceed the time saved.

## 5. Splitting by Data or Test Case

Splitting by data fits tests that share the same structure but run across many records, tenants, accounts, regions, configurations, or parameter sets. Instead of giving the entire dataset to every job, each shard receives a deterministic subset.

For example, a compatibility test suite needs to run across 1,000 product SKUs. You can partition the product IDs into 4 shards based on a stable hash function of the ID. Each shard receives roughly one quarter of the IDs, and the same ID is always assigned to the same shard as long as the shard count does not change.

```python
import hashlib

def shard_for(key: str, shard_count: int) -> int:
    if shard_count < 1:
        raise ValueError("shard_count must be greater than 0")

    digest = hashlib.sha256(key.encode("utf-8")).digest()
    stable_number = int.from_bytes(digest[:8], "big")
    return stable_number % shard_count

def select_cases(cases, shard_index: int, shard_count: int):
    if not 0 <= shard_index < shard_count:
        raise ValueError("shard_index is out of range")

    return [
        case for case in cases
        if shard_for(str(case["id"]), shard_count) == shard_index
    ]
```

Usage example:

```python
cases = load_product_cases()
my_cases = select_cases(cases, shard_index=1, shard_count=4)

for case in my_cases:
    verify_product(case)
```

SHA-256 hashing keeps assignment results stable across processes and runs given the same key, shard count, and algorithm. Do not use Python's default `hash()` function for sharding across multiple processes or runs because hash values for some data types can be randomized between processes.

With large datasets, verify three conditions:

1. **Completeness:** the union of all shards must cover the entire dataset to be tested.
2. **Non-duplication:** a test case or record must not run in multiple shards unintentionally.
3. **Balance:** the item count and processing cost across shards must not differ too widely.

Splitting by `hash(key) % N` can cause many records to change shards when changing the shard count from `N` to `N+1`. If you need to keep most mappings stable when scaling up or down, consider consistent hashing or partitioning data into a fixed number of buckets and assigning buckets to runners. Whichever method is chosen, version the partitioning rule so past results can be reproduced.

Do not split data solely by sequence index if the data can be ordered differently between runs. If using ID ranges, ensure the dataset cannot be missing items, mutated, or duplicated while the shards are running. For dynamic data, take a snapshot or pin a data version for the entire run.

## 6. Balancing Duration Across Shards

Splitting test counts evenly is a simple starting point, but it is suboptimal when durations vary. Suppose there are 8 tests, one taking 10 minutes and the other seven taking 1 minute each. Assigning 4 tests to each shard could produce one shard taking 13 minutes and the other taking only 4 minutes. The pipeline only finishes when the slowest shard finishes.

The balancing objective is to minimize the duration of the longest shard, commonly called the *makespan*. A useful approximation is to sort tests in descending order of duration and assign each next test to the shard that currently has the lowest total duration. This is a greedy heuristic; it does not guarantee a strictly optimal solution, but it is usually better than splitting evenly by count.

Duration data can come from CI history, JUnit XML reports, or test runners. When using historical data, you need to:

- Record durations by stable test ID, not just by file name.
- Separate environment startup time from test execution time when a fair comparison is needed.
- Use the median or a trimmed/winsorized mean to reduce the impact of an anomalous run.
- Update the data periodically because tests and dependencies can change duration.
- Account for tests with high duration variance and teardown steps.

Total pipeline time is not simply total test duration divided by shard count. It can be estimated as:

\[
T_{pipeline} \approx T_{setup} + \max(T_1, T_2, \ldots, T_n) + T_{aggregate}
\]

Where `T_setup` is the job preparation cost, `T_i` is the duration of the i-th shard, and `T_aggregate` is the result aggregation time. Creating too many shards can cause runner startup, dependency installation, and service connection overhead to increase total time.

Some tests have durations that depend on data or environment. Do not leave a long test permanently in its own shard while ignoring why it is slow. Determine whether it is a necessary heavy-load test, a test leaking resources, or a test that is flaky due to unstable waits.

## 7. Distributing Tests Within a Job

CI-level sharding and worker distribution inside a test runner are two different layers. For example, with pytest-xdist, `-n 4` spawns four workers in the same run. The `--dist` option controls how tests are grouped or distributed across workers:

```bash
# Distribute tests so workers pick up work as they become available
pytest -n 4 --dist=load

# Keep tests in the same file on the same worker
pytest -n 4 --dist=loadfile

# Keep tests in the same module or class by collection scope
pytest -n 4 --dist=loadscope
```

Specific modes depend on the pytest-xdist version. `loadfile` or `loadscope` can be useful when a group of tests shares file- or class-scoped fixtures. However, grouping tests onto the same worker does not automatically fix state dependencies; fixtures and data still need to be designed properly.

Dynamic worker distribution often helps balance duration within a job. Static sharding at the CI level helps isolate environments, run across multiple runners, or apply separate policies. When combining both, calculate total concurrency: 5 shards with 4 workers each can create 20 concurrent processes. The database or test services must be able to handle that load.

## 8. Ensuring Shard Independence and Reproducibility

A test suite can only be sharded reliably when tests do not depend on execution order or state created by another shard. Before enabling parallel runs, check the following dependencies:

- **Data:** each shard uses a separate tenant, schema, ID, or namespace; cleanup operations do not delete another shard's data.
- **Files:** temporary paths include the run ID and shard ID; do not write to a shared file without synchronization.
- **Ports and services:** use dynamic ports or dedicated resources; do not assume every runner can bind the same fixed port on one host.
- **Queues and caches:** use separate keys, reset in a controlled way, and do not consume another shard's messages.
- **Accounts:** avoid having multiple shards mutate the same account or the same session state.
- **Time and seeds:** record the seed, timezone, clock, and input data needed for reproduction.
- **Fixtures and teardown:** ensure cleanup runs when a test fails or a job is cancelled; have a mechanism to reclaim leftover resources.

If a group of tests genuinely must run in order, put them in the same shard and express that dependency in configuration. This is a limited workaround; in the long run, clarify setup/teardown so each test creates the state it needs. Do not create dependencies between shards because job completion order is not guaranteed.

To reproduce a run, record at least the commit SHA, workflow version, total shard count, partitioning algorithm, shard index, actual test list, seed, data version, and environment configuration. For duration-based splitting, save a snapshot of the duration history file used to compute the mapping.

## 9. Aggregating Results from Multiple Shards

When a suite is split, the success status of a single job is not enough to conclude that the entire suite passed. The aggregation pipeline must confirm that all required shards completed and that reports from every shard were collected.

The aggregation flow typically includes:

1. Each shard runs its assigned tests and produces its own report.
2. The job uploads reports, logs, and artifacts to storage with names containing the run ID and shard ID.
3. The aggregation job waits for all shards to finish and checks whether any shard is missing, cancelled, or failed to produce a report.
4. The combined report aggregates passed, failed, skipped, duration, and retry counts.
5. The pipeline returns a failed status if any test failed or any required shard did not complete according to policy.

Artifact names should be unique, for example `junit-run-<run-id>-shard-<index>.xml`. When aggregating JUnit XML, avoid overwriting files between shards. If two shards accidentally run the same test ID, the aggregation tool may double-count or skew metrics.

The aggregation job must run even when a shard fails so that evidence is still collected. In GitHub Actions, you can use `if: always()` on the artifact upload step or aggregation job, but you must inspect the status of all dependent jobs before returning the final result. `always()` does not mean ignoring shard failures.

Distinguish the following statuses in reports:

| Status | Meaning |
|---|---|
| Passed | The shard ran all assigned tests and had no test failures |
| Failed | One or more test failures or identified test errors occurred |
| Cancelled | The job was cancelled before completion |
| Missing | No results exist for a required shard |
| Infrastructure error | Tests could not be evaluated due to a runner, service, or environment failure |
| Skipped | The shard was skipped according to a known configuration condition |

Do not treat `Missing`, `Cancelled`, or `Infrastructure error` as `Passed`. If a shard is intentionally skipped, the report must state the condition and the scope of tests not executed.

## 10. Choosing Shard Count and Monitoring Effectiveness

The shard count should be based on duration, runner limits, environment cost, and the load capacity of supporting services. Start with a small number, measure each shard's duration, then scale up or down based on data.

Track these metrics:

- Time from trigger until all shards finish.
- Preparation time and execution time per shard.
- Spread between the fastest and slowest shard.
- CPU, memory, disk usage, and service connection counts.
- Shard failure rate due to tests, infrastructure, or timeouts.
- Rate of duplicate, missed, or unreported tests.
- Runner cost and CI queue wait time.

If pipeline time does not decrease when increasing the shard count, check whether the bottleneck is the CI queue, environment initialization, database, backend API, or one overly long shard. Increasing concurrency can overload shared services and make tests flakier. In that case, capping concurrent jobs or provisioning dedicated resources is often more effective.

When changing the shard count or partitioning algorithm, run a reconciliation check: the union of test lists from all shards must equal the expected test list; the intersection of any two shards must be empty if policy requires each test to run exactly once. You can keep a periodic full-suite run to detect bugs in the partitioning mechanism itself.

## 11. Sharding Implementation Checklist

- [ ] Defined the goal of splitting the suite and the test scope to run on each trigger.
- [ ] Each test has a clear assignment rule by layer, group, or data.
- [ ] Selectors do not overlap unintentionally and do not omit tests.
- [ ] Measured durations and balanced shards by execution cost.
- [ ] Data, files, ports, caches, and queues are isolated between shards.
- [ ] Controlled total jobs and workers to avoid overloading supporting services.
- [ ] Each shard stores logs, reports, and artifacts with unique identifiers.
- [ ] The aggregation job verifies that all required shards completed.
- [ ] Missing, cancelled, skipped, and infrastructure error states are distinguished from success.
- [ ] Saved commit, algorithm, shard count, shard index, test list, and seed for reproducibility.
- [ ] Have full-suite reconciliation runs or partition completeness checks.

## Conclusion

Splitting a suite into shards reduces wait times and scales testing capacity when tests are assigned properly. Splitting by layer fits differing environment requirements; splitting by group aligns results with components and owners; splitting by data fits suites repeated across many records or parameters. Whichever strategy is used, ensure every test is fully assigned, resources are isolated, durations are balanced, and results from all shards are aggregated. By recording partitioning rules alongside execution evidence, the team can reproduce failures and trust CI/CD status.
