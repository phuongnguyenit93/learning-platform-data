# Using `flowExecutionUrl` in Forms and Links

In **Spring Web Flow**, a multi-step web journey does not just have a URL to *start* the flow; once the flow is running, the browser needs to send events to **the exact current execution**. The `flowExecutionUrl` variable supplied by Web Flow to views makes it possible to build continuation forms and links without manually assembling execution keys.

This lesson belongs to the **URLs and Navigation** chapter of the **SPRING_WEB_FLOW** module. We will practice with a workshop registration flow consisting of entering details, reviewing, and confirming. Through this, you will understand the difference between launch URLs and continuation URLs, how to fire events via forms or links, GET/POST rules, binding/validation, the role of flow scope, and how to handle Back, refresh, and expired flow executions.

After this lesson, you will be able to:

1. Explain why a flow execution URL differs from a static page URL or a flow definition URL.
2. Use `flowExecutionUrl` as a POST form's `action` and pass events into requests with `_eventId` or `_eventId_<event-name>`.
3. Create event-triggering navigation links when appropriate, ensuring proper HTML escaping and URL encoding.
4. Avoid using GET links for creating orders, processing payments, or causing business state changes.
5. Test success paths, validation errors, going back, refreshes, expired execution keys, and duplicate requests.

## 1. Why Does a Flow Need a URL for an Execution?

Suppose a user opens `/registration` to register for a workshop. Spring MVC together with Spring Web Flow receives the request, looks up the flow definition with ID `registration`, and starts a **flow execution**. When the user finishes the first form and moves to the review screen, the server needs to distinguish that run from other runs by the same user or other users.

Three commonly confused concepts:

| Concept | Role | Illustrative example |
| --- | --- | --- |
| Flow launch URL (*flow URL*) | Starts a new execution | `/registration` |
| Current execution URL | Sends requests continuing the same journey | `/registration?execution=e1s2` |
| Event | Requests the flow to transition from the current state | `next`, `edit`, `confirm` |

The value `e1s2` is only an **example** of an execution key in a common configuration. The actual format and how the key is placed in the URL depend on the Web Flow configuration/version. Do not parse, guess, or concatenate such a key in application code.

A single flow definition can have many concurrent executions. Each execution holds information about its current state and associated context. If a form submits to the launch URL without execution information, the server may treat it as a new journey or fail to continue the old journey, depending on routing.

**`flowExecutionUrl` is the URL generated for the current run.** Views use that value when building a form's action or a flow continuation link. It routes requests back to the right execution instead of restarting and losing entered data.

## 2. Example Journey and Where Events Are Placed

Users register for a workshop across two interactive screens before finishing:

```mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> review: next [valid form]
    enterDetails --> cancelled: cancel
    review --> enterDetails: edit
    review --> submitRegistration: confirm
    review --> cancelled: cancel
    submitRegistration --> completed: success
    submitRegistration --> soldOut: soldOut
    soldOut --> enterDetails: changeSelection
    soldOut --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

| State | Responsibility | Valid events |
| --- | --- | --- |
| `enterDetails` | Bind and validate registration form | `next`, `cancel` |
| `review` | Display draft, not yet persisted | `edit`, `confirm`, `cancel` |
| `submitRegistration` | Call service to save data | Outcome events `success`, `soldOut` |
| `soldOut` | Inform workshop is full | `changeSelection`, `cancel` |
| `completed` / `cancelled` | End execution | No continuation events |

The diagram shows that **the URL identifies the execution**, while **the event and current state** determine the transition. The same execution URL can accept `edit` or `confirm` when the user is in `review`. However, sending `confirm` from `enterDetails` does not mean Web Flow will skip the review screen.

Events that trigger data writes must only be emitted from intentional actions; the server must still check permissions and business conditions before committing.

## 3. XML Definition for the Example

Example `registration-flow.xml` registered with flow ID `registration`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterDetails">

    <var name="registration"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="enterDetails"
                view="registration/details"
                model="registration">
        <binder>
            <binding property="fullName"/>
            <binding property="email"/>
            <binding property="workshopId"/>
        </binder>

        <transition on="next" to="review"
                    bind="true" validate="true"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="edit" to="enterDetails"/>
        <transition on="confirm" to="submitRegistration"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <action-state id="submitRegistration">
        <evaluate expression="registrationAction.submit(registration)"/>
        <transition on="success" to="completed"/>
        <transition on="soldOut" to="soldOut"/>
    </action-state>

    <view-state id="soldOut" view="registration/sold-out">
        <transition on="changeSelection" to="enterDetails"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="completed" view="registration/completed"/>
    <end-state id="cancelled" view="registration/cancelled"/>
</flow>
```

The `RegistrationDraft` class and `registrationAction` bean are application components you need to create; the XML snippet assumes an appropriate view resolver and validator are configured.

- `enterDetails` accepts `next` and `cancel`.
- `next` performs binding and validation; if errors exist, the current view remains displayed for the user to fix.
- `review` does not re-bind all data from the browser. The `edit` event returns to the form while keeping the same draft.
- `confirm` leads to an action-state that calls the service. The action only emits `success` when the business operation truly succeeds.
- `soldOut` is a business failure outcome with a path back to pick another option.
- `end-state` ends the execution; subsequent requests should not continue executing old events.

The `<var>` declaration creates a model stored in flow scope, so users returning from `review` do not lose previously entered fields. This variable differs from storing an object under a fixed name in the shared session.

## 4. How Is `flowExecutionUrl` Used in Views?

In views rendered by Spring Web Flow, the name `flowExecutionUrl` is typically provided for templates to reference using the view technology's syntax. With JSP/JSTL, the EL expression is typically:

```jsp
${flowExecutionUrl}
```

Inside an HTML attribute:

```jsp
<form method="post" action="${flowExecutionUrl}">
    ...
</form>
```

With **Spring Form Tags**:

```jsp
<form:form modelAttribute="registration"
           method="post"
           action="${flowExecutionUrl}">
    ...
</form:form>
```

The flow engine, along with the view rendering mechanism, determines the appropriate URL for the current execution. The view must use the URL **just rendered for that state**, rather than reusing a key from a previous step.

One way to visualize the requests:

```mermaid
sequenceDiagram
    participant B as Browser
    participant MVC as Spring MVC / FlowHandlerAdapter
    participant WF as FlowExecutor
    B->>MVC: GET /registration
    MVC->>WF: Launch registration flow
    WF-->>B: Render details with flowExecutionUrl
    B->>MVC: POST flowExecutionUrl + _eventId_next + form fields
    MVC->>WF: Resume execution
    WF->>WF: Bind and validate
    WF-->>B: Render review with new/appropriate flowExecutionUrl
    B->>MVC: POST flowExecutionUrl + _eventId_confirm
    MVC->>WF: Resume, transition to action-state
    WF-->>B: Result or appropriate redirect
```

Do not manually concatenate `"?execution=" + key` because the project may use URL encoding, context paths, reverse proxies, other parameters, or a different execution storage strategy. The template only needs to know the **URL provided by the flow**, then add the event in a controlled way.

## 5. Sending Events with Form Submit Buttons

Spring Web Flow has a common convention for extracting events from HTTP requests: a `_eventId` parameter whose value is the event name, or a parameter named `_eventId_<event-name>`. In JSP, a button can be named as follows:

```jsp
<button type="submit" name="_eventId_next">
    Review
</button>

<button type="submit" name="_eventId_cancel">
    Cancel
</button>
```

When clicking **Review**, the browser submits the form fields and a parameter named `_eventId_next`. Web Flow identifies the `next` event and looks up a valid transition in `enterDetails`.

You can also use the generic parameter form:

```html
<button type="submit" name="_eventId" value="next">
    Review
</button>
```

When receiving the request, the value `next` is the event to process. Both conventions translate user intent into an event; choose one consistently across the application and test against your Web Flow version.

**Never allow the browser to submit a `success` event to claim the business operation succeeded.** Action-state outcome events must be decided by the server after executing the service.

## 6. Complete Input Form with Spring Form Tags

Example `/WEB-INF/views/registration/details.jsp`:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Workshop Registration</h1>

<form:form modelAttribute="registration"
           action="${flowExecutionUrl}"
           method="post">

    <div>
        <label for="fullName">Full Name</label>
        <form:input id="fullName" path="fullName"/>
        <form:errors path="fullName" cssClass="field-error"/>
    </div>

    <div>
        <label for="email">Email</label>
        <form:input id="email" path="email" type="email"/>
        <form:errors path="email" cssClass="field-error"/>
    </div>

    <div>
        <label for="workshopId">Workshop</label>
        <form:select id="workshopId" path="workshopId">
            <form:option value="" label="-- Select workshop --"/>
            <form:option value="SPRING-INTRO"
                         label="Spring Web Flow Basics"/>
            <form:option value="SPRING-ADVANCED"
                         label="Advanced Spring Web Flow"/>
        </form:select>
        <form:errors path="workshopId" cssClass="field-error"/>
    </div>

    <button type="submit" name="_eventId_next">Review</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

Explanation:

1. `modelAttribute="registration"` points to the model declared in the flow so form tags bind properties by `path`.
2. `action="${flowExecutionUrl}"` sends the POST to the right execution.
3. The `_eventId_next` button selects the `next` event, triggering binding/validation per the transition.
4. `<form:errors>` displays field-bound errors when binding/validation is properly integrated.
5. The `_eventId_cancel` button selects the `cancel` event; its transition sets `bind="false" validate="false"` so users can cancel even when the form has errors.

This snippet does not configure validation on its own. The JavaBean can use Bean Validation or a dedicated Web Flow validator; you must register the appropriate validator rather than assuming `validate="true"` automatically discovers all business rules without configuration.

With **Spring Security**, POST forms must send the CSRF token as configured by the application. Depending on integration, Spring Form Tags and `RequestDataValueProcessor` may add the hidden field automatically. If using plain HTML forms, ensure the token is explicitly included; do not treat having an execution key as a substitute for CSRF protection.

## 7. How Do Flow Continuation Links Differ from Forms?

An `<a href="...">` link normally generates an HTTP GET. On some screens, you may use it to emit a **safe navigation** event, such as going back to the input step from the review screen.

Example in `review.jsp`, using JSTL to build a URL with an event parameter:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<c:url var="editUrl" value="${flowExecutionUrl}">
    <c:param name="_eventId" value="edit"/>
</c:url>

<a href="${editUrl}">Back to edit details</a>
```

Key parts:

- `value="${flowExecutionUrl}"` is the execution URL, not the flow launch URL.
- `<c:param>` adds the event name/value and handles URL parameter encoding.
- The `edit` event must be declared in `<view-state id="review">`.
- This is only appropriate when the event causes **no business state changes** and the application allows GET-based navigation.

In some configurations, `flowExecutionUrl` already includes the `execution` query parameter. When writing HTML manually, the `&` separating additional query parameters must be escaped as `&amp;` inside HTML attributes. Illustrative example **only when the existing URL already contains a query string**:

```html
<a href="/registration?execution=e1s2&amp;_eventId=edit">
    Back to edit
</a>
```

The example above demonstrates HTML escaping, **not a recommendation to hardcode** execution keys. When a URL might not already have a query string, you must choose `?` or `&` based on URI structure; use URL helper tags like `c:url` or a proper URI builder to avoid broken string concatenation.

**Warning about GET:** bots, browsers, browser prefetching, or users revisiting links can trigger the URL without an explicit confirmation intent. Therefore, never attach order creation, payment, deletion, approval, or side-effecting events to a GET URL. If you want to uniformly prevent state changes from prefetched links, you can also use a **POST form with a Back button**.

## 8. Using POST Buttons for Changing or Confirmation Events

On the `review` screen, the clearest approach that is least dependent on prefetch behavior is using a POST form for `edit`, `confirm`, and `cancel`:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<h1>Review Details</h1>
<dl>
    <dt>Full Name</dt>
    <dd><c:out value="${registration.fullName}"/></dd>

    <dt>Email</dt>
    <dd><c:out value="${registration.email}"/></dd>

    <dt>Workshop</dt>
    <dd><c:out value="${registration.workshopId}"/></dd>
</dl>

<form method="post" action="${flowExecutionUrl}">
    <c:if test="${not empty _csrf}">
        <input type="hidden"
               name="${_csrf.parameterName}"
               value="${_csrf.token}"/>
    </c:if>

    <button type="submit" name="_eventId_edit">
        Back to edit
    </button>
    <button type="submit" name="_eventId_confirm">
        Confirm registration
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form>
```

The review page renders **data held by the server in flow scope**, rather than stuffing the entire draft into hidden fields and trusting whatever the browser sends back. Using `<c:out>` to escape dynamic HTML also helps reduce XSS risk.

At `review`, the `confirm` event moves the user to `submitRegistration`. The service must protect write operations with transactions, authorization checks, and idempotency. Browser POST and CSRF are only part of transaction safety; they do not stop every duplicate request caused by timeouts or double-clicks.

### Why not create a `?execution=e1s2&_eventId=confirm` link?

Even if such a URL could technically trigger the transition, it introduces risks:

- Browsers or tools may issue a GET without the user clicking the button.
- Refreshing, bookmarking, or sharing the link can accidentally replay the event.
- HTTP caches and prefetch mechanisms assume GET is a safe operation.
- CSRF handling and sensitive action confirmation are not designed for events invoked this way.

Use a POST button for confirmation actions, while also re-verifying business rules in the service layer.

## 9. Launch URLs, Continuation URLs, and Fixed Content URLs

Not every link on a Web Flow page uses `flowExecutionUrl`. Choose the URL by purpose:

| Purpose | What to use | Explanation |
| --- | --- | --- |
| Form submitting an event in the running flow | `flowExecutionUrl` | Resumes the exact execution |
| Link/button firing a safe navigation event inside the execution | `flowExecutionUrl` with event | Must handle query parameters and state properly |
| Starting a new registration journey | Flow registration URL, e.g. `/registration` | Creates a new execution per mapping |
| Viewing guides, policies, FAQ | Stable resource/page URL | Independent of executions |
| Reopening results after successful registration | Durable record/result URL with access checks | Does not depend on a closed execution |
| Sending a link to users via email | Stable link or single-use access token | Do not send temporary execution keys as permalinks |

The `flowExecutionUrl` path is tied to temporary execution state and can expire. Therefore **never use it as a permalink** for users to bookmark or send via email to reopen days later.

For example, a result page might be `/registrations/123/result`, provided that route verifies the user is authorized to view record `123`. Ending the flow at a stable result page ensures refreshing after commit does not replay the confirm event.

## 10. Flow Execution Keys and URL Lifecycle

A flow execution is a logical object on the server. When the user changes state or when the repository creates a new snapshot, the URL or execution key needed for the next request **may change**. How snapshots are stored and history is handled depends on Web Flow configuration.

```mermaid
flowchart TD
    A["Start /registration"] --> B["Execution X in enterDetails"]
    B --> C["View contains flowExecutionUrl for X"]
    C --> D["POST next to X"]
    D --> E["Execution X in review"]
    E --> F["Review view contains appropriate flowExecutionUrl"]
    F --> G["POST confirm to X"]
    G --> H["Business action"]
    H --> I["End-state, execution terminates"]
```

**Design rule:** after each view render, only use the action/href from that view; do not hold onto an old URL in JavaScript across multiple state transitions without updating it.

If a request is sent with an invalid key, the system may raise an error such as “flow execution not found/expired” or a snapshot error depending on configuration. Never silently fall back to the flow launch URL and replay `confirm` as if the old transaction were still continuing.

### Can two tabs run the flow at the same time?

There can be multiple independent flow executions or snapshots depending on how the user opens and interacts with pages. `flowExecutionUrl` routes requests to the corresponding execution; **flow scope** holds that execution's draft. Do not store drafts in a shared session attribute name like `session.setAttribute("draft", ...)` because data across tabs can overwrite each other.

However, having separate execution keys does not replace authorization checks, nor does it automatically guarantee all concurrent requests are conflict-free. In particular, multiple POSTs to the same execution or an old snapshot must be handled according to Web Flow's execution and storage policies.

## 11. Back, Refresh, and Post–Redirect–Get

In a flow with states and snapshots, three ways of “going back” are often conflated:

1. **Flow Back button:** sends the `edit` event and lets the flow transition from `review` to `enterDetails`.
2. **Browser Back button:** displays the previous URL or cached HTML; may interact with an old execution snapshot.
3. **Flow launch link:** visits `/registration` again to open a new execution.

Only the first guarantees following the designed `edit` transition. Browser Back is also affected by browser cache and history, repository configuration, and snapshot restoration capabilities. Do not rely on HTML in the browser cache as the source of truth for server state.

**POST–Redirect–GET (PRG)** reduces the risk of browsers prompting “Confirm form resubmission” on refresh and makes navigation cleaner. Spring Web Flow supports redirecting between view-states in appropriate situations. Still, verify actual behavior because embedded/Ajax modes, view technologies, or configuration can affect redirects.

Even with PRG, services performing business changes must guard against duplicate writes. PRG does not replace idempotency.

## 12. Ajax, Fragments, and Execution URLs

When a form switches to submitting events via `fetch`/XHR, it must still target **the exact `flowExecutionUrl`** and send the event parameter. Ajax only changes how requests/responses are transmitted and how the DOM is updated; events, states, and validation are still handled by Web Flow.

Illustrative example of a form with a `filter` event:

```javascript
const form = document.getElementById("searchForm");

async function refreshResults() {
  const body = new FormData(form);
  body.append("_eventId_filter", "");

  const response = await fetch(form.action, {
    method: "POST",
    credentials: "same-origin",
    headers: {
      Accept: "text/html;type=ajax"
    },
    body
  });

  if (!response.ok) {
    throw new Error("Could not update results");
  }

  // Response is processed per the view renderer's Ajax protocol.
  // Only render the fragment when the response matches the agreed format.
}
```

The `Accept` header merely illustrates one way compatible handlers recognize Ajax; applications may use another protocol or JSF Ajax. `AjaxHandler` assists in detecting requests and sending redirect instructions to the client, while the view renderer decides which HTML fragment is returned. Do not assume responses from every UI technology are plain HTML fragments.

Points to watch:

- The form action must be taken from the current view; do not keep a static execution URL after transitions.
- The CSRF token must be sent in Ajax POST requests if protection is enabled.
- Ajax responses can arrive out of order; the client should guard against stale responses overwriting newer results.
- If the server returns a redirect instruction, the client must follow it as a navigation rather than injecting the full body into a fragment.
- Confirmation events with side effects must still pass authorization, transactions, and idempotency checks.

## 13. Common Errors When Using `flowExecutionUrl`

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Clicking Next returns form to step one | Form POSTs to the flow launch URL instead of the execution URL | Inspect the rendered `action` attribute |
| Flow reports execution does not exist | Stale key, expired, or repository evicted snapshot | Check Network and execution storage config |
| Event does not change state | Wrong `_eventId` name or transition missing on current state | Compare button name with `on="..."` in XML |
| Back link starts a new flow | `href="/registration"` instead of execution URL | Build `edit` event link from `flowExecutionUrl` |
| Clicking Cancel is blocked by form errors | Cancel transition still runs binding/validation | Use `bind="false" validate="false"` |
| Refresh resubmits confirmation | Navigation/PRG design inadequate | Check action-state and service idempotency |
| Confirmation link triggered unintentionally | `confirm` placed in a GET URL | Switch to POST and enforce CSRF |
| Link with `&` parsed incorrectly in HTML | Missing `&amp;` escape or malformed query concatenation | Use JSTL `c:url`/`c:param` or a URI builder |
| Ajax uses old key | Client failed to update form action after render | Check current action URL after transition |
| CSRF 403 | Missing/invalid token on POST | Check hidden input or CSRF header |
| Has execution key yet unauthorized access happens | Confusing execution key with user authentication | Enforce permissions in service and security layer |
| Two tabs mix up data | Using a shared session object | Move draft into flow scope / appropriate storage |

To debug, open browser **Network**, compare the flow launch URL and the next step's POST URL, method, query parameters, form body, event name, response status, location/redirect, and session. Protect execution tokens and personal data when logging or sharing Network captures.

## 14. Testing the Journey with Real URLs and Events

A test that only asserts states may miss URL mistakes in JSPs. You need to test **two layers**: the navigation engine and HTTP requests/responses at the view layer.

| Scenario | Action | Expectation |
| --- | --- | --- |
| Launch | GET flow URL | Renders `enterDetails` with a valid action URL |
| Reach review | POST `flowExecutionUrl` + `_eventId_next` | In `review` when form is valid |
| Invalid form | POST `next` with invalid email | Remains in `enterDetails` and displays errors |
| Back via form | POST `_eventId_edit` from review | Returns to `enterDetails`, draft preserved |
| Back via link | GET execution URL + `_eventId=edit` | Safe navigation only, no write service called |
| Cancel from invalid form | POST `cancel` when email is invalid | Ends at `cancelled` |
| Confirm | POST `confirm` from review | Action/service called and branches properly |
| Send confirm from wrong state | POST `confirm` in `enterDetails` | Does not bypass validation states |
| Refresh after completion | Reload result page | Does not create a new registration |
| Expired execution | Send event using old URL | Handles expiry cleanly, writes nothing |
| Retry after lost response | Resend same business request | Only one record due to idempotency |
| Invalid CSRF | POST missing/invalid token | Server rejects per security config |
| Ajax partial update | POST with event and Ajax signal | Client handles protocol properly, updates DOM |
| Two tabs | Open two independent executions | Drafts do not overwrite each other |

### Inspect real HTML, not just JSP source

With browser testing tools, after opening the form, assert:

- The form's `action` attribute contains a valid, non-empty execution URL.
- The `next` button carries `_eventId_next` or parameter `_eventId=next`.
- Upon reaching review, the confirm form uses the URL rendered for the current execution.
- The back link carries the `edit` event without pointing to the flow launch URL.
- Documentation links outside the flow use stable URLs and carry no execution keys.
- POST submissions missing a CSRF token are handled per security policy.
- When an execution has expired, the user is guided to restart or restore a draft rather than silently re-confirming a transaction.

You can add JUnit/MockMvc tests or browser tests depending on your architecture. If you only use Spring Web Flow test support to fire events directly, the **JSP action URL** layer still needs HTTP or browser integration tests.

## 15. Practice: Fixing a Form Using the Wrong URL

Suppose a JSP page currently has:

```jsp
<form action="/registration" method="post">
    <input name="email">
    <button type="submit" name="_eventId_next">Continue</button>
</form>
```

Problem: `/registration` is the flow launch URL and does not carry current execution information. The form may unintentionally start a new execution, losing the in-progress draft.

Fix it step by step:

1. Replace `action="/registration"` with `action="${flowExecutionUrl}"`.
2. Verify `enterDetails` has a `on="next"` transition and corresponding model/binder.
3. Submit an invalid email, verify validation keeps the user on the screen and shows errors.
4. Submit valid data, verify transitioning to `review` with the same draft.
5. From review, emit the `edit` event via a POST button or safe GET link.
6. Add a `confirm` button using POST and a CSRF token.
7. Verify the confirm button invokes the service once per logical request, even if the browser retries.
8. Try opening an old link after the execution finishes to test the session-expired path.
9. Re-check actual action/href attributes in the Network tab.

Basic version after fixing:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="registration"
           action="${flowExecutionUrl}"
           method="post">
    <form:input path="email"/>
    <form:errors path="email"/>
    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

Self-directed extension: open two separate registration tabs, enter different emails, submit `next` in each tab, and verify drafts do not mix. Then enable Ajax for workshop filtering and verify all requests still use the action URL provided by the current execution.

## 16. Pre-Completion Checklist

- [ ] Distinguish flow launch URLs from execution continuation URLs.
- [ ] Use `flowExecutionUrl` for forms firing events inside the active flow.
- [ ] Button/link event names match state transitions.
- [ ] Use POST for confirmations and all side-effecting operations.
- [ ] Protect POST requests with CSRF per application configuration.
- [ ] Never manually concatenate or hardcode execution keys.
- [ ] Store draft data in flow scope instead of shared session keys.
- [ ] Validation handles field errors; cancel transitions skip bind/validate.
- [ ] GET navigation links are only used when appropriate and without business side effects.
- [ ] Apply proper HTML escaping and URL encoding when adding events to links.
- [ ] Never use execution URLs as permalinks, bookmarks, or long-lived email links.
- [ ] After redirects/partial updates, update action URLs for subsequent requests.
- [ ] Services enforce transactions/idempotency when write events are submitted repeatedly.
- [ ] Browser tests cover action/href, PRG, Back, stale executions, and session expiry.

Using `flowExecutionUrl` properly ensures forms and links deliver events into **the exact Web Flow context**. Combined with states/events/transitions, binding, validation, flow scope, and safe services, the application can navigate consistently across steps, support going back to edit, and recover from errors without relying on manually assembled URLs in controllers or JavaScript.
