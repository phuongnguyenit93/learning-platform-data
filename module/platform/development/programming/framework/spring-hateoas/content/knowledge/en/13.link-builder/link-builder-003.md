# methodOn

When an API returns an order, the response typically needs a `self` link to reopen that exact order. The detail path might be mapped with `@GetMapping("/{id}")`, while the controller prefix might change in the future. If URLs are written using string concatenation, link-building logic will have to be updated every time a mapping changes.

Spring HATEOAS provides `methodOn(...)` to reference a controller method by its declared mapping. When combined with `linkTo(...)`, this call builds a URI from the controller's annotations and the passed arguments, rather than manually concatenating paths. This is the standard way to create `self` links, links to related resources, or links for business actions.

## What is methodOn?

`methodOn(Class<T> controllerType)` is a static method in `WebMvcLinkBuilder`. It creates a special proxy for the specified controller. When a method is invoked on the proxy, Spring HATEOAS records the method and its arguments to determine the mapping to use when building the link.

Example:

```java
linkTo(methodOn(OrderController.class).one(orderId)).withSelfRel();
```

The call above expresses that the link should point to the mapping of the `one(...)` method in `OrderController`, with `orderId` as its corresponding argument. `linkTo(...)` uses the invocation information to create a link builder; `withSelfRel()` attaches the `self` relation to the final link.

Key point to remember: `methodOn(...)` does not invoke the real controller method to execute business logic. The proxy only records the invocation to locate mapping metadata. Services, database queries, and logic inside the controller method body do not run just because `methodOn(...).one(...)` is used to build a link.

## Why use methodOn?

Suppose a controller initially has the mapping `/api/orders/{id}`. Later, the development team changes the prefix to `/v2/orders/{id}`. If every place creating links concatenated `"/api/orders/" + id`, each place would have to be found and fixed. If links are generated based on the controller method, Spring HATEOAS can derive the path from the new mapping.

`methodOn` is useful because:

- **Reuses mappings:** links are generated from `@RequestMapping`, `@GetMapping`, `@PostMapping`, and related mapping annotations.
- **Binds arguments in the right place:** `@PathVariable` values are used to populate variable path segments.
- **Reduces hardcoded URLs:** controllers and assemblers do not have to manually concatenate path strings.
- **Improves consistency:** multiple representations can reference the same controller method to generate links.
- **Supports API evolution:** when mappings change, mapping-based links can update automatically without editing every link-creation site.

`methodOn` does not automatically guarantee that every API change is backward compatible. If clients depend on relations, payload structures, or business rules that have changed, clients may still need updates. It solves URI construction based on existing mappings.

## Basic usage with linkTo

`methodOn(...)` is commonly used alongside `linkTo(...)` via static imports:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

Suppose the controller has an endpoint to read a single order:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        OrderView order = orderService.get(id);
        return EntityModel.of(order);
    }
}
```

Creating a `self` link for an order:

```java
Link self = linkTo(methodOn(OrderController.class).one(order.id()))
    .withSelfRel();
```

Where:

1. `OrderController.class` identifies the controller whose mapping is referenced.
2. `.one(order.id())` identifies the controller method and argument value.
3. `linkTo(...)` creates a link builder based on the resolved mapping.
4. `withSelfRel()` creates a `Link` with the `self` relation.

The result is a `Link` with an `href` matching the order's URI and the `self` relation. There is no need to hardcode `/api/orders/` in the assembler or controller.

## methodOn with PathVariable

The most common case is an endpoint with a path variable:

```java
@GetMapping("/{orderId}")
EntityModel<OrderView> one(@PathVariable("orderId") UUID id) {
    OrderView order = orderService.get(id);
    return EntityModel.of(order);
}
```

Create the link using the exact value to substitute into `orderId`:

```java
Link self = linkTo(methodOn(OrderController.class).one(order.id()))
    .withSelfRel();
```

Spring HATEOAS reads the method mapping and maps the `order.id()` argument into the path variable. Specifying an explicit name in `@PathVariable("orderId")` avoids relying on parameter names preserved in bytecode.

For nested resources, multiple path variables can be passed:

```java
@GetMapping("/{orderId}/items/{itemId}")
EntityModel<OrderItemView> item(
        @PathVariable UUID orderId,
        @PathVariable UUID itemId) {
    return EntityModel.of(orderService.getItem(orderId, itemId));
}
```

Creating a link to a specific order item:

```java
Link itemLink = linkTo(methodOn(OrderController.class)
    .item(order.id(), item.id()))
    .withRel("item");
```

The order of arguments in the `methodOn` call must match the Java method signature. When multiple path variables share the same type, use explicit annotation names and pass them in the right order to avoid linking to the wrong resource.

## methodOn with RequestParam

A controller method can accept query parameters to filter or sort a collection:

```java
@GetMapping
CollectionModel<OrderView> all(
        @RequestParam(required = false) String status,
        @RequestParam(defaultValue = "createdAt,desc") String sort) {
    List<OrderView> result = orderService.findAll(status, sort);
    return CollectionModel.of(result);
}
```

You can reference that method to build a collection link:

```java
Link pendingOrders = linkTo(methodOn(OrderController.class)
    .all("PENDING", "createdAt,desc"))
    .withRel("pending-orders");
```

Arguments passed to the proxy invocation let Spring HATEOAS construct the URI from the method's mapping and request parameters. This allows links to preserve the filter and sort criteria clients need. When creating a link to the currently requested collection itself, pass the current filter/sort values rather than fixed defaults.

For example, if a response was generated from `?status=SHIPPED&sort=createdAt,asc`, the self link should reflect those exact two values. If the link drops the filter, a client following it receives a different collection than the current representation.

## Combining methodOn with class-level mappings

Controllers typically have both class-level and method-level mappings:

```java
@RestController
@RequestMapping("/api/v2/orders")
class OrderController {

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        // ...
    }
}
```

When using:

```java
linkTo(methodOn(OrderController.class).one(orderId)).withSelfRel();
```

Spring HATEOAS combines the class-level `/api/v2/orders` mapping with the method-level `/{id}` mapping. If the prefix changes, the link builder based on the controller mapping picks up the new value.

Mappings can include path prefixes, multiple path patterns, or framework-level configurations. Keep mapping annotations as the source of truth for endpoints and test generated links in the running application.

## Distinguishing methodOn from direct linkTo

`linkTo(...)` and `methodOn(...)` are commonly used together, but each has a distinct role:

| Syntax | Meaning | When appropriate |
| --- | --- | --- |
| `linkTo(OrderController.class)` | Creates a link builder from the controller-level mapping | Need a link to the controller's root mapping or intentionally appending path segments. |
| `linkTo(methodOn(OrderController.class).one(id))` | Creates a link builder from a specific method's mapping and arguments | Need to point to an endpoint with a method-level mapping and path/query parameters. |
| `linkTo(currentMethod)` | Creates a link builder from a previously recorded invocation object | When an invocation has already been created and needs to be reused. |

For instance, `linkTo(OrderController.class).slash(id)` can construct a path by appending segments, but it does not directly reference a method mapping like `methodOn`. When an endpoint has a complex path or multiple variables, `methodOn` generally expresses the target method more clearly.

## Using methodOn in RepresentationModelAssembler

Link-building logic is typically placed in an assembler so controllers do not repeat mapping logic for each item.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {
        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.id()))
                .withSelfRel(),
            linkTo(methodOn(OrderController.class).all(null, "createdAt,desc"))
                .withRel("orders"));
    }
}
```

The assembler above creates a `self` link to the item and an `orders` link to the collection. The example assumes the controller has an `all(String status, String sort)` method as shown earlier. In a real application, avoid hardcoding collection filters/sorts if you need to return to the exact collection the client is viewing; pass the request context or let the controller build the collection link.

`methodOn` is also useful when creating action affordances. For example, a pending order can attach an affordance to the `self` link describing the cancel method:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(OrderController.class).one(order.id()))
    .withSelfRel();

if (order.status() == OrderStatus.PENDING) {
    self = self.andAffordance(
        afford(methodOn(OrderController.class).cancel(order.id())));
}
```

In this case, `methodOn` points to the mapping of the `cancel(...)` operation; `afford(...)` extracts mapping information to describe the affordance. It still does not invoke the order cancellation logic. The server must check permissions and state when an actual cancel request arrives at the endpoint.

## methodOn does not execute business logic

A common misconception is that the expression:

```java
methodOn(OrderController.class).one(orderId)
```

calls `one(orderId)` just like invoking a regular Java object. In reality, `methodOn` creates a proxy that records the invocation so Spring HATEOAS can analyze the mapping. The controller method body is not executed as it would be during a normal HTTP request.

Therefore:

- Do not expect side effects to occur when building links.
- Do not use the mock return value of the proxy invocation as business data.
- Do not place critical logic in a controller body assuming `methodOn` will execute it.
- Only use the proxy call to specify the mapped method and arguments needed to generate the URI.

To fetch data, call the actual service inside the request handler or assembler according to your application design. `methodOn` only solves endpoint referencing.

## Limitations and caveats when using methodOn

`methodOn` relies on mapping metadata and method signatures. Therefore:

1. **The method must have a valid mapping:** a method without a request mapping annotation does not provide an explicit endpoint for link generation.
2. **Pass matching arguments:** path variables, request parameters, or other arguments must align with the method signature and annotations.
3. **Watch out for overloads:** if a controller has multiple methods with the same name, call the exact overload using unambiguous argument types and order.
4. **Do not rely on the method body:** proxy calls do not execute business logic or authorization checks.
5. **Handle public URIs behind proxies:** the link builder uses the request context and forwarded header configuration to construct the right host/scheme. Misconfiguration can produce internal URLs.
6. **Avoid calling methodOn outside a request context without a base URI:** when generating links in batch jobs or background processes, provide a suitable base URI or use a context-appropriate link-building mechanism.

If an endpoint has many complex parameters or a request body, inspect the generated links in responses and use affordances or an appropriate media type when clients need to know how to perform the operation. Not every piece of request information belongs encoded in a URI.

## Testing links created with methodOn

Tests should verify that the final link has the correct relation and URI. With MockMvc, you can inspect the HAL response:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(org.hamcrest.Matchers.endsWith("/api/orders/" + orderId)));
```

This check catches mismatched mappings or path variables. If the API uses a `/api/v2` prefix, verify that the link includes that public prefix as specified in the contract.

In unit tests for an assembler, you can verify the model's relation and URI:

```java
EntityModel<OrderView> model = assembler.toModel(order);

assertThat(model.getRequiredLink(IanaLinkRelations.SELF).getHref())
    .endsWith("/api/orders/" + order.id());
```

To avoid brittle tests tied to dynamic hostnames, check the path suffix or configure a fixed base URI in tests. In integration tests, verify the full host, scheme, and path when the application runs behind a reverse proxy.

Additionally, test cases where:

- Path variables contain special values requiring encoding.
- Class-level or method-level mappings change.
- A controller has multiple method mappings or overloads.
- Query parameters include filters/sorts and the self link needs to preserve context.
- Action relations only appear based on business state.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Concatenating URLs as strings instead of referencing mappings | Links break easily when controller paths change. | Use `linkTo(methodOn(...))`. |
| Thinking methodOn invokes the real controller | Wrong expectations about side effects or return values. | Treat it as an invocation-recording proxy used solely to build URIs. |
| Passing path variables in the wrong order | Link points to the wrong resource or invalid URI. | Follow signature parameter order and declare explicit `@PathVariable` names. |
| Dropping filters/sorts when building collection self links | Clients following the link receive a different result set. | Pass current query values into the `methodOn` call. |
| Using linkTo(controller).slash(...) for complex mappings | Path may not accurately reflect the method-level mapping. | Reference the method-level mapping with `methodOn`. |
| Building links in background tasks assuming a request context | URI may lack host/scheme or fail to build. | Use a configured base URI or a context-appropriate link-building mechanism. |
| Not testing the final URI | Wrong mappings or prefixes slip into responses. | Assert `href`, `rel`, and media type in tests. |

## Key Takeaways

- `methodOn(...)` creates a proxy to record a controller method invocation and its arguments; it does not execute the method body.
- Combine `linkTo(methodOn(...))` to build links from controller mappings.
- Use `methodOn` to populate path variables, reference query parameters, and build links for method-level mappings.
- `withSelfRel()`, `withRel(...)`, and `andAffordance(...)` attach relations or action descriptions to a link.
- Use inside assemblers to reuse link-building logic while preserving collection filter/sort context.
- Pay attention to parameter order, overloads, request context, and forwarded headers.
- Test final URIs and relations in HAL responses to protect the hypermedia contract.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Spring HATEOAS API – Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring HATEOAS API – RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
