# Managing the Mockito Lifecycle and Resetting Interaction State

In unit tests, Mockito helps replace external dependencies of the object under test with mocks or spies. Mocks allow tests to define responses and verify how the object invokes its dependencies. However, a mock does not just hold stubbed return values. It also stores invocation history, stubbing rules, and behavior configuration. If these states are shared or not managed with the proper lifecycle, tests can become order-dependent and produce unstable results.

JUnit Jupiter and Mockito provide mechanisms to initialize, use, and release mocks per test. `MockitoExtension` integrates directly with the JUnit Jupiter lifecycle. `MockitoAnnotations.openMocks` is an option when annotations must be initialized manually. When interaction state needs to be cleared, Mockito provides both `clearInvocations` and `reset`; these two APIs have different effects and should not be used interchangeably without care.

The operating principle is that each test should own its own mock state, declare the stubbing needed for that test's scenario, execute the action, verify the necessary interactions, and then end the lifecycle. Resetting should only be used when there is a concrete reason and a clear understanding of what it erases.

## Learning Outcomes

After this lesson, learners can:

- Explain the types of state that Mockito stores on a mock.
- Manage the mock lifecycle using `MockitoExtension` or `openMocks`.
- Distinguish between mocks, spies, stubbing, and verification.
- Distinguish `clearInvocations` from `reset`.
- Choose how to reset interaction history while preserving stubbing when needed.
- Manage static mocks and scoped resources with try-with-resources.
- Avoid sharing mocks across tests and troubleshoot state leakage in CI.

## 1. What state does a mock hold?

A Mockito mock can store several kinds of information:

- **Stubbing:** rules dictating what the mock returns or which exception it throws when receiving a matching call.
- **Invocation history:** history of methods called, along with arguments and call order.
- **Mock configuration:** mock type, default answer, extra interfaces, name, and related settings.
- **Verification state:** information supporting verification that calls occurred.

Example:

~~~java
when(repository.findById("ORD-100"))
    .thenReturn(Optional.of(order));

service.loadOrder("ORD-100");

verify(repository).findById("ORD-100");
~~~

The `when(...).thenReturn(...)` statement creates stubbing. When the service calls `repository`, Mockito records the invocation and returns the configured `order`. The `verify(...)` statement checks whether the corresponding invocation occurred.

Resetting a mock can affect one or more of the state types above. Therefore, before calling a reset API, determine whether the goal is to clear interaction history, change stubbing, or end the entire lifecycle of the mock.

## 2. Mock lifecycle within a test

A test using Mockito typically goes through these phases:

1. **Initialization:** create mocks, spies, and captors for the current test.
2. **Stubbing:** declare responses needed for the scenario.
3. **Execution:** invoke the method on the object under test.
4. **Verification:** verify important calls and outcomes.
5. **Teardown:** release scoped resources and let the next test start with its own state.

Example:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {

    @Mock
    OrderRepository repository;

    @Mock
    PaymentGateway paymentGateway;

    @InjectMocks
    OrderService service;

    @Test
    void chargesPaymentForExistingOrder() {
        Order order = new Order("ORD-100");
        when(repository.findById("ORD-100"))
            .thenReturn(Optional.of(order));
        when(paymentGateway.charge(order))
            .thenReturn(PaymentResult.approved());

        PaymentResult result = service.pay("ORD-100");

        assertTrue(result.isApproved());
        verify(repository).findById("ORD-100");
        verify(paymentGateway).charge(order);
    }
}
~~~

This is an illustrative example; `Order`, `OrderService`, and `PaymentResult` represent application data types. Each test should define the stubbing that its own scenario requires rather than relying on a mock configured by another test.

### 2.1. `MockitoExtension` integrates with JUnit Jupiter

`MockitoExtension` is registered via `@ExtendWith(MockitoExtension.class)`. The extension initializes annotated fields such as `@Mock`, `@Spy`, and `@Captor`, and supports `@InjectMocks` within the test lifecycle. It also manages the Mockito session and strict stubbing to detect certain unused or inconsistent configurations.

~~~java
@ExtendWith(MockitoExtension.class)
class CustomerServiceTest {

    @Mock
    CustomerRepository repository;

    @InjectMocks
    CustomerService service;

    @Test
    void returnsCustomerWhenFound() {
        Customer customer = new Customer("C-20");
        when(repository.find("C-20")).thenReturn(customer);

        Customer actual = service.get("C-20");

        assertEquals(customer, actual);
        verify(repository).find("C-20");
    }
}
~~~

With this approach, there is no need to call `MockitoAnnotations.openMocks` manually. Do not both use `MockitoExtension` and manually re-initialize the same annotations with `openMocks` in a single test class, as duplicate initialization makes the lifecycle confusing and can unexpectedly replace mock fields.

### 2.2. `@InjectMocks` is not a dependency injection container

`@InjectMocks` asks Mockito to create or use an instance of the class under test and attempt to inject declared mocks and spies into matching dependencies. Mockito may try constructor injection, setter/property injection, or field injection according to the framework's rules.

This annotation is convenient for classes with straightforward dependencies, but it does not replace the application's DI container. If injection is ambiguous, there are undeclared dependencies, or a constructor has multiple candidates, instantiate the object directly in the test:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {

    @Mock
    OrderRepository repository;

    @Mock
    PaymentGateway paymentGateway;

    @Test
    void createsServiceWithExplicitDependencies() {
        OrderService service =
            new OrderService(repository, paymentGateway);

        // Configure stubs, call service and verify behavior.
    }
}
~~~

Explicit instantiation makes test dependencies easier to read and reduces confusion about what Mockito injected.

### 2.3. Strict stubbing

`MockitoExtension` uses strict stubbing by default. This mechanism helps detect unused stubbing and certain argument mismatch configurations. That is useful because a misconfigured stub can let a test still run without testing the scenario the author intended.

If a stub genuinely needs to be shared even though not every test calls it, that specific stub can be marked lenient:

~~~java
lenient()
    .when(repository.findDefaultCustomer())
    .thenReturn(defaultCustomer);
~~~

Only use `lenient` for a specific stub with a clear reason. Do not switch an entire test class to lenient mode to hide unused stubs; place stubbing close to the test that uses it whenever possible.

## 3. Initializing and releasing annotations with `openMocks`

When not using `MockitoExtension`, annotations can be initialized with `MockitoAnnotations.openMocks(this)`. This method returns an `AutoCloseable`; it must be closed when the test finishes to release scoped resources managed by Mockito.

~~~java
class LegacyServiceTest {

    @Mock
    LegacyRepository repository;

    @InjectMocks
    LegacyService service;

    private AutoCloseable mocks;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        mocks.close();
    }

    @Test
    void loadsRecord() {
        // Arrange, act and assert.
    }
}
~~~

Do not use `openMocks` and skip calling `close`. Failing to close it can leave behind resources or scoped mocks that needed to be released. In new tests, `MockitoExtension` is generally simpler and requires less manual lifecycle code.

Do not call `initMocks` in new code. That API was replaced by `openMocks` because `openMocks` allows explicit lifecycle closing.

### 3.1. Choosing an initialization mechanism

| Mechanism | When suitable | Lifecycle responsibility |
|---|---|---|
| `MockitoExtension` | Tests using JUnit Jupiter | The extension initializes and manages the Mockito session |
| `openMocks` | Not using an extension or needing manual control over initialization | The author must close the `AutoCloseable` |
| `MockitoSession` | Custom integration with a test lifecycle or another framework | The author must finish the session properly |

For standard JUnit Jupiter tests, prefer `MockitoExtension`. Use `openMocks` when there is a specific compatibility or integration reason; do not mix multiple initialization mechanisms in the same test class.

## 4. Distinguishing `clearInvocations` and `reset`

This is an important distinction when interaction state needs to be reset.

### 4.1. `clearInvocations`: clears call history

`Mockito.clearInvocations(mock)` clears the invocation history of the passed mock while keeping stubbing intact. Afterward, the mock still returns the previously configured values.

~~~java
when(repository.find("C-20")).thenReturn(customer);

service.load("C-20");
verify(repository).find("C-20");

clearInvocations(repository);

service.load("C-20");
verify(repository).find("C-20");
~~~

In the example, the second `verify` only observes calls made after the history was cleared. The `find("C-20")` stub remains active.

`clearInvocations` is appropriate when a test has multiple phases and needs to verify interactions for each phase separately. However, frequent use can make tests harder to follow because prior call history is excluded from subsequent verification steps.

### 4.2. `reset`: clears stubbing and interaction history

`Mockito.reset(mock)` returns the mock to a state with no stubbing and no prior invocation history. The mock remains the same instance and keeps its basic mock configuration, but declared return rules are erased.

~~~java
when(repository.find("C-20")).thenReturn(customer);
service.load("C-20");

reset(repository);

when(repository.find("C-30")).thenReturn(anotherCustomer);
service.load("C-30");

verify(repository).find("C-30");
~~~

After `reset`, the stub for `C-20` no longer exists. The test must redeclare any stubs it needs. `reset` has a broader impact than `clearInvocations` and is usually unnecessary if each test already has its own mocks.

### 4.3. Comparison table

| API | Clears call history | Clears stubbing | When to use |
|---|---:|---:|---|
| `clearInvocations(mock)` | Yes | No | Need to verify a new phase while keeping existing stubbed responses |
| `reset(mock)` | Yes | Yes | Genuinely need to reconfigure the current mock from scratch |
| End lifecycle and create new mock | Yes, via new instance | Yes, via new instance | Want test isolation or to end a scenario |

For most unit tests, the best choice is creating fresh mocks for each test. `clearInvocations` and `reset` are tools for specific situations, not mandatory operations after every test.

## 5. When should interaction history be reset?

A test may have consecutive phases and need to verify each phase. For example, a service loads initial data and then refreshes data after an action. The test wants to confirm the call count in the refresh phase without counting earlier calls.

~~~java
when(repository.load()).thenReturn(data);

service.initialize();
verify(repository).load();

clearInvocations(repository);

service.refresh();
verify(repository).load();
~~~

Here, the stubbing is shared across both phases; only the interaction history is segmented. Still, if the two phases can be tested independently, splitting them into two tests is usually easier to understand and maintain.

### 5.1. Do not clear history before verifying

If `clearInvocations` is called before recording or verifying required interactions, the test loses evidence of those calls. The right order is:

1. Execute the phase.
2. Verify required interactions.
3. Clear invocation history if segmentation is genuinely needed.
4. Execute the next phase.
5. Verify interactions of the new phase.

Do not use `clearInvocations` to make `verifyNoMoreInteractions` pass when the mock has received unexpected calls. Verify the important interactions first and investigate extra calls.

### 5.2. Do not use `reset` to hide unused stubbing

Strict stubbing helps detect unused stubs. If a test ends with `reset` before the framework checks stubbing, the team may lose signals about redundant configuration. Fix the stub or place it in the test that actually needs it instead of calling `reset` to suppress warnings.

## 6. Mocks, spies, and the effect of stubbing

A mock is a fake object that does not run the real logic of the mocked class unless configured with a specific answer. A spy is created from a real object, and unstubbed methods execute real behavior on the spy instance. Mockito does not guarantee that a spy continues delegating to the exact original object passed in; a spy may hold a copy of the state at creation time. Therefore, perform operations and assertions on the spy instance itself.

~~~java
List<String> names = new ArrayList<>();
List<String> spyNames = spy(names);

spyNames.add("Lan");

verify(spyNames).add("Lan");
assertEquals(1, spyNames.size());
~~~

A spy retains the internal state of the spy instance. `reset(spy)` erases stubbing and interaction history, but it does not restore the spy's internal state back to creation time. If the test added elements to a spy list, resetting the mock does not empty the list.

### 6.1. Stubbing a spy safely

With a spy, `when(spy.method()).thenReturn(...)` can invoke the real method immediately while setting up the stub. If the method has side effects or is unsuitable to call at that moment, use `doReturn(...).when(spy).method(...)`:

~~~java
List<String> spyNames = spy(new ArrayList<>());

doReturn(10).when(spyNames).size();

assertEquals(10, spyNames.size());
~~~

This example illustrates how to avoid calling the real method during stubbing. Limit using spies when a dependency can be replaced with an interface or a dedicated mock; spies couple tests more tightly to the real implementation.

## 7. Managing static mocks and scoped resources

Static mocks can be useful when testing legacy code that depends on static methods. However, a static mock changes how static calls are handled within its scope, so it must be closed on time.

~~~java
try (MockedStatic<SystemClock> clock =
         Mockito.mockStatic(SystemClock.class)) {

    clock.when(SystemClock::now)
        .thenReturn(Instant.parse("2026-01-10T10:00:00Z"));

    service.expireOverdueItems();

    clock.verify(SystemClock::now);
}
~~~

`MockedStatic` is closed when exiting the `try`-with-resources block, even if assertions or actions inside the block throw an exception. Closing the static mock restores normal static behavior outside that scope.

Mockito static mocking is thread-scoped. If the code under test dispatches calls to another thread, the static mock may not apply on that thread. For time logic or services requiring control, dependency injection such as `Clock` is usually easier to test and safer than static mocking.

Do not store `MockedStatic` in a field shared across multiple tests or leave it open across multiple runs. If tests run in parallel, static mock scoping and multithreaded code behavior must be carefully reviewed.

## 8. Isolating state between tests

By default, JUnit Jupiter creates a new test class instance for each test method. `MockitoExtension` initializes annotated mocks within the corresponding test lifecycle. This design keeps tests from sharing invocation history or stubbing.

Practices that maintain isolation:

- Use `MockitoExtension` for JUnit Jupiter tests.
- Declare stubbing inside the test that uses it or in shared setup only when genuinely needed.
- Avoid static mocks, singletons, or shared global fields.
- Do not hold mocks in `static` fields.
- Do not share stateful spies between tests.
- Close `MockedStatic` and scoped resources with `try`-with-resources or lifecycle callbacks.
- Run tests individually and repeatedly to detect order dependencies.

### 8.1. Caution with `@BeforeAll` and shared test instances

`@BeforeAll` is generally suited for expensive, read-only resources. A mock shared across many tests can accumulate stubbing and invocation history, causing later tests to be affected by earlier ones. If a fixture must be shared, evaluate whether it is truly immutable and safe to share.

With `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, JUnit reuses the test class instance. Pay special attention to mutable fields and manually initialized resources. `MockitoExtension` can manage annotated mocks via its callbacks, but mocks or spies manually created in `@BeforeAll` can still end up shared. Prefer per-test mocks unless there is a clear reason otherwise.

### 8.2. Parallel execution

When JUnit runs tests in parallel, per-test mocks reduce contention. Shared resources such as static mocks, singletons, or mocks stored in global variables can create race conditions and nondeterministic verification.

If tests must share a service, isolate external data and resources; resetting a mock does not restore a database, file, queue, or real service to its initial state. Those resources need their own cleanup mechanisms.

## 9. Operations that should not be confused

| Operation | Main effect | What it does NOT do |
|---|---|---|
| `clearInvocations` | Clears the mock's interaction history | Does not clear stubbing |
| `reset` | Clears stubbing and interaction history | Does not restore a database or a real object's state |
| Closing `MockedStatic` | Ends the static mock in the current scope | Does not reset other mock objects |
| Closing `AutoCloseable` from `openMocks` | Releases resources managed by that annotation initialization | Does not replace cleanup of data created by tests |
| Creating a new mock | Starts with a fresh instance and state | Does not automatically clean external resources outside the mock |

This distinction is critical during failure investigations. If a later test receives stale data from a repository mock, inspect stubbing and mock lifecycle. If a database still contains records, resetting the mock will not solve it because the database is not part of the mock's state.

## 10. Example: segmenting interactions within one test

Suppose a service loads a profile and then refreshes the profile upon user request. The test wants to verify each phase calls the repository exactly once:

~~~java
@ExtendWith(MockitoExtension.class)
class ProfileServiceTest {

    @Mock
    ProfileRepository repository;

    @InjectMocks
    ProfileService service;

    @Test
    void loadsAndThenRefreshesProfile() {
        Profile profile = new Profile("U-10");
        when(repository.load("U-10")).thenReturn(profile);

        service.initialize("U-10");
        verify(repository).load("U-10");

        clearInvocations(repository);

        service.refresh("U-10");
        verify(repository).load("U-10");
    }
}
~~~

`clearInvocations` ensures the second verification only considers calls after the `initialize` phase. Stubbing for `load("U-10")` remains active so the service receives the same response. If the two behaviors do not need to reside in the same scenario, splitting them into two separate tests avoids manual history management.

## 11. Example: using `reset` when completely replacing mock configuration

Some legacy tests or multi-phase tests must reuse the same mock instance while replacing all stubbing. In that case, `reset` can be used deliberately:

~~~java
@Test
void replacesRepositoryScenario() {
    when(repository.find("A")).thenReturn(customerA);
    assertEquals(customerA, service.get("A"));
    verify(repository).find("A");

    reset(repository);

    when(repository.find("B")).thenReturn(customerB);
    assertEquals(customerB, service.get("B"));
    verify(repository).find("B");
}
~~~

After `reset`, stubbing for `A` and earlier call history are both cleared. However, this style creates multi-phase tests that are harder to read. Whenever possible, split into two independent tests or create dedicated mocks for each scenario. `reset` should be a documented exception, not a default cleanup step.

## 12. Investigating Mockito state leakage bugs

When a test fails only during a full suite run, or results vary by execution order, check:

1. Are mocks recreated for each test?
2. Are any mocks stored in `static` fields, singletons, or shared test instances?
3. Is stubbing declared in shared setup while only used by a subset of tests?
4. Do `reset` or `clearInvocations` calls discard evidence before verification?
5. Are any static mocks or scoped mocks left unclosed?
6. Is a spy carrying real object state across multiple tests?
7. Are tests running in parallel while sharing mocks or resources?
8. Is the failure actually in a database, file, or external service that mock resetting cannot restore?

Running the failing test in isolation, running related tests in different orders, and repeating runs can help pinpoint dependencies. Record the test ID, order, worker, and execution conditions for reproducibility.

## 13. Common mistakes

- **Not initializing annotations:** `@Mock` fields remain `null` because the test does not use an extension, runner, or `openMocks`.
- **Using both an extension and `openMocks`:** the same fields are initialized multiple times, making the lifecycle unpredictable.
- **Not closing `openMocks`:** scoped resources are not released in time.
- **Calling `reset` after every test:** redundant when mocks already have per-test lifecycles and hides shared-state designs.
- **Confusing `clearInvocations` with `reset`:** expecting stubs to be cleared while they remain, or accidentally wiping needed stubs.
- **Resetting before verifying:** loses interaction history that needed checking.
- **Using global `lenient`:** hides unused stubbing and makes tests harder to maintain.
- **Sharing mutable mocks:** invocations and stubbing from an earlier test affect later tests.
- **Not closing static mocks:** static behavior remains altered for subsequent tests on the same thread.
- **Using `reset` to clean a database:** `reset` only affects the mock, not external data or side effects.
- **Spying with side effects during stubbing:** the real method executes immediately while setting up `when(...)`.
- **Over-verifying:** tests get locked to implementation details rather than important behavior.

During test reviews, prioritize checking mock ownership and lifecycle before adding `reset`. An independent test generally should not care how many times another test called a mock.

## Mockito Lifecycle Management Checklist

- [ ] Each test has clearly scoped mocks and spies.
- [ ] JUnit Jupiter tests use `MockitoExtension` or a single manual initialization mechanism, without mixing them.
- [ ] If `openMocks` is used, the `AutoCloseable` is closed in teardown.
- [ ] Stubbing is placed close to the test that uses it.
- [ ] Strict stubbing is kept enabled to catch unused stubs.
- [ ] `clearInvocations` is used only when history must be cleared while preserving stubbing.
- [ ] `reset` is used only when both stubbing and invocation history must be cleared.
- [ ] Critical verifications occur before clearing history.
- [ ] Mocks are not shared across `static` fields or unrelated tests.
- [ ] Spies do not carry unintended real state between tests.
- [ ] Static mocks are closed using `try`-with-resources or an equivalent mechanism.
- [ ] External resources are cleaned up via dedicated mechanisms.
- [ ] Tests are run standalone, as a suite, and in parallel to verify independence.
- [ ] Any `reset` or `clearInvocations` calls have a clear rationale in test code.

## Conclusion

The Mockito lifecycle should be bound to the test lifecycle so stubbing and interaction history do not leak across scenarios. `MockitoExtension` is the natural choice for JUnit Jupiter; `openMocks` fits cases requiring manual initialization and must be properly closed. `clearInvocations` clears only call history, whereas `reset` clears both history and stubbing. Favoring fresh mocks per test, closing scoped resources, and resetting state only with an explicit purpose keeps tests independent, readable, and stable in CI.
