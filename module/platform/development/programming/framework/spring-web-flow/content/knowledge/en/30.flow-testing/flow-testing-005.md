# MockExternalContext for Inputs, Events, and Users in Spring Web Flow

A hotel booking flow might receive `hotelId` at startup, read the current user's details to create a draft, receive a `proceed` event when the user finishes the form, and receive a `confirm` event at the final step. During testing, you need to simulate the **external context** of each request accurately: startup data, request parameters, event IDs, the user, and sometimes locale or session state.

Spring Web Flow (SWF) provides `MockExternalContext` for that purpose in flow execution tests. It is a mock implementation of `ExternalContext`, letting tests configure the information a flow sees when starting or resuming an execution. This lesson belongs to the **Flow Testing** chapter of the `SPRING_WEB_FLOW` module, focusing on three key data groups: **flow inputs**, **events and request parameters**, and **the current user**.

A distinction to make up front: flow inputs are passed via the dedicated argument of `startFlow(input, context)`; request parameters are put onto `MockExternalContext`; events are simulated via `setEventId(...)` when resuming a flow; and the principal is supplied via `setCurrentUser(...)`. These four mechanisms are related but not interchangeable.

## 1. What Does MockExternalContext Represent?

`ExternalContext` is the abstraction over the external environment calling into Web Flow. In a web application, that environment is typically the servlet request/session; in flow tests, you do not need to spin up a servlet container to supply basic values. `MockExternalContext` lets you build a controllable context.

~~~java
import org.springframework.webflow.test.MockExternalContext;

MockExternalContext context = new MockExternalContext();
context.setCurrentUser("minh");
context.putRequestParameter("campaign", "summer");
context.setEventId("submit");
~~~

This snippet creates a test context, sets the principal name `minh`, adds request parameter `campaign`, and selects event ID `submit`. It does not start the flow yet; the context is passed to the operation that starts or resumes an execution.

| Component | MockExternalContext API | Accessible in the flow via |
|---|---|---|
| Flow input | Not set directly here; passed separately to `startFlow(input, context)` | Inputs declared in the flow, stored in flow scope |
| Request parameter | `putRequestParameter(name, value)` | `requestParameters.name` |
| Event ID | `setEventId(id)` | Transition `on="id"` and `currentEvent.id` |
| User | `setCurrentUser(String/Principal)` | `currentUser` |
| Locale | `setLocale(locale)` | `externalContext.locale` or the appropriate context |
| Context path | `setContextPath(path)` | `externalContext.contextPath` |
| Request/session attributes | `setRequestMap(...)`, `setSessionMap(...)` | `externalContext.requestMap`, `externalContext.sessionMap` |

`MockExternalContext` does not replace `FlowExecutor` or a flow execution. Nor does it test transitions automatically; the test still must start the flow, send events, and assert states/outcomes.

## 2. Distinguishing Flow Inputs from Request Parameters

This is the most common source of confusion when writing tests. A **flow input** is startup data defined by the flow's contract, passed when starting an execution. A **request parameter** is data belonging to a specific request, usually submitted by a form or URL.

### 2.1. Flow Inputs Are Passed via startFlow

Suppose a flow declares:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="hotelId" type="long" required="true" />

    <on-start>
        <evaluate expression="bookingService.createBooking(hotelId, currentUser.name)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="enterBookingDetails" view="booking/details">
        <transition on="proceed" to="reviewBooking" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <end-state id="bookingConfirmed" />
    <end-state id="bookingCancelled" />
</flow>
~~~

`<input name="hotelId" .../>` defines an input attribute of the flow. SWF places the input value into flow scope under `hotelId`. Therefore, `bookingService.createBooking(hotelId, currentUser.name)` can read this input when the flow starts.

In the test, build an input map and pass it separately:

~~~java
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;
import org.springframework.webflow.test.MockExternalContext;

MutableAttributeMap<Object> input = new LocalAttributeMap<>();
input.put("hotelId", 42L);

MockExternalContext context = new MockExternalContext();
context.setCurrentUser("minh");

startFlow(input, context);
~~~

`startFlow(input, context)` is a helper on the flow test class. It passes the input map into the flow execution and uses `context` as the environment for the startup request.

### 2.2. Request Parameters Are Set on the Context

If the flow needs to read parameters from the current request, use `putRequestParameter`:

~~~java
MockExternalContext context = new MockExternalContext();
context.putRequestParameter("campaign", "summer");
context.putRequestParameter("page", "2");
~~~

The flow can read those values via `requestParameters`:

~~~xml
<on-start>
    <evaluate expression="bookingService.createBooking(
                              hotelId,
                              requestParameters.campaign)"
              result="flowScope.booking" />
</on-start>
~~~

This expression snippet only illustrates reading a parameter; ensure the service method and input contract match in your application.

### 2.3. The Two Data Types Do Not Automatically Substitute for Each Other

The following table summarizes the differences:

| Setup in test | Where the flow receives it | Lifecycle / meaning |
|---|---|---|
| `input.put("hotelId", 42L)` then `startFlow(input, context)` | Input attribute, then stored in flow scope | Startup data per the flow's contract |
| `context.putRequestParameter("campaign", "summer")` | `requestParameters.campaign` | Data for a specific request |
| `context.setEventId("proceed")` | Event dispatched on resume | State transition signal |
| `context.setCurrentUser("minh")` | `currentUser` | Principal of the current request |

Putting `hotelId` in a request parameter does not automatically satisfy `<input name="hotelId" required="true"/>` if the test does not pass the corresponding input map or the flow has no explicit mapping from request parameters to inputs. Conversely, flow inputs do not represent form fields on subsequent requests.

**Practical rule:** use `startFlow(input, context)` for flow inputs; `putRequestParameter` for request data; `setEventId` for events; and `setCurrentUser` for the principal.

## 3. Simulating Events and Resuming a Flow

A `view-state` waits for an event from the user. In XML flow tests, `MockExternalContext.setEventId(...)` sets the ID of the event to dispatch when the flow resumes. Then call `resumeFlow(context)`.

~~~java
MockExternalContext context = new MockExternalContext();
context.setEventId("proceed");

resumeFlow(context);

assertCurrentStateEquals("reviewBooking");
~~~

In this example, the test simulates the user clicking a button that fires the `proceed` event from the current state. The `on="proceed"` transition is selected if that state declares a matching transition.

### 3.1. Event IDs Are Not Arbitrary Request Parameters

You may see HTML forms send a field like `_eventId_proceed`. When running through Web Flow MVC, view/handler infrastructure parses that field and turns it into an event ID. In flow tests, we generally skip HTML parsing and set the event directly via `setEventId("proceed")`.

`setEventId` does not mean adding a request parameter named `eventId`. It configures the event on `MockExternalContext`. If you also need to test another request parameter, call `putRequestParameter` as well.

~~~java
MockExternalContext context = new MockExternalContext();
context.setEventId("proceed");
context.putRequestParameter("sort", "price");
context.putRequestParameter("direction", "asc");

resumeFlow(context);
~~~

The flow can handle the `proceed` event and read `requestParameters.sort` and `requestParameters.direction` in the appropriate transition/action.

### 3.2. Events Must Be Valid for the Current State

If the flow is in `enterBookingDetails` and only has a `proceed` transition, sending `confirm` will not automatically move the flow to `bookingConfirmed`. Events are processed in the context of the current state; if there is no matching transition, the flow may remain in the same state or follow global transition settings.

Tests should assert the state before sending an event to avoid testing the wrong thing:

~~~java
assertCurrentStateEquals("enterBookingDetails");

MockExternalContext context = new MockExternalContext();
context.setEventId("proceed");
resumeFlow(context);

assertCurrentStateEquals("reviewBooking");
~~~

Never fire a validly named event from the wrong state and conclude that the transition has been tested.

### 3.3. Why Use resumeFlow Instead of Starting a New Flow?

`startFlow(...)` starts a new flow execution. `resumeFlow(...)` continues the execution previously created by the test harness. Each time the user fires the next event, the test creates a fresh external context for that request and calls `resumeFlow(context)`.

~~~java
MockExternalContext startContext = new MockExternalContext();
startContext.setCurrentUser("minh");
startFlow(input, startContext);

MockExternalContext proceedContext = new MockExternalContext();
proceedContext.setCurrentUser("minh");
proceedContext.setEventId("proceed");
resumeFlow(proceedContext);

MockExternalContext confirmContext = new MockExternalContext();
confirmContext.setCurrentUser("minh");
confirmContext.setEventId("confirm");
resumeFlow(confirmContext);
~~~

Creating a new context per request lets tests accurately model data that can vary from call to call. If a transition requires a principal, locale, or request parameter on the next request, set them on that new context.

## 4. Setting the Current User with setCurrentUser

`currentUser` is a special EL variable representing the authenticated `Principal` in the external context. `MockExternalContext` provides two useful overloads:

- `setCurrentUser(String userName)`: concise shorthand creating a principal from a username.
- `setCurrentUser(Principal principal)`: supplies a custom principal constructed by the test.

Simple example:

~~~java
MockExternalContext context = new MockExternalContext();
context.setCurrentUser("minh");
startFlow(input, context);
~~~

The flow can read:

~~~xml
<on-start>
    <evaluate expression="bookingService.createBooking(hotelId, currentUser.name)"
              result="flowScope.booking" />
</on-start>
~~~

In SpEL, `currentUser.name` retrieves the principal's name. If the flow has no current user, `currentUser` can be null; an expression accessing `currentUser.name` is unsafe in that case without a precondition or handling policy.

### 4.1. Using a Custom Principal

If logic needs to inspect additional properties on the principal, tests can pass an implementation of `java.security.Principal`:

~~~java
import java.security.Principal;

Principal user = new Principal() {
    @Override
    public String getName() {
        return "minh";
    }
};

MockExternalContext context = new MockExternalContext();
context.setCurrentUser(user);
~~~

However, `Principal` only provides identity per the Java contract. Adding roles or authorities to a custom `Principal` object does not automatically cause Spring Security method security or filter chains to recognize those permissions.

### 4.2. Set the User on Each Request Under Test

A flow execution can span multiple requests. If an action in the confirmation step reads `currentUser`, the context used to resume the confirmation step also needs the principal:

~~~java
MockExternalContext confirmContext = new MockExternalContext();
confirmContext.setCurrentUser("minh");
confirmContext.setEventId("confirm");
resumeFlow(confirmContext);
~~~

Do not set the user only on the startup context and assume every subsequently created external context automatically carries that principal. Set the principal on each test request whose logic depends on the user.

### 4.3. setCurrentUser Does Not Replace Spring Security

This is an important boundary:

- `setCurrentUser` supplies the principal to `ExternalContext` and the `currentUser` variable in flow expressions.
- It does **not** run `SecurityFilterChain`, create a real HTTP authentication session, verify passwords, or test `@PreAuthorize`.
- To test service authorization, test service/method security with an appropriate security context.
- To test filter chains, login, CSRF, and HTTP status codes, add Spring Security Test/MockMvc integration tests.

A flow execution test with `MockExternalContext` answers "which principal does the flow receive in this request?"; it does not answer "did that person successfully log in through the web application?".

## 5. Complete Example: Booking Flow Receiving Input, Request Parameters, Events, and User

Suppose the `booking` flow takes `hotelId` at startup, uses the current user to create a draft, reads `campaign` from the request at the first step, and handles `proceed` then `confirm` events.

### 5.1. Flow XML

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="hotelId" type="long" required="true" />

    <on-start>
        <evaluate expression="bookingService.createBooking(
                                  hotelId,
                                  currentUser.name)"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="enterBookingDetails"
                view="booking/details">
        <transition on="proceed" to="reviewBooking">
            <set name="flowScope.campaign"
                 value="requestParameters.campaign" />
            <set name="flowScope.lastActor"
                 value="currentUser.name" />
        </transition>
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <view-state id="reviewBooking"
                view="booking/review">
        <transition on="confirm" to="bookingConfirmed">
            <evaluate expression="bookingService.confirm(
                                      flowScope.booking,
                                      currentUser.name)" />
        </transition>
        <transition on="back" to="enterBookingDetails" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <end-state id="bookingConfirmed" />
    <end-state id="bookingCancelled" />
</flow>
~~~

The flow draws from four data sources:

1. `hotelId` comes from the startup input map.
2. `currentUser.name` retrieves the principal name from the external context.
3. `requestParameters.campaign` reads the request parameter on the request firing `proceed`.
4. `currentEvent.id` (if needed) gives the current event; in this example, transitions declare IDs directly via `on`.

`bookingService` is a business bean provided by the application. It must enforce booking permissions and data conditions per real logic; the flow test swaps this bean for a fake to avoid hitting real systems.

### 5.2. Fake Service Recording Received Data

~~~java
package com.example.booking;

public class FakeBookingService {

    private Long lastHotelId;
    private String lastUserName;
    private String confirmedBy;
    private int createCount;
    private int confirmCount;

    public Booking createBooking(Long hotelId, String userName) {
        this.lastHotelId = hotelId;
        this.lastUserName = userName;
        this.createCount++;
        return new Booking(hotelId, userName);
    }

    public void confirm(Booking booking, String userName) {
        this.confirmedBy = userName;
        this.confirmCount++;
    }

    public Long getLastHotelId() {
        return lastHotelId;
    }

    public String getLastUserName() {
        return lastUserName;
    }

    public String getConfirmedBy() {
        return confirmedBy;
    }

    public int getCreateCount() {
        return createCount;
    }

    public int getConfirmCount() {
        return confirmCount;
    }
}
~~~

`Booking` is an illustrative DTO that must be defined in the test or use the application's model type. The fake only records arguments and returns a simple object; it does not write to a database, send emails, or call APIs.

### 5.3. Flow Execution Test

~~~java
package com.example.booking;

import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;
import org.springframework.webflow.engine.builder.FlowDefinitionResource;
import org.springframework.webflow.engine.builder.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class BookingFlowExecutionTests
        extends AbstractXmlFlowExecutionTests {

    private final FakeBookingService bookingService =
        new FakeBookingService();

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createClassPathResource(
            "flows/booking/booking-flow.xml", getClass());
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext builderContext) {
        builderContext.registerBean("bookingService", bookingService);
    }

    public void testStartFlowReceivesInputAndCurrentUser() {
        MutableAttributeMap<Object> input = new LocalAttributeMap<>();
        input.put("hotelId", 42L);

        MockExternalContext context = new MockExternalContext();
        context.setCurrentUser("minh");

        startFlow(input, context);

        assertCurrentStateEquals("enterBookingDetails");
        assertEquals(Long.valueOf(42L), bookingService.getLastHotelId());
        assertEquals("minh", bookingService.getLastUserName());
        assertEquals(1, bookingService.getCreateCount());
    }

    public void testProceedReadsRequestParameterAndCurrentUser() {
        MutableAttributeMap<Object> input = new LocalAttributeMap<>();
        input.put("hotelId", 42L);

        MockExternalContext startContext = new MockExternalContext();
        startContext.setCurrentUser("minh");
        startFlow(input, startContext);

        MockExternalContext proceedContext = new MockExternalContext();
        proceedContext.setCurrentUser("minh");
        proceedContext.setEventId("proceed");
        proceedContext.putRequestParameter("campaign", "summer");

        resumeFlow(proceedContext);

        assertCurrentStateEquals("reviewBooking");
        assertEquals("summer", getRequiredFlowAttribute("campaign"));
        assertEquals("minh", getRequiredFlowAttribute("lastActor"));
    }

    public void testConfirmUsesUserFromConfirmationRequest() {
        MutableAttributeMap<Object> input = new LocalAttributeMap<>();
        input.put("hotelId", 42L);

        MockExternalContext startContext = new MockExternalContext();
        startContext.setCurrentUser("minh");
        startFlow(input, startContext);

        MockExternalContext proceedContext = new MockExternalContext();
        proceedContext.setCurrentUser("minh");
        proceedContext.setEventId("proceed");
        resumeFlow(proceedContext);

        MockExternalContext confirmContext = new MockExternalContext();
        confirmContext.setCurrentUser("minh");
        confirmContext.setEventId("confirm");
        resumeFlow(confirmContext);

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("bookingConfirmed");
        assertEquals("minh", bookingService.getConfirmedBy());
        assertEquals(1, bookingService.getConfirmCount());
    }
}
~~~

The example uses Spring Web Flow 2.x test support, where `AbstractXmlFlowExecutionTests` provides `startFlow(input, context)`, `resumeFlow(context)`, and state/outcome assertions. The resource name must match the XML file's location on the test classpath; imports and test runner must match your project's SWF version.

### 5.4. What the Tests Are Proving

| Test | Data placed on context | What is verified |
|---|---|---|
| `testStartFlowReceivesInputAndCurrentUser` | Input map `hotelId=42` and principal `minh` | Flow receives input properly, service called with current user |
| `testProceedReadsRequestParameterAndCurrentUser` | Event `proceed`, parameter `campaign=summer`, principal `minh` | Event transitions state; transition reads request parameter and principal |
| `testConfirmUsesUserFromConfirmationRequest` | Event `confirm` and confirmation request's principal | Flow ends with expected outcome; service receives user from final request |

These tests do not prove that `hotelId=42` exists in the database, that `minh` logged in via form login, or that a real booking was committed. Those concerns lie outside fake services and `MockExternalContext`.

## 6. Passing Multi-Valued Request Parameters

`MockExternalContext` supports both single-valued and multi-valued parameters:

~~~java
MockExternalContext context = new MockExternalContext();

context.putRequestParameter("keyword", "spring");
context.putRequestParameter(
    "status",
    new String[] { "OPEN", "PENDING" }
);
~~~

Inside the flow, `requestParameters.status` represents a multi-valued parameter according to the type provided by `ParameterMap`. If logic depends on a specific type, check the `ParameterMap` API of your SWF version instead of assuming it is always a single string.

Another constructor also allows passing an existing `ParameterMap`:

~~~java
MockExternalContext context =
    new MockExternalContext(existingParameterMap);
~~~

This is useful when a test needs to prepare a whole set of request parameters. For most flow tests, `putRequestParameter` is readable and sufficient.

### 6.1. Request Parameters Belong Only to the Current Request

Each `resumeFlow(context)` simulates a new request. If the `proceed` event carried a `campaign` parameter, but `confirm` does not send that parameter again, do not assume `requestParameters.campaign` still exists on the confirmation request.

If a value needs to persist across multiple states, the flow must explicitly store it in a scope, such as `flowScope.campaign`. That is why the sample XML copies the parameter from the request during the `proceed` transition into flow scope.

## 7. Testing Invalid Inputs and Contexts Missing Data

A thorough test suite covers both populated and missing data cases. For a flow declaring `required="true"` on an input, include a test that omits the required input:

~~~java
public void testMissingRequiredInputIsRejected() {
    MutableAttributeMap<Object> input = new LocalAttributeMap<>();

    MockExternalContext context = new MockExternalContext();
    context.setCurrentUser("minh");

    try {
        startFlow(input, context);
        fail("Flow should reject a missing required input");
    } catch (org.springframework.webflow.execution.FlowExecutionException expected) {
        // Flow input mapping/startup rejected the incomplete input.
    }
}
~~~

The exact exception may be wrapped in `FlowExecutionException` or a subtype depending on version/configuration; integration tests should verify the project's actual exception type if stricter assertions are needed.

For the principal, if the flow requires a current user, write a test with a context that does not call `setCurrentUser` to test the designed error path. Never let a test accidentally rely on a principal retained from a shared fixture.

### 7.1. Do Not Turn a Missing User into a Default Account

If `currentUser` is null, do not automatically substitute a shared default account inside the flow just to make tests pass. Decide the policy: does the flow allow anonymous guests or require authentication? If login is required, enforce it at the appropriate security layer and also test flow behavior when the context lacks a principal.

## 8. Locale, Context Path, and Session Map

Beyond inputs, events, and principals, `MockExternalContext` can simulate several environment attributes:

~~~java
import java.util.Locale;

MockExternalContext context = new MockExternalContext();
context.setLocale(Locale.forLanguageTag("vi-VN"));
context.setContextPath("/shop");
context.setCurrentUser("minh");
context.setEventId("search");
context.putRequestParameter("keyword", "hotel booking");
~~~

`setLocale` is useful when the flow or view selects content by language. `setContextPath` helps when testing how the flow generates context-relative URLs. These values do not replace real HTTP tests with a servlet container; they simply supply data to the external context.

If you need to set session attributes, work with `getSessionMap()` or pass an appropriate `SharedAttributeMap` via `setSessionMap(...)`. Distinguish:

- `requestMap`: attributes of the current request.
- `sessionMap`: attributes in the user session.
- `requestParameterMap`: parameters sent by the client.
- `flowScope`: data of the flow session.

Do not use the session map in place of flow inputs when tests need to verify the flow's input contract. Similarly, do not use the request map in place of request parameters: one holds request attributes, the other holds submitted parameter data.

## 9. Important Limitations to Know

`MockExternalContext` allows flow execution tests to simulate environment data, but it does not run the full web stack.

| What to verify | Is MockExternalContext enough? | Additional test |
|---|---|---|
| Flow receives input map on start | Yes, via `startFlow(input, context)` | Flow execution test |
| Flow reads request parameters | Yes, via `putRequestParameter` | Flow execution test |
| Flow handles event ID | Yes, via `setEventId` + `resumeFlow` | Flow execution test |
| Flow reads Principal | Yes, via `setCurrentUser` | Flow execution test |
| Bean/action/service receives right args | Yes, if fake/mock is registered | Flow test + unit test |
| Servlet filters and Spring Security login | No | MockMvc/Spring Security Test |
| CSRF token in real HTTP requests | Not completely | MockMvc + `with(csrf())` |
| URL routing and `FlowHandlerMapping` | No | Spring MVC integration test |
| Binding/conversion with real requests | Only within configured flow test scope | MVC/flow integration test |
| JSP/Thymeleaf HTML rendering | No | View integration test |
| Database transactions and persistence | No if service is faked | Repository/service integration test |

In particular, `setCurrentUser("minh")` only sets the principal on the external context. If application code retrieves the user from `SecurityContextHolder` or uses method security via proxies, tests with `MockExternalContext` may not initialize those components. Use Spring Security Test utilities or an appropriate application context for security testing.

## 10. Common Errors When Configuring Contexts

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Flow reports missing input despite putting request parameter | Request parameter is not a flow input | Pass an input map to `startFlow(input, context)` |
| Service receives null user | Forgot to call `setCurrentUser` on current request's context | Set principal on each context that needs it |
| Event does not change state | Forgot `setEventId` or called `startFlow` instead of `resumeFlow` | Set event ID and resume the execution |
| Event name is right but no transition found | Event sent in the wrong state | Assert current state before calling resume |
| Request parameter missing in expression | Parameter set on a different context or name mismatch | Call `putRequestParameter` on the context passed to the current operation |
| Event ID ignored | Custom test factory/view factory does not parse event ID | Inspect `MockViewFactory` and test support |
| Test user passes but real authorization fails | Mock principal does not create a `SecurityContext`/filter chain | Add Spring Security integration tests |
| Test depends on execution order | Fake/context map or test fixture shares mutable state | Create fresh fixtures, reset data, and isolate tests |
| Old request parameters still appear in test | Reused the same context across multiple requests | Create a new context for each resume call |
| Input has wrong type | Missing `type` declaration or test passed incompatible type | Check `type` and conversion service |

### 10.1. setEventId Depends on MockViewFactory

In the SWF 2.x API, `setEventId` is designed to specify the event fired when the flow resumes. Reading the event ID during resume depends on `MockViewFactory` being configured to process event IDs. `AbstractXmlFlowExecutionTests` provides default test infrastructure for the common case; if a project overrides the factory or uses a custom view factory, re-verify this behavior.

### 10.2. Do Not Reuse One Context as if It Were the Entire Session

An external context represents the environment of **a single call into the flow**. Creating a fresh context for the next request helps catch forgotten principals, locales, or parameters. If session map sharing across multiple contexts is required, configure a shared map deliberately rather than assuming every new context shares state automatically.

## 11. Practice Exercise

Build a `profileSearch` flow to search customer profiles:

- The flow receives a required `tenantId` input on startup.
- The current user is read via `currentUser.name`.
- View `searchCriteria` accepts the `search` event and request parameters `keyword`, `status`.
- View `searchResults` accepts the `open` event to open a profile.
- View `profileDetails` allows `back` or `finish`.

Flow execution test requirements:

1. Pass `tenantId` using `LocalAttributeMap` and `startFlow(input, context)`.
2. Use `setCurrentUser("tester")` and verify the service receives the exact principal name.
3. Set `keyword` via `putRequestParameter`, send event `search` via `setEventId`, and call `resumeFlow(context)`.
4. Send a multi-valued `status` parameter and verify the flow/service receives the expected values.
5. Send event `open` in the right state and verify the selected profile.
6. Send an event with no transition in a state to verify the flow does not enter an invalid branch.
7. Omit `tenantId` to test the required input check.
8. Create a resume context without setting a user to verify policy when the principal is missing.
9. Write a separate integration test if you want to verify Spring Security authentication and the HTTP filter chain.

**Completion criteria:** the learner can accurately explain where inputs are passed, where request parameters are placed, which API sends events, how users are simulated, and why contexts represent individual requests. When these four data categories are properly separated, flow tests cleanly verify startup contracts, event paths, and user-dependent decisions.

## References

- Spring Web Flow 2.5.1 Reference Guide, *Testing flows*: https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/testing.html
- Spring Web Flow 2.5.x API, `MockExternalContext`: https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/test/MockExternalContext.html
- Spring Web Flow 2.5.1 Reference Guide, *Input/Output Mapping* and *Special EL variables*: https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/

*Compatibility note:* API examples are based on Spring Web Flow 2.5.x and XML test support. Verify packages, method signatures, JUnit/test runners, and view factories when using another version.
