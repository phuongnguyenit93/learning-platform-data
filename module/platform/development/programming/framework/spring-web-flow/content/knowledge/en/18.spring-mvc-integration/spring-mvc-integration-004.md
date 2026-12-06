# AbstractFlowHandler for Per-Flow Customization

## 1. Why Do You Need a Custom FlowHandler?

In **Spring Web Flow**, a multi-step journey such as booking, registration, or checkout is modeled with **states**, **events**, **transitions**, and potentially **subflows**. `FlowExecutor` executes the states and transitions; `FlowHandlerMapping` and `FlowHandlerAdapter` connect that mechanism to Spring MVC's `DispatcherServlet`.

For most flows, the default handler is enough: a URL matching the flow ID launches the flow, request data is passed to the new execution, and when the flow finishes, the infrastructure applies the default navigation policy. However, individual journeys sometimes require **custom MVC integration rules**:

- A `booking` flow should accept only a sanitized `hotelId` input rather than passing all HTTP parameters into the flow.
- Upon completing a booking, redirect to a `@Controller` that displays the created booking instead of restarting the flow.
- When a user submits an expired execution key, redirect to a recovery page dedicated to this journey.
- A flow's access path differs from the ID used to look it up in `FlowDefinitionRegistry`.

`org.springframework.webflow.mvc.servlet.AbstractFlowHandler` is the base class for customizing these cases. It implements the `FlowHandler` interface, provides simple default implementations, and lets you **override only the hooks you need**. It is an HTTP integration class for *a single flow*, not the place for business validation, transaction saving, or state-to-state navigation logic.

**Lesson objective – Spring MVC Integration:** understand the `FlowHandler` contract, subclass `AbstractFlowHandler`, register it by flow ID, control inputs/outcomes/exceptions at the MVC–Web Flow boundary, and test it without breaking execution lifecycles.

## 2. Position of AbstractFlowHandler in the HTTP Flow

```mermaid
flowchart TD
    A["GET /booking?hotelId=42"] --> B["DispatcherServlet"]
    B --> C["FlowHandlerMapping"]
    C --> D{"Custom bean named booking?"}
    D -->|Yes| E["BookingFlowHandler extends AbstractFlowHandler"]
    D -->|No| F["Default FlowHandler"]
    E --> G["FlowHandlerAdapter"]
    F --> G
    G --> H["FlowExecutor / FlowDefinitionRegistry"]
    H --> I["Flow execution: selectDates → review → confirmed"]
    I --> J{"Execution ended?"}
    J -->|No| K["Render view / resume via execution URL"]
    J -->|Yes| L["handleExecutionOutcome(...)"]
    L --> M["Redirect to Spring MVC controller"]
```

Three key takeaways:

1. **`FlowHandlerMapping` selects a `FlowHandler`** based on the request path/flow ID. If it finds a custom handler bean whose name matches the flow ID, it prefers that handler per the mapping mechanism.
2. **`FlowHandlerAdapter` calls `FlowExecutor`** to launch or resume an execution. On launch, the adapter can obtain inputs from the handler; when an end-state produces an outcome, the adapter delegates destination routing to the handler.
3. **`AbstractFlowHandler` does not decide transitions.** It handles the integration boundary: flow ID, inputs at launch time, outcomes after completion, and exceptions unhandled by the flow.

| Component | Scope of responsibility | Changes when writing a custom FlowHandler? |
| --- | --- | --- |
| `FlowDefinitionRegistry` | Registers and looks up XML flows | Not required; the flow must still be registered under the right ID |
| `FlowHandlerMapping` | Selects a handler for an HTTP URL | No subclassing needed when bean name matches flow ID |
| `AbstractFlowHandler` | Customizes inputs/outcomes/exceptions for *one flow* | **Yes, the focus of this lesson** |
| `FlowHandlerAdapter` | Connects the handler with the executor and response | Still needs configuration, usually not subclassed |
| `FlowExecutor` | Handles execution/state/event/transition | Do not replace with FlowHandler |
| Spring MVC `@Controller` | Renders result page, queries final data | Can receive redirects from FlowHandler |

## 3. FlowHandler Contract and Overridable Methods

API in the Spring Web Flow 3.x line, with `jakarta.servlet.http.*`:

```java
public interface FlowHandler {
    String getFlowId();

    MutableAttributeMap<Object> createExecutionInputMap(
            HttpServletRequest request);

    String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response);

    String handleException(
            FlowException exception,
            HttpServletRequest request,
            HttpServletResponse response);
}
```

`AbstractFlowHandler` implements all four methods, returning `null` by default. Returning `null` indicates that handling is **delegated back to the caller/adapter under its default policy**, not that empty data is harmlessly returned in all contexts.

| Hook | When it is invoked | Return value | Override when |
| --- | --- | --- | --- |
| `getFlowId()` | When determining which flow definition this handler manages | Flow ID or `null` to let caller infer | The flow ID needs to be specified explicitly |
| `createExecutionInputMap(request)` | When starting a **new execution** | `MutableAttributeMap<Object>` or `null` | Inputs need filtering, normalization, or typing |
| `handleExecutionOutcome(outcome, request, response)` | When the flow reaches an **end-state** | Redirect target string or `null` | Need to route to a controller/result page based on outcome |
| `handleException(exception, request, response)` | When a flow exception is not handled internally | Redirect target string or `null` | Need selective handling for expired executions or specific flow errors |

**Watch out for outdated docs:** some older Reference Guide versions describe `getFlowId(HttpServletRequest)`, but the actual Javadoc signature on `FlowHandler`/`AbstractFlowHandler` in 3.x is **parameterless `getFlowId()`**. Verify the API in your installed dependency before adding `@Override`. In 2.x, Servlet imports are usually `javax.servlet.http.*`; 3.x uses `jakarta.servlet.http.*`.

### 3.1. getFlowId() Is Not a State ID

`getFlowId()` returns the ID of the *flow definition* in the registry, such as `booking`, not `selectDates` or `review`. The flow ID is used to **launch the flow**; once an execution key exists, `FlowExecutor` restores progress and delivers events to the active state.

```java
@Override
public String getFlowId() {
    return "booking";
}
```

Do not pick the starting state by changing the flow ID per request; the initial state belongs to the flow definition (by default the first state or one specified by `start-state`). If multiple URLs need to use the same flow with different inputs, consider mappings or a launching controller rather than duplicating the entire definition just for different URLs.

### 3.2. createExecutionInputMap(...) Is Only for Launch

A new run can receive an input map containing `hotelId`. When the user resumes an in-progress execution, form data is processed through `view-state` binding and events; **do not treat the input map as the place to read every postback**.

If the flow XML declares `<input name="hotelId" required="true"/>`, the handler can supply this input from the HTTP request. Put only required fields into the map, validate data types, and still enforce **server-side access checks**.

### 3.3. handleExecutionOutcome(...) Selects the Destination After end-state

`outcome.getId()` is the ID of the ending result, such as `confirmed` or `cancelled`. `outcome.getOutput()` contains the data declared with `<output>` on the `end-state`. The handler returns a **resource location**, and the adapter performs the redirect according to the Spring Web Flow contract.

Do not return `"booking/details"` expecting it to act directly as a view name for rendering. Here, the string is a **redirect target**, different from a view name returned by `@Controller` or declared on a `view-state` in XML.

### 3.4. handleException(...) Is Only for Exceptions Unhandled by the Flow

If the flow declares an exception handler or an action handles business errors itself, that logic still runs per the flow definition. The `handleException` hook runs when an exception reaches the outer dispatching layer. Return a recovery location **only for errors the handler truly knows how to handle**; return `null` for all others so Spring MVC infrastructure can handle or log them.

**Do not** swallow every `FlowException`, route everything to a success page, or automatically relaunch payments: doing so can hide system failures and repeat non-idempotent operations.

## 4. Practical Example: BookingFlowHandler for a Booking Flow

Suppose an application has flow definition `booking`, URL `/booking?hotelId=42`, two view-states `selectDates` and `review`, and two end-states `confirmed` and `cancelled`. Upon completion, the booking service returns a `bookingId` stored in the outcome's output.

### 4.1. Complete Custom Handler Class

**`BookingFlowHandler.java`**, example using Spring Web Flow 3.x and Spring Framework 6.x:

```java
package com.example.booking.web;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.webflow.core.FlowException;
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;
import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.execution.repository.NoSuchFlowExecutionException;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;

public class BookingFlowHandler extends AbstractFlowHandler {

    // Flow ID in FlowDefinitionRegistry, not a state ID.
    @Override
    public String getFlowId() {
        return "booking";
    }

    // Invoked when launching a new execution.
    @Override
    public MutableAttributeMap<Object> createExecutionInputMap(
            HttpServletRequest request) {

        String rawHotelId = request.getParameter("hotelId");
        if (rawHotelId == null
                || !rawHotelId.matches("[1-9][0-9]{0,11}")) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid hotelId");
        }

        MutableAttributeMap<Object> input = new LocalAttributeMap<>();
        input.put("hotelId", Long.valueOf(rawHotelId));
        return input;
    }

    // Invoked after the flow reaches an end-state.
    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("confirmed".equals(outcome.getId())) {
            String bookingId = outcome.getOutput().getString("bookingId");
            if (bookingId == null
                    || !bookingId.matches("[A-Za-z0-9-]{1,36}")) {
                throw new IllegalStateException(
                        "Confirmed flow is missing a valid bookingId");
            }

            // Redirect relative to the application's context path.
            return "contextRelative:/bookings/" + bookingId;
        }

        if ("cancelled".equals(outcome.getId())) {
            return "contextRelative:/hotels";
        }

        // Uncustomized outcome: fall back to adapter policy.
        return null;
    }

    @Override
    public String handleException(
            FlowException exception,
            HttpServletRequest request,
            HttpServletResponse response) {

        if (exception instanceof NoSuchFlowExecutionException) {
            return "contextRelative:/booking/expired";
        }

        // Do not mask business/infrastructure errors we don't handle.
        return null;
    }
}
```

Notable points:

- `getFlowId()` returns `booking` even though the request includes `hotelId`. Never mix the flow ID with input parameters.
- `createExecutionInputMap(...)` only permits `hotelId` as a positive integer with bounded digits, avoiding forwarding raw request parameters into the flow. Real projects must also strictly enforce hotel access permissions.
- `handleExecutionOutcome(...)` relies strictly on the **engine-published outcome**, not on a client-submitted `confirm` event. It redirects to the result only after the flow has finished.
- `bookingId` is character-restricted before concatenating into the redirect path, preventing untrusted output from causing open redirects or malformed URLs. More complex IDs must be encoded as path segments and ensure URLs belong to an allowlist.
- `handleException(...)` customizes only `NoSuchFlowExecutionException`; other errors are left for the infrastructure. The `/booking/expired` page **does not automatically restore** lost context, instead guiding the user to restart safely.

This handler does not inject a booking persistence service; writing the booking remains the responsibility of the **service invoked by a flow action**, with its own transactions, validation, authorization, and idempotency.

## 5. Registering the Handler to Apply Only to the booking Flow

Spring Web Flow supports the convention **bean name = flow ID**. When `FlowHandlerMapping` resolves a handler for the `booking` flow, it can look up a `FlowHandler` bean named `booking` from the Spring application context instead of creating a default handler. This step is critical: **merely declaring a class extending `AbstractFlowHandler` does not make MVC use it automatically**.

### 5.1. Java Configuration

The example below registers the flow, executor, mapping, adapter, and handler bean. If your application already defines the core infrastructure beans, simply add the custom bean and ensure it lives in the right context.

```java
package com.example.booking.config;

import com.example.booking.web.BookingFlowHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;
import org.springframework.webflow.mvc.servlet.FlowHandlerAdapter;
import org.springframework.webflow.mvc.servlet.FlowHandlerMapping;

@Configuration
public class BookingWebFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation(
                        "/WEB-INF/flows/booking/booking-flow.xml",
                        "booking")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor(FlowDefinitionRegistry flowRegistry) {
        return getFlowExecutorBuilder(flowRegistry).build();
    }

    @Bean
    public FlowHandlerMapping flowHandlerMapping(
            FlowDefinitionRegistry flowRegistry) {
        FlowHandlerMapping mapping = new FlowHandlerMapping();
        mapping.setFlowRegistry(flowRegistry);
        mapping.setOrder(0);
        return mapping;
    }

    @Bean
    public FlowHandlerAdapter flowHandlerAdapter(FlowExecutor flowExecutor) {
        FlowHandlerAdapter adapter = new FlowHandlerAdapter();
        adapter.setFlowExecutor(flowExecutor);
        return adapter;
    }

    // Important: bean name matches the flow ID.
    @Bean(name = "booking")
    public BookingFlowHandler bookingFlowHandler() {
        return new BookingFlowHandler();
    }
}
```

For real applications using JSP or Thymeleaf, wire `MvcViewFactoryCreator` and `FlowBuilderServices` with the corresponding resolver. The configuration example above focuses on **how to register a custom FlowHandler** and does not replace existing view, persistence, security, or `DispatcherServlet` configuration.

You only need a bean named `booking` when overriding policy for that specific flow; other flows in the registry, such as `signup`, can continue using `FlowHandlerMapping`'s default handler.

### 5.2. Equivalent XML Bean Configuration

```xml
<!-- Inside DispatcherServlet's Spring application context. -->
<bean name="booking"
      class="com.example.booking.web.BookingFlowHandler"/>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry"/>
    <property name="order" value="0"/>
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor"/>
</bean>
```

This XML snippet is an excerpt: `flowRegistry` and `flowExecutor` must already exist in the context along with valid Spring beans namespace/schema declarations. When using `@Bean(name = "booking")`, do not declare a duplicate XML bean with the same name in the same context.

### 5.3. When Is the Custom Handler Not Invoked?

Common causes:

- The `bookingFlowHandler` bean is registered under the default method name, **not `booking`**. `FlowHandlerMapping` falls back to creating a default handler.
- The bean resides in the Spring root context or a different servlet context; the handler mapping serving the request cannot find it within its bean scope.
- The registry registers ID `hotels/booking` while the bean is named `booking`; the two IDs do not match.
- A controller `@RequestMapping` or a higher-priority handler mapping claims the URL before Web Flow.
- Spring MVC has not registered `FlowHandlerAdapter`, or the adapter bean points to the wrong executor.
- The flow ID collides with a non-`FlowHandler` bean, causing resolution conflicts.

Check **flow ID → bean name → handler mapping → adapter → executor** in order before changing logic inside the handler.

## 6. Connecting Flow XML with Custom Handler Inputs and Outcomes

The file `/WEB-INF/flows/booking/booking-flow.xml` must declare the inputs supplied by the handler. The following sample has two screens, an action saving the booking, and two end-states:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="hotelId" required="true"/>

    <on-start>
        <evaluate expression="bookingService.start(hotelId)"
                  result="flowScope.bookingDraft"/>
    </on-start>

    <view-state id="selectDates"
                view="booking/select-dates"
                model="bookingDraft">
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review"
                view="booking/review"
                model="bookingDraft">
        <transition on="back" to="selectDates" validate="false"/>
        <transition on="confirm" to="saveBooking"/>
    </view-state>

    <action-state id="saveBooking">
        <evaluate expression="bookingService.confirm(bookingDraft)"
                  result="flowScope.bookingId"/>
        <transition on="success" to="confirmed"/>
    </action-state>

    <end-state id="confirmed">
        <output name="bookingId" value="flowScope.bookingId"/>
    </end-state>

    <end-state id="cancelled"/>
</flow>
```

Assume `bookingService` is a Spring bean with two methods:

- `start(Long hotelId)`: checks access rights, finds a valid hotel, and builds the temporary journey model.
- `confirm(BookingDraft draft)`: re-verifies details, room availability, and final pricing, then creates the booking inside a transaction and returns the saved ID. This operation must include duplicate-submission protection (idempotency).

`bookingDraft` is an example project-defined model, not a built-in Web Flow class. Forms in `selectDates`/`review` bind and validate against this model's properties. If data is invalid, the `next`/`confirm` transition is blocked per validator configuration and the `view-state` renders error messages.

**Critical boundary:** only after `bookingService.confirm(...)` completes and the flow reaches `confirmed` does the outcome provide `bookingId` for `BookingFlowHandler.handleExecutionOutcome(...)` to redirect to the booking details controller. `confirm` is the user-submitted event, whereas `confirmed` is the outcome emitted by Web Flow from the end-state; do not treat the two values as identical.

### 6.1. MVC Controller Receiving the Redirect

Example controller whose sole job is displaying saved booking data:

```java
package com.example.booking.web;

import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@Controller
public class BookingResultController {

    private final BookingQueryService bookingQueryService;

    public BookingResultController(BookingQueryService bookingQueryService) {
        this.bookingQueryService = bookingQueryService;
    }

    @GetMapping("/bookings/{id}")
    public String show(@PathVariable("id") String id, Model model) {
        model.addAttribute(
                "booking", bookingQueryService.findAccessibleBooking(id));
        return "booking/details";
    }

    @GetMapping("/booking/expired")
    public String expired() {
        return "booking/expired";
    }

    @GetMapping("/hotels")
    public String hotels() {
        return "hotels/index";
    }
}
```

`BookingQueryService` in the example is an application service responsible for returning only bookings that the current user is **authorized to view**; never grant booking access merely because the client knows the ID. The corresponding JSP/Thymeleaf views must also exist in the project.

### 6.2. Form Resuming an Execution

Example JSP at the confirmation step:

```jsp
<h1>Booking Confirmation</h1>
<form method="post" action="${flowExecutionUrl}">
    <!-- Form inputs and CSRF hidden input per security configuration -->
    <button type="submit" name="_eventId_back">Back</button>
    <button type="submit" name="_eventId_confirm">Confirm</button>
</form>
```

`flowExecutionUrl` identifies the **ongoing execution**. Submitting the `confirm` event makes Web Flow resume the `review` state and execute the action. The handler's `createExecutionInputMap(...)` is **not where you re-read `hotelId` on every POST**; that input was already placed into context when launching the flow.

## 7. Redirect Strings After Flow Completion

The handler returns redirect targets per the Spring Web Flow contract. Common prefixes:

| Return string | Interpretation | Notes |
| --- | --- | --- |
| `"/bookings/123"` | Default **servlet-relative** path | Depends on the application's servlet mapping |
| `"servletRelative:/bookings/123"` | Path relative to the current Servlet | Use to state intent explicitly |
| `"contextRelative:/bookings/123"` | Path relative to the web application context path | Useful when deployed under `/my-app` |
| `"serverRelative:/bookings/123"` | Path relative to the server root | Check the context path if applicable |
| `"https://example.org/return"` | Absolute URL | Use only with a domain allowlist when truly needed |
| `null` | Not handled specially | Adapter applies its default policy |

**Example:** if the application is deployed at context path `/my-app`, `contextRelative:/bookings/123` redirects to `/my-app/bookings/123` instead of resolving relative to the Servlet path. The return value does not need a `redirect:` prefix like an MVC `@Controller` view name.

Never construct query strings or paths from untrusted client data:

```java
// Do not do this: location taken directly from client input.
return request.getParameter("next");

// Choose a valid URL determined by the server.
return "contextRelative:/hotels";
```

If the redirect target depends on a booking ID, use backend-generated output, restrict allowed types/characters, or URL-encode individual path segments. Moreover, **a successful redirect does not replace transaction checks**: the booking must be saved successfully before end-state `confirmed` publishes its outcome.

## 8. Handling FlowException and Safe Execution Recovery

A request may arrive with a stale execution key because:

- The user pressed Back to an old page after several transitions.
- The HTTP session expired or the repository evicted old executions/snapshots.
- The user resubmitted a form after the flow had already ended.
- Two tabs shared the same state and submitted events nearly simultaneously.

`NoSuchFlowExecutionException` occurs when the infrastructure cannot find an execution for the requested key. Web Flow's default behavior may restart the flow; for journeys with important data, restarting **without explanation** often confuses users. A custom handler can redirect to a dedicated page:

```java
@Override
public String handleException(
        FlowException exception,
        HttpServletRequest request,
        HttpServletResponse response) {
    if (exception instanceof NoSuchFlowExecutionException) {
        return "contextRelative:/booking/expired";
    }
    return null;
}
```

The recovery page should explain that the working session expired, offer a button to start a new booking, and only offer reloading a draft if the system **actually persists drafts durably**. Never assume old session/`flowScope` data still exists. All data recovery operations require authorization.

When encountering another `FlowException`, such as an action or transaction failure, **do not** treat it as an expired session. Let the exception propagate to Spring MVC's exception resolver/logging or handle it inside the flow per design policy. When displaying errors to users, never expose stack traces, execution keys, tokens, SQL, or sensitive details.

### Can a Custom Handler Replace Security Rules?

No. An input map built from an HTTP request only contains **suggested input**; it does not prove user permissions. To ensure security:

1. Enforce authentication and authorization via Spring Security/services/flows as required.
2. Validate `hotelId` and access permissions inside the service, not only with a regex in the handler.
3. Enforce CSRF protection on POSTs and never treat a request carrying an execution key as automatically authorized.
4. Prevent double submits and design idempotent transactions when confirming bookings.
5. Restrict redirects to fixed URLs or allowlists; never accept arbitrary `next` parameters from clients.
6. Store data in the appropriate `flowScope`/`viewScope`; never store per-user mutable form state in fields of singleton handler beans.

## 9. Distinguishing Custom FlowHandler from Other Extension Points

| Need | Where to customize? | Why? |
| --- | --- | --- |
| Select inputs when **launching** a flow | `AbstractFlowHandler.createExecutionInputMap` | Controls inputs at the HTTP boundary |
| Redirect to an MVC controller after an **end-state** | `AbstractFlowHandler.handleExecutionOutcome` | Keeps external URLs out of flow XML |
| Recover from expired-execution errors for **one flow** | `AbstractFlowHandler.handleException` | Provides journey-specific recovery messaging |
| Derive flow ID from non-default URL rules | `FlowHandlerMapping` / `FlowUrlHandler` or `FlowHandler.getFlowId()` as appropriate | Controls flow selection without altering state transitions |
| Condition to transition to another state | `transition`, `decision-state`, or action in XML | Belongs to navigation logic |
| Convert form inputs into a Java object | `view-state model`, binding/conversion service | Do not place form binding for every state into a custom handler |
| Check `@NotBlank`, `@Email`, or policies | Validator and service | Not the job of an MVC integration handler |
| Customize repository, snapshots, and conversations | `FlowExecutor` / repository config | Applies to all executions, not just one flow's URL |
| Handle Ajax requests and Ajax redirects | `FlowHandlerAdapter.setAjaxHandler(...)`, view rendering | Chooses protocol and fragments, distinct from outcome handler |
| Business logic creating bookings, transactions | Spring service / `action-state` | Needs consistency and independent testability |

For requirements specific to **a single flow**, a custom `AbstractFlowHandler` is usually clearer than subclassing `FlowHandlerAdapter` globally. However, if the goal is merely changing an internal transition in a flow, edit the XML and test its behavior instead of writing an unnecessary custom handler.

## 10. Testing Custom Handler Hooks

Write both direct **unit tests** for the hooks and **integration tests** through Spring MVC to confirm the bean is actually selected by name.

### 10.1. Unit Testing Input Map and Outcomes with JUnit 5

Illustrative snippet using `spring-test` for `MockHttpServletRequest`:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;
import org.springframework.webflow.execution.FlowExecutionOutcome;

class BookingFlowHandlerTest {

    private final BookingFlowHandler handler = new BookingFlowHandler();

    @Test
    void extractsOnlyTypedHotelId() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setParameter("hotelId", "42");
        request.setParameter("isAdmin", "true"); // Excluded from flow.

        MutableAttributeMap<Object> input =
                handler.createExecutionInputMap(request);

        assertEquals(42L, input.get("hotelId"));
        assertNull(input.get("isAdmin"));
    }

    @Test
    void confirmedRedirectsToBookingDetails() {
        LocalAttributeMap<Object> output = new LocalAttributeMap<>();
        output.put("bookingId", "BK-1024");
        FlowExecutionOutcome outcome =
                new FlowExecutionOutcome("confirmed", output);

        String location = handler.handleExecutionOutcome(
                outcome,
                new MockHttpServletRequest(),
                new MockHttpServletResponse());

        assertEquals("contextRelative:/bookings/BK-1024", location);
    }

    @Test
    void cancelledRedirectsToHotels() {
        FlowExecutionOutcome outcome = new FlowExecutionOutcome(
                "cancelled", new LocalAttributeMap<>());

        assertEquals(
                "contextRelative:/hotels",
                handler.handleExecutionOutcome(
                        outcome,
                        new MockHttpServletRequest(),
                        new MockHttpServletResponse()));
    }
}
```

These tests only prove **the handler's methods return the expected results**. They do not prove `FlowHandlerMapping` actually picked the `booking` bean or that `/booking` runs the flow.

### 10.2. What Integration Tests Must Verify

A `MockMvc` test should load a real `WebApplicationContext` containing the registry, adapter, mapping, custom handler, and view resolver. Important scenarios:

| Scenario | Request | Expectation |
| --- | --- | --- |
| Handler selected | `GET /booking?hotelId=42` | Input map has `Long 42`; execution starts at `selectDates` |
| Invalid input | `GET /booking?hotelId=abc` | HTTP 400 or configured input error policy, no booking created |
| Extra parameters | Includes `isAdmin=true` | Field is excluded from input map |
| Resume flow | POST to `flowExecutionUrl` with `_eventId_next` | Engine moves to `review`, handler does not start a new execution |
| Confirm | POST `confirm` event and backend creates booking | Flow finishes, redirects to `/bookings/{bookingId}` |
| Cancel | POST `cancel` event | Redirects to `/hotels` |
| Missing execution | POST with stale key/expired session | Redirects to `/booking/expired` if hook handles that exception |
| Service failure | Service throws non-expiration exception | Not turned into "success" or "session expired" |
| Multi-tab safety | Two executions edit data concurrently | No unintended overwrite; backend enforces idempotency and concurrency |

When testing over HTTP, preserve the session cookie, CSRF token, and execution URL extracted from the latest view. Once the flow finishes, never attempt to reuse the execution key to create a second booking.

### 10.3. Testing the Flow Independently

Use `AbstractXmlFlowExecutionTests` or equivalent test support to verify **events/transitions/actions** inside the XML. These tests do not care which redirect URL the custom `FlowHandler` returns. Conversely, handler unit tests do not need a database to verify outcome routing.

This separation avoids oversized tests that fail to pinpoint whether a bug lies in the engine, handler mapping, redirect, or transaction.

## 11. Common Mistakes When Customizing per Flow

| Symptom | Possible cause | How to diagnose |
| --- | --- | --- |
| Subclass created but hooks never run | Bean name does not equal flow ID or bean is not in the active context | Check `@Bean(name="booking")` and `FlowHandlerMapping` |
| Cannot override `getFlowId(...)` | Used outdated signature from old docs instead of Javadoc | Use parameterless `public String getFlowId()` |
| `hotelId` input is missing | Wrong parameter name, flow XML expects another name, request is resuming rather than launching | Check `<input>`, `createExecutionInputMap`, and execution URL |
| Input is String while service expects Long | Not converted at boundary or wrong converter | Create `Long` input after validation, check types |
| Flow finishes but reopens initial screen | `handleExecutionOutcome` returned `null` or default handler was selected | Verify bean mapping and outcome ID |
| Redirect uses wrong context path | Returned servlet-relative path in app with different mapping | Use `contextRelative:` or appropriate prefix |
| Redirect goes to unsafe URL | Concatenated raw client input into URL | Use backend ID, allowlist, and URL-encode path segments |
| Result page returns 404 | Target controller lacks route or view resolver mismatch | Check `@GetMapping` and view resources |
| Session timeout silently starts new flow | Adapter's default recovery | Customize exception hook and recovery page |
| SQL error treated as expired session | `handleException` catches every `FlowException` | Handle only specific exception types, return `null` for others |
| Confirmation runs twice | Non-idempotent double submit/retry | Check transactions, business locks, unique keys |
| Submit never reaches handler | Controller route or another handler mapping has higher priority | Check URL and `HandlerMapping` order |

Effective debugging order: **verify flow ID → verify handler bean name → mapping → adapter/executor → input map → state/event → outcome/exception → redirect destination**. If a bug happens during state binding/validation, do not try to fix it in `handleExecutionOutcome`.

## 12. Practice Exercise

An application has a `subscription` flow with three tiers: `basic`, `pro`, and `enterprise`. Design `SubscriptionFlowHandler extends AbstractFlowHandler`:

1. In `createExecutionInputMap(...)`, accept only a `plan` input matching one of the three predefined tiers; otherwise return an appropriate HTTP error.
2. When the flow reaches `end-state id="activated"` with output `subscriptionId`, redirect to `contextRelative:/subscriptions/{id}`.
3. When reaching `end-state id="cancelled"`, redirect to `contextRelative:/plans`.
4. When encountering `NoSuchFlowExecutionException`, redirect to `contextRelative:/subscription/expired`; for other errors, do not assume session expiration.
5. Declare the handler bean with **name="subscription"** and register flow definition ID `subscription`.
6. Write unit tests for valid/invalid inputs and activated/cancelled outcomes, plus an integration test confirming MVC actually uses the custom handler.

**Completion criteria:** explain why the handler controls only **the HTTP boundary of one flow**, while state selection, validation, transactions, and data mutations remain the responsibility of the flow definition and services.

## 13. Key Takeaways

- `AbstractFlowHandler` is the base class for `FlowHandler`, used when you need to customize **inputs, outcomes, exceptions, or the flow ID** for a specific flow.
- In Spring Web Flow 3.x (Jakarta Servlet API), the right hook signature is **parameterless `getFlowId()`**.
- `createExecutionInputMap(...)` runs when **launching a new execution**, not for binding every request during resumption.
- `handleExecutionOutcome(...)` processes **outcomes from end-states**, enabling redirects to a Spring MVC controller without embedding controller URLs inside flow XML.
- `handleException(...)` should catch only recoverable errors, especially missing execution keys; leave other exceptions for infrastructure handling.
- **The custom FlowHandler bean name must match the flow ID** for `FlowHandlerMapping` to select it by convention.
- In multi-step applications, clearly distinguish **flow ID, state ID, event ID, execution key, outcome ID**, and view name.
- Custom handlers never replace authorization, CSRF, Bean Validation, transactions, idempotency, scope management, or integration testing.

### References

- [Spring Web Flow 3.0.1 – AbstractFlowHandler Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/servlet/AbstractFlowHandler.html): hook signatures and return value semantics.
- [Spring Web Flow 3.0.1 – FlowHandler Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/servlet/FlowHandler.html): integration interface for a flow.
- [Spring Web Flow 3.0.1 – FlowHandlerMapping Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/servlet/FlowHandlerMapping.html): custom handler bean precedence and flow ID resolution.
- [Spring Web Flow 3.0.1 – Reference Guide, Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.1/reference/#spring-mvc-integration): registering custom FlowHandlers, outcome handling, and redirect prefixes.
- [Spring Framework – Spring MVC DispatcherServlet](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet.html): HandlerMapping/HandlerAdapter contracts and exception resolution.
