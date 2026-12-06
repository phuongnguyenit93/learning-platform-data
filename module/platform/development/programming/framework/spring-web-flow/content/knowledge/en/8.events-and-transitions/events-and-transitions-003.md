# The `_eventId` Parameter and Event Button Naming Conventions in Spring Web Flow

## 1. Why Does a Form Need to Send an Event?

In **Spring Web Flow (SWF)**, a page in a multi-step journey does not just submit data to the server. It also needs to state clearly **which action the user wants to take**. On the very same registration page, a user might click **Next**, **Back**, **Save Draft**, or **Cancel**. Each action can trigger a different `transition`, while form data is still processed according to the `view-state`'s rules.

Web Flow uses an **event ID** to recognize the action. With HTTP forms in standard Spring MVC integration, the event ID can be sent via a parameter named `_eventId` or via a **submit button name starting with `_eventId_`**.

```text
POST /app/registration?execution=e1s1
Content-Type: application/x-www-form-urlencoded

_eventId=next&fullName=An%20Nguyen&email=an%40example.com
```

In this example:

- `/app/registration` identifies the flow's route.
- `execution=e1s1` is the **execution key issued by Web Flow**, identifying the running instance to resume; the `e1s1` format is illustrative only.
- `_eventId=next` requests firing an event named `next` in the current state.
- `fullName` and `email` are form data for the binding/validation mechanism to process.

**Event ID and execution key are two distinct concepts.** The execution key indicates *which running instance* to process; the event ID indicates *which action* to perform inside that instance.

## 2. From an HTTP Event to a Flow Transition

Suppose the flow has an `enterDetails` state:

```xml
<view-state id="enterDetails"
            view="registration/details"
            model="registrationForm">
    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled"
                bind="false" validate="false" />
</view-state>
```

When a request belonging to an execution currently in `enterDetails` carries the `next` event, Web Flow looks for a transition with `on="next"`. If form processing succeeds, the execution proceeds to `review`. If the event is `cancel`, the flow can move to `cancelled` via the second transition.

```mermaid
flowchart LR
    U["Form in enterDetails"] --> R["Request + execution key + event"]
    R --> E{"Event ID?"}
    E -->|"next"| V["Binding / validation"]
    V -->|"Valid"| N["Transition on=next → review"]
    V -->|"Has errors"| U
    E -->|"cancel"| C["Transition on=cancel → cancelled"]
    E -->|"no match"| X["No matching transition"]
```

The diagram depicts a typical configuration. Binding and validation rules can be tuned per transition, and other error/event handlers may also exist. **The `_eventId` parameter does not automatically choose the target state**: the flow definition decides which events are valid and where they lead.

| Component | Role |
| --- | --- |
| `_eventId` | Parameter name requesting an event to be fired |
| `next`, `back`, `confirm` | **Event IDs** defined by the flow author |
| `<transition on="next" ... />` | Configuration for how to handle the `next` event in that state |
| `to="review"` | Target state of the transition, declared in the flow |
| `execution=...` | Identifier of the running execution, independent of the event ID |
| `model="registrationForm"` | Target object receiving bound data if the state performs binding |

## 3. Approach 1: Use `_eventId` and Put the Event ID in the Value

This is the most readable format:

```html
<form method="post" action="/registration?execution=KEY_FROM_FLOW">
    <input name="fullName" type="text">
    <button type="submit" name="_eventId" value="next">
        Next
    </button>
</form>
```

When clicked, the browser sends the name–value pair `_eventId=next`. In a real application, **never hardcode the action URL** as shown in the illustrative snippet: use the continuation URL provided to the view by Web Flow.

A useful aspect of this approach is that multiple buttons on the same form can share the name `_eventId`, each carrying its own **distinct value**:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="fullName">Full Name</label>
    <input id="fullName" name="fullName" type="text">

    <button type="submit" name="_eventId" value="back">
        Back
    </button>
    <button type="submit" name="_eventId" value="next">
        Next
    </button>
</form>
```

With proper Web Flow and JSP integration, `${flowExecutionUrl}` is the execution URL supplied to the view by the framework. Standard browsers only submit **the activated submit button**, so clicking `Back` sends `_eventId=back`, while clicking `Next` sends `_eventId=next`.

**Distinguish the submitted value from the display label.** The text `Back` can be translated into another language without changing the event ID `back`. The flow only matches the event ID; it does not read the button's text.

### 3.1. Using a Hidden Input When a Form Has Only One Action

If the form always performs `next`, the event can be sent via a hidden input:

```html
<form method="post" action="CONTINUATION_URL">
    <input type="hidden" name="_eventId" value="next">
    <input type="email" name="email" required>
    <button type="submit">Next</button>
</form>
```

This works well when there is no other event choice. If the same form has two buttons `back` and `next` while retaining a hidden `_eventId=next` input, clicking `back` can produce **two event values** or unpredictable behavior. Stick to one consistent convention rather than mixing multiple event-sending styles in the same request.

## 4. Approach 2: Put the Event ID in the Button Name `_eventId_<event-name>`

Web Flow also recognizes events from the **suffix of a submit control's name**, a convention commonly seen in JSP applications:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="email">Email</label>
    <input id="email" name="email" type="email">

    <button type="submit" name="_eventId_back" value="back">
        Back
    </button>
    <button type="submit" name="_eventId_next" value="next">
        Next
    </button>
</form>
```

When the `Next` button is activated, the browser sends a parameter whose **name** is `_eventId_next`. The framework extracts the event ID `next` from the portion after the `_eventId_` prefix. With this convention, the event resides in the **control's name**; `value="next"` is not what determines the event name. Still, using a clear value makes inspecting requests easier.

Comparing the two POST requests semantically:

```text
Style 1 - event in value:
_eventId=next&email=an%40example.com

Style 2 - event in name:
_eventId_next=next&email=an%40example.com

Both request the event named "next"
in Web Flow HTTP integrations supporting this convention.
```

| Criterion | `name="_eventId" value="next"` | `name="_eventId_next"` |
| --- | --- | --- |
| Event ID is taken from | The **value** of the `_eventId` parameter | The **suffix** after `_eventId_` |
| Multiple submit buttons | Same `name`, different `value` | Each button has its own `name` |
| Back button example | `name="_eventId" value="back"` | `name="_eventId_back"` |
| Confirm button example | `name="_eventId" value="confirm"` | `name="_eventId_confirm"` |
| Common mistake | Forgetting to set the right `value` | Misspelling the suffix in `name` |

Use **short, stable, and consistent** event names such as `next`, `back`, `saveDraft`, `confirm`, and `cancel`. An event ID is a configuration identifier; it carries no built-in business semantics for Web Flow just because it is named `save` or `confirm`.

### 4.1. Similar-Looking Names That Do Not Mean the Same Thing

```html
<!-- Fires event "next" via the _eventId_ prefix. -->
<button type="submit" name="_eventId_next">Next</button>

<!-- Fires event via the value of the _eventId parameter. -->
<button type="submit" name="_eventId" value="next">Next</button>

<!-- Does not follow Web Flow convention: this is just an ordinary field. -->
<button type="submit" name="next" value="yes">Next</button>

<!-- Does not submit the form when clicked without custom JavaScript handling. -->
<button type="button" name="_eventId_next">Next</button>
```

A `type="button"` button does not submit on its own; only `type="submit"` participates in standard HTML form submission. A `disabled` button is likewise omitted as a successful control. Such HTML details can prevent the server from receiving an event even when the user sees the button on screen.

Never rely on visual appearance or button placement to guess what event is sent. When debugging, open the browser's Network tool to check the **Request URL**, **Form Data**, and the exact parameter names sent.

## 5. Example Flow XML: Multi-Step Signup with `back`, `next`, `confirm`, and `cancel` Buttons

Suppose the application has a Java class `com.example.signup.SignupForm` and a Spring bean `signupService`. The form retains user data throughout the flow and calls the service at the confirmation step.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Form model belonging to this journey's execution. -->
    <var name="signupForm"
         class="com.example.signup.SignupForm" />

    <view-state id="enterDetails"
                view="signup/details"
                model="signupForm">
        <binder>
            <binding property="fullName" required="true" />
            <binding property="email" required="true" />
        </binder>

        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="review"
                view="signup/review"
                model="signupForm">
        <transition on="back" to="enterDetails"
                    bind="false" validate="false" />
        <transition on="confirm" to="completed">
            <evaluate expression="signupService.register(signupForm)"
                      result="flowScope.createdAccountId" />
        </transition>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <end-state id="completed"
               view="externalRedirect:contextRelative:/signup/success" />
    <end-state id="cancelled"
               view="externalRedirect:contextRelative:/signup/cancelled" />
</flow>
```

This flow demonstrates how **event IDs connect view buttons to transitions**:

- In `enterDetails`, `next` moves to `review`; `cancel` ends at `cancelled`.
- In `review`, `back` returns to `enterDetails`; `confirm` calls `signupService.register(...)` and proceeds to `completed`.
- A `confirm` event sent while in `enterDetails` **does not match** `review`'s `confirm` transition. An event name does not grant permission to skip states.
- `signupForm` data belongs to the execution, allowing it to span multiple view-states under Web Flow's managed lifecycle.

This is a learning example. To run in production, the application needs a flow registry/executor, Spring MVC integration, a view resolver, the two end pages, the service bean, and error handling. The service must validate business rules and authorization; persisting accounts must include duplicate-submission protection on confirm.

### 5.1. JSP for the Input Step

The `signup/details` page can use the event-in-**button-value** convention:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="fullName">Full Name</label>
    <input id="fullName" name="fullName"
           value="${signupForm.fullName}">

    <label for="email">Email</label>
    <input id="email" type="email" name="email"
           value="${signupForm.email}">

    <button type="submit" name="_eventId" value="cancel">
        Cancel
    </button>
    <button type="submit" name="_eventId" value="next">
        Next
    </button>
</form>
```

In a real project, when rendering previously entered data inside HTML attributes, always apply **context-aware escaping** to prevent XSS (for example using form tags or an appropriate output-encoding library), display binding/validation errors, and include the CSRF token per Spring Security. The JSP snippet above focuses on explaining event parameters.

### 5.2. JSP for the Review Step

The `signup/review` page can use the event-in-**button-name** convention:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_back" value="back">
        Back to Edit
    </button>
    <button type="submit" name="_eventId_confirm" value="confirm">
        Confirm
    </button>
</form>
```

Web Flow then receives `back` or `confirm` depending on which button was actually clicked. Changing the label to `Confirm` or `Finish` does not require changing the `confirm` event ID, as long as the parameter name stays correct.

## 6. Binding and Validation Depend on the Selected Transition

In a `view-state` with a `model`, Web Flow can bind request parameters to the form and perform validation before advancing. However, **not every event should bind/validate the form in the same way**.

For instance, a user fills out half a form and clicks `Cancel`. If the application insists that `email` and `fullName` be valid before cancelling, the user gets stuck. In that case, configuring:

```xml
<transition on="cancel"
            to="cancelled"
            bind="false"
            validate="false" />
```

allows cancelling without requiring the form's binding/validation step to run for that transition, as supported by Web Flow.

Similarly, a `back` button on the review page typically does not need to re-validate the current view's data:

```xml
<transition on="back"
            to="enterDetails"
            bind="false"
            validate="false" />
```

Conversely, the `next` event entering the review step should run binding/validation according to business rules.

| Event | Typically Needs Binding? | Typically Needs Validation? | Considerations |
| --- | --- | --- | --- |
| `next` | Yes, when collecting new data | Yes | Prevent advancing with invalid data |
| `confirm` | Depends on confirmation step form | Business checks in service | Never skip authorization and business constraint checks |
| `back` | Possibly not | Usually no | Allow returning to edit data |
| `cancel` | Usually no | Usually no | Do not block cancellation due to empty fields |
| `saveDraft` | Depends on draft policy | Can use separate rules | Do not require all fields to be complete when saving a draft |

**Distinguish three layers of checks:** HTML `required` is only a browser-side helper; Web Flow's binder/validator checks on the server; the service must verify business rules and authorization for write operations. Anyone can send raw HTTP requests without clicking a UI button.

### 6.1. Never Put Business Logic Only in the Event Name

`on="confirm"` means the transition listens for the `confirm` event; **it does not mean** it automatically guarantees the user has reviewed all prior steps or that data persistence runs only once. Flow states control navigation paths, while the service must enforce invariants such as valid account state, order status, ownership permissions, and idempotency against duplicate submits.

## 7. How Do Event Parameters Differ from the Action URL and HTTP Method?

A POST request in a multi-step form generally needs three pieces of information:

```text
POST <continuation URL of the current execution>

1. execution key -> identifies the running journey
2. event ID      -> selects a transition in the active state
3. form fields   -> data to bind/validate
```

In typical JSP/Spring MVC integrations, the view uses `flowExecutionUrl` to generate the continuation URL, e.g. `/registration?execution=e1s1`. Never hardcode the key or submit every form back to the start URL `/registration`: missing the key can cause the system to start a new flow or fail to resume the execution at its current step.

The `_eventId` value **does not depend on**:

- Whether the URL contains the string `next`.
- The name of the JSP/Thymeleaf page currently rendered.
- The text of the submit button.
- The target state name, such as `review`.

An `enterDetails` state can declare `<transition on="next" to="review" />`. The event ID remains `next`, while the destination ID is `review`.

### 7.1. GET or POST?

The examples in this lesson use `POST` because they submit form data and can trigger state-changing actions. Avoid GET links with `_eventId=confirm` to place orders, process payments, or delete data: GET requests can be preloaded, cached, reopened, or crawled automatically. A Web Flow event is a flow-control concept; it does not by itself dictate the HTTP method or safety of an operation.

For read-only step transitions, choosing GET vs. POST also depends on URL handler configuration and navigation goals, but data-mutating requests should use an appropriate HTTP method and protection mechanisms.

### 7.2. JSF Integration Differs from JSP Forms

In an application using **JSF/Jakarta Faces**, a component such as:

```xml
<h:commandButton value="Next" action="next" />
```

can fire the corresponding outcome/event through the configured JSF and Web Flow integration. This is **JSF's event-handling path**; do not assume JSF automatically generates an HTTP `_eventId=next` parameter like HTML/JSP forms do. When debugging, identify whether the application uses JSP/Spring MVC form submission, Thymeleaf, or the JSF component lifecycle, and inspect the corresponding adapter.

## 8. Naming Events Consistently Across a Project

Event naming is part of the **contract between the UI and the flow definition**. You can standardize on conventions like these:

| Action Group | Suggested Event Name | Notes |
| --- | --- | --- |
| Advance step | `next` | Allowed only in states with a matching transition |
| Return to edit | `back` | Usually configured to skip validation |
| Review | `review` | If a dedicated event is needed |
| Save draft | `saveDraft` | Service determines draft-saving conditions |
| Final confirmation | `confirm` | Paired with business checks and duplicate protection |
| Cancel journey | `cancel` | Usually permitted even with incomplete input |
| Retry on error | `retry` | Used when the flow has an explicit recovery state |

These are purely conventions **chosen by the development team**, not mandatory Spring Web Flow keywords. A project can use `continue` or `submit` as long as flow and views agree. Event names should remain stable because changing one side breaks transition matching.

Avoid spaces or special characters in HTML field names; stick to ASCII and preserve exact casing per your identifier contract. For example, `_eventId_next` and `on="Next"` are inconsistent strings.

### 8.1. When There Are Multiple Forms or Multiple Buttons

If a view has two forms—one to save a draft and one to confirm—ensure **each request sends only one unambiguous event**. Avoid sending both simultaneously:

```text
_eventId=next
_eventId_confirm=confirm
```

The framework/adapter may apply a specific precedence rule, but your design should never rely on ordering or how multiple concurrent event parameters are resolved.

When using JavaScript to submit, preserve standard HTML semantics: pass the appropriate event via a button or input, target the current continuation URL, and keep server-side enforcement intact. Never use JavaScript as a substitute for validation or authorization.

## 9. Common Errors and Root-Cause Analysis

| Symptom | Possible Cause | Troubleshooting Step |
| --- | --- | --- |
| Clicking Next does not change flow state | Button is missing `name="_eventId"` or `name="_eventId_next"` | Check Request Payload for an event field |
| Clicking Back makes server receive Next | Hidden `_eventId=next` input coexists with the back button | Send only one event per request |
| Event sent but state does not transition | Active state does not declare a matching `on` transition | Inspect active state and transition map |
| Button sends no request | Uses `type="button"` or `disabled` | Inspect DOM and network tab |
| Breaks only when switching UI language | Display text used as event ID, or `value` changed with translation | Keep IDs stable; translate labels separately |
| Submitting jumps back to step 1 | Form action points to start URL without execution key | Use the continuation URL supplied by Web Flow |
| Clicking Next stays on same form | Binding/conversion/validation failed | Display errors and check validator/binder |
| Cancel is blocked by required fields | Cancel transition still binds/validates | Review `bind="false"`, `validate="false"` per design |
| Double-clicking confirm creates two records | Side effect lacks duplicate-request protection | Add idempotency or constraints in the service |
| AJAX sends event but flow errors | Payload missing key/event, missing CSRF, or different AJAX integration | Inspect actual request and active adapter |

### 9.1. Workflow for Debugging a Request

When a user reports "the Next button doesn't work," check in order:

1. **Browser Network:** Was a request sent? What are its HTTP method and action URL?
2. **Continuation URL:** Does it contain an execution key matching the current view?
3. **Form Data:** Is `_eventId=next` or `_eventId_next` present? Are multiple events being sent?
4. **Flow state:** Which state is the execution currently in? Does that state have `<transition on="next" ... />`?
5. **Binding/validation:** Was the request held back due to a type conversion error, required field, or validator?
6. **Action:** If the transition ran, did the service throw an exception or return a business error?

Never log credentials, card numbers, or entire forms while diagnosing. Use trace IDs and scrubbed fields to correlate requests with flow executions.

## 10. Testing Events and Transitions

Test from **both sides**: which events the flow logic accepts in each state, and which parameters the HTTP form actually submits.

| Test Case | Input / Action | Expected Result |
| --- | --- | --- |
| Event via value | `_eventId=next` in `enterDetails`, valid data | Transitions to `review` |
| Event via button name | `_eventId_next` in `enterDetails`, valid data | Transitions to `review` |
| Back | `_eventId_back` in `review` | Returns to `enterDetails` |
| Cancel empty form | `_eventId=cancel` in `enterDetails` | Reaches `cancelled` per skip-binding/validation config |
| Invalid event | `_eventId=confirm` in `enterDetails` | Cannot bypass flow logic to reach end-state |
| Validation error | `_eventId=next`, missing `email` | Stays on view or reports error per flow; does not advance |
| Missing key | POST event to start URL | Must not assume resuming the prior execution |
| Two events in payload | Both `_eventId=next` and `_eventId_cancel` present | UI must be fixed to avoid ambiguous requests |
| Press Enter | Submit from input instead of mouse click | Received event must match form's intended default submit behavior |
| Retry confirm | Resend event due to double-click/network | Must not create unintended duplicate accounts/orders |

### 10.1. Example Check Using a Simulated HTTP Request

Assuming the flow has been launched and the current continuation URL obtained:

```http
POST /app/registration?execution=KEY_FROM_FLOW HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: JSESSIONID=SESSION_FROM_BROWSER

_eventId=next&fullName=An%20Nguyen&email=an%40example.com
```

This illustrates the request shape. Keys and cookies must come from a real test session; do not invent `KEY_FROM_FLOW` or `SESSION_FROM_BROWSER` and expect the framework to accept them. If the app enables Spring Security CSRF, HTTP tests must also supply a valid CSRF token.

Flow-level tests can use Spring Web Flow's flow execution test support, mock services, and assert states. Web-level tests should use tools suitable for Spring MVC/JSF integration to verify event parameters and URLs rendered by the view.

## 11. Hands-On Exercises

### Exercise 1 — Selecting Events from Two Buttons

Given the JSP:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId" value="back">Back</button>
    <button type="submit" name="_eventId" value="next">Next</button>
</form>
```

**Question:** What event ID is sent when each button is clicked? If the user switches languages, should `value` change?

**Answer:** `back` and `next`, respectively. `value` should not change when translating display text; the event ID is the contract matching `on="back"` and `on="next"` in the flow.

### Exercise 2 — Fixing a Parameter Bug

A team uses this button:

```html
<button type="submit" name="eventId_confirm">Confirm</button>
```

However, the flow declares:

```xml
<transition on="confirm" to="completed" />
```

**Question:** Fix the button using both conventions supported by Web Flow.

**Suggested Answer:**

```html
<!-- Approach 1: event ID in value -->
<button type="submit" name="_eventId" value="confirm">Confirm</button>

<!-- Approach 2: event ID in the suffix of name -->
<button type="submit" name="_eventId_confirm" value="confirm">Confirm</button>
```

### Exercise 3 — Cancelling an Incomplete Form

A signup form has two required fields. The user clicks Cancel, yet Web Flow demands a valid email first. Propose a transition for the Cancel button and explain why.

**Suggested Answer:**

```xml
<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

The button can use `_eventId=cancel` or the name `_eventId_cancel`. This configuration performs cancellation without being blocked by incomplete-form validation errors. Reverting any already-committed business changes remains the service's responsibility, if applicable.

### Exercise 4 — Spotting a Bug in a Request

A form sends:

```text
POST /registration?execution=e1s1
_eventId=next&_eventId_cancel=cancel
```

**Question:** What is wrong with this design?

**Answer:** The request carries two different event signals. Never rely on unclear ordering/precedence to pick a transition. Fix the form so a single user action produces **one** event, then verify the actual Request Payload.

## 12. Takeaways

- `_eventId=next` and a parameter named `_eventId_next` are **two conventions for passing an event ID** from an HTTP form into Web Flow in supported integrations.
- `on="next"` is the transition's event-matching condition, while `to="review"` is the **target state**; the two names can differ.
- For multiple buttons, use the same `name="_eventId"` with different `value`s, or give each button a `_eventId_<event>` name. Never send multiple events in one request.
- Forms in a view-state must submit to the **current execution's continuation URL**; the event ID does not replace the execution key.
- `next`, `back`, `cancel`, and `confirm` are **application-chosen names**. Binding, validation, security, and side effects still need to be handled according to each transition's semantics.
- When troubleshooting, verify in order: **request URL → event parameter → active state → transition → binding/validation → service action**.
