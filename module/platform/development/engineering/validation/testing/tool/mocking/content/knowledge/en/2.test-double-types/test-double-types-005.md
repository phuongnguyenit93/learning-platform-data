# Mock: declaring expectations and verifying interactions

In some unit tests, a return value is not enough to prove correct behavior. A service may return `void`, send a command to a payment gateway, publish an event, write an audit log, or ask another system to perform a task. In those cases, what needs testing is **whether the unit collaborated with its dependencies properly**.

A **mock** is a test double that records calls so a test can verify that expected interactions occurred. With Mockito in Java, we typically create the mock first, run the real code under test, and then use `verify(...)` to check the calls, arguments, and invocation counts. This approach protects interaction commitments that genuinely belong to business rules while avoiding coupling tests to every implementation detail.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain when interaction testing is needed instead of only checking return values or state.
- Understand "expectations" in mock testing and how Mockito expresses them with `verify(...)` after execution.
- Verify calls, arguments, invocation counts, and cases where an interaction must not occur.
- Use `InOrder` when interaction order is part of the business contract.
- Recognize overly strict verifications that make tests fragile during refactoring.

## 2. Why verify interactions?

Consider `ShipmentService`: after receiving a request to ship a valid order, the service must dispatch a request to the carrier. Only after dispatching succeeds does the service publish a `ShipmentCreated` event to other components.

The return type of `ship(...)` is `void`. If a test simply calls the method without assertions, it does not prove that the shipping request was sent. Mocks let us replace the delivery gateway and event publisher with objects capable of recording calls.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as Real ShipmentService
    participant D as DeliveryGateway mock
    participant E as EventPublisher mock
    T->>S: ship(order)
    S->>D: dispatch(request)
    D-->>S: completed
    S->>E: publish(ShipmentCreated)
    E-->>S: completed
    T->>D: verify dispatch(request)
    T->>E: verify publish(event)
```

Mocks are especially useful when an interaction is a side effect or obligation of the unit: sending the right command, not sending a command when input is invalid, or only publishing an event after a prior operation succeeds.

| Situation | Why verification is needed |
| --- | --- |
| A method returns `void` but must send a command to another system | There is no return value to confirm the command was sent |
| An error branch must prevent charging money or deleting data | Must guarantee dangerous side effects do not happen |
| A service publishes a domain event after saving successfully | Publishing the event is part of the business flow's contract |
| An operation must be executed only once | Repeated calls could double-charge, duplicate notifications, or duplicate data |

Not every call needs verification. Whether an internal helper method is called is usually not an external commitment. Verify interactions that matter to users or collaborating systems.

## 3. Expectations in mocks and how Mockito implements them

In interaction-based testing, a test describes the expected exchanges between the unit under test and its collaborators. For example: "when a valid order is shipped, the delivery gateway receives the exact request once." If the actual interaction differs from the expectation, the test fails.

Many libraries express expectations declaratively before running the action. Mockito generally follows the **Arrange – Act – Assert/Verify** style:

1. **Arrange:** create mocks and stub responses if the service needs data from a dependency.
2. **Act:** invoke the method on the real object under test.
3. **Assert/Verify:** check results, exceptions, and important interactions with `verify(...)`.

For example, `when(inventory.hasStock(...)).thenReturn(true)` configures the mock to answer a call. That is **stubbing**. Meanwhile, `verify(payment).charge(...)` checks that a call occurred. That is **verification**. The two operations serve different purposes, even though they use the same mock.

```mermaid
flowchart TD
    A[Arrange: create mocks and necessary stubs] --> B[Act: call real service]
    B --> C[Assert: check output or exception]
    C --> D[Verify: check meaningful interactions]
```

Mockito does not require declaring every expectation before calling the service. `verify(...)` reads the recorded interaction history after the action has executed and checks it against what the test requires.

## 4. Example with Java, JUnit 5, and Mockito

### 4.1. Production code

The example uses Java 17+ with `record`. `ShipmentService` depends on two interfaces: `DeliveryGateway` to dispatch shipments and `EventPublisher` to publish events. Constructor injection lets tests pass mocks into the service while the service's own logic remains real code.

```java
import java.util.List;

record Order(String id, String address, List<String> items) {}
record DeliveryRequest(String orderId, String address) {}
record ShipmentCreated(String orderId) {}

interface DeliveryGateway {
    void dispatch(DeliveryRequest request);
}

interface EventPublisher {
    void publish(ShipmentCreated event);
}

final class ShipmentService {
    private final DeliveryGateway delivery;
    private final EventPublisher events;

    ShipmentService(DeliveryGateway delivery, EventPublisher events) {
        this.delivery = delivery;
        this.events = events;
    }

    void ship(Order order) {
        if (order.items().isEmpty()) {
            throw new IllegalArgumentException("Đơn hàng không có sản phẩm");
        }

        DeliveryRequest request =
            new DeliveryRequest(order.id(), order.address());
        delivery.dispatch(request);

        events.publish(new ShipmentCreated(order.id()));
    }
}
```

The service validates the order first, dispatches the delivery request, and then publishes the event. If `dispatch(...)` throws an exception, the flow stops and the event is not published. These are two behaviors that tests can verify.

### 4.2. Verifying successful interactions

Suppose the project declares JUnit Jupiter, `mockito-core`, and `mockito-junit-jupiter` in its test dependencies.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class ShipmentServiceTest {
    @Mock
    DeliveryGateway delivery;

    @Mock
    EventPublisher events;

    ShipmentService service;

    @BeforeEach
    void setUp() {
        service = new ShipmentService(delivery, events);
    }

    @Test
    void guiYeuCauGiaoHangVaPhatSuKien() {
        Order order = new Order(
            "O-42", "12 Nguyen Hue, Quan 1", List.of("BOOK-1")
        );

        service.ship(order);

        verify(delivery).dispatch(
            new DeliveryRequest("O-42", "12 Nguyen Hue, Quan 1")
        );
        verify(events).publish(new ShipmentCreated("O-42"));
    }

    @Test
    void donHangRongKhongGoiDependency() {
        Order order = new Order("O-43", "12 Nguyen Hue", List.of());

        assertThrows(IllegalArgumentException.class, () -> service.ship(order));

        verifyNoInteractions(delivery, events);
    }
}
```

By default, `verify(delivery).dispatch(expectedRequest)` requires the matching call to occur **exactly once**. Arguments are compared via `equals`; because `DeliveryRequest` is a record, Java automatically provides value-based equality across its components. The test also verifies that the event carries the right order ID.

### 4.3. Verifying an interaction does not occur when a dependency fails

For methods returning `void`, `doThrow(...)` can simulate a failure from the mock. The test then confirms the error propagates out and the event is not published.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

@Test
void khongPhatSuKienNeuGuiYeuCauVanChuyenThatBai() {
    Order order = new Order("O-44", "12 Nguyen Hue", List.of("BOOK-1"));
    doThrow(new DeliveryUnavailableException())
        .when(delivery)
        .dispatch(any(DeliveryRequest.class));

    assertThrows(DeliveryUnavailableException.class, () -> service.ship(order));

    verify(delivery).dispatch(any(DeliveryRequest.class));
    verify(events, never()).publish(any(ShipmentCreated.class));
}
```

In this example, `DeliveryUnavailableException` is an application-defined runtime exception. `any(DeliveryRequest.class)` allows stubbing or verifying any request of that type. When specific argument values are what need protecting, verify with exact values as in the previous test.

## 5. Common verification modes

Mockito provides several ways to check call counts and call existence:

| Syntax | Meaning | Suitable example |
| --- | --- | --- |
| `verify(mock).send(value)` | Call occurred exactly once (default) | Sending one request per order |
| `verify(mock, times(2)).send(value)` | Call occurred the exact specified number of times | A contract requiring two separate messages to be sent |
| `verify(mock, never()).delete(id)` | Call did not occur | Not deleting data when validation fails |
| `verify(mock, atLeastOnce()).record(event)` | Occurred at least once | Only use when an exact count is not a commitment |
| `verify(mock, atMost(2)).retry()` | Did not exceed the specified count | Limiting retry attempts is a business rule |
| `verifyNoInteractions(mock)` | No interactions at all with the mock | Invalid input must be rejected early |

Example using `times(...)`:

```java
verify(notificationGateway, times(2)).send(any(Notification.class));
```

Only assert a call count when that number is meaningful. If the requirement simply says "send a notification", checking for exactly once may make sense because duplicate sends cause side effects. However, if a collaborator can be called multiple times internally with the same business outcome, verifying a specific call count couples the test to the implementation.

### Checking order with `InOrder`

Sometimes order is part of the contract: for example, the delivery request must be dispatched successfully before publishing `ShipmentCreated`. You can use `InOrder`:

```java
InOrder order = inOrder(delivery, events);

order.verify(delivery).dispatch(expectedRequest);
order.verify(events).publish(expectedEvent);
```

`InOrder` checks the relative order of the calls declared on the verification object. Do not use it just to pin down an incidental internal order. If two calls are independent and business rules do not care about ordering, verifying each interaction separately keeps tests more flexible.

## 6. Arguments and matchers in verification

Normally, Mockito compares arguments against expected values using `equals`. This is very clear when arguments are value types or records. If certain fields do not matter for a scenario, argument matchers can be used:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

verify(delivery).dispatch(any(DeliveryRequest.class));
verify(events).publish(eq(new ShipmentCreated("O-42")));
```

When using a matcher in a call, all parameters of that call must be expressed using matchers. For example:

```java
verify(audit).record(eq("O-42"), any(String.class));
```

Avoid using broad matchers for every argument. `any()` can let a test pass even when the service passes the wrong order ID or corrupted critical data. Keep concrete arguments where they reflect the contract under test. When you need to inspect the structure of a complex object passed out, `ArgumentCaptor` is the appropriate choice; dedicated coverage of captors can be learned separately.

## 7. Verify just enough to keep tests resilient

Mocks are very useful, but tests can become fragile if they verify every call the service makes. For instance, a test usually does not need to know which helpers a service calls, how many times it reads getters, or how many internal steps an operation is split into.

| Practices that cause brittle tests | More resilient practices |
| --- | --- |
| Verifying every call on every mock in every test | Verify interactions that produce side effects or business commitments |
| Always checking the order of every call | Only use `InOrder` when order is meaningful |
| Using `verifyNoMoreInteractions(...)` as a default assertion | Only use when you truly need to forbid any extra interaction |
| Checking arguments with overly broad matchers | Specifically verify values that matter |
| Verifying details of an internal collaborator | Prefer asserting observable outcomes of the service |

`verifyNoMoreInteractions(...)` often makes tests brittle because an extra call added for logging, metrics, or optimization can fail the test even though business behavior has not changed. Only use it when the requirement genuinely demands that the collaborator receive no additional calls whatsoever.

A useful self-check question is: **if we change the internal implementation while keeping external behavior identical, is this assertion still true and still necessary?** If the answer is no, the test may be verifying an implementation detail instead of a contract.

## 8. Common mistakes when using mocks

- **Only verifying without checking results or errors:** a test might prove a call happened while missing that the service returns wrong data. Assert outputs whenever observable outputs exist.
- **Confusing stubbing with verification:** `when(...).thenReturn(...)` configures a response; it does not prove the service called the method. Use `verify(...)` for that purpose.
- **Mocking the class under test itself:** the logic you need to protect may never run. Create a real instance of the service and mock its collaborators.
- **Verifying getters or helpers outside the contract:** tests become coupled to internal structure and hard to refactor.
- **Using `atLeastOnce()` to mask abnormal call counts:** if sending twice is a bug, verify once.
- **Using `verifyNoInteractions(...)` too broadly:** sometimes a dependency is allowed to receive setup or metric calls; only verify zero interactions when that is genuinely a requirement.

## 9. Workflow for writing an interaction test

1. Identify which side effects or communications are business obligations of the service.
2. Create mocks for the exact collaborators at that boundary.
3. Stub responses only when the service needs a response to proceed or handle an error.
4. Invoke the method on the real service with the scenario's data.
5. Assert observable outputs or exceptions.
6. Verify calls, arguments, counts, and order — only at the level of the contract needing protection.
7. Re-read the test and imagine an internal refactor. If the refactor preserves behavior yet turns the test red, revisit the assertions.

Mocks help test interaction commitments that assertions on return values cannot express. With Mockito, `verify(...)`, invocation count modes, matchers, and `InOrder` provide clear ways to verify them. A good interaction test focuses on side effects and business contracts, combines output assertions where appropriate, and leaves implementation details free to evolve during refactoring.
