# Cleaning Up Only Resources Belonging to the Current Run

## 1. The Problem: A Test Ending Does Not Mean Every Resource Is Gone

An integration test creates an Order in PostgreSQL, writes a key into Redis, publishes an event to Kafka, writes an attachment file, and starts an HTTP stub. The test finishes and JUnit reports PASS. Yet if teardown runs `TRUNCATE orders`, `FLUSHDB`, deletes a shared Kafka topic, or wipes the root fixture directory, it can destroy another parallel test's data.

Another scenario: a test fails before cleanup, or the CI runner is killed. Rows, queues, topics, files, containers, and locks remain behind. Subsequent runs can misread stale data, contend on resources, or exhaust quotas. Cleanup is therefore part of integration test design, not a few extra delete statements tacked onto the end.

This lesson belongs to the **Isolation and Parallel Execution** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module teaches how to verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to maintain stable CI suites.

After this lesson, you will be able to:

- Identify which resources a test run creates and who is responsible for cleaning them up.
- Tag resources with unique run IDs, test IDs, and owner tokens.
- Build a resource registry that tears down in the right order and exactly once.
- Clean up rows, Redis keys, Kafka topics/groups, queues, files, object storage, containers, processes, and locks by ownership.
- Run multiple tests/workers concurrently without deleting each other's resources.
- Stop producers/workers and wait for in-flight work before deleting data.
- Design idempotent cleanup with timeouts, bounded retries, and clear error reporting.
- Reclaim leftover resources after process crashes using manifests, leases, and a safe janitor.
- Write integration tests proving the current run's resources were cleaned while another run's resources remain intact.

**Overarching principle:** delete a resource only when there is proof that **the current run owns that exact resource**. Similar names, matching tenants, shared topics, or shared folders are never enough to prove ownership.

## 2. Ownership Is a Precondition for Cleanup

Safe cleanup must answer three questions:

1. **Who created the resource?** Test run, test case, worker, or shared system?
2. **What is its exact identifier?** Resource ID, key, topic, path, container ID, lock token?
3. **At deletion time, who still owns it?** It may have been released, transferred, or reused.

### 2.1. Distinguishing Ownership Levels

| Level | Suggested identifier | Resource example |
| --- | --- | --- |
| CI execution | Pipeline/build execution ID | Dedicated Docker network for pipeline |
| Test run | UUID/run ID | PostgreSQL schema, Kafka topic namespace |
| Test class | Class ID + run ID | Class-scoped HTTP stub |
| Test method | Method ID + run ID | Order fixture, temp directory |
| Worker/shard | Worker ID + shard ID | Dedicated test database/schema |
| Resource | Resource ID + owner token | Redis key, lock lease, object version |

A single run can contain many test methods. A single class can run multiple times across shards. Therefore, a class or method name alone is insufficient as a namespace under CI parallelism/retries.

### 2.2. Generating Non-Colliding Run IDs

You can use a random UUID or CI-assigned ID normalized into a resource-safe string:

```java
String runId = UUID.randomUUID().toString();
String namespace = "it-" + runId;
String orderRef = namespace + "-order-001";
String redisPrefix = namespace + ":";
String kafkaTopic = namespace + ".events";
```

This is an illustrative example. Systems needing run traceability can combine pipeline ID, shard, and a random suffix; never rely solely on a timestamp or branch name, as those can collide. When resource names have length/character limits, preserve a unique hash/suffix after sanitizing.

### 2.3. A Run ID Is Neither a Secret Nor an Access Credential

Prefixes/tags aid classification and cleanup, not authorization. Never embed tokens, emails, customer data, or secrets in a run ID. Never rely on "knowing the prefix" as a security control.

### 2.4. Resource Owner Differs from Resource User

A test may use a suite-shared PostgreSQL Testcontainer while owning only its own rows/schema. Using a container does not make the test the container's owner. Likewise, a test may publish to a shared topic while owning only events carrying its correlation ID. Identify the **smallest cleanup unit** the test actually created.

## 3. Rules for Safe Cleanup

A cleanup operation must satisfy these invariants:

- **Exact identity:** delete by the exact resource ID or dedicated namespace, never broad wildcards.
- **Verified owner:** check run ID/owner token/tags/manifest before deleting.
- **Scoped authority:** restrict credentials to the test namespace wherever configurable.
- **Quiescent:** stop write sources and await in-flight work before deleting data.
- **Idempotent:** calling cleanup twice never harms other resources and yields a "cleaned" outcome.
- **Bounded:** enforce deadlines, finite retries, and explicit error reporting when cleanup fails.
- **Observable:** log resource type, redacted/abbreviated ID, owner, outcome, and failure reason.
- **No broad destructive commands:** never wipe a whole database, Redis DB, broker, filesystem root, or shared Docker host.

### 3.1. Dangerous Commands on Shared Test Infrastructure

| Command / operation | Why it is dangerous | Alternative |
| --- | --- | --- |
| `TRUNCATE orders CASCADE` | Wipes other tests' data and related tables | `DELETE WHERE test_run_id = ?` |
| `FLUSHDB`/`FLUSHALL` | Wipes keys outside the namespace | Delete only keys with verified prefix/owner |
| Delete shared Kafka topic | Disrupts other consumers/tests | Per-run topic or filter events by run ID |
| Purge shared queue | Drops another worker's messages | Dedicated queue or ack/delete only run-owned messages |
| Recursive delete on parent folder | Can wipe another suite's fixtures | Delete only the exact temp directory created by the test |
| Docker system prune | Deletes containers/images/networks outside the test | Testcontainers lifecycle or recorded container IDs |
| Kill processes by executable name | Can kill IDEs or other CI/developer services | Process handle/PID + created owner token |
| Delete lock by bare key | Can delete a lock claimed by another worker | Compare owner token/fencing token |

### 3.2. Never Infer Ownership from "Looks Like Test Data"

A row with email `test@example.invalid`, an object in a `test` bucket, or a key starting with `it-` is not enough to delete without proof of run ownership. That data may belong to another active run or an intentional shared fixture.

## 4. Resource Registry: Register Resources at Creation Time

When a test creates multiple resource types, do not rely on memory or guess in a teardown block. Register every resource with an owning scope. The registry can hold cleanup callbacks or handles implementing `close()`.

### 4.1. Resource Lifecycle

```mermaid
stateDiagram-v2
    [*] --> ALLOCATED: create resource
    ALLOCATED --> ACTIVE: register owner + expose
    ACTIVE --> QUIESCING: test finished / failed
    QUIESCING --> CLEANING: stop writers and wait
    CLEANING --> CLEANED: delete exact owned resources
    CLEANING --> CLEANUP_FAILED: bounded cleanup failed
    CLEANUP_FAILED --> CLEANING: retry/reconcile
    CLEANED --> [*]
```

Resources should be registered **immediately upon successful creation and before handing references to other code**. If a subsequent setup/assertion step throws before registration, the resource leaks even when `@AfterEach` runs.

### 4.2. `ResourceScope` with Try-with-Resources

```java
final class ResourceScope implements AutoCloseable {
    private final Deque<AutoCloseable> resources =
        new ArrayDeque<>();
    private boolean closed;

    synchronized <T extends AutoCloseable> T own(T resource) {
        if (closed) {
            throw new IllegalStateException(
                "ResourceScope is already closed"
            );
        }
        resources.push(resource);
        return resource;
    }

    @Override
    public void close() throws Exception {
        List<AutoCloseable> toClose = new ArrayList<>();
        synchronized (this) {
            if (closed) return;
            closed = true;
            while (!resources.isEmpty()) {
                toClose.add(resources.pop());
            }
        }

        Exception aggregate = null;
        for (AutoCloseable resource : toClose) {
            try {
                resource.close();
            } catch (Exception failure) {
                if (aggregate == null) {
                    aggregate = new Exception(
                        "One or more owned resources failed to close"
                    );
                }
                aggregate.addSuppressed(failure);
            }
        }
        if (aggregate != null) throw aggregate;
    }
}
```

This is a teaching implementation. The registry closes in reverse registration order (LIFO), suitable when later resources depend on earlier ones. Consider lifecycle requirements if async cleanup callbacks, concurrent closes, or explicit shutdown phases are needed. In a simple scope, a single test thread owns the registry; never share one mutable registry across multiple parallel test methods.

### 4.3. Registering Resources at Point of Creation

```java
try (ResourceScope scope = new ResourceScope()) {
    OwnedTempDirectory temp = scope.own(
        createOwnedTempDirectory(runId)
    );
    WireMockHandle stub = scope.own(startOwnedWireMock());
    OwnedOrder order = scope.own(createOrderForRun(runId));

    exerciseOrderFlow(order, stub.server(), temp.path());
}
```

These factories and wrappers (`OwnedTempDirectory`, `WireMockHandle`, `OwnedOrder`) are project helpers, not built-in APIs; the wrappers implement `AutoCloseable`. Raw `Path` or objects not implementing `AutoCloseable` cannot be registered directly here. Every handle must know **how to verify ownership and clean up accurately**. `OwnedOrder.close()` must never run an unconditional `DELETE FROM orders`.

### 4.4. LIFO Cleanup Does Not Replace Dependency Ordering

If a worker writes to Kafka while reading PostgreSQL, stop the worker before deleting topics or rows. Registering the worker after data lets LIFO stop the worker first; however, complex dependencies benefit from explicit phases (quiesce → stop → delete → verify) rather than relying solely on `close()` order.

## 5. Separating Run-Scoped and Test-Scoped Resources

An integration suite typically has three tiers:

| Tier | Lifetime | Example | Who cleans up |
| --- | --- | --- | --- |
| Shared infrastructure | Full suite/CI job | PostgreSQL Testcontainer, Kafka broker | Suite/container owner |
| Run-scoped | Single test execution/shard | Schema, topic namespace, Redis prefix | Run scope |
| Test-scoped | Single test method | Rows, temp dir, WireMock scenario | Test scope |

### 5.1. Share Infrastructure, Isolate Data

Sharing one PostgreSQL Testcontainer saves startup time; each test can insert rows with a unique `test_run_id`. When DDL/schema isolation is required, create a dedicated schema per run or database per shard. Never stop a shared container from `@AfterEach`.

### 5.2. JUnit Lifecycle

A simple pattern:

```java
class OrderIntegrationTest {
    private ResourceScope scope = new ResourceScope();
    private String runId;

    @BeforeEach
    void setUp() {
        scope = new ResourceScope();
        runId = "it-" + UUID.randomUUID();
    }

    @AfterEach
    void tearDown() throws Exception {
        scope.close();
    }

    @Test
    void createsOrder() {
        OwnedOrder order = scope.own(
            createOrderForRun(runId)
        );
        assertOrderCanBeRead(order.id());
    }
}
```

This is a skeleton. If `setUp()` fails before assigning `scope`, `tearDown()` must be null-safe or `scope` must be initialized on the field. When test classes run in parallel, never share instance fields across methods; configure JUnit test instance lifecycles appropriately and keep scopes per method.

### 5.3. Spring TestContext Cache Is Not a Resource Owner

Spring can cache `ApplicationContext` across test classes. `@DirtiesContext` closes/evicts the context per Spring semantics; it does not delete DB rows, Redis keys, Kafka topics, object storage, or cloud resources created by tests. Likewise, closing a context does not necessarily stop shared Testcontainers managed by another lifecycle owner.

### 5.4. `@Transactional` Is Not Universal Cleanup

JUnit `@Transactional` typically rolls back the transaction bound to the test thread. Work running on scheduler threads, executors, async listeners, or separate processes runs in distinct transactions and can commit durably. For those side effects, explicit resource ownership and cleanup are required. Query committed state from an independent connection when verifying cross-thread interactions.

## 6. Databases: Deleting Only Rows of the Current Run

### 6.1. Tagging Test Data with Owner IDs

A test table might include columns:

```sql
CREATE TABLE integration_test_orders (
    id UUID PRIMARY KEY,
    test_run_id VARCHAR(80) NOT NULL,
    test_case_id VARCHAR(160) NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_it_orders_run
    ON integration_test_orders(test_run_id);
```

This schema illustrates a test-specific table. For production tables tested directly, add markers only if the domain/schema permits; never alter production schemas solely for cleanup convenience unless approved by design.

### 6.2. Deleting with Exact Predicates

```sql
DELETE FROM integration_test_orders
WHERE test_run_id = :currentRunId
  AND test_case_id = :currentTestCaseId;
```

If a resource belongs to the whole run (not one method), filter by `test_run_id`. When one run executes multiple tests in parallel, never wipe the entire run from `@AfterEach`; run-level cleanup runs only after **every test/worker in that run finishes**.

### 6.3. Foreign Keys and Deletion Order

With `order_items`, `payments`, and `outbox_events`, check whether FK cascades are designed for the test namespace. Either delete the parent row by run ID letting cascades clear children, or delete children first along relations. Never use `TRUNCATE ... CASCADE` to dodge ordering on a shared database.

### 6.4. Cleanup Transactions Must Commit

If cleanup runs inside a rolled-back test transaction or an uncommitted transaction, rows remain. With JDBC/JPA, run cleanup in an explicitly committed transaction and re-query from a fresh connection to confirm no rows belonging to the run remain.

### 6.5. Dedicated Schemas/Databases

When creating a dedicated schema like `it_<run_suffix>`, drop only schemas recorded in the registry with a matching owner token. Validate schema names against an allowlist pattern and quote identifiers properly; SQL parameters cannot bind identifiers as values. Never concatenate raw test/user input into `DROP SCHEMA`.

### 6.6. Never Delete Baseline Data

A test may read pre-seeded catalog/reference data. Delete only rows created by the test; if a fixture is shared and read-only, it sits outside the test's cleanup scope. If a test mutates a shared baseline, use transactions, clones, schema snapshots, or controlled restore procedures.

## 7. Redis: Namespace by Run, Never `FLUSHDB`

### 7.1. Unique Prefixes

```text
it:<run-id>:<test-id>:order:<order-id>
it:<run-id>:<test-id>:lock:<operation-id>
it:<run-id>:<test-id>:cache:<cache-key>
```

Every test-created key should carry the run namespace. Never use a generic prefix like `test:` if multiple pipelines share Redis.

### 7.2. Deleting Keys Under the Exact Prefix

On standalone or clustered Redis, use `SCAN` over the verified namespace pattern and delete exact matched keys via `UNLINK` or an appropriate command. `KEYS` can block servers on large keyspaces; `FLUSHDB` and `FLUSHALL` are unsafe on shared instances.

In Redis Cluster, scan the keyspace on each primary node per client/library semantics; a single `SCAN` on one node does not cover the whole cluster automatically. When batching `UNLINK`, pass only keys verified to match the exact owned prefix.

### 7.3. `SCAN` Can Observe Moving Keyspaces

Keyspaces can change mid-scan. Stop producers first, iterate the cursor per Redis semantics, and verify afterward. If a parallel test keeps writing under the same prefix during teardown, cleanup can miss keys created after the scan pass. Therefore: **quiesce first, delete second**.

### 7.4. Lock Keys Require Compare-and-Delete

If a lock value holds an owner token, cleanup releases it only when the current value equals the test's claimed token. Never issue a blind `DEL lock:key`: the lease may have expired and another worker may now hold that key. Monotonic fencing tokens also prevent stale owners from writing after losing their lease.

## 8. Kafka: Run-Owned Topics, Consumer Groups, and Events

### 8.1. Dedicated Topics When Tests Need Whole-Topic Ownership

Example:

```text
it.<run-id>.orders
it.<run-id>.payments
it.<run-id>.dead-letter
```

Dedicated topics fit tests inspecting retention, partitions/offsets, or DLTs. Create via `AdminClient`, record topic IDs/names in the registry, stop consumers/producers, and delete only topics created by the run.

### 8.2. Shared Topics Require Event-Level Ownership

If tests publish to a suite-shared topic, never delete the topic or reset all offsets. Attach `testRunId`, `testCaseId`, and `eventId` in headers/payloads; test consumers assert only their own events. Cleanup relies on natural retention or test-specific downstream state, depending on goals.

### 8.3. Dedicated Consumer Group IDs

Use a dedicated group ID per run/test to avoid committing offsets over another suite's group. Before deleting topic/group state, stop consumers and wait for polling/processing to finish. Consumer group/topic deletion can be eventual; poll metadata within a bounded deadline.

### 8.4. Never Purge a Shared Topic to Make a Test Clean

A shared topic may hold active events from other tests. Create a dedicated topic or filter events by correlation ID; never reset offsets, delete/recreate shared topics, or alter retention configs while other suites run.

### 8.5. Published Events Can Trigger Downstream Side Effects

Deleting a topic does not unsend an email, restore released inventory, or undo DB updates in a consumer. Cleanup must stop/await consumers and clean up state in downstream resources if run-owned. For non-reversible side effects, use fake test providers/tenants or compensation operations carrying owner identity.

## 9. RabbitMQ: Queues, Exchanges, and Bindings Must Have Owners

Per-run queues are easier to clean up:

```text
it.<run-id>.orders
it.<run-id>.retry
it.<run-id>.dead-letter
```

The registry tracks created queues, exchanges, and bindings. Stop consumers before deleting; delete only bindings/queues/exchanges created by the run. Never `purge` a shared queue to clear test messages. When using a shared exchange, attach correlation IDs to messages; shared exchanges usually do not belong to a single test method.

### 9.1. Unacked Deliveries

Consumer shutdown can requeue unacked messages. Wait for handlers to finish or handle redeliveries before deleting the queue. Deleting a queue while a test still holds open consumer channels creates broker timing races and flakiness.

## 10. Filesystem: Delete Only the Exact Created Temp Directory

### 10.1. Creating a Dedicated Directory

```java
Path tempRoot = Path.of(
    System.getProperty("java.io.tmpdir")
);
String safeRunSuffix = runId.replace("-", "");
Path runDir = Files.createTempDirectory(
    tempRoot,
    "it-" + safeRunSuffix + "-"
);
```

Store the exact `runDir` returned by the API. Never reconstruct the path later by concatenating names; if paths differ or sanitize differently, you risk deleting the wrong folder.

### 10.2. Deleting Only Verified Paths

```java
void deleteOwnedTree(Path ownedDir, Path allowedRoot)
        throws IOException {
    Path root = allowedRoot.toRealPath();
    Path target = ownedDir.toAbsolutePath().normalize();
    if (target.getParent() == null) {
        throw new SecurityException("Refusing to delete a filesystem root");
    }
    Path realParent = target.getParent().toRealPath();
    Path safeTarget = realParent.resolve(target.getFileName()).normalize();

    if (!safeTarget.startsWith(root) || safeTarget.equals(root)) {
        throw new SecurityException(
            "Refusing to delete path outside owned root"
        );
    }

    if (!Files.exists(safeTarget, LinkOption.NOFOLLOW_LINKS)) {
        return;
    }

    try (Stream<Path> paths = Files.walk(safeTarget)) {
        for (Path path : paths
                .sorted(Comparator.reverseOrder()).toList()) {
            Files.deleteIfExists(path);
        }
    }
}
```

This is a skeleton; verify symlink policies and filesystem permissions for your environment. `Files.walk` does not follow symlinks by default, yet path components can still shift between validation and deletion (TOCTOU) if another process controls the directory. Dedicated temp directories without shared writable parents mitigate this locally; sensitive environments require secure directory handles/permissions.

### 10.3. Never Delete Roots or Broad Globs

Never run `rm -rf target/*`, wipe `java.io.tmpdir`, or delete project parent directories during test cleanup. Delete only the exact directory created and registered by the test.

### 10.4. Close File Handles Before Cleanup

Close streams, watchers, memory maps, and child processes holding files before deleting. Windows can reject deletion of open files; cleanup should report which resource handle remains open rather than retrying infinitely.

## 11. Object Storage: Both Prefixes and Versions Need Ownership

A test may upload objects into a shared bucket. Use a prefix:

```text
integration-tests/<run-id>/<test-id>/<object-id>
```

The registry tracks bucket, object key, version ID (if versioning is enabled), upload ID (multipart), and owner metadata. Delete only object versions/delete markers matching the verified prefix and owner. In versioned buckets, creating a delete marker does not reclaim old bytes.

### 11.1. Abandoned Multipart Uploads

If a test fails mid-upload, no final object exists yet multipart parts still consume storage. Cleanup should abort multipart uploads by test-created upload ID with bounded retries. Bucket lifecycle rules can reap orphans later, yet do not replace deterministic test cleanup.

### 11.2. Prefixes Are Not Security Boundaries

Restrict credentials to the test bucket/prefix if the provider supports it. Never grant full-bucket delete credentials solely because cleanup code filters by prefix.

### 11.3. External Providers Have Eventual Deletion

A DELETE API returning accepted does not mean the object vanished instantly. Poll by exact object key/version with a timeout rather than fixed sleeps. If the deadline expires, report a cleanup failure and retain the manifest for the janitor; never wipe a larger bucket just to make tests pass.

## 12. Testcontainers and Docker Resources

### 12.1. Who Owns the Container?

If the Testcontainers JUnit extension or a static container lifecycle starts PostgreSQL for the suite, the suite/container owner stops it. Test methods own only their rows/schemas. Never call `container.stop()` inside `@AfterEach` on a shared container.

### 12.2. Use Official Lifecycles

Example:

```java
@Testcontainers
class OrderRepositoryIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
```

This is a skeleton; image tags should be pinned per project dependency policy. The JUnit/Testcontainers extension manages container lifetimes per static/instance scope. If using reusable containers, understand they outlive test runs; never treat a reusable container as a per-method resource.

### 12.3. Never Run Docker Prune

`docker system prune`, `docker volume prune`, or blanket network removal can destroy developer containers and other jobs on the same Docker host. Use Testcontainers cleanup, specific created container/network/volume IDs, or owner-scoped labels recorded in the registry.

### 12.4. Labels Support the Janitor

When creating Docker resources manually, attach labels such as:

```text
test.managed=true
test.run-id=<run-id>
test.worker-id=<worker-id>
test.created-at=<UTC timestamp>
```

Never delete based on labels alone: verify the run lease expired, the resource ID matches, and the owner label matches. Never use a generic `test=true` label as the sole condition on a shared Docker host.

## 13. Processes, Servers, and Ports Started by Tests

### 13.1. Keep the Process Handle

If a test spawns a child process, retain the `Process`/handle returned by that launch. Teardown sends a graceful destroy, waits a bounded timeout, and only then calls `destroyForcibly()` if the process stays alive and ownership is verified.

### 13.2. Never Kill by Executable Name

Commands like `taskkill /IM java.exe /F` or `pkill -f java` can kill IDEs, Gradle daemons, or other test services. Never treat port numbers or process names alone as proof of ownership. For harness-created processes, track PID + start identity/handle and run token; OS PIDs can be recycled after exit.

### 13.3. Port Allocation

Prefer binding servers to port 0 and reading the assigned port. The pattern "open a `ServerSocket` to find a free port, close it, then have the app bind it" has a race where another process claims the port in between. Keep server handles/port lifecycles explicit; never kill whatever process listens on a port just because ports collided.

### 13.4. Shutdown Hooks Are Not Primary Cleanup

Shutdown hooks help during normal JVM shutdown, yet fail when processes receive `kill -9`, machines lose power, or CI containers terminate abruptly. A janitor is still needed for stale resources.

## 14. Locks and Leases: Cleanup Must Never Delete a New Owner's Lock

Suppose test A claims Redis lock `job:42` with token A. The lease expires, and test B claims the same key with token B. If A's late teardown runs `DEL job:42`, it deletes B's lock.

### 14.1. Compare-and-Delete

In Redis, delete only if the stored value still equals the owner's token:

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

This is an illustrative Lua pattern. Use strong random tokens and atomic Redis execution; never split `GET` and `DEL` into two separate commands, which introduces a race in between.

### 14.2. Fencing Tokens

When leases can expire while an old worker pauses, owner tokens ensure safe lock release yet do not always stop a stale worker from writing data. Monotonically increasing fencing tokens let the storage layer reject writes carrying a lower token than already accepted. Tests should simulate A pausing, B claiming a higher token, and A resuming to verify stale writes are rejected if the design requires it.

### 14.3. Database Lock Cleanup

If a lock is a row with `owner_token`, release only conditionally:

```sql
DELETE FROM test_locks
WHERE lock_key = :lockKey
  AND owner_token = :myOwnerToken;
```

If zero rows match or the token changed, log `NOT_OWNER` and do not delete. Never delete by `lock_key` alone.

## 15. Background Workers and Scheduled Tasks Must Stop Before Deletion

A test publishes a message, starts a consumer, and enters teardown. Deleting DB rows before the consumer stops lets the consumer recreate rows or call external providers mid-cleanup.

### 15.1. Ordering

```mermaid
flowchart TD
    A["Stop accepting new work"] --> B["Cancel test-owned triggers"]
    B --> C["Stop producers and consumers"]
    C --> D["Wait for in-flight handlers"]
    D --> E["Release test-owned locks/faults"]
    E --> F["Delete DB/Redis/broker/files/resources"]
    F --> G["Verify absence of owned resources"]
    G --> H["Write cleanup report"]
```

### 15.2. Cancelling a `Future` Does Not Mean the Task Stopped

`Future.cancel(true)` only requests cancellation/interruption per executor semantics. Tasks ignoring interrupts or blocked on network I/O may keep running. Await termination within a deadline; if a task refuses to stop, report a cleanup failure and retain needed resources rather than deleting data under an active writer.

### 15.3. Schedulers and Async Listeners

Disable scheduled jobs outside the test scope, cancel test-created triggers/futures, stop listener containers, and drain in-flight records. With Spring TestContext, never assume the context closes right after a method; caching can keep it alive longer. Manage workers explicitly per run/test scope.

### 15.4. Verifying Quiescence

A barrier/latch or durable in-flight counter confirms no run-owned handlers remain active. Never rely on "wait 500 ms, probably done." For queues, inspect consumer states, active tasks, and message ownership; queue depth == 0 alone does not guarantee zero in-flight messages.

## 16. HTTP Stubs, Mock Servers, and Fault Proxies

WireMock, MockWebServer, and Toxiproxy are also resources requiring cleanup:

- Server instance created for one test: stop that exact instance in teardown.
- Class-shared server: reset only test-owned mappings/requests if supported; never `resetAll()` while other tests are running.
- Test-created proxies/toxics: record proxy/toxic IDs and reset only those IDs.
- Client connection pools: close only test-owned clients; never close shared application clients.
- Dynamic ports: release server sockets once all requests finish.

If two parallel tests share a WireMock server, `resetAll()` wipes the peer's stubs/recordings. Spin up a server per test or isolate mappings/URLs by namespace.

## 17. Resource Manifest: Persisting Ownership for Post-Crash Cleanup

An in-memory `ResourceScope` handles normal JUnit teardown well, yet fails if the JVM is killed mid-run. For expensive or out-of-process resources (cloud, object storage, brokers, DB schemas), persist a manifest:

```text
run_id          = 8b2d...
test_id         = OrderFlowIT.createsOrder
resource_type   = OBJECT_STORAGE_PREFIX
resource_id     = integration-tests/8b2d/OrderFlowIT/
owner_token     = 0d4f...
created_at      = 2026-12-12T10:00:00Z
lease_expires   = 2026-12-12T10:30:00Z
cleanup_status  = ACTIVE
last_error      = null
```

This is an illustrative record, not a mandatory schema. The registry can live in a DB table, CI artifact, or metadata tags depending on the resource and threat model.

### 17.1. Manifests Must Be Written at Provisioning Time

Immediately after creating the resource, record its ID/owner in the manifest before starting business work. If writing the manifest fails, clean up the newly created resource in the same setup path; if that cleanup fails, log it observably and fail setup.

### 17.2. Cleanup Status

Suggested state model:

| Status | Meaning |
| --- | --- |
| `ALLOCATING` | Provisioning resource |
| `ACTIVE` | Resource created and owned by the run |
| `QUIESCING` | Stopping writers/workers |
| `CLEANING` | Deletion in progress |
| `CLEANED` | Verified resource is gone |
| `CLEANUP_FAILED` | Cleanup failed; requires retry/reconciliation |
| `ORPHAN_CANDIDATE` | Possibly stale, yet lacks sufficient proof to delete |

Transition to `CLEANED` only after verification; an HTTP DELETE returning 202 or an enqueued deletion request is not proof the resource is gone.

### 17.3. Owner Tokens Prevent Cleanup Races

When claiming cleanup, perform compare-and-set from `ACTIVE` to `QUIESCING`/`CLEANING` with the owner token. While a run still heartbeats or holds a valid lease, the janitor must not claim it. When a resource is reused or ownership transfers, the new manifest gets a fresh token.

## 18. Janitor: Reaping Orphans After Process Kills

A janitor is a separate worker scanning test resources that persist past a grace window. It needs **proof of staleness and ownership**, not merely a name starting with `it-`.

### 18.1. Conditions Required for Cleanup

A resource is eligible only if:

1. A trusted test-harness manifest/tag exists.
2. Run ID and resource ID match exactly.
3. The lease has expired past the grace period.
4. The run has no active heartbeat/CI owner.
5. The janitor claims cleanup via an atomic state transition/owner token.
6. The resource still belongs to the test owner and was not transferred/reused.

If ownership cannot be verified, mark `ORPHAN_CANDIDATE` and route to review/retention policy instead of deleting blindly.

### 18.2. Leases and Heartbeats

Long runs can heartbeat periodically to renew leases. TTL must exceed normal heartbeat intervals plus a grace buffer for CI pauses/restarts. Too-short leases let the janitor delete an active test's resources; too-long leases leave orphans around longer. Derive TTLs from pipeline duration and recovery SLAs, not arbitrary guesses.

### 18.3. Janitors Must Run in Small Batches

Cap resources per pass, concurrency, deletion rate, and total cleanup budget. Support a dry-run mode listing resource IDs/owners/outcomes with audit logs. A single deletion failure must never widen deletion scope or bypass owner checks.

### 18.4. Never Use `mtime` Alone as Proof of Staleness

An old file/object/topic might still be used by a long-running test. Rely on manifests, leases, and active run registries. Timestamps only help select candidates, never authorize deletion.

## 19. Cleanup Must Be Idempotent and Independently Deadlined

Teardown can run again after crashes/retries. Design for:

- Resource already gone: outcome `ALREADY_ABSENT`, treated as successful cleanup.
- Deleted and verified absent: `CLEANED`.
- Transient timeout/network error: finite retries within the cleanup budget.
- Permission denied/owner mismatch: stop immediately without blind retries; report error.
- Eventual consistency: poll the exact resource within a bounded timeout.
- Partial cleanup: keep remaining entries in the manifest; never mark the whole run `CLEANED`.

### 19.1. Cleanup Retries Must Not Use Business Retry Policies

Cleanup has its own goals and deadlines. Never infinitely retry deleting a cloud object or topic when the provider denies it. A cleanup policy may retry 429/5xx/transient network errors a few times, respecting `Retry-After` and an overall cleanup deadline. Owner mismatch/403 must fail fast.

### 19.2. Delete APIs Returning Accepted

If an API returns 202, poll the exact resource ID until absent/deleted. Never poll the entire bucket/account. Poll with a deadline and bounded backoff; if incomplete, record `CLEANUP_FAILED` for the janitor.

### 19.3. Cleanup Failures Must Never Mask Test Failures

If a test assertion already failed and cleanup also fails, preserve the assertion failure as primary and attach cleanup errors as suppressed/secondary diagnostics. If the test PASSED yet cleanup failed, the run must report a **cleanup failure**—never stay silently green while leaking orphans. Use JUnit extensions/report hooks to attach cleanup reports.

## 20. Teardown Order: Stop Writers First, Delete State Second

A practical teardown splits into phases:

| Phase | Action | Completion evidence |
| --- | --- | --- |
| 1. Freeze | Reject new run-owned triggers/requests | Admission/triggers disabled |
| 2. Quiesce | Cancel schedulers, stop producers/listeners | No new work dispatched |
| 3. Drain | Await in-flight handlers/requests | Active count == 0 or terminal checkpoint |
| 4. Release | Release owned locks, proxies, temp servers | Owner token matched; resources stopped |
| 5. Delete | Delete DB rows, keys, topics, files, objects | Exact delete calls completed |
| 6. Verify | Query/list exact namespace | Zero owned resources remain |
| 7. Report | Mark manifest `CLEANED`, retain audit | All outcomes recorded |

Never delete database rows before stopping consumers that could rewrite them. Never delete topics while producers remain active. Never delete temp folders while processes still hold open file handles.

## 21. Parallel Execution: One Test Must Never Clean Up Another Test's Resources

### 21.1. Two Runs Sharing Infrastructure

```mermaid
flowchart TD
    DB[("Shared PostgreSQL container")]
    K[("Shared Kafka broker")]
    R[("Shared Redis")]
    A["Run A: namespace A"] --> DB
    B["Run B: namespace B"] --> DB
    A --> K
    B --> K
    A --> R
    B --> R
    A --> CA["Cleanup owner A only"]
    B --> CB["Cleanup owner B only"]
```

Two runs can share infrastructure while separating data and resource identities. Cleaning up A deletes only namespace A; B stays completely untouched.

### 21.2. Run Scope vs. Test Scope

A run contains multiple parallel test methods. If method A finishes early, it cleans up only method A's resources. It must never delete run-wide topics, schemas, or shared fixtures while method B is still running. Run-level cleanup waits for a completion barrier across all children.

### 21.3. Parallel Tests Must Never Share a Mutable Cleanup Registry

Never maintain a JVM-wide static `List<Resource>` that each test clears on exit. Test A could pop/close a resource Test B just registered. Registries must be per-test/run with clear ownership, or concurrent registries keyed by partition and governed by a lifecycle coordinator.

### 21.4. Is a Retried Test Execution a New Run or a New Attempt?

CI may rerun a failed test. Clarify whether retries allocate a fresh namespace or reuse the same logical run:

- Fresh namespaces avoid colliding with old orphans; the janitor cleans up the old run.
- Reusing a namespace is safe only if ownership/leases and prior cleanup states are verified.
- Never reuse a run ID merely because the test method name matches.

### 21.5. Shards and Workers

Embed worker/shard IDs in namespaces for debugging and collision avoidance. One worker must never clean up run-level resources while another worker in the same run stays active. Use a coordinator to aggregate worker completion before running run-level teardown.

## 22. Cleanup for Shared Stateful Systems

Not every resource can be provisioned per test. When sharing a system, narrow cleanup to exact logical records:

| System | Provision separately if possible | If sharing is mandatory |
| --- | --- | --- |
| PostgreSQL | Database/schema per run | `test_run_id`/primary IDs, scoped `DELETE` |
| Redis | Dedicated instance/database namespace | Unique key prefix + owner token |
| Kafka | Topic per run | Event correlation ID, unique group |
| RabbitMQ | Queue per run | Message ID/correlation; never purge shared queues |
| Object storage | Bucket/prefix per run | Exact key + version/upload ID |
| Filesystem | Temp root per run | Exact child path created |
| Docker | Network/container per run | Registered IDs/labels + owner manifest |
| HTTP stub | Server per test | Mapping/request namespace; never reset shared state |
| External API | Sandbox tenant per run | Operation IDs, provider ledger/compensation |

### 22.1. Read-Only Shared Fixtures

Reference data (currencies, countries, baseline product catalogs) can be shared. If tests only read it, skip cleanup. If a test must mutate it, create a dedicated copy/tenant/schema; never restore a global baseline while peer tests are reading.

### 22.2. Non-Deletable External Side Effects

Real sent emails, outbound webhooks, real payment charges, or delivered SMS cannot be rolled back. Integration tests should target sandbox providers, fake recipients/tenants, or stateful test adapters. When external effects are unavoidable, use explicit compensation/reversal APIs keyed by owner operation ID with clear auditing; never claim deleting a local DB record reversed an external side effect.

## 23. Cleanup Reports: Evidence per Resource

A report might record:

```text
runId             = it-8b2d...
testId            = OrderFlowIT.createsOrder
resourceType      = POSTGRES_ROWS
resourceId        = orders where test_run_id = it-8b2d...
ownerToken        = 0d4f...
cleanupStartedAt  = 2026-12-12T10:15:00Z
cleanupFinishedAt = 2026-12-12T10:15:00Z
outcome           = CLEANED
deletedCount      = 1
verifiedAbsent    = true
attempts          = 1
failureCode       = null
```

This is illustrative data. Never log raw credentials, access tokens, personal data, or secret owner tokens. Resource IDs may be abbreviated/hashed in logs while keeping manifests detailed enough for exact cleanup.

### 23.1. Distinguish Deleted Count from Verified Absence

`DELETE` returning 0 affected rows may mean the resource was already absent, the predicate missed, or ownership mismatched. Distinguish:

- Resource already absent before cleanup.
- Resource deleted successfully.
- Owner mismatch, skipped deletion.
- Resource missed due to stale index/eventual consistency.
- Verification query failed.

Never mark `CLEANED` merely because the delete command threw no exception.

### 23.2. Audit Trail

Retain cleanup reports in CI artifacts/manifests for an appropriate retention period. They reveal orphans, permission denials, and cleanup regressions without needing to log full data payloads.

## 24. Testing the Cleanup Mechanism Itself

Cleanup code needs tests too. Build a fake resource store with owners A and B and verify:

1. Cleanup A deletes only A's resources.
2. B's resources remain intact.
3. Calling cleanup A a second time is idempotent.
4. Owner token mismatch refuses to delete locks/resources.
5. Failing one resource does not block cleaning up independent resources, yet the overall report reads `FAILED`.
6. Active workers are spared by the janitor.
7. Already-absent resources report `ALREADY_ABSENT`/`CLEANED` per contract.
8. When the cleanup deadline expires, remaining resources stay in the manifest for later retry.

### 24.1. Negative Ownership Tests Matter More Than Happy-Path Deletes

A test asserting only "resource A is gone" does not prove cleanup is safe. Always assert "resource B remains," especially on shared databases, buckets, Redis, or brokers.

### 24.2. Use Disposable Namespaces for Destructive Path Tests

Test cleanup logic against dedicated containers/schemas/prefixes created by the test harness. Never run destructive cleanup tests against shared developer DBs or real brokers. Fixtures must include owner A resources, owner B resources, and a shared baseline to prove the predicate.

## 25. Diagnosing Cleanup Failures and Resource Leaks

### A. Later Test Fails with Duplicate Key from Earlier Run

Prior cleanup may have been skipped due to a process crash, or it deleted rows without deleting outbox/inbox/unique-key rows. Locate the old run ID, inspect manifests and registries, and clean up that owner once proven stale. Never wipe the entire table just to unblock tests.

### B. Parallel Tests Lose Each Other's Rows

Cleanup predicate omits run ID, run ID was reused, or teardown runs `TRUNCATE`. Assign unique namespaces and assert sibling data survives cleanup.

### C. Redis Keys Linger After Teardown

Producers kept writing after the scan, keys lacked prefixes, cluster scans missed primary nodes, or cleanup read only one cursor page. Stop writers, scan through full cursors, delete exact keys, and re-verify.

### D. Kafka Consumer Reads Events After Test Deleted Fixtures

Listeners remained in-flight or retry/DLT topics held messages. Stop listeners/producers, drain in-flight work, then clean up state. Never treat topic deletion as compensation for downstream effects.

### E. Windows Refuses to Delete Temp Directory

An open stream, watcher, child process, or file mapping remains. Close owning handles first, verify child processes exited, retry boundedly, and report the exact path/owner.

### F. Janitor Deletes an Active Run's Resources

Leases/heartbeats were too short, staleness relied solely on timestamps, or owner state lacked atomic updates. Extend grace windows, consult active run registries, and use compare-and-set to claim cleanup; write a test racing heartbeat vs. janitor.

### G. Worker B's Lock Deleted by Worker A's Cleanup

Cleanup released the lock by key without checking the owner token. Switch to atomic compare-and-delete and fencing tokens; add a stale-A / active-B test.

### H. Test PASSES Yet Cleanup Fails

Teardown exceptions were swallowed or logged as warnings. Surface cleanup failures into JUnit results, CI status, and manifests; never report a green suite when mandatory cleanup remains unverified.

### I. Cloud Resource Cleanup Times Out

Delete APIs can be eventual or throttled. Retry boundedly honoring `Retry-After`, poll exact resource IDs, and retain `CLEANUP_FAILED` in the manifest upon deadline expiry. Never run account- or project-wide deletion commands.

### J. Docker Host Fills Up with Orphan Containers

Test processes died before Testcontainers cleanup, or reusable containers were mistaken for orphans. Verify labels + run leases + container IDs so the janitor deletes only harness-created resources. Never run `docker system prune` on a shared host.

### K. Cleanup Races with Retried Test Execution

CI reruns the same test while the previous attempt stays active or inside its lease. Issue fresh run IDs, inspect owner manifests, and avoid reusing namespaces until the previous run is terminal/cleaned.

### L. Cleanup Report Claims Deleted Yet Resource Persists

API returned 202, verification queried the wrong namespace/region/version, or delete markers hid prior object versions. Verify exact identity and provider semantics; distinguish accepted requests from physical/logical absence.

## 26. Ownership and Teardown Test Matrix

| Code | Given | When | Then / evidence |
| --- | --- | --- | --- |
| `OWN01` | Two runs A/B with separate rows | Clean up A | B's rows stay intact |
| `OWN02` | Two test methods in one run | Clean up method A | Method B's resources stay |
| `OWN03` | Shared baseline + test rows | Clean up run | Baseline stays, test rows removed |
| `OWN04` | Resource lacks manifest owner | Cleanup request | Refuse deletion |
| `OWN05` | Owner token changed | Old owner cleans up | New resource is untouched |
| `OWN06` | Duplicate run ID attempt | Provision resource | Detect collision / fail safely |
| `OWN07` | Setup fails after creation | Teardown | Registered resources still cleaned |
| `OWN08` | Manifest write fails after creation | Setup | Roll back exact resource or report orphan |
| `REG01` | Multiple resources registered | Close scope | Closed in reverse order |
| `REG02` | One close throws exception | Close scope | Remaining resources still close |
| `REG03` | Scope closed twice | Second close | Idempotent |
| `REG04` | Register after scope closed | `own()` | Rejected |
| `REG05` | Assertion fails and cleanup fails | JUnit teardown | Primary failure preserved, cleanup attached |
| `DB01` | A/B rows in same table | Clean up run A | Scoped `DELETE` removes only A |
| `DB02` | FK parent/child | Clean up owner | FK order/cascade stays within scope |
| `DB03` | Uncommitted test transaction | Async worker reads | Visibility handled explicitly |
| `DB04` | Cleanup transaction runs | Verify from new connection | A's rows absent |
| `DB05` | Schema name from run ID | Drop schema | Identifier/owner validated first |
| `REDIS01` | Prefixes A/B | Clean up A | B's keys remain |
| `REDIS02` | Redis writer active | Cleanup | Quiesce before scan/delete |
| `REDIS03` | Lock token A, currently held by B | Clean up A | Does not `DEL` lock B |
| `KAFKA01` | Dedicated topics A/B | Delete topic A | Topic B remains |
| `KAFKA02` | Shared topic events A/B | Clean up A | Does not delete topic or B's records |
| `KAFKA03` | Consumer in-flight | Teardown | Drain/stop before delete |
| `KAFKA04` | Retry/DLT records | Cleanup | Owned events/state handled |
| `AMQP01` | Queues A/B | Clean up A | Queue B not purged |
| `AMQP02` | Unacked message | Stop consumer | Redelivery/terminal state handled |
| `FILE01` | Temp dirs A/B | Delete A | B remains |
| `FILE02` | Path outside allowed root | Cleanup | Traversal rejected |
| `FILE03` | Symlink inside owned tree | Cleanup | Never follows link outside |
| `FILE04` | Open file handle | Delete tree | Handle closed first, bounded failure |
| `OBJ01` | Prefixes A/B | Clean up A | B's objects remain |
| `OBJ02` | Bucket versioning enabled | Delete object | Owned versions handled |
| `OBJ03` | Interrupted multipart upload | Cleanup | Aborts exact upload ID |
| `OBJ04` | Delete returns 202 | Verify | Polls exact object to terminal state |
| `DOCKER01` | Container labels A/B | Clean up A | Container B remains |
| `DOCKER02` | Shared Testcontainer | Test method teardown | Container not stopped |
| `DOCKER03` | Reusable container | Run ends | Does not delete shared reusable resource |
| `PROC01` | Child processes A/B | Stop A | Process B remains |
| `PROC02` | Port-0 server | Teardown | Server handle closed; no kill by port |
| `LOCK01` | Lease A expires, B claims | Clean up A | Lock B survives |
| `LOCK02` | Stale worker A resumes | Fencing check | Stale token write rejected |
| `ASYNC01` | Worker has in-flight task | Teardown | Stop/drain before data deletion |
| `ASYNC02` | Future ignores interrupt | Cancel | Bounded await, reports non-quiescent |
| `PAR01` | Two runs on shared infra | Concurrent cleanup A/B | Namespaces isolated |
| `PAR02` | Multiple methods in run | One method finishes | No premature run-level cleanup |
| `PAR03` | Parallel tests | Shared mutable registry | No cross-closing |
| `PAR04` | CI rerun | Old run still active | Fresh namespace; janitor protects old |
| `JAN01` | Active heartbeat | Janitor scan | Do not delete |
| `JAN02` | Expired lease + grace + manifest | Janitor claim | Exact owned resources cleaned |
| `JAN03` | Lease refresh races janitor | Concurrent CAS | Only one owner transition wins |
| `JAN04` | No manifest | Janitor scan | Marked orphan candidate; no blind delete |
| `JAN05` | Partial cleanup | Janitor retry | Remaining resources cleaned, status reconciled |
| `CLEAN01` | Resource already absent | Clean up twice | Idempotent `ALREADY_ABSENT`/`CLEANED` |
| `CLEAN02` | Transient 503 on delete | Cleanup | Bounded retry, then verify |
| `CLEAN03` | 403/owner mismatch on delete | Cleanup | Fail fast, no broad retries |
| `CLEAN04` | Cleanup deadline exhausted | Cleanup | Manifest stays `CLEANUP_FAILED` |
| `CLEAN05` | One resource fails | Close scope | Other independent resources still attempted |
| `CLEAN06` | Delete accepted yet incomplete | Verify | Not marked `CLEANED` prematurely |

### 26.1. Suite Layering

- **Unit tests:** `ResourceScope` LIFO/idempotency, owner checks, path validation, manifest state machine.
- **JUnit integration:** per-method teardown, cleanup exception reporting, parallel scope isolation.
- **PostgreSQL Testcontainers:** scoped `DELETE`, schema ownership, transaction commit/rollback, lock tokens.
- **Redis/Kafka/RabbitMQ Testcontainers:** exact key/topic/queue cleanup, in-flight consumer behavior.
- **Filesystem/object storage tests:** path containment, versions, multipart aborts, eventual deletes.
- **Docker/worker tests:** container/process ownership, lease/janitor races, crash recovery.
- **CI smoke:** two parallel runs on shared infrastructure verifying A's cleanup never affects B.

## 27. Hands-On Labs

### Lab A — LIFO Closing in `ResourceScope`

**Goal:** ensure registered resources close in exact reverse order.

1. Implement `ResourceScope` accepting `AutoCloseable`.
2. Register A, then B, then C.
3. Close the scope and assert order C, B, A.
4. Make B's `close()` throw an exception; verify A still closes and the exception is preserved.
5. Call `close()` a second time and assert nothing closes again.
6. Attempt `own()` after close and assert rejection.

**Acceptance:** no resource leaks when a cleanup callback fails.

### Lab B — PostgreSQL Cleanup Deletes Only Run Rows

**Goal:** prove scoped cleanup.

- Use a PostgreSQL Testcontainer.
- Seed rows for run A, run B, and a shared baseline.
- Clean up A using `test_run_id`.
- Query from a fresh connection: A is absent, while B and baseline remain.
- Run cleanup A again and assert idempotency.
- Test a manifest owner mismatch and assert zero deletions.

**Acceptance:** negative ownership assertions are mandatory.

### Lab C — Redis Key Prefixes and Lock Tokens

**Goal:** clean keyspaces without deleting another owner's lock.

1. Seed keys with prefixes A/B in a Redis Testcontainer.
2. Claim a lock using token A.
3. Expire lease A, then have worker B claim token B.
4. Run cleanup A.
5. Assert A's keys are gone while B's keys and lock token B survive.
6. Verify scanning handles multiple cursor pages completely.

**Acceptance:** no `FLUSHDB`, atomic compare-and-delete.

### Lab D — Kafka Topic and Consumer Teardown

**Goal:** stop workers before deleting topics.

- Create topics A/B and separate consumer groups.
- Send events for both runs.
- Have consumer A process a slow/in-flight event.
- Trigger teardown A: stop producer/listener, wait for handler completion.
- Delete topic/group A; verify topic B and event B remain.
- Add a shared-topic test filtering only A's events by correlation ID.

**Acceptance:** never purge shared topics.

### Lab E — Temp Directories and Path Safety

**Goal:** delete only the test-created directory.

1. Create temp directories A/B under an allowed root.
2. Write files/subdirectories into both.
3. Clean up A using its exact registered path.
4. Assert B remains intact.
5. Pass a path escaping the root and a path equal to the root; assert rejection.
6. Add a symlink test confirming it never follows outside.
7. Hold an open file handle and verify cleanup behavior on Windows/CI.

**Acceptance:** no globs or parent-directory deletion.

### Lab F — Janitor and Crash Recovery

**Goal:** reap orphans while protecting active runs.

- Create manifests: A (active heartbeat), B (expired lease), C (no manifest).
- Run janitor scan with grace period.
- A stays untouched; B is claimed and cleaned accurately; C becomes `ORPHAN_CANDIDATE` only.
- Race B's heartbeat against janitor claim; assert compare-and-set lets only one side win.
- Simulate B cleanup failing on one resource; manifest stays `CLEANUP_FAILED` and the next janitor pass cleans only the remainder.

**Acceptance:** janitor never deletes based on prefix or `mtime` alone.

### Lab G — Two Test Runs Executing in Parallel on Shared Infrastructure

**Goal:** confirm cleanup never breaks peer tests.

1. Stand up a shared PostgreSQL/Redis/Kafka stack.
2. Start runs A and B with separate namespaces.
3. Both create rows, keys, and events simultaneously.
4. Finish A first and run cleanup A.
5. While B keeps reading/writing, assert B succeeds without errors and keeps its resources.
6. Finish B and clean up B.
7. Confirm both manifests read `CLEANED` and shared infrastructure stays healthy.

**Acceptance:** this test must run under real parallel execution, not sequential calls on one thread.

### Self-Check Questions

1. Why does using a container not mean a test owns that container?
2. How does a run ID differ in scope from a test method ID?
3. When is run-level cleanup permitted to execute?
4. Why is `TRUNCATE CASCADE` unsafe on a shared database?
5. Does JUnit's `@Transactional` roll back an async listener's transaction?
6. Why must resources be registered immediately after creation?
7. Why do registries typically close in LIFO order?
8. If one resource's `close()` throws an exception, how must remaining resources be handled?
9. Why is `FLUSHDB` not a valid cleanup strategy for shared Redis?
10. How does a dedicated Kafka topic differ from a shared topic with correlation IDs?
11. Why does deleting a topic not reverse side effects in a consumer?
12. Why must lock cleanup compare owner tokens?
13. Which stale-worker problem do fencing tokens solve?
14. Does `Future.cancel(true)` guarantee a task stopped?
15. Why quiesce workers before deleting rows?
16. Is an object storage prefix a security boundary?
17. What must be cleaned up in a versioned bucket beyond delete markers?
18. Why is `docker system prune` dangerous on a shared host?
19. What evidence does a janitor need before deleting a resource?
20. Why is an old `mtime` insufficient to classify a resource as orphaned?
21. Can a cleanup returning HTTP 202 be marked `CLEANED` immediately?
22. How should cleanup failures affect test results?
23. When can a test run share read-only fixtures?
24. How do you prove cleanup A did not wipe B's resources?

## 28. Pre-Merge Checklist for Teardown Logic

### 28.1. Ownership and Identity

- [ ] Every test-created resource carries a run ID/test ID/resource ID.
- [ ] Resource registry/manifest records ownership right after provisioning.
- [ ] Run IDs stay unique across CI retries, shards, and parallel workers.
- [ ] Shared resources are clearly distinguished from test-owned resources.
- [ ] Owner tokens/fencing are checked on transferable locks/leases.
- [ ] Ownership is never inferred solely from names/prefixes/timestamps.

### 28.2. Deletion Scope

- [ ] Database cleanup filters by exact run/test IDs; never `TRUNCATE` shared tables.
- [ ] Redis cleanup deletes only exact prefixes/keys; never `FLUSHDB`/`FLUSHALL`.
- [ ] Kafka/RabbitMQ cleanup deletes only run-created topics/queues/groups.
- [ ] Shared topics/queues are never purged/reset for a single test method.
- [ ] Filesystem cleanup deletes only exact temp paths under an allowed root.
- [ ] Object storage cleanup handles exact keys/versions/multipart upload IDs.
- [ ] Docker cleanup stops/removes only registered container/network/volume IDs.
- [ ] Process cleanup uses process handles/owner identities, never killing by name or port.
- [ ] Lock release compares owner tokens rather than blindly issuing `DEL`.

### 28.3. Teardown Ordering and Concurrency

- [ ] Stop accepting new work before cleanup.
- [ ] Cancel run-owned triggers/producers/listeners.
- [ ] Wait for in-flight handlers and open file/network handles.
- [ ] Release locks/fault proxies matching the owner.
- [ ] Delete durable data only after quiescence.
- [ ] Run-level cleanup waits for all test methods/workers to finish.
- [ ] Resource registries are not static/shared mutable across parallel tests.
- [ ] Cleanup A includes negative assertions confirming B's resources remain.

### 28.4. Failure Recovery and Observability

- [ ] Cleanup is idempotent when invoked repeatedly.
- [ ] Cleanup retries classify errors, cap attempts, enforce deadlines, and never retry owner mismatches.
- [ ] Eventual delete APIs poll exact resources to terminal state.
- [ ] Cleanup errors attach to test results rather than being swallowed.
- [ ] Manifests retain partial failures for janitor reconciliation.
- [ ] Janitor requires manifests/tags, expired leases, grace periods, and atomic owner claims.
- [ ] Active heartbeats protect running jobs.
- [ ] Dry-run/audit logs and batch limits exist for the janitor.
- [ ] Reports distinguish `CLEANED`, `ALREADY_ABSENT`, `NOT_OWNER`, and `CLEANUP_FAILED`.
- [ ] Logs contain zero secrets or PII.

### 28.5. Real Verification

- [ ] Unit tests exist for registry LIFO/idempotency/error aggregation.
- [ ] Integration tests verify two runs A/B on shared infrastructure.
- [ ] Tests cover setup failures occurring after resource creation.
- [ ] Tests cover process crash/orphan cleanup if external resources rely on a janitor.
- [ ] Tests cover lease/janitor races and stale owners.
- [ ] Tests cover in-flight workers during teardown.
- [ ] Tests verify exact resource absence post-delete.
- [ ] No long sleeps or global cleanups are used to force green CI builds.

## 29. Summary

**Cleaning up only resources belonging to the current run** starts with defining ownership before provisioning anything. Every run/test needs a unique namespace; every resource needs an exact ID and owner token/manifest. A resource registry records resources at provisioning time, closes them along a controlled lifecycle, and prevents leaks when setup or tests fail.

During teardown, **stop producers/workers, wait for in-flight work, release locks/faults, delete exact owned resources, and verify absence**. PostgreSQL uses scoped rows/schemas, Redis uses prefixes and compare-and-delete, Kafka/RabbitMQ use dedicated topics/queues/groups or event-level correlation, filesystems use exact temp paths, object storage uses keys/versions/upload IDs, Docker uses Testcontainers/owned IDs, and process cleanup uses child process handles. Never run global destructive commands against shared infrastructure.

For process crashes, in-memory cleanup is insufficient. Manifests, leases/heartbeats, grace periods, and a janitor with atomic ownership checks reclaim orphans while shielding active runs. Cleanup must be idempotent, bounded, and reported; if mandatory cleanup fails, CI must surface that failure instead of silently passing.

In **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, combine **JUnit 5, Spring TestContext, Testcontainers, PostgreSQL, Redis, Kafka/RabbitMQ, filesystems, and external test providers** to verify cleanup at the right boundaries. A sound teardown answers: **who created the resource, what is its exact ID, who still uses it, have all writers stopped, did cleanup delete only the current run's resources, are other runs' resources intact, and if the process dies, how will the janitor reclaim it?**
