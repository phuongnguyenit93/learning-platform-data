# Reading `currentEvent` and Event Attributes

## 1. The Role of `currentEvent` in Spring Web Flow

**Spring Web Flow (SWF)** models a multi-step web journey using `state`, `event`, and `transition`. A waiting state can receive a `continue` event from the user, an action can fire `success`/`error`, or a subflow can return an outcome. The engine uses the **event's ID** to select a transition and move to the next state.

During processing, Web Flow exposes a special expression variable **`currentEvent`**. This variable represents the current `org.springframework.webflow.execution.Event` object. You can read its ID and any attributes attached by the event source.

Example from the Spring Web Flow documentation:

```xml
<transition on="addGuest" to="reviewGuests">
    <evaluate expression="booking.guests.add(currentEvent.attributes.guest)" />
</transition>
```

`on="addGuest"` specifies which event triggers the transition; `currentEvent.attributes.guest` reads the payload named `guest`. **This only makes sense when the event actually carries a `guest` attribute**.

This lesson focuses on reading `currentEvent` at the right time, distinguishing the ID from attributes, creating `Event` objects in Java, using payload data inside transitions, and avoiding confusion with `requestParameters`/form binding.

## 2. Structure of an Event

The `Event` class extends `java.util.EventObject`, carrying an **ID**, a **source**, a creation timestamp, and an **attribute map**.

| Item | Java API | EL Syntax | Meaning |
|---|---|---|---|
| ID | `event.getId()` | `currentEvent.id` | Used to select a transition |
| Attributes | `event.getAttributes()` | `currentEvent.attributes` | Data accompanying the event |
| Timestamp | `event.getTimestamp()` | `currentEvent.timestamp` | Time the Event was created, milliseconds since epoch |
| Source | `event.getSource()` | `currentEvent.source` | Object that fired the event |

Example of an Event with a payload:

```java
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.execution.Event;

LocalAttributeMap<Object> attributes = new LocalAttributeMap<>();
attributes.put("productId", 42L);
attributes.put("quantity", 2);

Event event = new Event(this, "selected", attributes);

// event.getId() -> "selected"
// event.getAttributes().get("productId") -> 42L
// event.getAttributes().get("quantity") -> 2
```

The API provides `new Event(source, id)` without a payload and `new Event(source, id, attributes)` with a payload. `getAttributes()` returns a read-only `AttributeMap` that is **never null**; an event without a payload has an empty map. The `source` does not default to the user or HTTP request: for an event created by an action, it may be the action object itself.

**Event ID and payload are two independent parts**: two events with the same `selected` ID can still be created with different payloads; matching an ID on a transition does not automatically guarantee the payload satisfies the contract.

## 3. Accessing `currentEvent` in EL Expressions

Expressions used in flow definitions with Spring EL can reference `currentEvent` much like `flowScope`, `requestScope`, and `flowRequestContext`.

### 3.1. Reading the ID

```xml
<transition on="approve" to="approved">
    <evaluate expression="auditService.recordEvent(currentEvent.id)" />
</transition>
```

`currentEvent.id` maps to `Event.getId()`. In a single transition `on="approve"`, the ID is already obvious, so this example mainly demonstrates syntax. This value is especially useful when shared logic or an action needs to distinguish which outcome was just raised.

### 3.2. Reading an Attribute by Name

```xml
<transition on="selected" to="review">
    <set name="flowScope.selectedProductId"
         value="currentEvent.attributes.productId" />
</transition>
```

You can also use map-access syntax:

```xml
<set name="flowScope.selectedProductId"
     value="currentEvent.attributes['productId']" />
```

Both forms read the `productId` key from the payload. The `['productId']` syntax is helpful when a key name is awkward to express with dot notation.

### 3.3. Reading Multiple Attributes

```xml
<transition on="selected" to="review">
    <evaluate expression="cartService.recordSelection(
        currentEvent.attributes.productId,
        currentEvent.attributes.quantity)" />
</transition>
```

Each attribute name must match the contract of the **event source**. If `quantity` is absent, accessing it may return `null`; the service should not assume every `selected` event carries properly typed data.

### 3.4. Event Creation Time

```xml
<transition on="approved" to="done">
    <evaluate expression="auditService.recordEventTime(
        currentEvent.timestamp)" />
</transition>
```

The timestamp is when the Event was created. It is **different** from when a database transaction commits, when the browser renders, or when an external system confirms successful processing. Critical business audit information should be recorded in the service/DB inside the corresponding transaction.

## 4. How Does `currentEvent` Differ from `requestParameters`?

Suppose the browser submits a form:

```http
POST /checkout?execution=e1s1
Content-Type: application/x-www-form-urlencoded

_eventId=continue&shippingCode=EXPRESS
```

Each value has a different role:

- `_eventId=continue` is a request convention Web Flow can use to resolve the **event ID** `continue`.
- `shippingCode=EXPRESS` is a **form/request parameter**; Web Flow can bind it into a form model per configuration, or the app can read it via `requestParameters.shippingCode`.
- `currentEvent` is the **Event** object currently being processed; its `attributes` map depends on how the event source constructed the payload.

**There is no general guarantee that every HTTP form field automatically becomes `currentEvent.attributes.<field>`.** An Event created by an Action can have a payload entirely computed by the server. Conversely, a user sending a form field does not prove an Action copied that field into attributes.

| What Do You Need to Know? | Data to Read |
|---|---|
| Which event triggered the transition | `currentEvent.id` or the `on` attribute |
| Current form field | Form model after binding/validation, or `requestParameters` when intentionally reading directly |
| Action result attached to the Event | `currentEvent.attributes.key` |
| State persisting across multiple steps | `flowScope` or an appropriate model scope |
| Form error messages | Binding/validation and `messageContext` |

Do not treat `currentEvent` as a copy of `HttpServletRequest`. Web Flow has its own request abstraction layer and can receive events from multiple sources.

## 5. Creating an Event with a Payload in a Java Action

Consider a `checkout` flow. After the user picks a shipping method, an action checks the code stored in `flowScope.shippingCode`. The action returns an `Event` with ID `selected` carrying the method code and estimated days; an invalid choice returns `invalid`.

### 5.1. Java Action Implementing the SWF API

```java
package com.example.checkout.flow;

import org.springframework.stereotype.Component;
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

@Component("shippingSelectionAction")
public final class ShippingSelectionAction implements Action {

    @Override
    public Event execute(RequestContext context) {
        // The shipping selection state placed the value into flowScope.
        String code = context.getFlowScope().getString("shippingCode");

        if (!"STANDARD".equals(code) && !"EXPRESS".equals(code)) {
            return new Event(this, "invalid");
        }

        LocalAttributeMap<Object> payload = new LocalAttributeMap<>();
        payload.put("optionCode", code);
        payload.put("estimatedDays",
                "EXPRESS".equals(code) ? 1 : 3);

        return new Event(this, "selected", payload);
    }
}
```

Key points to understand:

1. `execute(RequestContext)` is the method of `org.springframework.webflow.execution.Action`.
2. `shippingCode` belongs to the execution and is never stored in a field on the singleton Action.
3. The Action verifies the value is in the allowed set before firing the `selected` outcome.
4. The `optionCode`/`estimatedDays` payload is constructed intentionally.
5. The `invalid` branch carries none of these attributes; the error transition must not access them.

The pattern above illustrates Events. In a real application, shipping fee calculations or eligibility to use a shipping method must be re-verified in a domain service, not trusted from a self-supplied estimated day count.

### 5.2. `action-state` and Transition Reading the Payload

In a flow definition with the proper SWF namespace:

```xml
<view-state id="chooseShipping">
    <transition on="continue" to="resolveShipping" />
</view-state>

<action-state id="resolveShipping">
    <evaluate expression="shippingSelectionAction" />

    <transition on="selected" to="review">
        <set name="flowScope.confirmedShippingCode"
             value="currentEvent.attributes.optionCode" />
        <set name="flowScope.estimatedShippingDays"
             value="currentEvent.attributes.estimatedDays" />
    </transition>

    <transition on="invalid" to="chooseShipping" />
</action-state>

<view-state id="review">
    <transition on="back" to="chooseShipping" />
    <transition on="confirm" to="completed" />
</view-state>

<end-state id="completed" />
```

This is an **illustrative XML snippet**: it assumes `shippingCode` was saved and validated on `chooseShipping`, the `shippingSelectionAction` bean is registered, and template/view resolvers are configured. In real usage, the `confirm` event must pass through an action checking order preconditions and a proper transaction before completing.

When `ShippingSelectionAction` returns the `selected` Event, the engine chooses the `on="selected"` transition. Inside that transition's actions:

```text
Event just fired:
  id = "selected"
  attributes = {
      optionCode: "EXPRESS",
      estimatedDays: 1
  }

currentEvent.id = "selected"
currentEvent.attributes.optionCode = "EXPRESS"
currentEvent.attributes.estimatedDays = 1

Result:
  flowScope.confirmedShippingCode = "EXPRESS"
  flowScope.estimatedShippingDays = 1
  next state = review
```

If the Action fires `invalid`, the `on="invalid"` transition returns to the selection step without reading payload attributes meant only for the success outcome.

### 5.3. Two Distinct Events in One Journey

```mermaid
sequenceDiagram
    actor U as User
    participant V as chooseShipping
    participant F as FlowExecution
    participant A as ShippingSelectionAction
    U->>V: Continue after selecting EXPRESS
    V->>F: Event continue
    F->>F: Transition to resolveShipping
    F->>A: execute(RequestContext)
    A->>A: Validate shippingCode
    A-->>F: Event selected + payload
    F->>F: Transition on=selected
    F->>F: Read currentEvent.attributes
    F->>F: Write flowScope, enter review
```

The `continue` event from the view-state triggers one state transition; the action-state then creates a **new** Event named `selected`. When handling the `selected` transition, `currentEvent` is the Event created by the action, not the earlier `continue` Event.

## 6. Reading an Event in Java Code via `RequestContext`

Instead of EL, Java code can call `RequestContext.getCurrentEvent()`:

```java
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public final class EventInspector {

    public static void inspect(RequestContext context) {
        Event event = context.getCurrentEvent();
        if (event == null) {
            return;
        }

        String id = event.getId();
        Object optionCode = event.getAttributes().get("optionCode");

        if ("selected".equals(id) && optionCode instanceof String) {
            String code = (String) optionCode;
            // Process per the application's validated contract.
        }
    }
}
```

**Always check for null:** according to the Javadoc, `getCurrentEvent()` returns `null` when no event has been fired yet. For instance, an action during flow startup may not have any user event yet. Do not dereference `currentEvent.id` inside `on-start` unless an event is guaranteed to exist.

Use `AttributeMap`'s typed getter when appropriate:

```java
Event event = context.getCurrentEvent();
if (event != null && "selected".equals(event.getId())) {
    String code = event.getAttributes().get("optionCode", String.class);
    // code may be null if the payload lacks the key.
}
```

`get(name, Class)` can throw an error if the value exists but has a different type. Therefore, an event payload also needs a **data contract** (key names, types, whether required), just like flow inputs.

### 6.1. Listeners Should Use the Event Parameter Directly

In `FlowExecutionListener`, the `eventSignaled(RequestContext, Event)` callback already receives the `Event` parameter:

```java
@Override
public void eventSignaled(RequestContext context, Event event) {
    String eventId = event.getId();
    // Log only permitted metadata; avoid logging all attributes.
}
```

In this callback, using `event` directly is clearer than re-reading `context.getCurrentEvent()`. Signaling an event **does not guarantee** a matching transition exists or a new state was entered. When measuring navigation, distinguish between event signaled, transition selected, and state entered.

## 7. When Can `currentEvent` Be Null or Missing Attributes?

Two cases must be considered separately:

- **No event yet:** `currentEvent == null`.
- **Event present, but payload lacks a key:** `currentEvent.attributes.optionCode == null`.

An event without a payload is completely valid:

```java
Event event = new Event(this, "cancel");
```

It has `id="cancel"`, with empty attributes. A `transition on="cancel"` can match without needing any payload. Never conclude that a `cancel` event is malformed just because `optionCode` is missing.

In Spring EL, you can guard `currentEvent` before reading it:

```xml
<evaluate expression="auditService.record(
    currentEvent != null ? currentEvent.id : 'none')" />
```

This is **Spring EL** conditional syntax; if the application uses a different EL implementation, check compatibility. In practice, it is best to place logic that needs `currentEvent` inside a transition with a clear event contract rather than putting event-dependent expressions into flow-startup actions.

## 8. An Event ID Does Not Prove the Payload Is Valid

Consider this flow:

```xml
<action-state id="calculate">
    <evaluate expression="pricingAction" />
    <transition on="success" to="review">
        <set name="flowScope.total"
             value="currentEvent.attributes.total" />
    </transition>
    <transition on="error" to="retry" />
</action-state>
```

The `success` transition is chosen by **ID**. If `pricingAction` returns `Event(this, "success")` without `total`, the transition still matches, yet the `<set>` into `flowScope.total` receives no expected data. That is an **action payload contract bug**, not a transition-name matching bug.

To prevent this mistake:

1. List all **event IDs** an Action can return.
2. Specify for each event ID which attributes are required and their types.
3. Fire the success event only after the data has been computed and verified.
4. Use an `error`/`invalid` branch whenever results do not meet the contract.
5. When data affects security or transactions, continue checking permissions/transactions in the service.
6. Never assume `currentEvent.attributes` contains fields not defined by the event source.

## 9. Lifecycle of `currentEvent` Across States and Requests

An execution can span many HTTP requests, yet `currentEvent` holds info for **the event currently being processed by the engine**, not a history of all events that ever occurred.

```text
Request A: launch checkout
  → no event signaled yet, currentEvent may be null
  → enter view chooseShipping

Request B: submit continue
  → currentEvent.id = continue
  → move to action-state resolveShipping
  → Action fires Event selected
  → currentEvent.id = selected
  → currentEvent.attributes.optionCode = EXPRESS
  → flowScope records choice, render review

Request C: submit back
  → currentEvent.id = back
  → return to chooseShipping
  → do not assume currentEvent is still selected
```

Therefore:

- If a value is needed in a later state or subsequent request, explicitly store it in `flowScope`, a model scope, or the DB.
- If you need an event history for auditing, write an appropriate record at the moment the event is fired/handled.
- Never hold a reference to `RequestContext` in a singleton or static variable for use in a later request.
- Never rely on `currentEvent` during view re-rendering, page refresh, or flow launch without guaranteeing an event has been fired.

## 10. How Do Events and Form Binding Actually Work Together?

A flow typically has two separate data streams:

```mermaid
flowchart TD
    A["HTTP form parameters"] --> B["View-state binding & validation"]
    B --> C["Form model / flowScope"]
    D["Event ID from view or Action"] --> E["currentEvent.id"]
    D --> F["Event attributes if source provides payload"]
    F --> G["currentEvent.attributes"]
    E --> H["Select transition"]
    G --> I["Transition action reads payload"]
    C --> I
    H --> I
    I --> J["Next state"]
```

For example, `shippingCode=EXPRESS` is bound and validated into a draft. When the `continue` event moves the flow into an action-state, the action reads the draft, validates rules, and fires `selected` with a normalized payload. The `selected` transition can then read that payload and persist the needed state.

This cleanly separates responsibilities across layers:

- **Binding:** maps form parameters into fields of a Java model.
- **Validation:** checks value validity and business permissions.
- **Event:** signals control-flow outcomes.
- **Transition:** decides the next state.
- **Scopes:** retain values genuinely needed across steps.

Never use event attributes as a replacement for Bean Validation or security checks.

## 11. Security and Logging for Event Attributes

Attributes may hold order codes, quantities, personal details, or domain objects. When inspecting or passing data around, remember:

- **Do not log the entire payload map:** `event.getAttributes().toString()` can leak passwords, emails, or transaction data into logs.
- **Do not trust event data unconditionally:** if an attribute originates from the browser, validate and authorize it before any business operation.
- **Do not pass large object graphs:** an Event payload should normally contain compact IDs/codes/result values, not deeply linked JPA entities or files.
- **Do not treat timestamp as commit time:** `Event.getTimestamp()` reflects when the Event was constructed; the service/DB determines when the business operation truly commits.
- **Do not mistake source for identity:** `getSource()` may be an action bean. Obtain user identity from the authentication mechanism.
- **Do not use random/user IDs as metric labels:** record bounded event IDs, flow IDs, or state IDs; private values belong under separate logging/tracing policies.

When you only need to know which state the user transitioned into, logging `stateEntered` can be more useful than dumping the full payload. When transaction results must be audited, write them inside a reliable transaction/service.

## 12. Common Pitfalls and How to Check Them

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| `currentEvent` is null in `on-start` | No event has been fired yet | Do not dereference before an event; place logic in an appropriate transition |
| `currentEvent.id` differs from clicked button name | An Action fired a new outcome event | Trace the sequence of states/events in the execution |
| `selected` fired, but `optionCode` is missing | Action omitted payload or used wrong key | Inspect the `Event` constructor and outcome attributes |
| Form has `shippingCode`, yet `currentEvent.attributes.shippingCode` is empty | Form fields are not copied into event attributes | Check model binding/`requestParameters` |
| Error casting `String` to `Long` | Payload type differs from contract | Check types in `LocalAttributeMap` and converter/service |
| Value disappears when reading payload on next request | Event changed with the new user action | Store needed data in `flowScope`/model |
| Event appears in audit log, but no state transition | Event did not match or transition failed | Cross-check event, transition, exceptions, and actual state |
| Flow enters success branch despite business failure | Action fired wrong ID or error handling missed | Review transaction/service contract and event outcomes |

A notable gotcha: `Event.getAttributes()` exposes a **read-only** interface. Adding attributes must be designed at the event source or by constructing a new data map; do not attempt to mutate the map after the Event has been created.

## 13. Practice Matrix and Exercise

Based on the Java Action and shipping-selection XML flow in section 5, verify these scenarios:

| Input / Action | Event Fired | Expected Payload | Result |
|---|---|---|---|
| Choose `STANDARD` | `selected` | `optionCode=STANDARD`, `estimatedDays=3` | Proceeds to `review` |
| Choose `EXPRESS` | `selected` | `optionCode=EXPRESS`, `estimatedDays=1` | Proceeds to `review` |
| Choose unknown code | `invalid` | No payload required | Returns to `chooseShipping` |
| Flow just launched | No event yet | Must not dereference `currentEvent.id` when null | No expression evaluation error |
| User submits form field | View event per configuration | Form field is not necessarily in Event | Read via binding/model |
| `selected` event missing `optionCode` | `selected` | Contract violation | Test catches missing data |
| After review, user clicks Back | `back` | Does not depend on prior payload | Returns to the proper state |

### 13.1. Event-Reading Exercise

Given the Java Action:

```java
LocalAttributeMap<Object> attributes = new LocalAttributeMap<>();
attributes.put("documentId", 123L);
attributes.put("valid", true);

return new Event(this, "checked", attributes);
```

And the transition:

```xml
<transition on="checked" to="review">
    <set name="flowScope.documentId"
         value="currentEvent.attributes.documentId" />
</transition>
```

Answer the following:

1. Which ID causes the transition to match?
2. Where does `documentId` come from and what is its type?
3. If the Event still has ID `checked` but omits `documentId`, does the transition match?
4. Can this be replaced with `requestParameters.documentId` when the request never contained that parameter?

**Answers:** (1) `checked`; (2) from the Event's payload, type `Long`; (3) the ID still matches, but the transition action receives null / violates the contract; (4) no, `requestParameters` only reflects request data, whereas an Event payload can be created independently on the server.

## 14. Key Takeaways

In Spring Web Flow, `currentEvent` lets you read **the Event object currently being processed**. `currentEvent.id` tells you **what just happened**, while `currentEvent.attributes` tells you **what data the source deliberately attached**.

Read the payload inside the transition triggered by that Event or in Java via `RequestContext.getCurrentEvent()`, always accounting for `null`, missing keys, and type mismatches. When data must persist across multiple requests, explicitly move it into `flowScope`/model or a business repository; when form fields are needed, use binding/validation.

This mechanism ties naturally into the entire **state → event → transition → subflow** journey: events carry short-lived signals and payloads; the flow definition picks the route; and the execution holds state for subsequent steps.

### References

- [Spring Web Flow 2.5.1 – Expression Language: currentEvent](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/#_currentevent) – official example with `currentEvent.attributes.guest`.
- [Spring Web Flow 2.5.1 – Event API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/Event.html) – `getId()`, `getAttributes()`, and `getTimestamp()`.
- [Spring Web Flow 2.5.1 – RequestContext API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/RequestContext.html) – `getCurrentEvent()` and scopes.
- [Spring Web Flow 2.5.x – Executing actions](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/actions.html) – returning an Event from `Action` and handling it in an action-state.
- [Spring Web Flow 2.5.1 – LocalAttributeMap API](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/core/collection/LocalAttributeMap.html) – map-based payloads and typed getters.
