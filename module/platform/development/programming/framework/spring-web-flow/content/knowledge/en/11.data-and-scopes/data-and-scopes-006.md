# `flashScope` and When Data Is Cleared After Rendering

In **Spring Web Flow**, a web journey typically passes through multiple `view-state`s, `action-state`s, events, and transitions. After the user submits a form, the flow may run business logic and navigate to a new screen. Some data only needs to exist to be displayed once on the next screen, such as a "Booking confirmed" message, a confirmation code, or a reminder to check email. Storing such short-lived data in `flowScope` keeps it alive longer than necessary; storing it in `requestScope` can make it vanish before the next view renders.

`flashScope` is designed for that middle ground. **Flash scope lives until after the next view render**, then is cleared. That is the central point of this lesson: when data gets cleared is tied to **view rendering**, not simply "the next request" or "the end of a redirect".

This lesson belongs to the **Data and Scopes** chapter, focusing on the lifecycle of `flashScope`, passing messages across action chains and redirects, distinguishing it from `requestScope`, `viewScope`, `flowScope`, `conversationScope`, and Spring MVC Flash Attributes, along with tests proving data appears only on the intended render.

## 1. What Scenario Does `flashScope` Solve?

Suppose a room booking flow has these steps:

1. The user enters details in `enterBooking`.
2. Submits the `confirm` event.
3. An action calls the booking service to create the reservation.
4. The flow transitions to `bookingConfirmed`.
5. The confirmation screen displays a message and the booking code.

The success message is **temporary data meant for the upcoming screen**. It does not need to live until the entire flow ends, nor is it core business data for subsequent states to process.

`flashScope` fits:

- Success messages after an action.
- One-time reminders after a redirect.
- Status codes or labels displayed immediately on the next view.
- Temporary information generated during a transition/action that must be available on the next render.

Do not use flash scope to store:

- Order models, bookings, or data needed across multiple states.
- Form data that must persist when the user navigates back to edit.
- Result lists displayed across multiple pagination requests.
- Credentials, secret tokens, or sensitive data.
- Large caches or objects meant to live throughout the flow.

**Flash scope is render-scoped temporary storage.** Whenever data must live longer, choose another scope based on its business lifecycle.

## 2. Lifecycle Rule: Cleared After Every View Render

According to the Spring Web Flow documentation, flash scope is allocated when the flow starts, **cleared after every view render**, and destroyed when the flow ends. With default flow execution storage, objects placed in scopes must satisfy the serialization requirements of the state repository; therefore, prefer small, simple values such as message strings or small serializable DTOs.

| Lifecycle milestone | State of flash scope |
| --- | --- |
| Flow starts | Flash scope is allocated |
| An action/transition writes `flashScope.notice` | Value is stored so the next render can read it |
| Flow passes through action-states without rendering a view | Value remains |
| Next view renders | View can read the value during rendering |
| Render completes | Flash scope is cleared |
| Flow ends | Flash scope is destroyed along with the flow |

Key point: **a value is not cleared when a request finishes if view rendering has not completed yet**. Its lifetime spans the current request as well as any redirect needed to complete rendering the view.

```mermaid
flowchart TD
    A["Flow running"] --> B["Action/transition<br/>writes flashScope.notice"]
    B --> C{"Render a view right away?"}
    C -->|"Not yet"| D["Value is retained"]
    D --> C
    C -->|"Yes"| E["View reads flashScope.notice"]
    E --> F["Render completes"]
    F --> G["flashScope is cleared"]
    G --> H["Next render<br/>no longer sees old notice"]
```

If a flow executes multiple consecutive `action-state`s before reaching a `view-state`, flash values can remain intact. Once a view renders, the data is consumed according to this lifecycle.

## 3. Do Not Equate `flashScope` with "The Next Request"

A common phrasing is "a flash message lives for the next request." That wording is only approximate in simple flows. In Spring Web Flow, the accurate rule is **it lives until after the view has been rendered**.

Example:

```text
Request A:
  POST event confirm
  → action creates booking
  → writes flashScope.notice
  → flow moves to view-state bookingConfirmed
  → Web Flow performs default redirect per render mechanism

Request B:
  GET flow continuation URL
  → view bookingConfirmed renders
  → template reads flashScope.notice
  → render completes
  → flashScope is cleared

Request C:
  refresh or next request
  → old notice is no longer in flashScope
```

Here, the redirect does not erase the message. The data survives long enough for Web Flow to finish rendering the view. Once rendering finishes, the data is cleared; a subsequent refresh should not display the same flash message again.

**If the flow has not rendered a view yet, do not assume flash scope was cleared merely because a request ended.** Conversely, once a view has finished rendering, do not expect the flash message to survive into the next request.

## 4. Basic Example: Setting a Message in a Transition

A flow can set a message on the success transition before moving to the confirmation screen:

```xml
<action-state id="saveBooking">
    <evaluate expression="bookingAction.save(flowScope.booking)" />

    <transition on="success" to="bookingConfirmed">
        <set name="flashScope.notice"
             value="'Your booking has been saved successfully.'" />
    </transition>

    <transition on="unavailable" to="bookingUnavailable" />
</action-state>

<view-state id="bookingConfirmed"
            view="booking/confirmed" />

<view-state id="bookingUnavailable"
            view="booking/unavailable" />
```

Execution order:

1. `bookingAction.save(...)` returns the `success` event.
2. The `on="success"` transition is selected.
3. The `<set>` action sets `flashScope.notice`.
4. The flow transitions to `bookingConfirmed`.
5. View `booking/confirmed` reads the message.
6. After view rendering completes, flash scope is cleared.

If the action returns `unavailable`, the success transition does not execute; no success notice is created. That is why flash messages belong on the specific outcome branch rather than being written before knowing whether the action succeeded.

### Displaying in JSP

```jsp
<c:if test="${not empty flashScope.notice}">
    <div class="alert alert-success" role="status">
        <c:out value="${flashScope.notice}" />
    </div>
</c:if>
```

Templates must declare the JSTL core taglib when using `<c:if>` and `<c:out>`. With Thymeleaf or other view technologies, model access syntax may vary; what matters is that the view reads the value while flash scope is live and does not copy it into long-lived storage.

## 5. Writing a Flash Message from a Java Action

When message content needs to be determined in Java, an action can access `RequestContext` and write to flash scope:

```java
package com.example.booking;

import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;
import org.springframework.webflow.action.MultiAction;

@Component("bookingAction")
public class BookingAction extends MultiAction {

    private final BookingService bookingService;

    public BookingAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public Event save(RequestContext context) {
        Booking booking =
            (Booking) context.getFlowScope().get("booking");

        BookingConfirmation confirmation =
            bookingService.save(booking);

        context.getFlowScope().put("confirmation", confirmation);
        context.getFlashScope().put(
            "notice", "Your booking has been saved successfully.");

        return success();
    }
}
```

This example uses `MultiAction` so the method returns an `Event`. In flow configuration, you can invoke the action method through Web Flow's supported expression mechanism:

```xml
<action-state id="saveBooking">
    <evaluate expression="bookingAction.save" />
    <transition on="success" to="bookingConfirmed" />
</action-state>
```

`success()` here is a `MultiAction` helper. With a plain POJO action, a method can accept `RequestContext` and return an event ID string; choose the action contract matching your implementation style.

Note in this example: `confirmation` is placed in `flowScope` because the confirmation code may be needed across states or returned as output. `notice` is placed in `flashScope` because it only needs to display on the next render. Avoid putting the entire booking object in flash scope just so a view can display a single banner sentence.

## 6. Timing of Setting Data vs. `on-render`

`on-render` runs actions before the view is rendered. This is useful for loading display data for the view:

```xml
<view-state id="bookingConfirmed"
            view="booking/confirmed">
    <on-render>
        <evaluate
            expression="bookingService.loadSummary(flowScope.confirmation.id)"
            result="viewScope.summary" />
    </on-render>
</view-state>
```

You can set a flash message in `on-render`, but understand that **every time the view re-renders, `on-render` can run again**:

```xml
<view-state id="bookingConfirmed"
            view="booking/confirmed">
    <on-render>
        <set name="flashScope.notice"
             value="'Your booking has been saved successfully.'" />
    </on-render>
</view-state>
```

This example recreates the message before every render of the view. Therefore it no longer behaves as a "one-time message after an action"; refreshing or re-rendering can make the notice reappear. For one-time messages tied to an action outcome, write them in the transition/action prior to entering the view. Use `on-render` for display data needed before every render, or write to flash scope only under an explicit guard preventing unwanted recreation.

## 7. Comparing Scopes in Spring Web Flow

Choose a scope based on **how long the data must exist**, not whether the variable is created in Java or XML.

| Scope | Starts | Ends | Used for |
| --- | --- | --- | --- |
| `requestScope` | When the flow is called to process a request | When that flow/request invocation returns | Temporary values within one processing turn |
| `flashScope` | When the flow starts | After each view render; destroyed when flow ends | One-time messages or data for the next view |
| `viewScope` | When entering a `view-state` | When leaving the `view-state` | Screen-specific model, surviving multiple requests in the same state |
| `flowScope` | When the flow starts | When the flow ends | Business data needed across multiple states in a flow |
| `conversationScope` | When the top-level flow starts | When the top-level flow ends | Data shared between top-level flow and subflows |

Selection examples:

- `requestScope.searchTerm`: needed only during the current request processing turn.
- `flashScope.notice`: shown once after an action.
- `viewScope.page`: current page of a list on a screen with Ajax pagination.
- `flowScope.booking`: booking kept from entry through confirmation.
- `conversationScope.currentCustomer`: data shared between parent flow and subflows within the same conversation, if genuinely needed.

### Flash Scope Does Not Replace View Scope

A results table may be sorted or paginated across multiple requests while staying in the same `view-state`. Data serving that table belongs in `viewScope`; if placed in `flashScope`, it may be cleared right after the first render and disappear on the next update.

Conversely, a "Saved" notice does not need to live for the entire time the user stays on the confirmation screen. Placing it in `viewScope` ties its lifetime to exiting the state, which can be longer than intended.

## 8. Flash Scope and POST-REDIRECT-GET

Spring Web Flow commonly performs a client-side redirect upon entering a view-state to support **POST-REDIRECT-GET (PRG)**. After handling a form POST, the browser redirects to the flow continuation URL and the view renders on a GET request. Flash scope holds data long enough for the message to be displayed across this cycle.

```mermaid
sequenceDiagram
    participant Browser
    participant Flow as Spring Web Flow
    participant Action as BookingAction
    participant View as View renderer
    Browser->>Flow: POST event confirm
    Flow->>Action: save booking
    Action-->>Flow: success + flashScope.notice
    Flow-->>Browser: Redirect to flow continuation URL
    Browser->>Flow: GET continuation URL
    Flow->>View: Render booking/confirmed
    View->>Flow: Read flashScope.notice
    Flow-->>Browser: HTML with message
    Note over Flow: Render completes, flashScope is cleared
```

There is no need to move `flashScope.notice` into `flowScope` just to survive the redirect. Flash scope's lifecycle already spans the time needed to finish rendering. If a message still disappears, check whether the value was written before or after the render point, whether the request actually resumed the same execution, and whether the view reads the right model.

## 9. Distinguishing Web Flow `flashScope` from Spring MVC Flash Attributes

These two mechanisms share similar names but live in different layers:

| Aspect | Spring Web Flow `flashScope` | Spring MVC Flash Attributes |
| --- | --- | --- |
| Owner | Flow execution | Spring MVC redirect mechanism |
| How written | `flashScope.notice`, `RequestContext.getFlashScope()` | `RedirectAttributes.addFlashAttribute(...)` or `FlashMap` |
| Lifecycle | Until after the next flow view render | Carried across a redirect and consumed by the matching target request |
| Purpose | Temporary data between steps/renders inside a flow | Passing data across an MVC redirect |
| Scope | Tied to the running flow | Tied to MVC request/redirect |

Do not call `RedirectAttributes` and assume it is Web Flow's `flashScope`. Likewise, putting data in a flow's flash scope does not mean an MVC controller outside the flow will automatically see it.

### Flow Output to MVC Flash Scope

Spring Web Flow provides a dedicated option on `FlowHandlerAdapter` to save flow outputs into MVC flash scope when an end-state performs an internal redirect. This feature is **disabled by default** for backward compatibility; if needed, configure:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
    <property name="saveOutputToFlashScopeOnRedirect" value="true" />
</bean>
```

Example end-state returning output:

```xml
<end-state id="finish" view="externalRedirect:summary">
    <output name="confirmationNumber"
            value="booking.confirmationNumber" />
</end-state>
```

This is a **bridge from flow output to MVC flash scope**, not a change to how Web Flow's internal `flashScope` clears after render. Enable it only when forwarding outputs to a target MVC screen; if the next screen is still a view-state inside the flow, use flow scope or flash scope as appropriate.

## 10. Keep Data in `flashScope` Small and Safe

With default flow execution storage, objects stored in flash scope must support serialization. Best practices:

- Store message strings, status codes, or small DTOs.
- Avoid Hibernate entities with lazy proxies, streams, file handles, servlet requests/responses, or non-serializable objects.
- Never store an entire large result list just to display it once.
- Never put passwords, access tokens, card numbers, or secrets in a scope exposed to views.
- Escape/encode output when rendering; flash scope does not automatically prevent XSS.
- Never trust data in flash scope as authorization proof. Enforce permissions in the service for the current user.

Good example:

```xml
<set name="flashScope.notice"
     value="'Confirmation code: ' + flowScope.confirmation.number" />
```

Unsuitable example:

```xml
<!-- Avoid storing an entire entity graph or sensitive data -->
<set name="flashScope.booking"
     value="flowScope.booking" />
```

If the view needs booking details, read them from `flowScope` or an appropriate view model; flash scope should hold only the one-time notification message.

## 11. Multiple Consecutive View-States and the Point of Consumption

Flash scope is cleared after **every render**, not just when the flow ends. So track the state sequence carefully:

```text
action-state save
  → set flashScope.notice
  → view-state confirmation
  → render confirmation: notice is present
  → render finishes: notice is cleared
  → view-state nextStep
  → render nextStep: notice is gone
```

If the flow passes through an intermediate action-state before rendering:

```text
action-state save
  → set flashScope.notice
  → action-state calculateSummary
  → view-state confirmation
  → render confirmation: notice is present
  → clear
```

The message survives because no view render has consumed it yet.

If the flow renders an intermediate view before the intended screen:

```text
action-state save
  → set flashScope.notice
  → view-state intermediate
  → render intermediate: notice is consumed and cleared
  → view-state confirmation
  → render confirmation: notice is gone
```

When designing flows, place the flash write as close as possible to **the view that actually needs to display it**. If information must travel across multiple view-states, switch to `flowScope` or output mapping rather than trying to keep flash values past a render.

## 12. Ajax, Re-renders, and One-Time Messages

A `view-state` can be rendered multiple times—for example during pagination, sorting, or fragment updates. `on-render` also runs before matching renders. Because flash scope clears after rendering, test behavior under the exact view/Ajax mode your application uses.

Design rules:

1. Never put a pagination model in flash scope.
2. Never expect a flash message to remain after a view has finished rendering.
3. If a transition updates only a fragment and re-renders the same view, verify the clear timing in an integration test with your actual view technology and Ajax mode.
4. If a banner must stay visible across multiple fragment updates, use dedicated state/messaging with explicit clearing rules or let the client handle response messages.
5. Avoid unconditional flash writes in `on-render`, as every render can recreate the message.

For form validation, use `messageContext`/Web Flow's error mechanism instead of flash scope. Field errors belong to the form and must survive re-renders while the user fixes input; flash messages clear after one render and are ill-suited to holding input errors across repeated submissions.

## 13. Testing Clear Timing

A unit test on an action only proves the action called `put("notice", ...)`; it does not prove the view saw the message or that data cleared at the right moment. Test with flow execution tests and MVC integration tests.

### Lifecycle Test Matrix

| Scenario | Outcome to verify |
| --- | --- |
| Action writes `flashScope.notice`, then enters view-state | Next view reads the message |
| Action writes flash then passes through another action-state without rendering | Value remains |
| View render completes | Value is cleared |
| Flow renders a second view | Previous message is gone |
| Flow ends before any view renders | Flash scope is destroyed with the flow |
| `on-render` writes flash | Current view reads it; cleared after render |
| `on-render` runs again on refresh/re-render | Can recreate the message if written unconditionally |
| User submits invalid form and view re-renders | Validation errors come from message context, not flash |
| POST succeeds followed by PRG redirect | Flash survives until target view renders |
| Using MVC `RedirectAttributes` | Test MVC `FlashMap` separately; do not confuse with flow flash scope |
| Flow contains subflows | Do not assume parent/child flash scopes share storage; use explicit input/output |

### Testing with Given–When–Then

```text
Given:
  booking flow is at reviewBooking
  bookingAction.save returns success

When:
  send event confirm
  transition writes flashScope.notice
  flow transitions to bookingConfirmed
  view bookingConfirmed renders

Then:
  rendered output contains "Your booking has been saved successfully."
  after render completes, flashScope no longer contains notice

When:
  continue request and render the next view

Then:
  old message does not reappear
```

A dedicated test should pass the flow through an intermediate `action-state` without rendering to prove flash data remains across that interval. This test cleanly distinguishes the "clear after render" rule from the false assumption "clear at end of request".

### HTTP Testing via Spring MVC

With MockMvc or a servlet container:

1. GET the flow launch URL, retaining session/cookies and execution URL.
2. POST the confirm event to the active continuation URL.
3. Verify the redirect/response according to Web Flow configuration.
4. GET the target URL and assert the HTML contains the message.
5. Send a refresh or next request and assert the message is gone.

MockMvc can verify MVC mappings, redirects, and responses; when you need to verify HTML rendered by a real JSP engine, run tests with an appropriate servlet container.

## 14. Common Mistakes and Troubleshooting

| Symptom | Possible cause | Diagnostic steps |
| --- | --- | --- |
| Next view does not see the message | Flash written after rendering started or written to wrong scope | Check actions/transitions running before view render and verify scope name |
| Message disappears after an action-state | An intermediate view render consumed flash scope | Trace any rendering states between the write point and target view |
| Message vanishes after redirect | Continuation request lost execution/session or rendering already completed elsewhere | Check execution URL, session, and redirect/render order |
| Message reappears after refresh | `on-render` rewrites flash on every render or message was also stored in another scope | Remove unconditional writes, inspect flow/view models |
| Message persists across multiple screens | Copied into flow/view/conversation scope or no view rendered yet | Locate where data is written and verify actual render events |
| Pagination data disappears after first render | Long-lived model placed in flash scope | Move to `viewScope` |
| Validation errors disappear on re-render | Used flash instead of message context | Attach errors to binding/validation context |
| MVC controller cannot read flow flash data | Confused flow flash scope with MVC `FlashMap` | Use flow output and configure adapter when bridging across an MVC redirect |
| Serialization error when saving execution | Placed non-serializable object in flash scope | Use short strings/small DTOs, audit scoped objects |
| Duplicate messages | Written in both `on-render` and action/controller | Pick a single place responsible for creating the message |

## 15. Hands-On Exercise: A Confirmation Message Appearing Only Once

Create a `booking` flow with states `enterDetails`, `reviewBooking`, `saveBooking`, `bookingConfirmed`, and `nextStep`.

Requirements:

1. The user enters details and sends the `confirm` event.
2. `bookingAction.save` saves the booking and returns the `success` event.
3. The success transition writes `flashScope.notice` with a confirmation message.
4. The flow transitions to `bookingConfirmed`; the view reads and displays the message.
5. After rendering finishes, verify flash scope has been cleared.
6. Transition to `nextStep`, render again, and verify the old message does not appear.
7. Add an intermediate `action-state` before `bookingConfirmed` without rendering; verify flash data survives to the target view.
8. Experiment with setting the message in `on-render`, refreshing the view, and observing message recreation; then remove the unconditional write.
9. Create a failing form validation test and use message context to display field errors.
10. If the flow ends and redirects to an MVC summary controller, test output mapping with `saveOutputToFlashScopeOnRedirect`; confirm this is a separate MVC flash attributes mechanism.

Completion criteria: the message is created only on the success branch, displays on the first render after being written, clears after rendering, and does not cause business data in `flowScope` to be lost or kept improperly.

## 16. References

- [Spring Web Flow 2.5.1 Reference Guide — Variable Scopes](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): lifecycle of `flashScope`, remaining scopes, and serialization requirements.
- [Spring Web Flow 2.5.x Reference Guide — Defining Flows](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/defining-flows.html): flow model, states, transitions, actions, and variable scopes.
- [Spring Web Flow 2.5.x API — ScopeType](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/ScopeType.html): description of scope lifetimes; flash lives until after the next view rendering.
- [Spring Web Flow 2.5.1 Reference Guide — Saving Flow Output to MVC Flash Scope](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): option to transfer flow output to MVC flash scope on end-state redirect.

`flashScope` is the place to keep short-lived data for **the next view render** in a flow. Values can survive redirects and non-rendering action-states, but are cleared once view rendering completes. By properly distinguishing this lifecycle from request, view, flow, conversation scopes, and MVC Flash Attributes, one-time messages appear right on cue without losing business data or retaining temporary messages too long.
