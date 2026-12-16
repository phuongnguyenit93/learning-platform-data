# Separating Data Preparation from the Behavior Under Test

A reliable test must clearly show the reader its initial conditions, the action performed, and the expected outcome to verify. If resource preparation is mixed with business actions or assertions, the test becomes hard to understand and difficult to diagnose when it fails. A small change in how accounts are created, services are started, or data is constructed can break many tests even when product behavior remains correct.

Fixtures and resource management mechanisms move repetitive preparation out of the test body. A fixture can create initial state, supply clients or connections, start mock services, create temporary directories, and release those resources after the test ends. When designed well, fixtures make tests more concise while still making the behavior under test clear.

The core principle is that **fixtures prepare conditions; tests perform the action and verify the behavior**. The test must still clearly show what is being tested. If a fixture silently invokes business functionality, alters the state being observed, or draws conclusions on behalf of the test, the boundary between preparation and verification blurs.

## Learning Outcomes

After this lesson, learners can:

- Distinguish the preparation (Arrange), action (Act), and verification (Assert) parts of a test.
- Determine what belongs in a fixture and what should remain explicit in the test body.
- Manage resource lifecycles using setup, teardown, and safe cleanup mechanisms.
- Design fixtures with narrow responsibilities, explicit dependencies, and appropriate scope.
- Isolate resources across tests, workers, and CI runs.
- Handle partial setup failures, failed teardowns, and leftover resources.
- Preserve diagnostic evidence before releasing resources.

## 1. Why Separate Preparation from the Behavior Under Test?

A test typically has three logical parts:

1. **Arrange – preparation:** create initial state and provide required resources.
2. **Act – execution:** invoke the action or trigger the flow under test.
3. **Assert – verification:** compare actual results against expectations.

For example, when testing that a customer cannot access another person's order:

- Arrange: create two customers and an order belonging to the first customer; issue a login session for the second customer.
- Act: the second customer sends a request to read the order.
- Assert: the system denies access according to the defined contract.

If all three parts are crammed into a large setup function, readers cannot tell whether the test is verifying access permissions, customer creation, or a specific login flow. When the test fails, the team also struggles to distinguish whether the failure came from preparation or product behavior.

Separating these parts helps:

- **Read intent clearly:** the test body focuses on the key action and outcome.
- **Reduce duplication:** identical preparation steps are reused without copying code.
- **Isolate failures:** resource creation errors can be distinguished from behavioral defects.
- **Preserve independence:** each test builds the conditions it needs without relying on a preceding test.
- **Manage lifecycles:** resources are created, used, and released under consistent rules.
- **Support CI:** prepared environments and resources are reproducible on runners.

Separating preparation does not mean hiding every detail. Conditions that define the test's meaning must remain visible in the test or be conveyed through clear fixture names and parameters.

## 2. Fixtures and Resources in Testing

A fixture is a mechanism that provides a state or resource to a test. A resource is something the test needs to use or manage during execution. Resources can be:

- Data and records in a database.
- Accounts, login sessions, or access permissions.
- HTTP clients, database connections, or message consumers.
- Temporary directories, files, sockets, or network ports.
- Browsers, browser contexts, pages, or emulated devices.
- Mock services, containers, queues, or test servers.
- Mock clocks, random number generators, or runtime configuration.

A fixture typically orchestrates the lifecycle of one or more resources. It can create the resource before the test, provide a handle for the test to use, and then close or delete the resource when the test ends.

Conceptual example using Python and pytest:

~~~python
import pytest

@pytest.fixture
def api_client():
    client = create_test_client()
    yield client
    client.close()

def test_health_endpoint_returns_ok(api_client):
    response = api_client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
~~~

The fixture provides the client and closes the connection after the test. The behavior under test remains clearly visible in the test: calling the health endpoint and verifying the response.

A fixture does not have to create data. A fixture that merely supplies a client, clock, or temporary directory is still valuable because it manages a resource with a lifecycle.

## 3. Boundaries Between Arrange, Act, and Assert

Good boundaries keep tests both concise and meaningful. Do not mechanically move every line before an assertion into a fixture. Decide based on whether a step is a shared precondition or part of the behavior being tested.

### 3.1. What Typically Belongs in Preparation

The following operations are usually well-suited for fixtures or setup helpers:

- Creating clients and configuring connections.
- Starting mock services or temporary environments.
- Creating baseline resources required for the test to begin.
- Provisioning predefined identities and permissions.
- Creating temporary directories, input files, or empty queues.
- Setting a clock to a fixed point in time.
- Registering cleanup and collecting resource metadata.

These operations should have clear outcomes and vary little across tests of the same type.

### 3.2. What Should Remain in the Test Body

The following operations should generally be expressed directly:

- The action the test is verifying.
- Calling the focal function or API.
- User interactions in the UI flow under test.
- Assertions on results, state, side effects, or messages.
- Specific steps that define the particular scenario of that test.

For example, if the goal is to test login behavior with an incorrect password, sending the incorrect password must happen inside the test. A fixture can provide an existing account and a client, but it should not silently perform the failed login attempt and just return a result flag.

### 3.3. When Is a Preparation Step Actually the Behavior Under Test?

An operation does not automatically become setup just because it appears before an assertion. If the test's objective is to verify the order creation workflow, calling the order creation API is the action under test. A fixture can create the customer and product, but it should not create the order as well and leave the test only checking an unrelated attribute.

Similarly:

- A login test must perform the login action itself.
- A notification-sending test must trigger the send action itself.
- An order cancellation test must invoke the cancellation action itself.
- A permission update test must execute the permission change itself.

The fixture should only create the initial state prior to that action. This distinction prevents tests from accidentally skipping the very feature they were written to check.

## 4. Designing Fixtures with Narrow Responsibilities

A good fixture has a name describing the resource or state it provides, clear inputs, and does nothing unexpected. Avoid monolithic fixtures that simultaneously create accounts, create orders, process payments, send emails, alter configuration, and return a giant composite object.

### 4.1. One Fixture, One Primary Responsibility

For example, client, customer, and product can be separated:

~~~python
@pytest.fixture
def api_client():
    client = create_test_client()
    yield client
    client.close()

@pytest.fixture
def customer(api_client):
    created = api_client.post(
        "/customers",
        json={"name": "Fixture Customer"},
    )
    created.raise_for_status()
    customer_id = created.json()["id"]

    yield {"id": customer_id}

    api_client.delete(f"/customers/{customer_id}")

@pytest.fixture
def product(api_client):
    created = api_client.post(
        "/products",
        json={"name": "Fixture Product", "stock": 5},
    )
    created.raise_for_status()
    product_id = created.json()["id"]

    yield {"id": product_id}

    api_client.delete(f"/products/{product_id}")
~~~

A test needing both a customer and a product can request both fixtures. A test only checking the product list does not have to create a customer. Narrow responsibilities also make it clear which fixture caused a setup failure.

### 4.2. Purposeful Composite Fixtures

Sometimes a common business state requires multiple resources. You can create a composite fixture by combining smaller fixtures, as long as its name and intent are clear.

~~~python
@pytest.fixture
def checkout_context(api_client, customer, product):
    return {
        "client": api_client,
        "customer": customer,
        "product": product,
    }

def test_checkout_creates_order(checkout_context):
    response = checkout_context["client"].post(
        "/orders",
        json={
            "customer_id": checkout_context["customer"]["id"],
            "product_id": checkout_context["product"]["id"],
            "quantity": 1,
        },
    )

    assert response.status_code == 201
    assert response.json()["status"] == "pending"
~~~

The composite fixture only bundles the initial conditions. The order creation action remains inside the test because that is the behavior being verified.

### 4.3. Parametrizing Initial State

If multiple tests need the same type of resource with a few variations, a fixture can accept parameters or use a dedicated factory. Make the variations readable.

~~~python
@pytest.fixture
def customer_builder(api_client):
    def build(status="active", tier="standard"):
        response = api_client.post(
            "/customers",
            json={"status": status, "tier": tier},
        )
        response.raise_for_status()
        return response.json()

    return build

def test_locked_customer_cannot_access_account(customer_builder, api_client):
    customer = customer_builder(status="locked")
    response = api_client.get(
        f"/customers/{customer['id']}/account"
    )

    assert response.status_code == 403
~~~

This example illustrates a builder provided via a fixture. In a real project, cleanup must be added for created customers—for example, the fixture tracks a list of IDs and deletes them after the test. Do not let a builder create data without an owner responsible for its lifecycle.

## 5. Managing Resource Lifecycles

A resource typically goes through four stages:

1. **Acquire:** obtain or create the resource.
2. **Use:** provide the resource to the test.
3. **Capture:** save necessary evidence before the resource is altered or released.
4. **Release:** close, delete, or restore the resource.

For example, with a browser context, a fixture may open a browser and context, give the page to the test, capture a trace if the test fails, and then close the context and browser. With a database, a fixture may open a transaction, provide a connection, and roll back at the end if all operations stayed within that transaction.

Not every resource is released the same way. Clients need `close`; files need to be closed and deleted; containers need `stop` and `remove`; records need `delete` or `rollback`; queues need to be drained or reset according to policy. Each resource needs an appropriate release rule.

### 5.1. Setup and Teardown

Setup prepares the resource; teardown releases it. In pytest, fixtures using `yield` typically put setup before `yield` and teardown after `yield`.

~~~python
@pytest.fixture
def temporary_workspace(tmp_path):
    workspace = create_workspace(tmp_path)
    configure_workspace(workspace)

    yield workspace

    close_workspace(workspace)
~~~

Frameworks typically run teardown after `yield` only if the fixture reached `yield` successfully. If setup creates one resource and fails before `yield`, cleanup code after `yield` may not run. Therefore, multi-step setups must protect each completed step with `try/finally`, context managers, or `ExitStack`.

### 5.2. Setup Failing Mid-Way

Suppose a fixture creates a container, opens a network port, and initializes a client. If opening the port fails after the container is already running, the container still needs to be stopped. Do not wait until all setup steps finish before registering cleanup.

Conceptual example:

~~~python
from contextlib import ExitStack

@pytest.fixture
def service_environment():
    with ExitStack() as stack:
        container = start_test_container()
        stack.callback(container.stop)
        stack.callback(container.remove)

        endpoint = wait_for_endpoint(container)
        client = create_service_client(endpoint)
        stack.callback(client.close)

        yield {
            "container": container,
            "client": client,
            "endpoint": endpoint,
        }
~~~

`ExitStack` invokes callbacks in reverse order of registration. This is useful when resources depend on each other: the client is closed first, and then the container is stopped and removed. This is an illustrative example; verify the actual tool's API and cleanup order.

### 5.3. Teardown Order

If resource B depends on resource A, B must usually be released before A. For example:

- Close cursors and connections before stopping the database container.
- Close pages and browser contexts before closing the browser.
- Stop consumers before deleting the queue.
- Delete orders and payments before deleting the customer if appropriate cascade rules do not exist.

Teardown order should reflect the dependency graph. When a framework manages fixture dependencies automatically, understand its teardown order and avoid circular dependencies.

## 6. Choosing the Appropriate Fixture Scope

A fixture can live for the scope of a test, a class, a module, a worker, or an entire session. Broader scopes reduce setup cost but increase the risk of shared state.

| Scope | When appropriate | Considerations |
|---|---|---|
| Function / per-test | Data or resources that can be modified by the test | High isolation, but repeated setup |
| Class | A group of tests sharing a stable resource | One test must not mutate state for other tests |
| Module | Expensive initialization and read-only or share-safe resources | Tests in the module must follow the same usage contract |
| Worker | Each worker has its own resources for parallel execution | Namespaces and cleanup must be tied to the worker |
| Session | Expensive, stable resources truly safe to share | Errors or state changes can affect the entire run |

The practical rule is to choose the smallest scope that meets performance requirements. If a resource has mutable state, prefer creating it per test or per worker. Share broadly only when you can prove the resource is safe to share, such as read-only configuration or a stateless mock service.

Do not broaden scope just to reduce runtime without measuring setup cost and cross-contamination risk. If setup is slow, consider per-worker environments, database snapshots, or optimizing initialization rather than sharing mutable state across all tests.

## 7. Isolating Resources Between Tests and Workers

A test is independent when it can run alone, be re-run, or run in parallel without depending on execution order or state left behind by another test. Resource isolation is essential to achieving that independence.

### 7.1. Namespacing by Run

When multiple jobs or workers share a service, name resources using the run ID, worker ID, or test ID. For example:

~~~text
run_id = ci-4821
worker_id = 3
resource_name = ci-4821-worker-3-test-orders
~~~

Namespacing keeps cleanup properly scoped and prevents deleting another run's resources. Names should be sanitized, length-bounded, and free of personal information or secrets.

### 7.2. Databases and Transactions

Common strategies include:

- Dedicated database or schema per job.
- Dedicated transaction per test, rolled back at the end of the test.
- Dedicated tenant or namespace per worker.
- Creating records with unique IDs and deleting by the test's list of IDs.

Rollback only undoes operations inside the transaction. It does not automatically retract sent emails, published messages, or external service calls. Those side effects require mocks, sandboxes, test queues, or separate cleanup mechanisms.

### 7.3. Files, Ports, and Processes

Do not use fixed file names or ports if multiple tests can run concurrently. Use dedicated temporary directories, OS-assigned dynamic ports, or fixture-managed processes. When finished, close handles before deleting files or directories to avoid errors on operating systems with strict file locking.

If a test spawns a child process, the fixture must store the process handle, stop the process properly, and confirm it has terminated. Sending a stop signal without waiting for exit can leave background processes consuming resources.

### 7.4. Browsers and Mock Services

Dedicated browser contexts prevent cookies, local storage, and login sessions from leaking across tests. A browser process can be shared if the framework supports it, but contexts and pages should have lifecycles aligned with tests or workers.

Mock services should be reset or instantiated separately if one test's request state can affect another test. If a service is shared, it must have a safe, synchronized reset API for parallel execution.

## 8. Fixtures Must Not Hide the Behavior Under Test

An overly clever fixture can make tests short while obscuring what actually happened. Common warning signs:

- The fixture executes the business action the test is supposed to verify.
- The fixture runs assertions or decides whether the test passes or fails.
- The fixture creates multiple resources not reflected in its name or parameters.
- The fixture mutates state after the test has started.
- The fixture swallows setup errors and returns a dummy value, letting the test continue.
- The fixture uses shared data that a previous test may have modified.

For example, if a test needs to verify order cancellation, the fixture should only create an order in a cancellable state. The test must invoke the cancel operation and verify the new state. If the fixture cancels the order itself and returns an already-cancelled order, the test no longer checks cancellation behavior.

A fixture may validate preconditions—such as confirming a service is ready before returning a client. However, it should not verify the business outcome of the test. If a precondition is not met, the fixture should report a clear setup error instead of ambiguously marking the test passed or skipped.

## 9. Capturing Evidence Before Cleanup

Cleanup often destroys the state needed for investigation. For instance, teardown deletes records, stops containers, or closes browsers before the team collects logs and traces. Therefore, the order of capture and release must be explicitly designed.

When a test fails, you may need to save:

- Application and mock service logs.
- Screenshots, videos, or browser traces.
- Sanitized requests/responses.
- Database state or relevant record IDs.
- Resource configurations, container versions, and non-sensitive endpoint details.
- Setup, teardown, and cleanup results.

A typical workflow:

1. The test fails and the framework records its status.
2. A hook or fixture finalizer collects required artifacts.
3. Resources are closed and temporary data is deleted.
4. The report links artifacts to the test ID, run ID, and worker ID.

Do not retain all data after every run due to storage cost and security risk. Keep only necessary evidence according to retention policies; sensitive data must be masked or removed.

## 10. Handling Cleanup Failures and Leftover Resources

Cleanup can fail due to network drops, unresponsive services, permission changes, or abrupt process termination. If cleanup errors are ignored, the environment can accumulate unused containers, files, temporary databases, or accounts.

Design for:

- Idempotent cleanup: can be called again without corrupting state.
- Timeouts on release operations.
- Logging resource IDs and cleanup errors without exposing secrets.
- Bounded retries for transient errors.
- TTLs or periodic sweep tasks for temporary resources.
- Alerts when resources exceed expected lifetimes.
- Cleanup permissions scoped by namespace or owner.

Cleanup should never delete all resources of the same type or state. It must delete only resources owned by the test or job. A periodic sweep task must also verify owner, creation time, and TTL so it does not accidentally delete user resources.

When cleanup fails, reports must show it as a teardown error or resource leak. Do not mask it by marking the test passed just because assertions succeeded. Behavioral outcome and resource release status are two separate pieces of information that must be preserved.

## 11. Example: Testing File Upload Without Mixing Setup and Behavior

Suppose the goal is to verify that the system rejects files exceeding the allowed size limit. The test needs a client, a temporary directory, and an oversized file. The behavior under test is uploading the file and verifying the rejection response.

Fixtures prepare the client and directory:

~~~python
import pytest

@pytest.fixture
def upload_client():
    client = create_upload_client()
    yield client
    client.close()

@pytest.fixture
def upload_workspace(tmp_path):
    workspace = tmp_path / "upload-case"
    workspace.mkdir()
    yield workspace
~~~

The test creates the specific input, performs the upload, and verifies the result:

~~~python
def test_upload_rejects_file_over_limit(upload_client, upload_workspace):
    oversized_file = upload_workspace / "large.bin"
    oversized_file.write_bytes(b"x" * MAX_UPLOAD_BYTES_PLUS_ONE)

    response = upload_client.upload(oversized_file)

    assert response.status_code == 413
    assert response.json()["code"] == "FILE_TOO_LARGE"
~~~

In this example, the fixtures only supply the client and temporary workspace. Creating the oversized file ties directly to the test's intent, so it is expressed inside the test. The upload call and assertions also reside in the test. The temporary directory is cleaned up by the framework after the test ends.

If multiple tests need the same type of input file, a helper or factory can generate the file. Still, the test should clearly indicate the size or properties that define the case under test.

## 12. Example: Testing Message Processing with a Temporary Queue

Suppose a worker processes order messages. The test needs its own queue so it does not accidentally read messages from other tests. A fixture can create a uniquely named queue, provide producer and consumer handles, and delete the queue after the test.

~~~python
@pytest.fixture
def order_queue(queue_service, run_id, worker_id):
    queue_name = f"test-orders-{run_id}-{worker_id}"
    queue_service.create_queue(queue_name)

    yield queue_service.client(queue_name)

    queue_service.purge(queue_name)
    queue_service.delete_queue(queue_name)

def test_worker_marks_order_as_processed(order_queue, worker):
    order_queue.publish({"order_id": "order-test-17"})

    worker.process_next(order_queue)

    message = order_queue.read_result(timeout=2)
    assert message["order_id"] == "order-test-17"
    assert message["status"] == "processed"
~~~

The fixture is responsible for creating the isolated queue and releasing it. The test performs the publish, triggers the worker, and checks the result. If the queue service might return stale messages or process asynchronously, the test needs a correlation ID mechanism and condition polling instead of fixed waits.

In real implementations, cleanup must handle cases where the queue was already deleted or queue creation partially failed. If a test needs to preserve failed messages for investigation, collect evidence before purging.

## 13. Integrating Fixtures and Resources into CI/CD

In CI, resources are typically created per job or per worker. A pipeline may execute:

1. Create a temporary namespace or environment.
2. Start dependent services and wait for readiness.
3. Create required fixtures for the tests.
4. Run the behavior under test and collect results.
5. Capture logs or traces if a test fails.
6. Teardown in dependency order.
7. Check for leftover resources and release the environment.

~~~mermaid
flowchart TD
    A["Start test"] --> B["Acquire resource"]
    B --> C["Fixture provides initial state"]
    C --> D["Test performs action"]
    D --> E["Test verifies behavior"]
    E --> F{"Test failed?"}
    F -->|Yes| G["Capture logs, traces, and state"]
    F -->|No| H["Verification complete"]
    G --> I["Teardown and cleanup"]
    H --> I
    I --> J{"Cleanup succeeded?"}
    J -->|Yes| K["Record result and release job"]
    J -->|No| L["Record leftover resources and alert"]
    L --> K
~~~

The pipeline must handle jobs that time out or are cancelled mid-run. In-process teardown cannot be guaranteed when a runner is killed abruptly. For out-of-process resources, use TTLs or an independent sweep task keyed by owner and run ID. Never use global cleanup that could affect other running jobs.

Each job should log created resources and their release status. When errors occur, the team can see which resources remain, which job owns them, and whether they can be safely deleted.

## 14. Measuring Fixture Quality

Fixtures are not evaluated merely by lines of code saved. A strong fixture system makes tests readable, loosely coupled, stable, and free of unnecessary resource overhead.

Signals to track:

- Setup and teardown duration per fixture.
- Number of tests depending on a shared fixture.
- Setup, teardown, and cleanup failure rates.
- Number of leftover resources per run or worker.
- Rate of test failures caused by prepared data or environment issues.
- Flakiness rate of tests using shared resources.
- Fixture change frequency and number of affected tests.

If changing a shared fixture causes many tests to fail, its responsibility may be too broad or its contract unclear. If setup accounts for most of the runtime, measure each step and optimize slow-starting resources rather than skipping cleanup or sharing state unsafely.

## 15. Common Mistakes

- **Putting the behavior under test into a fixture:** the test no longer exercises the feature described in its name.
- **Oversized fixtures:** multiple resources and side effects are hidden inside one setup step.
- **Business assertions inside fixtures:** setup failures and behavioral defects get mixed together.
- **Sharing stateful resources:** tests become order-dependent and flaky under parallel execution.
- **Skipping cleanup on partial setup failure:** containers, files, or connections are left behind.
- **Wrong teardown order:** a dependent resource is released before the resource still using it.
- **Overly broad cleanup:** data or resources belonging to another job get deleted.
- **Closing resources before saving evidence:** logs, traces, or state needed for investigation are lost.
- **Relying on fixed sleeps:** tests become slow and unstable when services respond at varying speeds.
- **No TTL for temporary resources:** cancelled jobs leave leftover resources behind.
- **Broadening scope solely for speed:** shared state degrades test independence.

When reviewing a fixture, ask: Does the name clearly state the resource provided? Does setup execute the business behavior under test? Can a reader understand initial conditions from the test's names and parameters? Is cleanup properly scoped by owner and safe on failure? These questions help maintain the boundary between preparation and verification.

## Fixture and Resource Design Checklist

- [ ] Test objective is clearly described by the action and outcome to verify.
- [ ] Fixtures only prepare state or provide necessary resources.
- [ ] The behavior under test remains visible in the test body.
- [ ] Fixtures have clear names, inputs, and responsibilities.
- [ ] Fixture scope matches isolation requirements.
- [ ] Dependencies among fixtures and resources form no cycles.
- [ ] Cleanup is registered immediately after acquiring a resource.
- [ ] Partial setup failures still release already-created resources.
- [ ] Teardown occurs in dependency order.
- [ ] Required evidence is captured before resources are deleted or closed.
- [ ] Resources are namespaced by run, worker, or test when needed.
- [ ] Cleanup only affects resources owned by the test.
- [ ] Timeouts, TTLs, or sweeps exist for leftover resources.
- [ ] Teardown errors are recorded separately from assertion results.
- [ ] CI/CD stores setup, teardown, and cleanup status for traceability.

## Conclusion

Separating data and resource preparation from the behavior under test makes tests express their intent clearly, reduces duplication, and simplifies failure investigation. Fixtures should provide initial state and manage resource lifecycles; tests should execute the action and verify the outcome they were written to test. When setup, teardown, isolation, evidence capture, and cleanup are clearly designed, the test suite becomes far more reliable across standalone, parallel, and CI/CD runs.
