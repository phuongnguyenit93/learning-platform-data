# Distinguishing Flow Execution Redirect, Flow Redirect, and `externalRedirect` in Spring Web Flow

When a booking journey ends or advances, the application may need to re-display the current step after handling a POST, move the user to a payment flow, or send them back to a booking list page in Spring MVC. All three scenarios may look like a browser navigation, yet **their targets and flow lifecycles differ**.

Spring Web Flow (SWF) has three mechanisms to distinguish:

- **Flow execution redirect**: redirects to the URL of **the running execution**, typically to perform POST-REDIRECT-GET after the flow handles an event.
- **Flow redirect** (`flowRedirect:`): ends the current flow and launches **another flow definition** with a new execution, optionally passing inputs.
- **External redirect** (`externalRedirect:`): sends the browser to a URI of a resource outside the flow, such as a Spring MVC controller, another page in the application, or an external website.

This lesson belongs to the **URLs and Navigation** chapter of the `SPRING_WEB_FLOW` module. We will see how each mechanism works, when to pick each one, how to declare them in flow XML, how to pass data across redirects, how Spring MVC integrates with them, and how to test to avoid losing executions or leaking data.

## 1. Quick Comparison of the Three Mechanisms

| Mechanism | Navigation target | Current flow | Execution at target |
|---|---|---|---|
| **Flow execution redirect** | Continuation URL of current execution, with flow execution key | Remains active | Resumes the same execution |
| **Flow redirect** (`flowRedirect:`) | Launch URL for another flow ID | Ends at the end-state emitting the redirect | Creates a new execution for the target flow |
| **External redirect** (`externalRedirect:`) | URI of a resource outside the flow | If used at an end-state, the flow ends | Does not automatically create a new Web Flow execution |

You can remember them with three questions:

1. **Are we still in the same journey?** Choose flow execution redirect.
2. **Do we want to move to a different Web Flow journey?** Choose `flowRedirect:`.
3. **Do we want to leave Web Flow for a controller, web page, or another system?** Choose `externalRedirect:`.

~~~mermaid
flowchart TD
    A["Flow handles a request/event"] --> B{"What is the next target?"}
    B -->|"Continue same execution"| C["Flow execution redirect"]
    C --> D["URL containing execution key"]
    D --> E["Same flow execution is resumed"]
    B -->|"Launch another flow"| F["flowRedirect:targetFlow"]
    F --> G["Current flow ends"]
    G --> H["New execution created for targetFlow"]
    B -->|"Leave Web Flow"| I["externalRedirect:URI"]
    I --> J["Browser goes to target resource"]
~~~

All three can produce an HTTP redirect response at the web layer, but **they do not share the same flow semantics**. Do not see the browser URL change and assume every redirect preserves the same state.

## 2. Flow Execution Redirect: Resuming the Exact Running Execution

Flow execution redirect is SWF's default mechanism when a flow reaches a view-state and needs to render a view. After processing the request/event, the framework redirects the browser to **the current execution's dedicated URL**, then renders the view on the next request. This is the **POST-REDIRECT-GET (PRG)** pattern.

Example flow:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="enterDetails" view="booking/details">
        <transition on="review" to="reviewBooking" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="complete" />
    </view-state>

    <end-state id="complete" />
</flow>
~~~

When the user submits the form in `enterDetails`:

1. The browser sends a POST with event `review`.
2. SWF processes the event and transitions to `reviewBooking`.
3. SWF instructs the client to redirect to the current execution URL.
4. The browser sends a GET to that URL.
5. SWF restores **the same flow execution** and renders `booking/review`.

Request sequence diagram:

~~~mermaid
sequenceDiagram
    participant Browser as Browser
    participant MVC as Spring MVC / FlowHandlerAdapter
    participant Executor as FlowExecutor
    participant Repo as FlowExecutionRepository
    Browser->>MVC: POST event=review + execution key
    MVC->>Executor: Resume execution
    Executor->>Repo: Restore execution
    Repo-->>Executor: Current state and flow scope
    Executor->>Executor: Transition to reviewBooking
    Executor-->>MVC: Request flow execution redirect
    MVC-->>Browser: Redirect to execution URL
    Browser->>MVC: GET execution URL
    MVC->>Executor: Resume same execution
    Executor-->>MVC: Render review view
    MVC-->>Browser: HTML review
~~~

### 2.1. `flowExecutionUrl` in views

SWF supplies the EL variable `flowExecutionUrl` so views can build URLs that continue the current execution. JSP example:

~~~jsp
<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_review">Review</button>
</form>
~~~

Or a link that fires an event:

~~~jsp
<a href="${flowExecutionUrl}&_eventId=back">Back</a>
~~~

In JSP, the `flowExecutionUrl` EL expression is provided by Web Flow for the current execution URL. This URL contains the information SWF needs to locate the right execution/snapshot. Use the URL supplied by the framework rather than assembling flow IDs manually or guessing execution keys.

### 2.2. Why is flow execution redirect useful?

- **Avoids resending POST on Refresh:** after the POST, the browser has already been redirected to a GET to render the view.
- **Reduces form resubmission warnings:** Refresh typically reloads the GET view instead of asking the user whether to resubmit the POST.
- **Supports Back/Forward:** the execution URL identifies the flow's continuation point; the repository can use snapshots to restore the corresponding state.
- **Preserves flow scope:** the current execution's data is kept across requests per the repository mechanism.

PRG reduces the chance of users accidentally resubmitting forms on refresh, yet **it does not replace idempotency**. Two identical POSTs can still be sent concurrently or retried due to network issues; payment/order actions still need duplicate protection in services and the database.

### 2.3. Redirecting while remaining in the same view-state

SWF can also redirect after a request where the flow stays in the same view-state, such as validation failures or pagination. For standard HTTP requests, this prevents Refresh/Back from replaying the POST. In Ajax requests, redirect behavior may differ to avoid reloading the entire page.

If a flow is embedded inside a page region and updated via Ajax, it can be launched in embedded mode using input `mode=embedded`:

~~~text
/booking?mode=embedded
~~~

In this mode, SWF does not perform the default top-level flow execution redirect for Ajax requests. The client needs to use Ajax and update only the relevant UI fragment. This option is meant for embedded flows; do not enable it merely to bypass PRG on a regular form.

## 3. Flow Redirect: Ending the Current Flow and Launching Another

`flowRedirect:` is a view selector used to instruct the browser to navigate to **another flow definition**. This is chained navigation: the current flow finishes one part of the work, and the next flow starts an independent execution.

Example: after confirming booking details, the `booking` flow transitions to the `payment` flow for checkout:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="com.example.booking.BookingDraft" />

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="bookingComplete" />
    </view-state>

    <end-state id="bookingComplete"
               view="flowRedirect:payment?bookingId=#{flowScope.booking.id}" />
</flow>
~~~

The target `payment` flow declares the corresponding input:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="bookingId" type="long" required="true" />

    <on-start>
        <evaluate expression="paymentService.createForBooking(bookingId)"
                  result="flowScope.payment" />
    </on-start>

    <view-state id="enterPayment" view="payment/enter" />
</flow>
~~~

In the example:

- The `booking` flow ends at end-state `bookingComplete`.
- `flowRedirect:payment` specifies the target flow ID as `payment`.
- `bookingId=#{flowScope.booking.id}` passes the data needed to launch the target flow.
- The `payment` flow receives that value via input `bookingId` and builds its own state in the new execution's flow scope.

A flow redirect does not continue the `booking` flow in another state. It creates a **new execution** for the `payment` flow; data is not automatically shared as though the two flows were one. Pass only necessary inputs or persist durable business data in a service/database.

### 3.1. Passing inputs to the target flow

Query values in a flow launch URL can be treated as flow inputs under Spring MVC `FlowHandlerAdapter`'s default mechanism. The target flow should declare inputs explicitly:

~~~xml
<input name="bookingId" type="long" required="true" />
~~~

If using a custom `FlowHandler` or custom `createExecutionInputMap(...)`, how inputs are extracted may change. Therefore, verify the input contract in both the target flow and the `FlowHandler` in use.

Do not place large objects into query strings. URLs can appear in browser history, access logs, proxy logs, and referrers. For sensitive data or rich objects, pass only a non-secret ID, then have the target flow load the data from a service and verify ownership.

### 3.2. When to use flow redirect?

- Finishing an information wizard and moving to a payment wizard.
- Completing registration and launching a follow-up verification flow.
- Transitioning from one top-level flow to another independent journey.
- Starting a new conversation with well-defined inputs.

If the goal is simply to invoke a subflow and return to the parent flow, consider `subflow-state` with input/output mappings. A subflow runs inside the same flow execution stack and returns an outcome to the parent; `flowRedirect:` launches an independent flow via a browser redirect.

## 4. External Redirect: Leaving the Flow for Another URI

`externalRedirect:` instructs SWF to redirect the browser to a URI resource outside the current flow. “External” here means **outside the flow's control**, not necessarily another website. The target can be a Spring MVC controller in the same application, a servlet resource, another path, or an external website.

Example where a flow finishes and sends the user to the application's booking summary page:

~~~xml
<end-state id="bookingComplete"
           view="externalRedirect:contextRelative:/booking/summary?bookingId=#{flowScope.booking.id}" />
~~~

Supported URI forms include:

| Prefix / URI | Meaning | Example |
|---|---|---|
| `servletRelative:` | Relative to current servlet mapping | `externalRedirect:servletRelative:/summary` |
| `contextRelative:` | Relative to web application context path | `externalRedirect:contextRelative:/booking/summary` |
| `serverRelative:` | Relative to server root | `externalRedirect:serverRelative:/help` |
| `http://` or `https://` | Full URI | `externalRedirect:https://example.org/terms` |

Example redirecting to another website:

~~~xml
<end-state id="termsAccepted"
           view="externalRedirect:https://example.org/terms" />
~~~

`externalRedirect:` can be used on a `view-state` or an `end-state`. When the user has completed the flow and no further execution continuation is needed, place the redirect on an `end-state` to terminate the flow cleanly.

### 4.1. External redirect to a Spring MVC controller

A common use case is finishing business processing in a flow and redirecting to a controller that renders a summary page:

~~~xml
<end-state id="completed"
           view="externalRedirect:contextRelative:/orders/summary?orderId=#{flowScope.order.id}">
    <output name="orderId" value="flowScope.order.id" />
</end-state>
~~~

If you want the controller to read flow output from Spring MVC flash scope, Spring Web Flow 2.4+ supports `saveOutputToFlashScopeOnRedirect` on `FlowHandlerAdapter`:

~~~xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
    <property name="saveOutputToFlashScopeOnRedirect" value="true" />
</bean>
~~~

When enabled, flow outputs can be placed into MVC flash scope before an internal redirect so the target controller can read them on the next request. Enable this only when the controller genuinely needs outputs; avoid passing sensitive data in query strings when flash scope is a better fit.

### 4.2. External redirect is not a security mechanism

If the target URL is built from user input, never interpolate `requestParameters.nextUrl` directly into `externalRedirect:`. A client-controlled URL can send users to a malicious site (open redirect).

Use an allowlist of permitted destinations or a server-validated selection code, and let the service build a valid URI. Never put passwords, session IDs, access tokens, or sensitive personal information in query strings.

## 5. Placing All Three Redirect Types Side by Side in One Journey

A booking example with three needs:

1. After POSTing details, show the review screen of the same flow.
2. After completing review, move to an independent payment flow.
3. After payment succeeds, leave the flow for an MVC receipt page.

~~~mermaid
flowchart TD
    A["booking: enterDetails"] -->|"POST review"| B["Flow execution redirect"]
    B --> C["booking: reviewBooking (same execution)"]
    C -->|"confirm"| D["booking: bookingComplete"]
    D -->|"flowRedirect:payment"| E["New payment execution"]
    E --> F["payment: enterPayment"]
    F -->|"payment success"| G["payment: completed"]
    G -->|"externalRedirect:/orders/receipt"| H["MVC receipt controller"]
~~~

| Scenario | What to use | Reason |
|---|---|---|
| After form POST, render next view of current flow | Flow execution redirect | PRG and preserves execution |
| Validation error yet staying in same view-state | Default flow execution redirect (for normal requests) | Refresh does not resend POST |
| Booking finishes and starts payment | `flowRedirect:` | Target flow gets its own execution |
| Flow finishes and renders MVC summary page | `externalRedirect:` | Leaves Web Flow for a controller |
| Flow finishes and redirects to terms website | `externalRedirect:` with HTTPS | Target is an external resource outside the flow |
| Simply invoke a subflow and return to parent | `subflow-state` | No redirect creating a new execution needed |

## 6. Redirects and `FlowHandler`: Another Extension Point

Beyond view selectors inside flow definitions, Spring MVC integration also allows implementing `FlowHandler` to handle outcomes when a flow ends.

A `FlowHandler` can override `handleExecutionOutcome(...)` to pick the target URL based on the outcome:

~~~java
public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("bookingConfirmed".equals(outcome.getId())) {
            return "contextRelative:/booking/summary";
        }
        return "contextRelative:/hotels";
    }
}
~~~

This handles post-flow navigation at the MVC integration layer instead of hardcoding specific URLs into flow XML. The handler bean is registered under a name matching the flow ID it handles.

| Approach | Where is target URL decided? | Best suited when |
|---|---|---|
| `externalRedirect:` | Flow definition, usually at end-state | URL is part of the flow's behavior |
| `FlowHandler.handleExecutionOutcome(...)` | Java `FlowHandler` in Spring MVC | You want outcome → controller route mapping in MVC layer |
| `flowRedirect:` | Flow definition naming target flow ID | You want to launch another flow |
| Flow execution redirect | SWF's default pause/render mechanism | You want to resume the same execution |

There is no need to write a custom `FlowHandler` just to change a static URL if `externalRedirect:` already expresses the behavior clearly. Conversely, if multiple outcomes need to route to different controllers or URLs depend on MVC logic, `FlowHandler` is the right extension point.

## 7. Controlling Redirects in Special Cases

### 7.1. Embedded mode and Ajax

When a flow is embedded inside a larger page, a full-page redirect after every Ajax event can break the surrounding layout. You can launch the flow with input `mode=embedded` and use Ajax partial rendering. This mode affects flow execution redirects in Ajax requests; it does not turn `flowRedirect:` or `externalRedirect:` into fragment updates.

### 7.2. Redirecting while in the same view-state

In some environments, especially certain JSF integrations, redirecting when the flow remains in the same view-state may be undesirable. The flow executor lets you tune `redirect-in-same-state`:

~~~xml
<webflow:flow-executor id="flowExecutor">
    <webflow:flow-execution-attributes>
        <webflow:redirect-in-same-state value="false" />
    </webflow:flow-execution-attributes>
</webflow:flow-executor>
~~~

This is a special setting; by default, redirecting in the same state helps with PRG and Back/Refresh behavior. Change it only after identifying a specific issue in your view technology or Ajax integration.

### 7.3. Redirecting does not mean persisting data

A redirect only determines where the browser is navigated. By itself, it does not:

- Commit or roll back business transactions.
- Persist variables in flow scope into durable storage.
- Verify the user has permission to access the target flow.
- Guarantee a request is processed only once.

Perform writes inside transactional services/actions, check permissions before passing data, and use idempotency/concurrency control for sensitive operations.

## 8. Security and Data Passed Across Redirects

URLs commonly appear in browser history, access logs, proxy logs, and may be sent in HTTP referrers depending on browser policies. Therefore:

- Pass only non-secret reference IDs via `flowRedirect:` or `externalRedirect:`.
- Never place session identifiers, auth tokens, passwords, or payment details in query strings.
- The target flow must verify access permissions for the received ID; knowing a `bookingId` does not mean the user owns the booking.
- External redirects to external domains require an allowlist; never trust arbitrary URLs from requests.
- Use HTTPS when navigating over public networks.
- When data is large or sensitive, store it in a server-side service/database and pass a short reference code.

In particular, `flowRedirect:` creates a new execution, so the target flow needs a clear input contract. Never rely on the previous flow leaving objects in `flowScope`; that scope belonged to a different execution.

## 9. Testing the Three Redirect Types

Flow tests should check **the requested redirect type**, whether the flow execution ended or remained active, and the target flow ID/inputs. Do not merely assert that no exception occurred.

`MockExternalContext` in SWF test support provides inspection methods for observing redirects, such as:

- `getFlowExecutionRedirectRequested()`
- `getFlowDefinitionRedirectRequested()`
- `getFlowRedirectFlowId()`
- `getFlowRedirectFlowInput()`
- `getExternalRedirectRequested()`
- `getExternalRedirectUrl()`

Example testing flow redirect with SWF test support:

~~~java
public void testRedirectsToPaymentFlow() {
    MockExternalContext context = new MockExternalContext();

    startFlow(context);
    assertCurrentStateEquals("reviewBooking");

    context.setEventId("confirm");
    resumeFlow(context);

    assertTrue(context.getFlowDefinitionRedirectRequested());
    assertEquals("payment", context.getFlowRedirectFlowId());
    assertEquals(
        Long.valueOf(42L),
        context.getFlowRedirectFlowInput().get("bookingId"));
}
~~~

The example assumes the test fixture provides a booking with ID `42` and the flow ends at an end-state with `view="flowRedirect:payment?bookingId=..."`. Verify exact API and package names against your SWF/test support version.

An external redirect test can inspect the requested URL:

~~~java
public void testRedirectsToReceiptController() {
    MockExternalContext context = new MockExternalContext();

    startFlow(context);
    context.setEventId("finish");
    resumeFlow(context);

    assertTrue(context.getExternalRedirectRequested());
    assertTrue(
        context.getExternalRedirectUrl().contains("/orders/receipt"));
}
~~~

For flow execution redirects, you can check `getFlowExecutionRedirectRequested()` on the mock context after the flow pauses at a view-state. Verify real URLs via Spring MVC integration tests because flow unit tests do not run servlet redirects, URL rewriting, context paths, or filter chains like a real container.

### 9.1. Minimum test matrix

| Test case | What to verify |
|---|---|
| Entering view-state after flow start | Flow execution redirect occurs per default config |
| POST event to next view-state | Redirect continues same flow ID/execution |
| Validation error staying in view-state | Same-state redirect per configured policy |
| End-state using `flowRedirect:` | Flow definition redirect occurs with exact target flow ID |
| Flow redirect with query input | Target flow receives exact input attribute |
| End-state using `externalRedirect:` | External redirect occurs and URI resolves properly |
| External redirect with `contextRelative:` | Target URI includes matching context path in MVC integration |
| Event ending flow | Old execution ends with exact outcome |
| Passing someone else's ID to target flow | Service rejects unauthorized access |
| Redirect URL not in allowlist | Request rejected or routed safely |
| Ajax in embedded mode | No unintended full-page navigation |

### 9.2. Unit tests do not replace HTTP integration tests

Mock contexts can verify which redirect type a flow requested, but cannot prove that:

- `FlowHandlerAdapter` sends the redirect response with proper status/headers.
- `FlowUrlHandler` builds the right URL under custom context paths or servlet mappings.
- `FlowHandlerMapping` selects the right flow ID.
- Cookies/sessions and the execution repository restore properly across multiple HTTP requests.
- The Spring Security filter chain, CSRF, and external host allowlist work properly.

Use `MockMvc` or servlet integration tests for those boundaries. For flow redirects and external redirects, verify the final evaluated URL after expressions resolve, not just the XML template string.

## 10. Common Errors and How to Diagnose Them

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Refresh makes browser prompt to resubmit form | PRG/flow execution redirect disabled or request bypassed SWF | Check `FlowHandlerAdapter`, execution URL, and redirect policy |
| URL with old execution key cannot resume | Execution ended, expired, or snapshot evicted | Start a new flow or restore business data via service |
| Target flow reports missing input | Query param mismatches input name or custom FlowHandler alters input map | Check `flowRedirect` URL, `<input>`, and `createExecutionInputMap` |
| Target flow not found | Wrong flow ID or not registered in registry | Check registry and target flow ID |
| Redirects to wrong path inside application | Confusing servlet-relative with context-relative | Pick explicit prefix and check servlet mapping |
| Redirect to another domain fails | Invalid URI or host blocked by configuration | Check URL, `FlowHandlerAdapter`, and allowed hosts |
| Data from old flow missing in new flow | Flow redirect creates an independent execution | Pass inputs or load data from service |
| Ajax reloads the whole page | Flow not launched in embedded mode or wrong Ajax handler | Check `mode=embedded`, `AjaxHandler`, and fragment rendering |
| Endless redirect loop | Target URL routes back to same flow or handler loops | Check mappings/outcomes and termination path |
| User accesses unowned ID | Trusting ID passed in query alone | Enforce authorization in service inside target flow |

## 11. Practice Exercise

Build a ticket purchasing journey with three independent flows:

- `ticketBooking`: select trip and confirm details.
- `ticketPayment`: pay using the passed booking ID.
- `ticketReceipt`: flow or controller displaying the final receipt.

Requirements:

1. After POSTing the `review` event in `ticketBooking`, verify the flow execution redirect sends the browser back to the URL of the same execution.
2. When the user confirms booking, end the flow with `flowRedirect:ticketPayment?bookingId=...`.
3. Declare a required `bookingId` input in `ticketPayment`, load the booking via a service, and verify ownership.
4. When payment succeeds, use `externalRedirect:` to the receipt page or controller inside the application.
5. Compare using `externalRedirect:` against a custom `FlowHandler.handleExecutionOutcome(...)`.
6. Write tests verifying redirect flags, flow ID, input map, and target URI.
7. Try passing an external URL not in the allowlist and verify the application does not open-redirect arbitrarily.
8. Test Refresh/Back after POST and re-sending the confirm event; ensure the business operation does not write duplicates.

**Completion criteria:** you can explain whether a redirect preserves the current execution, creates a new execution, or leaves the flow; identify which data is passed to the target; and prove with tests that the browser lands in the right place. Mastering all three mechanisms makes post-POST navigation, cross-flow transitions, and exiting the flow explicit, testable, and safer.

## References

- Spring Web Flow 2.5.1 Reference Guide — [Spring MVC Integration, Flow Handling Workflow](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): default flow execution redirect, `FlowHandler`, and redirect prefixes.
- Spring Web Flow 2.5.1 Reference Guide — [Embedding a Flow on a Page](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): PRG, Ajax, and embedded mode.
- Spring Web Flow API — [ServletExternalContext](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/context/servlet/ServletExternalContext.html): flow execution, flow definition, and external redirect requests and state.
- Spring Web Flow API — [FlowHandlerAdapter](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html): redirect handling at the Spring MVC layer.

*Compatibility note:* Examples are based on Spring Web Flow 2.5.x. Expression syntax in `view` depends on the configured expression parser; examples use Spring EL with template expressions `#{...}`. Verify namespaces/schemas, Servlet API (`javax.servlet` or `jakarta.servlet`), and test APIs against your project's library version.
