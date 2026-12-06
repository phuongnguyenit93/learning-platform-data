# Handling Outputs and Outcomes with FlowHandler

A hotel booking flow might guide the user through selecting a room, entering guest details, and confirming. When the booking succeeds, the flow needs to return the booking code to the application so it can redirect the user to a details page. If the user cancels, the application needs to return to the search page. Both results end the flow, yet they lead to two different destinations in Spring MVC.

In Spring Web Flow, **`end-state` defines the ending outcome and the output values returned by the flow**. When an execution terminates, Spring MVC integration can turn that result into a redirect through **`FlowHandler`**. `FlowHandler` is the junction between a specific flow and the rest of the web application: it reads the outcome ID, extracts declared outputs, chooses the next URL, and handles exceptions unhandled by the flow.

This lesson belongs to the **Spring MVC Integration** chapter of the `SPRING_WEB_FLOW` module. After this lesson, you will be able to:

- Distinguish end-state ID, flow output, and `FlowExecutionOutcome`.
- Declare outputs on `end-state` using the `<output>` element.
- Read the outcome ID and output map in `FlowHandler`.
- Write a custom handler extending `AbstractFlowHandler`.
- Register a handler under the right flow ID so `FlowHandlerAdapter` uses it.
- Choose redirect URIs and understand the `servletRelative:`, `contextRelative:`, and `serverRelative:` prefixes.
- Customize input maps and handle exceptions at the MVC layer.
- Distinguish handling outputs via `FlowHandler` from saving outputs into MVC Flash Scope.
- Protect outputs, redirect URLs, and data received by controllers after a flow finishes.

## 1. Three Concepts to Keep Separate

When a flow ends, three related pieces of information exist that are not synonymous:

| Concept | Source | Meaning |
| --- | --- | --- |
| **End-state ID** | `id` of `<end-state>` | Tells which branch ended the flow, such as `bookingConfirmed` or `bookingCancelled` |
| **Flow output** | `<output>` elements of the end-state | Values explicitly returned by the flow, such as `bookingId` or `confirmationNumber` |
| **FlowExecutionOutcome** | Created by Web Flow when execution ends | Object carrying the outcome ID and output map to the integration layer |

`FlowExecutionOutcome` provides two key pieces of information:

- `getId()`: ID of the outcome the flow reached.
- `getOutput()`: `AttributeMap<Object>` containing outputs returned by the end-state.

For instance, if a flow reaches `<end-state id="bookingConfirmed">`, the outcome ID is `bookingConfirmed`. If the end-state declares output `bookingId`, the handler can read that value from `outcome.getOutput().get("bookingId")`.

**Output is the data contract between the flow and its caller.** It is not the entire `flowScope`, not all request parameters, and does not automatically become model attributes in a controller. Only values explicitly declared on the end-state enter the output map.

## 2. Declaring Outputs on end-state

Suppose a flow has a variable `booking` holding the reservation object. The flow has two results: confirmed or cancelled.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="com.example.booking.Booking" />

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <end-state id="bookingConfirmed">
        <output name="bookingId" value="booking.id" />
        <output name="confirmationNumber"
                value="booking.confirmationNumber" />
    </end-state>

    <end-state id="bookingCancelled" />
</flow>
```

In this example:

- `bookingConfirmed` is the outcome ID when booking succeeds.
- `bookingId` is read from the expression `booking.id`.
- `confirmationNumber` is read from `booking.confirmationNumber`.
- `bookingCancelled` terminates the flow without returning any output.

### Reading Outputs from Flow Scope

If you omit the `value` attribute, Web Flow pulls the value from flow scope under the exact output name:

```xml
<end-state id="completed">
    <output name="bookingId" />
</end-state>
```

The declaration above retrieves the `bookingId` variable from flow scope to return. When you want to evaluate a different expression or rename the output, use the `value` attribute:

```xml
<end-state id="completed">
    <output name="bookingId" value="booking.id" />
</end-state>
```

Name outputs according to the contract expected by callers, rather than forcing controllers to know the internal structure of the flow model.

### Distinct Outputs per Outcome

Each `end-state` can return a different set of outputs:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="booking.id" />
</end-state>

<end-state id="bookingCancelled">
    <output name="reason" value="cancelReason" />
</end-state>
```

If the flow finishes with `bookingCancelled`, the handler must not assume output `bookingId` exists. Branch on the outcome ID first and check null/type before using any output.

## 3. FlowExecutionOutcome Carries Results to the MVC Layer

`FlowExecutionOutcome` is created when a flow execution finishes. It is neither a view model nor an HTTP response. It is an integration object letting `FlowHandlerAdapter` and `FlowHandler` know:

1. Which outcome ended the flow.
2. Which outputs the flow returned.

You can visualize the data flow:

```text
Flow definition
  |
  | User confirms
  v
<end-state id="bookingConfirmed">
  <output name="bookingId" value="booking.id" />
  <output name="confirmationNumber"
          value="booking.confirmationNumber" />
  |
  v
FlowExecutionOutcome
  id     = "bookingConfirmed"
  output = {
      bookingId: ...,
      confirmationNumber: ...
  }
  |
  v
FlowHandler.handleExecutionOutcome(...)
  |
  v
Redirect to Spring MVC Controller
```

The handler can pick a different URL for each outcome. That way, the flow definition describes only business results, while destination URLs live in the MVC integration layer. This separation lets you change controller routes without editing flow state/transition logic.

## 4. FlowHandler Is a Spring MVC Extension Point

In Spring MVC, `DispatcherServlet` receives requests and picks a handler. Two components connect Web Flow to the dispatch process:

- `FlowHandlerMapping`: maps request paths to flow IDs in `FlowRegistry`.
- `FlowHandlerAdapter`: invokes `FlowExecutor` to launch/resume executions and handle results.

When you need to customize how a flow is invoked or terminated, implement `FlowHandler`. The interface covers these responsibilities:

| Method | Responsibility |
| --- | --- |
| `getFlowId()` | Returns the flow ID served by the handler; may return `null` if the caller determines the ID |
| `createExecutionInputMap(request)` | Builds an input map for a new execution from the HTTP request |
| `handleExecutionOutcome(outcome, request, response)` | Handles the outcome when the flow finishes and returns a redirect location |
| `handleException(exception, request, response)` | Handles Web Flow exceptions not handled by the flow itself |

Typically, extend `AbstractFlowHandler` and override only the methods you need:

```java
public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        // Choose redirect based on outcome.
        return null;
    }
}
```

The remaining methods have default implementations. When a handler does not handle an outcome and returns `null`, `FlowHandlerAdapter` falls back to its default behavior.

> Java examples in this lesson use the `jakarta.servlet` Servlet namespace suitable for Jakarta-based Web Flow versions. In older Web Flow 2.x apps on Java EE, the corresponding import may be `javax.servlet`.

## 5. Configuring FlowHandlerMapping and FlowHandlerAdapter

A minimal XML configuration for Spring MVC:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
            id="hotels/booking"
            path="/WEB-INF/flows/hotels/booking.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>

<bean name="hotels/booking"
      class="com.example.booking.BookingFlowHandler" />
```

The crucial point is that **the custom `FlowHandler` bean name must match the flow ID it applies to**. In the example, the flow ID is `hotels/booking`, so the handler bean is also named `hotels/booking`.

`FlowHandlerMapping` maps request path `/hotels/booking` to the flow with that ID in the registry. When the request is dispatched to `FlowHandlerAdapter`, the adapter uses the matching custom handler if present; if none exists, defaults are used.

### When Should You Override getFlowId?

`FlowHandler.getFlowId()` lets the handler specify a flow ID explicitly. If the handler returns `null`, the ID can be determined by the caller/URL mapping. In standard configuration, `FlowHandlerMapping` derives the flow ID from the request path and looks up the flow in the registry.

Do not confuse `FlowHandler.getFlowId()` with `FlowUrlHandler.getFlowId(request)`: the URL handler API is responsible for extracting the flow ID from the request URL. If you need to change URL-to-flow mapping rules application-wide, look at `FlowUrlHandler`; if you only need to customize one flow, a custom `FlowHandler` is usually enough.

## 6. Reading Outcomes and Returning Per-Result Redirects

The following example sends the user to the confirmation page on booking success, or back to the search page on cancellation:

```java
package com.example.booking.web;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;
import org.springframework.web.util.UriComponentsBuilder;

public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("bookingConfirmed".equals(outcome.getId())) {
            Object bookingId = outcome.getOutput().get("bookingId");
            if (bookingId == null) {
                return "contextRelative:/booking/problem";
            }

            return "contextRelative:" + UriComponentsBuilder
                    .fromPath("/booking/confirmation")
                    .queryParam("bookingId", bookingId)
                    .build()
                    .encode()
                    .toUriString();
        }

        if ("bookingCancelled".equals(outcome.getId())) {
            return "contextRelative:/hotels/search";
        }

        // Do not handle this outcome; let FlowHandlerAdapter use default behavior.
        return null;
    }
}
```

Reading the logic:

1. Compare `outcome.getId()` against the end-state IDs.
2. Only when the outcome is `bookingConfirmed`, read `bookingId` from the output map.
3. If a required output is missing, route to a safe error page.
4. Use `UriComponentsBuilder` to build the URL and encode query parameters.
5. If the outcome is `bookingCancelled`, redirect to the search page.
6. For any other outcome, return `null` so the adapter applies default handling.

### The Output Map Does Not Always Have Every Key

Never read outputs blindly without checking:

```java
String bookingId = outcome.getOutput().get("bookingId").toString();
```

If the user cancels and that end-state does not declare `bookingId`, the line above throws a `NullPointerException`. Switch on the outcome first, then read only outputs promised by that outcome.

## 7. Customizing the Input Map When Launching a Flow

`FlowHandler` does not only handle completion outcomes. It can also control inputs when a flow is launched:

```java
import jakarta.servlet.http.HttpServletRequest;

import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public MutableAttributeMap<Object> createExecutionInputMap(
            HttpServletRequest request) {

        MutableAttributeMap<Object> input = new LocalAttributeMap<>();
        String hotelId = request.getParameter("hotelId");

        if (hotelId != null && hotelId.matches("[0-9]+")) {
            input.put("hotelId", Long.valueOf(hotelId));
        }

        return input;
    }
}
```

By default, request parameters are provided as flow inputs when starting an execution. Override `createExecutionInputMap` when you want strict control over which inputs enter the flow—for example, accepting only `hotelId` and ignoring parameters outside the contract.

However, checking ID syntax does not prove the user is authorized to access that hotel. The flow/service must still verify existence, status, and access permissions. Never treat sensitive browser parameters as trusted data merely because they passed through the input map.

## 8. FlowHandler Handles Exceptions Unhandled by the Flow

The `handleException` method lets you customize the response when an exception escapes the flow engine:

```java
import org.springframework.webflow.core.FlowException;
import org.springframework.webflow.execution.repository.NoSuchFlowExecutionException;

@Override
public String handleException(
        FlowException exception,
        HttpServletRequest request,
        HttpServletResponse response) {

    if (exception instanceof NoSuchFlowExecutionException) {
        return "contextRelative:/booking/restart";
    }

    return "contextRelative:/error/flow";
}
```

This illustrates a simple routing policy; real applications must decide which exceptions are recoverable and which must propagate to general error handling.

Important defaults:

- When a browser accesses an ended or expired execution and triggers `NoSuchFlowExecutionException`, default `FlowHandlerAdapter` may relaunch the flow.
- Other unhandled Web Flow exceptions propagate to Spring MVC's `HandlerExceptionResolver` infrastructure.
- A custom `handleException` can return a redirect location for a specific exception.
- If the handler returns `null`, the exception falls back to caller/default handling.

Do not use `handleException` to hide every failure by redirecting to the home page. That destroys diagnostic context and turns business or programming bugs into confusing behavior. Log a correlation ID and exception type without logging sensitive data.

## 9. Redirect Location Rules

The string returned from `handleExecutionOutcome` or `handleException` is a **resource location for redirecting**, not a JSP/Thymeleaf view name.

Spring Web Flow supports these forms:

| Return form | Interpretation |
| --- | --- |
| `/booking/confirmation` | Default relative to the current servlet mapping |
| `servletRelative:/booking/confirmation` | Relative to the current servlet |
| `contextRelative:/booking/confirmation` | Relative to the web application context path |
| `serverRelative:/booking/confirmation` | Relative to the server root |
| `https://example.com/booking` | Absolute URL |

If an application mounts `DispatcherServlet` at `/spring/*`, a servlet-relative path differs from a context-relative path. When redirecting to an application route independent of servlet mapping, `contextRelative:` is usually clearer.

### Avoid Creating Open Redirects

Never return a user-supplied URL directly:

```java
// Unsafe: client-controlled URL could point outside the application.
return request.getParameter("returnUrl");
```

Instead:

- Pick redirects from an allowlist of routes.
- Use only validated output data to construct path/query parameters.
- Encode data when embedding it in URLs.
- Never allow arbitrary request parameters to dictate host or protocol.
- If an external redirect is mandatory, verify the host against an allowlist.

## 10. FlowHandler vs. Direct Redirect from end-state

Not every flow needs a custom `FlowHandler`. There are two common ways to navigate after completion:

| Approach | Where destination is declared | When appropriate |
| --- | --- | --- |
| Custom `FlowHandler` | Java handler for the flow | Multiple outcomes, need to read outputs, select controllers/routes, or apply custom policy |
| `end-state` with redirect view | Flow XML | Fixed, simple destination appropriate for the flow definition to direct itself |

Example redirect declared inside a flow:

```xml
<end-state id="finish"
           view="externalRedirect:summary">
    <output name="confirmationNumber"
            value="booking.confirmationNumber" />
</end-state>
```

This keeps the redirect target directly inside the flow definition. If the target varies by outcome or requires complex routing logic, `FlowHandler` cleanly separates navigation from the flow.

Do not configure both approaches expecting them to chain automatically. Pick a single place responsible for final navigation and test the actual response.

## 11. Saving Flow Outputs into Spring MVC Flash Scope

Another case is when a flow finishes with a redirect and the destination controller needs to show a one-time notice, such as a confirmation number. Spring Web Flow has an option to store outputs into MVC Flash Scope when an `end-state` performs a redirect.

This feature is disabled by default for backwards compatibility. Enable it on `FlowHandlerAdapter`:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
    <property name="saveOutputToFlashScopeOnRedirect" value="true" />
</bean>
```

Flow declaring outputs:

```xml
<end-state id="finish" view="externalRedirect:summary">
    <output name="confirmationNumber"
            value="booking.confirmationNumber" />
</end-state>
```

When the redirect occurs, outputs are placed into MVC Flash Scope so the very next request can read them. This fits short-lived data displayed after a redirect, such as completion banners or confirmation codes.

Distinction:

- **Custom `FlowHandler`:** receives `FlowExecutionOutcome` directly and chooses the redirect.
- **MVC Flash Scope:** preserves outputs across a single redirect for the target controller/view to read.
- **Flow scope:** lives for the duration of the execution and ends with the flow; it does not automatically become MVC flash attributes.

Do not use Flash Scope for long-term storage or data needed across multiple subsequent requests. For transactional details, the controller should load data from a service/database using an authorization-checked ID.

## 12. Overall Processing Flow in Spring MVC

```mermaid
sequenceDiagram
    actor U as User
    participant D as DispatcherServlet
    participant M as FlowHandlerMapping
    participant A as FlowHandlerAdapter
    participant X as FlowExecutor
    participant F as FlowExecution
    participant H as Custom FlowHandler
    participant C as MVC Controller

    U->>D: POST final event of flow
    D->>M: Find handler by request path
    M-->>D: Flow mapping
    D->>A: Dispatch flow request
    A->>X: Resume execution
    X->>F: Process event and transition
    F-->>X: Execution ended + outcome/output
    X-->>A: FlowExecutionOutcome
    A->>H: handleExecutionOutcome(outcome, request, response)
    H-->>A: Redirect location
    A-->>D: Redirect response
    D-->>U: HTTP redirect
    U->>D: GET target route
    D->>C: Invoke controller
    C-->>U: Result page
```

`FlowHandler` does not replace `FlowExecutor`. The handler governs how a single flow integrates with servlet requests/responses; `FlowExecutor` remains responsible for executing the flow.

## 13. Testing Outputs and FlowHandler

Test at least three layers:

1. **Flow execution test:** verify the flow reaches the right `end-state` and the output map holds expected keys/values.
2. **FlowHandler unit test:** construct matching outcomes and verify the handler returns the expected redirect location.
3. **Spring MVC integration test:** complete the flow over HTTP and verify the redirect response, flash attributes, and destination controller.

Test matrix:

| Scenario | Expected result |
| --- | --- |
| Outcome `bookingConfirmed` with `bookingId` | Redirects to confirmation page with the right ID |
| Outcome `bookingCancelled` | Redirects to search page |
| Outcome not handled by handler | Handler returns `null`; adapter uses default |
| Success outcome missing `bookingId` | Routes to safe error page or clear fallback |
| Output contains special characters | URL is encoded properly |
| Output contains sensitive data | Sensitive data is not placed into the URL |
| Flow finishes via end-state redirect | Response redirects to target |
| `saveOutputToFlashScopeOnRedirect` enabled | Output appears in MVC Flash Scope on the next request |
| Expired execution key | Recovery follows `NoSuchFlowExecutionException` policy |
| Flow throws another exception | Exception propagates to appropriate handler/resolver |
| Invalid redirect URI | Rejected or routed to safe route |
| User lacks access to booking ID | Target controller/service denies access even after redirect |

### Handler Test Example

You can test outcome branches independently of the browser by building a `FlowExecutionOutcome` with an ID and output map:

```java
FlowExecutionOutcome outcome =
        new FlowExecutionOutcome("bookingConfirmed", outputMap);

String location = handler.handleExecutionOutcome(
        outcome, request, response);

assertTrue(location.startsWith("/booking/confirmation"));
```

`outputMap`, `request`, and `response` are created using test fixtures/mocks suitable for your project's test framework. This test verifies route selection logic; it does not prove `FlowHandlerMapping` picked the bean or that `FlowHandlerAdapter` dispatched a real request. Those require an MVC integration test.

## 14. Common Mistakes When Handling Outputs

| Symptom | Cause | Solution |
| --- | --- | --- |
| `outcome.getOutput()` lacks key | `end-state` missed `<output>` or ended on another branch | Declare outputs per `end-state` and check outcome ID |
| Handler always takes default branch | Wrong `end-state` ID comparison | Use the exact `id` of the `end-state` |
| Custom handler never invoked | Bean name does not match flow ID | Register the handler with the exact flow ID as its name |
| Controller does not see outputs | Assumed outputs automatically become model attributes | Use `FlowHandler` or enable MVC Flash Scope for redirects |
| Redirect uses wrong context path | Used servlet-relative path when context-relative was needed | Use an explicit prefix |
| URL breaks on special characters | Concatenated query parameters as raw strings | Use a URI builder/encoder |
| Every outcome redirects to home page | Handler fails to distinguish outcomes | Handle each outcome explicitly with clear fallbacks |
| Exceptions are swallowed | `handleException` redirects on all errors | Handle only specific policies; let other errors reach resolvers |
| Controller reads ID without authorization | Trusted output ID as proof of access rights | Re-authorize in service/controller |
| Redirect URL controlled by client | Used `returnUrl` directly | Allowlist routes/hosts and encode parameters |

## 15. Hands-On Exercise: Completing a Booking Workflow

Build the `hotels/booking` flow with two results: `bookingConfirmed` and `bookingCancelled`.

1. Declare flow variable `booking` and states for entering guest details, reviewing, and confirming.
2. On `end-state` `bookingConfirmed`, return `bookingId` and `confirmationNumber`.
3. On `end-state` `bookingCancelled`, return `reason` if business rules require cancellation info.
4. Create `BookingFlowHandler` extending `AbstractFlowHandler`.
5. In `handleExecutionOutcome`, handle confirmation and cancellation outcomes separately.
6. Use a URI builder to construct the redirect to `/booking/confirmation?bookingId=...`.
7. Register the handler bean with name `hotels/booking`.
8. Verify the destination controller loads the booking from a service and checks that the current user is authorized to view it.
9. Test missing outputs, unsupported outcomes, expired executions, and business exceptions.
10. Try an `end-state` redirect combined with `saveOutputToFlashScopeOnRedirect` to show the confirmation number once.
11. Write unit tests for the handler and an MVC integration test for the actual redirect.

**Self-assessment questions:**

- How does `FlowExecutionOutcome.getId()` differ from `getOutput()`?
- Why should a flow return only the outputs callers genuinely need?
- When should you use a custom `FlowHandler` instead of `externalRedirect` on an `end-state`?
- Why must the handler bean name match the flow ID?
- How can `createExecutionInputMap` reduce the request data passed into a flow?
- What happens if a handler method returns `null`?
- How does `contextRelative:` differ from the default servlet-relative path?
- When is `saveOutputToFlashScopeOnRedirect` useful?
- Why must the target controller still check authorization after receiving a booking ID from output?
- How do you prevent open redirects when a handler returns a URL?

## 16. References

- [Spring Web Flow 3.0.2 Reference Guide — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#spring-mvc-integration): `FlowHandler`, outcome handling, redirect prefixes, and MVC Flash Scope.
- [Spring Web Flow 3.0.2 Reference Guide — The output Element](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#the-output-element): declaring outputs on `end-state` and specifying source expressions.
- [FlowHandler API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/servlet/FlowHandler.html): handler contract, input maps, outcomes, and exceptions.
- [AbstractFlowHandler API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/servlet/AbstractFlowHandler.html): base class for overriding required hooks.
- [FlowExecutionOutcome API — Spring Web Flow](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionOutcome.html): `getId()` and `getOutput()`.

## Key Takeaways

A flow terminates at an `end-state` and returns an **outcome ID along with an output map**. The `<output>` element defines the exact values returned; `FlowExecutionOutcome` carries the outcome and outputs to the Spring MVC layer. A custom `FlowHandler` can read the result, choose a redirect, customize the input map, and handle exceptions not caught by the flow. Register the handler with a bean name matching the flow ID, use the appropriate redirect prefix, and never put sensitive data or client-controlled URLs into redirects. If you only need to pass outputs across a single redirect for a controller to show a notice, consider MVC Flash Scope with `saveOutputToFlashScopeOnRedirect`. The target controller and service must still enforce access checks and load business data from a trusted source.
