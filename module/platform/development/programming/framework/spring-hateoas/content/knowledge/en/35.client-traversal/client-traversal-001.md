# What is Traverson

## Objectives

A HATEOAS client starts from a bootstrap URI, reads the representation, and then finds a link by relation to navigate to the next resource. If a client constructs URLs manually from resource names or path structures, it still depends on how the server is implemented. Spring HATEOAS provides Traverson to perform this discovery and navigation process on the client side.

Traverson is a client-side API that helps follow link relations in a hypermedia representation. The client provides an initial URI and the media type to accept, then declares the chain of relations to follow. Traverson sends requests, discovers links in each response, follows the href returned by the server, and converts the final representation into a Java type or extracts data using JSONPath.

After this lesson, you will be able to:

- Explain the role of Traverson in a HATEOAS client.
- Initialize Traverson with a bootstrap URI and HAL JSON.
- Navigate through one or more link relations.
- Convert the final representation into a typed object or read it using JSONPath.
- Expand URI templates with search parameters.
- Customize headers for the entire traversal or per hop.
- Configure `RestOperations` and `LinkDiscoverer` when needed.
- Test the client API discovery process.

## What Problem Does Traverson Solve?

Suppose an API has a root representation at `/api`. The root contains an `orders` relation pointing to the orders collection. The collection contains embedded items, each with a `self` link. The client wants to load the first order.

If the client builds URLs manually, it might hardcode `/api/orders` and append the ID to the path. This approach depends on the server's URI structure and naming conventions.

With Traverson, the client describes the path via hypermedia:

1. Start from the configured root URI.
2. Find the `orders` relation in the root representation.
3. Follow the href of the `orders` link.
4. From the collection response, find the `self` link of the target item.
5. Follow that link and convert the response into the desired data type.

The server can change the collection or item path without requiring the client to recalculate URLs, as long as the server preserves the necessary relations and semantics in the representation.

Traverson belongs to the `org.springframework.hateoas.client` package. It is a client-side tool, not a server-side link builder. It does not create relations, does not replace controllers or assemblers, and does not decide which business operations a user is permitted to perform.

## Initializing Traverson

The constructor accepts a bootstrap URI and one or more media types that the client wants to use. For HAL JSON:

~~~java
import java.net.URI;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

Traverson traverson = new Traverson(
        URI.create("https://api.example.com/api/"),
        MediaTypes.HAL_JSON);
~~~

The media type passed to the constructor is used to configure the `Accept` header when Traverson calls the server. The server needs to support that media type and return a representation with a link structure that the client can discover.

The URI passed in is the starting point of the traversal. The client still needs to know this bootstrap URI from environment configuration, integration documentation, or an initial discovery mechanism. After that step, the client should follow published relations and hrefs instead of manually constructing child URIs.

By default, Traverson uses a HAL link discoverer and a `RestTemplate` with message converters corresponding to the configured media type. With HAL JSON, `LinkDiscoverer` reads the `_links` structure to find the href by relation.

## Following a Relation

The `follow(...)` method starts a traversal. The result is a `TraversalBuilder`; call `toObject(...)` to execute the traversal and convert the final representation into an object:

~~~java
import java.net.URI;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;
import org.springframework.core.ParameterizedTypeReference;

record OrderSummary(String id, String status) {
}

Traverson traverson = new Traverson(
        URI.create("https://api.example.com/api/"),
        MediaTypes.HAL_JSON);

EntityModel<OrderSummary> order = traverson
        .follow("orders")
        .follow("$._embedded.orders[0]._links.self.href")
        .toObject(new ParameterizedTypeReference<EntityModel<OrderSummary>>() {});
~~~

The example uses JSONPath in the second hop to select the `self` link of the first item in the embedded collection. A JSONPath expression starts with the `$` character; Traverson interprets that string as a path within the representation rather than a regular relation name.

When the `orders` relation points to a collection, the client can deserialize the entire collection:

~~~java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

ParameterizedTypeReference<CollectionModel<EntityModel<OrderSummary>>> orderCollectionType =
        new ParameterizedTypeReference<>() {};

CollectionModel<EntityModel<OrderSummary>> orders = traverson
        .follow("orders")
        .toObject(orderCollectionType);
~~~

`ParameterizedTypeReference` preserves the generic type at runtime. If you only pass `CollectionModel.class`, the element type information `EntityModel<OrderSummary>` will be lost due to Java type erasure.

## Following Multiple Consecutive Relations

Multiple relations can be passed into a single `follow` call:

~~~java
String actorName = traverson
        .follow("movies", "movie", "actor")
        .toObject("$.name");
~~~

Traverson follows the relations sequentially. Each step needs to read the current representation to find the href for the next step; therefore, a long chain of relations produces multiple sequential GET requests, each depending on the previous response.

It can be written as multiple `follow` calls for readability or to configure each step individually:

~~~java
EntityModel<OrderSummary> order = traverson
        .follow("orders")
        .follow("$._embedded.orders[0]._links.self.href")
        .toObject(new ParameterizedTypeReference<EntityModel<OrderSummary>>() {});
~~~

The order of relations is the navigation order, not a list of endpoints to call independently. If a relation does not exist in the current representation, the traversal cannot continue and the client receives an error from the link lookup or the corresponding request.

## Using JSONPath to Select a Link in a Representation

In addition to relation names, Traverson allows using a JSONPath expression as a hop. This is useful when the target link resides inside an embedded resource or an array element.

HAL collection example:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "order-42",
        "status": "PAID",
        "_links": {
          "self": {
            "href": "/api/orders/order-42"
          }
        }
      }
    ]
  }
}
~~~

The client can navigate to the `self` link of the first element using:

~~~java
EntityModel<OrderSummary> firstOrder = traverson
        .follow("orders")
        .follow("$._embedded.orders[0]._links.self.href")
        .toObject(new ParameterizedTypeReference<EntityModel<OrderSummary>>() {});
~~~

JSONPath helps select a link in a specific representation. However, if the API has a stable relation for the action or resource the client needs, that relation should be preferred. JSONPath couples the client more tightly to the JSON structure such as embedded key names, array positions, and the `_links` structure.

## Reading Results with toObject and toEntity

`TraversalBuilder` provides several ways to read the final representation:

| Method | Result | When to use |
|---|---|---|
| toObject(Class<T>) | Object of the specified type. | DTOs or simple types that do not require nested generics. |
| toObject(ParameterizedTypeReference<T>) | Object that preserves generic types. | EntityModel<T>, CollectionModel<EntityModel<T>>, or other generic types. |
| toObject(String jsonPath) | Value extracted from the representation using JSONPath. | Only a single property is needed, such as name or status. |
| toEntity(Class<T>) | ResponseEntity<T> containing the final response. | Need to read status and headers along with the body. |

Example of retrieving only the status:

~~~java
String status = traverson
        .follow("orders")
        .follow("$._embedded.orders[0]._links.self.href")
        .toObject("$.status");
~~~

Example of retrieving a `ResponseEntity`:

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ResponseEntity;

ResponseEntity<OrderSummary> response = traverson
        .follow("orders")
        .follow("$._embedded.orders[0]._links.self.href")
        .toEntity(OrderSummary.class);

HttpStatusCode statusCode = response.getStatusCode();
OrderSummary body = response.getBody();
~~~

`toEntity(Class<T>)` returns the response entity of the final request in the traversal. Intermediate requests are still executed to discover relations and continue navigating.

If you only want to retrieve the final link without loading the representation of the target resource, use `asLink()` or `asTemplatedLink()` on `TraversalBuilder`. `asLink()` returns the link expanded with the provided template parameters; `asTemplatedLink()` preserves the URI template.

## Expanding URI Templates

A HAL link can contain a URI template to advertise supported query parameters. For example, a root representation has a `search` link:

~~~json
{
  "_links": {
    "search": {
      "href": "/api/orders{?status,customerName,page,size}",
      "templated": true
    }
  }
}
~~~

The client does not need to build the query string manually. It passes the template values to `TraversalBuilder`:

~~~java
import java.util.Map;

Map<String, Object> parameters = Map.of(
        "status", "PAID",
        "customerName", "An",
        "page", 0,
        "size", 20);

CollectionModel<EntityModel<OrderSummary>> paidOrders = traverson
        .follow("search")
        .withTemplateParameters(parameters)
        .toObject(orderCollectionType);
~~~

Traverson uses these parameters to expand templated links discovered during the traversal. When passing a map to `TraversalBuilder`, the same parameter map is applied to templated links encountered across the hops of the traversal.

If only one hop needs specific parameters, use `Hop`:

~~~java
import static org.springframework.hateoas.client.Hop.rel;

EntityModel<OrderSummary> order = traverson
        .follow(rel("orders").withParameter("projection", "compact"))
        .follow("$._embedded.orders[0]._links.self.href")
        .toObject(new ParameterizedTypeReference<EntityModel<OrderSummary>>() {});
~~~

`withParameter(...)` returns a new `Hop` that can have additional parameters chained onto it. `withParameters(Map)` can be used when a map is already available. This approach is useful when URI templates at different steps use different variables.

Do not pass parameters outside the variables published by the link. The server must still validate values, limit page size, allowlist sort fields, and enforce permissions when processing the request.

## Sending Headers for Traversal

An API may require authentication or context headers. `withHeaders(...)` on `TraversalBuilder` applies `HttpHeaders` to the requests of the traversal:

~~~java
import org.springframework.http.HttpHeaders;

HttpHeaders headers = new HttpHeaders();
headers.setBearerAuth(accessToken);

CollectionModel<EntityModel<OrderSummary>> orders = traverson
        .follow("orders")
        .withHeaders(headers)
        .toObject(orderCollectionType);
~~~

If only a single hop needs specific headers, `Hop` supports `withHeaders(...)` and `header(name, value)`:

~~~java
EntityModel<OrderSummary> order = traverson
        .follow(rel("orders").header(
                HttpHeaders.AUTHORIZATION,
                "Bearer " + accessToken))
        .toObject(new ParameterizedTypeReference<EntityModel<OrderSummary>>() {});
~~~

Do not log tokens or place tokens into URI templates. Use HTTPS for requests carrying authentication credentials and let credentials be managed by the application's secure configuration.

## Customizing RestOperations

Traverson can use a `RestOperations` provided by the application. This is useful when custom timeouts, connection pools, proxies, interceptors, tracing, or authentication mechanisms are needed:

~~~java
import java.net.URI;

import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Bean;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;
import org.springframework.hateoas.config.HypermediaRestTemplateConfigurer;
import org.springframework.web.client.RestTemplate;

@Configuration
class ClientHttpConfiguration {

@Bean
RestTemplate hypermediaRestTemplate(
        HypermediaRestTemplateConfigurer configurer) {
    return configurer.registerHypermediaTypes(new RestTemplate());
}

    @Bean
    Traverson orderApiTraverson(RestTemplate restTemplate) {
        return new Traverson(
                URI.create("https://api.example.com/api/"),
                MediaTypes.HAL_JSON)
                .setRestOperations(restTemplate);
    }
}

~~~

When creating a `RestTemplate` manually, you need to register hypermedia message converters so the mapper understands HAL links and embedded resources. Spring HATEOAS's `HypermediaRestTemplateConfigurer` handles that. If you use a self-configured `RestTemplate` without the converters, responses may fail to deserialize into representation models or Traverson may not be able to read links.

In Spring Boot, you can register a `RestTemplateCustomizer` to apply `HypermediaRestTemplateConfigurer` to `RestTemplate` instances created from `RestTemplateBuilder`. Traverson uses `RestTemplate` by default if no other `RestOperations` is provided.

## Customizing LinkDiscoverer

`LinkDiscoverer` is responsible for finding links by relation in a representation. Traverson registers `HalLinkDiscoverer` by default. If using a different media type, a corresponding `LinkDiscoverer` is needed so the client can locate links in that format.

You can replace the list of discoverers using `setLinkDiscoverers(...)`. When passing `null`, Traverson reapplies the default discoverers. For a custom media type, you need to register both a message converter/mapper and a `LinkDiscoverer` that understands the relation structure of that media type.

If the client only communicates using HAL JSON, manual `LinkDiscoverer` configuration is usually not needed.

## Traverson and Request Overhead

Traverson makes the client less dependent on concrete URIs, but each hop must read a representation to find the next link. A long traversal can generate multiple sequential network requests:

~~~text
GET /api
  └── rel orders
      GET /api/orders
        └── select item self link
            GET /api/orders/order-42
~~~

Because each step depends on the previous response, hops cannot be sent arbitrarily in parallel. Keep traversals only as deep as necessary and prefer representations that have relations aligned with the client's goal.

If you only need the URI of the final link, use `asLink()` to avoid making an extra request to the target resource. If you need the data, use `toObject()` or `toEntity()`. Avoid using JSONPath to traverse deep structures if the server can publish a clear semantic relation for that resource.

Traverson executes synchronous HTTP client calls via `RestOperations`. In reactive applications, avoid blocking the event-loop; consider using a hypermedia-configured `WebClient` instead of calling Traverson directly on a reactive thread.

## Error Handling and Security

A traversal can fail when:

- The bootstrap URI is unreachable or returns an error status.
- The representation lacks the requested relation.
- A link contains a URI template but the client is missing required parameters.
- The href points to an invalid URI or a deleted resource.
- The response media type is incompatible with the converter/discoverer.
- The request is rejected due to authentication or authorization.

Handle HTTP errors from `RestOperations`, missing relation errors, and deserialization errors as distinct scenarios. Log relations and sanitized URIs when diagnostics are needed, but never log `Authorization` headers or sensitive data in query parameters.

Traverson does not replace authorization. The fact that a client sees a link does not guarantee that the subsequent request will be permitted; the server must enforce permission checks on every request. The client should also not blindly trust URIs returned in responses if the API could return links to unexpected external hosts. For systems with trust boundaries, apply an appropriate outbound destination policy to avoid calling URIs outside allowed domains.

## Testing Client Traversal

Tests should verify that the client starts from the root, finds the relation, and calls the href provided by the server. For clients using `RestTemplate`, you can configure the hypermedia converter and use a mock HTTP server to simulate each response.

Key things to verify:

- The first request goes to the exact bootstrap URI.
- The `Accept` header contains the media type Traverson was configured with.
- Subsequent requests use the href discovered from the relation, not a URL constructed by the client.
- Each hop receives the expected response and the next relation is discovered.
- URI templates are expanded with the passed values.
- Authentication headers are sent according to each hop's policy.
- Generic responses are deserialized into the expected types.
- JSONPath expressions select the right link or property.
- Missing relations, error statuses, and unsupported media types are handled clearly.

There should be an integration test that starts from the API root and navigates to an item resource. Such a test protects both the server's link contract and how the client consumes relations. If the server changes the collection path while keeping the `orders` relation, the traversal test can still succeed without changing URIs in the client.

## Common Mistakes

- **Using Traverson as a link builder:** Traverson is a client-side traversal API; the server uses `WebMvcLinkBuilder` or `WebFluxLinkBuilder` to build links.
- **Passing a collection URI instead of the bootstrap URI:** Pass a stable entry point and then follow relations from the response.
- **Using path names instead of relations:** `follow("orders")` looks up the `orders` relation in the current representation, rather than constructing the `/orders` path.
- **Forgetting the media type:** The constructor requires media types to send the `Accept` header and choose the appropriate converter/discoverer.
- **Using Class for generic collections:** Use `ParameterizedTypeReference` or `TypeReferences` to preserve element types.
- **Using JSONPath for every hop:** Prefer semantic relations; JSONPath couples the client to a specific JSON structure.
- **Passing template parameters to the wrong hop:** `withTemplateParameters` applies the map to templated links in the traversal; use `Hop` when individual steps need separate parameters.
- **Creating a RestTemplate manually without hypermedia converters:** Register `HypermediaRestTemplateConfigurer` before passing `RestOperations` to Traverson.
- **Assuming a relation chain makes only one request:** Each hop requires a request to discover the next representation.
- **Treating a link as access permission:** The server must still check authorization on the target endpoint.
- **Using Traverson on a reactive event-loop:** Traverson is synchronous; use `WebClient` for reactive flows.

## Workflow for Using Traverson

1. Obtain the bootstrap URI from client configuration or a trusted discovery channel.
2. Initialize Traverson with the URI and media types supported by the server.
3. Identify the relations or JSONPath expressions to follow from the current representation.
4. Use `follow(...)` to describe the hops and `Hop` when per-hop parameters/headers are needed.
5. Expand URI templates with `withTemplateParameters(...)` or parameters on `Hop`.
6. Choose `toObject()`, `toEntity()`, `asLink()`, or `asTemplatedLink()` depending on the data needed.
7. Test requests, relations, hrefs, headers, deserialization types, and error cases.

Traverson helps clients use hypermedia as a navigation map published by the server. The client only needs to know the entry point, the relations to look for, and the data types it wants to receive; the server retains control over actual URIs. When combined with the right media type, link discoverer, template parameters, and HTTP configuration, clients can navigate an API with minimal coupling to internal URL structures.

## References

- Spring HATEOAS Reference Documentation, Client-side Support – Traverson: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson
- Spring HATEOAS API, Traverson: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html
- Spring HATEOAS API, Traverson.TraversalBuilder: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.TraversalBuilder.html
- Spring HATEOAS API, Hop: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Hop.html
- Spring HATEOAS Reference Documentation, Configuring RestTemplate instances: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.resttemplate
