# Mapping Order When MVC Controllers Coexist

## 1. The Problem: Multiple Handlers Interested in One URL

In an application using **Spring MVC and Spring Web Flow (SWF)**, a single URL can simultaneously match:

- A controller with `@RequestMapping` or `@GetMapping`.
- A flow definition registered in the flow registry.
- A view controller, resource handler, or custom handler mapping.

For example, suppose an application has flow ID `checkout`, accessed via `/checkout`. Meanwhile, the MVC team creates a controller:

```java
@Controller
public class CheckoutController {

    @GetMapping("/checkout")
    public String checkoutLanding() {
        return "checkout/landing";
    }
}
```

When a browser requests `GET /checkout`, **who receives the request first?** Does the controller render the landing page, or does Spring Web Flow launch the `checkout` flow?

The answer depends on the **order of HandlerMappings** used by `DispatcherServlet`. This is a critical configuration point whenever an application combines MVC controllers and flow handlers.

In this lesson, we will:

1. Understand how `DispatcherServlet` selects a handler.
2. Distinguish ordering across `HandlerMapping` beans from `@RequestMapping` pattern specificity.
3. Configure `FlowHandlerMapping` to prioritize either controllers or flows.
4. Design URLs to avoid conflicts.
5. Write tests proving requests actually enter the intended handler.

## 2. How Does DispatcherServlet Select a Handler?

Spring MVC uses `DispatcherServlet` as its front controller. When receiving a request, the servlet queries its list of **HandlerMappings** in order. Each mapping tries to find a handler matching the request. The first `HandlerMapping` that returns a valid handler is used.

```mermaid
flowchart TD
    A["HTTP request: GET /checkout"] --> B["DispatcherServlet"]
    B --> C["HandlerMappings in ascending order"]
    C --> D{"First mapping finds a handler?"}
    D -->|"Yes"| H["Select HandlerExecutionChain"]
    D -->|"No"| E["Try next HandlerMapping"]
    E --> F{"More mappings?"}
    F -->|"Yes"| D
    F -->|"No"| N["No handler found"]
    H --> AD["Select matching HandlerAdapter"]
    AD --> R["Execute controller or flow handler"]
```

**Lower order values are evaluated first.** For example, a mapping with order `-1` is queried before a mapping with order `0`; a mapping with order `1` is queried afterward. Once a mapping finds a handler, `DispatcherServlet` does not ask subsequent mappings to compare which handler is "more specific."

This leads to a crucial rule:

> **Priority between HandlerMappings is evaluated before the specificity of URL patterns within each HandlerMapping.**

A controller with pattern `/checkout/{id}` does not automatically beat `FlowHandlerMapping` merely because its pattern looks more specific. If `FlowHandlerMapping` comes first and recognizes the URL as a valid flow ID, the request is handed to the flow.

### 2.1. Two Distinct Matching Layers

| Layer | Matching component | How the decision is made |
| --- | --- | --- |
| Layer 1 | List of `HandlerMapping` beans | Evaluated in ascending `order`; the first mapping returning a handler wins |
| Layer 2 | Mappings inside a single `HandlerMapping` | That mapping applies its own rules to pick the best-matching handler |

For example, within `RequestMappingHandlerMapping`, Spring MVC picks `@GetMapping("/checkout/{id}")` over a broader pattern. However, that matching only takes place **after `RequestMappingHandlerMapping` is queried**.

### 2.2. HandlerMapping vs. HandlerAdapter

The two components have distinct duties:

- **HandlerMapping:** decides which handler owns the request.
- **HandlerAdapter:** knows how to invoke the selected handler.

In a typical configuration:

| Handler type | HandlerMapping | HandlerAdapter |
| --- | --- | --- |
| Annotated controller | `RequestMappingHandlerMapping` | `RequestMappingHandlerAdapter` |
| Spring Web Flow | `FlowHandlerMapping` | `FlowHandlerAdapter` |

Declaring only `FlowHandlerMapping` without `FlowHandlerAdapter` can cause a mapped request to fail because no adapter supports executing it. Conversely, having the adapter without a mapping selecting `FlowHandler` means the flow is never called.

## 3. Common HandlerMappings in an Application

In a Spring MVC application, `DispatcherServlet` may discover multiple `HandlerMapping` beans. Common ones include:

| HandlerMapping | Role |
| --- | --- |
| `RequestMappingHandlerMapping` | Finds controller methods with `@RequestMapping`, `@GetMapping`, `@PostMapping`, etc. |
| `FlowHandlerMapping` | Finds flow handlers based on flow ID/URL handler and the flow registry |
| `BeanNameUrlHandlerMapping` | Maps URLs to handler beans by bean name convention |
| `SimpleUrlHandlerMapping` | Maps URLs explicitly to handlers, often for resources or configured handlers |
| `ViewControllerHandlerMapping` | Maps simple URLs directly to views without controller methods |
| `ResourceHandlerMapping` | Serves static resources via resource handler configuration |

Not every application has all of these mappings. Java config, XML config, Spring Boot, additional libraries, and custom MVC configuration can add, remove, or reorder them.

### 3.1. Default Ordering to Watch Out For

In standard annotation-driven Spring MVC configurations, `RequestMappingHandlerMapping` typically has order `0`. `FlowHandlerMapping` inherits Spring's mapping ordering mechanism and should have an **explicitly set order** when coexisting with controllers that might share URLs.

Do not rely on bean instantiation order or XML declaration order. Likewise, do not leave two important mappings at the same order expecting bean registration order to remain stable. Choose distinct values and test the behavior.

### 3.2. How Does FlowHandlerMapping Recognize URLs?

`FlowHandlerMapping` uses the flow registry and Web Flow's URL resolution mechanism to locate the matching flow definition. With common default mapping, flow ID `checkout` is accessed at `/checkout`; continuation URLs can contain the execution parameter issued by Web Flow.

Exact paths also depend on:

- `flow-registry` and the registered IDs.
- `FlowUrlHandler` / custom `FlowHandler` if customized by the application.
- Context path, servlet mapping, and deployment configuration.
- How the application prefixes or maps flow URLs.

If no flow definition is found for a URL, `FlowHandlerMapping` returns no handler and `DispatcherServlet` moves on to subsequent mappings. However, do not rely on that fallback to design confusing overlapping routes.

## 4. How Conflicts Between Controllers and Flows Happen

Suppose the flow registry registers:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout/checkout-flow.xml" />
</webflow:flow-registry>
```

And a controller defines:

```java
@Controller
public class CheckoutController {

    @GetMapping("/checkout")
    public String landing() {
        return "checkout/landing";
    }

    @GetMapping("/checkout/help")
    public String help() {
        return "checkout/help";
    }
}
```

Both components can match `/checkout`. If `RequestMappingHandlerMapping` is queried first and the controller matches the URL, it returns the controller handler. `FlowHandlerMapping` never gets a chance to see that request.

### 4.1. Example of Two Different Orders

| FlowHandlerMapping order | RequestMappingHandlerMapping order | Outcome when both match `/checkout` |
| ---: | ---: | --- |
| `1` | `0` | Controller is queried first and can claim the request |
| `-1` | `0` | Flow is queried first and can claim the request |

Assuming `RequestMappingHandlerMapping` keeps its default order `0`:

- **Flow order = 1:** the controller gets first chance at the request. If the controller does not match, the next mapping can be the flow.
- **Flow order = -1:** the flow is evaluated first. If the URL resolves to flow `checkout`, the flow handles the request; the controller is not asked for that request.

These are illustrative mapping orders, not mandatory values for every application. If your project customizes `RequestMappingHandlerMapping` order or adds other mappings, inspect the actual order of the entire list.

### 4.2. More Specific URL Patterns Do Not Override Mapping Order

Consider:

```java
@Controller
public class CheckoutController {

    @GetMapping("/checkout/{section}")
    public String section(@PathVariable String section) {
        return "checkout/" + section;
    }
}
```

If `FlowHandlerMapping` comes first and `/checkout/help` resolves to a valid flow ID in the registry, the flow can claim the request first. The controller does not win merely because its pattern contains `{section}`.

If `FlowHandlerMapping` comes after `RequestMappingHandlerMapping`, the controller can claim `/checkout/help` first when its pattern matches. Routes should be designed so readers can immediately tell which URLs belong to controllers and which belong to flows.

## 5. Configuring Controllers to Take Priority Over Flows

A common choice is to let **controllers handle MVC routes first**, while `FlowHandlerMapping` handles flow URLs not claimed by controllers.

### 5.1. XML Configuration

Example:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout/checkout-flow.xml" />
    <webflow:flow-location
        id="booking"
        path="/WEB-INF/flows/booking/booking-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor id="flowExecutor"
                       flow-registry="flowRegistry" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <!-- RequestMappingHandlerMapping typically has order 0. -->
    <property name="order" value="1" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

With this setting, standard annotation-driven controllers (order `0`) are checked before `FlowHandlerMapping` (order `1`). If no controller matches the URL, `DispatcherServlet` proceeds to query `FlowHandlerMapping`.

**Do not add a second `FlowHandlerMapping` just to change the order** if the application already has one registered elsewhere. Locate the existing bean and configure it once to avoid competing mappings or inconsistent flow adapters.

### 5.2. Expected Routing Results

With the controller:

```java
@Controller
public class CheckoutController {

    @GetMapping("/checkout/help")
    public String help() {
        return "checkout/help";
    }

    @GetMapping("/checkout/terms")
    public String terms() {
        return "checkout/terms";
    }
}
```

And flow ID `checkout`:

| URL | Expected handler |
| --- | --- |
| `GET /checkout` | `checkout` flow if no controller route matches |
| `GET /checkout/help` | Controller method `help()` |
| `GET /checkout/terms` | Controller method `terms()` |
| `GET /booking` | `booking` flow if registry has the ID and no earlier mapping claims it |
| `GET /unknown` | No matching handler, or another handler if declared by the app |

Here controllers take priority; `FlowHandlerMapping` handles the remaining flow URLs. Verify how the mapping behaves when a URL is not a flow ID in your specific version and setup.

## 6. Configuring Flows to Take Priority Over Controllers

Some applications want `/checkout` always owned by Web Flow while controllers serve secondary routes such as `/checkout/help`. In that case, give `FlowHandlerMapping` a lower order than `RequestMappingHandlerMapping`:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <!-- Lower than order 0 so it is evaluated first. -->
    <property name="order" value="-1" />
</bean>
```

With the flow mapping first, `/checkout` is handled by the flow if the flow ID is valid. If `/checkout/help` matches no flow definition and `FlowHandlerMapping` returns no handler, `DispatcherServlet` falls through to `RequestMappingHandlerMapping` so the controller handles it.

### 6.1. When Should Flows Take Priority?

- Root routes represent multi-step processes, such as `/checkout` or `/registration`.
- You want to prevent a controller landing page from accidentally blocking the flow's start URL.
- The application uses a clear URL convention where flow IDs own the journey namespace.

### 6.2. When Should Controllers Take Priority?

- A controller acts as a landing page, performing permission or precondition checks before users enter the flow.
- Several routes under the same prefix must be handled by controllers first, such as `/checkout/help` or `/checkout/estimate`.
- The application wants a controller gateway that redirects to the flow start URL after preparing data.

If a controller checks preconditions before sending the user into a flow, redirect to the flow's launch URL by design. Do not invoke the flow executor manually from a controller solely to bypass configuring mapping unless there is a clear architectural reason.

## 7. Designing URLs to Minimize Conflicts

Mapping order resolves requests when multiple handlers match, yet **non-overlapping route design** remains the easiest approach to maintain.

A readable convention:

| Feature group | Recommended prefix | Examples |
| --- | --- | --- |
| Multi-step flows | Flow-ID URLs or a dedicated prefix | `/flows/checkout`, `/flows/booking` |
| Standard MVC pages | Dedicated prefix | `/checkout/help`, `/account/profile` |
| APIs | API prefix | `/api/orders`, `/api/bookings` |
| Static resources | Resource prefix | `/assets/**`, `/images/**` |

If your system already uses flow IDs directly as paths like `/checkout`, you do not have to rewrite every URL to `/flows/**`. What matters is **a consistent convention**, avoiding accidental sharing of the same URL between controllers and flows.

### 7.1. Example of Clean Namespaces

```text
Flows:
  /checkout
  /booking
  /registration

MVC controllers:
  /pages/checkout-help
  /pages/booking-help
  /account/profile

APIs:
  /api/orders
  /api/bookings
```

Separate namespaces let developers predict the handler straight from the URL. If a requirement forces a controller and a flow onto the same path, document which mapping wins and add regression tests.

### 7.2. Context Path and Servlet Path

When an application is deployed under context path `/shop`, the external browser URL is `/shop/checkout`, whereas mappings inside Spring MVC are normally evaluated against the path within the servlet mapping after the container strips the context path. If `DispatcherServlet` is mapped under a prefix such as `/web/*`, the servlet path also affects visible URLs and handler configuration.

When debugging, distinguish:

- **Context path:** application prefix configured by the container/deployment.
- **Servlet path / path within application:** path segment handled by `DispatcherServlet`.
- **Lookup path:** path used by `HandlerMapping` for matching.

Do not blindly hardcode the context path into `@GetMapping` or flow IDs. Check the actual request URL, servlet mapping, and lookup path in the deployed environment.

## 8. Common Misconceptions

### 8.1. Using @Order on a Controller to Change HandlerMapping Order

`@Order` on a controller bean is not a reliable way to change the order of **`RequestMappingHandlerMapping`**. That mapping aggregates all controller method mappings. To adjust precedence between controller mappings and flow mappings, configure the `order` of the corresponding `HandlerMapping` or customize the MVC infrastructure per your Spring version.

### 8.2. Assuming the Most Specific Pattern Wins Application-Wide

The most-specific-pattern rule applies **within the mapping currently being evaluated**, not across all handlers of every `HandlerMapping` simultaneously. A mapping with a higher order number is never queried once an earlier mapping returns a handler.

### 8.3. Declaring FlowHandlerMapping Without FlowHandlerAdapter

Mapping and adapter are separate components. Verify both are registered properly and that the adapter accepts the right `FlowHandler` type. If you have a custom `FlowHandler`, confirm the adapter supports it.

### 8.4. Giving a Flow ID the Same URL as a Controller Without Testing

Flow ID `checkout` and `@GetMapping("/checkout")` create a real collision. The fact that the application "runs" does not prove the intended handler is active: the controller may silently block the flow, or the flow may capture the controller's route.

### 8.5. Confusing Start URLs and Continuation URLs

When `FlowHandlerMapping` owns a flow route, a request may be a **launch** if no execution key is present, or a **resume** if a valid key is included per the URL handler. Controllers should not hijack flow continuation URLs via overly broad mappings such as `/**` or `/checkout/**` unintentionally.

### 8.6. Thinking Changing HandlerMapping Order Fixes Every 404

If `FlowHandlerMapping` finds no matching flow ID and other mappings find no handler either, the request still returns 404. Inspect the registry, IDs, paths, servlet mapping, and context path instead of just tweaking `order`.

## 9. Testing Mapping Order

Mapping order is an important architectural behavior and should be tested with real requests through `DispatcherServlet`. Unit testing a controller method alone never proves which mapping wins.

### 9.1. Testing Controllers and Flows with Separate Routes

Setup:

- Flow ID `checkout` is registered.
- Controller has `@GetMapping("/checkout/help")`.
- `FlowHandlerMapping` has an explicit order.

Assertions:

| Request | Result to verify |
| --- | --- |
| `GET /checkout` | Handled by the flow handler, launching the flow |
| `GET /checkout/help` | Handled by controller method `help()` |
| `POST /checkout?execution=...` | Resumes execution via flow handler without being blocked by a catch-all controller |

### 9.2. Testing Deliberately Overlapping Routes

If both a controller and a flow map `/checkout`, write tests for **both order configurations**:

1. `FlowHandlerMapping` order `1`, controller mapping order `0` → verify the controller is invoked.
2. `FlowHandlerMapping` order `-1`, controller mapping order `0` → verify the flow is launched when the registry has the flow ID.

Tests must hit the exact same route and HTTP method to prove precedence accurately rather than comparing two different URLs.

### 9.3. MVC Testing Examples

The snippet below illustrates asserting a controller handler:

```java
mockMvc.perform(get("/checkout/help"))
    .andExpect(status().isOk())
    .andExpect(handler().handlerType(CheckoutController.class))
    .andExpect(handler().methodName("help"));
```

To verify `/checkout` belongs to Web Flow, assert flow outputs according to the actual configuration—for example, the view or redirect returned by the flow, the rendered continuation URL, or the corresponding `FlowHandler` handler type. **Do not hardcode execution keys** and avoid depending on internal classes unnecessarily.

An integration test might check:

```java
MvcResult result = mockMvc.perform(get("/checkout"))
    .andExpect(status().isOk())
    .andReturn();

// Depending on flow config, response may be a view or redirect.
// Assert view/Location/continuation URL per application contract.
assertNotNull(result.getRequest());
```

The last snippet is only an illustrative skeleton; meaningful assertions must prove the flow was actually launched or the controller was actually invoked. `assertNotNull(request)` alone does not prove mapping worked.

### 9.4. Inspecting the HandlerMapping List at Runtime

In debug/test environments, inspect the `HandlerMapping` beans used by `DispatcherServlet` and their orders. Goals:

- Exactly one `FlowHandlerMapping` serves that registry.
- Check the order of `RequestMappingHandlerMapping`.
- Check whether other mappings (view controllers, resources, custom mappings) run earlier.
- Confirm no two critical mappings share the same order where the app relies on initialization order.

Bean names and lookup methods depend on the application context / `DispatcherServlet` context. When multiple `DispatcherServlet` instances exist, inspect **the context of the servlet handling the request**, not just the root application context.

## 10. Troubleshooting Matrix

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Flow URL renders controller page | `RequestMappingHandlerMapping` comes first and controller pattern matches | Check `order` and actual handler |
| Controller URL launches flow | `FlowHandlerMapping` comes first and finds matching flow ID for path | Check flow registry and routes |
| Flow starts but continuation hits controller | Broad controller mapping captures URLs containing `execution` | Narrow controller pattern or adjust order |
| URL changes behavior after adding a controller | New `HandlerMapping` altered ordering or coverage | Inspect the full mapping list |
| No suitable handler adapter | Missing `FlowHandlerAdapter` or custom adapter rejects handler | Check adapters after mapping picks a handler |
| Flow ID is right but not found | Registry/location/URL handler mismatch | Check flow ID, location, and lookup path |
| 404 occurs only under another context path | Context path / servlet path confusion | Inspect actual request URL and mappings |
| Tests pass standalone but fail in app | MVC auto-configuration or extra mapping bean | Run integration tests through `DispatcherServlet` and inspect order |
| Catch-all controller blocks all flows | Pattern is too broad and evaluated first | Separate namespaces or restrict pattern |

### 10.1. Procedure for Fixing a Misrouted Route

1. Record the HTTP method, request URI, context path, and servlet path.
2. Confirm whether the URL maps to a flow ID in the registry.
3. List `HandlerMapping` beans sorted by order in the `DispatcherServlet` context.
4. Identify the first mapping returning a handler for the request.
5. Check the matching `HandlerAdapter` for that handler.
6. Fix the route or order, then add an integration test to prevent regressions.

Do not "fix" the issue by adding another redirecting controller without first knowing which mapping currently captures the request; that can cause redirect loops or mask configuration bugs.

## 11. Design Recommendations for Apps with MVC and Web Flow

### 11.1. Establish Clear URL Boundaries

Prefer separate namespaces for:

- Multi-step flows.
- Landing/help/account controllers.
- APIs.
- Static resources.

If sharing a prefix is required, give one route group clear ownership and configure `order` consistently.

### 11.2. Set Explicit Orders

Do not rely on bean scanning order or file declaration order. Choose distinct values and document the reason:

```xml
<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
    <!-- Annotated controllers are checked first; flows act as fallback. -->
    <property name="order" value="1" />
</bean>
```

If flows need priority, set an order lower than the controller mapping under the active configuration. Whenever changing order, review overlapping routes and test both GET launch and POST continuation requests.

### 11.3. Avoid Catch-All Controllers

A controller with `@RequestMapping("/**")` or an overly broad pattern can capture URLs meant for flows, static resources, or APIs. Only use catch-alls when strictly necessary, and explicitly verify ordering and exclusions.

### 11.4. Do Not Let Flow Mappings Shadow Maintenance Endpoints

Health, metrics, actuator, API, or error endpoints may live in the same `DispatcherServlet` or another servlet/application. Make sure flow mappings never accidentally claim these routes. In particular, never register flow IDs matching infrastructure routes.

### 11.5. Re-Test After Changing MVC Configuration

Whenever adding controllers, view controllers, resource handlers, or custom `HandlerMapping` beans:

- Test the start URLs of all primary flows.
- Test continuation URLs with execution keys.
- Test controller routes near flow prefixes.
- Test both GET and POST HTTP methods as appropriate.
- Verify redirects, context paths, and security behavior.

## 12. Practice Exercises

### Exercise 1 — Predict the Selected Handler

An application has:

- `RequestMappingHandlerMapping` order `0`.
- `FlowHandlerMapping` order `1`.
- Flow ID `checkout`.
- Controller `@GetMapping("/checkout")`.

**Question:** Who handles `GET /checkout`?

**Answer:** the controller is evaluated first and matches the URL, so the controller handles the request. `FlowHandlerMapping` is never queried after an earlier mapping returns a handler.

### Exercise 2 — Swap the Order

Keep the same application, but set `FlowHandlerMapping` order to `-1`.

**Answer:** `FlowHandlerMapping` is evaluated first. If the registry contains flow ID `checkout` and the URL handler recognizes that path, the flow handles the request; the controller is not consulted for this request.

### Exercise 3 — Specific Pattern

The flow mapping has order `-1`; the controller has `@GetMapping("/checkout/{section}")`. Who handles `/checkout/help`?

**Hint:** check `FlowHandlerMapping` first. If it finds a flow definition matching that URL via the URL handler, the flow wins; if no flow matches and the mapping returns null, `DispatcherServlet` continues to the controller. You cannot decide based on controller pattern specificity alone.

### Exercise 4 — Route Design

Design routes for:

- An ordering flow.
- An order help page.
- An order query API.
- Product image assets.

**One approach:** `/checkout`, `/pages/checkout-help`, `/api/orders/**`, `/assets/products/**`. Register flow ID `checkout`; controllers and resource mappings do not capture the flow path.

### Exercise 5 — Write a Regression Test

Write an integration test verifying `GET /checkout` launches the flow and `GET /checkout/help` invokes `help()`. Then change the order to intentionally make the controller hijack `/checkout` and verify the first test fails.

**Purpose:** prove the test validates real routing through `DispatcherServlet`, rather than calling controller methods or the flow executor directly.

## 13. Key Takeaways

- `DispatcherServlet` evaluates **`HandlerMapping` beans in ascending order** and uses the first mapping that returns a matching handler.
- **`HandlerMapping` order** controls precedence across controllers, flows, resources, and other mappings; URL pattern specificity applies only within an individual mapping.
- `RequestMappingHandlerMapping` typically has order `0` in annotation-driven MVC configurations; set `FlowHandlerMapping.order` explicitly whenever both handler types might share URLs.
- Flow order `1` typically lets controller order `0` handle matching requests first; flow order `-1` evaluates flows first. Verify if your project customizes MVC mappings.
- `FlowHandlerMapping` and `FlowHandlerAdapter` have separate roles: the mapping selects a flow handler, and the adapter executes it.
- Prefer **non-overlapping URL namespaces**; when intentionally sharing a path, document which side wins and cover it with integration tests.
- Test start URLs, continuation URLs, controller routes, context paths, and HTTP methods after any MVC configuration change.
