# Choosing a Redirect Policy When Entering a `view-state`

Spring Web Flow models multi-step web journeys with flows, states, events, transitions, and subflows. Inside a flow, a **view-state** is a pause point where the application displays a screen for the user to read information or enter data. When the flow enters a view-state, Spring Web Flow can redirect the browser to the flow execution URL before rendering the view. The **redirect** attribute lets you choose this policy.

Choosing the right redirect policy helps the application handle forms using the POST-Redirect-GET pattern, reduces the risk of browsers re-submitting data on refresh, and keeps the URL aligned with the current flow state. However, redirecting adds an extra HTTP request and changes the lifecycle of the current request. Therefore, you must understand which data is preserved in the flow, which data exists only for a single request, and which operations could be repeated.

## 1. `view-state` and Redirect Timing

A view-state typically consists of:

- **id**: identifies the state within the flow.
- **view**: the view name to display, such as a JSP or template configured for the application.
- **model**: the data object bound to the view when the state supports input.
- **transition**: the rule for moving to another state when the flow receives an event.
- **redirect**: the policy for redirecting the browser when the flow enters the view-state.

For instance, a booking flow may pass through an input screen, a review screen, and a completion screen. Each view-state is a pause point for user interaction. When the user submits a form, the request delivers an event to the flow; transitions decide the next state. If the next state is a view-state, that state's redirect policy decides how the view is returned to the browser.

It is important to distinguish two things:

1. **Transition** changes the business state of the flow, e.g., from input to review.
2. **Redirect** changes how the browser receives the newly entered state's view, via a redirect response and a follow-up request.

Redirecting does not create transitions on its own, does not decide which events are valid, and does not start a new flow. It controls the HTTP exchange cycle when the flow pauses at a view-state.

## 2. Two Redirect Policies

In Spring Web Flow, a view-state's **redirect** attribute takes a boolean value. In common configurations, the default is **true** when this attribute is omitted. Even so, specifying it explicitly is helpful in flows that need clear intent or across library version migrations.

| Policy | Behavior | Typical impact |
|---|---|---|
| **redirect="true"** | Spring Web Flow returns a redirect response to the flow continuation URL at the current view-state; the browser sends a new request to fetch the view. | Supports POST-Redirect-GET, the URL reflects the paused flow execution, and refreshing usually re-sends GET. |
| **redirect="false"** | The view renders inside the current request without an extra redirect step. | Saves one HTTP round-trip; if the current request is POST, refreshing can re-submit the POST. |

Diagram with redirect enabled:

~~~text
Browser
  |
  | POST: event + form data
  v
Spring Web Flow
  |
  | bind data, validate, process transition
  v
Next view-state
  |
  | HTTP redirect
  v
Browser
  |
  | GET: flow execution URL
  v
Spring Web Flow
  |
  | render view
  v
HTML response
~~~

The flow execution continues within the same journey. Redirecting does not clear flow data or restart the whole process. The URL sent to the browser contains the information required to resume the exact same flow execution.

## 3. Enabling Redirect to Apply POST-Redirect-GET

POST-Redirect-GET (PRG) is a common interaction pattern for forms:

1. The browser submits data via POST.
2. The server processes the data and determines the outcome.
3. The server returns a redirect.
4. The browser sends GET to the specified URL to display the result.

When the user refreshes the result page, the browser normally repeats GET rather than re-submitting the POST containing form data. This lowers the risk of accidental duplicate submissions just from pressing refresh or reopening the result page.

Example booking flow configuration:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="com.example.booking.Booking"/>

    <view-state id="enterDetails"
                view="booking/enterDetails"
                model="booking"
                redirect="true">
        <transition on="submit" to="reviewBooking"/>
    </view-state>

    <view-state id="reviewBooking"
                view="booking/review"
                redirect="true">
        <transition on="confirm" to="complete"/>
        <transition on="edit" to="enterDetails"/>
    </view-state>

    <end-state id="complete"/>
</flow>
~~~

Here, the user enters data in **enterDetails**. When submitting the **submit** event, the flow processes the input and transitions to **reviewBooking**. Because the target view-state has **redirect="true"**, the browser receives a redirect and then issues GET to render the review screen.

A JSP form can send the transition event as follows:

~~~jsp
<form:form method="post" modelAttribute="booking">
    <label for="customerName">Full Name</label>
    <form:input id="customerName" path="customerName"/>

    <label for="email">Email</label>
    <form:input id="email" path="email"/>

    <button type="submit" name="_eventId_submit">Next</button>
</form:form>
~~~

The event name in the form must match the transition's **on** value. Spring Web Flow receives the event, performs binding and validation per flow configuration, and transitions only if the input is valid. Redirect behavior is decided by the view-state the flow enters after the transition.

In flows with multiple consecutive forms, enabling redirect on post-POST result view-states keeps navigation consistent. You can explicitly declare **redirect="true"** on each view-state so readers see the policy right in the flow definition.

## 4. When Should You Disable Redirect?

You can choose **redirect="false"** when you want to render the view within the current request, such as a read-only screen displayed after a GET request or an internal scenario where skipping the extra redirect request is intentionally acceptable.

Example:

~~~xml
<view-state id="showSearchHelp"
            view="search/help"
            redirect="false">
    <transition on="back" to="searchForm"/>
</view-state>
~~~

This example fits when the help screen is entered from a GET request and performs no write operations. If a view-state is entered after handling a POST, think carefully before disabling redirect: refreshing may cause the browser to re-send the POST request and repeat the executed action.

Do not disable redirect just to save one request when the transition just wrote data, created an order, charged money, or sent notifications. In those situations, PRG makes navigation cleaner. Even when direct rendering after POST is unavoidable, business logic still requires duplicate-prevention guards such as unique request keys, status checks, or idempotent handling.

## 5. Data and Scopes Across Redirects

A redirect ends the current HTTP request and causes the browser to send a new one. Consequently, data living only in the current request does not automatically appear in the next request.

Spring Web Flow provides scopes to manage data with appropriate lifetimes:

| Scope | Lifetime and usage |
|---|---|
| **request scope** | Lives only for one HTTP request. Used for temporary data during the current handling pass. Do not rely on it to survive a redirect. |
| **view scope** | Tied to a view-state while the flow stays in that state. Suitable for data serving the current screen. |
| **flow scope** | Lives throughout a single flow execution. Suitable for business data needed across multiple view-states, such as a booking object. |
| **conversation scope** | Can share data between a parent flow and subflows in the same conversation depending on application configuration. Used when related flows exchange data. |
| **session scope** | Lives with the user's HTTP session and can be shared across requests or flows. Store only data that truly needs session-wide visibility. |

For instance, the **booking** object is retained in the flow so the user can enter data in one view-state and review it in the next. Do not put this data only into a request attribute and expect it to survive a redirect.

~~~xml
<var name="booking" class="com.example.booking.Booking"/>

<view-state id="enterDetails"
            view="booking/enterDetails"
            model="booking"
            redirect="true">
    <transition on="submit" to="reviewBooking"/>
</view-state>

<view-state id="reviewBooking"
            view="booking/review"
            redirect="true">
    <transition on="confirm" to="complete"/>
</view-state>
~~~

Variables declared for the flow have a lifetime tied to the flow execution, so data remains available when the browser sends the next request to resume the flow. Data in request scope has no such guarantee.

Redirecting does not automatically wipe view scope or flow scope either. Spring Web Flow persists execution state via its flow execution mechanism. Data stays intact according to its scope lifecycle as long as the application resumes the right flow execution rather than ending or restarting the flow.

## 6. Redirect, Binding, and Validation

When a user submits a form, Spring Web Flow binds the data to the model and runs validation per the flow configuration. If the data is invalid, the flow usually stays in the view-state to display errors and let the user correct input.

Key principles to remember:

- Place models in a scope whose lifetime matches the flow; never depend on request attributes to carry form data across requests.
- Run validation before critical business actions. Never transition to a confirmation state with invalid data.
- Ensure error messages render back on the matching view. Test both happy paths and validation-failure paths.
- Never assume redirecting automatically solves binding or validation errors. Verify actual behavior for your Spring Web Flow version, view-state, and binding configuration.

For example, if the user enters an invalid email, the flow should keep them on the details screen and display errors. Only after fixing the input and re-submitting should the flow transition to the review screen. Redirecting is an HTTP navigation policy; validation rules remain governed by the model, validator, and flow configuration.

## 7. Redirect and Side-Effect Operations

PRG reduces browser POST re-submissions when refreshing result pages, yet it does not guarantee a business operation runs only once. A request can still be re-sent by double-clicks, flaky networks, client retries, or repeated workflow calls.

Operations such as creating orders, reserving inventory, charging payments, sending emails, or calling external services must be protected in the business layer:

- Check current state before executing the operation.
- Use a transaction ID or idempotency key to detect duplicate requests.
- Persist the processing outcome and return the previous result if the same request arrives again.
- Perform writes only in appropriate transitions or actions; avoid non-idempotent writes in view-rendering logic.

In particular, actions attached to entering states or rendering views must be designed carefully. Re-rendering a view can occur when the user navigates back, re-emits an event, or resumes a flow. Display logic should be safe when invoked repeatedly; write operations require dedicated safeguards.

## 8. Common Misconceptions

### Thinking Redirect Starts a New Flow

Redirecting on entering a view-state continues the current flow execution. It does not mean starting a new flow. Data in flow scope continues to be managed by that flow execution.

### Thinking Redirect Replaces Transitions

Redirect only controls how the browser fetches the view after the flow enters a state. Transitions remain responsible for matching events and target states. A redirect cannot replace transition declarations.

### Disabling Redirect While Still Expecting Safe Refreshes

If a view is rendered directly from a POST, refreshing can re-send the POST. Enable redirect for result screens after write operations, or protect business logic with idempotent handling.

### Storing Data in Request Attributes

The new request after a redirect does not carry over request attributes from the previous request. Use flow scope, view scope, or another storage mechanism matching the data's lifetime.

### Assuming Redirect Prevents All Duplicate Requests

Redirect only adjusts the browser's navigation cycle. It does not replace business locks, state checks, or backend idempotency.

### Confusing `view-state` Redirect with Redirecting to an External Website

The **redirect** attribute on a view-state handles resuming the flow at that view-state. If business requirements call for sending the user to an external website, use the navigation mechanism designed for that integration; do not treat a view-state redirect as an arbitrary target URL.

## 9. Testing the Redirect Policy

Test the redirect policy at the integration level, where real requests, responses, and flow states can be observed. A baseline test suite should cover:

1. **Enter view-state with redirect enabled.** Assert the response has a redirect status and a `Location` header pointing to the flow continuation URL.
2. **Follow the redirect.** Send GET to the `Location` URL and assert the expected view renders.
3. **Submit form via POST.** Assert the event is received, binding and validation run, and the transition moves the flow to the target state.
4. **Refresh the result page.** Assert the browser performs a GET and does not repeat write operations on refresh.
5. **Test with redirect disabled.** Assert the view renders within the current request and explicitly evaluate refresh behavior, especially if the initial request was POST.
6. **Check data across multiple states.** Assert flow-scoped data survives into subsequent states and request-scoped data is not misused as persistent state.
7. **Test validation failure.** Assert the user still sees the form and error messages without mistakenly moving to a success state.
8. **Test duplicate event submission.** Assert business operations do not create duplicate records when a request is re-sent.

When testing redirect responses, do not assert only the status code. Follow the `Location` to the next request, because bugs can hide in the flow execution URL, mapping configuration, view resolver, or data missing from the right scope.

## 10. Checklist for Choosing a Policy for a `view-state`

Before setting `redirect`, answer these questions in order:

1. Is the view-state entered after a GET or after processing a POST?
2. Did the handled request perform writes or side effects?
3. Might the user refresh, bookmark, or reopen the result screen?
4. Does the data needed by the next view live in flow scope, view scope, or only the request?
5. Is there a practical reason to render immediately within the current request?

If the view-state is a result screen after handling a POST, normally use **redirect="true"** to apply PRG. If the view-state merely renders a read-only screen after a GET, you may consider **redirect="false"** when avoiding an extra round-trip and navigation behavior is well understood. For screens involving writes, prefer an explicit redirect policy while also guarding business logic against duplicate requests.

## 11. Key Takeaways

The **redirect** attribute of a `view-state` controls how Spring Web Flow returns a view when entering that state. Enabling redirect establishes POST-Redirect-GET so refreshing a result page typically replays GET. Disabling redirect renders the view within the current request and requires care if that request was a POST.

Redirect does not replace transitions, validation, or duplicate-transaction protection. When designing flows, keep data in the appropriate scope, make write operations idempotent, and test the entire cycle from POST event through the follow-up GET request. That way, multi-step journeys integrated with Spring MVC behave reliably as users navigate, refresh, or resume flow sessions.
