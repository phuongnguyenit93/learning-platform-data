# Hard-coding URIs on the client

A REST client typically starts with a URI to find the API entry point. From there, the server can provide links that allow the client to navigate to collections, related resources, and next actions. The anti-pattern appears when the client ignores those links and instead builds URIs itself from fixed strings, controller names, path structures, or pagination rules that the server has not published.

For example, the client constructs the path `/api/v1/orders/42` from a base URL and an order ID. This approach makes the client depend on the server's route structure. When the server moves the resource to `/orders/42`, changes a prefix, adds a gateway, or alters the collection structure, the client can break even though the business semantics remain unchanged.

HATEOAS resolves this dependency by having the server publish links by relation. The client knows the meaning it is looking for, such as `orders`, `self`, `customer`, `next`, or `cancel`, and uses the returned URI. With Spring HATEOAS, `Traverson` supports traversing relations in a representation; `Link` and `LinkDiscoverer` support reading, inspecting, and expanding links.

This lesson explains why hard-coding URIs is an anti-pattern, which parts of client configuration still need to be known upfront, and how to build a Spring client that uses server-provided links to adapt when URIs change.

## Objectives

After this lesson, you will be able to:

- Identify common forms of URI hard-coding in REST clients.
- Explain the coupling between the client and the server's route structure.
- Distinguish between an API entry point that needs to be configured and resource URIs that should be discovered dynamically.
- Traverse relations using `Traverson` in Spring HATEOAS.
- Read links from `EntityModel` or `CollectionModel` and invoke the target URI.
- Expand URI templates from links provided by the server.
- Use `next`, `self`, `customer`, and action relations instead of assembling paths manually.
- Design clients to handle missing links and HTTP errors.
- Test clients when the server changes URIs while preserving relation semantics.

## Anti-pattern: client-constructed URIs

Suppose an application has an order management API. The client knows the base URL, then manually concatenates the path and ID:

~~~java
String url = apiBaseUrl + "/api/v1/orders/" + orderId;

Order order = restTemplate.getForObject(url, Order.class);
~~~

Or the client stores routes in constants:

~~~java
static final String ORDERS_PATH = "/api/v1/orders";
static final String ORDER_PATH = ORDERS_PATH + "/{id}";
~~~

At a small scale, this code looks simple. However, the client knows too many implementation details of the server:

- The `/api/v1` prefix is a route structure chosen by the server.
- `/orders/{id}` is an internal routing rule embedded into the client.
- The client assumes the ID is placed directly in the path.
- The client must know how to build the URI for every operation.
- The client may have to change in lockstep with the server even when the business contract has not changed.

If the server changes from:

~~~text
/api/v1/orders/42
~~~

to:

~~~text
/commerce/orders/42
~~~

the client still calls the old URI and receives `404 Not Found`. The problem does not lie in the order data or the business logic for reading an order. The client is tightly coupled to the old route.

### Common forms of hard-coding

| Form | Example | Risk |
|---|---|---|
| Concatenating paths from IDs | `"/orders/" + id` | Depends on URI structure and ID placement |
| Storing routes in constants | `ORDERS_PATH = "/api/v1/orders"` | Every route change requires updating and releasing the client |
| Guessing related endpoints | Inferring `/orders/42/customer` from `/orders/42` | The server may use a different resource or route |
| Building pagination URLs manually | `"?page=" + (page + 1)` | Ignores server pagination rules and filters |
| Replacing version substrings | Changing `/v1/` to `/v2/` | Assumes the new version preserves the old path structure |
| Constructing action URIs manually | `"/orders/" + id + "/cancel"` | Cannot tell whether the action is available for the current resource |
| Relying on segment order | Splitting `/orders/42` to extract `42` and assemble another route | Depends on URI formatting instead of semantics |

All of these approaches force the client to understand the server's URI structure. If a route changes, the client must be updated even though the link relations and resource semantics may remain intact.

## Why does hard-coding URIs cause coupling?

A URI is the identifier of a resource, whereas a route is an implementation choice. When the client constructs URIs itself, it turns the route into part of an implicit contract. This leads to several consequences:

1. **Coordinated releases:** the server and all clients may have to be deployed at the same time.
2. **Difficulty introducing a gateway:** when adding a reverse proxy or migrating services, prefixes and path structures may change.
3. **Difficulty with conditional navigation:** the client assumes an action exists rather than recognizing the capabilities advertised by the server.
4. **Duplicated logic:** multiple clients build URIs using different rules.
5. **Harder API evolution:** it becomes difficult for the server to reorganize resources or routes without breaking older clients.
6. **Pagination and filtering drift:** clients calculating the next URL themselves can drop sort parameters, filters, cursors, or pagination tokens.

The diagram below illustrates the difference:

~~~mermaid
flowchart TD
    subgraph A["Client constructs URIs manually"]
      A1["Knows route /api/v1/orders/{id}"]
      A2["Concatenates ID and query"]
      A3["Calls guessed URI"]
      A1 --> A2 --> A3
    end
    subgraph B["Client traverses hypermedia"]
      B1["Calls API entry point"]
      B2["Reads orders relation"]
      B3["Follows server-provided href"]
      B4["Reads self / next / customer relation"]
      B1 --> B2 --> B3 --> B4
    end
~~~

In the second approach, the client still understands the API's vocabulary, but does not need to know the concrete route for each resource.

## What does the client still need to know upfront?

HATEOAS does not eliminate all configuration. A client needs to know how to start and how to interpret the protocol:

- **API entry point:** a root URI or discovery address provided via environment configuration, DNS, a service registry, or integration documentation.
- **Media type:** the hypermedia format supported by the client, for example `application/hal+json`.
- **Authentication:** how to obtain and send credentials according to the security contract.
- **Relation semantics:** the meaning of standard IANA relations or documented extension relations.
- **Business data:** the input data and business rules the client needs to send.

What should be avoided is hard-coding every resource and action URI behind the entry point. A client typically needs a stable entry point to bootstrap; after that, it should follow links advertised by the server.

Example of environment-based entry point configuration:

~~~yaml
remote:
  orders:
    entry-point: https://api.example.com/
~~~

This value is deployment configuration, not the route of an individual resource. Each environment can specify a different entry point without requiring client code changes.

Examples of HATEOAS should not be used as an excuse to skip configuration or discovery. If the entry point URI itself changes without a stable discovery mechanism, the client will still need to be updated or receive new configuration.

## Server publishes links for client discovery

An API root can advertise the orders collection:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/"
    },
    "orders": {
      "href": "https://api.example.com/commerce/orders"
    }
  }
}
~~~

The client only needs to know the `orders` relation. It does not need to know the `/commerce/orders` route.

The collection can publish pagination links:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/commerce/orders?page=0&size=20"
    },
    "next": {
      "href": "https://api.example.com/commerce/orders?page=1&size=20"
    }
  }
}
~~~

If the server switches its pagination structure to cursor-based pagination:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/commerce/orders?cursor=eyJvZmZzZXQiOjB9"
    },
    "next": {
      "href": "https://api.example.com/commerce/orders?cursor=eyJvZmZzZXQiOjIwfQ"
    }
  }
}
~~~

the client still follows the `next` relation. It does not need to know that the server switched from `page` to `cursor`, nor does it have to compute the next token itself.

An order resource can publish:

~~~json
{
  "id": "42",
  "status": "SUBMITTED",
  "_links": {
    "self": {
      "href": "https://api.example.com/commerce/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/parties/7"
    },
    "cancel": {
      "href": "https://api.example.com/commerce/order-cancellations/42"
    }
  }
}
~~~

The client looks up `customer` to view the customer and `cancel` to discover the cancellation action. The links can point to completely different routes, yet the relations continue to express the meaning.

## Traversing relations with Traverson

Spring HATEOAS provides `Traverson` for clients that want to traverse a chain of link relations. `Traverson` starts from an entry point URI and a media type, then looks up the next relation in the received representation.

For example, the API root publishes an `orders` link. The client uses `Traverson` to fetch the collection:

~~~java
import java.net.URI;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

URI entryPoint = URI.create("https://api.example.com/");

Traverson traverson = new Traverson(
    entryPoint,
    MediaTypes.HAL_JSON
);

ParameterizedTypeReference<CollectionModel<EntityModel<Order>>> responseType =
    new ParameterizedTypeReference<>() {};

CollectionModel<EntityModel<Order>> orders =
    traverson.follow("orders").toObject(responseType);
~~~

The client knows the `orders` relation and the HAL media type. `Traverson` loads the API root, locates the link with the `orders` relation, and calls the discovered URI to deserialize the collection.

`Traverson` is a synchronous client built on top of a blocking HTTP client. It is suitable for Spring MVC applications or synchronous tasks. For reactive flows, use `WebClient` configured with hypermedia decoders and follow the same principle: read the relation, extract the href, and invoke the URI published by the server.

In a real application, retrieve `entryPoint` from configuration instead of placing a fixed URL in source code. `Order` in the example is a DTO holding business data; `EntityModel<Order>` holds the additional links returned by the server.

### Following the next link instead of calculating pages

If the collection returns a `next` relation, the client can follow that relation:

~~~java
CollectionModel<EntityModel<Order>> nextPage =
    traverson.follow("orders", "next")
        .toObject(responseType);
~~~

The relation chain `orders`, `next` means: start from the API root, follow the `orders` collection link, and from the collection follow the `next` link. The client does not construct a query string and does not need to know whether the server uses offsets, page numbers, or cursors.

If there is no `next` relation, the client should interpret that the current representation does not advertise a next page. Do not infer the next URL by incrementing a page number.

### Reading links from EntityModel

Once you have an `EntityModel<Order>`, you can retrieve links by relation:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

EntityModel<Order> orderModel = orders.getContent().iterator().next();

Link self = orderModel.getRequiredLink(IanaLinkRelations.SELF);
Link customer = orderModel.getRequiredLink("customer");
~~~

Retrieving the first element assumes the collection is non-empty. In a real application, check `orders.getContent().isEmpty()` or select an item based on business data before reading links.

`getRequiredLink()` is appropriate when the contract guarantees the relation must be present. If a link may be absent, use `getLink()` to receive an `Optional<Link>` and handle the missing-link case:

~~~java
orderModel.getLink("cancel").ifPresent(link -> {
    // Display or execute the cancellation flow when the relation is advertised.
});
~~~

Do not use `getRequiredLink()` for actions that depend on permissions or state if the action may be omitted. If a relation is required by contract and the server omits it, that is a contract violation that should be detected.

## Calling the URI provided in a link

The client does not need to concatenate paths to call a related resource. It can use the received href directly:

~~~java
import java.net.URI;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

Link customerLink = orderModel.getRequiredLink("customer");
URI customerUri = customerLink.toUri();

ResponseEntity<EntityModel<Customer>> response =
    restTemplate.exchange(
        customerUri,
        HttpMethod.GET,
        HttpEntity.EMPTY,
        new ParameterizedTypeReference<EntityModel<Customer>>() {}
    );
~~~

This example assumes `RestTemplate` has been configured with message converters supporting HAL and the required hypermedia types. Spring HATEOAS provides `HypermediaRestTemplateConfigurer` to register the appropriate hypermedia converters. When configuring the client, ensure requests send `Accept: application/hal+json` and that converters can deserialize links.

If the application uses `WebClient`, the principle is the same: extract the URI from `Link`, then pass that URI to the request builder. Configure hypermedia decoders so `EntityModel` or `CollectionModel` can be read from HAL responses.

Do not modify a server-provided URI by appending path segments. If you need to expand a template, use the URI template published by the server.

## Handling server-provided URI templates

A link can be a URI template rather than a complete URI:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.com/commerce/orders{?status,createdAfter}",
      "templated": true
    }
  }
}
~~~

The client does not need to guess query parameter names or encoding rules. It reads the link and fills in the advertised variables:

Assume `orderCollection` is an `EntityModel` or hypermedia model deserialized from a representation containing the `search` relation:

~~~java
import java.util.Map;

import org.springframework.hateoas.Link;

Link search = orderCollection.getRequiredLink("search");

String searchUri = search.expand(Map.of(
    "status", "OPEN",
    "createdAfter", "2026-01-01"
)).getHref();
~~~

After expanding, the client sends a request to `searchUri`. If the server changes query parameters or the template structure, the server updates the link; the client only needs to understand the semantics of the relation and the documented variables.

Do not manually append query strings to an existing href. String concatenation can produce duplicate query parameters, encode characters incorrectly, or break a URI template.

## Actions must also be discovered, not guessed

A client should not construct an action URI from a resource URI:

~~~java
// Anti-pattern: client guesses the order cancellation route.
String cancelUri = apiBaseUrl + "/orders/" + orderId + "/cancel";
restTemplate.postForLocation(cancelUri, request);
~~~

The server can advertise the `cancel` relation when the action is available:

~~~json
{
  "id": "42",
  "status": "SUBMITTED",
  "_links": {
    "self": {
      "href": "/commerce/orders/42"
    },
    "cancel": {
      "href": "/commerce/order-cancellations/42"
    }
  }
}
~~~

The client looks up the relation and uses the link:

~~~java
orderModel.getLink("cancel").ifPresent(cancelLink -> {
    URI cancelUri = cancelLink.toUri();
    // Send request to the URI published by the server.
});
~~~

A link relation alone does not fully describe the HTTP method or body. If the client needs to know how to execute the action, the server can publish affordances using Spring HATEOAS APIs and an appropriate media type, such as HAL-FORMS. The client reads the affordance to learn the method, input properties, and target.

The absence of a `cancel` link can mean the action is unavailable for the current resource or principal. The client should hide the corresponding operation or display an appropriate message. The server must still enforce authorization and state checks when receiving the request; a link is not a security boundary.

## Standard relations and custom relations

The client needs to know the semantics of a relation, but does not need to know how its href is structured. Prefer standard IANA relations when their meaning fits, for example:

- `self`: the current resource.
- `next`: the next page.
- `collection`: a related collection.
- `item`: an item in a collection.
- `help`: help documentation.

If the API uses custom relations, define stable relation URIs and document their semantics. The client needs to understand the published vocabulary, but should not depend on the target URL.

For example, `https://api.example.com/rels/approval` identifies an approval relation. The link's href might be `/workflow/approvals/42` today and `/approvals/42` in a later deployment. As long as the semantics remain unchanged, the client still looks for the `approval` relation and follows the new href.

Do not use `LinkRelationProvider` in a way that couples the client to class names or routes. The provider helps the server generate consistent relations; the client should rely only on the published relations and documented contract.

## Cases where hard-coding URIs is still reasonable

Not every URI appearing in a client is an anti-pattern. Some URIs belong to configuration or the bootstrap contract:

| URI or value | Can it be configured statically? | Reason |
|---|---|---|
| API entry point | Yes | The client needs a starting point or discovery URI |
| Identity provider / token endpoint URI | Yes, via security configuration | Provided by OAuth/OIDC configuration or discovery metadata |
| Standard IANA relation URI | Can be known in code | It is stable vocabulary, not a specific resource route |
| Extension relation URI | Can be known via contract | It is a semantic identifier, not the href of a specific resource |
| Individual order/customer URI | Should not be constructed | Server publishes it via links |
| Next page URI | Should not be calculated | Server publishes the `next` relation |
| `cancel` action URI | Should not be guessed | Server advertises it based on current capability |
| Query/template URI | Should not be built from assumptions | Server provides the template and variables |

An entry point can be configured per environment. If the API publishes a `service-desc`, `describedby`, or discovery documentation relation, the client can follow that link to learn more about the contract.

## Handling missing links and navigation errors

A HATEOAS client needs to distinguish between three cases:

1. **Optional relation is absent:** the related action or resource is currently unavailable. The client should not fabricate a fallback URI.
2. **Required relation is absent:** the response may violate the contract. The client should log or surface a clear integration error.
3. **Link is present, but the request fails:** permissions, state, or resource conditions may have changed after the representation was produced. The client handles the HTTP status as usual.

Example with an optional relation:

~~~java
orderModel.getLink("cancel")
    .ifPresentOrElse(
        link -> showCancelAction(link),
        () -> hideCancelAction()
    );
~~~

This is pseudo-code illustrating a UI flow; `showCancelAction` and `hideCancelAction` are application functions. In a real client, avoid caching action links indefinitely because resource state can change.

Do not automatically try a guessed URI when a relation is missing. Doing so reintroduces route coupling and can bypass the server's intended capability advertisement.

## Testing to detect URI coupling

A useful testing technique is to change hrefs in hypermedia fixtures while keeping the relations unchanged. A well-behaved client will continue to work because it looks up relations rather than matching routes.

For example, two API roots with the same semantics but different hrefs:

~~~json
{
  "_links": {
    "orders": {
      "href": "https://api.example.com/commerce/orders"
    }
  }
}
~~~

and:

~~~json
{
  "_links": {
    "orders": {
      "href": "https://gateway.example.net/store/order-collection"
    }
  }
}
~~~

The client only requests the `orders` relation, so both representations are valid as long as the target satisfies the documented semantics.

On the server side, a MockMvc test should verify that the relation and href are published:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiRootLinksTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publishesOrdersRelation() throws Exception {
        mockMvc.perform(get("/")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.orders.href").exists());
    }
}
~~~

On the client side, you can use a mock server returning HAL fixtures with altered hrefs and verify that the client still calls the expected link. A contract test should verify:

- The client depends only on the API entry point and documented relations.
- The client does not concatenate `/orders/{id}` or `/cancel`.
- The client uses the href provided by the server.
- The client follows `next` instead of incrementing page numbers itself.
- The client handles missing optional relations.
- The client does not infer HTTP methods solely from relations.
- The client continues working when hrefs change while relation semantics remain the same.

Do not write tests that assert an href always equals a specific route if the goal is to verify that the client is decoupled from routes. The server side may have contract tests for current URIs, while the client side should test relation lookup and link traversal.

## Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Building URIs from base URL and ID | Client depends on route structure | Follow `self` or the appropriate relation link |
| Storing full paths in constants | Every route change forces a client release | Configure only the entry point; discover resources via links |
| Constructing the next page URL manually | Loses server-managed filters, cursors, or sorting | Follow the `next` relation |
| Guessing action URIs from resource names | Calls non-existent or unavailable actions | Look up relations/affordances published by the server |
| Replacing `/v1` with `/v2` | Assumes new version routes and semantics match the old ones | Discover the next version link or configure versioning per contract |
| Treating a relation as an HTTP method | Sends the wrong method or payload | Read the affordance or operation documentation |
| Treating every link as required | Client fails when optional actions are omitted | Use `getLink()` for optional relations |
| Guessing a URI when a link is absent | Bypasses server capability advertisement and reintroduces coupling | Handle missing links according to semantics |
| Caching action links for too long | Client may use stale links | Refresh the representation and handle HTTP errors |
| Failing to configure hypermedia converters | Cannot deserialize `EntityModel` or HAL | Register appropriate converters/decoders |
| Hard-coding undocumented custom relations | Client and server interpret the relation differently | Publish the relation URI and its semantics |

## Takeaways

Hard-coding URIs on the client turns the server's route structure into an implicit contract, making path, gateway, or pagination changes likely to break integrations. The client still needs an API entry point and must understand the media type, authentication, and relation semantics; beyond that, it should discover resource and action URIs from links advertised by the server. Spring HATEOAS `Traverson` supports traversing relations, while `EntityModel` and `Link` let you extract hrefs and invoke related resources. Follow `next` instead of computing pages, follow `cancel` instead of guessing routes, expand server-provided URI templates, and test that the client keeps working when hrefs change while relation semantics stay the same.

## References

- [Spring HATEOAS – Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson)
- [Spring HATEOAS – Client-side Support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client)
- [Spring HATEOAS – Traverson API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [Spring HATEOAS – Link API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
