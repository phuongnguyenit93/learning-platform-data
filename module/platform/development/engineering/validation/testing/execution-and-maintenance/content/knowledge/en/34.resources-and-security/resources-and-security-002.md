# Cleaning Up Containers, Processes, Accounts, and Temporary Data After Tests

A test run can create many resources outside the test process itself: database containers, browsers, web servers, child processes, test accounts, sessions, queues, buckets, downloaded files, and database records. Without proper reclamation, the test environment accumulates stale data, wastes CPU/RAM/disk, causes subsequent tests to depend on leftover state, or exposes sensitive information.

Post-test resource cleanup is part of test design, not an optional afterthought. Every resource must have an owner, usage scope, expiration time, and safe reclamation mechanism. Cleanup must execute whether a test passes, fails, times out, or is canceled; there must also be a fallback mechanism for hard process kills or runner disconnections.

## 1. Why Manage the Resource Lifecycle?

Unreclaimed resources can cause the following issues:

- Lingering containers or processes exhaust CPU, RAM, disk, ports, and connection pools.
- Leftover browser sessions, tabs, or drivers slow down subsequent tests or reuse incorrect login states.
- Stale accounts and data introduce test order dependencies, duplicate email/username collisions, or incorrect record reads.
- Accumulated temporary files, downloads, and logs fill up workspaces or runner disks.
- Leftover queue messages, cache keys, and object storage cause subsequent tests to receive unexpected data.
- Tokens, cookies, dump files, or personal data persist longer than necessary.
- Overly broad cleanup can delete resources belonging to another test or job running in parallel.

The goal is to return the environment to a clean state within the scope owned by the test, preserve necessary evidence, and avoid impacting shared resources used by other teams.

## 2. Ownership Principles and Resource Scope

Before creating a resource, determine who owns it. Ownership should be represented by queryable IDs or metadata, not solely by display names.

| Scope | Example | Appropriate Lifecycle |
|---|---|---|
| Per test | Browser context, dedicated account, download directory, fixture record | Created before test, reclaimed in teardown |
| Per worker | Service container, database schema, cache namespace | Used across tests in the worker, reclaimed when worker exits |
| Per run/job | Docker network, database container, queue namespace, temp root | Created at run start, reclaimed when job finishes |
| Shared environment | Staging, shared database, vendor sandbox | Do not wipe completely; delete only resources with clear ownership |
| Long-lived service | Test grid, artifact store, observability backend | Managed by platform; tests only create and reclaim child resources |

A resource should carry attributes such as:

- `run_id`: identifier for the CI or test suite run.
- `test_id` or `test_execution_id`: identifier for the test that created the resource.
- `worker_id` or `shard_id`: distinguishes resources across parallel workers.
- `owner`: responsible team or system.
- `created_at` and `expires_at`: creation timestamp and expiration time.
- `purpose`: testing purpose and related ticket/PR if needed.

Follow a consistent naming and labeling convention. For example, `qa-run-4821-worker-2-db` is much easier to trace than a container named `test-db`. However, do not include personal emails, tokens, or sensitive data in resource names.

## 3. Building an Inventory Before Running Tests

The test harness should know which resources were created and who is responsible for reclaiming them. A simple inventory allows teardown to run in the correct order.

| Resource Type | Identifying Markers | Common Reclamation Method |
|---|---|---|
| Container | Container ID, label, image, network | Stop then remove run-owned containers/networks/volumes |
| Process | PID, process group, command, run owner | Send stop signal, wait, then force-kill if necessary |
| Browser | Driver/session ID, context/page ID | Close context/page and driver/session |
| Account | User ID, tenant ID, test namespace | Disable or delete run-owned test accounts |
| Database data | Primary key, tenant/schema, run tag | Delete by ID or rollback transaction |
| File/directory | Path under dedicated temp root | Delete root directory owned by the run |
| Queue/cache | Topic, message key, cache prefix | Purge dedicated namespace or delete run-prefixed keys |
| Object storage | Bucket/prefix/object ID | Delete objects under dedicated prefix after preserving required evidence |
| Secret/token | Secret ID, lease, expiry | Revoke or let lease expire per policy |

The inventory must be updated immediately after resource creation succeeds. If ownership is recorded only after creating multiple resources and the process crashes mid-way, the janitor may not know which run owns the orphaned resource.

## 4. Designing Idempotent and Safe Cleanup

Idempotent cleanup means it can be invoked multiple times and still yield the same final state where the resource is reclaimed or safely terminated. This is critical because teardown may be triggered simultaneously by test hooks, job cleanup, and a janitor.

Principles:

1. Identify the exact resource using its ID or ownership tag.
2. Check whether the resource still exists or has already been reclaimed.
3. Execute the appropriate reclamation action.
4. Verify the final state if supported by the API.
5. Record cleanup results and actionable errors.
6. If the resource is already gone, treat it as completed rather than raising a new error.

For example, deleting a file can treat `ENOENT` as already clean; deleting an account can treat HTTP 404 as already removed; stopping an already stopped container need not fail the job. However, permission errors, timeouts, or invalid resource IDs must be logged because the resource may still exist.

Never run global cleanup commands such as deleting all containers, all volumes, or all data in staging. Only reclaim resources owned by the current run.

## 5. General Cleanup Lifecycle

```mermaid
flowchart TD
    A[Initialize run and resource registry] --> B[Create resources with ownership tags]
    B --> C[Run tests and collect results]
    C --> D[Save required reports and artifacts]
    D --> E[Cleanup in dependency order]
    E --> F{Fully reclaimed?}
    F -->|Yes| G[Record cleanup success]
    F -->|No| H[Log cleanup failure and resource ID]
    H --> I[Bounded retry or hand off to janitor]
    I --> J[Verify if resource still exists]
    J -->|Clean| G
    J -->|Remaining| K[Escalate by ownership and TTL]
```

Reclamation order is usually the reverse of creation order. For instance, stop test workers first, close browsers and clients, stop dependent services, and only then remove networks/volumes and underlying data. Never delete a database or queue while test processes may still be writing to it.

## 6. Cleanup in the Test Lifecycle

Place cleanup in framework hooks or `try/finally` blocks so it executes even when assertions fail. Avoid putting cleanup only at the end of a test after assertions, because an assertion throwing an exception skips subsequent lines.

### TypeScript/Node.js with `try/finally`

```ts
const account = await createTestAccount({ runId, testId });
let browser: Browser | undefined;

try {
  browser = await launchBrowser();
  await runScenario(browser, account);
} finally {
  await browser?.close().catch((error) => {
    logger.error({ error, runId, testId }, 'Browser cleanup failed');
  });

  await deleteTestAccount(account.id).catch((error) => {
    logger.error({ error, accountId: account.id, runId }, 'Account cleanup failed');
  });
}
```

This illustrative example should be adapted to your project's error policy. If cleanup fails, do not silently ignore it completely: log with IDs, mark cleanup as incomplete, and hand off remaining resources to a janitor. Keep the original test error as the primary failure and attach cleanup errors as secondary so the root cause of test failure is not obscured.

### JUnit 5 with `@AfterEach`

```java
class ProfileApiTest {
    private TestAccount account;

    @BeforeEach
    void setUp() {
        account = accountClient.createTemporaryAccount();
    }

    @AfterEach
    void tearDown() {
        if (account != null) {
            accountClient.deleteIfExists(account.id());
        }
    }
}
```

`deleteIfExists` is an illustrative helper that should be implemented with idempotent semantics. In JUnit 5, `@AfterEach` runs after every normal test lifecycle even when a test fails with an exception, though it cannot be guaranteed to run if the JVM is hard-killed, the machine loses power, or the runner is forcibly terminated. Therefore, TTL and janitor mechanisms remain necessary.

## 7. Cleaning Up Containers and Networks

Containers are commonly used to run databases, message brokers, mock servers, or dependent applications. Let the test framework or container library manage their lifecycle whenever possible.

### Testcontainers

With Testcontainers Java, use lifecycle annotations or try-with-resources so containers are stopped when the test scope ends:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class RepositoryIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void storesAndReadsARecord() {
        // Connect to container and execute tests.
    }
}
```

This example uses a static class-scoped container; it is shared among tests in the class to save startup time. If tests require a clean database for each test, rollback transactions, create separate schemas, or use per-test containers depending on cost and isolation needs. Sharing a container does not mean it is safe to share mutable data.

For manually created containers, retain the container handle/ID and call stop/close during teardown. Attach `run_id`, `owner`, and `expires_at` labels if supported by the environment. Reclaim networks and volumes only when certain they belong to that run and no containers are still attached.

### Docker Compose

If tests use a dedicated Compose project, set a unique project name per run ID. After tests complete, use that exact project name to stop and remove the test services. Be cautious with volume removal options: use them only when volumes were created exclusively for the run and contain no data needing preservation.

```bash
docker compose -p "qa-run-4821" down --remove-orphans
```

The example command does not remove volumes. Only add `--volumes` after verifying that volumes are ephemeral and belong to the right project. Avoid `docker system prune`, `docker rm -f $(docker ps -aq)`, or wiping all volumes on shared runners, as this can disrupt other jobs.

### Checking for Leftover Containers

After cleanup, query by label or project name to confirm no run-owned containers remain. Record the container ID, status, and reason if any persist. If a container cannot be stopped because the daemon lost connection, log it for subsequent janitor inspection; never assume issuing a command guarantees the resource was deleted.

## 8. Stopping Processes and Process Trees

Tests may launch web servers, mock servers, browser drivers, compilers, or helper scripts. Stopping only the parent process can leave background child processes running.

A safe termination strategy:

1. Record the PID, process group/job ID, command, and run ownership immediately upon spawning.
2. Request a graceful shutdown via signal or shutdown API.
3. Wait for a short bounded timeout.
4. If the process is still alive, terminate the entire process tree belonging to that job.
5. Verify the process has exited and ports/resources are released.
6. Log the PID and exit status for investigation if cleanup fails.

On Unix, processes can be started in their own process group, then sent SIGTERM for the group, followed by SIGKILL if the deadline expires. On Windows, manage process trees/Job Objects or the runner's equivalent mechanism. Do not simply save a PID and kill it later without verifying identity, as PIDs can be recycled for other processes.

### Node.js Example for Managing a Child Process

```ts
import { spawn } from 'node:child_process';

const child = spawn('npm', ['run', 'test-server'], {
  stdio: 'inherit',
  detached: process.platform !== 'win32',
});

async function stopChild(): Promise<void> {
  if (child.exitCode !== null || child.signalCode !== null) return;

  if (process.platform !== 'win32' && child.pid) {
    process.kill(-child.pid, 'SIGTERM');
  } else {
    child.kill('SIGTERM');
  }

  const exited = await new Promise<boolean>((resolve) => {
    const timer = setTimeout(() => resolve(false), 5000);
    child.once('exit', () => {
      clearTimeout(timer);
      resolve(true);
    });
  });

  if (!exited && child.exitCode === null && child.signalCode === null) {
    if (process.platform !== 'win32' && child.pid) {
      process.kill(-child.pid, 'SIGKILL');
    } else {
      child.kill('SIGKILL');
    }
  }
}
```

This is an illustrative example using process groups on Unix and direct process signaling on Windows; Windows process tree handling should be augmented with Job Objects or an appropriate process-tree management tool. In production code, handle `ESRCH`, `EPERM`, the `error` event, and races between `exit` and signaling. The `child.killed` property only indicates Node successfully sent the signal, not that the process has exited; hence the example awaits the `exit` event and checks `exitCode`/`signalCode` before concluding.

## 9. Cleaning Up Browsers, Drivers, and Sessions

Browser automation can leave behind browser processes, driver services, contexts, pages, downloads, or profile directories. Clean up in the proper order:

- Save required traces, screenshots, videos, and reports before closing the session.
- Close pages or browser contexts if the API requires separate lifecycle management.
- Call `quit()`/`close()` on the driver or browser to terminate the session.
- Stop the driver service or remote session if managed by the runner.
- Delete test-owned profile and download directories after required artifacts have been copied.
- Verify no browser processes or sessions remain active.

In Selenium, `driver.quit()` terminates the session and closes all associated windows; `driver.close()` only closes the current window. To release the entire browser session, `quit()` is typically needed inside `finally`. In Playwright, close contexts and browsers at the scope where they were created; do not close a worker's shared browser from an individual test's teardown.

Do not share mutable cookies, local storage, or browser profiles between parallel tests. If reusing a browser process to save time, each test should still use its own isolated context when isolation is required.

## 10. Cleaning Up Test Accounts and Sessions

Test accounts are data that can outlive the job lifecycle. Each test should create its own account or use a dedicated namespace, rather than sharing an account whose password, role, state, or session could be modified by other tests.

When creating accounts:

- Use synthetic data and test-dedicated emails/domains.
- Store user ID, tenant ID, run ID, and test execution ID.
- Attach metadata or tags if supported by the system.
- Grant minimum privileges required for the scenario.
- Set an expiry or TTL if the account creation API supports it.
- Store tokens/secrets in the runner's secret store; do not print them to logs.

During cleanup:

1. Revoke tokens, API keys, or sessions if possible.
2. Disable the account first if necessary to ensure no active logins occur during data deletion.
3. Delete child data or dependent relationships in the proper order.
4. Delete the test account/tenant by its exact ID.
5. Verify the account is inactive or deleted.
6. Record the result and hand off any remaining resources to the janitor.

Never delete shared QA accounts, staging admin accounts, or real user accounts. If a fixed account must be used, treat it as a shared resource with a designated owner; reset its state through a controlled procedure and prevent concurrent tests from mutating it simultaneously.

## 11. Cleaning Up Databases and Fixture Data

Temporary data may span multiple tables or foreign key relationships. Broad delete statements can accidentally delete data belonging to other tests.

Common strategies:

- **Transaction rollback:** suitable when all operations occur within a single transaction and commits do not need to be observed by external components.
- **Per-test schema/database:** provides strong isolation and makes reclaiming the entire namespace straightforward.
- **Per-run tenant or prefix:** suitable when multiple jobs share a database using ownership tags.
- **Delete by primary key:** removes exact records created by the test along with known child records.
- **Fixture snapshot/restore:** useful for immutable baseline datasets, provided it does not overwrite changes from other jobs.

Example of deleting by run ID:

```sql
BEGIN;

DELETE FROM test_order_items
WHERE order_id IN (
  SELECT id FROM test_orders WHERE test_run_id = :run_id
);

DELETE FROM test_orders
WHERE test_run_id = :run_id;

DELETE FROM test_accounts
WHERE test_run_id = :run_id;

COMMIT;
```

Table names and relationships are illustrative only. Delete in foreign-key order, wrap in a transaction if supported by the database, and ensure `test_run_id` cannot match non-test data. For shared data, avoid deleting by email prefix or approximate name matches when primary keys and ownership tags can be used instead.

Full-table `TRUNCATE` or database resets are only appropriate inside a dedicated database/schema provisioned for the current run. On shared staging, such actions can destroy other users' data.

## 12. Cleaning Up Temporary Files, Directories, and Artifacts

Create a dedicated root directory per run or test execution, for example:

```text
artifacts/
  run-4821/
    worker-0/
      downloads/
      browser-profile/
      temp/
    worker-1/
      downloads/
      temp/
```

Each worker must only delete its own directory. Before deleting, canonicalize the path and verify it resides under the temp root assigned to the run. Never concatenate paths from user input or test input and delete without checking for path traversal (`..`) and symlinks.

Distinguish temporary files from artifacts to preserve:

- Downloaded files used for assertions can be deleted after verification.
- Failure screenshots, traces, videos, and logs must be uploaded before cleanup.
- Browser profiles containing cookies/tokens must be securely deleted after the session ends.
- Database dump files may contain sensitive data; do not retain them longer than policy allows.
- Summary reports and run metadata should be stored in an artifact store with clear retention policies.

Do not delete the entire workspace directory if shared across runners or jobs. Delete only the temp root owned by the current run.

## 13. Cleaning Up Queues, Caches, and Object Storage

Non-database resources also require ownership:

- Create queues/topics or routing keys prefixed with the run ID when supported.
- Attach correlation IDs or test execution IDs to messages for traceability.
- Only purge queues owned by the test; never purge shared queues containing messages from other systems.
- Set TTLs on temporary cache keys and namespace them by run/test.
- Delete objects under dedicated bucket prefixes; never delete shared buckets.
- Revoke signed URLs or credentials if supported by the API; otherwise, use short expiries per policy.

For messages already consumed and undergoing asynchronous processing, cleanup should wait for completion or cancel tasks per contract. Purging a queue too early can cause false passes because messages remain unprocessed; clearing cache before assertions finish can alter the behavior under test.

## 14. Handling Cleanup on Test Failure, Timeout, or Cancellation

Tests can terminate in several ways:

| Scenario | Required Action |
|---|---|
| Test passes | Reclaim resources, preserve necessary reports |
| Assertion fails | Save evidence first, then clean up in finally/teardown |
| Setup fails midway | Reclaim partially created resources |
| Test times out | Cancel background tasks, stop processes, and clean up within a separate timeout |
| User cancels job | Catch cancel signal, stop child processes, and run job-level cleanup if time remains |
| Runner disconnects or hard kill | Rely on TTLs, labels, and janitor to reclaim later |
| Cleanup fails | Log resource ID, error, owner, and perform bounded retry |

Cleanup needs its own time budget. If teardown hangs indefinitely, the job can lock up the runner forever. Set timeouts per cleanup group and limit retries; afterward, record an incomplete status for janitor handling. Do not let unbounded cleanup mask the original test result.

In CI, use steps that always run even if the test step fails, such as `if: always()` in GitHub Actions or equivalent `post`/`always` blocks on other platforms. However, `always()` is not guaranteed to run if a runner is lost or a job is terminated at the infrastructure level; a TTL janitor remains essential.

## 15. Cleanup Example in GitHub Actions

```yaml
jobs:
  integration:
    runs-on: ubuntu-latest
    env:
      TEST_RUN_ID: ${{ github.run_id }}-${{ github.run_attempt }}

    steps:
      - uses: actions/checkout@v4
      - name: Start test services
        run: docker compose -p "qa-${TEST_RUN_ID}" up -d
      - name: Run tests
        run: npm test
      - name: Upload failure evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: test-evidence-${{ env.TEST_RUN_ID }}
          path: artifacts/
          if-no-files-found: warn
      - name: Stop owned services
        if: ${{ always() }}
        run: docker compose -p "qa-${TEST_RUN_ID}" down --remove-orphans
```

The unique project name scopes Compose resources. The artifact upload step runs before cleanup to preserve evidence. If services write artifacts elsewhere, adjust paths and retention per project policy. Do not add `--volumes` unless confirmed that volumes only hold ephemeral job data.

## 16. TTLs and Janitors for Orphaned Resources

No hook is guaranteed to run under every failure mode. A periodic janitor acts as a second line of defense to locate and reclaim expired resources.

A janitor should:

1. Find resources carrying `owner`, `run_id`, and `expires_at`.
2. Skip resources with valid active leases or belonging to currently running jobs.
3. Verify owner/namespace before reclaiming.
4. Reclaim by resource type and dependency order.
5. Write before/after audit records, outcomes, and reasons.
6. Retry transient errors with limits and backoff.
7. Route resources whose ownership cannot be verified into a review queue rather than deleting blindly.

TTLs must exceed the maximum test duration plus required investigation time, yet remain short enough that orphaned resources do not persist indefinitely. For accounts or objects containing sensitive data, TTLs and retention must follow security policy.

Never delete solely based on resource age. A long-running job might exceed its estimated TTL; use leases/heartbeats or run status to check if it is still active. Without heartbeats, TTLs need a safety buffer and the janitor should check pipeline status before deleting.

## 17. Security in Cleanup and Test Data

Cleanup directly intersects with data protection:

- Use synthetic accounts and data; avoid copying production data into tests without strict controls.
- Store secrets in a secret manager or CI secret store; avoid logging them or embedding them in container names or command lines where they can leak.
- Revoke tokens/sessions when tests end or when accounts are disabled.
- Restrict test account permissions following least privilege.
- Sanitize screenshots, HARs, traces, and database dumps before uploading.
- Enforce artifact retention and delete data once its purpose ends.
- Encrypt storage and restrict artifact access permissions.
- Log audit records for deletions or revocations in shared environments.

Never use cleanup to erase evidence needed for investigation. Retain sanitized reports and evidence according to retention policies; expire and delete credentials, sessions, and temporary data on schedule. If data copies must be kept for analysis, use pseudonymized data or strip sensitive fields.

## 18. Handling Cleanup Errors Without Masking Original Failures

A test might fail on an assertion, and then cleanup also fails because the account deletion API times out. If the system only reports the cleanup error, the original test failure reason is lost; if cleanup errors are ignored, orphaned resources go undetected.

Record separately:

- `test_status` and the original failure.
- `cleanup_status`: success, partial, or failed.
- List of unreclaimed resource IDs.
- Error type/message and cleanup timestamp.
- Retry count and retry outcome.
- Owner or janitor queue receiving follow-up action.

Example record:

```json
{
  "run_id": "ci-4821",
  "test_id": "profile.create",
  "test_status": "fail",
  "cleanup_status": "partial",
  "orphaned_resources": [
    {"type": "account", "id": "test-user-91"},
    {"type": "container", "id": "container-id-abc"}
  ],
  "cleanup_error": "Account deletion timed out",
  "janitor_action_required": true
}
```

This example illustrates metadata structure, not real data. Test reports preserve the original failure; incomplete cleanup is surfaced as a separate operational issue for follow-up.

## 19. Avoiding Races Between Cleanup and Parallel Tests

Cleanup can break other tests if resources are shared. One worker might delete an account, database schema, or queue while another worker is still using it. Therefore:

- Never share mutable accounts across parallel tests.
- Namespace data by run/worker/test.
- Only clean up after all consumers of the resource have stopped.
- Use leases/reference counts if multiple tests genuinely share a resource.
- Do not allow the janitor to delete resources with active heartbeats or valid leases.
- When using a shared container, only delete the test's data namespace; do not stop the container from per-test teardown.
- Define clear resource ownership and dependency graphs.

If a resource is shared per-worker, the worker owns creating and reclaiming it. Individual tests only create and delete their own data. If a resource is per-run, the job owns its lifecycle and cleans up only after all workers complete.

## 20. Dependency-Ordered Cleanup

Order must respect dependencies. Consider a browser test calling an API on an app server, which writes to a database and publishes a message to a queue:

1. Stop the test and wait for active requests/tasks to finish or cancel.
2. Save required traces, screenshots, reports, and logs.
3. Close browser contexts/pages and the browser session.
4. Stop run-owned app server or mock server processes.
5. Wait for consumers/workers to finish and handle messages per policy.
6. Reclaim test accounts, sessions, and fixture data.
7. Stop run-owned database/queue containers.
8. Remove run-owned networks, volumes, and temporary directories.
9. Revoke any remaining active secrets/tokens and record final state.

Actual order may vary. For example, an account might need to remain intact to verify audit records after the browser closes; in that case, delete the account after the audit verification step. Write the dependency graph to fit the test scenario rather than copying a generic order blindly.

## 21. Cleanup Code Review Checklist

- [ ] Every resource has an owner and a stable resource ID.
- [ ] Per-test/per-worker/per-run/shared scopes are clearly defined.
- [ ] Resources are registered immediately after creation succeeds.
- [ ] Cleanup resides in `finally`, teardown hooks, or job-level always steps.
- [ ] Cleanup is idempotent and handles already-missing resources.
- [ ] No global delete commands are used on shared runners or staging.
- [ ] Process trees, browser sessions, and containers are stopped within scope.
- [ ] Accounts, tokens, sessions, and child data are reclaimed by ownership.
- [ ] Temporary files are confined to dedicated temp roots; required artifacts are uploaded first.
- [ ] Cleanup has bounded timeouts and retries.
- [ ] Cleanup errors do not mask original test failures and leftover resources are logged.
- [ ] TTL/leases and a janitor exist for cases where hooks fail to run.
- [ ] Janitor verifies ownership and run activity before deleting.
- [ ] Cleanup does not race with other workers or tests.
- [ ] Logs/audits do not expose secrets or extraneous sensitive data.

## 22. Example Post-Run Operational Checklist

| Check | Expected Outcome |
|---|---|
| Browser/driver | No run-owned sessions or processes remain |
| Child process | Process group/job terminated, ports released |
| Container/network | No resources with the run's labels/project remain |
| Account/session | Temporary accounts deleted/disabled, tokens revoked or expired |
| Database | No run-owned fixture records remain beyond data meant to be kept |
| Queue/cache | Dedicated namespaces purged or TTL expired |
| Temporary files | Temp root deleted; required reports/evidence uploaded |
| Object storage | Test prefix reclaimed according to retention |
| Cleanup report | Each resource has success/failed status and ID |
| Janitor | Orphaned resources detected and handled by ownership |

Not every run creates every resource type. The checklist applies only to resources actually declared in the inventory.

Cleaning up containers, processes, accounts, and temporary data after tests keeps environments clean, reduces flaky tests, and prevents resource or sensitive data accumulation. When ownership is attached at creation, cleanup is safe and idempotent, artifacts are saved prior to deletion, and a TTL janitor handles abnormal terminations, test suites can run repeatedly and in parallel without leaving unexpected state behind.