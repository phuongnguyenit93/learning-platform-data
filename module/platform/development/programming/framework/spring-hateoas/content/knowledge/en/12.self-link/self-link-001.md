# Meaning of the Self Link

In a hypermedia-driven REST API, every resource should include a link indicating the address of its own representation. Spring HATEOAS represents this relationship with the standard `self` relation. A `self link` helps clients identify and re-access the current resource through the URI published by the server, instead of manually concatenating paths from an ID or guessing the URL structure.

In Spring HATEOAS, you can create a self link with `withSelfRel()` or by using the `IanaLinkRelations.SELF` constant. When working with Spring MVC, `WebMvcLinkBuilder.linkTo(methodOn(...))` generates URIs based on controller mappings. A self link can be attached to an `EntityModel`, a `RepresentationModel` subclass, each item in a collection, or the collection model itself.

This lesson belongs to the **Self link** chapter in the **SPRING_HATEOAS** module, focusing on the meaning of the `self` relation, its place in resource representations, how to build controller-based links, and how to test hypermedia contracts.

After completing this lesson, you will be able to:

- Explain the self link and distinguish it from other navigational relations.
- Create a self link using `withSelfRel()` or `IanaLinkRelations.SELF`.
- Use `linkTo(methodOn(...))` to attach a resource URI based on Spring MVC mappings.
- Distinguish between an item's self link and the self link of a collection or page of results.
- Understand how a self link appears in HAL and how clients use it.
- Avoid common pitfalls related to hardcoded URLs, proxies, and testing.

## 1. What is a self link?

A hypermedia link consists of a target URI (`href`) and a relation (`rel`). The `self` relation means the target URI identifies the exact resource currently being represented. For example, the response from `GET /orders/42` might contain:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    }
  }
}
```

In this example, `/orders/42` is the URI of order number 42 itself. The client can store or follow this link to revisit the resource, such as when refreshing data after an operation.

A self link serves three important roles:

- **Identifying the resource via URI:** the response publishes the address the server uses to access the current resource.
- **Decoupling clients from URL structure:** clients do not need to concatenate `/orders/` with an ID or infer paths from property names.
- **Providing an anchor point for the representation:** client components can use the `self` relation to recognize the link representing the current resource.

The `self` relation is a standard IANA relation. In Spring HATEOAS, you can reference it with `IanaLinkRelations.SELF` instead of repeating the `"self"` string in multiple places.

## 2. How does a self link differ from other navigational relations?

A self link points to the current resource itself. Other relations describe relationships to other resources or next steps:

| Relation | Meaning | Example |
|---|---|---|
| `self` | The current resource itself | Order `/orders/42`. |
| `collection` or a domain relation such as `orders` | The collection containing or related to the resource | List of orders. |
| `next` | The next page | The second page of the list. |
| `prev` | The previous page | The page immediately before the current page. |
| `customer` | Related customer resource | The customer of the order. |
| `cancel` | Target of the cancel action per the API contract | Order cancellation endpoint. |

For example, an order may have multiple relations at the same time:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": { "href": "https://api.example.com/orders/42" },
    "orders": { "href": "https://api.example.com/orders" },
    "customer": { "href": "https://api.example.com/customers/7" },
    "cancel": { "href": "https://api.example.com/orders/42/cancellation" }
  }
}
```

Clients use `self` to re-access the order, `customer` to discover the related customer, and `cancel` to learn about the available cancellation action. You should not use `self` for links to a collection or an action endpoint, as doing so breaks relation semantics and makes the response harder for clients to interpret.

## 3. Creating a self link with withSelfRel()

Spring HATEOAS provides `withSelfRel()` on its link-building API. The simplest example is:

```java
import org.springframework.hateoas.Link;

Link selfLink = Link.of("/orders/42").withSelfRel();
```

If you already have a `Link` with another relation, you can create a new link with the `self` relation:

```java
Link selfLink = Link.of("/orders/42", "self");
```

However, `withSelfRel()` expresses intent more clearly and avoids repeating the relation string. When you want to use the standard constant:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link selfLink = Link.of("/orders/42", IanaLinkRelations.SELF);
```

All three approaches produce a link carrying the `self` relation. In a Spring MVC application, it is generally better to build URIs from controller mappings rather than writing paths manually.

## 4. Creating a self link from a controller mapping

`WebMvcLinkBuilder` lets you build links from a controller or controller method. `linkTo(...)` identifies the target mapping, while `methodOn(...)` creates a proxy so Spring HATEOAS can inspect the method's mapping and parameters.

The following snippet assumes the application already has `orderService.findResponseById(...)` to retrieve an `OrderResponse` DTO by ID.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Long orderId = 42L;
OrderResponse orderResponse = orderService.findResponseById(orderId);

Link selfLink = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();

EntityModel<OrderResponse> model = EntityModel.of(orderResponse, selfLink);
```

Suppose the controller has the following mapping:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> one(@PathVariable Long id) {
        OrderResponse response = service.findResponseById(id);
        return EntityModel.of(response,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel());
    }
}
```

Spring HATEOAS uses the `/{id}` mapping together with the `orderId` value to build the resource URI. If the controller path changes, the link-building code still references the `one(...)` method; you do not have to hunt down and update `/orders/{id}` strings scattered across assemblers.

The invocation inside `methodOn(...)` does not execute business logic like a direct controller call. It creates a proxy so the framework can inspect the mapping and arguments to construct the URI. Therefore, you should avoid placing database queries or side effects inside expressions used to build links.

## 5. Attaching a self link in RepresentationModelAssembler

When multiple endpoints return order representations, you should centralize content and link creation logic in a `RepresentationModelAssembler`. Each item then receives its own self link based on its ID.

```java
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
        OrderResponse content = new OrderResponse(
                order.getId(), order.getStatus(), order.getTotal());

        return EntityModel.of(
                content,
                linkTo(methodOn(OrderController.class).one(order.getId()))
                        .withSelfRel(),
                linkTo(methodOn(OrderController.class).all())
                        .withRel("orders")
        );
    }
}
```

In this example, `self` is generated for each `Order` and points to the detail endpoint for that specific order. The `orders` relation points to the collection. Using an assembler ensures endpoints follow consistent representation rules and reduces the risk of an endpoint forgetting to include a self link.

The controller can use the assembler to return a single resource:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> one(@PathVariable Long id) {
        Order order = service.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return assembler.toModel(order);
    }
}
```

This example assumes `OrderService.findById` returns `Optional<Order>`, and `OrderResponse` is a DTO holding the data to expose. The controller is responsible for fetching data and handling the not-found case; the assembler is responsible for converting it into a hypermedia representation.

## 6. Item self links vs. collection self links

Self links are not limited to single resources. A collection is also a resource with its own URI, so a collection response can contain a self link pointing to the collection itself.

Example of an order collection:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "_links": {
          "self": { "href": "https://api.example.com/orders/42" }
        }
      },
      {
        "id": 43,
        "_links": {
          "self": { "href": "https://api.example.com/orders/43" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "https://api.example.com/orders" }
  }
}
```

There are three self links here: one for the collection and one for each item. They carry different meanings because each link sits within the context of a different resource.

For an unpaginated collection, you can build the model as follows:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

import java.util.List;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

List<EntityModel<OrderResponse>> items = orders.stream()
        .map(orderAssembler::toModel)
        .toList();

CollectionModel<EntityModel<OrderResponse>> collection = CollectionModel.of(
        items,
        linkTo(methodOn(OrderController.class).all()).withSelfRel()
);
```

The collection-level self link points to the list endpoint; each item's self link points to the detail endpoint. Clients can follow the collection link to reload the list or follow an item's self link to reload a specific order.

For collections with filtering or sorting, the self link should accurately reflect the URI of the current result set, including the relevant query parameters. If you use Spring Data with pagination, you should use `PagedResourcesAssembler` to generate the self link along with page navigation links based on the current request.

## 7. Self link in PagedModel

A page of results is also a resource representation. The self link of a `PagedModel` points to the current page itself, including the page, size, sort, and filter criteria from the request.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;

// This is a method inside OrderController; repository and orderAssembler
// are injected via constructor as shown in the assembler example.
@GetMapping
public PagedModel<EntityModel<OrderResponse>> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = repository.findAll(pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
```

`PagedResourcesAssembler` creates a self link for the current page as well as navigational links such as `first`, `prev`, `next`, and `last` depending on the data and configuration. Clients do not need to manually assemble `?page=...&size=...`; they follow the `self` link or navigational relations returned by the server.

Do not confuse the page's self link with each element's self link. The link at the `PagedModel` level points to the paginated result set; the link inside each `EntityModel` points to the corresponding individual resource.

## 8. Self link in HAL

HAL uses the `_links` property to group links by relation. The `self` relation is typically serialized under the `self` key:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    }
  }
}
```

Clients can request HAL JSON using the header:

```http
Accept: application/hal+json
```

Upon receiving the response, the client looks up `_links.self.href` to re-access the resource. The `_links` structure is part of the HAL format; with other media types, relation serialization may differ. Therefore, clients should handle responses according to the negotiated media type.

A self link can also carry additional metadata such as `title`, `type`, `hreflang`, or `profile` if meaningful to clients. Avoid adding metadata just to bloat the response; include only attributes that genuinely help clients understand how to use the link.

## 9. Self link and affordances

A self link identifies the current resource. It does not automatically advertise every operation the server supports on that resource. If clients need to know how to edit or cancel a resource, you can attach affordances to the self link to describe the related operations.

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

// orderId and model are existing variables in the representation-building context.
Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel()
        .andAffordance(afford(methodOn(OrderController.class).cancel(orderId)));

model.add(self);
```

Affordances can supply information about the HTTP method, content type, or input payload depending on media-type support. Basic HAL JSON mainly represents links; if you need to represent interactive forms, you can use HAL-FORMS. Even with affordances, the server must still validate permissions and state when a request arrives.

## 10. Self link URLs, request context, and reverse proxies

A self link must point to an address that clients can actually reach. With `WebMvcLinkBuilder`, Spring HATEOAS normally constructs URIs from the current request and controller mappings. When deployed behind a reverse proxy, load balancer, or API gateway, the server may receive internal requests with a different host, scheme, or prefix than the public address.

For example, a client accesses:

```text
https://api.example.com/platform/orders/42
```

while the application behind the proxy only sees:

```text
http://orders-service:8080/orders/42
```

If forwarded headers are not handled properly, the generated self link may contain an internal host, scheme, or path that external clients cannot reach. Configure forwarded headers according to your deployment infrastructure and only trust headers from trusted proxies. In Spring Boot, consider `server.forward-headers-strategy` or configure a `ForwardedHeaderFilter` appropriate for your version and architecture.

A self link can be an absolute URI or a relative URI depending on the contract and media type. For public APIs, absolute URIs are often convenient for clients across multiple origins. Whichever form is used, the link must remain stable within the deployment context and point to the right resource.

Do not hardcode host and port in assemblers. If you need to build URIs outside Spring MVC mappings, use environment configuration or a centralized link builder rather than scattering URL strings across multiple places.

## 11. Testing self links

Tests should verify that the response contains the `self` relation, that the URI points to the right resource, and that the media type is appropriate. Example using MockMvc and JSONPath:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderSelfLinkTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderResponseContainsSelfLink() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value(42))
                .andExpect(jsonPath("$._links.self.href", containsString("/orders/42")));
    }
}
```

This example assumes a fixture containing order `42`. The test uses `containsString` to avoid depending on an environment-specific host and port. If the API uses a context path or public prefix, verify that the self link contains the prefix clients need to reach.

For collections, verify both the collection-level self link and each item's self link at their respective JSONPath locations. For `PagedModel`, verify that the self link preserves `page`, `size`, `sort`, and request filters. You should also add tests for non-existent resources, URIs behind a reverse proxy, and responses in supported media types.

## 12. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Using `self` for links to a collection or action | Clients misinterpret link semantics. | Only use `self` for the resource currently being represented. |
| Omitting the self link | Clients must rely on URLs or IDs to re-access the resource. | Add a self link in the assembler or controller. |
| Concatenating URIs with strings | Mapping changes leave old self links outdated. | Use `linkTo(methodOn(...))`. |
| Adding a self link only to the collection | Individual items have no dedicated URI for clients to access. | Add a self link for each item via an assembler. |
| Confusing the page's self link with an item's self link | Clients navigate at the wrong resource level. | Check the relation's position in HAL and use the appropriate assembler. |
| Hardcoding an internal host | External clients receive unreachable URIs. | Configure forwarded headers and base URI per deployment. |
| Assuming the self link describes HTTP methods on its own | Clients do not know how to submit update operations. | Use affordances or appropriate media-type documentation. |
| Assuming the self link acts as an authorization mechanism | Clients can still call the URI directly. | Enforce authentication and authorization on the server. |

## 13. Workflow for creating a self link

When building a representation, follow this sequence:

1. Identify which resource is being represented: an item, a collection, or a page of results.
2. Determine the canonical URI that clients can use to access that resource.
3. If the endpoint is in Spring MVC, generate the link from its mapping using `linkTo(methodOn(...))`.
4. Attach the `self` relation using `withSelfRel()` or `IanaLinkRelations.SELF`.
5. For collections or pages, add a self link at the collection level and individual links for each item if needed.
6. Check the URI in environments with a context path, proxy, or gateway.
7. Test the relation, target URI, and media type; instruct clients to follow `self` rather than constructing URLs manually.

A self link serves as the reference point for the resource itself in a hypermedia representation. When the relation is used with proper semantics, the URI is generated from mappings, and it reflects the public address accurately, clients can re-access the resource without knowing how the server organizes internal paths.

## References

- [Spring HATEOAS – Building links](https://docs.spring.io/spring-hateoas/reference/server/links.html)
- [Spring HATEOAS – Representation models](https://docs.spring.io/spring-hateoas/reference/server/representation-models.html)
- [Spring HATEOAS – HAL media type](https://docs.spring.io/spring-hateoas/reference/mediatypes.html)
- [IANA – Link Relation Types registry](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
