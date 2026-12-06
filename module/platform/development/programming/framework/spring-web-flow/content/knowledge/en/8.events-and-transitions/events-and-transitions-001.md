# Event IDs, Event Sources, and Associated Data in Spring Web Flow

When building a multi-screen registration, ordering, or identity verification workflow, clicking **Next**, **Back**, or **Confirm** is not simply navigating to another URL. Each action is an **event** processed in the context of the **current state**. Spring Web Flow (SWF) uses the **event ID** to select the matching **transition**, while allowing data from forms, business actions, or subflows to be carried across steps of a flow.

This lesson focuses on three questions: what an event ID represents; where events come from; and where data accompanying an event should be accessed, validated, and stored. This is the foundation for separating navigation logic from Spring MVC controllers and precisely controlling a multi-step journey.

## 1. What Is an Event ID?

In SWF, an **event** is a signal indicating that something has just happened. An event has an **ID** (an identifier string) and may have **attributes** (attached values). A transition declares `on="<event-id>"` to state: *if the current state receives an event with this ID, execute that transition*.

For example:

```xml
<view-state id="shipping" model="shippingForm">
    <transition on="next" to="payment" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

- `shipping` is the **state ID**: identifies the current screen.
- `next` and `cancel` are **event IDs**: identify what the user wants to do.
- `payment` and `cancelled` are the **target state IDs** of the corresponding transitions.
- `on` **matches the ID**; it does not directly receive the value of the entire form.

The name `next` can be used across multiple states while leading to different destinations. Therefore, **the meaning of an event depends on the current state**. In practice, use consistent, readable IDs such as `next`, `back`, `saveDraft`, `confirm`, `cancel`, `success`, `duplicate`, `failure`; keep exact casing consistent across all places that fire and handle events.

An event is typically described by three parts:

| Component | Role | Example |
|---|---|---|
| `source` | The object that created the event at the Java API level | An action object checking a condition |
| `id` | Event code used to select a transition | `approved`, `rejected` |
| `attributes` | Optional metadata accompanying the event | `reasonCode`, `remainingQuota` |

**Key distinction:** the event ID answers *"what just happened?"*; business data answers *"on which object and with what values?"*. For example, `confirm` is the ID, whereas the customer's name and shipping address belong to the bound form object.

## 2. Common Event Sources

### 2.1. User Sends an Event from a `view-state`

While on a page rendered by a `view-state`, the user can send a request carrying the special `_eventId` parameter. SWF recognizes the event ID to trigger a transition declared on that state.

**Approach 1 — button name prefixed with `_eventId_`:**

```html
<form action="${flowExecutionUrl}" method="post">
    <input type="text" name="fullName" />
    <button type="submit" name="_eventId_next">Next</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

Which button is clicked determines `next` or `cancel`. Fields such as `fullName` are **request/form data** and do not automatically become event attributes.

**Approach 2 — pass the ID via the value of `_eventId`:**

```html
<form action="${flowExecutionUrl}" method="post">
    <button type="submit" name="_eventId" value="back">Back</button>
    <button type="submit" name="_eventId" value="confirm">Confirm</button>
</form>
```

**Approach 3 — navigation link within a flow:**

```html
<a href="${flowExecutionUrl}&amp;_eventId=back">Back</a>
```

In this HTML example, `&amp;` is how `&` is escaped in a URL attribute. When using a template engine or Spring MVC URL support tags, let the engine encode parameters properly. Use the current flow's `flowExecutionUrl` so SWF can associate the request with the flow execution; do not manually construct a fixed URL that omits the execution key. Operations that modify data should use POST and an appropriate CSRF protection mechanism.

### 2.2. Action Result in an `action-state`

An `action-state` typically invokes a business service or action. Its return value can be converted into an event to determine the next branch. For example, a service returns `success`, `duplicate`, or `failure`:

```xml
<action-state id="persistRegistration">
    <evaluate expression="registrationService.register(flowScope.registration)" />
    <transition on="success" to="completed" />
    <transition on="duplicate" to="editRegistration" />
    <transition on="failure" to="failed" />
</action-state>
```

Here, no HTML button sends `success`. The return value from `registrationService.register(...)` raises the corresponding outcome event. The service needs a clear return contract, such as well-defined valid result strings. An `Event` object can be returned when attributes need to be attached; section 4 illustrates this.

Distinguish between **an explicitly returned business outcome** and **a Java exception**. An unhandled exception does not automatically become the `failure` event ID. Design an appropriate error branch or exception handling mechanism; SWF also provides `on-exception` configuration for error cases, which is distinct from `on` used to match event IDs.

### 2.3. Subflow Ends and Reports Its Outcome to the Parent Flow

A parent flow can invoke a child flow via a `subflow-state`. When the child flow reaches an `end-state`, the **end-state's ID** becomes the outcome that the parent flow uses to select a transition.

```xml
<!-- In the parent flow -->
<subflow-state id="verifyCustomer" subflow="customerVerification">
    <input name="customerId" value="flowScope.customer.id" />
    <transition on="verified" to="reviewOrder" />
    <transition on="cancelled" to="editCustomer" />
</subflow-state>
```

```xml
<!-- In the child flow customerVerification -->
<end-state id="verified" />
<end-state id="cancelled" />
```

The fact that the child flow ends with `verified` does not by itself guarantee that the customer has been verified: the actual verification step must be performed by an action/service in the child flow. If you need to pass verification results back out, use the subflow **output** mechanism to transfer data to the parent flow; do not try to cram all data into the event ID.

### 2.4. Java Action Explicitly Creates an `Event`

For actions implementing `org.springframework.webflow.execution.Action`, the `execute(RequestContext)` method returns an `Event` with a specific ID. This is useful when you need control over both the outcome and metadata:

```java
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.execution.Action;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class CheckEligibilityAction implements Action {
    private final EligibilityService eligibilityService;

    public CheckEligibilityAction(EligibilityService eligibilityService) {
        this.eligibilityService = eligibilityService;
    }

    @Override
    public Event execute(RequestContext context) {
        Registration registration =
                (Registration) context.getFlowScope().get("registration");

        EligibilityResult result = eligibilityService.check(registration);
        LocalAttributeMap<Object> attributes = new LocalAttributeMap<>();
        attributes.put("reasonCode", result.getReasonCode());

        String eventId = result.isEligible() ? "eligible" : "ineligible";
        return new Event(this, eventId, attributes);
    }
}
```

`eligible`/`ineligible` decides the path forward; `reasonCode` is the data accompanying the event. The `EligibilityService`, `EligibilityResult`, and `Registration` classes in this example are application-defined domain types.

## 3. Execution Flow: From Button Click to Transition

Consider a two-screen registration workflow: `editRegistration` and `reviewRegistration`. The user fills out the form, reviews it, goes back to edit if needed, and then confirms.

```mermaid
flowchart TD
    A[editRegistration: enter form] -->|next + valid binding/validation| B[reviewRegistration: review]
    A -->|next + validation error| A
    A -->|cancel| X([cancelled])
    B -->|back| A
    B -->|confirm| C[persistRegistration: call service]
    C -->|success| D([completed])
    C -->|duplicate| A
    C -->|failure| E([failed])
```

Abbreviated flow definition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <var name="registration" class="com.example.registration.Registration" />

    <view-state id="editRegistration"
                view="registration/edit"
                model="registration">
        <transition on="next" to="reviewRegistration"
                    bind="true" validate="true" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="reviewRegistration" view="registration/review">
        <transition on="back" to="editRegistration" />
        <transition on="confirm" to="persistRegistration" />
    </view-state>

    <action-state id="persistRegistration">
        <evaluate expression="registrationService.register(registration)" />
        <transition on="success" to="completed" />
        <transition on="duplicate" to="editRegistration" />
        <transition on="failure" to="failed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
    <end-state id="failed" />
</flow>
```

In a JSP using Spring Form tags, the form can be submitted with:

```jsp
<form:form method="post" action="${flowExecutionUrl}"
           modelAttribute="registration">
    <label for="email">Email</label>
    <form:input path="email" id="email" />
    <form:errors path="email" />

    <button type="submit" name="_eventId_next">Next</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

Processing sequence for the `next` event in `editRegistration`:

1. The request hits the current flow execution's URL carrying `_eventId_next` and the `email` field value.
2. SWF resolves the event ID as `next` and looks up the matching transition from `editRegistration`.
3. Because the transition has `bind` and `validate` enabled, SWF binds the request data into the `registration` model and runs the configured validation mechanism.
4. If valid, the flow transitions to `reviewRegistration`; if binding/validation errors occur, the flow stays in or re-renders the input view along with error messages instead of following the intended transition.
5. When the user clicks `confirm`, the flow moves to `persistRegistration`; the service determines the next branch via the `success`, `duplicate`, or `failure` event.

`bind="false"` on the `cancel` branch allows cancelling the operation without attempting to save incomplete form values. In a real application, you must configure Bean Validation or a validator for the model; `validate="true"` only takes effect when corresponding validation rules exist.

## 4. Data Accompanying an Event: Three Different Channels

Although processed during the same state transition, **request parameters**, **event attributes**, and **flow scopes** have different origins, lifetimes, and purposes.

| Data Channel | Where It Is Created | How It Is Used | What It Should Contain |
|---|---|---|---|
| Request parameters | URL, form POST, input fields | `requestParameters` or binding into the `view-state`'s `model` | Data just submitted by the user, `_eventId` event indicator |
| Event attributes | Java action creating an `Event` with attributes | `currentEvent.attributes` in the event-handling context | Small metadata about **the outcome that just happened**, such as a reason code |
| Flow scopes | Actions, form binding, or SWF assignments | `flowScope`, `viewScope`, `flashScope`, ... | State that needs to be retained to continue the journey |

### 4.1. Request Parameters Are Not Event Attributes

When submitting:

```text
POST /register?execution=e1s2
_eventId=next
email=learner@example.org
```

`next` is the event ID, while `email` is a request parameter. In flow expressions, `requestParameters.email` represents data from the current request. For multi-field forms, configure `model` and use **binding + validation** rather than manually copying each parameter into `flowScope`.

Do not treat `requestParameters` as a trusted data source. The `_eventId` field, form values, and all query parameters can be tampered with by the client. Always verify permissions, valid values, and business rules on the server side.

### 4.2. Event Attributes Are Short-Lived Metadata of an Action Result

In the `CheckEligibilityAction` example, the Java event contains:

```text
Event {
  id         = "ineligible",
  attributes = { reasonCode = "AGE_LIMIT" }
}
```

When processing the corresponding transition, SWF expressions can reference `currentEvent.attributes.reasonCode`. For example, in an `action-state` invoking the `execute` method of a configured action bean:

```xml
<action-state id="checkEligibility">
    <evaluate expression="checkEligibilityAction.execute(flowRequestContext)" />
    <transition on="eligible" to="reviewRegistration" />
    <transition on="ineligible" to="editRegistration">
        <set name="flashScope.reasonCode"
             value="currentEvent.attributes.reasonCode" />
    </transition>
</action-state>
```

Here, `flowRequestContext` is the context variable provided by SWF; `checkEligibilityAction` is a registered bean so the expression resolver can locate it. Crucially, **event attributes belong to the current event**, not a long-term store to be read arbitrarily many states later. If the next screen needs `reasonCode`, explicitly copy the value into an appropriate scope on the transition.

### 4.3. Scopes Determine How Long Data Lives

| Scope | Typical Usage Lifetime | Example |
|---|---|---|
| `requestScope` | Within a single request processing cycle | Temporary data for the current request |
| `flashScope` | Short-term information across the next processing/rendering step | Failure message or reason code to display |
| `viewScope` | Tied to a `view-state` while that view remains active | Data specific to the current input screen |
| `flowScope` | Within a single flow execution | `registration`, shopping cart, multi-step data |
| `conversationScope` | Within a conversation containing a flow execution and related subflows | Data needing to be shared across a broader conversation scope |

For a multi-step wizard, **`flowScope` is usually the right place for the business model being built**. Use `viewScope` for state needed on only one screen; use `flashScope` for short-lived messages. Avoid storing large objects, unnecessary sensitive information, or resource-bound objects such as database connections in long-lived flow/conversation scopes. Actual lifetimes are also affected by repository configuration, session settings, and how SWF persists flow executions.

### 4.4. Passing Data Into and Out of Subflows

A parent flow passes **input** to a subflow via the `<input>` element; the subflow declares the data it expects to receive and can publish **output** when it finishes. The event ID returned to the parent flow is the routing outcome (`verified`, `cancelled`, ...), while verification data is output. Separating these two kinds of information keeps the subflow reusable without needing IDs like `verified_customer_123`.

## 5. How to Choose Event IDs and Payloads

A solid event contract typically has these characteristics:

- **IDs describe outcomes or intent**, such as `confirm`, `paymentApproved`, `stockUnavailable`; avoid IDs that vary with data like `confirm_order_987`.
- **Transitions are declared per state**, because the same `cancel` in `editRegistration` and in `reviewRegistration` may require different cleanup.
- **Payloads are placed in the right channel**: forms → model binding; small action outcomes → event attributes; multi-step state → flow scope; subflow data → input/output.
- **Business error branches are modeled explicitly**, such as `duplicate` or `insufficientBalance`. System errors should be logged and handled appropriately rather than silently mapped to a business outcome.
- **Do not treat an event ID as authorization**: always verify whether the user is permitted to perform the action in that state.

An event contract table can be shared across frontend, backend, and QA teams:

| Current State | Source | Event ID | Associated Data | Next State |
|---|---|---|---|---|
| `editRegistration` | Form button | `next` | Fields of the `registration` model | `reviewRegistration` if validation succeeds |
| `editRegistration` | Form button | `cancel` | No form binding needed | `cancelled` |
| `reviewRegistration` | Form button | `back` | `registration` held in flow | `editRegistration` |
| `reviewRegistration` | Form button | `confirm` | `registration` held in flow | `persistRegistration` |
| `persistRegistration` | Service/action | `success` | Registration result | `completed` |
| `persistRegistration` | Service/action | `duplicate` | Error code or duplicate info | `editRegistration` |

## 6. Common Pitfalls When Firing and Handling Events

**Confusing the event ID with the state name.** `next` in `<transition on="next" to="review"/>` is the transition condition, while `review` is the destination. If a button sends `_eventId_review` when the state only accepts `next`, the intended transition will not trigger.

**Forgetting the event parameter in a form.** A form that submits data without `_eventId` or a `_eventId_<id>` button will not automatically generate a `next` event as intended. Inspect the actual browser request and the corresponding transition definitions.

**Assuming every action produces `success`.** The outcome depends on what the action returns and how the framework converts that return value into an event. Explicitly document service/action return contracts and cover all valid branches.

**Mixing up input data with action results.** `requestParameters.email` is not `currentEvent.attributes.email`. If you need the email across multiple steps, bind it into a model in `flowScope`.

**Advancing despite an invalid form.** Check the `bind`/`validate` attributes, validator rules, and error-handling behavior. `cancel` or `back` buttons sometimes need `bind="false"` so they are not blocked by incomplete data.

**Storing long-lived payloads in events.** Event attributes are meant for metadata of the action just executed; after moving on to another event, do not expect them to remain the primary state store. When data is needed across multiple states, move it into the appropriate scope.

**Believing only the UI can fire events.** Clients can send `_eventId=confirm` manually. Transitions must be restricted by the active state, and every critical operation—such as confirming payment, placing an order, or approving an application—must have permissions and business preconditions verified by the service layer.

**Overlooking stale requests or multiple tabs.** SWF tracks flow executions; a URL containing an outdated execution key may no longer match the current snapshot depending on repository configuration. Test back navigation, refresh, multiple open tabs, and duplicate submissions before putting a flow into production.

## 7. Testing Events and Transitions

You can test flow definitions using Spring Web Flow's testing utilities (such as `AbstractXmlFlowExecutionTests`) or by integrating the application with Spring MVC and sending mock requests. What needs to be verified is **current state + event + data + transition result**, not just HTTP status codes.

| Scenario | Expectation |
|---|---|
| Start registration flow | Initial state is `editRegistration` |
| Send `next` with valid email | Data is bound; transitions to `reviewRegistration` |
| Send `next` with invalid email | Does not advance to review; validation errors are available for display |
| Send `cancel` from an incomplete form | Cancels the flow via transition without enforcing form validation |
| Send `back` from the review screen | Returns to `editRegistration`; entered data remains in the flow |
| Send `confirm` and service returns `duplicate` | Action raises outcome `duplicate` and returns to the edit screen |
| Action fires an event with `reasonCode` | Transition reads the attribute correctly and moves needed info into scope |
| Subflow ends with `verified`/`cancelled` | Parent flow selects the corresponding transition |
| Send an event not declared in the current state | No unintended state transition occurs; verify error reporting under current config |

With integration tests, also verify data stored in the flow, error messages, access permissions, and double-submit scenarios. Sensitive data or non-idempotent operations like payments also require duplicate-processing protection at the business layer rather than relying solely on flow navigation.

## 8. Hands-On Exercise

Extend the registration flow in section 3 according to the following requirements:

1. Add a `choosePlan` state between `editRegistration` and `reviewRegistration`, with two form events: `next` and `back`.
2. Store the selected plan in the flow model, ensuring data is preserved when the user navigates back to earlier steps.
3. Create an action that checks registration limits and returns two event IDs: `eligible` and `ineligible`. When `ineligible`, attach a `reasonCode` attribute and display a message on `choosePlan`.
4. Add an email verification workflow as a subflow with two `end-state`s, `verified` and `cancelled`; pass the necessary verification value via output.
5. Write tests covering the happy path, invalid form submission, the ineligible branch, and sending an unaccepted event from the current state.

The expected outcome is that every navigation step is expressed via **event IDs and transitions**, data is bound/validated before transitioning, and business states are stored in the proper scope. Looking at the flow definition, a reader should immediately know **who fires an event, what that event means, and which state is allowed to handle it**.
