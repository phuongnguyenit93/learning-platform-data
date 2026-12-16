# Detecting Shared Data Causing Failures Under Parallel Execution

A test suite may run stably when executed sequentially but fail intermittently when distributed across multiple workers. A common cause is tests concurrently reading or modifying a shared resource: test accounts, carts, orders, database records, temporary files, cache keys, queues, network ports, or seed data. When multiple tests operate together, completion order is no longer deterministic. One test may read data after another test modified it, one test's cleanup may delete another test's data, or two workers may simultaneously create a record with a fixed identifier.

This practice guides investigating a bug that appears only during parallel execution, identifying shared data or resources, designing isolation, fixing fixtures, and verifying in CI. The overarching scenario is a checkout suite where multiple tests share a single account and a fixed cart. When run with one worker, tests refresh state one after another and all pass. When run with multiple workers, one test clears the cart while another is verifying payment, leading to erratic results.

## 1. Objectives and Expected Outcomes

After this practice, practitioners will be able to:

- Recognize symptoms of tests affected by shared data or resources.
- Reproduce the failure in a controlled manner by varying worker count and run order.
- Collect evidence linked to test ID, run ID, worker, seed, and data.
- Distinguish race conditions, state leakage, cross-cleanup, and environment errors.
- Locate shared resources across fixtures, factories, databases, caches, filesystems, and supporting services.
- Design dedicated data per test or worker, with cleanup respecting proper ownership.
- Verify tests run independently, sequentially, in parallel, and in CI.
- Document defects, impact scope, and before/after fix evidence.

The final output of this practice is a test suite free of order dependencies or unintended state sharing; each test has its own data, can be rerun, and yields consistent results under the target concurrency level.

## 2. Scenario and System Structure

Suppose the project has the following tests:

| Test ID | Behavior | Required Resources |
|---|---|---|
| `test_cart_total` | Verifies cart total amount | Account `qa-checkout`, cart ID `cart-001` |
| `test_payment_confirmation` | Confirms payment and creates order | Same account, cart ID `cart-001`, payment stub |
| `test_empty_cart_after_checkout` | Verifies cart is emptied after checkout | Same cart ID `cart-001` |
| `test_coupon_limit` | Verifies coupon usage limit | Coupon code `PROMO-TEST` with shared usage counter |

The account is created by a session-scoped fixture. The cart fixture has function scope, but each invocation resets and returns the exact same fixed cart ID. Teardown of `test_empty_cart_after_checkout` deletes items in the cart to prepare for the next run. Because the cart lives in a service external to the test process, fixture scope does not create an isolated data copy.

When run sequentially, tests typically finish in order and state is reset between tests. When run in parallel, the following sequence can occur:

1. Worker A reads cart `cart-001` to calculate the total.
2. Worker B confirms payment and begins deleting items from the cart.
3. Worker A re-reads the cart or queries items after Worker B deleted them.
4. Worker A's assertion receives a total of 0 or missing items.
5. The next run has a different execution order, so the error disappears.

This is an example of shared mutable state. Shared data is only safe when tests do not modify it, or when there is a clear synchronization mechanism and ownership contract. In most business tests, the better approach is to provision dedicated data per test.

## 3. Recognizing Symptoms of Shared-Data Failures

A failure may be related to shared data if one or more symptoms appear:

- Running each test individually passes, but running the suite in parallel fails.
- The failure depends on worker count, shard, ordering, or scheduling.
- Stack traces and assertions vary across runs on the same commit.
- Failures appear across different tests sharing the same account, tenant, cart, order, or key.
- A test fails after another test updates or cleans up data.
- The database reports unique constraint violations, deadlocks, serialization conflicts, or missing records.
- Files are overwritten, disappear, or have mixed contents when multiple tests run simultaneously.
- Cache or queue returns data belonging to another run/test.
- The failure disappears when running with `-n 0` or reducing worker count.

These symptoms are only initial hypotheses. Parallel failures can also result from CPU starvation, an overloaded database, improper timeouts, or infrastructure errors. Evidence linking tests and resources is needed before concluding.

## 4. Establishing a Baseline Before Making Changes

Before investigating, record the initial state so all runs can be compared:

- Commit SHA and build ID.
- Test runner, parallel plugin, and runtime versions.
- Full command, markers, filters, shards, and worker count.
- Dataset version, seed, account, tenant, and test resource identifiers.
- Environment, database/service versions, connection pool, and concurrency configuration.
- Test ID, run ID, worker ID, attempt, and timestamp of each failure.
- Application logs, query logs, or relevant traces if available.
- Run count and failure count; preserve both the first failure and retries.

Do not immediately reset the database or delete log files upon spotting a failure. Remaining state can be vital evidence to determine which test altered the data. When resetting to rerun, save a snapshot or export relevant records beforehand per project data policy.

## 5. Controlled Reproduction Matrix

Vary one factor at a time to find the trigger condition. With pytest and pytest-xdist, you can start with:

```bash
# One worker: establish sequential baseline
pytest -q -n 0 tests/checkout/

# Two workers
pytest -q -n 2 tests/checkout/

# Four workers
pytest -q -n 4 tests/checkout/

# Increase repetitions to observe instability
pytest -q -n 4 --count=20 tests/checkout/test_cart.py
```

The `--count` flag requires a supporting plugin, such as pytest-repeat; if the repository does not use this plugin, repeat via CI mechanisms or an appropriate runner command. Do not add a new plugin solely to run an example if project processes prohibit it.

Test matrix:

| Run | Configuration | Purpose |
|---|---|---|
| A | Single test, fresh process | Confirm the test passes standalone |
| B | Suspect test group, one worker | Determine if bug involves ordering or sequential state leakage |
| C | Same test group, two workers | Check interaction under concurrency |
| D | Same test group, CI worker count | Reproduce production-like CI conditions |
| E | Full suite sequentially | Find an earlier test leaving state behind |
| F | Full suite in parallel | Measure impact scope in the real suite |
| G | Rerun with new dataset/namespace | Determine whether leftover data corrupts results |

Keep commit, configuration, and dataset constant across comparisons except for the factor actively being changed. Changing worker count, seed, and dataset simultaneously makes it hard to tell which factor triggered the bug.

## 6. Identifying Involved Tests and Resources

When a failure appears, start from the failing test and trace back its resource read/write operations.

### Resource Mapping

| Resource Type | Common Sharing Pattern | Investigation Question |
|---|---|---|
| Database row | Same ID or same natural key | Which tests insert/update/delete this record? |
| Account/user/tenant | Fixed account in seed | Do tests change password, role, status, or tenant? |
| Cart/order/coupon | Fixed ID/code in fixture | Do tests concurrently modify state, items, or counters? |
| File/directory | Fixed temporary path | Do workers overwrite or delete another worker's files? |
| Cache | Shared key | Do TTL, invalidation, or namespaces collide? |
| Queue/topic | Consumers receiving shared messages | Do messages have correlation IDs and dedicated routing? |
| Port/process | Fixed port or process name | Do two tests start services on the same port? |
| External service | Shared sandbox account/API quota | Are there rate limits or state changes between requests? |

Search fixtures, factories, setup/teardown, helpers, seed scripts, and environment configs. A test might not mention `cart-001` directly, yet call a helper that creates a fixed cart. Follow the call chain to where IDs are generated and cleaned up.

### Correlating by Worker

Log worker ID alongside resource ID. If two workers log the same `cart-001` or `PROMO-TEST`, you have strong evidence of sharing. If each worker has its own resource yet still fails, broaden the investigation to supporting services, connection pools, or global state.

## 7. Distinguishing Concurrency Bug Patterns

Shared-data failures generally fall into these patterns:

| Pattern | Mechanism | Example |
|---|---|---|
| Write-write race | Two tests modify the same resource concurrently | Two workers decrement the coupon usage counter together |
| Read-write race | One test reads while another modifies/deletes | Total calculation reads cart while checkout test clears items |
| Cleanup interference | One test's teardown deletes data another test is using | Cleanup deletes all orders for a shared account |
| Duplicate creation | Multiple tests create the same fixed natural key | Two workers insert username `qa-user` |
| Stale shared state | Cache/global singleton retains data from prior test | Mock server or cache not reset between tests |
| Order dependency | Test outcome depends on a prior test having run | Test assumes coupon has remaining usage because prior test didn't use it |
| Resource collision | Two tests share a file, port, queue, or schema name | Workers overwrite `report.csv` |

Distinguishing the cause guides the fix. Unique constraint violations often point to duplicate creation; disappearing data after teardown points to cleanup interference; read values changing mid-run point to a read-write race.

## 8. Example Failing Test and Fixture

The illustrative code below uses a fixed cart ID. The fixture merely returns the ID without creating isolated state; each test's teardown deletes all items in the cart.

```python
import pytest

SHARED_CART_ID = "cart-001"

@pytest.fixture
def shared_cart(api_client):
    api_client.reset_cart(SHARED_CART_ID)
    yield SHARED_CART_ID
    api_client.clear_cart(SHARED_CART_ID)

def test_cart_total(api_client, shared_cart):
    api_client.add_item(shared_cart, sku="SKU-A", quantity=2)
    result = api_client.get_cart_total(shared_cart)
    assert result.total == 200

def test_empty_cart_after_checkout(api_client, shared_cart):
    api_client.add_item(shared_cart, sku="SKU-B", quantity=1)
    api_client.checkout(shared_cart)
    assert api_client.get_cart(shared_cart).items == []
```

When both tests run concurrently, each test's fixture resets the same cart. Teardown of the checkout test can delete the item just added by the total-calculation test. Having function scope on a fixture does not automatically make external data independent; it only invokes the fixture once per test. If two fixtures point to the same external record, they still share state.

## 9. Designing Data Isolation Principles

Each test should own its own mutable resources. Good design generally follows:

- **Unique identity:** generate unique IDs per test or worker; do not use fixed IDs for mutable data.
- **Explicit ownership:** know which test created the resource and which test is allowed to clean it up.
- **Narrow cleanup:** delete only records/files/messages created by the current test.
- **Deterministic setup:** initial state is explicitly constructed, not dependent on previously run tests.
- **Independent teardown:** one test's cleanup does not impact another test's resources.
- **Repeatability:** the same seed and input produce reproducible state, while runtime identifiers still avoid collisions.
- **No hidden global mutation:** avoid modifying global variables, singletons, environment, or shared caches without restoring them.

UUIDs, run IDs, worker IDs, or test IDs can be used for namespacing. Example:

```text
cart_id = test-cycle-8421-gw2-test-cart-total-<uuid>
```

Do not put sensitive data into identifiers. IDs should be easy to trace without containing emails, tokens, or personal data.

## 10. Fixing Fixtures with Dedicated Data per Test

One fix is to create a new cart per fixture invocation and clean up only that cart. Conceptual example:

```python
from uuid import uuid4
import pytest

@pytest.fixture
def isolated_cart(api_client, test_run_id, worker_id):
    cart_id = f"{test_run_id}-{worker_id}-{uuid4().hex}"
    api_client.create_cart(cart_id=cart_id)
    yield cart_id
    api_client.delete_cart(cart_id)

def test_cart_total(api_client, isolated_cart):
    api_client.add_item(isolated_cart, sku="SKU-A", quantity=2)
    result = api_client.get_cart_total(isolated_cart)
    assert result.total == 200

def test_empty_cart_after_checkout(api_client, isolated_cart):
    api_client.add_item(isolated_cart, sku="SKU-B", quantity=1)
    api_client.checkout(isolated_cart)
    assert api_client.get_cart(isolated_cart).items == []
```

`test_run_id` and `worker_id` in the example are project-provided fixtures/values; substitute the appropriate mechanism. UUIDs reduce collision risk, while run/worker prefixes aid traceability. If the API generates cart IDs itself, use the returned ID rather than specifying one if that is the system's true contract.

Cleanup should run in `finally` or fixture teardown so it executes even when assertions fail. However, cleanup should tolerate cases where the resource has already expired or been deleted; cleanup errors must be logged without masking the original error.

## 11. Isolating Databases and Transactions

Databases are often where shared data causes the hardest-to-detect bugs. Multiple strategies exist, each with limitations:

| Strategy | How It Works | Notes |
|---|---|---|
| Transaction per test | Test runs inside a transaction and rolls back on completion | Only rolls back operations on that connection/transaction; does not isolate effects from other workers |
| Database/schema per worker | Each worker uses its own database or schema | More resource-intensive, requires per-worker migrations and cleanup |
| Namespace/tenant per test | Each test has its own tenant or ID | Suitable if the application truly isolates data by tenant |
| Unique rows | Each test creates records with unique IDs/keys | Must ensure all queries and cleanup use unique IDs |
| Serialized access | Uses locks or runs sequentially for un-isolatable resources | Reduces concurrency and requires clear timeouts/lock ownership |

A transaction rollback on connection A does not undo committed operations on connection B. Therefore, do not assume a transaction fixture automatically solves multi-worker races. If the service handles requests via its own connection pool, a client-side test transaction may not wrap the operations the service executes.

If using per-worker schemas/databases, names should include run ID and worker ID, e.g., `test_8421_gw2`. Migrations must run on the exact schema before the worker starts; teardown must only drop schemas belonging to the current run after all tests complete.

## 12. Handling Shared Data That Cannot Be Newly Created

Some resources are not easily cloned: quota-limited sandbox accounts, hardware devices, pre-provisioned tenants, licenses, or external services. When dedicated instances cannot be created, consider:

1. Partitioning data regions within the shared resource if the system supports safe namespacing.
2. Using time-bounded locks with explicit ownership for segments that cannot run in parallel.
3. Running the group of tests dependent on that resource in a single worker or separate job.
4. Building simulators/fakes for tests that do not need real integration verification.
5. Using separate sandbox/test accounts per worker or suite if supported by the provider.

Locks are a coordination fallback when isolation is impossible, not the default choice. Ensure locks are released when a test times out or a worker stops, have TTLs, and handle stale locks. If a resource exists as a single instance and every test must mutate it, explicitly document the suite's concurrency limit instead of assuming safe parallel execution.

## 13. Isolating Files, Caches, Queues, and Supporting Services

Shared data does not reside only in the database.

### Filesystem

- Create dedicated temporary directories per run/test instead of writing a fixed `report.csv`.
- Use safe temporary file creation APIs and close handles after use.
- Clean up only the directory created by the test; do not delete shared parent directories.
- On Windows and Linux, check differences in file locking, path casing, and permissions.

### Cache

- Add a run/test namespace to mutable cache keys.
- Do not use common keys like `current_user` or `cart` in parallel tests.
- Check TTLs and invalidation; cleanup deletes only keys owned by the test.
- If a test must verify genuinely shared caching, design a dedicated controlled test and do not run it concurrently with tests modifying the same key.

### Queue and Event Bus

- Use dedicated correlation IDs and routing keys for tests.
- Test consumers must filter messages belonging to the current run/test.
- Clean up messages by correlation ID; do not purge an entire shared queue.
- Verify retries and duplicate deliveries do not cause other tests to receive the message.

### Ports and Processes

- Use dynamic ports or port reservation instead of hard-coding a port.
- Use unique process/container/network names per run/worker.
- Ensure process cleanup after timeouts and when workers are terminated.

## 14. Analyzing via Logs and Cross-Worker Timelines

To prove two tests interacted on the same resource, logs need the following fields:

- Timestamp with timezone or UTC.
- Test ID, run ID, worker ID, and attempt.
- Sanitized resource ID or namespace.
- Operation: create/read/update/delete/cleanup.
- Before and after state of the operation where applicable.
- Correlation ID, request ID, or transaction ID.
- Outcome, exception, and processing duration.

Example timeline:

| Timestamp | Worker | Test | Resource | Activity |
|---|---|---|---|---|
| 10:00:00.100 | gw0 | `test_cart_total` | `cart-001` | Add SKU-A |
| 10:00:00.130 | gw1 | `test_empty_cart_after_checkout` | `cart-001` | Reset cart |
| 10:00:00.180 | gw0 | `test_cart_total` | `cart-001` | Read items, receives empty list |
| 10:00:00.210 | gw1 | `test_empty_cart_after_checkout` | `cart-001` | Checkout and cleanup |

This timeline reveals that two tests shared the cart and reset/cleanup operations interleaved. Assertion error logs alone would not be enough to see this relationship. Operation logs help pinpoint the shared resource and actual execution order.

Do not log full payloads if they contain sensitive data. Synthetic resource IDs, controlled hashes, or operation types can be logged to correlate events without exposing contents.

## 15. Verification After Fixing

After replacing shared fixtures with dedicated data, do not merely rerun the failed test once. Verify in layers:

1. Run each test individually in a fresh process.
2. Run suspect test pairs on the same worker in both orders.
3. Run the suspect test group with two workers and with CI worker count.
4. Run the full suite sequentially.
5. Run the full suite in parallel at target concurrency.
6. Repeat enough times to check stability; record sample size and failure count.
7. Inspect database/files/cache/queues after the run to confirm no cross-cleanup or leftover data remains.
8. Confirm tests still detect real business regressions.

Acceptance conditions:

- Each test has its own resource ID per the design scope.
- No cleanup operation deletes another test's resources.
- No races/unique constraints/deadlocks related to shared data occur within the verification window.
- Results are consistent in supported sequential and parallel configurations.
- No increases in skips, retries, or quarantines to hide errors.
- Test discovery and test counts do not drop unintentionally.
- Logs and artifacts are sufficient to trace run, worker, test, and resource.

If failures persist, check whether there is a shared resource at another layer. For instance, carts are separate yet the account is still shared and one test locks the account; or database rows are separate yet cache keys remain fixed.

## 16. Integrating into CI/CD

CI needs to reproduce concurrency close to how the suite operates in practice. Specify:

- Worker count and shards.
- Test distribution strategy.
- How run IDs, worker IDs, and data namespaces are generated.
- How databases/schemas or tenants are provisioned.
- How cleanup runs after all workers finish.
- Retry policy and where each attempt is stored.
- How logs/artifacts are uploaded when a job fails or is cancelled.
- How mid-run worker crashes are handled and leftover resources reclaimed.

Example commands:

```bash
# Run suite sequentially for comparison
pytest -q -n 0 tests/checkout/

# Run in parallel at target worker count
pytest -q -n 4 tests/checkout/

# Rerun related test group after fixing
pytest -q -n 4 tests/checkout/test_cart.py tests/checkout/test_payment.py
```

Do not rely solely on local runs on high-CPU machines. CI may use containers, database services, network policies, and different quotas. Final verification must run on an image and configuration close to the actual gate.

Per-run resource cleanup should occur after all workers finish or are confirmed stopped. If cleanup runs while a worker is still active, it can recreate the exact race being addressed. Use a dedicated cleanup job conditioned on the completion status of the entire matrix/shard.

## 17. Defect and Evidence Management

If the bug disrupted the pipeline, file a defect or flaky-test issue. Contents should include:

- Summary describing the test and failure manifestation under parallel execution.
- Commit, build, CI run ID, and worker count.
- Test ID and potentially interacting tests.
- Sanitized dataset, seed, and resource IDs.
- Per-worker operation timeline.
- Failure frequency and sample size.
- Root-cause classification: shared row, cleanup interference, duplicate creation, cache/file/queue collision, or unknown.
- Pipeline impact, retry count, and lost time.
- Owner, next action, due date, and verification criteria.

If a mitigation such as sequential execution or quarantine is applied, record scope, approver, risk, expiry, and recovery plan. Do not close the defect simply because the test passed once after reducing workers; verify at the required concurrency level.

## 18. Complete Remediation Plan Example

Suppose CI shows `test_cart_total` failed 4 times in 50 runs using four workers; running standalone always passes. The timeline shows `test_empty_cart_after_checkout` clearing the same `cart-001` while the total-calculation test is running.

Remediation plan:

1. **Triage:** classify as a test data isolation issue, assign QA Automation owner, and save the 4 run IDs.
2. **Confirm:** run the two tests on one worker and multiple workers; observe resource IDs in logs.
3. **Analyze:** identify the fixture returning a fixed cart and teardown clearing all items.
4. **Design fix:** create a dedicated cart per test, add run/worker prefix and UUID, clean up only that cart ID.
5. **Check secondary layers:** verify accounts, coupons, and payment stubs do not share mutable state either.
6. **Retest:** run each test, test pair in both orders, sequential suite, and four-worker parallel suite.
7. **Regression:** confirm checkout still empties only its own cart without affecting other carts.
8. **CI verification:** run on the pipeline's runner image and database service, save reports and artifacts.
9. **Close issue:** close only after passing the verification window with no related failures under target conditions.

If this test group must temporarily run sequentially, record it as a mitigation with an expiry date and an owner responsible for restoring parallelism. Serializing reduces impact but does not prove data is isolated.

## 19. Investigation Report Template

```text
SHARED TEST DATA INVESTIGATION

Issue ID:
Test cycle / CI run:
Commit SHA:
Runner / environment:
Worker count / shard strategy:

Failing test IDs:
Related test IDs:
Failure frequency / sample size:
Reproduction command:
Dataset version / seed:

Shared resource type:
Resource identifier (redacted if needed):
Operations observed:
Timeline / correlation IDs:
Root cause:
Evidence links:

Fix:
Owner:
Mitigation (if any):
Verification matrix:
Residual risk:
Decision / approver:
```

This template helps others reproduce the investigation and understand why the team concluded shared state was involved. Link to logs/traces/artifacts instead of pasting sensitive payloads into the ticket.

## 20. Checklist for Detecting and Fixing Shared-Data Bugs

### Reproduction and Investigation

- [ ] Confirmed standalone and sequential test baseline results.
- [ ] Tested different worker counts and CI-like configurations.
- [ ] Saved commit, run ID, test ID, worker, seed, and dataset.
- [ ] Preserved logs and data state before resetting.
- [ ] Mapped resource reads/writes/cleanups of related tests.
- [ ] Correlated timelines to identify interleaved operations.

### Fix and Verification

- [ ] Each test owns dedicated mutable data or has an explicitly designed lock mechanism.
- [ ] IDs/namespaces do not collide across runs, workers, and tests.
- [ ] Cleanup affects only resources created by the current test.
- [ ] Scope of transactions, databases/schemas, and connections is properly understood.
- [ ] Files, caches, queues, ports, and supporting services are isolated where needed.
- [ ] Ran standalone, in pairs, sequentially, and in parallel.
- [ ] Verified at target concurrency and CI image.
- [ ] Did not increase retries/skips/quarantines to mask the failure.
- [ ] Regression and post-fix evidence have been saved.

## Conclusion

Failures that appear only during parallel execution usually signal that tests are sharing mutable state or contending for resources. Effective investigation reproduces the issue by controlled variation of worker counts, logs by test/worker/resource, and builds a timeline of reads, writes, resets, and cleanups. Fixes should provision dedicated data per test, restrict cleanup by ownership, and isolate databases, files, caches, queues, or supporting services appropriately. Only when tests pass in both sequential and parallel modes on the target CI configuration, with no cross-side-effects and preserved business coverage, does the team have sufficient evidence to close the issue.
