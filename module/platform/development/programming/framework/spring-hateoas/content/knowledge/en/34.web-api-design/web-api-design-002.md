# API Root Resource in Spring HATEOAS

An API root resource is the initial entry point of a Web API. A client sends a request to a configured root URI—or one provided during integration—receives a representation containing links to the collections and capabilities the API advertises, and continues navigating via those links. In Spring HATEOAS, an API root is typically represented as a model containing only links, built from controller mappings and serialized as HAL JSON.

For example, the client starts at `https://api.example.com/api`. The root response advertises links to orders, customers, search, and profile. The client can discover the resources it needs without manually constructing `/api/orders` or `/api/customers` paths.

## 1. What Is an API Root Resource?

An API root resource is an HTTP resource representing the entry point of an API or an API version. It normally does not contain full domain data. Its representation primarily advertises links leading to other resources.

Minimal HAL JSON example:

~~~json
{
  "_links": {
    "self": {
      "href": "/api"
    },
    "https://api.example.com/rels/orders": {
      "href": "/api/orders"
    },
    "https://api.example.com/rels/customers": {
      "href": "/api/customers"
    }
  }
}
~~~

In this example, `/api` is the URI of the root resource. The other two links point to collection resources. The client can start from the root and select a link by the relation matching its task.

An API root has three primary roles:

- Provide a stable starting point for clients.
- Advertise the capabilities and resources the server wants clients to discover.
- Reduce client coupling to the server's internal URL structure.

The API root is not an HTML index page, nor is it necessarily an endpoint returning a list of every record. It is a hypermedia representation that clients can read and navigate programmatically.

## 2. Distinguishing API Root, Collection Resource, and Item Resource

Three kinds of resources commonly appear in an API:

| Resource | Example URI | Role |
|---|---|---|
| API root | `/api` | Starting point that advertises top-level capabilities |
| Collection | `/api/orders` | Access, search, or browse the set of orders |
| Item | `/api/orders/42` | Access a specific order |

A typical navigation flow:

~~~text
GET /api
   |
   | rel="orders"
   v
GET /api/orders
   |
   | item's rel="self"
   v
GET /api/orders/42
~~~

Each resource has a contract and links suited to its scope. The API root can point to collections; collections can point to items, search, and subsequent pages; items can point to customers, payments, or available actions.

Avoid placing all orders directly in the API root. Doing so causes the root response to grow with the data and turns the entry point into a large collection that is hard to paginate, cache, and evolve.

## 3. Is an API Root Mandatory in REST?

REST requires clients to have a known starting point, but it does not mandate that every API use a specific endpoint named `/` or `/api`. The starting point can be provided through configuration, integration docs, DNS, a service registry, or another bootstrapping mechanism.

In a hypermedia-driven API, an API root resource is a practical way to provide an entry point and advertise downstream relationships. It helps clients avoid hardcoding individual endpoint URIs.

A small API serving a single operation may not need a dedicated root resource. When an API has multiple collections, search endpoints, profiles, or versions, a root resource is usually more beneficial.

What matters is that clients obtain the entry point URI from a trusted source. After the first request, remaining URIs should be discovered from representations and link relations.

## 4. Designing the Content of an API Root

The root resource should advertise links that are meaningful to clients. Common link types include:

| Link relation | Purpose |
|---|---|
| `self` | URI of the current API root |
| Collection relation | Points to collections such as orders or customers |
| `search` | Points to a search endpoint or search URI template |
| `profile` | Points to documentation describing representation semantics |
| `describedby` | Points to API or contract documentation |
| Version relation | Points to the root of another API version, if any |

There is no need to expose every internal endpoint. Advertise the capabilities clients are allowed to use and need to know to complete their workflows.

The root resource can vary links depending on the principal, tenant, or system state. For instance, a user without order-management permissions may not receive links to administrative functions. Even so, hiding a link does not replace authorization at the target endpoint.

## 5. Choosing Link Relations for Collections

A link relation describes the meaning of the relationship between the current resource and the target resource. Avoid picking arbitrary relation names without a convention.

For relations registered with IANA, use standard relation names. For application extension relations, you can use stable URI relations, for example:

~~~text
https://api.example.com/rels/orders
https://api.example.com/rels/customers
~~~

URI relations prevent naming collisions with standard relations or relations defined by other libraries. API documentation should explain the meaning and how clients use each extension relation.

In the examples below, the orders and customers relations are represented as extension URI relations. If your system uses CURIEs to shorten relations, publish the CURIE mapping in the representation according to the hypermedia format in use.

## 6. Creating a Model for the API Root

An API root typically does not need a domain payload. You can create a small model extending `RepresentationModel` to hold links.

~~~java
import org.springframework.hateoas.RepresentationModel;

public class ApiRootModel extends RepresentationModel<ApiRootModel> {
}
~~~

The model has no business fields. Links are added in the controller or a dedicated component responsible for assembling root links.

This keeps the intent clear: the API root is a representation model carrying hypermedia controls. If you need metadata such as the API name or display version, you can extend the model, but avoid exposing internal configuration details or secrets in the response.

## 7. Creating an API Root Controller with Spring MVC

A Spring MVC controller can return `ApiRootModel`. Use `WebMvcLinkBuilder` and `methodOn` to derive URIs from the mappings of target controllers.

~~~java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api")
class ApiRootController {

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    ApiRootModel root() {
        ApiRootModel model = new ApiRootModel();

        model.add(
            linkTo(methodOn(ApiRootController.class).root())
                .withSelfRel()
        );

        model.add(
            linkTo(methodOn(OrderController.class).all())
                .withRel(LinkRelation.of(
                    "https://api.example.com/rels/orders"
                ))
        );

        model.add(
            linkTo(methodOn(CustomerController.class).all())
                .withRel(LinkRelation.of(
                    "https://api.example.com/rels/customers"
                ))
        );

        return model;
    }
}
~~~

Assume `OrderController` and `CustomerController` have `all()` methods mapped to their respective collections. These controllers are managed independently by Spring MVC; the root controller only references their method mappings to generate links.

Key points to note:

- `@RequestMapping("/api")` places the root resource at `/api`.
- `@GetMapping` handles GET requests to the root path.
- `produces` advertises HAL JSON for the endpoint.
- `linkTo(methodOn(...))` generates URIs based on controller mappings.
- `withSelfRel()` creates the `self` link.
- `LinkRelation.of(...)` creates an extension relation with a URI.

In a real project, place relation URIs in constants or a shared relation definition class to avoid duplication and drift across assemblers.

## 8. HAL Representation of the API Root

When a client sends:

~~~http
GET /api HTTP/1.1
Accept: application/hal+json
~~~

Spring HATEOAS can serialize the model into HAL JSON:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
~~~

~~~json
{
  "_links": {
    "self": {
      "href": "/api"
    },
    "https://api.example.com/rels/orders": {
      "href": "/api/orders"
    },
    "https://api.example.com/rels/customers": {
      "href": "/api/customers"
    }
  }
}
~~~

The root response does not need `_embedded` if its sole purpose is to advertise links. Clients can follow the orders or customers link to fetch the collection representation.

If the API supports multiple media types, the root endpoint must declare and configure the appropriate media types. Do not return a HAL body while advertising `Content-Type: application/json` if the contract expects clients to understand HAL.

## 9. Adding a Search Link and URI Template

The root resource can advertise collection search capabilities. In Spring HATEOAS, the `search` relation can be attached to a URI template listing query variables.

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.UriTemplate;

Link searchLink = Link.of(
    UriTemplate.of(
        "/api/orders{?status,customer,page,size,sort}"
    ),
    IanaLinkRelations.SEARCH
);

model.add(searchLink);
~~~

In HAL, the link can be serialized as follows:

~~~json
{
  "_links": {
    "search": {
      "href": "/api/orders{?status,customer,page,size,sort}",
      "templated": true
    }
  }
}
~~~

Clients read the list of variables from the template and supply the needed criteria. They do not have to guess query parameter names or concatenate URLs manually.

In a real application, build the URI template from the controller mapping instead of repeating `/api/orders`:

~~~java
import java.net.URI;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.UriTemplate;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

URI ordersUri = linkTo(
    methodOn(OrderController.class).all()
).toUri();

UriTemplate template = UriTemplate.of(
    ordersUri + "{?status,customer,page,size,sort}"
);

model.add(Link.of(template, IanaLinkRelations.SEARCH));
~~~

This example assumes the `all()` method points to the `/api/orders` collection. If the collection mapping changes, the base URI is regenerated from the controller mapping. The template variable list must still stay in sync with the search endpoint contract.

## 10. Adding Profile and Documentation Links

The API root can point to documentation explaining representation semantics. The `profile` relation typically points to a profile document; `describedby` can point to API or contract documentation.

~~~java
import org.springframework.hateoas.Link;

model.add(
    Link.of("https://api.example.com/profiles/order-api")
        .withRel("profile")
);

model.add(
    Link.of("https://docs.example.com/orders-api")
        .withRel("describedby")
);
~~~

The two URIs above are only examples of public documentation addresses. In a real application, use URIs controlled by your organization and kept stable.

A profile describes additional semantics or constraints of a representation. API documentation can explain how to call endpoints, query parameters, errors, and extension relations. They complement hypermedia links rather than replacing navigation.

## 11. How Clients Navigate from the API Root

A hypermedia client can follow this flow:

1. Obtain the entry point URI from configuration or integration metadata.
2. Send a GET request to that URI with an appropriate `Accept` header.
3. Read `_links` in the root representation.
4. Look up the relation corresponding to the task, such as the orders relation.
5. Follow the link's `href` to access the collection.
6. From the collection, continue following `self`, `next`, `search`, or item links.

Conceptual client logic example:

~~~text
entryUri = configuredApiEntryPoint
root = GET(entryUri, Accept: application/hal+json)

ordersLink = findLink(root, "https://api.example.com/rels/orders")
orders = GET(ordersLink.href, Accept: application/hal+json)

nextLink = findLink(orders, "next")
if nextLink exists:
    nextPage = GET(nextLink.href, Accept: application/hal+json)
~~~

The client does not need to know whether the collection lives at `/api/orders` or `/v2/sales`. The server can change routes without breaking hypermedia-compliant clients, provided relations and semantics are preserved.

Clients should ignore unrecognized relations rather than failing when the root adds new links. This lets the API evolve without forcing all clients to update simultaneously.

## 12. Root Resources and API Versioning

You can organize separate root resources per version:

~~~text
/api/v1
/api/v2
~~~

Each root advertises the collections and capabilities belonging to that version. A higher-level root can also advertise links to supported versions.

Example:

~~~json
{
  "_links": {
    "self": {
      "href": "/api"
    },
    "v1": {
      "href": "/api/v1"
    },
    "v2": {
      "href": "/api/v2"
    }
  }
}
~~~

`v1` and `v2` in the example are API-defined relations; document them or use extension URI relations if you want to avoid non-standard short names.

When adding backward-compatible endpoints, you can add new link relations to the root. When making incompatible semantic changes, consider a separate root version instead of silently altering the meaning of an existing relation.

Avoid using the API root to expose every internal version detail. Only advertise versions that clients can actually use.

## 13. Keeping Links Accurate Behind a Reverse Proxy

In production, the application may run behind a gateway or reverse proxy. Clients access:

~~~text
https://api.example.com/platform/api
~~~

but the application behind the proxy only sees:

~~~text
http://service-internal:8080/api
~~~

If forwarded headers are not processed, links generated from the request may contain the internal host, scheme, or prefix. Clients receive links that cannot be reached externally.

For a Spring Boot servlet application, you can configure:

~~~properties
server.forward-headers-strategy=framework
~~~

This configuration lets the framework process forwarded headers when appropriately deployed. The reverse proxy must send accurate `Forwarded` or `X-Forwarded-*` headers, and only headers from trusted proxies should be trusted. Edge proxies must strip client-supplied forwarded headers before adding authoritative values.

After configuring, test the API root through the exact external hostname and prefix. Do not test only against localhost, because that environment may not reflect the URIs production clients observe.

## 14. Root Links and Security

An API root can be tailored according to the caller's permissions or state.

For example:

- Buyers receive a link to their own orders collection.
- Support staff receive an order lookup link.
- Administrators receive a link to management functions.
- Unauthenticated users see only a login link or public documentation links.

Advertising links should be based on actual permissions and capabilities. However, hiding links must never be treated as the sole security mechanism. Target endpoints must still authenticate and authorize every request.

Do not place secrets, tokens, or sensitive data in links. Query strings can appear in logs and history.

If the root response depends on the user, tenant, or access rights, design caching accordingly. Avoid letting a shared cache serve one user's root links to another user. Use private caching or a no-cache policy depending on the sensitivity of the response.

## 15. Caching the API Root

The API root usually changes less often than business data, so it can be cached for an appropriate duration. However, the caching policy must consider:

- Whether links change across versions or rollouts.
- Whether links depend on authentication or tenant.
- Whether the response varies by `Accept`.
- Whether the gateway/CDN distinguishes response variants.

If the response depends on the media type, `Vary: Accept` may be necessary so caches distinguish HAL representations from other representations. If the root depends on the user, use a private cache policy or avoid caching in shared caches.

Do not set overly long cache lifetimes if the root advertises capabilities controlled by feature flags or deployment state. A client using a stale root may keep seeing links to removed features.

## 16. Handling the Root Resource and HTTP Errors

The root endpoint should behave predictably when clients hit a wrong URI, omit a supported media type, or are unauthenticated.

| Situation | Common status | Meaning |
|---|---|---|
| Root exists and representation is built | `200 OK` | Client receives the entry point |
| Client sends unsupported `Accept` | `406 Not Acceptable` | Server cannot produce a matching representation |
| Client is unauthenticated and root requires login | `401 Unauthorized` | Authentication credentials are required |
| Client is authenticated but not permitted to view root | `403 Forbidden` | Insufficient permissions |
| Root URI does not exist | `404 Not Found` | Entry point is not deployed at that URI |

If the root is designed to be public, you can allow unauthenticated access to the root while advertising only public links. Private endpoints still enforce authorization independently.

## 17. Testing the API Root with MockMvc

Root tests should verify status, media type, self link, and key relations.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(
        get("/api")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.search.templated").value(true));
~~~

You can check extension relations using JSONPath bracket notation:

~~~java
mockMvc.perform(
        get("/api")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/orders'].href"
    ).exists());
~~~

Cases to include:

- Root returns `200 OK` and the right `Content-Type`.
- `self` points to a root URI accessible from the client's perspective.
- Collection links exist and match the relation contract.
- Search URI templates are marked `templated: true`.
- The root does not accidentally return large business payloads.
- User-permission-specific links are advertised properly.
- Forwarded headers produce the right host, scheme, and prefix behind a proxy.
- Cache headers match public vs. personalized responses.

Beyond MockMvc, add integration tests through a reverse proxy or gateway in a production-like environment to verify generated URIs.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Making clients hardcode every endpoint | Route changes break clients | Start from the API root and follow relations |
| API root returns the entire collection | Large response and hard to paginate | Advertise only a link to the collection |
| Using `self` for a collection link | Clients struggle to distinguish root from collection | Use dedicated relations with clear semantics |
| Undocumented extension relations | Clients do not know what a link means | Use stable URI relations and document the contract |
| Hardcoding URLs in the controller | Mapping changes without updating root links | Use `WebMvcLinkBuilder` and `methodOn` |
| Root does not advertise a search template | Clients must guess filter parameters | Add a `search` link with a URI template |
| Links contain internal host behind proxy | Clients cannot reach the URI | Configure forwarded headers and test externally |
| Hiding links and skipping endpoint authorization | Users can call the endpoint directly | Always check permissions at the target endpoint |
| Shared-caching personalized responses | Users receive another principal's links | Use private caching or an appropriate policy |
| Root changes semantics of an old relation | Existing clients misinterpret capability | Keep relations stable or create a new root version |

## 19. Workflow for Building an API Root Resource

When implementing an API root with Spring HATEOAS, follow this sequence:

1. Choose a stable entry point URI for the API or each version.
2. Identify the collections and capabilities clients need to discover.
3. Choose registered IANA relations or extension URI relations for each link.
4. Create a root representation model extending `RepresentationModel`.
5. Build links from controller mappings using `WebMvcLinkBuilder` and `methodOn`.
6. Add a search URI template, profile, or documentation links where appropriate.
7. Return the root representation using a hypermedia media type such as HAL JSON.
8. Ensure clients can follow links from the root to collections and items.
9. Handle access control, caching, and forwarded headers according to the deployment environment.
10. Test relations, hrefs, media types, and behavior behind a reverse proxy.

An API root resource establishes a clear starting point for a hypermedia API. Spring HATEOAS helps represent the root with `RepresentationModel`, build links from controller mappings, and advertise relations so clients can discover collections, search, and profiles. When clients navigate using these links, the server can change internal URI structures while maintaining a stable hypermedia contract.

## References

- [Spring HATEOAS Reference — Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc.link-builder)
- [Spring HATEOAS Reference — Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS API — RepresentationModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
- [Spring HATEOAS API — LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [RFC 6570 — URI Template](https://www.rfc-editor.org/rfc/rfc6570)
