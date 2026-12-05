# Entry-Point Links

A client that wants to use an order management API needs to know where to start. If the client must hardcode `/api/orders`, `/api/customers`, `/api/orders/{id}/cancel`, and every other URI, every path structure change on the server can force a new client release. A hypermedia API provides a stable entry-point URI; from the representation at that URI, the client discovers downstream resources and operations via links.

An *entry-point link* is the starting point for a client to enter the API's resource space. In Spring HATEOAS, the entry point is typically implemented as a root resource returning a `RepresentationModel` or `EntityModel` containing a `self` link and links to major collections/resources. The client only needs to know the root URI and initial media type; subsequent URIs are discovered from responses.

## Entry Points in Web API Design

An API usually has many URIs: collections, items, searches, actions, and documentation. The entry point is the URI the client knows ahead of time to start discovering the rest.

Example:

```text
Client
  |
  | GET /api
  v
API root resource
  |-- acme:orders -----> /api/orders
  |-- acme:customers --> /api/customers
  |-- service-doc -----> /docs
```

The client learns the `/api` URI through configuration, onboarding documentation, a developer portal, or another bootstrapping mechanism. After receiving the root representation, the client follows the link with the matching relation to reach the next collection or resource.

There is no mandatory convention requiring every API to use `/api` as its root. The URI can be `/`, `/api`, `/v1`, or a custom URI suited to your infrastructure. What matters is that the entry-point URI is clearly published, stable, and returns a discoverable representation.

## How Is an Entry Point Different from a Regular Endpoint?

A regular endpoint serves a specific operation or resource. An entry point is designed as a shared starting point, providing links to discover the rest of the API.

| Concept | Role | Example |
| --- | --- | --- |
| Entry point | Pre-known starting point | `GET /api` |
| Collection resource | Represents a set of resources | `GET /api/orders` |
| Item resource | Represents a specific resource | `GET /api/orders/ord-1042` |
| Search resource | Entry point for search capabilities | `/api/orders/search{?status}` |
| Action target | Endpoint for an available operation | `POST /api/orders/ord-1042/cancellation` |
| Documentation resource | Documentation explaining the API | `/docs` |

The entry point does not need to contain all data or every endpoint. It only needs to provide enough links for clients to discover the key capabilities they are authorized to use.

## Why Do We Need Entry-Point Links?

If a client constructs URIs from route patterns, the client depends on implementation details. For instance, changing `/api/orders` to `/commerce/orders` breaks clients that hardcoded the path.

When clients navigate via links:

- The server can change target URIs while keeping relations stable.
- Clients discover resources and capabilities from the current response.
- The API can add new collections or operations without forcing existing clients to adopt them.
- The server can advertise or omit links based on resource state and user permissions.
- Clients reduce the need to build URLs from IDs, path segments, or query strings.

Entry-point links do not eliminate all coupling. Clients still need to know the initial URI, media types, authentication mechanism, and semantics of the relations they use. The goal is to minimize the set of URIs known upfront and move runtime navigation into the hypermedia contract.

## Structuring a Root Representation with HAL

With HAL JSON, the root representation can contain API descriptive metadata alongside `_links`:

```json
{
  "name": "Orders API",
  "description": "API for managing orders and customers",
  "_links": {
    "self": {
      "href": "https://api.example.com/api"
    },
    "curies": [
      {
        "name": "acme",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "acme:orders": {
      "href": "https://api.example.com/api/orders"
    },
    "acme:customers": {
      "href": "https://api.example.com/api/customers"
    },
    "service-doc": {
      "href": "https://api.example.com/docs"
    }
  }
}
```

Key parts:

- `self` points to the root resource itself.
- `acme:orders` and `acme:customers` are custom relations pointing to their respective collections.
- `curies` declares how to expand the `acme` prefix into full relation URIs.
- `service-doc` is a standard relation pointing to service documentation.

In HAL, `_links` is where links are advertised. `_embedded` is only used when the response actually embeds representations of related resources. A root resource typically only needs links to collections; there is no need to embed all orders or customers in the root response.

## Relations for Entry-Point Links

A relation explains the meaning of the target relative to the root resource. Choose standard relations from the IANA Link Relations Registry when a suitable relation exists. For API-specific relations, use extension relation URIs, which can be shortened with CURIEs when serializing HAL.

Example relations:

| Relation | Meaning in the root resource |
| --- | --- |
| `self` | URI of the current root resource. |
| `service-doc` | Documentation describing the service/API. |
| `acme:orders` | Orders collection advertised by the API. |
| `acme:customers` | Customers collection advertised by the API. |
| `acme:search-orders` | Entry point for searching orders. |

The `acme:orders` relation is not the target URI. The relation identifies the meaning "orders collection"; `href` supplies the current URI for the client to follow. If the server moves `/api/orders` to `/commerce/orders`, the client still looks up the `acme:orders` relation and reads the new URI from the response.

Do not reuse the same relation URI for a different meaning. If a relation's semantics change incompatibly, define a new relation and plan a transition.

## Building an API Root with Spring HATEOAS

Spring HATEOAS provides `EntityModel<T>` to wrap content and links. A root controller can build the entry point as follows:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
class ApiRootController {

    @GetMapping(path = "/api", produces = MediaTypes.HAL_JSON_VALUE)
    EntityModel<ApiInfo> root() {
        EntityModel<ApiInfo> model = EntityModel.of(
            new ApiInfo("Orders API", "API for managing orders and customers"));

        model.add(linkTo(methodOn(ApiRootController.class).root())
            .withSelfRel());

        model.add(linkTo(methodOn(OrderController.class).all())
            .withRel(ApiRelations.ORDERS));

        model.add(linkTo(methodOn(CustomerController.class).all())
            .withRel(ApiRelations.CUSTOMERS));

        return model;
    }
}
```

`ApiInfo`, `OrderController`, and `CustomerController` are components in the example application. `all()` represents a collection mapping with no parameters. If a controller accepts `Pageable` or filters, pass appropriate placeholders to `methodOn(...)` matching the method signature.

The root content type can be a simple record:

```java
public record ApiInfo(String name, String description) {
}
```

Define custom relations as constants:

```java
import org.springframework.hateoas.LinkRelation;

final class ApiRelations {

    static final LinkRelation ORDERS = LinkRelation.of(
        "https://api.example.com/rels/orders");

    static final LinkRelation CUSTOMERS = LinkRelation.of(
        "https://api.example.com/rels/customers");

    private ApiRelations() {
    }
}
```

Relation URIs should belong to a namespace controlled by your organization and be documented. The value inside `LinkRelation` is the semantic identifier; the target URI is generated by `WebMvcLinkBuilder` from the controller mapping.

### Shortening Extension Relations with CURIEs

If the API uses HAL, you can configure a `CurieProvider` to represent long relation URIs with a short prefix:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
class HypermediaConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
            "acme",
            new UriTemplate("https://api.example.com/rels/{rel}"));
    }
}
```

With this configuration, the relation URI `https://api.example.com/rels/orders` can be serialized as `acme:orders` in HAL. A CURIE only shortens the representation syntax; the full identifier remains the relation URI.

If you do not use CURIEs, HAL can express extension relations as full URIs per media type conventions. Clients need to handle relations according to the response format advertised by the API.

## Creating Links from Controller Mappings

`WebMvcLinkBuilder` helps build links from Spring MVC mappings:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    OrderController(OrderService orderService,
                    OrderModelAssembler orderAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        return orderAssembler.toCollectionModel(orderService.findAll());
    }
}
```

`linkTo(methodOn(OrderController.class).all())` inspects the controller mapping to generate the target URI. `methodOn(...)` uses a proxy to record the method and arguments without invoking the controller body or service. Thus, the root controller can reference the collection mapping without repeating the `/api/orders` path.

When the collection mapping changes, links built from the method mapping follow the new configuration. This is a major advantage of building links from controllers instead of concatenating URI strings manually.

## Advertising Capabilities by State and Permissions

The root resource can advertise only the collections the current user is permitted to discover. For example, an admin account might see a link to a reports collection, while a regular account only sees orders and customers.

```java
EntityModel<ApiInfo> model = EntityModel.of(apiInfo);

model.add(linkTo(methodOn(OrderController.class).all())
    .withRel(ApiRelations.ORDERS));

if (authorization.canViewCustomers(currentUser)) {
    model.add(linkTo(methodOn(CustomerController.class).all())
        .withRel(ApiRelations.CUSTOMERS));
}
```

This snippet illustrates advertising the customers link only when the user has view permission. `authorization` and `currentUser` are application dependencies/context that must be implemented appropriately.

Hiding a link does not replace permission checks on the endpoint. A client could know the URI from a cache, logs, or an older response and call it directly. Target endpoints must authenticate, authorize, and verify business preconditions on every request.

Avoid varying the root structure arbitrarily across users if responses are stored in a shared cache. If links depend on permissions, segregate the cache by principal/tenant or use an appropriate cache policy such as `private` or `no-store` for sensitive data.

## How Clients Start from the Entry Point

Clients only configure the initial root URI and media type. For example:

```http
GET /api HTTP/1.1
Host: api.example.com
Accept: application/hal+json
Authorization: Bearer <access-token>
```

After receiving the response, the client:

1. Reads `_links` in the root representation.
2. Finds the relation with the needed semantics, such as `acme:orders`.
3. Extracts that link's `href`.
4. Sends a request to `href` with the appropriate media type and credentials.
5. Continues discovering links in the collection or item response.

The client does not need to concatenate `/api/orders` or guess order IDs. If the server changes the target URI, the client still follows the relation from the new response.

When a relation appears multiple times, the client must handle cardinality per the contract. If the root has only one `acme:orders` link, selecting it is straightforward. If multiple links share a relation, documentation must explain how to distinguish them, such as via `title`, `name`, or another context.

## Entry Points and API Documentation

API documentation still needs to provide the root URI, media types, authentication mechanism, and bootstrap instructions. The entry point alone does not solve how the client finds the first URI.

You can publish the root URI through:

- A developer portal or onboarding documentation.
- SDK/client configuration.
- A stable URL published by the organization.
- A well-known URI if the API and ecosystem have a specific convention.

Once the client enters the API, hypermedia links provide runtime navigation. OpenAPI can describe endpoints, schemas, and request/response shapes; the root representation tells the client which links are currently available in the actual request context. Both approaches complement each other.

Do not assume `/api` is a universal well-known URI standard. If you use `/.well-known/...`, pick a clearly defined and documented convention rather than inventing a name and expecting arbitrary clients to recognize it.

## Versioning and Evolvability

The entry point is usually one of the most stable URIs in an API. Clients can be configured once to access the root, while the server can change downstream links as the API evolves.

Initial example:

```json
{
  "_links": {
    "acme:orders": { "href": "/api/orders" }
  }
}
```

After changing the route structure:

```json
{
  "_links": {
    "acme:orders": { "href": "/commerce/orders" }
  }
}
```

Clients following the `acme:orders` relation continue working without knowing the new path. This holds only when the relation retains its semantics and the server still provides a compatible representation.

If the API versions via path, the root URI might be `/api/v1` or `/api/v2`. You can maintain a version-neutral root pointing to supported versions, though you should document deprecation policies and support windows. Never silently change the meaning of an existing relation.

## Entry-Point Links and the HTTP Link Header

Entry points are usually returned in the response body as HAL or another hypermedia media type. HTTP also provides the `Link` header per RFC 8288 for advertising links at the message level.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Link: </docs>; rel="service-doc"

{
  "_links": {
    "self": { "href": "/api" },
    "acme:orders": { "href": "/api/orders" }
  }
}
```

The `Link` header can supplement links at the HTTP message level, but it does not replace a root representation when clients need to discover multiple resources and capabilities. If the same relation is advertised in both the body and header, make sure the two URIs do not conflict.

## Securing and Operating the Entry Point

The root resource is a critical access point, so operational concerns must be addressed:

- **Authentication:** decide whether the root is public or requires a token.
- **Authorization:** only advertise links the principal is permitted to discover, while still protecting target endpoints.
- **Tenant isolation:** never let one tenant's root contain links to another tenant's resources.
- **Caching:** avoid sharing responses whose links depend on user/role/tenant.
- **Forwarded headers:** if the API runs behind a reverse proxy, links must reflect the public host, scheme, and prefix; trust headers only from trusted proxies.
- **Availability:** the root should be lightweight, make minimal queries, and never load entire collections.
- **Observability:** log root requests and key link relations to aid client navigation diagnostics.

The root resource should be designed to be lightweight. Do not run expensive queries just to assemble the link list when links can be generated from mappings and current permissions.

## Testing the API Entry Point

Test the root resource through Spring MVC to verify the final response has the right media type and links.

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links['acme:orders'].href")
        .value(org.hamcrest.Matchers.endsWith("/api/orders")))
    .andExpect(jsonPath("$._links['acme:customers'].href")
        .value(org.hamcrest.Matchers.endsWith("/api/customers")));
```

This test assumes the `acme` CURIE is configured and the root response contains both collection links. If CURIEs are not used, assert the relation keys using their full URI form.

Beyond checking `href`, test navigation behavior:

- Obtain the root URI from client configuration and receive the HAL response.
- Read the required link relation and call its `href`.
- Verify the target collection returns the expected representation.
- Verify item links from the collection lead to the right resources.
- Verify capability links appear only when conditions and permissions allow.
- Verify older clients still receive legacy relations after the server adds new links.
- Verify links behind a reverse proxy have the correct public host, scheme, and prefix.

A contract test can verify the required set of relations, but it should not fail merely because the server adds a new relation. Hypermedia clients should ignore links they do not understand unless the contract explicitly requires handling that relation.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Client hardcodes every endpoint past the root | Client couples to route structure and is hard to evolve. | Follow relations and `href` values in responses. |
| Root returns full collection data | Heavy response and difficult to cache root. | Return only descriptive info and entry-point links. |
| Missing `self` link | Clients struggle to identify the root representation's URI. | Advertise a `self` link. |
| Using arbitrary undocumented relations | Clients do not understand link meaning. | Use IANA relations or documented extension URIs. |
| Confusing relation with target URI | Clients erroneously depend on path structure. | Keep relations stable and take URIs from `href`. |
| Advertising links without endpoint permission checks | Clients can call targets directly outside permissions. | Enforce authorization at endpoints on every request. |
| Shared-caching user-dependent roots | Could leak another user's links or capabilities. | Choose cache policy per principal/tenant. |
| Treating `/api` as a mandatory convention | Client integrations lack clarity on the real bootstrap URI. | Publish the root URI in docs or configuration. |
| Tests only check status 200 | Fails to catch missing links or wrong relations. | Assert media type, relations, hrefs, and link-following flows. |

## Key Takeaways

- An entry point is the bootstrap URI where clients start discovering the API.
- Clients learn the root URI from configuration or docs, then use hypermedia links to navigate.
- The root resource typically contains `self` and links to primary collections/capabilities.
- `EntityModel` or `RepresentationModel` can represent the API root in Spring HATEOAS.
- Use `WebMvcLinkBuilder` and `methodOn(...)` to generate links from controller mappings.
- Relations describe target semantics; `href` provides the current URI.
- Use IANA relations where appropriate; custom relations need stable URIs and documentation, optionally shortened via CURIEs in HAL.
- Do not embed entire collections in the root; provide only entry-point links and needed metadata.
- Links can vary by permissions and state, but target endpoints must still check authorization.
- Test the root response, media type, relations, target URIs, and link-following navigation.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – RepresentationModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
- [Spring HATEOAS API – EntityModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [Spring HATEOAS API – WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [HAL Specification](https://stateless.group/hal_specification.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [IANA Link Relations Registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
