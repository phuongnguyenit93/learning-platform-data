# Roadmap from a Minimal Flow to a Tested Multi-Step Application

In the **Web Flow Map** chapter, this lesson builds a booking journey with **Spring Web Flow** from an initial flow with a single transition to a multi-step application featuring binding, validation, subflows, and tests. This covers the scope of the `SPRING_WEB_FLOW` module: modeling web journeys through states, events, transitions, and subflows; integrating with Spring MVC; managing scoped data; and recovering flows on error.

A flow describes which step the user is on and which events are allowed to move them to the next step. Spring MVC receives HTTP requests and renders views; Spring Web Flow manages the flow execution, execution key, and transitions across requests. As a result, controllers do not have to hold all navigation logic for a long process themselves.

## 1. Understand the Components Before Writing a Flow

Spring Web Flow distinguishes between a **flow definition** and a **flow execution**:

- A flow definition is the configuration describing states, events, transitions, variables, and actions of a process.
- A flow execution is a specific running instance of that definition for a user. One definition can have many independent executions.
- An event is a signal sent from the UI, such as `submit`, `edit`, `confirm`, or `cancel`.
- A transition determines the target state when the flow receives a matching event.

Common states:

| State | Role |
| --- | --- |
| `view-state` | Displays a view and accepts user input. |
| `action-state` | Runs one or more server-side actions and picks a transition based on the result. |
| `decision-state` | Branches based on a condition, such as whether a user is eligible. |
| `subflow-state` | Invokes a child flow and waits for the child flow to finish. |
| `end-state` | Ends the flow or returns an outcome to a parent flow. |

A flow usually starts at a `view-state`, passes through processing states, and finishes at an `end-state`. Not every flow needs every state type. Use states that clearly represent a business step; avoid splitting so finely that every Java method call becomes a state.

## 2. Create a Minimal Flow

Suppose the application has a `booking` flow for a booking process. In a Spring MVC application that already has a view resolver, create `booking-flow.xml` inside the registered flow directory, e.g., `WEB-INF/flows/booking/booking-flow.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="start" view="booking/start">
        <transition on="continue" to="done" />
    </view-state>

    <end-state id="done" view="booking/done" />
</flow>
```

`start` is the state displaying the `booking/start` view. When the view submits the `continue` event, the flow moves to `done` and displays the completion view. The name in `on` must match the event sent by the UI; the name in `to` must be the ID of a state declared in the flow.

A minimal JSP form can send the event as follows:

```jsp
<form method="post">
    <input type="hidden" name="_flowExecutionKey" value="${flowExecutionKey}" />
    <button type="submit" name="_eventId_continue" value="true">
        Continue
    </button>
</form>
```

`_flowExecutionKey` identifies the flow execution being resumed. The control name `_eventId_continue` instructs Spring Web Flow to fire the `continue` event. In a real application, you can use Spring Web Flow's JSP tags to render the execution key instead of writing the hidden input manually. Never generate or alter the execution key in JavaScript.

At this step, verify three things: the launch URL maps to the `booking` flow, the `booking/start` view is resolved by the view resolver, and clicking **Continue** moves the flow to `done`.

## 3. Register the Flow with Spring MVC

Spring Web Flow needs three primary components: a registry to locate flow definitions, an executor to manage executions, and adapters to connect flows to Spring MVC's dispatching mechanism.

A reference XML configuration inside the Spring MVC context:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans https://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/webflow-config https://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <webflow:flow-registry id="flowRegistry" base-path="/WEB-INF/flows">
        <webflow:flow-location-pattern value="/**/*-flow.xml" />
    </webflow:flow-registry>

    <webflow:flow-executor id="flowExecutor" flow-registry="flowRegistry" />

    <bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
        <property name="flowRegistry" ref="flowRegistry" />
        <property name="order" value="-1" />
    </bean>

    <bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
        <property name="flowExecutor" ref="flowExecutor" />
    </bean>
</beans>
```

The registry discovers files ending in `-flow.xml` under `WEB-INF/flows`. The flow ID is determined by registration rules and flow location; therefore check the actual URL mapped by `FlowHandlerMapping` instead of assuming every directory layout yields the same URL. `FlowHandlerAdapter` passes mapped requests to the executor. The `order` of `FlowHandlerMapping` must allow it to intercept flow URLs before broad handlers that might match the same URL.

The application must also configure a compatible Spring MVC view resolver and the service beans called by the flow. The `spring-webflow` dependency must match a version compatible with your application's Spring Framework and Java versions; if your project manages versions through a BOM or dependency management, follow that same mechanism rather than mixing arbitrary versions.

If the project uses Java configuration, an equivalent setup can be built using `AbstractFlowConfiguration`, `FlowDefinitionRegistry`, `FlowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter`. Keep a consistent registry and executor in the MVC context; if you need to customize the view factory or flow builder services, declare them explicitly when building the registry.

## 4. Expand Into a Multi-Step Booking Flow

The next flow collects details, lets the user review them, and then confirms. Booking data is retained in `flowScope` throughout the flow execution.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="com.example.booking.Booking" />

    <on-start>
        <evaluate expression="bookingService.createDraft()" result="flowScope.booking" />
    </on-start>

    <view-state id="enterDetails" view="booking/details" model="booking">
        <binder>
            <binding property="customerName" />
            <binding property="email" />
            <binding property="date" />
        </binder>
        <transition on="submit" to="validateDetails" />
    </view-state>

    <action-state id="validateDetails">
        <evaluate expression="bookingValidator.isValid(flowScope.booking, messageContext)" />
        <transition on="yes" to="review" />
        <transition on="no" to="enterDetails" />
    </action-state>

    <view-state id="review" view="booking/review">
        <transition on="edit" to="enterDetails" />
        <transition on="confirm" to="complete">
            <evaluate expression="bookingService.confirm(flowScope.booking)"
                      result="flowScope.confirmation" />
        </transition>
    </view-state>

    <end-state id="complete" view="booking/complete" />
</flow>
```

In this example:

1. `on-start` creates the draft when the flow begins.
2. `enterDetails` displays the form and only allows binding the three properties listed inside `binder`.
3. The `submit` event sends the flow to `validateDetails`. The validator returns `true` or `false`, corresponding to the `yes` or `no` events of the action state.
4. If the data is valid, the user moves to `review`. The `edit` event returns to the form; the `confirm` event invokes the confirmation service and saves the result in flow scope.
5. `complete` ends the flow and displays the confirmation page.

`Booking`, `bookingService`, and `bookingValidator` are application classes/beans that must be registered in the Spring context. The example assumes `createDraft()` returns a `Booking` object, and `confirm(...)` performs the confirmation business logic and returns a result. If confirmation can fail, add error-handling branches as described in the recovery section below.

### Form Binding and Validation

`model="booking"` tells Spring Web Flow which object serves as the view state's model. The binder restricts which properties may be populated from the request, helping prevent accidental binding of internal fields such as `status`, `ownerId`, or server-computed values.

Example JSP view using Spring Form tags:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post" modelAttribute="booking">
    <label for="customerName">Customer name</label>
    <form:input path="customerName" id="customerName" />
    <form:errors path="customerName" />

    <label for="email">Email</label>
    <form:input path="email" id="email" />
    <form:errors path="email" />

    <label for="date">Booking date</label>
    <form:input path="date" id="date" />
    <form:errors path="date" />

    <input type="hidden" name="_flowExecutionKey" value="${flowExecutionKey}" />
    <button type="submit" name="_eventId_submit" value="true">Review</button>
</form:form>
```

A validator can record messages in `MessageContext` so the view displays field-level errors:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public class BookingValidator {

    public boolean isValid(Booking booking, MessageContext messages) {
        boolean valid = true;

        if (booking.getCustomerName() == null || booking.getCustomerName().trim().isEmpty()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("customerName")
                    .defaultText("Please enter customer name.")
                    .build());
            valid = false;
        }

        if (booking.getEmail() == null || !booking.getEmail().contains("@")) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("email")
                    .defaultText("Email is invalid.")
                    .build());
            valid = false;
        }

        return valid;
    }
}
```

This illustrates input-level validation. Business rules such as date availability, booking deadlines, or booking permissions must still be checked in the service at confirmation time, because data can change between opening the form and submitting confirmation. UI-level validation only improves UX; it does not replace server-side checks.

## 5. Choosing Scopes and Managing Session Data

Spring Web Flow provides scopes with different lifecycles. Choose a scope based on how long the data needs to exist:

| Scope | Lifecycle and usage |
| --- | --- |
| `requestScope` | Exists only during the current request; fits temporary data used while handling a request. |
| `flashScope` | Used to carry short-lived data across a request boundary, typically to display messages after a redirect. |
| `viewScope` | Bound to the current view state; fits data serving only a single screen. |
| `flowScope` | Exists throughout one flow execution; fits the booking process model. |
| `conversationScope` | Shared across the conversation of the root flow and subflows; fits data shared across related flows. |

Variables declared via `<var>` are created for the flow and typically accessed through `flowScope`. Values can be set directly via EL, such as `flowScope.booking`. Do not place everything into `conversationScope` just because you want it to outlive a single view. Wider scopes increase data retention time and make it harder to see where data is mutated.

`conversationScope` is not long-term storage and is not equivalent to a business database table. Flow data is managed through Spring Web Flow's execution storage mechanism, usually tied to the session per application configuration. When data must persist after the flow finishes, after session expiration, or for access across multiple devices, save it to the database via a service and keep only the necessary ID in the flow. Avoid holding sensitive information or large objects in scopes longer than needed.

## 6. Extract Sub-Processes Using Subflows

When a payment or verification step has its own lifecycle, it can be extracted into a child flow. The parent flow invokes the child flow using `subflow-state`:

```xml
<subflow-state id="payment" subflow="payment">
    <input name="bookingId" value="flowScope.booking.id" />
    <transition on="paid" to="complete" />
    <transition on="cancelled" to="review" />
</subflow-state>
```

The `payment` flow receives `bookingId` as input, manages the payment states itself, and terminates at either the `paid` or `cancelled` end state. The parent flow handles the outcome according to the matching end-state ID. If the child flow needs to return additional data, declare outputs on the end state and map those outputs per the project's subflow configuration.

Subflows are useful when a process is reusable, contains multiple internal steps, or needs independent testing. Do not create a subflow for a single simple service call; an action inside the current flow is usually clearer.

## 7. Recovering When a Flow Encounters Errors

A multi-step application must determine which errors allow the user to continue and which errors force the process to stop.

| Situation | Appropriate handling |
| --- | --- |
| Missing or invalid form data | Record field errors in the message context, return to the input view, and preserve valid entered data. |
| Business rule no longer holds | Display a state explaining the result and let the user edit data or start over (e.g., time slot just sold out). |
| User cancels the process | Transition to a cancel end state; clean up temporary data if necessary. |
| Service or external system fails temporarily | Catch errors at the service/action boundary, log with a correlation ID, and route the user to a retryable state. |
| Session or flow execution expires | Show a clear message and guide the user to launch a new flow. Never ask users to edit execution keys manually. |

For expected business failures, return a clear outcome so the flow chooses the right branch. For unexpected technical exceptions, configure exception handlers at the flow execution layer or handle them in actions/services according to the application's error policy. Never expose stack traces or internal details to users.

Operations with external effects—such as reserving seats, charging payments, or sending requests to another system—require duplicate-execution protection. Users may resend requests, reload pages, or reopen an old execution. Use unique request identifiers, verify business state, and design idempotent services so one confirmation never produces multiple transactions.

## 8. Testing the Flow by Layers

Testing should cover both business logic and how the flow moves between states:

1. **Unit tests for models and services:** test booking-date rules, availability, confirmation, and cancellation.
2. **Unit tests for validators:** test valid input, missing fields, and messages attached to the right fields.
3. **Flow execution tests:** launch the flow, send events, pass request parameters, and assert the current state after each step.
4. **MVC integration tests:** verify flow URLs, view resolver, binding, session, and execution keys across HTTP requests.
5. **Failure tests:** verify validation-failure branches, service errors, flow cancellation, and expired executions.

Spring Web Flow includes test support for XML flows. An execution test can extend `AbstractXmlFlowExecutionTests`, supply the flow resource, and use `MockExternalContext` to simulate requests/events. The example below illustrates the structure; exact packages and helpers must match the Spring Web Flow version your project uses:

```java
public class BookingFlowTests extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createResource(
                "classpath:flows/booking/booking-flow.xml");
    }

    public void testStartsAtDetails() {
        MockExternalContext context = new MockExternalContext();

        startFlow(context);

        assertCurrentStateEquals("enterDetails");
    }

    public void testValidSubmissionMovesToReview() {
        MockExternalContext context = new MockExternalContext();
        startFlow(context);

        context.setEventId("submit");
        context.setRequestParameter("customerName", "An");
        context.setRequestParameter("email", "an@example.com");
        context.setRequestParameter("date", "2026-12-10");
        resumeFlow(context);

        assertCurrentStateEquals("review");
    }
}
```

Parameter names must match the field names permitted by the binder. Valid-path tests must supply sufficient data for the model and mock services invoked by the flow. Add tests submitting invalid data to assert the flow returns to `enterDetails` and the message context has errors; an `edit` test to assert data remains intact; and a `confirm` test to assert the service is called only in the intended scenario. With MVC integration tests, also test subsequent requests carrying valid execution keys rather than only checking states directly inside the test harness.

## 9. Implementation Roadmap and Common Pitfalls

Develop incrementally so it is easy to tell whether an issue lies in configuration, views, or business logic:

1. Create a flow with one `view-state`, one transition, and one `end-state`.
2. Register the flow with MVC and verify URLs, view resolver, and execution keys.
3. Add a model to flow scope, bind a few fields, and redisplay entered data.
4. Add validation and test both valid and invalid branches.
5. Add review and confirmation steps; ensure the service re-checks business rules.
6. Extract subflows when a sub-process has independent semantics.
7. Add error, cancel, and expiration branches and test critical paths.

Common pitfalls to watch for:

- Events in HTML do not match the transition's `on` value, causing button clicks not to follow the expected branch.
- Flow ID or file path does not match the registry, so the URL cannot find the definition.
- View name does not match view resolver configuration, causing render failures even though the state was activated.
- The binder omits needed properties or permits binding fields that should never come from the client.
- Data is put into `viewScope` when needed in the next state, or placed into an overly broad scope without reason.
- Checking data only when opening the form without re-checking before confirmation.
- Services executing side effects before the flow knows the operation failed, leaving inconsistent business state on retry.
- Testing only the final state while skipping error, cancel, back, and subflow branches.

## 10. Completion Criteria

A multi-step flow can be considered ready for integration testing when:

- The registry locates the flow properly and Spring MVC maps the URLs accurately.
- Every UI event has a corresponding transition and every target state exists.
- The model binds through an explicit list of permitted properties; validation displays errors on the proper fields.
- Data resides in scopes with matching lifecycles and is saved durably when business rules require.
- Subflows accept inputs, terminate with clear outcomes, and the parent flow handles each outcome.
- Business failures, technical errors, flow cancellations, and expired executions all produce user-explainable behavior.
- Unit tests, flow execution tests, and MVC integration tests cover all critical paths.

Once these criteria are met, Spring Web Flow clearly owns multi-step journey orchestration; controllers and services can focus on HTTP integration and business logic respectively.
