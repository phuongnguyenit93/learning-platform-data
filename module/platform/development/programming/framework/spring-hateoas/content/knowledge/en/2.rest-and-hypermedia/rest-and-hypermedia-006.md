# Layered System

> A client application calls an API through a public domain name. The request may pass through a CDN, reverse proxy, and API gateway before reaching the Spring application. The application still returns the same resource and hypermedia links, even though the client does not need to know how many intermediary components handled the request. That is an example of the **Layered System** constraint in REST architecture.

Layered System is one of the REST architectural constraints. This constraint allows a system to be organized into intermediary layers arranged hierarchically. A component only needs to know and interact with its adjacent layer; it does not need to know which components the request passes through behind it or which origin system generated the response.

Within the scope of Spring HATEOAS, understanding Layered System properly helps design APIs that work reliably when placed behind a gateway, proxy, load balancer, or cache. Hypermedia links need to reflect the public address clients can reach, while intermediary layers can still route, apply policies, and cache according to HTTP semantics.

## What is Layered System in REST?

REST allows a system to be composed of multiple layers. A component can act as a server toward the layer in front of it and simultaneously as a client toward the layer behind it. For example, an API gateway receives a request from a mobile app, validates the token, and forwards the request to a Spring service. To the mobile app, the gateway is the server; to the Spring service, the gateway is the client.

```mermaid
flowchart LR
    C[REST client] --> E[CDN or cache]
    E --> G[Reverse proxy / API gateway]
    G --> S[Spring MVC + Spring HATEOAS]
    S --> D[Domain services]
```

The client communicates with the published entry point. Intermediary layers can route requests, load-balance, authenticate, log, enforce rate limits, or serve cached responses. The client does not need to know how many layers a particular request passed through.

This constraint focuses on **visibility boundaries between components**, not on forcing an application to have exactly three tiers (presentation, business, and data). A system can have multiple proxies or gateways, and a traditional three-tier system does not necessarily satisfy the other REST constraints.

## Why does REST use a layered system?

Layered System brings several benefits when a system has many clients, many services, or must operate across complex network infrastructure.

| Benefit | How it works | Example |
| --- | --- | --- |
| Reduces coupling between clients and origin servers | Clients communicate only with the public entry point; underlying layers can evolve independently if the contract is preserved. | The gateway switches from a single service to a new service cluster without the mobile app knowing internal topology. |
| Centralizes cross-cutting policies | An intermediary layer can perform shared processing before requests reach services. | The gateway validates tokens, enforces rate limits, and writes correlation logs. |
| Improves scalability | Load balancers distribute requests across multiple instances; caches reduce calls to origin servers. | Multiple Spring Boot instances serve `/api/orders` together. |
| Encapsulates legacy systems | An adapter layer hides legacy protocols or structures from newer clients. | The gateway translates REST requests into calls to an internal ERP system. |
| Supports flexible deployment | The location, count, or technology of a layer can change without forcing every client to change. | Adding a CDN or swapping reverse proxies while keeping public API URLs unchanged. |

These benefits come with costs. Each layer can add latency, failure points, configuration overhead, and difficulty tracing requests. Therefore, only add an intermediary layer when it has a clear responsibility such as routing, security, caching, or protocol translation.

## Common components

### Proxy and reverse proxy

A proxy forwards requests on behalf of a client or server. A forward proxy typically represents clients when accessing external networks. A reverse proxy sits in front of one or more servers, receives requests from clients, and forwards them to the appropriate server.

A reverse proxy commonly provides a public domain name, terminates TLS, enforces request size limits, or routes to multiple applications. Clients see the reverse proxy's address rather than the internal network address of the application.

### API gateway

An API gateway is a centralized entry point for multiple APIs or services. A gateway can route by path or host, authenticate, enforce rate limits, log, and sometimes aggregate data from multiple services. The gateway must preserve HTTP semantics and the contract published to clients.

Do not place all domain business logic in the gateway. Rules such as whether an order can be canceled should still be checked in the service that owns the order. The gateway can reject invalid requests at the access layer, but the service must protect its own business invariants.

### Load balancer

A load balancer distributes requests across multiple instances of the same service or multiple nodes with equivalent processing capabilities. Clients use a stable address while infrastructure can add or remove instances.

With stateless REST APIs, requests can be sent to any suitable instance without relying on session state stored in a specific instance's memory. This makes load balancing easier. If an application stores local sessions, the system may have to use sticky sessions or a shared session store, which limits horizontal scaling benefits.

### Cache and CDN

A cache can reside at the client, proxy, gateway, or CDN. When a response allows caching and the cache key matches, an intermediary layer can return data without calling the origin server. HTTP provides mechanisms such as `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, and conditional requests to control this behavior.

For example, a public catalog listing may be cached briefly. Personal order data usually requires a private policy, such as `Cache-Control: private` or `no-store`, depending on security and business requirements. Never assume every response is cacheable merely because requests pass through a CDN.

## Layered System and other REST constraints

Layered System works alongside the other REST constraints to produce a system that can scale and evolve.

| Constraint | Role when combined with Layered System |
| --- | --- |
| Client-Server | Separates the UI and client concerns from how the server stores and processes data. Intermediary layers do not blur this boundary. |
| Stateless | Each request carries enough context to be processed; load balancers can route requests to any instance. |
| Cacheable | Proxies or CDNs can reuse responses when cache policies allow it. |
| Uniform Interface | Components interact via a uniform interface based on resources, representations, methods, and hypermedia. |
| Layered System | Hides internal topology and allows intermediary layers to provide shared capabilities. |
| Code-on-Demand (optional) | Clients can download and execute code when supported; this is independent of how many layers requests pass through. |

A gateway does not make an API RESTful merely by sitting between clients and services. The API still needs to follow the corresponding REST constraints; Layered System is only one part of the architecture.

## Impact on hypermedia links

Spring HATEOAS builds links from controller mappings and current request information. When the application runs directly, host, scheme, and port reflect the address the client uses. When the application sits behind a reverse proxy, the application might only see an internal address like `http://orders-service:8080`, whereas clients access it via `https://api.example.com`.

If forwarded information from the proxy is not handled properly, links generated by `linkTo(methodOn(...))` may point to the internal host, scheme, or prefix. Clients following those links will fail to reach them, even though the actual endpoint is running.

### Example: generating links from a controller

Suppose a controller provides an endpoint to read an order:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        OrderView order = orderService.get(id);

        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel());
    }
}
```

`linkTo(methodOn(...))` helps generate URIs from controller mappings instead of concatenating path strings. However, the output still needs to match the address seen by clients. Mapping-based link generation does not automatically solve every discrepancy introduced by a proxy; the application must properly recognize the forwarded request information from the proxy.

### Configuring forwarded headers in Spring Boot

Reverse proxies commonly send headers such as `Forwarded` or `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, and `X-Forwarded-Prefix` to describe the original request. Spring Framework can use this information when generating URLs. In Spring Boot, you can configure the forwarded headers handling strategy:

```yaml
server:
  forward-headers-strategy: framework
```

The `framework` strategy uses Spring Framework's mechanism to process forwarded headers. `native` delegates processing to the web server/container if the container supports it. `none` disables processing. Choose the strategy suited to your reverse proxy and runtime container; do not enable one mechanically if infrastructure already processes forwarded headers at the native layer.

Forwarded headers can be spoofed by clients if requests reach the application directly. Therefore, trust them only when requests arrive from a controlled proxy. The edge proxy should strip or overwrite client-supplied forwarded values and set values reflecting the real request. Do not expose the backend application directly so clients can arbitrarily send these headers if application configuration trusts them.

If the gateway exposes the API under a path prefix such as `/store`, the proxy must forward the prefix accurately and the application must handle it properly. Also inspect `href` in actual responses, because header configurations and support can vary across Nginx, ingress controllers, load balancers, and servlet containers.

## Example request flow through multiple layers

A client fetches order details through an API gateway:

1. The client sends `GET https://api.example.com/api/orders/42` and requests the HAL media type with `Accept: application/hal+json`.
2. The CDN checks its cache. If the response is still valid and the cache key matches, the CDN can return the cached response.
3. If the call must proceed, the reverse proxy terminates TLS and forwards the request to the API gateway.
4. The gateway validates the token, applies rate limits, and routes the request to an appropriate Spring Boot instance.
5. The Spring application processes the request, queries the service, and builds an `EntityModel` with links.
6. The response travels back through the layers. Each layer fulfills its responsibility without altering the semantics of the representation or required headers.
7. The client reads the data and relations in `_links`, then follows the provided `href`.

The key point is that the client only needs to know the public API contract. If the location of the service or the number of gateways changes, links must still point to accessible resources under that contract.

## Testing an application running behind a proxy

Direct controller tests typically run with MockMvc's default host. This is not enough to verify that links are generated correctly behind a reverse proxy. Include tests that supply forwarded headers and verify the public URL used in the response.

Illustrative example with MockMvc:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "api.example.com")
        .header("X-Forwarded-Port", "443")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value("https://api.example.com/api/orders/" + orderId));
```

This test only reflects the forwarded-headers handling configuration enabled in the test application. If your environment uses a path prefix, add `X-Forwarded-Prefix` and verify the URL contains the public prefix. Beyond automated tests, verify an actual response from a staging environment sitting behind the exact reverse proxy used in deployment.

Points to verify:

- `href` uses HTTPS when clients connect over HTTPS.
- Host and port reflect the public address, not an internal container hostname.
- The path prefix is preserved if the gateway rewrites or mounts the API under a prefix.
- `self`, `orders`, and action links all lead to reachable URLs.
- Caches do not serve personal responses to other users; responses with sensitive data have appropriate cache policies.
- Direct client requests cannot spoof forwarded headers to generate links to arbitrary hosts.

## Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking Layered System means three-tier architecture | Design gets boxed into presentation/business/data layers, overlooking proxies and gateways. | Understand it as visibility boundaries between components in the request-handling chain. |
| Letting clients call internal hostnames directly | Clients become coupled to deployment topology and may fail to reach the service. | Publish a stable entry point and let the gateway route requests. |
| Not configuring forwarded headers behind a reverse proxy | Spring HATEOAS generates links with internal scheme, host, or port. | Configure forwarded headers to match the proxy/container and test `href` values. |
| Trusting every forwarded header from the Internet | Clients can spoof the host or scheme used when generating URLs. | Trust only controlled proxies; edge proxies must strip client-sent headers and set authoritative values. |
| Caching every response at the gateway | Private or stale data may be returned to the wrong user. | Set cache policies based on `Cache-Control`, validators, `Vary`, and data characteristics. |
| Putting domain business rules into the gateway | Multiple services may bypass important checks when called via other paths. | Let the resource-owning service enforce permissions and business invariants. |
| Adding too many intermediary layers | Increases latency, operational complexity, and difficulty tracing errors. | Each layer must have a concrete responsibility and operational value. |

## Key takeaways

- Layered System is a REST constraint allowing requests to pass through multiple intermediary layers; each component only needs to know its adjacent layer.
- Proxies, reverse proxies, API gateways, load balancers, and caches are common examples of intermediary components.
- Clients should depend on the public address and API contract, not internal hostnames or topology.
- Spring HATEOAS can build links from controller mappings, but applications behind a proxy need forwarded header handling so `href` reflects the public URL.
- Only trust forwarded headers from trusted proxies; misconfiguration can cause broken links or open host-spoofing risks.
- Layered System supports scalability, security, and system evolution, while needing to be weighed against latency and operational cost.

## References

- [Fielding Dissertation – Architectural Styles and the Design of Network-based Software Architectures](https://www.ics.uci.edu/~fielding/pubs/dissertation/top.htm)
- [Spring Boot Reference – Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/reference/howto/webserver.html#howto.webserver.use-behind-a-proxy-server)
- [Spring Framework – ForwardedHeaderFilter](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
