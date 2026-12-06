# Detecting Ajax Requests at the Flow Boundary

## 1. Problem to Solve

In Spring Web Flow, a multi-step web journey is modeled with **state**, **event**, and **transition**. For example, at the shipping address entry step, the user may click **Recalculate shipping fee** to update the summary section without reloading the entire page. Then, they click **Continue** to move to the order confirmation step. Both actions belong to the same flow, yet require different response presentation styles:

- Standard browser request: the application may render a full page or redirect to an execution URL.
- Ajax request: the application may update a UI region, stay on the same page, and needs to handle redirects according to a protocol supported by the client.

At the **flow boundary** (when an HTTP request passes through Spring MVC into Web Flow), the system must determine whether the request is considered Ajax. This is the responsibility of the HTTP integration layer, before the flow engine processes events and transitions. Incorrect detection can cause the response to return a full HTML page instead of a fragment, or cause the browser to receive a redirect without navigating as expected.

The goal of this lesson in the **Ajax and Fragments** chapter is to understand the path of the Ajax signal, know how to configure or extend the detector, inspect the result inside the flow, and avoid confusing **Ajax**, **event**, and **fragment**. This knowledge applies to form binding, validation, scope/session management, and flow recovery when a user resumes an expired execution.

## 2. Where Is Ajax Detected?

For an application using `DispatcherServlet`, a request typically passes through the following components:

```mermaid
flowchart TD
    B["Browser: form or fetch"] --> S["DispatcherServlet"]
    S --> M["FlowHandlerMapping: select flow by URL"]
    M --> A["FlowHandlerAdapter"]
    A --> H{"AjaxHandler.isAjaxRequest(...)"}
    H -->|true| E1["ServletExternalContext: ajaxRequest = true"]
    H -->|false| E2["ServletExternalContext: ajaxRequest = false"]
    E1 --> X["FlowExecutor: launch/resume"]
    E2 --> X
    X --> F["View-state: event and transition"]
    F --> V["View rendering / redirect"]
```

Role of each layer:

| Component | Role in detection |
| --- | --- |
| `FlowHandlerMapping` | Finds the appropriate handler for the URL/flow ID; does not determine Ajax from the URL alone. |
| `FlowHandlerAdapter` | Bridge between Spring MVC and Web Flow; holds the `AjaxHandler` strategy to classify requests and handle redirects appropriately. |
| `AjaxHandler` | Strategy that decides which request is Ajax and how to notify an Ajax client of a redirect. |
| `ServletExternalContext` / `ExternalContext` | Represents HTTP information for the runtime; provides the `isAjaxRequest()` flag so logic inside the flow can observe it. |
| `FlowExecutor` | Launches or resumes an execution, processes event/state/transition; should not rely on button names to infer transport type. |

By the time the engine receives the request, **the request type has already been interpreted by `AjaxHandler`**. Business steps such as form validation, price calculation, state transition, or calling a subflow remain normal flow actions. Sending a request via JavaScript does not automatically turn a transition into a new transition.

## 3. Which Signals Indicate an Ajax Request?

There is no single uniform rule across all Web Flow versions and all JavaScript libraries. You need to inspect **the `AjaxHandler` implementation configured in the application**.

### 3.1. DefaultAjaxHandler in Spring Web Flow 2.5+ / 3.x / 4.x

The `org.springframework.webflow.context.servlet.DefaultAjaxHandler` API detects Ajax through one of two mechanisms:

1. The request has an `Accept` header carrying the distinctive value `text/html;type=ajax`.
2. The request has an `ajaxSource` parameter (whose name is published under the constant `AJAX_SOURCE_PARAM`).

The corresponding default constants are:

```text
DefaultAjaxHandler.AJAX_ACCEPT_CONTENT_TYPE = "text/html;type=ajax"
DefaultAjaxHandler.AJAX_SOURCE_PARAM        = "ajaxSource"
DefaultAjaxHandler.REDIRECT_URL_HEADER      = "Spring-Redirect-URL"
DefaultAjaxHandler.POPUP_VIEW_HEADER        = "Spring-Modal-View"
```

They describe the **contract of DefaultAjaxHandler**, not a universal HTTP rule. In particular, the common header `X-Requested-With: XMLHttpRequest` **is not a signal documented by DefaultAjaxHandler as a default condition**; to rely on that header, you must inspect or extend the Ajax strategy being used.

### 3.2. Earlier Spring JavaScript Applications

The Spring Web Flow 2.4.x documentation describes `org.springframework.js.ajax.SpringJavascriptAjaxHandler` as the default implementation for detecting requests from Spring JavaScript. Older applications may have replaced it with a custom handler for another Ajax library. In newer versions, the API documentation also includes `DefaultAjaxHandler` in the `org.springframework.webflow.context.servlet` package.

Therefore, **do not copy the package, constructor, or detection logic from another Web Flow version** without checking the actual dependencies. The stable principle across versions is: choose an appropriate `AjaxHandler` and attach it to the adapter receiving flow requests.

### 3.3. Distinguishing Easily Confused Signals

| HTTP Data | What does it express? | Sufficient to confirm Ajax? |
| --- | --- | --- |
| `Accept: text/html;type=ajax` | Client wants an Ajax response type per the default Web Flow contract noted above. | Yes, with the corresponding `DefaultAjaxHandler`. |
| `ajaxSource` parameter | Ajax signal from the client per the `DefaultAjaxHandler` contract; may carry trigger source info. | Yes, with a handler supporting this parameter. |
| `X-Requested-With: XMLHttpRequest` | Convention used by many JavaScript libraries to mark XHR. | Not guaranteed if the handler is not configured to understand it. |
| `fetch(...)` or `XMLHttpRequest` on the client | How JavaScript sends an HTTP request. | No; the server only receives HTTP and the actual headers/parameters. |
| `_eventId_refresh`, `_eventId_next` | Web Flow state transition event name. | No; events also appear in standard form submissions. |
| URL containing a flow execution key | Identifies the flow run to resume. | No; both Ajax requests and standard requests can resume the same execution. |
| `Content-Type: application/json` | The **request body** type sent by the client. | No; different from `Accept` and not a default Ajax indicator. |

For example, `fetch` by default often sends `Accept: */*`. If the frontend sends only `X-Requested-With` while the adapter uses an unextended `DefaultAjaxHandler`, the Ajax flag may remain `false`. Conversely, a form sending a standard request does not become Ajax just because the clicked button is named `_eventId_refresh`.

## 4. Configuring Detection on FlowHandlerAdapter

The following Java configuration illustrates an adapter using `DefaultAjaxHandler` when the application runs a Web Flow version containing this class. The `FlowExecutor` and `FlowHandlerMapping` beans are assumed to be declared in the MVC integration configuration.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.webflow.context.servlet.DefaultAjaxHandler;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;

@Bean
public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
    FlowHandlerAdapter adapter = new FlowHandlerAdapter();
    adapter.setFlowExecutor(flowExecutor);
    adapter.setAjaxHandler(new DefaultAjaxHandler());
    return adapter;
}
```

`setAjaxHandler(...)` is the extension point at the **MVC → flow boundary**. If the adapter is already using the exact default handler you need, it is not strictly necessary to redeclare this bean; the example above intentionally shows where to control the strategy. `FlowExecutor` continues to run states/transitions as usual.

### 4.1. Want to Also Support X-Requested-With?

With an existing frontend that only sends the `X-Requested-With` header, you can extend `DefaultAjaxHandler` and preserve the default rules. The following example targets versions using **Jakarta Servlet** (Web Flow 3.x/4.x); when using Web Flow 2.5.x with legacy Servlet, the request/response types must be changed to `javax.servlet.http.*`.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.webflow.context.servlet.DefaultAjaxHandler;

public class HeaderAwareAjaxHandler extends DefaultAjaxHandler {
    @Override
    protected boolean isAjaxRequestInternal(
            HttpServletRequest request, HttpServletResponse response) {

        boolean supportedByDefault =
                super.isAjaxRequestInternal(request, response);

        boolean markedByClient =
                "XMLHttpRequest".equalsIgnoreCase(
                        request.getHeader("X-Requested-With"));

        return supportedByDefault || markedByClient;
    }
}
```

And attach it to the adapter:

```java
@Bean
public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
    FlowHandlerAdapter adapter = new FlowHandlerAdapter();
    adapter.setFlowExecutor(flowExecutor);
    adapter.setAjaxHandler(new HeaderAwareAjaxHandler());
    return adapter;
}
```

This approach lets a request be detected as Ajax if it satisfies **the default rule or the application's XHR convention**. The extended class only changes classification; it inherits Ajax redirect handling from `DefaultAjaxHandler`. There is no need to create a separate handler for each flow ID.

**Note:** Headers and query/form parameters are sent by the client; they are signals for choosing how to respond in the UI, **not proof of authentication or authorization**. Every sensitive event must still check login, permissions, and CSRF, and validation must never be skipped just because a request is marked as Ajax.

## 5. How Does the Client Send an Ajax Request?

Suppose a page in a flow has a form to recalculate the shipping cost. The JSP receives `flowExecutionUrl` from Web Flow:

```jsp
<form id="shippingForm"
      method="post"
      action="${flowExecutionUrl}">
    <label for="postalCode">Postal Code</label>
    <input id="postalCode" name="postalCode">
    <button type="submit" name="_eventId_recalculate">
        Recalculate Fee
    </button>
    <!-- If using Spring Security, place the CSRF hidden input as configured -->
</form>
```

Users without JavaScript enabled can still submit the form. When sending via `fetch`, JavaScript must explicitly set a signal that `AjaxHandler` understands:

```javascript
const form = document.querySelector("#shippingForm");

form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const data = new FormData(form);
    const button = event.submitter;
    if (button && button.name) {
        data.append(button.name, button.value || "");
    }

    const response = await fetch(form.action, {
        method: "POST",
        credentials: "same-origin",
        headers: {
            Accept: "text/html;type=ajax"
        },
        body: data
    });

    // This is only the response-receiving step, not a fragment renderer yet.
    if (!response.ok) {
        console.error("Flow request failed:", response.status);
        return;
    }

    const redirect = response.headers.get("Spring-Redirect-URL");
    if (redirect) {
        // The application needs a policy for handling redirects safely
        // and keeping the browser URL/flow execution synchronized.
        console.log("Ajax redirect requested:", redirect);
        return;
    }

    const htmlOrProtocolResponse = await response.text();
    console.log("Partial response received:",
                htmlOrProtocolResponse.length);
});
```

In this example:

1. `form.action` is **the URL of the ongoing execution**, not a controller path that creates a new one every time.
2. `FormData` forwards the inputs along with the event name `_eventId_recalculate`; if there is a hidden CSRF token, it goes with the form as well.
3. `Accept: text/html;type=ajax` is set **explicitly** to be compatible with `DefaultAjaxHandler`.
4. `credentials: "same-origin"` keeps the session cookie for same-origin requests; losing the session can prevent Web Flow from finding the execution again.
5. The snippet intentionally **does not attach the response to the DOM yet**. How HTML fragments or protocol messages are handled must match the project's exact view technology and client library.

If you are using Spring JavaScript or a dedicated integration library, prefer that library's Ajax contract rather than mixing a custom `fetch` mechanism with the legacy fragment renderer. `fetch` does not automatically convert `Spring-Redirect-URL` into a browser page navigation; the client must handle navigation according to application policy.

## 6. Detecting Ajax Differs from Selecting a Fragment to Render

These are two related decisions, but **they are not identical**:

**Ajax detection:** `AjaxHandler` determines whether the request has Ajax characteristics; Web Flow can avoid a normal redirect or use an Ajax-specific redirect notification.

**Fragment selection:** the flow/view specifies which HTML region to update. Spring Web Flow supports the `<render fragments="..."/>` instruction in a `view-state` transition. To actually return part of the UI, the view technology must support rendering isolated fragments (such as Tiles/Ajax view configuration in Spring JS examples).

### 6.1. Example of a Transition That Keeps the Same State

Suppose a search results page has a `searchResultsFragment` fragment:

```xml
<view-state id="searchResults" view="hotels/search">
    <on-render>
        <evaluate expression="hotelService.search(searchCriteria)"
                  result="viewScope.hotels" />
    </on-render>

    <transition on="nextPage">
        <evaluate expression="searchCriteria.nextPage()" />
        <render fragments="searchResultsFragment" />
    </transition>

    <transition on="review" to="reviewSelection" />
</view-state>
```

This is a **snippet inside a flow definition file**; the `searchCriteria` variable and `hotelService` bean must be appropriately defined in the flow/application context. `nextPage` is an event handler **without `to`**, so the flow stays in `searchResults` and can re-render the fragment. `review` transitions to another state.

```mermaid
stateDiagram-v2
    [*] --> searchResults
    searchResults --> searchResults: nextPage / render fragment
    searchResults --> reviewSelection: review
    reviewSelection --> [*]
```

**It is not true that every Ajax request returns only a fragment by default.** If the view resolver returns a full HTML page, the Ajax client may still receive that entire page. For genuine partial rendering, there must be fragment definitions and a compatible view implementation; with plain JSP using `InternalResourceViewResolver`, there is no built-in capability to slice out `searchResultsFragment` merely because the flow declares `<render>`.

### 6.2. When Is a Page Navigation Needed?

Web Flow normally uses a redirect when entering a view-state so browser URL/Refresh/Back behavior remains stable. Ajax fits operations that **stay in the same state** such as pagination, form validation, and updating a block of information. When transitioning to another state, Web Flow may issue a redirect; the client needs to detect and handle that result. If you want to embed an entire multi-state flow inside an Ajax region, refer to the `mode=embedded` mechanism for that use case rather than expecting every inter-state transition to return a fragment by default.

## 7. Can the Ajax Flag Be Checked Inside the Flow?

After the adapter classifies the request, Web Flow exposes this information via `ExternalContext.isAjaxRequest()`. A service or action invoked in the flow can read it:

```java
import org.springframework.webflow.execution.RequestContext;

public final class RequestKindInspector {
    public boolean isAjax(RequestContext requestContext) {
        return requestContext.getExternalContext().isAjaxRequest();
    }
}
```

The snippet above illustrates the API for reading the flag **after the request has crossed the MVC/Web Flow boundary**. This flag should not be used to replace authorization checks, validation, or business calculations. A `recalculate` event can share the same business handler for both Ajax and full submissions; the UI presentation is decided by view rendering.

To test the flow logic without HTTP, Spring Web Flow's `MockExternalContext` allows calling `setAjaxRequest(true)` and then reading `isAjaxRequest()`. However, such a test only verifies **that the flow receives the flag correctly**; it does not prove that `FlowHandlerAdapter` detected the header/parameter of a real request. Detection requires an integration test at the Servlet/MVC layer.

## 8. Essential Test Scenarios

Suppose the server uses `DefaultAjaxHandler`, and you send requests to a **valid execution URL** after opening a flow:

| Scenario | Request data | Expected result |
| --- | --- | --- |
| 1. Standard submit | No Ajax header, no `ajaxSource` | `isAjaxRequest() == false`; flow still receives the event. |
| 2. Web Flow default header | `Accept: text/html;type=ajax` | `isAjaxRequest() == true`. |
| 3. Contract parameter | Has `ajaxSource` parameter | `isAjaxRequest() == true` if the handler supports it. |
| 4. XHR header only | `X-Requested-With: XMLHttpRequest` | With an unextended `DefaultAjaxHandler`, do not assume `true` by default. |
| 5. XHR header and extended handler | Same as scenario 4 with `HeaderAwareAjaxHandler` | `isAjaxRequest() == true`. |
| 6. Unmatched event | Has Ajax marker, but `_eventId_unknown` | Ajax is detected; flow may still reject or find no transition. |
| 7. Expired execution | Valid Ajax marker, but key/session is gone | Must handle recovery error; an Ajax marker does not recreate a lost execution. |
| 8. Fragment update | Ajax marker, event in current state, `<render fragments="..."/>` and supported view | The specified view part is rendered according to the compatible protocol. |
| 9. State transition | Ajax marker with an event having `to` to another state | Check redirect response and client logic; do not expect automatic DOM updates. |

When testing with HTTP tools, you must preserve the **session cookie**, execution URL, and CSRF token (if applicable). The following example commands use illustrative URLs; replace them with values obtained from a real flow page:

```bash
# Standard request: open the flow to get the cookie/session and execution URL.
curl -i -c cookies.txt "http://localhost:8080/shop/checkout"

# Send Ajax to the execution URL obtained from the flow form.
# Replace <flow-execution-url> with the real URL and add a CSRF token if needed.
curl -i -b cookies.txt \
  -H "Accept: text/html;type=ajax" \
  -X POST \
  --data-urlencode "_eventId_recalculate=" \
  "<flow-execution-url>"
```

To compare, omit the special `Accept` header and resend from **a valid execution**. Avoid reusing an old URL after the execution has transitioned states or expired, because the result would then be governed by the flow lifecycle rather than Ajax detection.

In Chrome/Edge DevTools, open **Network** and compare `Request Headers`, `Form Data`, `Response Headers`, and `Response Body`. In particular, inspect `Spring-Redirect-URL` when an Ajax redirect occurs, and confirm the body contains only the fragment if the view resolver is actually configured to do so.

## 9. Common Issues and How to Trace Them

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `fetch` runs but server treats it as a normal request | Frontend only sends `Accept: */*` or a header not understood by the handler | Check `Accept`/`ajaxSource` and `FlowHandlerAdapter.ajaxHandler`. |
| `X-Requested-With` is present but Ajax flag is `false` | Default handler does not use this header | Add a supported marker or configure a custom handler. |
| Ajax is detected but returns the full HTML page | View resolver does not support partial rendering, fragment is not declared | Check `<render fragments="..."/>`, fragment definitions, and the actual renderer. |
| Ajax click does not change data | Form does not send the right event, transition has no action, or binding failed | Check `_eventId_*`, form fields, validator, and action. |
| Staying on page but flow URL changes unexpectedly | Event transitions to another view-state and flow issues a redirect | Check `to`, embedded mode, and `Spring-Redirect-URL`. |
| Redirect after Ajax does not navigate the browser | `fetch` does not automatically understand the custom redirect protocol | Implement client-side redirect handling and inspect response headers. |
| Works intermittently when multiple tabs are open | Request runs on an old execution key, race between POSTs | Keep the latest execution URL, prevent double submits, and test sequentially. |
| Ajax gets 401/403 or CSRF error | Missing cookie/CSRF token or expired session | Preserve session info properly, do not disable protection. |
| Error when reusing the page after a long time | Session or repository no longer holds the execution | Provide a recovery/restart flow and an appropriate message. |
| `AjaxHandler` package name mismatch | Documentation follows a different Web Flow version | Check Javadoc and actual dependencies, distinguish `javax` and `jakarta`. |

An effective diagnostic workflow is to **check the request first**, then **AjaxHandler/ExternalContext**, then **event/transition**, and finally **the fragment renderer or redirect**. This helps pinpoint the exact failing layer instead of altering navigation logic when the header is the real issue.

## 10. Practice Exercise

In an ordering flow with a `shipping` state, the **Recalculate Fee** button needs to update the `shippingQuote` fragment and the **Continue** button transitions to `review`. Design:

1. An `AjaxHandler` that recognizes `Accept: text/html;type=ajax`, while considering whether `X-Requested-With` also needs to be recognized.
2. A form that always POSTs to `flowExecutionUrl`, sends the `recalculate` or `continue` event, and preserves the CSRF token and session cookie.
3. A same-state transition for `recalculate` with `<render fragments="shippingQuote"/>`, and a transition with `to="review"` for `continue`.
4. A view resolver/fragment rendering setup supporting the `shippingQuote` region, along with how the frontend updates the DOM or follows the Ajax library protocol in use.
5. Tests for both Ajax and standard submit modes; tests for invalid data, expired session, rapid repeated clicks, and state transitions.

**Acceptance criteria:** the handler classifies request types accurately; both request types share the same business rules; Ajax updates the fragment while staying in the same state; step transitions, validation, and redirect handling align with the execution lifecycle.

## 11. Key Takeaways

- **Ajax is a request property at the HTTP → Web Flow boundary**; `_eventId_*` events and execution keys are separate concepts.
- **`AjaxHandler` is the detection decision point.** `DefaultAjaxHandler` supports `Accept: text/html;type=ajax` or `ajaxSource`; `X-Requested-With` should not be assumed sufficient without checking the handler.
- **`FlowHandlerAdapter` passes the result down to `ExternalContext.isAjaxRequest()`**; the flow still controls states, events, and transitions as normal.
- **Detecting Ajax does not equal rendering a fragment.** You must have `<render fragments="..."/>` and a supporting view renderer.
- **Execution recovery, redirect handling, and session control** must still be designed even when the UI does not reload the entire page.

### References

- [Spring Web Flow – DefaultAjaxHandler JavaDoc](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/context/servlet/DefaultAjaxHandler.html): Ajax detection and redirect notification contract.
- [Spring Web Flow – Constant Field Values](https://docs.spring.io/spring-webflow/docs/current/api/constant-values.html): official values of `AJAX_ACCEPT_CONTENT_TYPE`, `AJAX_SOURCE_PARAM`, and response headers.
- [Spring Web Flow – FlowHandlerAdapter JavaDoc](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html): `getAjaxHandler()` and `setAjaxHandler(...)` at the MVC integration layer.
- [Spring Web Flow – Rendering Views](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#rendering-views): event handlers and `<render fragments="..."/>`.
- [Spring Web Flow – Ajax and Fragments](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#spring-javascript-quick-reference): Spring JavaScript integration, view fragments, and Ajax redirects.
