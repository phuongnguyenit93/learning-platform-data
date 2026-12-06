# Redirects and Error Reporting in Ajax Responses

A hotel booking screen uses Ajax to update its summary section without reloading the entire page. When the user clicks confirm, there are three common outcomes: the flow returns an HTML fragment to swap a content area; the flow needs to navigate the user to another view or URL; or the operation fails and the UI must display an error message. These three outcomes must be represented differently in HTTP responses.

Spring Web Flow (SWF) supports detecting Ajax requests and sending redirect instructions compatible with the client-side library. For business errors, the flow can add messages to `MessageContext`, emit an outcome event, and re-render the fragment containing errors. For exceptions unhandled within the flow, `FlowExecutionExceptionHandler`, `FlowHandler`, or Spring MVC's exception-handling mechanism decides the error response.

This lesson belongs to the **Ajax and Fragments** chapter of the `SPRING_WEB_FLOW` module. It focuses on how SWF 2.5.x distinguishes HTML fragments, redirect instructions, and error responses; how to configure `AjaxHandler`; how to handle business and system errors; how to write a client that reads responses; and how to test both the flow and HTTP contract.

## 1. Three Types of Ajax Responses to Distinguish

An Ajax request passes through Spring MVC and `FlowHandlerAdapter`. The flow processes the event like a normal request, after which the framework decides whether to render a view, render fragments, or instruct the browser to navigate.

| Outcome | Response content | Client behavior |
|---|---|---|
| Update succeeds | HTML fragment or JSF partial response format | Replaces the corresponding UI region |
| Navigation needed | Redirect instruction, usually in a response header | Reads URL and navigates the browser |
| Recoverable business error | Fragment containing validation/message errors | Stays on current screen and displays error |
| Unhandled technical error | HTTP error status and error body/view decided by exception layer | Shows generic message, logs error code, and allows appropriate retry |

Do not equate business errors with technical exceptions. For example, a room just booked by someone else is a business situation to report to the user; a database outage is a technical error to log and return safe information for. Both can happen during an Ajax request, yet should not share the same handling.

~~~mermaid
flowchart TD
    A["Ajax request sends event to FlowHandlerAdapter"] --> B["FlowExecutor processes event"]
    B --> C{"Processing outcome"}
    C -->|"View needs update"| D["Render HTML fragment / JSF partial response"]
    C -->|"Flow needs navigation"| E["AjaxHandler creates redirect instruction"]
    C -->|"Business error"| F["MessageContext + result event"]
    F --> G["Render fragment containing message"]
    C -->|"Unhandled exception"| H["Flow exception handler / MVC resolver"]
    H --> I["Error view or HTTP error body"]
    D --> J["Client updates UI region"]
    E --> K["Client navigates to URL"]
    G --> J
    I --> L["Client displays error and reference code"]
~~~

## 2. AjaxHandler in Spring Web Flow

`AjaxHandler` is a strategy interface enabling SWF to recognize whether a request is Ajax and send redirect instructions compatible with the client library. In Spring Web Flow 2.5.x, the `org.springframework.webflow.context.servlet.AjaxHandler` interface has two main responsibilities:

- `isAjaxRequest(request, response)`: determines whether the current request is an Ajax request.
- `sendAjaxRedirect(targetUrl, request, response, popup)`: sends a redirect instruction so the client issues a new request to the target URL.

`AjaxHandler` **does not define a `sendAjaxError` method** and is not responsible for standardizing JSON error responses. Errors must be handled by the flow, an exception handler, or Spring MVC exception infrastructure.

### 2.1. How Does DefaultAjaxHandler Detect Requests?

SWF 2.5.x provides `DefaultAjaxHandler`. This implementation recognizes Ajax requests in either of two ways:

- An `Accept` header with the value `text/html;type=ajax`.
- A request parameter named `ajaxSource`.

When a redirect is needed during an Ajax request, the handler sets these response headers:

| Header | Meaning |
|---|---|
| `Spring-Redirect-URL` | URL the Ajax client should navigate to |
| `Spring-Modal-View` | Present when the redirect originates from a view-state configured with `popup="true"` |

Header names are the contract between server and client. A client using `fetch`, jQuery, or a custom library must read the matching header and perform navigation. The browser does not automatically change pages just because the response contains `Spring-Redirect-URL`.

### 2.2. Attaching AjaxHandler to FlowHandlerAdapter

`FlowHandlerAdapter` has an `ajaxHandler` property. You can explicitly declare `DefaultAjaxHandler` in XML:

~~~xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
    <property name="ajaxHandler">
        <bean class="org.springframework.webflow.context.servlet.DefaultAjaxHandler" />
    </property>
</bean>
~~~

If the application already uses SWF 2.5.x's default configuration, redeclaring the handler is unnecessary. Explicit declaration is useful when reading configuration, swapping in a custom handler, or checking application wiring.

For JSF, SWF provides `JsfAjaxHandler` and `JsfFlowHandlerAdapter`. This handler emits redirect instructions in JSF's partial-response format. The JSF client reads that instruction within the JSF Ajax lifecycle; do not process the response manually as a regular HTML fragment.

### 2.3. Integrating Another Ajax Library

If using a library not recognized by the default handler, implement an `AjaxHandler` compatible with your client's protocol and inject it into `FlowHandlerAdapter` or `FlowController`.

Example simple implementation extending `AbstractAjaxHandler`:

~~~java
package com.example.webflow;

import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;

import org.springframework.webflow.context.servlet.AbstractAjaxHandler;

public class ApplicationAjaxHandler extends AbstractAjaxHandler {

    private static final String AJAX_HEADER = "X-Requested-With";
    private static final String AJAX_VALUE = "XMLHttpRequest";
    private static final String REDIRECT_HEADER = "X-Flow-Redirect";

    @Override
    protected boolean isAjaxRequestInternal(
            HttpServletRequest request,
            HttpServletResponse response) {
        return AJAX_VALUE.equals(request.getHeader(AJAX_HEADER));
    }

    @Override
    protected void sendAjaxRedirectInternal(
            String targetUrl,
            HttpServletRequest request,
            HttpServletResponse response,
            boolean popup) {

        response.setHeader(REDIRECT_HEADER, targetUrl);

        if (popup) {
            response.setHeader("X-Flow-Popup", "true");
        }
    }
}
~~~

This is an application-specific protocol, not SWF's default header names. The client must read `X-Flow-Redirect` and `X-Flow-Popup` accordingly. If safe redirect URLs are required, accept only server-generated destinations or validate origin/allowlist before sending the header.

Registering the custom handler:

~~~xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
    <property name="ajaxHandler">
        <bean class="com.example.webflow.ApplicationAjaxHandler" />
    </property>
</bean>
~~~

The example handler only covers request detection and sending redirect instructions. It does not replace exception handling and does not generate error bodies itself.

## 3. When the Flow Needs to Redirect During an Ajax Request

Normally SWF uses POST-REDIRECT-GET when entering a view-state. For Ajax requests, `AjaxHandler` can send a redirect instruction so the client navigates instead of receiving a full HTML document and accidentally injecting it into a fragment.

Example flow completing confirmation and navigating to a receipt page:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="bookingConfirmed" />
    </view-state>

    <end-state id="bookingConfirmed"
               view="externalRedirect:contextRelative:/booking/receipt" />
</flow>
~~~

If the `confirm` event is sent via Ajax and the outcome requires a redirect, the default handler can return `Spring-Redirect-URL` rather than letting the client mistake the response for a fragment update.

### 3.1. Client Reading the Redirect Header

Example client using the Fetch API and `DefaultAjaxHandler`'s default protocol:

~~~javascript
async function submitFlowEvent(form) {
    const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        credentials: "same-origin",
        headers: {
            "Accept": "text/html;type=ajax"
        }
    });

    const redirectUrl = response.headers.get("Spring-Redirect-URL");

    if (redirectUrl) {
        navigateToApprovedUrl(redirectUrl);
        return;
    }

    if (!response.ok) {
        const errorBody = await response.json().catch(() => null);
        showRequestError(
            errorBody && errorBody.message
                ? errorBody.message
                : "Could not process the request right now."
        );
        return;
    }

    const fragmentHtml = await response.text();
    replaceBookingPanel(fragmentHtml);
}
~~~

The example assumes the view returns an HTML fragment on success and a JSON response body on HTTP errors. `navigateToApprovedUrl` must validate the URL per the application's origin/allowlist policy; `replaceBookingPanel` swaps the target UI region. If the application uses Tiles, JSF, or another partial response format, body parsing must follow that protocol.

Do not navigate to arbitrary URLs taken from request parameters. Redirect headers must be produced by a trusted server; if cross-domain navigation is possible, validate the origin or allowlist per application policy.

### 3.2. Embedded Mode and Redirects

If a flow is embedded in a page region and all Ajax events should update only that region, launch the flow with the `mode=embedded` input:

~~~text
/booking?mode=embedded
~~~

In embedded mode, SWF does not issue the default top-level flow execution redirect for Ajax requests. This allows the flow to transition across multiple view-states without reloading the surrounding page.

Embedded mode does not create partial responses on its own. Views still need fragment rendering configuration, for example:

~~~xml
<view-state id="reviewBooking" view="booking/review">
    <transition on="refreshSummary">
        <evaluate expression="bookingService.loadSummary(booking)"
                  result="viewScope.summary" />
        <render fragments="bookingForm:summaryPanel" />
    </transition>
</view-state>
~~~

`<render fragments="..."/>` selects the view region to render. The client must know how to replace that region according to the active view technology. With JSF, use JSF's partial processing/rendering mechanism; with Spring JS/Tiles, configure fragments accordingly.

## 4. Returning Business Errors in Fragments Instead of Throwing Exceptions

A predictable business error should become an action outcome. For instance, a room has just sold out or a promo code is no longer valid. The flow can store a message in `MessageContext`, return an `error` event, and return to the view to render the error fragment.

### 4.1. Action Catching Business Errors and Adding Messages

~~~java
package com.example.booking;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.execution.RequestContext;

public class BookingAction {

    private final BookingService bookingService;

    public BookingAction(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    public String confirm(Booking booking, RequestContext context) {
        try {
            bookingService.confirm(booking);
            return "success";
        } catch (RoomUnavailableException ex) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .source("booking")
                    .code("booking.room.unavailable")
                    .defaultText("Room is no longer available. Please select another room.")
                    .build()
            );
            return "error";
        }
    }
}
~~~

The action converts only known business exceptions into user-facing messages. Do not put stack traces or internal exception details into messages. Unexpected errors such as database unavailability should flow into system logging and exception handling.

### 4.2. Flow Returning to a View with Error Messages

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="reviewBooking" view="booking/review">
        <on-entry>
            <render fragments="bookingForm:messages" />
        </on-entry>
        <transition on="confirm" to="confirmBooking" />
    </view-state>

    <action-state id="confirmBooking">
        <evaluate expression="bookingAction.confirm(booking, flowRequestContext)" />
        <transition on="success" to="bookingConfirmed" />
        <transition on="error" to="reviewBooking" />
    </action-state>

    <end-state id="bookingConfirmed"
               view="externalRedirect:contextRelative:/booking/receipt" />
</flow>
~~~

When the service confirms successfully, the action returns `success` and the flow proceeds to the end-state. When `RoomUnavailableException` occurs, the action adds a message and returns `error`; the flow returns to `reviewBooking`, where `on-entry` requests rendering the message fragment.

If the request was sent via Ajax in embedded mode, the flow can render the error region without navigating the entire page. If not in embedded mode and the flow must redirect to another view-state, the Ajax handler sends a redirect instruction per the configured protocol.

### 4.3. Distinguishing Error Messages from HTTP Error Statuses

For recoverable business errors, the response is typically still a normal render response: a successful HTTP status with a body containing the message fragment. The client swaps the fragment and keeps the user on the current screen.

Do not return HTTP 500 for every validation error. Conversely, do not turn critical system failures into HTTP 200 just to simplify client code. Choose statuses based on error nature and maintain a clear client contract.

| Situation | Usually appropriate handling |
|---|---|
| Missing required field or invalid data | Message/validation fragment; user corrects and resubmits |
| Room already booked by someone else | Business error event; show alternative options |
| User lacks permission | Block via security/service; return appropriate access error |
| Execution key expired or unrecoverable | Restart flow or return session-state error |
| Database/service unavailable | Log exception; return HTTP 5xx and generic message |
| Malformed request or missing required parameter | HTTP 400 or flow error per endpoint contract |

## 5. Handling Exceptions Thrown During Flow Execution

An exception uncaught by actions can be handled by `FlowExecutionExceptionHandler`. SWF provides `TransitionExecutingFlowExecutionExceptionHandler`, allowing an exception type to map to a target state.

This handler places the handled exception and its root cause in flash scope under two keys:

- `flowExecutionException`
- `rootCauseException`

Java Config example registering the handler:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.engine.FlowExecutionExceptionHandler;
import org.springframework.webflow.engine.support.TransitionExecutingFlowExecutionExceptionHandler;

@Configuration
public class FlowErrorConfig {

    @Bean
    public FlowExecutionExceptionHandler flowExceptionHandler() {
        return new TransitionExecutingFlowExecutionExceptionHandler()
            .add(InventoryServiceException.class, "systemError");
    }
}
~~~

Attaching the handler to the flow definition:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <exception-handler bean="flowExceptionHandler" />

    <view-state id="reviewBooking" view="booking/review" />

    <view-state id="systemError" view="booking/system-error">
        <on-entry>
            <render fragments="bookingForm:errorPanel" />
        </on-entry>
    </view-state>
</flow>
~~~

The handler transitions the flow to `systemError` when the matching exception occurs. The error view should show a generic message and guide the user to retry or return to a safe step. Never render raw stack traces, SQL, hostnames, file paths, or sensitive data from `rootCauseException`.

`FlowExecutionExceptionHandler` is a flow-runtime-level extension point. It is more complex than an action returning an event because the handler must bring the execution back to a valid state. For normal business errors, catching exceptions in an action and returning an event remains simpler and easier to test.

## 6. Unhandled Errors in the Flow: FlowHandler and Spring MVC

Some exceptions occur outside what a flow exception handler can catch, such as an expired execution or one that cannot be restored from the repository. At the Servlet/MVC layer, `FlowHandler` provides `handleException(...)` to customize how unhandled `FlowException` instances are processed.

~~~java
package com.example.booking.web;

import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;

import org.springframework.webflow.core.FlowException;
import org.springframework.webflow.execution.repository.NoSuchFlowExecutionException;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleException(
            FlowException exception,
            HttpServletRequest request,
            HttpServletResponse response) {

        if (exception instanceof NoSuchFlowExecutionException) {
            return "contextRelative:/booking/restart";
        }

        return null;
    }
}
~~~

If a resource location is returned, `FlowHandlerAdapter` treats it as a redirect to the error/recovery resource. If `null` is returned, the exception falls back to the adapter's default handling. By default, `NoSuchFlowExecutionException` can be recovered by launching a new execution; other `FlowException` instances propagate to Spring MVC's `ExceptionResolver`.

To install a custom handler for the `booking` flow, register a bean named after the flow ID in the application context:

~~~xml
<bean name="booking"
      class="com.example.booking.web.BookingFlowHandler" />
~~~

`FlowHandler.handleException(...)` returns a **redirect path**, not a JSON error body. If an Ajax client expects a JSON body with a status code, let the exception reach a `HandlerExceptionResolver` or `@RestControllerAdvice` suitable for the Ajax endpoint.

### 6.1. Returning a JSON Error Body via Spring MVC

The example below illustrates an error contract for Ajax endpoints returning JSON. Scope this configuration to the right endpoint group with a Jackson message converter configured:

~~~java
package com.example.web;

import java.util.Collections;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.webflow.core.FlowException;

@RestControllerAdvice
public class FlowAjaxExceptionAdvice {

    @ExceptionHandler(FlowException.class)
    public ResponseEntity<Map<String, String>> handleFlowException(
            FlowException exception) {

        Map<String, String> body = Collections.singletonMap(
            "message",
            "The process was interrupted. Please reload and try again."
        );

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(body);
    }
}
~~~

This is an example for endpoints with a JSON contract. In applications sharing an endpoint for both HTML and Ajax requests, distinguish request types via routing or content negotiation and choose the matching error view/JSON response. Never return `exception.getMessage()` or a stack trace to the client.

If using `DefaultAjaxHandler` when a request must negotiate JSON, you can pass the `ajaxSource` request parameter so the handler still detects it as an Ajax request; `Accept: application/json` then handles JSON response negotiation. This differs from HTML-fragment requests using `Accept: text/html;type=ajax`. Do not use the same `Accept` value for both body formats and expect Spring to guess which format you want.

A JSON response can carry a stable structure such as:

~~~json
{
  "code": "FLOW_EXECUTION_FAILED",
  "message": "The process was interrupted. Please reload and try again.",
  "correlationId": "req-7f31"
}
~~~

`correlationId` is an application-generated log lookup ID. It lets operations teams locate detailed exceptions without exposing internal details in the response.

## 7. Client Handling of Fragments, Redirects, and HTTP Errors

The client should inspect results in order: redirect instruction, HTTP status, and only then read the fragment body. Trying to parse every response as HTML will inject a JSON error body or redirect response into the UI region by mistake.

~~~javascript
async function sendAjaxEvent(url, formData) {
    const response = await fetch(url, {
        method: "POST",
        body: formData,
        credentials: "same-origin",
        headers: {
            "Accept": "text/html;type=ajax"
        }
    });

    const redirectUrl = response.headers.get("Spring-Redirect-URL");

    if (redirectUrl) {
        navigateToApprovedUrl(redirectUrl);
        return;
    }

    if (!response.ok) {
        let errorMessage = "Could not process the request right now.";

        const contentType = response.headers.get("Content-Type") || "";
        if (contentType.indexOf("application/json") >= 0) {
            try {
                const errorBody = await response.json();
                if (errorBody.message) {
                    errorMessage = errorBody.message;
                }
            } catch (ignored) {
                // Invalid or empty JSON body.
            }
        }

        showRequestError(errorMessage);
        return;
    }

    const html = await response.text();
    replaceBookingPanel(html);
}
~~~

In this code:

- `Spring-Redirect-URL` takes precedence over the body because the response is asking the client to navigate.
- `response.ok` checks for HTTP 2xx status codes.
- Error bodies are parsed defensively; if the server returns an HTML error page or empty body, the client uses the fallback message.
- HTML fragments are inserted only into predefined regions. Server-rendered content must still be escaped properly by the view technology.

If using a custom `AjaxHandler`, swap the header names and detection logic to match your configured protocol. If using JSF, let JSF JavaScript handle partial responses and `JsfAjaxHandler` redirect instructions.

The Fetch snippet above follows the HTML fragment contract using `Accept: text/html;type=ajax`. For requests expecting a JSON error contract, send `Accept: application/json` and signal Ajax with the `ajaxSource` request parameter (or a custom handler); the server can then return JSON from an exception resolver. The client must branch on content type between these two formats rather than inserting JSON into an HTML region.

## 8. Testing Redirects and Error Responses

Test at two levels:

1. **Flow execution test**: verify events, states, messages, and exception handling branches.
2. **HTTP/MVC integration test**: verify Ajax detection, redirect headers, status codes, content types, and error bodies.

### 8.1. Flow Test for Business Errors

Use a fake service that throws `RoomUnavailableException`, then send the `confirm` event. The expected outcome is that the flow returns to `reviewBooking` and the error message is present in the message context.

~~~java
public void testUnavailableRoomReturnsToReviewState() {
    MockExternalContext context = new MockExternalContext();
    startFlow(context);

    MockExternalContext confirmContext = new MockExternalContext();
    confirmContext.setAjaxRequest(true);
    confirmContext.setEventId("confirm");
    resumeFlow(confirmContext);

    assertCurrentStateEquals("reviewBooking");
    assertTrue(fakeBookingService.wasConfirmationAttempted());
    assertTrue(getFlowExecutionContext().isActive());
}
~~~

This illustrates the SWF 2.x test fixture structure. Concrete tests should configure the fake to trigger the business error and verify messages via your test harness's `MessageContext` API. `MockExternalContext.setAjaxRequest(true)` simulates the Ajax flag at the flow execution level; it does not test actual Servlet response headers.

### 8.2. HTTP Test for Redirect Headers

With a Spring MVC integration test, send a request carrying the Accept header recognized by `DefaultAjaxHandler`. When the flow requires a redirect, verify the header:

~~~java
mockMvc.perform(post("/booking")
        .param("execution", executionKey)
        .param("_eventId_confirm", "")
        .accept("text/html;type=ajax"))
    .andExpect(status().isOk())
    .andExpect(header().exists("Spring-Redirect-URL"));
~~~

The test snippet illustrates URL and execution parameter naming; adapt it to your application's `FlowUrlHandler` and view event format. If the flow runs in embedded mode and the event only renders a fragment in the same state, the response may omit the redirect header. Pick a transition that genuinely triggers navigation to test redirects.

### 8.3. HTTP Test for Error Bodies

If exceptions are routed to `@RestControllerAdvice`, verify the status and JSON content:

~~~java
mockMvc.perform(post("/booking/ajax")
        .header("Accept", "application/json")
        .param("execution", executionKey)
        .param("_eventId_confirm", ""))
    .andExpect(status().is5xxServerError())
    .andExpect(content().contentTypeCompatibleWith("application/json"))
    .andExpect(jsonPath("$.message").exists());
~~~

`/booking/ajax` here is an illustrative endpoint for the JSON contract. If your application exposes a single flow endpoint, configure an exception resolver or controller advice that distinguishes JSON requests from HTML fragment requests.

### 8.4. Minimum Test Matrix

| Test case | What to verify |
|---|---|
| Successful Ajax event, same view-state | Response contains fragment, no full-page navigation |
| Ajax event entering new view-state in embedded mode | No default flow execution redirect emitted |
| Ajax event requiring redirect in top-level flow | `Spring-Redirect-URL` present |
| Popup view-state redirect | `Spring-Modal-View` present per popup config |
| Known business exception | Message added and error fragment rendered |
| Exception mapped by `FlowExecutionExceptionHandler` | Flow transitions to valid error state |
| Expired execution key | Restart path or defined error route triggered |
| Exception unhandled by flow | Propagates to FlowHandler/MVC exception resolver |
| HTTP 5xx JSON response | Client displays safe message and correlation ID |
| Cross-origin redirect URL | Client refuses navigation if policy allows same-origin only |
| Non-Ajax request | Standard HTML/full-page behavior still works |

## 9. Common Errors and How to Diagnose Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Ajax receives full-page HTML instead of fragment | Flow/view did not select fragment or view resolver lacks partial rendering | Check `<render fragments="..."/>` and Tiles/view technology |
| Response has redirect header but page stays unchanged | Client does not read `Spring-Redirect-URL` | Add client-side navigation logic |
| Ajax request goes undetected | `Accept` header or parameter does not match handler | Inspect `DefaultAjaxHandler` or custom handler |
| Clicking button in embedded flow reloads page | Flow not launched with `mode=embedded` or request undetected as Ajax | Check launch input and Ajax request header |
| Error message never appears | Action did not add message or error fragment not rendered | Check `MessageContext`, target state, and fragment ID |
| Business error returns HTTP 500 | Exception thrown out of action instead of returning result event | Catch known business error, add message, return event |
| Database error displayed as validation error | Overly broad catch turning every exception into a message | Catch only expected business exceptions |
| Client tries to parse redirect response as JSON | Did not inspect redirect header before body | Check redirect before status/body |
| Client injects JSON error into HTML region | Did not check `response.ok` and content type | Branch by status and response format |
| Ajax client receives blank page after exception | Unhandled exception or error response violates contract | Inspect `FlowExecutionExceptionHandler` and MVC resolver |
| Stack trace appears in response | Returning raw exception message or root cause directly | Return generic message and correlation ID |

## 10. Practice Exercise

Build a hotel booking flow with a `reviewBooking` screen updated via Ajax.

Requirements:

1. When the user updates the guest count, render only the `guestSummary` fragment.
2. When booking confirmation succeeds, transition the flow to the receipt page.
3. When the room is sold out, the action catches `RoomUnavailableException`, adds a message to `MessageContext`, returns the `error` event, and renders the `messages` fragment.
4. Launch a variant of the flow with `mode=embedded` and compare with the default top-level flow.
5. Configure `DefaultAjaxHandler` and verify the `Spring-Redirect-URL` header when a redirect occurs.
6. Configure `FlowExecutionExceptionHandler` for a technical exception that safely maps to `systemError`.
7. Write an MVC exception handler returning a JSON error body with HTTP 5xx for exceptions unhandled inside the flow.
8. Write a client that reads redirect headers, checks status, and updates fragments matching the response format.
9. Test redirects, business errors, technical errors, expired executions, and non-Ajax requests.
10. Verify responses contain no stack traces, database details, or sensitive data.

**Completion criteria:** learners distinguish redirect instructions from HTML fragments and error bodies; explain what `AjaxHandler` does; know when to convert errors into result events, when to use `FlowExecutionExceptionHandler`, and when to let Spring MVC handle exceptions. The client must perform one of three behaviors accurately: update a fragment, navigate, or display a controlled error.

## References

- Spring Web Flow 2.5.1 Reference Guide — [Handling Ajax Requests](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): `AjaxHandler`, partial rendering, and Spring MVC/Web Flow integration.
- Spring Web Flow 2.5.1 Reference Guide — [Action Exceptions](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): converting business exceptions into messages and result events; using `exception-handler`.
- Spring Web Flow API — [DefaultAjaxHandler](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/context/servlet/DefaultAjaxHandler.html): Ajax request detection and redirect response headers.
- Spring Web Flow API — [FlowHandlerAdapter](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html): `AjaxHandler` configuration and `FlowException` handling behavior.
- Spring Web Flow API — [FlowExecutionExceptionHandler](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/engine/FlowExecutionExceptionHandler.html): handling exceptions inside flow execution.

*Compatibility note:* Examples are based on Spring Web Flow 2.5.x, Spring Framework 5, and the `javax.servlet` Servlet API. SWF 2.5 requires JSF 2.2 or higher when using Spring Faces. Verify packages, default handlers, view technologies, and Ajax protocols against your application's actual version.
