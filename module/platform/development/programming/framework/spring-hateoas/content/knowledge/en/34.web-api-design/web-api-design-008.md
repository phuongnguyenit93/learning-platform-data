# Avoiding Hardcoded URIs in Clients

A hypermedia-enabled REST client does not need to know the path structure of every resource ahead of time. The client starts from a configured **entry point**, reads the links advertised by the server, looks up links by meaningful relations, and follows the URIs inside those links. When the server changes routes, adds a gateway prefix, or moves resources to another host, the client can keep working as long as the relation contract remains stable.

Spring HATEOAS supports this design on the server side with representation models and link builders. On the client side, Spring HATEOAS's **Traverson** library helps traverse chains of relations in hypermedia responses. The client still needs to know the semantics it is looking for—such as `orders` or `search`—but it does not need to construct `/orders/{id}`, concatenate query strings manually, or guess subsequent endpoints.

This lesson explains the boundary between entry points, relations, and URIs; how to discover an API from HAL; how to use Traverson; how to handle URI templates, relative links, collections, and pagination; along with compatibility, testing, and error-handling principles as the API evolves.

## 1. How Hardcoding URIs Creates Coupling

A traditional client typically constructs URLs from internal conventions shared by client and server:

~~~java
String uri = baseUrl + "/orders/" + orderId;
OrderDto order = restClient.get()
    .uri(uri)
    .retrieve()
    .body(OrderDto.class);
~~~

This looks simple, but the client has already coupled itself to several details:

- The collection is named `orders`.
- Items follow the form `/orders/{id}`.
- The ID sits directly in the path.
- The server does not change route structure or prefixes.
- The resource remains on the same host.
- Search and pagination continue using query parameters known to the client.

If the server moves the endpoint to `/api/v2/purchases/{id}`, the client must be updated even though the business concept of an "order" has not changed. When many clients exist, changing a route turns into a coordinated release effort.

A hypermedia client uses URIs provided by the server:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "_links": {
    "self": {
      "href": "https://api.example.test/api/v2/purchases/ORD-42"
    }
  }
}
~~~

The client does not need to know which controller generated the path. It simply looks up the `self` relation and follows `href`.

**What needs to be eliminated is constructing URIs from route structures.** The client can still store the entry point and know the domain relations it requires. Those are parts of the client-server contract, not hardcoded server topology.

## 2. Distinguishing Entry Point, Relation, and URI

These three concepts serve distinct roles:

| Component | Role | Example |
|---|---|---|
| Entry point | Initial URI configured in or provided externally to the client | `https://api.example.test/` |
| Relation | Meaning of the link the client wants to find | `orders`, `self`, `next`, `search` |
| Href | Concrete target URI advertised by the server | `https://api.example.test/api/v2/purchases` |

The entry point is usually an initial configuration value because the client has to know where to start. After the first request, the server can advertise links for the client to keep navigating.

A relation indicates what a link means. For instance, the `orders` relation may lead to the orders collection; the `customer` relation leads to the associated customer. The client needs to understand the relation to execute its use case, but does not need to know which path segments make up `href`.

Href is the actual address. The server can vary `href` by environment, version, gateway, or routing rules. The client must use the supplied URI and process it with a proper HTTP client.

A typical hypermedia workflow:

~~~text
Configured entry point
        |
        v
      GET /
        |
        v
 Read HAL document
        |
        +---- find relation "orders"
        |           |
        |           v
        |       follow href
        |           |
        |           v
        |      collection
        |           |
        |           +---- find "next"
        |           |
        |           +---- find "search"
        |
        +---- find relation "profile"
                    |
                    v
               API metadata
~~~

The client does not need to know whether the collection lives at `/orders`, `/api/v2/purchases`, or another host. It only needs to locate the right relation and follow `href`.

## 3. Relations Are the Contract Clients Must Know

Avoiding hardcoded URIs does not mean the client needs zero knowledge of the API. The client still needs to know the business semantics of the operations it intends to perform.

For example, an order-screen application might rely on relations such as:

- `orders`: the orders collection.
- `self`: the current resource or collection.
- `customer`: the associated customer.
- `search`: search capability.
- `next` and `prev`: navigation between pages.

Standard relations like `self`, `next`, and `prev` have semantics registered in the IANA Link Relations Registry. Custom relations like `orders` or `customer` must be documented by the API and keep stable semantics.

For standard relations, Spring HATEOAS provides constants in `IanaLinkRelations`:

~~~java
import org.springframework.hateoas.IanaLinkRelations;

IanaLinkRelations.SELF;
IanaLinkRelations.NEXT;
IanaLinkRelations.PREV;
IanaLinkRelations.SEARCH;
~~~

For custom relations, clients can use the relation names advertised by the API:

~~~java
Link orders = model.getRequiredLink("orders");
~~~

If the API uses extension relations in URI or CURIE form, the client should use the relation-resolution capabilities of an appropriate HAL client/library. Do not strip prefixes or assemble relation URIs by guesswork.

Relations need stable semantics. If the `orders` relation previously pointed to the orders collection and later points to a revenue report, the client will still find the link, yet its behavior will be wrong. Introduce a new relation whenever the underlying meaning genuinely differs.

## 4. Server Advertising the Entry Point and Links

Spring HATEOAS helps the server produce representations with links. Example of an API whose root resource advertises the orders collection:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class ApiRootProcessor implements
        RepresentationModelProcessor<EntityModel<ApiRoot>> {

    @Override
    public EntityModel<ApiRoot> process(EntityModel<ApiRoot> model) {
        Link orders = linkTo(
            methodOn(OrderController.class).all()
        ).withRel("orders");

        if (!model.hasLink("orders")) {
            model.add(orders);
        }

        return model;
    }
}
~~~

This example illustrates adding a relation to the root representation. In a real application, the root resource may be created via a controller or dedicated configuration; what matters is that the entry-point response advertises links to major capabilities.

The client calls the entry point:

~~~http
GET / HTTP/1.1
Accept: application/hal+json
~~~

The response might be:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.test/"
    },
    "orders": {
      "href": "https://api.example.test/api/v2/purchases"
    },
    "profile": {
      "href": "https://api.example.test/profile"
    }
  }
}
~~~

The server can change the collection path without changing the `orders` relation. The client looks up that relation in the response and follows the new `href`.

A root resource does not have to contain every link in the entire system. It can advertise top-level resources or high-level capabilities, and each downstream resource then advertises links relevant to its own context.

## 5. HAL Clients Reading Links by Relation

Once a client has received a representation as an `EntityModel<T>`, it can retrieve a link by relation:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

EntityModel<OrderRepresentation> order = /* decoded HAL response */;

Link self = order.getRequiredLink(IanaLinkRelations.SELF);
String selfHref = self.getHref();
~~~

`getRequiredLink(...)` fits when the relation is mandatory under the contract the client relies on. When a relation may be absent, use `getLink(...)` and handle the missing case:

~~~java
order.getLink("customer").ifPresent(customerLink -> {
    // Follow customerLink.getHref() when the use case needs customer data
});
~~~

Do not call `getRequiredLink(...)` for every optional relation and let exceptions drive normal control flow. When an action or association is absent from a response, the client should decide whether to skip it, hide the action, or report an error according to the use case.

For example, the `cancel` relation might only appear when an order is in a cancellable state. The client can hide the cancel button when the link is missing. The server must still validate state and permissions when receiving a cancellation request.

## 6. Using Traverson to Follow Relations

**Traverson** is Spring HATEOAS's client for traversing chains of link relations across hypermedia documents. The client supplies the entry-point URI and media type, then uses relation names to move through the API.

Example creating Traverson:

~~~java
import java.net.URI;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

Traverson traverson = new Traverson(
    URI.create("https://api.example.test/"),
    MediaTypes.HAL_JSON
);
~~~

Fetching the orders collection via the `orders` relation:

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

public record OrderSummary(String id, String status) {}

ParameterizedTypeReference<
    CollectionModel<EntityModel<OrderSummary>>> orderCollectionType =
        new ParameterizedTypeReference<>() {};

CollectionModel<EntityModel<OrderSummary>> orders =
    traverson.follow("orders")
        .toObject(orderCollectionType);
~~~

The client does not write `/api/v2/purchases` anywhere. It only names the `orders` relation; Traverson fetches the entry point, finds the matching relation, follows `href`, and converts the response into the requested Java type.

You can follow multiple relations sequentially:

~~~java
OrderSummary order =
    traverson.follow("orders", "featured")
        .toObject(OrderSummary.class);
~~~

This chain assumes the collection or resource found via `orders` advertises a `featured` relation. Each name in the chain is a relation in the current response, not a path segment.

## 7. Following the Self Link of Embedded Resources

A HAL collection can embed multiple items. Each item can advertise its own self link:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.test/api/v2/purchases"
    }
  },
  "_embedded": {
    "orders": [
      {
        "id": "ORD-42",
        "status": "PROCESSING",
        "_links": {
          "self": {
            "href": "https://api.example.test/api/v2/purchases/ORD-42"
          }
        }
      }
    ]
  }
}
~~~

The client can read summary data from the embedded item. When it needs to reload full details, it uses that item's self link:

~~~java
Link orderLink = orderModel.getRequiredLink(IanaLinkRelations.SELF);
~~~

If using a regular HTTP client, send requests to `orderLink.getHref()`. If using a hypermedia client, use its link-following mechanism to fetch the target representation.

Do not derive an item URI by appending an ID to the collection's `href`. An item's `href` might live on another host, carry a different prefix, or have an opaque form the client does not need to understand.

## 8. URI Templates: Client Supplies Values, Server Supplies Structure

A search link can be a URI template:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.test/api/v2/purchases{?status,from,to,page,size}",
      "templated": true
    }
  }
}
~~~

The `templated: true` attribute tells the client that `href` must be expanded according to URI Template rules. The client knows the filter values it wants to search for—such as `status=PROCESSING`—without having to construct paths or guess query parameter names.

With Traverson, you can follow the `search` relation and supply template parameters:

~~~java
import java.util.Map;

CollectionModel<EntityModel<OrderSummary>> processingOrders =
    traverson.follow("orders", "search")
        .withTemplateParameters(
            Map.of(
                "status", "PROCESSING",
                "page", 0,
                "size", 20
            )
        )
        .toObject(orderCollectionType);
~~~

This example assumes the `orders` collection advertises a `search` relation with corresponding template variables. Variable names must come from the actual link; if the server renames `from` to `createdAfter`, the client follows the new metadata rather than continuing to concatenate the old query string.

Do not replace URI templates with string concatenation:

~~~java
// Avoid: the client is taking ownership of the query string structure.
String uri = "/api/v2/purchases?status=" + status + "&page=" + page;
~~~

Input values belong to the client, while URI formatting and variable names are advertised by the server in the template.

When a traversal spans multiple templated hops and each hop needs different parameters, you can describe each hop with **Hop** instead of sharing a single map across the whole traversal:

~~~java
import static org.springframework.hateoas.client.Hop.rel;

var item = traverson
    .follow(rel("items").withParameter("projection", "summary"))
    .follow("self")
    .toObject(new ParameterizedTypeReference<EntityModel<OrderSummary>>() {});
~~~

This example assumes the response after the `items` hop contains a matching `self` link relation. The `Hop` API lets you attach parameters to the exact relation being expanded, which is useful when navigation steps use different URI templates.

## 9. Pagination Links Instead of Incrementing Pages Manually

For paginated collections, responses can advertise pagination relations:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/v2/purchases?status=PROCESSING&page=0&size=20"
    },
    "next": {
      "href": "/api/v2/purchases?status=PROCESSING&page=1&size=20"
    },
    "last": {
      "href": "/api/v2/purchases?status=PROCESSING&page=4&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 87,
    "totalPages": 5,
    "number": 0
  }
}
~~~

The client can look up the `next` relation and follow its `href`:

~~~java
Link next = page.getRequiredLink(IanaLinkRelations.NEXT);
~~~

Do not compute `page + 1` and assemble a query string yourself. The server may switch from offset pagination to cursor pagination, adjust page sizes, or change token encoding. As long as the `next` relation is advertised, the client keeps navigating without knowing the internal structure.

A pagination loop can be illustrated as follows:

~~~text
GET collection link
       |
       v
 process current page
       |
       v
 find relation "next"
       |
       +---- absent ----> finish
       |
       v
 follow next.href
       |
       +----> process next page
~~~

When following the `next` link, the server should preserve meaningful filters and sort criteria from the current query. The client should not have to preserve those parameters by copying query strings manually.

## 10. Relative Links and URI Resolution

An `href` does not have to be an absolute URI. HAL can contain relative links:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/v2/purchases/ORD-42"
    }
  }
}
~~~

Clients must resolve relative URIs against the base URI of the document containing the link according to URI reference resolution rules. Do not concatenate strings with slashes manually, as that breaks when `href` is path-relative, query-relative, or contains a fragment.

Examples of both forms:

| Href | Interpretation |
|---|---|
| `https://api.example.test/api/v2/purchases/42` | Absolute URI |
| `/api/v2/purchases/42` | Absolute path relative to the current origin |
| `purchases/42` | Path relative to the current base URI |
| `?page=2` | Replaces the query of the base URI |
| `#details` | Fragment reference |

HTTP clients or hypermedia clients must perform standard-compliant URI resolution. In custom client code, use your platform's URI API rather than string concatenation. Traverson handles resolution from the entry point and discovered links.

On the server side, Spring HATEOAS can generate absolute or relative links depending on configuration and request context. If the application runs behind a reverse proxy or API gateway, forwarded headers must be configured properly so `href` values reflect the host, scheme, and prefix clients actually reach.

## 11. Do Not Confuse Relations with JSON Property Names

HAL uses `_links` to advertise relations, while resource data still resides in its own JSON properties.

Example:

~~~json
{
  "id": "CUS-7",
  "name": "Nguyen An",
  "_links": {
    "self": {
      "href": "/customers/CUS-7"
    },
    "orders": {
      "href": "/customers/CUS-7/orders"
    }
  }
}
~~~

`name` is a data property. `orders` is a relation. The client looks up the relation inside `_links`, not a field named `orders` in the data payload.

An API can rename data fields across versions or projections while keeping relations stable. Conversely, relations can be added without altering the primary data schema.

When consuming HAL, parse responses according to the hypermedia structure rather than hardcoding JSONPaths like `$.orders.href` when the API actually advertises the link at `$._links.orders.href`.

## 12. When a Relation Does Not Appear

Not every response contains every relation. A link may be absent because:

- The resource does not have that relationship.
- The action is invalid in the current state.
- The current user is not permitted to see that capability.
- The endpoint or feature is disabled in configuration.
- The current API version does not support that capability.

Clients must handle absence semantically. For example, if `cancel` is absent, the client can hide the cancel button. If `next` is absent, the client stops paging.

Do not invent a fallback URI when a relation is missing. Guessing paths bypasses the server's capability advertisement and can cause the client to call unsupported endpoints.

If a relation required by a use case's contract is missing, the client should fail with a clear protocol error or transition to an unsupported state. Do not turn every missing optional relation into a fatal error.

## 13. URIs Change While Relations Stay Stable

Suppose version 1 of the API advertises:

~~~json
{
  "_links": {
    "orders": {
      "href": "/orders"
    }
  }
}
~~~

After the server changes routes:

~~~json
{
  "_links": {
    "orders": {
      "href": "/api/v2/purchases"
    }
  }
}
~~~

The client still looks up the `orders` relation. It does not need to know that the path changed from `/orders` to `/api/v2/purchases`.

This is the main benefit of relation-driven navigation: the server can reorganize URI structure without forcing client updates, provided that:

- The entry point continues to be supplied or configuration is updated intentionally.
- The relation preserves compatible semantics.
- The new `href` is reachable from the client.
- Media types and representation structures remain within what the client supports.
- Access permissions and HTTP semantics do not break the contract.

Hypermedia alone does not guarantee full compatibility. If the server renames the `orders` relation to `purchases` without maintaining an alias or version compatibility, older clients still fail to find the relation. If the response payload changes incompatibly, clients still need upgrades. Hypermedia reduces coupling to URI topology; it does not eliminate the need for version and contract management.

## 14. HAL-FORMS and Affordances for Operations

A basic HAL link tells the client the target URI and relation. It does not necessarily describe the full HTTP method or request body of an operation.

If the API needs to advertise operation forms, it can use HAL-FORMS or appropriate affordances. HAL-FORMS adds `_templates` to describe methods, targets, content types, and input properties.

Abbreviated example:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    }
  },
  "_templates": {
    "cancel": {
      "method": "put",
      "target": "/orders/ORD-42/cancellation",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "required": true,
          "type": "text"
        }
      ]
    }
  }
}
~~~

The client can pick the `cancel` template, read its method and properties, and send a request matching the advertised metadata. Never assume that having a `self` relation implies permission to `PUT` or `DELETE` the resource.

Traverson primarily supports navigating link relations. If a client needs to render forms from HAL-FORMS, it needs a HAL-FORMS-aware parser or client; do not assume Traverson automatically builds UIs or executes arbitrary templates.

## 15. Security: Links Are Not Access Permissions

Having the server advertise or omit links helps clients understand current capabilities, but it does not replace authorization.

For example, a manager's response may include an `approve` relation, whereas a regular employee's response omits it. That is contextual affordance advertisement. Even so, the approval endpoint must still enforce authorization when receiving a request.

Clients should also avoid trusting that every received `href` is automatically safe to call. Apply the application's network and security policies:

- Call only schemes and hosts permitted by client policy.
- Do not automatically forward access tokens to different hosts without explicit authentication rules.
- Handle redirects according to security policy.
- Do not place sensitive data into URI templates or query strings when inappropriate.
- Verify TLS and server identity as with any HTTP request.

If the server advertises an absolute link to a different service host, the client must decide whether to trust that host and how to transmit credentials. Hypermedia provides addresses and semantics; it does not replace trust policy.

Traverson allows sending headers on requests within a traversal. For example, if the API requires a bearer token:

~~~java
import org.springframework.http.HttpHeaders;

HttpHeaders headers = new HttpHeaders();
headers.setBearerAuth(accessToken);

CollectionModel<EntityModel<OrderSummary>> securedOrders =
    traverson.follow("orders")
        .withHeaders(headers)
        .toObject(orderCollectionType);
~~~

Send credentials only to the entry point and hosts allowed by the client's security policy. If a link points to another host, decide explicitly whether authentication headers should be forwarded.

## 16. Caching and Stale Links

Clients can cache representations or links to reduce requests. However, links can become stale when resources are deleted, permissions change, or the API evolves.

Guidelines:

- Respect response cache headers.
- Do not cache user-permission-dependent links indefinitely.
- Handle `404`, `410`, `401`, and `403` when following stale links.
- When receiving an error indicating a resource or relation is no longer valid, return to the entry point or reload the parent representation if the use case allows.
- Do not construct a fallback URI from an ID when a stale link fails.

A previously seen link is not proof that a resource still exists. The server remains the source of truth for current state.

With pagination, data can change between two `next` calls. If the API uses cursors or snapshot tokens, the client must preserve the token via server-provided links rather than reconstructing it.

## 17. Testing Clients Independently of URI Topology

A good test proves that the client actually follows relations and `href` values. Set up a mock server returning an entry point whose collection URI intentionally differs from any route the client might guess:

~~~json
{
  "_links": {
    "orders": {
      "href": "/internal-route-that-client-does-not-know"
    }
  }
}
~~~

The client test should assert that the subsequent request goes to that exact `href`. If a test only checks that the client calls `/orders`, it reinforces hardcoding instead of protecting hypermedia behavior.

With Traverson, you can use a mock HTTP server or an appropriate client-level mock to return a sequence of HAL responses. Verify:

1. The first request goes to the entry point.
2. The client reads the `orders` relation.
3. The next request goes to the `href` returned by the server.
4. The client does not construct paths from relation names or IDs.
5. When an optional relation is absent, the client handles it per the use case.
6. When a `next` link appears, the client follows its exact `href` and preserves the query context advertised by the server.

Traverson lets you swap out the default `RestOperations` via **`setRestOperations(...)`**. That allows tests to bind `MockRestServiceServer` to the `RestTemplate` given to Traverson and verify that requests hit the exact `href` returned by the mock server. This testing approach directly proves the client does not depend on guessed routes.

## 18. Testing the Server Contract with MockMvc

On the server side, test that relations are advertised properly and `href` values are generated from current mappings:

~~~java
import org.springframework.hateoas.MediaTypes;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.orders.href").exists());
~~~

Checking `self` and association relations:

~~~java
mockMvc.perform(get("/api/v2/purchases/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists());
~~~

In real tests, avoid hardcoding internal paths when the goal is to verify that clients can discover URIs. Assert that links exist, have the right relations, and point to reachable resources. If a test needs to verify specific routing, keep that in a separate server routing test.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating URLs from IDs | Client couples to route structure | Follow `self` or the appropriate relation |
| Hardcoding collection paths | Server route changes break clients | Start from the entry point and look up relations |
| Incrementing `page` and building query strings manually | May lose filters or cursors | Follow `next`/`prev` relations |
| Building query strings manually | Depends on parameter names and encoding | Expand server-advertised URI templates |
| Treating relation names as URI paths | Confuses semantics with addresses | Look up relations in `_links` and use `href` |
| Assuming a relation is always present | Breaks on optional capabilities or state changes | Check links as optional |
| Treating `self` as permission to mutate | Client calls wrong method or gets rejected | Use affordances/templates and handle responses |
| Concatenating strings to resolve relative URIs | Can resolve base URIs incorrectly | Use a URI resolver or hypermedia client |
| Trusting every host in absolute links | Risk of leaking credentials to wrong hosts | Enforce a trust policy |
| Caching links indefinitely | Follows stale links to invalid resources | Respect cache policies and handle errors |
| Tests asserting only fixed URLs | Fails to detect URI hardcoding in clients | Mock unexpected `href` routes and verify client follows links |

## 20. Workflow for Building a Hypermedia Client

When writing a client for a REST API powered by Spring HATEOAS, follow this sequence:

1. Configure a stable entry point for the deployment environment.
2. Request a media type supported by the API, such as `application/hal+json`.
3. Parse the response and look up the needed relations.
4. Follow server-provided `href` values using an HTTP client or Traverson.
5. Use `IanaLinkRelations` for standard relations and documented relations for custom semantics.
6. Expand URI templates using a URI Template library instead of string concatenation.
7. Follow `next`, `prev`, and other server-advertised navigation links.
8. Handle missing optional relations according to the use case.
9. When request bodies or actions must be described, use affordances/HAL-FORMS and a matching parser.
10. Apply authentication, trust policy, timeouts, retries, and caching policies to link-following requests.
11. Test using `href` values that differ from routes the client might guess.
12. Keep relations stable and manage representation changes as an API contract.

Avoiding hardcoded URIs decouples business logic from server routing structure. Clients still know which relations they need, while letting the server advertise concrete URIs, query templates, and navigation links. Spring HATEOAS helps the server generate those links, and Traverson helps clients follow them. When relations retain stable semantics, `href` values are used directly, and missing links are handled deliberately, the API can evolve its topology with minimal impact on clients.

## References

- [Spring HATEOAS Reference Documentation – Client-side support and Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Traverson API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [EntityModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [RFC 6570 – URI Template](https://www.rfc-editor.org/rfc/rfc6570)
