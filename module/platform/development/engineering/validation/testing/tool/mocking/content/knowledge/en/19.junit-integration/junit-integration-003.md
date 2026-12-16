# `@Nested` and How to Organize Multiple Test Contexts

## 1. Why Group Unit Tests by Context?

When using **JUnit Jupiter (JUnit 5)** and **Mockito** to test Java, a service typically has several branches: invalid input, missing entities, entities not yet ready, or dependencies returning success or failure. Putting all tests into a single flat class with one shared `@BeforeEach` can make setup long, hard to navigate, and prone to **unused stubbings**.

JUnit Jupiter's `@Nested` lets you organize test cases into a **hierarchical context**: the outer class holds shared components, inner classes represent preconditions, and deeper nested classes represent specific outcomes. Each branch can have its own `@BeforeEach` to prepare only what it genuinely needs.

Example of the intent:

~~~text
CheckoutService
├── When order ID is invalid
│   ├── Blank ID → reject before calling repository
│   └── Null ID → reject before calling repository
├── When order exists and is ready
│   ├── Payment gateway accepts → publish paid event
│   └── Payment gateway rejects → do not publish event
├── When order is not ready
│   └── Do not call payment gateway
└── When order is not found
    └── Throw not-found error
~~~

This is not just for prettier reports. **The test structure expresses business preconditions and outcomes**, reduces duplicated setup, and lets Mockito verify the exact interactions at dependency boundaries.

After this lesson, you will know how to:

- Create `@Nested` classes properly in JUnit Jupiter and give readable context names with `@DisplayName`.
- Distinguish the `@BeforeEach` lifecycle of outer and nested classes.
- Combine `@ExtendWith(MockitoExtension.class)`, `@Mock`, and a real service across contexts.
- Scope stubbings per branch to avoid `UnnecessaryStubbingException` under strict stubbing.
- Write tests that verify **outcomes and important interactions**, without locking onto every implementation detail.

## 2. How Does `@Nested` Work?

A class annotated with `@Nested` is a **non-`static` inner member class** of a JUnit Jupiter test class:

~~~java
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

@DisplayName("Checkout")
class CheckoutTest {

    @Nested
    @DisplayName("When input is invalid")
    class InvalidRequest {

        @Test
        @DisplayName("Rejects blank order ID")
        void rejectsBlankOrderId() {
            // Act + Assert.
        }
    }
}
~~~

`InvalidRequest` does not have the `static` modifier. As a result, it can access fields and methods of `CheckoutTest`, such as the real service or the outer class's `@Mock` fields.

JUnit Jupiter discovers `@Test` methods inside `@Nested` classes like regular tests, while structuring names and lifecycles according to the parent–child hierarchy. With multi-level `@Nested` classes, each level can add context to make test reports clearer.

| Element | Role | Recommendation |
| --- | --- | --- |
| Outer test class | Holds the service, mocks, and genuinely shared setup. | Do not stub business data for every branch if some branches do not need it. |
| `@Nested class` | Groups scenarios sharing the same preconditions. | Name it to describe the condition, e.g., `WhenOrderExists`. |
| `@DisplayName` | Provides a human-friendly display name in test results. | Write as a behavioral phrase, not just a technical method name. |
| Outer `@BeforeEach` | Runs before every test, including tests in nested classes. | Usually only instantiates the SUT via constructor injection. |
| Inner `@BeforeEach` | Runs before every test in that group and its child groups. | Configure only stubbings that **all** child tests actually use. |
| `@Test` | Verifies one specific scenario. | Clearly separate Arrange–Act–Assert. |

**Do not confuse `@Nested` with a regular nested static class.** A `static class` declared inside a Java file does not automatically create a JUnit Jupiter test hierarchy under `@Nested`.

## 3. Lifecycle and Setup Order: Outer First, Inner Next

Under JUnit Jupiter's default lifecycle configuration (`PER_METHOD`), each test method uses test instances matching its context. When a test resides inside a `@Nested` class, JUnit creates the corresponding outer and inner class instance structure.

Before a nested test runs, JUnit executes `@BeforeEach` methods **from outer class to inner class**. For `@AfterEach` callbacks, the corresponding order is generally **from inner to outer**.

Abbreviated example:

~~~java
class CheckoutTest {

    @BeforeEach
    void setUpOuter() {
        // 1. Construct service from mocks.
    }

    @Nested
    class WithExistingOrder {

        @BeforeEach
        void setUpOrder() {
            // 2. Stub repository to return an existing order.
        }

        @Nested
        class WhenPaymentAccepted {

            @BeforeEach
            void setUpPayment() {
                // 3. Stub payment to return success.
            }

            @Test
            void publishesPaidEvent() {
                // 4. Execute service and assert.
            }
        }
    }
}
~~~

The execution order specifically for `publishesPaidEvent` is:

~~~text
MockitoExtension initializes mocks and manages the test session
   ↓
CheckoutTest.setUpOuter()
   ↓
WithExistingOrder.setUpOrder()
   ↓
WhenPaymentAccepted.setUpPayment()
   ↓
WhenPaymentAccepted.publishesPaidEvent()
   ↓
@AfterEach steps if any, then extension ends the test session
~~~

`WithExistingOrder.setUpOrder()` **does not run** for tests in the sibling `InvalidRequest` group. This is why `@Nested` helps isolate stubbings by context.

**Note:** multiple `@BeforeEach` methods within the same class should not be written assuming an arbitrary order between them. If setup requires a sequence, express it in a single clear setup method or split preconditions into parent–child nested levels.

## 4. Complete Example with JUnit 5 and Mockito

We will test `CheckoutService`, which has three dependencies:

- `OrderRepository` provides order data.
- `PaymentGateway` confirms payment charges.
- `EventPublisher` publishes payment confirmation events.

**The real object under test is `CheckoutService`**. The three collaborators are replaced with Mockito mocks. Business branches:

1. `null` or blank order ID → throw `IllegalArgumentException` **before** calling any dependency.
2. Order not found → throw `IllegalArgumentException`.
3. Order not ready → throw `IllegalStateException` and **do not charge payment**.
4. Order ready, but gateway rejects → return `false`, do not publish event.
5. Gateway accepts → return `true` and publish exactly one event.

### 4.1. Test dependencies

With Java 17, a Maven project with compatible JUnit Platform/Surefire can declare illustrative dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The version numbers are pinned examples, not claims about the latest release. `mockito-junit-jupiter` provides `MockitoExtension`; the test runner must discover JUnit Jupiter tests.

### 4.2. Self-contained test file

Create `src/test/java/demo/NestedMockitoContextsTest.java`:

~~~java
package demo;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
@DisplayName("CheckoutService")
class NestedMockitoContextsTest {

    record Order(String id, long amountCents, boolean ready) {}

    interface OrderRepository {
        Optional<Order> findById(String orderId);
    }

    interface PaymentGateway {
        boolean charge(String orderId, long amountCents);
    }

    interface EventPublisher {
        void publishPaid(String orderId);
    }

    static final class CheckoutService {
        private final OrderRepository orders;
        private final PaymentGateway payments;
        private final EventPublisher events;

        CheckoutService(OrderRepository orders,
                        PaymentGateway payments,
                        EventPublisher events) {
            this.orders = orders;
            this.payments = payments;
            this.events = events;
        }

        boolean checkout(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException(
                    "Invalid order ID");
            }

            Order order = orders.findById(orderId)
                .orElseThrow(() ->
                    new IllegalArgumentException(
                        "Order not found"));

            if (!order.ready()) {
                throw new IllegalStateException(
                    "Order is not ready");
            }

            boolean paid =
                payments.charge(order.id(), order.amountCents());
            if (!paid) {
                return false;
            }

            events.publishPaid(order.id());
            return true;
        }
    }

    @Mock
    OrderRepository orders;

    @Mock
    PaymentGateway payments;

    @Mock
    EventPublisher events;

    private CheckoutService service;

    @BeforeEach
    void createService() {
        // Lightweight shared setup: construct real service, stub nothing yet.
        service = new CheckoutService(orders, payments, events);
    }

    @Nested
    @DisplayName("When order ID is invalid")
    class InvalidOrderId {

        @Test
        @DisplayName("Blank ID is rejected before calling dependencies")
        void rejectsBlankId() {
            assertThrows(IllegalArgumentException.class,
                () -> service.checkout(" "));

            verifyNoInteractions(orders, payments, events);
        }

        @Test
        @DisplayName("Null ID is rejected before calling dependencies")
        void rejectsNullId() {
            assertThrows(IllegalArgumentException.class,
                () -> service.checkout(null));

            verifyNoInteractions(orders, payments, events);
        }
    }

    @Nested
    @DisplayName("When order exists and is ready")
    class WithReadyOrder {

        @BeforeEach
        void existingReadyOrder() {
            // All child tests in this group need order ORD-7.
            when(orders.findById("ORD-7"))
                .thenReturn(Optional.of(
                    new Order("ORD-7", 125_000L, true)));
        }

        @Nested
        @DisplayName("When payment gateway accepts")
        class WhenPaymentAccepted {

            @BeforeEach
            void successfulPayment() {
                when(payments.charge("ORD-7", 125_000L))
                    .thenReturn(true);
            }

            @Test
            @DisplayName("Publishes exactly one paid event")
            void publishesPaidEvent() {
                assertTrue(service.checkout("ORD-7"));

                verify(payments).charge("ORD-7", 125_000L);
                verify(events).publishPaid("ORD-7");
            }
        }

        @Nested
        @DisplayName("When payment gateway rejects")
        class WhenPaymentRejected {

            @BeforeEach
            void unsuccessfulPayment() {
                when(payments.charge("ORD-7", 125_000L))
                    .thenReturn(false);
            }

            @Test
            @DisplayName("Returns false and does not publish event")
            void doesNotPublishPaidEvent() {
                assertFalse(service.checkout("ORD-7"));

                verify(payments).charge("ORD-7", 125_000L);
                verifyNoInteractions(events);
            }
        }
    }

    @Nested
    @DisplayName("When order is not ready")
    class WithUnreadyOrder {

        @BeforeEach
        void unreadyOrder() {
            when(orders.findById("ORD-8"))
                .thenReturn(Optional.of(
                    new Order("ORD-8", 80_000L, false)));
        }

        @Test
        @DisplayName("Does not call payment or publish event")
        void refusesWithoutPayment() {
            assertThrows(IllegalStateException.class,
                () -> service.checkout("ORD-8"));

            verifyNoInteractions(payments, events);
        }
    }

    @Nested
    @DisplayName("When order is not found")
    class WithMissingOrder {

        @Test
        @DisplayName("Throws error and does not call external gateways")
        void throwsForUnknownOrder() {
            when(orders.findById("ORD-404"))
                .thenReturn(Optional.empty());

            assertThrows(IllegalArgumentException.class,
                () -> service.checkout("ORD-404"));

            verifyNoInteractions(payments, events);
        }
    }
}
~~~

This class has **six tests**: two invalid-ID tests, one accepted-payment test, one rejected-payment test, one unready-order test, and one missing-order test.

The important point is not the number of tests, but the structure:

- `@ExtendWith(MockitoExtension.class)` is placed on the outer class; JUnit Jupiter applies the extension configuration to inner `@Nested` contexts. The outer class's `@Mock` fields are used when child tests run.
- `createService()` only instantiates the **real service** with the mocks. It does not assume every branch queries the repository or calls payment.
- `WithReadyOrder.existingReadyOrder()` applies only to the two child groups handling `ORD-7`; the blank/null ID branches do not receive that stub.
- `WhenPaymentAccepted` and `WhenPaymentRejected` have **distinct** stubbings that do not overwrite one another.
- `verify(events).publishPaid("ORD-7")` verifies by default that **one** matching call occurred; `verifyNoInteractions(events)` verifies zero interactions with the publisher on the rejection branch.
- The unready-order test only stubs the repository and does not stub `payments`, because the service must reject **before** calling that gateway.

In a Maven project with an appropriate Surefire setup, you can run:

~~~powershell
mvn -Dtest=NestedMockitoContextsTest test
~~~

The expected code outcome is **6 tests, 0 failures, 0 errors**. This is expected based on the example, not a build output executed during writing.

## 5. MockitoExtension and `@Mock` Scope in `@Nested`

JUnit Jupiter supports inheriting extension configuration across nested test structures. Therefore, declaring:

~~~java
@ExtendWith(MockitoExtension.class)
class OuterTest {
    @Mock OrderRepository orders;

    @Nested
    class WhenFound {
        @Test
        void testSomething() {
            // Accesses orders field from the enclosing instance.
        }
    }
}
~~~

is a common way for child tests to share the mock **declaration** while not sharing **invocation history** across tests by default. Under the `PER_METHOD` lifecycle, tests are created and managed independently; `MockitoExtension` handles mock initialization per test session.

**"Sharing a declaration" is different from "sharing the same instance across the whole suite".** `@Mock` is declared once in the outer class to reduce boilerplate; the fact that one test stubbed or verified a mock is no reason for another test to depend on that history.

If only one group needs an extra dependency, you can place the mock in the relevant context:

~~~java
@Nested
class WhenSendingNotifications {
    @Mock NotificationGateway notifications;

    @Test
    void sendsNotice() {
        // Mock at this context level is managed by MockitoExtension.
    }
}
~~~

The snippet above only illustrates declaration style, not a standalone runnable test since `NotificationGateway` and service actions are omitted. In simple cases, placing mocks in the outer class is easier to read; split them only when doing so genuinely helps keep groups independent.

### Do you need to call `MockitoAnnotations.openMocks(this)`?

Typically **no**, if `MockitoExtension` already manages mock creation. Calling `openMocks(...)` repeatedly yourself can create unexpected mocks or complicate lifecycle management. Pick one clear, consistent mock initialization mechanism for the entire test class.

## 6. Strict Stubbing: Why Does Outer-Class Setup Easily Cause Errors?

When using `MockitoExtension`, strict stubbing mode generally detects unused stubbings. An organization style **to avoid** is declaring every response in the outer class's `@BeforeEach`:

~~~java
@BeforeEach
void setUpEverything() {
    service = new CheckoutService(orders, payments, events);

    // DESIGN FLAW: blank-ID tests do not need this stub.
    when(orders.findById("ORD-7"))
        .thenReturn(Optional.of(new Order("ORD-7", 125_000L, true)));

    // The unready-order test also never uses this payment stub.
    when(payments.charge("ORD-7", 125_000L))
        .thenReturn(true);
}
~~~

In the blank-ID test, the service throws an exception before calling `orders` or `payments`. The two stubs above go unused and can lead to `UnnecessaryStubbingException` when `MockitoExtension` closes the test session, **even though the exception assertion passed**.

A better organization:

~~~text
Outer @BeforeEach:
    new CheckoutService(orders, payments, events)

WithReadyOrder @BeforeEach:
    repository finds ORD-7

WhenPaymentAccepted @BeforeEach:
    payment returns true

WhenPaymentRejected @BeforeEach:
    payment returns false

InvalidOrderId:
    no stubbing
~~~

**Condition for putting a stub into a group's `@BeforeEach`:** every child test using that setup must actually hit the call matching the stub. If a new child group is added that branches before calling the repository, move the stubbing into the specific test or a narrower child group.

Do not fix `UnnecessaryStubbingException` by reflexively adding `lenient()` to the entire fixture. `lenient()` has value in special cases, but removing or properly scoping unused stubs both preserves strictness and makes tests easier to understand.

## 7. Design Group Names Around Behavior, Not Implementation

`@Nested` can turn your tests into a conditional behavioral specification:

| Recommended Group Name | Condition Described | Goal |
| --- | --- | --- |
| "When order ID is invalid" | Validation blocks further processing. | Throw exception and do not touch dependencies. |
| "When order exists and is ready" | Repository returns a valid order. | Verify payment gateway outcomes. |
| "When gateway rejects" | `PaymentGateway.charge` returns `false`. | Do not publish paid event. |
| "When order is not found" | Repository returns `Optional.empty()`. | Throw error and do not charge payment. |

Avoid a tree of groups that merely mirrors internal method sequence such as "after calling `normalize`" or "before calling `helperB`", unless that exact sequence is the contract being protected. When refactoring two helpers into one, business behavior may remain unchanged while implementation-coupled tests break.

Nesting depth **is not a quality metric**. Two levels of context are usually enough; if test reports turn into long titles, hide state, or force readers to trace through four or five `@BeforeEach` methods, simplify the structure.

A helpful criterion: simply by reading the `@Nested` class names and `@Test` name, a reader can predict *under what preconditions, which behavior occurs*.

## 8. `@Nested` Does Not Change Mockito Rules

Mockito APIs work just as they do in flat tests:

- `when(...).thenReturn(...)` is stubbing, not a service action.
- `verify(mock).method(...)` verifies **one** matching call by default.
- `verify(mock, never()).method(...)` confirms no call matched the condition; `verifyNoInteractions(mock)` confirms zero interactions at all.
- If one argument uses an argument matcher like `anyString()` or `eq(...)`, every other argument **in the same mock invocation** must also use a matcher.
- `ArgumentCaptor` can still capture the real payload sent by the service to a mock; use it only when inspecting complex data.
- `InOrder` can still verify call sequence when business rules require it; `@Nested` itself does not enforce ordering.

Example for verifying a complex request:

~~~java
record PaymentRequest(String orderId, long amountCents) {}

// In a separate test with mock paymentRequestGateway:
ArgumentCaptor<PaymentRequest> captor =
    ArgumentCaptor.forClass(PaymentRequest.class);

verify(paymentRequestGateway).charge(captor.capture());
assertEquals("ORD-7", captor.getValue().orderId());
assertEquals(125_000L, captor.getValue().amountCents());
~~~

This snippet illustrates a technique **not belonging to the `PaymentGateway` signature in the main example**. If a payload has only two fields and is a `record` with value-based `equals`, `verify(gateway).charge(expectedRequest)` is often even simpler than a captor.

Do not treat `@Nested` as an excuse to verify every single interaction: unit-level tests should guard **outcomes and meaningful interactions** at dependency boundaries, not the entire chain of method calls.

## 9. Common Lifecycle Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| JUnit does not discover tests in nested class | Class is not a valid `@Nested` class or test runner does not support Jupiter. | Use `@Nested` on a non-`static` inner class; check JUnit Platform configuration. |
| Child test uses the wrong mock | Created another mock manually and injected the wrong one, or mixed multiple initialization mechanisms. | Inject the real `@Mock` fields belonging to the test session and use `MockitoExtension` consistently. |
| Assertion passes, yet test reports `UnnecessaryStubbingException` | Stub in outer/parent `@BeforeEach` is not used by this test branch. | Move the stub into the group or test that actually needs it. |
| One test depends on an earlier run's result | Used `static` state, `PER_CLASS`, or uncontrolled shared mutable cache. | Keep tests independent; do not rely on execution order. |
| Test fails when execution order changes | Fixture has shared state or assumes ordered `@Test` execution. | Separate state, clarify setup; do not use `@Nested` to force order. |
| Child `@BeforeEach` overrides parent stub | Multiple stubs are overly broad or conditions overlap. | Stub only at the single level truly needed; avoid overlapping setup. |
| Deeply nested class is hard to read | Too many preconditions or grouping by implementation details. | Reduce depth; turn repeated data into simple factories or test helpers. |
| Test passes with mocks, but real adapter fails | Mocks return responses based on test assumptions without running real I/O. | Add integration/contract tests for the real ports. |

### Note on `@TestInstance(PER_CLASS)` and shared state

JUnit Jupiter defaults to creating a test instance per test (`PER_METHOD`). `@TestInstance(TestInstance.Lifecycle.PER_CLASS)` allows reusing one instance of the test class under certain configurations; this can be useful for expensive setup or specific lifecycle needs. However, when combined with `@Nested`, mocks, mutable fixtures, and parallel execution, **sharing state** easily makes tests depend on one another.

In typical Mockito unit tests, there is no need to switch lifecycles just to use `@Nested`. If you must use `PER_CLASS`, carefully verify state scoping and how `MockitoExtension` refreshes mocks between tests, avoiding the assumption that every field resets the way tests expect.

### Do not confuse `@BeforeAll` with `@BeforeEach`

`@BeforeAll` is for class-level setup; `@BeforeEach` is for per-test setup. Inside a non-`static` nested class, instance-level `@BeforeAll` support depends on the JUnit version and appropriate lifecycle configuration; for this example, **`@BeforeAll` is unnecessary** because stubs are scoped per test.

Do not place stateful mock stubbings in suite-level setup just to save a few lines: the small convenience can cost test independence, leak interactions, or cause strictness failures.

## 10. A Process for Refactoring Flat Tests to `@Nested`

If you have a `CheckoutServiceTest` class with many flat tests and a very long `@BeforeEach`, refactor in this order:

1. **List the behaviors:** invalid input, not found, not ready, payment succeeded, payment failed.
2. **Identify truly shared preconditions:** all tests need the service constructed with mocks; only tests hitting the repository need stubbed order data.
3. **Create one `@Nested` class per major business state.** Add another level if the same state has multiple distinct outcomes.
4. **Move stubs to the smallest scope where all child tests use them.** Do not keep leftover setup in the outer class.
5. **Review assertions and verifications:** what outcome must be right, and which external side effects must or must not happen?
6. **Run the entire test suite in a real project** to confirm no lifecycle errors, unused stubs, or skipped tests.
7. **Review nesting depth:** if a group contains only one test with no presentation or setup benefit, you can keep the test flat.

For many data combinations **that do not create distinct business contexts**, `@ParameterizedTest` with `@CsvSource` or `@MethodSource` may fit better. `@Nested` is meant to express **groups of conditions and behaviors**, not replace every parameterized data table.

## 11. Practice Exercises

Try the following independent experiments on `NestedMockitoContextsTest`:

1. **Observe the lifecycle:** add temporary logging to `createService`, `existingReadyOrder`, and `successfulPayment`; confirm they are called from outer to inner for the accepted-payment test, while `existingReadyOrder` does not run for the blank-ID group.
2. **Create an intentional unused stub:** move `when(orders.findById("ORD-7"))` up into the outer class's `@BeforeEach`. Observe that the blank-ID test does not use the stub and can fail with `UnnecessaryStubbingException`. Move it back to `WithReadyOrder`.
3. **Flip gateway outcome:** in `WhenPaymentRejected`, change the stub to `thenReturn(true)` while keeping `assertFalse` and no-event verification. Explain why the test fails, then restore it.
4. **Add a branch:** in `WithMissingOrder`, try a different ID and stub the repository to return `Optional.empty()` for that exact ID. Keep only verifications reflecting the contract not to call payment/events.
5. **Compare `verify`:** replace `verify(events).publishPaid("ORD-7")` with `verify(events, times(1)).publishPaid("ORD-7")` and explain why the two forms are equivalent.
6. **Reorganize:** write a flat-class version of the tests and compare duplicated setup lines, report readability, and risk of unused stubbings.
7. **Consider parameterized tests:** for multiple invalid IDs like `null`, `""`, and `"   "`, determine when `@NullAndEmptySource` or `@MethodSource` is clearer than creating too many nested classes.

**Completion criteria:** learners create at least two meaningful `@Nested` groups, explain outer-to-inner `@BeforeEach` execution, combine `MockitoExtension` and `@Mock` properly, scope stubs to each branch, and verify only contract-relevant interactions.

**Takeaway:** `@Nested` helps tell the story **"under what condition, what behavior occurs"**. Combining `@Nested` with Mockito works best when the outer class holds only setup needed by all tests, each inner group creates only stubbings actually used, and assertions/verifications protect business behavior rather than implementation details. That structure yields unit tests that are readable, independent, and resilient to refactoring.
