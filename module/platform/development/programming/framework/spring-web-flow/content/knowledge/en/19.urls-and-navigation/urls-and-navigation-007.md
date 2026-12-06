# Handling Termination Outcomes to Return to an MVC Controller or Another Page

In **Spring Web Flow**, a flow typically orchestrates a journey with a starting point, multiple input steps, and a final outcome. For example, a booking process may end in a successful confirmation, a user cancellation, or a rejection due to no availability. After the flow ends, the application usually needs to send the user to another page: a Spring MVC controller showing booking details, a list page, a dashboard, or an external website.

Spring Web Flow provides two main ways to perform this handoff:

- Use a **custom `FlowHandler`** to inspect `FlowExecutionOutcome` and decide the redirect URL based on the flow's outcome.
- Declare **`externalRedirect:`** on a `view-state` or `end-state` when the destination is already known inside the flow definition.

A flow can also declare outputs on each `end-state`. This output is the data contract received by the adapter or handler when the flow terminates. This lesson belongs to the **URLs and Navigation** chapter and focuses on reading outcomes, exporting data intentionally, transitioning from a flow to an MVC controller or another page, distinguishing internal and external redirects, passing outputs via Spring MVC Flash Scope, and testing the entire handoff process.

## 1. What Happens When a Flow Ends?

An `end-state` terminates the active flow session. If it is the root flow session, the entire flow execution ends and Spring Web Flow produces a **flow execution outcome**. The outcome consists of:

- `id`: the ID of the `end-state` that was reached.
- `output`: the output attributes declared by that end-state.

Example:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="booking.id" />
    <output name="confirmationNumber"
            value="booking.confirmationNumber" />
</end-state>

<end-state id="bookingCancelled" />
```

When the flow ends at `bookingConfirmed`, the outcome has ID `bookingConfirmed` and its output contains `bookingId` and `confirmationNumber`. When it ends at `bookingCancelled`, the outcome has ID `bookingCancelled` and no output is declared.

`FlowExecutionOutcome` is the object Spring Web Flow uses to represent that result:

```java
String outcomeId = outcome.getId();
AttributeMap<Object> output = outcome.getOutput();

Object bookingId = output.get("bookingId");
```

The outcome ID indicates **which business branch completed**; the output carries data to hand off to the next step. Do not infer business data from URL names or try to read the entire flow scope after the execution has already ended.

### Subflow and root flow `end-state`s differ

If an `end-state` terminates a subflow, the flow execution has not yet ended. Web Flow pops the child flow session off the execution stack and returns an outcome event to the parent flow so the parent continues navigating. Only when the root flow session ends is the outcome passed to Spring MVC `FlowHandlerAdapter` as the completed result of the execution.

```mermaid
flowchart TD
    A["Root flow calls subflow"] --> B["Subflow runs"]
    B --> C["Subflow end-state"]
    C --> D["Returns outcome event to parent flow"]
    D --> E["Root flow continues"]
    E --> F["Root end-state"]
    F --> G["FlowExecutionOutcome"]
    G --> H["FlowHandlerAdapter"]
    H --> I["MVC controller or another URL"]
```

Therefore, do not place redirect-to-controller logic on a subflow's `end-state` if the intent is to terminate the entire workflow. Subflows should return outcomes to the parent flow; the root flow decides when to hand off outside.

## 2. Declaring Outputs on an `end-state`

`output` declares an attribute returned by the flow when terminating at a specific `end-state`. Booking flow example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <input name="hotelId" type="java.lang.Long" required="true" />

    <on-start>
        <evaluate expression="bookingService.createDraft(hotelId)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="enterDetails" view="booking/details">
        <transition on="review" to="reviewBooking" />
    </view-state>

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

Outputs are declared inside `end-state` because each outcome can return a different set of data. In this example, the confirmation branch returns the booking ID and confirmation code; the cancellation branch does not need to return those two values.

If `value` is omitted, the output is taken from a flow scope variable with the same name as the output. When you need to rename it or compute a different value, use `value` to specify the source expression:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="booking.id" />
    <output name="displayName"
            value="booking.hotel.displayName" />
</end-state>
```

### Export only necessary data

Flow output is a contract with the rest of the application. You should export:

- Resource IDs that the controller needs to reload.
- Confirmation codes or display statuses.
- A few small values needed for navigation.

Avoid exporting entire entity graphs, authentication credentials, payment data, or internal flow objects. The controller should reload display data from a service by ID and check access permissions for the current user.

## 3. `FlowHandler` as an Extension Point for Post-Termination Handoff

In a Servlet/Spring MVC environment, `FlowHandler` is the extension point to customize how a flow is invoked and handled upon termination. A handler can:

1. Determine the flow ID to execute.
2. Build the input map for a new execution.
3. Handle `FlowExecutionOutcome` when the flow ends.
4. Handle exceptions not handled by the flow.

Normally, you simply extend `AbstractFlowHandler` and override only the methods you truly need. Unoverridden methods retain default behavior.

Key method for this lesson:

```java
public String handleExecutionOutcome(
        FlowExecutionOutcome outcome,
        HttpServletRequest request,
        HttpServletResponse response)
```

This method returns a string describing the resource to redirect to. Returning `null` means the handler did not handle the outcome and lets `FlowHandlerAdapter` apply default behavior.

## 4. Configuring `FlowHandlerMapping` and `FlowHandlerAdapter`

Spring MVC needs to know which requests belong to flows and which adapter executes flows. Typical XML configuration:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

`FlowHandlerMapping` maps URL paths to flow definitions in `FlowDefinitionRegistry`. For example, `/hotels/booking` looks up a flow with ID `hotels/booking`. `FlowHandlerAdapter` receives the mapped handler and orchestrates starting or resuming executions.

When a request arrives for a flow:

1. `DispatcherServlet` locates a handler via its `HandlerMapping`s.
2. `FlowHandlerMapping` identifies the flow ID from the URL or corresponding handler.
3. `FlowHandlerAdapter` uses `FlowExecutor` to start a new execution or resume an existing one.
4. When the root flow finishes, the adapter receives the outcome.
5. The adapter calls `FlowHandler.handleExecutionOutcome(...)` if the corresponding handler overrides it.
6. The handler returns a redirect URL; the adapter sends an HTTP redirect to the target resource.

`FlowHandlerAdapter` is the Spring MVC adapter for flows, not a business controller where you manually write flow endpoints. Regular controllers still handle requests after redirecting to their URLs.

## 5. Registering a Custom `FlowHandler` by Flow ID

The bean name of a custom `FlowHandler` must match the ID of the flow it manages. For example:

```xml
<bean name="hotels/booking"
      class="com.example.booking.BookingFlowHandler" />
```

With this mapping, requests targeting flow ID `hotels/booking` use `BookingFlowHandler` to handle inputs, outcomes, or exceptions depending on which methods are overridden.

You can declare the handler using a component annotation as long as the bean name matches:

```java
@Component("hotels/booking")
public class BookingFlowHandler extends AbstractFlowHandler {
    // Override necessary callbacks.
}
```

If the bean name does not match the flow ID, the handler may not be found and the adapter falls back to default behavior. When debugging, check the flow ID inferred by the mapping and the actual bean name in the Spring application context.

## 6. Example: Transitioning to an MVC Controller by Outcome

Suppose the booking flow has two outcomes:

- `bookingConfirmed`: navigate to a controller showing booking details.
- `bookingCancelled`: return to the hotel list.

Custom handler:

```java
package com.example.booking.web;

import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;

import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("bookingConfirmed".equals(outcome.getId())) {
            Object bookingId = outcome.getOutput().get("bookingId");
            return "contextRelative:/booking/show?bookingId=" + bookingId;
        }

        if ("bookingCancelled".equals(outcome.getId())) {
            return "contextRelative:/hotels";
        }

        return "contextRelative:/";
    }
}
```

`handleExecutionOutcome` receives the outcome after the root flow terminates. The handler chooses the destination based on the outcome ID and can read data from `outcome.getOutput()`.

Target controller:

```java
@Controller
public class BookingController {

    private final BookingService bookingService;

    public BookingController(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @GetMapping("/booking/show")
    public String showBooking(
            @RequestParam("bookingId") Long bookingId,
            Model model,
            Principal principal) {

        BookingSummary summary =
            bookingService.findSummaryForUser(bookingId, principal.getName());
        model.addAttribute("booking", summary);
        return "booking/show";
    }
}
```

The controller reloads the summary by ID and current user. This keeps flow outputs small while letting the service enforce ownership/authorization before returning data.

In this example, `bookingId` is a long integer so string concatenation introduces no special URL characters. If an output contains arbitrary strings, encode query parameters properly with `UriComponentsBuilder` or a URI builder; never concatenate user-controlled strings directly into a redirect URL.

## 7. Which URL Formats Does `FlowHandler` Return?

The string returned by `handleExecutionOutcome` is interpreted using redirect prefixes:

| Prefix | Meaning |
| --- | --- |
| No prefix, e.g. `/hotels/index` | Defaults to relative to current servlet mapping |
| `servletRelative:` | Relative to current servlet |
| `contextRelative:` | Relative to web application context path |
| `serverRelative:` | Relative to server root |
| `http://` or `https://` | Full URL to resource |

Examples:

```java
return "servletRelative:/booking/show";
return "contextRelative:/hotels";
return "serverRelative:/portal/home";
return "https://partner.example.com/return";
```

If the application is deployed under context path `/shop` and wants to reach a controller in the same application, `contextRelative:/booking/show` clearly specifies the target relative to the web application context. Without a prefix, `/booking/show` is interpreted relative to the current servlet mapping, which can produce an unexpected URL when `DispatcherServlet` is not mapped at `/`.

These prefixes are also supported inside flow definitions via the `externalRedirect:` directive on `view-state` or `end-state`.

## 8. When to Use `externalRedirect:` Directly in the Flow Definition?

When the destination is fixed and does not need Java logic branching on outcomes, you can declare the redirect directly on the `end-state`:

```xml
<end-state id="showCatalog"
           view="externalRedirect:contextRelative:/catalog" />

<end-state id="visitPartner"
           view="externalRedirect:https://partner.example.com/return" />
```

`externalRedirect:` tells Web Flow to send the browser to a resource outside the flow. The destination can be a controller in the same application, a servlet resource, or another website.

### Redirecting to an MVC controller with outputs

A flow can declare outputs on an `end-state` that redirects:

```xml
<end-state id="finish"
           view="externalRedirect:summary">
    <output name="confirmationNumber"
            value="booking.confirmationNumber" />
</end-state>
```

This is concise when:

- The destination does not depend on many business branches.
- The URL belongs naturally in the flow definition.
- The target controller needs to receive outputs via Spring MVC Flash Scope.

To have the adapter automatically save flow outputs to MVC flash scope, enable:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
    <property name="saveOutputToFlashScopeOnRedirect" value="true" />
</bean>
```

`saveOutputToFlashScopeOnRedirect` is **disabled by default** for backward compatibility. When enabled, flow outputs are saved into MVC flash scope prior to an internal servlet-relative redirect so the target controller/view can read them on the next request. For example, `externalRedirect:summary` targets a resource relative to the current servlet mapping; if choosing another prefix, verify it belongs to a redirect type where the adapter supports propagating outputs.

Controller:

```java
@GetMapping("/booking/summary")
public String summary(
        @ModelAttribute("confirmationNumber") String confirmationNumber,
        Model model) {
    BookingSummary summary =
        bookingService.findSummaryByConfirmationNumber(confirmationNumber);
    model.addAttribute("booking", summary);
    return "booking/summary";
}
```

In a real application, if the flash attribute might be absent or of the wrong type, the controller should handle that case explicitly. Do not use MVC flash scope as long-term state storage; it is transient data passed across a redirect.

## 9. `FlowHandler` or `externalRedirect:`?

Both mechanisms can take the user out of a flow, but they suit different needs:

| Criterion | Custom `FlowHandler` | `externalRedirect:` |
| --- | --- | --- |
| Where declared | Java bean bound to flow ID | Flow XML on `view-state`/`end-state` |
| Deciding destination | Can use outcome ID, output, request, or response | Destination declared in flow definition |
| Branching logic | Ideal when multiple outcomes have distinct targets | Ideal when target is fixed |
| Coupling | Flow definition stays free of concrete controller URLs | Flow definition knows target URL |
| Passing outputs | Handler can read outputs and build URL; can use MVC flash depending on adapter/config | Can use `saveOutputToFlashScopeOnRedirect` for controller to read outputs |
| Testing | Handler unit tests and MVC integration tests | Flow execution tests and redirect integration tests |

Guidelines for choosing:

- Use `FlowHandler` when `confirmed`, `cancelled`, `expired`, or other outcomes need distinct destinations.
- Use `externalRedirect:` when an `end-state` always navigates to the same page.
- Use MVC flash output when the target controller needs small data after a redirect and you do not want it in the query string.
- Use flow output mappings to explicitly define handed-off data in both cases.

## 10. Default Behavior Without a Custom `FlowHandler`

Not every flow needs a custom handler. When `handleExecutionOutcome` is not overridden or returns `null`, `FlowHandlerAdapter` applies default behavior.

In standard Spring MVC configuration:

- When a flow ends without sending a final response, the adapter may start a new execution of the same flow.
- Outputs from the just-ended execution are passed as inputs to the new execution per default handling.
- When a client accesses a finished or expired execution and `NoSuchFlowExecutionException` occurs, the default handler attempts to restart the flow.
- Other exceptions are typically delegated to Spring MVC `ExceptionResolver`s unless handled by a custom handler.

This behavior is convenient for restartable flows, yet may be undesirable when business requirements call for moving to a specific controller page. When you need outcome-driven redirects, override `handleExecutionOutcome` and return an explicit URL.

**Do not confuse default restart with redirecting to a controller.** Returning `null` from a handler delegates to the adapter; it does not mean the flow automatically finds a controller matching the outcome ID.

## 11. Customizing the Input Map When Launching a Flow

`FlowHandler` also has `createExecutionInputMap(HttpServletRequest request)`. By default, current request parameters are placed into the flow input map. You can override it when you only want to accept a specific set of allowed inputs:

```java
public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public MutableAttributeMap<Object> createExecutionInputMap(
            HttpServletRequest request) {

        LocalAttributeMap<Object> input = new LocalAttributeMap<>();
        String hotelId = request.getParameter("hotelId");

        if (hotelId != null) {
            input.put("hotelId", Long.valueOf(hotelId));
        }
        return input;
    }
}
```

This example passes only `hotelId` into the flow. In a real application, handle conversion errors, missing inputs, and authorization. The flow should also declare `<input name="hotelId" type="java.lang.Long" required="true" />` to define the contract on the flow side.

Do not use `createExecutionInputMap` to blindly trust every client parameter. Inputs must still be validated in services and according to security rules.

## 12. Customizing Flow ID and Handler Mapping

By default, the Flow ID can be inferred from the request's `pathInfo`. For example, `/app/hotels/booking` can map to flow ID `hotels/booking`.

If the URL does not mirror the flow ID directly, a custom handler can override `getFlowId()`:

```java
public class CheckoutFlowHandler extends AbstractFlowHandler {

    @Override
    public String getFlowId() {
        return "checkout";
    }
}
```

A handler can customize both inputs and outcomes while keeping mappings clear. The handler's bean name still needs to correspond to the flow it applies to.

## 13. Returning Data Safely via `FlowExecutionOutcome`

`FlowExecutionOutcome.getOutput()` is an `AttributeMap<Object>`. Thus outputs can hold many object types, though you should restrict them to small, stable values.

Example to avoid:

```xml
<end-state id="bookingConfirmed">
    <output name="booking" value="booking" />
</end-state>
```

Exporting an entire entity can:

- Couple the flow and the controller.
- Pull along lazy associations or large object graphs.
- Become incompatible after deployments.
- Expose internal fields or sensitive data across boundaries.

Prefer exporting:

```xml
<end-state id="bookingConfirmed">
    <output name="bookingId" value="booking.id" />
    <output name="confirmationNumber"
            value="booking.confirmationNumber" />
</end-state>
```

The controller reloads the summary by ID. If outputs are placed in a URL query, encode each value. If outputs should not appear in URLs or need to preserve richer values, use MVC flash scope via adapter configuration or a suitable server-side state store.

## 14. Handling Multiple Outcomes in One Handler

A flow can have multiple `end-state`s. Use a `switch` or clear branches to handle all expected outcomes:

```java
@Override
public String handleExecutionOutcome(
        FlowExecutionOutcome outcome,
        HttpServletRequest request,
        HttpServletResponse response) {

    switch (outcome.getId()) {
        case "bookingConfirmed":
            return confirmedLocation(outcome);
        case "bookingCancelled":
            return "contextRelative:/hotels";
        case "bookingExpired":
            return "contextRelative:/booking/expired";
        default:
            return "contextRelative:/";
    }
}

private String confirmedLocation(FlowExecutionOutcome outcome) {
    Object bookingId = outcome.getOutput().get("bookingId");
    if (bookingId == null) {
        return "contextRelative:/booking/problem";
    }
    return "contextRelative:/booking/show?bookingId=" + bookingId;
}
```

The default branch handles outcomes added later. For systems that must catch misconfigurations early, log unrecognized outcomes and route to an appropriate error page instead of silently sending users to the home page.

If `bookingId` is mandatory data, treat a missing output as a contract violation and record it via logs/metrics. Never force the target controller to guess which outcome occurred.

## 15. Redirecting to External Websites and Open Redirect Protection

Spring Web Flow supports redirecting to full `http://` or `https://` URLs. This is useful when handing off to payment gateways, partner systems, or external authentication pages.

However, never take an arbitrary destination URL from a request and return it directly from `FlowHandler` or embed it in `externalRedirect:`. If an attacker controls the URL, the application becomes an open redirect, abusing a trusted domain to phish users.

Safe practices:

- Use an allowlist of permitted hosts/paths.
- Prefer fixed URLs stored in application configuration.
- When selecting a target by partner, use a partner code to look up the URL from server-side config.
- Never concatenate unencoded data into query strings.
- Never use a flow output as a target URL if that output can be manipulated by the client.
- Validate scheme and host before returning a redirect.

Example:

```java
private String partnerReturnLocation(String partnerCode) {
    if ("PAYMENT_A".equals(partnerCode)) {
        return "https://pay-a.example.com/return";
    }
    if ("PAYMENT_B".equals(partnerCode)) {
        return "https://pay-b.example.com/return";
    }
    return "contextRelative:/payment/error";
}
```

The URL is chosen from server-side configuration rather than taken verbatim from a query parameter.

## 16. Exceptions During Handoff and `FlowHandler.handleException`

Beyond outcomes, `FlowHandler` can override `handleException(FlowException, request, response)` to handle exceptions not caught by Web Flow.

Example:

```java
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
```

This example illustrates the extension point, though you must check exact exception types and application policies. Returning `null` falls back to default exception handling. Unhandled errors should propagate to Spring MVC exception resolvers or your configured error-handling mechanism.

Do not use an exception handler to swallow every error by redirecting to the home page. Business errors, expired executions, programming bugs, and infrastructure failures require distinct handling and logging.

## 17. PRG and Redirects After Flow Termination

Spring Web Flow uses **POST-REDIRECT-GET** by default when entering a view-state. After handling an event from a POST form, the browser is redirected to the execution URL and renders the view via GET. This keeps refresh and Back predictable.

When a flow ends, redirecting to a controller follows the same principle:

```mermaid
sequenceDiagram
    participant Browser
    participant Flow as Spring Web Flow
    participant Handler as FlowHandlerAdapter
    participant MVC as Spring MVC Controller
    Browser->>Flow: POST event confirm
    Flow->>Flow: Run business logic and reach end-state
    Flow-->>Handler: FlowExecutionOutcome
    Handler->>Handler: FlowHandler chooses target URL
    Handler-->>Browser: 302 Redirect /booking/show
    Browser->>MVC: GET /booking/show
    MVC->>MVC: Load booking summary and check permissions
    MVC-->>Browser: Render booking/show
```

The browser sends a fresh GET to the controller. The controller does not inherit the ending flow execution; it receives an independent request with data passed via URL, MVC flash scope, or a suitable state store.

## 18. Testing Outcomes and Redirects

Test across multiple layers to verify both URL selection logic and real HTTP redirects.

### Unit test for `FlowHandler`

You can construct a `FlowExecutionOutcome` with mock ID and outputs:

```java
@Test
public void confirmedOutcomeRedirectsToBooking() {
    LocalAttributeMap<Object> output = new LocalAttributeMap<>();
    output.put("bookingId", 42L);

    FlowExecutionOutcome outcome =
        new FlowExecutionOutcome("bookingConfirmed", output);

    BookingFlowHandler handler = new BookingFlowHandler();
    String location = handler.handleExecutionOutcome(
        outcome, new MockHttpServletRequest(),
        new MockHttpServletResponse());

    assertEquals(
        "contextRelative:/booking/show?bookingId=42",
        location);
}
```

This unit test checks outcome-to-location mapping. It does not prove `FlowHandlerAdapter` actually sends the redirect or that the target MVC controller works.

### Integration test with `FlowHandlerAdapter`/`MockMvc`

Verify:

1. Flow launch request is mapped to the right flow by `FlowHandlerMapping`.
2. Confirm event drives the flow to the expected end-state.
3. Flow outputs have the right keys and values.
4. The handler is resolved by bean name matching the flow ID.
5. The adapter returns a redirect to the target controller.
6. GET to the target controller returns the expected view/response.
7. Outputs do not leak into the URL when using MVC flash scope.
8. External redirects only allow permitted hosts.

### Test matrix

| Scenario | Expected result |
| --- | --- |
| Outcome `bookingConfirmed` | Redirects to booking detail controller |
| Outcome `bookingCancelled` | Redirects back to list |
| Outcome `bookingExpired` | Redirects to restart page |
| Unrecognized outcome | Enters safe default route or logs error |
| Output missing `bookingId` | Does not generate broken URL; uses error/fallback route |
| Handler returns `null` | Adapter applies default handling |
| Handler returns `contextRelative:` | URL resolves relative to application context path |
| End-state uses `externalRedirect:` | Adapter redirects to specified resource |
| MVC flash output enabled | Target controller reads output on next request |
| MVC flash output disabled | Do not assume output appears automatically in controller |
| Execution expired | Exception handler/default policy runs properly |
| Subflow ends | Parent receives outcome event; does not redirect out of app yet |

## 19. Common Errors When Navigating After `end-state`

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Flow ends yet browser returns to flow URL | No custom outcome handler; adapter runs default restart | Override `handleExecutionOutcome` or declare `externalRedirect:` |
| Handler is never called | Bean name mismatches flow ID or mapping targets another flow | Check `FlowHandlerMapping` and bean name |
| Controller does not receive booking ID | End-state omits output or output name mismatches | Check `<output>` and `outcome.getOutput()` |
| Redirect URL has wrong context path | Used servlet-relative path when expecting app-relative path | Use `contextRelative:` |
| Query parameter corrupted | Unencoded string concatenation | Use URI builder / encode each value |
| Output missing in MVC controller | `saveOutputToFlashScopeOnRedirect` not enabled or redirect type unsupported | Check adapter property and redirect type |
| Controller receives detached entity/proxy error | Entire entity exported via output | Export ID/small DTO and reload via service |
| Subflow redirects to controller too early | Confusing subflow end-state with root flow end-state | Return outcome to parent; let root flow terminate |
| Redirects to unknown host | Target URL taken from untrusted request or output | Allowlist hosts/paths and verify scheme |
| Flow errors always go to home page | Exception handler catches too broadly | Categorize errors and preserve unhandled exceptions |

## 20. Practice Exercise: Handing Off a Booking Flow to an MVC Controller

Build a `hotels/booking` flow with three `end-state`s:

- `bookingConfirmed`: booking completed.
- `bookingCancelled`: user cancelled.
- `bookingExpired`: booking session expired.

Requirements:

1. Declare outputs `bookingId` and `confirmationNumber` on `bookingConfirmed`.
2. Create `BookingFlowHandler extends AbstractFlowHandler`.
3. Override `handleExecutionOutcome` to map each outcome to a different URL.
4. Register the handler under bean name `hotels/booking`.
5. Configure `FlowHandlerMapping` and `FlowHandlerAdapter` using the application's registry/executor.
6. Create `BookingController` handling GET `/booking/show` and loading the summary by ID + principal.
7. Use `contextRelative:` to avoid coupling to servlet mappings.
8. Try an `end-state` using `view="externalRedirect:summary"` and enable `saveOutputToFlashScopeOnRedirect`.
9. Compare reading data from query parameters versus reading from MVC flash scope in the controller.
10. Write unit tests for the handler and integration tests for the redirect/GET controller.
11. Add tests for missing output, unrecognized outcome, expired execution, and URLs outside the allowlist.

Completion criteria: the root flow ends with the right outcome, outputs contain only handoff data, the browser is redirected to the right controller/page, the controller loads data and enforces authorization independently, and cancelled/expired cases have clear destinations.

## 21. References

- [Spring Web Flow 2.5.1 Reference Guide — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): configuring `FlowHandlerMapping`, `FlowHandlerAdapter`, custom `FlowHandler`, redirect prefixes, and MVC flash output.
- [FlowHandler API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/mvc/servlet/FlowHandler.html): callbacks for resolving flow ID, building input maps, handling outcomes, and handling exceptions.
- [AbstractFlowHandler API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/mvc/servlet/AbstractFlowHandler.html): default behavior and redirect location interpretation rules.
- [FlowHandlerAdapter API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/mvc/servlet/FlowHandlerAdapter.html): adapter executing flows, handling outcomes, redirects, and optional saving of outputs to MVC flash scope.
- [FlowExecutionOutcome API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/FlowExecutionOutcome.html): outcome ID and output attribute map returned when execution terminates.

An `end-state` determines the flow's outcome and exported data; `FlowHandler` or `externalRedirect:` determines where the browser goes afterward. When the root flow hands off small outputs, uses properly scoped URLs, enforces permissions in the target controller, and tests redirects through the real adapter, the application connects Web Flow workflows cleanly with the rest of Spring MVC without mixing responsibilities between the two layers.
