# Per-Test, Per-Class, and Suite-Wide Shared Data

Test data directly impacts test independence, stability, and reproducibility. A single test can create its own data and delete it afterward; a group of tests within the same class can share prepared baseline data; and an entire suite can read a rarely changing reference dataset. Choosing an unsuitable data scope easily causes order-dependent failures, parallel execution conflicts, or slow tests caused by repeatedly rebuilding expensive resources.

**Per-test, per-class, and suite-wide data** describe the ownership scope and lifecycle of data during execution. The critical decision is not only when data is created, but also who is permitted to modify it, how state is restored, and whether other tests can observe those modifications.

## 1. Three Common Data Scopes

### Per-Test Data

**Per-test data** is created fresh or restored to its initial state for each test case. The test owns that data for the duration of its execution and must clean it up or roll it back upon completion.

For example, an order creation test creates its own customer, cart, and order; after assertions complete, a fixture deletes the data or rolls back the transaction. The next test creates a fresh dataset and does not depend on the previous test's outcome.

This scope fits data that may be mutated during testing, write/delete scenarios, state transition checks, and tests requiring independent execution. On the flip side, creating fresh data every time can increase execution time or accumulate records if cleanup is unreliable.

### Per-Class Shared Data

**Per-class data** is prepared once for a test class and shared across test methods within that class. This data is usually baseline state that is relatively expensive to initialize, such as a test tenant, accounts with fixed roles, or a set of reference records.

For example, the class `OrderPermissionTests` shares one tenant and one read-only account. Each test checks a different action under the same identity. If tests only read data or each test creates its own child resources, sharing can be safe. If one test changes permissions, deletes the tenant, or updates the same record, remaining tests can be affected.

Per-class data reduces setup overhead when multiple tests in the same class require identical baseline state. However, you must clearly specify which data is immutable, which parts may be modified, and how state is restored after each test.

### Suite-Wide Shared Data

**Suite-wide data** is prepared at a scope broader than a single test class, typically a module, package, or full test suite run. This data usually provides references or serves multiple test groups: standard product catalogs, country codes, simulated tax configs, migrated schemas, or read-only accounts.

For example, multiple test classes read a seeded currency catalog and product category list. This dataset is loaded once when the suite starts and is never modified by tests. Each test creates its own business records referencing those codes.

Suite-wide data reduces initialization time, yet the blast radius when data is mutated is much larger. If one test updates a shared record, results across multiple classes can shift depending on execution order. Therefore, shared data should preferably be immutable or read-only; mutable stateful data should be partitioned or copied per test.

## 2. Comparing Lifecycles and Isolation Levels

| Criterion | Per-test | Per-class | Suite-wide |
|---|---|---|---|
| Creation time | Before each test case | Before the first test in the class | Before the suite/module/session scope |
| Cleanup time | After each test | After the class completes; optional reset between methods | After the suite or session ends |
| Isolation level | High | Medium; depends on sharing and reset approach | Lower if data is mutable |
| Setup cost | Can be high due to repeated creation | Shared within the class | Low per test when data is reusable |
| Main risk | Slow or failing setup/cleanup | State leakage between methods | Order dependency, contention, and broad impact |
| Best suited for | Write/delete data, independent scenarios | Baseline state for a group of related tests | Immutable reference data, shared seeds |

No single scope is universally best. Choose based on data mutability, creation cost, isolation requirements, parallel execution model, and recoverability. When unsure whether data will be mutated, start with a narrower scope; widen sharing only with proof that state remains controlled.

## 3. Principles for Choosing Data Scope

Before creating fixtures or seeds, answer the following questions:

1. **Does the test mutate the data?** If yes, the data should belong exclusively to the test or have an explicit rollback/reset mechanism.
2. **Do multiple tests need the exact same baseline state?** If yes, immutable or read-only data can be shared.
3. **What is the cost of creating the data?** If initialization is expensive, consider sharing the baseline portion and creating mutable portions per test.
4. **Do tests run in parallel?** If yes, isolate namespaces, tenants, schemas, or writable resources.
5. **Can state be restored?** Know how to delete, roll back, reset, or recreate data when a test fails.
6. **Does data depend on time or ordering?** If yes, freeze clocks, pin random seeds, and fix initial state to prevent unexpected result drift.
7. **Who owns the data?** Explicitly specify which fixture creates it, which tests may modify it, and which component is responsible for cleanup.

An effective pattern is splitting data into two layers: **shared, read-only baseline** and **per-test scenario data**. For instance, the entire suite can share a standard product catalog while each test creates its own cart and order referencing those products. This leverages one-time seed cost while keeping business state independent.

## 4. Separating Reference Data from Stateful Data

Do not treat all data as having identical lifecycle requirements. Classifying by mutability guides scope selection.

| Data type | Example | Typically suitable scope |
|---|---|---|
| Stable reference data | Currency codes, product types, synthetic country catalog | Suite-wide, read-only |
| Baseline identities and roles | Reader account, test admin tenant | Per-class or suite-wide if unmodified; separate accounts for parallel runs |
| Scenario data | Orders, carts, invoices, user profiles | Per-test |
| Transitioning-state data | Locked accounts, expired sessions, pending jobs | Per-test or per-class with explicit reset |
| Large, expensive-to-create data | Sample file sets, large catalogs, database snapshots | Can be shared immutably; use namespaces/copy-on-write for mutated parts |
| External service data | Webhooks, payment sandboxes, queues/topics | Isolated per run/test via correlation ID or namespace |

Shared reference data still needs versioning. If pricing rules or catalogs change, tests must know which seed version they read. Never silently update a shared dataset mid-run, as tests in the same suite could observe inconsistent states.

## 5. Using Fixtures to Manage Data Lifecycles

Fixtures are mechanisms for preparing and supplying resources to tests while running cleanup when tests end. A well-designed fixture has a clear responsibility, creates minimal necessary data, and cleans up strictly the data it owns.

In pytest, fixtures have common scopes:

| Pytest scope | Typical lifecycle | Common usage |
|---|---|---|
| `function` | Each test function | Fresh scenario data per test. |
| `class` | One test class | Baseline state used across methods of a class. |
| `module` | One test module file | Read-only reference data for tests in the file. |
| `package` | One test package | Shared baseline resources within a package. |
| `session` | One pytest process run | Seeds or expensive dependencies, only when isolated and immutable. |

Scope controls the fixture's lifecycle in the framework; it does not automatically guarantee data safety. A `session` fixture creating mutable records still risks introducing order dependencies. Conversely, a `function` fixture can return immutable reference data loaded from a file without recreating it in the database.

### Per-Test Fixture

Pytest example creating an isolated order and deleting it after the test:

```python
import pytest


@pytest.fixture
def order(api_client, test_namespace):
    created = api_client.create_order(
        namespace=test_namespace,
        customer_ref="customer-test",
        items=[{"sku": "SKU-BOOK-01", "quantity": 1}],
    )
    yield created
    api_client.delete_order(created["id"])


def test_new_order_starts_as_pending(order):
    assert order["status"] == "pending"
```

Fixtures default to `function` scope, so each test receives its own order. In production test code, cleanup should run inside `finally` or fixture teardown and handle partial-creation failures. If the delete API can fail, log the cleanup error without masking the test's original exception.

### Per-Class Fixture

Example creating a baseline tenant and account for a class:

Assume `api_client` is a fixture with `class` scope or broader. Pytest does not allow a `class`-scoped fixture to depend on a `function`-scoped fixture; if an existing client has a narrower scope, create an appropriately scoped client for the class or adjust resource allocation.

```python
import pytest


@pytest.fixture(scope="class")
def readonly_workspace(api_client):
    workspace = api_client.create_workspace(name="readonly-test-workspace")
    reader = api_client.create_user(
        workspace_id=workspace["id"],
        role="reader",
    )
    yield {"workspace": workspace, "reader": reader}
    api_client.delete_workspace(workspace["id"])


class TestReadonlyPermissions:
    def test_reader_can_list_documents(self, readonly_workspace, api_client):
        reader = readonly_workspace["reader"]
        assert api_client.list_documents(as_user=reader)["status"] == 200

    def test_reader_cannot_delete_document(self, readonly_workspace, api_client):
        reader = readonly_workspace["reader"]
        result = api_client.delete_document("doc-seed-01", as_user=reader)
        assert result["status"] == 403
```

This example assumes tests do not modify the workspace or seeded document. If tests need to create or delete documents, create per-test documents and clean them up after each method. Class fixtures should clean up both the user and the workspace; deleting only the workspace is sufficient only if the API guarantees cascading deletion and that behavior is verified.

### Suite-Wide Shared Fixture

Example loading a reference dataset from a file once per session:

```python
import json
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def product_catalog():
    path = Path("tests/fixtures/product-catalog.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_catalog_contains_supported_currency(product_catalog):
    currencies = {item["currency"] for item in product_catalog}
    assert "VND" in currencies
```

This fixture returns in-memory data that tests only read. If a test mutates a shared Python object, subsequent tests may observe that mutation. Use immutable structures, copy data for tests needing edits, or disallow write access on shared fixtures.

## 6. Sharing the Baseline, Isolating Mutable Data Per Test

A practical model combines multiple scopes instead of forcing one type for all data:

```text
Suite/session:
  - launched images or dependencies
  - immutable reference catalogs
  - migrated schemas

Class:
  - tenant or role accounts shared within the class
  - baseline configuration unmutated by tests

Per-test:
  - dedicated customer/cart/order/document
  - boundary or invalid error data
  - time-bounded tokens/sessions
  - resources requiring cleanup after assertions
```

For example, payment tests can share a currency catalog and a running payment sandbox. Each test creates its own payment intent with its own idempotency key, verifies results, and tears down its own fixture. Never share one payment intent and let one test capture it while another cancels it; outcomes will depend on execution order.

## 7. Shared Data Must Be Immutable or Controlled

Sharing data reduces setup cost yet introduces a shared blast radius. Three safe management patterns are common:

1. **Read-only:** tests have permission to read but not update or delete data. Suitable for reference catalogs, configs, and baseline snapshots.
2. **Private copy:** create a dedicated copy or namespace for a test before mutating. Suitable for large datasets that support fast cloning or copy-on-write.
3. **Controlled reset:** allow a test to mutate baseline state, then reset back to baseline before the next test runs. Ensure reset completes and can be verified.

Do not rely on the assumption that "the current test won't modify data" if an API client or helper can trigger side effects. Define account permissions, allowed operations, and fixture ownership explicitly. For in-memory data, consider tuples, frozen dataclasses, or deep copies if tests might mutate nested objects.

## 8. Database Transactions and Recovery Strategies

For database-accessing tests, transaction rollback can be a fast way to isolate data per test. The test begins a transaction, performs inserts/updates/deletes, and rolls back on completion. This works when all operations run inside the same transaction and no external component needs to see committed rows.

Transaction rollback does not cover every case:

- The application uses a different connection from the test's connection; the test transaction does not wrap application operations.
- Asynchronous jobs or workers read data before the test transaction commits.
- The test must verify actual commit behavior, isolation levels, or transaction handling.
- Data resides outside the database such as in object storage, message brokers, email sinks, or caches.
- Sequences, external side effects, or systems lacking rollback support may still retain state.

In those cases, use per-run databases/schemas, application-managed transactions, namespaced cleanup, or snapshot restoration. For migration tests, pre-migration data must persist to verify the upgrade path; simple transaction rollback may not model release lifecycles accurately.

Conceptual example using pytest and SQLAlchemy:

```python
import pytest


@pytest.fixture
def db_session(session_factory):
    connection = session_factory.engine.connect()
    transaction = connection.begin()
    session = session_factory(bind=connection)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
```

This example only works when code under test uses the same connection/transaction passed into the session. If services open their own connections or commit independently, the fixture above cannot roll back those changes. Verify how the application manages transactions before adopting this pattern.

## 9. Generating Data with Factories and Builders

Factories or builders produce valid data with explicit defaults while allowing each test to override only scenario-relevant attributes. This avoids repeating long payloads and reduces missing-required-field errors.

Example:

```python
from uuid import uuid4


def build_customer(**overrides):
    customer = {
        "external_ref": f"customer-{uuid4().hex[:10]}",
        "email": f"qa-{uuid4().hex[:10]}@example.test",
        "status": "active",
        "country": "VN",
    }
    customer.update(overrides)
    return customer


def test_disabled_customer_cannot_create_order(api_client):
    customer = api_client.create_customer(
        **build_customer(status="disabled")
    )
    result = api_client.create_order_for(customer["id"])

    assert result["status"] == 403
```

The `.example.test` domain denotes synthetic data. In practice, factories should produce data matching the current schema without generating untraceable random values. Pin seeds or embed run IDs in external references so data can be reproduced and located during investigations. Random UUIDs prevent collisions, but generated values should be saved in sanitized test results or logs if needed as evidence.

Factories should not call external services directly or hide unpredictable side effects. Separate object construction from data persistence so tests can inspect payloads without spinning up environment dependencies.

## 10. Isolating Data During Parallel Execution

When multiple workers run concurrently, even per-test data can collide if factories generate fixed codes or tests share accounts, tenants, queues, or mutable reference records.

To reduce contention:

- Create dedicated namespaces per run and worker, e.g., `run-8421-shard-2`.
- Use unique external IDs or idempotency keys per test attempt.
- Partition databases/schemas or tenants per worker where feasible.
- Do not share mutable accounts; allocate accounts per worker or serialize tests requiring exclusive accounts.
- Name queues/topics/buckets by namespace and clean up by owner.
- When using `session` fixtures across worker processes, recognize that each process maintains its own session rather than one global fixture shared across distributed workers.
- When shared resources are unavoidable, enforce time-bounded locks, leases, or partitioning and document concurrency limits.

Do not rely solely on test names to differentiate data. Retries can re-run the same test; include an attempt ID or idempotency strategy so retries do not inadvertently reuse leftover data from prior attempts.

## 11. Avoiding Order Dependencies and State Leakage

A test suite should yield identical results whether tests run individually, in a different order, or in parallel (within resource limits). Signs of state leakage include:

- Test B passes only if Test A ran beforehand to create data.
- Test A passes in isolation yet fails when executed after another test.
- Re-running the suite yields different outcomes despite unchanged builds and configurations.
- A test mutates a shared catalog or account state without resetting it.
- A test fails midway and leaves records behind, causing unique key collisions on the next run.
- Cleanup runs only when assertions pass, leaving data behind after exceptions.

To detect and resolve these issues:

1. Run tests independently and shuffle the order of related tests.
2. Repeat the same test on fresh data to confirm stability.
3. Record fixture-created resource IDs and cleanup statuses.
4. Use teardowns that always execute, even on setup or assertion failures.
5. Reset shared data to baseline and verify post-reset state.
6. Split tests that assert multiple interdependent states.

Do not fix order dependencies by permanently locking execution order. Fixed ordering masks isolation defects and prevents the suite from scaling out in parallel.

## 12. Safe Cleanup and Handling Cleanup Failures

Cleanup is part of the fixture contract. It must delete only data owned by that fixture or test run. A delete statement with overly broad conditions can destroy data belonging to other tests or shared environments.

Attach ownership metadata to created resources, for example:

```yaml
test_resource:
  run_id: "ci-8421"
  worker_id: "shard-2"
  test_id: "test_disabled_customer_cannot_create_order"
  resource_type: "customer"
  external_ref: "ci-8421-shard-2-customer-01"
  created_by_fixture: "customer"
```

This example illustrates traceability metadata; never place real personal information or secrets in these fields. Cleanup can query resources by run ID/namespace and verify ownership prior to deletion.

If cleanup fails, record the resource ID, error, and recovery action. Avoid masking the test's original exception with a teardown failure; report both errors when possible. For external resources like queues, buckets, or payment sandboxes, provide dedicated cleanup mechanisms because database rollback does not reclaim them.

## 13. Per-Class Data in JUnit

Scope concepts are not limited to pytest. In JUnit 5, `@BeforeEach` and `@AfterEach` typically manage per-test data; `@BeforeAll` and `@AfterAll` manage class-wide shared resources. Test class instance lifecycles also affect state sharing.

Example:

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderValidationTest {
    static TestWorkspace workspace;
    Order order;

    @BeforeAll
    static void createWorkspace() {
        workspace = TestWorkspace.create("order-validation");
    }

    @BeforeEach
    void createOrderForThisTest() {
        order = workspace.createOrder();
    }

    @AfterAll
    static void removeWorkspace() {
        if (workspace != null) {
            workspace.delete();
        }
    }

    @Test
    void newOrderStartsPending() {
        assertEquals("PENDING", order.status());
    }
}
```

`workspace` is shared across the class; each test creates its own `order`. `TestWorkspace` is an illustrative API for resource creation/deletion. If tests mutate the workspace or run concurrently against it, reset it or provision separate workspaces per test/worker. `@BeforeAll` does not imply sharing data across every class in the entire suite.

## 14. Reporting Data Scope and Reproducibility

When a test fails, the team needs to know which data was used and what created it. Full sensitive payloads need not be saved; save sufficient metadata for reproduction.

Useful details include:

- Test ID, test run ID, class/module, and attempt.
- Fixture or factory that created data, plus seed/baseline version.
- Resource scope: function, class, module, session, or equivalent namespace.
- Run ID, worker/shard, and tenant/schema namespace.
- Synthetic resource IDs, before/after states, and cleanup status.
- Build, config revision, and execution timestamp.
- Links to sanitized logs or test results.

Never store passwords, tokens, cookies, real personal data, or sensitive payloads inside reports. When request/response retention is necessary, redact secrets and comply with artifact access policies.

## 15. End-to-End Example: Order Test Suite

Suppose a suite verifies order creation, order permissions, and fee calculation rules. Tests need the same standard product catalog, several roles, and orders in various states.

1. **Suite-wide:** before the suite begins, seed the currency catalog and reference products. Tests only read this data; the seed version is attached to the run.
2. **Per-class:** `OrderPermissionTests` creates a tenant and reader account once. Tests in the class read baseline resources, while every delete or update action targets an isolated record.
3. **Per-test:** order creation tests generate dedicated customers/carts/orders using factories to construct valid data, then delete or roll back test-created records.
4. **Parallel:** each worker receives its own namespace and dedicated tenant or schema when tests perform writes. If the reference catalog is shared, write permissions are restricted.
5. **Cleanup:** fixtures clean up per-test data; class fixtures remove accounts and tenants; suite teardown reclaims run-owned seeds or environments.
6. **Evidence:** reports record test ID, run ID, seed version, namespace, sanitized resource IDs, and cleanup status.

If fee calculation tests only read the product catalog while order creation tests update order status, both groups can share the immutable catalog without sharing orders. If one test modifies a product price in the catalog, it must use a private copy or reset to baseline before other tests read it. Choosing scopes by mutability saves setup effort while preventing state leakage.

## 16. Common Pitfalls

- **Using suite-wide data for every scenario:** one test mutating a shared record breaks multiple other tests.
- **Recreating all data in every test unnecessarily:** increases runtime and environment load; share immutable baselines instead.
- **Assuming class/session scope isolates data automatically:** scope governs fixture lifecycle, not whether tests mutate shared objects or records.
- **Sharing mutable accounts:** tests locking accounts, changing permissions, or logging out can break other tests.
- **Using fixed IDs in parallel runs:** multiple workers create duplicate data or delete each other's resources.
- **Overly broad cleanup:** deleting by tenant or unowned criteria can impact external resources.
- **Cleaning up only when tests pass:** exceptions or timeouts leave data behind that pollutes future runs.
- **Assuming rollback covers every side effect:** database transactions do not undo messages, files, emails, or external service calls.
- **Relying on execution order:** hides dependencies and destabilizes parallel execution.
- **Omitting seed/config revisions:** makes it hard to reproduce the data present when an error occurred.

## 17. Checklist for Selecting and Managing Data Scopes

**Before writing tests**

- [ ] Classify reference data, baseline data, and scenario data.
- [ ] Identify whether the test reads, creates, updates, or deletes each data type.
- [ ] Choose function/test, class, module, or suite scope matching lifecycle needs.
- [ ] Define owners, namespaces, and unique ID generation rules.
- [ ] Select fixtures/factories and reset or rollback strategies.

**During execution**

- [ ] Prevent tests from mutating shared data without controls.
- [ ] Use dedicated data for operations with side effects.
- [ ] Isolate tenants/schemas/accounts/queues during parallel runs.
- [ ] Record seed versions, run IDs, and traceable resource IDs.
- [ ] Ensure teardown executes even on test failure or timeout.

**After execution**

- [ ] Verify per-test resources have been cleaned up.
- [ ] Reset or reclaim per-class and suite-wide data under proper ownership.
- [ ] Confirm no leaked state affects subsequent runs.
- [ ] Store reports stripped of secrets and sensitive data.
- [ ] Confirm data can be reproduced from factories, seed versions, and run metadata.

Data scope should align with test ownership and mutability. Scenario data usually belongs exclusively to each test; baseline state can be shared within a class when controlled; stable reference data can be shared suite-wide with read-only access. Combining clear fixture lifecycles, parallel-safe namespaces, safe cleanup, and traceability metadata makes tests independent, fast, and reproducible in CI/CD.
