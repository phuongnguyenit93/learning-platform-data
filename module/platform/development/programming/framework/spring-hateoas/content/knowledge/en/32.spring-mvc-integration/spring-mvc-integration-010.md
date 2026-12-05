# Related MVC Configuration

Spring HATEOAS creates representation models and links, while Spring MVC receives HTTP requests, selects controllers, manages the request context, and serializes responses. Consequently, an API with valid links inside Java objects can still return malformed JSON or URIs with the wrong host if the MVC layer is not configured properly.

When integrating Spring HATEOAS with Spring MVC, you need to understand four areas of configuration: enabling hypermedia support, configuring message converters and content negotiation, building links based on the current request, and handling proxy information when the application runs behind a load balancer or reverse proxy. Proper configuration ensures `EntityModel`, `CollectionModel`, and `PagedModel` serialize in the selected media type while producing links with the host, scheme, and context path that external clients actually access.

## Role of Spring MVC in a HATEOAS API

A request passes through the following primary components:

```text
HTTP request
    |
    v
Servlet filters
    |
    v
DispatcherServlet
    |
    v
Controller mapping + argument binding
    |
    v
Controller / service / assembler
    |
    v
RepresentationModel (EntityModel, CollectionModel, ...)
    |
    v
HttpMessageConverter + Jackson hypermedia module
    |
    v
HAL / HAL-FORMS response
```

The MVC-related components carry distinct responsibilities:

| Component | Role in HATEOAS integration |
| --- | --- |
| `DispatcherServlet` | Routes requests to controllers and handles responses. |
| `@RequestMapping`, `@GetMapping`, `@PathVariable`, `@RequestParam` | Declares URIs, HTTP methods, and how request data is bound. |
| `WebMvcLinkBuilder` | Reads controller mappings and request context to build link URIs. |
| `HttpMessageConverter` | Selects how to read/write bodies according to media type. |
| Jackson hypermedia module | Serializes representation models into HAL or another enabled hypermedia format. |
| Servlet filter | Processes request details before controllers and link builders use them. |

Verify the entire path from incoming request to final JSON. An assembler producing the right `Link` does not prove the message converter will serialize links and embedded resources as HAL.

## Configuration with Spring Boot

In a Spring Boot application using Spring MVC, the standard approach is to add the HATEOAS starter compatible with your Boot version. Boot provides auto-configuration for Spring HATEOAS, registering required beans such as link discoverers and a mapper configured to serialize representation models.

With standard Boot configuration, you do not need to add `@EnableHypermediaSupport`. Boot also configures a default behavior where requests accepting `application/json` can receive HAL JSON. If you want clients to explicitly send `Accept: application/hal+json`, you can disable this default behavior:

```yaml
spring:
  hateoas:
    use-hal-as-default-json-media-type: false
```

After disabling it, the application must configure appropriate hypermedia media types so endpoints return the exact format requested by clients. Test both `Accept: application/hal+json` and `Accept: application/json`, because content negotiation behavior directly impacts the API contract.

### Avoid re-enabling manual configuration unnecessarily

Spring Boot auto-configuration already prepares the mapper and hypermedia support components. If you add `@EnableHypermediaSupport` to take manual control, Boot hands configuration control over to that annotation, and some `JsonMapper` customizations provided by Boot will no longer be applied as before.

Therefore, before adding the annotation, verify a clear reason for manual configuration—for example, the application does not use Boot auto-configuration or needs to pick a specific web stack/media type. Do not enable multiple configurations simultaneously just to "make sure HAL works", as doing so can create duplicate converters or mappers.

## Manual configuration with Spring MVC

In a Spring Framework application without Boot auto-configuration, Spring MVC and hypermedia support can be enabled via Java configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.hateoas.support.WebStack;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

@Configuration
@EnableWebMvc
@EnableHypermediaSupport(
    type = HypermediaType.HAL,
    stacks = WebStack.WEBMVC
)
class WebConfiguration {
}
```

`@EnableWebMvc` enables Spring MVC infrastructure in a pure Java-configuration application. `@EnableHypermediaSupport` registers the infrastructure needed to serialize representation models as HAL. `stacks = WebStack.WEBMVC` restricts the configuration to Servlet MVC.

If using multiple hypermedia formats, select the `HypermediaType` values supported by your Spring HATEOAS version. Do not assume enum names or supported media type lists are identical across all versions; check the API matching your project's dependencies.

### When both Spring MVC and WebFlux are on the classpath

An MVC application may use WebFlux's `WebClient` to call external services. In that case, having WebFlux on the classpath does not mean server controllers run on WebFlux. When enabling `@EnableHypermediaSupport`, specify `WebStack.WEBMVC` when you intend to configure hypermedia for Servlet MVC.

`spring-boot-starter-hateoas` targets Spring MVC. A server application running WebFlux must configure dependencies and link builders for WebFlux; do not mix the two stacks arbitrarily. `WebMvcLinkBuilder` is for MVC, whereas WebFlux has `WebFluxLinkBuilder`.

## Content negotiation and media types

Spring MVC selects representations based on the request—especially the `Accept` header—and the media types supported by endpoints and converters.

Example client requesting HAL:

```http
GET /api/orders/ord-1042 HTTP/1.1
Accept: application/hal+json
```

The response may contain `_links` and `_embedded`:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "ord-1042",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042"
    }
  }
}
```

If an endpoint needs to restrict the format explicitly, declare `produces`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    @GetMapping(
        path = "/api/orders/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return orderAssembler.toModel(orderService.getRequired(id));
    }
}
```

The example assumes the controller already has `orderAssembler` and `orderService` injected. When `produces` is declared, clients must send a compatible `Accept` header; if the API aims to support multiple representations, configure and test the corresponding list of media types.

### Distinguishing application/json and application/hal+json

`application/json` identifies JSON in general. `application/hal+json` identifies the HAL structure with conventions for links and embedded resources. A JSON object with a field named `_links` does not automatically become valid HAL if the structure and media type do not match.

In the default Spring Boot configuration, `application/json` may be mapped to HAL JSON. If that behavior is disabled, ensure clients explicitly request the HAL media type. Avoid having an endpoint return HAL to a client requesting plain JSON without a documented compatibility convention.

## Message converters and Jackson

Spring MVC uses `HttpMessageConverter` to convert Java objects into response bodies. For HAL, the converter must use the Jackson module and hypermedia configuration to serialize `EntityModel`, `CollectionModel`, `PagedModel`, and links.

In a Boot configuration, let auto-configuration manage the mapper whenever possible. If Jackson customization is needed, use the builder/customizer mechanism supported by your Boot version to preserve registered Spring HATEOAS modules.

Do not create a standalone `new ObjectMapper()` and use it to serialize `EntityModel` in a controller or service:

```java
// Do not use a standalone mapper like this for HAL:
ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(entityModel);
```

A new mapper lacks the hypermedia modules and configuration prepared by Spring MVC. The result may differ from the response produced by `HttpMessageConverter` or lose the expected HAL structure.

If you must register a custom converter, make sure it still uses a mapper with all Spring HATEOAS modules and does not take precedence ahead of the HAL converter in a way that breaks content negotiation. Only add a converter after confirming the default converters cannot meet a specific requirement.

## How controller mappings affect links

`WebMvcLinkBuilder` relies on Spring MVC mappings to build URIs. Declare mappings clearly and use explicit annotations for path/query parameters:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable("id") UUID id) {
        return orderAssembler.toModel(orderService.getRequired(id));
    }
}
```

The assembler can build the self link from the method mapping:

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(OrderController.class).one(order.getId()))
    .withSelfRel();
```

`methodOn(...)` creates a proxy to record the method invocation and parameters needed for the mapping. It does not execute the controller method or service. `@PathVariable` supplies the value for building the path segment; query parameters are handled according to mapping metadata and URI template rules.

Naming path variables explicitly keeps mappings stable when Java parameter names are refactored. Similarly, use `@RequestParam(name = "status")` for public query parameters. Do not hardcode the same route across controllers, assemblers, and services because a single mapping change can cause links to drift out of sync.

## Base URI and request context

`WebMvcLinkBuilder` uses `ServletUriComponentsBuilder` to obtain base URI information from the current request, then appends the controller mapping. The base URI can include:

- Scheme: `http` or `https`.
- Host: the domain name used by the request.
- Port: the public port.
- Context path or application prefix.
- Servlet path and controller mapping.

For example, suppose an application runs internally at `http://localhost:8080`, while external clients access it through `https://api.example.com/shop`. If MVC only sees the internal request, generated links could mistakenly point to `http://localhost:8080/api/orders/...`. When forwarded headers are handled properly, links use the public address `https://api.example.com/shop/api/orders/...`.

In controller code handling a request, prefer `WebMvcLinkBuilder` over manually concatenating scheme, host, port, or context path. When building links outside a request context—such as in a batch job or message consumer—do not assume `ServletUriComponentsBuilder` has a current request; use an explicitly configured public base URI and construct `Link` instances from that URI.

## Handling forwarded headers behind a proxy

A reverse proxy or load balancer may terminate TLS, change host/port, or strip a path prefix before forwarding requests to the application. The proxy may send headers such as:

```http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Port: 443
X-Forwarded-Prefix: /shop
```

Spring HATEOAS relies on Spring Framework's request URI to build links. If the application does not process forwarded headers, links may contain internal hosts, an `http` scheme, or lack the public prefix.

### Spring Boot 4.x configuration

In current Spring Boot 4.x, forwarded header handling can be enabled via server configuration:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
        use-prefix: true
```

`strategy: framework` enables Spring Framework's forwarded header support. `use-prefix: true` enables processing `X-Forwarded-Prefix` when the proxy uses this header to indicate a path prefix was stripped before reaching the application.

### Spring Boot 3.x configuration

In Spring Boot 3.x versions, the commonly used property is:

```yaml
server:
  forward-headers-strategy: framework
```

Forwarded-header property names changed across Boot generations. Use the configuration belonging to your project's actual Boot version; do not copy both configurations into one application simultaneously.

### Spring Framework MVC configuration without Boot

In a Servlet MVC application without Boot auto-configuration, `ForwardedHeaderFilter` must be registered with the Servlet container. If the project uses `AbstractAnnotationConfigDispatcherServletInitializer`, you can add the filter to the initializer's filter list:

```java
import jakarta.servlet.Filter;
import org.springframework.web.filter.ForwardedHeaderFilter;

@Override
protected Filter[] getServletFilters() {
    return new Filter[] { new ForwardedHeaderFilter() };
}
```

This is an override inside a subclass of `AbstractAnnotationConfigDispatcherServletInitializer`; the initializer class still needs to implement the methods configuring the application's root context, servlet context, and servlet mappings. An equivalent filter can also be registered in `web.xml`. The filter must run before downstream components read the request so controllers and link builders see the adjusted scheme/host/prefix. If using Spring Boot with a configured forwarded strategy, do not arbitrarily register a second filter.

## Security of forwarded headers

Forwarded headers can alter the host, scheme, port, and prefix the application uses to build links. If the application trusts any value sent by a client, an attacker can spoof the host or scheme to produce malicious links in responses.

Only process forwarded headers when requests arrive through a trusted proxy. The proxy at the trust boundary must strip or overwrite both `Forwarded` and `X-Forwarded-*` headers sent by external clients, and then add its own accurate values. Configure the application to accept this information only from controlled proxies.

Do not blindly enable forwarded-header handling in environments where the application receives requests directly from the Internet. If no trusted proxy exists, keep a processing mode suited to the environment and do not trust these headers.

## Context path, servlet path, and prefix

An application may be deployed under a context path such as `/orders-app`, or sit behind a proxy exposing a `/shop` prefix. These values come from different sources:

| Value | Source | Example |
| --- | --- | --- |
| Context path | Servlet container / application configuration | `/orders-app` |
| Servlet path | DispatcherServlet mapping | `/mvc` |
| Forwarded prefix | Proxy reporting a stripped public prefix | `/shop` |
| Controller mapping | `@RequestMapping` in code | `/api/orders` |

The final link must reflect the exact path external clients can call. Do not manually add a prefix to controller mappings if the proxy or servlet container already applies that prefix to the request; doing so can produce duplicated paths like `/shop/shop/api/orders`.

## CORS and hypermedia links

CORS determines whether a browser is allowed to read responses or send certain cross-origin requests. CORS does not generate links and does not modify `href` values in HAL.

If browser clients run on a different origin, CORS can be configured with `WebMvcConfigurer`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class CorsConfiguration implements WebMvcConfigurer {

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://client.example.com")
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders("Accept", "Content-Type", "Authorization");
    }
}
```

Adjust origins and methods to match actual clients. If the API uses HTTP `Link` or `Location` headers and browsers need to read them, configure `exposedHeaders` accordingly. Links inside the JSON body do not need separate CORS header exposure, though requests following those links must still comply with the target endpoint's CORS rules.

## Testing MVC and HAL configuration

Tests should verify media types, HAL structure, and request-derived URIs. Do not only verify that an assembler returns an object containing links; verify the response after passing through Spring MVC message converters.

### Testing content negotiation

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists());
```

This test confirms MVC selects the hypermedia converter and returns a HAL structure with a self link.

### Testing URIs behind a reverse proxy

When the test registers `ForwardedHeaderFilter`, you can send forwarded headers:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "api.example.com")
        .header("X-Forwarded-Port", "443")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(org.hamcrest.Matchers.startsWith(
            "https://api.example.com/")));
```

If the proxy uses `X-Forwarded-Prefix`, verify that the link includes the prefix exactly once. This test is meaningful only when the forwarded-headers filter or strategy is genuinely enabled in the test context.

### Cases to include in the test suite

- `Accept: application/hal+json` returns HAL with a compatible `Content-Type`.
- `Accept: application/json` follows the configured default HAL or plain JSON policy.
- The `self` link reflects the context path and controller mapping.
- Links do not contain internal hosts when running behind a proxy.
- HTTPS scheme, host, port, and forwarded prefix are processed accurately.
- Query parameters and path variables are properly encoded in links.
- Endpoints that do not support the requested media type return an appropriate content negotiation error.
- No forwarded header from an untrusted source is used to construct an arbitrary host.

## Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding `@EnableHypermediaSupport` when Boot already auto-configures | May alter Boot's mapper customizations or create duplicate config. | Use default auto-configuration; enable manually only when explicit control is needed. |
| Using `@EnableWebMvc` in a Boot app unintentionally | Disables parts of Boot's MVC auto-configuration. | Use only in pure Spring MVC configuration or when intentionally replacing auto-config. |
| Creating a custom `ObjectMapper` without HATEOAS modules | `EntityModel` may serialize without proper HAL structure. | Use the mapper/converter configured by Boot or Spring HATEOAS. |
| Custom Jackson converter ordered before the HAL converter | Content negotiation may return JSON lacking standard `_links`. | Preserve hypermedia modules and verify converter ordering. |
| Ignoring forwarded headers behind a proxy | Links contain `http`, internal host, or miss prefix. | Configure forwarded strategy/filter suited to Boot and the proxy. |
| Trusting forwarded headers from any client | Attackers can forge host/scheme in generated links. | Trust only controlled proxies; proxies must strip/overwrite external headers. |
| Concatenating host or context path as strings | Links break when changing domain, port, context path, or proxy. | Use `WebMvcLinkBuilder` inside the request context. |
| Using WebMvcLinkBuilder in background tasks without a request | No request context available to derive the base URI. | Use an explicitly configured public base URI. |
| Confusing CORS with link generation | CORS is enabled yet `href` remains wrong or unreachable. | Inspect CORS and URI generation as two separate configurations. |

## Key takeaways

- Spring MVC handles mappings, request context, content negotiation, and representation model serialization.
- Spring Boot normally auto-configures Spring HATEOAS; do not add `@EnableHypermediaSupport` unless manual control is required.
- In pure Spring MVC, enable `@EnableHypermediaSupport(type = HypermediaType.HAL, stacks = WebStack.WEBMVC)` alongside appropriate MVC configuration.
- `HttpMessageConverter` and Jackson hypermedia modules determine how `EntityModel`/`CollectionModel` serialize to HAL.
- Use `Accept: application/hal+json` to explicitly request HAL; understand the application's `application/json` mapping policy.
- `WebMvcLinkBuilder` derives the base URI from the current request and controller mapping; use `methodOn(...)` to reference methods.
- Process forwarded headers so links reflect public scheme, host, port, and prefix behind a proxy.
- Trust only forwarded headers generated by trusted proxies; block forged headers from external clients.
- Avoid manually concatenating hosts/paths or creating new mappers/converters lacking HATEOAS modules.
- Test HAL responses after MVC serialization, content negotiation, context path, and forwarded headers using MockMvc.

## References

- [Spring HATEOAS Reference Documentation – Configuration](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#configuration)
- [Spring HATEOAS Reference Documentation – Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc.link-builder)
- [Spring HATEOAS Reference Documentation – Forwarded header handling](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.forwarded-headers)
- [Spring HATEOAS API – EnableHypermediaSupport](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/EnableHypermediaSupport.html)
- [Spring Boot Reference – Spring HATEOAS](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)
- [Spring Boot Reference – Forwarded headers](https://docs.spring.io/spring-boot/how-to/webserver.html)
- [Spring Framework Reference – ForwardedHeaderFilter](https://docs.spring.io/spring/reference/web/webmvc/filters.html)
