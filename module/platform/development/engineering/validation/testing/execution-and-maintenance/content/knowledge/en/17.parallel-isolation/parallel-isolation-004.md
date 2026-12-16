# Isolating Filesystems, Ports, Databases, and Accounts per Worker

When CI runs multiple test workers concurrently, each worker may start applications, create files, open servers, write to databases, and log into test systems. If workers share temp directories, fixed ports, databases, or mutable accounts, they can overwrite each other's data, hijack each other's resources, or cause unstable test failures. A test that passes in isolation but fails when run in parallel usually signals a need to inspect ownership and resource scope.

**Worker-level resource isolation** means giving each worker its own namespace and dedicated set of mutable resources, then reclaiming only the resources owned by that worker. The scope goes beyond databases: filesystems, network ports, processes, browser profiles, accounts, sessions, queues, caches, and test data can all collide.

In **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, isolation must be designed as part of the test run lifecycle: identify run/worker/attempt, provision resources, verify readiness, execute, collect evidence, and clean up. This enables higher concurrency while keeping results reproducible, traceable, and safe when a worker times out or is canceled.

## 1. Why Shared Resources Cause Flaky Tests

Suppose a pipeline has four workers. Each worker starts a web application on port `8080`, writes `report.json` in the same `build/test-output` directory, uses the `test_db` database, and logs in with account `qa-user`. When running concurrently:

- The first worker binds port `8080`; remaining workers fail to start or accidentally call the first worker's server.
- Two workers write to the same `report.json`; contents are overwritten or read mid-write by another worker.
- Worker A deletes database records for cleanup while Worker B is asserting on them.
- Worker A logs out or changes the password of `qa-user` while Worker B is using that session.
- Worker A kills a process using a PID stored in a shared file and accidentally kills Worker B's process.
- A test retry reuses a directory, database, or account containing leftover state from the previous attempt.

These errors surface as `Address already in use`, missing files, truncated JSON, failed logins, missing data, assertions reading wrong results, or timeouts. Because they are timing-dependent, they are difficult to reproduce in sequential runs.

## 2. Defining Ownership Before Provisioning Resources

Every mutable resource needs an explicit owner. A namespace is typically built from these components:

```text
<environment>-<run_id>-<job_id>-<worker_id>-<attempt_id>

Example:
ci-8421-job-3-worker-2-attempt-1
```

Meaning:

- `environment`: the test environment, such as CI or integration.
- `run_id`: the pipeline/test run identifier.
- `job_id`: the running job or shard.
- `worker_id`: the worker owning the resource.
- `attempt_id`: the specific attempt, useful when frameworks retry tests.

Not every resource needs all components. A database may be provisioned per worker and shared across tests in that worker; an output directory may be separated per attempt; a test account may be leased for the worker's lifetime. What matters is matching the lifetime scope to the scope of shared state.

Namespace names must be sanitized to fit filesystem, database engine, and provider constraints. Use safe characters only, enforce length limits, and append a hash if shortening is needed without risking collisions. Never embed emails, usernames, tokens, or personal data in resource names.

## 3. Resource Matrix and Isolation Strategies

| Resource | Common collision | Per-worker isolation strategy | Evidence to preserve |
| --- | --- | --- | --- |
| Temp directories/files | Overwrites, partial reads, cross-cleanup | Separate root directory, namespaced filenames, temp directory fixtures | Workspace path, file manifest, owner/run ID |
| Network ports | Two servers bind same port, test calls wrong server | Dynamic port binding, container port mapping, dedicated endpoints | Actual host/port, process/container ID |
| Database/schema | Duplicate data, cross-resets/migrations | Separate database/schema/tenant per worker | Database/schema ID, migration and seed versions |
| Accounts | Password changes, logouts, lockouts, profile mutations | Dedicated accounts or exclusive leases | Account alias, lease ID, allocation state |
| Browser/session | Shared cookies, local storage, profiles, downloads | Dedicated browser context/profile per worker | Browser version, context ID, artifact path |
| Queue/cache/object storage | Receiving wrong messages, key collisions, cross-deletions | Dedicated queue/group/key prefix/bucket namespace | Resource name, correlation ID, cleanup status |
| Process/container | Killing wrong process, container name collisions | Separate process group/container name | PID/container ID and owner label |

Not every resource can be duplicated. If a provider grants only one account or shared endpoint, use a time-bounded lease/lock or serialize the group of tests using that resource. Never share mutable resources simply because provisioning separate ones is inconvenient.

## 4. Isolating the Filesystem with Separate Root Directories

Do not let parallel tests write to a fixed path like `test-output/result.json`. Create a dedicated directory per worker or test attempt, and place all temporary files and mutable outputs inside it.

Example layout:

```text
test-artifacts/
  ci-8421/
    worker-1/
      attempt-1/
        downloads/
        screenshots/
        reports/
    worker-2/
      attempt-1/
        downloads/
        screenshots/
        reports/
```

Principles:

- Use unique temp directories created by the OS or test framework.
- Separate `temp`, `downloads`, `screenshots`, `logs`, and `reports` per worker/attempt.
- Pass workspace paths through fixture configuration rather than concatenating global paths in tests.
- Never use fixed filenames if multiple tests can write concurrently.
- Write files atomically when readers must not observe partial contents: write to a private temp file on the same filesystem and rename/replace according to platform semantics.
- Do not rely on the current working directory if a runner can execute multiple projects or jobs in the same workspace.
- Clean up only directories owned by the worker after collecting artifacts to retain.

## 5. Java: Using `@TempDir` and `Files.createTempDirectory()`

JUnit Jupiter supports `@TempDir` to provision a temp directory for a test or test class. The framework manages the directory lifecycle according to that scope.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReportWriterTest {
    @Test
    void writesReportIntoIsolatedDirectory(@TempDir Path tempDir)
            throws Exception {
        Path report = tempDir.resolve("report.json");

        Files.writeString(report, "{\"status\":\"passed\"}");

        assertEquals("{\"status\":\"passed\"}",
            Files.readString(report));
    }
}
```

Each test receives its own temp directory managed by JUnit's lifecycle. If multiple tests within a class need to share one directory, `@TempDir` can be placed on a field or lifecycle method parameter per JUnit rules. Do not assume the directory persists after the test finishes; if artifacts must be kept on failure, copy them to the run's report directory before framework cleanup.

When creating per-worker directories outside a JUnit fixture:

```java
Path workerRoot = Files.createTempDirectory(
    "ci-8421-worker-2-"
);
Path downloads = Files.createDirectories(workerRoot.resolve("downloads"));
Path reports = Files.createDirectories(workerRoot.resolve("reports"));
```

`createTempDirectory` generates a unique name under the default temp directory. If the pipeline needs the directory inside an artifact-preserved workspace, pass the parent directory provisioned for the run instead of relying on the machine's default temp directory.

## 6. Avoiding Overly Broad Filesystem Cleanup

Cleanup is where cross-worker interference often happens. One worker must not delete `test-output`, `build`, or shared temp directories while other workers are still running.

Safety rules:

1. Record the exact root path created by the worker during setup.
2. Normalize the path and verify it resides inside the permitted managed root.
3. Verify the owner/run ID before deleting.
4. Never delete empty paths, the workspace root, or parent directories caused by missing configuration.
5. Handle symlinks/reparse points carefully; never follow links outside the expected namespace.
6. If cleanup fails, log the resource path and error for a janitor to handle later; never escalate to broader deletion.

If multiple workers contribute to a single artifact collection, each worker should write to its own directory. A separate aggregation step running after all workers complete can read and merge reports. Aggregation should be a distinct step with explicit dependencies, rather than letting workers write to a single shared summary file.

## 7. Isolating Ports via Dynamic Binding

Hardcoding ports like `8080` or `5432` frequently causes collisions when multiple workers start servers or dependencies on the same host. Prefer letting the OS assign a free port by binding port `0`, or letting the container runtime map container ports to dynamic host ports.

With Java `ServerSocket`, you can ask the OS to pick a port:

```java
try (ServerSocket server = new ServerSocket(0)) {
    int assignedPort = server.getLocalPort();
    // Configure the client/test to use assignedPort while the server stays bound.
}
```

This snippet illustrates dynamic port binding. In real test servers, configure the server/framework itself to listen on port `0`, then read the assigned port from the server instance. Do not open `ServerSocket(0)`, read the port, close the socket, and then start another server on that port; in between those two steps, another process can claim the port (a port allocation race).

## 8. Avoiding the "Find-Free-Port-Then-Close" Pattern

A common anti-pattern is:

1. Find an unused port.
2. Close the probe socket.
3. Start the application on the discovered port.

The gap between steps 2 and 3 creates a race condition. Another worker or process can bind that port first, causing tests to fail intermittently with `Address already in use`.

Better options:

- Have the web server bind port `0` directly and query the actual port after startup.
- Have the container runtime publish dynamic ports and query the mapped port from the running container.
- Use a test framework that allocates ports and manages server lifecycles.
- Keep the bound socket open and pass it to the server if the framework supports socket activation or connector injection.

Do not share a fixed port across multiple servers merely because they serve the same type of test. If a shared reverse proxy is required, it must have explicit routing namespaces and separate upstreams per worker.

## 9. Testcontainers: Reading Mapped Ports Instead of Assuming Host Ports

When using Testcontainers, a container exposes internal ports that the runtime maps to available host ports. Tests must read the mapped port after the container starts.

```java
PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:16")
    .withDatabaseName("testdb")
    .withUsername("test")
    .withPassword("test");

postgres.start();

String jdbcUrl = postgres.getJdbcUrl();
String host = postgres.getHost();
Integer mappedPort = postgres.getMappedPort(5432);
```

This is a Testcontainers Java API example; project dependencies and lifecycle management are required. Do not assume PostgreSQL is always reachable at `localhost:5432`. The container runtime may map to a different port or host; use the JDBC URL, host, and port provided by the container. In parallel suites, each worker can run its own container or share a wider-scoped container with separate databases/schemas; the choice depends on overhead and required isolation.

## 10. Verifying Readiness After Port Allocation

A bound port does not mean an application is ready to serve requests. After starting a server or container, wait for meaningful readiness conditions:

- The health endpoint returns ready.
- Database connections succeed and migrations have completed.
- Consumers have subscribed or queues are declared.
- The application has finished startup and loaded required configuration.

Wait using polling with a finite timeout. Never use a fixed `sleep` as proof that a server is ready. If the health endpoint returns `200` before dependencies finish initializing, use a readiness check tailored to test requirements rather than merely checking process liveness.

When readiness times out, capture startup logs, the endpoint, assigned host/port, and container/process status. Do not retry startup indefinitely, as doing so can mask configuration bugs or port conflicts.

## 11. Isolating Databases per Worker

Databases can be isolated using dedicated databases, schemas, or tenants. For workers, namespaces typically include the run and worker IDs:

```text
ci_8421_worker_1
ci_8421_worker_2
ci_8421_worker_3
```

Each worker receives only the connection profile for its namespace. Before tests start, a provisioner creates the database/schema, runs migrations, and seeds required data. When the worker finishes, it closes its connection pool, collects reports, and cleans up only owner-verified resources.

Choose scope based on test goals:

- Dedicated database when independent migrations, database-level state changes, or strong isolation are needed.
- Dedicated schema when isolating tables and data within the same database.
- Dedicated tenant when the application enforces complete tenant filtering/authorization and tests only mutate tenant-scoped business data.
- Locks or serialization when global resources cannot be partitioned.

Never let multiple workers run migrations or resets concurrently on a shared schema. With separate tenants, every query, cache key, and background job must preserve the tenant context.

## 12. Provisioning Databases and Connection Profiles Safely

Database/schema names should be derived from sanitized namespaces. Never concatenate user-supplied or test-data strings directly into SQL identifiers. Database/schema names typically cannot be bound as SQL value parameters; validate against a character allowlist, enforce length limits, and use the database driver's identifier-quoting APIs.

Setup steps:

1. Generate a unique namespace from run/worker/attempt.
2. Provision the database/schema using a least-privilege service account.
3. Run migrations and seeds at a known version.
4. Provide connection strings to the worker via a secret/config channel.
5. Verify the connection targets the expected host, database, and schema.
6. Cap connection pool sizes so total load stays within server quotas.
7. During teardown, stop background tasks, close pools, and then clean up.

Never print passwords or full connection strings to logs. Log the redacted host, database alias, schema, TLS mode, and connection profile ID for traceability.

## 13. Isolating Accounts per Worker

Test accounts are stateful resources: passwords, sessions, MFA, roles, lockout counters, profiles, locales, shopping carts, and preferences can change during tests. If multiple workers share an account, one worker's actions can invalidate another worker's session, alter state, or trigger login lockouts.

Strategies:

- **Dedicated account per worker:** suitable when the provider allows creating multiple test users and workers modify profiles/sessions.
- **Exclusive account lease:** allocate an account from a pool to one worker for a lease duration; the worker returns it after cleanup.
- **Shared read-only account:** suitable only when tests do not modify profiles/sessions, have no lockout side effects, and the provider permits concurrent sessions.
- **Role/permission-specific accounts:** create separate accounts per tested role to verify authorization without altering a shared account's role.
- **Serialize test groups:** use when the provider supplies only one account or global account state cannot be isolated.

Never use a single shared admin account across the entire suite when tests verify user permissions. Account sharing can produce false passes because the account has higher privileges than the role under test.

## 14. Account Pools and Lease Lifecycles

When account counts are limited, manage them via a pool. A lease must record owner, grant time, TTL, and return rules.

```text
Account pool:
  qa-worker-01 -> leased to run 8421 / worker 1
  qa-worker-02 -> leased to run 8421 / worker 2
  qa-worker-03 -> available

Lease metadata:
  account_alias
  run_id
  worker_id
  lease_id
  acquired_at
  expires_at
```

Workflow:

1. The worker requests an account matching the needed role and environment.
2. The allocator locks/leases an unused account.
3. The worker receives the alias and secret through a secure channel.
4. The worker verifies login and permissions before running tests.
5. The worker runs tests within the lease window.
6. Teardown logs out, clears sessions, or resets state according to policy.
7. The worker releases the lease; the allocator marks the account available after reset succeeds.
8. If the worker is killed, the lease TTL expires and a janitor verifies state before re-issuing.

Never re-issue an account merely because its TTL expired if the old session might still be active or state has not been reset. Leases need fencing tokens/versions or equivalent mechanisms if the system can keep an old worker alive after revocation; otherwise, two workers could use the same account after lease expiry.

## 15. Sessions, MFA, and Login Limits

Even a dedicated account can suffer contention if the same account opens multiple browser sessions across tests in one worker. Define session scope explicitly:

- One session per test when maximum isolation is required.
- One session per test group when state is reset between tests.
- One browser context per test or worker depending on test goals.
- Separate MFA seeds or test identities when testing MFA flows.

Check policies on concurrent sessions, session invalidation, refresh token rotation, lockouts, and rate limits. If logging in multiple times revokes earlier sessions, parallel tests will fail even when each worker has its own browser profile.

Never store passwords, MFA seeds, refresh tokens, or cookies in Markdown, committed fixtures, or unprotected artifacts. Deliver secrets via the CI secret store and log only account aliases and lease IDs.

## 16. Isolating Browser Profiles and Download Directories

Browser automation also requires separate namespaces. If two workers share a user data directory, cookie database, local storage, or download folder, they can overwrite sessions and files.

Recommendations:

- Create separate browser contexts/profiles per worker or test.
- Configure separate download directories per test if downloads can share filenames.
- Separate screenshots, traces, videos, and browser logs by run/worker/attempt.
- Never share cookie/local storage state across tests with different state expectations.
- If using authenticated storage state as a fixture, treat that file as a secret with restricted read permissions.
- Close contexts/browsers before deleting profiles or download folders.

With Playwright, browser contexts provide lighter-weight session isolation than spawning a new browser process per test. With Selenium, use separate profiles/`user-data-dir` or dedicated WebDriver sessions. Regardless of tool, avoid hardcoding the same profile path across multiple workers.

## 17. Bundling Resource Namespaces in Worker Configuration

A worker should receive a unified resource context at startup:

```java
record WorkerResources(
    String runId,
    String workerId,
    String attemptId,
    Path workspace,
    URI applicationBaseUrl,
    String databaseName,
    String accountAlias
) {}
```

`WorkerResources` is an example data structure for passing configuration, not a mandatory standard. You can add queue names, bucket prefixes, browser profiles, or lease IDs. Never store secrets directly in the record if it gets logged or serialized; use separate secret references or credential providers.

Create the context during setup and pass it down to fixtures, page objects, and clients. Avoid letting individual tests guess worker IDs or construct resources inconsistently. A single consistent configuration source ensures reports reflect the exact workspace, endpoint, database, and account each test used.

## 18. Resource Registries and Ownership Manifests

For suites spanning multiple resource types, a per-worker manifest enables accurate cleanup and investigation:

```yaml
run_id: ci-8421
worker_id: worker-2
attempt_id: attempt-1
resources:
  workspace: artifacts/ci-8421/worker-2/attempt-1
  application_endpoint: http://127.0.0.1:49172
  database_alias: ci_8421_worker_2
  account_alias: qa-worker-02
  lease_id: lease-9f31
created_at: "2026-12-11T04:00:00Z"
ttl_minutes: 90
```

This is an example manifest; never record connection passwords, access tokens, or secrets. A resource registry can persist this metadata in an artifact file or a run-management service. Each resource should track its owner and lifecycle state such as `ALLOCATED`, `READY`, `IN_USE`, `CLEANUP_PENDING`, and `RELEASED`.

Manifests help janitors reclaim only owner-verified resources. If a resource is created but the worker dies before writing its manifest, the provisioner should attach run-ID tags/labels at creation time and use reconciliation to detect orphaned resources.

## 19. Cleanup When Tests Pass, Fail, or Are Canceled

Cleanup must be designed for both happy paths and failure paths. A test can fail an assertion, a process can be killed, or a CI job can time out; you cannot rely solely on `@AfterEach` or in-process `finally` blocks if the process is no longer running.

**During worker teardown**

1. Stop accepting new work.
2. Wait for or stop background tasks within a timeout.
3. Collect logs, screenshots, traces, reports, and resource manifests.
4. Close browsers, servers, connection pools, and clients.
5. Delete worker-owned temp directories once artifacts are saved.
6. Return account leases after resetting sessions/profiles.
7. Mark resources as released.

**At the CI/provisioner level**

- Find resources tagged with run/worker IDs whose TTL has expired.
- Verify the corresponding job has finished.
- Confirm no active processes, connections, or leases remain.
- Clean up exact resource IDs rather than relying on broad wildcards.
- Log cleanup outcomes and any remaining errors.

If cleanup fails, mark `CLEANUP_PENDING` and hand off to a janitor with appropriate permissions. Do not hide cleanup failures that could impact subsequent runs.

## 20. Resource Limits When Scaling Workers

Good isolation does not mean workers can scale infinitely. Each worker can consume a server, database pool, browser, account, file handles, and CPU.

Monitor:

| Metric | Meaning | Overload signal |
| --- | --- | --- |
| Port allocation/startup failures | Collisions or network resource limits | `Address already in use`, servers failing to bind |
| Active processes/containers | Concurrent processes and containers | Rising CPU/memory, slow startup |
| DB connections | Total connections across all workers | Hitting `max_connections`, connection acquisition timeouts |
| Account pool utilization | Accounts currently leased | Workers waiting on leases or duplicate leases |
| Filesystem usage | Temp and artifact disk consumption | Disk full, slow cleanup |
| Open file handles | Open files and sockets | File/socket open errors or incomplete teardown |
| Resource provisioning time | Time spent creating resources | Setup becomes the bottleneck |
| Cleanup backlog | Resources not yet reclaimed | Accumulating orphaned resources |
| Flaky/retry rate | Rate of unstable failures | Contention or state leakage growing with concurrency |

Scale concurrency in steps and measure both throughput and failure rates. If worker count increases while total duration stops dropping, the bottleneck may be the database, account pool, disk I/O, or provider rate limits. Cap workers by real capacity rather than CPU count alone.

## 21. When to Serialize Instead of Isolate

Some resources cannot be easily duplicated: a single provider-supplied account, physical hardware devices, sandboxes with very low quotas, global configuration, or a fixed callback URL. In those cases, use a lock/lease or run that test group sequentially.

Rules:

- Locks must have an owner, timeout, and finite lease duration.
- Locks must be released in teardown with reclamation when a worker dies.
- Do not hold a lock while a test performs unrelated work.
- Clearly report whether a test is waiting on an exclusive resource or blocked.
- Do not put a global lock on the entire suite if only one test group needs the resource.
- If a provider enforces quotas, rate limits, or concurrent session limits, check them before allocating workers.

Serializing a subset of tests is valid when resource boundaries cannot be safely partitioned. Document the rationale and track wait times to decide whether to expand pools or adjust test environments.

## 22. End-to-End Example: Four Workers Running UI Integration Tests

Suppose a pipeline runs four workers testing an order management page. Each worker requires the web application, a database, a browser, and a user account.

**Provisioning**

1. CI generates `run_id` and four `worker_id` values.
2. Each worker receives a separate workspace for downloads, screenshots, traces, and reports.
3. Each worker starts the app/test server on a dynamic port; the actual endpoint is recorded in the resource context.
4. Each worker receives a separate database/schema and runs migrations/seeds.
5. The account allocator grants an appropriately roled account via an exclusive lease.
6. The worker creates a separate browser context and logs in with its assigned account.

**Execution**

- Tests create orders with external references prefixed by worker namespace.
- Downloads are saved into the worker's dedicated directory.
- Browser contexts do not share cookies across workers.
- Tests wait for readiness and UI states using observable conditions.
- Logs and traces include `run_id`, `worker_id`, `test_id`, and correlation ID.

**Teardown**

- Collect artifacts before cleanup.
- Close browser contexts and app servers.
- Close database pools and then clean up worker databases/schemas.
- Reset accounts/sessions and return leases.
- Delete temp directories or flag them for retention when investigation is needed.
- The CI janitor scans for orphaned resources after the run ends.

If the provider supplies only two test accounts, the allocator issues at most two concurrent leases; the remaining two workers wait or run tests that do not require accounts. Never share an account across four workers just to keep concurrency at four.

## 23. Symptom-Based Isolation Failure Triage

| Symptom | Suspected resource | First check |
| --- | --- | --- |
| `Address already in use` | Port | Is the server binding a fixed port or using find-free-then-close? |
| Test calls wrong app/worker | Port/endpoint | Is the base URL taken from this worker's own server instance? |
| Output file overwritten | Filesystem | Are workspace and filenames namespaced by worker/attempt? |
| Missing file or malformed JSON | Filesystem/concurrent write | Did the writer finish/atomically publish before the reader opened it? |
| Database record disappeared | Database/cleanup | Which worker owns the record and is cleanup deleting too broadly? |
| Unique constraint violation | Database/test data | Are IDs generated uniquely per worker/test? |
| Login/session revoked | Account/session | Is another worker sharing the account or refresh token? |
| Account locked out | Account pool | Are multiple logins or retries hitting a shared account? |
| Browser sees another worker's data | Browser/storage | Are context, cookies, local storage, and backend tenant isolated? |
| Test fails after retry | Attempt namespace | Is the new attempt reusing uncleaned state? |
| Disk full or lingering processes | Cleanup/resource quota | Are orphaned resources or artifacts retained too long? |

During triage, compare resource manifests across workers in the same run. Cross-check workspace, endpoint, database alias, account lease, and attempt ID to spot unintentionally shared resources.

## 24. Anti-Patterns to Avoid

- **Hardcoding fixed ports for all workers:** causes bind conflicts or cross-worker calls.
- **Probing for a free port and closing the socket before server bind:** opens a race condition.
- **Writing outputs to a shared directory:** files can be overwritten or deleted by another worker.
- **Sharing one database and truncating before each test:** other workers may be using the data.
- **Using one mutable account across all browsers:** sessions, roles, lockouts, and profiles collide.
- **Sharing browser profiles:** cookies, local storage, and downloads leak across tests.
- **Cleaning up with wildcards or parent paths:** can delete another worker's resources.
- **Creating resources without owners or TTLs:** killed workers leave behind orphaned resources.
- **Returning account leases before resetting sessions:** the next worker inherits stale state.
- **Increasing workers without measuring capacity:** databases, disks, account pools, or providers overload.
- **Retrying in the same namespace without resetting:** new attempts read stale state.
- **Failing to log actual endpoints and resource IDs:** makes it hard to tell which instance a test hit.

## 25. Worker-Level Resource Isolation Checklist

**Namespaces and ownership**

- [ ] Unique `run_id`, `worker_id`, and `attempt_id` present.
- [ ] Every mutable resource has an owner, lifecycle state, and TTL.
- [ ] Resource names sanitized for system limits and free of secrets/PII.
- [ ] Manifest records actual allocated resource IDs/aliases.

**Filesystem and network**

- [ ] Workspace, temp, downloads, screenshots, traces, and reports separated per worker.
- [ ] Cleanup deletes only worker-owned roots after path verification.
- [ ] Servers bind dynamic ports or container runtime assigns mapped ports.
- [ ] Find-free-then-close pattern avoided.
- [ ] Endpoints read from server/container instances and readiness verified.

**Databases and accounts**

- [ ] Databases/schemas/tenants use separate namespaces or tests are intentionally serialized.
- [ ] Migrations/seeds finish before workers run tests.
- [ ] Connection pools and total connections match concurrency.
- [ ] Dedicated accounts or exclusive leases per role/environment.
- [ ] Sessions, MFA, lockouts, and rate limits accounted for.
- [ ] Secrets provisioned via secret store and absent from logs/artifacts.

**Cleanup and observability**

- [ ] Browsers, processes, connections, and background tasks closed in proper order.
- [ ] Diagnostic artifacts saved prior to cleanup.
- [ ] Account leases reset before returning to the pool.
- [ ] Resources have TTLs/janitors for killed-worker scenarios.
- [ ] Metrics cover provisioning, capacity, collisions, and cleanup backlogs.
- [ ] Isolation tested under realistic concurrency with cross-worker checks.

Isolating filesystems, ports, databases, and accounts per worker gives every test run its own resource space, prevents collisions, and enables traceability. Use private temp directories, OS/container-assigned ports, isolated database namespaces, and exclusive account leases; attach owners and TTLs to every resource and scope cleanup strictly. When a resource cannot be safely duplicated, serialize the group of tests that use it. Combining manifests, readiness checks, and metrics lets CI scale concurrency while keeping results stable and reproducible.
