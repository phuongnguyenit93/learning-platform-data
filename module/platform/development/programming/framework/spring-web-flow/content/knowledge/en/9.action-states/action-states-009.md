# MultiAction and Configuration-Based Handler Selection

In the **SPRING_WEB_FLOW** module, `action-state` lets a flow execute an operation and choose the next state based on the result. When a flow involves multiple related operations—such as loading, saving, approving, and cancelling a booking—you can group the handler methods into a class extending `MultiAction`. Spring Web Flow provides a method-resolution mechanism so the flow calls the right operation per configuration, while standardizing outcomes into events for transitions.

This lesson explains how to organize a `MultiAction`, how to invoke a method explicitly, how to select a method by state ID, and how to replace the default resolver when custom rules are needed. The examples use Spring Web Flow 2.x syntax; consult your application's library version when configuring a project.

## 1. The role of MultiAction in action-state

`action-state` is a state that executes one or more actions when activated. After each action, the flow checks whether the outcome event matches a declared transition. If an action returns an event with a matching transition, the flow navigates to the target state. If multiple actions are declared in the same `action-state`, they run in sequence until an outcome matches a transition; subsequent actions do not run.

`MultiAction` is a Spring Web Flow `Action` implementation that allows one class to encapsulate multiple handler methods. Each method can access `RequestContext` and must have the signature:

```java
public Event methodName(RequestContext context) throws Exception
```

For example, a single class can provide `load`, `save`, `approve`, and `cancel`. These methods can share services, access `flowScope`, add messages, and return events. This keeps operations belonging to the same business domain together, while the flow definition still decides when to call them and which state each outcome leads to.

`MultiAction` is not a new state type and does not decide the overall journey on its own. `action-state` still controls execution placement in the flow; `MultiAction` simply provides an action exposing multiple methods for the flow to call.

## 2. Creating a MultiAction class

Suppose a flow manages bookings. We need to load a booking by ID, save changes, and handle conflicts when another user has already updated the booking. The action class can be written as follows:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.stereotype.Component;
import org.springframework.webflow.action.MultiAction;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

@Component("bookingAction")
public class BookingAction extends MultiAction {

    private final BookingService bookingService;

    public BookingAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public Event load(RequestContext context) throws Exception {
        Long bookingId = (Long) context.getFlowScope().get("bookingId");
        Booking booking = bookingService.findById(bookingId);

        if (booking == null) {
            return new Event(this, "notFound");
        }

        context.getFlowScope().put("booking", booking);
        return success();
    }

    public Event save(RequestContext context) throws Exception {
        Booking booking = (Booking) context.getFlowScope().get("booking");

        try {
            bookingService.save(booking);
            return success();
        } catch (BookingConflictException ex) {
            context.getMessageContext().addMessage(
                new MessageBuilder().error()
                    .defaultText("The booking was updated elsewhere. Please reload the data.")
                    .build()
            );
            return error();
        }
    }

    public Event cancel(RequestContext context) throws Exception {
        Booking booking = (Booking) context.getFlowScope().get("booking");
        bookingService.cancel(booking.getId());
        return success();
    }
}
```

`BookingService` represents the application-provided business service. The action class coordinates data moving in/out of the flow and translates business outcomes into events. Saving bookings, checking data versions, and managing transactions belong to the service. `success()` and `error()` are convenience event helpers inherited from `AbstractAction`; for custom outcomes, return `new Event(this, "notFound")` or another event ID.

Methods called by Web Flow must be `public` and adhere to the `MultiAction` signature. Do not use arbitrary POJO signatures like `save(Booking booking)` on `MultiAction` methods; if you want to pass direct parameters and use flexible return types, consider a plain POJO action invoked via an EL expression.

## 3. Calling a method explicitly in the flow

The most readable approach is naming the method explicitly in the `evaluate` expression. For example, `loadBooking` calls `bookingAction.load`, and `saveBooking` calls `bookingAction.save`:

```xml
<action-state id="loadBooking">
    <evaluate expression="bookingAction.load" />
    <transition on="success" to="editBooking" />
    <transition on="notFound" to="bookingNotFound" />
</action-state>

<view-state id="editBooking" model="booking">
    <transition on="save" to="saveBooking" bind="true" validate="true" />
    <transition on="cancel" to="cancelBooking" bind="false" />
</view-state>

<action-state id="saveBooking">
    <evaluate expression="bookingAction.save" />
    <transition on="success" to="bookingSaved" />
    <transition on="error" to="editBooking" />
</action-state>

<action-state id="cancelBooking">
    <evaluate expression="bookingAction.cancel" />
    <transition on="success" to="bookingCancelled" />
</action-state>
```

In `editBooking`, the `save` transition requests binding and validation before moving to `saveBooking`. If the data is invalid, the flow stays in the view-state to show errors; the `save` action is not called yet. The `cancel` transition sets `bind="false"` because cancelling does not need to bind fields the user just edited. The `success`, `error`, and `notFound` events must match the exact events returned by the action.

When the expression is `bookingAction.save`, Web Flow calls the `save` method on `MultiAction`. Because the method name appears directly in the flow definition, readers can trace from state to Java code without inferring a method-selection rule.

## 4. Selecting a method by action-state ID

`MultiAction` uses a `MethodResolver` to determine which method to invoke. The default resolver, `DefaultMultiActionMethodResolver`, works in this order:

1. If the executing action has a `method` attribute specified, use that method name.
2. If no `method` attribute is specified, use the current state's ID in the flow execution as the method name.

Thanks to the second rule, an expression can reference only the action bean. The `action-state` ID becomes the method name:

```xml
<action-state id="prepareReview">
    <evaluate expression="bookingAction" />
    <transition on="success" to="reviewBooking" />
    <transition on="error" to="editBooking" />
</action-state>
```

When `prepareReview` runs `bookingAction` without specifying a method, the default resolver looks for `prepareReview(RequestContext)` on `BookingAction`. Therefore, the action class must define the matching method:

```java
public Event prepareReview(RequestContext context) throws Exception {
    Booking booking = (Booking) context.getFlowScope().get("booking");
    bookingService.prepareReview(booking);
    return success();
}
```

This approach works nicely when state IDs and method names follow a uniform convention. However, it creates direct coupling between state IDs and Java method names. Renaming `prepareReview` to `reviewPreparation` requires updating either the state ID or explicit method configuration in lockstep. When you want the flow to display the operation name explicitly, expressions like `bookingAction.prepareReview` are usually easier to maintain.

## 5. Changing selection rules with MethodResolver

When the default rule does not fit, you can supply a custom `MultiAction.MethodResolver` implementation. The resolver receives `RequestContext` and returns the name of the method to invoke. The example below picks an operation from a value placed in `flowScope`, allowing only two predefined choices:

```java
import org.springframework.webflow.action.MultiAction;
import org.springframework.webflow.execution.RequestContext;

public class BookingMethodResolver implements MultiAction.MethodResolver {

    @Override
    public String resolveMethod(RequestContext context) {
        String operation = (String) context.getFlowScope().get("bookingOperation");

        if ("approve".equals(operation)) {
            return "approve";
        }
        if ("reject".equals(operation)) {
            return "reject";
        }

        throw new IllegalStateException("Unsupported booking operation");
    }
}
```

Register the resolver on the `MultiAction` bean via its `methodResolver` property:

The XML configuration snippet below is an alternative bean registration to `@Component("bookingAction")` in the Java example above. Within an application, use only one registration mechanism for the same bean to avoid duplicate bean IDs.

```xml
<bean id="bookingAction" class="com.example.flow.BookingAction">
    <constructor-arg ref="bookingService" />
    <property name="methodResolver">
        <bean class="com.example.flow.BookingMethodResolver" />
    </property>
</bean>
```

The flow can then place the selection into scope before invoking the action:

```xml
<action-state id="dispatchBooking">
    <on-entry>
        <set name="flowScope.bookingOperation" value="'approve'" />
    </on-entry>
    <evaluate expression="bookingAction" />
    <transition on="success" to="bookingApproved" />
</action-state>
```

In this example, the resolver reads `bookingOperation` and returns `approve`, so `MultiAction` calls `approve(RequestContext)`. If the flow needs to handle `reject`, the corresponding scope value must be set along a controlled branch. Never pass an arbitrary request string directly as a method name: doing so could let users trigger unexpected methods. Always map inputs through an allowlist of permitted operations and fail clearly if no valid option matches.

A custom resolver should contain only method-selection rules. Business rules—such as whether the user has approval authority or whether the booking qualifies—must still be checked inside the service or the action method calling the service. Selecting the `approve` method does not imply approval is authorized.

## 6. Action outcomes and transitions

`MultiAction` returns an `Event`. The event's ID is the criterion `action-state` uses to pick a transition. Common events include:

| Event ID | Common meaning | Flow handling approach |
|---|---|---|
| `success` | Operation completed | Transition to the next state |
| `error` | Business error displayable and recoverable | Return to view or go to an error notice state |
| `notFound` | Data not found | Transition to a not-found state |
| `conflict` | Data changed concurrently or conflicted | Reload, compare, or ask the user to confirm |

These are conventions agreed upon by the flow and application, not a mandatory framework list. If a method returns `new Event(this, "conflict")`, the `action-state` must declare `<transition on="conflict" .../>` or an appropriate fallback. Without a matching transition, the flow cannot continue along the intended branch.

For example, an approval method might return different events:

```java
public Event approve(RequestContext context) throws Exception {
    Booking booking = (Booking) context.getFlowScope().get("booking");

    if (!bookingService.canApprove(booking)) {
        return new Event(this, "notAllowed");
    }

    bookingService.approve(booking.getId());
    return success();
}
```

And the flow declares all branches:

```xml
<action-state id="approve">
    <evaluate expression="bookingAction.approve" />
    <transition on="success" to="bookingApproved" />
    <transition on="notAllowed" to="approvalDenied" />
</action-state>
```

Distinguish two separate decisions: the resolver selects **which method runs**; the returned event decides **which state the flow moves to**. These are independent steps. The `approve` method can return `success`, `notAllowed`, or `error`, and each outcome can route to a different state.

## 7. MultiAction vs. multiple evaluate elements in an action-state

These two organizational styles address different needs:

| Organization style | Purpose | Watch out for |
|---|---|---|
| One `MultiAction` with multiple methods | Group related operations into one action class; choose which method to run | Uniform method signature; manage method names and resolvers |
| Multiple `<evaluate>` in one `action-state` | Run a sequence of actions in order | Each action is evaluated; chain stops as soon as an outcome matches a declared transition |
| Separate action beans | Isolate individual operations or responsibility groups | Clear boundaries, though more classes and beans |

Example of one `action-state` running two separate operations:

```xml
<action-state id="prepareBooking">
    <evaluate expression="bookingService.checkPolicy(booking)" />
    <evaluate expression="bookingService.calculatePrice(booking)" />
    <transition on="success" to="reviewBooking" />
</action-state>
```

The chain above is a list of actions executed in order. It does not automatically become a `MultiAction`. Conversely, a `MultiAction` groups multiple methods into one bean, yet each invocation still picks a single method per configuration or resolver. Choose your structure based on whether you need to group handler methods or coordinate multiple actions within one state.

## 8. Managing data, forms, and scope of responsibility

`MultiAction` methods receive `RequestContext`, so they can read and write flow scopes:

- `requestScope` suits temporary data for the current request.
- `viewScope` suits data existing only within the current view-state.
- `flowScope` suits business objects needed across multiple states, such as the booking being edited.
- `conversationScope` is for data shared across a conversation covering parent flows and subflows.

Store in scope only the data the flow truly needs to retain. For large objects or sensitive data, store an ID and reload from the service in the next step. On update operations, the service should verify permissions, current status, and data version to prevent overwriting someone else's changes.

For forms, let `view-state` handle binding and validation. When the user submits the `save` event, Web Flow binds data onto the model and runs validation per the transition configuration. Only when valid does the flow move to the `action-state` calling `MultiAction.save`. Inside the action, fetch the model from scope, invoke the service, and return the outcome event. Avoid duplicating binding/validation logic inside every `MultiAction` method when Web Flow already handles it at the `view-state`.

## 9. Exception handling and repeated operations

A `MultiAction` method can encounter either business errors or technical errors. Categorize how to handle them:

1. **Recoverable business errors:** e.g., the booking was modified by someone else. Add a message to `MessageContext`, return an event like `error` or `conflict`, and transition to a state letting the user review or retry.
2. **Missing data:** return a clear event such as `notFound` so the flow renders the appropriate status.
3. **Unexpected technical failures:** log at the appropriate layer and let the flow/application exception-handling mechanism handle it. Never turn arbitrary exceptions into `success` or mask failures so the flow proceeds with inconsistent state.
4. **Operations with side effects:** place transactions in the business service and design idempotency for operations that could be resubmitted via refresh, retry, or execution recovery.

For instance, `save` can catch `BookingConflictException` because it is a known business situation and return `error` so the user can return and edit. If the database disconnects or a programming error occurs, do not catch generic `Exception` and return `error` without logging the cause. Let technical errors remain visible and follow application error policies.

`MultiAction` also does not replace transactions. If a method invokes multiple services and a later step fails after an earlier step wrote data, the service must guarantee rollback or proper compensation. The flow only routes based on outcomes; business atomicity belongs to the data-processing layer.

## 10. Testing MultiAction and method selection

Tests should verify which method was selected, the returned event, and changes to the context. For an action class, test its methods directly using `MockRequestContext` and a mocked `BookingService`. For the full flow, use Spring Web Flow's test support to start the flow, signal events, and assert the current state.

Scenarios to include:

- **Explicit call:** configure `<evaluate expression="bookingAction.save" />` and verify `save` is called.
- **Selection by state ID:** invoke the `MultiAction` bean without naming a method; verify the default resolver finds the method matching the `action-state` ID.
- **Selection by custom resolver:** put a valid `bookingOperation` in scope and verify the resolver returns the expected method name.
- **Invalid value:** test an operation outside the allowlist; verify no unintended method runs and the flow handles the error cleanly.
- **Outcome events:** check that `success`, `error`, `notFound`, `conflict`, or `notAllowed` lead to the right states.
- **Business exception:** simulate the service throwing `BookingConflictException`; verify a message is added and the action returns the appropriate event.
- **Technical error:** simulate an unexpected exception; verify it is not disguised as a false success.
- **Repeated submission:** re-trigger the save or approve event to confirm the service produces no duplicate side effects.

When testing flows, do not assert only the final state. Verify the service is called the expected number of times, data is stored in the right scope, and validation failures prevent the `action-state` from running. For custom resolvers, unit-test the operation-to-method mapping table so every branch is covered.

## 11. Common mistakes and design choices

| Mistake | Consequence | Fix |
|---|---|---|
| Method lacks `Event method(RequestContext)` signature | `MultiAction` cannot invoke the method per contract | Use the exact signature and return `Event` |
| `action-state` ID differs from method name with default resolver | Method to invoke cannot be found | Align ID, specify method explicitly, or configure resolver |
| Returned event name has no matching transition | Flow has no branch to handle the outcome | Declare transitions for all emitted events |
| Using an arbitrary request string as the method name | Could invoke unintended methods | Map through an allowlist in the resolver |
| Putting business rules inside the resolver | Hard to test and mixes method selection with business decisions | Resolver picks the method; service enforces business rules |
| Using `MultiAction` just to lump unrelated methods together | Action class becomes unwieldy | Group by single responsibility domain or split into separate beans |
| Catching all exceptions and returning `success` | Flow proceeds even though business work failed | Categorize errors, return proper events, or let application error handling process technical faults |

Use `MultiAction` when a group of operations needs shared access to `RequestContext`, shared service dependencies, or belongs to the same domain slice. Prefer explicit method calls when you want flows to be self-documenting and loosely coupled to state IDs. Use a custom resolver when you have a stable, testable, allowlist-guarded method-selection rule. If each operation has independent responsibilities or needs flexible parameters/return types, separate POJO actions are often simpler.

By separating method selection, business execution, and event mapping, `MultiAction` helps organize Java code while keeping flow definitions easy to follow. `action-state` governs when execution occurs, the resolver selects the method, the action method calls the service, and the resulting event moves the flow to the right next state.
