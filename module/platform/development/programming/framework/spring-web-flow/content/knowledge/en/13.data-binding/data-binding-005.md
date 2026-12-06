# Receiving inputs when launching a flow from the MVC layer in Spring Web Flow

## 1. Problem statement and learning objectives

In **Spring Web Flow (SWF)**, a multi-step web journey is modeled with `state`, `event`, `transition`, and `subflow`. When a journey begins, the flow typically needs data identifying the target entity: a hotel ID when booking a room, an application ID when reviewing a request, or an order ID when opening a refund workflow.

For example, a user views hotel details on a Spring MVC page and clicks **Book now**. The current page knows `hotelId=42`; the `booking` flow needs this value to load hotel details, initialize state, and render the check-in/check-out date step.

This is the bridge between two layers:

- **Spring MVC** receives the HTTP request, resolves the route, reads request parameters, authenticates the user, and decides which flow to launch.
- **Spring Web Flow** creates a new flow execution, receives the initial input set, maps inputs according to the flow definition, and runs the first state.

Startup inputs are passed through the **execution input map**. This is the contract between MVC and the flow; not every request parameter is automatically pushed into the flow.

After this lesson, you will be able to:

1. Distinguish HTTP request parameters, the MVC Model, flow inputs, and data in `flowScope`.
2. Declare inputs using the `<input>` element and specify the types the flow expects.
3. Use `FlowHandler.createExecutionInputMap(...)` to map data from an MVC request to a flow.
4. Configure `FlowHandlerMapping` and `FlowHandlerAdapter` so MVC can launch flows.
5. Distinguish a request that launches a new execution from a request that resumes an existing execution.
6. Handle missing inputs, wrong types, duplicate parameters, unauthorized access, and security scenarios.
7. Write tests for input mapping and the end-to-end path from MVC to the first state.

## 2. Distinguishing data categories

An HTTP request can carry many kinds of data, each with its own lifecycle and role.

| Concept | Origin | Lifecycle | Role |
|---|---|---|---|
| **HTTP request parameter** | Query string or form body | Single request | Receives browser-submitted data, e.g., `hotelId=42`. |
| **Spring MVC Model** | Controller returns `ModelAndView`/`Model` | Tied to the MVC request and view | Supplies data to the controller's template. |
| **Flow execution input** | MVC FlowHandler or FlowExecutor caller | At execution launch | Supplies initial data to the flow. |
| **Flow input** | `<input>` element in the flow definition | Mapped when the flow starts | Declares names, types, and entry constraints of the journey. |
| **flowScope** | Web Flow execution | Across the execution lifecycle | Retains data needed across multiple states/requests. |
| **requestParameters** | Web Flow external context | Current request | Reads HTTP parameters of the active request; does not automatically persist across the flow. |

**Adding attributes to the MVC Model does not automatically create flow inputs.** For example, `model.addAttribute("hotelId", 42L)` only supplies data to the MVC view. When redirecting to a flow URL, `FlowHandler` still needs an explicit mechanism to receive and map that value.

Likewise, a request with `?hotelId=42` does not mean Web Flow automatically saves that value into `flowScope.hotelId`. It must be mapped via the execution input map or an appropriate launch mechanism.

```mermaid
flowchart LR
    B["Browser request<br/>hotelId=42"] --> M["Spring MVC"]
    M --> H["FlowHandler<br/>createExecutionInputMap"]
    H --> I["Execution input map<br/>hotelId → 42"]
    I --> F["FlowExecutor launches flow"]
    F --> D["Flow definition<br/><input name=hotelId>"]
    D --> S["Flow input / flow context"]
    S --> A["on-start / first state"]
```

The diagram depicts a **new launch**. Once a flow has an execution key, subsequent requests resume that execution; they do not rebuild initial inputs as a fresh launch.

## 3. Declaring inputs in the flow definition

### 3.1. The `<input>` element

A flow declares the data it expects from outside:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="loadHotel">

    <input name="hotelId" type="java.lang.Long" required="true" />

    <on-start>
        <evaluate expression="hotelService.findHotel(hotelId)"
                  result="flowScope.hotel" />
    </on-start>

    <view-state id="loadHotel" view="booking/enterDates">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="loadHotel" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

In this example:

- `name="hotelId"` is the input name required by the flow.
- `type="java.lang.Long"` declares the desired data type. Conversion relies on the flow builder's conversion service.
- `required="true"` indicates a mandatory input per flow configuration.
- `hotelId` can be used in flow actions; the lookup result is placed in `flowScope.hotel` for subsequent states.

Do not declare inputs for every request parameter. Declare only values that are **meaningful inputs to the journey**, such as `hotelId`, `draftId`, `orderId`, or `campaignCode`. UI parameters such as `submitButton`, `pageX`, or tracking parameters generally should not become flow inputs.

### 3.2. Inputs are not the same as a form model

Flow input is initial data to start the journey. A form model is an object used by a `view-state` to bind user-submitted form fields.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDates">

    <input name="hotelId" type="java.lang.Long" required="true" />

    <var name="bookingForm"
         class="com.example.booking.BookingForm" />

    <on-start>
        <evaluate expression="bookingService.createDraft(hotelId)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="enterDates"
                view="booking/enterDates"
                model="bookingForm">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="enterDates" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

Here:

- `hotelId` is the **startup input**.
- `booking` is business data loaded/initialized from the service.
- `bookingForm` is the model for the date entry form.
- The user edits `bookingForm` via postback; data is bound according to the `view-state`'s policy.
- Flow input does not automatically bind every HTML field into the form model.

If an ID is needed across multiple states, the flow can reference the input by name or store a processed result in `flowScope`. Explicitly assign business data via actions when needed instead of relying on a request parameter that exists only on the initial request.

### 3.3. Data types and conversion

HTTP parameters are normally strings. When a handler puts `"42"` into the map and the flow declares input `hotelId` of type `Long`, Web Flow must convert the value. If the request sends `hotelId=abc`, type mapping can fail before the first state runs.

Two common approaches:

1. **Put the string into the input map and let flow input / the conversion service convert it.** This leverages the conversion service configured on `FlowBuilderServices`.
2. **Validate and convert early in MVC/`FlowHandler`.** This rejects bad data early and lets you return a tailored message proactively.

Choose one clear contract. Do not parse manually across multiple layers with inconsistent rules and no tests.

## 4. Receiving inputs from Spring MVC with FlowHandler

### 4.1. FlowHandler is the extension point for launch

In Spring MVC integration, `FlowHandlerAdapter` receives requests and uses `FlowExecutor` to launch or resume flows. `FlowHandler` is the extension point allowing you to customize:

- The flow ID to run for a request.
- The execution input map when **launching a new flow**.
- How outcomes are handled when the flow ends.
- How flow exceptions are handled.

Core method:

```java
MutableAttributeMap<Object> createExecutionInputMap(
        HttpServletRequest request);
```

`FlowHandler` reads allowed parameters from the request and places them into a `MutableAttributeMap`. The adapter passes this map as input when launching the execution.

### 4.2. Booking FlowHandler example

Suppose the launch URL is:

```text
GET /booking?hotelId=42
```

Handler:

```java
package com.example.booking.web;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.binding.collection.LocalAttributeMap;
import org.springframework.binding.collection.MutableAttributeMap;
import org.springframework.webflow.mvc.servlet.FlowHandler;

public class BookingFlowHandler extends FlowHandler {

    @Override
    public String getFlowId(HttpServletRequest request) {
        return "booking";
    }

    @Override
    public MutableAttributeMap<Object> createExecutionInputMap(
            HttpServletRequest request) {

        MutableAttributeMap<Object> input = new LocalAttributeMap<>();

        // Only map declared flow inputs.
        String hotelId = request.getParameter("hotelId");
        if (hotelId != null) {
            input.put("hotelId", hotelId);
        }

        return input;
    }
}
```

This example targets modern stacks using Jakarta Servlet. On older Web Flow 2.x Servlet stacks, the import may be `javax.servlet.http.HttpServletRequest`; packages and APIs must match the version in use.

Key points to note:

- `getFlowId(...)` returns the flow ID in the registry. If default URL mapping already resolves the right flow, you can use the default handler; override it when custom routing is needed.
- `createExecutionInputMap(...)` puts only `hotelId` into the map. Other query parameters are not automatically forwarded into the flow.
- The value in this example is still a `String`. The flow input `type="java.lang.Long"` and conversion service handle type conversion.
- If the parameter is not sent, the map lacks the `hotelId` key; a flow declaring a required input cannot start as a valid request.
- Never blindly dump `request.getParameterMap()` into the map. The input list must be allowlisted.

### 4.3. Registering the handler with FlowHandlerMapping

Concise Spring XML example:

```xml
<bean id="bookingFlowHandler"
      class="com.example.booking.web.BookingFlowHandler" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="flowHandlers">
        <map>
            <entry key="booking" value-ref="bookingFlowHandler" />
        </map>
    </property>
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

This snippet illustrates registering a custom handler for flow ID `booking`. A complete application context also requires the Spring beans/Web Flow namespaces and the corresponding `flowRegistry` and `flowExecutor` beans.

`FlowHandlerMapping` selects the handler for the flow mapping; `FlowHandlerAdapter` processes the request using the executor. Ensure mapping order prevents another controller or handler mapping from intercepting the flow URL first. If the request never reaches `FlowHandlerAdapter`, `createExecutionInputMap(...)` will not be called.

### 4.4. Validating inputs early at the MVC boundary

If you want to reject bad IDs right in `FlowHandler`, you can parse upfront:

```java
@Override
public MutableAttributeMap<Object> createExecutionInputMap(
        HttpServletRequest request) {

    String raw = request.getParameter("hotelId");
    if (raw == null || raw.isBlank()) {
        throw new IllegalArgumentException("Missing hotelId");
    }

    final Long hotelId;
    try {
        hotelId = Long.valueOf(raw);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException("hotelId must be a whole number", ex);
    }

    MutableAttributeMap<Object> input = new LocalAttributeMap<>();
    input.put("hotelId", hotelId);
    return input;
}
```

This passes an already-parsed `Long` into the execution input map. Configure an appropriate exception resolver/handler to return a friendly message if input is invalid; do not let `IllegalArgumentException` become an uncontrolled technical error page.

If you let the flow input type / conversion service handle `String → Long`, test malformed strings and verify how your application's `FlowHandlerAdapter`/exception resolver handles launch errors. Either way, user-facing messages should explain what to fix without exposing stack traces.

## 5. How FlowHandlerAdapter distinguishes launch and resume

This is the single most important distinction for understanding input lifecycles.

### 5.1. New launch request

A request to a flow URL without a valid execution key is treated as a flow launch request. The adapter:

1. Resolves the flow ID via the handler/mapping.
2. Calls `createExecutionInputMap(request)` to collect initial inputs.
3. Uses `FlowExecutor` to launch an execution for that flow ID with the input map.
4. Flow inputs are mapped and the first state starts running.
5. Web Flow renders a view or issues a redirect per handler configuration.

Example:

```text
GET /booking?hotelId=42
    ↓
FlowHandlerMapping → booking
    ↓
BookingFlowHandler.createExecutionInputMap()
    ↓
{ hotelId: "42" }
    ↓
FlowExecutor.launchExecution(...)
    ↓
<input name="hotelId" type="java.lang.Long" />
    ↓
on-start → loadHotel → enterDates
```

### 5.2. Resume request for an existing execution

Once the flow has launched, the response/URL carries execution information so subsequent requests continue the same journey. When the user clicks `next`, `back`, or `cancel`, the adapter recognizes the active execution and **resumes** it.

A resume request is not a new launch; do not expect the handler to recreate initial inputs. Form changes in subsequent requests must be received via flow binding/events or an explicit data-update mechanism.

Example:

```text
POST /booking?execution=<execution-key>
    _eventId_next=
    checkinDate=2026-12-01
    checkoutDate=2026-12-04

    ↓
FlowHandlerAdapter recognizes execution key
    ↓
FlowExecutor.resumeExecution(...)
    ↓
view-state binding + validation
    ↓
transition next
```

The execution key in the example is purely symbolic; Web Flow generates real keys. Never hardcode keys or assemble resume URLs with static strings.

### 5.3. Why not use the input map on every POST?

If every postback ran launch logic again, the application could create a new execution instead of resuming the existing one. Consequences:

- `flowScope` data from the previous journey is no longer the active context.
- Users may accidentally spawn multiple executions when clicking submit repeatedly.
- Back/Refresh may land on an unexpected execution.
- Initial inputs may be re-evaluated, overwriting startup state.
- Tests struggle to separate launch bugs from resume bugs.

Reserve the **input map for startup**, and use **view-state binding/events** for subsequent form steps.

## 6. Launching a flow from an MVC Controller

An MVC controller can act as an entry page: receiving a hotel selection, validating parameters, and redirecting to the flow endpoint. The simplest approach is to let `FlowHandlerMapping`/`FlowHandlerAdapter` handle the launch request.

### 6.1. Controller redirecting to a flow URL

```java
@Controller
@RequestMapping("/hotels")
public class HotelController {

    @GetMapping("/{hotelId}/book")
    public String startBooking(@PathVariable Long hotelId) {
        // Check whether the hotel exists / is visible here if desired.
        return "redirect:/booking?hotelId=" + hotelId;
    }
}
```

When the browser follows the redirect to `/booking?hotelId=42`, `BookingFlowHandler` builds the input map and the flow starts.

This fits when the URL contains only non-sensitive IDs. Query strings can appear in browser history, proxy logs, analytics, and `Referer` headers; never pass passwords, tokens, personal data, or sensitive form payloads in query strings.

If you need to pass sensitive data, use a POST launch endpoint with CSRF protection and a controlled transfer mechanism such as a server-side one-time reference. Never move secrets into GET parameters just for URL convenience.

### 6.2. The MVC Model does not automatically become flow input

The following example is **not sufficient** to supply input to a flow:

```java
@GetMapping("/start")
public String start(Model model) {
    model.addAttribute("hotelId", 42L);
    return "redirect:/booking";
}
```

Across a redirect, the original `Model` generally does not survive as the target view's model. Even if flash attributes are used, `FlowHandler` still needs to be designed to read and map that value. Do not treat the MVC `Model` as an automatic `FlowExecutor` input map.

If using flash attributes, verify `FlashMap` behavior, redirect semantics, and how `FlowHandler` retrieves the data. Use it only with a clear reason; do not turn flash storage into an uncontracted input bag.

### 6.3. When does a controller call FlowExecutor directly?

Standard integration typically uses `FlowHandlerAdapter`. An application with an endpoint that must launch an execution with custom logic can call `FlowExecutor.launchExecution(...)` with the flow ID, input map, and an appropriate `ExternalContext`.

```java
FlowExecutionResult result =
        flowExecutor.launchExecution("booking", input, externalContext);
```

This is a **conceptual API snippet**, not a complete controller. In Servlet MVC, you must construct an `ExternalContext` matching the request/response/servlet context, handle outcomes/redirects, and preserve the execution key according to your version's contract. Unless you have specialized needs, `FlowHandlerAdapter` saves you from reimplementing those details.

Never call `launchExecution(...)` on every form POST in place of resume. Endpoints must distinguish requests starting a new journey from requests continuing an active execution.

## 7. Mapping multiple inputs and request data

### 7.1. Input allowlisting

Suppose the flow needs `hotelId` and `promotionCode`:

```java
@Override
public MutableAttributeMap<Object> createExecutionInputMap(
        HttpServletRequest request) {

    MutableAttributeMap<Object> input = new LocalAttributeMap<>();

    String hotelId = request.getParameter("hotelId");
    String promotionCode = request.getParameter("promotionCode");

    if (hotelId != null) {
        input.put("hotelId", hotelId);
    }
    if (promotionCode != null && !promotionCode.isBlank()) {
        input.put("promotionCode", promotionCode.trim());
    }

    return input;
}
```

Flow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="loadHotel">

    <input name="hotelId" type="java.lang.Long" required="true" />
    <input name="promotionCode" type="java.lang.String" required="false" />

    <on-start>
        <evaluate expression="hotelService.findHotel(hotelId)"
                  result="flowScope.hotel" />
        <evaluate expression="promotionService.findPromotion(promotionCode)"
                  result="flowScope.promotion" />
    </on-start>

    <view-state id="loadHotel" view="booking/enterDates" />
</flow>
```

`promotionCode` is an optional input. The service must handle `null`/empty strings under an explicit contract; do not run a lookup without a code if the service does not support that case.

### 7.2. Do not dump all request parameters into the input map

The following pattern is discouraged:

```java
// Not recommended: accepts every parameter sent by the client
input.putAll(request.getParameterMap());
```

Reasons:

- Clients can inject fields outside the flow contract.
- Multi-valued parameters with the same name may behave unexpectedly.
- UI, tracking, and CSRF parameters can leak into flow inputs.
- Unneeded data may linger in flow/session storage.
- UI changes can unintentionally alter the flow launch contract.

Pass only declared, validated inputs. For parameters that might repeat, such as `role=user&role=admin`, use `getParameterValues()` when you need to detect and reject multiple values rather than silently taking the first one.

### 7.3. Which data should come from Principal instead of the request?

Never trust parameters such as:

```text
userId=1001
role=ADMIN
tenantId=other-company
approved=true
```

Clients can modify them freely. If the flow needs the current user identity, roles, or tenant, obtain them from the authenticated `Principal` / Spring Security context and enforce authorization in the service. Never rely on a submitted `userId` to decide whether a user can view a booking.

The handler can obtain the principal from the request and place a verified identifier into input if the architecture calls for it. Even then, the service must check ownership when loading data. Flow input is not a security boundary.

## 8. Type conversion, missing data, and launch errors

### 8.1. Flow input types

```xml
<input name="hotelId" type="java.lang.Long" required="true" />
<input name="source" type="java.lang.String" required="false" />
```

If the handler places `"42"` in the map, the conversion service can convert it to `Long`. If the request sends `"hotel-42"`, conversion fails. The exact exception and timing depend on builder/conversion configuration; check logs for your version.

| Input | Issue | Handling |
|---|---|---|
| `hotelId` omitted | Missing required input | Check at the MVC boundary and flow contract. |
| `hotelId=` | Empty string | Define whether empty counts as missing or invalid. |
| `hotelId=abc` | Cannot convert to Long | Return a clear input error; never launch with dummy data. |
| `hotelId=0` or negative | Parses but business-invalid | Service/validator checks existence and ID rules. |
| `hotelId=42&hotelId=43` | Duplicate parameter | Reject or define multi-value handling explicitly. |
| Valid ID but user lacks ownership | Authorization violation | Service denies access without leaking data. |

`required="true"` declares the entry contract but does not replace authorization or resource existence checks. For errors that need to render a friendly MVC form, validate early in the controller/handler before calling launch.

### 8.2. Responding when input is invalid

A clear process:

1. Controller or `FlowHandler` reads only allowlisted parameters.
2. Check presence/emptiness, format, and value multiplicity.
3. Verify current identity; never trust client-supplied roles or user IDs.
4. Convert types or put typed values into the map.
5. Flow declares matching inputs and starts execution.
6. `on-start` calls the service to verify resource existence and access permissions.
7. If invalid, return an appropriate error page/redirect via exception handling or a designed business path.

Never return stack traces or exception class names to users. Server logs should record correlation ID, flow ID, input name, and error category; avoid logging tokens, session cookies, or unnecessary personal data.

### 8.3. Do not turn the input map into a business execution step

`createExecutionInputMap(...)` should focus on **reading, filtering, and normalizing inputs**. Do not put booking creation, pricing, email sending, or database writes inside the handler. Let flow actions/services handle business logic after inputs are resolved.

This keeps mapping independently testable, lets the flow be reused from other callers, and prevents partial business processing before a flow execution is even created.

## 9. Input and subflows: two distinct contracts

A flow launched from MVC receives external inputs. A subflow is called by a parent flow via `subflow-state` and receives data through the parent's input mapping:

```xml
<subflow-state id="selectRoom" subflow="room-selection">
    <input name="hotelId" value="flowScope.hotel.id" />
    <transition on="roomSelected" to="reviewBooking" />
</subflow-state>
```

Here:

- `hotelId` is the input of the `room-selection` subflow.
- `flowScope.hotel.id` is an expression reading data from the parent flow.
- This is not MVC's `createExecutionInputMap(...)`; the subflow is launched while the parent flow is running.

If the child flow declares an input named `propertyId` while the parent passes `hotelId`, map the right name; otherwise, the child flow is missing its input. When debugging, inspect the two boundaries separately: **MVC → top-level flow** and **parent flow → subflow**.

A subflow also needs a small, clear, typed contract. Never pass the entire request parameter map directly into a subflow as a substitute for input mapping.

## 10. Spring MVC integration configuration example

### 10.1. Flow registry and executor

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="booking"
        path="/WEB-INF/flows/booking/booking-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry" />
```

This is a configuration fragment; the application also needs namespaces, builder services, a view resolver, and business beans.

### 10.2. Handler mapping and adapter

```xml
<bean id="bookingFlowHandler"
      class="com.example.booking.web.BookingFlowHandler" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="flowHandlers">
        <map>
            <entry key="booking" value-ref="bookingFlowHandler" />
        </map>
    </property>
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

Exact URL mapping depends on `FlowUrlHandler`, servlet mappings, and MVC configuration. The `/booking` URL is illustrative; verify the actual route in your application.

### 10.3. Flow definition receiving inputs

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterDates">

    <input name="hotelId" type="java.lang.Long" required="true" />

    <var name="bookingForm"
         class="com.example.booking.BookingForm" />

    <on-start>
        <evaluate expression="hotelService.findBookableHotel(hotelId)"
                  result="flowScope.hotel" />
    </on-start>

    <view-state id="enterDates"
                view="booking/enterDates"
                model="bookingForm">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="enterDates" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

`hotelService.findBookableHotel(...)` must verify that the hotel exists and the current user is permitted to access it. If it returns `null`, the flow must handle that explicitly, such as transitioning to a not-found state or throwing a business exception handled by the handler. Do not let templates dereference a null object before catching the error.

## 11. Testing MVC-to-flow inputs

Meaningful tests should verify **the created map**, **that the flow receives the right type**, and **that subsequent requests resume the right execution**.

### 11.1. Unit test for FlowHandler

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import jakarta.servlet.http.HttpServletRequest;
import org.junit.jupiter.api.Test;
import org.springframework.webflow.core.collection.MutableAttributeMap;

class BookingFlowHandlerTest {

    @Test
    void mapsOnlyHotelId() {
        HttpServletRequest request = mock(HttpServletRequest.class);
        when(request.getParameter("hotelId")).thenReturn("42");
        when(request.getParameter("admin")).thenReturn("true");

        BookingFlowHandler handler = new BookingFlowHandler();
        MutableAttributeMap<Object> input =
                handler.createExecutionInputMap(request);

        assertEquals("42", input.get("hotelId"));
        assertFalse(input.contains("admin"));
    }
}
```

This test verifies the allowlist. Because the example handler passes strings, the assertion checks the value is `"42"`; the flow input `type="java.lang.Long"` converts it at launch. If the handler uses the early-parse variant, the test should assert `42L` instead of a String.

### 11.2. Integration test for flow inputs

Using test support appropriate for your Web Flow version, or launching the flow via `FlowExecutor` in a test context:

1. Create an input map with `hotelId = 42L` or `"42"` depending on your conversion strategy.
2. Launch the `booking` flow.
3. Assert the first state is `enterDates` after `on-start` completes.
4. Verify the service was called with the right ID and `flowScope.hotel` holds expected data.
5. Launch without `hotelId`; assert the flow rejects the missing required input.
6. Launch with `"abc"`; assert the conversion error is classified properly.
7. Send event `next` on the active execution; verify the resume request does not re-run execution input creation as a new launch.
8. Verify the input map does not accept `admin`, `role`, or `tenantId` injected by the client.

### 11.3. MVC web integration test

A test using `MockMvc` or an equivalent test client should:

- Call the exact flow URL through `FlowHandlerMapping`.
- Preserve the same HTTP session/cookies across requests.
- Verify the handler is called on launch with the expected flow ID.
- Verify the redirect/rendered response contains the Web Flow-generated execution key.
- Send the subsequent POST using the real execution URL extracted from the response and the appropriate event.
- Verify `createExecutionInputMap(...)` is not used as a postback field-binding mechanism.
- Verify CSRF/security when the launch endpoint is POST or when the app requires tokens.

Never hardcode an execution key like `e1s1` in web tests. Extract the URL/key from the response so tests reflect the running version's repository and handler.

### 11.4. Input test matrix

| ID | Launch request | Expected verification |
|---|---|---|
| I01 | `hotelId=42` | Map contains `hotelId`, flow receives `Long` and enters first state. |
| I02 | Missing `hotelId` | Required input is rejected per contract. |
| I03 | `hotelId=abc` | Launch conversion/validation fails in a controlled way. |
| I04 | `hotelId=` | Empty is cleanly classified as missing or invalid. |
| I05 | `hotelId=42&hotelId=43` | Duplicate parameter handled per policy. |
| I06 | `hotelId=42&admin=true` | `admin` is excluded from the input map. |
| I07 | Valid ID but user lacks permission | Service denies access. |
| I08 | POST launch with bad CSRF token | Security layer rejects before the flow runs. |
| I09 | POST continuing execution with `next` event | Resumes current execution rather than launching a new one. |
| I10 | Open flow URL in another session | Creates an independent execution in the new session. |
| I11 | Flow completes then old URL refreshed | Stale/ended execution handled per application policy. |

## 12. Common errors and troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Flow reports missing input even though URL has `hotelId` | `FlowHandler` omitted parameter or mapping wasn't invoked | Set breakpoint/log in `createExecutionInputMap`. |
| `createExecutionInputMap()` does not run | URL wasn't matched by `FlowHandlerMapping` or request is resuming an execution | Check handler mapping, adapter, and execution key. |
| Flow ID not found | `getFlowId()` returns an ID missing from `FlowRegistry` | Check flow ID and registry mappings. |
| `hotelId` is `String` instead of `Long` | Flow input lacks `type` or conversion service is misconfigured | Check `<input type>` and `FlowBuilderServices`. |
| Conversion error on launch | Bad value or missing converter | Log input name/type and root cause. |
| Controller Model has value but flow cannot see it | MVC Model does not map automatically to execution input | Build `FlowHandler` input map or explicit launch mechanism. |
| Every POST starts a new flow | Request lacks execution key or form action URL is wrong | Check flow execution URL and adapter. |
| Input gets overwritten on resume | Code relaunches or treats request parameter as durable state | Separate launch inputs from postback binding. |
| User alters `hotelId` to view another hotel | Trusting request parameter without authorization check | Enforce authorization in service using current principal. |
| Input map contains unexpected fields | Copying the entire parameter map | Use allowlisting and test forged parameters. |
| Redirect loses data | Expecting MVC Model to survive redirect | Pass explicit flow input or use flash intentionally. |
| Request hits wrong controller | Handler mapping order or overlapping URL mappings | Inspect `HandlerMapping` order and servlet paths. |

When troubleshooting, useful log fields are flow ID, launch/resume mode, input name, and data type. Never log entire requests, cookies, session IDs, or security tokens.

## 13. Security and input contract design

Flow input comes from an external layer. Even when requests originate from an MVC page in the same app, treat client-submitted values as untrusted.

- **Never trust an ID just because it parses as `Long`.** `hotelId=42` parsing cleanly does not prove the user can view hotel 42. The service must verify access against the authenticated user/tenant.
- **Never accept roles or approval flags from the request.** Values like `admin=true`, `approved=true`, or `price=1` should never become inputs unless they are legitimate user inputs validated server-side.
- **Never pass sensitive data in query strings.** Queries appear in browser history, proxy logs, analytics, and `Referer` headers. Use POST with a server-side one-time reference and CSRF protection.
- **Keep the input map small.** Pass only what is needed to start; load the rest through services after authorization. Never keep the entire request parameter map in `flowScope`.
- **Do not use input types in place of business validation.** Type declarations only verify convertibility. Booking dates, room availability, ownership, and promo expiration must be validated in services/validators.
- **Do not place large objects or open resources in inputs.** Flow executions may be persisted across requests/snapshots. Pass IDs or lightweight DTOs rather than Hibernate sessions, JDBC connections, streams, or full entity graphs.

## 14. Practice exercise

### Scenario

An MVC page lists hotels. The user picks a hotel and clicks **Book now**. The `booking` flow needs `hotelId`, `arrivalDate`, and `source`.

### Requirements

1. Declare flow inputs `hotelId` (`Long`), `arrivalDate` (`LocalDate`), and optional `source`.
2. Write `BookingFlowHandler` reading only those three parameters from the request; do not copy `role`, `admin`, `price`, or the full parameter map.
3. Configure `FlowHandlerMapping` registering the `booking` handler and `FlowHandlerAdapter` wired to `FlowExecutor`.
4. Write `on-start` calling a service to load the hotel and check access permissions; store the result in `flowScope`.
5. Create a `view-state` for entering booking details with form binding on user-editable fields.
6. Write an MVC controller redirecting to the launch URL with non-sensitive data only; explain why the MVC `Model` does not automatically become flow input.
7. Write tests for valid `hotelId`, missing, wrong type, duplicate parameter, unauthorized ID, and a request containing `admin=true`.
8. Extract the execution URL from the launch response and POST event `next`; prove it is a resume rather than a relaunch.
9. Test a second session and two tabs to observe how many times the input map is constructed.

### Self-check questions

- How does a flow input differ in lifecycle from `requestParameters`?
- Why does `model.addAttribute("hotelId", 42L)` not pass the value into the flow automatically?
- When is `FlowHandler.createExecutionInputMap()` invoked?
- Why should the input map use an allowlist instead of copying all query/form parameters?
- When should conversion happen in `FlowHandler`, versus letting the flow input conversion service handle it?
- Why might a syntactically valid `hotelId` still be rejected by the service?
- When would you call `FlowExecutor.launchExecution(...)` directly instead of `FlowHandlerAdapter`?
- Why should a resume request not rebuild initial inputs?

The exercise succeeds when you can trace **HTTP request → FlowHandler → execution input map → flow input declaration → on-start/first state**, while distinguishing **execution URL → resume → binding/event → transition** on subsequent requests.

## 15. Pre-release checklist for launching flows from MVC

| Check | Expected result |
|---|---|
| Flow ID mapped accurately | URLs and `FlowRegistry` match |
| Flow inputs declared explicitly | Names, types, required/optional |
| Handler accepts only allowed inputs | Allowlist, never copies full request |
| Input typing consistent | Parsed at one layer or tested conversion |
| MVC Model not confused with flow input | Explicit mapping present |
| Launch and resume separated | Input map applies only at launch |
| Service enforces authorization | ID never replaces access checks |
| Sensitive requests protected | POST/CSRF and no sensitive data in URLs |
| Input map kept small | No large payloads/files/object graphs |
| Error paths intentional | Missing, malformed, unauthorized, expired execution |
| Integration tests use real execution keys | Extracted from response, session/cookies preserved |
| Multi-tab behavior tested | Independent launches and shared execution URLs |

## 16. Summary and references

When launching Spring Web Flow from the MVC layer, treat the **execution input map** as the journey's input contract. MVC/`FlowHandler` reads and selects data from the request; `FlowHandlerAdapter` uses `FlowExecutor` to launch the execution; the flow definition declares inputs with `<input>`; and initial actions can load data into `flowScope`.

Keep one distinction crystal clear: **launch differs from resume**. Initial inputs are provided when creating a new execution; subsequent requests use the execution key to resume the flow, bind form data, and signal events. The MVC `Model` does not automatically become flow input, and request parameters do not automatically persist across states. A small, typed, allowlisted input contract backed by service-level authorization makes flows easier to test, more secure, and more reliable.

### References

1. [Spring Web Flow 3.0.x Reference — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — `FlowHandler`, `FlowHandlerMapping`, `FlowHandlerAdapter`, and customizing the input map.
2. [Spring Web Flow 4.0.x Reference — Spring MVC Integration](https://docs.spring.io/spring-webflow/docs/4.0.x/reference/) — MVC integration and flow execution in the 4.x line.
3. [Spring Web Flow 3.0.x Reference — Flow Input/Output](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — declaring flow inputs, types, and data mapping.
4. [Spring Web Flow API — FlowHandler](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandler.html) — contract for customizing flow ID, execution input map, outcome, and exceptions.
5. [Spring Web Flow API — FlowExecutor](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutor.html) — launching and resuming flow executions.
6. [Spring Framework Reference — Web MVC](https://docs.spring.io/spring-framework/reference/web/webmvc.html) — request mapping, controllers, models, and servlet integration.
