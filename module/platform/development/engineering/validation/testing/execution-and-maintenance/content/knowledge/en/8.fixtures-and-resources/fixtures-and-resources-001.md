# The Role of Fixture Setup, Teardown, and Scope

A fixture is a mechanism for preparing and managing the conditions a test needs to execute. A fixture can create sample data, open a database connection, initialize an API client, log in with a test account, run a dependent container, or create a temporary directory. After the test ends, the fixture is responsible for releasing resources or restoring them to a safe, usable state.

In a test run, setup establishes the initial conditions; the test executes the behavior to be verified; teardown reclaims resources and cleans up generated state. Scope determines when a fixture is created, how many tests share it, and when it ends. These three concepts are closely linked: setup and teardown describe the resource lifecycle, while scope defines the length and boundaries of that lifecycle.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** service, fixtures make runs reproducible and avoid dependencies on leftover state. If setup does not prepare the right data, tests can fail due to the environment. If teardown does not release resources, subsequent runs can conflict. If scope is too broad, multiple tests may share mutable state; if scope is too narrow, the pipeline repeatedly creates and destroys resources, increasing execution time.

## 1. What Problems Do Fixtures Solve?

A test rarely needs only to call a function and compare the result. Integration tests may require a running application, an account with a specific role, seeded data, a dependent service, and a place to store evidence. These conditions must be prepared consistently for every test run.

Without fixtures, preparation logic is often duplicated inside each test. When that happens:

- Tests create data and handle errors differently.
- A test may forget to close a connection or delete a resource.
- Execution order affects results because a previous test leaves state behind.
- Changing how an account or client is initialized forces edits across many tests.
- Readers struggle to separate test logic from environment-handling code.

Fixtures group preparation and resource management into named units with explicit dependencies and clear lifecycles. A test declares the fixtures it needs and then focuses on behavior and assertions.

For example, a test verifying that a read-only user cannot create an order may need an API client configured with an endpoint and timeout, a reader account, valid product data, and an independent data unit. Fixtures can provide those conditions and revoke the token or delete the data after the test.

## 2. Setup, Test, and Teardown in a Lifecycle

A typical fixture lifecycle has three phases:

- **Setup:** allocate or prepare resources, verify initial conditions, and provide the object to the test.
- **Test execution:** the test uses the resources, performs actions, and collects results.
- **Teardown:** close connections, log out, delete temporary data, stop services, or return resources to a pool.

~~~mermaid
flowchart TD
    A["Start test"] --> B["Setup fixture"]
    B --> C{"Setup succeeded?"}
    C -- "No" --> D["Report preparation error"]
    C -- "Yes" --> E["Run test and assertions"]
    E --> F["Teardown fixture"]
    F --> G["Record result and release resources"]
    D --> H["Teardown fixtures that were set up successfully"]
    H --> I["End"]
    G --> I
~~~

Setup should fail early if prerequisites are not met. For example, if an endpoint is unhealthy or an account lacks the expected role, the fixture should report a preparation error with a clear cause. The test should not be allowed to proceed and produce an assertion failure that could be mistaken for a product defect.

Teardown should be designed to run after both PASS and FAIL tests. A failed assertion is not a reason to skip closing a connection or deleting temporary data.

Teardown cannot be guaranteed in every scenario. If the process is forcefully killed, the runner machine loses power, or the infrastructure is terminated abruptly, in-process cleanup code may not run. For external resources, expiration mechanisms, TTLs, or periodic cleanup jobs are also needed.

## 3. Distinguishing Fixtures, Setup Hooks, and Teardown Hooks

Frameworks may use different terminology, but the components can be distinguished as follows:

| Component | Role | Example |
|---|---|---|
| Fixture | Defines reusable resources or conditions with dependencies and scope | API client, user account, database |
| Setup hook | Hook invoked by the framework at a test lifecycle point | Before each test or before each suite |
| Teardown hook | Hook invoked by the framework after a test lifecycle point | After each test or after suite |
| Factory/helper | Function that creates data or resources on demand | Create an order with custom data |
| Context manager | Groups opening and closing a resource within a block | Open a file, transaction, or lock |

Fixtures explicitly describe what a test depends on. Hooks are suited for framework-wide actions, such as attaching metadata or collecting logs for all tests. Do not use a single global hook to create every kind of data and account, because dependencies become hidden and hard to customize per test.

A helper or factory can be called from a fixture or from a test to create multiple objects. However, if a resource requires cleanup, the fixture should retain lifecycle ownership or return a factory with explicit cleanup.

## 4. Scope Defines a Fixture's Lifespan

Scope is the boundary determining the cycle in which a fixture is created and destroyed. A broad scope enables resource reuse and reduces setup cost; a narrow scope increases isolation and makes the state of each test predictable.

Common scopes in pytest:

| Scope | Creation time | Teardown time | Common usage |
|---|---|---|---|
| function | Before each test function that needs the fixture | After that test function | Isolated data, transactions, mutable objects |
| class | Before the first test in the class that needs the fixture | After the last test in the class | Resources used only within a group of tests |
| module | Before the first test in the module that needs the fixture | After the last test in the module | Server or data shared within one file |
| package | When the package begins using the fixture | After the package completes | Resources shared within a package |
| session | When the test session first needs the fixture | When the pytest session ends | Expensive, stable connections or services safe to share |

The default in pytest is `function`. The broader the scope, the longer the resource is reused. However, a session-scoped fixture can be used by many tests; if one test modifies shared state, other tests may become dependent on execution order.

Choose the scope based on the actual lifecycle of the resource:

- Data that tests can modify should usually use `function`.
- Database transactions should usually be `function`-scoped.
- An immutable, thread-safe API client that holds no user state can use `session`.
- Shared browsers or containers must be carefully evaluated for isolation, parallel execution capability, and startup cost.
- Accounts with mutable state should be separated per test or per worker if multiple tests can write concurrently.

## 5. Choosing Scope: Balancing Speed and Isolation

There is no single optimal scope for all fixtures. Evaluate using four questions:

1. How long does resource setup take, and what is the allocation cost?
2. Does the resource retain mutable state across tests?
3. Can multiple tests or workers use it concurrently?
4. Can the resource be reliably reset to a clean state?

| Resource type | Typically appropriate scope | Conditions to consider |
|---|---|---|
| Validated configuration string | session | Contains no secrets in logged objects and is not mutated |
| Stateless API client | session or module | Thread-safe client, holds no per-user token |
| Account with fixed, read-only permissions | session or worker | No test modifies account state |
| Writable account | function or worker | Has reset mechanism and no conflicts |
| Database transaction | function | Can be rolled back after each test |
| Individual test record | function | Has unique ID and cleanup |
| Shared container | session or worker | Has health check, data isolation, and concurrency limits |
| Temporary directory | function | Deleted after test or retained in a controlled way for debugging |

If a fixture is read-only and immutable, a broad scope is usually reasonable. If a fixture creates or mutates state, a narrow scope is usually easier to control. When an expensive resource must be used at a broad scope, create a narrower child fixture to provide isolated data or transactions for each test.

## 6. Setup and Teardown with `yield` in pytest

In pytest, a fixture can use `yield` to separate setup and teardown. Statements before `yield` create the resource; the yielded value is passed to the test; statements after `yield` perform cleanup.

~~~python
import pytest

@pytest.fixture
def temporary_order(api_client):
    order = api_client.create_order(
        customer="fixture-customer",
        items=[{"sku": "SKU-TEST-01", "quantity": 1}],
    )

    yield order

    api_client.delete_order(order["id"])
~~~

Test using the fixture:

~~~python
def test_order_can_be_read(api_client, temporary_order):
    result = api_client.get_order(temporary_order["id"])

    assert result["id"] == temporary_order["id"]
    assert result["status"] == "pending"
~~~

The fixture creates an order only when a test requests `temporary_order`. After the test, the code after `yield` deletes the order. This clarifies ownership: the fixture that creates the order is also responsible for cleaning it up.

Teardown should handle cases where the resource has already been deleted or no longer exists. If the delete API returns 404 when the resource was already deleted earlier, cleanup can treat that as a clean state. Other cleanup errors must be recorded so resource leaks are not hidden.

## 7. Registering Cleanup Immediately Upon Resource Creation

A common mistake is a fixture creating multiple resources before `yield`. If the second setup step fails, the teardown after `yield` does not run because the fixture never reached `yield`. The resource created in the first step can be left behind.

Risky example:

~~~python
@pytest.fixture
def test_environment():
    database = start_database()
    service = start_service(database)  # If this step fails, code after yield does not run.

    yield {"database": database, "service": service}

    stop_service(service)
    stop_database(database)
~~~

You can register a finalizer immediately after each resource is created:

~~~python
import pytest

@pytest.fixture
def test_environment(request):
    database = start_database()
    request.addfinalizer(lambda: stop_database(database))

    service = start_service(database)
    request.addfinalizer(lambda: stop_service(service))

    return {"database": database, "service": service}
~~~

The finalizer is added right after the database is created, so the database still gets cleaned up if `start_service` fails. When multiple finalizers are registered, pytest runs them in reverse order of registration. In the example, `service` stops before `database`, matching the dependency order.

Another option is using `contextlib.ExitStack` to manage multiple context managers and ensure already-opened resources are closed if a subsequent setup step raises an error.

~~~python
from contextlib import ExitStack
import pytest

@pytest.fixture
def test_environment():
    with ExitStack() as stack:
        database = stack.enter_context(start_database_context())
        service = stack.enter_context(start_service_context(database))
        yield {"database": database, "service": service}
~~~

`start_database_context` and `start_service_context` are examples of context managers. When exiting the `with` block, `ExitStack` calls cleanup in reverse order of resource registration.

## 8. Dependency Order and Teardown Order

Fixtures can depend on other fixtures. For example, `authenticated_client` needs `api_client` and `test_account`; `temporary_order` needs `authenticated_client`.

~~~mermaid
flowchart TD
    A["run_config"] --> B["api_client"]
    A --> C["test_account"]
    B --> D["authenticated_client"]
    C --> D
    D --> E["temporary_order"]
    E --> F["test"]
~~~

When fixtures depend on each other, the framework creates base fixtures before the fixtures that consume them. During teardown, the order is reversed so higher-level resources are released first, followed by base resources.

Example:

~~~python
@pytest.fixture
def api_client(run_config):
    client = ApiClient(run_config.api_base_url)
    yield client
    client.close()

@pytest.fixture
def authenticated_client(api_client, test_account):
    token = api_client.login(test_account.username, test_account.password)
    client = api_client.with_token(token)

    yield client

    api_client.revoke_token(token)
~~~

`authenticated_client` depends on `api_client`, so it is torn down first. The token is revoked while the client is still available, and then `api_client` closes the connection.

Declare dependencies explicitly via fixture parameters. Do not rely on fixture naming order, definition order in a file, or hidden side effects to control setup. An explicit dependency graph helps the team understand which resources must exist before others.

## 9. Function-Scoped Fixtures for Isolated Data

Test data often needs to be independent so tests can run individually, be re-run, or run in parallel. A function-scoped fixture can create dedicated data for each test and delete it upon completion.

~~~python
import uuid
import pytest

@pytest.fixture
def test_customer(api_client):
    customer = api_client.create_customer({
        "name": "QA Customer",
        "external_ref": "test-" + uuid.uuid4().hex,
    })

    yield customer

    api_client.delete_customer(customer["id"])
~~~

Each time the fixture is requested, a new `external_ref` is generated. This avoids conflicts when multiple tests run concurrently or when a previous run left data behind.

Fixture data should have a unique identifier, optionally linked to the run ID or test ID; contain minimal values so the test focuses on behavior; have a clear initial state; not rely on data created by another test; have idempotent and traceable cleanup; and use synthetic data or data processed according to policy.

Do not rely on a timestamp alone as a unique key if multiple tests can create data within the same time unit. A UUID or system-issued ID is usually more appropriate.

## 10. Transactions and Database Fixtures

A database fixture typically opens a connection, starts a transaction, provides a session to the test, and rolls back afterward. Rolling back gives each test an independent initial state.

~~~python
import pytest

@pytest.fixture
def db_session(database_engine):
    connection = database_engine.connect()
    transaction = None
    session = None

    try:
        transaction = connection.begin()
        session = create_session(bind=connection)
        yield session
    finally:
        try:
            if session is not None:
                session.close()
        finally:
            try:
                if transaction is not None:
                    transaction.rollback()
            finally:
                connection.close()
~~~

This example illustrates a transaction on a single connection. Depending on the specific ORM or database, binding the session and handling nested transactions may differ. Verify that all test operations actually execute within the transaction being rolled back.

Some operations—such as sending a message to a broker, calling an external API, or committing via a different connection—cannot be automatically rolled back with the transaction. If a test produces external side effects, the fixture must have its own cleanup mechanism or use mocks/sandboxes.

Do not share a mutable ORM session across multiple tests just because the engine or connection pool can be shared. You can use an engine at a broad scope and create a new session/transaction at `function` scope.

## 11. Broad Scope for Expensive Resources

Some resources take a long time to start up, such as a database container, browser driver, or integration server. They can be placed at `session` or `module` scope to reduce cost, while providing narrower child fixtures for per-test data and state.

~~~python
import pytest

@pytest.fixture(scope="session")
def database_container():
    container = start_test_database()
    wait_until_healthy(container)

    yield container

    container.stop()

@pytest.fixture
def db_session(database_container):
    connection = connect(database_container.connection_url)
    transaction = connection.begin()

    try:
        yield create_session(connection)
    finally:
        transaction.rollback()
        connection.close()
~~~

The container lives for a test session, while each test gets its own transaction. This split keeps startup cost low while limiting data mutations across tests.

Broad scope is only safe when the underlying resource can be shared as designed. If a container or server contains shared mutable data, separate namespaces, schemas, or databases are needed per worker. Never let tests depend on execution order.

## 12. Session Scope Does Not Mean Shared Across All of CI

In pytest, `session` is the scope of a single pytest process. When using `pytest-xdist` or splitting tests across multiple CI jobs, each worker or job typically has its own session and may reinitialize session-scoped fixtures.

Therefore:

- Do not assume a session fixture runs only once across the entire pipeline.
- Do not use a session fixture as a distributed lock or system-wide singleton mechanism.
- If a resource must be shared across workers, use an external coordination mechanism such as a managed service, a lock with a TTL, or a uniquely identified resource.
- Namespace data with the worker ID or run ID.
- Ensure one worker's teardown does not delete resources another worker is using.

If a resource needs to be initialized strictly once across multiple jobs, delegate that to pipeline orchestration or a resource management service with synchronization and cleanup. Fixture scope only controls lifecycle within the framework; it does not replace distributed coordination.

A broad-scope fixture also cannot depend on a narrower-scope fixture. For example, a `session` fixture cannot request a `function` fixture because the short-lived resource will not live long enough for the `session` fixture. Pytest raises `ScopeMismatch` in this situation. Either broaden the dependency's scope if appropriate, or split the dependency into fixtures with matching lifecycles.

## 13. Autouse Fixtures and Hidden Effects

In pytest, a fixture with `autouse=True` is applied automatically to tests within its scope, even when a test does not declare the fixture name in its parameters.

~~~python
@pytest.fixture(autouse=True)
def reset_feature_state(feature_service):
    feature_service.reset_test_state()
    yield
    feature_service.reset_test_state()
~~~

`autouse` is useful for baseline conditions that genuinely apply to every test in a group, such as resetting lightweight global state or attaching a context ID. However, it can also increase execution time and create invisible dependencies.

Use `autouse` only when every test in that scope requires the behavior. For expensive resources, accounts, or business data, declare fixtures explicitly so readers know what a test depends on.

If an `autouse` fixture causes tests to fail, error messages must clearly identify the fixture and the setup/teardown step that failed. Avoid letting a hidden hook cause hundreds of tests to fail with no diagnostic context.

## 14. Fixture Factories for Multiple Resources in One Test

A test sometimes needs to create multiple objects of the same type—for example, two customers, multiple orders, or multiple accounts with different roles. Instead of creating a separate fixture for each object, a fixture can provide a factory and track the list of created resources for cleanup.

~~~python
import uuid
import pytest

@pytest.fixture
def customer_factory(api_client):
    created_ids = []

    def create_customer(name="QA Customer"):
        customer = api_client.create_customer({
            "name": name,
            "external_ref": "test-" + uuid.uuid4().hex,
        })
        created_ids.append(customer["id"])
        return customer

    yield create_customer

    for customer_id in reversed(created_ids):
        api_client.delete_customer(customer_id)
~~~

The test can create the exact number of objects it needs:

~~~python
def test_customer_records_are_isolated(customer_factory, api_client):
    first = customer_factory("Customer A")
    second = customer_factory("Customer B")

    assert first["id"] != second["id"]
    assert api_client.get_customer(first["id"])["name"] == "Customer A"
~~~

Factories are useful when the count or input data is only determined inside the test. The fixture still retains responsibility for cleaning up all resources created by the factory. If one creation call fails midway, the tracked list still allows teardown to handle objects that succeeded earlier.

## 15. Managing Setup and Teardown Failures

Both setup and teardown can fail. Environment preparation errors, test assertion errors, and cleanup errors must be distinguished for accurate reporting.

**Setup errors** can occur when an endpoint is unreachable, a secret cannot be read, an account is locked, a container is unhealthy, or data seeding fails. The test was never actually evaluated; the framework should report a fixture/setup error or equivalent status rather than misclassifying it as an assertion failure.

**Test errors** occur after setup succeeds, when actual behavior does not meet expectations or the test raises an exception. Teardown still needs to run to reclaim resources.

**Teardown errors** occur when closing a connection, deleting data, revoking a token, or stopping a container fails. These errors must be recorded separately. Do not swallow cleanup errors silently, as leftover resources may remain and affect subsequent runs.

Handling principles:

1. Register cleanup immediately after allocating each resource.
2. Clean up in reverse order of creation and dependencies.
3. Make cleanup operations idempotent: repeated execution must not corrupt state.
4. Set timeouts on teardown operations so the pipeline does not hang indefinitely.
5. Log resource IDs and cleanup errors, without logging secrets.
6. Do not let cleanup errors mask the original assertion cause; reporting must preserve both.
7. If cleanup cannot complete, leave a trace so an external cleanup job can handle it.

A good cleanup can be called multiple times. For example, deleting a record that no longer exists should be treated as complete; stopping an already-stopped container should not raise a critical error.

## 16. Teardown When a Runner Is Abnormally Terminated

`yield`, `finally`, and finalizers handle normal termination flows or framework-controlled exceptions well. They are not guaranteed to run when a process is forcefully killed, a runner machine loses connectivity, or infrastructure is abruptly destroyed.

For resources existing outside the process, additional safeguards are needed:

- Attach a TTL or expiration time to temporary namespaces, databases, accounts, and cloud resources.
- Tag resources with run ID, worker ID, and owner.
- Run a scheduled janitor to find and delete expired resources.
- Use time-bounded leases or locks instead of indefinite locks.
- Record resource IDs immediately after creation so they can be cleaned up after a runner dies.
- Use ephemeral environments that can be torn down entirely by run.
- Set cost limits and quotas on temporary resources.

Do not rely solely on test framework teardown to clean up cloud resources, accounts, or long-lived services. Fixture cleanup is the primary line of defense; TTLs and janitors are the recovery mechanism when a process cannot complete teardown.

## 17. Fixtures for Browsers, APIs, and Accounts

Fixtures can be composed into a chain of resources with clear responsibilities.

Browser fixture example:

~~~python
import pytest
from selenium import webdriver

@pytest.fixture
def browser():
    driver = webdriver.Chrome()

    try:
        driver.set_window_size(1440, 900)
        yield driver
    finally:
        driver.quit()
~~~

API client fixture example:

~~~python
@pytest.fixture(scope="session")
def api_client(run_config):
    client = ApiClient(
        base_url=run_config.api_base_url,
        timeout=run_config.request_timeout_seconds,
    )

    yield client

    client.close()
~~~

Account fixture example:

~~~python
@pytest.fixture
def authenticated_user(request, api_client, account_provider):
    account = account_provider.acquire(role="buyer")
    request.addfinalizer(lambda: account_provider.release(account))

    token = api_client.authenticate(account)
    request.addfinalizer(lambda: api_client.revoke(token))

    yield {"account": account, "token": token}
~~~

In practice, ensure the token is revoked before the account is returned to the pool. If the account provider supplies dedicated per-test accounts, teardown can delete or reset the account instead of releasing it. If an API client is shared at `session` scope, do not store one user's token in mutable state shared across tests.

## 18. Scope and Mutable Data

Broad scopes can introduce shared state. That state includes in-memory data, cookies, tokens, browser sessions, caches, feature flags, and database records.

For example, a session fixture creates a browser logged in as a buyer account. If multiple tests share that browser, the first test might modify the cart or log out; subsequent tests will receive a different state than expected.

| Property | Scope selection approach |
|---|---|
| Immutable, read-only, thread-safe | Can use a broad scope |
| Mutable but has reliable reset | Can use broad scope for container, narrow scope for state |
| Mutable and cannot be independently reset | Prefer narrow scope or worker isolation |
| Holds per-user credentials/session | Do not share across tests without matching identity |
| Has external side effects | Must have cleanup and unique identifier |

Do not use a broad fixture to pass a mutable object to multiple tests and hope each test restores state itself. If connections need reuse, share a connection pool or immutable client, then create a separate transaction, session, or request context for each test.

## 19. Parametrizing Fixtures and Managing Multiple Configurations

Fixtures can be parametrized so the same test runs with multiple configurations, such as different browsers, roles, or backend types.

~~~python
import pytest

@pytest.fixture(params=["reader", "buyer"], ids=["read-only", "buyer"])
def account_role(request, account_provider):
    account = account_provider.acquire(role=request.param)

    yield account

    account_provider.release(account)
~~~

A test declaring this fixture runs once for each role:

~~~python
def test_account_can_access_profile(api_client, account_role):
    result = api_client.get_profile(account_role)

    assert result.status_code == 200
~~~

Each parameter value triggers a corresponding setup and teardown according to scope. As the number of parameters multiplied by tests grows, resource creation counts also grow. Calculate cost and quotas before applying this to accounts, containers, or external services.

Provide readable `ids` so reports clearly show which configuration failed. Do not include secrets or sensitive identifying data in test IDs.

## 20. Principles for Designing Maintainable Fixtures

A good fixture should have a small scope of responsibility and a name describing the resource it provides.

- **Single clear responsibility:** `api_client` fixture creates the client; `buyer_account` fixture provides a buyer account; `temporary_order` fixture creates and deletes an order.
- **Explicit dependencies:** declare dependent fixtures via parameters; avoid hidden side effects.
- **Justified scope:** choose scope based on mutability, cost, and shareability.
- **Verified setup:** validate endpoint, permissions, and initial state before the test.
- **Repeatable teardown:** cleanup does not fail if the resource has already been deleted or released.
- **No unintended shared state:** mutable data has unique identifiers.
- **Traceable logs:** log run ID and resource ID, never credentials.
- **Contextual failures:** setup and teardown errors name the fixture, step, and affected resource.
- **Parallel-safe:** do not assume a session fixture is a pipeline-wide singleton.
- **Recovery mechanism:** TTL or janitor handles leftover resources after runner failures.

Avoid oversized fixtures doing unrelated tasks, `autouse` fixtures initializing heavy resources for every test, or session fixtures holding mutable user state. When a fixture becomes hard to understand, split it into smaller fixtures with clear dependency relationships.

## 21. Common Pitfalls

**Missing teardown:** connections, containers, or test records persist and affect future runs. Add cleanup for every resource a fixture creates.

**Teardown only runs when test PASSES:** failing tests leave behind data or sessions. Design teardown to run after both PASS and FAIL.

**Setting up multiple resources before registering cleanup:** a mid-setup failure can leak earlier resources. Register a finalizer right after each allocation or use `ExitStack`.

**Choosing session scope only because setup is slow:** mutable state can leak between tests. Share the underlying infrastructure and create isolated state at `function` scope.

**Sharing writable accounts across workers:** tests contend over profiles or sessions. Provision accounts per worker/run or lock resources with a TTL.

**Depending on test execution order:** later tests only pass if an earlier test prepared data. Each test must declare its own fixtures and input conditions.

**`autouse` doing too much:** every test waits for unrelated services to initialize. Reserve `autouse` for lightweight setup that truly applies across the entire scope.

**Cleanup swallowing all exceptions:** the pipeline reports green even though resources were not released. Record teardown errors and provide resource IDs for recovery.

**Assuming teardown always runs when CI is killed:** cloud resources can survive long-term. Use TTLs, leases, and janitors to handle abnormal termination.

**Sharing tokens or browser sessions across tests:** authentication state can be altered unexpectedly. Isolate sessions per user or per test.

## 22. Fixture Operations Checklist

**Before running**

- [ ] List the resources each test requires.
- [ ] Identify which fixture owns creation and cleanup of each resource.
- [ ] Choose scope based on cost, mutability, and shareability.
- [ ] Declare dependencies explicitly.
- [ ] Verify endpoints, account roles, and initial data during setup.
- [ ] Define separate namespaces per run/worker for parallel execution.
- [ ] Register cleanup immediately after allocating resources.
- [ ] Set timeouts for setup and teardown operations.

**During execution**

- [ ] Log run ID, test ID, and resource ID needed for traceability.
- [ ] Do not log passwords, tokens, cookies, or private keys.
- [ ] Keep mutable state isolated per test or worker.
- [ ] Report fixture/setup errors clearly instead of mislabeling them as assertion failures.
- [ ] Continue teardown after a test raises an exception.
- [ ] Monitor setup and cleanup durations to identify slow fixtures.

**After running**

- [ ] Confirm temporary resources have been released.
- [ ] Record any teardown failures and remaining resource IDs.
- [ ] Clean up orphaned resources via TTL or janitor.
- [ ] Verify no data or sessions leak into the next test run.
- [ ] Re-evaluate scope if tests are order-dependent or flaky.
- [ ] Retain cleanup evidence when resources have significant cost or impact.

## 23. Principles to Maintain

Fixture setup, teardown, and scope must be designed as a resource lifecycle contract:

1. **Setup establishes conditions:** a test starts only when required resources and data are ready.
2. **Fixtures own the lifecycle:** wherever a resource is created, cleanup responsibility must be defined.
3. **Teardown is always prepared:** cleanup runs after PASS or FAIL tests in framework-controlled exit paths.
4. **Scope matches state:** mutable data is isolated; only immutable resources should be shared broadly.
5. **Dependencies are ordered:** setup follows dependency order and teardown runs in reverse order.
6. **Safe cleanup:** cleanup operations are repeatable, time-bounded, and produce traceable logs.
7. **Parallel execution is isolated:** session scope does not replace cross-worker or cross-job sharing mechanisms.
8. **Recovery exists:** TTLs, leases, and janitors handle leftover resources when a runner terminates abnormally.

When fixtures properly manage lifecycle and scope, each test receives predictable input conditions, resources are held only as long as appropriate, and state is cleaned up upon completion. This keeps the test suite independent, parallel-safe, reproducible, and resilient against leftover data between runs.
