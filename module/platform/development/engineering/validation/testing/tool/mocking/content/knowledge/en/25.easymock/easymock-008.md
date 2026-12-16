# Integrating EasyMock with JUnit and Managing Test State

## 1. Why Is Integrating the Test Runner Alone Not Enough?

In a Java project, **JUnit** organizes and executes tests, while **EasyMock** creates test doubles to isolate dependencies such as repositories, API clients, or notification ports. When both tools are used together, the test author must manage both the **JUnit lifecycle** and **EasyMock mock state**.

Unlike common Mockito usage, EasyMock uses an explicit model:

1. **Record:** declare expected calls and return values.
2. **Replay:** switch mocks to accept real calls from the service.
3. **Verify:** check whether expected calls actually occurred the right number of times.

~~~text
JUnit starts a test
          |
          v
@BeforeEach: create FRESH mocks and real service
          |
          v
RECORD: expect(...) / expectLastCall(...)
          |
          v
replay(mock1, mock2, ...)
          |
          v
REPLAY: call real service and assert results
          |
          v
verify(mock1, mock2, ...)
          |
          v
JUnit completes test and discards fixture
~~~

If you forget `replay(...)`, calling the service while a mock is still in record mode may be interpreted as **recording more expectations** instead of executing the staged behavior. If you forget `verify(...)`, an **expected call that never happened** may go unreported. If a mock is reused from an earlier test without resetting, tests can depend on leftover state or call counts.

In the **EasyMock** chapter of the module on practicing **test doubles, Mockito, and Java testing**, this lesson focuses on integrating EasyMock with JUnit Jupiter, managing per-test fixtures, handling exceptions, choosing normal/nice/strict mocks, using `EasyMockSupport`, and verifying **just enough interactions to protect business contracts**.

After this lesson, you will be able to write JUnit 5 unit tests using EasyMock without starting Spring or external systems, explain when a mock is in record or replay state, and avoid tests that break easily on refactoring.

## 2. Three Important States: Record, Replay, Reset

Suppose a service sends a stock reservation request through `InventoryGateway`. We prepare the gateway to return the available quantity:

~~~java
InventoryGateway inventory =
    EasyMock.createMock(InventoryGateway.class);

// RECORD: declare method, arguments, and expected result.
EasyMock.expect(inventory.available("SKU-1"))
    .andReturn(7);

// Switch to REPLAY so business code can use the mock.
EasyMock.replay(inventory);

// Act: real service can call inventory.available("SKU-1").
int available = inventory.available("SKU-1");
assertEquals(7, available);

// Check all required expectations were satisfied.
EasyMock.verify(inventory);
~~~

In the snippet above, `InventoryGateway` is declared in the complete example in Section 4. By default, `andReturn(7)` expects **one matching call** unless another count is specified.

### Record Is Not a Real Call to the Dependency

~~~java
expect(inventory.available("SKU-1")).andReturn(7);
~~~

In record mode, EasyMock registers the call pattern `available("SKU-1")`. It does not query a real warehouse. After `replay(inventory)`, calls from the service are matched against the recorded expectation.

### `verify` Does Not Return a Mock to Record State

`verify(inventory)` checks expectations; it is **not** a command to reinitialize the mock. To reuse a mock for a completely new scenario, EasyMock provides `reset(inventory)` to wipe old configuration and call history and return the mock to record state. In ordinary unit tests, **creating fresh mocks per `@Test`** is usually easier to understand than resetting repeatedly.

### State Diagram

~~~text
createMock(...)
     |
     v
[ RECORD ] ---- expect(...) / expectLastCall(...)
     |
     | replay(...)
     v
[ REPLAY ] ---- service invokes methods on mock
     |
     | verify(...)
     v
[ Expectations Verified ]
     |
     | reset(...) if genuinely needing reuse
     v
[ RECORD with fresh configuration/history ]
~~~

Calling `verify` does not guarantee a business operation committed to a database or sent a real email; it only confirms **interactions with test doubles** matched the configured expectations.

## 3. How EasyMock and Mockito Differ in Test Workflow

| Aspect | EasyMock | Mockito |
| --- | --- | --- |
| Create mock | `createMock(Port.class)`. | `mock(Port.class)` or `@Mock`. |
| Declare return value | `expect(port.read(id)).andReturn(value)`. | `when(port.read(id)).thenReturn(value)`. |
| Declare `void` call | Call method in record, followed by `expectLastCall()` if configuring count/error. | Usually `verify(...)` in Assert; `doThrow/doAnswer` when stubbing. |
| Step before Act | **Must call `replay(...)`** on mocks to be used. | No equivalent replay step in normal usage. |
| Verify expectations | `verify(...)` at end of scenario. | `verify(mock).method(...)` for behaviors to protect. |
| Unexpected call on ordinary mock | Usually fails when it occurs. | By default accepts call and returns default value, unless test verifies strictly. |
| Ordering | `createStrictMock(...)` when ordering on that mock must be enforced. | `InOrder` when business requirements constrain order. |
| Per-test lifecycle | JUnit `@BeforeEach` or EasyMock-specific utilities. | Usually `MockitoExtension` and `@Mock`. |

**Do not mix the two models unwittingly.** `org.mockito.Mock` is processed by MockitoExtension, not as an annotation that creates EasyMock mocks. Likewise, `EasyMock.replay(...)` is neither needed nor appropriate for an ordinary Mockito mock.

If a project already uses EasyMock, keep tests consistent with the record–replay–verify model. There is no need to switch libraries merely for Mockito-like syntax if the current test suite is clear and protects the right contracts.

## 4. Complete Example: JUnit Jupiter Managing EasyMock Per Test

Let us test an **inventory reservation** workflow. `ReservationService` is the real object, while two dependencies are test doubles:

- `InventoryGateway`: supplies available stock and records stock decrements.
- `ReservationEvents`: publishes an event when reservation succeeds.

Contract:

1. Blank SKU or non-positive quantity → throw `IllegalArgumentException`, do not call dependencies.
2. Insufficient stock → return `false`, do not decrement stock, do not publish event.
3. Sufficient stock → decrement exact quantity, publish reservation event, and return `true`.
4. Gateway throws when reading stock → do not decrement stock or publish event.
5. Gateway throws when decrementing stock → do not publish success event.

This service coordinates external ports. **EasyMock only verifies calls the service makes to ports**, not whether a real database committed or a real message broker received the event. Those require appropriate integration/contract tests.

### 4.1. Maven Dependencies

For Java 17 and JUnit Jupiter, an illustrative Maven configuration:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.easymock</groupId>
        <artifactId>easymock</artifactId>
        <version>5.4.0</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Versions are pinned **for illustration**, not as a claim of the latest release. Projects need compatible JUnit Platform/Surefire configuration. The example below **requires no special EasyMock extension**: JUnit Jupiter invokes `@BeforeEach`, and each test calls `replay` and `verify` explicitly.

### 4.2. Self-Contained Test File

Create `src/test/java/demo/EasyMockJUnitLifecycleTest.java`:

~~~java
package demo;

import org.easymock.Capture;
import org.easymock.EasyMockSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

class EasyMockJUnitLifecycleTest {

    interface InventoryGateway {
        int available(String sku);
        void decrement(String sku, int quantity);
    }

    interface ReservationEvents {
        void reserved(String sku, int quantity);
    }

    static final class ReservationService {
        private final InventoryGateway inventory;
        private final ReservationEvents events;

        ReservationService(
                InventoryGateway inventory,
                ReservationEvents events) {
            this.inventory = inventory;
            this.events = events;
        }

        boolean reserve(String sku, int quantity) {
            if (sku == null || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Yêu cầu giữ hàng không hợp lệ");
            }

            int available = inventory.available(sku);
            if (available < quantity) {
                return false;
            }

            inventory.decrement(sku, quantity);
            events.reserved(sku, quantity);
            return true;
        }
    }

    private InventoryGateway inventory;
    private ReservationEvents events;
    private ReservationService service;

    @BeforeEach
    void createFreshFixture() {
        // Each test receives two FRESH mocks in RECORD state.
        inventory = createMock(InventoryGateway.class);
        events = createMock(ReservationEvents.class);
        service = new ReservationService(inventory, events);
    }

    @Test
    void successfulReservationMeetsAllExpectations() {
        // RECORD
        expect(inventory.available("SKU-1")).andReturn(7);
        inventory.decrement("SKU-1", 2);
        expectLastCall().once();
        events.reserved("SKU-1", 2);
        expectLastCall().once();

        // REPLAY before calling service.
        replay(inventory, events);

        // ACT + ASSERT
        assertTrue(service.reserve("SKU-1", 2));

        // VERIFY required calls occurred.
        verify(inventory, events);
    }

    @Test
    void insufficientStockDoesNotUpdateOrPublish() {
        expect(inventory.available("SKU-2")).andReturn(1);

        // Do not expect decrement or reserved.
        replay(inventory, events);

        assertFalse(service.reserve("SKU-2", 3));

        // Unexpected calls on normal mocks are caught;
        // verify confirms expectations were met.
        verify(inventory, events);
    }

    @Test
    void invalidRequestTouchesNoDependencies() {
        // No expectations for either mock.
        replay(inventory, events);

        assertThrows(IllegalArgumentException.class,
            () -> service.reserve(" ", 2));
        assertThrows(IllegalArgumentException.class,
            () -> service.reserve("SKU-3", 0));

        verify(inventory, events);
    }

    @Test
    void inventoryReadFailureStopsTheWorkflow() {
        IllegalStateException failure =
            new IllegalStateException("inventory offline");

        expect(inventory.available("SKU-4"))
            .andThrow(failure);
        replay(inventory, events);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.reserve("SKU-4", 1));

        assertSame(failure, actual);
        verify(inventory, events);
    }

    @Test
    void decrementFailureDoesNotPublishSuccess() {
        IllegalStateException failure =
            new IllegalStateException("decrement failed");

        expect(inventory.available("SKU-5"))
            .andReturn(5);
        inventory.decrement("SKU-5", 2);
        expectLastCall().andThrow(failure);
        // No expectation recorded for events.

        replay(inventory, events);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.reserve("SKU-5", 2));

        assertSame(failure, actual);
        verify(inventory, events);
    }

    @Test
    void captureChecksTheEventPayload() {
        Capture<String> capturedSku = newCapture();

        expect(inventory.available("SKU-6"))
            .andReturn(4);
        inventory.decrement("SKU-6", 1);
        expectLastCall().once();

        // Once matcher capture is used, the other parameter
        // in the same call must also use a matcher such as eq(...).
        events.reserved(capture(capturedSku), eq(1));
        expectLastCall().once();

        replay(inventory, events);

        assertTrue(service.reserve("SKU-6", 1));
        verify(inventory, events);
        assertEquals("SKU-6", capturedSku.getValue());
    }

    @Test
    void resetStartsANewExplicitRecordReplayCycle() {
        // Phase 1: sufficient stock and reserve.
        expect(inventory.available("SKU-7"))
            .andReturn(3);
        inventory.decrement("SKU-7", 2);
        expectLastCall().once();
        events.reserved("SKU-7", 2);
        expectLastCall().once();

        replay(inventory, events);
        assertTrue(service.reserve("SKU-7", 2));
        verify(inventory, events);

        // RESET wipes old expectations/history, back to RECORD.
        reset(inventory, events);

        // Phase 2: insufficient stock.
        expect(inventory.available("SKU-7"))
            .andReturn(0);
        replay(inventory, events);

        assertFalse(service.reserve("SKU-7", 2));
        verify(inventory, events);
    }

    @Test
    void supportGroupsMocksForReplayAndVerify() {
        // Each test creates its own EasyMockSupport.
        EasyMockSupport support = new EasyMockSupport();
        InventoryGateway localInventory =
            support.createMock(InventoryGateway.class);
        ReservationEvents localEvents =
            support.createMock(ReservationEvents.class);
        ReservationService localService =
            new ReservationService(localInventory, localEvents);

        expect(localInventory.available("SKU-8"))
            .andReturn(2);
        localInventory.decrement("SKU-8", 1);
        expectLastCall().once();
        localEvents.reserved("SKU-8", 1);
        expectLastCall().once();

        support.replayAll();
        assertTrue(localService.reserve("SKU-8", 1));
        support.verifyAll();
    }

    @Test
    void strictMockChecksOrderWithinThatMock() {
        InventoryGateway orderedInventory =
            createStrictMock(InventoryGateway.class);
        ReservationEvents localEvents =
            createMock(ReservationEvents.class);
        ReservationService localService =
            new ReservationService(orderedInventory, localEvents);

        expect(orderedInventory.available("SKU-9"))
            .andReturn(2);
        orderedInventory.decrement("SKU-9", 1);
        expectLastCall().once();
        localEvents.reserved("SKU-9", 1);
        expectLastCall().once();

        replay(orderedInventory, localEvents);

        assertTrue(localService.reserve("SKU-9", 1));
        verify(orderedInventory, localEvents);

        // strictMock enforces expected order on inventory;
        // it does not enforce order across two different mocks.
    }
}
~~~

The file contains **nine independent tests**. Each test method receives fresh fixtures from `@BeforeEach`, while `reset` appears in **one test dedicated to illustrating the lifecycle**, not as a recommended technique for sharing mocks across tests.

Run via Maven with Surefire supporting JUnit Jupiter:

~~~powershell
mvn -Dtest=EasyMockJUnitLifecycleTest test
~~~

The **expected** outcome with the example and a compatible environment is **9 tests, 0 failures, 0 errors**. This is deduced from the illustrative code, not a claim of having executed Maven/Gradle in the workspace.

## 5. Deep Dive into `@BeforeEach` and Per-Test Lifecycle

JUnit Jupiter defaults to **`PER_METHOD`** lifecycle: each `@Test` method gets a newly instantiated test class instance and runs its setup steps. In the example:

~~~java
@BeforeEach
void createFreshFixture() {
    inventory = createMock(InventoryGateway.class);
    events = createMock(ReservationEvents.class);
    service = new ReservationService(inventory, events);
}
~~~

`@BeforeEach` only creates dummy dependencies and the real service. **It does not record shared expectations**, because each business branch has different needs:

- Sufficient-stock tests need `available`, `decrement`, and `reserved`.
- Insufficient-stock tests only need `available`.
- Invalid-input tests need zero interactions.
- Read-error tests need `available` to throw an exception.

If you put every expectation in `@BeforeEach`, tests that skip some branches will fail at `verify` due to **expected calls that never happened**. That is helpful when an expectation is genuinely part of the contract, but unnecessary setup when an expectation belongs only to another test.

### Do Not Use `@BeforeAll` to Share Stateful Mocks

Risky pattern:

~~~java
// DO NOT share a stateful mock across multiple tests:
static final InventoryGateway SHARED_INVENTORY =
    createMock(InventoryGateway.class);
~~~

If test A already called `replay` on this mock, test B cannot treat it as being in a clean record state. If tests run in parallel, recording expectations, resetting, and verifying on the same mock also causes race conditions.

**Better:** create fresh mocks in `@BeforeEach` or inside each test, and let JUnit finish each test with an isolated fixture.

### With `@Nested` and `@ParameterizedTest`

`@Nested` helps group cases like "valid inputs," "insufficient stock," and "dependency errors"; the outer class's `@BeforeEach` runs before nested tests. Keep outer setup lightweight and place expectations inside the specific test or context that actually uses them.

`@ParameterizedTest` fits validation with many inputs. For each parameterized invocation, still call `replay` and `verify` on the corresponding mocks if managing EasyMock manually.

## 6. Should `@AfterEach` Automatically Call `verify`?

JUnit Jupiter allows verification in `@AfterEach`:

~~~java
class ExampleWithTeardown {
    InventoryGateway inventory;

    @BeforeEach
    void setUp() {
        inventory = createMock(InventoryGateway.class);
    }

    @AfterEach
    void checkExpectations() {
        verify(inventory);
    }

    @Test
    void example() {
        expect(inventory.available("SKU-X"))
            .andReturn(1);
        replay(inventory);
        assertEquals(1, inventory.available("SKU-X"));
    }
}
~~~

This snippet shows the structure of a test class and requires corresponding JUnit Jupiter/EasyMock imports. **It is not a mandatory pattern.**

Pros: reduces the risk of forgetting `verify` at the end of a test with many expectations.

Cons:

- If a test fails **before calling `replay`**, `@AfterEach` still runs and `verify` can throw a secondary error or obscure the original failure.
- If a test exercises replay or reset behavior itself, automatic teardown verification may conflict with the mock's state at teardown.
- If a test uses multiple mocks or phases, all of them must be tracked carefully.

**Recommendation for hands-on learning:** write `verify(inventory, events)` explicitly at the end of each scenario. If a team standardizes auto-verification, use a well-defined lifecycle mechanism that handles setup/Act failures cleanly rather than dropping `verify` blindly into `@AfterEach`.

**Exception distinction:** tests expecting the service to throw via `assertThrows(...)` still need `verify(...)` if expectations were declared. For instance, when `available(...)` throws, no event may be sent; verifying the empty normal mock `events` catches any unexpected call.

## 7. `EasyMockSupport`: Managing Groups of Mocks Instead of Listing Them Manually

When a service has many dependencies, writing:

~~~java
replay(repository, gateway, audit, clock);
// ... Act + Assert ...
verify(repository, gateway, audit, clock);
~~~

can become long and easy to miss a mock.

`org.easymock.EasyMockSupport` manages **mocks created through that support instance**:

~~~java
EasyMockSupport support = new EasyMockSupport();

InventoryGateway inventory =
    support.createMock(InventoryGateway.class);
ReservationEvents events =
    support.createMock(ReservationEvents.class);

// RECORD expectations on the created mocks.
expect(inventory.available("SKU-1")).andReturn(0);

support.replayAll();

ReservationService service =
    new ReservationService(inventory, events);
assertFalse(service.reserve("SKU-1", 1));

support.verifyAll();
~~~

In a test using `EasyMockSupport`:

1. Create a fresh support object aligned with the **test lifecycle**.
2. Create managed mocks via `support.createMock(...)`, or extend `EasyMockSupport` in the test class when genuinely warranted.
3. Record expectations on each mock.
4. Call `replayAll()` before Act.
5. Call `verifyAll()` after assertions.

**Do not assume** `support.replayAll()` manages a mock created outside support via `EasyMock.createMock(...)`. If mocks come from both sources, manage replay/verify on the external ones explicitly.

### `resetAll()` Does Not Replace Isolated Fixtures Either

`EasyMockSupport` can reset its managed mocks when reusing them in a multi-phase scenario. Yet misusing reset across multiple tests makes interaction history depend on test execution order. **Default rule: each test creates fresh mocks/support.**

## 8. Choosing Normal, Nice, and Strict Mocks

EasyMock provides mock creation modes with distinct characteristics.

| Type | Created With | Unexpected Calls | Expectation Ordering |
| --- | --- | --- | --- |
| **Default mock** | `createMock(Port.class)` | Usually fails upon encountering an unrecorded invocation. | Does not enforce order by default. |
| **Nice mock** | `createNiceMock(Port.class)` | Accepts extra calls, usually returning type-appropriate defaults. | Does not enforce order. |
| **Strict mock** | `createStrictMock(Port.class)` | Fails on unrecorded invocations. | Enforces exact recorded order on that mock. |

### Default Mocks Usually Fit Unit Tests

When a service makes an extra call outside the test's contract, a default mock detects it right away. Still, avoid over-specifying internal details: if refactoring replaces one read with two reads without affecting the contract, mock tests can become brittle.

### Nice Mocks: Easy to Mask Missing Verification

~~~java
ReservationEvents events =
    createNiceMock(ReservationEvents.class);

// Without recording reserved(...), a nice mock
// can accept the call, causing the test to miss
// the contract requirement to publish the event.
~~~

Nice mocks can help for collaborators outside the test's focus, provided you decide explicitly **which effects must or must not occur**. Never use a nice mock just to silence unexpected-call errors without understanding the cause.

### Strict Mocks: Enforcing Order Intentionally

~~~java
InventoryGateway ordered =
    createStrictMock(InventoryGateway.class);

expect(ordered.available("SKU-9")).andReturn(2);
ordered.decrement("SKU-9", 1);
expectLastCall().once();

replay(ordered);
assertEquals(2, ordered.available("SKU-9"));
ordered.decrement("SKU-9", 1);
verify(ordered);
~~~

Here the order is **`available` before `decrement`**. However, a strict mock only enforces ordering on **that strict mock**; do not conclude it automatically enforces order across different mocks or threads.

In workflows requiring cross-collaborator ordering, define clear boundaries and enforcement mechanisms; do not turn every test strict just to feel "safer."

## 9. Recording Expectations for `void` Methods and Errors

For value-returning methods:

~~~java
expect(inventory.available("SKU-1"))
    .andReturn(7);
~~~

For `void` methods, invoke the call directly while the mock is in record mode, then use `expectLastCall()` if needed:

~~~java
inventory.decrement("SKU-1", 2);
expectLastCall().once();
~~~

To simulate an error:

~~~java
inventory.decrement("SKU-1", 2);
expectLastCall().andThrow(
    new IllegalStateException("decrement failed"));
~~~

### Default Call Counts and Count Configuration

| Syntax | Intent |
| --- | --- |
| `expect(port.read()).andReturn(value)` | Normally one matching call. |
| `expect(port.read()).andReturn(value).times(2)` | Expects exactly two calls. |
| `expectLastCall().once()` | One matching `void` call. |
| `expectLastCall().times(2)` | Two matching `void` calls. |
| `expect(port.read()).andReturn(value).anyTimes()` | Allows broader call counts; use only when count is not part of the contract. |

Avoid using `anyTimes()` to hide a bug that repeatedly calls an expensive dependency or sends duplicate notifications. When call count is a business requirement, let `verify` catch too few or too many calls.

### Recognizing Errors Across the Three Phases

| Phase | Typical Error | How to Diagnose |
| --- | --- | --- |
| Record | Forgot to configure needed return value or recorded wrong arguments. | Review Arrange inputs; avoid over-broad stubbing. |
| Replay | Service called an unexpected method or wrong arguments. | Inspect business branch and actual calls. |
| Verify | A required expectation was not called enough times. | Check why the service exited early or whether this test branch should omit that expectation. |

Exact error message formatting can vary by EasyMock version. Read **the method, arguments, expected count, and actual count** rather than relying on exact error string matching.

## 10. Argument Matchers and Capture per Contract

EasyMock supports matchers such as `eq(...)`, `anyObject(...)`, and `capture(...)`. If you use a matcher for one argument in **the same mock call**, the remaining arguments should also use appropriate matchers.

Example from `captureChecksTheEventPayload`:

~~~java
Capture<String> capturedSku = newCapture();

events.reserved(capture(capturedSku), eq(1));
expectLastCall().once();

// After replay, the real service calls reserved(...).
verify(events);
assertEquals("SKU-6", capturedSku.getValue());
~~~

This is an excerpt from the complete test file. `Capture` captures the actual argument passed through the mock without generating invocations itself. Read `getValue()` after Act and proper verification; otherwise the test may attempt to read uncaptured data.

**When is capture needed?** When the service creates a complex event or DTO and the test needs to inspect multiple fields. When `equals(...)` is clear and fixed values are the contract, direct expectations like `events.reserved("SKU-1", 2)` are usually simpler.

In the Mockito ecosystem, the similar role is fulfilled by `ArgumentCaptor` and `verify(...)`. There is no need to turn every EasyMock test into a capture test when direct checks suffice.

## 11. JUnit 4, JUnit 5, and Automatic Mock Initialization

### JUnit Jupiter (JUnit 5): A Clear Integration Approach

All main examples use:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

@BeforeEach
void setUp() {
    inventory = createMock(InventoryGateway.class);
    events = createMock(ReservationEvents.class);
}
~~~

This option does not depend on another library's annotation injection. The test controls exactly which mocks are created, when `replay` runs, and when `verify` runs.

**Do not use `@ExtendWith(MockitoExtension.class)` expecting JUnit to manage EasyMock mocks.** MockitoExtension manages Mockito mocks. Conversely, EasyMock's `@Mock` annotation in older codebases requires a matching EasyMock runner/extension; sharing the `@Mock` name does not make the two libraries compatible.

### JUnit 4: Common Legacy Pattern

In JUnit 4 projects, EasyMock integrates via its runner/rule and annotations. Sketch example:

~~~java
import org.easymock.EasyMockRunner;
import org.easymock.Mock;
import org.junit.Test;
import org.junit.runner.RunWith;

@RunWith(EasyMockRunner.class)
public class LegacyInventoryTest {

    @Mock
    private InventoryGateway inventory;

    @Test
    public void readsStock() {
        EasyMock.expect(inventory.available("SKU-1"))
            .andReturn(2);
        EasyMock.replay(inventory);
        org.junit.Assert.assertEquals(
            2, inventory.available("SKU-1"));
        EasyMock.verify(inventory);
    }
}
~~~

This is a **JUnit 4 code sketch**: it requires appropriate definitions/imports for `InventoryGateway` and `EasyMock`. Do not paste it as-is into the JUnit 5 file in Section 4. The runner initializes annotated mock fields, yet authors still do not skip record–replay–verify in typical usage.

When maintaining legacy codebases, **inspect imports** to see whether `@Test` comes from `org.junit.Test` or `org.junit.jupiter.api.Test`, and whether `@Mock` comes from EasyMock or Mockito. Migrating JUnit 4 → JUnit 5 is more than renaming imports when tests rely on runners or rules.

### Should You Use `@TestSubject`?

Some EasyMock integrations support `@TestSubject` to inject mocks into the object under test. This convenience reduces boilerplate, though injection behavior and lifecycle depend on tool version and setup. For services with clear constructors, writing:

~~~java
service = new ReservationService(inventory, events);
~~~

is usually **easier to read and less ambiguous**: the test shows immediately which dependencies the real service receives.

## 12. Exceptions and Test State: Don't Conflate Failures

Distinguish at least three types of failures:

1. **Expected business failure:** the service throws `IllegalArgumentException` on invalid input or returns `false` on insufficient stock. Tests use `assertThrows`/`assertFalse` and still `verify` declared expectations.
2. **Simulated dependency failure:** `andThrow(...)` makes the gateway throw an exception to test how the service reacts. This is not a real database transaction failing.
3. **EasyMock expectation failure:** an unrecorded call or missing expected call count. This signals test setup does not match execution flow, due to either a broken test or a buggy service.

Example:

~~~java
expect(inventory.available("SKU-4"))
    .andThrow(new IllegalStateException("offline"));

replay(inventory, events);
assertThrows(IllegalStateException.class,
    () -> service.reserve("SKU-4", 1));
verify(inventory, events);
~~~

`verify` at the end is crucial: the stock-reading expectation that threw was consumed, while `events` had no expectation because sending is forbidden.

### Do Not Abuse `try/catch` to "Swallow" Verification Errors

If you catch `AssertionError` from EasyMock without checking anything, a test can pass even when the service failed to perform mandatory behavior. When testing **EasyMock's error mechanism itself** for learning purposes, put it in a dedicated narrow test with `assertThrows(...)` and never use it as a template for business unit tests.

## 13. Parallel JUnit Test Execution and the Risk of Shared Mocks

An EasyMock mock holds **record/replay state and expectation history**. If two tests share a `static` mock or shared field, one test might be recording while the other already replayed or reset it. With parallel test execution enabled, this risk grows.

~~~text
Test A                           Test B
------                           ------
expect(shared.available("A"))
                                 replay(shared)
serviceA.reserve(...)
                                 reset(shared)
verify(shared)   <-- state/history corrupted
~~~

**Never share a mock that can be stubbed, verified, or reset concurrently across tests.** Use per-test fixtures and manage executors/callbacks created by each test. If a test spawns workers using a mock, await worker completion **before verifying or resetting**.

Multithreaded testing sequence should be:

~~~text
Create fresh mocks
  -> Record full expectations
  -> replay(...)
  -> Start workers
  -> Wait on Future.get(...) / CompletableFuture.allOf(...)
  -> Assert results
  -> verify(...)
  -> Shut down executor
~~~

Note: even when dependencies are called from workers, a custom `Answer` touching shared state still needs proper synchronization. Mocks do not automatically make `ArrayList`, `HashMap`, or `int++` variables thread-safe.

**Do not enforce ordering on independent calls in a thread pool** unless the contract truly guarantees that order. `createStrictMock(...)` on a mock does not establish happens-before relationships across concurrent tasks.

## 14. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling service before `replay(...)` | Calls run while mock is in record mode, corrupting the scenario. | Finish Arrange and call replay on all mocks before Act. |
| Forgetting `verify(...)` | Required expectations that never ran can go unnoticed. | Verify explicitly at end of scenario or via a properly designed lifecycle. |
| Using `reset` to share one mock across tests | State and history leak; tests depend on run order. | Create fresh mocks in `@BeforeEach`. |
| Putting all expectations in `@BeforeEach` | Validation tests don't use them, causing verify failures. | Create shared fixtures only; record per branch. |
| Using `EasyMockSupport` while creating mocks outside support | `replayAll/verifyAll` misses external mocks. | Create mocks via the same support or manage external ones explicitly. |
| Using nice mocks for critical dependencies | Unexpected interactions can be ignored. | Default mocks and meaningful expectations. |
| Using strict mocks for all interactions | Tests break on implementation-order refactoring. | Use strict only when order on that mock is contractual. |
| Calling `expectLastCall` in the wrong place | Configuration attaches to the wrong just-recorded `void` call. | Place immediately after the method to configure. |
| Confusing EasyMock `@Mock` with Mockito `@Mock` | Mocks remain uninitialized or managed under wrong lifecycle. | Check imports and pick one consistent integration mechanism. |
| Using `anyTimes()` to bypass repeated-call errors | Can mask bugs calling dependencies too many times. | Keep exact counts when part of the contract. |
| Using capture without replay/call/verify | `getValue()` has no valid data to read. | Act on the right branch and verify before reading capture. |
| Treating `verify(inventory)` as proof of database commit | Mock only records simulated calls. | Write integration tests for transactions and persistence. |
| Verifying while workers are still running | Invocation history may be incomplete. | Wait for futures or appropriate completion signals. |

### When Should You Write Assertions Instead of Adding Expectations?

EasyMock encourages declaring expected calls before running the service. However, not every method belongs in the contract. When service logic has an important return value, **assert the result**:

~~~java
assertTrue(service.reserve("SKU-1", 2));
~~~

Expectations for `available`, `decrement`, and `reserved` should only be kept when they guard meaningful dependency interactions. Do not mock the service itself or check every getter/helper just to inflate verification lines.

## 15. Practice Exercises

Use `EasyMockJUnitLifecycleTest` and perform each experiment independently:

1. **Intentional missed `replay`:** remove `replay(inventory, events)` from the success test. Observe the difference between calls in record state and actual calls in replay. Restore replay.
2. **Missing expected call:** add `events.reserved("SKU-1", 2)` to an insufficient-stock test. Observe why `verify` reports a missing invocation, then remove the extra expectation.
3. **Wrong argument:** record `inventory.available("SKU-X")` while calling the service with `"SKU-Y"`. Read the error and determine whether the issue is in test data or service logic.
4. **Testing `expectLastCall`:** configure `inventory.decrement("SKU-1", 2)` with `times(2)` while the service only calls once. Explain why the test fails and adjust to match the contract.
5. **Using `Capture`:** capture the SKU passed to `events.reserved(...)`, asserting the right order/SKU and quantity. Compare with literal expectations.
6. **Testing exceptions:** have `available(...)` throw an error, asserting the service stops before decrementing stock or publishing events. Finish with `verify(inventory, events)`.
7. **EasyMockSupport:** create both `inventory` and `events` via a single support object and use `replayAll/verifyAll`. Try creating `events` outside support and explain why it must be managed separately.
8. **Reset within one test:** after one record–replay–verify cycle, reset and configure a second cycle. Compare with splitting the two cycles into two independent tests.
9. **Default/nice/strict:** create all three mock types and describe their differences on unrecorded calls. Use strict only when ordering is contractually meaningful.
10. **Organizing JUnit:** split tests into two `@Nested` groups ("valid data" and "invalid data"); keep `@BeforeEach` creating only mocks/service.
11. **JUnit 4 → Jupiter:** inspect a test using `@RunWith(EasyMockRunner.class)`. Plan its migration to manual mock creation in `@BeforeEach`, checking `@Test` imports and `replay/verify` placement.
12. **Parallel execution:** analyze the risk if two tests share one `static InventoryGateway` mock; fix it so each test has its own independent instance.

### Checklist Before Concluding an EasyMock + JUnit Test Is Sound

- Does the unit under test execute **real logic**, rather than accidentally mocking the service itself?
- Does each `@Test` get fresh mocks free from previous test history?
- Were the right methods, arguments, counts, and simulated results/errors recorded?
- Was `replay(...)` or `replayAll()` called **before** executing the service?
- Did you assert **business outcomes** rather than relying solely on verification?
- Did you call `verify(...)` or `verifyAll()` after Act?
- Are there shared expectations unused by some branches?
- If `reset` was used, why couldn't fresh fixtures replace it?
- If nice/strict mocks were used, is the reason tied to the contract?
- If workers exist, did you await task completion before verifying/resetting?
- Is the test making overbroad claims about real DBs, HTTP, or event brokers?

**Completion criterion:** learners can independently create a JUnit Jupiter class with `@BeforeEach` initializing fresh EasyMock mocks, declare expectations for value-returning and `void` methods, transition to replay, test both success and failure branches, and finish with verify; know when to use `EasyMockSupport`; and understand the proper roles of reset and strict/nice mocks.

**Key Takeaways:** Integrating EasyMock with JUnit is more than adding dependencies or annotations. Maintain the workflow **create isolated fixtures → record proper expectations → replay before Act → assert results → verify after completion**. Never share stateful mocks across tests, never enforce ordering outside the contract, and never treat calls on mocks as proof that real external dependencies succeeded.
