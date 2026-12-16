# Extensions for Managing Resources and Capturing Evidence

In a JUnit test suite, many tests share preparation and cleanup operations such as launching a browser, creating an evidence directory, initializing clients, allocating test data, logging, or capturing screenshots on failure. If every test writes these operations manually, code becomes duplicated and inconsistent. If everything is placed into a superclass or static fields, resource lifecycles may drift out of sync with test lifecycles, especially during parallel execution or when a setup step fails.

JUnit 5 provides the **Extension Model** to plug behavior into test discovery and execution lifecycles. Extensions can prepare resources, inject parameters into tests, observe outcomes, collect evidence, and release resources at the exact right scope. Combining `ExtensionContext.Store` with appropriate callbacks lets teams build a shared mechanism while keeping clear resource ownership and guaranteed cleanup.

## 1. What Problem Does the Extension Model Solve?

An extension is a component integrating with JUnit Platform/Jupiter via extension interfaces. Instead of forcing tests to inherit from a base class, teams can register one or more extensions to attach behavior to individual test classes, methods, or suites.

An extension can handle responsibilities such as:

- Creating and managing resources like browsers, HTTP clients, database containers, or temporary directories.
- Providing fixtures or shared objects via parameter injection.
- Recording test statuses and run metadata.
- Capturing screenshots, browser console logs, network logs, or application logs when a test fails.
- Performing cleanup and recording cleanup status in reports.
- Applying execution conditions, tags, or environment-based configuration.

Each extension should focus on a single explainable responsibility. For instance, `BrowserExtension` owns browser sessions; `EvidenceExtension` collects artifacts; `DatabaseExtension` manages database fixtures. Extensions can coordinate via shared fixtures or services, while avoiding a monolithic extension that starts every service, decides test outcomes, and manages reporting and cleanup all at once.

## 2. Core Callbacks in the JUnit Jupiter Lifecycle

Jupiter exposes callbacks allowing extensions to participate at specific moments. Picking the right callback is critical because evidence must be captured before the resource being photographed or read is closed.

| Extension interface | When invoked | Suitable responsibilities |
| --- | --- | --- |
| `BeforeAllCallback` | Before tests in the class/container | Start server or class-shared resources |
| `BeforeEachCallback` | Before user `@BeforeEach` methods | Create per-test fixtures |
| `BeforeTestExecutionCallback` | After `@BeforeEach`, right before test method | Record start timestamp or enable tracing |
| `AfterTestExecutionCallback` | Immediately after test method, before `@AfterEach` | Inspect execution exception and capture screenshot/logs on failure |
| `AfterEachCallback` | After user `@AfterEach` methods | Complete additional teardown or record cleanup |
| `AfterAllCallback` | After tests in the class/container | Stop server or class-shared resources |
| `TestExecutionExceptionHandler` | When a test method throws an exception | Catch test method error, capture evidence, then rethrow original error |
| `LifecycleMethodExecutionExceptionHandler` | When a user lifecycle method throws an exception | Record errors in `@BeforeAll`, `@BeforeEach`, `@AfterEach`, or `@AfterAll` |
| `ParameterResolver` | When Jupiter needs to supply a constructor/method argument | Inject fixtures or resource contexts into tests |
| `TestWatcher` | When Jupiter notifies test outcomes | Record success, failure, aborted, or disabled status |

The typical callback sequence around a test method is:

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant E as Extension
    participant U as User lifecycle/test
    J->>E: BeforeEachCallback
    J->>U: @BeforeEach
    J->>E: BeforeTestExecutionCallback
    J->>U: @Test method
    J->>E: AfterTestExecutionCallback
    J->>U: @AfterEach
    J->>E: AfterEachCallback
    J->>E: TestWatcher result notification
```

The diagram shows common checkpoints around a test method; ordering across multiple extensions depends on registration order and Jupiter rules. Crucially, `AfterTestExecutionCallback` runs before user `@AfterEach`, so browsers or clients are usually still open for capturing evidence. `TestWatcher` is well-suited for recording final outcomes, but should not be the sole place capturing screenshots if resources have already been torn down before it is called.

## 3. Choosing Callbacks Based on Which Failures Need Capture

Not all failures occur inside the test method. Errors can happen while creating fixtures, running `@BeforeEach`, executing the test, running `@AfterEach`, or closing resources. Extensions must distinguish these stages so evidence is not missed.

| Failure stage | Suitable callback or mechanism | Notes |
| --- | --- | --- |
| Extension fails preparing resources | Catch error directly inside setup callback | Record partially created resources and reclaim them |
| User `@BeforeEach` fails | `LifecycleMethodExecutionExceptionHandler` | Test method may not have run; still record setup status |
| Test method fails | `TestExecutionExceptionHandler` or `AfterTestExecutionCallback` | Capture before teardown while browser/session is still alive |
| User `@AfterEach` fails | `LifecycleMethodExecutionExceptionHandler` | Resources may already be altered; save logs and cleanup error |
| Closing resource fails | `AutoCloseable`/`CloseableResource` and cleanup tracking | Do not swallow close errors; attempt to close remaining resources |
| Test finishes successfully or aborts | `TestWatcher` | Record aggregated outcome and final status |

For test methods, `ExtensionContext.getExecutionException()` inside `AfterTestExecutionCallback` lets you inspect the exception recorded during execution. This is convenient for capturing evidence on failure. If you need to handle the exception directly and rethrow the original error, `TestExecutionExceptionHandler` can be used.

A test may fail in `@BeforeEach` before `AfterTestExecutionCallback` is ever invoked. Therefore, if setup also requires evidence, handle failures directly inside the extension callback or implement `LifecycleMethodExecutionExceptionHandler` for relevant lifecycle methods.

## 4. Storing Resources in ExtensionContext.Store

`ExtensionContext.Store` is the proper place to store state tied to a JUnit context. Each context can hold its own store; extensions use a `Namespace` to avoid key collisions with other extensions.

The Store can hold fixtures, resource managers, metadata, or artifact collectors. When a context ends, resources registered with the Store's closeable mechanism are closed automatically. In JUnit 5 versions supporting `ExtensionContext.Store.CloseableResource`, you can implement this interface; check your version's API to choose `AutoCloseable` if supported.

Basic structure example:

```java
final class TestResources implements ExtensionContext.Store.CloseableResource {
    private final Path evidenceDirectory;
    private final WebDriver driver;

    TestResources(Path evidenceDirectory, WebDriver driver) {
        this.evidenceDirectory = evidenceDirectory;
        this.driver = driver;
    }

    Path evidenceDirectory() {
        return evidenceDirectory;
    }

    WebDriver driver() {
        return driver;
    }

    @Override
    public void close() throws Throwable {
        // Close browser and clean up directory in defined order.
    }
}
```

Extension retrieving resources from the Store:

```java
private static final ExtensionContext.Namespace NAMESPACE =
    ExtensionContext.Namespace.create(EvidenceExtension.class);

private static final String RESOURCES_KEY = "test-resources";

private TestResources resourcesFor(ExtensionContext context) {
    return context.getStore(NAMESPACE).getOrComputeIfAbsent(
        RESOURCES_KEY,
        key -> createTestResources(context),
        TestResources.class
    );
}
```

`getOrComputeIfAbsent` creates one fixture within the store scope when absent and reuses it within that context. Avoid global static maps for storing browsers or test data, as they easily cause state leakage across tests and collisions under parallel execution.

### Choosing the Right Store Scope

The Store belongs to whichever `ExtensionContext` the extension receives. Retrieving the store from a test method context gives resources a method-level lifecycle. Retrieving it from a class/container context allows sharing across tests in the class. The root store has an even broader scope and requires extreme care.

| Scope | Resource examples | Risks to control |
| --- | --- | --- |
| Test method | Browser session, evidence directory, per-test data | Per-test setup/cleanup may add runtime overhead |
| Test class/container | Embedded server or shared container | Tests may mutate shared state |
| Root/session | Session-wide registry or shared service | Easy to hold resources too long and leak across suites |

Pick the smallest scope that satisfies requirements. If using class-scoped resources, keep baseline state immutable or reset it before each test. Stateful resources such as browser sessions or logged-in users usually fit method scope better.

## 5. Building an Extension for Resource Management and Evidence Capture

A practical extension can combine `BeforeEachCallback`, `AfterTestExecutionCallback`, and `ParameterResolver`. It creates `TestResources` before each test, supplies resources to the test method, and captures evidence if the test method fails.

Skeleton example:

```java
public final class EvidenceExtension implements
        BeforeEachCallback,
        AfterTestExecutionCallback,
        ParameterResolver {

    private static final ExtensionContext.Namespace NAMESPACE =
        ExtensionContext.Namespace.create(EvidenceExtension.class);
    private static final String KEY = "resources";

    @Override
    public void beforeEach(ExtensionContext context) {
        resourcesFor(context);
    }

    @Override
    public void afterTestExecution(ExtensionContext context) throws Exception {
        Optional<Throwable> failure = context.getExecutionException();
        if (failure.isPresent()) {
            try {
                resourcesFor(context).captureFailureEvidence(context, failure.get());
            } catch (Exception evidenceError) {
                failure.get().addSuppressed(evidenceError);
            }
        }
    }

    @Override
    public boolean supportsParameter(
            ParameterContext parameterContext,
            ExtensionContext extensionContext) {
        return parameterContext.getParameter().getType() == TestResources.class;
    }

    @Override
    public Object resolveParameter(
            ParameterContext parameterContext,
            ExtensionContext extensionContext) {
        return resourcesFor(extensionContext);
    }

    private TestResources resourcesFor(ExtensionContext context) {
        return context.getStore(NAMESPACE).getOrComputeIfAbsent(
            KEY,
            key -> createTestResources(context),
            TestResources.class
        );
    }

    private TestResources createTestResources(ExtensionContext context) {
        // Create artifact directory, browser/client, and metadata for current test.
        return TestResources.create(context);
    }
}
```

This is an illustrative skeleton; `TestResources.create()` and `captureFailureEvidence()` are project-specific implementations. `TestResources` must implement a closeable mechanism compatible with your JUnit version so the Store releases it when the context ends.

Test using the extension:

```java
@ExtendWith(EvidenceExtension.class)
class CheckoutTest {

    @Test
    void showsPaidOrderAfterSuccessfulCallback(TestResources resources) {
        resources.checkoutClient().completePayment();
        assertEquals("PAID", resources.checkoutClient().orderStatus());
    }
}
```

Because the extension creates the fixture in `BeforeEachCallback`, the `TestResources` parameter can be resolved for the test method. When the test method ends with an exception, `AfterTestExecutionCallback` inspects the exception and captures evidence before user `@AfterEach` methods and final teardown close the browser.

## 6. Capturing Screenshots, Logs, and Metadata from Extensions

An evidence collector should capture artifacts with diagnostic value and link them to test identifiers. Avoid producing bare image files lacking environment, timing, and failure details.

An evidence bundle might include:

- Screenshot at the failure state.
- Browser console logs and redacted network trace/HAR.
- Application logs or logs from services called by the test.
- Video if the failure depends on interaction sequences or timing.
- Timestamp, timezone, run ID, test ID, and build ID.
- Browser/device, runtime version, and environment.
- Exception type, message, and stack trace.
- Correlation ID, request ID, or event ID where available.

Example artifact layout:

```text
test-artifacts/
  run-2026-12-11-042/
    CheckoutTest_showsPaidOrderAfterSuccessfulCallback/
      metadata.json
      failure.png
      browser-console.log
      network-redacted.har
      application.log
```

Filenames must be stable and avoid special characters from display names. Construct folder names from run ID, class, method, and a unique key, while keeping the full display name in metadata. During parallel execution, each test must have its own directory so artifacts never overwrite one another.

### Decoupling the Collector Interface from Specific Tools

Define an abstraction such as `EvidenceCollector` or `EvidenceSource` so the extension does not depend directly on Selenium, Playwright, Appium, or a specific logger. Tool-specific adapters handle grabbing screenshots, console logs, or traces. This lets you swap tools without rewriting lifecycle logic or metadata persistence.

## 7. Catching Test Failures Without Masking the Original Exception

When a test method fails, capturing evidence can fail too—for example, the browser crashed so a screenshot cannot be taken, or the artifact directory is unwritable. If an exception from the collector replaces the original assertion exception, teams lose the real defect root cause.

Handling principles:

1. Keep the test exception as the primary failure.
2. Attempt to collect each evidence type independently; a screenshot failure must not block saving logs.
3. If the collector fails, attach that error as a suppressed exception or record it in cleanup/evidence failure metadata.
4. Continue cleaning up remaining resources.
5. Report clearly which artifacts succeeded and which failed.

In the `AfterTestExecutionCallback` example above, if `captureFailureEvidence()` throws an exception, that error is attached to the original exception. In production implementations, collectors should break capture into small steps and handle errors per source so logs are still saved when screenshots are unavailable.

If capturing test method exceptions directly, `TestExecutionExceptionHandler` can also capture evidence and rethrow the original `Throwable`. Avoid performing full capture in both a handler and a callback without deduplication, as that creates duplicate files and slows down tests.

## 8. Capturing Failures in Lifecycle Methods

A test can fail before the test method starts—for instance, user `@BeforeEach` fails to seed data or `@AfterEach` fails to delete a fixture. `AfterTestExecutionCallback` wraps only the test method body, so it does not cover all lifecycle errors.

`LifecycleMethodExecutionExceptionHandler` allows extensions to handle exceptions thrown from user-defined lifecycle methods. Use it to record the lifecycle phase name, exception, and context metadata. If resources were already created earlier, the extension can attempt to capture available logs or state.

Do not assume the browser is still open when `@AfterEach` fails. User teardown may have closed the browser before throwing. In that case, prioritize saving the exception, existing logs, and resource state; collectors must handle unavailable screenshots gracefully.

Errors inside extension callbacks themselves must also be handled directly inside the extension. User lifecycle exception handlers do not automatically turn internal extension errors into recoverable failures.

## 9. Using ParameterResolver to Supply Fixtures to Tests

`ParameterResolver` lets tests receive resources via constructor or method parameters rather than accessing static fields. This makes test dependencies explicit and keeps fixtures extension-managed.

Example:

```java
@ExtendWith(EvidenceExtension.class)
class UserProfileTest {

    @Test
    void displaysProfile(TestResources resources) {
        resources.userClient().openProfile();
        assertTrue(resources.page().contains("Profile"));
    }
}
```

Resolvers must check parameter types accurately and support only types the extension genuinely owns. If multiple extensions support the same parameter type, resolver conflicts occur; use dedicated fixture types, qualifiers/annotations, or clear registration rules to prevent ambiguity.

Do not inject a sprawling service locator carrying every system dependency into every test. Supply only the resources needed so each test reflects its true dependencies.

## 10. Registering Extensions

Jupiter supports several ways to register extensions. Choose based on usage scope and configurability.

### Registering on a Class with `@ExtendWith`

```java
@ExtendWith(EvidenceExtension.class)
class PaymentTest {
    // Tests
}
```

This is explicit when a class needs a specific extension. Multiple extensions can be listed in the annotation or grouped via a project-defined composed annotation to standardize extension sets.

### Registering with `@RegisterExtension`

```java
@RegisterExtension
static final EvidenceExtension evidence = new EvidenceExtension();
```

`@RegisterExtension` is useful when instantiating an extension with specific configuration. Static fields register at class scope and can participate in class-level callbacks; instance fields register after the test instance is created and participate in corresponding callbacks. Review Jupiter's rules regarding ordering and supported callbacks for each field declaration kind.

### Automatic Registration via ServiceLoader

JUnit Jupiter supports extension auto-detection when enabled by configuration and declared via `ServiceLoader`. This fits project-wide shared extensions, though it makes test behavior less visible in source files. Enable it only when the team has clear policies on global extensions, versioning, and impact across all tests.

Prefer explicit registration for heavy-impact extensions such as container startup, evidence recording, or execution condition overrides. When global extensions are enabled, document where they run, what resources they allocate, and how to disable them for diagnostics.

## 11. Distinguishing Resource Scope from Test Instance Lifecycle

JUnit has test instance lifecycles such as `PER_METHOD` and `PER_CLASS`. This governs how JUnit creates instances of the test class; it is not directly synonymous with `ExtensionContext.Store` scope.

| Concept | What it controls | Example |
| --- | --- | --- |
| Test instance lifecycle | When test class instances are created | One instance per method or one instance per class |
| ExtensionContext.Store scope | Which context extension state lives in | Per-method resource or shared across class context |
| Resource lifecycle | When real resources are opened and closed | Browser session, server, connection, evidence directory |

Do not assume `PER_CLASS` automatically shares all resources safely. Extensions still need to select the proper store context and manage synchronization if tests run in parallel. Likewise, `PER_METHOD` does not automatically reset external database or browser fixtures.

## 12. Parallel Execution and Ensuring Thread Safety

When parallel execution is enabled, multiple tests may run concurrently. Extensions must not hold per-test mutable state in static fields.

Principles to apply:

- Store resources in the `ExtensionContext.Store` of the appropriate test/container.
- Use a dedicated namespace for the extension and meaningful keys.
- Create separate artifact directories per test invocation.
- Do not share browser sessions or mutable data across tests without synchronization.
- If the extension instance itself holds state, ensure thread safety or instantiate it per appropriate scope.
- Never maintain a global resource list and close all of them when one test finishes.
- When using class-scoped resources, specify which tests may access them and how state resets.

For parameterized tests, each invocation may need its own artifact path. Use the context's display name or unique ID to differentiate invocations; sanitize invalid characters before creating filenames. Avoid relying solely on temporary indices if invocation order can vary.

## 13. Managing Cleanup with Store and AutoCloseable

The Store can close resources automatically when the context ends if the resource implements a closeable interface supported by JUnit. This ensures cleanup still runs when a test throws an exception.

For example, `TestResources.close()` should:

1. Close child resources before parent resources.
2. Attempt to close every resource even if one close call fails.
3. Retain the first exception and attach subsequent close errors as suppressed exceptions.
4. Log resource ID, test ID, and run ID if cleanup does not complete.
5. Enforce timeouts or wait limits on browsers, processes, and containers.

Do not call `close()` manually in `AfterEachCallback` while also letting the Store close the same object automatically, unless the class is designed to be idempotent with explicit closed-state tracking. Double-closing can raise errors or mask ownership bugs.

If an extension needs deterministic cleanup ordering across resources, wrap them in a composite `TestResources` and control order inside a single `close()` method. This is clearer than relying on unspecified ordering among separate objects in the Store.

## 14. Structuring the Evidence Collector into Small Components

An evidence collector should be extensible across tools and artifact types. A simple design may include:

| Component | Responsibility |
| --- | --- |
| `EvidenceExtension` | Participates in JUnit lifecycle, decides when to collect |
| `TestResources` | Owns browser/client/temp directory and closes them |
| `EvidenceCollector` | Coordinates artifact collection |
| `ScreenshotSource` | Captures screenshots from browser or device |
| `LogSource` | Collects console, application, or runner logs |
| `EvidenceManifestWriter` | Writes metadata, timestamps, and artifact links |
| `ArtifactStore` | Persists files to directories or target storage systems |

Illustrative interface:

```java
interface EvidenceCollector {
    void captureFailure(
        ExtensionContext context,
        TestResources resources,
        Throwable failure
    ) throws Exception;
}
```

The collector can invoke multiple independent sources. If screenshot capture fails due to a browser crash, it can still save application logs and metadata. Each artifact should be recorded in the manifest with type, path, timestamp, and capture status.

## 15. Protecting Sensitive Information in Evidence

Because extensions capture data automatically, they may record more data than testers intend. Screenshots, HARs, console logs, or application logs can contain cookies, tokens, personal information, and business payloads.

Before saving or attaching artifacts:

- Use synthetic accounts and synthetic test data.
- Mask or strip tokens, cookies, passwords, OTPs, and auth headers.
- Limit logging to levels required for diagnostics.
- Store artifacts only in locations with appropriate access controls.
- Distinguish raw captures from redacted copies.
- Enforce retention policies and avoid keeping artifacts indefinitely.
- Never put secrets into filenames, metadata, or exception messages.

If policy prohibits storing sensitive data, configure capture sources to scrub data before writing files. Post-write redaction is no substitute for preventing sensitive data from entering the artifact store.

## 16. Complete Flow Example: Capturing Evidence When Checkout Fails

Suppose `CheckoutTest` opens the checkout page, creates an order, and asserts status `PAID`. The extension creates a browser session and artifact directory before the test; if the assertion fails, it captures a screenshot and console logs; afterward, the Store closes the browser and cleans up resources.

```mermaid
flowchart TD
    A[JUnit starts test context] --> B[BeforeEachCallback creates resources]
    B --> C[Store owns TestResources]
    C --> D[ParameterResolver injects fixture]
    D --> E[Test method executes]
    E --> F{Test exception?}
    F -->|Yes| G[AfterTestExecution captures screenshot and logs]
    F -->|No| H[Record successful outcome]
    G --> I[Write evidence manifest]
    H --> J[Close context]
    I --> J
    J --> K[Store closes resources]
    K --> L[TestWatcher/report records final status]
```

Operational sequence:

1. `BeforeEachCallback` creates a dedicated artifact directory and browser session.
2. The extension stores `TestResources` in the test context Store.
3. `ParameterResolver` supplies `TestResources` to the test method.
4. The test executes checkout and assertions.
5. If the test fails, `AfterTestExecutionCallback` reads the execution exception and asks the collector to capture a screenshot, console logs, and metadata.
6. The collector writes a manifest with test ID, run ID, build, environment, timestamp, and artifact list.
7. When the context ends, the Store closes `TestResources`; the browser quits and temporary directories are cleaned per policy.
8. `TestWatcher` writes final status and evidence paths into the report.

If screenshot capture fails, the collector still attempts to save logs. If closing the browser fails, the cleanup error is recorded without losing the original assertion exception. If `@BeforeEach` fails prior to the test method, the extension must handle lifecycle failures separately since test-method-specific post-callbacks may not execute.

## 17. Common Pitfalls

| Pitfall | Consequence | How to prevent |
| --- | --- | --- |
| Taking screenshots in `TestWatcher` after resources closed | Browser is gone, no image captured | Capture in `AfterTestExecutionCallback` or appropriate exception handler |
| Storing resources in static fields | Parallel tests share or prematurely close resources | Use context-scoped Store |
| Using root store for per-test resources | Resources live too long and state leaks | Choose method or class scope matching intent |
| Closing manually and also letting Store close | Double close or teardown errors | Assign one owner and one close mechanism |
| Collector throws exception replacing test exception | Original failure root cause is lost | Keep original exception, attach capture error as suppressed |
| Handling errors only in test methods | Setup/teardown failures lack coverage | Handle lifecycle method exceptions separately |
| One extension managing everything | Hard to maintain and hard to test the extension | Separate resource manager, collector, and artifact writer |
| Not separating artifact paths per invocation | Parallel tests overwrite evidence | Use unique ID/run ID per test invocation |
| Storing unredacted HARs or screenshots | Risks exposing credentials and personal data | Inspect and redact per policy before sharing |
| Assuming dynamic tests share `@Test` lifecycle | Setup/teardown may not run per dynamic node | Design scopes suited for factories/containers and verify Jupiter rules |

## 18. Checklist for Designing Resource and Evidence Extensions

Before using an extension in a suite, confirm:

- [ ] The extension has a clear responsibility and scope.
- [ ] Callbacks match the exact timing of setup, test execution, evidence capture, and teardown.
- [ ] Resources are stored in the proper context's Store with a dedicated namespace.
- [ ] Method, class, or root scope matches actual resource lifetime.
- [ ] Resources use an automatic close mechanism compatible with the JUnit version.
- [ ] Cleanup closes in dependency order and continues when one close step fails.
- [ ] Evidence capture exceptions never mask the original test exception.
- [ ] Failures inside `@BeforeEach`/`@AfterEach` are handled separately where needed.
- [ ] `ParameterResolver` supports only parameter types owned by the extension.
- [ ] Parallel tests do not share uncontrolled mutable resources.
- [ ] Artifacts are tagged with test ID, run ID, timestamp, build, and environment.
- [ ] Evidence is redacted and stored under access-control and retention policies.
- [ ] Dedicated tests verify the extension itself: setup failure, test failure, capture failure, cleanup failure, and parallel execution.

The JUnit Extension Model brings resource management and evidence capture cleanly into the test lifecycle. `ExtensionContext.Store` scopes resources explicitly, callbacks determine when to prepare or observe, `ParameterResolver` supplies fixtures to tests, and closeable mechanisms ensure cleanup when contexts end. When extensions preserve original exceptions, cover lifecycle failures, and split collectors into small components, test suites produce consistent evidence while remaining safe under parallel CI/CD execution.
