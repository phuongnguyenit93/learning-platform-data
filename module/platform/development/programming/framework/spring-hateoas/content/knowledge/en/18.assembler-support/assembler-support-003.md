# Declaring the model class for RepresentationModelAssemblerSupport

When building an API with Spring HATEOAS, an assembler converts a domain object into a representation model that clients can read and navigate. If you want to define your own class to represent a resource, you need to declare that class extending `RepresentationModel` and choose the appropriate generic type. With Spring MVC, `RepresentationModelAssemblerSupport<T, D>` can reduce boilerplate when instantiating the model and adding a self link based on the controller and resource identifier.

This lesson focuses on how to declare a model class, how to pass the model type to assembler support, constructor requirements, how to override `instantiateModel(...)`, and how to use `createModelWithId(...)`. The running example is an order API. The goal is to distinguish a domain entity from a representation class and build a model with a clear structure and an accurate self link.

## 1. What is a model class in Spring HATEOAS?

A model class is a Java type that describes the data an API exposes to clients. It may contain a subset of fields from a domain object, aggregated data from multiple sources, or fields designed specifically for the API contract. A model class can carry hypermedia links via `RepresentationModel`.

For example, the domain object `Order` may contain payment details, internal notes, and relationships to many other entities. Clients only need the order ID, status, and total amount. You can declare a dedicated model:

```java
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
```

`OrderModel` extends `RepresentationModel<OrderModel>`, so the model can hold `Link` instances and use Spring HATEOAS link management methods. The getters allow Jackson to read properties for response serialization. This is a representation class, not a JPA entity, and does not need to contain the entire domain structure.

## 2. Why must the generic parameter point to the model class itself?

Declaring `RepresentationModel<OrderModel>` uses a generic self type. The type parameter tells Spring HATEOAS the concrete model type extending the base class. This allows fluent operations such as `add(...)` to return `OrderModel` rather than a generic supertype.

For example:

```java
OrderModel model = new OrderModel();

OrderModel result = model.add(Link.of("/orders/42").withSelfRel());
```

If you declare another model, pass that model's type:

```java
public class CustomerModel extends RepresentationModel<CustomerModel> {
    // Customer representation properties.
}
```

Do not use `RepresentationModel<OrderModel>` for `CustomerModel`. The self type should reflect the actual subclass so the type system preserves the proper relationship.

## 3. Distinguishing model class, DTO, and domain entity

These three types may share some fields, but they serve different purposes:

| Type | Responsibility | Should it hold hypermedia links? |
| --- | --- | --- |
| Domain entity (`Order`) | Business model, state, and application rules. | Typically no. |
| DTO (`OrderView`) | Transfers data between layers or defines API payloads. | Can be wrapped in `EntityModel`. |
| Model class (`OrderModel`) | Describes the public representation and can carry links. | Yes, via `RepresentationModel`. |

Do not return a JPA entity directly just because it already has the needed fields. Doing so can couple the API contract to the storage schema, leak internal fields, or trigger lazy relationships. A model class lets you choose which fields to expose and manage links independently of the domain.

If a DTO already satisfies the contract completely and only needs links added, `EntityModel<OrderView>` may be simpler. A dedicated model class is suitable when you need a specialized representation type, custom properties, or want to use `RepresentationModelAssemblerSupport` with a specific resource type.

## 4. Declaring generic types of RepresentationModelAssemblerSupport

`RepresentationModelAssemblerSupport<T, D>` is the base class for assemblers in Spring MVC. The two generic parameters mean:

- `T`: the input domain object type, e.g. `Order`.
- `D`: the output model type, which must extend `RepresentationModel<?>`, e.g. `OrderModel`.

A basic assembler declaration:

```java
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
        model.setStatus(order.getStatus().name());
        model.setTotal(order.getTotal());
        return model;
    }
}
```

The base class constructor takes two classes:

- `OrderController.class` indicates the controller whose mapping is used to build the self URI.
- `OrderModel.class` indicates the resource type to instantiate.

`createModelWithId(...)` instantiates the model and adds the self link based on the controller and ID. Then the assembler populates the exposed data fields and returns the model.

## 5. Role of the model class constructor

By default, `RepresentationModelAssemblerSupport` instantiates the resource type using reflection and assumes the model has a no-argument constructor. Therefore, a model class using the default instantiation mechanism needs an accessible no-arg constructor as required by reflection.

For example:

```java
public class OrderModel extends RepresentationModel<OrderModel> {

    private UUID id;
    private String status;

    public OrderModel() {
    }

    // Getters and setters.
}
```

If the model only declares a parameterized constructor, Java does not generate a no-arg constructor automatically. In that case, the default reflection mechanism may fail to instantiate the model. You have two options: add a no-arg constructor or override `instantiateModel(...)` to create the instance yourself using the desired constructor.

The no-arg constructor requirement here relates to how assembler support instantiates the model. It does not mean every representation class in every Spring HATEOAS usage must have a no-arg constructor.

## 6. Overriding instantiateModel to use a custom constructor

If you want an immutable model with `final` fields, you can declare a full constructor and override `instantiateModel(T entity)`. This method receives the domain object and returns an instance of the model class.

Immutable model:

```java
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;
    private final BigDecimal total;

    public OrderModel(UUID id, String status, BigDecimal total) {
        this.id = id;
        this.status = status;
        this.total = total;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

Assembler instantiating the model via its constructor:

```java
@Component
public class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    public OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    protected OrderModel instantiateModel(Order order) {
        return new OrderModel(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );
    }

    @Override
    public OrderModel toModel(Order order) {
        return createModelWithId(order.getId(), order);
    }
}
```

In this case, `createModelWithId(...)` calls the overridden model instantiation logic and then adds the self link. `instantiateModel(...)` should only create and populate the model's data; do not add the self link there because `createModelWithId(...)` handles it.

Overriding `instantiateModel` also avoids reflective instantiation when a project prefers a dedicated constructor. Choose the instantiation approach based on your model structure and data control needs.

## 7. Using createModelWithId to add the self link

`createModelWithId(Object id, T entity)` is a protected method on `RepresentationModelAssemblerSupport`. It creates the model through `instantiateModel(...)` and adds a link with the `self` relation to the resource identified by the ID.

For example:

```java
@Override
public OrderModel toModel(Order order) {
    OrderModel model = createModelWithId(order.getId(), order);
    model.add(Link.of("/customers/" + order.getCustomerId(), "customer"));
    return model;
}
```

The self link is created by `createModelWithId`; the assembler only adds the `customer` link to the related resource. In real applications, build the `customer` link from the corresponding controller mapping instead of concatenating URI strings manually.

The base class also provides the `createModelWithId(Object id, T entity, Object... parameters)` overload to pass additional parameters for link construction when the route needs them. Verify the generated URI in tests if the controller has complex mappings or multiple parameters. For routes that do not match the simple controller-mapping-plus-ID pattern, you can build links directly using `WebMvcLinkBuilder` inside the assembler.

Do not call `createModelWithId(...)` and then manually add another `self` link for the same item. Doing so can produce duplicate links with the same relation and make it harder for clients to determine the primary URI.

## 8. Relationship between controller class and model class

The `RepresentationModelAssemblerSupport` constructor takes the controller class and the resource type class. The two classes serve two distinct roles:

- The controller class provides the mapping context to construct the self link.
- The model class specifies the object type instantiated and returned by the assembler.

Controller example:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{id}")
    OrderModel one(@PathVariable UUID id) {
        // Load the order and return the representation.
    }
}
```

Assembler declaration:

```java
public OrderModelAssembler() {
    super(OrderController.class, OrderModel.class);
}
```

When `createModelWithId(order.getId(), order)` is called, the base class uses the controller class and ID to build the self link. The common pattern is a controller with a class-level `/orders` mapping and a detail endpoint accepting an ID. If the controller has multiple complex routes, nested mappings, or detail routes that do not match the expected structure, verify the actual `href` and consider using `linkTo(methodOn(...))` to point to the exact target method.

## 9. Adding other relations after instantiating the model

`RepresentationModelAssemblerSupport` helps create the instance and the self link; it does not determine other business relations. After creating the model, the assembler can add the necessary links:

```java
@Override
public OrderModel toModel(Order order) {
    OrderModel model = createModelWithId(order.getId(), order);

    if (order.canBeCancelled()) {
        model.add(linkTo(methodOn(OrderController.class)
                .cancel(order.getId())).withRel("cancel"));
    }

    model.add(linkTo(methodOn(CustomerController.class)
            .getCustomer(order.getCustomerId())).withRel("customer"));

    return model;
}
```

This example assumes the controllers have corresponding mapped methods. `cancel` is only advertised when the domain object indicates the order can be cancelled. However, the cancel endpoint must still check permissions and state when a request arrives; the presence of a link is not an authorization mechanism.

Separating self-link creation from business relations keeps the model class focused on describing the representation while the assembler coordinates how data and links are exposed.

## 10. How is toCollectionModel inherited?

`RepresentationModelAssemblerSupport` implements `RepresentationModelAssembler`, so the assembler can use `toCollectionModel(...)` without writing a manual collection conversion loop.

```java
@GetMapping
CollectionModel<OrderModel> all() {
    CollectionModel<OrderModel> collection =
            orderModelAssembler.toCollectionModel(orderService.findAll());

    collection.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    return collection;
}
```

`toCollectionModel` applies `toModel(...)` to each `Order`, so every `OrderModel` receives a self link via `createModelWithId(...)`. The controller adds a separate self link for the collection itself. Do not iterate over each item to add `self` again if the assembler already created it.

`toCollectionModel` does not automatically generate pagination metadata or `prev` and `next` links. If the input data is a `Page<Order>` and the API needs page metadata, use `PagedResourcesAssembler` to produce a `PagedModel`.

## 11. When should you use RepresentationModelAssemblerSupport?

This support class is suitable when:

- The application uses Spring MVC.
- The model class is a concrete type extending `RepresentationModel`.
- The controller mapping and resource ID are sufficient to generate the self link by convention.
- You want to reuse the model instantiation and self-link generation mechanism.
- You want to customize the constructor by overriding `instantiateModel(...)`.

If you only need to wrap a DTO, `EntityModel.of(dto, links...)` and an assembler directly implementing `RepresentationModelAssembler` may be simpler. If a route needs custom URI generation or depends on many parameters, `WebMvcLinkBuilder` with `linkTo(methodOn(...))` can express it more accurately.

`RepresentationModelAssemblerSupport` is in the `org.springframework.hateoas.server.mvc` package, so it is a Spring MVC utility. For Spring WebFlux, use `ReactiveRepresentationModelAssembler` and `WebFluxLinkBuilder` instead of putting the MVC support class into a reactive controller.

## 12. Testing the model class and assembler support

Tests should verify that the model is instantiated properly, the exposed data is accurate, and the self link is created exactly once.

Assembler test example:

```java
@Test
void createsOrderModelWithSelfLink() {
    Order order = anOrderWithId(orderId);

    OrderModel model = assembler.toModel(order);

    assertThat(model.getId()).isEqualTo(orderId);
    assertThat(model.getStatus()).isEqualTo(order.getStatus().name());
    assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
    assertThat(model.getRequiredLink(IanaLinkRelations.SELF).getHref())
            .endsWith("/orders/" + orderId);
}
```

`anOrderWithId` represents a project fixture or factory. If the assembler uses MVC mappings to construct URIs, set up an appropriate request context in unit tests or verify full URIs with web tests.

Collection test:

```java
@Test
void createsACollectionOfOrderModels() {
    CollectionModel<OrderModel> result =
            assembler.toCollectionModel(List.of(firstOrder, secondOrder));

    assertThat(result.getContent()).hasSize(2);
    assertThat(result.getContent()).allSatisfy(model ->
            assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue()
    );
}
```

HTTP test using MockMvc to verify HAL serialization:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/orders/" + orderId)));
```

In addition, test empty collections, items with distinct IDs, non-duplicate URIs, and responses behind a reverse proxy if the application produces absolute URIs.

## 13. Common mistakes when declaring a model class

**Passing the wrong generic type.** The assembler's `D` parameter must be the actual model class. If the model is `OrderModel`, declare `RepresentationModelAssemblerSupport<Order, OrderModel>`.

**Forgetting the generic self type.** Use `RepresentationModel<OrderModel>` so fluent operations preserve the concrete type.

**Missing a no-arg constructor when using default reflection.** `RepresentationModelAssemblerSupport` assumes a no-arg constructor by default. If the model uses a different constructor, override `instantiateModel(...)`.

**Adding the self link twice.** `createModelWithId(...)` already adds the `self` relation; do not add the same relation manually again.

**Adding links inside instantiateModel.** This method should create the model and populate data. Let `createModelWithId(...)` handle the self link.

**Confusing the controller class with the model class.** The controller class is used to build URIs; the resource type is used to instantiate the representation.

**Using the MVC assembler in WebFlux.** This support class belongs to the MVC package. Use a reactive assembler for WebFlux.

**Exposing a JPA entity directly as the representation.** Select the API fields to expose and convert them into a model class to avoid coupling the contract to the storage structure.

## 14. Practice exercise and completion criteria

Create a model and assembler for an order API:

1. Declare `OrderModel extends RepresentationModel<OrderModel>` with `id`, `status`, and `total` fields.
2. Create `OrderModelAssembler extends RepresentationModelAssemblerSupport<Order, OrderModel>`.
3. Call `super(OrderController.class, OrderModel.class)` in the constructor.
4. Implement `toModel` using `createModelWithId(order.getId(), order)`.
5. Try both a model with a no-arg constructor and an immutable model using a parameterized constructor.
6. Override `instantiateModel` for the immutable model version.
7. Add business links such as `customer` or `cancel` after creating the self link.
8. Use `toCollectionModel` to convert a list and add a dedicated self link for the collection.
9. Write tests verifying the data fields, self link, and HAL response.
10. Try changing the controller mapping and check the URI generated from the new mapping.

You have mastered declaring a model class when you can choose the right generic types, separate the representation from the domain entity, understand the assembler support constructor requirements, override `instantiateModel(...)` when needed, and use `createModelWithId(...)` to generate consistent self links. This forms the foundation for building clean and maintainable Spring HATEOAS assemblers.

## Official references

- [Spring HATEOAS Reference Documentation – Representation model assembler](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.representation-model-assembler)
- [RepresentationModelAssemblerSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelAssemblerSupport.html)
- [RepresentationModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
