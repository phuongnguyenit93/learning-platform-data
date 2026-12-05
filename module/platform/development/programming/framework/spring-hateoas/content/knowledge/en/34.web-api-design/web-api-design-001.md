# Designing an Entry Point

## Objectives

A Web API may expose many collections, resources, operations, and query types. If clients must know the full URL of every endpoint in advance, any URI structure change can force clients to be re-released. An entry point solves this bootstrapping problem: clients know one stable bootstrap URI, read the representation at that URI, and discover subsequent resources via hypermedia links.

In Spring HATEOAS, the entry point is typically an API root resource returned as a RepresentationModel or EntityModel. The root representation contains a self link and links with relations describing the capabilities the API advertises. Clients navigate using the relations and hrefs provided by the server instead of manually concatenating paths.

After this lesson, you will be able to:

- Explain the role of an API entry point in a Web API.
- Design an API root resource with a self link and top-level relations.
- Create a root endpoint with Spring MVC and Spring HATEOAS.
- Distinguish standard relations from custom domain relations.
- Advertise a search URI template and a profile link.
- Design a stable entry point when an API has multiple versions.
- Control links based on caller permissions and state.
- Test API discoverability starting from the root representation.

## What Is an Entry Point?

An entry point is the initial URI that a client uses to begin discovering an API. For example, an order management system might advertise:

~~~text
https://api.example.com/api
~~~

The client sends a request to this URI and receives the API root representation:

~~~http
GET /api
Accept: application/hal+json
~~~

The response might contain:

~~~json
{
  "name": "Orders API",
  "description": "API for managing orders and customers",
  "_links": {
    "self": {
      "href": "https://api.example.com/api"
    },
    "orders": {
      "href": "https://api.example.com/api/orders"
    },
    "customers": {
      "href": "https://api.example.com/api/customers"
    },
    "search": {
      "href": "https://api.example.com/api/orders{?status,customerName,page,size,sort}",
      "templated": true
    },
    "profile": {
      "href": "https://api.example.com/api/profile"
    }
  }
}
~~~

The client only needs to know the `/api` URI and the media type advertised by the API. From the response, it can locate the orders collection via the `orders` relation, start querying via `search`, or read `profile` to understand the representation contract further.

The entry point is not a list of every internal URL. It is a starting point leading to the main functional areas. Lower-level resources continue providing links so clients can drill down as needed.

## Designing a Stable API Root

A good entry point has the following characteristics:

- **Stable:** The bootstrap URI changes very rarely and is published through configuration, integration documentation, or the API distribution channel.
- **Has a self link:** Clients can identify the URI of the current representation.
- **Has meaningful relations:** Each link indicates its purpose or target resource type.
- **Appropriately scoped:** The root leads to primary collections and capabilities without needing to list every operation on individual items.
- **Reflects current capabilities:** Links can vary by permissions, business state, or API version.
- **Does not leak implementation details:** Clients do not need to know controller, service, database, or package structures.

Clients still need to know the bootstrap URI and media type to make the first request. HATEOAS does not eliminate initial configuration completely; it reduces the number of URIs and navigation rules that clients must hardcode after that step.

Avoid choosing an entry point URI that depends on internal hostnames or service deployment paths. Use the API's public host and configure proxies so links reflect the correct external address.

## Choosing Relations for Top-Level Links

A relation describes the semantics of the relationship between the current representation and the target resource. Some common relations include:

| Relation | Meaning | Example at the API root |
|---|---|---|
| self | URI of the current representation. | Link to /api. |
| collection | Target resource is a related collection. | Link to the orders collection. |
| search | Target resource supports searching. | URI template for querying orders. |
| profile | Describes the profile the representation conforms to. | Link to the API profile documentation. |
| orders | Custom domain relation pointing to the orders collection. | Link to /api/orders. |
| customers | Custom domain relation pointing to the customers collection. | Link to /api/customers. |

Prefer IANA standard relations when the semantics fit. For application-specific relationships, you can use custom relations; when broad interoperability is needed, identify relations using URIs and publish documentation describing them. In HAL, CURIEs can shorten extension relation URIs.

A collection can be advertised using the `collection` relation, but if the API root exposes multiple collections, domain relations such as `orders` and `customers` help clients distinguish targets more clearly. What matters is maintaining stable semantics and not reusing the same relation for unrelated resources.

In code, Spring HATEOAS represents a relation using `LinkRelation`. For standard relations, use `IanaLinkRelations`; for custom relations, use `LinkRelation.of(...)`:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;

var selfRel = IanaLinkRelations.SELF;
var ordersRel = LinkRelation.of("orders");
~~~

Do not use Java method names or controller names as relations. Clients need to understand the meaning of a link, not which class produced it.

## Creating an API Root with Spring MVC

An API root can use a small DTO to describe the API and wrap it with `EntityModel`:

~~~java
public record ApiRootResponse(
        String name,
        String description) {
}
~~~

The controller builds links based on the mappings of feature controllers:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api")
class ApiRootController {

    @GetMapping
    EntityModel<ApiRootResponse> root() {
        Link self = linkTo(methodOn(ApiRootController.class)
                .root())
                .withSelfRel();

        Link orders = linkTo(methodOn(OrderController.class)
                .findAll())
                .withRel(LinkRelation.of("orders"));

        Link customers = linkTo(methodOn(CustomerController.class)
                .findAll())
                .withRel(LinkRelation.of("customers"));

        Link search = Link.of(
                "/api/orders{?status,customerName,page,size,sort}",
                IanaLinkRelations.SEARCH)
                .withTemplated(true);

        Link profile = Link.of(
                "/api/profile",
                LinkRelation.of("profile"));

        return EntityModel.of(
                new ApiRootResponse(
                        "Orders API",
                        "API for managing orders and customers"),
                self,
                orders,
                customers,
                search,
                profile);
    }
}
~~~

This example assumes `OrderController` and `CustomerController` have `findAll()` methods mapped to collection endpoints. `methodOn(...)` creates a proxy so Spring HATEOAS can inspect the mapping; it does not invoke the real controller method and does not execute a query.

`Link.of(...)` is used for the search URI template because the template describes a variable set of query parameters. `withTemplated(true)` marks the link as a URI template so the HAL serializer emits the `templated` attribute.

The root endpoint can return `EntityModel<ApiRootResponse>` as a normal response body. Spring MVC selects the message converter; with hypermedia support enabled, Spring HATEOAS serializes the content and links in the media type requested by the client.

## Publishing the Bootstrap URI to Clients

Clients need to know the initial entry point. You can distribute this URI through:

- Client application environment configuration.
- Integration documentation or a developer portal.
- Tenant configuration or platform endpoint discovery.
- A stable URI published in the deployment contract.

Do not require clients to guess that a collection always lives at `/api/orders` or construct URLs from resource names. After the bootstrap request, clients should look up the `orders`, `customers`, and `search` relations and follow the corresponding hrefs.

If the API runs across multiple environments, only change the configured base URI for each environment. The links in responses will direct clients to the appropriate host and path for that environment.

You may provide a redirect from `/` to `/api`, but a redirect does not replace the root representation. Clients need to receive the hypermedia media type and links at the final destination.

## Search Links and URI Templates

An entry point often provides both a collection link and a search link. The two links serve different roles:

- The `orders` relation leads to the collection resource.
- The `search` relation indicates that clients can run queries and pass supported filters.

Example URI template:

~~~text
/api/orders{?status,customerName,page,size,sort}
~~~

Clients can expand the template into:

~~~text
/api/orders?status=PAID&customerName=An&page=0&size=20
~~~

A URI template is not a new endpoint; it is a way to describe the variables a client can include in the URI. The server must still validate values, enforce page size limits, allowlist sort properties, and apply authorization when executing the search.

Do not expose every internal parameter in the template. Only advertise filters and sort options that belong to the public contract. When a filter is no longer supported, treat it as an API contract change and plan for compatibility.

## Entry Points and Versioning

The entry point should stay stable so clients do not have to hardcode multiple URIs. If the API uses path-based versioning, you can keep the root stable and let it link to supported versions:

~~~json
{
  "_links": {
    "self": {
      "href": "/api"
    },
    "orders": {
      "href": "/api/v2/orders"
    },
    "legacy-orders": {
      "href": "/api/v1/orders"
    }
  }
}
~~~

New clients can choose the `orders` relation pointing to the current version; legacy clients can continue using the compatibility relation during the transition period. Clients do not need to append `/v2` to URLs themselves.

If versioning is expressed via media type or header, the root response still needs to advertise the appropriate media type/profile and links to the capabilities the caller is allowed to use. Avoid combining multiple overlapping versioning mechanisms unless there is a specific compatibility requirement.

Keeping the root URI stable does not mean every downstream link must be immutable. The server can move a collection to a new path as long as the relation and semantics are preserved and clients follow the new link provided by the server.

## Links Reflecting Permissions and State

An API root can be tailored to the caller. The snippet below illustrates building links inside the `root()` method after the common links have been created. A user who only has permission to read orders sees the collection and search links, while an administrator may also see a management link:

~~~java
List<Link> links = new ArrayList<>();
links.add(self);
links.add(orders);
links.add(search);

if (authorizationService.canManageOrders(currentUser)) {
    links.add(manageOrders);
}

return EntityModel.of(rootResponse, links);
~~~

Omitting a link helps clients understand that an operation is unavailable in the current context. However, links are not a security mechanism. The target endpoint must still check authentication and authorization whenever a request arrives; clients could bookmark or construct URIs directly.

Similarly, an action link should only appear when the business state permits it. For example, a `cancel` link should only appear when an order is still in a cancellable state. The server must still validate the state when receiving the request to prevent race conditions.

Do not include sensitive information in the API root, such as internal tenant lists, private service names, or unnecessary granular permissions. Only expose capabilities useful to the current client.

## Content Negotiation and Caching of the API Root

The API root is an HTTP representation and must follow content negotiation. Clients can request HAL JSON:

~~~http
GET /api
Accept: application/hal+json
~~~

If a client requests an unsupported media type, the server returns an appropriate error instead of silently returning another format the client does not understand. Use `produces` on mappings when you want to restrict media types explicitly; if multiple hypermedia formats are supported, configure the corresponding message converters.

The API root usually changes infrequently, though links may depend on the user, permissions, or tenant. If responses differ by `Authorization` or cookie, caching configuration must account for those variants. Do not cache a personalized API root in a shared cache in a way that could serve one user's links to another user. Use `Cache-Control` and `Vary` appropriate to your system's authentication and content negotiation mechanisms.

If the root response is identical for all users and contains only public links, it can be cached under an appropriate policy. When links change due to deployments or version rollouts, cache lifetimes should be short enough or use validators so clients receive the updated root representation.

## Testing the API Entry Point

MockMvc verifies that the root endpoint has the expected media type, self link, and required relations:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$.name").value("Orders API"))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.orders.href").exists())
        .andExpect(jsonPath("$._links.customers.href").exists())
        .andExpect(jsonPath("$._links.search.href").exists())
        .andExpect(jsonPath("$._links.search.templated").value(true))
        .andExpect(jsonPath("$._links.profile.href").exists());
~~~

You should also test:

- Every link in the root points to an endpoint that actually exists.
- Link relations have stable names and semantics.
- Search templates advertise only supported query parameters.
- Users without administrative permissions do not receive the `manage` link.
- Unauthorized users are still rejected if they call the management operation URI directly.
- Link hosts and schemes are correct when the application runs behind a trusted proxy.
- The root URI remains stable when collection endpoints change paths or versions.
- `Content-Type` and cache headers match the response variant.

An important test starts from `/api`, reads the `orders` relation, extracts its `href`, and calls that `href` in the next test step. This verifies that clients can discover the API via links rather than depending on hardcoded paths in tests.

## Common Mistakes

- **Requiring clients to know every endpoint:** only publish the bootstrap URI; let clients discover links from the root and subsequent resources.
- **Returning only metadata from the root without links:** include `self` and the required top-level relations.
- **Using relations without stable semantics:** choose IANA relations or documented extension relations.
- **Using relations like controller names:** relations describe a link's purpose, not code structure.
- **Putting every endpoint in the root:** the root only needs to link to top-level collections and capabilities; child resources expose finer-grained links.
- **Concatenating URLs as strings in the client:** follow `href` values in responses so the server can change URIs.
- **Treating hidden links as an authorization mechanism:** always enforce permissions at the target endpoint.
- **Advertising overly broad search templates:** only include supported filters and sort options in the URI template.
- **Letting the entry point change on every deploy:** keep the bootstrap URI stable and guide clients using links.
- **Caching a personalized root as a public response:** segregate caches by user/tenant or avoid shared-caching responses with caller-specific links.

## Entry Point Design Workflow

1. Choose a public, stable bootstrap URI for the API.
2. Identify the top-level collections and capabilities clients need to discover first.
3. Choose standard IANA relations or custom domain relations with documented semantics.
4. Create the API root representation using `EntityModel` or `RepresentationModel`.
5. Use `WebMvcLinkBuilder` to build links from controller mappings and a URI template for search.
6. Advertise a profile or contract documentation when clients need to understand additional semantics.
7. Include only links valid for the current permissions and state; still protect endpoints with authorization.
8. Test starting from the root and following links to downstream resources.

The entry point is the starting point for discovering a Web API. When the bootstrap URI is stable, the root representation advertises clear relations, and clients consistently follow server-provided `href` values, the API can evolve its underlying URI structure and versions while reducing coupling in client code.

## References

- Spring HATEOAS Reference Documentation, Building links in Spring MVC: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder
- Spring HATEOAS Reference Documentation, Representation models: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models
- Spring HATEOAS Reference Documentation, HAL: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal
- IANA Link Relations Registry: https://www.iana.org/assignments/link-relations/link-relations.xhtml
