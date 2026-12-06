# Testing FlowHandlerMapping, Adapter, and ViewResolver

**Spring Web Flow** models multi-step web journeys using **states, events, transitions, and subflows**. When integrated with Spring MVC, a path such as `/checkout` can start a flow; subsequent requests send `next`, `back`, or `confirm` events to resume the active execution. Within the flow, input screens perform **form binding and validation**, while `action-state` executes business logic and selects branches by event; data persists across requests via scopes and execution storage.

Tests that only invoke `FlowExecutor` directly can verify states and transitions, yet still fail to prove **HTTP requests actually reach Web Flow**, **the adapter launches/resumes the right execution**, and **views are resolved using the Spring MVC configuration**. This is the central topic of the **Integration Testing** chapter: **testing `FlowHandlerMapping`, `FlowHandlerAdapter`, and `ViewResolver` as a complete chain**, from URL to outcome screen.

## 1. The Request Path in an Integrated Application

In a classic Spring MVC setup, `DispatcherServlet` receives a request and asks its `HandlerMapping` beans which component handles the URL. `FlowHandlerMapping` identifies URLs of registered flows, `FlowHandlerAdapter` coordinates with `FlowExecutor`, and Web Flow processes states/events and requests view rendering through the appropriate view creation mechanism.

```mermaid
flowchart TD
    R["Browser<br/>GET /checkout or POST event"] --> D["DispatcherServlet"]
    D --> M{"HandlerMappings"}
    M -->|"Flow URL"| FHM["FlowHandlerMapping<br/>look up flow ID"]
    M -->|"MVC URL"| MVC["Regular Controller"]
    FHM --> FHA["FlowHandlerAdapter"]
    FHA --> EX["FlowExecutor"]
    EX --> REG["FlowDefinitionRegistry<br/>checkout, subflows..."]
    EX --> RUN["FlowExecution<br/>state + scopes + transitions"]
    RUN -->|"Paused at view-state"| VF["MVC ViewFactoryCreator"]
    VF --> VR["Spring MVC ViewResolver"]
    VR --> V["JSP / Thymeleaf / corresponding view"]
    RUN -->|"end-state / redirect"| RESP["HTTP response"]
    V --> RESP
```

Key steps to understand:

1. **Mapping:** a `/checkout` request is linked to the `checkout` flow; other URLs can still be handled by MVC controllers.
2. **Adapter:** Web Flow runs through `FlowExecutor`; the adapter decides whether to launch or resume an execution based on the request.
3. **Execution:** events and request data move the flow through states; for a `view-state`, the binder and validator may block the transition if input is invalid.
4. **View resolution:** the view name requested by the flow is resolved into a real view using the resolvers configured for Web Flow.
5. **HTTP/session:** responses, redirects, execution keys, and sessions allow the browser to continue the journey across requests.

**Each layer has a distinct responsibility.** Correct mapping does not prove binding works; a working `FlowExecutor` does not prove `ViewResolver` can find templates; a correctly rendered screen does not guarantee the next request resumes the same execution.

## 2. Roles of the Three Components Under Test

| Component | Responsibility | Expected Evidence in Tests |
| --- | --- | --- |
| `FlowHandlerMapping` | Connects URLs to a `FlowHandler` for registered flows | `/checkout` URL is handled by Web Flow; MVC URLs are not mistakenly hijacked |
| `FlowHandlerAdapter` | Connects `FlowHandler` with `FlowExecutor`, handling launch/resume and responses | Initial request launches the flow; requests with an execution key and event resume the right state |
| `ViewResolver` via `MvcViewFactoryCreator` | Turns flow view names into Spring MVC `View` instances | `checkout/form` resolves to the required view/template; view errors are caught |

In addition, `FlowDefinitionRegistry` and `FlowExecutor` are mandatory dependencies of the processing chain. An integration test missing a real registry, missing the adapter, or mocking out the entire engine only tests part of the chain.

### Why Can Multiple Handler Mappings Cause Bugs?

Spring MVC can simultaneously contain `RequestMappingHandlerMapping` for `@Controller`, handlers for static resources, and `FlowHandlerMapping`. They are consulted in **priority order** (`order` or equivalent configuration). If `/checkout` is both a controller endpoint and a flow ID, whichever mapping has higher priority can intercept the request first.

Therefore, tests should verify **the actual handler selected** rather than merely expecting HTTP 200. A successful response might come from another controller, meaning the flow was never even launched.

## 3. Sample Integration Configuration

The example below uses a common XML configuration style for **Spring Web Flow 2.x**. This is a reference sample to show how the pieces connect; namespaces, Spring MVC version, and view technology in a real project must match the deployed libraries.

```xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         http://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/webflow-config
         http://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <!-- Flow registry provides definitions for the engine. -->
    <webflow:flow-registry id="flowRegistry"
                           base-path="/WEB-INF/flows"
                           flow-builder-services="flowBuilderServices">
        <webflow:flow-location id="checkout"
                               path="checkout/checkout.xml" />
    </webflow:flow-registry>

    <webflow:flow-executor id="flowExecutor"
                           flow-registry="flowRegistry" />

    <!-- Enables Web Flow to create views using Spring MVC mechanisms. -->
    <webflow:flow-builder-services id="flowBuilderServices"
                                   view-factory-creator="mvcViewFactoryCreator" />

    <bean id="mvcViewFactoryCreator"
          class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
        <property name="viewResolvers">
            <list>
                <ref bean="jspViewResolver" />
            </list>
        </property>
    </bean>

    <bean id="jspViewResolver"
          class="org.springframework.web.servlet.view.InternalResourceViewResolver">
        <property name="prefix" value="/WEB-INF/views/" />
        <property name="suffix" value=".jsp" />
    </bean>

    <!-- DispatcherServlet must see these two integration beans. -->
    <bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
        <property name="flowRegistry" ref="flowRegistry" />
        <property name="order" value="0" />
    </bean>

    <bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
        <property name="flowExecutor" ref="flowExecutor" />
    </bean>
</beans>
```

The example has one flow ID `checkout`, one MVC view resolver for JSP, and the two mapping/adapter beans. In a real system, there may be other `ViewResolver` beans (Thymeleaf, Tiles, resource views, etc.) and different mapping order or view factory settings.

**Important context note:** `FlowHandlerMapping` and `FlowHandlerAdapter` must be visible to `DispatcherServlet` in the `WebApplicationContext` it uses (or via a properly configured parent/child context hierarchy). The mere existence of a bean in another context does not guarantee the active servlet will use it.

### Parts That Must Stay in Sync

| Configuration Link | What Happens If Misconfigured? |
| --- | --- |
| `FlowHandlerMapping.flowRegistry` → `flowRegistry` | Flow URLs are not recognized properly |
| `FlowHandlerAdapter.flowExecutor` → `flowExecutor` | Handler is found but cannot execute the flow properly |
| `FlowExecutor.flowRegistry` → `flowRegistry` | Registered definitions cannot be accessed |
| `flowRegistry.flow-builder-services` → `flowBuilderServices` | Flow is built with a different set of services/view factories than expected |
| `flowBuilderServices.view-factory-creator` → `mvcViewFactoryCreator` | View resolution may bypass the expected MVC resolvers |
| `MvcViewFactoryCreator.viewResolvers` → resolver list | View names go unresolved or get intercepted by another resolver |

Do not "fix" a mapping bug by renaming views, or fix a missing template by changing flow IDs. Tests should pinpoint the exact layer that is broken.

## 4. A Small Flow to Test from URL to View

Suppose `checkout.xml` is registered with ID `checkout`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="checkoutForm" class="com.example.checkout.CheckoutForm" />

    <view-state id="enterDetails"
                view="checkout/form"
                model="checkoutForm">
        <binder>
            <binding property="quantity" required="true" />
        </binder>

        <transition on="next" to="reviewOrder" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="submitOrder" />
    </view-state>

    <action-state id="submitOrder">
        <evaluate expression="orderAction.submit(flowScope.checkoutForm)" />
        <transition on="success" to="completed" />
        <transition on="failed" to="technicalError" />
    </action-state>

    <view-state id="technicalError" view="checkout/error">
        <transition on="retry" to="submitOrder" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" />
</flow>
```

The example assumes `CheckoutForm.quantity` is an `Integer`, validation enforces a positive quantity rule, and `orderAction.submit` returns `success` or `failed`. You must provide the beans, model, validator, and JSP pages in an actual project.

With the `InternalResourceViewResolver` from the previous section, view names resolve as follows:

| View Name in Flow | Expected JSP Resource |
| --- | --- |
| `checkout/form` | `/WEB-INF/views/checkout/form.jsp` |
| `checkout/review` | `/WEB-INF/views/checkout/review.jsp` |
| `checkout/error` | `/WEB-INF/views/checkout/error.jsp` |
| `checkout/completed` | `/WEB-INF/views/checkout/completed.jsp` |

This is view name mapping based on `prefix`/`suffix`. It does not prove the JSP exists or renders without errors; both must be tested further.

## 5. Testing FlowHandlerMapping: Which URLs Enter the Flow?

The first step of an integration test is verifying **which handler `DispatcherServlet` chooses**.

Example test using Spring Test, `MockMvc`, and JUnit 5 in a compatibly configured environment:

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.ContextConfiguration;
import org.springframework.test.context.junit.jupiter.SpringExtension;
import org.springframework.test.context.web.WebAppConfiguration;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;
import org.springframework.webflow.mvc.servlet.FlowHandler;
import org.junit.jupiter.api.extension.ExtendWith;

@ExtendWith(SpringExtension.class)
@WebAppConfiguration
@ContextConfiguration(locations = "classpath:/spring/test-webflow-mvc.xml")
class CheckoutFlowMvcTest {

    @Autowired
    private WebApplicationContext webContext;

    private MockMvc mvc;

    @BeforeEach
    void setUp() {
        mvc = MockMvcBuilders.webAppContextSetup(webContext).build();
    }

    @Test
    void checkoutUrlIsHandledByWebFlow() throws Exception {
        MvcResult result = mvc.perform(get("/checkout")).andReturn();

        assertNotNull(result.getHandler());
        assertTrue(result.getHandler() instanceof FlowHandler);
        assertTrue(result.getResponse().getStatus() < 400);
    }
}
```

**Assertion significance:** `getHandler() instanceof FlowHandler` confirms the URL was accepted by Web Flow, helping detect cases where another `@Controller` hijacks the path. Checking for a non-error status indicates the initial processing path completed at the HTTP level. The sample setup assumes the MVC TestContext actually loads the registry, executor, mapping, adapter, and XML resources.

If the application redirects after launching a flow, the response may be **3xx** instead of **200**. In that case, the test should assert the specific redirect status and `Location` according to configuration, then follow the new URL, rather than forcing every request to return 200.

### Testing to Avoid Hijacking Controller URLs

Suppose the application has `@GetMapping("/products")`. Add a test for `GET /products` and verify that its handler is the expected controller. This matters when adjusting the `order` of `FlowHandlerMapping`: too high a priority, a flow ID matching a controller URL, or overly broad pattern registration can alter routing unexpectedly.

For a URL belonging to neither a flow nor any MVC controller, the normal outcome may be 404. Tests should distinguish **flow not found** from **nonexistent MVC URL** by inspecting mappings and appropriate logs.

## 6. Testing FlowHandlerAdapter: Launch and Resume

`FlowHandlerAdapter` receives the `FlowHandler` found by the mapping and uses `FlowExecutor` to drive execution. Tests must go through at least two HTTP round-trips:

1. **Launch:** the request opens the `checkout` flow, reaches `enterDetails`, and creates the corresponding execution.
2. **Resume:** the subsequent request resumes that exact execution, sending the `next` event with form data; the flow performs binding/validation and transitions to `reviewOrder` when valid.

```text
GET /checkout
  DispatcherServlet → FlowHandlerMapping → FlowHandlerAdapter
  FlowExecutor.launch("checkout")
  execution at enterDetails
  view checkout/form selected

POST /checkout?execution=<key-generated-by-web-flow>
  _eventId_next=...
  quantity=3
  FlowHandlerAdapter → FlowExecutor.resume(...)
  bind quantity → validate → transition next → reviewOrder
```

**Execution keys should not be hardcoded in tests**, such as `e1s1`. The key and URL structure depend on the repository configuration, redirect settings, and Web Flow's URL generation. Extract the continuation URL from the rendered response/view or via an appropriate application-level test helper. Also preserve cookies/session from the previous request when sending the next request.

### Forms Firing Events Properly

In a JSP example using the continuation URL provided by Web Flow:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="quantity">Quantity</label>
    <input id="quantity" name="quantity" type="text" />
    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

`flowExecutionUrl` is a value used to continue the flow in the corresponding view rendering mechanism. An application may construct the form action differently; what matters is that the request sends the right **execution**, **event**, and **form data**.

Tests should observe these cases:

| Request | Expected Outcome |
| --- | --- |
| GET fresh flow URL | Launches flow and renders/redirects to initial view |
| POST with valid key + `next` event | Resumes current execution, does not start a new flow |
| POST `next` with valid quantity | Model is bound and moves to `reviewOrder` |
| POST `next` with wrong quantity type | Stays on form with binding error |
| POST `cancel` with invalid form | Still completes per `bind="false" validate="false"` |
| Request with expired or invalid key | Handled according to application's execution error policy |
| Duplicate `confirm` event | Service handles duplicate submissions safely, creates no duplicate order |

If `POST` requests always return to `enterDetails` with a brand-new model, inspect the execution key, session/cookie, redirect settings, and repository before suspecting the transition.

## 7. Testing ViewResolver and MvcViewFactoryCreator

In the XML example, `MvcViewFactoryCreator` receives the list of MVC view resolvers. When a `view-state` requests `checkout/form`, Web Flow's view infrastructure must resolve this view name to an appropriate view. With `InternalResourceViewResolver`:

```text
view name: checkout/form
prefix:    /WEB-INF/views/
suffix:    .jsp
resolved:  /WEB-INF/views/checkout/form.jsp
```

For a **direct render** configuration (no redirect during the tested turn), a `MockMvc` test can assert the view name and forward URL:

```java
// Only applies when the request returns the view directly via InternalResourceViewResolver.
mvc.perform(get("/checkout"))
   .andExpect(status().isOk())
   .andExpect(view().name("checkout/form"))
   .andExpect(forwardedUrl("/WEB-INF/views/checkout/form.jsp"));
```

Static imports like `status`, `view`, and `forwardedUrl` come from `MockMvcResultMatchers`. If the actual configuration redirects before rendering, **follow the redirect** with a subsequent request before asserting the view; do not force the snippet above onto every project.

**MockMvc limitation with JSP:** MockMvc can prove the view name was chosen and forwarded to the expected path, but **does not run a full servlet/JSP engine like a real container**. Verifying JSP existence, tag libraries, template rendering, and final HTML requires a test with a real servlet container or an appropriate browser test.

### Multiple ViewResolvers and Priority Order

When an application has multiple resolvers, verify:

- `MvcViewFactoryCreator` receives the exact expected list of resolvers in the right order.
- Resolvers for Thymeleaf/JSP/Tiles do not mistakenly resolve view names belonging to another technology.
- An `InternalResourceViewResolver` tends to match many view names and usually needs to be last in the chain when combined with other resolvers.
- Actual resource paths match the names in `view-state` and container access rules.
- Different views such as `checkout/form`, `checkout/review`, and `checkout/error` resolve consistently.

If the flow transitions to the right state yet returns a blank page, a 404 for the JSP, a template error, or a redirect loop, investigate **view resolution/rendering** separately from flow transitions. Changing events will not fix a missing template file.

## 8. Integration Matrix for the Three Components

Write isolated tests for each path, then combine them into a multi-request journey:

| Scenario | Mapping Must Be Right | Adapter Must Be Right | ViewResolver Must Be Right |
| --- | --- | --- | --- |
| `GET /checkout` | Selects `checkout` `FlowHandler` | Launches execution | Renders or redirects to `checkout/form` |
| Submit valid `next` | Keeps routing to flow | Resumes right key, binds and transitions | Displays `checkout/review` |
| Submit invalid `next` | Keeps routing to flow | Resumes, records binding/validation error, stays put | Re-renders `checkout/form` with messages |
| Submit `back` | Keeps routing to flow | Resumes right event, preserves scope | Displays `checkout/form` with data |
| Submit `confirm` succeeding | Keeps routing to flow | Invokes action, receives `success`, ends | Displays/redirects to appropriate completion page |
| Submit `confirm` with handled technical error | Keeps routing to flow | Receives `failed` event, moves to `technicalError` | Renders `checkout/error` |
| Access `/products` | Returns right MVC handler | Flow adapter does not intercept wrongly | Controller view if applicable |
| Expired or invalid key | May still reach flow handler | Rejects/recovers per policy | Renders clear error handling page |

Each case should check **status/redirect**, **handler**, **active state or outcome**, **model/scope values**, **messages**, and **service invocation count** when side effects exist. Verifying multiple angles catches bugs that only appear when components interact.

## 9. Binding, Validation, and Error Messages over HTTP

In `enterDetails`, the binder allows `quantity`. A valid test must verify `"3"` from the form converts to `Integer(3)` in the model. Type errors and validation rule errors differ in nature:

| Input | Failure Phase | Expected Behavior |
| --- | --- | --- |
| `quantity=abc` | Conversion/binding | Invalid number message; remains on input view |
| `quantity=-2` | Validation | Quantity must be positive message; does not advance |
| `quantity=3` | No form errors | Can transition to `reviewOrder` |
| Extra `approved=true` when binder disallows it | Property binding protection | `approved` is not updated beyond permissions |

**Having a Java validator bean in the context does not prove Web Flow invoked it**. Integration tests must verify the entire processing cycle: errors appear and transitions are blocked, rather than calling `validator.validate(...)` directly.

For templates, verify that messages render next to the right field, user-entered values are retained on rejection, and no stack traces leak. Business errors when `orderAction.submit` runs afterward require a separate branch; for example, insufficient inventory is not an `Integer` parsing error.

If Spring Security/CSRF is integrated, POSTs in tests must also comply with the security setup. A 403 due to a missing CSRF token is a test request setup error, not proof that `FlowHandlerAdapter` or transitions are broken. When using `MockMvc`, load the appropriate filter chain and supply CSRF tokens according to the application's mechanism.

## 10. Testing Sessions, Execution Keys, Redirects, and Back

A Web Flow journey spans multiple HTTP requests, so beyond MVC components you must test execution persistence.

**Sessions and cookies.** Follow-up requests must carry sufficient session context for the repository to find the existing execution. Multi-request tests should preserve returned cookies/sessions. Creating a new session between `enterDetails` and `reviewOrder` can prevent the engine from restoring the execution.

**Execution keys.** URLs or forms use keys generated by the engine. Do not guess key formats and do not use execution A's key to drive execution B. With an invalid/expired key, verify the application's policy: session-expired notice, restart, or routing to a recovery page as designed.

**Redirects.** A flow may redirect when rendering, after an event, or upon completion depending on configuration. Tests should distinguish `302 Location` from `200 view rendered`, and preserve the session when following redirects. Do not hardcode the assumption that "every event maps to an exact 200 request/response."

**Back/refresh.** Going back via the `back` event versus the browser Back button can follow different paths depending on repository and history policies. Verify `flowScope` data remains accurate after editing the form, and ensure stale requests do not trigger unwanted side effects.

**Retries.** If `submitOrder` creates an order or reserves inventory, the service must support idempotency or duplicate-submission protection. A valid HTTP flow alone does not guard against two `confirm` requests.

### A Multi-Request Scenario

```text
Request 1: GET /checkout
  -> FlowHandlerMapping identifies checkout
  -> FlowHandlerAdapter launch
  -> execution creates key K1; view enterDetails

Request 2: POST <flowExecutionUrl containing K1>
           event next, quantity=3, same session
  -> adapter resume
  -> binder + validator succeed
  -> view reviewOrder; continuation URL/key generated by engine

Request 3: POST <continuation URL provided by Request 2>
           event back, same session
  -> view enterDetails; quantity is expected to still be 3

Request 4: POST <current continuation URL>
           event next, quantity=5
  -> view reviewOrder; model updated to 5
```

Do not mechanically reuse `K1` if the engine issues a new key after each pause/transition. Tests must always use the active URL/key provided by the application's mechanism.

## 11. When Do You Need a Real Container Instead of Just MockMvc?

`MockMvc` with `webAppContextSetup(...)` can load the application's handler mapping, adapter, flow registry, and flow executor inside the test context. It is great for testing mappings, events, binding, and view selection. However, it has limitations compared to a live servlet environment:

| Need | MockMvc | Servlet Container / Browser |
| --- | --- | --- |
| Confirm request maps to `FlowHandler` | Suitable | Can be verified externally |
| Test launch/resume events and scopes | Suitable if context is complete | Suitable |
| Assert Spring MVC view name / forward target | Suitable | Suitable |
| Actually execute JSPs and tag libraries | Incomplete | Requires container |
| Inspect rendered HTML and real action URLs | Limited for JSPs | Suitable |
| Real browser cookies/sessions/redirects | Partially simulated | Better suited |
| Security filters, reverse proxies, URL rewriting | Depends on test config | Requires testing in matching environment |

A practical strategy is to use **flow-execution tests** for many branches, **MockMvc** to prove MVC/Web Flow configuration works together, and **a few tests against an embedded servlet container or browser** for real rendering, redirects, sessions, and HTTP security.

## 12. Layer-by-Layer Troubleshooting

| Symptom | Suspected Layer | What to Check |
| --- | --- | --- |
| `GET /checkout` returns 404 | Mapping/registry | Flow ID, URL, registered resources, context holding beans |
| `GET /checkout` hits wrong controller | HandlerMapping order | Mapping `order` and overlapping URLs |
| Flow handler chosen but fails to launch | Adapter/executor | `FlowHandlerAdapter` bean, `flowExecutor` ref, startup errors |
| `next` request starts a new flow | Resume/session | Execution key, session/cookie, form URL |
| `next` event does not change state | Binding/validation/event | Event name, error messages, validator, transitions |
| State changed but page fails to show | View factory/resolver | `MvcViewFactoryCreator`, resolver order, view name, resource |
| View name right but JSP gives 404 | JSP/container | Prefix/suffix, file location, servlet/JSP runtime |
| Only error paths fail | Flow branch/service | Returned event, transition, exception handling |
| Old request fails to resume | Repository/history | Key used, timeout, snapshot policy |
| 403 on POST | Security | CSRF token, filter chain, access permissions |
| MockMvc passes but browser fails | Runtime mismatch | JSP rendering, cookies, redirects, proxy, URL encoding |

### A Time-Saving Diagnostic Sequence

1. **Verify handler:** did the request actually hit `FlowHandlerMapping`?
2. **Verify execution:** did the adapter launch or resume, and are the key/session valid?
3. **Verify state:** was the event received, did binding/validation block it, and which transition was selected?
4. **Verify view:** which view name did Web Flow request, and how did `MvcViewFactoryCreator` and the resolvers resolve it?
5. **Verify response:** are the redirect/forward/status/cookies/HTML right for the runtime environment?

Diagnosing along this chain pinpoints the exact configuration or behavior to fix, avoiding blind edits to controllers, flow XML, and views all at once.

## 13. Self-Practice Test Matrix

Using the sample configuration and `checkout` flow, write an integration test suite meeting these requirements:

1. **Mapping:** `GET /checkout` is chosen by `FlowHandlerMapping`; `GET /products` still uses the expected MVC controller.
2. **Launch:** initial request creates a valid execution and displays/redirects to `checkout/form`.
3. **View resolution:** view name `checkout/form` maps to the right JSP; verify the real template with a container test if using JSP.
4. **Valid resume:** send `_eventId_next` with `quantity=3` using the active execution URL and same session; moves to `reviewOrder`.
5. **Conversion error:** send `quantity=abc`; does not move to `reviewOrder` and error message binds to quantity.
6. **Validation error:** send `quantity=-2`; stays on `enterDetails`; order creation service has not been called.
7. **Cancel:** send `_eventId_cancel` while form is invalid; ends with expected outcome, unblocked by validation.
8. **Go back:** from `reviewOrder` back to `enterDetails`, edit quantity to 5, then confirm the model stores 5.
9. **Action failure:** stub `orderAction.submit` to return `failed`; active state is `technicalError` and view `checkout/error` resolves.
10. **Session/timeout:** test valid key, invalid key, and expired session; verify message or recovery per application policy.
11. **Retry:** click retry after an error; ensure the service does not create duplicate transactions.
12. **Security:** send an extra unmapped property and test CSRF when security filters are enabled.

A clear test case should state **Given–When–Then** and simultaneously observe handler, HTTP status/redirect, state, data scope, messages, and service call count. When a case fails, classify whether the bug lies in mapping, adapter, event/binding, view resolver, repository, or servlet runtime.

In **Spring Web Flow**, true integration means a user can travel **from the entry URL across multiple requests, states, and events to the final view**. `FlowHandlerMapping` routes requests to the intended flow, `FlowHandlerAdapter` with `FlowExecutor` sustains the journey, and `MvcViewFactoryCreator` with `ViewResolver` turns states into rendered screens. Testing all three layers alongside sessions, validation, redirects, and recovery paths catches bugs that an isolated flow unit test or standalone controller test would miss.
