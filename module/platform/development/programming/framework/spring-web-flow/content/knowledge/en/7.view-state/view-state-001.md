# The Role of `view-state` in Waiting for Interaction

## Learning Objectives

After this lesson, you will be able to:

- Explain why `view-state` is an **intentional pause point** in a Spring Web Flow.
- Distinguish between a flow waiting for the user and a blocked Java thread or a long-running HTTP request.
- Describe the path from rendering a view, receiving an event, and binding/validation to the next transition.
- Choose the appropriate scope for storing data as users move across multiple screens and handle invalid input, going back, or cancellation.

## 1. Why Does a Multi-Step Application Need a Waiting State?

Suppose a website lets users register for a service in three steps:

1. Enter full name and email.
2. Review the information.
3. Confirm and submit the registration.

At the input step, the application already has enough information to **display the form**, but not enough information to decide what the user will do next. They might click **Next**, **Cancel**, or leave the page open for a while before acting. If each controller decides the next page using `if/else` branches, navigation logic becomes scattered across multiple request handlers; controlling back navigation, in-progress input data, and validation becomes difficult to follow.

**Spring Web Flow** models this journey as *states* and *transitions*. In it, `view-state` represents a step that requires user interaction:

> When a flow enters a `view-state`, the framework prepares and renders a view, completes the current request, saves the necessary execution context, and waits for an **event** in a subsequent request to continue.

"Waiting" here means **waiting in terms of business logic**. No Java thread is held open waiting for the user to click a button. The server can handle other requests while the flow is paused in this state.

Minimal example:

```xml
<view-state id="enterDetails">
    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

`enterDetails` is the state name; by convention, the framework can use this name to resolve the corresponding view. The two `transition` elements describe what happens **after** the user emits the `next` or `cancel` event. `view-state` itself does not automatically proceed to `review` simply because the page has finished rendering.

## 2. What Actually Happens While `view-state` Waits?

A typical lifecycle consists of the following phases:

| Phase | What does Spring Web Flow do? | What does the user see? |
| --- | --- | --- |
| **Enter state** | Determines the state, creates a new `viewScope`, runs entry actions if any | Does not necessarily see the page yet |
| **Render** | Prepares display data, resolves the view, and returns the HTTP response | The form or screen appears |
| **Wait for interaction** | Stores the flow state according to the flow execution management mechanism | Can read, type, think, or close the tab |
| **Receive event** | A new request carries flow execution information and an event such as `next` | The user clicks a button or link |
| **Process event** | Binding, validation, and executing the matching transition | Moves to another step or sees errors to fix |

```mermaid
stateDiagram-v2
    [*] --> enterDetails: Start flow
    enterDetails --> enterDetails: next + invalid data
    enterDetails --> review: next + valid data
    enterDetails --> cancelled: cancel
    review --> enterDetails: back
    review --> persist: confirm
    persist --> completed: success
    completed --> [*]
    cancelled --> [*]
```

Key point to remember: **the HTTP request ends when the view is returned**, but **the flow execution has not ended**. When the user interacts, the framework restores the flow's context and continues processing from the current state. Retaining that context depends on the *flow execution repository* configuration, the session, and snapshot storage policies; therefore, you should not assume a flow lives forever.

### How Does `view-state` Differ from Other States?

| Component | Primary role | Waits for user action? |
| --- | --- | --- |
| `view-state` | Displays UI, receives events, routes after interaction | **Yes** |
| `action-state` | Calls business logic automatically, transitions based on action outcome | Usually **no** |
| `decision-state` | Branches based on conditions | **No** |
| `subflow-state` | Calls a subflow and waits for the subflow's outcome | The state itself is not a screen; the subflow may contain a `view-state` |
| `end-state` | Ends the flow and returns an outcome | **No** |

Therefore, screens like "Enter details" or "Review order" usually fit `view-state`; an operation like "Save order" may belong to `action-state`; and "Success" may be an `end-state` depending on the design.

## 3. Complete Example: Three-Step Registration Flow

Suppose the application has integrated Spring Web Flow with Spring MVC, has a `registrationService` bean, a `RegistrationDraft` model, and views configured in a `ViewResolver`. We define the flow as follows:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="registrationService.newDraft()"
                  result="flowScope.registration" />
    </on-start>

    <view-state id="enterDetails"
                view="registration/form"
                model="registration">
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="persist" />
    </view-state>

    <action-state id="persist">
        <evaluate expression="registrationService.save(registration)" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

Reading the flow in order:

1. When the flow starts, `registrationService.newDraft()` creates a draft object and places it in `flowScope.registration`.
2. The framework enters `enterDetails`, renders the logical view `registration/form`, and **pauses here to wait for an event**.
3. Upon receiving the `next` event, the framework binds/validates `registration` (if validation is configured). If valid, it transitions to `review`; if invalid, it renders the form again.
4. In `review`, the user can send `back` to return to the form or `confirm` to invoke `persist`.
5. `persist` performs the save operation via the service. In this example, where the service returns `void`, normal completion produces the `success` outcome and the flow moves to `completed`. Actual exception or save failure handling should be designed separately.
6. `cancel` transitions to `cancelled` and ends the flow without requiring form data binding.

A few details to understand accurately:

- `view="registration/form"` is a **logical view name**; the exact `.jsp`, `.xhtml`, or template file path depends on the `ViewResolver` and UI technology. If `view` is omitted, Web Flow uses `id` by convention to resolve the view.
- `model="registration"` points to a model accessible in the current scope; in the example, it is the object created when the flow starts.
- `registrationService`, `RegistrationDraft`, and the templates are illustrative components that the application must provide. XML does not generate services or Spring MVC configuration on its own.
- Not every `view-state` must have a `model`. A read-only screen like `review` can still use a view-state to wait for confirmation.

### Form Submitting Events Back to the Flow

With a Spring MVC/JSP-style view, the idea of emitting an event can be represented with the following HTML (a condensed snippet, omitting pre-populated values, validation errors, and the CSRF token):

```html
<form action="${flowExecutionUrl}" method="post">
    <label>
        Full name:
        <input type="text" name="fullName" />
    </label>

    <label>
        Email:
        <input type="email" name="email" />
    </label>

    <button type="submit" name="_eventId_next">Next</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

Here:

- `${flowExecutionUrl}` is the URL for the **current flow execution**, provided to the view by Spring Web Flow in a properly integrated context. Use the framework-generated URL instead of crafting an execution key manually.
- The button name `_eventId_next` is resolved into the event `next`; `_eventId_cancel` into `cancel`. If a form has only one choice, a hidden `_eventId` parameter with the corresponding event value can be used.
- The fields `name="fullName"` and `name="email"` are inputs for the binder to map onto properties of `RegistrationDraft` during postback handling.

**Important:** the user sends a **new HTTP request** to the flow URL. The server does not "wake up" a sleeping thread; Spring Web Flow identifies the flow execution, reads the event, and resumes the state machine. If a valid execution key is missing, the request has expired, or the state is no longer valid, the framework may not be able to resume the old flow, and the application needs appropriate recovery or restart handling.

## 4. Events and Transitions: Who Decides the Next Step?

`view-state` keeps routing authority in one centralized place. Each `<transition on="..." to="..." />` declares which event leads to which state. This is a key difference from scattering `redirect:` strings across multiple controllers.

```xml
<view-state id="review" view="registration/review">
    <transition on="back" to="enterDetails" />
    <transition on="confirm" to="persist" />
</view-state>
```

The `back` and `confirm` buttons represent two **business intents**. `back` means "go back to edit", while `confirm` means "confirm and continue". On the same view, different events can have different transitions. An event without a matching transition will not arbitrarily jump to another state; appropriate handling must be designed.

A transition can also run actions and re-render the same view when needed, such as paginating a search results list. Not every event has to make the flow leave the `view-state`.

### What Happens When Submission Has Errors?

When a `view-state` declares a `model`, Spring Web Flow supports **binding** request data to the model and **validation** according to the configured mechanism. For the `next` event:

1. The framework receives the form data.
2. The binder converts types and assigns values to the model; for example, a numeric field must be converted from a string to a numeric type.
3. The validator checks constraints applicable to the current step.
4. If binding/validation fails, Web Flow **re-renders the current view** so the user can fix the input, instead of executing the transition to `review`.
5. If valid, the `next` event proceeds to the corresponding transition.

In `RegistrationDraft`, you can use constraints such as `@NotBlank` for the full name or `@Email` for the email when Bean Validation is properly integrated. Error messages must be rendered in the template; client-side HTML `required` checks alone are not enough.

Some actions should not force the user to fix invalid data first, such as clicking **Cancel**. The XML in the example uses `bind="false"` to skip both binding and validation on the `cancel` transition:

```xml
<transition on="cancel" to="cancelled" bind="false" />
```

If you want to **still bind data** but **skip validation** for a back event, you can use `validate="false"`:

```xml
<transition on="back" to="previousStep" validate="false" />
```

This option should only be applied to events where it makes business sense—never disable validation unconditionally on a save or confirm action. In addition, restrict which properties are allowed to be bound when the model contains sensitive fields or fields not managed by the user.

## 5. Where Is Data Kept While Waiting?

For users to move back and forth between steps, data cannot live only in local variables of a single HTTP request handler method. Spring Web Flow provides scopes for different purposes:

| Scope | Typical lifetime | Used for |
| --- | --- | --- |
| `requestScope` | One request | Temporary data serving the current request |
| `flashScope` | Short-lived messages/data around flow rendering or redirects | Notifications or data needed only briefly |
| `viewScope` | From **entering** a `view-state` until **leaving** the state | Filters, pagination results, screen-specific data |
| `flowScope` | Throughout one flow execution | A registration draft used across multiple steps |
| `conversationScope` | Throughout the top-level flow and subflows | Data shared between parent flow and subflows |

`viewScope` is very easy to misunderstand. Upon entering a `view-state`, Web Flow allocates a new `viewScope`. Data in it can still be used across **multiple requests while remaining in the same state**, such as Ajax filtering or pagination. However, when transitioning to another state, the old `viewScope` is destroyed. When returning to that screen, you are entering anew and should not expect the previous `viewScope` to still exist.

For example, a search page can load data right before rendering:

```xml
<view-state id="searchResults" view="search/results">
    <on-render>
        <evaluate expression="searchService.search(searchCriteria)"
                  result="viewScope.results" />
    </on-render>
    <transition on="refresh" />
</view-state>
```

`on-render` runs on the first render **and on every re-render**, making it suitable for querying display data; it is not suitable for charging payments, creating orders, or performing operations with non-repeatable side effects. Meanwhile, the `registration` draft in the earlier example belongs in `flowScope` because both `enterDetails` and `review` depend on it.

Do not equate `flowScope` with the general HTTP session: a flow execution has its own lifecycle and can end or expire. When data must persist after the user leaves the flow, explicitly save it in the business/database layer.

## 6. Real-World Scenarios and How to Handle Them

### User Clicks **Back**

Define a `back` event in the flow when returning is an explicit, testable business behavior. Browser Back may interact with the flow execution's snapshot history; you should not assume the browser's Back button is always equivalent to a `back` event. For sensitive workflows like payments, design snapshot history policies and transaction state checks to prevent re-submitting old actions.

### User Refreshes or Submits Multiple Times

Entering a `view-state` is typically paired with a redirect before rendering to support the **Post/Redirect/Get** pattern. However, refreshes or duplicate submissions can still happen. For actions that create orders or process payments, ensure duplicate-prevention mechanisms (such as a business lock or idempotency key) at the service layer rather than assuming the UI only fires an event once.

### User Leaves the Page Open Too Long Before Clicking Next

The flow execution may expire, the session may be lost, or an old execution version may no longer be valid. The application should define timeouts, handle expired pages, and guide the user to restart or recover a saved draft. `view-state` does not guarantee storing unsubmitted data indefinitely.

### Event Manually Crafted by the Client

Event names travel in the request, so a client can craft a request with `_eventId_confirm` or another value. Authorization checks, transition conditions, and business validity must still be enforced on the server. Protect against CSRF and guard sensitive data according to the application's security configuration.

## 7. How to Verify a `view-state` Works Correctly

For the registration flow above, you can design test cases at both the flow level and MVC integration level:

| Scenario | Expected result |
| --- | --- |
| Start flow | Current state is `enterDetails`, form is displayed |
| Emit `next` with valid data | Transitions to `review`, data remains in `flowScope.registration` |
| Emit `next` with invalid data | Does not transition to `review`; form re-renders with error messages (when validation is configured) |
| Emit `cancel` while form has invalid data | Transitions to `cancelled` because the transition has `bind="false"` |
| Emit `back` from `review` | Returns to `enterDetails`, data in `flowScope` remains available for editing |
| Emit `confirm` | Goes through `persist`; save service is invoked as designed; ends at `completed` |
| Send event with an expired execution key | Application handles expiration error and routes to appropriate recovery |

When debugging, trace **the current state, resolved event, binding/validation result, selected transition, and scope lifecycle**. These points explain most "clicked the button but stayed on the same page" or "lost data when going back" issues.

## 8. Common Misconceptions

- **"`view-state` automatically continues after rendering the view."** False: it waits for an event; if you want to automatically run business logic and transition, consider `action-state`.
- **"Waiting means the server is holding the request/thread open."** False: the render request can complete and the flow resumes on a later request.
- **"Data in `viewScope` follows the user across all screens."** False: this scope ends when leaving the state. Choose `flowScope` for a draft shared across steps.
- **"Every event must move to a new page."** False: it can update state and re-render the same view.
- **"Just having a submit button tells the flow where to go."** Not enough: the event must be transmitted and have a matching transition.
- **"Having a `model` means every submit succeeds."** False: binding or validation can fail, causing the view to re-render.

## 9. Key Takeaways

`view-state` is the **boundary between automated application processing and interactive user decisions** in Spring Web Flow. It specifies which screen to display, provides a point to receive events, and defines the valid next paths. Combined with `flowScope`, binding, validation, and transitions, it lets you manage multi-step journeys with a clear state model instead of scattering navigation logic across controllers.

**Self-check:** In a registration flow, you want to allow the **Cancel** button to work even when the email currently has an invalid format. In which state would you place the event and transition, would you use `bind="false"` or `validate="false"`, and why should the registration draft live in `flowScope` instead of `viewScope`?

### References

- [Spring Web Flow Reference Guide 3.0.2 — Rendering Views](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#rendering-views)
- [Spring Web Flow Reference Guide 3.0.2 — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#spring-mvc-integration)
