# Determining the Current URI

In Spring HATEOAS, a self link points to the resource currently being represented. The URI of the self link tells the client where to re-access that resource. To generate the right link, the application must determine the URI either from a controller mapping or from the current HTTP request, depending on the resource type and response context.

For resources with a clear identifier such as an order, the stable approach is usually to build the URI from the controller method using `WebMvcLinkBuilder`. For search or paginated collections, the current URI may need to preserve request query parameters such as `status`, `page`, and `size`. Spring HATEOAS and Spring Web provide tools to handle both cases.

## Which URI does the self link represent?

A self link uses the standard `self` relation to point to the current resource. For example, the representation of order `ORD-2048` might contain:

```json
{
  "id": "ORD-2048",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ORD-2048"
    }
  }
}
```

The URI in `href` must accurately identify the resource being represented. Clients can follow this link to reload the resource or use it as a reference URI in subsequent operations.

The self link does not necessarily match the request URL that produced the response. For example, a `POST /api/orders` call creates a new order; its response represents the newly created order, so the self link should point to `GET /api/orders/{id}`. Similarly, a search response may be produced from a URL containing filters and pagination; the collection's self link should reflect the current query if that query is part of the collection resource being represented.

## Approach 1: Building the URI from a controller mapping

For resources with an ID, you should build links from the controller mapping using `linkTo(...)` and `methodOn(...)`. Spring HATEOAS inspects the method's mapping and parameters to construct the URI.

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> one(@PathVariable UUID id) {
        Order order = service.findRequired(id);
        OrderResponse content = new OrderResponse(
                order.getId(), order.getStatus().name(), order.getTotal());

        return EntityModel.of(
                content,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );
    }
}
```

`methodOn(OrderController.class).one(id)` references the resource retrieval method. `linkTo(...)` uses the `@RequestMapping("/api/orders")` and `@GetMapping("/{id}")` mappings to build the URI; `withSelfRel()` attaches the `self` relation.

The benefit of this approach is that the URI tracks the controller mapping. If the path changes from `/api/orders/{id}` to `/api/v2/orders/{id}`, the link builder automatically uses the updated mapping once the application is updated. Link-building code does not have to concatenate URL strings or format IDs manually.

### Creating the self link in an assembler

When multiple endpoints represent the same type of resource, place the self-link generation logic in a `RepresentationModelAssembler`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        UUID id = order.getId();
        OrderResponse content = new OrderResponse(
                id,
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                content,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );
    }
}
```

The controller simply fetches the data and calls `assembler.toModel(order)`. As a result, all order responses follow the same rules for determining the current URI.

## Approach 2: Reading the URI from the current HTTP request

In some cases, you need the exact URI of the request being processed, including query parameters. Spring Web provides `ServletUriComponentsBuilder` to read the URI from the current request.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

String currentUri = ServletUriComponentsBuilder
        .fromCurrentRequest()
        .build()
        .toUriString();

Link self = Link.of(currentUri).withSelfRel();
EntityModel<SearchResult> model = EntityModel.of(result, self);
```

`fromCurrentRequest()` captures the current URI along with its query string. For instance, the request:

```http
GET /api/orders?status=PENDING&page=0&size=20
```

can produce a self link preserving the parameters:

```text
/api/orders?status=PENDING&page=0&size=20
```

This approach fits when the full request URI defines the result collection, such as search, filter, or pagination endpoints. It is also useful when you want to reflect the exact query string being processed.

### Getting only the URI without the query string

If you only need the request's scheme, host, port, and path, use `fromCurrentRequestUri()`:

```java
String currentPathUri = ServletUriComponentsBuilder
        .fromCurrentRequestUri()
        .build()
        .toUriString();
```

This method strips the query string. Compare the two options:

| API | Retained components | Suitable use cases |
|---|---|---|
| `fromCurrentRequest()` | URI and query parameters | Search, filter, pagination |
| `fromCurrentRequestUri()` | URI path, without query parameters | Resources identified by path |

Do not blindly use the raw request URI for every self link. If a request hits an action endpoint or an alias while the response represents another resource, build the URI from the resource-reading endpoint using controller mappings.

## Preserving query parameters when building a collection self link

A collection can be defined by filters and sort order. For example:

```http
GET /api/orders?status=PENDING&sort=createdAt,desc&page=0&size=20
```

The collection's self link should let the client return to the same result set. There are two common approaches.

**Using the current request URI:**

```java
Link self = Link.of(
        ServletUriComponentsBuilder.fromCurrentRequest()
                .build()
                .toUriString()
).withSelfRel();
```

**Building the link via a controller method with explicit parameters:**

```java
Link self = linkTo(methodOn(OrderController.class)
        .search("PENDING", "createdAt,desc", 0, 20))
        .withSelfRel();
```

The corresponding controller method can declare the query parameters:

```java
@GetMapping
public CollectionModel<OrderModel> search(
        @RequestParam(required = false) String status,
        @RequestParam(required = false) String sort,
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size
) {
    // Query data by parameters and build representation.
}
```

Building the link from the controller method explicitly reflects the parameters that belong to the endpoint contract. Reading the current request preserves the actual query string, including parameters the controller does not use to fetch data. Choose based on the collection's semantics and avoid accidentally including tracking or unrelated parameters in the self link.

With Spring Data pagination, `PagedResourcesAssembler` can generate metadata and `self`, `next`, `prev`, `first`, and `last` links based on `Pageable` and the current request. Using this built-in mechanism is usually simpler than assembling page URLs manually.

## Self link when creating a new resource

When a client sends a `POST` request to create a resource, the request URI is typically the collection URI. The `201 Created` response should identify the URI of the new resource. Build the self link from the newly persisted ID:

```java
import java.net.URI;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping
public ResponseEntity<EntityModel<OrderResponse>> create(
        @RequestBody CreateOrderRequest request
) {
    Order created = service.create(request);
    EntityModel<OrderResponse> model = assembler.toModel(created);

    URI selfUri = URI.create(
            model.getRequiredLink(IanaLinkRelations.SELF).getHref()
    );

    return ResponseEntity.created(selfUri).body(model);
}
```

The response both returns a representation containing the `self` link and sets the `Location` header pointing to the URI of the newly created order. This clearly identifies the created resource and tells the client where to access it next.

## URIs when running behind a reverse proxy

Spring applications frequently run behind a load balancer or reverse proxy. In that setup, internal requests may use `http://service:8080`, whereas the public address clients access is `https://api.example.com`. If the application does not handle forwarded headers properly, URIs built from the current request can expose an internal hostname or have the wrong scheme or port.

To generate accurate public links:

1. Configure the proxy to send appropriate forwarding headers, such as `Forwarded` or `X-Forwarded-*`.
2. Configure Spring Boot/Spring MVC or the servlet container to process forwarded headers according to the version in use.
3. Only trust forwarded headers from trusted reverse proxies; never let external clients dictate the host or scheme in generated links.
4. Test self links through the actual proxy path in the deployment environment.

`WebMvcLinkBuilder` and `ServletUriComponentsBuilder` rely on the request context and the application's forwarded-header configuration. Do not manually concatenate hostnames from `Host` or `X-Forwarded-Host` headers without validating the sender.

## When there is no current HTTP request

`ServletUriComponentsBuilder.fromCurrentRequest()` requires an active request context. It is not suitable when generating representations in background jobs, message consumers, or tasks running outside an HTTP thread.

In those scenarios, you should:

- Build links using controller mappings if an appropriate URI-building context can be established.
- Use a clearly configured public base URI in the application and combine it with defined routes.
- Store the canonical URI of the resource if it is part of business data with long-term requirements.

Avoid assuming a current request is always available in an assembler. If an assembler is called from both controllers and background processes, design an explicit way to supply the URI or base URI rather than implicitly depending on the request context.

## Testing self links

Tests should verify that the `self` relation exists and that the URI points to the right resource. With MockMvc:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/api/orders/" + orderId)));
```

For collections with filtering and pagination, verify that the self link preserves important query parameters:

```java
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").value(
            allOf(containsString("status=PENDING"),
                  containsString("page=0"),
                  containsString("size=20"))));
```

`endsWith`, `allOf`, and `containsString` are Hamcrest matchers. In your project, add the corresponding static imports. If URLs are generated as absolute URIs, assert scheme/host according to test configuration or assert only the path/query so tests do not depend on environment hostnames.

For resource creation endpoints, verify both `Location` and the `self` link in the body to ensure both values point to the same resource:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated())
    .andExpect(header().exists(HttpHeaders.LOCATION))
    .andExpect(jsonPath("$._links.self.href").exists());
```

## Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Concatenating URLs with IDs manually | Links easily break when mappings change | Use `linkTo(methodOn(...))` |
| Using the collection POST URL as the new resource's self link | The self link points to the collection instead of the newly created resource | Build the link from the resource-reading endpoint and the new ID |
| Using `fromCurrentRequestUri()` when query parameters are needed | Filter or pagination parameters are lost | Use `fromCurrentRequest()` or explicit controller parameters |
| Using the full request URI for an action endpoint | The self link may point to the action instead of the resource | Build the link from the resource-reading endpoint |
| Not handling forwarded headers | Links contain an internal host, scheme, or port | Configure the proxy and forwarded-header support |
| Relying on the request context in background jobs | No request exists to derive the URI | Provide an explicit base URI or use a different link-building strategy |
| Directly trusting forwarded host headers from clients | Links could point to an untrusted host | Only trust headers from controlled proxies |

## Workflow for determining the current URI

When creating a self link, determine which type of URI needs to be represented first:

1. For resources with an ID, use `linkTo(methodOn(...))` to build the URI from the resource-reading mapping.
2. For collections defined by the current query, use `fromCurrentRequest()` or pass explicit query parameters to the controller method.
3. Use `fromCurrentRequestUri()` when only the path is needed and the query string should be omitted.
4. For resource creation responses, build the self link from the new ID and use that URI for the `Location` header.
5. If running behind a proxy, configure forwarded headers and trust only trusted proxies.
6. Do not rely on the request context in background tasks; supply an explicit base URI.
7. Test the relation, path, query parameters, and response `Location` header.

## Conclusion

Determining the current URI accurately is essential for ensuring self links point to the right resource and enabling reliable client navigation. Spring HATEOAS can build URIs from controller mappings via `WebMvcLinkBuilder`, while Spring Web can read the current request URI via `ServletUriComponentsBuilder`. Choosing the right approach per resource, preserving query parameters when needed, handling forwarded headers behind reverse proxies, and testing both self links and `Location` keep the hypermedia contract stable across deployment environments.
