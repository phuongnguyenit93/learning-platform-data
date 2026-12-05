# Link Builder in Spring MVC with Spring HATEOAS

A hypermedia representation needs to expose URIs so clients can navigate to the current resource and related resources. In a Spring MVC application, link generation should be based on controller mappings so that URIs accurately reflect the application's routing configuration. Spring HATEOAS provides `WebMvcLinkBuilder` with two commonly used APIs: `linkTo(...)` and `methodOn(...)`.

`linkTo(...)` resolves the URI part associated with the referenced controller or method. `methodOn(...)` creates a proxy to describe a controller method invocation; Spring HATEOAS reads the mapping annotations and parameters of that call to construct the URI. The controller method is not actually executed during link creation. As a result, the assembler can build links from the exact same mapping metadata that Spring MVC uses to route requests.

## 1. Why use WebMvcLinkBuilder?

Suppose an API has an endpoint to read an order:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{orderId}")
    EntityModel<OrderView> one(
            @PathVariable("orderId") UUID orderId) {
        // Load the order and return the representation.
    }
}
```

The detail URI is formed from the class-level mapping `/orders` and the method-level mapping `/{orderId}`. If you manually concatenate `"/orders/" + orderId`, the assembler would have to maintain the same routing rules independently. When mappings change, manually constructed URI strings can easily become stale.

`WebMvcLinkBuilder` reads mappings from the controller, assembles the URI segments, and handles parameters according to Spring MVC rules. This keeps links in the representation aligned with the controller's routing configuration.

## 2. Two main APIs: linkTo and methodOn

`WebMvcLinkBuilder` resides in the `org.springframework.hateoas.server.mvc` package. Two static methods are typically imported:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

`linkTo(...)` accepts a controller class or a method invocation created by `methodOn(...)`. `methodOn(...)` creates a proxy for the controller to record the referenced method and the arguments passed to it.

Example referencing a detail method:

```java
Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();
```

In this example, Spring HATEOAS reads `@RequestMapping("/orders")`, `@GetMapping("/{orderId}")`, and the `orderId` value to build the order's URI. `.withSelfRel()` attaches the `self` relation for the resource currently being represented.

## 3. Using linkTo with a controller class

When you only need the root URI declared at the controller level, you can pass the class directly into `linkTo(...)`:

```java
Link orders = linkTo(OrderController.class)
        .withRel("orders");
```

With a controller annotated with `@RequestMapping("/orders")`, the link will point to the collection path associated with the controller. This is convenient when you want to expose a link to a resource root or collection without specifying a particular method.

However, `linkTo(OrderController.class)` does not target a specific method. If the controller has multiple endpoints or requires path/query parameters, use `methodOn(...)` to reference the corresponding method.

## 4. Using methodOn to reference a specific endpoint

Example of a controller with a collection endpoint and a detail endpoint:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        // Return order collection.
    }

    @GetMapping("/{orderId}")
    EntityModel<OrderView> one(
            @PathVariable("orderId") UUID orderId) {
        // Return a single order.
    }
}
```

The assembler can build both links:

```java
Link collection = linkTo(methodOn(OrderController.class).all())
        .withRel("orders");

Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();
```

Calling `methodOn(OrderController.class).one(orderId)` does not execute the order-loading logic. It merely records a proxy invocation so Spring HATEOAS can determine the method mapping and parameters to include in the URI.

Do not pass a large domain object into `methodOn(...)` if the endpoint only needs an ID. Pass the exact parameters required by the mapping, especially `@PathVariable` and `@RequestParam`.

## 5. Combining class-level and method-level mappings

Spring MVC commonly combines `@RequestMapping` at the class level with method-level mappings. `WebMvcLinkBuilder` relies on both parts as well.

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping("/{orderId}")
    EntityModel<OrderView> one(
            @PathVariable("orderId") UUID orderId) {
        // ...
    }
}
```

When calling:

```java
Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();
```

The URI is built from `/api/orders` and `/{orderId}`. If the group of endpoints is moved to a different prefix, updating the controller's mapping is automatically reflected in links generated from that mapping.

This also applies to multi-segment mappings or API version prefixes. Avoid duplicating prefixes like `/api/v1` in the assembler if the controller already declares the corresponding mapping.

## 6. Populating PathVariable values

When an endpoint declares `@PathVariable`, pass the corresponding values to the proxy method:

```java
@GetMapping("/{orderId}/items/{itemId}")
EntityModel<OrderItemView> item(
        @PathVariable("orderId") UUID orderId,
        @PathVariable("itemId") UUID itemId) {
    // ...
}
```

Creating the link:

```java
Link itemLink = linkTo(methodOn(OrderController.class)
        .item(orderId, itemId))
        .withRel("item");
```

Spring HATEOAS uses the arguments to expand the path variables according to the mapping. This ensures URIs are generated consistently and avoids string concatenation bugs, especially when values contain characters that need URL encoding.

Parameter names in `@PathVariable("orderId")` should be declared explicitly if the project does not guarantee Java parameter name metadata is preserved at compile time. This keeps mappings and the link builder independent of how the compiler stores variable names.

## 7. Populating RequestParam in links

If a controller method has `@RequestParam`, you can reference the method with the query values you want to expose:

```java
@GetMapping("/search")
CollectionModel<EntityModel<OrderView>> search(
        @RequestParam("status") OrderStatus status) {
    // ...
}
```

Creating a search link for a specific status:

```java
Link pendingOrders = linkTo(methodOn(OrderController.class)
        .search(OrderStatus.PENDING))
        .withRel("pending-orders");
```

The query value provided in the proxy call is placed into the URI according to the method's mapping. Use this approach when you want to expose a specific search with clear semantics for the client.

If you want the client to choose filter or query values dynamically, expose a search endpoint and document the parameters using an appropriate contract; do not build a fixed link with dummy values expecting the client to know how to modify it. For optional parameters, only pass the values you actually want fixed in the link.

## 8. Complete example: assembler creating self and association links

Suppose an order representation needs a self link, a collection link, and a link to the customer:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        Link self = linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel();

        Link customer = linkTo(methodOn(CustomerController.class)
                .one(order.getCustomer().getId())).withRel("customer");

        return EntityModel.of(view, self, customer);
    }
}
```

The assembler converts the domain object into a DTO and uses `WebMvcLinkBuilder` to create links based on controller mappings. The `customer` relation belongs to the API's vocabulary, while `href` is generated from `CustomerController.one(...)`.

If the customer association may be null or should not be exposed, check the business condition before adding the link. Generating a link does not replace authorization; the customer endpoint must still enforce access control when a request arrives.

## 9. Adding links to RepresentationModel or EntityModel

Spring HATEOAS models provide APIs to add links. For a custom model extending `RepresentationModel`, you can call `add(...)`:

```java
public class OrderModel extends RepresentationModel<OrderModel> {
    private UUID id;
    private String status;

    // Getters and setters.
}
```

The assembler can add links after instantiating the model:

```java
OrderModel model = new OrderModel();
model.setId(order.getId());
model.setStatus(order.getStatus().name());

model.add(linkTo(methodOn(OrderController.class)
        .one(order.getId())).withSelfRel());

return model;
```

With an existing DTO, `EntityModel.of(content, links...)` is usually more concise. Either approach works, as long as the final model preserves the exact relations and URIs specified by the API contract.

## 10. Creating collection links and item links separately

A collection response typically needs a self link for the collection and a separate self link for each item. You can create the collection link in the controller or in a collection assembler:

```java
CollectionModel<EntityModel<OrderView>> model =
        orderAssembler.toCollectionModel(orderService.findAll());

Link self = linkTo(methodOn(OrderController.class).all())
        .withSelfRel();

model.add(self);
return model;
```

Among these, `PagedResourcesAssembler` is better suited when an endpoint is paginated because it creates a `PagedModel`, page metadata, and navigation links. Do not manually construct `next`/`prev` links by incrementing page numbers when Spring Data and Spring HATEOAS already provide pagination mechanisms.

Avoid adding two `self` links with the same meaning from both an item assembler and a collection controller. Each representation should have one self link matching the exact resource it represents.

## 11. URIs are built based on the current request

`WebMvcLinkBuilder` methods typically use the current servlet request as the base to determine the scheme, host, port, and servlet mapping, then combine them with the controller mapping. Thus, during an actual MVC request, links reflect the application's context path or base URI.

This is especially important when the application runs behind a reverse proxy or ingress. If the proxy modifies the host, scheme, or prefix, Spring's forwarded headers configuration must be properly set up so the application generates accurate public URIs. Do not trust forwarded headers from untrusted sources; only enable processing them in controlled proxy environments.

Do not hardcode `http://localhost:8080` or deployment hostnames in assemblers. Use controller mappings and request/proxy configuration so URIs are generated according to the runtime environment.

## 12. Request context when building links in tests

Because the link builder relies on the current servlet request, calling it in an environment without a request context can throw an error or produce unexpected URIs. Integration tests using MockMvc automatically provide a request context while executing controllers.

Example endpoint test:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/orders/" + orderId)))
    .andExpect(jsonPath("$._links.customer.href")
            .value(endsWith("/customers/" + customerId)));
```

If a unit test invokes an assembler directly without a servlet request, set up an appropriate request context in the test or move URI assertions into a MockMvc integration test. Do not let tests depend on an arbitrary hostname on a developer machine.

## 13. Testing that links adapt to mapping changes

One benefit of the link builder is that links follow controller mappings. You can verify this by:

1. Asserting the URI generated under the current mapping.
2. Changing the mapping in a test branch or controlled test configuration.
3. Asserting the new link reflects the updated mapping.
4. Asserting relations such as `self` or `customer` remain stable.

You do not need separate tests for every route if integration tests already verify key controller mappings. Focus on routes with prefixes, path variables, query parameters, or complex proxy configurations.

## 14. Distinguishing WebMvcLinkBuilder from WebFlux link builder

`WebMvcLinkBuilder` is designed for Spring MVC and relies on the servlet request model. If the application uses Spring WebFlux, use `WebFluxLinkBuilder` along with the appropriate reactive APIs.

Do not use `WebMvcLinkBuilder` in a reactive controller simply because the method names look similar. The two stacks have different request context and request handling mechanisms. Choose the builder that matches your application's web stack.

## 15. Common mistakes

**Manually concatenating URI strings.** Controller mapping changes can break old links. Use `linkTo(methodOn(...))` to build URIs from mappings.

**Confusing linkTo(Class) with methodOn.** `linkTo(Class)` is suited for controller-level mappings; `methodOn` references a specific endpoint along with parameters.

**Thinking methodOn executes the controller.** It creates a proxy to record the invocation and mapping; it does not run endpoint logic.

**Passing incorrect path or query arguments.** Argument order and values must match the method signature. Test generated URIs for mappings with multiple parameters.

**Using the wrong relation.** Links to the resource itself use `self`; links to a customer or collection use appropriate relations like `customer` or `orders`.

**Hardcoding host and port.** Rely on the request context and forwarded header configuration suited to the deployment environment.

**Building links outside a request context without setup.** Use MockMvc or initialize a request context in tests.

**Using WebMvcLinkBuilder in WebFlux.** Choose `WebFluxLinkBuilder` for reactive applications.

**Rebuilding pagination links manually.** Use `PagedResourcesAssembler` for consistent page metadata and links.

## 16. Hands-on exercise and completion criteria

Build links for an order API in Spring MVC:

1. Create `OrderController` with class-level mapping `/orders`.
2. Declare a collection endpoint `GET /orders` and a detail endpoint `GET /orders/{orderId}`.
3. Use `linkTo(OrderController.class)` to build a link to the collection mapping.
4. Use `linkTo(methodOn(OrderController.class).one(orderId))` to build a self link for an order.
5. Create `CustomerController` and add a `customer` association link from the order.
6. Create a search endpoint accepting `@RequestParam` and build a link with a specific query value.
7. Change the mapping to prefix `/api/orders` and verify generated URIs update automatically.
8. Test the HAL response using MockMvc.
9. Run the application behind a reverse proxy in a test environment and verify scheme/host/prefix if the API exposes absolute URIs.
10. If using WebFlux, replace the builder with the corresponding WebFlux API.

You have mastered link building in Spring MVC when you can use `linkTo(...)` for controller mappings, `methodOn(...)` for specific endpoints, pass path/query parameters accurately, add links to representation models, and test URIs within a servlet request context. This approach keeps hypermedia links aligned with Spring MVC mappings and reduces reliance on hardcoded URIs.

## Official references

- [Spring HATEOAS Reference Documentation – Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder)
- [WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Spring HATEOAS Reference Documentation – WebFlux support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.webflux)
- [Spring Framework – Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
