# Resource Locks and Running Unsafe-to-Share Portions Sequentially

Parallel test execution cuts feedback time, yet multiple tests often access stateful shared resources. For example, two tests might both modify a system property, change the default timezone, write to a fixed directory, share a test account, or delete records in the same table. If these operations interleave, tests can read state created by another test, overwrite data, or mistakenly clean up resources. The result is usually a flaky test: it passes alone but fails when run with the full suite or in CI.

Resource locks let you declare which resource needs protection and which tests may access it concurrently. In JUnit Jupiter, the `@ResourceLock` annotation coordinates tests declaring the same resource name; `READ` allows multiple read-only tests to run concurrently, while `READ_WRITE` requires exclusive access. When part of a suite cannot be safely shared, that part can be serialized or an entire test class can be isolated with `@Isolated`.

Locks only help when every contending test follows the same mechanism. JUnit resource locks do not automatically lock databases, filesystems, or external services against other processes. Therefore, before adding a lock, identify the resource scope and pick the right isolation strategy: provision separate resources per test whenever possible, and serialize only when a resource truly cannot be shared safely.

## Learning Outcomes

After this lesson, learners can:

- Identify shared resources capable of causing race conditions between tests.
- Distinguish data isolation, resource locks, and sequential execution.
- Use `@ResourceLock` with `READ` and `READ_WRITE` modes.
- Choose method or class lock scope and protect both setup and cleanup.
- Understand the role and limits of `@Isolated` and `@Execution(SAME_THREAD)`.
- Configure parallel execution in JUnit Jupiter and Gradle.
- Recognize process, JVM, CI worker, and external resource boundaries.
- Select file locks, database locks, or CI coordination when cross-process synchronization is needed.
- Avoid deadlocks, overly broad locks, and unprotected cleanup.
- Design tests that reproduce contention and verify serialization takes effect.

## 1. Shared Resources and Contention Risks

A shared resource is state that multiple tests can read or mutate over the same period. It may live inside the JVM, on the filesystem, in a database, in a browser, or in an external service.

| Resource | How tests can collide | Approach to consider |
| --- | --- | --- |
| System properties | Test A changes a property; Test B reads an intermediate value | Shared resource lock for the property |
| Default locale/timezone | A test changes JVM-wide settings while another formats dates | Lock or pass locale/timezone explicitly |
| `System.out`/`System.err` | A test swaps streams while another writes or captures | Lock for the shared stream |
| Static cache/singleton | A test clears the cache while another is using it | Separate instances or lock |
| Fixed directory | Tests overwrite or delete each other's files | Separate temp directories; lock if forced to share |
| Shared DB schema/table | One test's cleanup deletes data created by another | Separate schema/tenant/ID or DB lock |
| Shared account | Two tests change password, state, or session | Separate accounts or lock per account |
| Fixed network port | Two test servers bind the same port | Dynamic port allocation or port lock |
| Browser profile | Tests overwrite cookies, local storage, or sessions | Separate browser context/profile |
| External sandbox service | Tests alter global sandbox state | Separate namespaces or coordinated access |

Not all data read by multiple tests requires a lock. If data remains immutable for the entire run, multiple tests can read it safely. Trouble begins when at least one write, reset, cleanup, or configuration change can interleave with other operations.

### 1.1. Race Conditions Between Tests

Suppose two tests share the system property `app.mode`:

1. Test A saves the old value and sets `app.mode=debug`.
2. Test B sets `app.mode=production`.
3. Test A reads the property expecting `debug`, but receives `production`.
4. Test A restores the old value while Test B is still running.

Each test may pass individually. When run in parallel, interleaved scheduling produces nondeterministic results.

### 1.2. Independent Tests Can Still Share Resources

Two tests can verify completely different features yet still share:

- One JVM and its static variables.
- One database/schema or account.
- One hardcoded temporary directory.
- One port or sandbox service.
- One cache, queue, or browser profile.

Examine indirect resources used by helpers, fixtures, and teardowns as well. A test might not directly modify a property, while a test setup helper modifies it underneath.

## 2. Choose Isolation Before Locks

Locks reduce parallelism and can hide test designs coupled to global state. If dedicated resources can be provisioned, that approach is usually simpler and scales better.

| Strategy | Implementation | When appropriate |
| --- | --- | --- |
| Per-test isolation | Each test gets its own schema, account, directory, or browser context | Resources can be created and deleted per test |
| Per-worker isolation | Each JVM/CI worker gets its own namespace | Resources are expensive but partitionable |
| Read-only sharing | Multiple tests only read an immutable snapshot | No mutations occur during test execution |
| Resource lock | Contending tests declare the same lock name | Shared resource cannot be partitioned |
| Sequential execution | Disable concurrency for a specific scope | Test group cannot run safely in parallel |
| Distributed coordination | Shared lock or semaphore across processes/hosts | Multiple JVMs or CI jobs share an external resource |

For example, instead of every test writing to `build/test-data/current`, create a separate directory per test with `@TempDir`. Instead of sharing one fixed admin account, create dedicated accounts per test or worker. Once data is isolated, tests can run concurrently without global locks.

### 2.1. When Is Serialization Truly Necessary?

Serialization is appropriate when:

- A resource has only a single instance and does not support namespaces.
- A test must mutate JVM-wide global state.
- A sandbox or test device permits only one active session.
- Baseline data cannot be duplicated and writes/cleanups can interfere.
- A test suite verifies migrations or full-environment resets.

If only a short block needs exclusivity, keep the lock scope as narrow as possible. If the entire test lifecycle uses the shared resource, locking at the test method or class level may be easier to manage.

## 3. Resource Locks in JUnit Jupiter

JUnit Jupiter provides `@ResourceLock` to declare that a test uses a named resource. Tests declaring the same resource name are coordinated according to access mode. Resource names are logical keys defined by the team; JUnit does not automatically detect that two tests modify the same file or property.

Example:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class SystemPropertyTest {

    @Test
    @ResourceLock(
        value = "system-property:app.mode",
        mode = ResourceAccessMode.READ_WRITE
    )
    void changesApplicationMode() {
        // Read, change and restore the shared property.
    }
}
~~~

If another test also modifies `app.mode`, it must declare the same resource name. If a test reads the value while another might mutate it, it must also declare the same resource using `READ` mode.

### 3.1. Resource Names Must Be Consistent

Resource names form a contract between tests. JUnit treats these two names as completely different resources:

~~~text
system-property:app.mode
system-properties:app.mode
~~~

Even a minor naming discrepancy breaks coordination. Centralize names in a constants class:

~~~java
public final class TestResources {
    private TestResources() {}

    public static final String APP_MODE =
        "system-property:app.mode";

    public static final String DEFAULT_TIME_ZONE =
        "jvm:default-time-zone";

    public static final String SHARED_SANDBOX =
        "sandbox:shared-environment";
}
~~~

Tests then reference the same constant:

~~~java
@ResourceLock(
    value = TestResources.APP_MODE,
    mode = ResourceAccessMode.READ_WRITE
)
~~~

Avoid overly generic names like `global` for everything unless you truly need to lock everything together. Names should describe the concrete resource and follow a consistent convention across modules.

### 3.2. `READ` and `READ_WRITE`

JUnit Jupiter supports two access modes:

- `READ`: the test only reads the resource. Multiple `READ` tests on the same resource can run concurrently.
- `READ_WRITE`: the test may modify the resource and needs exclusive access against other tests declaring the same resource.

A writer blocks both readers and other writers on the same resource. Two readers can run simultaneously.

| Test A | Test B | Can run concurrently? |
| --- | --- | --- |
| `READ` | `READ` | Yes |
| `READ` | `READ_WRITE` | No |
| `READ_WRITE` | `READ` | No |
| `READ_WRITE` | `READ_WRITE` | No |

If `mode` is omitted, the default is `READ_WRITE`. Declare `READ` explicitly for read-only tests to preserve concurrency while still protecting the resource.

### 3.3. Reader and Writer Example

~~~java
class SharedConfigurationTest {

    private static final String CONFIG_RESOURCE =
        "shared-config:application-settings";

    @Test
    @ResourceLock(
        value = CONFIG_RESOURCE,
        mode = ResourceAccessMode.READ
    )
    void readsConfiguration() {
        String mode = System.getProperty("app.mode");
        assertNotNull(mode);
    }

    @Test
    @ResourceLock(
        value = CONFIG_RESOURCE,
        mode = ResourceAccessMode.READ_WRITE
    )
    void changesConfiguration() {
        String previous = System.getProperty("app.mode");
        try {
            System.setProperty("app.mode", "test");
            assertEquals("test", System.getProperty("app.mode"));
        } finally {
            if (previous == null) {
                System.clearProperty("app.mode");
            } else {
                System.setProperty("app.mode", previous);
            }
        }
    }
}
~~~

This example illustrates the lock relationship. In real projects, writer tests must save and restore the prior value rather than unconditionally clearing the property, as the property may already have existed before the test. Reader tests must also ensure the resource remains truly immutable throughout the read window.

### 3.4. Method and Class Scope

`@ResourceLock` can be placed on a test method or a test class:

- Place on a method when only one test method uses the shared resource.
- Place on a class when the entire test class uses the resource or class-level lifecycle callbacks also require protection.

The lock applies across the corresponding test node lifecycle. For a method, scope covers before/after callbacks such as `@BeforeEach` and `@AfterEach`. For a class, scope ties to the class lifecycle, including `@BeforeAll` and `@AfterAll`. This matters because setup and cleanup can also contend with other tests.

Class-level example:

~~~java
@ResourceLock(
    value = "sandbox:shared-environment",
    mode = ResourceAccessMode.READ_WRITE
)
class SharedSandboxIntegrationTest {

    @BeforeAll
    static void prepareSandbox() {
        // Prepare the one shared sandbox.
    }

    @Test
    void createsResource() {
        // Exercise the sandbox.
    }

    @AfterAll
    static void cleanSandbox() {
        // Restore the shared sandbox.
    }
}
~~~

If only one test method needs the lock, avoid locking the whole class so unrelated methods do not lose parallel execution.

## 4. Protecting Shared JVM Resources

Certain state is JVM-wide rather than tied to a test instance. It is especially prone to errors when JUnit runs in parallel.

Examples:

- `System.getProperties()` and `System.setProperty()`.
- `Locale.setDefault()`.
- `TimeZone.setDefault()`.
- `System.setOut()` or `System.setErr()`.
- Static caches, singletons, or registries.
- Default uncaught exception handlers.

### 4.1. Save and Restore State in `finally`

Locks prevent cooperating tests from running concurrently, but do not restore resources automatically. Tests must restore state even if an assertion or action throws an exception:

~~~java
@Test
@ResourceLock(
    value = "jvm:default-locale",
    mode = ResourceAccessMode.READ_WRITE
)
void temporarilyChangesLocale() {
    Locale previous = Locale.getDefault();
    try {
        Locale.setDefault(Locale.forLanguageTag("vi-VN"));

        assertEquals(
            "vi-VN",
            Locale.getDefault().toLanguageTag()
        );
    } finally {
        Locale.setDefault(previous);
    }
}
~~~

Do not save a value and restore it only on the happy path at the end of the test. If an assertion fails before cleanup, JVM-wide state leaks to other tests.

### 4.2. Use Consistent Resource Names for the Same State

If one test changes the default locale and another relies on the locale for date formatting, both must declare the same resource name. Choosing different lock names per class fails to protect the shared resource.

If your project's JUnit version provides standard resource constants in `org.junit.jupiter.api.parallel.Resources`, use them for the corresponding system resources. For application-specific resources, use project-defined constants. Verify your actual JUnit version before referencing constants that may not exist in the current dependency.

### 4.3. Never Lock Only One Side

If a writer test declares `@ResourceLock` while a reader test omits it, JUnit has no idea the reader accesses the same resource. The reader can still run concurrently with the writer.

Every test within the coordination scope that can read or write the resource must participate in the same lock contract. Resources also accessed by non-test code or external processes require synchronization at the resource level.

## 5. Sequential Execution with `@Execution` and `@Isolated`

JUnit Jupiter provides several mechanisms to control concurrency across the test tree, addressing different needs.

### 5.1. `@Execution(SAME_THREAD)`

`@Execution(ExecutionMode.SAME_THREAD)` instructs the test node and its child nodes to execute on the same thread as the parent node. This is useful when methods in a class must run sequentially on one thread, though it does not replace resource locks across other test classes accessing the same resource.

~~~java
@Execution(ExecutionMode.SAME_THREAD)
class OrderedLifecycleTest {

    @Test
    void firstScenario() {
        // Runs in this class's same-thread execution mode.
    }

    @Test
    void secondScenario() {
        // Also uses the same-thread execution mode.
    }
}
~~~

Do not rely on method declaration order in source files to dictate which method runs first. `SAME_THREAD` controls execution threading; it does not establish a business ordering contract among test methods.

### 5.2. `@Isolated`

`@Isolated` marks a test class to run in isolation from other tests within the same JUnit Jupiter execution scope. Other tests must wait so the isolated class runs with no other tests executing concurrently in that engine.

~~~java
import org.junit.jupiter.api.parallel.Isolated;

@Isolated
class GlobalEnvironmentResetTest {

    @Test
    void resetsTheSharedEnvironment() {
        // Exercises a global reset that cannot be partitioned.
    }
}
~~~

Use `@Isolated` only when the entire class genuinely requires broad exclusivity. If only one specific resource is contended, `@ResourceLock` generally preserves higher concurrency.

`@Isolated` is neither an OS lock nor a distributed lock. It does not stop another Gradle build, another JVM, another CI job, or an external user from modifying the same database or sandbox.

### 5.3. Mechanism Comparison

| Mechanism | Coordination scope | When appropriate |
| --- | --- | --- |
| `@ResourceLock` | Tests declaring the same resource within JUnit execution | One or a few specific resources need protection |
| `@Execution(SAME_THREAD)` | Node and child test tree per execution configuration | Sequential execution needed within a class/container |
| `@Isolated` | Test class does not run concurrently with others in the engine | Test requires exclusive global test environment |
| Disable parallel execution | Entire corresponding JUnit configuration scope | Small suite or environment not yet safe for parallelism |
| External/distributed lock | Processes or hosts participating in the same protocol | Multiple JVMs/CI jobs share an external resource |

## 6. Configuring Parallel Execution in JUnit

JUnit Jupiter does not automatically enable parallel execution in all configurations. Once enabled by the project, tests can run concurrently according to class and method execution modes.

Example `junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
~~~

This example enables parallel execution with fixed parallelism of 4. Appropriate values depend on CPU, memory, database connection pools, downstream services, and test isolation level. Do not select worker count based on CPU cores alone.

### 6.1. `SAME_THREAD` and `CONCURRENT`

`ExecutionMode.CONCURRENT` permits a node to execute concurrently with other nodes subject to the scheduler and lock constraints. `ExecutionMode.SAME_THREAD` keeps the node on its parent node's thread.

You can set the default configuration to concurrent and mark only classes or methods that require sequential execution. This often maximizes parallelism for safe tests while constraining shared-state tests.

### 6.2. Do Not Treat Test Ordering as Synchronization

A suite can configure method or class ordering, yet ordering does not replace locks. When parallel execution is enabled, independent nodes can still run simultaneously. Tests that depend on state created by prior tests are fragile; use explicit fixtures, locks, or separated data instead.

### 6.3. Scaling Parallelism Incrementally

When migrating a suite from sequential to parallel:

1. Identify shared resources.
2. Isolate data and directories per test/worker.
3. Add locks for resources that cannot be partitioned.
4. Enable concurrency in a narrow scope.
5. Run repeatedly to uncover race conditions.
6. Increase worker counts while measuring duration, failures, and resource load.
7. Watch for tests blocking excessively on locks.

If the suite slows down after enabling parallelism, a shared resource may have become a bottleneck or the database pool may lack connections. Adding more workers can worsen the slowdown.

## 7. Gradle Forks and Process Boundaries

Gradle can run tests across one or multiple JVMs. Example:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 2
}
~~~

`maxParallelForks` allows multiple test worker processes to execute in parallel. JUnit resource locks coordinate within each engine's execution scope inside a process; they do not share a common lock across independent JVM forks.

This means:

- Two tests in the same JUnit execution can coordinate via `@ResourceLock`.
- Two separate Gradle forks do not know each other's resource names.
- Two independent Gradle builds are not coordinated by JUnit resource locks.
- Two CI jobs on two agents are not coordinated by in-JVM locks.

If a shared resource is only safe when used by one process at a time, you can cap `maxParallelForks = 1` for that `Test` task. However, this only serializes forks of that task; it does not stop another build or job from accessing the resource.

Separate `Test` tasks within the same Gradle build can also be scheduled concurrently if the task graph permits. Limiting forks on one task does not automatically serialize another test task; declare appropriate task dependencies or use resource-level coordination.

### 7.1. Separating Parallel-Safe Tasks and Exclusive Tasks

Tests can be split into separate tasks:

- Unit tests using isolated fixtures running across multiple forks.
- Integration tests sharing a sandbox running in a single fork.
- Migration or reset tests requiring exclusive environment access coordinated separately.

Conceptual example:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 4
}

tasks.register<Test>("sharedEnvironmentTest") {
    useJUnitPlatform()
    maxParallelForks = 1
    // Configure the dedicated test source set and classpath.
}
~~~

This is only a configuration sketch. Separate tasks require source sets, classpaths, and test selections matching the project. If CI runs multiple jobs invoking this task concurrently, coordination or namespaces at the CI/resource level are still needed.

### 7.2. `forkEvery` and Fresh Processes

`forkEvery` instructs Gradle to spawn a fresh JVM after a set number of test classes. Restarting processes clears some JVM state, but does not clean databases, files, queues, or external services. Nor does it coordinate locks between old and new processes.

Never use `forkEvery` as a fix for race conditions. Identify resources and synchronization boundaries first.

## 8. Synchronizing Resources Outside the JVM

When multiple processes or hosts access the same resource, coordination must be visible to all participants.

### 8.1. File Locks

Java NIO can use `FileChannel.lock()` to acquire a lock on a file:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    runExclusiveFileOperation();
}
~~~

File lock semantics vary by OS and filesystem. Verify behavior on network filesystems, how crashed processes release locks, and how multiple JVMs open the same path. A file lock only coordinates processes viewing the exact same lock file on a filesystem with compatible semantics.

Within a single JVM, two threads attempting to acquire overlapping file locks can throw `OverlappingFileLockException` instead of waiting like a standard mutex. If you must coordinate both threads inside a JVM and external processes, combine an in-JVM lock with an out-of-process file lock and enforce a consistent acquire/release order.

Do not place lock files inside per-worker private temp directories when coordinating across CI workers; each worker would lock a different file.

### 8.2. Database Advisory Locks or Row Locks

If the protected resource resides in a database, use row locks or advisory locks provided by the database engine. For example, a row representing a shared resource can be locked inside a transaction so only one worker runs migrations or resets.

Determine:

- Is the lock scoped to a transaction or a session?
- Does the lock release automatically when the connection closes?
- How are timeouts and deadlocks handled?
- Do all workers connect to the same database and use the same lock key?
- Does the lock span the full operation requiring protection?

Advisory locks and locking syntax differ across PostgreSQL, MySQL, SQL Server, and other engines. Never treat one engine's syntax as portable SQL.

### 8.3. Distributed Locks

Redis, ZooKeeper, etcd, or coordination services can provide distributed locks. However, expiring leases carry a risk: an old worker can continue running after its lease expires while a new worker acquires the lock.

For critical operations, consider fencing tokens or monotonically increasing versions so the target resource rejects operations from stale holders. Do not rely solely on TTLs and assume old holders have stopped.

Distributed locks require:

- Resource and owner identifiers.
- Appropriate lease/timeout durations.
- Renewal and release mechanisms.
- Handling for process crashes or network partitions.
- Fencing or version checks if stale holders can write data.
- Metrics and logs to detect long-held locks.

Avoid introducing distributed locks for tests that could simply use separate directories or database schemas. Distributed mechanisms increase operational complexity.

### 8.4. CI Concurrency Groups

CI providers often provide concurrency groups to limit concurrent jobs targeting a group or resource. Use them to ensure only one pipeline resets a sandbox or deploys a test environment at a time.

Scope concurrency groups precisely to the resource, such as sandbox name or database schema. An overly broad group serializes unrelated pipelines; an overly narrow group lets two jobs contend on the same resource.

CI locks do not replace resource locks inside a test plan if test methods still run in parallel and mutate state within a single job.

## 9. Limiting Critical Sections

A critical section is the code block accessing a resource that requires exclusivity. Protected blocks should be short, clear, and include state restoration.

Example using `ReentrantLock` in a helper:

~~~java
private static final ReentrantLock SANDBOX_LOCK =
    new ReentrantLock();

void updateSharedSandbox() {
    SANDBOX_LOCK.lock();
    try {
        readSharedState();
        applyChange();
        verifyChange();
    } finally {
        SANDBOX_LOCK.unlock();
    }
}
~~~

This lock coordinates only code using the exact same lock instance within the same process/classloader. It does not protect other processes or tests using a different lock object. If a JUnit resource lock already covers the entire method lifecycle, adding a duplicate Java lock for the same purpose is unnecessary.

### 9.1. Do Not Hold Locks Longer Than Necessary

While holding a lock, avoid:

- Unbounded waits on networks or external services.
- Sleeps or manual waits.
- Running work unrelated to the locked resource.
- Waiting on another thread that needs the same lock.
- Performing long cleanups when private resources could be cleaned separately.

Holding locks too long reduces concurrency and can stall the entire suite. If external operations take a long time, consider dedicated state or a different coordination flow.

### 9.2. Multi-Lock Acquisition Ordering

If one test acquires lock A then B while another acquires B then A, a deadlock can occur:

1. Test 1 holds A and waits for B.
2. Test 2 holds B and waits for A.
3. Neither can proceed.

To prevent this, establish a consistent lock order—such as sorting by resource name ascending. When using `@ResourceLock` with multiple resources, design lock names and scopes consistently by project convention; avoid creating unnecessary interdependent lock chains.

### 9.3. Cleanup Belongs Inside the Same Protection Scope

Setup, test actions, and cleanup operating on the same resource must be protected within the same scope. If a lock wraps only the action while cleanup runs outside the lock, cleanup can still delete another test's data.

In JUnit, method-level `@ResourceLock` includes the corresponding before/after method callbacks. With manual locks, place cleanup inside `finally` before releasing the lock.

## 10. Example: Serializing System Property Mutations

Two tests mutate a JVM-wide property. Both use the same resource name and save the original value:

~~~java
class AppModeTest {

    private static final String RESOURCE =
        "system-property:app.mode";

    @Test
    @ResourceLock(
        value = RESOURCE,
        mode = ResourceAccessMode.READ_WRITE
    )
    void enablesDebugMode() {
        String previous = System.getProperty("app.mode");
        try {
            System.setProperty("app.mode", "debug");

            assertEquals(
                "debug",
                System.getProperty("app.mode")
            );
        } finally {
            restoreProperty("app.mode", previous);
        }
    }

    @Test
    @ResourceLock(
        value = RESOURCE,
        mode = ResourceAccessMode.READ_WRITE
    )
    void enablesProductionMode() {
        String previous = System.getProperty("app.mode");
        try {
            System.setProperty("app.mode", "production");

            assertEquals(
                "production",
                System.getProperty("app.mode")
            );
        } finally {
            restoreProperty("app.mode", previous);
        }
    }

    private static void restoreProperty(
        String key,
        String previous
    ) {
        if (previous == null) {
            System.clearProperty(key);
        } else {
            System.setProperty(key, previous);
        }
    }
}
~~~

Both tests run sequentially because they declare the same resource lock in `READ_WRITE` mode. The prior value is restored even if an assertion fails. In production codebases, the restore helper should be reused via a shared convention so individual tests do not forget to restore state.

## 11. Example: Multiple Readers and One Writer

A shared configuration can be read by multiple tests, while only one test mutates it:

~~~java
class SharedCatalogTest {

    private static final String CATALOG =
        "catalog:integration-snapshot";

    @Test
    @ResourceLock(
        value = CATALOG,
        mode = ResourceAccessMode.READ
    )
    void readsCatalogVersion() {
        assertNotNull(loadCatalogVersion());
    }

    @Test
    @ResourceLock(
        value = CATALOG,
        mode = ResourceAccessMode.READ
    )
    void readsCatalogEntries() {
        assertFalse(loadCatalogEntries().isEmpty());
    }

    @Test
    @ResourceLock(
        value = CATALOG,
        mode = ResourceAccessMode.READ_WRITE
    )
    void refreshesCatalog() {
        refreshSharedCatalog();
    }
}
~~~

The two readers can run concurrently. The writer waits for readers to finish and blocks new readers while mutating. If the catalog can create per-test snapshots, snapshots are usually better than locking a shared catalog.

## 12. Verifying That Locks Actually Take Effect

Never add an annotation and assume tests are safe. Verify that contending tests share the exact resource name, correct mode, and matching execution scope.

### 12.1. Auditing Resource Names

- Centralize resource names in constants.
- Search for all tests accessing the resource.
- Confirm readers and writers both declare the same resource.
- Check whether class-level annotations lock more broadly than necessary.
- Check whether test helpers or lifecycle callbacks access resources unexpectedly.

### 12.2. Repeated and Parallel Runs

Run related tests repeatedly with parallel execution enabled. Observe:

- No overwritten state.
- No cleanup deleting another test's data.
- Readers never see state mid-mutation.
- No timeouts caused by holding locks too long.
- No hung tests from deadlocks.

If failures only appear when multiple Gradle forks or CI jobs run simultaneously, JUnit resource locks have insufficient scope. Inspect process boundaries and add external coordination.

### 12.3. Measuring Suite Duration Impact

Overly broad locks can turn a parallel suite nearly sequential. Track:

- Lock wait times.
- Lock hold durations.
- Number of tests blocked per resource.
- Total `Test` task duration.
- Flaky rate before and after the change.

If a resource is locked frequently, consider partitioning it per worker or creating dedicated fixtures to restore concurrency.

## 13. Investigating Failures and Deadlocks

When tests hang or fail only in parallel mode, check:

1. Which test is holding the resource lock?
2. Which tests are waiting on the same resource?
3. Do resource names match exactly?
4. Is there a writer test missing the lock declaration?
5. Does cleanup run before the lock is released?
6. Are multiple locks acquired in different orders?
7. Does a test wait on network calls or other threads while holding a lock?
8. Can the resource be mutated by another process or JVM?
9. Is Gradle running multiple forks or tasks concurrently?
10. Are multiple CI jobs sharing the same sandbox or account?

Capture thread dumps when processes hang, along with test start/end logs, resource names, worker IDs, process IDs, and lock acquire/release timestamps. For out-of-JVM locks, record owner, lease, timeout, and resource state.

Never handle deadlocks by raising timeouts indefinitely. Identify wait cycles and standardize lock acquisition order or narrow lock scope.

## 14. Common Mistakes

- **Locking only writer tests:** readers without the same resource declaration can still run concurrently.
- **Using different resource names for the same resource:** JUnit treats them as two independent locks.
- **Using `READ` for mutating tests:** other tests can read data while it is changing.
- **Locking the whole class when only one method needs exclusivity:** unnecessarily reduces concurrency.
- **Using `SAME_THREAD` as a global lock:** other classes can still run concurrently.
- **Using `@Isolated` to lock an external database:** other processes or CI jobs are not blocked.
- **Assuming `ResourceLock` spans Gradle forks:** each JVM has its own coordination scope.
- **Locking the action without locking cleanup:** teardown can delete another test's data.
- **Failing to restore state in `finally`:** assertion failures leak state.
- **Holding locks while waiting on networks:** stalls the suite and increases deadlock risk.
- **Acquiring multiple locks without consistent ordering:** can cause deadlocks.
- **Using locks instead of dedicated fixtures:** creates bottlenecks and hides data dependencies.
- **Testing only sequentially:** fails to expose races that happen in parallel runs.
- **Assuming CI locks protect every test inside a job:** test methods can still run concurrently within the job.
- **Using distributed locks without fencing:** stale holders can keep writing after lease expiration.

## Resource Lock and Serialization Checklist

- [ ] Listed shared resources and their read/write/cleanup operations.
- [ ] Prioritized dedicated fixtures, schemas, accounts, directories, or browser contexts.
- [ ] Every resource lock has a stable, centrally defined name.
- [ ] All tests accessing the same resource use the exact same resource name.
- [ ] Read-only tests use `READ`; mutating tests use `READ_WRITE`.
- [ ] Method/class scope covers both setup and cleanup needing protection.
- [ ] JVM-wide state restored in `finally` or lifecycle cleanup.
- [ ] `SAME_THREAD` not confused with a global lock.
- [ ] `@Isolated` used only when isolating an entire test class is truly required.
- [ ] Parallel execution configured according to environment capacity.
- [ ] Gradle forks and process boundaries accounted for.
- [ ] Resources shared across JVMs/CI jobs have external coordination.
- [ ] File/DB/distributed locks define timeouts and release rules.
- [ ] Multiple locks acquired in a consistent order.
- [ ] Critical sections kept short with no unbounded waits inside locks.
- [ ] Tests run repeatedly in parallel mode to check for race conditions.
- [ ] CI captures logs, thread dumps, and resource names on timeout.

## Conclusion

Resource locks help tests coordinate when accessing resources that cannot be safely shared. In JUnit Jupiter, `@ResourceLock` with `READ` and `READ_WRITE` preserves concurrency among readers while serializing writers; `@Execution(SAME_THREAD)` and `@Isolated` cover broader serialization scopes. These locks coordinate tests only within JUnit's execution scope and do not protect resources from other JVMs or CI jobs. Prefer dedicated resources, lock at the proper scope, restore state in cleanup, and use external mechanisms when cross-process synchronization is needed. Intentional parallel testing backed by lock evidence speeds up suites while preserving stable, traceable results.
