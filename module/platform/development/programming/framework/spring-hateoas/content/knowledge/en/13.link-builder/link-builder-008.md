# Base URI

When generating hypermedia links, Spring HATEOAS needs to know the root portion of the address reachable by clients. This root typically includes the scheme (`https`), host (`api.example.com`), port if needed, and the application's context path. The framework then appends the controller and method mappings to build the full URI for a resource.

For example, an application is published at `https://api.example.com/store`, a controller has mapping `/orders`, and a detail method has mapping `/{id}`. The link to order `42` must point to `https://api.example.com/store/orders/42`. `WebMvcLinkBuilder` can obtain base URI information from the current request and append Spring MVC mappings, so your source code does not have to manually concatenate scheme, host, port, and path.

This lesson belongs to the **Link builder** chapter in the **SPRING_HATEOAS** module, focusing on how Spring HATEOAS determines the base URI, how to handle context paths and reverse proxies, how to supply an explicit base URI when no current request exists, and how to test generated links.

After this lesson, you will be able to:

- Distinguish between base URI, origin, context path, and controller mappings.
- Understand how `WebMvcLinkBuilder` derives the base URI from the current request.
- Create links from controllers using `linkTo(...)` and `methodOn(...)`.
- Use `ServletUriComponentsBuilder` to obtain a base URL from the request or context path.
- Use `MvcUriComponentsBuilder.relativeTo(...)` when an explicit base URI is needed or when building links outside a request.
- Configure forwarded headers so links reflect the public address behind a reverse proxy.
- Test scheme, host, port, prefix, and path in generated links.

## 1. What components make up a Base URI?

An absolute URI typically has the following structure:

```text
https://api.example.com:8443/store/orders/42?view=summary
\___/   \_______________/ \___/ \___________/ \___________/
scheme        authority    base path  resource path  query
```

In this example:

| Component | Value | Meaning |
|---|---|---|
| Scheme | `https` | Protocol the client uses to connect. |
| Host | `api.example.com` | Public hostname. |
| Port | `8443` | Connection port; usually omitted when using default ports 443 or 80. |
| Context path | `/store` | Prefix under which the application is deployed. |
| Resource path | `/orders/42` | Path produced by the controller and method mappings. |
| Query | `view=summary` | Query parameters of the request, if any. |

In this lesson, **base URI** refers to the root portion a link builder uses before appending resource mappings. Depending on application configuration, this root may include the origin along with the context path and servlet mapping. It is not synonymous with the current endpoint's URL.

Distinguish these concepts clearly:

- **Origin:** scheme, host, and port, such as `https://api.example.com`.
- **Context path:** application deployment prefix, such as `/store`.
- **Controller mapping:** class-level mapping, such as `@RequestMapping("/orders")`.
- **Method mapping:** method-level mapping, such as `@GetMapping("/{id}")`.
- **Base URI:** the root used to combine with controller and method mappings.

If an application is deployed at the root context, the context path can be empty. If a gateway or reverse proxy adds a public prefix, that prefix must also be reflected in links returned to clients.

## 2. WebMvcLinkBuilder derives the base URI from the request

In Spring MVC, `WebMvcLinkBuilder` uses Spring Framework's `ServletUriComponentsBuilder` to retrieve base URI information from the current request. It then reads mapping annotations on the controller and method to build the remaining path.

Suppose clients call the application at:

```text
https://api.example.com/store/orders/42
```

Controller declaration:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> one(@PathVariable Long id) {
        return EntityModel.of(orderService.findResponseById(id));
    }
}
```

Creating the self link:

Suppose `orderResponse` has been fetched from the service and needs to be wrapped in an `EntityModel`:

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Long orderId = 42L;

Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();
```

The link is generated from the request's base URI and the `/orders/{id}` mapping. The result can be `https://api.example.com/store/orders/42`. When the controller mapping changes, the framework reads the new mapping; link-building code does not contain a separate URL string requiring manual updates.

`methodOn(...)` creates a proxy that records the method call so Spring HATEOAS can analyze the mapping and path arguments. It does not execute queries or controller business logic like a normal Java call.

## 3. How are the base URI and mappings combined?

The link creation flow can be visualized with a diagram:

```mermaid
flowchart TD
    A[Current HTTP request] --> B[Read scheme, host, port and servlet context]
    B --> C[Base URI]
    D[Controller @RequestMapping] --> E[Controller path]
    F[Method @GetMapping and @PathVariable] --> G[Method path]
    C --> H[Assemble URI]
    E --> H
    G --> H
    H --> I[Link href]
```

Mapping example:

| Source | Value |
|---|---|
| Base URI | `https://api.example.com/store` |
| Class mapping | `/orders` |
| Method mapping | `/{id}` |
| Path variable | `42` |
| Resulting URI | `https://api.example.com/store/orders/42` |

Do not manually prepend `/store` to links when the context path is already provided by the request. Similarly, do not duplicate `/orders` in a URL string when it is already defined in the controller's `@RequestMapping`. Declaring the same mapping in multiple places causes links to fall out of sync when the API is reorganized.

## 4. Obtaining the base URI with ServletUriComponentsBuilder

Spring Framework provides `ServletUriComponentsBuilder` to obtain URIs based on the Servlet request. Common factory methods have different scopes:

| Method | Information included |
|---|---|
| `fromCurrentRequest()` | Scheme, host, port, path, and query of the current request. |
| `fromCurrentRequestUri()` | Scheme, host, port, and path of the current request, excluding query. |
| `fromCurrentContextPath()` | Scheme, host, port, and context path. |
| `fromCurrentServletMapping()` | Scheme, host, port, context path, and servlet mapping. |

If you need a base URI to append a new resource path, `fromCurrentContextPath()` is usually a clean starting point:

```java
import java.net.URI;

import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

URI ordersUri = ServletUriComponentsBuilder
        .fromCurrentContextPath()
        .path("/orders")
        .build()
        .toUri();
```

For a request to `https://api.example.com/store/orders/42`, the result can be `https://api.example.com/store/orders`. Using `fromCurrentRequest()` and then appending `/orders` easily duplicates the current endpoint's path. Pick the factory method that matches the exact root you need.

In typical Spring HATEOAS code, you do not need to call `ServletUriComponentsBuilder` yourself for every link. `WebMvcLinkBuilder` already uses this mechanism. These factory methods are useful when an application needs to construct a URI for another purpose, such as a `Location` header, or when understanding where the base URI comes from.

## 5. Further refining URIs with WebMvcLinkBuilder

`WebMvcLinkBuilder` provides `toUriComponentsBuilder()` to obtain a `UriComponentsBuilder` from the URI generated using the controller mapping. You can refine the URI before converting it into a `Link` or `URI`.

```java
import java.net.URI;

import org.springframework.web.util.UriComponentsBuilder;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

UriComponentsBuilder builder = linkTo(
        methodOn(OrderController.class).one(orderId))
        .toUriComponentsBuilder();

URI uri = builder
        .queryParam("view", "summary")
        .build()
        .toUri();
```

This code starts from the controller mapping and adds the `view` query parameter. Use this when you need to append parameters without rewriting the entire URI. If a query parameter is already represented in the controller signature via `@RequestParam`, you can pass the value to `methodOn(...)` so Spring HATEOAS builds the URI from the mapping and corresponding parameters.

Do not use `toUriComponentsBuilder()` as an ad-hoc workaround for application-wide base URI configuration. This builder refines a URI already built from the current request; if you need a different base URI or have no active request, see the next section.

## 6. Providing an explicit base URI when no request exists

Some tasks generate links outside the HTTP request lifecycle, such as:

- Batch jobs preparing emails or reports containing links to resources.
- Event listeners producing messages containing URLs for clients.
- Background jobs generating data exported to external systems.
- Applications needing to add a public prefix like `/v2`, `/store`, or `/en` to mappings.

In these cases, `WebMvcLinkBuilder` has no current request from which to read scheme, host, and context path. The current `WebMvcLinkBuilder` API does not provide a direct `linkTo(..., baseUri)` overload. Spring Framework offers `MvcUriComponentsBuilder.relativeTo(...)` to build URIs from controller mappings using an application-supplied base URL.

Example configuring a public base URI:

```java
import java.net.URI;

import org.springframework.hateoas.Link;
import org.springframework.web.servlet.mvc.method.annotation.MvcUriComponentsBuilder;
import org.springframework.web.util.UriComponentsBuilder;

import static org.springframework.web.servlet.mvc.method.annotation.MvcUriComponentsBuilder.on;

URI uri = MvcUriComponentsBuilder
        .relativeTo(UriComponentsBuilder.fromUriString("https://api.example.com/store"))
        .withMethodCall(on(OrderController.class).one(42L))
        .build()
        .toUri();

Link self = Link.of(uri).withSelfRel();
```

For a controller with class mapping `/orders` and method mapping `/{id}`, the URI is constructed from the configured base plus the mapping and ID `42`. `MvcUriComponentsBuilder` belongs to Spring Framework, not a Spring HATEOAS-specific API; the resulting `URI` is wrapped into a `Link` to add to a representation model.

The base URI should be read from environment-specific configuration, such as `https://api.example.com/store` in production and `http://localhost:8080` locally. Never hardcode a production hostname inside a shared assembler.

If you only need to build a static URI from a base URI and centrally managed paths, you can use `UriComponentsBuilder` directly:

```java
String publicBaseUri = "https://api.example.com/store";
Long orderId = 42L;

URI uri = UriComponentsBuilder
        .fromUriString(publicBaseUri)
        .pathSegment("orders", "{id}")
        .buildAndExpand(orderId)
        .toUri();

Link self = Link.of(uri).withSelfRel();
```

With this approach, the application is responsible for keeping paths synchronized with the controller. If you want to follow mapping annotations automatically, `MvcUriComponentsBuilder` is a better fit.

## 7. Distinguishing base URI from context path and servlet path

An application can be deployed under different path structures:

| Configuration | Example | Effect on links |
|---|---|---|
| Root context | `/orders/42` | No context prefix. |
| Context path | `/store/orders/42` | Links must retain `/store`. |
| Servlet mapping | `/gateway/orders/42` | Links may need the servlet mapping prefix. |
| Public gateway prefix | `/platform/orders/42` | Links must reflect the prefix visible to external clients. |
| Locale prefix | `/en/orders/42` | Needs the locale added if the gateway or routing strips the prefix before reaching the controller. |

For instance, a Spring Boot configuration might set a context path:

```yaml
server:
  servlet:
    context-path: /store
```

The controller can still declare `@RequestMapping("/orders")`. When clients access the app through the context path, links built from the request must include `/store` before the controller mapping.

If a gateway exposes the application at `/platform/store` while forwarding internal requests to `/store`, the server may only see `/store/orders/42` while the client requested `/platform/store/orders/42`. In that case, the proxy must supply the public forwarded prefix `/platform/store`, and the application must process that header properly.

Do not confuse `server.servlet.context-path` with `@RequestMapping`. The former is an application deployment configuration; the latter is the controller's route contract. They are combined into the full URI when building links.

## 8. Generating accurate links behind a reverse proxy

When an application runs behind a reverse proxy or load balancer, internal requests can differ from the requests clients send to the public address.

Example:

```text
Client -> https://api.example.com/platform/store/orders/42
Proxy  -> http://orders-service:8080/store/orders/42
```

If the application only sees the internal details, the self link may be built as `http://orders-service:8080/store/orders/42`. External clients cannot reach that internal hostname. The proxy can pass the original request details via headers:

| Header | Information |
|---|---|
| `Forwarded` | Standard RFC 7239 header containing proxy metadata such as `proto` and `host`. |
| `X-Forwarded-Proto` | Original scheme, e.g. `https`. |
| `X-Forwarded-Host` | Public host, e.g. `api.example.com`. |
| `X-Forwarded-Port` | Public port if different from default. |
| `X-Forwarded-Prefix` | Public path prefix replacing the internal prefix stripped by the proxy. |

Spring HATEOAS relies on Spring Framework's request information to construct the base URI. For forwarded headers to take effect, enable forwarded header handling appropriate for your web stack and Spring version.

In Spring MVC, you can register a `ForwardedHeaderFilter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.filter.ForwardedHeaderFilter;

@Configuration
class ForwardedHeaderConfiguration {

    @Bean
    ForwardedHeaderFilter forwardedHeaderFilter() {
        return new ForwardedHeaderFilter();
    }
}
```

In Spring Boot, you can also configure the forwarded header strategy via properties for your Boot version. In Spring Boot 3.x, the commonly used property is:

```yaml
server:
  forward-headers-strategy: framework
```

In Spring Boot 4.x, settings are grouped under `server.request.header.forwarded`. If the proxy sends `X-Forwarded-Prefix`, enable prefix support using this version's configuration:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true
```

Property names differ across Spring Boot generations; use the configuration matching your project's version. If your web server supports native forwarded header handling, you can choose the native mechanism per server documentation instead of registering a framework filter. Pick only one mechanism appropriate for your infrastructure to avoid duplicate processing.

When the proxy sends `X-Forwarded-Proto: https`, `X-Forwarded-Host: api.example.com`, and `X-Forwarded-Prefix: /platform/store`, a properly configured application can build public links such as:

```text
https://api.example.com/platform/store/orders/42
```

### Trust boundary for forwarded headers

Forwarded headers can alter the scheme, host, and prefix used to construct URIs. Therefore, only trust headers set by trusted proxies. Edge proxies must strip any client-supplied forwarded headers and rewrite accurate values before forwarding requests to the application. If clients can control `X-Forwarded-Host`, they can cause the server to generate links with unintended hostnames.

Never enable forwarded header processing indiscriminately when an application can receive requests directly from the Internet. Configure proxies, trusted proxy lists, and header filtering appropriate for your deployment architecture.

## 9. Testing the base URI

Link tests should verify both mappings and base URIs. With MockMvc, you can send a request with a Host header to verify the host used in links:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderBaseUriTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void selfLinkUsesRequestHostAndControllerMapping() throws Exception {
        mockMvc.perform(get("/orders/42")
                        .header("Host", "api.example.test")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href",
                        containsString("api.example.test/orders/42")));
    }
}
```

This example assumes the controller is deployed at the root context and order `42` exists. If the application uses a context path or public prefix, assert that prefix in the href as well.

For forwarded header configurations, add integration tests that include the corresponding filter or web server setup. You can send `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, and `X-Forwarded-Prefix` headers and confirm that the self link contains the public address. Such tests help catch internal-link regressions after proxy or gateway changes.

Cases worth testing:

- Application running at the root context.
- Application running with `server.servlet.context-path`.
- Controller mapping changes while links still follow annotations.
- Scheme, host, and port match the request or configured proxy.
- Prefixes added by a gateway are preserved in links.
- Background tasks use an explicitly configured base URI without depending on a request context.
- Untrusted Host or forwarded headers cannot arbitrarily alter public URLs.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Hardcoding scheme, host, and port in assemblers | Links break when running in different environments. | Use `WebMvcLinkBuilder` inside requests or an environment-configured base URI. |
| Manually concatenating the context path when the request already provides it | URL has a duplicated prefix. | Let the builder obtain the base from the request or define the base URI clearly before appending mappings. |
| Using `fromCurrentRequest()` as a base and appending controller paths again | The current endpoint path gets duplicated. | Use `fromCurrentContextPath()` or `WebMvcLinkBuilder` as needed. |
| Assuming WebMvcLinkBuilder has an overload taking a base URI directly | Calling a non-existent API in current versions. | Use `MvcUriComponentsBuilder.relativeTo(...)` when an explicit base is required. |
| Not processing forwarded headers behind a proxy | Links contain internal hostnames, schemes, or missing prefixes. | Configure a forwarded header strategy/filter and trusted proxies. |
| Trusting all forwarded headers from clients | Risk of generating links with spoofed Host headers. | Edge proxies must strip external headers and rewrite trusted ones. |
| Building background links without a request context | No base info available to construct absolute URIs. | Use `MvcUriComponentsBuilder` with a configured base URI. |
| Not testing host, context path, and prefixes | Links work locally but break in production. | Add integration tests for each deployment topology. |

## 11. Workflow for choosing and configuring a base URI

When building links for a Spring HATEOAS API, follow these steps:

1. Identify the public address clients use, including scheme, host, port, and prefix.
2. Identify the application's context path and servlet mapping.
3. Identify the controller mapping and method mapping to append to the base URI.
4. Inside an HTTP request, use `WebMvcLinkBuilder.linkTo(methodOn(...))` so the framework derives the base from the request.
5. Outside a request or when a custom base is needed, pass a `UriComponentsBuilder` to `MvcUriComponentsBuilder.relativeTo(...)`.
6. When running behind a proxy, configure forwarded headers per your Spring version and only trust headers rewritten by trusted proxies.
7. Test hrefs with the actual host, scheme, context path, and prefix of your deployment environment.

The base URI determines the root of hypermedia links. When that root comes from the request or trusted configuration and resource paths are derived from controller mappings, an application can change hosts, context paths, and deployment topologies without scattering fixed URLs across the codebase.

## References

- [Spring HATEOAS – Reference documentation, Server-side support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Spring Framework – URI links](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-uri-building.html)
- [Spring Boot – Running behind a front-end proxy server](https://docs.spring.io/spring-boot/how-to/webserver.html)
