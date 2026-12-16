# Cleanup on Assertion Failure or Partial Initialization

Tests do not always reach a normal completion step. An assertion can fail mid-flow, an auxiliary service can time out, or initialization may create only part of the required resources before throwing an error. If cleanup runs only at the end of a test on the success path, data, accounts, containers, browser contexts, network ports, or temporary files can be left behind. These leftover resources cause subsequent runs to fail, trigger contention among workers, and make results hard to reproduce.

In test operations, cleanup must be designed right from the moment a fixture is created or a resource is allocated. Every resource needs an explicit reclamation operation, registered immediately after successful creation, that can run safely when the test fails or setup stops midway. The workflow must also preserve the original error for analysis, record cleanup failures separately, and retain necessary evidence.

## 1. Why Cleanup Must Handle Both Failures and Partial Setup

A test typically passes through several stages: data preparation, resource allocation, action execution, result verification, and reclamation. Errors can occur at any stage.

| Scenario | What may already be created | Risk if cleanup does not run properly |
|---|---|---|
| Assertion failure | Orders, database records, sessions, or messages. | Invalid data persists and affects the next test. |
| Mid-setup failure | Container running but service not ready; account created without role assigned. | Orphaned resources, occupied account pool, or half-configured environment. |
| Timeout or lost connection | Remote job may have created a resource even though the client received no response. | Retries create duplicate resources, or cleanup does not know which resources to reclaim. |
| Test cancelled or process killed | In-process teardown may never be invoked. | Resources persist after the pipeline finishes. |
| Cleanup itself raises an error | Some resources were reclaimed while others remain. | Actual state is unknown; future runs may collide with old resources. |

Good cleanup treats failure as a normal path of the test lifecycle. It cannot guarantee every process executes teardown, yet it minimizes risk through early finalizer registration, idempotent reclamation operations, ownership tracking, and run-level cleanup to handle leftovers.

## 2. Principles for Designing Reliable Cleanup

### 2.1. Register Cleanup Immediately After Allocation

Right after successfully creating a resource, register that resource's reclamation operation immediately. Do not wait until the entire fixture finishes creating everything before registering a single combined cleanup function.

For example, if setup creates a database schema and starts a container, and container configuration fails, cleanup still needs to know the schema and container were created. Every successful allocation step must have a corresponding compensating action recorded.

### 2.2. Reclaim in Reverse Order

If resource B depends on resource A, B usually needs to be reclaimed before A. For example: stop clients/workers before deleting queues; stop containers before deleting volumes; delete child records before parent records. Therefore, cleanup normally runs in reverse order of initialization (Last In, First Out - LIFO).

### 2.3. Cleanup Must Be Idempotent

A cleanup operation may be invoked multiple times due to retries, teardowns, and sweepers operating concurrently. If a resource has already been reclaimed, subsequent calls should confirm the clean state and exit safely. Re-running must never produce new side effects or delete a different resource.

### 2.4. Verify Ownership Before Reclaiming

Only clean up resources owned by the current test run or worker. Use the run ID, worker ID, lease ID, namespace, or storage prefix recorded at allocation time. Do not delete based on generic names like `test`, `qa`, or creation timestamp alone.

### 2.5. Preserve the Original Error and Report Cleanup Errors Separately

If an assertion has failed, that error is the primary cause of the test failure. Cleanup may also fail, but it must not obscure the original assertion. Reporting must show both: the execution failure and the resource reclamation failure. If the test initially passed but cleanup failed, the result must still reflect that the environment was not cleaned up.

### 2.6. Capture Evidence Before Deleting Resources

For failed tests, logs, screenshots, traces, requests/responses, or state data may be needed for investigation. Collect and upload required evidence before deleting the resources that contain it. Evidence has its own retention policy; do not keep an entire environment alive indefinitely just because of one assertion failure.

## 3. Fixture and Resource Lifecycle Model

A fixture typically includes setup, usage, and teardown. Errors in setup, errors in the test body, and errors in teardown must be distinguished because each situation leaves resources in a different state.

```text
          Start test
               |
               v
        Initialize fixture
               |
        +------+------+
        |             |
     Success     Error mid-setup
        |             |
        v             v
Register finalizer  Clean up already-created parts
        |             |
        v             v
   Run test body   Report setup failure
        |
   +----+----+
   |         |
  Pass     Assertion/error
   |         |
   +----+----+
        |
        v
  Collect required evidence
        |
        v
  Run cleanup in LIFO order
        |
   +----+----+
   |         |
  Clean    Cleanup failure
   |         |
   v         v
  End     Report cleanup error separately
```

The diagram depicts the logical flow. When a process is killed, a machine is lost, or a runner is forcefully terminated, in-process teardown may not run; run-level cleanup or a sweeper is required to handle remaining resources.

## 4. Handling Partial Setup in Python

### 4.1. Using `try/finally` for Simple Resources

For a single resource allocated within the same function, register `finally` immediately after obtaining a valid handle:

```python
resource = create_temporary_resource()
try:
    configure_resource(resource)
    run_assertions(resource)
finally:
    delete_temporary_resource(resource)
```

If `configure_resource` or assertions fail, `finally` still runs when control exits the `try` block under normal exception handling. However, if `create_temporary_resource()` fails before returning a handle, there is no handle to clean up. For remote APIs that might create a resource and time out before responding, use a correlation/idempotency key to query status instead of assuming no resource exists.

### 4.2. Using `contextlib.ExitStack` for Multiple Resources

When setup creates multiple dynamic resources, `ExitStack` lets you register callbacks immediately after each successful step and invokes them automatically in reverse order when exiting the context:

```python
from contextlib import ExitStack


def run_test():
    with ExitStack() as stack:
        schema = create_test_schema()
        stack.callback(drop_test_schema, schema)

        container = start_test_container(schema)
        stack.callback(stop_test_container, container.id)

        account = lease_test_account()
        stack.callback(release_test_account, account.lease_id)

        configure_application(container, account)
        assert_payment_flow(container, account)
```

If `start_test_container` fails, the registered callback to drop the schema still runs. If `lease_test_account` fails, the callbacks to stop the container and drop the schema run in LIFO order. When an assertion fails in the test body, all registered callbacks still execute.

Registration order must reflect dependencies. In this example, the account is leased after the container so it is released first; the container is stopped before dropping the schema it uses.

### 4.3. Note When an Allocation Function Fails After Creating a Resource

`ExitStack` can only reclaim resources that the code has identified and registered callbacks for. If a remote API creates a resource but the client times out before receiving the ID, the code cannot clean up using an unknown handle.

To handle that situation:

- Send an idempotency key or stable request ID when creating resources.
- Attach a run ID/owner label to the resource right inside the creation request.
- On timeout, query back by idempotency key or owner label.
- Clean up only resources matching the exact run and verified state.
- Record indeterminate outcomes so run-level cleanup can handle them later.

Do not blindly retry a creation command without knowing whether the first request succeeded; doing so can create duplicate resources.

## 5. Using pytest Fixtures Safely on Setup or Assertion Failures

### 5.1. Yield Fixtures and an Important Limitation

In pytest, code after `yield` acts as fixture teardown. It runs after the test using the fixture finishes, even when an assertion in the test body fails. However, if the fixture raises an exception before reaching `yield`, teardown code after `yield` does not run.

Simple example when setup before `yield` has no intermediate resources needing reclamation:

```python
import pytest


@pytest.fixture
def temporary_schema():
    schema = create_test_schema()
    yield schema
    drop_test_schema(schema)
```

If `create_test_schema()` returns successfully, an assertion failure in the test still triggers teardown. But if the fixture creates the schema and then configures users/permissions, and that configuration fails before `yield`, teardown does not run. A finalizer must be registered immediately after creating the schema.

### 5.2. Registering `request.addfinalizer` Immediately Upon Resource Creation

```python
import pytest


@pytest.fixture
def payment_environment(request):
    schema = create_test_schema()
    request.addfinalizer(lambda: drop_test_schema(schema))

    account = create_test_account()
    request.addfinalizer(lambda: delete_test_account(account.id))

    configure_account_permissions(account, schema)
    return {"schema": schema, "account": account}
```

If `create_test_account` or `configure_account_permissions` fails, finalizers for already-created resources are still called by pytest. Finalizers execute in reverse order of registration, so the account is deleted before the schema.

Register a finalizer only after obtaining a successful allocation result and a handle sufficient for reclamation. If an API might create a resource despite returning a timeout, apply idempotency/correlation mechanisms as described earlier.

### 5.3. Combining `yield` with `ExitStack`

For multiple resources, `ExitStack` can group teardown inside one fixture:

```python
import pytest
from contextlib import ExitStack


@pytest.fixture
def isolated_payment_environment():
    with ExitStack() as stack:
        schema = create_test_schema()
        stack.callback(drop_test_schema, schema)

        queue = create_test_queue()
        stack.callback(delete_test_queue, queue.name)

        account = lease_test_account()
        stack.callback(release_test_account, account.lease_id)

        configure_payment_environment(schema, queue, account)
        yield {
            "schema": schema,
            "queue": queue,
            "account": account,
        }
```

If a configuration step before `yield` fails, registered callbacks are invoked when the `ExitStack` context exits. If the test body fails after `yield`, the fixture proceeds with teardown and exits the context.

### 5.4. Choosing the Appropriate Fixture Scope

`function` fixtures are typically suited for data requiring per-test isolation. `class`, `module`, or `session` fixtures reduce resource creation time but expand the sharing boundary and the blast radius if state is mutated.

Before using a broad fixture scope, determine:

- Do tests mutate the fixture's state?
- Do tests run in parallel against the same fixture?
- Does one failing test leave the fixture invalid for the next test?
- Can state be reset between tests without affecting other tests?
- If fixture setup fails, who is responsible for reclaiming partially created resources?

Do not use a `session` fixture holding accounts or databases that tests can mutate without an explicit partitioning/reset mechanism.

## 6. Cleanup in Other Languages and Frameworks

The general rule is to use the language or framework's lifecycle management mechanism while registering cleanup right after acquisition.

### 6.1. Java: `try-with-resources` and `AutoCloseable`

```java
try (TestContainer container = TestContainer.start();
     TestAccount account = TestAccount.lease()) {
    configure(container, account);
    assertPaymentFlow(container, account);
}
```

`AutoCloseable` objects are closed in reverse order when exiting the `try` block, even if assertions throw exceptions. Implement `close()` idempotently and release only resources owned by that instance.

If a constructor's setup creates resources and then throws an exception before returning the object, `try-with-resources` has no instance on which to call `close()`. The constructor or factory must roll back partially created resources on failure, or use a factory/holder that registers cleanup after each allocation step.

### 6.2. JavaScript/TypeScript: `try/finally`

```typescript
const environment = await createEnvironment();
try {
  await configureEnvironment(environment);
  await expectPaymentFlow(environment).toPass();
} finally {
  await environment.dispose();
}
```

If creating multiple resources separately, maintain a list of disposers and invoke them in reverse order. Ensure `dispose()` awaits completion of asynchronous cleanup; never fire off a cleanup promise and forget it.

### 6.3. JUnit: Lifecycle Callbacks and Extensions

JUnit provides `@AfterEach`, `@AfterAll`, and extension callbacks. Use `@AfterEach` for per-test resources; extensions can manage shared acquire/release logic and store state in the test context. However, teardown callbacks cannot be guaranteed to run if the JVM or agent is forcefully killed. Remote resources still need TTLs or run-level cleanup.

Do not place all cleanup in a single `@AfterAll` method if each test requires isolated state. Lifecycle scope must match resource ownership scope.

## 7. Handling Cleanup Errors Without Masking the Original Assertion Error

Cleanup can also fail: database unreachable, delete API timed out, permissions revoked, or resource modified externally. Original errors and cleanup errors must be separated.

### 7.1. Do Not Swallow Exceptions

The following pattern is dangerous:

```python
try:
    run_test()
finally:
    try:
        cleanup()
    except Exception:
        pass
```

It loses the fact that cleanup failed and can leave orphaned resources behind. Conversely, if cleanup raises a new exception and the framework only displays the final exception, the cleanup error can mask the original assertion failure.

### 7.2. Record Both Errors

With custom orchestration code, you can catch the original error, run cleanup, and aggregate both errors:

```python
def run_with_cleanup(action, cleanup):
    primary_error = None
    cleanup_error = None

    try:
        action()
    except BaseException as exc:
        primary_error = exc

    try:
        cleanup()
    except BaseException as exc:
        cleanup_error = exc

    if primary_error and cleanup_error:
        raise BaseExceptionGroup(
            "Test execution and cleanup both failed",
            [primary_error, cleanup_error],
        )
    if primary_error:
        raise primary_error
    if cleanup_error:
        raise cleanup_error
```

Using `BaseExceptionGroup` requires Python 3.11+ and preserves system exceptions if they occur alongside cleanup errors. In production code, consider policies for handling `KeyboardInterrupt` and `SystemExit`; they should not be converted into ordinary test failures. With pytest, you can let the framework report test errors and teardown errors separately, provided logs/fixtures do not swallow either one.

### 7.3. Classifying Execution and Cleanup Outcomes

Report two separate statuses:

| Test execution | Cleanup | Result to surface |
|---|---|---|
| Pass | Pass | Test passed, resources are clean. |
| Fail | Pass | Test failed due to assertion/execution error; cleanup completed. |
| Pass | Fail | Test body passed, but cleanup failed; environment must be handled before reuse. |
| Fail | Fail | Preserve original test error and cleanup error separately; flag resources as potentially still present. |
| Setup fail | Pass | Setup did not complete; partially created resources were reclaimed. |
| Setup fail | Fail | Setup failed and cleanup did not finish; requires run-level cleanup or investigation. |

Do not mark a test run clean if unverified resources remain. You can use statuses like `CLEANUP_FAILED` or `RETAINED_FOR_INVESTIGATION` along with owner and expiration.

## 8. Cleanup Must Be Safe on Retries and When Resources Do Not Exist

A good cleanup operation handles both cases: the resource still exists, and the resource was already reclaimed by an earlier run. This allows retries after timeouts without forcing operators to guess state.

Pseudocode example:

```python
def delete_owned_resource(resource_id, run_id):
    resource = find_resource(resource_id)

    if resource is None:
        return "already-absent"

    if resource.owner_run_id != run_id:
        raise OwnershipError("Resource is not owned by this test run")

    if resource.is_in_use:
        raise ResourceBusyError("Resource is still in use")

    delete_resource(resource_id)
    return "deleted"
```

Do not treat `not found` as a critical error when the target state is resource absence. However, an ownership mismatch must halt cleanup immediately; never fall back to deleting by similar IDs or broader name prefixes.

With remote APIs, pass an idempotency key when creating resources and save the resource ID as soon as it is received. On timeout, query back by key/owner label before attempting to create anew. With account pools, return a lease only after resetting state and verifying success.

## 9. Multi-Layer and Dependency-Ordered Resource Cleanup

An integration fixture may allocate several resource types. Build a dependency graph to determine teardown order.

Example of a payment test:

1. Create database schema.
2. Create queue and subscription.
3. Start service/container connected to database and queue.
4. Lease test account.
5. Create browser context or API client.
6. Run test and collect results.

A sensible cleanup order is usually:

1. Close browser context/API client and stop new operations.
2. Revoke session or account lease after confirming no in-flight requests remain.
3. Stop service/container and consumers.
4. Process or drain messages/jobs belonging to the run.
5. Delete queue/subscription.
6. Drop database schema after the service has stopped.
7. Delete temporary files while keeping evidence slated for retention.

The exact order depends on the system. For example, if logs must be read from a container after stopping, collect logs before deleting the container. If consumers must finish processing messages before deleting a queue, draining must happen before queue teardown.

Document dependencies and completion conditions for each step explicitly rather than relying solely on code line ordering.

## 10. Preserving Evidence and Managing Leftover Resources

When an assertion fails, data and resources are sometimes vital evidence. Do not immediately delete everything before determining what must be kept for investigation.

### 10.1. Selecting Evidence to Keep

You may retain:

- Test ID, run ID, worker ID, and build version.
- Assertion message, stack trace, and redacted logs.
- Screenshots, browser traces, and secret-scrubbed requests/responses.
- IDs of relevant records or resources, without necessarily keeping full datasets.
- Necessary state snapshots and collection timestamps.
- Defect IDs or investigation links.

Do not keep tokens, passwords, cookies, production data, or unnecessary personal information. Evidence must be stored in an access-controlled location with managed retention.

### 10.2. Flagging Resources Retained for Investigation

If a resource such as a database schema or container must be retained to reproduce a bug, explicitly tag the owner, reason, assignee, and expiration deadline. Do not hold an entire namespace or account pool if only a snapshot or log is needed.

The status can be `RETAINED_FOR_INVESTIGATION`. When the deadline expires, cleanup jobs must check the status and recorded decision before reclaiming.

### 10.3. Run-Level Cleanup as a Safety Net

In-process teardown cannot run if a runner is killed, loses power, or a job is forcefully cancelled. Therefore, every remote resource needs an owner/run ID and a TTL. Run-level cleanup or a periodic sweeper finds expired resources, confirms the run is no longer active, and reclaims within the exact scope.

Sweepers should support dry-run mode, lease/heartbeat checks, ownership guards, and audit logs. Never delete resources based solely on age or name prefix.

## 11. Example: Setup Creates Partial Resources and Fails

Suppose a fixture needs to create a schema, a queue, and an account to test a payment callback. The schema and queue are created successfully, but the account provisioning API times out.

If the code only has a single teardown at the end of the fixture after full setup completes, pytest may not call teardown because the fixture never reached `yield`. A better approach is registering callbacks immediately after each resource is created:

```python
import pytest
from contextlib import ExitStack


@pytest.fixture
def payment_dependencies():
    with ExitStack() as stack:
        schema = create_test_schema()
        stack.callback(drop_test_schema, schema)

        queue = create_test_queue()
        stack.callback(delete_test_queue, queue.name)

        account = create_test_account_with_idempotency_key(
            "run-1842-worker-01-payment-account"
        )
        stack.callback(delete_test_account, account.id)

        configure_callback(schema, queue, account)
        yield schema, queue, account
```

When the account API times out, the account creation function should query back by idempotency key to determine whether the account was created. If an account belonging to the exact run is found, return the handle to register the callback; if the state cannot be determined, log a cleanup task with the correlation key for run-level processing. Do not immediately send another account creation request with a new key.

If an assertion in the test body fails, `ExitStack` reclaims the account, queue, and schema in reverse order. If `configure_callback` fails before `yield`, registered callbacks still execute as the context exits.

## 12. Testing the Cleanup Mechanism Itself

Cleanup is critical operational code that needs its own tests to prove failure paths are handled.

### 12.1. Scenarios to Test

- Assertion failure after the fixture has fully initialized.
- Each setup step failing sequentially after prior resources have been created.
- Resource creation API times out, yet the resource was actually created remotely.
- Cleanup invoked twice in a row.
- Resource already deleted before cleanup runs.
- Resource belonging to a different run mistakenly passed to a cleanup request.
- Cleanup of one resource fails, while other callbacks are still attempted per policy.
- Runner killed and run-level cleanup/sweeper must reclaim leftovers.
- Evidence successfully uploaded before the resource containing it is deleted.

### 12.2. Testing Cleanup Order and Invocation Count

Fake resources can verify that cleanup is registered right after acquisition and runs in LIFO order:

```python
from contextlib import ExitStack


def test_cleanup_runs_in_reverse_acquisition_order():
    events = []

    with ExitStack() as stack:
        events.append("create-schema")
        stack.callback(events.append, "drop-schema")

        events.append("start-container")
        stack.callback(events.append, "stop-container")

        events.append("lease-account")
        stack.callback(events.append, "release-account")

    assert events == [
        "create-schema",
        "start-container",
        "lease-account",
        "release-account",
        "stop-container",
        "drop-schema",
    ]
```

Add tests simulating exceptions after each setup step and confirming every registered callback is invoked. For remote cleanup, verify ownership guards, idempotency, and ledger state rather than merely mocking the delete call.

### 12.3. Do Not Let Cleanup Tests Hide Errors They Should Detect

When deliberately causing cleanup to fail, tests must verify that the cleanup error is recorded and the run is not marked `CLEANED`. When both an assertion and cleanup fail, both errors must appear in the report or structured logs.

## 13. Pre-Production Checklist for Fixtures

- [ ] Every resource has a clear owner/run ID or lease ID.
- [ ] Cleanup is registered immediately after resource creation succeeds.
- [ ] Step-by-step setup failures still reclaim previously created resources.
- [ ] Cleanup runs in reverse order matching dependency relationships.
- [ ] Cleanup is idempotent and safely handles already-absent resources.
- [ ] Ownership guards prevent deleting resources of other runs/workers.
- [ ] Assertion failures do not bypass teardown.
- [ ] Cleanup failures are never swallowed and never mask the original error.
- [ ] Required evidence is captured before deleting resources.
- [ ] Resources retained for investigation have an owner, reason, and expiration.
- [ ] Run-level cleanup/TTL exists for process-kill scenarios.
- [ ] Tests cover partial setup failure, assertion failure, retries, and ownership mismatch.
- [ ] Reporting separates test results from cleanup results.

## 14. Maintaining Cleanup as the Test Suite Evolves

When adding new fixtures or resources, reviews must inspect both setup and teardown. Every resource-creating API must provide a way to query after timeout, ownership identification, and a corresponding reclamation operation. When dependencies change, update cleanup order so resources still used by a service are not deleted underneath it.

Monitor cleanup failure rates, leftover resource counts, teardown durations, and partial-setup frequency. If a test routinely leaves resources behind, do not simply increase timeouts or add retries; identify which allocation step failed to register cleanup, which operation is not idempotent, or which lease is not being revoked.

Reliable cleanup allows tests to fail while still returning the environment to a controlled state. When finalizers are registered at the right time, reclamation order is explicit, errors are fully reported, and run-level cleanup handles leftovers, teams can run tests in parallel without a single failing assertion corrupting subsequent runs.
