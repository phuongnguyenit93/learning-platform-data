# Fault-Injecting Fixtures with Guaranteed Cleanup on Test Failure

Reliability testing often requires actively inducing failures: slowing down dependencies, dropping connections, stopping consumers, throttling resources, or failing a request at a defined point. Fixtures supporting these tests may create containers, networks, temporary files, databases, queues, fault-injecting proxies, and test data. If a test terminates via an assertion failure or exception without cleanup running, resources can linger, polluting subsequent runs and making results hard to reproduce.

In Java, **try-with-resources**, **AutoCloseable**, JUnit lifecycle callbacks, and extension-managed fixtures tie resource lifetimes to test lifetimes. Reliable cleanup requires registering resources immediately upon creation, closing in reverse order, handling partial setup failures, and preserving both test failures and cleanup errors. Fixtures should also support idempotent cleanup without harmful side effects.

This lesson guides designing fault-injecting fixtures for reliability tests and ensuring cleanup executes when tests fail along normal Java execution paths. It focuses on resource management, JUnit 5, controlled fault injection, mid-setup failure cleanup, teardown evidence, and limits when the JVM or host stops abruptly.

## 1. Fixtures and Fault Injection in Reliability Testing

A fixture is the set of data, dependencies, and resources prepared so a test runs in a known state. For reliability testing, a fixture may include:

- Dedicated test database or schema.
- Message broker, queues, and consumers.
- HTTP stubs or proxies capable of delaying, failing, or dropping connections.
- Dependency containers or processes.
- Temporary files, directories, sockets, and isolated networks.
- Seed data, transaction IDs, and event IDs.
- Fault controllers for enabling/disabling faults per scenario.
- Metrics, logs, and trace collectors for gathering evidence.

Fault injection is the act of deliberately making a component exhibit failure—for example, slowing the next request, delaying responses, refusing connections, pausing a consumer, or throttling CPU. Fixtures should expose clean APIs for tests to enable faults, confirm faults are active, and remove faults after the scenario.

A well-designed fixture has four properties:

1. **Isolated:** affects only resources belonging to the current test or experiment.
2. **Repeatable:** versions, configurations, and data can be reproduced deterministically.
3. **Lifecycle-bound:** resources close even when assertions or test actions throw exceptions.
4. **Evidenced:** the test knows which faults were enabled, when they were removed, and whether cleanup finished.

## 2. All Exit Paths of a Test

Cleanup must be designed around every possible exit path, not only the passing path.

| Situation | Example | Cleanup Requirement |
|---|---|---|
| Test passes | All assertions pass | Close fixture and delete resources |
| Assertion fails | `assertEquals` or `assertTrue` throws `AssertionError` | Still close fixture |
| Test throws exception | Dependency client throws unexpected exception | Still close fixture |
| Test expects exception | `assertThrows` catches exception | Close fixture after assertions finish |
| Setup fails mid-way | Database started, then broker failed to start | Reclaim already-created resources |
| Cleanup of one resource fails | Container stopped, then volume deletion errors | Continue closing remaining resources and report error |
| Test times out | JUnit or extension terminates test | Cleanup via lifecycle and platform limits |
| JVM/process killed | OOM kill, force terminate, or host power-off | Java cleanup cannot be guaranteed; external TTL/leases and janitor required |

Try-with-resources and JUnit lifecycle hooks handle exceptions, assertion failures, and termination paths where the JVM can still execute. No `finally` block, shutdown hook, or Java callback can guarantee execution when a process is killed immediately, the JVM crashes, or the host loses power. External resources require independent expiration and reclamation mechanisms.

## 3. Preferring try-with-resources for Test-Scoped Fixtures

Try-with-resources invokes `close` automatically when exiting the block, even if the block exits via an exception or `AssertionError`. This is the clearest option when a fixture needs to live only for one test or one test block.

~~~java
@Test
void recoversAfterDependencyTimeout() throws Exception {
    try (ReliabilityFixture fixture = ReliabilityFixture.start()) {
        fixture.payment().failNextCalls(1);

        assertThrows(
            DependencyUnavailableException.class,
            () -> fixture.checkout().submit("order-104")
        );

        fixture.payment().allowRequests();
        assertTrue(fixture.checkout().isAvailable());
    }
}
~~~

If the final assertion fails, Java still calls `fixture.close()`. If `close` also throws an exception, the cleanup exception is attached to the original failure as a suppressed exception rather than silently replacing the test failure.

Do not hold a fixture in a JVM-wide shared variable when each test needs isolated state. The `try` block scope lets readers see the exact lifetime of the resources.

## 4. Designing Fixtures with AutoCloseable

Fixtures should implement `AutoCloseable` and own the resources they create. Tests then need only a single `start` call and a single object to close.

Illustrative example:

~~~java
public final class ReliabilityFixture implements AutoCloseable {
    private final ResourceScope resources;
    private final FaultProxy payment;
    private final TestDatabase database;
    private final TestBroker broker;
    private boolean closed;

    private ReliabilityFixture(
            ResourceScope resources,
            FaultProxy payment,
            TestDatabase database,
            TestBroker broker) {
        this.resources = resources;
        this.payment = payment;
        this.database = database;
        this.broker = broker;
    }

    public static ReliabilityFixture start() throws Exception {
        ResourceScope scope = new ResourceScope();
        try {
            TestDatabase database =
                scope.add(TestDatabase.start());
            TestBroker broker =
                scope.add(TestBroker.start());
            FaultProxy payment =
                scope.add(FaultProxy.start());

            database.applySchema();
            broker.createTestQueue();

            return new ReliabilityFixture(
                scope, payment, database, broker
            );
        } catch (Exception | Error setupFailure) {
            try {
                scope.close();
            } catch (Exception | Error cleanupFailure) {
                setupFailure.addSuppressed(cleanupFailure);
            }
            throw setupFailure;
        }
    }

    public FaultProxy payment() {
        return payment;
    }

    public CheckoutClient checkout() {
        return new CheckoutClient(database, broker, payment);
    }

    @Override
    public void close() throws Exception {
        if (closed) {
            return;
        }
        closed = true;
        resources.close();
    }
}
~~~

`TestDatabase`, `TestBroker`, `FaultProxy`, and `CheckoutClient` are project or test-library adapters, not JDK built-in classes. The key point is that the fixture registers each resource with `ResourceScope` immediately upon creation and cleans up if any subsequent setup step fails.

Registration order also defines ownership order. Closing in LIFO order shuts down the proxy and broker before the database in this example. Choose order according to actual dependencies: stop producers/consumers before the broker, stop clients before the database, and remove faults before tearing down networks.

## 5. Registering Resources Immediately Upon Creation

A common mistake is creating multiple resources first and adding them to the cleanup list afterward:

~~~java
TestDatabase database = TestDatabase.start();
TestBroker broker = TestBroker.start();
FaultProxy proxy = FaultProxy.start();

resources.add(database);
resources.add(broker);
resources.add(proxy);
~~~

If `TestBroker.start()` throws an exception, `database` is already running yet unregistered. The fixture does not know to close the database.

Register immediately upon creation:

~~~java
TestDatabase database = resources.add(TestDatabase.start());
TestBroker broker = resources.add(TestBroker.start());
FaultProxy proxy = resources.add(FaultProxy.start());
~~~

If a factory can partially create resources before throwing an exception prior to returning a handle, that factory itself must reclaim what it created. A resource scope can manage only handles successfully returned and registered.

## 6. Managing Multiple Resources and Closing in Reverse Order

Complex fixtures may own multiple `AutoCloseable` objects. A small resource scope eliminates repetitive `try`/`finally` blocks and guarantees one close error does not block closing remaining resources.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

public final class ResourceScope implements AutoCloseable {
    private final Deque<AutoCloseable> resources = new ArrayDeque<>();
    private boolean closed;

    public synchronized <T extends AutoCloseable> T add(T resource) {
        if (closed) {
            throw new IllegalStateException("Resource scope is closed");
        }
        resources.push(resource);
        return resource;
    }

    @Override
    public synchronized void close() throws Exception {
        if (closed) {
            return;
        }
        closed = true;

        Throwable firstFailure = null;
        while (!resources.isEmpty()) {
            try {
                resources.pop().close();
            } catch (Exception | Error failure) {
                if (firstFailure == null) {
                    firstFailure = failure;
                } else {
                    firstFailure.addSuppressed(failure);
                }
            }
        }

        if (firstFailure instanceof Error) {
            throw (Error) firstFailure;
        }
        if (firstFailure instanceof Exception) {
            throw (Exception) firstFailure;
        }
    }
}
~~~

Key properties:

- `push` and `pop` close resources in reverse registration order.
- `close` continues closing remaining resources if one throws an exception.
- The first cleanup error is preserved; subsequent errors are attached via `addSuppressed`.
- The `closed` flag prevents a second `close` call from double-closing managed handles.
- Adding resources after the scope has closed is disallowed.

In production test code, evaluate thread safety and whether `close` may run concurrently. The example above synchronizes scope operations to illustrate a fixture used within a single test; never share one scope across tests running in parallel.

## 7. Handling Mid-Setup Failures

Cleanup after a test failure is only half the problem. Setup can fail before the fixture is returned to the test—for instance, the database container starts cleanly, then the proxy fails to bind its port.

~~~java
static ReliabilityFixture start() throws Exception {
    ResourceScope scope = new ResourceScope();
    try {
        TestDatabase db = scope.add(TestDatabase.start());
        FaultProxy proxy = scope.add(FaultProxy.start());
        TestBroker broker = scope.add(TestBroker.start());

        db.waitUntilReady();
        broker.waitUntilReady();
        proxy.configureRoutes();

        return new ReliabilityFixture(scope, proxy, db, broker);
    } catch (Exception | Error setupFailure) {
        try {
            scope.close();
        } catch (Exception | Error cleanupFailure) {
            setupFailure.addSuppressed(cleanupFailure);
        }
        throw setupFailure;
    }
}
~~~

Catching `Exception` or `Error` here ensures already-created resources are reclaimed even if a serious setup error occurs. After cleanup, the original setup failure is rethrown. Never catch `Throwable` and ignore it or turn errors into passing results.

Each resource creation step must itself be exception-safe. For example, if `TestDatabase.start()` creates a container and then fails waiting for readiness, that method must stop the container before throwing because the caller never received a handle to register in the scope.

## 8. Preserving Both Test Failures and Cleanup Errors

A test can fail due to an incorrect outcome while cleanup also fails because a container refuses to stop. If cleanup masks the test failure, investigators may see only the teardown error and miss the primary cause.

~~~java
@Test
void failsWhenReplicaDoesNotCatchUp() throws Exception {
    try (ReliabilityFixture fixture = ReliabilityFixture.start()) {
        fixture.replication().pause();
        fixture.write("record-17", "value");

        assertTrue(
            fixture.replica().contains("record-17"),
            "Replica should catch up before the deadline"
        );
    }
}
~~~

If the assertion throws `AssertionError` and `close` throws an exception, the assertion remains the primary failure while the close error appears in `getSuppressed`. When investigating test reports, inspect suppressed exceptions instead of reading only the top message.

Never write:

~~~java
try {
    runAssertions();
} finally {
    try {
        fixture.close();
    } catch (Exception ignored) {
        // ignored
    }
}
~~~

This hides cleanup failures. Resources may stay running without the pipeline detecting broken teardown. Report cleanup failures while preserving the original test failure.

## 9. Using the JUnit 5 Lifecycle for Per-Test Fixtures

For fixtures accessed across multiple helper methods in a test class, use an instance field with `BeforeEach`/`AfterEach`:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class FailoverReliabilityTest {
    private ReliabilityFixture fixture;

    @BeforeEach
    void setUp() throws Exception {
        fixture = ReliabilityFixture.start();
    }

    @AfterEach
    void tearDown() throws Exception {
        if (fixture != null) {
            fixture.close();
            fixture = null;
        }
    }

    @Test
    void recoversAfterBrokerRestart() {
        fixture.broker().restart();
        fixture.producer().publish("event-21");

        assertTrue(fixture.consumer().eventuallyProcessed("event-21"));
    }
}
~~~

JUnit Jupiter runs `AfterEach` after the test method even when the method exits via an assertion failure or exception. However, `AfterEach` does not replace self-cleanup inside `ReliabilityFixture.start()`: if setup creates partial resources and throws before assigning the field, the fixture itself must reclaim what it created.

### 9.1. Do not make cleanup depend on assertions

Never place cleanup at the end of a test after assertions:

~~~java
@Test
void unsafePattern() throws Exception {
    fixture = ReliabilityFixture.start();
    assertTrue(fixture.service().isHealthy());
    fixture.close(); // Never runs if the assertion above fails
}
~~~

Put cleanup in `AfterEach` or use try-with-resources. For parallel tests, avoid mutable `static` fields holding shared fixtures, as one test could close another test's resources.

### 9.2. Multiple fixtures in the same test

If a test class uses multiple independent resources, group them into a single `ResourceScope` and close once. Avoid multiple `AfterEach` methods relying on unclear ordering to stop interdependent resources.

## 10. @TempDir and JUnit Temporary Resources

JUnit 5 provides `TempDir` to create temporary directories scoped to a test or test class. The directory is managed by JUnit and cleaned according to the active cleanup configuration of your version.

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

class RecoveryArtifactTest {
    @Test
    void writesRecoveryEvidence(@TempDir Path workDir) throws Exception {
        Path snapshot = workDir.resolve("snapshot.json");
        Files.writeString(snapshot, "{\\"version\\": 12}");

        assertTrue(Files.exists(snapshot));
    }
}
~~~

There is no need to delete individual files manually when the entire directory is managed by `TempDir`. However, close file handles, streams, servers, or processes holding open files before JUnit deletes the directory. On some operating systems, open file handles cause cleanup to fail.

If tests need to preserve artifacts for post-failure investigation, selectively copy them to the test report storage location before the temp directory is deleted. Do not change cleanup mode to retain directories indefinitely without TTLs or reclamation workflows.

## 11. Fixtures Managed via a JUnit Extension

When many tests share the same fixture pattern, a JUnit extension can manage its lifecycle instead of duplicating setup/teardown. The extension should register resources in `ExtensionContext.Store` immediately upon creation and implement `Store.CloseableResource` so JUnit closes them when the corresponding store closes.

Skeleton example:

~~~java
import org.junit.jupiter.api.extension.BeforeEachCallback;
import org.junit.jupiter.api.extension.ExtensionContext;
import org.junit.jupiter.api.extension.ExtensionContext.Namespace;

public final class ReliabilityFixtureExtension
        implements BeforeEachCallback {

    private static final Namespace NAMESPACE =
        Namespace.create(ReliabilityFixtureExtension.class);

    @Override
    public void beforeEach(ExtensionContext context) throws Exception {
        ResourceScope scope = new ResourceScope();
        ManagedScope managed = new ManagedScope(scope);
        context.getStore(NAMESPACE).put("resources", managed);

        try {
            TestDatabase db = scope.add(TestDatabase.start());
            FaultProxy proxy = scope.add(FaultProxy.start());
            db.waitUntilReady();
            proxy.configureRoutes();
            context.getStore(NAMESPACE).put(
                "fixture",
                new ReliabilityFixtureView(db, proxy)
            );
        } catch (Exception | Error setupFailure) {
            try {
                scope.close();
            } catch (Exception | Error cleanupFailure) {
                setupFailure.addSuppressed(cleanupFailure);
            }
            throw setupFailure;
        }
    }

    static final class ManagedScope
            implements ExtensionContext.Store.CloseableResource {
        private final ResourceScope scope;

        ManagedScope(ResourceScope scope) {
            this.scope = scope;
        }

        @Override
        public void close() throws Throwable {
            scope.close();
        }
    }
}
~~~

`ReliabilityFixtureView` here is a project-defined fixture accessor class. Tests can retrieve the view from the store via an extension helper or parameter resolver. Real extensions must manage namespaces and keys to prevent collisions and align the store scope with the desired lifetime (method or class).

Register `ManagedScope` before initializing dependencies so JUnit can manage resources added to the scope. Each dependency's `start()` must still clean up partial creation if it throws before returning a handle. Extensions cannot reclaim resources a factory failed to register or expose.

## 12. Using Testcontainers and Libraries with Dedicated Lifecycles

Testcontainers is typically managed via the JUnit Jupiter extension or `Startable`/`AutoCloseable` APIs. When using Testcontainers and container annotations, the extension starts and stops containers according to field or test-class scope.

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class BrokerReliabilityTest {
    @Container
    static final GenericContainer<?> broker =
        new GenericContainer<>(DockerImageName.parse("redis:7"))
            .withExposedPorts(6379);

    @Test
    void dependencyIsReachable() {
        assertTrue(broker.isRunning());
    }
}
~~~

This is an illustrative container example; Redis does not replace a message broker when tests require specific broker semantics. Choose images and libraries matching the dependency under test.

Key points to note:

- Static containers typically live across multiple tests in a class; instance containers have shorter lifetimes.
- Extension-managed resources should not be manually stopped by one test if other tests still use them.
- Containers may stop while custom volumes, networks, or cloud resources persist.
- If a test injects faults, remove rules or reset fault state before reusing the container.
- Image versions should be pinned to minimize variance across runs.

Check documentation for your exact library version to confirm callback order and cleanup scope. Never assume an annotation cleans up arbitrary external resources created directly by test code.

## 13. Designing Toggleable and Removable Fault-Injecting Fixtures

Fault-injecting fixtures should provide clear operations instead of forcing tests to mutate global configuration or run manual commands.

~~~java
try (ReliabilityFixture fixture = ReliabilityFixture.start()) {
    fixture.faults().delayNext("payment", 2);
    fixture.faults().rejectConnections("cache", true);

    assertThrows(
        DependencyUnavailableException.class,
        () -> fixture.checkout().submit("order-209")
    );

    fixture.faults().clear("payment");
    fixture.faults().clear("cache");

    assertTrue(fixture.checkout().isAvailable());
}
~~~

Method names are test-adapter examples. Designs should ensure:

- Faults apply only within the experiment's network or namespace.
- Each fault has an ID, scope, start time, and status.
- Faults support explicit `clear` or automatic removal when the fixture closes.
- Clearing a fault can be called multiple times without error.
- Tests can verify a fault is actually active before sending requests.
- Rules from one run never leak into subsequent runs.

### 13.1. Scoped fault plans

A `FaultPlan` can track enabled faults and automatically remove them on close:

~~~java
public final class FaultPlan implements AutoCloseable {
    private final FaultController controller;
    private final List<String> activeFaultIds = new ArrayList<>();
    private boolean closed;

    public FaultPlan(FaultController controller) {
        this.controller = controller;
    }

    public String delayNext(String dependency, Duration delay) {
        ensureOpen();
        String id = controller.addDelay(dependency, delay);
        activeFaultIds.add(id);
        return id;
    }

    public void clear(String faultId) {
        if (activeFaultIds.remove(faultId)) {
            controller.remove(faultId);
        }
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Fault plan is closed");
        }
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }
        closed = true;
        for (int i = activeFaultIds.size() - 1; i >= 0; i--) {
            controller.remove(activeFaultIds.get(i));
        }
        activeFaultIds.clear();
    }
}
~~~

Add appropriate `java.time.Duration` and `java.util` imports as needed. In real implementations, `FaultPlan.close()` should keep removing remaining faults if one removal fails, collect cleanup errors, and rethrow at the end, just like `ResourceScope`.

### 13.2. Using barriers instead of sleeps

To inject a fault at a deterministic execution point, use latches, barriers, or test hooks:

~~~java
CountDownLatch requestReachedDependency = new CountDownLatch(1);
CountDownLatch allowDependencyToContinue = new CountDownLatch(1);

stub.onRequest(() -> {
    requestReachedDependency.countDown();
    allowDependencyToContinue.await();
});

Future<?> request = executor.submit(
    () -> client.submit("order-310")
);

assertTrue(requestReachedDependency.await(5, TimeUnit.SECONDS));
fixture.failover().switchToStandby();
allowDependencyToContinue.countDown();
~~~

Timeouts in this example are test bounds, not fixed sleeps guessing system state. In `finally` or a managed scope, always release latches so workers are not held indefinitely if an earlier assertion fails. Executors must likewise be managed as resources and shut down during cleanup.

## 14. Cleanup Must Be Idempotent and Ordered

Idempotent cleanup means calling it once or multiple times brings resources to a valid terminal state without dangerous side effects. For example:

- Stop the container if still running.
- Remove the fault rule if it still exists.
- Close the connection if not yet closed.
- Delete the temporary directory if it still exists.
- Delete queues/schemas owned by the exact experiment ID.
- Reclaim cloud resources if they still exist.

Never delete resources solely by generic names like `test-db`. Use experiment IDs or isolated namespaces to avoid deleting resources belonging to other tests.

Typical cleanup order:

1. Stop generating new requests and messages.
2. Remove fault injections so errors do not linger.
3. Drain or cancel active workers/executors.
4. Close clients, connections, and consumers.
5. Stop dependencies/containers.
6. Delete test-owned volumes, networks, files, and temporary data.
7. Export logs, metrics, traces, and reconciliation results before deleting retained artifacts.

Actual order must follow the dependency graph. Never delete databases or volumes before workers stop and required evidence has been exported.

## 15. Handling Errors Properly in AfterEach Cleanup

When holding multiple resources in fields, do not write sequential close statements where a first failure skips the rest. Group them in a `ResourceScope`, or write cleanup that collects exceptions.

~~~java
@AfterEach
void tearDown() throws Exception {
    if (fixture == null) {
        return;
    }

    ReliabilityFixture toClose = fixture;
    fixture = null;
    toClose.close();
}
~~~

The fixture is responsible for closing all resources and aggregating errors. Clearing the field to `null` before closing prevents subsequent teardown from accidentally calling the same reference again if cleanup throws.

When using `AfterAll` for shared containers or environments, close only after all tests using them finish. Never use static fixtures for parallel tests without isolation and synchronization mechanisms.

## 16. Verifying Cleanup with a Test

Cleanup should be tested, not merely assumed correct because `finally` or `AfterEach` is present.

~~~java
@Test
void closesFixtureWhenAssertionFails() {
    TrackingResource resource = new TrackingResource();

    AssertionError failure = assertThrows(
        AssertionError.class,
        () -> {
            try (TrackingResource ignored = resource) {
                assertEquals("expected", "actual");
            }
        }
    );

    assertTrue(resource.isClosed());
    assertEquals("expected", failure.getMessage());
}
~~~

`TrackingResource` is a test double implementing `AutoCloseable` that records closed state. Additional tests can verify:

- Setup fails after the first resource is created.
- One `close` throws an exception while subsequent resources still close.
- `close` is invoked twice.
- Enabled faults are removed when assertions fail.
- Executors have no active threads remaining after the test.
- Experiment containers, networks, and volumes no longer exist.

### 16.1. Do not check only a closed flag

A boolean on an object proves only that `close` was called. It does not prove containers stopped, sockets closed, or cloud resources were deleted. For external resources, verify real state via container runtime, broker, cloud provider APIs, or an inventory filtered by experiment ID.

### 16.2. Verifying zero leaks across tests

Run the same test repeatedly and in parallel under supported conditions. Confirm zero port conflicts, stale queues, leftover data from prior experiments, or lingering fault rules. Compare resource counts before and after the suite if the environment provides an inventory.

## 17. Cleanup When Tests Time Out or Are Cancelled

JUnit timeouts may terminate a test method with an exception or run the test on a separate thread depending on the API used. Cleanup remains bound to lifecycle hooks, yet tests must manage threads they create themselves.

Principles:

- Never spawn executors or threads without keeping handles to stop them.
- Set timeouts on latches, futures, and network calls.
- When tests fail, release barriers during cleanup so workers are not blocked.
- Call `shutdown` or `shutdownNow` per policy and await termination within a deadline.
- If threads fail to stop, report a cleanup error rather than silently ignoring it.
- Do not use daemon threads as a substitute for cleanup.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    Future<Result> result = executor.submit(this::runScenario);
    assertEquals(Result.OK, result.get(5, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(3, TimeUnit.SECONDS)) {
        throw new IllegalStateException("Test executor did not terminate");
    }
}
~~~

In real tests, register the executor in `ResourceScope` so assertion errors and other resources are managed together. If `awaitTermination` fails, continue closing remaining resources and report the failure.

## 18. Limits of Java Cleanup and External Reclamation Mechanisms

Java can execute cleanup only while the process can still run. The following cases can bypass `finally`, `AutoCloseable.close()`, JUnit callbacks, and shutdown hooks:

- Forcefully killed process.
- JVM crash or severe native error.
- Host or container host power loss.
- CI worker immediately terminated.
- Network cut preventing remote cleanup from completing.

Therefore, fixtures creating external resources need additional reclamation mechanisms:

- Tag resources with experiment ID, owner, and TTL.
- Use time-bounded leases for granted resource access.
- Run a scheduled janitor that deletes only expired resources in the test namespace.
- Enforce cloud budgets/quotas and resource caps.
- Label containers to locate orphaned resources.
- Run cleanup jobs independent of the test runner process.
- Report unreclaimed resources for operator handling.

Shutdown hooks can provide best-effort cleanup when the JVM receives handleable termination signals, but offer no absolute guarantee. Never rely on shutdown hooks as the sole mechanism for deleting databases, volumes, or cloud resources.

## 19. Sample Reliability Test Scenario

Suppose a test must verify that checkout recovers after the payment dependency times out and that fault rules are always removed, even when assertions fail.

### 19.1. Preparing the fixture

- Start an isolated database and broker for the experiment.
- Start a payment stub/proxy capable of delaying or rejecting requests.
- Apply schema and seed data with unique IDs.
- Create executors and clients with finite deadlines.
- Register all resources with `ResourceScope`.

### 19.2. Running the fault

1. Confirm baseline checkout succeeds.
2. Enable the delay fault for payment.
3. Wait on the barrier confirming the request reached the dependency.
4. Send a checkout request with a unique idempotency key.
5. Verify timeout or pending status per contract.
6. Remove the fault and resend with the same key.
7. Verify consistent outcomes with zero duplicate transactions.

### 19.3. Cleanup and evidence

1. Stop emitting new requests.
2. Release barriers to unblock waiting threads.
3. Remove all active fault rules.
4. Close clients and executors.
5. Collect logs, traces, transaction IDs, and reconciliation results.
6. Stop broker/database/proxy.
7. Delete test resources tagged with the experiment ID.
8. Verify inventory shows no lingering temporary resources.

### 19.4. Pass criteria

- Fault is confirmed active before testing failure behavior.
- Requests fail or enter pending per contract.
- Retrying with the same idempotency key creates zero duplicate side effects.
- Cleanup executes when assertions pass and when assertions fail.
- One cleanup error does not prevent closing remaining resources.
- Mid-setup failures reclaim all registered resources.
- No fault rules, threads, containers, networks, or temp data remain outside retention policy.
- Report captures primary test failure and any suppressed cleanup exceptions.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Cleanup placed at end of test | Assertion failure skips cleanup | Use try-with-resources or `AfterEach` |
| Registering resources after creating all | Mid-setup failure leaks resources | Register immediately after each creation |
| Factory partially creates then throws without cleanup | Caller has no handle to clean up | Make factories exception-safe |
| One `close` failure aborts teardown | Later resources stay running | Close all and collect suppressed exceptions |
| Catching and ignoring cleanup errors | CI misses resource leaks | Surface cleanup failures in test results |
| Static fixtures in parallel tests | Tests close one another's resources | Isolate fixtures per method/experiment |
| Fault rules left unremoved | Subsequent tests suffer noise | Manage faults in an `AutoCloseable` scope |
| Using sleeps to time faults | Tests become flaky and hard to reproduce | Use latches, barriers, or test hooks |
| Checking only that `close` was called | External resources may still exist | Verify real state via runtime/APIs |
| Trusting shutdown hooks always run | Orphaned resources when process is killed | Use TTLs, leases, and an independent janitor |

## 21. Final Checklist

- [ ] Every fixture has a clear owner and resource scope.
- [ ] Fixtures implement `AutoCloseable` or use an appropriate lifecycle manager.
- [ ] Tests use try-with-resources or JUnit teardown so cleanup runs on assertion failures.
- [ ] Resources are registered immediately upon creation.
- [ ] Factories self-reclaim partially created resources if setup fails.
- [ ] Cleanup closes resources in reverse creation order.
- [ ] One cleanup failure does not prevent closing remaining resources.
- [ ] Cleanup errors are reported without masking the original test failure.
- [ ] Cleanup is idempotent and affects only resources belonging to the experiment.
- [ ] Fault injections have IDs, scope, active verification, and removal operations.
- [ ] Threads, executors, sockets, and connections have deadlines/closes.
- [ ] `TempDir`, JUnit extensions, or Testcontainers follow proper lifecycles.
- [ ] Assertion failures, exceptions, and mid-setup failures have been tested.
- [ ] Real states of containers, queues, volumes, and cloud resources are verified.
- [ ] TTLs/leases/janitors exist for abrupt JVM or machine termination.
- [ ] Logs, metrics, traces, and reconciliation data are saved before deleting artifacts.

Fault-injecting fixtures enable reliability tests to reproduce incidents under control; reliable cleanup keeps every run independent and prevents test resources from accumulating. Try-with-resources with `AutoCloseable` suits test-scoped lifetimes, JUnit lifecycles support class-shared fixtures, and extensions manage scoped resources cleanly. To handle mid-setup failures and multi-step cleanup, register resources upon creation, close in reverse order, and preserve all teardown errors. For killed processes or power failures, add external TTLs, leases, and janitors, because Java cannot guarantee cleanup callbacks execute in every scenario.
