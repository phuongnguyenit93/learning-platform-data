# Choosing Explicit Initialization or Annotations for Readable Tests

When writing Java unit tests with Mockito, we commonly create the same fake collaborator in two ways: calling `Mockito.mock(SomePort.class)` directly inside the test, or declaring `@Mock SomePort port` for Mockito to initialize via a JUnit extension. **Both create mocks capable of stubbing and verification; the difference mainly lies in how configuration is exposed and the scope of use within the test.**

A readable test should quickly answer three questions: **which unit is being tested, which dependencies are replaced, and which conditions produce the behavior to confirm?** The mock initialization style should help readers find those answers without tracing through multiple hidden setup layers.

This lesson belongs to the **Mock Creation** chapter of the Java/JUnit test doubles and Mockito practice module. We will use the same booking problem to compare `mock(...)`, `@Mock`, and `@Mock` on parameters, then choose the appropriate style based on test complexity.

## 1. Shared Scenario: Isolating a Service from Its Collaborators

A `BookingService` reserves seats, saves a booking order, and sends a confirmation notification. In a real environment, the ports might access an inventory system, a database, and a notification service. When unit testing the service's rules, we need to control the seat-reservation port's response and observe the effects sent to the remaining ports.

~~~mermaid
flowchart LR
    T["JUnit Jupiter test"] --> S["BookingService<br/>Real SUT"]
    S --> A["SeatAllocator<br/>test double"]
    S --> R["BookingRepository<br/>test double"]
    S --> N["ConfirmationGateway<br/>test double"]
    A -. "production" .-> X["External inventory system"]
    R -. "production" .-> D["Database"]
    N -. "production" .-> E["Email / message broker"]
~~~

The **SUT** (*system under test*) is `BookingService`. The three ports on the right are **direct dependencies** of the SUT. Whether initialized manually or via annotations, the test must still use the **exact mocks the SUT receives**.

Definitions of the shared types used in the examples (Java 17+, using `record`):

~~~java
// Illustrative types reside in the same package.
// Each public top-level type in a real project belongs in its own file.
interface SeatAllocator {
    boolean hold(String eventId, int seats);
}

interface BookingRepository {
    void save(Booking booking);
}

interface ConfirmationGateway {
    void notifyBooked(String bookingId);
}

record Booking(String id, String eventId, int seats) {}

enum BookingOutcome {
    CONFIRMED,
    UNAVAILABLE
}

final class BookingService {
    private final SeatAllocator allocator;
    private final BookingRepository repository;
    private final ConfirmationGateway confirmation;

    BookingService(SeatAllocator allocator,
                   BookingRepository repository,
                   ConfirmationGateway confirmation) {
        this.allocator = java.util.Objects.requireNonNull(allocator);
        this.repository = java.util.Objects.requireNonNull(repository);
        this.confirmation = java.util.Objects.requireNonNull(confirmation);
    }

    BookingOutcome book(String bookingId, String eventId, int seats) {
        if (seats <= 0) {
            throw new IllegalArgumentException("Số ghế phải dương");
        }

        if (!allocator.hold(eventId, seats)) {
            return BookingOutcome.UNAVAILABLE;
        }

        repository.save(new Booking(bookingId, eventId, seats));
        confirmation.notifyBooked(bookingId);
        return BookingOutcome.CONFIRMED;
    }
}
~~~

This example isolates booking rules and does not yet cover production concerns like retries, notification failures after saving, idempotency, or transactions. Those behaviors require separate requirements and scenarios.

## 2. Approach A: Explicit Initialization with `Mockito.mock(...)`

With the explicit approach, all mocks and the SUT are created right inside the test. Readers can see dependency relationships without opening `@BeforeEach` or looking for annotations at the top of the class.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class BookingServiceExplicitMockTest {

    @Test
    void giuChoThanhCongThiLuuVaGuiThongBao() {
        // Arrange: three collaborators replaced by mocks.
        SeatAllocator allocator = mock(SeatAllocator.class);
        BookingRepository repository = mock(BookingRepository.class);
        ConfirmationGateway confirmation =
            mock(ConfirmationGateway.class);

        BookingService service =
            new BookingService(allocator, repository, confirmation);
        when(allocator.hold("event-42", 2)).thenReturn(true);

        // Act: run the real logic of the SUT.
        BookingOutcome outcome =
            service.book("booking-17", "event-42", 2);

        // Assert: confirm the outcome and two business effects.
        assertEquals(BookingOutcome.CONFIRMED, outcome);
        verify(repository).save(
            new Booking("booking-17", "event-42", 2)
        );
        verify(confirmation).notifyBooked("booking-17");
    }
}
~~~

Useful points of the explicit approach:

- **Everything visible in place:** `mock(...)` explicitly shows the type being replaced, and `new BookingService(...)` shows where the mocks are passed.
- **Short scope:** mock variables stay inside the test method; each test run creates a fresh set and shares no state with other tests.
- **Does not require `MockitoExtension` to create mocks:** `Mockito.mock(...)` works as long as a compatible Mockito dependency is present. JUnit Jupiter is still needed to run `@Test`.
- **Easy to tailor per scenario:** you can use a fake repository that genuinely stores state in one test and a mock in another without modifying shared fields.

On the flip side, if a class has many tests sharing three to five dependencies, the mock-creation and SUT-instantiation lines repeat. Repeating a few lines can still be worthwhile when it keeps each test independent and self-explanatory.

### Using a Helper Method When Repetition Truly Grows Large

You can extract SUT construction into a helper:

~~~java
private BookingService service(
        SeatAllocator allocator,
        BookingRepository repository,
        ConfirmationGateway confirmation) {
    return new BookingService(allocator, repository, confirmation);
}
~~~

However, the helper above only relocates the constructor call without reducing line count significantly. Avoid writing a `createService()` that hides a batch of mocks and default stubbing inside if the reader must open the helper just to know which conditions affect the test result.

## 3. Approach B: `@Mock` with JUnit Jupiter's `MockitoExtension`

When many tests use **the same set of dependencies**, declaring mocks at the field level helps each test body focus on conditions and outcomes. With JUnit Jupiter, `@ExtendWith(MockitoExtension.class)` is the standard way for Mockito to initialize `@Mock` fields.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BookingServiceAnnotatedMockTest {

    @Mock SeatAllocator allocator;
    @Mock BookingRepository repository;
    @Mock ConfirmationGateway confirmation;

    private BookingService service;

    @BeforeEach
    void setUp() {
        // MockitoExtension already initialized @Mock fields before @BeforeEach.
        service = new BookingService(
            allocator, repository, confirmation
        );
    }

    @Test
    void khongDuChoThiKhongLuuVaKhongGuiThongBao() {
        when(allocator.hold("event-42", 3)).thenReturn(false);

        BookingOutcome outcome =
            service.book("booking-18", "event-42", 3);

        assertEquals(BookingOutcome.UNAVAILABLE, outcome);
        verifyNoInteractions(repository, confirmation);
    }

    @Test
    void giuChoThanhCongThiGuiThongBao() {
        when(allocator.hold("event-42", 1)).thenReturn(true);

        BookingOutcome outcome =
            service.book("booking-19", "event-42", 1);

        assertEquals(BookingOutcome.CONFIRMED, outcome);
        verify(repository).save(
            new Booking("booking-19", "event-42", 1)
        );
        verify(confirmation).notifyBooked("booking-19");
    }
}
~~~

Under JUnit Jupiter's default **`PER_METHOD`** lifecycle, each test method gets its own test instance. `MockitoExtension` initializes mocks for each test run, so invocations/stubs from `giuChoThanhCongThiGuiThongBao` (or another test) are not unintentionally inherited. In the example, `@BeforeEach` only builds the SUT; **stubbing is placed in the test that needs it**.

Note that the test names used as examples can follow your team's conventions freely; Mockito imposes no constraints on method naming.

### `@Mock` on a Field Does Not Work Automatically

The annotation only marks where a mock should be created. If you write:

~~~java
class IncompleteTest {
    @Mock SeatAllocator allocator;

    @Test
    void example() {
        allocator.hold("event-42", 2); // Possible NullPointerException
    }
}
~~~

without **enabling the extension or another annotation-initialization mechanism**, `allocator` may remain `null`. This is a common setup mistake when copying a test with `@Mock` while omitting `@ExtendWith(MockitoExtension.class)`.

### Do Not Use `@BeforeEach` to Stub Every Branch

The following example is hard to maintain:

~~~java
@BeforeEach
void setUp() {
    when(allocator.hold("event-42", 1)).thenReturn(true);
    // Tests checking invalid input or another event do not use this stub.
}
~~~

When using `MockitoExtension` with strict stubbing, an unused stub in a test can trigger `UnnecessaryStubbingException`. Even without an exception, implicit setup makes tests harder to read. Let `@BeforeEach` build stable fixtures and place `when(...)` **close to the test** representing that branch.

## 4. Approach C: `@Mock` Directly on Test Method Parameters

`MockitoExtension` also supports `@Mock` on parameters resolved by JUnit Jupiter. This style fits when only one special test needs mocked collaborators or when you want to avoid declaring a field used in a single place.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BookingServiceParameterMockTest {

    @Test
    void soGheKhongHopLeThiKhongGoiCongTacVien(
            @Mock SeatAllocator allocator,
            @Mock BookingRepository repository,
            @Mock ConfirmationGateway confirmation) {

        BookingService service =
            new BookingService(allocator, repository, confirmation);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.book("booking-20", "event-42", 0)
        );

        verifyNoInteractions(allocator, repository, confirmation);
    }
}
~~~

Its strength is **making mock scope visible right in the test signature**. However, three annotated parameters make the signature long; if every test repeats the same parameter list, `@Mock` fields may be easier to read.

**Important:** `@Mock` on a parameter and `@Mock` on a field are **separate mock objects**, even if they share the same type or name. Do not declare both and then stub the field mock while passing the parameter mock into the SUT. When a test fails, `verify(...)`ing the wrong object can be very hard to spot.

## 5. What About `@InjectMocks`?

Mockito also provides `@InjectMocks` to attempt putting mocks/spies into the annotated object via constructor, setter, or field depending on the case. Example:

~~~java
import org.mockito.InjectMocks;
import org.mockito.Mock;

@Mock SeatAllocator allocator;
@Mock BookingRepository repository;
@Mock ConfirmationGateway confirmation;

@InjectMocks BookingService service;
~~~

The snippet above illustrates fields **inside a test class initialized with MockitoExtension**; they are not valid top-level declarations in a standalone Java file.

If a suitable constructor exists and Mockito has all collaborators, `@InjectMocks` can create `BookingService` and assign the mocks. Yet it does not turn `BookingService` into a mock and does not provide a full dependency injection mechanism like Spring:

- If a dependency is missing, constructor selection or injection may leave a value improperly supplied; the bug might only surface when running the SUT.
- If there are multiple mocks of the same type, resolution can be trickier than expected, especially if falling back to setter/field injection.
- Readers see less clearly which constructor and dependencies built the SUT.

For small business services with clear constructor injection, an easier-to-verify option is usually:

~~~java
@Mock SeatAllocator allocator;
@Mock BookingRepository repository;
@Mock ConfirmationGateway confirmation;

private BookingService service;

@BeforeEach
void setUp() {
    service = new BookingService(
        allocator, repository, confirmation
    );
}
~~~

`@InjectMocks` remains useful in codebases with established usage conventions or controlled complex initialization structures. **The criterion is test clarity**, not the fewest lines at all costs.

## 6. Direct Comparison by Readability

| Perspective | `mock(Class)` in test | `@Mock` field + `MockitoExtension` | `@Mock` parameter |
| --- | --- | --- | --- |
| Where dependency declarations appear | Right inside the test body | Top of the test class | In the test method signature |
| Where SUT creation appears | Usually right inside the test | Can be in `@BeforeEach` or test | Right inside the test |
| Reuse across multiple tests | Must rewrite or use a helper | Convenient when many tests share the same port set | Each test declares needed parameters |
| Requires annotation initialization | No | Yes | Yes |
| When adding an isolated special test | Easy to swap double / mock types | Might require adding a class-wide field | Easy to isolate test scope |
| Readability risk | Repeated setup lines | Configuration hidden in fields/`@BeforeEach` | Long signature, clashing with mock fields |
| Seeing which mocks reach the SUT | Clearest if constructor is written inline | Clear if constructor is in `@BeforeEach` | Clear if constructor is in test body |

In mocking capabilities, all three styles support `when`, matchers, `verify`, `ArgumentCaptor`, and mixing spies/fakes in various positions. **Annotations do not make mocks stronger, and `mock(...)` does not make mocks more real.**

A guiding rule of thumb:

- **One or two independent tests, each using a different set of doubles:** create explicitly right inside the method.
- **Many tests for one service sharing the same dependency set:** `@Mock` fields with SUT construction in `@BeforeEach` is a sensible choice.
- **One test with a mock serving a special case only:** `@Mock` parameter if the signature stays concise.
- **Service can use a pure real object or in-memory fake:** do not turn everything into `@Mock`; choose doubles suited to proving behavior.

## 7. Lifecycle and Managing Mock State

Whichever initialization style you choose, the rule is that **each test scenario must have independent stub state and interaction history**.

### Manual Annotation Initialization Without the Extension

If the environment does not use `MockitoExtension`, you can initialize `@Mock` fields manually:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

class ManualAnnotationLifecycleTest {
    @Mock SeatAllocator allocator;

    private AutoCloseable openMocksHandle;

    @BeforeEach
    void initMocks() {
        openMocksHandle = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void releaseMocks() throws Exception {
        openMocksHandle.close();
    }
}
~~~

`openMocks(this)` returns an `AutoCloseable` to close after the test; some mock makers/extensions require a resource cleanup step. When already using `MockitoExtension`, **do not** also call `openMocks(this)` for the same fields.

### Do Not Share or Reset Mocks to Avoid Creating New Ones

Putting mocks in static fields and reusing them across tests can let one test's verification history or stubbing affect another. `Mockito.reset(mock)` exists, yet if you rely on it repeatedly just to separate tests, creating fresh mocks for each test is usually easier to understand.

Under default JUnit Jupiter, `@Mock` fields in separate test instances or local mocks in tests are both convenient. If a project switches to `@TestInstance(PER_CLASS)`, runs in parallel, or uses advanced fixtures, understand extension lifecycles and avoid sharing stateful objects beyond their intended scope.

### A Subtle Difference Worth Knowing About Strict Stubbing

`MockitoExtension` usually enables **strict stubbing**, which helps detect unused stubs or mismatched scenarios. When using `Mockito.mock(...)` alone without a managing MockitoExtension/MockitoSession, you do not necessarily get the same strictness checks at the end of each test. **This is a difference in test management environment**, not that manually created mocks have different `when`/`verify` semantics.

Do not rush to add `lenient()` just to silence `UnnecessaryStubbingException`. Check whether the stub is genuinely used, and place it in the test that actually needs it.

## 8. Mistakes That Make Tests Hard to Read or Brittle

### (1) Stubbing One Mock While Passing Another Mock into the SUT

~~~java
@Mock SeatAllocator allocator; // created by MockitoExtension

@Test
void example() {
    SeatAllocator localAllocator = Mockito.mock(SeatAllocator.class);
    BookingService service =
        new BookingService(localAllocator, repository, confirmation);

    // Wrong object: SUT received localAllocator.
    Mockito.when(allocator.hold("event-42", 1)).thenReturn(true);
}
~~~

This is an **intentionally wrong** example for illustration. Because the service received `localAllocator`, stubbing the `allocator` field has no effect on the service. For `boolean`, an unstubbed mock normally returns `false`, so the test may enter the `UNAVAILABLE` branch for no obvious reason. Create a mock only once per role in each test, or distinguish clearly when there is a reason for multiple mocks of the same type.

### (2) Using `@InjectMocks` to Hide Dependency Structure

If reading a test only shows `@InjectMocks BookingService service` and you must trace the constructor and multiple annotations to understand what builds the service, you can switch to `new BookingService(allocator, repository, confirmation)`. A few explicit initialization lines often pay off during code review.

### (3) Mocking Every Class, Including Data and Pure Algorithms

There is no need for `mock(Booking.class)` when `Booking` is a simple data record. Using `new Booking(...)` gives tests stable value comparison; avoid stubbing individual getters or verifying methods on value objects.

### (4) Putting All `when(...)` Calls in Shared Setup

Tests running invalid-input branches may never touch any collaborator. Unused stubs both trigger strictness warnings and obscure which data drives each branch. Keep stubbing in the body of the test with that specific need.

### (5) Verifying Too Many Interactions

Checks like internal read counts or exact call sequences of every call often break tests during refactoring. Prioritize public outcomes, then `verify` only effects that are requirements: for example, "when booking succeeds, save and send confirmation," "when not enough seats, do not save."

### (6) Hiding Everything in Global Helpers

A helper that creates a batch of mocks and implicitly applies default stubs can shorten tests yet make failures hard to explain. If using fixtures, prefer meaningful names and clearly separate "creating objects" from "preparing a scenario."

## 9. Process for Choosing Initialization for a New Test

Before writing annotations or `mock(...)`, ask yourself:

1. **Which ports does this test need to replace?** Only mock dependencies with external effects or interactions needing control; keep pure data/logic real when appropriate.
2. **How many tests use these collaborators?** If only one or two tests with varying dependency sets, local creation is clear. If many tests share the same set, `@Mock` fields cut repetition.
3. **Where does the reader see the SUT constructed?** With constructor injection, showing `new Service(...)` directly or in `@BeforeEach` is easier to trace.
4. **Who manages mock lifecycle?** `Mockito.mock(...)` creates directly; `@Mock` needs MockitoExtension or `openMocks(...)`/equivalent.
5. **Does each test state its own scenario?** Put `when(...)` in the matching test; keep `@BeforeEach` for stable common setup.
6. **Is verification just enough?** Assert return values and verify exact business effects; avoid tying tests to implementation details.

### Practice Exercise

Suppose `ReportService` accepts three dependencies: `Clock`, `ReportRepository`, and `ReportPublisher`. `Clock` can use `Clock.fixed(...)` as a real object, the repository needs an in-memory fake for a group of tests, and the publisher needs a mock to verify it only publishes when saving succeeds.

Decide how to write three cases:

- **Scenario A:** A single test proving "empty report does not publish."
- **Scenario B:** A class with ten tests all using the same publisher mock and the same fake repository.
- **Scenario C:** One test checking a special case, needing a mock for a fallback port that other tests do not use.

**Suggested answer:** A can use a local `Mockito.mock(ReportPublisher.class)` to show the isolated dependency clearly. B fits declaring an `@Mock` field for the publisher, constructing the fake and SUT per the test class's setup convention, while still letting each test define its own responses. C can use a local mock or an `@Mock` parameter on that test. In all three, there is no need to mock `Clock.fixed(...)`; test quality is judged by behavior and readability, not annotation count.

## 10. Checklist Before Sending for Code Review

| Question | Passing sign |
| --- | --- |
| Is the SUT clearly indicated? | `new BookingService(...)` or simple, easy-to-find setup. |
| Are mocks in the right roles? | I/O ports isolated, value objects kept real. |
| Is mock scope clear? | Local, field, or parameter chosen with reason. |
| Are annotations initialized? | `MockitoExtension` or corresponding mechanism enabled. |
| Is stubbing tied to the test? | `when(...)` only serves the branch under test. |
| Are the exact same mocks used for stubbing and injection? | Not accidentally creating two mocks for one dependency. |
| Do assertions and verification express behavior? | Check outputs and required business effects. |
| Does the test withstand internal refactoring? | Does not verify intermediate calls that are not part of the contract. |

**Remember:** `Mockito.mock(...)` and `@Mock` create the same kind of collaborator replacement tool, yet distribute code differently. **Explicit initialization** suits small, independent tests where seeing the entire setup at once matters; **annotations** suit multiple tests sharing a dependency structure once the extension is properly configured. Choose the form that lets readers see *condition → behavior → test evidence* most clearly, while keeping tests loosely coupled to implementation details so refactoring stays safe.
