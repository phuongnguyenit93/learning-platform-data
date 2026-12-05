# Navigating by Relation

A REST client usually starts from a known address and then needs to find a collection, an item, the next page, or a business operation. If the client manually constructs URLs like `/api/orders/42/approval`, it has to know the path structure and will easily break when the server changes its mappings. Hypermedia solves this problem by having the server publish links along with link relations describing the meaning of each target.

In Spring HATEOAS, a client can use `Traverson` to start from an entry point URI and step through relations sequentially. `Traverson` reads the representation, finds a link by relation, sends the next request, and can convert the final result into a Java object. When only extracting a link from already-received JSON, `LinkDiscoverer` provides an API to find links by relation.

This lesson focuses on how a client navigates by relation: understanding the entry point, distinguishing relations from URIs, using `Traverson.follow(...)`, expanding URI templates, accessing embedded items, reading typed results, handling optional links, using `LinkDiscoverer`, and testing navigation behavior.

## 1. Why Should Clients Navigate by Relation?

Suppose an orders API publishes:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders"
    },
    "search": {
      "href": "https://api.example.com/api/orders/search"
    }
  }
}
~~~

The client knows the `search` link is the search entry point because the relation carries that semantic meaning. The client does not need to build the path manually by appending `/search` to the collection URI.

When the API changes the path from `/api/orders` to `/v2/order-collection`, the server only needs to publish the new `href`. The client continues to look up the `search` relation and follow the returned URI.

~~~mermaid
flowchart TD
    A["API entry point"] -->|"orders"| B["Orders collection"]
    B -->|"search"| C["Search resource"]
    C -->|"byStatus"| D["Search result"]
    D -->|"next"| E["Next page"]
    D -->|"self"| F["Current result"]
~~~

Navigating by relation creates a clear boundary:

- The server is responsible for publishing appropriate links and relations.
- The client understands the relation to choose the next step.
- The client uses the `href` provided by the server to send the request.
- Internal URI structures can change without forcing the client to modify its navigation logic.

The client still needs to know the initial entry point URI and the relation vocabulary it understands. Hypermedia reduces coupling to intermediate URIs; it does not completely eliminate starting point configuration or the need to understand business semantics.

## 2. Distinguishing Relation and href

A link has two important components:

| Component | Role | Example |
| --- | --- | --- |
| Relation | Describes the relationship between the current resource and the target resource | `orders`, `next`, `search`, `self` |
| `href` | The concrete address to access the target resource | `https://api.example.com/api/orders` |

A relation is not an endpoint name. `orders` can point to `/api/orders`, `/v2/order-collection`, or another URI. The client only needs to find the right relation.

IANA relations such as `self`, `next`, `prev`, `first`, and `last` have registered semantics. An API can also use extension relations such as `https://api.example.com/rels/approve`. With HAL, extension relations can be represented using a CURIE, such as `acme:approve`.

Clients need to distinguish standard relations from custom relations:

- For standard relations, the client can reuse the shared understanding defined in the IANA registry.
- For custom relations, the client must know the API's vocabulary or read the corresponding documentation/profile.
- A relation does not by itself describe the HTTP method, request body, or permission to perform an action; when needed, the client must inspect affordances or media type metadata.

## 3. Initializing Traverson from an API Entry Point

`Traverson` belongs to the `org.springframework.hateoas.client` package. The constructor takes a root URI and a list of media types that the client wants to use. For HAL, use `MediaTypes.HAL_JSON`:

~~~java
import java.net.URI;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

URI apiRoot = URI.create("https://api.example.com/api/");

Traverson traverson = new Traverson(
        apiRoot,
        MediaTypes.HAL_JSON
);
~~~

The entry point URI is the starting point that the client application must configure or obtain from another bootstrap mechanism. After retrieving the first representation, `Traverson` uses relations to discover subsequent URIs.

The media type passed to the constructor is used to set the `Accept` header for requests. The server needs to return a representation compatible with that media type. If the API uses HAL, responses typically have `_links` and `_embedded` structures.

`Traverson` includes `HalLinkDiscoverer` by default to locate links in HAL. For other media types, you need to register the corresponding converter and link discoverer.

## 4. Navigating Across Multiple Relations with follow

The `follow(...)` method accepts one or more relations. Each relation is a navigation step; `Traverson` reads the current representation, finds the link for the next relation, and sends a request to the target.

Example of a movie API with the relation chain `movies`, `movie`, `actor`:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

Traverson traverson = new Traverson(
        URI.create("https://api.example.com/"),
        MediaTypes.HAL_JSON
);

Map<String, Object> parameters = Map.of("user", 27);

String actorName = traverson
        .follow("movies", "movie", "actor")
        .withTemplateParameters(parameters)
        .toObject("$.name");
~~~

This example assumes that the `movie` and `actor` links in the API have URI templates containing the `user` variable. `Traverson` follows the three relations in sequence, expands templates with matching variables, and then extracts the `name` field from the final representation using JSONPath.

Each step can be written separately for clarity:

~~~java
var traversal = traverson.follow("movies");
traversal = traversal.follow("movie");
traversal = traversal.follow("actor");

String actorName = traversal.toObject("$.name");
~~~

`follow(...)` can be chained. A chain of multiple relations corresponds to multiple resource reads during navigation. Therefore, keep the hop count reasonable and avoid repeating traversals for every data row if the API can return an appropriate collection from the start.

## 5. Using Relations with URI Templates

A link can contain a URI template, for example:

~~~json
{
  "_links": {
    "byStatus": {
      "href": "https://api.example.com/api/orders/search{?status,page,size}",
      "templated": true
    }
  }
}
~~~

`templated: true` indicates that the client needs to supply values for the variables before sending the request. The client does not need to manually append `?status=` or guess the order of query parameters.

`withTemplateParameters(Map)` passes a map of variables to the traversal:

~~~java
import java.util.Map;

Integer totalElements = traverson
        .follow("orders", "search", "byStatus")
        .withTemplateParameters(Map.of(
                "status", "PENDING",
                "page", 0,
                "size", 20
        ))
        .toObject("$.page.totalElements");
~~~

This example assumes the API root has an `orders` relation, the collection has a `search` relation, and the search resource has a `byStatus` relation with the corresponding variables. The map is applied to templated URIs encountered during the traversal. If multiple hops share the same variable name but need different values, use `Hop` to configure each step individually.

## 6. Configuring Parameters for a Single Hop with Hop

`Hop` represents a navigation step and allows attaching per-hop template parameters. The static method `rel(...)` helps create a hop by relation:

~~~java
import static org.springframework.hateoas.client.Hop.rel;

Integer totalElements = traverson
        .follow("orders")
        .follow("search")
        .follow(rel("byStatus")
                .withParameter("status", "PENDING")
                .withParameter("page", 0)
                .withParameter("size", 20))
        .toObject("$.page.totalElements");
~~~

`withParameter(...)` returns a new `Hop` and can be chained multiple times. If you already have a map, use `withParameters(map)`. This is useful when a traversal involves multiple search resources and each hop requires a different set of variables.

Example:

~~~java
import static org.springframework.hateoas.client.Hop.rel;

var traversal = traverson
        .follow("catalog")
        .follow(rel("search")
                .withParameter("category", "books"))
        .follow(rel("offers")
                .withParameter("currency", "VND"));
~~~

Here, `category` applies only to the `search` hop, while `currency` applies to the `offers` hop. The client does not need to know how variables are assembled into the query string; `Traverson` expands the URI template of the discovered link.

## 7. Traversing Embedded Items in HAL

HAL can embed items inside `_embedded`. Each item typically has its own `self` link:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders"
    }
  }
}
~~~

If the client wants to open the first item, it can use a JSONPath expression to retrieve the `href` of the self link:

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.EntityModel;

ParameterizedTypeReference<EntityModel<OrderDto>> orderType =
        new ParameterizedTypeReference<>() {};

EntityModel<OrderDto> order = traverson
        .follow("orders")
        .follow("$._embedded.orders[0]._links.self.href")
        .toObject(orderType);
~~~

`follow(...)` accepts both relation names and JSONPath expressions starting with `$`. The JSONPath in the example selects `self.href` of the first element in `_embedded.orders`; the next hop sends a request to that URI.

JSONPath is useful when you need to access an embedded item and the representation does not publish a separate relation for each item at the collection level. However, this expression depends on the HAL structure of the response. If the server can provide an appropriate link relation or the client can process `CollectionModel` and then follow the item's self link, those approaches are usually easier to maintain when the embedded structure changes.

## 8. Deserializing Results into EntityModel or CollectionModel

`Traverson` can return a Java object instead of a JSONPath value. For an item resource, use `EntityModel<T>` to retain both the payload and links:

The examples use the following concise order DTO:

~~~java
public record OrderDto(Long id, String status) {
}
~~~

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.core.ParameterizedTypeReference;

ParameterizedTypeReference<EntityModel<OrderDto>> orderType =
        new ParameterizedTypeReference<>() {};

EntityModel<OrderDto> order = traverson
        .follow("orders")
        .follow("$._embedded.orders[0]._links.self.href")
        .toObject(orderType);

OrderDto content = order.getContent();
var selfLink = order.getRequiredLink("self");
~~~

`ParameterizedTypeReference` retains generic type information that Java type erasure would otherwise discard. `EntityModel` is useful when the client needs both the order data and links for further navigation.

For collections, Spring HATEOAS provides `TypeReferences.CollectionModelType`:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.core.TypeReferences;

var collectionType =
        new TypeReferences.CollectionModelType<EntityModel<OrderDto>>() {};

CollectionModel<EntityModel<OrderDto>> orders = traverson
        .follow("orders")
        .toObject(collectionType);

for (EntityModel<OrderDto> item : orders) {
    OrderDto order = item.getContent();
    var self = item.getRequiredLink("self");
}
~~~

The element type must match the representation returned by the server. If the server embeds plain objects instead of entity models with their own links, the element type can be `OrderDto` instead of `EntityModel<OrderDto>`. For empty collections, generic type metadata is still important so the converter knows the element type to deserialize.

## 9. Retrieving the Final Link Instead of Loading the Target Resource

Sometimes the client only needs the link URI so it can decide when to send the request. `asLink()` returns the link found at the last relation in the traversal chain:

~~~java
import java.net.URI;

import org.springframework.hateoas.Link;

Link nextPage = traverson
        .follow("orders")
        .follow("next")
        .asLink();

URI nextPageUri = URI.create(nextPage.getHref());
~~~

If the final link is a URI template and you want to preserve the template, use `asTemplatedLink()`:

~~~java
Link searchTemplate = traverson
        .follow("orders")
        .follow("search")
        .follow("byStatus")
        .asTemplatedLink();
~~~

Distinguishing the terminal operations:

| Method | Result |
| --- | --- |
| `asLink()` | Final link expanded with configured template parameters |
| `asTemplatedLink()` | Final link with the URI template preserved |
| `toObject(Class)` | Deserializes the final representation into the specified type |
| `toObject(ParameterizedTypeReference)` | Deserializes a generic type |
| `toObject(JSONPath)` | Extracts a value from the final representation using JSONPath |
| `toEntity(Class)` | Returns a `ResponseEntity` with the deserialized body |

`asLink()` is useful when you need to store or forward the target URI. `toObject(...)` is appropriate when you need to fetch the content of the final resource.

## 10. Navigating Next and Previous Pages

Paginated collections typically publish `first`, `prev`, `self`, `next`, and `last`. The client does not need to increment `page` manually or build the query string:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.core.TypeReferences;

var nextPage = traverson
        .follow("orders")
        .follow("next")
        .toObject(new TypeReferences.CollectionModelType<EntityModel<OrderDto>>() {});
~~~

If you want to retrieve the next page link first, use:

~~~java
Link next = traverson
        .follow("orders")
        .follow("next")
        .asLink();
~~~

You can then continue following the URI returned by the link using a new `Traverson` traversal or an appropriate HTTP client. In normal navigation flows, keep the current resource and call `follow("next")` from that representation.

Do not assume every page has `next`. The last page typically omits this relation. Check optional links before requesting the next step. Similarly, the first page may not have `prev`.

## 11. Finding Optional Links and Handling Missing Relations

Not every link appears in every state. For example:

- `next` does not appear on the last page.
- `approve` only appears when the order can be approved.
- `edit` may not appear for read-only users.
- `search` may not be provided by a particular collection API.

If you use `Traverson` to follow a required relation that does not exist, the traversal cannot continue. When you want to handle optional links, you can use `LinkDiscoverer` to check beforehand:

~~~java
import java.util.Optional;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.client.LinkDiscoverer;

Optional<Link> next = discoverer.findLinkWithRel("next", representation);

if (next.isPresent()) {
    URI nextUri = URI.create(next.get().getHref());
    // Send the next request using the application's HTTP client.
}
~~~

With a deserialized `RepresentationModel`, you can use the model's API:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

if (page.hasLink(IanaLinkRelations.NEXT)) {
    Link next = page.getRequiredLink(IanaLinkRelations.NEXT);
    // Navigate to next.getHref().
}
~~~

Only use `getRequiredLink(...)` when the relation is a mandatory part of the contract at that step. For state-dependent relations, use APIs returning `Optional` or check `hasLink(...)`.

## 12. Using LinkDiscoverer When You Already Have a JSON Representation

`LinkDiscoverer` locates links by relation in a representation. For HAL, Spring HATEOAS provides `HalLinkDiscoverer`:

~~~java
import java.net.URI;
import java.util.Optional;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

String representation = """
{
  "_links": {
    "orders": {
      "href": "https://api.example.com/api/orders"
    }
  }
}
""";

LinkDiscoverer discoverer = new HalLinkDiscoverer();

Optional<Link> ordersLink =
        discoverer.findLinkWithRel("orders", representation);

URI ordersUri = ordersLink
        .map(Link::getHref)
        .map(URI::create)
        .orElseThrow();
~~~

`findLinkWithRel(...)` returns `Optional<Link>`. If you want to get all links with the same relation, use `findLinksWithRel(...)`. If the contract requires the link to exist, you can use `findRequiredLinkWithRel(...)`.

`LinkDiscoverer` only searches for links; it does not send HTTP requests and does not perform an entire traversal chain. Use `Traverson` when you want to traverse multiple resources, and use `LinkDiscoverer` when you need to separate link lookup from HTTP calls.

## 13. Finding Links Inside Embedded Resources

By default, link discovery in HAL focuses on links at the current representation level. If you need to search for links inside `_embedded`, `HalLinkDiscoverer` provides `inspectEmbeddeds()`:

~~~java
import java.util.Optional;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

LinkDiscoverer embeddedDiscoverer =
        new HalLinkDiscoverer().inspectEmbeddeds();

Optional<Link> embeddedSelf =
        embeddedDiscoverer.findLinkWithRel("self", representation);
~~~

When multiple embedded items share the `self` relation, `findLinkWithRel(...)` only returns the first link found. If you need to process all items, use `findLinksWithRel(...)` or deserialize the collection into a `CollectionModel` to iterate over each element.

Do not use an arbitrary `self` link in place of the desired item's link. Identify the exact embedded item before extracting its link.

## 14. Custom Relations and CURIEs in the Client

An API may publish custom relations via CURIEs:

~~~json
{
  "_links": {
    "curies": {
      "name": "acme",
      "href": "https://api.example.com/rels/{rel}",
      "templated": true
    },
    "acme:approve": {
      "href": "https://api.example.com/api/orders/42/approval"
    }
  }
}
~~~

The client needs to recognize the exact relation key represented in HAL, such as `acme:approve`. The CURIE indicates how to expand the prefix into a full relation URI. If the client uses custom relations, it must agree on the vocabulary and namespace handling with the server.

Example of finding an action link:

~~~java
import org.springframework.hateoas.Link;

Link approve = discoverer
        .findLinkWithRel("acme:approve", representation)
        .orElseThrow();
~~~

A custom relation does not by itself state the HTTP method or payload. If an action requires a request body, the client must inspect affordances or the corresponding media type contract before sending the request. Do not infer that an `approve` relation always means POST unless the API has published that contract.

## 15. Sending Headers During Traversal

Some APIs require authentication, tenant, locale, or correlation ID information. `Traverson.TraversalBuilder.withHeaders(...)` lets you attach HTTP headers to the requests in a traversal:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.hateoas.EntityModel;

HttpHeaders headers = new HttpHeaders();
headers.setBearerAuth(accessToken);
headers.set("X-Tenant", tenantId);
headers.set("Accept-Language", "vi");

EntityModel<OrderDto> order = traverson
        .follow("orders")
        .follow("$._embedded.orders[0]._links.self.href")
        .withHeaders(headers)
        .toObject(orderType);
~~~

Headers are applied to the requests of the traversal. Do not write tokens into URIs, query parameters, or logs. If a token expires between hops, the client needs to handle authentication errors and refresh the token according to the application's mechanism.

## 16. Integrating WebClient for Reactive Clients

If the application uses `WebClient` to call APIs, Spring HATEOAS provides `HypermediaWebClientConfigurer` to register encoders and decoders that support hypermedia media types:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.HypermediaWebClientConfigurer;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
class HypermediaClientConfiguration {

    @Bean
    WebClient.Builder hypermediaWebClient(
            HypermediaWebClientConfigurer configurer
    ) {
        return configurer.registerHypermediaTypes(WebClient.builder());
    }
}
~~~

Then, the client can use the configured `WebClient` to load representations from discovered links:

Assume `webClient` is an instance built from the builder above and `orderLink` is a link found in a representation:

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import reactor.core.publisher.Mono;

Mono<EntityModel<OrderDto>> order = webClient.get()
        .uri(orderLink.getHref())
        .accept(MediaTypes.HAL_JSON)
        .retrieve()
        .bodyToMono(new ParameterizedTypeReference<EntityModel<OrderDto>>() {});
~~~

`WebClient` provides reactive calls and control over the request flow. `Traverson` is an API dedicated to traversing relation chains synchronously. When using `WebClient`, the application can orchestrate its own request chain using links discovered from representations.

## 17. Replacing the HTTP Client and Configuring Requests

`Traverson` uses `RestOperations` to send requests. You can replace the default implementation by calling `setRestOperations(...)`:

~~~java
import java.net.URI;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;
import org.springframework.web.client.RestOperations;
import org.springframework.web.client.RestTemplate;

RestOperations operations = new RestTemplate();

Traverson traverson = new Traverson(
        URI.create("https://api.example.com/api/"),
        MediaTypes.HAL_JSON
);

traverson.setRestOperations(operations);
~~~

This is useful when the application needs to use an HTTP client configured with timeouts, proxies, interceptors, tracing, or authentication. Ensure the client still has message converters compatible with the media type returned by the API.

A traversal can generate multiple consecutive requests. Configure timeouts and controlled retries; do not automatically retry every error because some operations or endpoints may not be safe to resend.

## 18. Testing Client Traversal

You can test relation lookup from a HAL representation independently with a unit test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.mediatype.hal.HalLinkDiscoverer;

class LinkDiscovererTest {

    @Test
    void findsOrdersLinkByRelation() {
        String json = """
        {
          "_links": {
            "orders": {
              "href": "https://api.example.com/api/orders"
            }
          }
        }
        """;

        LinkDiscoverer discoverer = new HalLinkDiscoverer();

        Link link = discoverer
                .findRequiredLinkWithRel("orders", json);

        assertThat(link.getHref())
                .isEqualTo("https://api.example.com/api/orders");
    }
}
~~~

End-to-end traversal tests should verify that the client starts from the entry point, follows the right relations, and receives the desired resource. Example with a Spring Boot test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ClientTraversalIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void followsOrdersRelationFromApiRoot() {
        URI root = URI.create("http://localhost:" + port + "/");

        Traverson traverson = new Traverson(
                root,
                MediaTypes.HAL_JSON
        );

        Link orders = traverson
                .follow("orders")
                .asLink();

        assertThat(orders.getHref()).endsWith("/orders");
    }
}
~~~

This example assumes the test application has an API root that publishes the `orders` relation. The test requires Spring HATEOAS/HAL support and a corresponding controller or Spring Data REST endpoint. When testing multi-hop traversals, prepare data so that every relation in the chain exists.

Scenarios to test:

- The entry point returns the expected media type and required link relations.
- Required relations are present on the expected resources.
- URI templates are expanded with the right parameters.
- The right embedded item is selected before following its self link.
- `next` is absent on the last page and the client handles that case.
- Custom relations/CURIEs are discovered by their published relation names.
- Authentication and tenant headers are sent on requests.
- When the API returns 401, 403, 404, or 5xx, the client handles it according to the appropriate policy.

## 19. Common Mistakes

**Constructing URIs from resource names.** A client that appends `/orders/{id}` manually becomes coupled to paths. Look up links by relation from the representation instead.

**Confusing a relation with a target URI.** A relation describes meaning, whereas `href` is the address. Do not use a relation name to build a URL.

**Initializing Traverson with a mismatched media type.** If the server returns HAL while the client configures another media type, links may not be found. Use `MediaTypes.HAL_JSON` when the API publishes HAL.

**Forgetting to expand URI templates.** Links with `templated: true` require variable values. Use `withTemplateParameters(...)` or `Hop.withParameter(...)`.

**Applying one map to all hops even when values differ.** When steps need separate parameters, use `Hop` for each relation.

**Using JSONPath for every step.** JSONPath is helpful for embedded items, but couples to representation structure. Prefer meaningful relations whenever the API can publish them.

**Selecting the wrong self link in an embedded collection.** Multiple items share the `self` relation. Identify the right item before following the link.

**Assuming optional links always exist.** `next`, `approve`, or `edit` may be absent. Check for links before using them.

**Using LinkDiscoverer as an HTTP client.** `LinkDiscoverer` only locates links. Use `Traverson`, `RestOperations`, or `WebClient` to send requests.

**Not passing authentication headers through the traversal.** If the API requires tokens or tenant headers, use `withHeaders(...)` and configure the HTTP client appropriately.

**Treating link presence as granted permission.** The server must still enforce authentication, authorization, and business state checks on every request.

**Not controlling request count.** Each hop can trigger a network request. Avoid overly long chains and configure appropriate timeouts.

## 20. Summary

Navigating by relation enables clients to discover APIs through link semantics rather than constructing URIs manually. The client starts from a known entry point and uses `Traverson.follow(...)` to step through relations. `withTemplateParameters(...)` or `Hop.withParameter(...)` expands URI templates; `toObject(...)` deserializes the final resource; `asLink()` retrieves the final link so the client can decide the next step.

When needing to access embedded items, you can use JSONPath expressions to retrieve self links or deserialize the collection into a `CollectionModel`. `LinkDiscoverer` locates links by relation in JSON representations, while `HalLinkDiscoverer.inspectEmbeddeds()` can search inside `_embedded`. For reactive applications, configure `WebClient` with `HypermediaWebClientConfigurer` to support hypermedia media types.

Clients should handle optional relations, custom relations, authentication headers, HTTP errors, and multi-request traversal costs. Test both link discovery and traversal chains to ensure the client adheres to the hypermedia contract when server URIs change.

## References

- [Spring HATEOAS Reference – Client-side Support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client-side)
- [Spring HATEOAS Reference – Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson)
- [Traverson API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [Traverson.TraversalBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.TraversalBuilder.html)
- [Hop API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Hop.html)
- [LinkDiscoverer API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/LinkDiscoverer.html)
- [HalLinkDiscoverer API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalLinkDiscoverer.html)
- [TypeReferences API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/TypeReferences.html)
