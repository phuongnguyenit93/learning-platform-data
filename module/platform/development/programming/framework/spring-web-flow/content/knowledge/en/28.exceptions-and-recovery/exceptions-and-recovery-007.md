# Using `TransitionExecutingFlowExecutionExceptionHandler` Appropriately

In **Spring Web Flow** (`SPRING_WEB_FLOW`), a service invoked from an action may throw an exception when a business operation fails. For instance, a room was just booked by another guest, a payment gateway is temporarily unresponsive, or reference data no longer exists. The flow must take the user to a state that explains the situation and lets them choose the next step.

For anticipated business errors, the usual pattern is catching the exception in the action, adding a message, and returning an event so the flow follows a standard transition. When you need to route an exception left unhandled in the current state to a dedicated recovery state, Spring Web Flow provides **`TransitionExecutingFlowExecutionExceptionHandler`**. This handler maps an exception type to a target state ID and executes a state transition inside the flow execution.

This lesson in the **Exceptions and Recovery** chapter explains how to configure the handler, how to inspect the exception and root cause, how to choose recovery states, and when to use or avoid it. Examples use Spring Web Flow XML with Java configuration; APIs align with the 2.5.x and 3.0.x lines.

## 1. When an Action Throws an Exception, What Must the Flow Handle?

Suppose a room-booking flow is at state `confirmBooking`. When the action calls the service, one of two things can happen:

- The service confirms successfully and returns booking details.
- The service throws an exception because the room is no longer available or the payment system is interrupted.

Without an appropriate handling mechanism, the exception is wrapped in `FlowExecutionException` and the flow execution may be unable to proceed along the normal path. The handler is responsible for deciding which exceptions it can process and which state takes control next.

```mermaid
flowchart TD
    A["Flow enters action-state confirmBooking"] --> B["Call bookingService.confirm"]
    B --> C{"Service returns result or throws?"}
    C -->|Success| D["Event success"]
    D --> E["Transition to bookingConfirmed"]
    C -->|Exception| F["FlowExecutionException"]
    F --> G{"Handler has mapping for exception?"}
    G -->|Yes| H["TransitionExecutingFlowExecutionExceptionHandler"]
    H --> I["Transition to corresponding recovery state"]
    G -->|No| J["Exception continues to outer handling layer"]
    I --> K["Show safe message / allow next steps"]
```

Crucially, the handler **controls flow state**. It does not automatically fix data, restore database transactions, issue refunds, or make a failed service succeed. Those belong to the application's services, transactions, and recovery policies.

## 2. What Is `TransitionExecutingFlowExecutionExceptionHandler`?

This class resides in package:

```java
org.springframework.webflow.engine.support
```

It implements `FlowExecutionExceptionHandler` and maps a specific exception type to a new state. Primary APIs:

| API | Role |
| --- | --- |
| No-arg constructor | Creates an initial handler with no mappings |
| `add(Class<? extends Throwable>, String targetStateId)` | Maps an exception type to a target state ID |
| `add(Class<? extends Throwable>, TargetStateResolver)` | Uses a resolver to determine the target state from the exception |
| `canHandle(FlowExecutionException)` | Checks whether the handler has a matching mapping |
| `handle(FlowExecutionException, RequestControlContext)` | Executes exception handling in the current request |
| `getActionList()` | Accesses the list of actions executed when the handler handles an exception |

Short example:

```java
TransitionExecutingFlowExecutionExceptionHandler handler =
        new TransitionExecutingFlowExecutionExceptionHandler();

handler.add(RoomNotAvailableException.class, "roomUnavailable");
```

If the exception matches `RoomNotAvailableException`, the handler transitions the flow to the state with ID `roomUnavailable`. That state must be declared in the flow handling the exception.

`add(...)` returns the handler itself, allowing multiple mappings to be chained in one expression. This works well when a state needs to route a few known error types to distinct recovery screens.

## 3. Register the Handler as a Spring Bean

Flow XML references the handler by bean name. You can create the bean via Java configuration:

```java
package com.example.booking.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.engine.support.TransitionExecutingFlowExecutionExceptionHandler;
import com.example.booking.RoomNotAvailableException;
import com.example.booking.PaymentGatewayUnavailableException;

@Configuration
public class BookingFlowExceptionConfiguration {

    @Bean
    public TransitionExecutingFlowExecutionExceptionHandler
            bookingExceptionHandler() {

        return new TransitionExecutingFlowExecutionExceptionHandler()
                .add(RoomNotAvailableException.class, "roomUnavailable")
                .add(PaymentGatewayUnavailableException.class,
                     "paymentUnavailable");
    }
}
```

The bean has two mappings:

- `RoomNotAvailableException` leads to `roomUnavailable`.
- `PaymentGatewayUnavailableException` leads to `paymentUnavailable`.

The configuration class must be component-scanned or imported into the Spring application context used by Web Flow. If the bean is not in the context visible to the flow builder, the `bean` attribute of `<exception-handler>` will fail to resolve.

If the application primarily uses XML, you can register a subclass of the handler and add mappings in its constructor:

```java
package com.example.booking;

import org.springframework.webflow.engine.support.TransitionExecutingFlowExecutionExceptionHandler;

public class BookingFlowExceptionHandler
        extends TransitionExecutingFlowExecutionExceptionHandler {

    public BookingFlowExceptionHandler() {
        add(RoomNotAvailableException.class, "roomUnavailable");
        add(PaymentGatewayUnavailableException.class,
            "paymentUnavailable");
    }
}
```

Then declare the bean:

```xml
<bean id="bookingExceptionHandler"
      class="com.example.booking.BookingFlowExceptionHandler" />
```

Pick the configuration style matching your project's application context layout. Mappings should be established at bean initialization rather than mutated per request.

## 4. Attach the Handler to a State with `exception-handler`

The Flow Definition Language allows adding an `<exception-handler>` child element to a state. Its `bean` attribute references a bean implementing `FlowExecutionExceptionHandler`.

Example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="confirmBooking">

    <var name="booking"
         class="com.example.booking.Booking" />

    <action-state id="confirmBooking">
        <evaluate expression="bookingService.confirm(flowScope.booking)"
                  result="flowScope.confirmation" />

        <transition on="success" to="bookingConfirmed" />

        <exception-handler bean="bookingExceptionHandler" />
    </action-state>

    <view-state id="roomUnavailable"
                view="booking/room-unavailable" />

    <view-state id="paymentUnavailable"
                view="booking/payment-unavailable" />

    <end-state id="bookingConfirmed" />
</flow>
```

When the action in `confirmBooking` throws a mapped exception, the handler attached to that state handles the exception and transitions the flow to the corresponding state. If the service returns a normal result, the `action-state` follows the `on="success"` transition as usual.

One handler can be attached to multiple states. Confirm that every target state in the mapping exists and makes sense in every flow where the handler is used. If two flows have different state sets, do not share a single mapping bean merely because exception names match.

## 5. Mapping Exceptions to Target States

`add(exceptionClass, targetStateId)` defines a pair:

- The exception type to handle.
- The state ID the flow will transition to when that exception occurs.

Example:

```java
@Bean
public TransitionExecutingFlowExecutionExceptionHandler
        bookingExceptionHandler() {

    return new TransitionExecutingFlowExecutionExceptionHandler()
            .add(RoomNotAvailableException.class, "chooseAnotherRoom")
            .add(PaymentGatewayUnavailableException.class,
                 "retryPaymentLater")
            .add(CustomerProfileMissingException.class,
                 "completeCustomerProfile");
}
```

The flow must declare all target states:

```xml
<view-state id="chooseAnotherRoom"
            view="booking/choose-room" />

<view-state id="retryPaymentLater"
            view="booking/payment-unavailable" />

<view-state id="completeCustomerProfile"
            view="booking/complete-profile" />
```

Do not guess state IDs from exception class names. The target state is the state's ID in the flow definition, which must match the exact string passed to `add`.

If a target state does not exist, the flow cannot execute a valid transition. Verify mappings against flow definitions at startup and in integration tests.

## 6. The Handler Searches for Exceptions in the Cause Chain

In practice, root exceptions are often wrapped by intermediate layers. For example, a service throws `RoomNotAvailableException`, and Web Flow wraps it in `FlowExecutionException`. An adapter or data-access layer may wrap the exception even deeper.

`TransitionExecutingFlowExecutionExceptionHandler` searches for mappings across the exception's **cause chain**. The `getTargetStateResolver(Throwable)` API describes checking exceptions along the cause chain to find a matching resolver.

Example:

```java
try {
    bookingService.confirm(booking);
} catch (RoomNotAvailableException ex) {
    throw new BookingOperationException(
            "Unable to confirm booking", ex);
}
```

If `BookingOperationException` has no mapping yet the cause chain contains a registered `RoomNotAvailableException`, the handler can match the root exception's mapping.

When inspecting failures, check the full `Caused by` chain:

```text
FlowExecutionException
  caused by BookingOperationException
    caused by RoomNotAvailableException
```

If code creates a new exception without preserving the cause, the original exception info is lost and the handler cannot match based on that cause. Use constructors accepting a `cause` parameter or equivalent mechanisms when wrapping exceptions.

## 7. The Handler Places Exception Attributes in Flash Scope

When handling an exception, the handler places two objects into flash scope:

| Attribute Name | Value |
| --- | --- |
| `flowExecutionException` | The `FlowExecutionException` object that was handled |
| `rootCauseException` | The root exception found in the cause chain; may be null |

These two attribute names correspond to constants:

```java
TransitionExecutingFlowExecutionExceptionHandler
        .FLOW_EXECUTION_EXCEPTION_ATTRIBUTE

TransitionExecutingFlowExecutionExceptionHandler
        .ROOT_CAUSE_EXCEPTION_ATTRIBUTE
```

In Flow EL, they can be accessed via:

```text
flashScope.flowExecutionException
flashScope.rootCauseException
```

Flash scope persists until the next view render and is then cleared. Therefore, the recovery state can use the exception data on the immediate next render for diagnostics or controlled logging.

**Never display raw stack traces, internal class names, or exception messages directly to users.** Those contents can expose system architecture, queries, paths, or sensitive data. Display a friendly business message and keep technical details in protected logs.

## 8. Designing Recovery States for Users

The target state should answer: what can the user do next after the error?

Example when a room is no longer available:

```xml
<view-state id="roomUnavailable"
            view="booking/room-unavailable">
    <transition on="chooseAnotherRoom"
                to="selectRoom" />
    <transition on="cancel"
                to="bookingCancelled" />
</view-state>
```

The `booking/room-unavailable` view can inform the user:

- The chosen room is no longer available.
- Booking details are preserved if the flow can safely continue.
- The user can select another room or cancel the process.

A recovery state should not automatically repeat the failed operation without user intent. Especially with payments or calls to external systems, outcomes may be unclear: a timeout does not always mean the transaction failed. Query transaction status or use an idempotency key before allowing retries.

## 9. Using `TargetStateResolver` When Target States Must Be Dynamic

Besides the overload taking `targetStateId`, the handler provides an overload:

```java
add(Class<? extends Throwable> exceptionClass,
    TargetStateResolver targetStateResolver)
```

`TargetStateResolver` lets you determine the target state with custom logic instead of a fixed string. It can be used when the same exception type must route to different states depending on flow context.

Conceptual examples:

- An inventory error during room selection routes to `chooseAnotherRoom`.
- The same inventory error during final confirmation routes to `reviewBooking`.
- A payment error in a specialized flow routes to a dedicated support state.

This is an advanced case. Use a dynamic resolver only when state selection rules genuinely depend on context. When static mappings are clear enough, `add(ExceptionType.class, "stateId")` is easier to read and test.

When writing a resolver, ensure the returned state ID exists in the current flow and can be entered in an error context. Never return arbitrary states derived from client data.

## 10. Distinguishing Exception Handlers from Catching Errors in Actions

The Spring Web Flow Reference Guide generally recommends catching business exceptions in actions and returning result events so the flow handles them via standard transitions. `TransitionExecutingFlowExecutionExceptionHandler` is an advanced option when routing exceptions left unhandled by the state.

**Approach A — Catch exception in a POJO action:**

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.execution.RequestContext;

public String confirmBooking(
        Booking booking,
        RequestContext context) {

    try {
        BookingConfirmation confirmation =
                bookingService.confirm(booking);

        context.getFlowScope().put("confirmation", confirmation);
        return "success";

    } catch (RoomNotAvailableException ex) {
        context.getMessageContext().addMessage(
                new MessageBuilder()
                        .error()
                        .defaultText("This room was just booked by another guest.")
                        .build());

        return "roomUnavailable";
    }
}
```

Flow:

```xml
<action-state id="confirmBooking">
    <evaluate expression="bookingAction.confirmBooking(booking, flowRequestContext)" />
    <transition on="success" to="bookingConfirmed" />
    <transition on="roomUnavailable" to="chooseAnotherRoom" />
</action-state>
```

Here, the exception is converted into the `roomUnavailable` event. The flow uses a normal transition to pick the state.

**Approach B — Let the exception propagate out of the action and use a handler:**

```java
public BookingConfirmation confirmBooking(Booking booking) {
    return bookingService.confirm(booking);
}
```

Flow:

```xml
<action-state id="confirmBooking">
    <evaluate expression="bookingAction.confirmBooking(flowScope.booking)"
              result="flowScope.confirmation" />
    <transition on="success" to="bookingConfirmed" />
    <exception-handler bean="bookingExceptionHandler" />
</action-state>
```

Here, the exception is handled by the exception handler attached to the state. No dedicated business event is returned from the action.

| Criterion | Catch Exception in Action | `TransitionExecutingFlowExecutionExceptionHandler` |
| --- | --- | --- |
| Handling point | Inside action method | State's exception handler |
| Result | Event like `roomUnavailable` | Maps exception class to state ID |
| Adding business messages | Action actively writes to `MessageContext` | Recovery state displays safe content; handler puts exception in flash scope |
| Scope | Handling rules tied to a specific action | Exceptions with registered mappings on states carrying the handler |
| When appropriate | Expected business errors needing messages and clear branches | Exceptions unhandled by actions that have matching recovery states |

Do not use a handler merely to avoid writing a simple `try/catch`. Pick whichever expresses the business contract and recovery path most clearly.

## 11. Distinguishing Handlers from `on-exception` Transitions

Flow definitions can express exception control in multiple forms. Distinguish:

- `on-exception` on a transition is a criterion for a transition to match an exception in the flow definition.
- `<exception-handler bean="..."/>` references a bean implementing `FlowExecutionExceptionHandler` to handle exceptions via handler logic.
- `TransitionExecutingFlowExecutionExceptionHandler` uses mappings in Java to translate exception classes to target states.

Do not declare multiple mechanisms simultaneously for the same exception without verifying exact precedence and scope. When multiple handlers exist, inspect which handlers are attached to the state, which are attached at the flow level if configured, and which can handle the specific exception.

For straightforward workflows, pick a single mechanism per error so the same exception is never handled twice or routed down an unintended branch.

## 12. Exceptions That Should Not Be Routed to Business States

Not every exception belongs on a business recovery screen.

For example, avoid broad mappings:

```java
.add(Exception.class, "genericError")
```

Overly broad mappings mask programming bugs, configuration mistakes, or severe infrastructure failures. Operators struggle to notice real failures because the flow keeps silently jumping to a generic page.

Prefer mapping only exception types with clear semantics:

- `RoomNotAvailableException`: the user can select another room.
- `PaymentGatewayUnavailableException`: the user can check payment status or return later.
- `CustomerProfileMissingException`: the user can complete their profile.

Errors like `NullPointerException`, invariant violations, or configuration errors should never be routed to a business state just to hide error screens. Let them flow through application logging and general exception handling for investigation.

## 13. Transactions and Side Effects Are Not Automatically Rolled Back by Handlers

The handler transitions the flow to another state, but that does not mean database transactions automatically roll back.

Suppose the service performs:

1. Writes partial booking data.
2. Calls the payment gateway.
3. Payment gateway times out.
4. Throws `PaymentGatewayUnavailableException`.

The handler can move the flow to `paymentUnavailable`. Yet database state and the payment gateway transaction must be governed by separate transaction/service policies.

Verify:

- Which service owns the transaction boundary.
- Whether the exception triggers transaction rollback per configuration.
- Whether a checked exception requires declaring `rollbackFor`.
- Whether external system calls have idempotency/reconciliation mechanisms.
- Whether a retry could create duplicate orders or double charges.

For example, if the exception is checked and business policy requires rollback:

```java
@Transactional(rollbackFor = PaymentGatewayUnavailableException.class)
public PaymentResult charge(PaymentRequest request) {
    // Perform payment operation under transaction policy.
}
```

This snippet illustrates transaction configuration only; a database transaction cannot undo a command already accepted by an external payment system. For distributed systems, status-checking or compensating mechanisms are needed.

## 14. Errors During Flow Initialization and Custom Handlers

`FlowExecutionExceptionHandler` is a flow-control API, not merely a logging callback. The `handle` method must leave the flow execution in a valid state by executing a transition through `RequestControlContext`.

If a custom handler is implemented incorrectly, the flow execution can end up in an invalid or stuck state. API documentation specifically highlights exceptions during flow session startup: a custom handler is responsible for restoring the flow to a consistent state, specifically transitioning to the start state; it must not simply return without a current state.

Therefore:

- Prefer the built-in `TransitionExecutingFlowExecutionExceptionHandler` whenever class → state mapping suffices.
- Implement a custom `FlowExecutionExceptionHandler` only when requirements exceed what built-in handlers support.
- If writing a custom handler, thoroughly understand `canHandle`, `handle`, and how `RequestControlContext.execute(Transition)` works.
- Test exceptions both in active states and during flow initialization.
- Never let a handler swallow an exception and abandon the flow in an undefined state.

## 15. Diagnosing When the Handler Is Not Invoked or Does Not Transition

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Exception still escapes | Bean not attached to state or fails to resolve | Check `<exception-handler bean="..."/>` and application context |
| Handler ignores exception | No mapping matches exception/cause chain | Inspect full `Caused by` chain and actual exception types |
| Handler runs but target state missing | Typo in `targetStateId` or state absent from flow | Cross-check mappings against flow state IDs |
| Routes to wrong screen | Overly broad exception mapping or flawed resolver logic | Audit specific mappings and resolver code |
| Root cause is null | Exception has no cause or wrapper dropped cause | Inspect how exceptions are wrapped |
| Error page shows technical messages | View reads and prints exception directly | Replace with safe messaging; keep details in logs |
| Flash attribute disappeared | View already rendered and flash scope cleared | Read attributes during the immediate next render |
| Error handled twice | Multiple handlers/transitions target the same exception | Audit handlers attached at state and flow levels |
| Retry creates duplicate transactions | Service not idempotent or transaction status unclear | Query status before retrying |
| Flow stuck after startup exception | Custom handler failed to move flow to a valid state | Review `FlowExecutionExceptionHandler` contract |

Logs should record flow ID, state ID, exception type, root cause class, selected target state, and correlation ID. Do not write stack traces or sensitive data to public logs.

Web Flow logging can be enabled in development:

```properties
logging.level.org.springframework.webflow=DEBUG
```

Logger names and verbosity vary by version. Do not leave verbose debug logging enabled in production longer than needed for investigation.

## 16. Testing Exception Mappings and Recovery States

Integration tests should prove both exception recognition and transitions to target states.

| Scenario | Exception | Expected Result |
| --- | --- | --- |
| Room just booked | `RoomNotAvailableException` | State `roomUnavailable` |
| Payment gateway paused | `PaymentGatewayUnavailableException` | State `paymentUnavailable` |
| Wrapped exception | `BookingOperationException` with `RoomNotAvailableException` cause | State `roomUnavailable` if cause chain preserved |
| Unmapped exception | `UnexpectedSystemException` | Not swallowed by this handler; propagates to outer error layer |
| Invalid target state ID | Mapped exception | Test catches broken flow definition |
| Root cause present | Exception with cause | Flash scope holds `rootCauseException` |
| No root cause | Exception without cause | Do not assume root cause attribute is always non-null |
| Payment retry | Gateway timeout | No duplicate transaction created |
| Exception in another state | Exception outside handler-configured state | Verify handler scope matches configuration |
| Error on flow startup | Exception at startup | Verify flow execution stays in valid state per handler |

In flow tests, you can use Web Flow test framework assertions to verify the current state, for example:

```java
assertCurrentStateEquals("roomUnavailable");
```

Beyond the target state, verify:

- The handler was actually invoked for the registered exception.
- Wrapped exceptions preserve the cause chain.
- Flash scope contains expected attributes before view rendering.
- Recovery view displays safe messages.
- Flow can continue or end per policy.
- Database and external systems suffer no duplicate side effects.

Unit testing the service only proves an exception is thrown; it does not prove Web Flow transitions to the right state.

## 17. Practice Exercise: Separate Business Errors from Handler-Managed Exceptions

Flow:

```xml
<action-state id="confirmOrder">
    <evaluate expression="orderService.confirm(flowScope.order)"
              result="flowScope.confirmation" />
    <transition on="success" to="orderConfirmed" />
    <exception-handler bean="orderExceptionHandler" />
</action-state>

<view-state id="stockUnavailable"
            view="order/stock-unavailable" />

<view-state id="paymentUnavailable"
            view="order/payment-unavailable" />

<end-state id="orderConfirmed" />
```

Handler bean:

```java
@Bean
public TransitionExecutingFlowExecutionExceptionHandler
        orderExceptionHandler() {

    return new TransitionExecutingFlowExecutionExceptionHandler()
            .add(StockUnavailableException.class, "stockUnavailable")
            .add(PaymentProviderUnavailableException.class,
                 "paymentUnavailable");
}
```

The service may throw either exception above. In addition, the action can catch another business exception and return an `invalidOrder` event handled by a standard transition.

**Questions:**

1. When the service throws `StockUnavailableException`, which state is selected?
2. If the exception is wrapped in `OrderConfirmationException` with its cause chain intact, which mapping can the handler find?
3. Which two attributes does the handler place into flash scope?
4. Why should you not map `Exception.class` to a generic error state?
5. When should you catch an exception in the action and return an event instead of using a handler?
6. If the payment gateway times out, why should the user not immediately click retry without checking transaction status?

**Solution hints:**

- `StockUnavailableException` maps to `stockUnavailable`.
- If the cause chain retains `StockUnavailableException`, the handler can resolve the mapping via the root exception.
- Flash scope contains `flowExecutionException` and `rootCauseException`.
- Overly broad mappings mask programming/infrastructure bugs and treat every failure as a business error.
- Catching in the action suits anticipated business errors needing custom messages and dedicated events. Handlers suit exceptions left unhandled by actions that map to recovery states.
- A timeout does not prove the transaction was rejected; check status or use idempotency to avoid double charges or duplicate orders.

**Key takeaway:** `TransitionExecutingFlowExecutionExceptionHandler` maps exception types to state IDs, executes transitions, and places the exception and root cause into flash scope. Use it when an unhandled exception needs to route the flow to a designed recovery state. For expected business errors, catching in the action and returning an event is usually clearer. Either way, recovery states, transactions, retries, and error-info security must be designed together.

## Official References

- [Spring Web Flow 2.5.x Reference Guide — Using an exception-handler Element](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/actions.html)
- [TransitionExecutingFlowExecutionExceptionHandler API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/engine/support/TransitionExecutingFlowExecutionExceptionHandler.html)
- [TransitionExecutingFlowExecutionExceptionHandler API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/support/TransitionExecutingFlowExecutionExceptionHandler.html)
- [FlowExecutionExceptionHandler API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/FlowExecutionExceptionHandler.html)
- [State API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/State.html)

Cross-check documentation for your exact Web Flow version, especially when the application uses custom exception handlers, flow-level exception handling, or custom transaction integration.
