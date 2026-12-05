# Link builder and proxies

## Objectives

After this lesson, you will be able to use Spring HATEOAS's link builder to generate hrefs from controller mappings and the current request, explain why links can have the wrong host or scheme when running behind a reverse proxy, configure forwarded header handling in Spring MVC or WebFlux, and test links against the public address clients actually use.

## 1. What problem does the link builder solve?

A REST application needs to publish links to resources and related operations. If URLs are manually concatenated as strings, the source code becomes coupled to the path structure:

```java
String href = "/orders/" + order.getId();
```

This easily breaks when mappings change, when a controller has a context path, or when an endpoint uses query parameters. It also fails to reflect the host and scheme of the current request.

Spring HATEOAS provides link builders to generate links from Spring MVC or WebFlux mappings. For Spring MVC, the commonly used API is `WebMvcLinkBuilder`, particularly two methods:

- `methodOn(...)` creates a reference to a controller method so Spring HATEOAS can read its mapping and arguments.
- `linkTo(...)` creates a link builder from that mapping and the current request context.

Example:

```java
Link self = linkTo(methodOn(OrderController.class)
        .getOrder(order.getId()))
        .withSelfRel();
```

The href is built from the mapping of `getOrder` together with the order ID. When the mapping changes, the link builder uses the new mapping once the application is rebuilt and redeployed.

## 2. Creating links from controller mappings

Suppose a controller has class-level and method-level mappings:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<Order> getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @GetMapping
    public CollectionModel<EntityModel<Order>> getOrders() {
        return assembler.toCollectionModel(orderService.findAll());
    }
}
```

The assembler creates the corresponding links:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        Link self = linkTo(methodOn(OrderController.class)
                .getOrder(order.getId()))
                .withSelfRel();

        Link collection = linkTo(methodOn(OrderController.class)
                .getOrders())
                .withRel(IanaLinkRelations.COLLECTION);

        return EntityModel.of(order, self, collection);
    }
}
```

Key imports:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

In this example, `self` points to a single order, while `collection` points to the list of orders. Links are generated from controller mappings rather than hardcoded URL strings.

The `methodOn(...)` call is a method-referencing mechanism for link construction; it does not execute an HTTP request and does not run the endpoint's business logic as a client call would.

## 3. Link builders use the request context

When generating an absolute href, Spring HATEOAS needs the scheme, host, port, and context path of the request. In Servlet applications, the link builder relies on current request information to construct the URI.

For example, a client calls:

```http
GET https://api.example.com/orders/42
```

The response might contain:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    }
  }
}
```

This ensures links are advertised using the address the client used to access the API. When the application runs directly, the request already carries the public host and scheme. When the application runs behind a reverse proxy, the request received by the application may differ from the original client request.

## 4. Why can a reverse proxy produce wrong hrefs?

In production environments, deployment architectures typically place a proxy or load balancer in front of the application:

```mermaid
flowchart LR
    C[Client] -->|HTTPS api.example.com| P[Reverse proxy]
    P -->|HTTP service:8080| A[Spring application]
    A -->|Build links from request| L[Spring HATEOAS]
    L -->|href in response| P
    P -->|Response to client| C
```

A client may connect over HTTPS using a public host:

```text
https://api.example.com/orders/42
```

While the proxy forwards to the application over HTTP with an internal host:

```text
http://orders-service:8080/orders/42
```

If Spring only sees the internal request, the link builder may generate an href like:

```text
http://orders-service:8080/orders/42
```

External clients cannot reach this address. Common consequences include:

- Links have an `http` scheme even though the client used `https`.
- Hrefs contain internal hostnames or ports.
- Links lack a public context path if the proxy adds or strips a prefix before forwarding.
- Clients get redirected to a backend address or fail when following the link.

This is not a bug in `linkTo` itself. The link builder uses the request context provided by Spring; if the request context does not reflect the public address, generated hrefs can also be wrong.

## 5. Forwarded headers carry public metadata

Reverse proxies can transmit metadata about the original request via forwarded headers. Two common groups are:

**Standard `Forwarded` header:**

```http
Forwarded: proto=https;host=api.example.com
```

**`X-Forwarded-*` headers:**

```http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Port: 443
X-Forwarded-Prefix: /gateway
```

These values inform the application of the scheme, host, port, and potentially the public prefix used by the client. Which specific headers are sent depends on the reverse proxy configuration and deployment platform. Not every system sends all headers.

When configured to process forwarded headers, Spring can adjust the request context so URI-building components—including Spring HATEOAS—see external metadata rather than internal connection details.

If a proxy exposes the API at `https://api.example.com/gateway` and forwards requests to the application at `http://orders-service:8080`, prefix information must also be forwarded and processed if hrefs need to include `/gateway`.

## 6. Configuring forwarded header handling in Spring MVC

In Servlet applications, Spring Framework provides `ForwardedHeaderFilter`. This filter processes headers such as `Forwarded` and `X-Forwarded-*` and adjusts the request information seen by the application.

In Spring Boot applications, you can configure the forwarded header strategy through server configuration properties. For example, in YAML:

```yaml
server:
  forward-headers-strategy: framework
```

The `framework` strategy tells Spring Framework to handle forwarded headers. Depending on your Spring Boot version, servlet container, and deployment environment, options may exist to let the container handle them natively or disable processing. Check the documentation for your version and ensure only one layer is responsible for processing those headers.

If configuring Spring MVC manually without relying on Boot auto-configuration, register `ForwardedHeaderFilter` in the filter chain ahead of filters or components that rely on the adjusted URL. Avoid registering duplicate filters if Boot or the container already configures forwarded header handling.

Once configured, assemblers can continue using the link builder as usual:

```java
Link self = linkTo(methodOn(OrderController.class)
        .getOrder(order.getId()))
        .withSelfRel();
```

There is no need to concatenate the public host onto each link. The link builder uses the processed request context to generate an appropriate href.

## 7. Configuration in Spring WebFlux

WebFlux applications have their own forwarded header handling mechanism via `ForwardedHeaderTransformer`. When using Spring Boot WebFlux, server configuration and auto-configuration can register the appropriate transformer based on the forwarded headers strategy.

When creating links, choose the link builder API matching your application stack:

- Spring MVC uses `WebMvcLinkBuilder`.
- Spring WebFlux uses `WebFluxLinkBuilder` and the corresponding asynchronous handling.

Do not use `WebMvcLinkBuilder` in a WebFlux application just because the API names look similar. Both stacks must be configured so base URIs reflect the scheme, host, and prefix exposed by the proxy.

## 8. Trust boundary for forwarded headers

Forwarded headers can affect the host and scheme in hrefs. Therefore, only trust values set by a trusted reverse proxy.

If an application directly accepts client-supplied headers and uses them to build absolute hrefs, an attacker could supply a spoofed host. Responses could then contain links pointing to an unintended domain. These links can cause confusion, create phishing risks, or affect URL-based workflows.

At the network edge, the reverse proxy must:

1. Strip or overwrite forwarded headers sent by external clients.
2. Set `Forwarded` or `X-Forwarded-*` values itself based on the actual incoming request.
3. Only allow the application to receive traffic from trusted proxies if required by the architecture.
4. Align scheme, host, port, and prefix handling with the application configuration.

`ForwardedHeaderFilter` and `ForwardedHeaderTransformer` process headers; they do not inherently verify that the sender of a header is a trusted proxy. Enforcing the trust boundary must be done in network and proxy configuration.

## 9. Testing links behind a proxy

A unit test that only invokes an assembler may not fully simulate the request context and forwarded headers. Add integration tests running through the filter chain to verify the final hrefs in responses.

Example with MockMvc when the application has registered `ForwardedHeaderFilter`:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .header("Forwarded", "proto=https;host=api.example.com")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value("https://api.example.com/orders/" + orderId));
```

The expected result is an href using the public scheme and host. If the application is published under a prefix, also test the prefix header matching your proxy configuration and verify that the link includes the exact prefix.

Keep in mind that this test only verifies how the application processes headers when the filter is active in the test. It does not replace testing the actual reverse proxy configuration. In staging or production environments, verify that the proxy sends the right headers and strips spoofed headers supplied by clients.

Scenarios worth testing:

- Direct requests in development produce links matching the development host and port.
- Requests through a proxy produce absolute hrefs with HTTPS and the public hostname.
- Context paths or forwarded prefixes are preserved properly if the application is published under a prefix.
- Invalid or untrusted headers cannot control the public host in links.
- `self`, collection, and action links all share the same accurate base URI.

## 10. Common Configuration Mistakes

**Not enabling forwarded header processing.** The link builder sees the internal host and scheme, leaving hrefs unreachable by external clients.

**Proxy not overwriting incoming headers.** Clients can spoof `Forwarded` or `X-Forwarded-Host`. Proxies must strip and rewrite these values.

**Missing forwarded prefix.** If a proxy publishes the API under `/gateway` while the application neither receives nor processes the prefix, links may drop the public path segment.

**Duplicate processing configuration.** If the proxy, container, and Spring each modify forwarded headers inconsistently, scheme, host, or prefix can be duplicated or corrupted.

**Hardcoding the host in assemblers.** Fixed addresses work in one environment and break in others. Let the link builder rely on a properly configured request context.

**Testing URLs only on localhost.** Links may work when called directly yet break behind an ingress, load balancer, or API gateway. Test through the full deployment path.

## 11. Implementation Principles

- Use `linkTo(methodOn(...))` for endpoints managed by controllers.
- Keep link-building logic inside assemblers when multiple responses share a representation.
- Configure forwarded headers according to your MVC or WebFlux stack and Spring version.
- Only trust forwarded headers from managed, trusted proxies.
- Include public scheme, host, and prefix in integration tests.
- Never hardcode internal URLs or single-environment URLs in link-building code.

## Conclusion

Spring HATEOAS builds links from controller mappings and the request context. When an application runs behind a reverse proxy, internal requests may carry HTTP and a backend hostname even though clients connect over HTTPS and a public hostname. Configuring `Forwarded` or `X-Forwarded-*` processing in Spring MVC/WebFlux allows the request context to reflect the public address so link builders generate accurate hrefs. Configure proxies to overwrite client headers, trust only reliable forwarding sources, and test links across the full deployment path.
