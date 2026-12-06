# Redirecting on `view-state` Entry and the Post/Redirect/Get Pattern in Spring Web Flow

In a multi-step journey, users typically submit a form via **POST**, then see the next screen. If the server returns HTML directly in the POST response, refreshing the page can cause the browser to prompt to resubmit the form. For an operation that creates an appointment or submits an order, resubmission can cause confusion or even duplicate data if the service lacks safeguards.

**Post/Redirect/Get (PRG)** solves this navigation problem by having the server process the POST, return a redirect response, and let the browser issue a GET to display the result. In **Spring Web Flow (SWF)**, the `redirect` attribute on a `view-state` can be used to request a redirect when the flow enters that state. This lesson explains how to configure it, how the execution URL participates in PRG, what happens when validation fails, and what tests are needed to ensure the journey preserves data accurately.

This lesson belongs to the **URLs and Navigation** chapter of the **SPRING_WEB_FLOW** module. The module teaches how to model web journeys using **states, events, transitions, and subflows**, while practicing **form binding, validation, scopes/sessions, Spring MVC integration, and error recovery**. PRG is part of URL and navigation design: the flow engine decides the next state, while the redirect decides how the browser receives and opens that screen.

## 1. The Problem with Rendering a POST Response Directly

Suppose a user is on the `contact` view-state, enters information, and clicks **Continue**. The request is sent via POST. If the server processes the transition and returns the `review` HTML directly in that same POST response, the address bar and browser history remain tied to the POST request.

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server / Spring Web Flow

    B->>S: GET /booking
    S-->>B: 200 HTML contact
    B->>S: POST flowExecutionUrl + next + form fields
    S->>S: Bind, validate, transition contact → review
    S-->>B: 200 HTML review (rendered directly from POST)
    Note over B: Refresh may prompt to resubmit POST
    B->>S: Duplicate POST if user confirms
```

Not every POST is equally dangerous, yet browsers may warn **Confirm Form Resubmission** when the user refreshes or navigates back to a page produced from a POST. For operations with side effects, users may not know whether the previous request was already processed.

A common design mistake is treating PRG as “adding a redirect to look nice.” In reality, PRG is a **contract between HTTP methods and how results are displayed**:

- POST is used to submit data or request a state change.
- The server handles binding, validation, and business logic.
- The server returns a redirect to a URL that can be opened with GET.
- The browser sends GET to that URL to view the screen.
- Refreshing the result page repeats the GET rather than resending the previous POST.

## 2. What Is PRG?

PRG stands for **Post / Redirect / Get**:

```mermaid
flowchart LR
    A["POST\nSubmit form"] --> B["Server processing\nBind + validate + transition"]
    B --> C["Redirect response\nLocation: flow execution URL"]
    C --> D["GET\nOpen new state"]
    D --> E["Render view"]
    E --> F["Refresh"]
    F --> D
```

Example along a booking journey:

| Phase | HTTP | Action |
|---|---|---|
| Open form | `GET /booking` | Starts flow and renders `contact` |
| Submit info | `POST <flowExecutionUrl>` | Binds fields, validates, fires `next` event |
| Redirect | `3xx Location: ...` | Server asks browser to open execution URL |
| Render next step | `GET <flowExecutionUrl>` | Resumes execution and displays `review` |
| Refresh | `GET <flowExecutionUrl>` | Re-renders current state from execution |

**PRG does not mean switching to a new flow.** The redirect normally continues **the same flow execution**, now at the new state after the transition. The URL may include an execution key issued by SWF; this key is opaque data and must never be fabricated or hardcoded.

### 2.1. Why is refreshing safer after PRG?

Once the browser follows the redirect and loads the screen via GET, Refresh repeats that GET. It does not automatically resend the POST body used to transition states. That is the main benefit of PRG.

Still, PRG **does not guarantee side effects run only once in every situation**. Users can still click the confirm button twice, open two tabs, or replay an old request. Services require idempotency, unique constraints, or appropriate transactional mechanisms for write operations.

## 3. Redirecting on `view-state` Entry in Spring Web Flow

Spring Web Flow allows configuring the `redirect` attribute on a `view-state`. For example:

```xml
<view-state id="review"
            view="booking/review"
            redirect="true">
    <transition on="back"
                to="contact"
                bind="false"
                validate="false"/>
    <transition on="confirm"
                to="persist"
                bind="false"
                validate="false"/>
</view-state>
```

When the flow **enters** the `review` view-state, `redirect="true"` tells SWF to use a redirect to send the browser to the flow execution URL before rendering the view. Thus, after a POST triggers a transition to `review`, the browser receives a redirect and issues a GET to render the new state.

Points to remember:

- `redirect` is a configuration attribute on a **view-state**.
- It controls how the browser is navigated to the view when the state is entered; it does not replace transitions.
- The transition `on="next" to="review"` remains the flow engine's decision about the next state.
- SWF generates/maintains the execution URL; views should use the URL supplied by the framework.
- Verify actual behavior for your SWF version, URL handler, servlet mapping, and view renderer.

### 3.1. Redirect is not another name for transition

The two concepts answer two different questions:

| Concept | Question | Example |
|---|---|---|
| Transition | Which state does the flow move to on an event? | `next → review` |
| Redirect | How does the browser receive the response to open the view? | POST response → 3xx → GET |
| Flow ID | Which journey definition? | `booking` |
| Execution key | Which specific running instance? | Key issued by SWF |
| View name | Which template is rendered? | `booking/review` |

A transition can succeed and have the view rendered directly in the current response if no matching redirect occurs. Conversely, an HTTP redirect by itself does not decide business logic or which state transition happens.

## 4. Booking Flow Example with PRG

A simple flow consisting of `contact`, `review`, `persist`, and `confirmation`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft"
         class="com.example.booking.BookingDraft"/>

    <view-state id="contact"
                view="booking/contact"
                model="draft">
        <binder>
            <binding property="customerName" required="true"/>
            <binding property="email" required="true"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review"
                view="booking/review"
                model="draft"
                redirect="true">
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="confirm" to="persist"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="persist">
        <evaluate expression="bookingAction.submit(draft)"/>
        <transition on="success" to="confirmation"/>
    </action-state>

    <view-state id="confirmation"
                view="booking/confirmation"
                redirect="true">
        <transition on="finish" to="completed"
                    bind="false" validate="false"/>
    </view-state>

    <end-state id="completed"/>
    <end-state id="cancelled"/>
</flow>
```

This example illustrates the structure and purpose of `redirect="true"`. To run in a project, you need the `BookingDraft` JavaBean, the `bookingAction` bean, view templates, and flow registry/executor/MVC configuration. The `model="draft"` attribute tells each view-state's binder which target object to bind. `bookingAction.submit(draft)` must follow SWF's action contract and return an outcome matching the `success` event. If an action throws an exception, the framework does not automatically turn every exception into a `failure` event; you must design error branches or exception handlers separately.

In the example:

1. The user sends a GET to the entry URL to enter `contact`.
2. POST `next` submits the contact details.
3. If binding and validation succeed, the flow moves to `review`.
4. Because `review` has `redirect="true"`, SWF directs the browser to the execution URL to GET and render review.
5. Upon confirmation, the `persist` action handles saving.
6. The flow moves to `confirmation`; this state also enables redirect to display results via GET.

There is no need to mechanically enable redirect on every state. Choose the view-state entry points where rendering after a POST should follow PRG, then test both success and error paths.

### 4.1. Forms must use `flowExecutionUrl`

A JSP form can use:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form id="contactForm"
           method="post"
           action="${flowExecutionUrl}"
           modelAttribute="draft">

    <label for="customerName">Customer Name</label>
    <form:input id="customerName" path="customerName"/>
    <form:errors path="customerName" cssClass="field-error"/>

    <label for="email">Email</label>
    <form:input id="email" path="email"/>
    <form:errors path="email" cssClass="field-error"/>

    <button type="submit" name="_eventId_next">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form:form>
```

`flowExecutionUrl` is the continuation URL for **the current execution**. It typically contains the path and parameters SWF needs to identify the flow/execution. Never hardcode `/booking?execution=e1s1`, because execution keys are issued by the repository and may change across requests/snapshots.

If the application uses Spring Security, POST forms require a CSRF token according to configuration. If the view does not use JSP, use your template engine's equivalent mechanism to inject the execution URL and event parameters into the form.

## 5. A Complete HTTP PRG Sequence

Observe the following flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant MVC as DispatcherServlet
    participant SWF as FlowExecutor
    participant V as View renderer

    B->>MVC: GET /booking
    MVC->>SWF: Launch booking flow
    SWF->>V: Render contact
    V-->>B: 200 contact + flowExecutionUrl

    B->>MVC: POST flowExecutionUrl + _eventId_next + fields
    MVC->>SWF: Resume execution
    SWF->>SWF: Bind + validate + transition to review
    SWF-->>B: 3xx Location: execution URL

    B->>MVC: GET Location
    MVC->>SWF: Resume current execution
    SWF->>V: Render review
    V-->>B: 200 review

    Note over B: Refresh repeats GET, not the previous POST
```

On the redirect response, check:

- The actual status code (typically a 3xx response depending on the SWF/servlet mechanism in use).
- The `Location` header pointing to a valid execution continuation URL.
- The URL preserving the proper context path/servlet mapping behind any reverse proxy.
- The browser following the redirect with GET per the PRG contract.
- The subsequent GET request using the right session/cookie.
- The rendered content matching the state the flow just transitioned into.

**Do not assume the status is always 303.** Different versions/frameworks and redirect mechanisms can emit different 3xx codes. PRG describes the POST → redirect → GET method sequence; if the application controls HTTP redirects manually, choose appropriate semantics and verify via integration tests rather than guessing from status codes alone.

## 6. Does Validation Failure Automatically Go Through PRG?

This is a case that requires attention. Suppose the user POSTs `email=invalid` in the `contact` state. The binder may transfer the value, the validator detects an error, the `next` transition does not fire, and the flow remains in `contact`.

If the view is rendered directly in the POST response, Refresh may ask to resubmit the POST. The `redirect` attribute on a view-state applies **when the state is entered**; a validation failure keeping the execution in its current state is not necessarily entering a new state. Therefore, do not assume that merely setting `redirect="true"` on every view-state turns every POST response—including validation failures—into PRG.

### 6.1. Handling validation properly

A common design:

1. Keep the current execution active when validation fails.
2. Preserve valid values and field-bound error messages.
3. Re-render the form with errors for the user to fix.
4. Only when transitioning successfully into the target view-state does the configured redirect take place.
5. Test validation failure and success paths separately.

Do not redirect to a brand-new flow just to avoid resubmission; doing so can lose the draft and validation errors.

If the product requires **PRG even when validation fails**, design explicitly to safely store error/input state in the execution or flash mechanism, then redirect to a GET that restores them. This approach depends on how your SWF/view integration persists messages, binding results, and rejected values; test thoroughly. Never coerce invalid values into a typed model (such as `"abc"` into `Integer`) and discard conversion errors.

### 6.2. Back and Cancel should not be blocked by validation

Example:

```xml
<transition on="back"
            to="contact"
            bind="false"
            validate="false"/>

<transition on="cancel"
            to="cancelled"
            bind="false"
            validate="false"/>
```

This configuration allows navigating without forcing the user to complete the current step's fields. If the target state has `redirect="true"`, the browser may be redirected when the flow enters the target state. Verify that previously entered valid data remains preserved in scope as designed.

## 7. Redirecting on `view-state` vs. Redirecting Outside the Application

Not every redirect serves the same purpose.

| Type | Example | Controlled by |
|---|---|---|
| Redirect on view-state entry | POST `next` → redirect → GET `review` | `view-state` `redirect` attribute and SWF |
| Redirect on flow completion | Moving to a result page or another entry point | Appropriate end-state/handler/application navigation config |
| Redirect to external URL | Sending user to an external payment gateway | External integration logic and safe redirect mechanism |
| Internal transition | `contact → review` | Flow definition; not necessarily an HTTP redirect |
| Redirect by Spring Security | Unauthenticated → login page | Security filter/entry point |

**Redirecting on view-state entry does not automatically mean redirecting to another website.** Normally it is a redirect within the flow execution context so the browser opens the corresponding view-state.

When integrating payment gateways or external systems, design callback/return URLs, verify signatures or transaction states, and protect against spoofing. Never treat `redirect="true"` as a mechanism to protect target URLs or verify transactions.

### 7.1. Avoiding open redirects

Never take arbitrary target URLs from requests, for example:

```text
/booking?returnUrl=https://attacker.example
```

and redirect directly without checking. If the application needs `returnUrl`, restrict it to an allowlist or clearly defined internal URLs. Flow IDs and execution keys are also not proof that a user is authorized to perform a business action.

## 8. Browser History When Using PRG

PRG makes browser history more predictable:

- After a successful POST, the browser follows a redirect to GET.
- The current entry in history is the GET result.
- Refresh repeats the GET.
- Back may return to the previous GET or previous snapshot URL, depending on how the flow and repository manage execution history.

However, **the browser Back button is not synonymous with the `back` event in a flow**. The `back` event is an explicitly defined transition in XML. Browser Back is a tab URL history navigation action. If the user returns to an older execution URL, SWF handles it according to snapshot/repository policies and whether the state still exists.

A good navigation strategy usually provides a UI “Back” button that fires the `back` event, while still handling browser Back safely.

### 8.1. Avoiding redirect loops

A redirect loop can occur when:

- The generated redirect URL points to an endpoint that is incorrectly rewritten.
- A custom `FlowUrlHandler` generates a URL not recognized by `FlowHandlerMapping`.
- A reverse proxy adds/strips the context path inconsistently.
- A controller redirects back to the entry URL while the request is still handled as a fresh launch.
- Custom redirect configuration repeats without a stopping condition.

When encountering consecutive 3xx responses, inspect the `Location` chain in the Network tab or HTTP trace rather than looking only at the final failed page.

## 9. Execution URL and Session Must Survive the Redirect

A redirect is only useful if the subsequent GET request resumes the right execution. SWF issues the execution URL so views can continue the flow; the application must preserve that URL across form actions and redirect responses.

Illustrative example:

```text
POST /booking?execution=<key-A>
    ↓
302 Location: /booking?execution=<key-B>
    ↓
GET /booking?execution=<key-B>
```

`key-A` and `key-B` are placeholder labels; there is **no guarantee** every repository/version changes keys in this exact pattern on every request. Treat execution keys as opaque and always use the new URL generated by SWF.

Points to check:

1. Form actions are rendered from `flowExecutionUrl`.
2. Redirect responses contain a valid `Location`.
3. The browser keeps the session cookie when following the redirect with GET.
4. Reverse proxies preserve the configured scheme/host/context path.
5. The subsequent GET request resumes the expected execution rather than launching a new flow.
6. When the session expires or an old key becomes invalid, the application responds clearly.

Do not dump shared drafts into `sessionScope` just to “make sure data survives a redirect.” Redirecting within the same execution already resumes the flow; per-journey data belongs in an appropriate scope such as `flowScope`.

## 10. PRG Does Not Replace Idempotency and Transactions

PRG reduces the chance of users refreshing and accidentally resending a POST, but it is not an exactly-once mechanism.

For instance, a user clicks **Confirm** twice on a slow network:

1. Two POSTs may be sent closely together.
2. One request may have written to the database before the browser received a response.
3. The user retries or opens another tab and confirms again.
4. Two different executions could create two records if the service has no constraints.

For operations with side effects, combine:

- Server-managed **idempotency keys** or request identifiers.
- Appropriate database unique constraints.
- Transactions and business conflict handling.
- Authorization and current-state checks before writing.
- Making the confirmation page read-only on saved results rather than re-running writes.

Example service contract:

```java
public interface BookingService {
    BookingResult submit(
        BookingDraft draft,
        String idempotencyKey
    );
}
```

This is an illustrative signature. The application must manage idempotency keys per user and business request, store outcomes so repeated requests receive the same result, and not treat SWF's execution key as a default idempotency key.

### 10.1. Redirect only after the business outcome is known

Do not redirect to a “Booking Confirmed” page right after receiving a POST if the service has not confirmed the write succeeded. If saving fails, the flow must route to an error view-state or return to an appropriate step with a safe message.

A flow action can return clear `success` or `failure` outcomes; flow transitions handle each outcome. Design the action contract to match your SWF version and project exception handling. **Never catch every exception and return success just to avoid browser resubmission.**

## 11. Messages and Data After Redirect

A screen after a redirect needs to know what to display:

- Data bound and stored in flow scope.
- Business IDs/results returned by the service.
- Short-lived messages stored in an appropriate mechanism.
- Information that must not leak into URLs or logs.

If using `MessageContext`, `MessageBuilder`, or flash scope, test the actual lifecycle of messages across redirects in your SWF version. Do not assume every message type or conversion error survives arbitrary custom redirects.

For example, success messages can use message codes:

```properties
booking.submit.success=Your booking request has been recorded.
booking.submit.failure=Unable to submit your request yet. Please try again.
```

The confirmation page can display the saved booking reference. If a redirect loses messages due to wrong scope design, fix where messages are stored/read or rely on durable business results; never append message text into URL query strings if it contains sensitive data.

### 11.1. Validation errors differ from post-action success messages

Validation errors tied to fields like `email` or `requestedDate` usually need to be shown directly on the form. Success messages after saving may appear on the confirmation page. These two message types have different purposes and lifecycles.

If the flow stays on the same view-state because validation failed, check:

- Are the values the user just entered preserved?
- Do binding/validation errors match the right property paths?
- Can the view renderer read the errors?
- Does Refresh resend the POST in the failure case?
- Is a separate PRG strategy needed for invalid input?

## 12. AJAX and Redirects

With full-page form submissions, browsers handle HTTP redirects as document navigations. With AJAX/fetch, redirects may be followed per XHR/fetch rules yet **do not necessarily replace page content with the desired UX**.

For example, a fetch request receives a redirect and follows it to a GET receiving the HTML of a new view, yet JavaScript has to handle that response. If the application uses SWF partial rendering or fragment updates, a full-page redirect may not fit the client contract.

Therefore:

- Do not blindly apply `redirect="true"` to every state using AJAX fragments without testing.
- Distinguish full-page navigation redirects from fragment rendering.
- Define how the client handles status, `Location`, and body.
- If page navigation is required, use an explicit client-side navigation mechanism based on a validated response.
- Never let AJAX treat an HTML login page or 403 error as a successful fragment payload.

## 13. Testing PRG Through Spring MVC

Flow execution tests verify states/transitions, but proving PRG requires testing **HTTP methods and redirect responses**.

### 13.1. Testing the POST → redirect → GET sequence

A `MockMvc` test can be structured as follows:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BookingPrgIT {

    @Autowired
    MockMvc mvc;

    @Test
    void nextRedirectsToReviewAndRefreshUsesGet()
            throws Exception {

        MvcResult start = mvc.perform(get("/booking"))
                .andReturn();

        MockHttpSession session = (MockHttpSession)
                start.getRequest().getSession(false);

        String action = extractFlowExecutionUrl(start);

        MvcResult post = mvc.perform(
                post(action)
                    .session(session)
                    .with(csrf())
                    .param("_eventId_next", "")
                    .param("customerName", "An")
                    .param("email", "an@example.test"))
                .andReturn();

        assertThat(post.getResponse().getStatus())
                .isBetween(300, 399);

        String location = post.getResponse().getHeader("Location");
        assertThat(location).isNotBlank();

        MvcResult getReview = mvc.perform(
                get(location).session(session))
                .andExpect(status().isOk())
                .andReturn();

        assertThat(getReview.getResponse().getContentAsString())
                .contains("an@example.test");
    }

    // extractFlowExecutionUrl must read the action URL from the actual view.
}
```

This is an **illustrative test skeleton**; you must supply imports, helpers, views, security, and SWF configuration for your project. `extractFlowExecutionUrl` must read the action URL rendered by SWF; never hardcode an execution key. If redirect responses are configured through another mechanism, status assertions should follow the real contract instead of locking to a single 3xx code.

With JSP, `MockMvc` may only simulate forwarding to a JSP without rendering full HTML. When you need to extract form actions from real rendered JSP HTML, use an embedded servlet container or an equivalent rendering test environment.

### 13.2. Verifying Refresh does not resend POST

After following the redirect and receiving the GET review page:

1. Verify the request method was GET.
2. Call that exact GET URL again to simulate Refresh.
3. Verify the response still displays review.
4. Verify the service was not called again just from GET/Refresh.

Do not check only the address bar URL; observe actual requests in tests or the Network tab.

### 13.3. Testing validation failure separately

Submit an invalid email or omit a required field:

- The flow stays at `contact`.
- Errors are attached to the right fields.
- Other valid inputs are preserved.
- Verify whether the response redirects or renders directly per actual configuration.
- Refresh behavior in this scenario must be understood and controlled according to the chosen policy.

This test avoids the false conclusion that `redirect="true"` guarantees every POST ends in a GET.

### 13.4. Testing against duplicate saves

Use a fake/mock service with a call counter or a test database:

- POST confirm once.
- Follow the redirect to confirmation.
- Refresh the confirmation page multiple times.
- Verify the record count and write invocation count do not increase.
- Replay a confirm request in a simulated retry scenario and verify idempotency.

This is a **business and persistence** test that cannot be replaced by asserting “response is 302.”

## 14. Diagnosing When Redirects Do Not Work

| Symptom | Possible cause | How to check |
|---|---|---|
| POST returns 200 and renders new view | Target state does not enable redirect or config is not applied | Check `redirect` on target view-state and SWF version |
| POST returns 3xx but browser lands on wrong URL | URL handler/context path/proxy rewrite | Inspect `Location` header and subsequent request |
| Redirect loop | Generated URL not recognized by mapping or custom redirect loops | Trace `Location` chain and selected handler |
| GET after redirect cannot find execution | Invalid key/session or repository failed to restore | Check session cookie, key, and repository |
| Validation fails yet resubmit warning still appears | Transition did not occur; view rendered from POST | Test invalid-input path separately |
| Confirmation page appears yet data not saved | Redirected before service completed or wrong outcome | Check action result/transaction |
| Refreshing confirmation creates duplicate record | Result page still performs side effects | Separate POST command and GET result; add idempotency |
| AJAX receives HTML yet page does not update | Client failed to process response/redirect | Check fetch/XHR and fragment contract |

### 14.1. Inspecting the Network tab

When debugging in the browser:

1. Open Developer Tools → Network.
2. Enable Preserve log to keep requests across redirects.
3. Submit the form.
4. Observe the POST, status, `Location`, and the following GET.
5. Verify the new URL still belongs to the right flow/execution.
6. Check cookies/session and CSRF if requests are blocked.

Do not share screenshots or HAR files containing cookies, authorization headers, CSRF tokens, execution keys, or personal data without redacting them first.

### 14.2. Checking server-side logs

You can raise log levels in development:

```properties
logging.level.org.springframework.web.servlet=DEBUG
logging.level.org.springframework.webflow=DEBUG
```

Use logs to distinguish:

- Did MVC receive the request and select `FlowHandler`?
- Is the flow executor launching or resuming an execution?
- Which event was fired?
- Which state was entered?
- Which view was rendered?
- Which mechanism generated the redirect URL?

Only enable TRACE when needed and within safe limits. Never write raw cookies, execution keys, sensitive form data, or credentials to production logs.

## 15. Practice Exercise: PRG for an Order Flow

Create an `order` flow containing:

```text
contact → quantity → review → persist → confirmation
```

**Requirements:**

1. At `contact`, the user enters full name/email.
2. A successful `next` POST transitions to `quantity`.
3. Configure redirect on appropriate target view-states so the browser receives GET after transitions.
4. At `quantity`, submit quantity and pickup date; test both conversion failures and validation failures.
5. Only when data is valid does it advance to `review`.
6. POST `confirm` invokes the service to save the order; only a success outcome enters `confirmation`.
7. Configure confirmation to display via GET; Refresh does not resend POST.
8. A `back` button fires a flow event and is not unexpectedly blocked by validation at the current step.
9. Use the flow execution URL generated by SWF; never assemble execution keys manually.
10. Add idempotency to the write operation so two confirm POSTs do not create two orders.
11. Write an HTTP integration test checking 3xx responses, `Location`, GET after redirect, and Refresh.
12. Write a validation failure test to verify response behavior, error messages, and preserved inputs.

### Self-check questions

**1. Does `redirect="true"` on a view-state transition states by itself?** No. Transitions decide states; redirects decide how the browser is navigated when a view-state is entered.

**2. Why should a successful POST be followed by a GET?** So refreshing the result page repeats the GET instead of asking the browser to resubmit the POST.

**3. Can you hardcode `execution=e1s1` in a form?** No. URLs and keys are issued by SWF for the current execution.

**4. Does validation failure always go through PRG automatically?** You cannot assume that. If the flow remains in the current state, it may render the view directly from the POST; test and design separately if you want invalid paths to redirect too.

**5. Does PRG prevent users from clicking Confirm twice?** No. You need idempotency, transactions, and appropriate data constraints.

**6. Is browser Back equivalent to a `back` event?** No. One is browser URL history navigation; the other is a transition defined in the flow.

**7. Why does AJAX need separate testing?** Because full-page redirects and fragment responses may be handled differently on the client.

## 16. Checklist Before Introducing PRG into a Flow

- [ ] Identified which POSTs should transition to GET before displaying results.
- [ ] Transitions remain responsible for deciding the next state.
- [ ] `redirect="true"` is placed on the exact view-states that should redirect on entry.
- [ ] Forms use `flowExecutionUrl` of the current execution.
- [ ] Redirect responses have a valid `Location` and the subsequent GET resumes the exact execution.
- [ ] Session, context path, servlet mapping, and proxy do not drop the execution URL.
- [ ] Validation failures are tested separately; errors and entered values are preserved.
- [ ] Back/Cancel work via flow events/transitions.
- [ ] Confirmation only reads results; it does not re-run side effects on Refresh.
- [ ] Services have idempotency/transactions/constraints appropriate for writes.
- [ ] HTTP integration tests verify methods, 3xx, `Location`, and GET after redirect.
- [ ] AJAX/fragment views are tested separately if used by the application.
- [ ] No hardcoded execution keys, and no tokens/sessions logged.

**Key takeaway:** `redirect="true"` instructs Spring Web Flow to redirect the browser when entering a **view-state**; PRG creates the **POST → redirect → GET** sequence so refreshing the result page does not resend the previous POST. The flow engine still manages states and events, while the execution URL lets the browser continue the exact running instance. Test success paths, validation failures, Back/Refresh, and duplicate saves; PRG improves navigation, but idempotency and transactions still belong in the business layer.
