# Detecting Resource Leaks Across Test Runs

A test run can create databases/schemas, records, accounts, containers, temporary files, browser sessions, queues, processes, or cloud resources. When the run ends, resources belonging solely to that run must be reclaimed or returned to a defined baseline state. If cleanup is skipped, a mid-run error halts teardown, or a runner is interrupted, resources can persist into the next run. Over time, they drive up costs, cause data conflicts, occupy ports and connections, or cause later tests to fail even though test code has not changed.

**Resource leaks across test runs** occur when resources created for a test, worker, or run are not released according to their lifecycle and continue existing beyond their intended ownership scope. Detecting leaks requires combining resource identification, pre/post-run inventory, cleanup verification, trend monitoring, and baseline comparison. Looking solely at test pass/fail status is not enough to catch this problem.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, detecting and resolving resource leaks is part of fixture maintenance, environment management, and keeping CI/CD results reproducible. Teams need to know which resources were created, who owns them, when they expire, how they are reclaimed, and what evidence proves cleanup completed.

## 1. Distinguishing Resource Leaks from Data/State Leakage

The two phenomena often appear together, yet they must be categorized separately:

- **Resource leak:** a resource is not released—for example, a still-running container, unclosed database connection, held file handle, open browser session, or undeleted cloud namespace.
- **Data/state leakage:** state created or modified by one test continues affecting another test—for example, leftover order records, a still-locked account, an unreset feature flag, or stale messages in a queue.

A leftover database record is both residual data and consumed storage resources. An unclosed browser session is a resource leak even if it creates no business data. Conversely, an altered shared configuration can cause state leakage without creating additional resources. During investigation, record both if both appear, but do not lump them into a single root cause.

| Aspect | Resource leak | Data/state leakage |
|---|---|---|
| Target | Containers, processes, connections, files, namespaces, sessions, locks, records, or other resources | Values, states, records, or configurations still affecting other tests |
| Symptoms | Growing resource counts, open handles, occupied quotas, incomplete cleanup | Order-dependent tests, stale data appearing, altered expected state |
| Detection | Inventory, before/after metrics, ownership tags, TTLs, teardown checks | Data baseline checks, standalone/shuffled test runs, reset verification |
| Remediation | Close, delete, or reclaim exact run-owned resources | Reset, roll back, delete properly scoped data, or create isolated namespaces |

## 2. Resources Commonly Leaked

Leaks can happen across multiple layers of the test stack, not only in databases or containers.

| Resource category | Examples left behind after a run | Potential impact |
|---|---|---|
| Processes and containers | App processes, test servers, Docker containers, sidecars | CPU/RAM consumed, ports still busy, runner resource exhaustion. |
| Databases | Connections, transactions, schemas, databases, test records | Connection pool exhaustion, storage growth, stale data conflicts. |
| File system | Temp files, download directories, large logs, socket files | Disk full, filename collisions, sensitive data persisting longer than intended. |
| Browser and UI automation | Browser contexts, tabs, drivers, profiles, downloads | Rising RAM, held debug ports, later tests reusing stale sessions/cookies. |
| Network and messaging | Port bindings, queues, topics, consumers, subscriptions | Old messages reprocessed, competing consumers, ports cannot bind. |
| Cloud and orchestration | Namespaces, VMs, buckets, volumes, load balancers, preview apps | Incurred costs, exhausted quotas, test endpoints still reachable. |
| Runtime and concurrency | Threads, executors, timers, sockets, locks, semaphores | Process fails to exit, deadlocks, hung workers, or hit file descriptor limits. |
| Identities and sessions | Temporary accounts, access tokens, sessions, leases | Accumulating accounts, sessions consuming quota, or permissions outliving deadlines. |

Some shared resources are intentional, such as the test runner's connection pool or image caches on CI machines. Do not treat every resource surviving a test as a leak. Explicitly define expected lifecycles and distinguish baseline resources allowed to persist from run-specific resources.

## 3. Signs of Leaks Across Runs

Leaks typically show up as trends or differences across runs rather than a single isolated error:

- Execution duration steadily increases when the same runner handles consecutive jobs.
- CPU, RAM, disk, process count, or file descriptors do not return to baseline after teardown.
- Counts of test-tagged containers, namespaces, volumes, databases, accounts, or records grow with the number of runs.
- New runs hit `address already in use`, connection pool exhausted, quota exceeded, or resource creation failures.
- Tests pass on a fresh runner but fail on a runner that has processed multiple runs.
- Browser tests pick up cookies, tabs, or profiles from a previous run.
- Stale messages in a queue cause consumers to double-process or assertions to receive out-of-scenario data.
- Cleanup jobs report success while inventory still shows resources belonging to finished runs.
- Cloud costs or storage usage climb even when test counts and runtimes stay flat.

A single unusually high measurement is insufficient to conclude a leak. Caches, JIT warm-up, connection pools, or shared fixture data can raise resource usage before stabilizing at a new plateau. Compare after warm-up, measure across multiple consecutive runs, and inspect trends alongside ownership metadata.

## 4. Attaching Identity and Ownership to Resources

You cannot safely decide which resources to reclaim without knowing who created them and which run they belong to. Every fixture or provisioning step should attach ownership metadata immediately upon creating a resource.

Useful fields include:

- `owner`: owning component or team, e.g., `ci-test`.
- `run_id`: unique identifier of the test run or pipeline job.
- `worker_id`/`shard_id`: worker or shard that created the resource.
- `test_id` or `fixture`: associated test/fixture if identifiable.
- `created_at`: creation time in UTC or timezone-aware timestamp.
- `expires_at`/`ttl`: expected expiration of temporary resources.
- `resource_type`: resource kind and its native identifier.
- `environment`: local, integration, staging, or corresponding environment.

Metadata example:

```yaml
resource_owner:
  owner: "ci-test"
  run_id: "pipeline-8421-job-3"
  worker_id: "shard-2"
  test_id: "test_creates_order_with_valid_items"
  fixture: "temporary-order"
  resource_type: "database-record"
  created_at: "2026-12-11T09:00:00Z"
  expires_at: "2026-12-11T10:00:00Z"
  environment: "integration"
```

This is an illustrative structure; label names must fit the API or platform in use. Do not place passwords, tokens, real personal data, or credentials into labels/tags. `run_id` must be unique within the resource management platform; never use generic names like `test-temp` across parallel jobs.

For resources that do not support labels, keep an external registry recording resource ID, owner, run ID, creation timestamp, and cleanup status. Register resources right after creation succeeds; if a subsequent creation step fails, cleanup still knows what was allocated.

## 5. Pre- and Post-Run Inventory Checks

A systematic detection method is taking inventory snapshots at run lifecycle milestones and comparing them. Inventory must be scoped to the namespaces or resource types owned by the run.

Basic workflow:

1. **Establish baseline:** measure baseline resources before the run, after the runner and shared services have warmed up.
2. **Capture start-of-run inventory:** list existing resources by owner, namespace, and environment.
3. **Track allocations:** every newly created resource must record its resource ID and ownership metadata.
4. **Run tests and cleanup:** fixtures perform teardown; the pipeline collects logs before destroying environments.
5. **Wait for async tasks to finish:** wait only within a bounded timeout for cleanup jobs or eventual deletion to complete.
6. **Capture end-of-run inventory:** re-query by `run_id`, worker, and resource type.
7. **Compare:** all run-owned temporary resources must be deleted/released; allowed baseline resources must match the allowlist.
8. **Report leftovers:** log resource ID, type, age, owner, and cleanup errors; never delete resources with unknown owners.

The leftover resource count for a run can be expressed as:

\[
L_{run} = N_{owned,after} - N_{expected,after}
\]

Where `N_owned,after` is the number of run-owned resources still existing after cleanup; `N_expected,after` is the number of resources permitted to exist by design, usually 0 for temporary resources. For shared resources, compare against the baseline and allowlist rather than demanding system-wide counts return to 0.

A simple check can call an inventory API:

```python
def assert_run_resources_released(resource_api, run_id):
    remaining = resource_api.list_resources(owner_run_id=run_id)
    unexpected = [
        item for item in remaining
        if item["lifecycle"] not in {"shared", "retained-by-policy"}
    ]

    assert not unexpected, (
        f"Run {run_id} left {len(unexpected)} resource(s): "
        + ", ".join(item["resource_id"] for item in unexpected)
    )
```

`resource_api` is an illustrative resource-management API; actual fields and statuses depend on the platform. Allowlist only resources with an explicit owner, retention reason, and expiration. If the inventory API has eventual consistency, wait for a bounded grace period before re-checking and record observation timestamps.

## 6. Detecting via Before/After Measurements

Not every resource has a listing API. For processes, sockets, memory, or file handles, measure counts and utilization at the start and end of a run.

Useful measurements:

- **Process/thread count:** number of processes and threads belonging to the runner or service.
- **Open file descriptors/handles:** number of open files, sockets, and pipes.
- **Active connections:** number of database connections, HTTP connections, and broker consumers.
- **Container/namespace count:** number of resources carrying the run's labels.
- **Disk usage:** size of temp, log, download, volume, and workspace directories.
- **Memory/CPU:** consumption of processes or containers after the workload finishes.
- **Queue depth:** number of messages remaining in test queues/topics.
- **Cloud resource count/cost:** remaining VMs, volumes, IPs, load balancers, buckets, or preview deployments.

For baseline resources such as connection pools or caches, set baselines after warm-up and define acceptable fluctuation bands. For run-specific resources such as browser contexts, temporary databases, or child processes, the post-cleanup expectation is usually zero remaining. Avoid applying a single threshold across all resource types.

When measuring memory, do not expect a process to return all memory to the OS immediately after a test; allocators and runtimes may retain arenas for reuse. Observe multi-run trends, live object/handle counts, and unbounded growth. Distinguish intentional memory retention from leaks using heap/profile data or object lifecycle evidence when needed.

## 7. Checking Fixture Teardown and Cleanup

Fixtures must manage both setup and teardown. A common bug is creating part of the resources and failing on a subsequent setup step before cleanup is registered. To prevent this, register cleanup right after each successful allocation.

Example using `ExitStack` in pytest:

```python
from contextlib import ExitStack

import pytest


@pytest.fixture
def temporary_workspace(api_client):
    with ExitStack() as cleanup:
        workspace = api_client.create_workspace()
        cleanup.callback(api_client.delete_workspace, workspace["id"])

        account = api_client.create_test_account(workspace["id"])
        cleanup.callback(api_client.delete_test_account, account["id"])

        yield {"workspace": workspace, "account": account}
```

`ExitStack` invokes callbacks in reverse order of registration. If creating the account fails after the workspace was created, the workspace deletion callback still runs. In real projects, delete APIs must handle already-deleted or nonexistent resources; cleanup should be idempotent and log failures. Teardown errors must appear in test reports and never be silently ignored.

For temporary files, prefer context managers:

```python
from pathlib import Path
from tempfile import TemporaryDirectory


def test_export_creates_report(export_service):
    with TemporaryDirectory(prefix="qa-export-") as temp_dir:
        output_path = Path(temp_dir) / "report.csv"
        export_service.write_report(output_path)

        assert output_path.exists()
        assert output_path.stat().st_size > 0
```

The directory is cleaned up upon exiting `with`, even if assertions throw exceptions. If a file needs to be kept as evidence, copy the inspected and sanitized artifact to report storage before the context exits; do not keep the entire temporary directory indefinitely.

## 8. Detection by Resource Type

### Processes, Threads, and Network Ports

Record test-created PIDs or process groups, allocated ports, and the owner run. After the test, verify processes have exited and sockets are closed. Prefer dynamic ports or a port allocator rather than assigning one fixed port across workers. If child processes are spawned via a shell or test server, ensure the runner terminates and awaits process exit within a bounded timeout.

A frequent bug is a test starting a background server and closing only the client connection without stopping the server. The next run hits `address already in use`. During investigation, cross-reference port, PID, creation time, and run ID; do not kill processes solely by port number without verifying ownership.

### Databases and Connections

Monitor open connection counts, unfinished transactions, temporary schemas/databases, and records tagged with a run ID. Use pool metrics or `pg_stat_activity`/equivalent tools to spot long-lived idle connections. Inspect both test-runner connections and application-opened connections. For temporary databases, store resource IDs and verify deletion status; do not drop databases by broad name patterns without verifying ownership.

### Containers and Kubernetes Resources

Label containers, networks, volumes, and namespaces by run. Verify containers have stopped, volumes/networks have been reclaimed, and namespaces contain no run-created resources. For Kubernetes, track Pods, Jobs, PVCs, Services, ConfigMaps, and temporary Secrets as well; delete namespaces only when created specifically for the run and ownership is verified.

### Browsers and Automation Sessions

Close pages, browser contexts, drivers, and browser processes in the right order. Do not close only tabs if the browser context or driver keeps processes alive. Use fixture teardown and save PIDs/session IDs for diagnostics. Verify profiles, download directories, and debug ports are not shared across workers.

### Queues, Topics, and Subscriptions

Isolate queues/topics per run or worker when tests publish/consume. After a run, confirm subscriptions and consumers have stopped and test messages have been drained or deleted by namespace. If using a shared queue, add correlation IDs and run-scoped message filtering so stale data does not cause new tests to falsely pass or fail.

### Cloud and External Services

Tag owner, run ID, environment, expiration timestamp, and ticket ID if applicable. Inventory VMs, disks, IPs, load balancers, buckets, database instances, temporary secrets, and preview deployments. Use provider inventory APIs to compare resources by tag; do not rely solely on display names since names can collide or be changed.

## 9. Checking Leftover Resources Across Multiple Runs

A single run may not expose a leak because the leftover amount is too small. Repeatedly running the same suite on the same runner or temporary environment makes trends stand out.

A simple soak check:

1. Initialize the runner and dependencies; wait for warm-up to finish.
2. Record baselines for processes, connections, containers, temp files, and resource inventory.
3. Run the suite once, collect results, and verify cleanup.
4. Repeat multiple times with different run IDs on the same runner.
5. After each run, record remaining resource counts and utilization.
6. Compare trends against baseline, allowed thresholds, and the allowlist.
7. If counts rise continuously or fail to return to a stable band, save inventory and profiles for investigation.

Example tracking table:

| Run | Run-owned containers left | Test DB connections | Temp files left | Cleanup result |
|---|---:|---:|---:|---|
| Baseline | 0 | 0 | 0 | Clean |
| `run-01` | 0 | 0 | 0 | Pass |
| `run-02` | 1 | 0 | 2 | Needs investigation |
| `run-03` | 2 | 1 | 4 | Growing leak trend |

These numbers merely illustrate how to read trends. In practice, define "leftover" precisely by resource owner, cleanup wait time, and permitted retained resources. A shared cache or connection pool can persist across runs; what must be caught is unbounded growth or run-specific resources failing to release.

## 10. Distinguishing Real Leaks from Intentionally Retained Resources

Not every resource surviving teardown is a defect. Some systems keep image caches, connection pools, browser binaries, or shared databases to reduce runtime. To avoid false positives, define retention policies:

- **Shared baseline:** resources created prior to the run or belonging to the CI platform, with a clear owner and purpose.
- **Run-scoped:** resources belonging strictly to one run, which must be reclaimed when the run ends.
- **Worker-scoped:** resources allowed to live while a worker is active, which must be reclaimed when the worker stops or its lease expires.
- **Retained by policy:** resources kept for investigation, snapshots, or audits; requires approval and a TTL.

Baselines must be captured after shared components have initialized. Comparing against zero before warm-up can trigger false leak alerts for normal pools or caches. Conversely, never allowlist old resources indefinitely; allowlists must specify owner, reason, scope, and review deadline.

## 11. Automatically Reclaiming Orphan Resources via TTL and Janitor

A janitor job can locate expired temporary resources or resources belonging to finished runs that still exist. This acts as a safety net when pipeline teardown fails to run.

Safe reclamation rules:

1. Query only resource types and environments within the janitor's authorized scope.
2. Verify owner, run ID, and tags/labels before taking action.
3. Confirm the run has ended or the lease has expired; never reclaim resources of active runs.
4. Apply a grace period to avoid deleting newly created resources or resources undergoing eventual cleanup.
5. Run in dry-run mode and log candidate resource IDs before enabling automatic deletion.
6. Skip resources lacking an owner or showing signs of belonging to shared environments; route them to an investigation queue.
7. Write audit logs before/after actions and verify resources were reclaimed.

Never use sweeping commands like pruning all containers, volumes, or namespaces on a shared runner to fix one run's leak. Reclamation must rely on verified resource IDs and ownership. An unscoped janitor can cause a larger outage than the leak it is meant to fix.

## 12. Monitoring Metrics and Alerts

For early detection, record metrics per run and per worker rather than only machine-wide totals:

| Metric | Meaning | Signal to investigate |
|---|---|---|
| Orphan resource count | Resources from finished runs still existing | Count > 0 outside allowlist |
| Cleanup failure rate | Teardown failure rate | Rising over time or concentrated in one fixture |
| Resource age | Age of temporary resources | Resources exceeding TTL or grace period |
| Open connection/handle count | Still-open connections and handles | Rising after each run or failing to return to baseline |
| Disk usage by run | Size of run-owned files/volumes | Directories or volumes accumulating unboundedly |
| Container/namespace count | Number of temporary environments existing | Run finished while resources remain |
| Queue depth by namespace | Unprocessed messages | Old run's queue still holds data after cleanup |
| Cost per run | Cloud cost attributed per run | Costs rising while workload stays constant |

Set thresholds based on baselines and operational targets. For temporary resources that must be deleted immediately, the threshold can be a single leftover resource past the grace period. For memory or caches, use growth thresholds and consecutive measurement counts to avoid alerting on short-term fluctuations.

Alerts should include run ID, resource type, resource ID, owner, resource age, and a link to cleanup logs. Never put secrets or sensitive data into labels or alert payloads.

## 13. Workflow for Investigating and Fixing Detected Leaks

When inventory or metrics report leftover resources, proceed systematically to find the root cause:

1. **Isolate:** identify the run, worker, test, and fixture that created the resource; cross-check creation time against teardown time.
2. **Verify ownership:** inspect labels, registries, or audit logs. Never delete without knowing who owns the resource.
3. **Inspect lifecycle:** check whether setup finished, whether cleanup callbacks were registered, and whether teardown ran and errored.
4. **Reproduce:** run the test standalone, loop it on the same worker, or force a mid-setup failure to see if cleanup handles it.
5. **Identify root cause:** missing `finally`, late callback registration, swallowed exceptions, unawaited child processes, unfinished async tasks, or unrecorded resource IDs.
6. **Recover safely:** collect evidence, verify ownership, and reclaim exact resources or escalate to the environment owner.
7. **Fix root cause:** add idempotent cleanup, context management, TTLs, ownership tags, or post-cleanup verification.
8. **Re-verify:** run tests under pass, mid-setup failure, timeout, and cancellation conditions; check inventory after each case.

If the leak stems from shared infrastructure, coordinate with the runner or platform owner. Never arbitrarily delete unidentified resources or resources that may be serving another job.

## 14. End-to-End Example: Detecting Leftover Containers and Databases

Suppose CI creates one Compose project per pipeline job. After several runs, the runner starts running out of disk space and new jobs fail to create databases. Inspecting inventory reveals several containers and volumes still carrying labels from finished runs.

1. **Cross-reference run ID:** list containers/volumes by labels `owner=ci-test` and `run_id`; compare against pipeline status.
2. **Verify age and owner:** confirm runs have finished, resources do not belong to active preview environments, and the grace period has passed.
3. **Check teardown logs:** discover test jobs failed before the `docker compose down` step; the cleanup script did not run when the process was terminated.
4. **Fix lifecycle:** move teardown into an `always` pipeline step, save logs before deleting, and use a distinct project name per run.
5. **Add post-cleanup check:** query inventory by run ID and flag a cleanup failure if containers or volumes remain outside the allowlist.
6. **Add janitor:** run periodic dry-runs, then reclaim expired resources belonging to finished runs only after verifying ownership.
7. **Test failure scenarios:** deliberately force test failures, timeouts, and job cancellations; verify resources are reclaimed or caught by the janitor.

After the change, track orphan resource counts, disk usage, and cleanup failure rates across multiple runs. If leftover counts return to expected levels and stay flat over time, there is evidence of improvement. Seeing one green pipeline right after a fix is not enough to conclude the leak is fully resolved.

## 15. Common Mistakes

- **Checking only test pass/fail:** tests can pass while leaving containers, accounts, or temporary files behind.
- **Omitting owner/run ID:** makes it impossible to tell which run owns a resource and causes cleanup to delete the wrong items.
- **Capturing baseline before warm-up:** legitimate caches or pools are misidentified as leaks.
- **Comparing system-wide resource totals:** resources from other jobs skew results; filter by owner and namespace.
- **Cleaning up only on the success path:** exceptions, timeouts, or cancellations leave resources behind.
- **Registering teardown after creating all resources:** if setup fails midway, already-created parts go unreclaimed.
- **Swallowing cleanup errors:** the pipeline reports pass even though resources were not deleted.
- **Using broad prune/delete commands:** can disrupt other runs or shared environments.
- **Not waiting for eventual deletion:** checking too early creates false positives; waiting forever hides real leaks.
- **Only cleaning orphans without fixing the cause:** resources continue leaking in subsequent runs.
- **Retaining investigation resources without TTLs:** temporary exceptions become permanent leaks.
- **Not testing fail/cancel scenarios:** teardown may work on pass yet fail when a runner stops.

## 16. Leak Detection and Prevention Checklist

**Before the run**

- [ ] Unique run ID and owner exist for temporary resources.
- [ ] Permitted baseline resources and post-warm-up baselines are defined.
- [ ] Every resource type has an appropriate inventory or observation method.
- [ ] TTLs and retention policies are defined.

**During the run**

- [ ] Cleanup is registered immediately after each successful allocation.
- [ ] Resource ID, owner, worker, and creating fixture are recorded.
- [ ] Context managers, `finally`, or equivalent teardown mechanisms are used.
- [ ] Cleanup can run multiple times without unexpected errors.
- [ ] Mutable resources are not shared across workers without isolation.

**After the run**

- [ ] Logs and evidence are collected before teardown.
- [ ] Resources are inventoried by run ID after a bounded grace period.
- [ ] Results are compared against baseline and allowlist.
- [ ] Cleanup failures and orphan resources are recorded in reports.
- [ ] Resources are verified reclaimed before marking cleanup complete.
- [ ] Janitors reclaim only resources with verified owners and expired runs.

**Periodic checks**

- [ ] Re-run suites repeatedly on the same runner to catch rising resource trends.
- [ ] Test teardown under setup errors, assertion failures, timeouts, and cancellations.
- [ ] Monitor orphan count, cleanup failures, resource age, and disk/connection usage.
- [ ] Review allowlists and TTLs; remove expired exceptions.

Detecting resource leaks requires evidence of ownership and lifecycle, not just one unusually high metric. When every temporary resource carries a run ID, cleanup is registered right after allocation, inventory is reconciled after teardown, and trends are tracked across runs, teams can pinpoint root causes early, reclaim within exact bounds, and keep test suites stable in CI/CD.
