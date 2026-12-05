# Declaring the controller class

In Spring HATEOAS, `RepresentationModelAssemblerSupport<T, D>` is a support class for building representation models in Spring MVC applications. When extending this class, the assembler declares the controller class and the resource model type in its constructor. Those two pieces of information help Spring HATEOAS instantiate the model and build the self link based on the controller's mapping.

The controller class parameter is typically the controller class that defines the base mapping of the resource, such as `OrderController.class`. The resource type parameter is the representation class to be instantiated, such as `OrderModel.class`. Declaring the right controller class keeps the links produced by the assembler aligned with the API's URI structure, while keeping data mapping logic in one centralized place.

This lesson focuses on the meaning of the controller class in `RepresentationModelAssemblerSupport`, how to declare the constructor, how `createModelWithId` uses the mapping, how to handle controllers with class-level path variables, the limitations of default self-link generation, and how to test the generated links.

## 1. Why does the assembler need the controller class?

A representation model typically contains exposed data and links to resources. For a single resource, the `self` link needs to point to the URI of that resource itself.

For example, an order management controller has the mapping:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        // Return a single order
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        // Return the collection of orders
    }
}
~~~

The base path of the resource is `/orders`; a specific order has a URI of the form `/orders/{id}`. When the assembler knows `OrderController.class`, Spring HATEOAS can read the class-level mapping to build links associated with this resource.

If you hardcode the URI string in the assembler:

~~~java
Link self = Link.of("/orders/" + order.getId(), "self");
~~~

the assembler becomes tightly coupled to the current route. When the prefix changes to `/api/orders`, every URL string has to be found and updated. Building links from the controller class lets you reuse Spring MVC's mapping metadata.

## 2. Declaring RepresentationModelAssemblerSupport

The `RepresentationModelAssemblerSupport<T, D>` class is in the `org.springframework.hateoas.server.mvc` package. The two generic parameters are:

- `T`: the source object type, usually an entity or domain object.
- `D`: the output representation type, which must extend `RepresentationModel<?>`.

The constructor takes the controller class and the resource type:

~~~java
protected RepresentationModelAssemblerSupport(
    Class<?> controllerClass,
    Class<D> resourceType
)
~~~

Example of declaring an assembler for orders:

~~~java
import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    public OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.getId(), order);

        model.setId(order.getId());
        model.setStatus(order.getStatus());
        model.setTotal(order.getTotal());

        return model;
    }
}
~~~

In the call:

~~~java
super(OrderController.class, OrderModel.class);
~~~

- `OrderController.class` tells the assembler which controller contains the resource mapping.
- `OrderModel.class` tells the assembler which representation type to create.

These are two metadata classes passed to the constructor. The assembler does not instantiate a new controller, invoke the controller's constructor, or execute handler methods during initialization. The controller class is used to look up mappings; the resource type is used to instantiate the model.

## 3. Controller class and resource type serve two different roles

The two constructor parameters are declared side by side, so they are easy to confuse:

| Parameter | Example | Role |
|---|---|---|
| Controller class | `OrderController.class` | Provides the mapping to build the URI |
| Resource type | `OrderModel.class` | Provides the model type returned by the assembler |

The controller class is typically a class annotated with `@RestController` or `@Controller` and Spring MVC mappings. The resource type is a representation class extending `RepresentationModel`.

Example model:

~~~java
import org.springframework.hateoas.RepresentationModel;

import java.math.BigDecimal;
import java.util.UUID;

public class OrderModel extends RepresentationModel<OrderModel> {

    private UUID id;
    private String status;
    private BigDecimal total;

    public OrderModel() {
    }

    public UUID getId() {
        return id;
    }

    public void setId(UUID id) {
        this.id = id;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
~~~

`OrderModel` is the resource type; it is not a controller. Conversely, `OrderController` is not the response payload type that the assembler instantiates.

If you pass the two classes in the wrong order or use a class without an appropriate mapping, the generated link may not match the desired URI or the model may fail to instantiate.

## 4. Class-level mapping determines the base path

`RepresentationModelAssemblerSupport` uses the controller class to build links to the resource. Therefore, pass the controller that actually owns the base mapping of the resource.

Example:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        // ...
    }
}
~~~

Assembler declaration:

~~~java
public OrderModelAssembler() {
    super(OrderController.class, OrderModel.class);
}
~~~

When creating a model with ID `ORD-42`, the self link is built based on the controller mapping and that ID, corresponding to the resource path `/api/v1/orders/ORD-42` in this configuration.

If you change the class-level mapping from `/api/v1/orders` to `/api/orders`, links generated from the controller class will reflect the new mapping. This reduces duplicated URL strings in the assembler.

Do not pass a different controller just because it happens to have an endpoint with the same path at the moment. Choose the controller that actually owns the resource so that the mapping and link semantics do not drift as the system evolves.

## 5. How does createModelWithId() use the controller class?

The `createModelWithId(...)` method is a key helper in `RepresentationModelAssemblerSupport`. It creates an instance of the resource type and adds a self link based on the declared controller class.

Common usage:

~~~java
@Override
public OrderModel toModel(Order order) {
    OrderModel model = createModelWithId(order.getId(), order);

    model.setId(order.getId());
    model.setStatus(order.getStatus());
    model.setTotal(order.getTotal());

    return model;
}
~~~

The first parameter is the ID used to construct the path to the resource. The second parameter is the source entity passed to the model instantiation process. The helper builds the base URI from the controller class's mapping and appends the ID to form the item path; the overload with extra parameters is used to resolve path variables in the class-level mapping. The helper returns an `OrderModel` that already has a self link.

This avoids having to manually write:

~~~java
model.add(
    linkTo(methodOn(OrderController.class).one(order.getId()))
        .withSelfRel()
);
~~~

If you only need a self link following the controller's standard resource structure, `createModelWithId` is concise and consistent.

Note: the helper does not automatically map business fields from the entity to the model. The assembler still needs to set the ID, status, total, or other exposed fields. It also does not automatically add `orders`, `customer`, or `cancel` links; those relation links must be added separately.

## 6. Controllers with class-level path variables

Some APIs organize nested resources. For example, orders belong to a customer:

~~~java
@RestController
@RequestMapping("/customers/{customerId}/orders")
public class CustomerOrderController {

    @GetMapping("/{orderId}")
    public EntityModel<OrderRepresentation> one(
            @PathVariable UUID customerId,
            @PathVariable UUID orderId) {
        // ...
    }
}
~~~

In this case, the controller's base mapping has the path variable `customerId`; the order ID is appended after the collection path segment. When creating the link, the assembler must supply the value needed to resolve the class-level mapping.

`RepresentationModelAssemblerSupport` has an overload that accepts additional parameters:

~~~java
createModelWithId(Object id, T entity, Object... parameters)
~~~

Example:

~~~java
@Override
public OrderModel toModel(Order order) {
    OrderModel model = createModelWithId(
        order.getId(),
        order,
        order.getCustomerId()
    );

    model.setId(order.getId());
    model.setStatus(order.getStatus());
    model.setTotal(order.getTotal());

    return model;
}
~~~

In the example, `order.getId()` is the resource ID appended to the path; `order.getCustomerId()` is the additional value to resolve the path variable in the controller mapping. The order of additional values must match the order of placeholders in the class-level mapping according to URI construction rules.

If the controller has multiple class-level path variables, pass all values in the exact order. Do not leave a placeholder unresolved, and do not pass the order ID in the `customerId` position.

### 6.1. Distinguishing class-level and method-level path variables

Clearly identify which mapping belongs to the controller and which belongs to the handler:

~~~java
@RequestMapping("/customers/{customerId}/orders")
public class CustomerOrderController {

    @GetMapping("/{orderId}")
    public EntityModel<OrderRepresentation> one(
            @PathVariable UUID customerId,
            @PathVariable UUID orderId) {
        // ...
    }
}
~~~

- `customerId` is in the class-level mapping.
- `orderId` is the resource ID portion appended by `createModelWithId(orderId, ...)`.

This structure works well with the default helper: the controller class provides the collection path and the ID is appended to form the item path. If the item URI has a different structure, such as an extra segment after the ID, build the self link directly from the handler method or customize the link construction rather than assuming the helper will always assemble it properly.

## 7. Resources with URIs that do not follow collection/id

`createModelWithId` works best when the item URI is formed from the controller's base mapping plus the ID. Not every API uses this structure.

For example, an endpoint with the mapping:

~~~java
@GetMapping("/by-number/{number}")
public EntityModel<OrderRepresentation> byNumber(
        @PathVariable String number) {
    // ...
}
~~~

If the controller's base mapping is `/orders`, the actual URI is `/orders/by-number/{number}`, not `/orders/{id}`. In that case, do not use `createModelWithId` assuming it will inspect all handler methods and infer the `by-number` segment.

You can build the self link directly from the handler mapping:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).byNumber(order.getNumber())
).withSelfRel();

OrderModel model = instantiateModel(order);
model.add(self);
~~~

This approach lets the URI reflect the exact handler method. If your application frequently uses custom URI structures, consider using a regular `RepresentationModelAssembler` for explicit link control or customizing the link-building mechanism of the support assembler.

The rule of thumb is to choose the helper based on the actual URI shape. Do not force a different endpoint structure into a collection/id convention just to use a convenience method.

## 8. Instantiating the resource type

The `RepresentationModelAssemblerSupport` constructor takes `Class<D> resourceType` to create the representation model. The default mechanism instantiates the resource type via reflection; therefore, the model usually needs an accessible no-arg constructor.

Example:

~~~java
public class OrderModel extends RepresentationModel<OrderModel> {

    public OrderModel() {
    }

    // getters and setters
}
~~~

If the model does not have a no-arg constructor or requires mandatory parameters, you can override `instantiateModel(T entity)` in the assembler:

~~~java
@Override
protected OrderModel instantiateModel(Order order) {
    return new OrderModel(
        order.getId(),
        order.getStatus(),
        order.getTotal()
    );
}
~~~

This example assumes `OrderModel` has a matching constructor. Once you instantiate the model yourself, do not create a second instance inside `toModel`; use the model created during the instantiation step.

Be careful to distinguish `instantiateModel` from `createModelWithId`:

- `instantiateModel(entity)` creates the model from the source object.
- `createModelWithId(id, entity, ...)` creates the model and attaches the self link based on the controller mapping.

If you override `instantiateModel`, the `createModelWithId` helper can use that custom instantiation logic.

## 9. Adding links other than self

The controller class in the constructor only serves the support assembler's resource link-building mechanism. It does not automatically determine every hypermedia relation the API needs.

Complete assembler example:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    public OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.getId(), order);

        model.setId(order.getId());
        model.setStatus(order.getStatus());
        model.setTotal(order.getTotal());

        Link collection = linkTo(
            methodOn(OrderController.class).all()
        ).withRel("orders");

        model.add(collection);

        if (order.canCancel()) {
            model.add(
                linkTo(methodOn(OrderController.class)
                    .cancel(order.getId()))
                    .withRel("cancel")
            );
        }

        return model;
    }
}
~~~

The self link is created by `createModelWithId`; the `orders` and `cancel` links are created explicitly. This separation makes clear which links belong to the default support assembler mechanism and which belong to application business rules.

If the `cancel` relation is only available in certain states, the assembler checks the condition before adding it. The cancel endpoint must still re-verify permissions and state when receiving a request; the presence of a link does not replace authentication or authorization.

## 10. Declaring the controller class when using multiple controllers

A resource type typically has one controller that owns its primary item URI. If multiple controllers operate on the same entity type, choose the controller that matches the canonical URI of the representation.

For example:

- `OrderController` provides the canonical URI for an order.
- `OrderAdminController` provides administrative endpoints.
- `OrderReportController` provides reporting or analytics endpoints.

If an order representation is used in both the customer API and the admin API, you must decide which canonical URI the self link should point to in each context. Do not use a single shared assembler with an arbitrary controller class and expect the self link to fit every use case.

You can create separate assemblers if each API has a different contract or base URI. Alternatively, use a regular assembler and build the self link from the handler method appropriate for the context. The key requirement is that the self link must accurately identify the resource that the representation describes.

## 11. Collection links are not automatically created from the controller class

`RepresentationModelAssemblerSupport` helps create the self link for each model created via `createModelWithId`. That does not mean collection-level links also appear automatically.

When a controller returns a collection:

~~~java
@GetMapping
public CollectionModel<OrderModel> all() {
    List<Order> orders = service.findAll();

    return assembler.toCollectionModel(orders)
        .add(linkTo(methodOn(OrderController.class).all())
            .withSelfRel());
}
~~~

Each `OrderModel` is created via `toModel` and has its own self link. `CollectionModel` still needs a collection-level self link if required by the contract.

For pagination, `next`, `prev`, `first`, and `last` links must be built from the actual pagination state. Declaring the controller class in the support assembler does not automatically infer page metadata or navigation links.

## 12. Testing the controller class and self link

Test both how the assembler constructs the model and the final HTTP response. For unit tests using `WebMvcLinkBuilder`, a request context is needed to generate valid URIs.

Example of setting up a request context:

~~~java
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

MockHttpServletRequest request =
    new MockHttpServletRequest("GET", "/orders");

request.setScheme("https");
request.setServerName("api.example.test");
request.setServerPort(443);

RequestContextHolder.setRequestAttributes(
    new ServletRequestAttributes(request)
);

try {
    OrderModel model = assembler.toModel(order);

    assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
    assertThat(model.getRequiredLink(IanaLinkRelations.SELF).getHref())
        .endsWith("/orders/" + order.getId());
} finally {
    RequestContextHolder.resetRequestAttributes();
}
~~~

The test confirms that the controller class is declared properly and the helper generates the self link with the resource ID. Always reset request attributes in `finally` to avoid leaking context into other tests.

You can also add an integration test with MockMvc:

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href")
        .value(org.hamcrest.Matchers.endsWith("/orders/" + orderId)));
~~~

The integration test verifies that the controller mapping, assembler, serializer, and content negotiation work together. Do not hardcode host or port in standard tests if they depend on the environment; check the path and write dedicated tests for base URIs when needed.

For controllers with nested mappings, add tests that pass the right extra parameters to `createModelWithId` and verify that the self link contains all path variables.

## 13. Common mistakes when declaring the controller class

| Mistake | Consequence | Fix |
|---|---|---|
| Passing the resource model instead of the controller class | No suitable controller mapping to build links | Pass the controller class that owns the resource |
| Passing an admin or reporting controller by mistake | Self link points to the wrong API context | Choose the canonical controller for the representation |
| Missing an appropriate base mapping | Helper-generated URI does not match the item endpoint | Check `@RequestMapping` at the class level |
| Assuming the helper understands every route shape | Wrong self link when item URI has custom segments | Build links from the handler method or customize creation |
| Forgetting class-level path parameters | URI template is not fully resolved | Use the overload with additional parameters |
| Resource type cannot be instantiated | Assembler fails to create the model | Add an appropriate constructor or override `instantiateModel` |
| Thinking `createModelWithId` maps fields automatically | Model has a self link but lacks data | Populate fields inside `toModel` |
| Thinking the controller class adds all relations | Response lacks collection or action links | Add business relations explicitly |
| Not testing the request context | Absolute URI may differ from expectations | Use MockMvc or set up a request context |

## 14. Checklist for declaring assembler support

When creating an assembler based on `RepresentationModelAssemblerSupport`, follow this sequence:

1. Identify the controller that owns the canonical mapping of the resource.
2. Identify the resource type to return and ensure it extends `RepresentationModel`.
3. Extend `RepresentationModelAssemblerSupport<T, D>` with the right source and model types.
4. Call `super(Controller.class, ResourceModel.class)` in the constructor.
5. Implement `toModel(T)` and call `createModelWithId(id, entity)` to create the model with a self link.
6. Map the exposed data fields onto the model.
7. Add collection, relation, and action links according to the API contract.
8. For nested mappings, pass additional path values using the appropriate overload.
9. If the item URI does not follow base-mapping-plus-ID, build the self link from the handler method or adjust the link-building mechanism.
10. Test the self link, relations, path variables, and HAL response.

The controller class is essential metadata that enables the support assembler to construct links following Spring MVC mappings. When you pass the right controller and resource type, `createModelWithId` helps instantiate the representation with a consistent self link. The assembler remains responsible for mapping data and exposing the remaining business relations, helping the API maintain a clear hypermedia contract as routes and internal structures change.

## References

- [Spring HATEOAS Reference Documentation – Representation model assembler](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [RepresentationModelAssemblerSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelAssemblerSupport.html)
- [RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
