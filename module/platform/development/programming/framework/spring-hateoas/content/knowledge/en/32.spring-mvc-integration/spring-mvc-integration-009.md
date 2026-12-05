# MVC and Servlet Context

Spring HATEOAS integrates with Spring MVC to build links based on controller mappings and the current HTTP request. When an application is deployed under a context path, routed through a servlet mapping, or placed behind a reverse proxy, the public URI can differ from the path declared by the controller. Understanding the servlet context and request context ensures that `self`, collection, and action links always point to addresses clients can actually reach.

In Spring MVC, `DispatcherServlet` receives the request and uses `WebApplicationContext` to locate controllers and resolve mappings. Spring HATEOAS uses the mapping metadata together with the current request to construct URIs. APIs such as `WebMvcLinkBuilder`, `ServletUriComponentsBuilder`, and `RequestContextHolder` connect these three parts.

This lesson belongs to the **Spring MVC integration** chapter in the **SPRING_HATEOAS** module, focusing on the relationship between `ServletContext`, `WebApplicationContext`, `DispatcherServlet`, and the request context, as well as how to generate accurate links when an application has a context path, servlet path, or forwarded headers.

After this lesson, you will be able to:

- Distinguish `ServletContext`, `WebApplicationContext`, and the request context.
- Explain the role of `DispatcherServlet` when Spring HATEOAS builds links.
- Distinguish context path, servlet path, path info, and request URI.
- Use `WebMvcLinkBuilder` to build links from controller mappings.
- Use `ServletUriComponentsBuilder` when a URI based on the current request is needed.
- Understand how `RequestContextHolder` supplies the request to link-building code.
- Configure forwarded headers when the application runs behind a reverse proxy.
- Test generated URIs with MockMvc and context paths.

## 1. Contexts in a Spring MVC application

These concepts have similar names but represent different scopes:

| Component | Scope | Role |
|---|---|---|
| `ServletContext` | One web application in the servlet container | Provides context path, web resources, attributes, and servlet/filter/listener registration. |
| `WebApplicationContext` | Spring container for the web layer | Manages controllers, services, handler mappings, converters, and other Spring beans. |
| `HttpServletRequest` | A single HTTP request | Holds method, URI, context path, servlet path, headers, query parameters, and request details. |
| `RequestContextHolder` | Current thread during request processing | Provides `RequestAttributes`, typically holding `ServletRequestAttributes` for the active request. |

`ServletContext` does not represent a single request; it lives for the lifetime of the web application. `HttpServletRequest` exists only for the lifetime of one request. `WebApplicationContext` is Spring's bean container and can be bound to `ServletContext`.

Spring HATEOAS usually does not require controllers to inject `ServletContext` directly to build links. For standard MVC requests, use `WebMvcLinkBuilder`; the framework uses the appropriate mappings and request context to build URIs.

## 2. DispatcherServlet and WebApplicationContext

`DispatcherServlet` is Spring MVC's front controller. A request passing through this servlet is processed along the following general flow:

```mermaid
flowchart TD
    A[HTTP request from servlet container] --> B[DispatcherServlet]
    B --> C[HandlerMapping finds controller method]
    C --> D[Controller calls service]
    D --> E[Controller returns RepresentationModel]
    E --> F[HttpMessageConverter / HAL converter]
    F --> G[HTTP response]
```

`WebApplicationContext` holds the beans needed by `DispatcherServlet`, such as controllers, `RequestMappingHandlerMapping`, argument resolvers, and message converters. In applications with a hierarchical context setup, there may be a root application context and a child `WebApplicationContext` per `DispatcherServlet`.

Spring HATEOAS integrates with Spring MVC through MVC-specific components such as `WebMvcLinkBuilder` and hypermedia message converters. When a controller returns `EntityModel`, `CollectionModel`, or `PagedModel`, the matching converter serializes the representation into the media type requested by the client.

If an application has multiple `DispatcherServlet` instances with different servlet mappings, ensure the request is handled in the proper servlet context and links are generated from the corresponding request. Do not pick one fixed mapping and reuse it across every servlet.

## 3. Context path, servlet path, and request URI

When building URIs, distinguish the components of the path:

| Servlet API method | Meaning |
|---|---|
| `getContextPath()` | Prefix of the web application in the servlet container; may be an empty string when deployed at root. |
| `getServletPath()` | Path segment mapped to the current servlet. |
| `getPathInfo()` | Remaining path segment after path-based servlet mapping, if any. |
| `getRequestURI()` | Request path on the server, including context path but excluding query string. |
| `getRequestURL()` | Full request URL, excluding query string. |

For example, suppose an application is deployed with context path `/shop`, `DispatcherServlet` is mapped to `/api/*`, and the controller handles `/orders/42`:

```text
Context path:  /shop
Servlet path:  /api
Path info:     /orders/42
Request URI:   /shop/api/orders/42
```

The address the client accesses is `/shop/api/orders/42` on the corresponding host and scheme. The controller mapping can still remain `/orders/{id}` because the `/api/*` servlet mapping defines the prefix before the request reaches the handler.

Do not confuse context path with `@RequestMapping`. Context path depends on how the application is deployed; controller mapping belongs to the internal endpoint contract. When deployed at root, the context path is `""`; when deployed under `/shop`, the context path is `/shop`.

## 4. Building links from controller mappings with WebMvcLinkBuilder

`WebMvcLinkBuilder` is the API tailored for Spring MVC. It combines mappings on the controller class and method with arguments passed to `methodOn(...)` to generate URIs.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> one(@PathVariable("id") Long id) {
        OrderResponse response = orderService.findResponseById(id);

        Link self = linkTo(methodOn(OrderController.class).one(id)).withSelfRel();
        return EntityModel.of(response, self);
    }
}
```

In this example, `methodOn(OrderController.class).one(id)` creates a proxy invocation so Spring HATEOAS can inspect mapping annotations and argument values. The controller method is not executed to query data a second time. `linkTo(...)` uses the current request as the base URI, then appends the controller and method mappings.

If a request arrives under context path `/shop`, the `self` link created during that request preserves the corresponding prefix. If a servlet mapping prefix is present, the generated URI also reflects the active mapping.

This is the preferred approach when links point to Spring MVC controllers within the same application. When mappings change, the link builder reads the updated mapping metadata instead of requiring hardcoded URL updates in multiple places.

## 5. methodOn does not invoke the real controller

`methodOn(...)` creates a proxy to record a method invocation. For example:

```java
Link orderLink = linkTo(methodOn(OrderController.class).one(42L))
        .withSelfRel();
```

Calling `one(42L)` in the expression above does not execute the controller body or call repositories/services. It only supplies the method and arguments so Spring HATEOAS can derive the mapping.

Therefore:

- Do not place business logic inside `methodOn(...)` expressions.
- Do not rely on the return value from the controller proxy invocation to obtain a DTO.
- Passed path/query arguments must be the exact values the link should expose.
- For complex arguments or types whose URI cannot be inferred, consider building the link explicitly with `UriComponentsBuilder` or a link factory.

Example with a query parameter:

```java
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping
CollectionModel<EntityModel<OrderResponse>> all(
        @RequestParam(required = false) String status) {
    // Return collection filtered by status.
}
```

When building a link to the filtered collection, pass the target value to the proxy invocation:

```java
Link filteredOrders = linkTo(methodOn(OrderController.class).all("PAID"))
        .withRel("orders");
```

Spring HATEOAS uses the mapping and invocation arguments to build a URI matching the method signature. If you do not want a query parameter to appear in the link, pass null or use another overload/helper per the method contract; verify the generated URL in tests.

## 6. RequestContextHolder provides the current request

`WebMvcLinkBuilder` needs the current request to determine the scheme, host, port, and servlet mapping as the base for absolute links. Spring MVC stores request attributes in `RequestContextHolder` while handling a request.

You can read the current request to inspect or handle special cases:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

ServletRequestAttributes attributes =
        (ServletRequestAttributes) RequestContextHolder.currentRequestAttributes();

HttpServletRequest request = attributes.getRequest();

String contextPath = request.getContextPath();
String servletPath = request.getServletPath();
String requestUri = request.getRequestURI();
```

`currentRequestAttributes()` throws `IllegalStateException` if the current thread has no request attributes. In application code, only read the request context while handling an MVC request. Do not call it arbitrarily inside bean constructors or during application context startup.

Spring MVC manages binding and restoring request attributes along the servlet processing flow. You do not need to call `RequestContextHolder.setRequestAttributes(...)` manually in normal controllers.

## 7. RequestContextFilter and RequestContextListener

Beyond `DispatcherServlet`, Spring provides two mechanisms to expose the request context to code running in a servlet environment:

- `RequestContextFilter`: a filter that binds request attributes into `RequestContextHolder` for the scope of the filter chain.
- `RequestContextListener`: a listener that binds the request context when the servlet container creates a request and cleans it up when the request finishes.

In a standard Spring MVC application, `DispatcherServlet` already exposes the request context, so adding these two components solely for `WebMvcLinkBuilder` is usually unnecessary.

They are useful when servlet processing occurs outside `DispatcherServlet` yet still invokes APIs that depend on the request context. Only register them when genuinely needed; avoid registering duplicate mechanisms managing the same request attributes.

If code runs in an executor or application-created thread, the request context is not automatically propagated to that thread. Do not treat `RequestContextHolder` as a global data store or manually copy request attributes to background threads without managing their lifecycle.

## 8. ServletUriComponentsBuilder and URI starting points

`ServletUriComponentsBuilder` provides factories based on the current servlet request:

| Factory | Base URI |
|---|---|
| `fromCurrentContextPath()` | Scheme, host, port, and context path. |
| `fromCurrentServletMapping()` | Scheme, host, port, context path, and current servlet mapping. |
| `fromCurrentRequestUri()` | Full URI of the current request, without query string. |
| `fromCurrentRequest()` | Current request URI, including query string. |

Example:

```java
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

String contextBase = ServletUriComponentsBuilder
        .fromCurrentContextPath()
        .build()
        .toUriString();

String servletBase = ServletUriComponentsBuilder
        .fromCurrentServletMapping()
        .build()
        .toUriString();

String requestUri = ServletUriComponentsBuilder
        .fromCurrentRequestUri()
        .build()
        .toUriString();
```

Choose the factory matching the starting point you need. For example, if a controller mapping `/orders/{id}` sits beneath servlet mapping `/api/*`, `fromCurrentServletMapping()` serves as the base onto which `/orders/{id}` can be appended. If using `fromCurrentContextPath()`, you must include the `/api` servlet prefix in the appended path.

Do not duplicate context path or servlet path segments. `fromCurrentRequest()` already contains the request URI and query string; appending the full controller path again can duplicate the endpoint path. For links matching controller mappings, prefer `WebMvcLinkBuilder` to avoid managing these segments manually.

## 9. Building URIs manually when needed

In some cases, a link does not target a controller method inside the application—for example, an external system URI or a configured canonical endpoint. You can use `ServletUriComponentsBuilder` or `UriComponentsBuilder` and then wrap the result with `Link`:

```java
import org.springframework.hateoas.Link;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

Link documentLink = Link.of(
        ServletUriComponentsBuilder.fromCurrentContextPath()
                .path("/documents/{id}")
                .buildAndExpand(100L)
                .toUriString()
).withRel("document");
```

This example builds a URI from the current context path and appends `/documents/100`. If the servlet mapping has its own prefix, use `fromCurrentServletMapping()` or append the corresponding prefix. Never take the servlet mapping as the base and then append that same prefix again.

For external URIs, obtain the base URI from controlled configuration rather than using the current request host. This prevents generating links to untrusted hosts when requests pass through proxies or carry unvalidated Host headers.

## 10. Context path is not an API version or controller prefix

Three types of prefixes are frequently confused:

| Kind | Example | Where configured |
|---|---|---|
| Context path | `/shop` | Servlet container or application deployment configuration. |
| Servlet mapping | `/api/*` | `DispatcherServlet` registration. |
| Controller mapping | `/orders/{id}` | `@RequestMapping`, `@GetMapping`. |

An API version may be part of the controller mapping, such as `/v1/orders`, or implemented through another mechanism. Do not put versions into the context path merely to make the link builder include a version in URIs. Keep versioning in the API contract and controller mappings.

If the application changes its context path from root to `/shop`, the link builder reflects the new deployment prefix without editing individual links. If a controller mapping changes, the link builder reflects the new mapping once the code is updated.

## 11. Reverse proxies and forwarded headers

Applications often run behind a reverse proxy or ingress. Clients call the public address:

```text
https://api.example.com/gateway/orders/42
```

Yet the servlet container may receive an internal request:

```text
http://orders-service:8080/orders/42
```

If the application does not process forwarded headers, links generated from the request may use `http`, an internal hostname, or miss the `/gateway` prefix. Reverse proxies typically pass public details via the standard `Forwarded` header or `X-Forwarded-*` headers such as `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, and `X-Forwarded-Prefix`.

For the servlet stack, Spring Framework provides `ForwardedHeaderFilter` to translate trusted forwarded headers into request information used by the application. In Spring Boot, `server.forward-headers-strategy=framework` can be configured when framework-level handling is required; verify the setting against your Boot version and deployment environment.

Do not trust forwarded headers from arbitrary clients. Only enable processing when the application sits behind a trusted proxy that strips client-sent headers and writes accurate values. Otherwise, an attacker could spoof host, scheme, or prefix to make the application generate links to unintended addresses.

If the proxy rewrites a prefix, configure forwarded header handling accordingly and verify the proxy sends the proper `X-Forwarded-Prefix`. Do not manually prepend the prefix to links in controllers, because the filter may already apply it and cause duplicated path segments.

## 12. Impact of async and background threads

`RequestContextHolder` stores request attributes per thread. During synchronous processing in `DispatcherServlet`, the request context is available. However, when the application hands work off to an executor, scheduler, or background thread, the new thread does not automatically have request attributes.

Example of what to avoid:

```java
executor.execute(() -> {
    // Do not assume this thread has a current HttpServletRequest.
    Link link = linkTo(methodOn(OrderController.class).one(42L)).withSelfRel();
});
```

If a link is needed for an HTTP response, build it in the request-handling flow while the request context still exists. If a background task must send a link via email or store it in an event, pass a configured canonical base URI and construct the URI from explicit data rather than relying on a finished request thread.

For servlet async, Spring MVC manages dispatches across the request lifecycle; nonetheless, do not assume every thread spawned by the application has a request context. Test according to the specific async model in use.

## 13. Testing context paths with MockMvc

MockMvc can simulate a context path to verify generated links preserve the deployment prefix. For example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletContextLinkTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void selfLinkContainsApplicationContextPath() throws Exception {
        mockMvc.perform(get("/shop/orders/42")
                        .contextPath("/shop")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href",
                        endsWith("/shop/orders/42")));
    }
}
```

The example assumes the application uses the default `DispatcherServlet` mapping and a controller mapping `/orders/{id}`. The MockMvc request URI contains context path `/shop`; the servlet context path is declared accordingly via `.contextPath("/shop")`.

If the application uses servlet mapping `/api/*`, simulate request URI, context path, and servlet path consistently with the registered mapping. For instance, a request to `/shop/api/orders/42` must reflect context path `/shop`, servlet path `/api`, and remaining path `/orders/42`. MockMvc setup must match how the application registers `DispatcherServlet`.

## 14. Testing forwarded headers

If the application enables `ForwardedHeaderFilter`, test links against the public scheme/host/prefix. Example simulated request:

```java
mockMvc.perform(get("/orders/42")
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "api.example.com")
        .header("X-Forwarded-Prefix", "/gateway")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value("https://api.example.com/gateway/orders/42"));
```

This assertion only passes when the filter is registered in the MockMvc test, the controller mapping is `/orders/{id}`, and the proxy prefix is handled by the corresponding configuration. If the test does not run the filter, those headers remain ordinary request headers and do not alter the request URL.

You should also test requests without forwarded headers to ensure links remain valid in internal environments. Avoid testing with only one fixed host if the application deploys across multiple environments.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing `ServletContext` with `HttpServletRequest` | Uses deployment metadata instead of request data. | Read context path from the request when handling the current URI. |
| Manually prepending context path to link builder | Duplicate prefix like `/shop/shop/orders/42`. | Let `WebMvcLinkBuilder` handle the request context. |
| Ignoring servlet mapping | Links miss `/api` prefix or use the wrong base path. | Use MVC link builder or pick `fromCurrentServletMapping()`. |
| Calling `WebMvcLinkBuilder` outside request context | Cannot resolve the servlet request's base URI. | Build links during a request or use an explicit base URI. |
| Treating `methodOn` like a real controller call | Expects service logic to run or return a DTO. | Understand it is a proxy invocation recording mappings and parameters only. |
| Building links in a background thread | `RequestContextHolder` lacks request attributes. | Pass an explicit base URI or build links on the request thread. |
| Not handling forwarded headers | Links contain internal hosts or wrong schemes. | Configure forwarded header filter/strategy behind trusted proxies. |
| Trusting forwarded headers from arbitrary clients | Can generate links to spoofed hosts. | Only trust headers rewritten by a controlled reverse proxy. |
| Appending paths to `fromCurrentRequest()` | Duplicated endpoint paths or unwanted query strings. | Choose the exact factory for context/servlet/request URI. |
| Tests not simulating context path | Prefix bugs only appear upon deployment. | Use MockMvc `.contextPath(...)` and verify `href`. |

## 16. Workflow for building servlet-context-aware links

When integrating Spring HATEOAS with Spring MVC, follow this sequence:

1. Identify the application's `DispatcherServlet` mapping and context path.
2. Use `WebMvcLinkBuilder.linkTo(methodOn(...))` for links pointing to controllers within the application.
3. Let the framework resolve the request context instead of manually concatenating context path or servlet path.
4. Use `ServletUriComponentsBuilder` when a base URI from a specific context path, servlet mapping, or request URI is needed.
5. Ensure `RequestContextHolder` is used on the request thread; do not assume background threads carry request attributes.
6. When running behind a reverse proxy, configure forwarded headers from trusted proxies and avoid applying prefixes twice.
7. Test `href` values with context path, servlet mapping, scheme/host, and forwarded prefix representative of real environments.
8. Inspect HAL responses over HTTP to confirm links are reachable by clients.

Spring MVC provides the request context and mapping metadata so Spring HATEOAS can generate URIs tailored to the running application. By clearly distinguishing servlet context, servlet mapping, and controller mapping—and configuring forwarded headers properly—hypermedia links stay accurate across deployment environments without hardcoding prefixes in every controller.

## References

- [Spring HATEOAS – WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Spring Framework – ServletUriComponentsBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/support/ServletUriComponentsBuilder.html)
- [Spring Framework – RequestContextHolder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/context/request/RequestContextHolder.html)
- [Spring Framework – ForwardedHeaderFilter API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html)
- [Jakarta Servlet – ServletContext API](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/servletcontext)
