# AjaxHandler and the UI Library Response Protocol

In the **Ajax and Fragments** chapter, we saw how a flow can update part of the UI after an event without reloading the entire page. The next question is: **how does Spring Web Flow recognize an Ajax request, and what response does the browser need to understand to update the UI or navigate properly?**

This is the role of **`AjaxHandler`** and the **response protocol** between Web Flow and the UI library. This lesson belongs to the **SPRING_WEB_FLOW** module and focuses on organizing multi-step web journeys using states, events, transitions, Spring MVC integration, form binding/validation, flow execution management, and error handling with Ajax.

Objectives after this lesson:

1. Distinguish **detecting Ajax requests**, **rendering HTML fragments**, and **sending redirect instructions** — three related tasks performed by different components.
2. Understand the two operations of `AjaxHandler`: `isAjaxRequest(...)` and `sendAjaxRedirect(...)`.
3. Know the protocol `DefaultAjaxHandler` uses to detect requests and redirect responses in Web Flow versions that include this class.
4. Outline how to integrate a custom UI library with `FlowHandlerAdapter`, the view renderer, and client JavaScript.
5. Design tests for fragment updates, redirects, validation errors, expired sessions, and repeated requests.

> **Version scope:** Spring Web Flow has spanned multiple library generations. In the 2.5.x and 4.x APIs, `AjaxHandler` resides in the `org.springframework.webflow.context.servlet` package; signatures use `javax.servlet` in older releases and `jakarta.servlet` in newer ones. Historical documentation still includes examples for Spring JavaScript/Dojo, Tiles, and Spring JS; those examples should be evaluated against your actual dependencies, since Spring JS resources are currently maintained mainly for backward compatibility.

## 1. The Problem When Moving from Traditional Forms to Ajax

Consider a **course search** screen in a registration flow. The user enters keywords, clicks **Filter**, and only the course list region needs to update. Then they click **Continue** to move to the confirmation step.

With a standard HTML request:

1. The browser sends a POST with form data and the event.
2. Web Flow binds data and processes the transition.
3. When transitioning to another view-state, the framework may apply **POST–Redirect–GET**.
4. The browser follows the redirect and loads the target page.

With Ajax, the typical goals are:

1. JavaScript sends a request to **the current flow execution URL**.
2. Web Flow still handles events, binding, validation, actions, and transitions.
3. When only updating the list region, the server sends the appropriate HTML fragment.
4. When a page navigation is needed, the server emits **a redirect instruction understood by the JavaScript library**, so the browser navigates properly.

If the Ajax client only processes HTML while the server returns a redirect, the browser may follow HTTP 302 inside `fetch`/XHR, yet **the main window does not navigate on its own**. Conversely, if the server returns full-page HTML and JavaScript injects that entire document into a `<div>`, the layout gets nested pages, loses event handlers, or lacks valid action URLs.

```mermaid
sequenceDiagram
    participant UI as Browser / Ajax library
    participant MVC as Spring MVC / FlowHandlerAdapter
    participant WF as Spring Web Flow
    participant View as View renderer
    UI->>MVC: POST flowExecutionUrl + event + Ajax signal
    MVC->>WF: Resume execution, receive event
    alt Stay in same view-state
        WF->>View: Render requested fragments
        View-->>UI: HTML fragment / partial response protocol
        UI->>UI: Update target DOM region
    else Redirect needed
        WF->>MVC: Target navigation URL
        MVC-->>UI: Redirect instruction via AjaxHandler
        UI->>UI: Navigate to valid URL
    end
```

**Do not collapse these three responsibilities into a single "Ajax mode":** `AjaxHandler` does not generate HTML fragments itself, and a view capable of rendering fragments does not automatically make `fetch` understand redirects.

## 2. AjaxHandler Is the Contract Between Web Flow and the Client-Side Ajax System

In Web Flow APIs containing `org.springframework.webflow.context.servlet.AjaxHandler`, the interface provides two core operations:

```java
// Conceptual signature based on the Web Flow API using Jakarta Servlet.
// For older versions, replace jakarta.servlet.* with javax.servlet.*.
public interface AjaxHandler {

    boolean isAjaxRequest(
        HttpServletRequest request,
        HttpServletResponse response
    );

    void sendAjaxRedirect(
        String targetUrl,
        HttpServletRequest request,
        HttpServletResponse response,
        boolean popup
    ) throws IOException;
}
```

**`isAjaxRequest(request, response)`** returns whether the current request is an Ajax request according to the client library's protocol. The signal may be an `Accept` value, a request parameter, or a custom header; detection depends on the implementation.

**`sendAjaxRedirect(targetUrl, request, response, popup)`** instructs the server to encode a redirect instruction in a way the client understands. The `popup` parameter indicates a redirect related to a floating window/dialog as supported by the UI library; it does **not** replace browser popup policies.

| Component | Responsibility |
| --- | --- |
| `AjaxHandler` | Recognizes Ajax requests and sends redirect instructions per client protocol |
| `FlowHandlerAdapter` / `FlowController` | Connects HTTP/Spring MVC to `FlowExecutor`, using the configured handler |
| `FlowExecutor` | Resumes flow execution, finds valid state/event/transition |
| `<render fragments="..."/>` | Requests re-rendering of specific view fragments |
| View renderer (Tiles, JSF, or custom) | Selects, builds, and serializes HTML/partial response content |
| JavaScript/JSF runtime | Sends events, handles responses, replaces DOM regions or navigates |

An `AjaxHandler` implementation does not have to return JSON. In traditional Web Flow, many views return **HTML fragments**; when a redirect is needed, the destination can be sent via **response headers** or an XML structure per the library's protocol.

A protocol is a **two-way agreement**. Server and client must agree on: which requests count as Ajax, how fragments are identified, how redirects are encoded, and how the client handles errors/session expiration.

## 3. DefaultAjaxHandler: Request Signals and Redirect Instructions

The Javadoc for `DefaultAjaxHandler` (present since Web Flow 2.5 and also in the 4.x API) describes two ways to detect Ajax:

- The `Accept` header contains the value defined by the constant `AJAX_ACCEPT_CONTENT_TYPE`.
- The request contains a parameter named `AJAX_SOURCE_PARAM`.

The constant values recorded in the current API:

| Constant | Protocol value |
| --- | --- |
| `AJAX_ACCEPT_CONTENT_TYPE` | `text/html;type=ajax` |
| `AJAX_SOURCE_PARAM` | `ajaxSource` |
| `REDIRECT_URL_HEADER` | `Spring-Redirect-URL` |
| `POPUP_VIEW_HEADER` | `Spring-Modal-View` |

Example Ajax request solely to update a fragment:

```http
POST /courses/search?execution=e1s2 HTTP/1.1
Host: example.test
Accept: text/html;type=ajax
Content-Type: application/x-www-form-urlencoded

_eventId_filter=&query=spring
```

`/courses/search?execution=e1s2` and the value `e1s2` are **illustrative**, not an execution key string you should generate manually. In a real view, use the URL provided by Web Flow (e.g., `flowExecutionUrl`).

A client may use the `ajaxSource=filterButton` parameter as an alternative signal if configured appropriately. Do not infer that `X-Requested-With: XMLHttpRequest` **alone** is enough for `DefaultAjaxHandler` to detect Ajax: the names and values each handler inspects constitute the actual contract.

### Redirects in Ajax Responses

When Web Flow needs to redirect with `DefaultAjaxHandler`, the response may carry the header:

```http
HTTP/1.1 200 OK
Spring-Redirect-URL: /courses/confirmation
```

The URL and status above only illustrate how a **response carrying a redirect instruction** may look; the actual status code depends on the adapter/configuration. `Spring-Redirect-URL` is a signal that JavaScript must check and treat as **navigation**, instead of trying to parse the body as an HTML fragment. If the redirect involves a popup, `Spring-Modal-View` can indicate how the client should handle the floating UI.

Not every response carries those two headers. If the request only updates a fragment in the same state, the view system can return HTML content for the client to swap the target region without redirecting.

### Why Is an Ajax Redirect Different from a Normal HTTP 302?

With standard forms, HTTP 302/303 navigates directly in the browser. With `fetch` or XHR, an HTTP redirect can be followed **inside the Ajax call itself**; the address bar and overall current page do not necessarily change. Therefore, Web Flow needs an explicit mechanism so the Ajax library proactively navigates at the right UI level.

The client should prioritize reading the redirect instruction before processing the body:

```text
if (response.hasAjaxRedirectInstruction) {
    navigate(response.targetUrl)
} else if (response.isSupportedFragmentResponse) {
    updateDomFragments(response.fragments)
} else {
    handleUnexpectedResponse()
}
```

This is **protocol pseudocode**, not the API of any specific library.

## 4. Two Journey Patterns: Same-State Update and State Transition

A flow can use Ajax to filter data on the same screen while still allowing the user to move to another view-state for the confirmation step.

```mermaid
stateDiagram-v2
    [*] --> browse
    browse --> browse: filter / render resultsFragment
    browse --> review: next
    review --> browse: back
    review --> completed: confirm
    completed --> [*]
```

The difference lies in how Web Flow handles transitions and view rendering:

| Case | Flow engine | Client-side expectation |
| --- | --- | --- |
| `filter` event stays in `browse` | Bind/validate and re-render fragment | Replace results region |
| `next` transitions from `browse` to `review` | Transition to new view-state | Follow redirect/full-page or embedded policy |
| `confirm` ends flow | Run business logic and end-state | Handle redirect/completion page appropriately |
| Validation error | Usually stays in current input view-state | Display errors in the field/message fragment |
| Expired execution | Cannot resume execution normally | Handle expired session, prompt to restart |

### When Does Web Flow Redirect?

By default, Web Flow typically applies **POST–Redirect–GET when entering another view-state**, which helps Back/Refresh behavior. When handling Ajax that **stays in the same view-state**, a redirect is usually unnecessary; the fragment can be rendered immediately.

If you want to **embed a multi-view-state flow inside a page region or modal**, the Web Flow documentation describes opening the flow with `mode=embedded`. This mode alters redirect behavior **for Ajax** so the flow can step through multiple screens while remaining inside the embedded region.

```text
/courses/registration?mode=embedded
```

`mode=embedded` only needs to be passed when launching the flow per the mechanism supported by that version; it does not mean every response automatically gets an appropriate HTML fragment format. You must still design a consistent renderer and JavaScript/JSF integration with the client.

## 5. Configuring AjaxHandler in Spring MVC Integration

In a traditional Spring MVC setup, Web Flow is wired to `FlowExecutor` via `FlowHandlerMapping` and `FlowHandlerAdapter`. The Ajax handler is attached to the adapter handling flow requests. Java config example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.context.servlet.AjaxHandler;
import org.springframework.webflow.context.servlet.DefaultAjaxHandler;
import org.springframework.webflow.execution.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;

@Configuration
public class FlowMvcConfig {

    @Bean
    public AjaxHandler flowAjaxHandler() {
        return new DefaultAjaxHandler();
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(
            FlowExecutor flowExecutor,
            AjaxHandler flowAjaxHandler) {

        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        adapter.setAjaxHandler(flowAjaxHandler);
        return adapter;
    }
}
```

The example assumes the application already provides a `FlowExecutor` bean and `FlowHandlerMapping` configuration. Do not register a second adapter bean if the framework already has a working adapter; update the actual adapter handling flows. Config APIs and packages may vary by project version.

If using Spring MVC XML configuration:

```xml
<bean id="flowHandlerAdapter"
      class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor"/>
    <property name="ajaxHandler" ref="flowAjaxHandler"/>
</bean>

<bean id="flowAjaxHandler"
      class="org.springframework.webflow.context.servlet.DefaultAjaxHandler"/>
```

**Specifying `AjaxHandler` does not install a fragment renderer.** You still need a view technology capable of producing partial responses, or a custom view/resolver that the client understands.

## 6. Rendering Fragments in Flow XML

Spring Web Flow supports the `<render>` element inside a transition to request updating one or more parts of **the current view**. Course search flow example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="searchCriteria"
         class="com.example.course.SearchCriteria"/>

    <view-state id="browse"
                view="course/browse"
                model="searchCriteria">
        <on-render>
            <evaluate expression="courseService.search(searchCriteria)"
                      result="viewScope.courses"/>
        </on-render>

        <transition on="filter">
            <render fragments="resultsFragment,summaryFragment"/>
        </transition>

        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review" view="course/review">
        <transition on="back" to="browse"/>
        <transition on="confirm" to="completed"/>
    </view-state>

    <end-state id="completed" view="course/completed"/>
    <end-state id="cancelled" view="course/cancelled"/>
</flow>
```

Explanation:

- `filter` is an event in `browse` whose transition **has no `to`**, so navigation keeps the current view-state.
- `<render fragments="resultsFragment,summaryFragment"/>` requests re-rendering **two fragments** identified by names/IDs supported by the view technology.
- `<on-render>` reloads the list based on `searchCriteria` before rendering. If you need to avoid re-querying in other cases, adjust the lifecycle and data-loading placement according to business needs.
- `next` transitions to another view-state; when not running in embedded mode, plan for redirects under the default policy.
- `courseService.search` is an illustrative business bean; `SearchCriteria` is also an application-provided class.

**`fragments` does not mean an arbitrary CSS selector.** Fragment names must be supported by the view resolver/rendering technology, such as part of a Tiles layout or a JSF component ID. An HTML element with `id="resultsFragment"` is needed for the client to replace the DOM by ID, but **merely adding an ID in JSP does not guarantee the renderer will extract the right fragment automatically**.

## 7. The View Renderer Determines the Shape of HTML Fragments

Spring Web Flow is responsible for choosing states/events. Producing the HTML for part of a page is the responsibility of the **view technology**. In several older Spring Web Flow versions, the documentation uses **Spring JavaScript + Apache Tiles** with classes such as `AjaxUrlBasedViewResolver` and `FlowAjaxTiles3View`.

Historical configuration example from the Tiles 3 ecosystem:

```xml
<bean id="tilesViewResolver"
      class="org.springframework.webflow.mvc.view.AjaxUrlBasedViewResolver">
    <property name="viewClass"
              value="org.springframework.webflow.mvc.view.FlowAjaxTiles3View"/>
</bean>
```

`FlowAjaxTiles3View` was designed to recognize Ajax requests, use the fragments specified by `<render>` during execution, and render them via Tiles. However, **Tiles 3 and Spring JavaScript resources are legacy technologies**; do not copy this example into a modern Spring project without verifying that dependencies and APIs still fit.

Implementation options to distinguish:

| UI technology | Response characteristics | What must be coordinated |
| --- | --- | --- |
| JSP/Thymeleaf + custom JavaScript | HTML fragment or partial response protocol defined by the app | Custom view rendering and client parser/DOM update |
| Spring JS + Tiles (legacy) | HTML fragments using the provided Ajax-aware view mechanism | Compatible resolver/view, client library, and dependencies |
| JSF Ajax | Partial response per JSF standard; component IDs and custom redirects | Appropriate JSF integration/`JsfAjaxHandler` |
| Traditional HTML pages | Full HTML / HTTP redirect | No AjaxHandler needed for standard forms |

You cannot simply change `Accept` to JSON and expect Web Flow to generate a JSON payload automatically. If you want JSON, the application must provide an endpoint/renderer/contract that handles JSON; `AjaxHandler` does not serialize business data to JSON on its own.

## 8. Designing a Custom Protocol for Another JavaScript Library

Suppose an application uses a new Ajax library, sends a custom header `X-Flow-Ajax: true`, and expects redirect instructions via `X-Flow-Redirect`. You can then write a custom `AjaxHandler`.

Example using the **Jakarta Servlet** API (modern Spring Web Flow):

```java
package com.example.webflow;

import java.io.IOException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.webflow.context.servlet.AjaxHandler;

public final class CustomAjaxHandler implements AjaxHandler {

    @Override
    public boolean isAjaxRequest(
            HttpServletRequest request,
            HttpServletResponse response) {
        return "true".equalsIgnoreCase(
            request.getHeader("X-Flow-Ajax")
        );
    }

    @Override
    public void sendAjaxRedirect(
            String targetUrl,
            HttpServletRequest request,
            HttpServletResponse response,
            boolean popup) throws IOException {

        // Example of an application-defined protocol.
        // The client must read these headers before processing the body.
        response.setHeader("X-Flow-Redirect", targetUrl);
        response.setHeader("X-Flow-Popup", Boolean.toString(popup));
    }
}
```

Attach this handler to `FlowHandlerAdapter`:

```java
@Bean
public AjaxHandler flowAjaxHandler() {
    return new CustomAjaxHandler();
}
```

If the project uses `javax.servlet.*`, change the imports to match the version; do not mix `javax` and `jakarta` in the same dependency graph. The system must define, test, and protect **allowed redirect URLs**, especially when values can originate from user input.

The custom handler above only handles **Ajax detection and redirects**. To complete the integration, three more things are required:

1. The view renderer returns fragments with a structure consistent with the client (e.g., HTML regions with defined IDs).
2. The client sends `_eventId_filter`, fields, and the CSRF token to the right flow execution URL.
3. The client reads `X-Flow-Redirect` before decoding the body, and updates fragments and valid action URLs/snapshots when not redirecting.

If using `DefaultAjaxHandler`, there is no need to invent `X-Flow-Redirect`: follow the default protocol `Spring-Redirect-URL` and `Spring-Modal-View` described above.

## 9. Browser Side: Branching Between Redirect and DOM Update

Here is a JavaScript example **illustrating the protocol** for `DefaultAjaxHandler`. It assumes the view renderer is configured to return HTML containing the `resultsFragment` region, the form has ID `courseForm`, and its action URL is a valid execution URL. If the renderer returns fragments in a different envelope, the response-reading logic must change to match that protocol.

```javascript
const form = document.getElementById("courseForm");

form.addEventListener("submit", async (event) => {
  const button = event.submitter;

  // Handle Ajax only for the filter event.
  // Other submissions still follow standard HTML form behavior.
  if (!button || button.name !== "_eventId_filter") {
    return;
  }

  event.preventDefault();
  button.disabled = true;

  try {
    const body = new FormData(form);
    // FormData(form) does not automatically include the submitter in some setups.
    body.append("_eventId_filter", "");

    const response = await fetch(form.action, {
      method: "POST",
      headers: {
        Accept: "text/html;type=ajax"
      },
      body,
      credentials: "same-origin"
    });

    // Navigation instruction returned by DefaultAjaxHandler.
    const redirect = response.headers.get("Spring-Redirect-URL");
    if (redirect) {
      const target = new URL(redirect, window.location.href);
      if (target.origin !== window.location.origin) {
        throw new Error("Redirect URL is not allowed");
      }
      window.location.assign(target.href);
      return;
    }

    if (!response.ok) {
      throw new Error("Could not update list");
    }

    const html = await response.text();
    const nextDocument =
      new DOMParser().parseFromString(html, "text/html");

    const incoming =
      nextDocument.getElementById("resultsFragment");
    const existing =
      document.getElementById("resultsFragment");

    if (!incoming || !existing) {
      throw new Error("HTML fragment contract mismatch");
    }

    existing.replaceWith(incoming);
    // If part of the form is re-rendered, update
    // the action URL / execution key in the new markup.
  } catch (error) {
    document.getElementById("ajaxStatus").textContent =
      "Could not reload results. Please try again.";
  } finally {
    button.disabled = false;
  }
});
```

Practical constraints to address during implementation:

- The example only supports **one** DOM region, even though the XML can request multiple fragments. For multiple regions, the renderer and client need a clear fragment envelope/mapping algorithm.
- The server might return an HTML snippet **without the `resultsFragment` wrapper element**; the parser in the example would then throw an error. Design consistent fragment output or adapt the parser accordingly.
- `fetch` can automatically follow normal HTTP redirects. A dedicated redirect instruction from `AjaxHandler` helps the client proactively change the page when that case arises.
- `form.action` must belong to the current execution. After a transition or new snapshot, update the form's URL from the rendered response/view; sending an event with an old execution key can lead to a stale execution.
- If the form has a CSRF token, `FormData` needs to send it according to Spring Security configuration. If the application uses a CSRF header instead of a hidden input, the client must add that header.
- New HTML must only be inserted into the DOM from trusted sources, and user data must be escaped on the server. Do not use `innerHTML` for error/status strings controlled by third parties.

This JavaScript pattern does not replace the official Ajax handlers of Spring JS or JSF; it only shows that **the client must understand the response contract**. With JSF, do not use this DOM parser snippet to process `<partial-response>`; let the JSF Ajax runtime update components.

## 10. JSF AjaxHandler: The Protocol Can Live in the Response Body

Not every library expresses redirects via a response header. With **JSF Ajax**, `JsfAjaxHandler` (in `org.springframework.faces.webflow` in APIs with the Spring Faces module) can detect JSF partial Ajax requests and **embed the redirect instruction inside the response body** per the JSF protocol.

Conceptually, a JSF partial response looks like:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<partial-response>
    <redirect url="/registration/completed"/>
</partial-response>
```

This is a **protocol format example**, not a requirement to manually generate this XML in every JSF application. The JSF runtime is responsible for receiving and processing the partial response, replacing component regions or navigating based on the elements it understands.

In JSF, `<render fragments="..."/>` typically references component IDs that JSF can re-render, which do not necessarily match Tiles fragment names. You need to check naming containers and component client IDs, such as `searchForm:resultsFragment`, so server and client agree on the update target.

**Key lesson:** `AjaxHandler` is tied to the **UI library**, because each library has its own Ajax detection method and redirect mechanism. Using a handler from one protocol and parsing the response according to another causes errors even when server states and events are right.

## 11. Binding, Validation, Scopes, and Flow Execution Retain Their Meaning

Ajax only changes **how requests are sent and how the page is updated**. It does not bypass Web Flow rules.

### Binding and Validation

If `browse` has `model="searchCriteria"`, data sent via Ajax must still be bound/converted/validated per the `view-state` and `transition` configuration. Validation errors must still be rendered into an error-display fragment; returning only `resultsFragment` while omitting `messagesFragment` may prevent users from seeing why they cannot advance.

```xml
<transition on="filter">
    <render fragments="resultsFragment,messagesFragment"/>
</transition>
```

If the `filter` event allows incomplete data, design validation accordingly; do not arbitrarily disable validation just so Ajax requests are not blocked. Important events that write data must continue enforcing business checks in services.

### Scopes

| Scope | Example data in an Ajax flow | What to remember |
| --- | --- | --- |
| `requestScope` | Current request parameters | Does not persist across multiple Ajax requests |
| `viewScope` | Paginated list, filter state of one screen | Readable when re-rendering the same view-state |
| `flowScope` | Registration draft, user selections | Preserved across states of one execution |
| `flashScope` | Notification for the most recent render/transition | Do not use as durable storage |
| Database | Committed registration order | Independent of the flow lifecycle |

**The flow execution key** must be managed consistently. If the browser sends two parallel Ajax requests with the same snapshot, a slow-arriving response can update the UI with stale data or send a follow-up event with an expired execution key.

Practical safeguards include canceling/locking older requests when the user types rapidly, assigning client request sequence IDs, updating the action URL from valid responses, and accepting only the latest response for a given DOM region. However, these UI safeguards **do not** replace transactions/idempotency if an event performs writes.

## 12. Embedded Mode, Popups, and State Transitions

Three UI contexts should be handled explicitly:

**Updating within the same view-state.** A search/pagination event can refresh a fragment without redirecting. This is the most common and easiest Ajax case to test.

**Transitioning to another view-state in the main page.** Web Flow usually uses a redirect to preserve POST–Redirect–GET. The client needs to handle `Spring-Redirect-URL` or the equivalent instruction for the handler in use. To keep an embedded region, evaluate embedded mode and the new view's fragment rendering capability.

**Flow inside a modal/popup.** The handler can carry a `popup` flag or custom dialog protocol. This flag does not guarantee the library will automatically open a modal; the UI side must support and handle it. When the flow ends, the modal must also close or transition as designed without losing committed business results.

Do not use Ajax redirects as a way to bypass authorization, CSRF, or business preconditions automatically. Any transition that triggers write operations still needs server-side verification.

## 13. Test Matrix for AjaxHandler and the Response Protocol

Each layer should be tested independently: the handler detecting requests, the flow handling states/events, the renderer producing fragments, and the client applying responses.

| Scenario | Input | Expected result |
| --- | --- | --- |
| Standard request | No Ajax signal | Not misclassified as Ajax; normal HTML/redirect |
| Ajax via `Accept` | `Accept: text/html;type=ajax` | `DefaultAjaxHandler` detects properly per version |
| Ajax via parameter | `ajaxSource` sent with expected name | Handler detects per rule |
| Non-protocol header | `X-Requested-With` only | Do not assume the default handler detects it |
| Fragment update | `filter` event in `browse` | Keeps state and renders the requested fragment list |
| Two fragments | `resultsFragment,summaryFragment` | Both regions handled properly per renderer |
| Validation error | Invalid query/form | Keeps state, shows field errors in fragment |
| View transition | `next` event | Client performs redirect or appropriate embedded update |
| Redirect header | Response has `Spring-Redirect-URL` | Client navigates, does not inject response into panel |
| JSF partial redirect | JSF Ajax response | JSF runtime understands instruction, does not use generic HTML parser |
| Expired session/execution | Old execution key sent | Clearly reports expiration, does not auto-replay action |
| Out-of-order responses | Two Ajax requests A/B, B arrives first | Stale data from A does not overwrite updated region |
| Duplicate write command | Two confirm events | Service guarantees idempotency/transactions |
| Wrong or missing CSRF | Ajax POST without valid token | Server rejects per security policy |
| Disallowed redirect | Location is an unwhitelisted URL | Client refuses arbitrary URL navigation |

### Unit Testing the Handler

You can unit test `CustomAjaxHandler` from the example in isolation:

```text
given request.header["X-Flow-Ajax"] = "true"
when  handler.isAjaxRequest(request, response)
then  result == true

given request.header["X-Flow-Ajax"] is absent
when  handler.isAjaxRequest(request, response)
then  result == false

when  handler.sendAjaxRedirect("/registration/review", request, response, false)
then  response.header["X-Flow-Redirect"] == "/registration/review"
and   response.header["X-Flow-Popup"] == "false"
```

This is **pseudocode**, not runnable JUnit/Mockito API code. It can be implemented using the corresponding mock `HttpServletRequest`/`HttpServletResponse`.

### Integration and Browser Testing

An end-to-end test suite should verify:

1. Requests send the right `flowExecutionUrl`, event, and Ajax signal.
2. Responses contain the right HTML fragment and the client replaces the exact target DOM region.
3. After a partial update, subsequent forms/events still use a valid flow execution.
4. When the server returns a redirect instruction, the address bar or embedded/modal region updates per the contract.
5. No business writes occur outside the confirmation action-state; retries still protect data.

If flow tests with mock services pass while the browser still fails to update, inspect **the wire protocol and renderer** rather than only checking states. Conversely, a correctly rendered DOM does not prove transactions/idempotency are safe.

## 14. Common Issues and How to Analyze Them

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Clicking Ajax button reloads whole page | Handler did not recognize request; JS did not prevent submit | Check `Accept`/Ajax parameter, event, and client code |
| Panel contains a full HTML page | Server returned full view, client assumed fragment | Check view resolver, render fragments, and response body |
| Redirect happens inside `fetch`, main URL unchanged | Missing client navigation handling | Check `Spring-Redirect-URL` or handler protocol |
| Clicking Next does not reach expected state | Wrong event name sent or old execution key | Check `_eventId_*`, flow execution URL, and snapshot |
| Validation fails but no message appears | Message fragment was not rendered | Check `messagesFragment`, message context, DOM mapping |
| JSF Ajax does not understand response | HTML/Tiles renderer/handler used for JSF | Check partial response and `JsfAjaxHandler` |
| Wrong DOM region updated | Component/fragment ID mismatch | Compare server ID, client ID, and naming container |
| Old search results appear intermittently | Ajax responses arrive out of order | Add request ordering protection, cancel stale requests |
| "Stale execution" error after several filters | Sending an old action URL/key | Render/update new execution URL when needed |
| Double-clicking confirm creates duplicate records | Button only disabled on client, service not idempotent | Test transactions and idempotency keys |

In particular, **do not treat every HTTP 200 as a successful fragment**. A login page, generic error page, or redirect response can arrive on an Ajax request; the client must verify the contract and session state before updating the DOM.

### Effective Debugging Tools

Open the browser's Network tab and compare a normal request with an Ajax request: method, URL, query/POST body, `Accept`, `Content-Type`, CSRF, response status, response headers, body, and completion timing. Server logs should include flow ID, state, event, and correlation ID for easy matching with browser requests, while avoiding logging personal data or sensitive execution tokens publicly.

When a request takes an unexpected path, trace in this order: **Does AjaxHandler detect it properly → Does Web Flow receive the right event → Which state does the flow transition to → What does the view renderer return → How does the client decode and apply the update**.

## 15. Practice Exercise: Integrating Another Ajax Library

Starting from the `browse` flow in section 6, build a page with a `resultsFragment` region and two buttons: **Filter with Ajax** and **Continue**.

1. Configure `DefaultAjaxHandler` and verify the `filter` request is recognized when sending `Accept: text/html;type=ajax`.
2. Create a compatible renderer to return the list and message fragments; verify `<render fragments="resultsFragment,summaryFragment"/>` responds accurately.
3. Write client JavaScript to handle fragments and `Spring-Redirect-URL`.
4. Add form CSRF protection, loading state, offline/network error handling, and slow-response protection.
5. Switch to `CustomAjaxHandler` using `X-Flow-Ajax`/`X-Flow-Redirect`, then update the JavaScript accordingly.
6. Test the standard flow when JavaScript is disabled or fails to load: the page still needs a working HTML submit path.
7. Extend to `mode=embedded` if you want to keep a multi-view-state flow inside a modal; verify the final state's redirect.

Expected deliverables include a request/response diagram, handler configuration, XML transitions with `<render>`, HTML/JS, a handler test suite, and browser tests. Only when both server **and** client agree on the protocol can Ajax properly update the UI while preserving flow navigation.

## 16. Technical References

Official documents for cross-checking APIs of the chosen version:

- [Spring Web Flow — Reference Guide, Rendering Fragments](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/) — see *Rendering Fragments* and *Embedding a Flow on a Page*.
- [Spring Web Flow — AjaxHandler API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/context/servlet/AjaxHandler.html) — interface for Ajax detection and sending redirects.
- [Spring Web Flow — DefaultAjaxHandler API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/context/servlet/DefaultAjaxHandler.html) — `Accept`/`ajaxSource` rules and redirect headers.
- [Spring Web Flow — Constant Field Values](https://docs.spring.io/spring-webflow/docs/current/api/constant-values.html) — values of `text/html;type=ajax`, `Spring-Redirect-URL`, and `Spring-Modal-View`.
- [Spring Web Flow — JsfAjaxHandler API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/faces/webflow/JsfAjaxHandler.html) — JSF-protocol redirects.
- [Spring Web Flow — FlowAjaxTiles3View API (2.5.x)](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/mvc/view/FlowAjaxTiles3View.html) — Tiles renderer for legacy systems.

**Key takeaway:** `AjaxHandler` determines **which Ajax protocol a request belongs to** and **how redirects must be represented**. `<render fragments="..."/>` together with the view renderer determines **what content is sent back**, while the UI library determines **where that content is applied**. When these three parts work together properly, Spring Web Flow maintains reliable states/events/transitions while delivering partial updates without breaking binding, validation, flow scope, or recovery mechanisms.
