# `FlowUrlHandler` and Path Mapping

In **Spring Web Flow**, a flow is not just a standalone web page; it is a **stateful journey** made up of multiple `view-state`s, `action-state`s, events, transitions, and optional `subflow` calls. Users typically begin the journey at a URL such as `/checkout`, then submit forms or events to continue **the exact same flow execution**. For this to work properly, the application must distinguish between the browser-facing URL, the **flow ID** used by the engine, and the **execution key** representing a single run.

This lesson in the **URLs and Navigation** chapter focuses on **`FlowUrlHandler` and path mapping**. This component determines **which flow an HTTP request is asking to launch**, while also participating in generating URLs used to **launch** or **resume** a flow. It works together with `FlowHandlerMapping`, `FlowHandlerAdapter`, `FlowExecutor`, and `FlowDefinitionRegistry` in Spring MVC integration.

Understanding this URL contract prevents common bugs: a URL unexpectedly hitting a controller instead of a flow, a POST request creating a new execution instead of resuming the existing one, a custom URL omitting the execution key, or a changed path preventing a subflow from finding its definition.

## 1. URL, Flow ID, and Flow Execution Are Not the Same Thing

Suppose a user visits:

```text
https://shop.example.com/app/checkout
```

The application has a flow registered with ID `checkout`. When starting, Web Flow creates a separate **execution** for the user; on subsequent requests, the URL or form action can include an execution key, for example (illustrative only):

```text
https://shop.example.com/app/checkout?execution=e1s1
```

These values belong to different layers of responsibility:

| Concept | Example | Role |
| --- | --- | --- |
| External URL | `/app/checkout` | Path sent by the browser to the application, including the webapp context path |
| Flow ID | `checkout` | Lookup key for `FlowDefinition` in the registry |
| Execution key | `e1s1` | Identifier/reference for an execution to resume, created and managed by the infrastructure |
| State ID | `enterDetails` | Current state in the flow definition |
| Event ID | `next`, `back`, `confirm` | User or action signal used to select a transition |

`e1s1` is an **illustrative format example**, not a value to hardcode or an invariant rule. The key may change when the execution transitions states and depends on `FlowExecutionRepository`. Custom URLs must preserve the exact key emitted by the engine rather than generating key-like values themselves.

**`FlowUrlHandler` operates at the URL ↔ flow boundary**, while **the engine manages state/event/transition** internally. It is not the place to write order validation, form validation, or resource access permission checks.

## 2. Where `FlowUrlHandler` Fits in Spring MVC

An HTTP request passes through `DispatcherServlet`. `HandlerMapping` implementations compete to select a handler for the URL, after which the matching `HandlerAdapter` executes the handling logic. With Web Flow, the typical collaboration is:

```mermaid
flowchart TD
    R["Browser<br/>GET /checkout / POST event"] --> D["DispatcherServlet"]
    D --> HM["FlowHandlerMapping"]
    HM --> FH["FlowUrlHandler<br/>request → flow ID"]
    FH --> REG["FlowDefinitionRegistry<br/>lookup FlowDefinition"]
    HM --> HA["FlowHandlerAdapter"]
    HA --> EX["FlowExecutor"]
    EX --> EXEC["FlowExecution<br/>state, event, scope"]
    HA --> URL["FlowUrlHandler<br/>build launch/resume URL"]
    EXEC --> V["View factory / ViewResolver"]
    URL --> RES["HTTP redirect or form URL"]
    V --> RES
```

This diagram models responsibilities rather than depicting every exact internal call order. In some cases, the handler mapping looks up the registry after obtaining the flow ID; the adapter invokes the executor to launch/resume the execution; the URL generation mechanism is used when links or redirects are needed.

| Component | Responsibility | Not responsible for |
| --- | --- | --- |
| `FlowUrlHandler` | Determines flow ID from request and builds launch/resume URLs | Business rules, state lists |
| `FlowHandlerMapping` | Recognizes requests that should be handled by Web Flow | State transitions via events |
| `FlowHandlerAdapter` | Connects Web Flow handlers with `FlowExecutor` and HTTP responses | Storing flow XML definitions |
| `FlowDefinitionRegistry` | Registers/looks up definitions by flow ID | Deciding what public URLs mean |
| `FlowExecutor` | Manages launching/resuming executions and handling events | Resolving JSPs via prefix/suffix |
| `ViewResolver` / `MvcViewFactoryCreator` | Turns view names into rendered interfaces | Turning URLs into flow IDs |

Therefore, **registering XML in the registry does not guarantee a specific HTTP URL has been mapped to that flow**. Conversely, constructing `/checkout` does not prove the engine has a `checkout` definition ready to launch.

## 3. Three Conceptual Operations of `FlowUrlHandler`

In the Spring Web Flow 2.x servlet integration model, the `FlowUrlHandler` interface typically covers three responsibilities:

1. **Extract the flow ID from an HTTP request** so the system knows which flow the current URL requests.
2. **Create a flow launch URL** from a flow ID and appropriate inputs.
3. **Create an execution continuation URL** from a flow ID and the provided flow execution key.

Typical API names in this version family:

```java
// Illustrates the API contract for orientation; confirm exact signatures
// and packages in the Spring Web Flow version used by your project.
public interface FlowUrlHandler {
    String getFlowId(HttpServletRequest request);

    String createFlowDefinitionUrl(
        String flowId,
        AttributeMap<?> input,
        HttpServletRequest request);

    String createFlowExecutionUrl(
        String flowId,
        String flowExecutionKey,
        HttpServletRequest request);
}
```

Both input and output directions of the handler must be **consistent**:

| Action | URL mechanism input | Expected output |
| --- | --- | --- |
| Receiving `GET /checkout` | HTTP request | Flow ID `checkout` |
| Generating checkout launch link | Flow ID `checkout` and optional input | Public URL that can launch `checkout` |
| Generating continuation link | Flow ID + current execution key | URL suitable for resuming **that exact execution** |
| Receiving request to continuation URL | HTTP request containing path and key | Corresponding flow ID; adapter reads key to resume |

A custom implementation can change **how URLs are represented**, but should not change the meaning of the key or infer the next state itself. The next state is still determined by **events** and **transitions** in the definition.

## 4. Default Behavior and Limitations to Know

Spring Web Flow provides a default implementation, commonly known as `DefaultFlowUrlHandler`. The default mapping ties to request paths following servlet/Web Flow conventions; how the engine constructs launch and resume URLs also depends on how `DispatcherServlet` is mapped and configured in the application.

Illustrative example of a simple configuration:

```text
FlowDefinitionRegistry:
  checkout        → /WEB-INF/flows/checkout/checkout.xml
  registration    → /WEB-INF/flows/registration/registration.xml

Public URLs:
  /checkout       → Flow ID checkout
  /registration   → Flow ID registration

Continuation URL:
  /checkout?execution=<engine-issued-key>
```

Do not treat this as an **immutable rule across every servlet mapping and version**. If the application is deployed under context path `/shop`, or `DispatcherServlet` handles paths prefixed with `/app/*`, the URL representation will differ.

When relying on defaults, verify in a **real environment**:

- Which ID `getFlowId(request)` returns for the URLs users actually visit.
- Whether `FlowHandlerMapping` uses the registry containing that ID.
- Which path `createFlowDefinitionUrl(...)` returns when the context path is non-empty.
- Whether `createFlowExecutionUrl(...)` preserves the execution key in the exact form expected by the adapter/repository.
- Whether the generated URL can be opened and resolved back to **the same flow ID**.

## 5. Configuring Registry, Mapping, and Adapter as the Foundation

In common **Spring Web Flow 2.x** XML configuration, flow definitions are registered in the registry, then the executor and MVC integration beans are wired together:

```xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           http://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/webflow-config
           http://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <webflow:flow-registry id="flowRegistry"
                           base-path="/WEB-INF/flows">
        <webflow:flow-location id="checkout"
                               path="checkout/checkout.xml" />
        <webflow:flow-location id="registration"
                               path="registration/registration.xml" />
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
</beans>
```

This example illustrates the **default flow setup**: the registry contains two flow IDs, the mapping uses the registry, and the adapter uses the executor. The beans must be visible from the `WebApplicationContext` served by `DispatcherServlet`; declaring them in an unrelated context is not enough.

**Do not confuse `flowRegistry` (Spring bean ID) with `checkout` (flow definition ID).** The browser does not visit `/flowRegistry` just because a bean has that name. A parent flow references `subflow="registration"` by flow ID, not by the registry bean ID.

### Relationship with `flow-location` and `base-path`

`FlowUrlHandler` maps URLs to **flow IDs**. `FlowDefinitionRegistry` maps **flow IDs to XML definitions**. `base-path` is merely the resource lookup root:

```text
GET /shop/checkout
      │
      ├─ [FlowUrlHandler] → "checkout"
      │
      └─ [FlowDefinitionRegistry]
            "checkout" → /WEB-INF/flows/checkout/checkout.xml
```

If an XML file is moved, you can update the registered `path` while keeping the `checkout` ID; public URLs do not necessarily have to change. Conversely, changing a public URL does not require renaming the XML file as long as the ID remains consistently mapped.

## 6. Custom Path Mapping for Readable URLs

Suppose the product team wants these public URLs:

| URL | Flow ID |
| --- | --- |
| `/process/order` | `checkout` |
| `/account/create` | `registration` |

In the registry, the flows are still named `checkout` and `registration`. If using default URL conventions while requiring paths that differ from flow IDs, you need a **custom mapping rule** to translate requests to the right IDs and generate corresponding URLs.

A custom handler design must specify all three functions:

```text
getFlowId(request):
  "/process/order"  -> "checkout"
  "/account/create" -> "registration"
  otherwise         -> no flow recognized

createFlowDefinitionUrl("checkout", input, request):
  -> contextPath + "/process/order" + properly encoded query input

createFlowDefinitionUrl("registration", input, request):
  -> contextPath + "/account/create" + properly encoded query input

createFlowExecutionUrl("checkout", key, request):
  -> contextPath + "/process/order" + engine-issued execution key query
```

This is an **algorithmic specification**, not directly compilable Java code. Implement it using the exact `FlowUrlHandler` signature of your library version, adhering to servlet path mapping, URL encoding, and adapter/repository conventions.

### Design principles for custom handlers

1. **Bidirectional mapping:** if launch URL `/process/order` maps to flow ID `checkout`, the resume URL for the same flow must also be recognized by the handler as `checkout`.
2. **Never guess execution keys:** use the exact key passed by the engine into the URL builder method; never fabricate `e1s1` or keep an old key.
3. **Properly encode inputs:** when turning inputs into a query string, URL-encode names and values, preserving special characters without data loss.
4. **Respect context paths:** applications running at `/shop` and applications running at the root context must both obey the mapping.
5. **Return clear results for non-flow URLs:** do not force arbitrary unknown URLs into a default flow and accidentally hijack other MVC endpoints.
6. **Do not push state IDs into URLs to force state changes:** flow execution determines state via events/transitions, not custom path names.
7. **Do not turn URLs into secret channels:** inputs in query strings can be logged, saved in browser history, or captured by analytics.

`FlowUrlHandler` should focus on **path rules**, not checking whether a user is allowed to place an order or whether an order is valid. Those checks belong to the security, validation, and business service layers.

## 7. Using the Same URL Rules in Mapping and Adapter

When customizing, a crucial rule is that **URL parsing and URL generation must use the same rules**. If the handler mapping interprets `/process/order` as `checkout`, yet the adapter generates `/checkout?execution=...`, subsequent requests may hit URLs that are not recognized as expected.

In versions supporting the corresponding configuration properties, you can wire one shared handler implementation into both components:

```xml
<!-- Application-provided BusinessFlowUrlHandler class.
     Verify exact API/properties for your Web Flow version. -->
<bean id="businessFlowUrlHandler"
      class="com.example.web.BusinessFlowUrlHandler" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <property name="flowUrlHandler" ref="businessFlowUrlHandler" />
    <property name="order" value="0" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
    <property name="flowUrlHandler" ref="businessFlowUrlHandler" />
</bean>
```

**Version note:** method/property names and configuration support are illustrated following the Spring Web Flow 2.x model. Confirm actual classes and setters in your project dependencies before using them; if not directly supported, pick a compatible customization point instead of forcing a nonexistent property.

Not every application needs a custom `FlowUrlHandler`. If public URLs can match registry IDs, **keeping the default convention** is usually simpler and less risky. Customize only when there are clear requirements such as preserving legacy URLs, marketing paths, regional prefixes, or decoupling public names from internal names.

## 8. Launching a Flow and Resuming an Execution Are Different Actions

Suppose the `checkout` flow has these states:

```mermaid
flowchart LR
    A["GET /process/order<br/>launch"] --> B["enterDetails"]
    B -->|"event next"| C["reviewOrder"]
    C -->|"event back"| B
    C -->|"event confirm"| D["submitOrder<br/>action"]
    D -->|"success"| E["completed"]
```

On **launch**, the engine finds `FlowDefinition` `checkout` and starts a new execution. On **resume**, the engine locates the existing execution, then processes the event and request parameters in that context.

```text
Request 1: GET /process/order
  URL handler → flowId = checkout
  executor launches checkout
  state enterDetails
  response supplies current continuation URL/key

Request 2: POST <engine-provided-flowExecutionUrl>
  event next, quantity=3
  URL handler → flowId = checkout
  adapter/executor resumes current execution
  binding + validation
  state reviewOrder

Request 3: POST <new-continuation-URL-if-any>
  event confirm
  executor runs action submitOrder
  transitions per success/failed event
```

**Do not hardcode execution keys in forms.** The common practice is using the `flowExecutionUrl` variable supplied by Web Flow to the view, e.g., in JSP:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="quantity">Quantity</label>
    <input id="quantity" name="quantity" type="text" />
    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

`_eventId_next` illustrates how events are represented in requests. Other template engines, tag libraries, or view configurations may offer equivalent ways to trigger events. What is mandatory is that the event, form data, and continuation URL/key align with the active execution.

If a user sends `POST /process/order` **without a key** when the application requires a key to resume, the request may be interpreted as starting a new flow or rejected depending on configuration. Therefore, tests must follow the actual URL generated by the framework rather than assuming every POST is a resume.

## 9. URL Inputs and Form Binding

A launch link can carry inputs:

```text
/process/order?productId=42
```

The flow can declare an input contract:

```xml
<input name="productId"
       type="java.lang.Long"
       required="true" />

<on-start>
    <evaluate expression="catalogService.findById(flowScope.productId)"
              result="flowScope.product" />
</on-start>
```

This differs from submitting a `view-state` form:

| Data | Processing point | Example |
| --- | --- | --- |
| Flow input on launch | Input mapping when starting execution | `productId=42` as `Long` |
| Request parameter at view-state | Binder + conversion + validation | `quantity=3` as `Integer` |
| Event from button | Event handling + transition | `_eventId_next` leads to `reviewOrder` |
| Execution key | Repository/adapter | Locates the running execution |

**The URL handler does not replace the flow's validator.** If `productId=abc` cannot convert to `Long`, the error belongs to the launch input contract and must not be “fixed” by always mapping to a default product ID. If `quantity=-2` binds as an integer but is invalid, the form validator must block the `next` transition.

When building launch URLs with inputs in code, use Web Flow's URL generation API and a compatible encoding mechanism. Manually concatenating query strings risks breaking `&`, `?`, Unicode, or special characters in values, and easily introduces bugs when the application runs under another context path.

## 10. Subflows Do Not Necessarily Have Separate Public URLs

The parent flow `checkout` can call the child flow `addressVerification`:

```xml
<subflow-state id="verifyAddress" subflow="addressVerification">
    <input name="address"
           value="flowScope.checkoutForm.shippingAddress" />
    <transition on="verified" to="reviewOrder" />
    <transition on="rejected" to="editAddress" />
</subflow-state>
```

Upon entering `verifyAddress`, the engine looks up **Flow ID `addressVerification`** in the registry. It does not force redirecting the browser to `/addressVerification`. The child flow has its own states and outcomes, while the parent resumes execution after receiving the result.

Therefore:

- `subflow="addressVerification"` is a **definition reference**, not an HTTP call.
- `verifyAddress` is a **state ID** in the parent flow, not an independent endpoint.
- The URL mapping for `checkout` remains tied to the main execution the browser is continuing.
- Subflow input/output is mapped at the parent–child flow boundary, not by passing query strings through external URLs.

If the child flow is also permitted to launch independently via a URL, that is a separate configuration and security decision; you must verify required inputs, access permissions, and starting states remain valid without a parent flow.

## 11. Context Path, Servlet Path, Reverse Proxy, and URL Encoding

The paths seen by `FlowUrlHandler` can be affected by deployment topology:

```text
Public URL:
  https://shop.example.com/store/process/order

Proxy route:
  /store/process/order → internal /app/process/order

Servlet context:
  /app

DispatcherServlet mapping:
  /
```

An implementation that compares `request.getRequestURI()` directly against `"/process/order"` will break if it does not handle the context path. Conversely, taking arbitrary `substring` slices on uncontrolled paths can yield wrong flow IDs or crash on unexpected URLs.

Points to check in a real environment:

1. **Context path:** whether applications deployed at `/`, `/shop`, or `/app` generate the corresponding URLs properly.
2. **Servlet mapping:** whether `DispatcherServlet` serves `/` or a prefix like `/app/*`; the URL handler must align with the paths visible to the servlet.
3. **Reverse proxy:** public scheme/host/path may differ from internal requests. If using forwarded headers, configure trusted proxies and handle them properly in the web infrastructure.
4. **URL encoding:** spaces, Vietnamese diacritics, `+`, `&`, `?`, Unicode characters, and percent-encoding must not alter flow IDs or inputs.
5. **Trailing slash/case:** are `/process/order` and `/process/order/` treated as the same route? Does `/Order` differ from `/order`? Pick a consistent rule.
6. **Query parameters:** execution keys and inputs must not be stripped when creating redirects or form actions.
7. **Stable public URLs:** when reorganizing flow XML folders, avoid changing user-facing URLs unnecessarily.

For server-generated URLs, avoid placing unverified `request.getHeader("Host")` or `X-Forwarded-*` values into absolute redirects. Proxy/trust-boundary configuration is a security concern independent of flow ID mapping logic.

## 12. Security Scope of `FlowUrlHandler`

`FlowUrlHandler` is solely a routing layer, not an authorization mechanism. Knowing `/process/order` does not entitle someone to purchase; having an active execution key does not prove the sender is authorized to act on it.

Safety rules:

| Risk | Design solution |
| --- | --- |
| Accepting any path as an arbitrary flow name | Use a valid mapping list or explicit whitelist rules |
| Unknown URL mapping to a privileged flow | Only expose flows intentionally; enforce permissions with Spring Security and services |
| Execution key shared/guessed/stolen | Rely on repository/session policies and HTTP protections; never fabricate keys |
| Placing sensitive data in launch URLs | Never put tokens, passwords, or secret payment data in query strings |
| Redirecting to untrusted hosts | Never build redirect targets from unvalidated input |
| Path encoding causing confusion or bypass | Normalize and match paths consistently; never double-decode manually |
| Re-running write operations after refresh/retry | Services require transactions/idempotency; URL handlers do not prevent duplicate submissions |

In addition, never infer state names from path queries to jump users directly to `completed` or `adminApproval`. Transitions inside a flow must be governed by events, validation, access permissions, and engine-supported transitions.

## 13. Testing URL Mapping and Flow Continuation Behavior

Testing should have **three layers**, from unit mapping checks to full integration:

1. **Unit tests for custom `FlowUrlHandler`:** each public path maps to the right ID; generated URLs include the proper context path, inputs, and execution keys; unrelated URLs are not recognized as flows.
2. **Spring MVC integration tests:** `DispatcherServlet` selects `FlowHandlerMapping` and `FlowHandlerAdapter` for flow routes; regular controllers still receive their own routes; `FlowExecutor` launches and resumes.
3. **Multi-request journeys:** a browser or MockMvc preserves session/keys, submits events, goes through binding/validation, navigates back, retries, and finishes.

### Minimum matrix for `FlowUrlHandler`

| Given/When | Then to verify |
| --- | --- |
| `GET /process/order` | Resolves Flow ID `checkout` |
| `GET /account/create` | Resolves Flow ID `registration` |
| `GET /products` | Does not hijack MVC route unless registered as a flow |
| Build launch URL for `checkout` | Yields `/process/order` with the right context path |
| Build launch URL with `productId=42` | Query input is properly encoded and launch receives `Long(42)` |
| Build resume URL with engine-issued key | URL preserves exact key and resumes the right execution |
| Visit public path with trailing slash | Clear behavior per convention (accepted or rejected) |
| Deploy under `/shop` | Generated URL has exact context path, neither missing nor duplicated |
| Route behind proxy with path prefix | Public URLs and redirects remain consistent with proxy configuration |
| Special characters in input | URL round-trip does not alter values |
| Launch URL missing required input | Flow handles startup error per contract |
| Resume with wrong/expired key | Infrastructure handles execution error; does not mistakenly launch another execution |
| User navigates back/edit/confirm | Engine selects states via events, not URL names |

### Illustrative HTTP test

If the application already has a test `WebApplicationContext` wired with Web Flow, you can use `MockMvc`:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.context.web.WebAppConfiguration;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;
import org.springframework.webflow.mvc.servlet.FlowHandler;

// Sample requires test-webflow-mvc.xml to exist
// with complete mapping, adapter, registry, executor, and views.
@SpringJUnitConfig(locations = "classpath:/spring/test-webflow-mvc.xml")
@WebAppConfiguration
class FlowUrlMappingIntegrationTest {

    @Autowired
    WebApplicationContext webContext;

    @Test
    void publicRouteIsHandledByWebFlow() throws Exception {
        MockMvc mvc = MockMvcBuilders.webAppContextSetup(webContext).build();

        MvcResult result = mvc.perform(
            get("/process/order")).andReturn();

        assertNotNull(result.getHandler());
        assertTrue(result.getHandler() instanceof FlowHandler);
    }
}
```

This is an **assertion sample**, not a runnable standalone test without test context configuration. Provide full registry, executor, handler mapping, adapter, and view configuration for the application. If the test uses Spring TestContext with JUnit 5, declare the compatible extension or bootstrap annotation; `@WebAppConfiguration` alone does not create a Spring context.

`MockMvc` can verify mappings, redirects, and partial rendering, though it does not fully execute a JSP engine. When you need to verify JSP output, templates, cookies, and real proxies, add tests with a servlet container or browser.

### Important round-trip test

A high-value test for custom URLs is:

```text
given:
  flow ID "checkout"
  input productId=42

when:
  createFlowDefinitionUrl(...)

then:
  public URL is /process/order?productId=42
  getFlowId(request from that URL) = "checkout"
  engine launches the right flow and receives productId

when:
  engine generates execution key K
  createFlowExecutionUrl("checkout", K, ...)

then:
  resume URL still uses /process/order
  key K is preserved
  request using this URL resumes the exact execution
```

If tests only check `getFlowId` and skip `createFlowExecutionUrl`, a custom handler might **launch the flow successfully yet fail to continue**, with the bug only surfacing when the user clicks a button on the second screen.

## 14. Diagnosing Issues at the Right Layer

| Symptom | Component to check first |
| --- | --- |
| `GET /process/order` returns 404 | URL handler, flow handler mapping, registry/flow ID |
| URL goes to a regular controller | `HandlerMapping` order, conflicting MVC route |
| URL resolves to ID `process/order` instead of `checkout` | Custom handler's `getFlowId` rules |
| ID resolves but no flow XML found | Incorrect `flow-location`/`base-path` in registry |
| Launch works, submitting to step two fails | Resume URL, execution key, session, adapter |
| Repeated GET redirects | Inconsistent URL generation and URL parsing rules |
| Context path appears twice | URL builder prepends context path incorrectly |
| Missing query inputs after redirect | Launch URL creation failed to preserve inputs |
| Valid event yet stays on form | Binding, validation, or event/transition name |
| Flow moves to right state but view fails to render | `MvcViewFactoryCreator` / `ViewResolver` / template |
| Wrong or expired key | `FlowExecutionRepository` / HTTP error handling |
| Subflow not found | Subflow ID and registry, not public URL |
| Passes on localhost, fails behind proxy | Forwarded scheme/host/path, context path, and URL encoding |

The diagnostic order should be:

```text
1. What are the actual Request URI / context path / servlet path?
2. Which Flow ID does FlowUrlHandler infer?
3. Does FlowHandlerMapping select the corresponding FlowHandler?
4. Does the registry define that Flow ID?
5. Does the adapter launch or resume, and are the execution key/session valid?
6. Which event did the flow receive; is binding/validation blocking the transition?
7. How is the view/redirect URL generated, and does it map back consistently?
```

Checking layer by layer avoids editing flow XML just for a URL encoding bug, or changing handler mappings when the real cause is an expired execution key.

## 15. Practice Exercise: Public URL Different from Flow ID

Create two flow definitions `checkout` and `registration`, while exposing:

```text
/process/order  → checkout
/account/create → registration
```

Steps:

1. Register both flows in `FlowDefinitionRegistry` under stable IDs.
2. Write a `FlowUrlHandler` mapping rule for both public paths; any other URL not belonging to these two flows must not be hijacked by the handler.
3. Generate launch URLs for each flow and test with and without the `/shop` context path.
4. Generate a checkout launch URL with input `productId=42`; confirm a flow declaring `Long productId` receives the expected type.
5. Launch checkout via `FlowHandlerMapping`/`FlowHandlerAdapter` and record the execution URL/key supplied by Web Flow.
6. Submit `quantity=3` with event `next` using the continuation URL; verify the flow moves to the confirmation screen without launching a new execution.
7. Submit `quantity=abc` or `-2`; verify form binding/validation keeps the user on the input screen.
8. Test `back`, `cancel`, and `confirm` events to verify navigation follows events rather than path names.
9. Add tests for trailing slashes, URL encoding, wrong/expired keys, and an MVC controller with its own route.
10. Deploy under another context path or behind a test reverse proxy, and verify redirects and launch/resume URLs stay consistent.

Success is achieved when **incoming URLs resolve the right Flow ID**, **generated URLs map back to the same routing**, and **executions resume using the current key across multiple requests**. Internal state changes remain governed by events, transitions, binding, and validation, while the URL handler solely handles the path interface between HTTP and the flow.

In Spring Web Flow, `FlowUrlHandler` is the bridge between **the path users see** and **the Flow ID the engine understands**. Mastering its three operations—resolving flow IDs, creating launch URLs, and creating resume URLs—lets you design stable URLs without losing state, sessions, or execution keys. Properly coordinating it with `FlowHandlerMapping`, `FlowHandlerAdapter`, the registry, and multi-request tests keeps web journeys navigable, recoverable, and maintainable without scattering page-routing logic across controllers.
