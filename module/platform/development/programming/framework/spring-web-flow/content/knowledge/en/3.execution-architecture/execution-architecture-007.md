# ExternalContext and the Boundary with the Servlet Environment

In **Spring Web Flow**, a flow can be invoked from a web environment, receive request data, read user details, access the session, and instruct the browser to redirect. If a flow directly touches `HttpServletRequest` or `HttpServletResponse` everywhere, navigation logic becomes tightly coupled to the Servlet API and hard to test in isolation.

`ExternalContext` solves that problem by providing a **standardized interface for the external environment that invoked the flow**. In a Spring MVC/Servlet application, `ServletExternalContext` wraps `ServletContext`, `HttpServletRequest`, and `HttpServletResponse`; `MvcExternalContext` adds Spring MVC–specific behavior. Flows and actions can use this facade to read request parameters, session attributes, context path, locale, principal, and control the response without knowing every container detail.

This lesson belongs to the **Execution Architecture** chapter and focuses on `ExternalContext` and the boundary with the Servlet environment: distinguishing it from `RequestContext`, reading request data properly, using maps within their proper scopes, accessing the Servlet API only when genuinely needed, handling redirects/responses, testing with a mock context, and keeping flows testable independently of the container.

## 1. What Is ExternalContext?

`ExternalContext` is a **facade** providing standardized access to the external system calling Spring Web Flow. It represents the context of a client request acting upon a flow execution.

This facade allows components inside a flow to read or manipulate information such as:

- Request parameters sent from the browser.
- Request attributes, session attributes, and application attributes.
- The application's context path.
- The current user's principal and the client's locale.
- The deployment environment's native context, native request, and native response.
- Ajax status, response state, and redirect requests.
- The URL to continue the flow execution.

`ExternalContext` is neither a new Servlet container nor a replacement for the request/response lifecycle. It **wraps and standardizes access** to the environment invoking the flow. In non-Servlet environments, implementations may supply unsupported parts as empty maps or `null` per the interface contract.

```mermaid
flowchart TD
    A["Browser / client"] --> B["External environment"]
    B --> C["Spring MVC / Servlet adapter"]
    C --> D["ServletExternalContext<br/>or MvcExternalContext"]
    D --> E["ExternalContext facade"]
    E --> F["FlowExecutor / FlowExecution"]
    F --> G["RequestContext"]
    G --> H["State, action, transition"]
```

Flow artifacts work with `ExternalContext` through the active `RequestContext`. The deployment environment's adapter is responsible for creating the appropriate external context when a request enters Web Flow.

## 2. Distinguishing RequestContext and ExternalContext

These two names often appear together, yet represent **two different boundaries**:

| Concept | `RequestContext` | `ExternalContext` |
| --- | --- | --- |
| Represents | One call into the engine to manipulate a flow execution | The external client environment that triggered that call |
| Lifecycle | During the processing of one flow request | Tied to the external request currently being processed |
| Contains | Current state, event, transition, flow scopes, message context | Request parameters, request/session/application maps, principal, locale, response, and native objects |
| Accessed from | Actions, states, transition criteria, flow artifacts | Via `RequestContext.getExternalContext()` or EL implicit variable |
| Is it a Servlet request? | No | Not necessarily; can expose a native Servlet request when backed by Servlet |

**`RequestContext` is not `HttpServletRequest`.** The API documentation uses the word "request" to denote a single call into `FlowExecution` (one thread's processing pass), not an HTTP request object. `RequestContext` is created when a flow is started, resumed with an event, or refreshed; once the flow processing pass returns, this internal context goes out of scope.

`RequestContext` provides methods such as:

- `getExternalContext()` to obtain the external environment facade.
- `getRequestParameters()` as a shortcut to read the request parameter map.
- `getRequestScope()`, `getViewScope()`, `getFlowScope()`, and `getConversationScope()` to work with Web Flow scopes.
- `getCurrentEvent()`, `getCurrentState()`, and `getCurrentTransition()` to inspect what the flow is currently processing.
- `getMessageContext()` to record messages for the view.

Example:

```java
public Event inspectRequest(RequestContext context) {
    ExternalContext external = context.getExternalContext();

    String campaign = external.getRequestParameterMap()
                              .get("campaign");

    context.getFlowScope().put("campaign", campaign);
    return new Event(this, "success");
}
```

The action receives `RequestContext` to work with the flow execution; from there, it obtains `ExternalContext` when client or Servlet environment information is needed.

## 3. Common Implementations

Spring Web Flow 2.5.x provides these key implementations:

| Implementation | Role |
| --- | --- |
| `ExternalContext` | Standardized interface |
| `ServletExternalContext` | Wraps the HTTP Servlet environment |
| `MvcExternalContext` | Extends `ServletExternalContext` and adds Spring MVC environment behavior |
| `MockExternalContext` | Mock implementation used in unit/flow tests |

### ServletExternalContext

The `ServletExternalContext` constructor takes three objects:

```java
ServletExternalContext(
    ServletContext context,
    HttpServletRequest request,
    HttpServletResponse response
)
```

There is also an overload accepting `FlowUrlHandler`. This class supplies contextual information about the HTTP Servlet environment interacting with Spring Web Flow.

### MvcExternalContext

`MvcExternalContext` is a subclass of `ServletExternalContext`. It overrides certain operations to integrate Spring MVC–specific features; for example, `getLocale()` returns the locale according to the MVC environment.

In a Spring MVC application, `FlowHandlerAdapter` creates the appropriate external context for the current request. You do not need to instantiate `ServletExternalContext` manually inside ordinary actions or controllers.

### MockExternalContext

`MockExternalContext` requires no Servlet container. Tests can instantiate the context, add request parameters, set principal, locale, context path, session map, and mark Ajax requests. This allows testing flow/action logic without starting an HTTP server.

## 4. Reading Request Parameters

`ExternalContext.getRequestParameterMap()` returns a `ParameterMap` containing parameters from the request that invoked Web Flow. This map is **immutable**: the application can read from it, but cannot add or modify parameters through it.

`ParameterMap` supports reading strings, multi-value arrays, and converting to common Java types:

```java
ParameterMap parameters =
    context.getExternalContext().getRequestParameterMap();

String keyword = parameters.get("keyword");
Long bookingId = parameters.getLong("bookingId");
String[] tags = parameters.getArray("tag");
Integer page = parameters.getInteger("page", 1);
```

You can also use the shortcut on `RequestContext`:

```java
ParameterMap parameters = context.getRequestParameters();
String keyword = parameters.get("keyword");
```

Both read the same set of request parameters. `RequestContext.getRequestParameters()` is handier when code already has the request context; this map is likewise immutable input data.

### Type Conversion and Required Parameters

`ParameterMap` offers methods such as `getLong`, `getInteger`, `getBoolean`, `get(name, targetType)`, `getRequiredLong`, and `getRequired(name, targetType)`.

Example:

```java
Long id = parameters.getRequiredLong("bookingId");
Integer quantity = parameters.get("quantity", Integer.class);
String[] selectedRooms = parameters.getRequiredArray("room");
```

If a required parameter is missing, `getRequired...` methods may throw `IllegalArgumentException`. If a string cannot be converted to the target type, conversion may throw `ConversionExecutionException`. Therefore:

- Only use `getRequired...` when a missing parameter truly represents a request error.
- For user-editable fields that may be malformed, handle conversion errors as input errors.
- Never assume a parameter exists solely because the UI has a corresponding input.
- Never mutate the request parameter map to store processing results; use the appropriate Web Flow scope.

**Request parameters are untrusted input data.** Validate format, value ranges, access permissions, and business invariants before using them.

## 5. Request Parameters vs. Request Attributes

This is an important boundary:

- `getRequestParameterMap()` returns values sent by the client in the query string or form body.
- `getRequestMap()` returns the map of **external request attributes** attached to the request, typically attributes set by Servlet filters, interceptors, or web components.

These two maps are not the same dataset:

| Data | Example | API |
| --- | --- | --- |
| Query parameter | `?campaign=spring` | `getRequestParameterMap()` |
| Form parameter | `quantity=3` | `getRequestParameterMap()` |
| Servlet request attribute | Attribute set by a filter before dispatch | `getRequestMap()` |
| Web Flow request scope | Temporary variable during one flow processing pass | `RequestContext.getRequestScope()` |

Example reading from different sources:

```java
ExternalContext external = context.getExternalContext();

String campaign =
    external.getRequestParameterMap().get("campaign");

Object traceId =
    external.getRequestMap().get("traceId");

context.getRequestScope().put("normalizedCampaign",
    campaign == null ? "" : campaign.trim());
```

Here `traceId` is an attribute of the external request, while `normalizedCampaign` is temporary data inside Web Flow's internal request context. Never mistake one map for the other just because both contain the word "request."

## 6. Session Map, Global Session Map, and Application Map

`ExternalContext` also provides maps representing scopes of the external environment:

| API | Scope | Usage Example |
| --- | --- | --- |
| `getSessionMap()` | Current user's session | Attributes shared across requests in the session |
| `getGlobalSessionMap()` | Global session per external context abstraction | Session data accessed via a global session concept if supported by the implementation |
| `getApplicationMap()` | Application scope | Application-level attributes shared across clients |

In most implementations, `getGlobalSessionMap()` and `getSessionMap()` return the same map. Do not assume the two maps are always separate.

Example:

```java
ExternalContext external = context.getExternalContext();

Object cartId = external.getSessionMap().get("cartId");
external.getSessionMap().put("lastVisitedFlow", "checkout");

Object sharedCatalogVersion =
    external.getApplicationMap().get("catalogVersion");
```

These maps represent attribute maps of the external environment. They are **not** Web Flow's internal `flowScope`, `conversationScope`, or `viewScope`.

### Choosing the Right Storage Location

| Need | Typically Appropriate Location |
| --- | --- |
| Value needed only during a single flow processing pass | `RequestContext.getRequestScope()` |
| Data for a single screen | `viewScope` |
| Data needed across multiple states of the same flow | `flowScope` |
| Data shared across flow sessions within a conversation | `conversationScope` |
| Servlet session attribute shared with other parts of the app | `ExternalContext.getSessionMap()` |
| Application-wide attribute managed by the web environment | `ExternalContext.getApplicationMap()` |

Do not use the session map merely because it is convenient to access. Data placed in the session can outlive the flow, be shared across multiple tabs/flows, and affect session replication. Choose scopes according to ownership and actual data lifecycle.

## 7. Client Principal and Locale

`ExternalContext` provides:

- `getCurrentUser()` returning `java.security.Principal` for the current user.
- `getLocale()` returning the client's locale.

Example:

```java
ExternalContext external = context.getExternalContext();

Principal principal = external.getCurrentUser();
String userName = principal == null ? null : principal.getName();

Locale locale = external.getLocale();
```

In a flow expression:

```xml
<evaluate
    expression="bookingService.createBooking(flowScope.booking, externalContext.currentUser.name)"
    result="flowScope.bookingConfirmation" />
```

This expression assumes the flow is only entered after the user has authenticated. If the flow supports anonymous users, check `principal` in an action or use a conditional expression before accessing the `name` property.

If the application permits anonymous requests, `getCurrentUser()` can return `null`. Never call `getName()` without checking `principal` first.

**A `Principal` is not a complete authorization check.** It supplies identity per the external context contract; role checks, booking access permissions, ownership, and security rules must be enforced by Spring Security, the service layer, or an appropriate authorization mechanism.

`Locale` can be used to choose formatting or messages. If the application supports user-selected locales in profiles, define precedence among profile settings, locale resolvers, and request locale; never assume `getLocale()` always reflects every business preference.

## 8. contextPath and Flow Execution URLs

`getContextPath()` returns the **logical path to the application** hosting the external context. For instance, if the application is deployed under context path `/shop`, the context path is `/shop`.

It is not:

- A full URL including scheme and host.
- A flow ID.
- A flow execution key.
- The servlet mapping path for every request.

`ExternalContext.getFlowExecutionUrl(flowId, flowExecutionKey)` generates an encoded URL for the execution with that key. `RequestContext.getFlowExecutionUrl()` returns the URL for the current execution, once the execution has been assigned a key.

Java example:

```java
String contextPath = context.getExternalContext().getContextPath();
String resumeUrl = context.getFlowExecutionUrl();
```

View example:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <input name="keyword" type="text" />
    <button type="submit" name="_eventId_search">Search</button>
</form>
```

Let Web Flow build execution URLs via the configured `FlowUrlHandler`; never concatenate context path, flow ID, and execution key manually as strings. The URL must reflect current mappings, encoding, and the active execution key.

If you need the servlet path or path info that `ExternalContext` does not expose directly, you can access the native request inside a Servlet-specific adapter. Keep that container-dependent code in the adapter/web layer instead of spreading it across every action.

## 9. Native Context, Native Request, and Native Response

When the abstraction does not expose a needed capability, you can access the underlying objects via:

- `getNativeContext()`
- `getNativeRequest()`
- `getNativeResponse()`

In a Servlet application, these values are typically `ServletContext`, `HttpServletRequest`, and `HttpServletResponse`, respectively.

Example reading an HTTP header that has no dedicated method on the standard interface:

```java
import javax.servlet.http.HttpServletRequest;

ExternalContext external = context.getExternalContext();
HttpServletRequest request =
    (HttpServletRequest) external.getNativeRequest();

String correlationId = request.getHeader("X-Correlation-ID");
```

This example depends on the Servlet API. Spring Web Flow 2.5.x uses the `javax.servlet` namespace; on a newer stack, imports and API types must match the framework version.

### When Should You Downcast?

Downcast only when:

1. The flow definitely runs in a Servlet environment.
2. The standard interface lacks a matching API.
3. Container-dependent code is isolated in an easily testable action/adapter.
4. Tests can supply an appropriate native request or use real MVC tests.

Do not downcast in every action just to read basic data like parameters, principal, locale, or session maps; the standard APIs already provide them.

**Never store native request/response/context objects in `flowScope` or `conversationScope`.** They are tied to the request/container lifecycle, not durable business flow data. Never pass them to background threads or retain them after the request finishes.

## 10. Controlling Responses and Redirects

`ExternalContext` does more than read requests; it also represents response state and lets a flow instruct the calling environment to issue redirects:

| API | Meaning |
| --- | --- |
| `getResponseWriter()` | Obtain a writer to write the response if allowed |
| `isResponseAllowed()` | Check whether writing a render response is allowed |
| `isResponseComplete()` | Check whether the response is already complete |
| `recordResponseComplete()` | Record that a flow artifact has already handled the response |
| `requestFlowExecutionRedirect()` | Request a redirect to the flow execution URL |
| `requestFlowDefinitionRedirect(flowId, input)` | Request launching a new flow definition via redirect |
| `requestExternalRedirect(location)` | Request a redirect to an arbitrary resource |
| `requestRedirectInPopup()` | Request that the current redirect be sent from a popup |

Redirect methods mark the response complete. Once the response is complete, requesting another redirect or obtaining the response writer may throw `IllegalStateException`.

Example requesting an external redirect from an action:

```java
public Event goToHelp(RequestContext context) {
    ExternalContext external = context.getExternalContext();
    external.requestExternalRedirect("/help/booking");
    return new Event(this, "redirected");
}
```

This illustrates the redirect API; in a real flow, design states/transitions so another view does not attempt to render after the response has been marked complete. Redirect URLs must be validated to prevent open redirects. Never take an arbitrary URL from a request parameter and pass it directly to `requestExternalRedirect`.

### Distinguishing Three Redirect Types

| Intent | API |
| --- | --- |
| Refresh/continue the same flow execution | `requestFlowExecutionRedirect()` |
| End/navigate to a new independent flow definition | `requestFlowDefinitionRedirect(flowId, input)` |
| Go to a URL/resource outside the flow | `requestExternalRedirect(location)` |

Choose the redirect type based on execution lifecycle. Redirecting to a new flow definition is not the same as resuming the current execution by execution key. `requestExternalRedirect` may be unsupported in certain external environments; use it only when the active implementation supports it.

`requestRedirectInPopup()` must only be called after a redirect has already been requested.

## 11. Ajax Requests and Response Lifecycle

`isAjaxRequest()` indicates whether the current request is an asynchronous Ajax request. In a Servlet environment, the adapter can detect this status, and Web Flow's response handling can differ from a standard request.

Example:

```java
ExternalContext external = context.getExternalContext();

if (external.isAjaxRequest()) {
    // Choose the processing path suitable for an Ajax request.
}
```

Do not treat the Ajax flag as an authentication mechanism or proof of client trustworthiness. It is solely request-type metadata used to coordinate the response.

When writing a response manually:

1. Check whether writing the response is allowed.
2. Choose the appropriate writer/response mechanism.
3. Write the content exactly once.
4. Call `recordResponseComplete()` once the flow artifact has handled the response per contract.
5. Do not let a view renderer or adapter write a second response.

In most standard flows, letting Web Flow `view-state`s, view resolvers, and `FlowHandlerAdapter` manage rendering/redirects is safer than writing raw responses from actions.

## 12. File Uploads and Multipart Parameters

`ParameterMap` provides methods for reading `MultipartFile`:

- `getMultipartFile(name)`
- `getRequiredMultipartFile(name)`
- `getArray(name, MultipartFile.class)` or corresponding APIs for multiple files

Example:

```java
ParameterMap parameters =
    context.getExternalContext().getRequestParameterMap();

MultipartFile document =
    parameters.getMultipartFile("document");

if (document != null && !document.isEmpty()) {
    // Pass the file to an upload processing service.
}
```

Receiving multipart files also depends on the application's multipart resolver / Servlet multipart configuration. `ExternalContext` gives access to multipart parameters supplied to Web Flow by the adapter; it does not itself configure upload limits, antivirus scanning, storage, or file content policies.

Never store a raw `MultipartFile` or request object in flow scope for use in a later request. Uploaded files typically have a request-bound lifecycle. Persist the file to appropriate storage, then keep the file ID, metadata, and processing state in the flow.

## 13. ExternalContextHolder and Thread Boundaries

`ExternalContextHolder` is a holder binding the current `ExternalContext` to the processing thread. It can be used by artifacts that need access to the external context via the holder rather than receiving it as a direct parameter.

However, the external context **is not automatically inherited by child threads** spawned from the current thread. Therefore:

- Do not call `ExternalContextHolder.getExternalContext()` from an executor/background worker expecting the parent request's context.
- Do not use the external context after the request has finished.
- Do not store the context in a static field or mutable singleton for use across requests.
- Prefer passing needed data (ID, principal name, locale, correlation ID) into background tasks as independent values.

Safer design example:

```java
public Event scheduleReport(RequestContext context) {
    ExternalContext external = context.getExternalContext();
    Principal principal = external.getCurrentUser();

    String requestedBy =
        principal == null ? "anonymous" : principal.getName();
    String reportId = reportService.schedule(requestedBy);

    context.getFlowScope().put("reportId", reportId);
    return new Event(this, "scheduled");
}
```

The service receives only the data needed to schedule the job. It does not receive `HttpServletRequest` or `ExternalContext` to keep for background work.

## 14. Using ExternalContext in XML and Java Actions

Spring Web Flow provides the `externalContext` implicit variable in the expression context. You can read properties using EL property syntax:

```xml
<view-state id="searchForm" view="search/form">
    <transition on="search" to="showResults">
        <set name="flowScope.searchTerm"
             value="externalContext.requestParameterMap.get('q')" />
    </transition>
</view-state>

<view-state id="showResults" view="search/results">
    <on-render>
        <set name="viewScope.locale"
             value="externalContext.locale" />
    </on-render>
</view-state>
```

In a Java action:

```java
import java.security.Principal;
import java.util.Locale;

import org.springframework.webflow.context.ExternalContext;
import org.springframework.webflow.core.collection.ParameterMap;
import org.springframework.webflow.execution.Event;
import org.springframework.webflow.execution.RequestContext;

public class SearchAction {

    public Event capture(RequestContext context) {
        ExternalContext external = context.getExternalContext();
        ParameterMap parameters = external.getRequestParameterMap();

        String query = parameters.get("q");
        Principal user = external.getCurrentUser();
        Locale locale = external.getLocale();

        context.getFlowScope().put("query", query);
        context.getFlowScope().put(
            "requestedBy", user == null ? null : user.getName());
        context.getFlowScope().put("requestLocale", locale);

        return new Event(this, "captured");
    }
}
```

The example saves the query and user identity in flow scope because later steps need them. If you only need to read the query in one action, there is no need to copy it into another scope.

Do not treat the `externalContext` implicit variable as a container for all business data. It is an access gateway to the external environment; workflow data belongs in appropriate flow models/scopes.

## 15. Testing with MockExternalContext

`MockExternalContext` lets you build simulated requests without a Servlet container:

```java
import java.util.Locale;

import org.springframework.webflow.test.MockExternalContext;

MockExternalContext external = new MockExternalContext();
external.putRequestParameter("bookingId", "42");
external.putRequestParameter("source", "campaign");
external.setCurrentUser("alice");
external.setLocale(Locale.forLanguageTag("en-US"));
external.setContextPath("/shop");
external.setAjaxRequest(true);
```

You can assert these values:

```java
assertEquals("42",
    external.getRequestParameterMap().get("bookingId"));
assertEquals("alice", external.getCurrentUser().getName());
assertEquals("/shop", external.getContextPath());
assertTrue(external.isAjaxRequest());
```

When a shared session map or request map is needed in a test, create/set the corresponding attribute map via the mock's setters. The mock also supports native request/response/context setters to test an action that downcasts in special cases.

### Testing Flows with MockExternalContext

Spring Web Flow test support uses a mock external context to start or resume a flow:

```java
public void testSearchRequest() {
    MockExternalContext context = new MockExternalContext();
    context.putRequestParameter("q", "spring");
    context.setCurrentUser("alice");

    startFlow(new LocalAttributeMap(), context);

    assertCurrentStateEquals("searchForm");
    assertEquals("spring", getRequiredFlowAttribute("query"));
}
```

This is a sketch in the style of Spring Web Flow 2.x test support; exact helper/assertion names and flow fixtures must match the base test class used by your project.

## 16. How Does MockExternalContext Differ from MockMvc?

The two tools address two different testing layers:

| Tool | What It Tests Well | What It Does Not Fully Prove |
| --- | --- | --- |
| `MockExternalContext` | Flow logic, actions, parameters, principal, locale, scopes, Ajax flag, and redirect requests | Servlet filters, handler mapping, cookies, multipart resolvers, and real HTTP responses |
| `MockMvc` | Spring MVC mappings, `FlowHandlerMapping`/Adapter, HTTP parameters, session, status, redirects, and filter chains if configured | Does not necessarily run a full JSP engine or real browser |
| Servlet container/browser tests | Real requests/responses, cookies, multipart, rendering, redirects, and browser interaction | Slower, requires an integrated environment |

If the goal is to verify that an action reads `getRequestParameterMap()` properly, `MockExternalContext` is usually enough. If you need to prove a real HTTP request is routed by Spring MVC into the right flow and the adapter constructs the expected external context, test at the MVC/Servlet layer.

## 17. Security Boundaries When Reading External Environment Data

`ExternalContext` helps read environment info, but does not make that data safe by itself.

Principles:

1. **Request parameters are untrusted.** Validate type, length, allowed values, and business rules.
2. **Session map is not an authorization source.** Never allow access to a booking solely because an ID appears in the session.
3. **Principal may be absent.** Handle anonymous requests and enforce authorization separately.
4. **Do not trust client-sent headers or redirect URLs.** Control target hosts/paths and prevent open redirects.
5. **Do not keep request/response objects in flow scope.** They lack an appropriate lifecycle and can carry sensitive data.
6. **Do not log entire parameter/session maps.** They can contain personal data or tokens.
7. **CSRF, authentication, and authorization remain the responsibility of filters, security, and service layers.** `ExternalContext` only supplies information so the flow can coordinate with those layers.

In particular, `getCurrentUser()` returning a `Principal` does not mean the flow can skip permission checks on sensitive operations. An authenticated user can still submit a booking ID belonging to someone else.

## 18. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `getExternalContext()` returns an unexpected context | Test or adapter created a different external context than production | Check `FlowHandlerAdapter` and the implementation in use |
| `getRequestParameterMap()` lacks a value | Wrong form field name, parameter not sent, or request body not parsed | Inspect HTTP payload and parameter map |
| Cannot modify request parameter map | Map is immutable by design | Use request attributes or Web Flow scopes as needed |
| `getRequestMap()` does not show query parameters | Reading request attributes instead of parameter map | Use `getRequestParameterMap()` |
| `getCurrentUser()` is null | Anonymous request or security integration did not populate principal | Check authentication and handle null |
| Locale differs from user profile locale | Locale resolver/client request has different precedence | Define the application's locale policy |
| `getNativeRequest()` is not an `HttpServletRequest` | Test uses `MockExternalContext` or non-Servlet environment | Downcast only in Servlet adapters and supply native request in tests |
| Context path duplicated in URL | Manually prepending context path already handled by `FlowUrlHandler` | Use the framework-generated flow execution URL |
| Response written twice | Action wrote response manually while view/adapter also rendered | Check `isResponseComplete` and `recordResponseComplete` |
| Redirect throws `IllegalStateException` | Response already complete or redirect requested too late | Check call order of redirects and response writers |
| `ExternalContextHolder` returns null in background task | Holder is bound to request thread, not propagated to child threads | Pass required values directly to the task |
| Upload parameter is null | Multipart resolver / Servlet multipart unconfigured or wrong field name | Check multipart request and resolver |

### Diagnostic Order

```text
1. Verify whether the request is actually handled by FlowHandlerAdapter.
2. Check which ExternalContext implementation is created.
3. Distinguish the parameter map from the request attribute map.
4. Inspect contextPath, session map, principal, and locale.
5. If using native request, confirm a genuine Servlet environment.
6. Check response complete/redirect state before writing responses.
7. Compare MockExternalContext tests against an HTTP integration test.
```

## 19. Practice Exercise: Decoupling Flows from the Servlet API

Build a `searchCatalog` flow with a keyword input screen, a search action, and a results screen.

Requirements:

1. The action receives `RequestContext` and obtains `ExternalContext` from it.
2. Read the keyword via `getRequestParameterMap()` or `getRequestParameters()`.
3. Write the normalized keyword to `flowScope` because the results state needs it.
4. Read `getCurrentUser()` and handle the anonymous case.
5. Read the locale via `getLocale()` to choose message formatting.
6. Add a Servlet filter that sets a `traceId` request attribute; read it via `getRequestMap()` and compare with request parameters.
7. Use `MockExternalContext` to test query, principal, locale, context path, and the Ajax flag.
8. Add an MVC test confirming `FlowHandlerAdapter` handles real requests.
9. Add an action redirecting to a help page; verify no further view rendering occurs after the redirect.
10. If a Servlet-specific header must be read, isolate the `getNativeRequest()` downcast in an adapter while keeping the rest of the flow logic on the abstraction.

Completion criteria: actions and flows handle requests through `ExternalContext`, do not store Servlet request/response objects in flow state, flow tests run without a container, and MVC tests verify integration at the Servlet boundary.

## 20. References

- [ExternalContext API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/context/ExternalContext.html): facade, request/session/application maps, principal, locale, native objects, and response/redirect lifecycle.
- [RequestContext API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/execution/RequestContext.html): meaning of a flow request, scopes, events/states, request parameters, and external context.
- [ServletExternalContext API — Spring Web Flow 2.5.x](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/context/servlet/ServletExternalContext.html): adapter wrapping `ServletContext`, `HttpServletRequest`, and `HttpServletResponse`.
- [MvcExternalContext API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/mvc/servlet/MvcExternalContext.html): Spring MVC implementation extending `ServletExternalContext`.
- [ParameterMap API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/core/collection/ParameterMap.html): reading single/multi-value parameters, type conversion, and multipart files.
- [Testing flows — Spring Web Flow 2.5.x](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/testing.html): using `MockExternalContext` to test flow startup and event handling.

`ExternalContext` is the boundary allowing Spring Web Flow to reach the external environment without forcing every flow artifact to depend directly on the Servlet API. `RequestContext` represents a single flow processing pass; `ExternalContext` represents the client request and invoking environment. By clearly separating the parameter map, request attribute map, Web Flow scopes, session map, and native Servlet objects, your application maintains clean architectural boundaries, stays easy to test, and controls responses/redirects according to their proper lifecycles.
