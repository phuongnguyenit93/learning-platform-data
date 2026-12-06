# The Role of action-state in Screenless Processing

In **Spring Web Flow**, a web journey typically moves through multiple steps: the user enters data, confirms, the system processes business logic, and then displays the result. Not every step requires an HTML page or a form. An **`action-state`** represents a step where the flow needs to **execute server-side logic and transition based on the outcome**, instead of pausing to wait for user interaction on a screen.

This is a key part of how Spring Web Flow models multi-step journeys using **states, events, transitions, and subflows**: the UI is responsible for interaction, while automated processing steps are placed in dedicated states with clear, testable paths.

## 1. What problem does action-state solve?

Suppose an order placement flow consists of the following steps:

1. The user reviews the shopping cart and clicks **Confirm**.
2. The system checks and reserves items in inventory.
3. If inventory reservation succeeds, the system displays the confirmation details; if out of stock, it returns to the cart screen.
4. If the inventory service is temporarily unavailable, it displays an error screen so the user can retry.

Step 2 is a business operation, **not a screen**. If navigation logic is scattered across controllers, each branch for success, failure, and retry must independently decide the next page. In Spring Web Flow, you place the inventory reservation operation in an `action-state`; the outcome of the operation is represented as an **event**, and the navigation paths are described using **transitions** in the flow definition.

```mermaid
flowchart LR
    A["view-state: reviewOrder<br/>User confirms"] -->|"confirm"| B["action-state: reserveInventory<br/>Call inventory service"]
    B -->|"reserved"| C["view-state: showReceipt<br/>Display result"]
    B -->|"unavailable"| A
    B -->|"failed"| D["view-state: technicalError<br/>Notify and retry"]
    D -->|"retry"| B
```

Key point to remember: **an action-state does not render a screen and does not automatically create a background job**. It executes when the flow enters that state, usually within the current HTTP request processing cycle. The flow continues following transitions until it reaches a state that needs to display a view/wait for interaction or terminates.

## 2. Distinguishing action-state from other state types

| Component | Primary responsibility | Waits for screen interaction? | Example |
| --- | --- | --- | --- |
| `view-state` | Renders a view; accepts user interaction events, binding, and validation | Yes | Enter address, confirm order |
| `action-state` | Invokes business logic and produces an event for the next transition | No | Reserve inventory, calculate fees, record order |
| `decision-state` | Evaluates a condition to choose a branch | No | Branch by limit or permission |
| `subflow-state` | Calls a subflow and receives an outcome when the subflow ends | Depends on states inside the subflow | Run an additional verification workflow |
| `end-state` | Ends the flow or returns an outcome to the parent flow | Does not continue in the current flow | Completed, cancelled |

**When should you choose `action-state`?** When there is an operation to execute: calling a service, checking complex business rules, saving data, calling an API, or recording a result. If you only need to evaluate a conditional expression to pick a branch without performing a corresponding business task, `decision-state` usually expresses the intent more clearly.

## 3. Lifecycle of an action-state

Passing through an `action-state` typically proceeds as follows:

1. A transition from the previous state moves the flow into the `action-state`.
2. Spring Web Flow executes the declared action, such as a call to a Spring bean.
3. The action returns a result that Spring Web Flow interprets as an **event**; for an action that directly returns an `Event`, the event name is `Event.getId()`.
4. The flow looks up the `transition` matching that event and moves to the target state.
5. If the target state is also an automated state, execution can continue within the same processing turn; if it is a `view-state`, the flow renders the view and waits for interaction.

Skeleton example:

```xml
<action-state id="reserveInventory">
    <evaluate expression="inventoryAction.reserve(flowScope.order)" />
    <transition on="reserved" to="showReceipt" />
    <transition on="unavailable" to="reviewOrder" />
    <transition on="failed" to="technicalError" />
</action-state>
```

Here:

- `id="reserveInventory"` identifies the processing state.
- `evaluate` invokes the `reserve(...)` method on the `inventoryAction` Spring bean.
- `flowScope.order` provides the order data managed by the flow.
- The `transition on="..."` elements describe the possible business outcomes and their corresponding target states.

**Do not leave realistic outcomes unhandled.** An event without a matching transition can prevent the flow from proceeding; Java exceptions also do not automatically become a `failed` or `error` event. Exception handling must be designed explicitly.

## 4. Complete example: reserving inventory after confirmation

### 4.1. Defining the flow in XML

Suppose the application has the `com.example.checkout.Order` model, the `inventoryAction` Spring bean, and the corresponding views. Below is a streamlined flow focused on the role of `action-state`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Create order in flow scope -->
    <var name="order" class="com.example.checkout.Order" />

    <!-- View state for the user to review and confirm the order -->
    <view-state id="reviewOrder" view="checkout/review" model="order">
        <transition on="confirm" to="reserveInventory" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <!-- No view rendered: invoke business logic and transition by event -->
    <action-state id="reserveInventory">
        <evaluate expression="inventoryAction.reserve(flowScope.order)" />
        <transition on="reserved" to="showReceipt" />
        <transition on="unavailable" to="reviewOrder" />
        <transition on="failed" to="technicalError" />
    </action-state>

    <view-state id="showReceipt" view="checkout/receipt">
        <transition on="finish" to="completed" />
    </view-state>

    <view-state id="technicalError" view="checkout/error">
        <transition on="retry" to="reserveInventory" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

In this example, `reviewOrder` is where the user interacts and where the system receives the `confirm` event. When a valid event transitions to `reserveInventory`, Spring Web Flow executes the inventory reservation operation automatically; no extra user click is required to start the action.

Note: `<var>` initializes a variable in the flow; the `Order` class and views must exist in the actual application. Form data binding/validation must be configured appropriately for the application's model and business requirements before allowing the `confirm` event to proceed to the data-writing step.

### 4.2. Action returning business events

A clear way to control branching is to have the method invoked by `evaluate` return `org.springframework.webflow.execution.Event`. Illustrative example:

```java
package com.example.checkout;

import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.Event;

@Component("inventoryAction")
public class InventoryAction {

    private final InventoryService inventoryService;

    public InventoryAction(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    public Event reserve(Order order) {
        try {
            // requestKey represents a single order attempt,
            // helping the service recognize retries of the same request.
            Reservation reservation = inventoryService.reserve(
                order.getItems(), order.getRequestKey());

            order.setReservationCode(reservation.getCode());
            order.setErrorMessage(null);
            return new Event(this, "reserved");

        } catch (OutOfStockException ex) {
            order.setErrorMessage("Some items are out of stock.");
            return new Event(this, "unavailable");

        } catch (InventoryTemporarilyUnavailableException ex) {
            return new Event(this, "failed");
        }
    }
}
```

The `Order`, `Reservation`, `InventoryService` types and the exceptions are illustrative business components that must be implemented according to the application. The key part lies in the **event contract** between the action and the flow:

| Result from service | Event returned by action | Transition | User-visible behavior |
| --- | --- | --- | --- |
| Reservation succeeded | `reserved` | `showReceipt` | Order confirmation page |
| Out of stock | `unavailable` | `reviewOrder` | Return to order and display message |
| Inventory service temporarily failed | `failed` | `technicalError` | Error notification page, retry possible |

Thus, the Java action decides **what happened**; the XML flow decides **where to go next after that result**. You can change screens or add processing branches in the flow without mixing view paths into service code.

### 4.3. Execution path within a request

When the user submits the `confirm` event from the `reviewOrder` screen, the flow proceeds as follows:

```text
HTTP request: confirm
  -> view-state reviewOrder receives the event and handles binding/validation
  -> transition: reviewOrder -> reserveInventory
  -> evaluate: inventoryAction.reserve(flowScope.order)
  -> Event("reserved") / Event("unavailable") / Event("failed")
  -> transition matching the event
  -> moves to the corresponding view-state to render the result
```

Because `reserveInventory` does not wait for the user, it is typically just an intermediate state in this processing turn. The journey can continue through multiple consecutive action-states; the design should avoid automatic loops without a stopping condition.

## 5. How do actions, return data, and events differ?

Not every action needs to construct an `Event` itself. For a calculation operation that returns data, you can store the result in a scope and use the default success event of the evaluation step:

```xml
<action-state id="calculateShipping">
    <evaluate expression="shippingService.quote(flowScope.order)"
              result="flowScope.shippingQuote" />
    <transition on="success" to="reviewShipping" />
</action-state>
```

In this case, there are **two results to distinguish**:

- **Business data**: the quote object placed into `flowScope.shippingQuote` via the `result` attribute.
- **Navigation event**: the `success` event indicating the evaluation step executed successfully and used by the transition.

If the primary goal is to branch based on a property of a result object, a readable pattern is an `action-state` performing the calculation, followed by a `decision-state` evaluating the condition:

```xml
<action-state id="checkOrderLimit">
    <evaluate expression="limitService.check(flowScope.order)"
              result="flowScope.limitCheck" />
    <transition on="success" to="routeByLimit" />
</action-state>

<decision-state id="routeByLimit">
    <if test="flowScope.limitCheck.allowed"
        then="nextStep"
        else="limitRejected" />
</decision-state>
```

In practice, you should decide upfront whether the action method returns an **`Event` for direct routing** or returns **data to store in scope for subsequent evaluation**. Do not implicitly assume a `false` value, an empty object, or an arbitrary exception becomes an `error` event; the navigation contract must be defined and tested according to the type of action being used.

## 6. Coordinating with form binding and validation

In a multi-step flow, `view-state` is responsible for collecting user input; `action-state` typically processes data that has already passed input checks. The recommended sequence is:

1. In `view-state`, bind form data to the model and validate input constraints.
2. Allow only valid events to proceed to `action-state`.
3. In `action-state`, validate further business rules that depend on external systems (inventory, credit limits, payment status, etc.).
4. Return a success event or a handleable issue event; for errors requiring the user to fix data, transition back to a `view-state` with an appropriate message.

**Form validation and business checks do not replace each other.** For example, checking that order quantity is a positive integer can be done during form binding; whereas actual available stock must be verified by the inventory service when reserving. When returning to `reviewOrder`, the form must still retain the necessary data for the user to adjust.

Avoid placing all error-display validation inside `action-state` when the framework already provides binding and validation mechanisms in `view-state`; doing so makes error messages, state transitions, and validation logic harder to follow.

## 7. Managing data by scope

An action-state often reads and writes data that subsequent states will use. Choose the scope based on how long the data needs to live:

| Scope | Usage lifespan | How it is used in the journey |
| --- | --- | --- |
| `requestScope` | Only within the currently executing request | Temporary data for a single calculation turn |
| `flashScope` | Short-lived data for the next view render of the flow | Success or error messages to display on the view |
| `viewScope` | Data tied to an active `view-state` | Screen-specific state of an input view |
| `flowScope` | Throughout the current flow execution | Order, reservation code, completed selections |
| `conversationScope` | Within the conversation, shareable with related subflows | Data spanning subflows in the same journey |

For example, `flowScope.order` in `evaluate` references the current order. The Java method can update that object so the target state can read the processed information. If you need to store a new object returned from a service, you can use `result="flowScope.someValue"` as in the shipping calculation example.

**Choose the smallest sufficient scope.** Do not store data required across multiple steps solely in request scope; nor should you arbitrarily put large objects, sensitive information, or non-serializable resources into conversation scope. Saving and restoring flow execution depends on Spring Web Flow's repository configuration, so models kept in scope must be compatible with that storage strategy.

## 8. Error handling, retries, and consistency

Because `action-state` often performs operations with side effects, every error branch needs to be considered from a business perspective:

**Expected errors.** For example, out of stock, insufficient limit, or expired promo code. The action can translate these into business events like `unavailable` or `rejected`, allowing the flow to return to the corresponding screen.

**Recoverable technical errors.** For example, temporary disconnection from the inventory service. The action can return a `failed` event for a categorized error, and the flow then leads to a screen allowing retry or cancellation.

**Unhandled exceptions.** Exceptions thrown from an action do not automatically turn into an `error` event. They will be picked up by the flow/application exception-handling mechanism or cause execution to fail. Define an explicit handling policy instead of catching all `Exception` types and always returning `success`.

**Retry after failure.** If the user can trigger a `retry` event, an operation that partially succeeded may be invoked again. Design **idempotency** at the service layer—for instance, passing a stable `requestKey` per order and ensuring retries with the same key do not create duplicate reservations or payments.

**Transactions.** An `action-state` does not create a business transaction on its own. For operations requiring atomicity, place transaction boundaries on the service, typically via Spring's `@Transactional` mechanism, and clearly define boundaries when calling external systems. Never keep a database transaction open while waiting for the user in a `view-state`.

**Long-running tasks.** An action-state typically runs synchronously during flow execution. For time-consuming work, dispatch the task to a separate queue/job, save a tracking ID, and navigate to a waiting screen or progress-checking state. Do not assume action-state provides asynchronous execution out of the box.

## 9. Combining with subflows and Spring MVC

An action-state is part of a flow, not a standalone controller. In a Spring MVC-integrated application, components such as `FlowHandlerMapping`, `FlowHandlerAdapter`, and `FlowExecutor` route requests to the appropriate flow. When an event triggers a transition into an `action-state`, **Spring Web Flow** executes the action and continues navigating according to the flow configuration.

A large process can move additional approval or verification steps into a `subflow-state`. The subflow can still contain its own `view-state` and `action-state` elements and then return an outcome to the parent flow. The general rule remains the same: **states describe journey steps; events describe outcomes; transitions describe directions**.

Example separation of responsibilities:

| Class/component | Responsibility |
| --- | --- |
| Spring MVC and Web Flow adapters | Route HTTP requests into the flow executor |
| Flow XML | Define states, events, transitions, failure and completion branches |
| `InventoryAction` | Coordinate business calls and translate results into events |
| `InventoryService` | Enforce reservation rules, transactions, idempotency, and inventory system access |
| View / form | Collect input, display status, and capture user interaction |

Separating responsibilities this way simplifies controllers and keeps multi-step navigation logic in a flow definition that is easy to inspect, modify, and test.

## 10. Testing action-states and flow resilience

Testing should be done at **two levels**: the isolated action and the state-transition journey.

**Test the action in isolation** with a mocked service, asserting that the event and model data are updated properly. Example for a successful reservation case:

```java
// Illustrates the unit test idea with JUnit and a mocked service.
Order order = givenValidOrderWithStableRequestKey();
given(inventoryService.reserve(order.getItems(), order.getRequestKey()))
    .willReturn(new Reservation("RES-001"));

Event event = inventoryAction.reserve(order);

assertEquals("reserved", event.getId());
assertEquals("RES-001", order.getReservationCode());
```

The snippet above is a test outline: data-builder helpers and service mocks need to be implemented in the actual test project.

**Flow tests** should start at `reviewOrder`, send the `confirm` event, have the action return each outcome, and assert the next active state. You can use Spring Web Flow's flow testing support and mock external contexts appropriate for your library version.

| Scenario | Outcome to verify |
| --- | --- |
| Invalid form | Remains at `reviewOrder`, reservation service not called |
| Action returns `reserved` | Transitions to `showReceipt`, reservation code present in flow |
| Action returns `unavailable` | Returns to `reviewOrder`, order data and error message still available |
| Action returns `failed` | Transitions to `technicalError` |
| User selects `retry` | Re-invokes action with proper idempotency key, no duplicate transaction created |
| Action throws unexpected exception | Error-handling mechanism triggers properly, not treated as success |
| Flow with subflow or resume after request | Data requiring persistence is placed in the right scope and remains valid |

Beyond state outcomes, check the **number of service invocations**, written data, and behavior when receiving the same event multiple times. This is often where duplicate-processing bugs surface in real transactional journeys.

## 11. Common design mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Performing data-write operations directly in `view-state` without clear timing | Hard to distinguish form handling from business processing; may call service before data is valid | Move automated business steps to `action-state` when appropriate |
| Putting UI navigation logic inside the service | Service becomes coupled to views with hard-to-manage branches | Return events; let the XML flow map events to transitions |
| Failing to declare paths for failure events | Flow has no matching transition | Enumerate and test significant business outcomes |
| Assuming Java exceptions automatically produce an `error` event | The `on="error"` branch may never execute | Translate expected errors into events or configure explicit exception handling |
| Putting multi-step data in `requestScope` | Data is lost on the next request | Choose `flowScope` or a scope matching the data's lifecycle |
| Letting an action continuously call itself after failure | Infinite automatic loop or excessive API calls | Transition to a decision screen, limit retries, and enforce idempotency |
| Creating side effects that cannot be safely retried | Duplicate orders, reservations, or payments | Use business keys, transactions, and duplicate-submission protection in the service |
| Running long tasks synchronously inside an action | Slow requests, potential timeouts | Offload to a background job and use the flow to track status |

## 12. Guiding principles

When designing a multi-step journey, ask: **does the current step require user interaction, only branching, or executing business logic?** For a step that executes business logic without needing a screen, `action-state` is the natural choice. A solid design typically features a clear action, business-meaningful events, transitions covering all significant outcomes, scopes chosen according to data lifecycle, and a service that guarantees safe retries.

Organized this way, Spring Web Flow clearly expresses both the **happy path** and **error-recovery paths**; developers can read the flow definition to understand the entire journey without tracing multiple controllers and navigation statements scattered throughout the codebase.
