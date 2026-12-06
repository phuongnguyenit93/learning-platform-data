# flowExecutionUrl and Creating Links for Views

In Spring Web Flow, a rendered view typically belongs to a specific **flow execution**. When the user clicks "Continue", "Back", or submits a form, the request must return to the active execution so the framework can restore state and fire the matching event. Manually assembling URLs or managing execution keys makes it easy to generate broken links, send events to expired executions, or lose journey context.

Spring Web Flow provides the **flowExecutionUrl** variable to the current view. This value is the URL used to send requests back to the active flow execution. Views can use it as the target for a form or append event parameters to create navigation links. The framework is responsible for generating the URL tied to the current execution, sparing the view from locating and concatenating execution keys manually.

This lesson belongs to the **Expressions** chapter of the **Spring Web Flow** module. The module teaches modeling multi-step web journeys using states, events, transitions, and subflows; practicing form binding, validation, scope and session management, Spring MVC integration, testing, and flow error recovery.

## 1. What Is flowExecutionUrl?

When a flow launches, Spring Web Flow creates a flow execution to track that specific run. The execution holds runtime state, such as the current state and scope data. On every subsequent request, the framework must determine which execution to resume.

**flowExecutionUrl** is the URL the current view uses to submit requests back to that exact flow execution. Web Flow populates this variable in the view context when rendering a `view-state`. The URL value is built from the web integration configuration and the current execution identifier.

Example usage in JSP:

~~~jsp
<a href="${flowExecutionUrl}&amp;_eventId=cancel">Cancel</a>
~~~

The link sends a request to the current execution's URL and asks the flow to handle an event named **cancel**. The event name must match a transition declared in the flow definition.

The lifecycle can be pictured as follows:

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant M as Spring MVC
    participant W as FlowExecutor
    participant R as FlowExecutionRepository
    participant F as Flow execution

    U->>M: Request to flow URL
    M->>W: Dispatch request to FlowExecutor
    W->>R: Restore current execution
    R-->>W: Execution and saved state
    W->>F: Fire event from request
    F-->>W: Process state and transition
    W-->>M: Processing result / next view
    M-->>U: Render view with new flowExecutionUrl
~~~

The diagram depicts conceptual responsibilities. URL routing, execution parameters, and execution storage depend on your application's Spring Web Flow configuration.

`flowExecutionUrl` is a URL for continuing an already-created execution. It is neither a URL for launching a brand-new flow nor an arbitrary URL for navigating to another controller.

## 2. Distinguishing the Flow Launch URL and the Flow Execution URL

An application typically has at least two types of URLs related to Web Flow:

| URL Type | Purpose | When Used |
|---|---|---|
| Flow launch URL | Asks the framework to start a new flow or handle a flow entry point | When the user begins the journey |
| flowExecutionUrl | Resumes an existing flow execution and sends events to it | Once a `view-state` has rendered inside an execution |

For example, a booking flow might map to **/booking**. When the user clicks "Book now", the browser navigates to this URL to launch the flow. After the flow starts and renders the time-slot view, the view receives `flowExecutionUrl`. Buttons and links on that screen use the provided URL to send events like **continue** or **cancel**.

Do not use the flow launch URL as the target for buttons inside view-states. Doing so can create a new execution instead of continuing the current journey. Conversely, do not reuse an old `flowExecutionUrl` to start a new journey after an execution has finished.

## 3. Creating Event-Triggering Links with flowExecutionUrl

A navigation link can trigger an event by appending the **_eventId** parameter to the execution URL:

~~~jsp
<nav>
    <a href="${flowExecutionUrl}&amp;_eventId=back">Back</a>
    <a href="${flowExecutionUrl}&amp;_eventId=cancel">Cancel journey</a>
</nav>
~~~

In the flow definition, these events need matching transitions:

~~~xml
<view-state id="chooseSlot" view="booking/choose-slot">
    <transition on="back" to="chooseService" />
    <transition on="cancel" to="cancelled" />
    <transition on="continue" to="enterGuest" />
</view-state>
~~~

When the user clicks the **back** link, a request carrying event **back** goes to the active execution. The flow engine finds the matching transition and moves to state **chooseService**.

Key points to remember:

- The event name in `_eventId` must match the transition's `on` attribute.
- Links must use the `flowExecutionUrl` supplied to the current view.
- In HTML, the query parameter separator should be written as `&amp;` for valid markup. The browser will send `&` in the request.
- Never fabricate a guessed execution key or copy a URL from another `view-state`.
- If an event lacks a matching transition, the flow may fail to process the request as intended; check both the event and the flow definition.

Event names should describe user navigation intent or actions, such as **back**, **cancel**, **continue**, or **showDetails**. Avoid generic names like **action1**, which become hard to read and maintain as a flow grows.

## 4. Using flowExecutionUrl for Forms

For user-entered data, forms are usually the right choice. A form sends both input data and an event to the active execution in the same request.

JSP example using Spring form tags:

~~~jsp
<form:form modelAttribute="bookingForm"
           action="${flowExecutionUrl}"
           method="post">

    <label for="guestName">Full Name</label>
    <form:input path="guestName" id="guestName" />

    <label for="guestEmail">Email</label>
    <form:input path="guestEmail" id="guestEmail" />

    <button type="submit" name="_eventId_continue">
        Continue
    </button>

    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form:form>
~~~

The flow definition can handle the corresponding events:

~~~xml
<view-state id="enterGuest" view="booking/enter-guest"
            model="bookingForm">
    <transition on="continue" to="review">
        <evaluate expression="bookingService.validateGuest(bookingForm, messageContext)" />
    </transition>
    <transition on="cancel" to="cancelled" />
</view-state>
~~~

In this example:

- The `action` attribute points to `flowExecutionUrl`, so the form submits back to the running execution.
- `method="post"` is used for data submission.
- Button name `name="_eventId_continue"` tells Web Flow to fire event **continue**.
- The cancel button sends event **cancel** within the same execution.
- The form model is bound per `view-state` configuration; the service validates data before advancing.

Naming submit buttons `_eventId_<eventName>` is Web Flow's form event submission convention. For standard links, use the `_eventId=<eventName>` parameter. Both serve the same purpose in different HTML contexts.

If a form has multiple submit buttons, each can represent a distinct event. Name buttons clearly and ensure the flow definition has matching transitions. For critical data, enforce validation and authorization on the server before performing business logic.

## 5. flowExecutionUrl Across View Technologies

`flowExecutionUrl` is supplied by Web Flow in the view context. The syntax for rendering it depends on the view technology:

| View Technology | Usage Example | Notes |
|---|---|---|
| JSP with EL | `${flowExecutionUrl}` | Common in Spring MVC applications using JSP |
| Thymeleaf | Use view expression to retrieve `flowExecutionUrl` | Follow Thymeleaf's URL expression and escaping rules |
| Other view technologies | Read variable from model/request context exposed by Web Flow | Verify variable access conventions in the corresponding integration |

With JSP, you can use the variable directly in `href` or `action` attributes. If printing the URL inside HTML body content, use the view technology's escaping mechanism. Never manually assemble HTML strings from user input.

JSP example:

~~~jsp
<c:out value="${flowExecutionUrl}" />
~~~

This snippet only prints the escaped URL in page content. To create an event link, place the URL in an `href` attribute and append event parameters properly as shown earlier.

Exact syntax in Thymeleaf or another view engine depends on how the integration exposes context variables. The principle remains identical: obtain the current execution URL from Web Flow's context, then let the view engine handle URL construction and HTML escaping.

## 6. URL Encoding and Additional Parameters

The execution URL typically already contains the parameters Web Flow needs to locate the execution. Therefore, when building links, append only the event or parameters genuinely required. Never parse the URL string to guess internal parameter names or replace execution keys manually.

If an extra parameter must be passed, ensure its value is URL-encoded. For example, an application-controlled **tab** parameter can be appended to the query string following URL rules:

~~~jsp
<a href="${flowExecutionUrl}&amp;_eventId=showDetails&amp;tab=summary">
    View Summary
</a>
~~~

If parameter values are built dynamically from user data, use the view framework's URL builder or encoding API. Never concatenate arbitrary strings directly into URLs, as characters like `&`, `=`, `#`, spaces, or Unicode characters can corrupt query string structure.

For business data such as emails, addresses, payment selections, or profile details, favor form binding and flow models. Do not turn query strings into carriers for full form payloads. URLs appear in browser history, access logs, and monitoring systems; avoid placing sensitive data in them.

Besides URL encoding, remember HTML escaping. Inside HTML attributes, `&` is written as `&amp;`. That is a markup rule; it does not alter the parameter names or values the browser sends to the server.

## 7. Navigation Links vs. State-Changing Operations

GET links generally fit lightweight navigation such as going back, opening an info tab, or switching to a display state. For creating, updating, confirming, or deleting business data, use POST forms and enforce CSRF protection per your Spring Security setup.

Examples:

| Interaction | Appropriate Submission | Reason |
|---|---|---|
| Open details panel in same flow | GET event link if event only navigates | No form payload submitted |
| Go back to previous step | GET event link or form button depending on design | Navigates to another state |
| Submit participant details | POST form | Contains data requiring binding and validation |
| Confirm booking or place order | POST form | Has business impact needing protection and verification |
| Cancel an existing record | POST form with authentication and confirmation | Prevents mutating data via a GET link easily triggered accidentally |

A GET event can still change flow state. Even so, never use GET links to execute unsafe business side effects. Actions such as payments, order creation, or deletions must be protected at both HTTP and business layers.

## 8. flowExecutionUrl and the Execution Lifecycle

`flowExecutionUrl` is valid only within the context of the current execution. While processing a request, Web Flow may save new state and produce a new continuation URL when rendering the next view. Consequently, every view should use the `flowExecutionUrl` it received for that specific render.

Several situations can invalidate an old URL:

- The flow execution has already ended.
- The session holding the execution has expired.
- The user resubmits an old URL after the execution has moved forward to another state.
- The user opens multiple tabs and submits from a page whose execution state is stale.
- The execution is no longer retained by the repository or cannot be restored.

Never persist an execution URL in a database as a long-term business identifier. This URL serves only to continue a specific Web Flow interaction. If a record must be resumed after a session expires, save business data under a durable ID and launch a fresh flow after authenticating the user.

When an execution no longer exists, handle expiration with a clear page or message guiding the user to restart or reload their saved draft. Never expose stack traces or internal execution details to users.

## 9. Common Mistakes When Building Links

| Mistake | Consequence | Fix |
|---|---|---|
| Using the flow launch URL for buttons inside a running execution | May start a new execution and lose current context | Use `flowExecutionUrl` in the view |
| Manually constructing execution keys | Broken URL or points to another execution | Use the URL provided by Web Flow |
| Appending `?` to a URL that already has a query string | Malformed query string | Use `&amp;` in HTML when adding parameters |
| Event name mismatches transition | Flow cannot find desired transition | Match `_eventId` against the `on` attribute |
| Using GET to confirm payment or delete records | Action may trigger unintentionally | Use POST and CSRF protection |
| Concatenating user input directly into URLs | Broken encoding or data leaked in URLs/logs | Use URL builders and form binding |
| Reusing URLs from an old tab | Request may reference a stale execution key | Render and use the latest URL of the current view |
| Treating execution URLs as record IDs | Hard to recover once session expires | Use durable business identifiers |

## 10. Workflow for Creating and Testing Links

When building a `view-state`, follow these steps:

1. Identify the active flow execution and confirm the view is rendered by Web Flow.
2. Use the context-provided `flowExecutionUrl` as the target for forms or event links.
3. For links, append `_eventId`; for forms, use `name="_eventId_<eventName>"` on submit buttons.
4. Cross-check event names with transitions in the flow definition.
5. Use POST for data submission or business state mutations; verify CSRF and access permissions.
6. HTML-escape markup and URL-encode dynamic values.
7. Test stale URLs, expired sessions, multiple tabs, and completed flows.
8. When restarting or recovering records, use the flow launch URL with an authenticated business ID rather than reusing an expired execution URL.

`flowExecutionUrl` connects views to the active flow execution. By using Web Flow's generated URL, sending exact event parameters, and choosing GET or POST based on the nature of the operation, view links continue journeys consistently while preventing bugs caused by manual URL assembly or stale execution keys.
