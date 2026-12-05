# Links with Multiple Mappings

## Objectives

After this lesson, you will be able to explain how Spring MVC combines controller-level and method-level mappings, identify situations where a method has multiple paths or multiple mapping conditions, build links to the right endpoint with Spring HATEOAS, and design clear links when an API has aliases or multiple versions. You will also be able to test hrefs to detect links pointing to the wrong mapping.

## 1. Why Multiple Mappings Make Links Harder to Resolve

A controller can have mappings at both the class and method levels. For example:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<Order> getOrder(@PathVariable UUID id) {
        // ...
    }
}
```

The method's full mapping is `/orders/{id}`: the `/orders` part comes from the class, and the `/{id}` part comes from the method.

In real applications, the same resource may be accessible via multiple paths:

- Canonical path: `/orders/42`.
- Legacy path for compatibility: `/legacy/orders/42`.
- Versioned paths: `/v1/orders/42` and `/v2/orders/42`.

Spring MVC allows a single handler to declare multiple path patterns or multiple mapping conditions. This is convenient when multiple URLs invoke the same handling logic. However, when generating links, the application must clearly determine which URL should be advertised to clients.

## 2. Mapping Types That Can Appear on the Same Handler

Spring MVC supports several mapping attributes:

| Attribute | Example | Meaning |
|---|---|---|
| `path` or `value` | `@GetMapping({"/{id}", "/legacy/{id}"})` | One handler accepts multiple paths |
| `params` | `@GetMapping(value="/search", params="view=full")` | Selects handler by query parameter |
| `headers` | `headers="X-Client=mobile"` | Selects handler by header |
| `consumes` | `consumes="application/json"` | Selects handler by request body media type |
| `produces` | `produces="application/hal+json"` | Restricts response media type |
| `method` | `method=RequestMethod.GET` | Restricts HTTP method |

These conditions serve different roles. Path patterns define which URIs can reach the handler. Conditions like `params`, `headers`, `consumes`, and `produces` help Spring select the handler or representation matching the request.

A regular HAL link contains a relation and an href. The href alone does not fully describe every mapping condition, such as required headers or the HTTP method to use. When clients need to know how to interact, supplement with affordances or metadata suitable for the media types supported by the API.

## 3. Building Links When Each Method Has One Clear Mapping

With Spring HATEOAS, `linkTo(methodOn(...))` is the standard way to build an href from a controller method's mapping.

```java
Link self = linkTo(methodOn(OrderController.class)
        .getOrder(order.getId()))
        .withSelfRel();
```

`methodOn` references the exact Java method and passes values such as path variables or request parameters. Spring HATEOAS reads the corresponding mapping to build the link.

Example of a controller with a canonical path and a separate alias:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<Order> getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @GetMapping("/legacy/{id}")
    public EntityModel<Order> getOrderLegacy(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }
}
```

The two methods share the same service but have separate mappings. Thus, the assembler can reference the exact method to expose:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        Link canonical = linkTo(methodOn(OrderController.class)
                .getOrder(order.getId()))
                .withSelfRel();

        Link legacy = linkTo(methodOn(OrderController.class)
                .getOrderLegacy(order.getId()))
                .withRel("legacy");

        return EntityModel.of(order, canonical, legacy);
    }
}
```

In this example, `self` always points to the canonical path `/orders/{id}`. The extension relation `legacy` exposes the backward-compatibility path if clients or integrating systems still need it. If you do not need to publish the alias, omit the `legacy` link and keep only `self`.

Related imports:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

Separating the methods makes link-building intent explicit. The methods can delegate to a shared private helper or service to avoid duplicating business logic.

## 4. When a Single Method Declares Multiple Path Patterns

Spring MVC allows one handler to accept multiple paths:

```java
@GetMapping({"/{id}", "/legacy/{id}"})
public EntityModel<Order> getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}
```

Both `/orders/{id}` and `/orders/legacy/{id}` invoke the same method. This works well when the two URLs are purely technical aliases and the application does not need to distinguish them at the controller layer.

However, the call:

```java
linkTo(methodOn(OrderController.class).getOrder(orderId))
        .withSelfRel();
```

references the `getOrder` method, carrying no information about which path pattern the client used to reach the handler. Therefore, do not treat `methodOn` as a mechanism to select an alias based on the current request. If the contract requires publishing a specific path, create a separate mapping with its own referenced method or build the URI explicitly from managed configuration.

In particular, if you want responses to always have `self` as the canonical URL, reference the method that carries the canonical mapping. Do not let alias selection depend on the declaration order of path patterns or internal behavior unknown to clients.

## 5. Multiple Mappings Distinguished by Query Parameters

Some APIs use query parameters to select a handling variant:

```java
@GetMapping(value = "/search", params = "view=summary")
public CollectionModel<EntityModel<OrderSummary>> searchSummary(
        @RequestParam String view) {
    // ...
}

@GetMapping(value = "/search", params = "view=full")
public CollectionModel<EntityModel<Order>> searchFull(
        @RequestParam String view) {
    // ...
}
```

The two handlers share the same path but are selected based on the value of `view`. When building a link to a specific variant, reference the right method and pass the corresponding query parameter value:

```java
Link summary = linkTo(methodOn(OrderController.class)
        .searchSummary("summary"))
        .withRel("summary");

Link full = linkTo(methodOn(OrderController.class)
        .searchFull("full"))
        .withRel("full");
```

In this case, the query parameter is an essential part of the destination. Verify the generated href to confirm it includes `view=summary` or `view=full` matching the mapping condition. If a mapping condition specifies `params="view=summary"` without the method accepting a corresponding parameter, the link builder has no argument value to represent that condition; create the link explicitly or redesign the method signature so the condition is clearly expressed.

Do not publish two links with the same href and expect clients to guess which variant to use. Relations must convey purpose and hrefs must contain enough information for requests to route properly.

## 6. Mappings Dependent on Headers and Media Types

Mappings can depend on headers or content negotiation:

```java
@GetMapping(value = "/{id}", produces = "application/hal+json")
public EntityModel<Order> getOrderHal(@PathVariable UUID id) {
    // ...
}

@GetMapping(value = "/{id}", produces = "application/json")
public Order getOrderJson(@PathVariable UUID id) {
    // ...
}
```

The two handlers share the same path but produce different response formats. In this case, the href can be identical; the client chooses the representation via the `Accept` header. Link builders mainly help determine the URI from mappings. A plain link does not by itself guarantee the client sent the right `Accept` header.

For actions with a request body, `consumes` conditions and the HTTP method also affect invoking the endpoint. If you need to describe the operation, use affordances to expose the method and input type; if you need to guide representation selection, document the media type clients must request.

Avoid creating two different URIs just to distinguish `produces` if the API contract already uses content negotiation. Conversely, if two variants are distinct resources or contract versions, separate versioned URLs may be clearer.

## 7. Multiple API Versions

An API may maintain multiple versions concurrently:

```text
/v1/orders/42
/v2/orders/42
```

If each version has different representations or semantics, split mappings into distinct methods or controllers:

```java
@RestController
public class VersionedOrderController {

    @GetMapping("/v1/orders/{id}")
    public EntityModel<OrderV1> getV1(@PathVariable UUID id) {
        return v1Assembler.toModel(orderService.getRequiredV1(id));
    }

    @GetMapping("/v2/orders/{id}")
    public EntityModel<OrderV2> getV2(@PathVariable UUID id) {
        return v2Assembler.toModel(orderService.getRequiredV2(id));
    }
}
```

Each assembler should create `self` according to the version that the representation stands for. Clients using the v1 contract will continue following v1 links; clients using v2 will receive v2 links.

If two versions differ only in presentation while sharing a single canonical resource, decide clearly which URI `self` represents per the contract. Avoid accidentally returning a v1 self link inside a v2 response simply because a shared assembler lacks version awareness.

With versioning via headers or media types, the URL may be identical and clients pick the version via `Accept` or a custom header. In that case, test content negotiation and document the corresponding media types/profiles; `methodOn` does not replace header-based versioning rules.

## 8. Testing Links with Multiple Mappings

Tests must confirm that generated links point to the intended mapping, not merely that a link exists.

For the canonical path and alias example:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith(
                    "/orders/" + orderId)))
    .andExpect(jsonPath("$._links.legacy.href")
            .value(org.hamcrest.Matchers.endsWith(
                    "/orders/legacy/" + orderId)));
```

Also verify accessing the alias:

```java
mockMvc.perform(get("/orders/legacy/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith(
                    "/orders/" + orderId)));
```

If mappings are distinguished by query parameters, verify the href contains the right condition value. If mappings are distinguished by `produces`, send different `Accept` headers and assert the expected media type is returned. For versioned routes, test each version's self link.

Scenarios to include in the test suite:

1. The canonical mapping generates the canonical self href.
2. Accessing an alias reaches the same resource while the response still exposes the canonical self link per contract.
3. Alias links appear only when the API intentionally publishes aliases.
4. Required query parameters or headers are properly reflected in requests.
5. Each API version generates links pointing to the corresponding representation version.
6. Actual paths remain reachable after mapping changes.

## 9. Common Mistakes

**Using one method with multiple paths and expecting methodOn to pick the alias per request.** A methodOn call references the method, not the URL the client called. Separate methods when specific aliases must be published.

**Using the same relation for different meanings.** If one relation points to targets with different semantics, clients struggle to decide how to act. Choose clear relations such as `self`, `legacy`, `summary`, or `full` per the contract.

**Forgetting conditional query parameters.** A handler may only match when `view=summary` is present, yet the href omits the parameter. Express the condition in the method signature and verify the built URI.

**Confusing produces with different URLs.** If only the representation differs, content negotiation is usually the right mechanism. Clients need to send the right `Accept` header.

**Using a shared assembler without version awareness.** Self links can end up pointing to another version. Separate assemblers or pass version context explicitly when required by the contract.

**Unintentionally using a legacy alias as the self link.** Choose a clear canonical mapping and build the self link from its corresponding method.

## 10. Design Principles

- Create a dedicated controller method for each mapping that must be referenced explicitly from link builders.
- Share services or private helpers to avoid duplicating business logic across aliases.
- Establish a canonical URI for each representation and publish it via the `self` relation.
- Use documented extension relations when aliases or domain variants need to be published.
- Include necessary query parameters in link builder calls or explicitly constructed URIs.
- Use content negotiation for distinct representations at the same URI when appropriate.
- Test hrefs, relations, headers, and API versions as part of the hypermedia contract.

## Conclusion

When a controller has multiple mappings, Spring HATEOAS needs an explicit reference to the endpoint the API intends to expose. `linkTo(methodOn(...))` generates hrefs from methods and mappings, but a single method invocation does not indicate which alias the client used if the same handler declares multiple path patterns. Splitting mappings into separate methods when URL control is needed, establishing a canonical self link, expressing query/header conditions appropriately, and testing each variant ensures links always match the API contract.
