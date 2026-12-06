# Passing Outcome Data to Spring MVC Flash Attributes

A Spring Web Flow flow can complete a multi-step workflow and send the user to a regular Spring MVC page. The destination page often needs to know what just happened in order to display a message such as “Booking has been confirmed” or “Request has been cancelled.” This data only needs to survive the very next redirect, making MVC flash attributes an appropriate mechanism.

In the **SPRING_WEB_FLOW** module, flows coordinate states, events, transitions, and subflows; Spring MVC handles regular application URLs and page rendering. This lesson covers exporting data from an `end-state`, reading outcomes inside a `FlowHandler`, writing data into Spring MVC's `FlashMap`, and receiving it on the post-redirect request. We will also distinguish MVC flash attributes from Spring Web Flow's flash scope, decide which data belongs in flash attributes, and test the single-redirect lifecycle.

## 1. Why Pass Outcomes Through MVC Flash Attributes?

Suppose a user completes a booking flow. The flow has confirmed the reservation and saved a record in the database. Next, the application wants to redirect the user to a booking detail page handled by an MVC controller.

The destination page may need two kinds of data:

- **Durable data**, such as a booking ID, to load full details from a service or repository.
- **Transient messages**, such as “Booking has been confirmed,” which only need to be displayed right after the redirect.

Avoid stuffing the entire booking object into the URL. The URL should carry only the identifier or necessary navigation parameters. Transient notices can be passed via flash attributes so the MVC page receives them on the next request.

Processing model:

1. The root flow terminates at an `end-state`.
2. The `end-state` exports selected values via `output`.
3. Spring Web Flow creates a termination outcome containing the `end-state` ID and its outputs.
4. `FlowHandler` reads that outcome and decides the target URL.
5. `FlowHandler` writes notices or short-lived data to Spring MVC's output `FlashMap`.
6. The browser is redirected to the target URL.
7. Spring MVC matches the incoming `FlashMap` to the new request and adds those attributes to the page model.

Flash attributes bridge two HTTP requests without adding temporary notices to the query string or storing them long-term in flow scope.

## 2. Distinguishing Data Mechanisms and Scopes

Spring Web Flow and Spring MVC provide data storage mechanisms with different lifecycles. Their names sound similar, yet their scopes and purposes differ.

| Mechanism | Managed by | Lifecycle | Purpose |
|---|---|---|---|
| Flow scope | Spring Web Flow | Within a flow session | Data needed across states in the same flow |
| Conversation scope | Spring Web Flow | Across the root flow execution and nested flows | Data shared between parent flow and subflows |
| MVC `FlashMap` | Spring MVC | One redirect until a matching request arrives | Notices or short-lived data for the destination page |
| HTTP session | Servlet container | For the session lifetime | Login session data or session-scoped application data |

**Spring Web Flow's flash scope** belongs to a flow execution. **Spring MVC's `FlashMap`** is Spring MVC's mechanism for passing data across a redirect. These two mechanisms do not automatically synchronize with each other.

If data is only needed inside flow states, keep it in flow scope. When the root flow ends and the application hands off to an MVC controller, export necessary data from the `end-state` and place transient attributes into MVC's `FlashMap`.

Do not treat MVC flash attributes as long-term storage. They serve the next matching request; once consumed by that request, the data is gone and unavailable on subsequent page loads.

## 3. Exporting Data from an `end-state`

For `FlowHandler` to receive business outcomes, the root flow must declare outputs on its `end-state`. Example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="bookingForm">

    <var name="booking" class="com.example.Booking" />

    <view-state id="bookingForm" view="bookingForm">
        <transition on="submit" to="confirmBooking" />
    </view-state>

    <action-state id="confirmBooking">
        <evaluate expression="bookingService.confirm(flowScope.booking)" />
        <transition on="success" to="bookingConfirmed" />
        <transition on="invalid" to="bookingForm" />
    </action-state>

    <end-state id="bookingConfirmed">
        <output name="bookingId" value="flowScope.booking.id" />
        <output name="resultCode" value="'BOOKING_CONFIRMED'" />
    </end-state>
</flow>
~~~

When the root flow terminates at `bookingConfirmed`, the execution outcome contains:

- The `end-state` ID: `bookingConfirmed`.
- Output `bookingId`: identifier of the confirmed record.
- Output `resultCode`: the chosen business result code.

Explicitly declared outputs ensure `FlowHandler` receives only what is needed. Avoid exporting the entire flow scope or full entity graphs just to display a notice.

If there is a cancellation branch, declare a dedicated `end-state`:

~~~xml
<end-state id="bookingCancelled">
    <output name="resultCode" value="'BOOKING_CANCELLED'" />
</end-state>
~~~

Having a distinct `end-state` lets `FlowHandler` distinguish completion from cancellation and pick the appropriate message and target URL.

## 4. `FlowExecutionOutcome` Is What `FlowHandler` Receives

When a root flow terminates, Spring Web Flow creates a `FlowExecutionOutcome` object. This object provides the ended flow's outcome ID and the outputs declared on the `end-state`.

`FlowHandler` is the integration point for applications that want to customize what happens when a flow finishes. In Spring Web Flow MVC, you can extend `AbstractFlowHandler` and override `handleExecutionOutcome`.

Example:

~~~java
import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("bookingConfirmed".equals(outcome.getId())) {
            Object bookingId = outcome.getOutput().get("bookingId");

            String target = "/bookings/" + bookingId;

            // Write flash attributes and save FlashMap before redirecting.
            // FlashMap handling is illustrated in the next section.

            return "redirect:" + target;
        }

        if ("bookingCancelled".equals(outcome.getId())) {
            return "redirect:/bookings";
        }

        return "redirect:/";
    }
}
~~~

This example uses the `jakarta.servlet` namespace from Spring Framework 6+. For older Spring applications using pre-Jakarta Servlet APIs, replace it with `javax.servlet`.

`FlowHandler` receives `FlowExecutionOutcome` after the root flow terminates. If a parent flow invokes a subflow, terminating the subflow only returns an event and outputs to the parent flow; it does not trigger the root execution's `FlowHandler` to process a final outcome at that moment.

`handleExecutionOutcome` returns a navigation target. A string prefixed with `redirect:` tells the MVC integration to redirect to that URL. The application can pick different destinations depending on the `end-state` ID and outputs.

## 5. Saving the Output `FlashMap` Before Redirecting

Spring MVC provides `FlashMap` to store attributes to carry over to the target request. Inside `FlowHandler`, you can retrieve the output `FlashMap` from the request using `RequestContextUtils`, add attributes, and save it bound to the destination URL.

Complete example:

~~~java
import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;
import org.springframework.web.servlet.FlashMap;
import org.springframework.web.servlet.support.RequestContextUtils;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

public class BookingFlowHandler extends AbstractFlowHandler {

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("bookingConfirmed".equals(outcome.getId())) {
            Object bookingId = outcome.getOutput().get("bookingId");

            if (bookingId == null) {
                return "redirect:/bookings";
            }

            String target = "/bookings/" + bookingId;

            FlashMap flashMap =
                RequestContextUtils.getOutputFlashMap(request);

            flashMap.put(
                "notice",
                "Booking has been confirmed successfully."
            );
            flashMap.put("resultCode", "BOOKING_CONFIRMED");

            RequestContextUtils.saveOutputFlashMap(
                target,
                request,
                response
            );

            return "redirect:" + target;
        }

        if ("bookingCancelled".equals(outcome.getId())) {
            String target = "/bookings";

            FlashMap flashMap =
                RequestContextUtils.getOutputFlashMap(request);

            flashMap.put("notice", "Booking has been cancelled.");

            RequestContextUtils.saveOutputFlashMap(
                target,
                request,
                response
            );

            return "redirect:" + target;
        }

        return "redirect:/";
    }
}
~~~

There are three key steps:

1. Call `getOutputFlashMap(request)` to obtain the `FlashMap` for the current redirect response.
2. Call `put` to add the attributes to carry over.
3. Call `saveOutputFlashMap(target, request, response)` to save the `FlashMap` and associate it with the target URL before returning the redirect result.

The target passed to `saveOutputFlashMap` must match the actual redirect URL. Associating the target path and parameters helps Spring MVC match the right `FlashMap` on the next request. Use the exact same `target` value for both saving and redirecting to avoid mismatches.

`RequestContextUtils` works with the `FlashMapManager` configured in `DispatcherServlet`. With standard MVC configuration, Spring MVC manages saving and retrieving `FlashMap`s. If an application customizes `FlashMapManager` or `DispatcherServlet`, ensure `FlowHandler` and the target controller use the same management mechanism.

## 6. Receiving Flash Attributes in an MVC Controller

After the redirect, the request to the target URL is processed like a regular MVC request. Spring MVC exposes the matching input `FlashMap` in the target request's model.

Controller example:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@Controller
public class BookingController {

    private final BookingService bookingService;

    public BookingController(BookingService bookingService) {
        this.bookingService = bookingService;
    }

    @GetMapping("/bookings/{bookingId}")
    public String show(
            @PathVariable Long bookingId,
            Model model) {

        Booking booking =
            bookingService.findVisibleToCurrentUser(bookingId);

        model.addAttribute("booking", booking);

        return "booking/detail";
    }
}
~~~

Flash attributes such as `notice` and `resultCode` are populated into the model by Spring MVC when the target request matches the saved `FlashMap`. The view can read the `notice` attribute to display the notification.

The controller still must load business data from the service by `bookingId` and verify the current user's permissions. A `bookingId` or `resultCode` flash attribute is not proof that the user is authorized to view the record.

If you need to inspect flash attributes directly in a controller or request handler, you can use `RequestContextUtils`:

~~~java
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.servlet.support.RequestContextUtils;

public void inspectFlashAttributes(HttpServletRequest request) {
Map<String, ?> inputFlashMap =
    RequestContextUtils.getInputFlashMap(request);

if (inputFlashMap != null) {
    Object notice = inputFlashMap.get("notice");
}
}
~~~

This example uses the `jakarta.servlet` namespace of Spring Framework 6+; for older versions, use `javax.servlet`. Normally manual inspection is unnecessary because Spring MVC automatically populates input flash attributes into the model.

## 7. Registering `FlowHandler` with `FlowHandlerMapping`

A custom `FlowHandler` must be mapped to the Flow ID it handles. In Spring Web Flow MVC configuration, `FlowHandlerMapping` maps flow URLs and handlers; `FlowHandlerAdapter` executes flows and handles outcomes.

A typical XML configuration looks like:

~~~xml
<bean id="bookingFlowHandler"
      class="com.example.web.BookingFlowHandler" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="order" value="0" />
    <property name="flowHandlers">
        <map>
            <entry key="booking" value-ref="bookingFlowHandler" />
        </map>
    </property>
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
~~~

In this example, Flow ID `booking` is mapped to `BookingFlowHandler`. Ensure the flow registry defines `booking` and that `FlowHandlerMapping`/`FlowHandlerAdapter` are registered in the same MVC configuration serving the application.

Verify configuration property names and handler registration mechanisms against the Spring Web Flow version used by your project. If using Java configuration, set up the equivalent mapping and make sure the handler is selected for the right Flow ID.

You do not need a separate `FlowHandler` for every flow if multiple flows share the same navigation policy. You can use the default handler or a shared handler branching by outcome ID. When multiple flows have distinct rules for URLs and flash attributes, dedicated handlers keep the contract clearer.

## 8. Choosing Which Data to Put in `FlashMap`

`FlashMap` should hold small, short-lived data that directly serves the target request.

| Data | Should it go in `FlashMap`? | How to handle |
|---|---|---|
| Success or cancellation notice | Yes | Use an attribute such as `notice` |
| Short result code | Optional | Useful when target page selects how to display status |
| Newly created record ID | Optional, if not already in URL | Usually placed in URL or navigation output |
| Entire entity | No | Target page reloads via service |
| Large lists | No | Query in the target controller |
| Passwords, tokens, auth credentials | No | Never place secrets in flash attributes |
| Data needed across days | No | Store in a database or durable persistence |

If the URL already includes `bookingId` in the path, the controller can use the path variable to load the record. There is no need to duplicate the same ID in `FlashMap` unless there is a specific reason.

A simple notice is usually sufficient:

~~~java
flashMap.put("notice", "Booking has been confirmed.");
~~~

If the view needs to distinguish multiple outcome types, you can add a result code:

~~~java
flashMap.put("resultCode", "BOOKING_CONFIRMED");
~~~

Do not use flash attributes to pass entire flow objects or internal execution data. Doing so bloats session size, couples the flow to MVC, and makes it harder for the target page to control displayed data.

## 9. When Is `FlashMap` Consumed?

`FlashMap` holds temporary data for a single matching subsequent request. When saving an output `FlashMap`, Spring MVC can attach target path and query parameter metadata to match the destination request. When the matching request arrives, the `FlashMap` is retrieved as input and then removed from flash storage.

Lifecycle illustration:

~~~mermaid
sequenceDiagram
    participant F as Root Flow
    participant H as FlowHandler
    participant M as MVC FlashMapManager
    participant B as Browser
    participant C as MVC Controller

    F->>H: Root flow ends + FlowExecutionOutcome
    H->>H: Read outcome ID and output
    H->>M: Write notice to output FlashMap
    H->>M: Save FlashMap with target URL
    H-->>B: Redirect to /bookings/42
    B->>C: GET /bookings/42
    C->>M: MVC retrieves matching input FlashMap
    M-->>C: notice and resultCode
    C->>C: Load booking by ID and check permissions
    C-->>B: Render detail page with notice
~~~

`FlashMap` is designed for the Post/Redirect/Get pattern. Refreshing the target GET page normally does not display the same flash notice again because the `FlashMap` was already consumed on the first matching request.

If the user opens another URL before the matching target request arrives, the `FlashMap` may wait for a matching request or expire per the manager's rules. Therefore, never rely on flash attributes for data users need to revisit via bookmarks or open in another tab.

## 10. Comparing Flash Attributes, Query Parameters, and Session Attributes

Three mechanisms are commonly considered when passing data to an MVC page:

| Mechanism | Where does data appear? | Lifecycle | Best suited for |
|---|---|---|---|
| Query parameter | URL and browser history | Can survive in bookmarks/shared URLs | Filters, pagination, non-sensitive navigation IDs |
| Flash attribute | MVC flash store; target request receives in model | Single matching redirect | Notices, temporary result codes |
| Session attribute | HTTP session | Multiple requests until removed or session expires | State spanning multiple screens |

For example, `bookingId` usually fits well as a path variable:

~~~text
/bookings/42
~~~

An outcome notice fits well as a flash attribute:

~~~text
notice = "Booking has been confirmed."
~~~

If you need to save search filters so users can bookmark them, use query parameters. If you need preferences to persist throughout a login session, consider session or durable storage. Do not treat `FlashMap` as a long-lived session attribute.

## 11. Handling Success, Cancellation, and Failure Outcomes

A flow can terminate in multiple outcomes. `FlowHandler` should handle each outcome according to its business meaning.

~~~java
@Override
public String handleExecutionOutcome(
        FlowExecutionOutcome outcome,
        HttpServletRequest request,
        HttpServletResponse response) {

    if ("bookingConfirmed".equals(outcome.getId())) {
        return redirectWithNotice(
            "/bookings",
            "Booking has been confirmed.",
            request,
            response
        );
    }

    if ("bookingCancelled".equals(outcome.getId())) {
        return redirectWithNotice(
            "/bookings",
            "Booking has been cancelled.",
            request,
            response
        );
    }

    if ("bookingRejected".equals(outcome.getId())) {
        return redirectWithNotice(
            "/bookings",
            "Request did not meet requirements.",
            request,
            response
        );
    }

    return "redirect:/";
}
~~~

Helper method:

~~~java
private String redirectWithNotice(
        String target,
        String message,
        HttpServletRequest request,
        HttpServletResponse response) {

    FlashMap flashMap =
        RequestContextUtils.getOutputFlashMap(request);

    flashMap.put("notice", message);

    RequestContextUtils.saveOutputFlashMap(
        target,
        request,
        response
    );

    return "redirect:" + target;
}
~~~

In real applications, you can also put a result code or record ID into `FlashMap` if the target page needs it. Never show a success message when the outcome is an error or when the service has not confirmed the transaction succeeded.

If the root flow terminates due to an exception, handling flows through `FlowHandler.handleException` or general exception handling. Do not assume every error produces a normal `FlowExecutionOutcome`. Distinguish technical errors, business rejections, and user cancellations so the destination page displays accurate feedback.

## 12. Considerations for Target URLs and Concurrent Requests

A `FlashMap` can be bound to a target path and query parameters. Save it against the exact URL the browser will request.

If two different journeys both redirect to a shared URL like `/bookings` within the same session around the same time, binding by target path alone may not distinguish which notice belongs to which flow. You can append a non-sensitive query parameter such as `tab` or `resultCode` to the target URL so the `FlashMap` matches more specifically.

Example:

~~~java
String target = "/bookings?result=created";

FlashMap flashMap =
    RequestContextUtils.getOutputFlashMap(request);

flashMap.put("notice", "Booking created.");

RequestContextUtils.saveOutputFlashMap(
    target,
    request,
    response
);

return "redirect:" + target;
~~~

When the URL includes query parameters, `saveOutputFlashMap` uses them to match the target request. Make sure the URL passed to save and the redirect URL refer to the exact same destination.

Never put secrets into the query string just to disambiguate `FlashMap` entries. Query strings can appear in browser history, server logs, analytics, and referrers. Use only non-sensitive navigation values.

## 13. Limitations to Keep in Mind

MVC flash attributes are useful, but their scope is clearly bounded:

- They are not durable storage and do not replace a database.
- They only serve the matching target request immediately after a redirect.
- They depend on Spring MVC's `FlashMapManager` and flash storage mechanism.
- They are typically tied to the HTTP session, so redirecting to another host or application will not automatically carry them across.
- They do not replace access permission checks in the target controller or service.
- They do not guarantee a notice is always shown if the user never follows the target redirect request.
- They do not replace flow outputs; outputs remain the contract for `FlowHandler` to receive results from the root flow.

When passing data to another application, use an API contract or an appropriate cross-system transfer mechanism. When data must outlive the redirect, store it durably and fetch it by ID.

## 14. Testing the Data Handoff Flow

Tests must verify the flow outcome, the saved flash data, and the target request behavior.

| Scenario | What to verify |
|---|---|
| Flow succeeds | Outcome ID and outputs hold expected values |
| Flow is cancelled | Handler chooses the right URL and cancellation notice |
| Output missing `bookingId` | Handler recovers safely without building a broken URL |
| `FlashMap` is saved | Contains `notice` and matching target URL |
| Target GET arrives | Controller receives flash attributes in model |
| Refresh target page | Notice is not replayed as durable data |
| Two flows redirect simultaneously | `FlashMap` matches the appropriate target request |
| User lacks permission for ID | Controller/service denies access even if flash contains result info |
| Exception during flow execution | Error mechanism handles separately without producing fake success notice |

You can unit-test `FlowHandler` directly using a mock `FlowExecutionOutcome` to verify URL selection and outcome branching. Integration tests should run through `DispatcherServlet`, `FlowHandlerAdapter`, and `FlowHandlerMapping` to verify `FlashMapManager` actually saves and consumes the data.

An end-to-end test should:

1. Send a request launching the flow.
2. Submit the required events so the flow reaches a successful `end-state`.
3. Verify the redirect response points to the expected MVC URL.
4. Send a GET request to the target URL.
5. Verify the controller receives `notice` and loads business data by ID.
6. Resend the GET or simulate refresh to confirm the flash notice was consumed.
7. Re-run with a cancelled outcome and verify the different notice content.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `end-state` outputs automatically become MVC flash attributes | Controller does not receive expected data | Read `FlowExecutionOutcome` and write output `FlashMap` in `FlowHandler` |
| Using Web Flow flash scope instead of MVC `FlashMap` | Data does not appear in controller after redirect | Transfer data via `RequestContextUtils` |
| Forgetting to call `saveOutputFlashMap` | Flash attributes are not saved for the target request | Save `FlashMap` before returning redirect |
| Saving `FlashMap` for a different URL than the redirect URL | Target request misses the data | Use the exact same target URL for both operations |
| Passing entire entities through `FlashMap` | Heavy session and tighter coupling | Pass only messages, `resultCode`, or needed IDs |
| Using flash for long-term data | Data vanishes after the matching request or expires | Use database or session with proper lifecycle |
| Trusting `bookingId` in flash as authorization | Data exposure if controller skips permission checks | Enforce authorization in service/controller layer |
| Showing a success notice for every outcome | Users receive misleading results | Branch by outcome ID and business status |

## 16. Practice: Passing Booking Results to an MVC Page

Extend the booking flow so that after confirmation, the user is redirected to an MVC detail page.

1. In the root flow, declare `end-state` `bookingConfirmed` and output `bookingId`.
2. Create `BookingFlowHandler` extending `AbstractFlowHandler`.
3. In `handleExecutionOutcome`, check the outcome ID and read `bookingId` from output.
4. Obtain the output `FlashMap` via `RequestContextUtils.getOutputFlashMap`.
5. Add `notice` and `resultCode` attributes to `FlashMap`.
6. Call `RequestContextUtils.saveOutputFlashMap` with the target URL.
7. Return a redirect to that same URL.
8. Register the handler with `FlowHandlerMapping` for Flow ID `booking`.
9. Create `BookingController` handling `GET /bookings/{bookingId}`, loading the record and verifying permissions.
10. Render the flash notice in the MVC view.
11. Refresh the target page and confirm the notice is not treated as durable data.
12. Add `end-state` `bookingCancelled` and test the cancellation notice.

After practicing, answer for yourself:

- What information does `FlowExecutionOutcome` provide to `FlowHandler`?
- Why do `end-state` outputs not automatically become MVC flash attributes?
- How does `FlashMap` differ in lifecycle from Spring Web Flow's flow scope?
- Why must `saveOutputFlashMap` be called before returning the redirect?
- When should an ID be passed in the URL instead of `FlashMap`?
- Why must the target controller still verify access permissions?
- What happens when the user refreshes the target request after the flash attribute has been consumed?

## 17. Takeaways

To pass outcome data from Spring Web Flow to Spring MVC, export the required values at the `end-state`, read `FlowExecutionOutcome` in a custom `FlowHandler`, write transient attributes into the output `FlashMap` via `RequestContextUtils`, and save the `FlashMap` bound to the redirect URL. The target MVC request receives those attributes in its model on the matching visit.

Flow scope and MVC `FlashMap` serve different lifecycles. Flow scope serves states within a flow execution; `FlashMap` serves a single redirect to an MVC controller. Transfer only notices, result codes, or short-lived values; use URLs and durable persistence for identifiers and detailed records. This integration keeps **SPRING_WEB_FLOW** cleanly aligned with Spring MVC, keeps URLs concise, and presents consistent results after users finish their journey.
