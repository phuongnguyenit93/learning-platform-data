# Mapping Return Values to Outcome Events in Spring Web Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), an `action-state` invokes a service or action and then decides how to proceed based on the **execution outcome**. A Java method can return a `String`, `Boolean`, `Enum`, or a business object. However, flow transitions are triggered by **events**, so Spring Web Flow must map the return value into an event ID.

For example, an availability-checking service might return `true` or `false`. The flow can interpret those two outcomes as `yes` and `no` events to pick the next step. An order-creation service returning `OrderConfirmation` is typically mapped to the `success` event. If you want to branch on a specific business result, the method can return a string like `retry` or an enum like `BookingOutcome.REJECTED`.

This lesson in the **Action-state** chapter explains the return-value-to-event mapping rules, how to declare matching transitions, how to explicitly create events with `Action`/`MultiAction`, and how to test the branches. The content is based on Spring Web Flow 2.x/3.x mechanics; consult your deployed version's documentation when using custom APIs or configurations.

## 1. Why must return values be mapped to events?

An action typically executes work and returns a result. Meanwhile, the flow needs to know **which state to transition to next**. These two things are related, but not identical:

- **Return value** is the Java result of a method or action.
- **Event** is a signal with an ID that the flow uses to select a transition.
- **Target state** is the state the transition leads to.

Inventory check example:

```java
public boolean hasStock(String productCode) {
    return inventoryService.available(productCode);
}
```

The flow does not write transitions like `on="true"` or `on="false"`. Spring Web Flow maps a Boolean result to a `yes` or `no` event:

```xml
<action-state id="checkInventory">
    <evaluate expression="inventoryService.hasStock(flowScope.productCode)" />
    <transition on="yes" to="prepareOrder" />
    <transition on="no" to="outOfStock" />
</action-state>
```

A `true` result produces a `yes` event and transitions to `prepareOrder`. A `false` result produces a `no` event and transitions to `outOfStock`.

`action-state` is where actions are called and outcomes are handled. It does not infer the target state from method names or class names; the flow must declare transitions matching the generated event IDs.

## 2. Mapping rules for common return types

When invoking a method on a POJO from an `action-state` or `decision-state`, Spring Web Flow maps common return types as follows:

| Method return type | Mapped Event ID | Example |
| --- | --- | --- |
| `java.lang.String` | The string value itself | `"retry"` → `retry` |
| `java.lang.Boolean` | `yes` if `true`, `no` if `false` | `true` → `yes` |
| `java.lang.Enum` | Enum constant name | `BookingOutcome.REJECTED` → `REJECTED` |
| Any other type | `success` | `OrderConfirmation`, `Integer`, `BigDecimal` → `success` |

These rules are documented in the Spring Web Flow Reference Guide for method return values used in action-states and decision-states. You can rely on them to name transitions consistently.

Several important consequences follow:

- The string `"success"` produces event `success`; `"retry"` produces event `retry`.
- Booleans do not produce event IDs `true` or `false`; they produce `yes`/`no`.
- Enums use the **constant name**, preserving exact declared casing, e.g., `PAYMENT_DECLINED`.
- Returning a business object like `OrderConfirmation` still maps to `success`; the object's class name does not become an event ID.

**Do not write transitions based on the Java type name of the return value.** Transitions listen for the mapped event ID.

## 3. Returning String for business-driven event selection

`String` is useful when an action has multiple business outcomes that should be expressed directly:

```java
package com.example.booking;

public class BookingCheckService {

    public String check(BookingRequest request) {
        if (!request.hasValidGuest()) {
            return "invalidGuest";
        }

        if (!availabilityService.hasRoom(request)) {
            return "noRoom";
        }

        return "available";
    }
}
```

The flow maps each string to its corresponding event ID:

```xml
<action-state id="checkBooking">
    <evaluate expression="bookingCheckService.check(flowScope.request)" />

    <transition on="available" to="reviewBooking" />
    <transition on="invalidGuest" to="editGuestDetails" />
    <transition on="noRoom" to="chooseAnotherRoom" />
</action-state>
```

The string must match the transition's `on` attribute. If the method returns `"noRoom"` while the flow declares `on="no-room"`, the two values will not match. Pick one event-naming convention and apply it consistently.

A string-returning method need not be limited to `success` or `error`. You can use business-meaningful IDs like `duplicateEmail`, `quotaExceeded`, `expired`, or `requiresApproval`. Still, avoid creating so many fine-grained events that the flow becomes hard to read; simple pure-Boolean conditions can use a `decision-state`.

## 4. Returning Boolean to produce yes/no events

When an action only needs to answer a yes/no question, Boolean is concise:

```java
public boolean needsMoreInformation(RegistrationForm form) {
    return form.getMissingFields().size() > 0;
}
```

```xml
<action-state id="checkRegistration">
    <evaluate expression="registrationService.needsMoreInformation(flowScope.form)" />
    <transition on="yes" to="completeMissingFields" />
    <transition on="no" to="reviewRegistration" />
</action-state>
```

Mapping table:

| Method return | Event | Target state in example |
| --- | --- | --- |
| `Boolean.TRUE` | `yes` | `completeMissingFields` |
| `Boolean.FALSE` | `no` | `reviewRegistration` |

Do not write `on="true"` or `on="false"` when relying on default Boolean mapping. If you want custom meaningful event names, return a `String` or construct an `Event` directly.

### When to use decision-state?

If a method simply evaluates a Boolean expression to choose between two states without needing a chain of actions, `decision-state` can be clearer:

```xml
<decision-state id="checkRegistration">
    <if test="registrationService.needsMoreInformation(flowScope.form)"
        then="completeMissingFields"
        else="reviewRegistration" />
</decision-state>
```

`decision-state` uses `if/then/else` syntax, eliminating the need to declare `yes`/`no` transitions. Choose `action-state` when invoking one or more actions and handling outcomes; choose `decision-state` for concise Boolean routing decisions.

## 5. Returning Enum to avoid scattered event strings

Enums consolidate outcomes inside a strongly named Java type:

```java
package com.example.payment;

public enum PaymentOutcome {
    APPROVED,
    DECLINED,
    REVIEW_REQUIRED
}
```

Service returning an enum:

```java
public PaymentOutcome authorize(PaymentRequest request) {
    if (riskService.requiresManualReview(request)) {
        return PaymentOutcome.REVIEW_REQUIRED;
    }

    if (paymentGateway.authorize(request)) {
        return PaymentOutcome.APPROVED;
    }

    return PaymentOutcome.DECLINED;
}
```

Spring Web Flow maps enums to their **constant name**:

```xml
<action-state id="authorizePayment">
    <evaluate expression="paymentService.authorize(flowScope.paymentRequest)" />

    <transition on="APPROVED" to="paymentApproved" />
    <transition on="DECLINED" to="paymentDeclined" />
    <transition on="REVIEW_REQUIRED" to="manualReview" />
</action-state>
```

Benefits of enums:

- The compiler catches typos in constant references on the Java side.
- Outcomes are centralized into an explicit set of values.
- The flow can declare transitions matching those event names.

However, the XML still contains string event IDs. When renaming an enum constant, update all affected transitions and retest the flow. Never rename an enum merely to make XML look prettier without reviewing the event contract.

## 6. Returning a business object: the success event and result data are separate

A booking creation service might return a confirmation object:

```java
public BookingConfirmation create(BookingRequest request) {
    return bookingService.createBooking(request);
}
```

Because `BookingConfirmation` is neither `String`, `Boolean`, nor `Enum`, the outcome event defaults to `success`. If you want to use the object in the next state, **store it in a scope**:

```xml
<action-state id="createBooking">
    <evaluate expression="bookingService.create(flowScope.request)"
              result="flowScope.confirmation" />

    <transition on="success" to="bookingConfirmed" />
</action-state>
```

Here there are two independent effects:

1. `result="flowScope.confirmation"` stores the object returned by the expression in flow scope.
2. The `BookingConfirmation` object type maps to the `success` event to select the transition.

`result` is not an event ID and `flowScope.confirmation` is not a transition name. If you omit `result`, the `success` event is still produced, but the returned object is not stored in the specified scope target.

For large data or data used only within one request, consider a shorter-lived scope. Objects in `flowScope` may persist across requests and carry serialization requirements depending on the execution repository.

## 7. Declaring multiple transitions by outcome

An action-state typically declares one transition for each possible outcome. Account registration example:

```xml
<action-state id="registerAccount">
    <evaluate expression="registrationService.register(flowScope.form)" />

    <transition on="success" to="registrationCompleted" />
    <transition on="duplicateEmail" to="editEmail" />
    <transition on="policyRejected" to="registrationRejected" />
</action-state>
```

The service can return strings:

```java
public String register(RegistrationForm form) {
    if (accountRepository.existsByEmail(form.getEmail())) {
        return "duplicateEmail";
    }

    if (!policyService.isAllowed(form)) {
        return "policyRejected";
    }

    accountService.create(form);
    return "success";
}
```

The flow navigates using event IDs. An outcome without a matching transition can leave the flow with no valid path; therefore, enumerate all valid outcomes the action can return.

For unexpected errors like database unavailability, do not return an arbitrary business event. Separate recoverable process errors from technical failures handled by exception policies.

## 8. Creating Events directly with the Action interface

When POJO return mapping is not expressive enough, implement `org.springframework.webflow.execution.Action`. Its `execute(RequestContext)` method returns an `Event` object:

```java
package com.example.booking;

import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class CheckBookingAction implements Action {

    @Override
    public Event execute(RequestContext context) {
        BookingRequest request =
                (BookingRequest) context.getFlowScope().get("request");

        if (request == null) {
            return new Event(this, "invalidRequest");
        }

        if (!availabilityService.hasRoom(request)) {
            return new Event(this, "noRoom");
        }

        return new Event(this, "available");
    }
}
```

Bean declaration and action invocation:

```xml
<bean id="checkBookingAction"
      class="com.example.booking.CheckBookingAction">
    <property name="availabilityService" ref="availabilityService" />
</bean>

<action-state id="checkBooking">
    <evaluate expression="checkBookingAction" />
    <transition on="available" to="reviewBooking" />
    <transition on="noRoom" to="chooseAnotherRoom" />
    <transition on="invalidRequest" to="restartBooking" />
</action-state>
```

In practice, the Java class must declare the corresponding dependency injection—via field/setter or constructor. The key difference is that the action **explicitly returns an `Event`** with the desired ID instead of letting Web Flow infer an event from a POJO method's return value.

The `Action` interface fits when logic needs to read/write `RequestContext`, access scopes, add messages, or attach payloads to events.

## 9. Using AbstractAction or MultiAction for clear outcomes

Spring Web Flow provides helper classes such as `AbstractAction` and `MultiAction`. They include factory methods for common events:

- `success()` and `error()`.
- `yes()` and `no()`.
- `result("eventId")`.
- `result(...)` overloads that attach attributes to the event.

`MultiAction` example:

```java
package com.example.booking;

import org.springframework.webflow.action.MultiAction;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class BookingAction extends MultiAction {

    public Event confirm(RequestContext context) {
        BookingRequest request =
                (BookingRequest) context.getFlowScope().get("request");

        try {
            BookingConfirmation confirmation =
                    bookingService.createBooking(request);

            context.getFlowScope().put("confirmation", confirmation);
            return success();
        } catch (RoomNotAvailableException ex) {
            context.getMessageContext().addMessage(
                    new org.springframework.binding.message.MessageBuilder()
                            .error()
                            .defaultText("No matching room is available.")
                            .build());
            return error();
        }
    }
}
```

Invoking a `MultiAction` method in a flow:

```xml
<action-state id="confirmBooking">
    <evaluate expression="bookingAction.confirm" />
    <transition on="success" to="bookingConfirmed" />
    <transition on="error" to="reviewBooking" />
</action-state>
```

`MultiAction` uses the `Event methodName(RequestContext)` signature. It fits when a bean groups related action methods and needs Web Flow's event factory helpers.

The example catches `RoomNotAvailableException` as a handleable business error: it adds a message and returns `error()`. Make sure `bookingService` is injected properly and never store per-flow state in instance fields on a singleton bean.

## 10. Event IDs and event payloads

An `Event` has an **event ID** and may also carry attributes (a payload). The event ID selects the transition; attributes carry extra data for downstream processing.

For example, if an action wants to return a `success` event along with a confirmation code:

```java
protected Event doExecute(RequestContext context) {
    String confirmationCode = bookingService.confirm(
            (BookingRequest) context.getFlowScope().get("request"));

    return result("success", "confirmationCode", confirmationCode);
}
```

This assumes the class extends `AbstractAction` to use `result(...)`. The flow still selects the transition via `on="success"`; the `confirmationCode` payload is supplementary event data.

If the data is needed across multiple states, it is usually clearer to write it directly into `flowScope`:

```java
context.getFlowScope().put("confirmationCode", confirmationCode);
return success();
```

Use an event payload when the data belongs strictly to the action outcome; use a scope when the data is part of context needed across states. Never cram entire objects or sensitive data into an event ID string.

## 11. Multiple actions in one action-state: ordering and outcomes

An `action-state` can declare multiple actions. They execute in sequence. Web Flow checks the outcome after each action; if an outcome matches a transition leaving the action-state, the flow follows that transition and the remaining actions do not run. If no transition matches, execution continues with the next action.

Example:

```xml
<action-state id="prepareCheckout">
    <evaluate expression="cartValidationAction" />
    <evaluate expression="inventoryReservationAction" />
    <evaluate expression="pricingAction" />

    <transition on="invalidCart" to="editCart" />
    <transition on="outOfStock" to="changeItems" />
    <transition on="success" to="reviewCheckout" />
</action-state>
```

Ensure every action returns the expected outcome and the ordering is clearly designed. If the first action returns `invalidCart`, the flow transitions to `editCart`; the reservation and pricing actions do not run on that execution.

This is a form of **Chain of Responsibility**: the action-state tries each action in order and stops when an outcome matches a transition. Avoid using this implicit sequence as a substitute for complex transaction orchestration; multi-step write operations need proper rollback/compensation design.

## 12. Exceptions do not automatically become an error event

A common mistake is assuming that if a method throws an exception, Spring Web Flow automatically produces an `error` event. **Do not rely on that assumption.**

The Web Flow documentation recommends catching recoverable business exceptions inside the action, adding messages if needed, and returning an appropriate outcome event. Example:

```java
public String makeBooking(BookingRequest request,
                          RequestContext context) {
    try {
        bookingService.createBooking(request);
        return "success";
    } catch (RoomNotAvailableException ex) {
        context.getMessageContext().addMessage(
                new MessageBuilder()
                        .error()
                        .defaultText("The room was just booked by another guest.")
                        .build());
        return "roomUnavailable";
    }
}
```

The flow handles the returned event:

```xml
<action-state id="makeBooking">
    <evaluate expression="bookingAction.makeBooking(flowScope.request, flowRequestContext)" />
    <transition on="success" to="bookingConfirmed" />
    <transition on="roomUnavailable" to="reviewBooking" />
</action-state>
```

Unrecoverable exceptions or infrastructure failures should be handled by flow execution exception handlers/error policies. Never turn arbitrary technical failures into `success` or a misleading business event. When using `FlowExecutionExceptionHandler`, configure it according to your version's docs; a misconfigured handler can leave a flow execution in an invalid state.

## 13. Combining result events with scoped data

An action often both produces an outcome and prepares data for the next state. Example:

```xml
<action-state id="loadOrder">
    <evaluate expression="orderService.find(orderId)"
              result="flowScope.order" />
    <transition on="success" to="reviewOrder" />
</action-state>
```

If `find(orderId)` returns an `Order`, the event maps to `success` under the "other types" rule, and the object is saved in `flowScope.order` via `result`.

What to distinguish:

| Element | Meaning |
| --- | --- |
| Expression return value | `Order` object |
| `result` | Target storing the object in `flowScope.order` |
| Event ID | `success` |
| `transition on="success"` | Navigates to `reviewOrder` |

If `orderService.find` returns `null` or encounters a business error when an order is missing, define an explicit contract. Have the service/action return a `notFound` event or use a dedicated check action; do not let the flow depend on an ambiguous null value.

`result-type` (when used for conversion) governs **the type of the assigned data**, not event naming. Those are two separate contracts.

## 14. Testing event mapping for each return type

Test the exact event ID produced, then verify the target state:

| Scenario | Method return value | Expected event | Transition to verify |
| --- | --- | --- | --- |
| In stock | `Boolean.TRUE` | `yes` | `prepareOrder` |
| Out of stock | `Boolean.FALSE` | `no` | `outOfStock` |
| Duplicate email | `"duplicateEmail"` | `duplicateEmail` | `editEmail` |
| Booking approved | `BookingOutcome.APPROVED` | `APPROVED` | `bookingConfirmed` |
| Service returns confirmation object | `BookingConfirmation` | `success` | `showConfirmation` |
| Action explicitly returns Event | `new Event(this, "retry")` | `retry` | `retryPayment` |
| Caught business exception | Action returns `"roomUnavailable"` | `roomUnavailable` | `reviewBooking` |

In flow tests, verify all of these:

1. Was the action called the expected number of times?
2. Did the method return the type and value specified by the contract?
3. Does the event ID match a transition?
4. Does the flow transition to the expected state?
5. Are subsequent actions skipped once an outcome matches a transition?
6. Is required data saved in scope/payload?
7. Are exceptions translated into explicit outcomes or routed to the exception handler properly?

Unit tests on the method only verify Java logic. Add Web Flow execution tests to verify the framework's **mapping and transition rules**.

## 15. Diagnosing when an action takes the wrong branch

| Symptom | Common cause | What to check |
| --- | --- | --- |
| Boolean true does not take success branch | Transition listens for `on="true"` instead of `on="yes"` | Check Boolean mapping and event ID |
| Returned String has no matching transition | Spelling or case mismatch between String and `on` | Log return value, compare event ID |
| Enum fails to match transition | XML uses name different from enum constant | Check `Enum.name()` and transition |
| Object returned but transition does not fire | Missing `on="success"` transition or expression/action failed | Verify object type falls under default mapping |
| `success` outcome fires but next view lacks object | Missing `result` or not written to scope | Check `result="flowScope..."` and variable name |
| Second action is never called | First action returned an event matching a transition | Inspect action order and transitions |
| Exception escapes the flow | Recoverable exception uncaught or missing handler | Read `Caused by`, define error policy |
| Custom event not recognized | Action returned wrong ID or built Event from wrong source | Check Event ID and action registration |

When needed, enable Web Flow logging:

```properties
logging.level.org.springframework.webflow=DEBUG
```

Exact logger names and output verbosity vary by version. When investigating, note the flow ID, state ID, action/method, return type, event ID, and selected transition. Never write payloads containing sensitive data to shared logs.

## 16. Checklist for maintainable outcome event design

- [ ] Every action has a clear result contract: String, Boolean, Enum, object, or Event.
- [ ] For Booleans, transitions use `yes` and `no`.
- [ ] For Strings, all event IDs are declared accurately in the flow.
- [ ] For Enums, transitions use exact constant names.
- [ ] For business objects, a `success` transition exists and `result` is set if downstream states need the object.
- [ ] For custom `Action`/`MultiAction`, events are constructed explicitly.
- [ ] Event IDs follow domain language and consistent casing.
- [ ] Recoverable business exceptions are caught and mapped to appropriate outcomes.
- [ ] Unrecoverable errors are handled via exception policy.
- [ ] Actions within an action-state have clear ordering and stopping conditions.
- [ ] Tests verify event IDs, target states, and scoped data.

## 17. Practice exercise: why doesn't the flow take the in-stock branch?

Service:

```java
public Boolean isAvailable(String sku) {
    return inventoryRepository.available(sku);
}
```

Current flow:

```xml
<action-state id="checkStock">
    <evaluate expression="inventoryService.isAvailable(flowScope.sku)" />
    <transition on="true" to="prepareOrder" />
    <transition on="false" to="outOfStock" />
</action-state>
```

When the service returns `Boolean.TRUE`, the flow does not advance to `prepareOrder`.

**Questions:**

1. What event ID does Spring Web Flow map `Boolean.TRUE` to?
2. How must the two `on` attributes in the XML be fixed?
3. If the service is changed to return a `String` with values `"available"` and `"outOfStock"`, how should the transitions be written?
4. If the service returns an `InventoryCheckResult`, what is the default event?
5. If the action needs to emit a `retry` event with an error code attached, should you use POJO return mapping or a custom `Action`?

**Suggested solution:**

For Boolean, the events are `yes` and `no`. Fix the flow:

```xml
<action-state id="checkStock">
    <evaluate expression="inventoryService.isAvailable(flowScope.sku)" />
    <transition on="yes" to="prepareOrder" />
    <transition on="no" to="outOfStock" />
</action-state>
```

If returning a String, use the exact strings as event IDs. If returning an `InventoryCheckResult` object, the default outcome is `success`; if a later state needs the object, store it in `flowScope` via `result`. If you need a custom event with a payload, implement `Action`/`MultiAction` and return an `Event` with ID `retry` and the appropriate attributes.

**Key takeaway:** Spring Web Flow maps return values to events by type: **String → string itself, Boolean → yes/no, Enum → constant name, other types → success**. The flow uses that event ID to pick a transition. When you need a custom outcome or payload, construct an `Event` directly; when you need to retain data for later states, save it separately into a scope. Keeping **Java value, event ID, and target state** cleanly separated makes action-state routing transparent and easy to test.

## Official References

- [Spring Web Flow 2.5.x Reference Guide — Executing Actions](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/actions.html)
- [Spring Web Flow 3.0.x Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
- [Action API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/Action.html)
- [AbstractAction API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/action/AbstractAction.html)

Verify documentation for the exact version line you are using, especially if custom actions, event factories, or exception handlers have been customized.
