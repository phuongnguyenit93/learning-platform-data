# Preventing Test Suites from Contending for Environments or Data

In CI/CD, multiple test suites may run concurrently and share databases, accounts, queues, directories, ports, or staging environments. When one suite mutates state that another suite is using, results can skew, time out, or fail intermittently.

This phenomenon is called resource contention or test interference. You must define which suite can use which resource, during what window, under what sharing scope, and who has cleanup authority.

## 1. Contention between test suites

Contention occurs when two or more suites share a resource with mutable state without adequate isolation or coordination mechanisms.

Examples:

- API regression and migration tests share one database/schema; migration alters tables while regression is running.
- Two UI suites log in with the same account; the first suite logs out or alters the shopping cart of the second suite.
- Two workers start mock servers on the same fixed port.
- Integration tests and performance tests share a queue; one suite's consumer consumes the other suite's messages.
- Two suites write files with the same fixed name in a shared downloads directory.

Contention can cause tests to read the wrong data, receive responses meant for other requests, assert against state modified by another suite, or produce inaccurate performance conclusions.

## 2. Identification signals

| Signal | Likely contention | Evidence to collect |
|---|---|---|
| Tests pass alone but fail when the full pipeline runs | Shared data or resource contention | Concurrent suites/jobs, run IDs, resource identifiers |
| Failures shift with suite order | Cleanup or state mutation affects subsequent suites | Execution timeline, test order, audit logs |
| Duplicate keys or vanishing records | Multiple suites share a data namespace | SQL logs, tenant/schema, record owner |
| Port already in use | Multiple workers bind the same endpoint | Process ID, port mapping, startup logs |
| Messages processed by another suite | Shared queue/topic/group | Message ID, consumer group, correlation ID |
| UI tests get logged out or see foreign data | Shared account, cookie, or browser profile | Account ID, session ID, profile path |
| Timeouts rise when many suites run | CPU, RAM, DB pool, Grid, or service overloaded | Resource metrics and concurrency timeline |
| Report or screenshot files overwritten | Artifact paths lack namespaces | Worker ID, file path, timestamp |

To confirm, run each suspected suite alone in the same environment, then run suspected pairs concurrently. Keep commit, baseline data, and configuration identical; vary only whether the paired suite runs.

## 3. Classifying resources subject to contention

| Category | Examples | Contention pattern |
|---|---|---|
| Compute | CPU, RAM, disk I/O, threads, processes | Overload, slow scheduler, timeouts |
| Database | Database, schema, table, row, sequence, connection pool | Data overwrites, locks, migration conflicts |
| Identity | User, account, tenant, session, API credentials | Forced logouts, permission shifts, shared state |
| Browser/device | WebDriver session, profile, download path, device slot | Cross-tab/cookie bleed, slot exhaustion |
| Network | TCP port, proxy, DNS alias, mock endpoint | Bind conflicts, misrouting, wrong responses |
| Messaging | Queue, topic, consumer group, subscription | Consumers stealing another suite's messages |
| Filesystem | Temp files, reports, screenshots, uploads/downloads | Overwrites, accidental deletions, reading partial files |
| Service state | Cache, feature flags, rate limits, test stubs | Another suite mutating runtime behavior |
| External sandbox | Payment sandbox, email inbox, cloud bucket | Colliding data, shared quotas, or shared state |

Every resource needs a policy: dedicated, shared read-only, shared with locks, lease-allocated, or governed as a shared service with quotas.

## 4. Defining isolation boundaries

| Scope | Example | Isolation level |
|---|---|---|
| Per test | Dedicated fixtures and records per test case | High for test data |
| Per test class | Database schema or server used by one class | Isolated within a test group |
| Per worker | Dedicated namespace, account, or browser profile | Suited for parallel execution |
| Per suite | Dedicated database/schema per test suite | Separates suites from each other |
| Per run | Dedicated environment and dataset per CI run | High reproducibility, higher cost |
| Shared environment | Single staging/database shared across suites | Requires leases, locks, quotas, and scheduling |

You do not need full new infrastructure for every test. Unit tests can use isolated objects/fakes; integration tests can use dedicated containers or schemas; UI tests can use dedicated accounts and browser sessions; performance tests usually need dedicated environments so load results stay noise-free.

Isolation boundaries must cover every piece of state a test can mutate. Creating separate databases while still sharing accounts, queues, or caches may remain insufficient.

## 5. Namespacing by run, suite, and worker

When resources cannot be provisioned completely separately, name and partition data so multiple suites do not overwrite one another.

~~~text
environment / pipeline / run_id / suite_id / worker_id / test_id
~~~

Example:

~~~text
staging / nightly / run-8421 / api-regression / worker-03 / ORDER-014
~~~

Namespaces should have a stable format, bounded length/characters, derive from unique pipeline/run IDs, and trace back to suite/worker/test. Do not embed secrets, real emails, or personal data. Include namespaces in logs and artifact metadata; define TTLs and owner-based cleanup.

Do not hard-code fixed values like `test-user-1` or `order-100` across pipelines if multiple runs can overlap. If fixed seed data is needed, place it in a separate database/schema or guarantee tests are strictly read-only.

## 6. Database isolation

| Strategy | How it works | When appropriate |
|---|---|---|
| Dedicated database | Each run or suite gets an independent database | Strong isolation needed, resources permit |
| Dedicated schema | Each run/worker uses its own schema inside a shared database | Share server while separating objects |
| Dedicated tenant | Data partitioned by tenant ID | Application supports multi-tenancy |
| Record-level namespace | Each test generates unique IDs and queries by ID | Small tests, shared database |
| Transaction rollback | Test operations execute inside a rolled-back transaction | Synchronous tests without external side effects |
| Snapshot/restore | Each suite starts from a deterministic data snapshot | Large datasets or complex baseline states |

Unit/repository tests can use in-memory or dedicated container databases. Integration tests can use Testcontainers or per-worker schemas. Migration tests need dedicated schemas/databases because they alter structure. End-to-end tests need business-level namespaces. Performance tests should use dedicated databases to avoid load and data from other suites skewing measurements.

### Limits of transaction rollback

Rollback reverts only changes inside that transaction. It does not undo sent emails, published messages, written files, HTTP calls to other services, or operations executed on separate connections. If a test invokes async services, the test transaction may finish before workers process work. Define transaction scopes and out-of-transaction side effects explicitly.

## 7. Account, tenant, and session isolation

Shared accounts cause subtle contention: one suite changes passwords, updates profiles, alters roles, adds items to carts, or terminates sessions while another suite is testing.

Measures:

- Provision separate accounts per suite or worker whenever possible.
- Use dedicated tenants per run if supported by the system.
- Separate read-only accounts from data-mutating accounts.
- Create fresh sessions per test flow and clean up sessions by owner.
- Never share cookie jars or browser profiles across workers.
- Log masked account references in reports for traceability.
- Manage quotas and cap account creation counts.

If only one special account exists, treat it as an exclusive resource: grant a lease to one suite for a bounded window and block concurrent use by others.

## 8. Browser and device isolation

Browser sessions hold mutable state: tabs, URLs, cookies, local storage, caches, permissions, downloads, and focus. Never share a single WebDriver instance or browser profile across concurrent suites.

Allocate one WebDriver session per test/worker by design, a separate user data directory per browser process, a separate download directory per run/worker/test, separate device slots on device farms, dedicated accounts/tenants for state-mutating flows, and artifact paths tagged with run ID/test ID.

With Selenium Grid or cloud browser services, track slot counts, queue times, session IDs, and timeouts. Two suites might not overwrite the same session yet still contend for Grid capacity. When slots exhaust, jobs wait or time out before browsers allocate.

If reusing browser sessions to save time, reuse only within defined boundaries and fully reset state between tests. Never reuse mutable profiles across independent suites.

## 9. File and artifact isolation

Temp files and reports often overwrite each other because multiple suites use identical names like `output.json`, `screenshot.png`, or `downloaded.csv`.

~~~text
artifacts/
  run-8421/
    api-regression/
      worker-01/
        report.xml
        logs/
    ui-regression/
      worker-02/
        screenshot/
        downloads/
~~~

Each run/suite/worker needs its own output directory. Include test ID or attempt ID in filenames when retries occur. Never run wildcard cleanups on parent directories that may hold other suites' artifacts. Delete only files created by the current test or inside dedicated directories. Wait for downloads to finish before reading files, and record owner/run ID metadata.

Do not use a shared temp folder and wipe it all on teardown. A worker finishing early can delete files another suite is still reading.

## 10. Port, mock server, and network endpoint isolation

Test servers often hard-code ports like 8080 or 9090. When multiple workers launch simultaneously, only one process binds the port; others fail or accidentally call into another worker's server.

Prefer OS-assigned dynamic ports, capture the actual bound port after startup, bind endpoints into the test context, create separate container/network namespaces when needed, use a service registry/port allocator if endpoints are shared, and release ports during owner-scoped teardown.

Dynamic ports only solve bind conflicts on a single host. If tests need fixed endpoints reachable by multiple external systems, use a managed endpoint registry and allocator.

## 11. Queue, topic, and message consumer isolation

If multiple suites consume the same queue or topic, one consumer can pick up messages produced by another suite. The sending suite misses expected outcomes; the receiving suite processes payloads outside its test.

Options:

- Dedicated queues/topics per suite or run.
- Dedicated consumer groups when broker semantics permit.
- Dedicated routing keys or tenant namespaces.
- Distinct correlation IDs and event IDs per test flow.
- Harness-level message filtering by run/test ID where appropriate.
- Scoped dead-letter queues and cleanup.

Do not rely solely on correlation IDs for isolation if consumers still pull and ack all messages off a shared queue. Correlation IDs aid classification and tracing; they do not stop consumers from stealing another suite's messages.

## 12. Coordinating resources via leases, locks, and semaphores

Some resources cannot be cloned easily: a piece of hardware, a single staging environment, a special admin account, or a mobile device with limited slots. Access then requires coordination.

### Resource leases

A lease grants resource usage rights for a bounded period. A lease should contain `resource_id`, `owner_id`, `lease_id`, `acquired_at`, `expires_at`, heartbeat/renewal policy, and release/revoke status.

Workflow:

1. Suite requests resources by resource type and capacity.
2. Scheduler checks available resources.
3. Scheduler issues a lease to a specific owner.
4. Worker renews the lease via heartbeat while still needing the resource.
5. On completion, worker releases the lease.
6. If the worker disconnects, the lease expires after a grace period and the resource is reclaimed per policy.

Do not rely solely on short timeouts to revoke leases because slow workers may still be actively using resources. For resources with side effects, use fencing tokens or generation numbers so stale owners cannot keep writing after a lease transfers to a new owner.

### Locks and semaphores

Locks fit critical sections or resources usable by only one suite at a time. Locks must have an owner, timeout, crash-release mechanism, and deadlock prevention. In-JVM locks protect only threads inside that process; multiple runners require distributed locks or a central scheduler.

Semaphores fit finite-slot resources, such as at most five browser sessions. Queues/schedulers fit cases where multiple suites can wait their turn.

Leases fit long-lived resources needing heartbeats/renewals; locks fit short critical regions or mutual exclusion.

## 13. Managing quotas and load on shared environments

Not all contention comes from overwriting state. Some suites simply consume too much capacity: CPU, RAM, connection pools, browser slots, API rate limits, or database IOPS.

Set per-suite quotas: maximum workers, maximum database connections, maximum browser/device sessions, request rate/concurrency toward external services, CPU/RAM limits, execution timeouts, created account/tenant counts, and artifact storage/retention limits.

Performance/load tests should run in dedicated environments or coordinated windows. Running concurrently with functional regression against the same service can induce timeouts and false failures. If sharing is unavoidable, record background load and cap concurrency to interpret results accurately.

## 14. Ephemeral and containerized environments

An ephemeral environment is provisioned for one run or suite, exists briefly, and is destroyed afterward. It reduces shared state and improves reproducibility.

Examples: per-run database containers; service dependencies via Docker Compose/Testcontainers; dedicated Kubernetes namespaces per pipeline; per-worker schemas/tenants inside shared database servers; dedicated mock servers and queues inside test harnesses.

Benefits include controlled initial state, minimal cross-suite interference, image/config versions attached to reports, and run-lifecycle cleanup. Limitations include provisioning startup time, cloud/container quota/permission requirements, real external services remaining shared resources, and storage overhead for large snapshots/seeds.

Not every test needs a full new environment. Combine unit tests with fakes, integration tests with containers, UI suites with isolated tenants, and performance suites with dedicated staging.

## 15. Ownership-based setup and cleanup

Every suite must know precisely which resources it created and is authorized to delete. Ownership must be explicitly recorded rather than guessed by name or timestamp.

Workflow:

1. Generate run ID and suite ID.
2. Allocate namespace/resource leases.
3. Provision fixtures, accounts, schemas, queues, file paths, or browser profiles.
4. Attach owner metadata to resources if the system supports it.
5. Execute tests and record resource IDs in reports.
6. Collect logs/artifacts before cleanup.
7. Delete only resources belonging to the owner.
8. Release leases and record cleanup outcomes.
9. Run a periodic janitor to reclaim expired-TTL orphan resources.

Cleanup must be idempotent: calling it multiple times must not harm other resources. If a resource is already deleted, cleanup can exit safely. If ownership mismatches, cleanup must refuse rather than delete.

~~~text
owner = { run_id, suite_id, worker_id }
namespace = create_namespace(owner)

try:
    resources = provision_test_resources(namespace)
    attach_owner_metadata(resources, owner)
    execute_suite(resources)
finally:
    collect_evidence(resources, owner)
    delete_only_resources_owned_by(resources, owner)
    release_leases(owner)
~~~

If the process is killed before `finally`, a janitor can clean up expired-TTL resources using owner metadata and lease state. Never let a janitor delete all resources matching a broad prefix if that prefix might belong to an active run.

## 16. Preventing cleanup races and orphan resources

Cleanup races happen when one suite starts deleting resources while another suite is still using them. This usually stems from shared namespaces or missing ownership checks.

To prevent this:

- Never share mutable namespaces across independent suites.
- Clean up only resources whose owner ID matches the current run/suite.
- Verify lease validity before deleting.
- Use TTLs with grace periods matching real runtimes.
- Never clean up based solely on resource names or old timestamps.
- Log cleanup requests/outcomes and resource IDs.
- If a resource has multiple consumers, wait for all owners to release or use reference counting.

Orphan resources are resources left behind after abnormal suite termination. Use TTLs and controlled janitors to reclaim them. Before deleting, verify no active lease/heartbeat exists and honor policies protecting data retained for investigation.

## 17. Integrating isolation rules into CI/CD

Pipelines must treat resource provisioning and cleanup as core lifecycle steps, not optional helper scripts.

~~~mermaid
flowchart TD
    A[Create test run] --> B[Allocate namespace and leases]
    B --> C[Provision environment and data]
    C --> D[Readiness and ownership checks]
    D --> E[Run assigned test suites]
    E --> F[Collect reports and evidence]
    F --> G[Cleanup owned resources]
    G --> H[Release leases]
    H --> I[Publish final run summary]
    D -->|Not ready| X[Mark blocked and retain diagnostics]
    E -->|Worker lost| Y[Record attempt and apply retry policy]
    Y --> F
~~~

Before running, create run ID, namespace, resource leases, and environment manifest. During execution, pass owner/run IDs into all suites and logs. When reporting, attach resource references and environment versions. On completion, collect evidence and clean up owned resources. Post-run, confirm leases released and resources cleaned. Periodically, detect orphans and quota leaks.

If a suite cannot acquire a resource lease, the pipeline should mark it BLOCKED/QUEUED per policy rather than running on unallocated resources.

## 18. Example: API regression and migration tests sharing a database

Suppose API regression tests verify order creation flows while migration tests alter schemas. Both target the staging database and `public` schema.

Risks include migrations renaming/dropping columns while API tests query them, migrations truncating test data, API tests inserting records while migrations reset sequences, or migration teardown wiping data created by the API suite.

Better design:

1. Create a per-run schema for API regression.
2. Migration tests provision an ephemeral database/schema from a snapshot.
3. If testing migration on a shared schema is required, grant an exclusive lease and temporarily block other suites from using that schema.
4. Record schema version and migration revision in reports.
5. Clean up by owner; never reset a shared schema while another suite holds a lease.

If testing upgrades against representative data, create a versioned snapshot with masked data. Never use a live regression suite database as a migration fixture.

## 19. Example: multiple UI suites sharing an account

Two UI suites run in parallel using the same account. Suite A adds items to a cart; Suite B asserts an empty cart. Suite B can fail even when the application works properly.

Solutions include assigning dedicated accounts per suite/worker; if uncloneable, granting an exclusive lease; using isolated cart/session namespaces if supported by the app; clearing only carts owned by the suite; creating isolated browser profiles without sharing cookies; and recording masked account references, session IDs, and owners in evidence.

Creating a new browser session alone is insufficient if the backend account still shares cart state.

## 20. Example: performance suite impacting functional suites

A performance suite sends thousands of requests to staging while a functional suite runs smoke tests. The functional suite begins timing out; meanwhile, the performance report shows lower numbers because other jobs consume CPU and connections.

Use a dedicated environment for load tests, schedule during maintenance windows, set quota/concurrency limits, monitor background load and dependency latency, and record co-running suites. Do not compare performance runs if background load conditions differ without explicit disclosure.

If sharing is unavoidable, treat results as measurements under mixed load rather than interpreting them as isolated benchmarks.

## 21. Resource manifest

A manifest shows which resources a run requested and received:

~~~yaml
run_id: ci-8421
suite_id: api-regression
worker_id: worker-03
environment:
  image: api-test-env:2026.12
  database:
    engine: postgres
    version: pinned-version
    schema: test_ci8421_api_worker03
  messaging:
    queue: api-regression-ci8421-worker03
  browser:
    profile: null
resources:
  owner_id: ci-8421-api-regression-worker03
  lease_ids:
    - lease-db-schema-003
    - lease-api-sandbox-011
  expires_at: 2026-12-11T06:00:00Z
cleanup:
  policy: owner-only
  ttl_hours: 8
~~~

This is an illustrative example. Never put passwords, tokens, private endpoints, or personal data in manifests. Secrets should only be referenced from a secret manager per job permissions.

## 22. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Sharing fixed record IDs across all suites | Suites overwrite or delete each other's data | Namespace by run/suite/worker |
| Every suite resets the shared database | Other suites lose data mid-run | Dedicated DB/schema or exclusive lease |
| Isolating browsers only without isolating accounts | Backend state remains shared | Dedicated accounts/tenants or leases |
| Using fixed ports | Concurrent workers hit bind conflicts | Dynamic ports or allocator |
| Adding only correlation IDs on a shared queue | Consumers still consume other suites' messages | Queue/routing/subscription isolation |
| Sharing artifact directories | Screenshots/reports get overwritten | Output paths with run/suite/worker IDs |
| Cleaning up by overly broad prefixes | Deletes another suite's active resources | Owner metadata and owner-only cleanup |
| TTL too short | Reclaims resources while suite is still running | Lease renewal and grace periods |
| Failing to release leases on completion | Resources stay locked and other suites stall | Release in teardown and janitor |
| Running load tests alongside functional tests unlogged | Timeouts and skewed benchmarks | Dedicated environments or schedules/quotas |

## 23. Pre-execution checklist for concurrent suites

- [ ] Inventoried shared databases, accounts, browsers, ports, queues, files, caches, and services.
- [ ] Each resource has a share, isolate, lock, or lease policy.
- [ ] Runs, suites, workers, and tests have suitable identifiers/namespaces.
- [ ] Test data does not share mutable IDs across independent suites.
- [ ] Databases/schemas or tenants are isolated; transaction rollback is not treated as a cure-all for every side effect.
- [ ] Browser sessions, profiles, download paths, and device slots are properly allocated.
- [ ] Queues/topics have routing or subscription isolation; correlation IDs are used for tracing.
- [ ] Ports and mock endpoints are not hard-coded to collide across workers.
- [ ] CPU, RAM, connection pools, Grid slots, and rate limits have quotas.
- [ ] Leases have owners, expirations, heartbeats/renewals, and release policies.
- [ ] Cleanup deletes only resources owned by the current suite.
- [ ] Janitor has TTLs, grace periods, and lease checks before reclaiming orphans.
- [ ] Reports record run/suite/worker IDs, environment manifests, and resource references.
- [ ] Performance suites do not unintentionally disrupt benchmarks or functional suites.
- [ ] Interference tests confirm concurrent suites do not alter each other's results.

## 24. Verifying interference-free concurrency

After designing isolation, verify with deliberate interference testing:

1. Pick two representative suites at risk of sharing resources.
2. Run each suite individually to capture a baseline.
3. Run both suites concurrently with identical commits and policy-partitioned data.
4. Monitor resource owners, database records, queue messages, accounts/sessions, files, and ports.
5. Compare test outcomes, durations, and logs against baseline.
6. Verify Suite A's cleanup does not delete Suite B's resources.
7. Repeat with more workers or concurrent runs within quota limits.

If results change, determine whether the cause is a data isolation bug, capacity contention, or a product defect. Re-run interference tests whenever changing schedulers, namespace formats, resource provisioning, or cleanup logic.

Preventing test suites from contending for environments or data requires clearly defining which resources are shared and who owns them. Run/suite/worker namespaces, dedicated databases and accounts, browser/file/port/queue isolation, leases for exclusive resources, quotas for finite resources, and owner-based cleanup allow suites to run independently. When pipelines record resource manifests and verify non-interference, teams can run multiple suites concurrently while keeping results trustworthy, reproducible, and traceable.
