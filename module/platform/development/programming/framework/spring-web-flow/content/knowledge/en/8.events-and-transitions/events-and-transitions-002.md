# Firing Events from Buttons, Forms, and Links in Spring Web Flow

In a multi-step web journey, clicking **Next**, **Back**, **Cancel**, or **Confirm** does more than ask the server for a new page. Each action represents an **event** for Spring Web Flow to determine a valid transition in the current state. This allows a registration, booking, or checkout journey to be described in terms of states, events, transitions, and subflows instead of spreading navigation decisions across many Spring MVC controllers.

This lesson belongs to the **Events and Transitions** chapter of the `SPRING_WEB_FLOW` module. It focuses on the three most common UI event triggers: **buttons**, **forms**, and **links**. We also analyze how to preserve the flow execution key, when form data is bound/validated, the difference between GET and POST, and how to test so an action transitions only to the intended state.

After this lesson, you will be able to:

- Explain the responsibilities of an event ID, a transition, and a flow execution key.
- Use `_eventId` and `_eventId_<event-name>` parameters to fire events from a request.
- Build forms with multiple buttons leading to different transitions.
- Create event-firing links while preserving the URL to resume the current execution.
- Choose the right `bind`/`validate` configuration for **Next**, **Back**, and **Cancel**.
- Handle common scenarios: submitting with Enter, buttons not sending parameters, expired requests, double-clicks, CSRF, and multi-tab usage.

## 1. Events Turn UI Actions into Transitions

In Spring Web Flow, a **flow definition** describes states and transitions; a **flow execution** is a specific running instance of that definition. An event has an **ID**, such as `next`, `back`, `cancel`, or `save`. When Web Flow receives an event in a state, it searches for a matching transition to decide the next step.

```xml
<view-state id="edit" view="profile/edit">
    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled" />
</view-state>

<view-state id="review" view="profile/review">
    <transition on="back" to="edit" />
    <transition on="save" to="persist" />
</view-state>
```

| Component | Meaning | Example |
| --- | --- | --- |
| Current state | The step currently being processed by the execution | `edit` |
| Event ID | Name of the action fired by a user or an action | `next` |
| Transition | Rule for reacting to an event in a state | `on="next" to="review"` |
| Execution key | Identifies the execution instance to resume | The `execution` parameter in the default URL |
| Flow scope/model | Data stored in the context of the running execution | `flowScope.profileForm` |

An event **does not itself state what the target state is**. The ID `next` may lead from `edit` to `review`, or from a different state to its corresponding next step. The path is governed by the transitions of the **current state**, not by HTML buttons directly picking view names.

In this context, a *Web Flow event* is a signal to the state machine. It is not synonymous with Spring's `ApplicationEvent` or a JavaScript `click` event; the UI simply produces a request for Web Flow to convert into a handled event.

### Flow of a User Action

```mermaid
sequenceDiagram
    actor User as User
    participant Page as Browser
    participant MVC as Spring MVC / Web Flow adapter
    participant Flow as Flow execution
    User->>Page: Click Next button
    Page->>MVC: POST flowExecutionUrl + _eventId_next + form fields
    MVC->>Flow: Restore execution by key
    Flow->>Flow: Bind and validate model per config
    Flow->>Flow: Process event next, find transition
    Flow-->>MVC: State review and display data
    MVC-->>Page: HTML for review
    Page-->>User: Render review step
```

For a normal resume request, Web Flow needs **both the execution info and the event**. If the execution key is missing, the application may treat it as a new launch request or return an error, depending on the URL and configuration. If a key is present but expired, the request still cannot resume successfully merely by resending the event ID.

## 2. Two Common Ways to Send an Event ID

In Spring Web Flow 2.x's standard request parameter resolution mechanism, the client can send an event in two formats:

| Submission Style | HTTP Payload | When Convenient |
| --- | --- | --- |
| Fixed parameter | `_eventId=next` | Hidden input, button with `name="_eventId"`, or links |
| Parameter name carrying event | `_eventId_next=1` | Multiple submit buttons in the same form, each firing a distinct event |

For example, both requests below express the intent to fire the `next` event:

```http
POST /profile?execution=e1s1
Content-Type: application/x-www-form-urlencoded

_eventId=next&fullName=Minh
```

```http
POST /profile?execution=e1s1
Content-Type: application/x-www-form-urlencoded

_eventId_next=1&fullName=Minh
```

In the example, `e1s1` is an **illustrative value**; the format and parameter name holding the execution depend on how the URL handler/repository is configured. Do not construct keys manually or assume every application uses the exact string `e1s1`.

In the `_eventId_next` form, the suffix `next` is the event name; the button's `1` value is usually just so the browser submits that parameter. In the `_eventId=next` form, the value `next` itself is the event ID.

> Choose **one clear event representation per form submission**. Do not simultaneously send `_eventId=save` and `_eventId_cancel=1` in the same request and rely on an implicit precedence order to decide the action.

## 3. Complete Flow Example for a Multi-Step Form

Suppose an application has a wizard for updating contact information. The user enters data in `edit`, reviews it in `review`, then chooses `save` or `back`; they may also `cancel` along the way.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <var name="profileForm" class="com.example.profile.ProfileForm" />

    <view-state id="edit" view="profile/edit" model="profileForm">
        <binder>
            <binding property="fullName" />
            <binding property="email" />
        </binder>
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review" view="profile/review">
        <transition on="back" to="edit" />
        <transition on="save" to="persist" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="persist">
        <evaluate expression="profileService.save(profileForm)" />
        <transition on="success" to="saved" />
        <transition on="rejected" to="edit" />
    </action-state>

    <end-state id="saved" view="profile/saved" />
    <end-state id="cancelled" view="profile/cancelled" />
</flow>
```

`ProfileForm` is an application Java bean with getters/setters for `fullName` and `email`. `profileService.save(profileForm)` is an application-defined method; in this example it must return an appropriate result, such as the string `"success"` or `"rejected"`, for the `action-state`'s transitions to handle. This illustrative code omits authentication, authorization checks, validation, transactions, duplicate-save prevention, and actual JSP pages; those parts must be implemented as appropriate for the system.

Reading the flow from an event perspective:

| State | Accepted Event | Result |
| --- | --- | --- |
| `edit` | `next` | Binds/validates the form per configuration and proceeds to `review` when valid |
| `edit` | `cancel` | Skips binding due to `bind="false"`, ends at `cancelled` |
| `review` | `back` | Returns to `edit`, keeping the form model being edited |
| `review` | `save` | Enters `persist` to invoke the save service |
| `review` | `cancel` | Ends without invoking the save service |
| `persist` | `success` or `rejected` | Completes successfully or returns to edit |

Note that `persist` is an **action-state**, where the action's result produces an event for branching without waiting for the user to click a button in that state itself. Events produced by actions also participate in the transition mechanism, without requiring an `_eventId` parameter from the browser.

## 4. Firing Events from Form Submit Buttons

Submit buttons are the most common approach when the user enters data and chooses the next step at the same time.

### 4.1. One Button, One Fixed Event

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="fullName">Full Name</label>
    <input id="fullName" name="fullName" value="${profileForm.fullName}" />

    <label for="email">Email</label>
    <input id="email" name="email" value="${profileForm.email}" />

    <input type="hidden" name="_eventId" value="next" />
    <button type="submit">Next</button>
</form>
```

On submit, the browser sends the two form fields and `_eventId=next`. Spring Web Flow receives the `next` event, processes the `view-state`'s model according to the binding/validation lifecycle, and then selects the `on="next"` transition if eligible.

The hidden-input pattern works well when **every form submission** means the same thing. If you want multiple buttons firing different events, avoid keeping a fixed hidden `_eventId` alongside separate event buttons.

### 4.2. Two Buttons Firing Two Different Events

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="fullName">Full Name</label>
    <input id="fullName" name="fullName" value="${profileForm.fullName}" />

    <label for="email">Email</label>
    <input id="email" name="email" value="${profileForm.email}" />

    <button type="submit" name="_eventId_next" value="1">
        Review
    </button>
    <button type="submit" name="_eventId_cancel" value="1">
        Cancel
    </button>
</form>
```

Whichever button is activated sends its corresponding parameter. For example:

```text
Click "Review": fullName=Minh&email=...&_eventId_next=1
Click "Cancel": fullName=Minh&email=...&_eventId_cancel=1
```

The button names `_eventId_next` and `_eventId_cancel` must match the IDs in `<transition on="next" ...>` and `<transition on="cancel" ...>`. The `value="1"` attribute does not determine the event name in this syntax.

An alternative is using the same `_eventId` name with different values:

```jsp
<button type="submit" name="_eventId" value="next">Review</button>
<button type="submit" name="_eventId" value="cancel">Cancel</button>
```

This is also a valid way to fire events under standard request parameter resolution. For multi-button forms, picking one consistent convention makes tests and request inspection much clearer.

### 4.3. Sending an Event and Form Values Are Two Separate Things

Clicking `next` does not by itself guarantee that the user's data is valid. With `view-state model="profileForm"`, Web Flow can perform binding and validation before the transition completes. If that fails, the view is typically re-rendered so the user can fix errors; the state may remain `edit`.

Design-wise, separate three questions:

1. What does the user want to do? → **event ID**.
2. What data is sent with the event? → **form fields**.
3. Is the data valid and allowed to proceed? → **binding, validation, transition conditions, and domain services**.

Do not put all business decisions into the HTML `required` attribute. Browser-side validation improves UX, but clients can bypass it; the server must always re-verify.

## 5. Back and Cancel Buttons and Whether to Bind the Form

In many wizards, users may click **Cancel** even when the form is empty or malformed. If validation is still enforced before handling `cancel`, they can get trapped on the step they want to leave.

```xml
<view-state id="edit" view="profile/edit" model="profileForm">
    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

`bind="false"` on a transition instructs Web Flow to skip binding for that event; consequently, model validation is also skipped compared to a normal submit. This is ideal for `cancel` when any newly entered data can be discarded.

Another case is the **Back** button: sometimes users want to keep what they just typed on the current screen even if it is not yet valid enough to move forward. In that case, you can keep binding enabled while disabling validation on the transition:

```xml
<transition on="back" to="previous" validate="false" />
```

The intent here is: accept the currently entered data into the model if it can be bound, without forcing the user to satisfy all validation rules of the current step before going back. In real applications, type-mismatched input can still trigger binding errors; `validate="false"` does not mean every malformed request automatically converts cleanly.

| Event | Recommended Configuration | Reason |
| --- | --- | --- |
| `next` | Binding and validation per default/state configuration | Data must be verified before advancing to the next step |
| `back` | Depending on requirements: `validate="false"` if keeping a draft | Go back without forcing completion of the step being left |
| `cancel` | `bind="false"` | Discard just-entered data and allow exiting |
| `save` | Re-check in the service before commit | Form validation does not replace authorization and business preconditions |

**Note:** `bind="false"` means unsubmitted changes in that request are **not placed into the model**. Do not use it on a `back` button if the product requirement is to preserve everything the user just typed before going back.

## 6. Firing Events from Links

Links can fire events when the user only needs non-mutating navigation, such as **Back to list**, **View previous step**, or **Exit preview**. Web Flow configurations typically read `_eventId` from a GET request's query string.

An example URL to resume a flow looks like:

```http
GET /profile?execution=e1s1&_eventId=back
```

Here:

- `execution=e1s1` (illustrative value) identifies the execution to resume.
- `_eventId=back` specifies the event to fire.
- A transition `on="back"` must be declared on the current state or handled according to the flow configuration.

### 6.1. Do Not Hardcode the Execution Key

In a JSP integrated with Web Flow, `${flowExecutionUrl}` is typically the current resume URL already containing execution details. For instance, in a **typical URL setup** where this variable looks like `/profile?execution=e1s1`, you can append the event parameter with an HTML-escaped `&`:

```jsp
<a href="${flowExecutionUrl}&amp;_eventId=back">
    Back
</a>
```

The example above assumes the URL already has a query string. If the URL does not yet contain `?`, or if the application uses a custom URL handler, manually appending `&` may break. Use a proper URL/URI builder in your view technology to append `_eventId` safely.

For example, in a JSP with JSTL core and functions taglibs declared:

```jsp
<c:url var="backUrl" value="${flowExecutionUrl}">
    <c:param name="_eventId" value="back" />
</c:url>
<a href="${fn:escapeXml(backUrl)}">Back</a>
```

This requires the `c` and `fn` taglibs to be configured in the view, and `flowExecutionUrl` to be in a form supported by the URL builder in use. Never hardcode a fixed execution key into a link: each execution and each resume may have a different key or corresponding URL.

### 6.2. Distinguish GET Links from Actions with Side Effects

GET requests can be triggered by browsers, crawlers, link-previewers, prefetching, or caches outside an intentional click. Therefore:

- **Do** use GET links for read-only navigation or operations with no business state changes.
- **Do** use POST forms for saving data, requests with side effects, payments, deletions, or confirming critical actions.
- **Do not** rely on sending a `save` event via a GET query string to write data to a database.

Even a `cancel` event over GET warrants impact analysis: if cancelling deletes a saved draft or releases meaningful business resources, use POST and apply security controls just like any state-changing operation. Decide based on the **actual effect of the event**, not just the button label.

## 7. Forms, Links, and Flows with JavaScript

JavaScript can display confirmations or improve UX, but the request sent to the server still needs the right **execution URL + event ID + required data**.

For example, a button that does not auto-submit can be controlled on the client:

```html
<form id="profileForm" method="post" action="${flowExecutionUrl}">
    <input name="fullName" />
    <input type="hidden" name="_eventId" value="next" />
    <button type="submit">Next</button>
</form>
```

If using `fetch()` or AJAX instead of a standard form submission, ensure:

1. The request targets the exact current execution URL.
2. The server receives the event ID according to the configured Web Flow convention.
3. Form fields requiring binding are sent with matching names and content types.
4. The CSRF token is transmitted properly when security requires it.
5. The client handles responses as well as expired executions, validation errors, or server redirects.

Web Flow supports partial rendering/AJAX integration depending on stack and configuration, but never assume that merely firing a JavaScript `click` event will transition the flow. Browser events must be mapped into an **HTTP request/Web Flow event** or routed through a configured integration API.

### When Pressing Enter

In HTML, pressing Enter inside an input can trigger a default submit; exact behavior can depend on form structure and submit buttons. If a form has multiple buttons, verify in practice which event is submitted when Enter is pressed.

An easy-to-control convention is placing the primary button first and testing across supported browsers. For forms with only one submit action, using a hidden `_eventId=next` input also ensures consistent event delivery. Do not rely on assuming that the **Cancel** or **Save** button can never be triggered via keyboard.

## 8. Invalid Events, Stale Execution Keys, and Multiple Tabs

Firing an event succeeds only if it **is valid in the current state** and the execution can resume.

| Scenario | Symptom | How to Handle |
| --- | --- | --- |
| Wrong event name | Client sends `_eventId=continue` but state only has `next` | Keep HTML aligned with transitions; test actual requests |
| Event valid in another state | User sends `save` while still in `edit` | Never assume the flow will skip business order; enforce state and permissions |
| Missing execution key | POST goes to the launch URL instead of the resume URL | Use `flowExecutionUrl`; check how the Web Flow adapter maps URLs |
| Expired key | Stale page submitted after a long idle period | Show guidance to restart or recover a draft if supported |
| Two parallel executions | Two tabs open the wizard via two separate launches | Each form uses its own tab's execution URL |
| Two tabs share the same key | Copying a running URL into another tab | Can cause state/snapshot contention; review repository policy |
| User double-clicks | Two near-simultaneous `save` requests | Prevent duplicate actions in the service; use idempotency for side effects |
| Disabled button | Browser omits disabled button's name/value | Check UI state and alternative event-sending mechanisms |

In practice, Web Flow can store execution snapshots to support browser history. However, back/refresh restoration behavior, snapshot limits, and concurrency handling depend on the execution repository. Never treat the mere presence of `?execution=...` in a URL as a guarantee that the execution is still valid or infinitely replayable.

### Why Must the Server Validate Events?

Any user can craft an `_eventId=save` request using an HTTP tool. Hiding a **Save** button until the final step **is not an authorization mechanism**. Transitions, validation, and services must protect both state ordering and data access rights; the save action must re-verify business preconditions at execution time.

Additionally, POST handlers with side effects must enforce CSRF protection via the application's security mechanism (e.g., Spring Security), guard against duplicate submissions, and never trust client-submitted fields such as `id`, `ownerId`, or `amount` if they are not meant to be editable.

## 9. Testing Event Firing

Test **the request sent by the browser**, **the Web Flow state after the request**, and **the service side effects**.

| Test Case | Data / Action | Expectation |
| --- | --- | --- |
| Next button | POST `_eventId_next=1` with valid form | Transitions from `edit` to `review`; model holds updated values |
| Cancel button | POST `_eventId_cancel=1` with empty form | Moves to `cancelled`, not blocked by form validation |
| Button using `_eventId` | POST `_eventId=next` | Selects the same `next` transition if configured |
| Invalid form | POST `next` with malformed email | Stays/shows validation errors, does not save data |
| Back link | GET execution URL + `_eventId=back` from `review` | Returns to `edit` within the same execution |
| Save button | POST `_eventId_save=1` from `review` | Calls save action/service per definition and handles outcome |
| Event in wrong state | Send `save` while in `edit` | Cannot arbitrarily bypass valid save sequence |
| Two buttons in one form | Click `next` and `cancel` in turn | Request carries only the event matching the chosen button |
| Press Enter | Press Enter inside an input | Fires the designed default event; does not save accidentally |
| Expired execution | Submit an old URL | Handles recovery error; does not trigger a save action |
| Double-click | Send `save` event twice | Does not create two records/payments if uniqueness is required |
| Missing CSRF | POST without token when CSRF is enabled | Request is rejected per security configuration |

A useful debugging workflow:

1. Open browser Developer Tools and inspect **Network → Request URL, Method, Query String, Form Data**.
2. Confirm the URL contains the proper execution key, the event appears exactly once, and form fields are sent completely.
3. Place controlled breakpoints/logs in transition actions or services to see which state handles the event.
4. Observe the outcome: current state, model binding, validation messages, and before/after database state.
5. Test with buttons, Enter key, GET links, stale pages, two tabs, and repeated submits to catch off-happy-path bugs.

Do not log CSRF tokens, active execution keys, personal data, or sensitive form input to public logs. If debug logging is enabled, limit its scope and duration.

## 10. Hands-On Exercise: Three-Step Appointment Booking

Build an `appointment` flow with `chooseSlot`, `contact`, `review`, `persist`, `done`, and `cancelled`.

1. In `chooseSlot`, render **Next** and **Cancel** buttons, firing `next`/`cancel` via `_eventId_...` parameter names.
2. In `contact`, create a form for full name and phone number; validate the data before the `next` event.
3. Add a **Back** button in `contact`. Design it so users can return to slot selection without losing entered data if product requirements demand it.
4. In `review`, use a POST form firing `save` to transition into the `persist` action-state; provide a GET `back` link strictly for navigation.
5. In the save service, re-check slot availability, access permissions, and duplicate-booking prevention if the user submits `save` twice.
6. Open two independent executions in two tabs. Verify each tab receives events through its own execution URL.
7. Test submitting with Enter, a non-existent event, a link with a stale key, a form missing a CSRF token, and a `cancel` event from an invalid form.

**Self-Check Questions:**

- How do the two requests `_eventId=next` and `_eventId_next=1` pass the event ID differently?
- Why does `on="next"` not mean an HTML button can choose any arbitrary target state?
- When a user cancels an invalid form, how does `bind="false"` help? Why shouldn't it be used if a draft needs to be preserved?
- Why should events be sent to the **execution URL** rather than always POSTing to the launch URL?
- What is the difference in risk between a GET `back` link and a GET `save` link?
- Does hiding the `save` button from the UI replace authorization checks in the service?

## Takeaways

In Spring Web Flow, **buttons, forms, and links fire events via requests**, while **the current state's transitions decide where to go**. The two common conventions are `_eventId=next` and `_eventId_next=1`. Forms should POST to `flowExecutionUrl` to both submit data and resume the right execution; GET links should only be used when the event's semantics are GET-safe. Configuring `bind`/`validate` tunes Back/Cancel behavior; services must still enforce authorization, data checks, and duplicate-action protection on critical operations. When testing, observe the event ID, execution key, state, and business side effects of the request together.
