# Fixtures, Setup Steps, and Cleanup Steps

## Learning Objectives

A test case does not start from a blank slate. To test meaningful behavior, a test often requires accounts, data, permissions, configurations, or resources in a known state. After running, those resources may need to be restored or deleted so they do not affect subsequent runs. If preparation is unclear, tests easily become order-dependent, use stale data by mistake, or fail intermittently. If cleanup is unsafe, tests can leave behind junk data or accidentally delete another test's resources.

Fixtures, setup steps, and cleanup steps form the data and resource lifecycle of a test. Good design makes tests reproducible, isolated, readable, and independently runnable in a suite or pipeline.

After this lesson, learners can:

- Distinguish fixture, setup, teardown, and test data.
- Identify preconditions, resources to create, and post-conditions to restore.
- Choose the appropriate fixture scope: per test, class, module, session, or run.
- Design deterministic, clear, and safely repeatable setup.
- Write teardown following the principle of cleaning only resources owned by the test.
- Handle setup failures, test failures, and cleanup failures without masking the original cause.
- Isolate data when tests run in parallel, retry, or get aborted mid-run.
- Choose among transaction rollback, API cleanup, seed scripts, and disposable environments.
- Evaluate fixture quality by reproducibility, independence, and maintenance cost.

## 1. What Are Fixture, Setup, and Teardown?

Three related concepts that are not synonymous.

A **fixture** is the data, state, or resource prepared for a test to use. A fixture can be an in-memory object, a database record, an account, a file, a queue, a mock server, or a pre-built environment.

**Setup** consists of the steps putting the system into the required state before executing the action under test. Setup may create fixtures, configure dependencies, log in, grant permissions, or verify preconditions.

**Teardown** consists of the concluding steps to release resources, delete temporary data, restore configuration, or close connections after a test finishes or fails.

Example test verifying a customer creating an order:

- Fixture: test customer, in-stock product, cart, and shipping address.
- Setup: create data, log customer in, verify product is in stock, and open cart.
- Test action: send create-order request.
- Teardown: delete test order and cart, release allocated data or namespace.

A fixture may be used by multiple tests, which does not mean every test should share the same mutable record. Sharing strategies must be based on scope, state, and conflict risk.

### 1.1. Fixtures Are More Than Just Data

Fixtures may include:

- Business data: accounts, orders, products, balances.
- Configuration: feature flags, locale, timezone, quota limits.
- Identity and permissions: users, roles, test tokens.
- Resources: temporary files, directories, sockets, queues, database schemas.
- Dependencies: stub servers, fake repositories, test containers.
- Time and randomness: fixed clock, random seed.

What they share is that fixtures help establish predictable and controllable conditions.

### 1.2. Setup and Teardown Belong to the Test Lifecycle

A test typically follows this sequence:

1. Prepare environment and fixtures.
2. Verify preconditions.
3. Execute the action under test.
4. Observe results and compare against expected results.
5. Clean up or restore state.

This can be described using the Arrange–Act–Assert structure:

- **Arrange:** setup and fixtures.
- **Act:** the action under test.
- **Assert:** comparing actual result with expected result.
- **Cleanup:** teardown and resource release.

Cleanup is not an assertion. A test that FAILED still needs to be cleaned up if possible; successful teardown likewise does not turn a FAIL test into a PASS.

## 2. Identifying Required State Before Writing Setup

Good setup starts from test requirements and preconditions, not from generating huge amounts of data.

### 2.1. Write Out Preconditions Clearly

Example requirement: a customer may cancel an order only when the order is in PENDING state.

Preconditions may be:

- Order exists.
- Order belongs to the logged-in customer.
- Order is in PENDING state.
- Order has not been handed over to shipping.
- User has permission to cancel orders.

Setup only needs to create or configure these conditions. If the test is not testing emails, there is no need to stand up the entire real email sending system.

### 2.2. Distinguish Preconditions from the Action Under Test

If the objective is testing cancellation behavior, setup may create an order in PENDING state. Do not call the cancel operation itself inside setup and then claim the test is testing cancellation.

If the objective is testing the transition from CREATED to PENDING, setup must create the order in CREATED; the test action then executes the transition to PENDING.

Putting the action under test inside setup leaves the test no longer verifying what it needs to prove.

### 2.3. Create Only Necessary Data

Excess data slows down setup and adds dependencies. A test checking a fee calculation rule may only need one customer, one cart, and one address. Creating extra purchase history, notifications, unrelated products, or extra accounts can make the test harder to understand.

Use the minimum data sufficient to create the needed state while preserving mandatory business constraints.

## 3. Designing Clear and Reproducible Fixtures

A good fixture indicates which situation the data represents and how it can be recreated.

### 3.1. Name by Meaning

Fixture names should describe state or objective:

- `customerWithActiveSubscription`
- `orderPendingPayment`
- `inventoryAtZero`
- `couponExpired`
- `accountWithoutTransferPermission`

Avoid meaningless names like `data1`, `userA`, or `recordTemp` if readers cannot tell the state or purpose.

### 3.2. Use Factories or Builders

A factory creates objects with preset configurations; a builder lets you set specific attributes while other attributes use valid defaults.

Conceptual example:

~~~python
def make_customer(**overrides):
    customer = {
        "name": "Test Customer",
        "email": "customer@example.test",
        "status": "ACTIVE",
        "role": "CUSTOMER",
    }
    customer.update(overrides)
    return customer

def make_order(customer_id, **overrides):
    order = {
        "customer_id": customer_id,
        "status": "PENDING",
        "total": 100000,
        "currency": "VND",
    }
    order.update(overrides)
    return order
~~~

Factories create consistent data and reduce duplication. However, default values must be valid under current rules. If defaults silently change over time, many tests may change behavior unintentionally.

### 3.3. Distinguish Default Fixtures from Specialized Fixtures

You can have a default customer fixture for most tests and a separate fixture for locked accounts or missing permissions. Do not modify the default fixture to satisfy one special test if that change gives every other test a different state.

For special situations, prefer passing explicit parameters or creating a fixture whose name describes its purpose.

### 3.4. Data with Deterministic Identifiers

In a standalone test, IDs can be auto-generated. In replay or integration testing, deterministic IDs may be needed to correlate logs and data. Either way, avoid collisions across tests or runs.

A common approach is adding a namespace per test run:

~~~text
runId = RUN-2026-12-14-001
customerId = RUN-2026-12-14-001-CUSTOMER-01
orderId = RUN-2026-12-14-001-ORDER-01
~~~

Deterministic IDs do not mean data must be shared. Namespaces help trace and clean up within the right scope.

## 4. Choosing Fixture Lifecycle Scope

Fixtures can be created once per test, per test group, or per session. Wider scopes can lower average setup cost, but increase the risk of shared state and order dependencies.

| Scope | Creation time | When suitable | Main risk |
| --- | --- | --- | --- |
| Function/test | Before each test | Mutable data needing high isolation | Repeated setup, slower execution |
| Class | Before test group in class | Shared resources with minimal mutation | Tests may affect each other |
| Module/file | Once for test group in file | Expensive resources with stable state | Hard cleanup if one test mutates it |
| Session/run | Once for entire session | Shared servers, containers, or configurations | Wide blast radius, state leakage |

### 4.1. Prefer Small Scopes for Mutable Data

If tests change balances, order statuses, or quotas, per-test fixtures are usually safer. Each test gets its own initial state and can run independently.

### 4.2. Share Immutable Resources

A test binary, pre-created schema, or read-only server can be shared if no test mutates it. Ensure the fixture is genuinely immutable throughout shared usage.

### 4.3. Do Not Use Wide Scopes Just for Speed

If one shared account is used across hundreds of tests because setup is slow, tests may become order-dependent. When one test locks the account or alters permissions, many subsequent tests fail in hard-to-explain ways.

Performance optimization should start by reducing data creation cost, using fast containers or transactions, rather than unsafely sharing mutable state.

## 5. Ordered Setup and Dependency Management

Setup may require multiple steps. The order must reflect dependency relationships.

Example creating an order:

1. Initialize test namespace.
2. Create customer.
3. Create shipping address belonging to customer.
4. Create product and inventory.
5. Create cart referencing customer and product.
6. Verify preconditions.

If creating the cart runs before the customer or product exists, setup fails due to wrong ordering.

### 5.1. Explicit Dependency Modeling

Each fixture should declare the other fixtures it requires. For example, `orderFixture` depends on `customerFixture`, `addressFixture`, and `cartFixture`. Avoid implicitly relying on another test having created the data.

### 5.2. Observable Step-by-Step Setup

If setup fails at step four, logs should show which step failed and which resources were created beforehand. This enables partial cleanup and avoids leaving junk data behind.

### 5.3. Verifying Setup

After creating fixtures, verify important attributes:

- ID was created and is accessible.
- State is correct.
- Foreign-key relationships or links are correct.
- Permissions and quotas are correct.
- Data is stored with the right type and value.

Do not rely solely on a "created" message from a helper. A setup API may return success while data is processed asynchronously; wait or verify readiness deterministically.

## 6. Safe Teardown

Teardown needs to release the exact resources that the test created or owns. Insufficient cleanup can break later tests; overly broad cleanup can delete someone else's data.

### 6.1. Clean Up Only Test-Owned Resources

Each run should know which resources belong to it:

- Dedicated namespace or prefix.
- List of created IDs.
- Dedicated temporary directory.
- Containers or processes started by the test.
- Dedicated test queues or topics.

Cleanup should use an explicit list of IDs or namespace. Avoid broad conditional deletes like deleting all PENDING orders in the test database if other tests also use that data.

### 6.2. Teardown in Reverse Order

If setup created A then B depending on A, teardown usually deletes B before A:

1. Delete or release order.
2. Delete cart.
3. Delete address.
4. Delete customer.
5. Delete product or namespace if owned by the test.

Reverse order avoids foreign-key violations or deleting a resource while dependent objects still exist.

### 6.3. Cleanup Must Be Idempotent

An idempotent cleanup can run multiple times without causing wrong effects. If a resource has already been deleted, subsequent cleanup runs should handle it safely per contract.

Examples:

- Delete file if it exists.
- Close connection if still open.
- Revoke test token if not yet revoked.
- Delete record by ID within dedicated namespace.

Do not treat every "not found" error as critical if cleanup's goal is ensuring the resource no longer exists. Still, distinguish not-found errors from permission or connection errors.

### 6.4. Do Not Mask Test Failures with Cleanup Errors

If the main assertion fails and teardown also fails, the report must preserve both pieces of information. Do not let a cleanup exception overwrite the original failure.

Good handling:

- Preserve the main test exception or result.
- Log the cleanup error separately.
- Continue cleaning up independent resources if safe.
- Flag the run as having a cleanup error for investigation.

### 6.5. Cleanup on Partial Setup Failure

Setup might create a customer and then fail creating an address. Teardown still needs to delete the created customer. Therefore, record resources immediately upon creation rather than waiting for all setup to finish before saving the list.

If the framework supports finalizers or cleanup callbacks, register cleanup right after creating each resource.

## 7. Common Cleanup Strategies

| Strategy | How it works | Suitable when | Limitations |
| --- | --- | --- | --- |
| Transaction rollback | Run test in transaction then roll back | Database tests within same transaction boundary | Does not undo side effects outside DB or in separate transactions |
| Delete by ID/namespace | Delete resources created by run | API tests and business data | Requires tracking all IDs and relationships |
| Reset fixture | Restore data to standard state | Controlled reusable data | May affect other tests if shared |
| Disposable database/container | Destroy entire temporary environment | Integration tests needing clean slate | Environment creation cost |
| Temporary directory/file | Create and delete dedicated directory | File and import/export tests | Must handle open file handles |
| Queue cleanup | Purge or isolate test messages | Asynchronous tests | Deletes others' messages if queue is shared |

### 7.1. Transaction Rollback

Rollbacks are fast and clean for many database tests. However, if code opens separate transactions, calls other services, or publishes external messages, a rollback in the test runner cannot reverse all side effects.

Do not assume every integration test can roll back everything. Identify transaction boundaries and external effects.

### 7.2. Deleting by Namespace

Per-run namespaces are useful when data is created via APIs or across multiple services. Cleanup can locate resources carrying that namespace and delete them in dependency order.

Namespaces must be generated uniquely and never reused concurrently. Log the namespace so manual cleanup is possible if a pipeline gets canceled.

### 7.3. Disposable Environments

For tests needing a clean database or broker, spin up a temporary container or environment and destroy it after running. This reduces leftover-data risks, though creation time, resources, and artifacts to retain on failure must be managed.

## 8. Handling Setup and Teardown in Frameworks

Frameworks usually provide hooks or fixture lifecycles. Names differ, yet the general principle remains: prepare before, execute test, and release after.

### 8.1. Per-Test Fixture Example in pytest

~~~python
import pytest

@pytest.fixture
def customer(api_client):
    created = api_client.create_customer({
        "name": "Test Customer",
        "email": "customer@example.test",
    })

    customer_id = created["id"]
    try:
        yield created
    finally:
        api_client.delete_customer(customer_id)

def test_customer_can_be_read(api_client, customer):
    result = api_client.get_customer(customer["id"])
    assert result["name"] == "Test Customer"
~~~

The fixture creates the customer before the test uses it and cleans up in `finally`. If the assertion fails, the `finally` block still executes in normal exception cases.

This example assumes the cleanup API can delete customers and the fixture creates no irreversible side effects. In practice, record the ID immediately after creation and handle cleanup errors separately.

### 8.2. Class-Level or Suite-Level Setup/Teardown

Some frameworks support hooks like `beforeEach`/`afterEach`, `setUp`/`tearDown`, or `beforeAll`/`afterAll`. Hooks running once per test provide strong isolation; hooks running once per suite save cost but require managing shared state.

Hook names do not guarantee safety scope. Check exactly how the framework invokes hooks when a test fails, is skipped, times out, or a worker is killed.

### 8.3. Using Context Managers or try/finally

For files, sockets, or connections, context managers release resources even when exceptions occur:

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

def test_export_creates_file():
    with TemporaryDirectory(prefix="test-export-") as temp_dir:
        output = Path(temp_dir) / "report.csv"
        export_report(output)
        assert output.exists()
        assert output.stat().st_size > 0
~~~

Upon exiting the `with` block, the temporary directory is cleaned up. Do not write test outputs into shared directories or user home directories.

## 9. Isolating Fixtures in Parallel Execution

Tests running in parallel may create, read, or delete resources concurrently. Sharing IDs or namespaces can cause one test to break another.

### 9.1. Dedicated Namespace per Run

Generate a run ID or worker ID and attach it to every resource:

~~~text
namespace = "test-" + runId + "-" + workerId
orderId = namespace + "-order-01"
customerId = namespace + "-customer-01"
~~~

Cleanup deletes only resources within that run's namespace.

### 9.2. Avoid Mutable Shared Data

A read-only product fixture can be shared if no test changes stock or price. If tests mutate stock, use separate copies or transaction resets.

### 9.3. Synchronize Limited Resources

If tests must share a sandbox account or limited quota:

- Allocate resources with locks or leases.
- Prevent two tests from mutating the same state concurrently.
- Release the lease in teardown.
- Provide an expiration mechanism if a worker crashes.

Do not solve race conditions by arbitrarily increasing sleeps. Use locks, barriers, or appropriate coordination mechanisms.

## 10. Asynchronous Setup and Long-Lived Resources

Some fixtures are created asynchronously: message queues, background jobs, email sinks, or service startup. Setup needs to wait for observable readiness instead of waiting a fixed amount of time.

### 10.1. Wait for Conditions Instead of Fixed Sleeps

For example, after sending a message, the test can wait until the message appears or the timeout expires:

~~~python
deadline = monotonic_now() + 10
while monotonic_now() < deadline:
    if message_is_available(test_correlation_id):
        break
    wait_briefly()
else:
    raise TimeoutError("Test message was not observed")
~~~

This snippet is pseudocode. In projects, use framework synchronization helpers and bounded timeouts. Record correlation IDs to wait only for messages belonging to the current test.

### 10.2. Teardown When Workers Are Terminated

`Finally` or `afterEach` are not guaranteed to run if a process is killed, power fails, or a CI runner is canceled abruptly. For long-lived resources, also add:

- Auto-expiring TTL or lease.
- Timestamped namespaces.
- Periodic cleanup jobs in test environments.
- Safe manual cleanup instructions.
- Orphan resource tracking.

Periodic cleanup must only touch test-managed namespaces and use clear filter criteria.

### 10.3. Do Not Delete Data Needed for Investigation

When a test fails, snapshots or records may need to be retained for debugging. Policies can retain failure data for a short window before cleanup. Distinguish artifacts needing retention from active run resources needing release.

## 11. Fixtures and Readable Test Structure

Fixtures should clarify test context rather than obscure it.

### 11.1. Arrange–Act–Assert–Cleanup

Example:

~~~text
Arrange:
- Create customer with order cancellation permission.
- Create order in PENDING state.
- Verify order belongs to customer.

Act:
- Submit order cancellation request.

Assert:
- Response succeeds.
- Order transitions to CANCELLED.
- No shipment is created.

Cleanup:
- Delete test order and customer fixtures under test namespace.
~~~

Readers can understand what the test verifies and what data enables that behavior.

### 11.2. Avoid Overly Clever Fixtures

A fixture may automatically create many objects, call multiple APIs, and change configurations. If a test calls a helper named `createOrder` that silently creates a customer, address, payment, and inventory, readers struggle to see the actual preconditions.

Keep fixtures small, name them clearly, and allow viewing or accessing created IDs. If setup has a complex workflow, split it into descriptively named steps.

### 11.3. Avoid Setup Duplicating Product Logic

Do not create data by calling the very product flow under test if the objective is testing that flow. For example, an order creation test should not call the `createOrder` API in setup and then check the created order.

Factories or test admin APIs can establish initial state, but be aware of any validations or side effects they bypass. If setup takes a different path from production, document the limitation.

## 12. Handling Errors in the Fixture Lifecycle

Both setup and teardown can fail. The test framework must retain enough context so the team knows which phase failed.

### 12.1. Setup Failure

If setup fails to establish preconditions, the test never actually ran. Do not mark product FAIL solely because setup errored. Classify by cause:

- BLOCKED due to environment or dependency.
- Setup/testware failure due to broken fixture or script.
- Product FAIL if the product operation itself ran under valid conditions and produced a discrepancy.

### 12.2. Assertion Failure

When an assertion fails, teardown should still be attempted if safe. Save actual results, logs, and IDs before deleting data needed for investigation.

### 12.3. Teardown Failure

Cleanup failures should not be ignored. They can pollute data for later tests or leak resources. Reports should retain:

- Main test result.
- Cleanup result.
- Unreleased resources.
- How to safely re-run cleanup.

If the main test PASSES but cleanup FAILS, the overall run may need a distinct status or cleanup warning. Do not declare the pipeline completely clean.

### 12.4. Partial Cleanup

If there are multiple independent resources, cleanup should try releasing the remaining ones even if one step fails. For example, do not let a file deletion error prevent closing sockets or releasing leases.

However, do not continue deleting if state is unknown and the operation risks hitting the wrong resources. In that case, stop the risky cleanup, log it, and request investigation.

## 13. Security and Safety of Fixtures

Fixtures may contain user-like data or access secrets.

Principles:

- Use synthetic accounts and mock data.
- Never hardcode secrets in source code or fixtures.
- Retrieve credentials via a secret store or secure environment mechanism.
- Limit permissions of test accounts.
- Never point setup/teardown at production.
- Never clean up using broad conditions or unverified IDs.
- Mask sensitive information in logs and artifacts.
- Limit retention duration of fixtures and snapshots.

Before running cleanup, verify the environment and namespace. A delete command valid on staging can cause data loss if an endpoint accidentally points to production.

## 14. End-to-End Example: Order Cancellation Test

Requirement: an authorized customer can cancel an order in PENDING state. After successful cancellation, the order transitions to CANCELLED and no shipment is created.

### 14.1. Required Fixtures

| Fixture | Required state |
| --- | --- |
| Customer | ACTIVE, permitted to access order |
| Order | PENDING, belonging to customer |
| Address | Valid, linked to order |
| Shipment | Does not exist yet |
| Auth context | Test token with appropriate role |

### 14.2. Setup

1. Create dedicated namespace for the test run.
2. Create customer and store customer ID.
3. Create address belonging to customer.
4. Create order in PENDING state.
5. Create auth context for customer.
6. Read order back and verify state and owner.
7. Verify no shipment exists yet.

### 14.3. Action and Assertions

1. Send cancel-order request using auth context.
2. Verify successful response.
3. Read order back.
4. Verify CANCELLED status.
5. Verify no shipment exists.
6. Verify no contract-violating side effects were emitted.

### 14.4. Teardown

1. Delete test shipment resource if any.
2. Delete order.
3. Delete address.
4. Delete customer.
5. Revoke token or auth context.
6. Verify namespace is clean or log remaining resources.

If the test fails because the order did not transition state, save logs and order ID before cleanup. If data must be kept for investigation, flag the fixture for retention per policy and do not delete manually outside the process.

### 14.5. Testing the Setup-Error Case

If creating the customer succeeds but creating the address fails, teardown must know the customer was created and delete it. Do not wait until the entire fixture finishes before recording IDs.

## 15. Evaluating Fixture Quality

Good fixtures balance clarity, stability, speed, and maintenance cost.

| Criterion | Good sign | Risk sign |
| --- | --- | --- |
| Clarity | Name and state reflect objective | Helper creates lots of hidden data |
| Reproducibility | Same setup yields equivalent conditions | Depends on time or external data |
| Isolation | Run has dedicated namespace and data | Multiple tests mutate one record |
| Simplicity | Creates only needed data | Setup stands up unrelated systems |
| Safety | Cleanup touches only owned resources | Broad conditional deletes |
| Recoverability | Cleanup is idempotent and has TTL | Leftover resources after crash |
| Observability | Logs IDs, setup steps, and verification results | Only logs "setup failed" |
| Maintainability | Fixtures tied to contracts and versions | Defaults change silently |

### 15.1. Measuring Setup Cost

If setup takes up most of the suite runtime, measure:

- Environment creation time.
- Fixture creation time.
- Test action execution time.
- Cleanup time.
- Failure rate caused by setup or teardown.

Then optimize the costliest part. You can share immutable servers, use transactions, batch-create fixtures, or run tests in parallel with isolated namespaces.

### 15.2. Tracking Stale Fixtures

When schemas or APIs change, fixtures may become invalid. Use contract validation or a periodic fixture verification test group. Do not let old fixtures silently convert to new defaults and alter test meanings.

## 16. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Setup creates too much data | Slow and hard-to-read tests | Create only data needed for preconditions |
| Shared mutable fixtures | Order-dependent tests interfering with each other | Per-test fixtures or isolated namespaces |
| Setup runs the action under test | Test fails to test right objective | Move action under test to Act |
| Not verifying fixture after creation | Test runs on wrong state | Read back and verify preconditions |
| Teardown deletes broadly | Can delete other tests' data | Delete by owned ID/namespace |
| Cleanup only on test PASS | Failures leave junk resources | Use `finally`/finalizers and partial cleanup |
| Cleanup masks primary error | Loses original failure cause | Report test error and cleanup error separately |
| Fixed sleep for async setup | Flaky and slow | Wait for condition with timeout |
| No handling for killed workers | Orphaned resources | TTL, leases, and cleanup jobs |
| Default fixture silently changes | Many tests change behavior | Version fixtures and review changes |
| Hardcode secrets or real data | Security risk | Secret stores and synthetic data |
| Share resources for speed without measuring risk | Race conditions and flaky tests | Measure cost, isolate, share only immutable resources |

## 17. Setup and Teardown Review Checklist

1. **Objective:** Do fixtures accurately reflect the test's preconditions?
2. **Minimalism:** Is there any unnecessary data or resource?
3. **Clarity:** Do fixture names describe state and purpose?
4. **Dependencies:** Are setup and teardown orders clearly declared?
5. **Verification:** Does setup verify state after creation?
6. **Scope:** Does the fixture have the smallest suitable lifetime?
7. **Isolation:** Do parallel tests collide on IDs or state?
8. **Cleanup:** Are only resources owned by the test deleted?
9. **Idempotency:** Is re-running cleanup safe?
10. **Failure:** Are partial setup failures or aborted tests handled?
11. **Evidence:** Does cleanup preserve logs and data needed for investigation?
12. **Security:** Do fixtures contain secrets or personal data?
13. **Recoverability:** Are there TTLs or orphan cleanup mechanisms?
14. **Maintenance:** Are fixtures versioned and checked when contracts change?

## 18. Self-Check Exercise

A test checks refunding a paid order. The test needs:

- An active customer.
- An order in PAID state.
- A confirmed payment transaction.
- A test account with refund permission.
- After the operation, the order transitions to REFUNDED and only one refund record exists.

Design the fixtures, setup, assertions, and teardown. Then consider the situation where setup creates the order successfully yet fails creating the payment transaction; and the situation where an assertion fails while cleanup fails to delete the refund record.

<details>
<summary>Suggested Answer</summary>

**Fixtures**

- Run-specific customer ID, ACTIVE state.
- Order belonging to customer, PAID state.
- Payment transaction referencing order, SETTLED state.
- Auth context with refund permission.
- Namespace for tracing order and refund.

**Setup**

1. Create namespace.
2. Create customer and store ID.
3. Create order in PAID state via an appropriate seed mechanism.
4. Create confirmed payment transaction.
5. Create auth context.
6. Read order and transaction back to verify linkage, state, and amount.

If creating the transaction fails, the test has not run the refund action. Mark as setup failure or BLOCKED per cause; clean up the created customer/order according to the actual resource list.

**Act and Assert**

- Send refund request with specified amount and reason.
- Verify response.
- Read order back in REFUNDED state.
- Verify exactly one refund record linked to the right payment transaction.
- Verify no duplicate refund created.

**Teardown**

- Save logs, response, and IDs before cleanup.
- Delete refund record, transaction, order, and customer in dependency order, or roll back/reset namespace.
- Revoke auth context.
- If deleting the refund fails, log the cleanup error separately, preserve the original assertion result, and flag remaining resources for reprocessing. Do not run broad deletes.

</details>

## Key Takeaways

Fixtures describe the data and resources a test needs; setup puts the system into the precondition state; teardown releases or restores what the test created. Design minimal, clearly named fixtures with explicit dependencies and appropriate lifecycle scopes. Setup must verify real state after creation. Teardown must be safe, idempotent, clean up only test-owned resources, and never mask the original failure. When running in parallel or asynchronously, use namespaces, leases, timeouts, and recovery cleanup so tests stay independent, reproducible, and easy to investigate.