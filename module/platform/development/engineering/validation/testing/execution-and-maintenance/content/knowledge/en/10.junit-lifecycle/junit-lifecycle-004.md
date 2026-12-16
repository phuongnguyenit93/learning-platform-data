# @BeforeEach, @AfterEach, @BeforeAll, and @AfterAll

JUnit Jupiter provides lifecycle methods to prepare and release state around tests. The four commonly used annotations are @BeforeEach, @AfterEach, @BeforeAll, and @AfterAll. They help teams control when data is created, resources are opened, dependencies are initialized, and cleanup occurs after tests finish.

Choosing the right annotation depends on the scope of the resource and state being managed. @BeforeEach and @AfterEach run around each test execution; @BeforeAll and @AfterAll run around the entire test class. Choosing the wrong scope can cause tests to share state unintentionally, behave inconsistently under parallel execution, or leave resources behind after a pipeline finishes.

This article focuses on JUnit Jupiter 5, which is the lifecycle model of JUnit 5. Several names and rules differ from JUnit 4; when reading or migrating legacy tests, clearly identify which framework version is in use.

## 1. The Four Annotations and Their Roles

| Annotation | Timing | Scope | Typical purpose |
|---|---|---|---|
| @BeforeAll | Before all tests in the class | Once per class | Start containers, create shared baseline data, verify environment. |
| @BeforeEach | Before each test execution | Each test invocation | Create per-test data, reset mocks, instantiate system under test. |
| @AfterEach | After each test execution | Each test invocation | Delete per-test data, reset state, close test-scoped resources. |
| @AfterAll | After all tests in the class | Once per class | Stop containers, close servers, or release shared resources. |

A test invocation can be a regular test method, a single run of a parameterized test, or a single repetition of a repeated test. Therefore, @BeforeEach and @AfterEach are typically invoked per invocation, not just once per method name.

### 1.1. Overall Lifecycle

Basic flow of a test class:

~~~text
@BeforeAll
    |
    v
@BeforeEach
    |
    v
@Test / @ParameterizedTest / @RepeatedTest
    |
    v
@AfterEach
    |
    v
@BeforeEach
    |
    v
Next @Test invocation
    |
    v
@AfterEach
    |
    v
... remaining tests ...
    |
    v
@AfterAll
~~~

JUnit executes @BeforeAll once before the tests in the class and @AfterAll after the tests in the class have finished. For each invocation, @BeforeEach prepares pre-test state and @AfterEach performs post-test cleanup.

Exact ordering is also influenced by superclasses, nested tests, extensions, and test instance lifecycle configuration. Do not use implicit execution order to create dependencies between tests.

## 2. @BeforeEach: Preparing Before Each Test

@BeforeEach is used when each test requires a dedicated initial state. This method is suitable for creating the object under test, initializing mocks, loading small datasets, or resetting mutable state.

Example:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {

    private CheckoutService service;
    private FakePaymentGateway gateway;

    @BeforeEach
    void setUp() {
        gateway = new FakePaymentGateway();
        service = new CheckoutService(gateway);
    }

    @Test
    void createsOrderWhenPaymentIsApproved() {
        gateway.setNextResult(PaymentResult.approved());

        Order order = service.checkout(validRequest());

        assertEquals(OrderStatus.CONFIRMED, order.status());
    }
}
~~~

Each time a test runs, setUp creates a fresh gateway and service. The test does not need to rely on state left behind by a previous test.

### 2.1. When Should It Be Used?

Suitable use cases include:

- Creating a dedicated object or service instance for the test.
- Creating a small test-scoped data fixture.
- Resetting stateful mocks, stubs, or fakes.
- Initializing a dedicated request context or test client.
- Preparing an isolated transaction or namespace.
- Setting a simulated clock to a deterministic timestamp.
- Clearing collections or caches owned by the test.

Do not place heavy class-wide startup work in @BeforeEach if it does not need to be repeated. Doing so increases suite duration and adds extra setup failure points.

### 2.2. Each Test Must Receive Deterministic State

@BeforeEach should prepare enough preconditions so the test can run independently. If a test requires a paid order, setup should create or acquire an order in that state and verify the state before handing control to the test.

Avoid relying purely on data existing from a prior run:

~~~java
@BeforeEach
void setUp() {
    customer = repository.findByEmail("qa@example.test")
        .orElseThrow();
}
~~~

This snippet is safe only if the data is explicitly managed and cannot be mutated unexpectedly. For integration tests, it is usually better to create records under a run/test namespace or restore versioned fixtures.

### 2.3. Do Not Let Setup Mutate the Test Target Behavior

If a test verifies payment creation behavior, @BeforeEach may create a customer and cart, but should not invoke the payment operation itself and hand the result to the test. Setup only prepares preconditions; the test must execute the behavior it claims to verify.

## 3. @AfterEach: Cleanup After Each Test

@AfterEach runs after each test invocation and is suitable for releasing whatever @BeforeEach or the test created. Properly scoped cleanup prevents a test from affecting subsequent runs.

Example:

~~~java
import org.junit.jupiter.api.AfterEach;

class UploadServiceTest {

    private Path temporaryDirectory;

    @BeforeEach
    void setUp() throws IOException {
        temporaryDirectory = Files.createTempDirectory("upload-test-");
    }

    @AfterEach
    void tearDown() throws IOException {
        if (temporaryDirectory != null) {
            deleteRecursively(temporaryDirectory);
        }
    }
}
~~~

In this example, the directory belongs only to the current test and is deleted after the invocation. Cleanup code must handle cases where setup failed before the variable was assigned.

### 3.1. What Should Be Cleaned Up in @AfterEach?

- Records or namespaces created by the test.
- Temporary files and directories.
- Browser pages or contexts belonging to the test.
- Mock state, stub mappings, and fake repository state.
- Dedicated transactions or connections.
- Listeners, subscriptions, or message consumers.
- Locks or leases granted to the test.
- System properties or temporary configuration mutated by the test.

Cleanup must be scoped by resource ID and owner. Do not delete every record matching a shared prefix if multiple workers or pipelines may share the environment.

### 3.2. Cleanup Must Tolerate Partial State

Setup can fail partway through. A test can also throw an exception before creating all resources. Therefore, teardown must check whether a resource exists and is owned by the test before releasing it.

One way to structure this:

~~~java
private TemporaryResource resource;

@BeforeEach
void setUp() {
    resource = resourceFactory.create();
}

@AfterEach
void tearDown() {
    if (resource != null) {
        resource.close();
        resource = null;
    }
}
~~~

With multiple resources, you can use try-with-resources inside the test, AutoCloseable, or a cleanup registry. The right choice depends on where resources are allocated and whether evidence needs to be captured before closing.

### 3.3. Do Not Mask the Original Failure

If an assertion failed and cleanup also throws an exception, the report must preserve both pieces of information. Cleanup failures must not hide the original test root cause. Use framework teardown mechanisms or extensions to record secondary errors while preserving context.

For critical resources, record cleanup success/failure status separately. Pipelines can mark test Fail and cleanup Error as two related yet distinct outcomes.

### 3.4. When Should Data Not Be Deleted Immediately?

If a test fails and data must be preserved for investigation, cleanup can move the data into quarantine or retain the namespace under a retention policy. Record:

- Reason for retention.
- Run ID and test ID.
- Responsible owner.
- Expiration deadline.
- Access permissions and post-investigation cleanup procedure.

Do not leave failed data around indefinitely or retain sensitive data merely for replay convenience.

## 4. @BeforeAll: Preparing Once for the Entire Class

@BeforeAll executes once before any test methods in the class start. It is suited for expensive-to-create resources that can be safely shared across the class scope.

Example:

~~~java
import org.junit.jupiter.api.BeforeAll;

class CatalogIntegrationTest {

    private static TestContainer container;

    @BeforeAll
    static void startContainer() {
        container = TestContainer.start();
        container.waitUntilReady();
    }
}
~~~

Under JUnit Jupiter's default test instance lifecycle of PER_METHOD, @BeforeAll must be static. This is because JUnit runs the callback before creating separate instances for individual test methods.

### 4.1. Suitable Tasks

- Starting a shared test container or server.
- Creating a read-only schema or baseline dataset.
- Verifying connectivity to dependencies.
- Loading shared reference data at a fixed revision.
- Creating a shared client or pool if thread-safe.
- Preparing shared certificates or test resources.

Do not use @BeforeAll to create mutable data that tests will modify concurrently without an isolation mechanism. Shared resources must have clear concurrency policies.

### 4.2. Verifying Readiness Before Running Tests

Starting a process or container does not mean the service is ready. @BeforeAll should wait for an appropriate readiness condition, such as a health endpoint, schema revision, or read-only query.

Timeouts must be explicit. If a dependency is not ready, report a class setup failure and save logs to distinguish it from individual test assertion failures.

### 4.3. Do Not Cram All Setup into @BeforeAll

A class may contain tests with differing preconditions. Place only genuinely shared and stable setup in @BeforeAll. Per-test data should still be created in @BeforeEach or dedicated fixtures.

## 5. @AfterAll: Releasing Class-Level Resources

@AfterAll executes after all tests in the class have completed. It is typically used to stop resources started in @BeforeAll.

Example:

~~~java
import org.junit.jupiter.api.AfterAll;

class CatalogIntegrationTest {

    private static TestContainer container;

    @BeforeAll
    static void startContainer() {
        container = TestContainer.start();
        container.waitUntilReady();
    }

    @AfterAll
    static void stopContainer() {
        if (container != null) {
            container.stop();
            container = null;
        }
    }
}
~~~

### 5.1. What Should Be Released in @AfterAll?

- Class-shared containers or servers.
- Class-level connection pools or clients.
- Baseline schemas or namespaces if owned by the class.
- Shared listeners or background workers.
- System resources created before the test suite in the class.

@AfterAll must stop only the resources created by the class. Do not delete resources shared across the suite or other pipelines.

### 5.2. Ensuring Cleanup Even When Tests Fail

Test methods may Fail, yet class-level cleanup must still be designed to release resources. If startup partially completed before failing, cleanup must check actual state before stopping.

For external resources, configure stop timeouts and fallback cleanup by run ID in case the test process is killed before callbacks run.

### 5.3. Distinguishing @AfterAll from Pipeline-Wide Cleanup

@AfterAll only manages lifecycle within the test class scope. It does not replace job-level cleanup or mechanisms for sweeping leftover resources when a runner is abruptly aborted. For cloud resources, containers, or out-of-process namespaces, maintain an independent cleanup job based on ownership tags and expiration times.

## 6. Test Instance Lifecycle: PER_METHOD and PER_CLASS

JUnit Jupiter supports two common test instance creation modes. This mode directly affects how @BeforeAll is written and whether state is shared across tests.

### 6.1. PER_METHOD Is the Default

With PER_METHOD, JUnit creates a new test class instance for every test method. This is JUnit Jupiter's default.

Consequences:

- Instance fields are not automatically shared across test methods.
- @BeforeEach can initialize fields for the current instance.
- @AfterEach cleans up that instance's state.
- @BeforeAll and @AfterAll must be static by default.
- Each test is less likely to be affected by instance state left by another test.

Example:

~~~java
class CartServiceTest {

    private CartService service;

    @BeforeEach
    void setUp() {
        service = new CartService(new InMemoryCartRepository());
    }

    @Test
    void addsItem() {
        assertEquals(1, service.add(item()).itemCount());
    }

    @Test
    void startsWithEmptyCart() {
        assertEquals(0, service.currentCart().itemCount());
    }
}
~~~

Each test gets a new instance, but that does not automatically isolate databases, files, static fields, system properties, or external services. State outside the instance still requires management.

### 6.2. PER_CLASS Allows Non-Static Callbacks

You can opt into a single shared instance for all tests in the class:

~~~java
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedContainerIntegrationTest {

    private TestContainer container;

    @BeforeAll
    void startContainer() {
        container = TestContainer.start();
        container.waitUntilReady();
    }

    @AfterAll
    void stopContainer() {
        if (container != null) {
            container.stop();
        }
    }
}
~~~

With PER_CLASS, @BeforeAll and @AfterAll can be instance methods because JUnit creates one instance for the class before invoking callbacks.

### 6.3. Benefits and Risks of PER_CLASS

Benefits:

- Can hold references to shared resources in instance fields.
- No need for static fields solely to share class resources.
- Can reduce instance creation and some setup overhead.
- Useful for managing a shared container or server.

Risks:

- Instance fields can retain state from prior tests.
- One test mutating a collection or mock can affect subsequent tests.
- Parallel execution can create races on shared fields or resources.
- Test order can inadvertently affect outcomes if state is not reset.

When using PER_CLASS, still reset mutable state in @BeforeEach and release per-test state in @AfterEach. Retain only resources that are genuinely shared and safe to share.

### 6.4. Choosing Lifecycle by Need

| Need | Typically suitable choice |
|---|---|
| Each test needs its own instance and state | PER_METHOD |
| Need non-static @BeforeAll/@AfterAll | PER_CLASS |
| Expensive class-level resource safe to share | PER_CLASS or static resource with PER_METHOD |
| Tests have many mutable instance fields | Usually prefer PER_METHOD |
| Tests run in parallel on the same instance | Use PER_CLASS only when state and resources are thread-safe |

Do not switch to PER_CLASS solely to remove the static keyword. Evaluate the impact on shared instances and parallel execution.

## 7. Ordering Across Superclasses, Subclasses, and Multiple Lifecycle Methods

JUnit Jupiter supports inheriting lifecycle methods. This is useful when a base test class provides common setup, but ordering must be understood to avoid broken cleanup.

### 7.1. Inheriting from a Superclass

Typically:

- @BeforeEach on the superclass runs before @BeforeEach on the subclass.
- @AfterEach on the subclass runs before @AfterEach on the superclass.
- @BeforeAll on the superclass runs before @BeforeAll on the subclass.
- @AfterAll on the subclass runs before @AfterAll on the superclass.

This means the subclass can prepare additional state after the base class establishes baseline state, and then clean up its own part before the base class releases shared state.

Example:

~~~java
abstract class BaseDatabaseTest {

    @BeforeEach
    void openDatabaseSession() {
        // Open per-test session
    }

    @AfterEach
    void closeDatabaseSession() {
        // Close session
    }
}

class CustomerRepositoryTest extends BaseDatabaseTest {

    @BeforeEach
    void createCustomerFixture() {
        // Create customer fixture
    }

    @AfterEach
    void removeCustomerFixture() {
        // Delete customer fixture
    }
}
~~~

During cleanup flow, the customer fixture is removed first, and only then is the superclass database session closed. This ensures cleanup can still use the session.

### 7.2. Multiple Methods with the Same Annotation in One Class

Do not rely on method naming order to sequence multiple @BeforeEach or multiple @AfterEach methods at the same level. JUnit has deterministic execution ordering rules, but that order is intentionally hard to infer from names or declaration order.

If two steps must happen in sequence, combine them into one lifecycle method or call a setup/cleanup helper with explicit ordering. This makes the flow clear to readers and avoids relying on internal framework ordering.

### 7.3. Overriding Lifecycle Methods

If a subclass overrides a lifecycle method, check whether the parent method is still invoked. In Java, normal method overriding can skip the superclass implementation if `super` is not called. Avoid overriding in a way that accidentally drops critical setup or cleanup from the base class.

Prefer distinct method names and responsibilities per class. If extensibility is needed, provide explicit protected helper methods instead of forcing subclasses to override lifecycle methods.

## 8. Handling Failures in the Lifecycle

Failures can occur in setup, the test body, or teardown. Reports must distinguish these failure types to avoid misdiagnosis.

### 8.1. Setup Failures

If @BeforeAll fails, JUnit cannot prepare the class as expected; tests in the class may be skipped or not executed under that lifecycle. @AfterAll should still be designed to handle partially initialized state when possible.

If @BeforeEach fails, the test body cannot be treated as having satisfied setup conditions. Subsequent setup steps may not run. Teardown must tolerate cases where only a subset of resources was created.

Record clearly:
- Which lifecycle method failed.
- Which setup steps completed.
- Which resources were created.
- Whether the test body started.
- Which cleanup ran and its outcome.

### 8.2. Test Body Failures

If an assertion or code inside the test throws an exception, cleanup must still execute according to the lifecycle. Do not allow a failed test's state to pollute subsequent runs.

For failures needing investigation, capture logs, traces, inputs, and resource IDs before cleanup deletes data. Failed namespaces can be retained under controlled retention policies.

### 8.3. Teardown Failures

Teardown can fail due to network issues, locks, timeouts, or already-deleted resources. Record cleanup errors separately and avoid masking test body failures.

Cleanup should be idempotent: if a resource no longer exists, handle it according to defined state rather than raising unnecessary secondary errors. For out-of-process resources, add a fallback cleanup job.

### 8.4. Using Informative Exceptions

Error messages should specify the related resource or lifecycle step, run ID, test ID, and correlation ID where available. Do not put tokens, passwords, or sensitive payloads into exception messages.

## 9. Parameter Injection and Extensions in the Lifecycle

JUnit Jupiter allows certain lifecycle methods to accept parameters provided by a ParameterResolver. Extensions can inject dependencies or manage cross-cutting behavior.

For example, JUnit can provide test context information through registered extensions. Built-in extensions support resources such as temporary directories.

~~~java
import org.junit.jupiter.api.io.TempDir;

class FileExportTest {

    @TempDir
    Path temporaryDirectory;

    @Test
    void writesExportFile() throws IOException {
        Path output = temporaryDirectory.resolve("report.csv");

        exportService().write(output);

        assertTrue(Files.exists(output));
    }
}
~~~

@TempDir lets JUnit manage a temporary directory according to its supported lifecycle. Whether it is declared as a field or parameter determines the directory scope; check the documentation of your JUnit version when a specific scope is needed.

### 9.1. When Should Extensions Be Used?

Extensions are appropriate when lifecycle behavior is shared across many test classes:

- Allocating and releasing resources.
- Recording metadata or test execution context.
- Supplying parameters.
- Integrating containers or test services.
- Enforcing logging and artifact capture policies.

Do not create an extension for every minor fixture. For a single simple class, @BeforeEach and @AfterEach are often easier to read. When logic repeats across modules with a clear contract, extensions reduce duplication.

### 9.2. Do Not Mix Extension and Lifecycle Method Responsibilities

Know who creates and who releases each resource. Avoid having both an extension and @AfterEach close the same resource without an ownership mechanism. Document each resource's provider and scope.

## 10. Nested Tests and Test Templates

JUnit Jupiter supports @Nested to group scenarios by context. Enclosing class lifecycle methods can participate in preparing nested class tests.

Example:

~~~java
class OrderServiceTest {

    private OrderService service;

    @BeforeEach
    void createService() {
        service = new OrderService();
    }

    @Nested
    class WhenOrderIsPaid {

        @BeforeEach
        void preparePaidOrder() {
            // Prepare paid state for this test group
        }

        @Test
        void allowsRefund() {
            // Verify refund
        }
    }
}
~~~

With nested tests, consider the lifecycle of both the enclosing class and nested class. @BeforeAll/@AfterAll inside nested tests have test instance lifecycle requirements; when class-level callbacks are needed in a nested class, configure PER_CLASS per JUnit Jupiter guidelines.

### 10.1. Parameterized and Repeated Tests

With @ParameterizedTest or @RepeatedTest, @BeforeEach and @AfterEach execute for each invocation. This gives each parameter set or repetition its own setup and cleanup.

If setup is heavy, consider a wider-scoped read-only shared fixture, while still creating mutable data individually per invocation.

### 10.2. Dynamic Tests Require Special Attention

With @TestFactory generating dynamic tests, @BeforeEach and @AfterEach lifecycle methods wrap the factory method call; they do not run separately for each dynamic test returned by the factory.

If each dynamic test needs separate setup/cleanup, implement preparation and release logic inside the dynamic test's executable or choose a more suitable test structure such as a parameterized test. This is a critical distinction when migrating dynamic datasets to JUnit Jupiter.

## 11. Parallel Execution and Resource Safety

JUnit Jupiter can run tests in parallel when configured. Lifecycle callbacks are still invoked per test invocation, but shared resources may be accessed concurrently by multiple tests.

### 11.1. Risks During Parallel Execution

- Two tests concurrently modifying static fields or PER_CLASS instance fields.
- Multiple tests sharing a non-thread-safe browser page or database session.
- @BeforeAll creating a shared server while concurrent tests mutate global configuration.
- @AfterEach deleting data still used by another test.
- One test changing system properties while another reads them.
- Multiple tests sharing the same account or namespace.

### 11.2. Control Measures

- Prefer dedicated resources per test or worker.
- Share read-only and immutable resources when safe.
- Scope namespaces by run ID/test ID.
- Use narrowly scoped locks or synchronization when sharing is unavoidable.
- Do not mutate global state without restoring it in cleanup.
- Verify thread safety of clients, drivers, and connection pools.
- Cap concurrency according to dependency capacity.

JUnit provides mechanisms to manage access to shared resources, such as @ResourceLock where appropriate. Lock declarations must accurately reflect the actual shared resource; locks that are too broad reduce parallelism, while locks that are too narrow fail to prevent races.

### 11.3. PER_CLASS Requires Extra Care

With PER_CLASS, tests share the same instance. When running in parallel, multiple methods may read or mutate fields simultaneously. Enable parallelism only when state is isolated, immutable, or thread-safe. Otherwise, use PER_METHOD or serialize groups sharing state.

## 12. Designing a Maintainable Test Class

An easy-to-understand class usually has clear boundaries:

- @BeforeAll prepares class-level dependencies.
- @BeforeEach creates per-invocation state.
- Test methods exercise the behavior under verification.
- @AfterEach cleans up per-invocation state.
- @AfterAll releases class-level dependencies.

Combined example:

~~~java
import org.junit.jupiter.api.*;

import static org.junit.jupiter.api.Assertions.*;

class CheckoutServiceTest {

    private static SharedCatalog catalog;
    private CheckoutRepository repository;
    private FakePaymentGateway gateway;
    private CheckoutService service;

    @BeforeAll
    static void startSharedCatalog() {
        catalog = SharedCatalog.loadVersion("catalog-v8");
        catalog.verifyReady();
    }

    @BeforeEach
    void prepareTest() {
        repository = new InMemoryCheckoutRepository();
        gateway = new FakePaymentGateway();
        service = new CheckoutService(repository, gateway, catalog);
    }

    @AfterEach
    void cleanTest() {
        if (repository != null) {
            repository.clear();
        }
        if (gateway != null) {
            gateway.reset();
        }
    }

    @AfterAll
    static void closeSharedCatalog() {
        if (catalog != null) {
            catalog.close();
            catalog = null;
        }
    }

    @Test
    void confirmsCheckoutWhenPaymentIsApproved() {
        gateway.setNextResult(PaymentResult.approved());

        CheckoutResult result = service.checkout(validRequest());

        assertEquals(CheckoutStatus.CONFIRMED, result.status());
    }
}
~~~

This example uses a shared read-only catalog, while creating a fresh repository and gateway for each test. In real systems, verify that shared resources are genuinely safe to share and cleanup does not impact other tests.

## 13. Common Mistakes

### 13.1. Using @BeforeAll for Shared Mutable Data

Multiple tests update a single record created at class level. Outcomes depend on execution order or scheduling. Create dedicated records per test or use read-only fixtures.

### 13.2. Using @BeforeEach to Start Very Heavy Resources

Each test spins up a container or server even though the whole class could share it. If a resource is safe to share, consider @BeforeAll and @AfterAll.

### 13.3. Skipping Cleanup Because the Test Finished

Database records, browsers, files, and containers may remain behind. Use @AfterEach/@AfterAll or resource-managing extensions, plus fallback cleanup for killed processes.

### 13.4. Using PER_CLASS Without Resetting Fields

One test adds elements to a collection and the next test reads them. Reset mutable state in @BeforeEach or switch back to PER_METHOD.

### 13.5. Relying on Ordering of Multiple Lifecycle Methods

Method names or declaration order should not serve as the mechanism controlling setup sequence. Combine ordered steps into one method or an explicitly ordered helper.

### 13.6. Teardown Cannot Handle Partial Setup

Setup fails before allocating all resources, yet teardown assumes every field is non-null. Check state and ownership before cleanup.

### 13.7. Using @AfterAll to Wipe All Data in the Environment

One class may run concurrently with other classes or pipelines. Cleanup should touch only the namespaces and resources owned by that class.

### 13.8. Confusing Dynamic Test Lifecycle

@BeforeEach does not run individually for each DynamicTest produced by @TestFactory. If per-case setup is needed, design the executable accordingly or choose parameterized tests.

## 14. Key Differences When Migrating from JUnit 4 to JUnit Jupiter

JUnit Jupiter's annotation names differ from JUnit 4's corresponding callbacks:

| Purpose | JUnit 4 | JUnit Jupiter |
|---|---|---|
| Before each test | @Before | @BeforeEach |
| After each test | @After | @AfterEach |
| Before class | @BeforeClass | @BeforeAll |
| After class | @AfterClass | @AfterAll |
| Test instance lifecycle | JUnit 4 runner model | PER_METHOD or PER_CLASS |

When migrating, do not merely rename annotations. Check:

- JUnit Jupiter creates a new instance for each test method by default.
- @BeforeAll/@AfterAll are static by default unless using PER_CLASS.
- Extension mechanisms differ from JUnit 4 Rules/Runners.
- Parameterized and dynamic tests have distinct lifecycle behaviors.
- Parallel execution and resource locking configurations must be reviewed.
- Assertions, assumptions, and extension APIs reside in different packages.

Do not mix JUnit 4 and JUnit Jupiter annotations in the same class without explicit intent and compatible configuration. A class running under a different engine may not execute callbacks as expected.

## 15. Tracking Lifecycle in CI/CD

Lifecycle callbacks are critical points for producing setup and cleanup evidence. Reports must distinguish the test body from resource preparation status.

Record:

- Test class and test method.
- Run ID, attempt ID, and worker ID.
- Lifecycle phase being executed.
- Resource ID or namespace.
- Start/end timestamps and duration.
- Setup result, test result, and teardown result.
- Relevant logs, traces, or artifacts.
- Any resources remaining after cleanup.

### 15.1. Distinguishing Statuses

| Status | Meaning |
|---|---|
| Setup failed | Failed to prepare prerequisites for the test body to run. |
| Test failed | Test body ran and an assertion or code failed. |
| Test passed, cleanup failed | Test behavior passed, but resources were not properly released. |
| Class setup failed | Class-level dependencies unready; tests in the class may not run. |
| Class cleanup failed | Shared resources were not released. |
| Aborted/skipped | Test was not executed per conditions or runner policy. |

Do not collapse everything into a single "pipeline failed" line. Categorization helps teams identify whether the issue lies in tests, fixtures, environment, or cleanup.

### 15.2. Timeouts and Cancellation

Lifecycle methods can hang as well. Set appropriate timeouts for container startup, data seeding, readiness checks, and cleanup. If a job is cancelled, callbacks may not finish; maintain out-of-process cleanup for leftover resources.

Do not set timeouts so short that normal setup gets flagged as failed. Base timeouts on measured durations and an appropriate percentile for the environment.

### 15.3. Capturing Evidence Before Cleanup

If a test fails, you may need to save screenshots, browser traces, database record IDs, or sanitized responses before @AfterEach closes resources. Establish a clear order between capture and cleanup, or use an extension managing failure capture.

Do not store tokens, passwords, or real personal data in artifacts. Evidence should be tagged with test ID and run ID so others can access it.

## 16. Lifecycle Review Checklist

### Scope and Annotation Selection

- [ ] Class-level work is placed in @BeforeAll/@AfterAll.
- [ ] Per-test state is placed in @BeforeEach/@AfterEach.
- [ ] PER_METHOD/PER_CLASS test instance lifecycle is chosen intentionally.
- [ ] @BeforeAll is not used to create unsafe shared mutable state.
- [ ] @AfterAll is not used to clean up resources outside ownership.

### Setup and Teardown

- [ ] Setup has readiness checks and timeouts.
- [ ] Tests can run independently without relying on prior tests.
- [ ] Teardown tolerates partial setup.
- [ ] Cleanup is idempotent and scoped by owner/namespace.
- [ ] Cleanup errors are recorded separately without masking the root error.
- [ ] Fallback cleanup exists if the process is killed.

### Inheritance and Test Types

- [ ] Superclass/subclass ordering is clearly understood.
- [ ] No reliance on implicit order across multiple same-level lifecycle methods.
- [ ] Nested tests have an appropriate lifecycle.
- [ ] Parameterized/repeated tests are accounted for per invocation.
- [ ] Dynamic tests do not assume @BeforeEach/@AfterEach runs per DynamicTest.

### CI/CD and Parallelism

- [ ] Shared resources are immutable or thread-safe.
- [ ] PER_CLASS does not share unintended mutable state.
- [ ] Locks and concurrency limits reflect real resources.
- [ ] Run/test/resource IDs are recorded in reports.
- [ ] Setup, test, and cleanup have distinct statuses.
- [ ] Artifacts are captured before resources close where needed.
- [ ] Secrets and sensitive data are redacted.

## Conclusion

@BeforeAll and @AfterAll manage resources or state shared across an entire test class. @BeforeEach and @AfterEach manage conditions dedicated to each test invocation. Choosing the right scope keeps tests independent, reduces duplicated setup, cleans up the right resources, and limits flaky tests.

In JUnit Jupiter, it is also necessary to understand the differences between PER_METHOD and PER_CLASS, lifecycle inheritance rules, parameterized/repeated tests, dynamic tests, and parallel execution. When setup, test body, and teardown are observed separately, given timeouts, and linked to run/test IDs, teams can pinpoint which phase failed and maintain a reliable test suite in CI/CD.
