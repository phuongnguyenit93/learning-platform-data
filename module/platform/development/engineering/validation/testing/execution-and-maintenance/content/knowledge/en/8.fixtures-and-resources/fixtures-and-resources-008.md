# Verifying Cleanup Without Masking the Original Failure

A test can validly uncover a product defect while still leaving temporary data or resources behind in the environment. Consequently, test suites use fixtures, teardowns, or finalizers to delete records, close connections, stop containers, revoke accounts, and release resources after execution. These steps are essential, yet they can fail themselves.

A dangerous situation arises when a test hits an initial failure, and then cleanup raises another error that causes reports to show only the cleanup error. Investigators can lose track of why the test originally failed. The opposite scenario is also harmful: cleanup is skipped or cleanup errors are swallowed, causing tests to report success while garbage data or leaked resources remain in the environment.

**Cleanup without masking the original failure** means the system must preserve both the test verification outcome and the cleanup outcome. If both fail, the report must present both with separate context and evidence. If the test passes but cleanup fails, the run must still report an operational failure or incomplete state per policy. If the test fails and cleanup succeeds, the original test failure must remain intact.

This lesson presents how to design fixture and resource lifecycles, organize safe teardowns, preserve primary and secondary errors, handle partial setup failures, verify cleanup, and integrate into CI/CD so results stay reproducible and traceable.

After this lesson, learners can:

- Distinguish setup, fixture, teardown, finalizer, and cleanup.
- Explain how cleanup errors can mask or erase original failure information.
- Design cleanup that is idempotent and acts only on resources owned by the test.
- Register cleanup immediately upon resource creation, even when setup has not finished.
- Keep test-phase and teardown-phase errors separate in reports.
- Aggregate primary errors and cleanup errors when a resource-management helper coordinates both.
- Verify cleanup truly completed and left no orphaned resources behind.
- Manage timeouts, retries, parallel execution, and evidence in CI/CD.

## 1. Fixture and Test Resource Lifecycle

### 1.1. Phases of a Test

A test may use external resources such as database records, accounts, buckets, queues, containers, temporary files, or mock servers. The lifecycle typically has four phases:

1. **Setup:** create or prepare initial state.
2. **Execution:** run the behavior under test and assert outcomes.
3. **Teardown:** release resources or restore state.
4. **Verification:** confirm resources were cleaned up as required.

A fixture is a mechanism encapsulating setup and teardown so multiple tests share a consistent way of preparing resources. A finalizer is an action registered to run when a test or fixture lifecycle ends. Cleanup is the actual work, such as deleting records, closing files, or stopping services.

Never treat simply calling a delete function as proof that cleanup succeeded. Verify post-cleanup state—for example, querying to confirm the record is gone, the container has stopped, or the connection has closed.

### 1.2. Errors That Can Occur in Each Phase

| Phase | Error example | Impact |
|---|---|---|
| Setup | Failed to create temporary account or database | Test cannot run yet; partial resources may already exist |
| Execution | Assertion failed or API returned wrong result | Product or test defect requiring investigation |
| Teardown | Record deletion failed, closing connection timed out | Resources still exist; environment may be dirty |
| Verification | Cleanup returned success yet resource remains | Run looks clean while actual state was not restored |

A test run can encounter multiple errors simultaneously. For example, an assertion detects an incorrect balance while the test account deletion API returns an error because a dependent service is unavailable. Both pieces of information matter: the balance error is a test finding; the account deletion error is a cleanup issue needing separate handling.

### 1.3. Distinguishing Primary Failures and Cleanup Failures

In this lesson:

- **Primary failure:** an error occurring in the operation the test is verifying, usually an assertion, application exception, or test execution error.
- **Cleanup failure:** an error occurring while releasing or restoring resources.
- **Setup failure:** an error during resource preparation.
- **Verification failure:** cleanup ran, yet post-conditions did not pass.

The term "primary failure" describes investigation order and intent; it does not mean cleanup errors are always less severe. Cleanup failures can cause data leaks, costs, or failures in other tests. The system must keep both errors and classify their impacts separately.

## 2. Why Can Cleanup Mask the Original Failure?

### 2.1. An Exception in `finally` Can Replace an Earlier Exception

In many languages, if the test section throws an exception and a `finally` block subsequently throws another exception, the cleanup exception can become the prominent error readers see first.

Python example:

```python
try:
    assert actual_balance == expected_balance
finally:
    delete_test_account(account_id)  # If this fails, traceback may focus on cleanup
```

This code still attempts cleanup, yet if the deletion also raises an exception, how results are presented can obscure the assertion failure. Never assume `finally` automatically preserves all errors cleanly.

### 2.2. Swallowing Cleanup Errors Causes False Test Status

Another anti-pattern is ignoring all exceptions:

```python
try:
    delete_test_account(account_id)
except Exception:
    pass
```

This destroys evidence that the resource was not cleaned up. The test can report PASS even while accounts, data, or containers remain behind. If cleanup is required for inter-test isolation, swallowed errors cause subsequent runs to fail intermittently.

### 2.3. Logging and Continuing Is Also Not Enough

Logging cleanup errors helps, but if the framework still marks the test PASS and lacks a separate status for teardown, report viewers can miss the failure. Cleanup failures must be reflected in the test run outcome or a tracked operational status.

### 2.4. Multiple Cleanup Steps Failing Together

A test may create multiple resources: database records, temporary files, queue subscriptions, and containers. If cleanup halts at the first failing action, later resources may never be released.

Run independent cleanups in reverse creation order, collect all errors, and report them. However, do not continue cleanup if a later action could cause harm because an underlying resource failed to release; in that case, flag the dependency and stop safely.

## 3. Principles for Designing Reliable Cleanup

### 3.1. Register Cleanup Immediately Upon Resource Creation

Do not wait until full setup completes before registering teardown. If setup creates a database and fails while creating an account, the temporary database still needs cleanup.

Practical rules:

- Create one resource.
- Immediately upon receiving its resource identifier, register the cleanup action.
- Proceed to create the next resource.
- If setup stops midway, already-registered cleanups can still execute.

If a resource creation call can partially create a resource and time out before returning an ID, use a correlation ID or run-scoped namespace to locate and handle orphaned resources. Never delete using a broad condition that could touch another user's resources.

### 3.2. Cleanup Must Be Idempotent

Idempotent means running once or multiple times brings the system to the same desired state. For example, deleting an already-absent record can be treated as successful if the cleanup contract explicitly defines that state.

A good cleanup checks:

- Whether the resource still exists.
- Whether the resource belongs to the current run.
- Whether the resource was already deleted or closed earlier.
- Which state counts as complete.
- When a transient error occurs, whether retries are allowed and how many.

Never treat every "not found" or "conflict" error as success by default. Distinguish a cleanly deleted state from deleting the wrong ID, lacking permissions, or touching a resource the test does not own.

### 3.3. Clean Up Only Resources Owned by the Test

Name resources by run, case, and worker, for example:

```text
test-resource/<run-id>/<case-id>/<worker-id>
```

Attach labels or metadata identifying owner, creation time, and expiration. Cleanup must affect only resources with a matching owner. Never purge all data in a shared tenant or namespace just because a test needs a clean slate.

For shared resources, establish synchronization rules, leases, or reference-counting mechanisms so one test does not delete a resource another test is actively using.

### 3.4. Clean Up in Dependency Order

If resource A depends on B, stop or delete A before releasing B. For example:

1. Stop active workers.
2. Delete subscriptions or queue consumers.
3. Delete test messages or data.
4. Close connections.
5. Release temporary containers or databases.

The exact order depends on architecture. Document dependency relationships so cleanup never destroys underlying infrastructure before child resources have stopped.

### 3.5. Do Not Let Cleanup Alter Evidence

If a test fails, necessary data and logs may need to be preserved for investigation. Cleanup should distinguish:

- Temporary resources safe to delete immediately.
- Data directly tied to the failure requiring evidence capture prior to deletion.
- Resources retained under retention policies or for active investigation.
- Resources safe to delete while saving their IDs and final states.

Do not retain all failed-run data indefinitely. Capture required evidence, redact sensitive fields, and set an expiration on retained resources.

## 4. Preserving Both Original Failure and Cleanup Errors in Results

The goal is losing zero information on either side. Implementation varies by framework, yet common principles apply.

### 4.1. When Test and Cleanup Are Two Separate Phases

If the framework manages teardown separately, let the framework record each phase's outcome. Never catch a test exception and convert it to PASS. Never swallow exceptions in teardown.

In pytest, a `yield` fixture can be written as:

```python
import pytest

@pytest.fixture
def test_order(api):
    order = api.create_order()
    yield order
    api.delete_order(order.id)
```

Code before `yield` is setup; code after `yield` is teardown. Pytest reports the test call phase and teardown phase separately. If an assertion in the test fails and deleting the order also fails, reports can display errors in both phases without forcing fixture authors to override the test outcome.

Verify that the reporter or CI plugin in use retains both call failures and teardown errors in aggregated artifacts. A condensed report showing only the final line can lose information even if the runner recorded both phases.

### 4.2. Registering a Finalizer Immediately Upon Resource Creation

In pytest, you can register a finalizer as soon as a resource is created:

```python
import pytest

@pytest.fixture
def test_account(request, account_api):
    account = account_api.create_account()

    def cleanup():
        response = account_api.delete_account(account.id)
        if response.status_code not in (204, 404):
            raise RuntimeError(
                f"cleanup failed for test account {account.id}: "
                f"HTTP {response.status_code}"
            )

    request.addfinalizer(cleanup)
    return account
```

In this example, HTTP 404 is treated as resource absence under the illustrative contract; actual systems must define which codes signify completed cleanup. If account creation succeeds and a subsequent fixture setup fails, the registered finalizer still runs.

If account creation times out before returning an ID, the code lacks an ID to register for cleanup. Create resources with a unique label keyed by run ID, then provide a mechanism to look up resources by label within the test's ownership boundary.

### 4.3. When a Helper Coordinates Both Operation and Cleanup

Sometimes a test runner or helper manages both execution and cleanup in one function. If both fail, combine the two exceptions into a group rather than letting the later error overwrite the earlier one.

Example for Python 3.11+:

```python
def run_with_cleanup(operation, cleanup):
    try:
        operation()
    except BaseException as primary_error:
        try:
            cleanup()
        except BaseException as cleanup_error:
            raise BaseExceptionGroup(
                "operation and cleanup both failed",
                [primary_error, cleanup_error],
            ) from None
        raise
    else:
        cleanup()
```

Helper behavior:

- Operation fails, cleanup succeeds: preserves and re-raises the operation error.
- Operation succeeds, cleanup fails: raises the cleanup error so the run is not treated as cleanly completed.
- Both operation and cleanup fail: raises a group containing both errors.
- Both succeed: function returns normally.

This is a minimal example. In production code, add run/case metadata, structured logging, and appropriate timeout handling. Catching `BaseException` here ensures cleanup is attempted even if execution is interrupted; never use it to swallow or ignore errors. If signals like `KeyboardInterrupt` do not need interception, narrow the exception scope according to application policy.

### 4.4. Never Use Cleanup to Alter Test Status

Never write logic such as: if a test fails, successful cleanup flips the result to pass. Cleanup is an independent phase. It only confirms resources were released; it does not alter behavioral verification outcomes.

Similarly, cleanup failing does not prove the original assertion was wrong. Reports must preserve both conclusions separately so teams can route them to the right owners.

## 5. Handling Partial Setup Failures

One frequently overlooked case is setup creating several resources and then stopping before the fixture can return to the test.

For instance, a test needs to:

1. Create a temporary tenant.
2. Create a user inside the tenant.
3. Create an order.
4. Attach a subscription to receive events.

If step 3 fails, the already-created tenant and user still need cleanup. If teardown runs only after the test begins, partial resources will be left behind.

### 5.1. Per-Resource Cleanup Registration Pattern

```python
import pytest

@pytest.fixture
def checkout_context(request, api):
    tenant = api.create_tenant()
    request.addfinalizer(lambda: api.delete_tenant(tenant.id))

    user = api.create_user(tenant_id=tenant.id)
    request.addfinalizer(lambda: api.delete_user(user.id))

    order = api.create_order(user_id=user.id)
    request.addfinalizer(lambda: api.delete_order(order.id))

    return {
        "tenant": tenant,
        "user": user,
        "order": order,
    }
```

Finalizers are registered right after each successful creation. Pytest invokes finalizers in reverse registration order, so the order is deleted before the user and tenant. This matches the dependency hierarchy in the example.

In practice, each cleanup must verify its outcome and delete only resources belonging to the run. If a resource can be partially created before an API returns an error, add lookup mechanisms by label or correlation ID.

### 5.2. Using a Resource Management Stack

When handling many resource types, a resource stack centralizes teardown order. Each resource is registered with a callback right after creation. When the stack closes, callbacks execute in reverse order.

Python's `contextlib.ExitStack` can manage multiple context managers or callbacks. However, understand how the library handles exceptions raised inside callbacks and how the framework reports errors. If the requirement is to collect every cleanup failure and combine them with the primary error, use a cleanup coordinator with explicit error handling rather than assuming every stack automatically aggregates all exceptions as desired.

### 5.3. Creating Resources with Traceability Labels

Every resource should carry metadata:

- Run ID.
- Test ID or Case ID.
- Worker ID.
- Creation timestamp.
- Owner or namespace.
- TTL or expected expiration.
- Purpose of resource creation.

If setup times out or a runner stops abruptly, an orphan-reclamation job can locate expired resources by label. The reclamation job must enforce strict scope and policy—never deleting resources merely because their names look similar.

## 6. Verifying Cleanup Truly Completed

Cleanup returning without error does not guarantee state is clean. Verify post-conditions suited to each resource type.

| Resource | Cleanup action | Verification method |
|---|---|---|
| Database record | Delete record | Query by ID and confirm absence |
| Test account | Disable or delete | Check account status and login inability |
| Temporary file | Delete file | Confirm file is gone and handles are closed |
| Container | Stop and remove | Confirm container is no longer running or deleted |
| Queue subscription | Unsubscribe | Confirm consumer/subscription is no longer active |
| Temporary port or server | Stop server, close socket | Confirm process exited and port is free |
| Cloud resource | Delete resource | Check final status via API/control plane |
| Lock or lease | Release | Confirm lease is no longer held by the old worker |

### 6.1. Classifying Cleanup Statuses

You can use the following statuses:

- `CLEANED`: resource was released and post-conditions passed.
- `ALREADY_ABSENT`: resource no longer exists, and this is valid under the contract.
- `CLEANUP_FAILED`: cleanup action failed.
- `VERIFICATION_FAILED`: action returned success, yet post-conditions failed.
- `SKIPPED`: cleanup was not executed for a recorded reason.
- `NOT_REQUIRED`: test created no resources requiring cleanup.

Do not collapse `CLEANUP_FAILED`, `VERIFICATION_FAILED`, or `SKIPPED` into `CLEANED`. If a resource is intentionally kept for investigation, record owner, reason, and expiration instead of marking it cleaned.

### 6.2. Cleanup with Bounded Retries

Some cleanup failures are transient, such as a resource management API returning HTTP 503. Retry according to policy:

- Retry only errors classified as transient.
- Bound attempt count and total duration.
- Use bounded backoff.
- Preserve errors from the initial and subsequent attempts.
- Never retry non-idempotent operations if duplicate effects are possible.
- After retries exhaust, mark a cleanup failure and capture evidence.

Retries must not turn a failed cleanup into a clean outcome without preserving history. If the first delete times out and the next attempt confirms the resource is gone, reporting can record the final status as `ALREADY_ABSENT` or `CLEANED` per contract, along with the attempts made.

### 6.3. Timeouts and Asynchronous Cleanup

Cleanup may have to wait for background jobs or cloud control planes to finish. Set timeouts per resource type and log actual durations. On timeout, distinguish a request submitted yet unconfirmed from a rejected request.

Never wait indefinitely in teardown, because one hung resource can tie up a CI worker forever. On timeout, record the resource ID, last observed state, and follow-up handling.

## 7. Failure Reporting and Evidence

Reports should help readers answer:

- Where did the test initially fail?
- When did cleanup start and end?
- Which resources were created?
- Which resources were cleaned up or remain present?
- Did a cleanup failure destroy investigation data?
- Who or which job is responsible for handling remaining items?

### 7.1. Separating Phases in Reports

A test run can record phases separately:

| Phase | Status | Details |
|---|---|---|
| Setup | PASS | Created tenant and user successfully |
| Execution | FAIL | Balance assertion mismatch |
| Teardown | FAIL | Deleting user returned HTTP 503 |
| Verification | BLOCKED | Unable to confirm tenant is clean because management API is unavailable |

The overall status cannot be PASS. The report retains the assertion error as the primary test finding and the cleanup failure as a resource issue to resolve. Blocked verification indicates environment cleanliness could not be confirmed.

### 7.2. Run Manifest Example

```yaml
run_id: RUN-STG-2026-12-11-031
test_id: TC-CHECKOUT-CLEANUP
case_id: CHECKOUT-RESOURCE-004
environment: staging
resource_owner:
  run_id: RUN-STG-2026-12-11-031
  worker_id: worker-2
phases:
  setup:
    status: PASS
  execution:
    status: FAIL
    failure_id: TEST-FAIL-018
    summary: expected total did not match actual total
  teardown:
    status: FAIL
    failure_id: CLEANUP-FAIL-006
    resource_id: test-order-031-004
    summary: delete request timed out
  verification:
    status: BLOCKED
overall_status: FAIL_WITH_CLEANUP_FAILURE
evidence:
  test_report: test-report.html
  cleanup_log: cleanup-worker-2.log
  correlation_id: run-031-checkout-004
```

This is an illustrative structure. Real reports should capture timestamps, attempts, builds, and log links. Never put tokens, passwords, or personal data in summary fields.

### 7.3. Preserving the Original Failure

If both the test and cleanup fail, reports should preserve:

- Test exception type and stack trace.
- Expected/actual assertion values.
- Cleanup exception type and stack trace.
- Resource ID and cleanup action.
- Timestamps and attempts for each phase.
- Verification status.
- Links to defects or operational tickets.

Never replace the original exception with a generic log string like "teardown failed". Nor should you keep only the first error and drop cleanup failures. The two failures may belong to different owning teams and need independent resolution.

## 8. Integrating Fixtures and Cleanup into CI/CD

Cleanup is not solely the test framework's job. The pipeline must ensure resources are managed even when jobs are cancelled, workers disconnect, or runners terminate.

### 8.1. Before Running

- Define which resources tests are allowed to create.
- Create namespaces per run or per worker.
- Record owner, TTL, and cleanup mechanism.
- Confirm deletion permissions are restricted to test namespaces.
- Register reclamation mechanisms for abnormal job termination.
- Verify the reporter distinguishes call failures from teardown errors.

### 8.2. During Execution

- Register cleanup right after creating resources.
- Log resource IDs and correlation IDs.
- Do not share mutable resources across parallel tests without synchronization.
- Maintain cleanup order per dependency relationships.
- If a test fails, save required evidence before deleting related resources.

### 8.3. After Execution

- Execute teardown and verification.
- Aggregate all cleanup errors; never swallow exceptions.
- Flag the test run with a cleanup failure if unverified resources remain.
- Create tickets or alerts for orphaned resources per policy.
- Run expired-resource reclamation jobs within authorized namespaces.
- Store reports and evidence retention deadlines.

### 8.4. Handling Cancelled Jobs or Disconnected Runners

In-process teardown cannot be guaranteed to run when a runner machine shuts down abruptly. For external resources, use backup mechanisms such as TTLs, expiring leases, owner tags, and scheduled sweepers.

Sweepers must check owner, resource age, and state before deleting. Never apply rules like "delete all resources with prefix `test`" in shared environments without verifying ownership.

## 9. Real-World Example: Order Creation Test Passes/Fails While Cleanup Fails

Suppose a test creates a temporary order, checks the total amount, and deletes the order. The assertion detects an incorrect total. During teardown, the order management service returns a timeout on deletion.

### 9.1. Outcomes to Record

- Setup: PASS, created order with a dedicated ID.
- Execution: FAIL, expected `180.000` but actual was `200.000`.
- Teardown: FAIL, delete order request timed out.
- Verification: BLOCKED, unable to confirm whether the order was deleted.

If only "delete order timed out" is displayed, developers may miss the pricing defect. If the cleanup exception is ignored, the test order may remain in the environment and disrupt future runs.

### 9.2. Resolution Workflow

1. Preserve the assertion failure, expected/actual values, and run ID.
2. Log the order's resource ID and owner.
3. Retry cleanup under bounded retry policy if timeouts are classified as transient.
4. Check order status via management API or approved query.
5. If the order still exists, transition to cleanup failure and file a ticket for the owner.
6. If the order is gone, record the final status and retry history.
7. Do not alter the original execution outcome.
8. Once the resource is handled, re-run the test with fresh data to verify the fix.

### 9.3. Outcome Determination

| Execution | Cleanup | Verification | Run outcome |
|---|---|---|---|
| PASS | PASS | PASS | PASS |
| FAIL | PASS | PASS | FAIL |
| PASS | FAIL | FAIL/BLOCKED | FAIL_WITH_CLEANUP_FAILURE |
| FAIL | FAIL | FAIL/BLOCKED | FAIL_WITH_CLEANUP_FAILURE |
| PASS | PASS | FAIL | FAIL_WITH_VERIFICATION_FAILURE |
| BLOCKED | NOT RUN | NOT RUN | BLOCKED |

This table is a reference state model. Teams may use different status names, but must preserve each phase's outcome and never let successful cleanup overwrite an execution failure.

## 10. Managing Cleanup Failures and Orphan Resources

A cleanup failure must be managed as an operational event with an owner, severity, and follow-up action.

### 10.1. Cause Classification

| Category | Symptoms | Remediation direction |
|---|---|---|
| Permission error | 401/403 or missing delete permissions | Check service account scopes and owner |
| Dependency error | Database, API, or cloud control plane unavailable | Restore dependency and retry with bounds |
| Resource absent | 404 or already-deleted state | Verify idempotent contract and owner |
| Resource in use | Conflict or lock | Stop consumers, release dependencies, then clean up |
| Timeout | No confirmation within deadline | Inspect actual state before retrying |
| Buggy cleanup code | Wrong ID, order, or condition | Fix fixture/finalizer and add tests |
| Runner terminated | Missing teardown event | Rely on TTL, lease, and sweeper |

### 10.2. Orphan Resources

Orphan resources are resources created by tests that were never released after a run ended or was interrupted. Examples include containers, databases, users, temporary files, queues, or cloud resources.

Each resource should have:

- Owner and Run ID.
- Case ID or worker ID.
- Creation time and TTL.
- Most recent cleanup status.
- Links to logs and run.
- Retention status for investigation, if any.

Reclamation jobs should provide dry-run mode or candidate reports prior to deletion, especially in shared environments. Delete expired resources only after verifying owner and scope.

### 10.3. Tracking Trends

If the same cleanup type fails repeatedly, the fixture may be misdesigned, the management API unstable, or the environment missing permissions. Do not handle each occurrence manually without seeking root causes.

Track by resource type, fixture, environment, worker, and cause to uncover recurring failure clusters.

## 11. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using `finally` without handling cleanup also failing | Cleanup exception can mask earlier error | Preserve both primary and cleanup exceptions |
| Catching cleanup exceptions and passing | Test reports clean while resources persist | Include cleanup failure in run outcome |
| Registering teardown after full setup completes | Mid-setup errors leave resources behind | Register cleanup immediately after each creation |
| Deleting resources with overly broad conditions | May delete another test's data | Attach owner, run ID, and dedicated namespaces |
| Checking only HTTP response | API returns success while resource stays alive | Verify post-conditions |
| Retrying infinitely | Workers hang and mask dependency errors | Bound retries and preserve attempt history |
| Halting cleanup after the first failure | Remaining independent resources are skipped | Collect errors and continue safe cleanup |
| Cleanup deleting evidence | Hard to reproduce defects | Save filtered evidence before deleting |
| Missing TTLs or sweepers | Killed runners leave long-lived resources | Attach TTLs and controlled reclamation jobs |
| Merging test errors and cleanup errors into one message | Hard to assign owners and triage | Report each phase separately and link to the same run |

## 12. Fixture and Cleanup Review Checklist

Before introducing a fixture into the test suite, confirm:

- [ ] Purpose and lifecycle of each resource are defined.
- [ ] Resources have explicit owner, Run ID, Case ID, or namespace.
- [ ] Cleanup is registered immediately upon creating each resource.
- [ ] Partial setup failures still release already-created resources.
- [ ] Cleanup is idempotent and has clear post-conditions.
- [ ] Cleanup affects only resources owned by the test.
- [ ] Teardown order respects dependency relationships.
- [ ] Cleanup errors are never swallowed or converted to PASS.
- [ ] Execution errors and cleanup errors are reported separately.
- [ ] Multiple cleanup failures are collected with evidence preserved.
- [ ] Retries and timeouts are bounded.
- [ ] Resources retained for investigation have an owner and expiration.
- [ ] TTLs or reclamation mechanisms exist for terminated runners.
- [ ] CI reporters preserve both call failures and teardown errors.
- [ ] Verification confirms actual post-cleanup state.

## 13. Cleanup Operational Metrics

| Metric | Meaning | Usage |
|---|---|---|
| Cleanup success rate | Rate of cleanups meeting post-conditions | Track by fixture and resource type |
| Cleanup failure rate | Frequency of teardown errors | Spot unstable APIs or dependencies |
| Orphan resource count | Number of test resources left behind | Evaluate reclamation and TTL quality |
| Cleanup duration | Time taken to release resources | Spot slow steps or unsuitable timeouts |
| Retry frequency | How often cleanup requires retries | Detect recurring transient errors |
| Setup partial-failure count | Times setup stopped after partial resource creation | Inspect where finalizers are registered |
| Verification failure rate | Rate of cleanup returning success yet failing post-conditions | Spot unreliable APIs or verification |
| Dual-failure count | Runs with both execution and cleanup failures | Check reporting quality and investigability |

Never optimize cleanup success rate by ignoring exceptions or relaxing verification criteria. A high rate only means something when resources are genuinely released and original failures remain intact.

## 14. Operational Principles to Remember

- Separate setup, execution, teardown, and verification outcomes.
- Register cleanup right when resources are created.
- Keep original errors intact and record cleanup errors separately if both occur.
- Never swallow cleanup exceptions or turn test failures into PASS.
- Make cleanup idempotent, time-bounded, and retry-limited.
- Delete only resources with clear ownership and scope.
- Clean up in reverse order of dependencies.
- Verify post-conditions rather than blindly trusting delete command responses.
- Preserve needed evidence before cleaning up failure-related data.
- Use TTLs and controlled sweepers for orphan resources.
- Verify CI reporters preserve errors from both test and teardown phases.

Reliable fixtures and cleanup keep runs independent, reduce environment contamination from stale data, and make test results easier to investigate. When initial errors and cleanup errors are recorded separately, teams can fix product defects while addressing operational responsibility for leftover resources, without losing evidence from either phase.
