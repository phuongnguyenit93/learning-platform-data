# Testing Redirects with Standard Requests and Ajax Requests

In the **URLs and Navigation** chapter, this lesson explains how to test Spring Web Flow redirects after receiving a standard request versus an Ajax request. Both types of requests can send events to resume a flow, yet the browser handles the responses differently. Applying the same redirect style to both without accounting for the Ajax mechanism can cause the application to inject an entire page into an HTML fragment, fail to update the address bar URL, or lose track of the flow execution.

The **SPRING_WEB_FLOW** module models multi-step web journeys using states, events, transitions, and subflows while integrating flow executions with Spring MVC. Therefore, you must verify HTTP responses, target URLs, flow execution keys, and browser-side behavior together.

## 1. What Problem Does a Redirect Solve?

A redirect instructs the browser to make a new request to another URL. In web applications, the standard pattern is Post/Redirect/Get (PRG): the browser sends a POST to process a form, the server returns a redirect, and the browser sends a GET to the URL displaying the result. When the user refreshes the result page, the browser does not resend the POST that created the data.

With Spring Web Flow, redirects also help the browser continue the exact flow execution after an event mutates state. Flow execution URLs typically carry an SWF-managed execution key. Always use the URL supplied by the flow to send the next event rather than fabricating or concatenating keys with fixed strings.

Redirecting differs from rendering a view:

| Behavior | What happens | When appropriate |
|---|---|---|
| Render view | Server returns HTML content or a fragment in the current response. | Displaying current state or updating part of a page. |
| Redirect | Server tells client to issue a new request to the target URL. | PRG, leaving the flow, or moving to another URL. |
| Internal forward | Server transfers processing within the same request via web container/MVC. | Internal routing when the browser URL does not need to change. |

Inside a flow, transitioning to another state does not automatically mean the application must navigate to an external URL. SWF manages states and execution URLs. Use external redirects only when you genuinely want the browser to leave the flow or open an external URL.

## 2. Distinguishing In-Flow Navigation and External Redirects

Two situations are easily confused:

**Transitioning states within the same flow:** a transition moves from `edit` to `review`, or from `review` to `completed`. The flow execution still belongs to the same flow; SWF continues managing states and execution keys. The browser may receive an internal redirect via the adapter's PRG mechanism to reload the flow execution URL.

**Leaving the flow via external redirect:** an `end-state` or view selector instructs the browser to navigate to another URL, such as the application's thank-you page or a provider-hosted payment page. The destination URL can live inside the same application or on another domain.

Example of a flow that confirms an order and moves to a result page within the same application:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="review" view="order/review">
        <transition on="back" to="edit"/>
        <transition on="confirm" to="completed">
            <evaluate expression="orderService.confirm(flowScope.orderId)"/>
        </transition>
    </view-state>

    <end-state id="completed"
               view="externalRedirect:contextRelative:/orders/complete"/>
</flow>
```

`externalRedirect:contextRelative:` requests redirecting to a path relative to the application's context path. If redirecting to another domain, use a destination URL configured and controlled on the server. Never take an arbitrary `returnUrl` parameter from users and pass it straight into a redirect, as that creates an open redirect vulnerability.

When simply moving from one state to another, keep navigation inside the flow and use the view's `${flowExecutionUrl}`. Do not jump to a new flow launch URL when the goal is simply to resume the current execution.

## 3. Standard Requests: PRG and the `Location` Header

Standard requests are typically submitted by the browser via HTML forms. For example, the user confirms an order from the review screen:

```html
<form method="post" action="${flowExecutionUrl}">
    <!-- Application-supplied fields and CSRF token -->
    <button type="submit" name="_eventId_confirm">Confirm</button>
</form>
```

`_eventId_confirm` matches the `on="confirm"` transition. After processing the event, the server can return a redirect so the browser loads the next URL. With PRG, the redirect response is commonly 302 or 303 depending on configuration and framework version; check your application's actual status code instead of assuming every redirect uses the same code.

When verifying standard requests, check:

1. The POST targets the exact `flowExecutionUrl` and includes the right event ID.
2. The server returns an appropriate redirect status and a valid `Location` header.
3. The browser sends the follow-up GET request to the URL in `Location`.
4. The address bar URL updates and the expected state/view renders.
5. The flow execution continues the exact execution rather than unexpectedly launching a new flow.
6. Data carried across the redirect is stored in flash scope or the appropriate output mechanism, not left in an ended request scope.

You can use flash scope to display a one-time message after a redirect. Never store large objects or sensitive data in flash scope; carry only the information needed for the next render.

## 4. Ajax Requests: Redirects Do Not Automatically Equal Full-Page Navigation

An Ajax request is typically sent with `XMLHttpRequest` or `fetch`. The browser receives the response in JavaScript rather than navigating the current document. If the server returns HTTP 302 to an XHR request, the browser may follow the redirect transparently at the XHR layer, yet the address bar URL and current document do not necessarily change. JavaScript normally receives only the final response body.

Therefore, you cannot conclude that because “the server returned 302,” the user was navigated. Distinguish two goals:

- **Updating part of the UI:** the server returns a fragment or compatible Ajax response; JavaScript replaces the target UI region. The page URL can stay unchanged.
- **Navigating the browser to another URL:** the server and Ajax client must share an Ajax redirect protocol. The client receives the redirect signal and performs a page-level navigation, such as updating `window.location` per the library mechanism in use.

Spring Web Flow integrates an `AjaxHandler` mechanism to detect Ajax requests and emit appropriate responses. When using Spring JavaScript, `SpringJavascriptAjaxHandler` coordinates with the client to handle redirects and Ajax errors. Use a handler and client compatible with your SWF/Spring version; never invent a custom response header or JSON format expecting the library to understand it automatically.

## 5. Configuring `AjaxHandler` with `FlowHandlerAdapter`

In Spring MVC configuration, `FlowHandlerAdapter` connects requests to `FlowExecutor`. For applications using Spring JavaScript, configure the corresponding Ajax handler:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.execution.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.SpringJavascriptAjaxHandler;

@Configuration
public class FlowMvcConfiguration {

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        adapter.setAjaxHandler(new SpringJavascriptAjaxHandler());
        adapter.setSaveOutputToFlashScopeOnRedirect(true);
        return adapter;
    }
}
```

This example illustrates configuring an application intentionally using the Spring JavaScript Ajax handler. If the application already has a `FlowHandlerAdapter` bean created elsewhere, modify the existing bean instead of registering a second adapter. APIs and auto-configuration options may vary by version; check the Javadoc of your exact Spring Web Flow version before copying configuration.

`setSaveOutputToFlashScopeOnRedirect(true)` helps preserve flow outputs across redirects per the adapter's mechanism. Enable it only when the application needs to pass outputs such as notices or outcome data to the next request; avoid treating flash scope as long-term state storage.

## 6. Sending Ajax Events and Rendering Fragments

When the goal is updating part of a screen, the client sends an Ajax request to the execution URL asking to render the view portion that needs updating. A `view-state` can declare content suited to the UI's Ajax mechanism; the example below illustrates a form with a results container updated by JavaScript:

```html
<form id="searchForm" method="post" action="${flowExecutionUrl}">
    <input name="keyword" type="search">
    <button type="submit" name="_eventId_search">Search</button>
</form>

<div id="searchResults">
    <!-- Search results rendered by the view -->
</div>
```

JavaScript submits the form using the library's Ajax mechanism and replaces the contents of `searchResults` with the fragment response. When the response is a fragment, do not replace the entire document or try to push the fragment into the address bar.

If an event ends the flow or needs to move to an external URL, the Ajax response must be handled as a navigation redirect. Never inject the destination page's full HTML into `searchResults`, because the destination page may contain a full layout, scripts, and assets unsuitable for embedding.

## 7. Choosing the Right Behavior for Each Request Type

| Scenario | Standard Request | Ajax Request |
|---|---|---|
| Validation error in same `view-state` | Re-render view with errors and user-entered values. | Return fragment/error notice to update the form region. |
| Transition to next state in flow | Follow SWF redirect/PRG or execution URL mechanism. | Update fragment if staying inside Ajax experience; if changing page, use Ajax redirect signal. |
| Flow terminates to thank-you page | Redirect browser to target URL. | Emit redirect signal to client for full-page navigation. |
| Authorization or business error | Return error view or redirect per policy. | Return Ajax error with appropriate status/format or client-supported error navigation signal. |
| Refresh list inside same screen | Re-render full view if appropriate. | Render fragment and replace list region. |

Do not issue a redirect just to update part of the UI when a fragment response solves the requirement. Conversely, do not return a fragment when the flow has terminated and the user must leave the current page.

## 8. Inspecting Responses in the Browser

DevTools Network is the fastest place to verify whether a redirect happened at the HTTP layer or actually navigated the document:

1. Enable Preserve log to retain the request chain before and after redirects.
2. Submit the form via a standard request; inspect request method, status, `Location`, and the follow-up GET request.
3. Submit the same event via Ajax; inspect Ajax request markers, response status, headers, and body.
4. Confirm JavaScript detects the redirect signal and performs page-level navigation when needed.
5. Verify the address bar URL, updated DOM, and flow state after the response.
6. Verify cookies/session, CSRF token, and flow execution key are sent on the next request.

Common observations:

| Observation | Likely thing to check |
|---|---|
| Standard request returns 302/303 with no follow-up GET | Browser blocked, invalid `Location`, or request cancelled. |
| Ajax returns 302 yet address bar URL stays unchanged | XHR followed redirect at the request layer; client did not perform top-level navigation. |
| Ajax returns fragment yet entire page is replaced | JavaScript treated response as redirect or targeted wrong DOM container. |
| Redirect loops back to old flow URL | Event not recognized, wrong flow key, or transition did not fire as expected. |
| Continuous redirect loop | Target URL re-triggers redirect condition, or session/auth/mapping misconfigured. |
| Notice lost after redirect | Output not saved via flash scope or notice read at wrong time. |

## 9. Testing Standard Requests and Ajax Requests

Write separate tests for both request types because the same transition can produce different responses depending on how the request is sent.

### 9.1. Testing standard requests

With `MockMvc` or equivalent integration tests, send a POST to the execution URL with the event parameter and verify the redirect:

```java
mvc.perform(post(flowExecutionUrl)
        .param("_eventId_confirm", "")
        .with(csrf()))
    .andExpect(status().is3xxRedirection())
    .andExpect(header().exists("Location"));
```

`flowExecutionUrl` must be obtained from the response or fixture of launching the flow in the test; never hardcode execution keys. To test full PRG, follow up with a GET to the URL in `Location` and assert the target view/state.

### 9.2. Testing Ajax requests

Send a request carrying the Ajax marker recognized by your configured `AjaxHandler`. For common `XMLHttpRequest`-based configurations, you can start with the `X-Requested-With: XMLHttpRequest` header; verify your actual configuration because clients or handlers in different versions may use additional conventions.

```java
mvc.perform(post(flowExecutionUrl)
        .header("X-Requested-With", "XMLHttpRequest")
        .param("_eventId_confirm", "")
        .with(csrf()))
    .andReturn();
```

Do not only assert that an Ajax response has status 302. Verify the Ajax handler returns the exact signal expected by your client, then use browser tests or JavaScript integration tests to prove the document URL actually changes when navigation is required.

### 9.3. Minimum test matrix

| Test case | Primary check |
|---|---|
| Standard POST with valid event | Redirect has `Location` and follow-up GET displays right state. |
| Ajax POST with valid event staying in flow | Fragment response updates the intended UI region. |
| Ajax POST terminating the flow | Client receives redirect signal and navigates the page. |
| Ajax validation error | Errors render on the form; no unintended navigation. |
| Ajax authorization denied | Appropriate error response; never return fragments containing sensitive data. |
| Request missing CSRF token | Rejected per security policy. |
| Expired session | Client handles authentication/session expiry cleanly; no infinite redirect loop. |
| Invalid flow execution key | Returns appropriate error without misrouting to another execution. |

## 10. Securing Redirect URLs

Redirect URLs can come from server configuration, flow outcomes, or user input. Never use an arbitrary client-supplied URL as a redirect target. If business rules require a return parameter:

- Allow only application-relative paths or domains on an explicit allowlist.
- Normalize and validate URLs before use; reject dangerous schemes or hosts outside the list.
- Never place tokens, session IDs, or sensitive data into query strings.
- Keep CSRF protection enabled for state-changing requests, including Ajax.
- Never treat a flow execution key as an authentication or authorization mechanism.

When redirecting to external systems like payment gateways, use server-configured callback/return URLs and verify transaction signatures/statuses over a server-to-server channel per integration design. Never trust a browser redirect back from a gateway as proof of payment success.

## 11. Handling Errors and Sessions During Redirects

Redirects can occur when a flow terminates, the user needs to re-authenticate, or the session expires. Distinguish business errors, authentication errors, and flow execution errors:

- **Business error:** can render an error view or return to a state allowing data correction.
- **Unauthenticated or expired session:** Spring Security may redirect to the login page for standard requests; Ajax clients must detect session expiry and navigate according to the configured Ajax protocol.
- **Unauthorized:** return an appropriate denial response; never redirect to a success page.
- **Invalid flow key or ended execution:** guide the user to start a new flow if business rules permit; never guess another execution key.
- **Server error:** return a 5xx status or generic error view per configuration; never spoof a response into a success redirect.

Never store the entire flow execution in the URL. SWF uses the execution key to locate the execution, while state is managed in the repository/session per configuration. In multi-instance deployments, ensure sessions or execution repositories are shared or routed consistently.

## 12. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Standard request re-POSTs on refresh | Missing PRG after event handling or form action skips execution URL. | Check redirect and follow-up GET. |
| Ajax receives target page HTML without navigating | Client only reads XHR body and ignores redirect signal. | Configure compatible `AjaxHandler` and client. |
| Ajax redirect loses flow state | Next request lacks execution URL/key or session cookie. | Use SWF-generated URL and preserve cookies/session. |
| Fragment response renders full layout | View renders entire template instead of target fragment. | Extract fragment and render only the target region. |
| Redirects to unknown host | Destination taken from unvalidated input. | Enforce URL allowlist and server-side checks. |
| Notice disappears after redirect | Flash output not saved or consumed too early. | Check flash scope and adapter configuration. |
| Ajax request not recognized | Headers or `AjaxHandler` configuration mismatch client. | Inspect request headers and actual handler. |

## 13. Implementation Checklist

- [ ] Standard forms POST to `${flowExecutionUrl}` and send the proper `_eventId_...`.
- [ ] Data-modifying requests use proper PRG/redirects.
- [ ] Internal transitions resume the exact flow execution; external redirects are used only to leave the flow.
- [ ] `Location` on standard requests points to a valid in-app URL or an allowed target.
- [ ] Ajax requests are recognized by an `AjaxHandler` compatible with the client.
- [ ] Ajax fragment responses update only the intended UI region.
- [ ] Ajax redirect signals are handled by the client as page-level navigation.
- [ ] Flash scope contains only short-lived data needed across a redirect.
- [ ] CSRF, session, authentication, and authorization remain enforced for Ajax.
- [ ] Redirects returning from payment gateways are never trusted as transaction confirmation.
- [ ] Dedicated tests exist for standard requests, Ajax, validation errors, session expiry, and invalid flow keys.

## 14. Conclusion

For standard requests, redirects typically create a POST-Redirect-Get sequence and update the address bar URL. For Ajax, responses are handled by JavaScript, so an HTTP redirect does not automatically trigger full-page navigation; applications need a compatible `AjaxHandler` and client to separate fragment updates from redirect signals. When testing, trace status codes, `Location`, response bodies, execution keys, sessions, and real browser behavior. Designing both paths explicitly allows Spring Web Flow to preserve PRG for standard forms while updating Ajax interfaces cleanly.
