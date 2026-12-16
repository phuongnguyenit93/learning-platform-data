# Ensuring Sufficient Data When Tests Run in Parallel or Retry

A test suite may run reliably when executed sequentially on a local machine yet fail once CI splits tests across multiple workers or retries a failed job. Frequently the cause lies not in assertions but in data: two tests modify the same record, data was altered by an earlier run, fixtures build incomplete data, or cleanup deletes a resource another worker is actively using.

Ensuring sufficient data means every test has the exact data and state needed to verify its objective, can execute concurrently with other tests when permitted, and can be re-run under equivalent conditions. Teams must govern data by **ownership, usage scope, lifecycle, and reproducibility**. Data must be prepared cleanly before tests start and cleaned up strictly within the scope each test actually owns.

## 1. What Makes Test Data Sufficient?

Sufficient test data is not just having enough rows. It must satisfy these criteria:

- **Complete:** includes required entities, relationships, states, and permissions for the test case.
- **Correct initial state:** data sits in the expected precondition state, such as a `PENDING` order or verified account.
- **Independent:** tests create or receive private data without depending on prior tests.
- **Reproducible:** the same fixture or seed version produces an equivalent state on rerun.
- **Concurrency-safe:** tests do not unintentionally overwrite, delete, or lock one another's data.
- **Traceable:** clear attribution of which test run, worker, or test case created the data.
- **Cleanable:** clear distinction between resources retained for investigation and resources safe to delete.

For example, a payment test needs a valid customer, an order with sellable items, a payable amount, and a supported payment method. Creating an empty order or reusing an order paid by an earlier test violates preconditions. If two workers pay the same order concurrently, outcomes depend on which worker updates state first.

## 2. Classifying Data by Scope and Ownership

Before designing fixtures, distinguish baseline data from mutable data. This classification determines what can be shared and what must be provisioned privately.

| Data type | Characteristics | Suitable usage pattern |
|---|---|---|
| Reference data | Stable catalogs or codes, e.g., countries, currencies, status codes | Shareable if read-only and versioned |
| Seed data | Baseline data loaded during environment initialization | Usable across many tests if not modified unexpectedly |
| Per-test fixture | Data created exclusively for one test case | Fits mutable data or controlled business states |
| Per-worker dataset | Dataset dedicated to a single worker or shard | Reduces contention when tests inside one worker share resources |
| Per-run namespace | Data space tied to one Test Run ID | Isolates data across concurrent runs |
| Snapshot | Point-in-time copy of state | Fast environment initialization or reproducing known bugs |
| External test resource | Sandbox accounts, mailboxes, buckets, or externally managed resources | Requires separate identification, access limits, and cleanup workflows |

Every mutable record or resource should have an explicit owner—whether a test case, fixture, worker, or test run. Cleanup may delete only resources managed by that owner. Shared baseline data should be protected with read-only permissions when tests do not need to mutate it.

### 2.1. Defining a Test Data Contract

For each test case, specify minimal input data and required state. A data contract may include:

- Entity IDs and mandatory relationships.
- Required fields, valid values, and business constraints.
- Initial state and transitions the test will trigger.
- Roles, permissions, or owning principals.
- Required record counts or payload sizes.
- Uniqueness scope—global, per-tenant, or per-run.
- Data source, fixture/seed version, and recreation procedure.
- Terminal conditions and cleanup method.

For example, an order cancellation test requires an order in a cancellable state, owned by a customer accessible to the test, unpaid, and untouched by other tests. Documenting these conditions helps fixtures build accurate data and helps investigators separate setup errors from functional defects.

### 2.2. Sufficient Data for Test Objectives

Do not construct one oversized dataset for every test. Create only the volume and complexity needed for the objective. A pricing calculation test may need just a few deliberately chosen items, whereas load or pagination tests require high volumes and realistic value distributions.

For high-volume tests, record record counts, payload sizes, value distributions, and generation methods. Pagination tests need enough rows to cross page boundaries; size-limit tests need payloads right below or above defined thresholds. Data must establish the exact conditions under verification.

## 3. Isolating Data During Parallel Execution

Parallel execution shortens feedback loops yet exposes hidden shared-state assumptions. When multiple tests write to the same resource, completion order shifts and outcomes become flaky.

### 3.1. Using a Dedicated Namespace per Run

Derive a namespace from the Test Run ID or a unique random identifier, then apply that namespace across data keys, filenames, queues, bucket prefixes, or test tenants. Example:

```text
test_run_id = tr-6d5f9f72
namespace   = qa-tr-6d5f9f72
email       = user+qa-tr-6d5f9f72-<case-id>@example.test
object_key  = qa-tr-6d5f9f72/<worker-id>/<file-name>
queue       = qa-tr-6d5f9f72-orders
```

These values illustrate naming conventions only. Never embed real emails, customer names, or personal data in namespaces. If systems impose key length or character limits, normalize IDs before use.

Run-level namespaces separate campaigns. When multiple workers inside the same run can still mutate shared entities, add worker or test-case scoping.

### 3.2. Provisioning Private Data per Test or Worker

Three common isolation levels:

1. **Per-test:** each test gets dedicated records or resources. Best when tests mutate business state.
2. **Per-worker:** a worker receives its own dataset or schema, reused sequentially by tests within that worker. Reduces creation cost, though it forbids concurrent mutations within the same worker.
3. **Per-run:** all workers in a run share a read-only environment or baseline dataset while partitioning mutable data separately.

Select isolation levels based on runner execution models and data mutability. If a runner executes tests concurrently inside one worker, per-worker isolation is insufficient; use per-test isolation or locks on exclusive resources.

### 3.3. Generating Traceable Unique Keys

Avoid fixed names like `test-user-1` or `order-001` in shared environments. Use UUIDs, Test Run IDs combined with worker/test IDs, or dedicated ID allocators. Keys must satisfy uniqueness constraints without leaking sensitive data.

Python example:

```python
from uuid import uuid4

def unique_test_key(test_run_id: str, worker_id: str, case_id: str) -> str:
    suffix = uuid4().hex[:12]
    return f"{test_run_id}-{worker_id}-{case_id}-{suffix}"
```

UUIDs prevent collisions, while run/worker/case segments preserve traceability. If a retry needs to recreate the exact same ID, save the ID or use a deterministic idempotency key per attempt policy; do not regenerate randomly and expect the system to recognize it as the same resource.

### 3.4. Read-Only Data and Exclusive Resources

Reference data can be read concurrently by many tests when protected against mutation. If a test must modify baseline data, create a private copy or mutable fixture.

Some resources cannot be cloned easily, such as physical devices, rate-limited mailboxes, session-capped sandbox accounts, or low-quota tenants. For these, use pools or time-bounded leases, narrowly scoped locks, and release on test completion. Locks need timeouts and reclamation rules when workers crash so resources are not held forever.

Serialize only tests genuinely contending for exclusive resources. Never serialize an entire suite to mask poorly designed shared data.

## 4. Designing Safe Re-Runnable Setup

Setup runs repeatedly during CI retries, manual reruns, or job restarts after infrastructure faults. Setup must therefore be idempotent: re-running must not leave invalid state, duplicate records, or unwanted side effects.

### 4.1. Idempotency in Data Creation

Idempotent creation identifies resources belonging to the attempt and handles pre-existing states predictably. Use idempotency keys or unique business keys. However, never apply `upsert` blindly: updating an existing row can overwrite state another test actively relies on.

Guiding principles:

- For a new attempt, create a fresh resource with a new key.
- When recovering the same attempt after an infrastructure failure, look up by the saved idempotency key to avoid duplicate creation.
- If a resource exists with unexpected state, verify ownership and decide between controlled reset or failing setup.
- Never alter shared reference data merely to simplify a single test's setup.

### 4.2. Separating Setup from the Behavior Under Test

Fixtures should establish input preconditions without executing the exact behavior the test is meant to verify. For example, an account registration test must exercise the registration flow itself, while a payment test may pre-stage a customer and order using helper APIs or factories.

If setup writes directly to the database, ensure it does not bypass constraints the test intends to verify. Migration tests should not use fixtures that build the target schema via an alternate path; authorization tests should not set up with an elevated account and conclude regular user flows work.

### 4.3. Separating Run State from Attempt State

A Test Run ID represents the orchestrated campaign; an Attempt ID represents one concrete execution. On retry, decide which data stays, which gets recreated, and which must be reset.

| Retry scenario | Data handling |
|---|---|
| Setup created no resources yet | Re-run setup and record a new attempt |
| Setup created partial data before interruption | Locate resources via namespace/idempotency key; complete or clean up partial state |
| Test already mutated business state | Create fresh data for the new attempt or reset via controlled process |
| Test called external services with side effects | Use idempotency keys or sandbox resets; never blindly replay unsafe calls |
| Test only reads immutable data | May reuse the same dataset after verifying it remains unchanged |

Never retry using an already-paid order, revoked token, or locked account when the test expects initial state. Recreate initial state or restore from an explicitly versioned snapshot.

## 5. Managing Fixture Lifecycles and Cleanup

Fixtures are a primary mechanism for staging and reclaiming data. Choose scopes aligned with isolation needs and data lifetimes.

### 5.1. Choosing Scope

| Scope | Typical lifecycle | Use when |
|---|---|---|
| Function/test | Created and cleaned up per test case | Mutable data or tests needing independent state |
| Class/suite | Shared within a group of related tests | Expensive data that is controlled and free of conflicting mutations |
| Module/package | Shared across a test module | Read-only shared resources or sequentially coordinated state |
| Session/worker | Lives for one process or worker | Large seeds, ephemeral services, or safely shareable baseline fixtures |
| Run/environment | Lives for the full test run | Databases, namespaces, sandboxes, or integration environments |

Broader scopes lower setup overhead yet increase state-leak risk. Mutable data generally warrants narrow scopes. Read-only baseline data can take broad scopes when protected and versioned.

### 5.2. Ownership-Based Cleanup

Cleanup must know precisely which resources the current fixture created. Delete selectively via created-ID lists, namespaces, or owner tags. Avoid unfiltered `DELETE` statements, full-bucket wipes, or full-cache flushes when multiple workers share an environment.

Cleanup should be idempotent: if a resource was already deleted or never created, cleanup still exits safely per convention. Log resources that failed cleanup so an independent sweeper can reclaim them later.

### 5.3. Handling Teardown When Tests Abort

Teardown may be skipped if processes are killed, runners disconnect, or pipelines are cancelled. Do not rely solely on post-test hooks to reclaim every resource. Combine:

- TTLs or leases on temporary resources.
- Ownership tags containing Test Run ID and creation timestamp.
- A janitor job sweeping expired resources under safety rules.
- Manifests logging created resources and cleanup status.
- Preservation workflows when retaining data for defect investigation.

Janitor jobs must check status and ownership before deleting. Never delete resources solely because a name has a `test` prefix; confirm it belongs to a test environment and has expired.

## 6. Ensuring Determinism and Reproducibility

A rerun must start from predictable data. Random values, current wall-clock time, non-deterministic query ordering, or changing external data can alter results even with unchanged source code.

### 6.1. Seeding Random Data

When tests generate random data, store the seed and generation algorithm in metadata. On failure, reuse the seed to reproduce. Avoid sharing one fixed seed across all workers if doing so causes identical keys or mutable collisions; derive per-worker seeds from Test Run ID and worker ID.

### 6.2. Controlling Time

Tests involving expirations, billing cycles, schedules, or timezones should use mock clocks or fixed timestamps where appropriate. Avoid depending directly on execution wall-clock time unless testing the system clock itself. Record timezone and locale in manifests.

### 6.3. Controlling Ordering and Consistency

When tests expect ordered results, queries must specify explicit ordering. Never rely on natural database order or filesystem order. For asynchronously updated data, wait on bounded conditions with timeouts rather than fixed sleeps.

### 6.4. Versioning Input Data

Seeds, fixture files, snapshots, schemas, and generators require versions or commit references. On test failure, record versions alongside the Test Run ID. When datasets update, subsequent runs must record the new revision to prevent invalid comparisons across differing input states.

## 7. Provisioning Sufficient Capacity for CI and Parallel Workers

As worker counts scale up, data and resource demand scales accordingly. Estimate required records, namespaces, accounts, and services ahead of time to avoid mid-run exhaustion.

### 7.1. Estimating Data Demand

For each test group, estimate:

- Maximum tests running concurrently.
- Fixtures created per test and their lifetime.
- Exclusive accounts, tenants, orders, or pooled resources needed.
- Database, object storage, queue, and log capacity.
- Sandbox or external service quota limits.
- Setup and cleanup duration relative to test execution time.

If each test creates an average of `d` records and up to `w` tests run concurrently, minimum transient data volume starts around `d × w`, plus baseline data, retry overlap, and resources lingering due to slow cleanup. Treat this as a rough estimate; refine with actual metrics and account for relational row amplification.

### 7.2. Staging Data Before Launching Workers

Pipelines can provision namespaces, databases, or accounts before launching the suite. Readiness checks should verify not only that services are healthy, but also that data quotas are sufficient. If data provisioning falls short, block dependent tests and report the cause rather than letting individual tests fail on missing fixtures.

### 7.3. Distributing Data Across Shards

When sharding tests, partition data per worker or generate data on demand per test. Avoid splitting by fixed ID ranges if rows can be added or deleted between runs. Use stable per-shard namespaces within a run or orchestrator-assigned mappings saved for traceability.

When a large dataset is shared read-only, prepare it once and mount or clone it via supported infrastructure. When workers perform writes, provide dedicated copies, schemas, or isolated write zones. Snapshots or clones must be versioned and verified ready before tests start.

## 8. Managing External Data and Sensitive Data

Tests may create sandbox accounts, send emails, create payment intents, or write objects to external services. These side effects require separate handling because database transaction rollbacks cannot undo them.

- Use approved sandboxes or fake endpoints.
- Provision isolated recipients, customers, or resources per test run where providers allow.
- Use idempotency keys for creation or payment requests that may be retried.
- Record external resource IDs in manifests for traceability and cleanup.
- Never retry side-effecting operations without knowing whether the prior call succeeded.
- Configure send caps, quotas, and cleanup aligned with provider policies.

Never use production data directly without formal approval and safeguards. When production-derived data is needed, minimize fields, anonymize or pseudonymize per policy, assess re-identification risk, and restrict access. Never include personal details or secrets in test logs, resource names, or IDs.

## 9. Detecting and Resolving Data Contention Failures

Failures surfacing only under parallel execution often manifest as duplicate keys, deadlocks, stale states, missing records, assertions reading another test's data, or cleanup deleting active resources.

Investigation steps:

1. Collect Test Run ID, Execution/Worker ID, Test Case ID, and Attempt ID.
2. Identify the contended key or resource and all tests accessing it concurrently.
3. Inspect owner tags, namespaces, transaction boundaries, and setup/cleanup timing.
4. Compare pre- and post-test data; retain snapshots or audit logs if needed.
5. Re-run each test in isolation to check whether the bug depends on concurrency.
6. Run a small controlled concurrent batch to reproduce the race condition.
7. Fix ownership or synchronization, then re-verify both isolated and parallel runs.

Resist fixing contention by immediately adding sleeps or retrying assertions. If two tests share one mutable record, waits merely alter collision probabilities without fixing the design flaw.

### 9.1. Distinguishing Data Shortages from Product Defects

If a fixture fails to create data because the environment hit quota or a seed service was unready, the test lacks preconditions to judge product functionality. Record it as `blocked` or a setup error per convention. If inputs satisfied the contract yet the application behaved wrongly, record `failed` and investigate/file a defect.

If data was altered by another test, determine which test owns the resource and which operation mutated it. Do not reflexively label the whole suite flaky; document ownership and evidence to eliminate the source of contention.

## 10. Example Parallel- and Retry-Safe Fixture

The example below uses pytest and an API test client. The fixture creates a customer with a test-unique key, tracks its ID for cleanup, and avoids sharing records across workers.

```python
import os
from uuid import uuid4
import pytest

@pytest.fixture
def test_customer(api_client, request):
    run_id = os.environ["TEST_RUN_ID"]
    worker_id = os.getenv("PYTEST_XDIST_WORKER", "worker-0")
    case_key = request.node.nodeid.replace("/", "_").replace("::", "_")
    unique_key = f"{run_id}-{worker_id}-{case_key}-{uuid4().hex[:10]}"

    customer = api_client.create_customer(
        external_key=unique_key,
        email=f"{unique_key}@example.test",
        status="ACTIVE",
    )

    try:
        yield customer
    finally:
        api_client.delete_customer_if_owned(
            customer_id=customer.id,
            external_key=unique_key,
        )

def test_customer_can_view_own_profile(api_client, test_customer):
    response = api_client.get_customer(test_customer.id)
    assert response.status_code == 200
    assert response.json["id"] == test_customer.id
```

This illustrates a private-data fixture. `delete_customer_if_owned` is a placeholder API name for ownership-checked cleanup; projects must implement an equivalent mechanism. If a runner retries the same test and needs to retain the previous attempt's exact resource, store the external key in execution metadata instead of generating an untracked UUID. If retries require clean state, generate a new key and safely clean up prior resources.

### 10.1. Example: Attempt-Scoped Idempotent Data Creation

For setup steps prone to interruption, persist a stable idempotency key per attempt. The data creation service can return the existing resource for that key instead of inserting a duplicate. Pseudocode:

```python
def ensure_test_order(api_client, idempotency_key, customer_id):
    existing = api_client.find_by_idempotency_key(idempotency_key)
    if existing is not None:
        if existing.customer_id != customer_id:
            raise ValueError("Idempotency key belongs to another customer")
        return existing

    return api_client.create_order(
        customer_id=customer_id,
        status="PENDING",
        idempotency_key=idempotency_key,
    )
```

This illustrates the contract required at the API or data layer. Lookup-and-create must be protected server-side by a unique constraint or atomic operation; merely calling `find` then `create` from the client still races if two workers use the same key concurrently.

## 11. Monitoring Test Data Health

To verify data meets suite demand, track operational metrics:

- Rate of tests marked `blocked` or failing setup due to missing data.
- Counts of duplicate keys, deadlocks, timeouts, or collisions per worker.
- Fixture creation time and cleanup time.
- Temporary resources surviving after test run completion.
- Database, bucket, queue sizes, and row counts per namespace.
- Retry success rate after data reset.
- Number of tests relying on shared mutable data or other tests.
- Age and revision of seeds, fixtures, snapshots, and generators.

Break metrics down by suite, environment, and data type. Slow cleanup can let old namespaces accumulate, exhausting quotas and blocking later tests. High duplicate-key rates signal keys shared across workers.

## 12. Common Pitfalls and Prevention

| Pitfall | Consequence | Prevention |
|---|---|---|
| Multiple tests sharing one mutable record | Results depend on order and concurrency | Provision per-test data or use narrowly scoped locks |
| Hardcoded IDs in shared environments | Duplicate keys or cross-test overwrites | Use run/worker/case namespaces and unique keys |
| Retrying against mutated data | Test fails to start from expected precondition | Create fresh data or perform controlled reset per attempt policy |
| Non-idempotent setup | Retries create duplicate rows or repeated side effects | Use idempotency keys, unique constraints, and ownership checks |
| Overly broad cleanup criteria | Deletes another worker's data | Clean up strictly by ID and current fixture owner tags |
| Cleaning up only in teardown | Resources leak when runners are killed | Combine TTLs, leases, and ownership-verified janitors |
| Overly broad fixture scopes for mutable data | State leaks between tests | Choose narrow scopes or isolate mutable records |
| Unanonymized production data | Leaks sensitive details in environments and artifacts | Use synthetic data or approved protected data |
| Adding sleeps when hitting races | Bug remains latent and hard to reproduce | Fix ownership, transactions, and synchronization points |
| Omitting dataset versions or random seeds | Failures cannot be reproduced | Record revisions, seeds, and run manifests |

## 13. Pre-Flight Checklist for Parallel Runs and Retries

- [ ] Every test has an explicit data contract and initial state.
- [ ] Shared baseline data is read-only protected and versioned.
- [ ] Mutable data has an explicit owner and scope.
- [ ] Data namespaces derive from Test Run IDs or suitable unique keys.
- [ ] Workers/tests have private resources when running concurrently.
- [ ] Exclusive resources are allocated via pools/leases/locks with timeouts.
- [ ] Setup is safe to re-run and uses idempotency keys where needed.
- [ ] Retries define explicit policies for keeping, resetting, or recreating data.
- [ ] Fixture scopes match data lifecycles.
- [ ] Cleanup deletes only resources owned by the current test.
- [ ] TTLs or reclamation jobs exist for resources left by abrupt runner termination.
- [ ] Random seeds, clocks, timezones, and dataset revisions are saved when relevant.
- [ ] Capacity and quotas are estimated for concurrent worker counts.
- [ ] External data uses sandboxes with proper idempotency and cleanup.
- [ ] Sensitive data is synthesized, anonymized, or access-controlled.
- [ ] Reports distinguish setup/`blocked` failures from product behavior failures.

When data has explicit ownership, proper scope isolation, and reproducibility from versioned fixtures or seeds, test suites remain stable under parallel execution and retries. Recording namespaces, attempt IDs, dataset revisions, and cleanup status enables teams to reproduce failures, eliminate data contention, and keep CI/CD results traceable.
