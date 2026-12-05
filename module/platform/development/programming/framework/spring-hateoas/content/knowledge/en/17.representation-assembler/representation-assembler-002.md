# The toModel Method

In Spring HATEOAS, `RepresentationModelAssembler` is the component that converts a domain object or source entity into a representation model for the API. The `toModel(T entity)` method is the primary conversion point: it takes a source object, creates the appropriate representation type, maps public data, and attaches the required hypermedia links.

An assembler allows multiple controllers or endpoints to share a single representation for the same resource type. When mapping rules, relation names, or link creation logic change, you have one centralized place to update and test. This is especially useful for REST APIs with hypermedia navigation, where responses must reflect resource state and the next steps advertised by the server.

This lesson focuses on the `toModel` contract, how to implement a general-purpose assembler, how to choose `EntityModel` or a custom model as the output type, how to use `SimpleRepresentationModelAssembler` and `RepresentationModelAssemblerSupport`, how to integrate with controllers, handle optional data, and test the results.

## 1. Role of toModel

The `RepresentationModelAssembler` interface resides in the `org.springframework.hateoas.server` package. It defines how to convert a source type into a `RepresentationModel`.

General signature:

~~~java
public interface RepresentationModelAssembler<
        T, D extends RepresentationModel<?>> {

    D toModel(T entity);

    default CollectionModel<D> toCollectionModel(
            Iterable<? extends T> entities) {
        // Convert each element using toModel(...)
    }
}
~~~

The two generic parameters mean:

- `T` is the source data type, usually a domain object or entity returned by a service or repository.
- `D` is the output representation type and must extend `RepresentationModel`.

The `toModel(T entity)` method accepts a source object and returns the exact type `D`. For example, an assembler can convert an `Order` into `EntityModel<OrderRepresentation>` or convert an `Order` into an application-defined `OrderModel`.

This method is a conversion contract. It does not query data on its own, does not decide HTTP status codes, and does not execute controller handlers. Its main job is to produce a consistent representation from the input object.

## 2. Responsibilities of toModel

A `toModel` implementation typically performs four groups of tasks:

1. **Create the representation:** instantiate a DTO or model containing the data the API wants to expose.
2. **Map data:** copy fields from the source model into the response structure.
3. **Create links:** add `self`, links to related resources, and appropriate action links.
4. **Return the complete model:** return a strongly typed `RepresentationModel` for the controller or framework to serialize.

For example, an `Order` in the business domain might contain internal information such as operational notes, detailed payment records, and ORM relationships. The public response only needs the order ID, status, and total amount. `toModel` is the place to select those fields and attach the links the client needs.

Never return `null` from `toModel`. Every valid input should be converted into a valid representation model, or an appropriate error should be raised if the data cannot be represented. For non-existent resources, the controller or service should handle 404 before calling the assembler; the assembler should not silently turn that case into an empty model.

## 3. Source and Representation Example

Suppose the application has a source model `Order`. The example uses a record to focus on data:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

public record Order(
    UUID id,
    String status,
    BigDecimal total,
    boolean cancellable
) {
    public boolean canCancel() {
        return cancellable;
    }
}
~~~

This is an illustrative source type for the lesson. In a real application, `T` can be a JPA entity, a domain aggregate, or an object returned by another service.

The API uses a separate representation:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

`Order` can contain more properties than `OrderRepresentation`. Separating the two types keeps the API contract from depending directly on the storage structure.

The chosen output type is `EntityModel<OrderRepresentation>`. `EntityModel` wraps the DTO and allows adding `Link` objects. Therefore, the assembler has the generic signature:

~~~java
RepresentationModelAssembler<
    Order,
    EntityModel<OrderRepresentation>>
~~~

`T` is `Order`; `D` is `EntityModel<OrderRepresentation>`. The second generic parameter cannot be a plain DTO, because `D` must be a type extending `RepresentationModel`.

## 4. Implementing toModel with EntityModel

Complete assembler example:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<
            Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        var body = new OrderRepresentation(
            order.id(),
            order.status(),
            order.total()
        );

        var self = linkTo(
            methodOn(OrderController.class).one(order.id())
        ).withSelfRel();

        var orders = linkTo(
            methodOn(OrderController.class).all()
        ).withRel("orders");

        var model = EntityModel.of(body, self, orders);

        if (order.canCancel()) {
            model.add(
                linkTo(methodOn(OrderController.class)
                    .cancel(order.id()))
                    .withRel("cancel")
            );
        }

        return model;
    }
}
~~~

The implementation clearly shows each step:

- Create `OrderRepresentation` from `Order`.
- Create the `self` link pointing to the order detail handler.
- Create the `orders` link pointing to the order collection.
- Add the `cancel` link only when the business state permits.
- Return the `EntityModel` containing the content and links.

`methodOn(...)` records a simulated invocation to the handler method; it does not execute controller logic. `linkTo(...)` reads the mapping metadata to build the URI. When the controller changes its mapping, links generated from the handler can follow the new configuration without rewriting hardcoded path strings in the assembler.

In this example, `order` is non-null. If the service does not find the order, the controller should translate that case into a resource-not-found error before calling `toModel`.

## 5. Choosing the Right Output Type

Not every assembler needs to create a custom model. There are three common approaches:

| Implementation Approach | Output Type | When Appropriate |
|---|---|---|
| General `RepresentationModelAssembler` | `EntityModel<DTO>` or custom model | Need full control over both data mapping and representation type |
| `SimpleRepresentationModelAssembler` | `EntityModel<T>` | Want to keep the source object as content and mainly add links |
| `RepresentationModelAssemblerSupport` | Custom model extending `RepresentationModel` | Want helper support for instantiating the model and creating the `self` link from controller mapping |

If you need to convert `Order` into `OrderRepresentation`, use the general `RepresentationModelAssembler`. If you only want to wrap an existing `Order` and add links, `SimpleRepresentationModelAssembler` can reduce boilerplate. If you have a custom model and want a helper to create the `self` link from a controller, `RepresentationModelAssemblerSupport` is an option.

The choice of output type should reflect the response contract. Do not choose `EntityModel<Order>` just because it requires less code if the entity contains internal data or persistence relationships unsuitable for exposure.

## 6. Using SimpleRepresentationModelAssembler

`SimpleRepresentationModelAssembler<T>` is a simplified variant when the content of `EntityModel` is the source object `T` itself. This interface provides `addLinks` hooks instead of requiring you to write `toModel` manually.

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.SimpleRepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class SimpleOrderAssembler
        implements SimpleRepresentationModelAssembler<Order> {

    @Override
    public void addLinks(EntityModel<Order> model) {
        Order order = model.getContent();

        model.add(
            linkTo(methodOn(OrderController.class).one(order.id()))
                .withSelfRel()
        );

        model.add(
            linkTo(methodOn(OrderController.class).all())
                .withRel("orders")
        );
    }

    @Override
    public void addLinks(
            CollectionModel<EntityModel<Order>> collection) {

        collection.add(
            linkTo(methodOn(OrderController.class).all())
                .withSelfRel()
        );
    }
}
~~~

`SimpleRepresentationModelAssembler` provides default implementations for `toModel(T)` and `toCollectionModel(...)`. For each element, the framework creates an `EntityModel` from the source object and calls `addLinks(EntityModel<T>)`. For a collection, the framework creates a `CollectionModel` and calls `addLinks(CollectionModel<EntityModel<T>>)`.

The important point is that the content type remains `T`. If you want to transform `Order` into an `OrderRepresentation` with a different structure, implement `RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>>` instead of trying to force conversion logic into `SimpleRepresentationModelAssembler`.

## 7. Using RepresentationModelAssemblerSupport

`RepresentationModelAssemblerSupport<T, D>` is a base class in the `org.springframework.hateoas.server.mvc` package. It helps instantiate the representation model and add a `self` link based on the controller class and resource type declared in the constructor.

Custom model example:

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

    public void setId(UUID id) {
        this.id = id;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public void setTotal(BigDecimal total) {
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
~~~

Assembler extending the support class:

~~~java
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
        OrderModel model = createModelWithId(order.id(), order);

        model.setId(order.id());
        model.setStatus(order.status());
        model.setTotal(order.total());

        if (order.canCancel()) {
            model.add(
                linkTo(methodOn(OrderController.class)
                    .cancel(order.id()))
                    .withRel("cancel")
            );
        }

        return model;
    }
}
~~~

`createModelWithId(...)` instantiates the model and adds a `self` link based on the declared controller mapping and the entity ID. Overloads can accept additional URI parameters when the mapping requires multiple values.

By default, the support class instantiates the resource type using reflection and requires the model to have a no-arg constructor. If you want to use a custom constructor or avoid reflection overhead, you can override `instantiateModel(T entity)` to instantiate the model yourself.

This support class does not replace mapping logic in `toModel`. The assembler still needs to populate the representation fields and add the remaining business links.

## 8. Integrating toModel into a Controller

Once the assembler is registered as a Spring bean, the controller can inject it and call `toModel`:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService service,
            OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(
            @PathVariable UUID id) {

        Order order = service.findById(id);
        return assembler.toModel(order);
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        var orders = service.findAll();

        return assembler.toCollectionModel(orders)
            .add(linkTo(methodOn(OrderController.class).all())
                .withSelfRel());
    }
}
~~~

The controller is responsible for receiving requests, calling the service, and returning the result. The assembler converts the source object into a representation. The service is responsible for data retrieval and business rules.

Do not duplicate DTO and link creation logic in individual handlers. When a resource is returned from multiple endpoints, sharing the assembler makes responses more consistent.

The example above assumes `OrderService` returns an `Order` when found and an `Iterable<Order>` for the list. If the service uses `Optional<Order>`, handle the empty case before calling the assembler. If the service uses reactive publishers in WebFlux, use `ReactiveRepresentationModelAssembler` with the signature `toModel(Order, ServerWebExchange)` returning `Mono<D>`; do not use a synchronous assembler in a reactive pipeline just to call `block()`.

## 9. How Do toModel and toCollectionModel Work Together?

`RepresentationModelAssembler` provides a default `toCollectionModel(Iterable<? extends T>)` method. This method converts each element using `toModel` and wraps the representations in a `CollectionModel`.

Conceptually:

~~~java
CollectionModel<D> toCollectionModel(
        Iterable<? extends T> entities) {

    List<D> models = StreamSupport
        .stream(entities.spliterator(), false)
        .map(this::toModel)
        .toList();

    return CollectionModel.of(models);
}
~~~

This is a conceptual illustration of the flow to understand the relationship between the two methods; applications typically call the `toCollectionModel(...)` method provided by the interface directly.

Each element is processed through the same `toModel` logic. Therefore, the `self` link and business links of each resource are generated consistently. `CollectionModel` is its own collection resource and may need collection-level links such as `self`, `search`, `create`, or pagination. Adding collection-level links is not automatically guaranteed just because individual items have links.

Collection links can be added in the controller:

~~~java
return assembler.toCollectionModel(orders)
    .add(linkTo(methodOn(OrderController.class).all())
        .withSelfRel());
~~~

For large datasets, limit the results with pagination or a cursor before creating a collection. `toCollectionModel` accepts a finite `Iterable`; do not use it to collect an infinite source.

## 10. Keeping toModel Focused and Predictable

A good assembler can usually be read like a transformation rule: the input is a source object, and the output is a representation with the appropriate data and links.

Some design principles:

- **Explicit mapping:** select the fields the API needs to expose rather than serializing the entire entity.
- **Do not mutate the source:** avoid updating business state or modifying the entity inside `toModel`.
- **No side effects:** do not send emails, record transactions, or perform actions outside the representation responsibility.
- **Clear conditional links:** only add action links when state and policy allow.
- **Handle relational data intentionally:** only fetch data needed for the representation; avoid triggering mass lazy loading.
- **Return a non-null model:** do not use `null` to indicate a missing resource.
- **Separate responsibilities:** the controller handles HTTP, the service handles business logic, and the assembler handles representation.

If building the representation requires additional data from multiple sources, consider having the service or a query component prepare the necessary data before calling the assembler. This keeps `toModel` from turning into a complex data-querying layer that is hard to test.

## 11. Handling Relationships and Optional Data

An order may be linked to a customer, an invoice, and line items. Not every relationship needs to be embedded in the payload.

If the client needs to access a separate resource, the assembler can add a link:

~~~java
model.add(
    linkTo(methodOn(CustomerController.class)
        .one(order.customerId()))
        .withRel("customer")
);
~~~

If customer details are only needed for quick display, the representation can contain a summary DTO. The `customer` link can still be provided if the client needs to navigate.

For optional data, check explicitly before adding the link:

~~~java
if (order.invoiceId() != null) {
    model.add(
        linkTo(methodOn(InvoiceController.class)
            .one(order.invoiceId()))
            .withRel("invoice")
    );
}
~~~

Do not generate an href with a null ID. If the relationship does not yet exist, omit the link or represent the state according to the API contract. Clients must understand that a relation may be absent in certain states.

## 12. Unit Testing toModel

You can test an assembler directly without making HTTP calls. Tests should verify that the content is mapped correctly and that links appear conditionally.

Example with JUnit and AssertJ:

~~~java
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

@Test
void mapsOrderAndAddsExpectedLinks() {
    Order order = new Order(
        UUID.fromString("7f2d8a6e-3f16-4f41-9a73-1f0b4e6c9a20"),
        "PROCESSING",
        new BigDecimal("125000"),
        true
    );

    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/orders");
    request.setScheme("https");
    request.setServerName("api.example.test");
    request.setServerPort(443);
    RequestContextHolder.setRequestAttributes(
        new ServletRequestAttributes(request)
    );

    try {
        EntityModel<OrderRepresentation> model =
            assembler.toModel(order);

        assertThat(model.getContent().id()).isEqualTo(order.id());
        assertThat(model.getContent().status()).isEqualTo("PROCESSING");
        assertThat(model.getContent().total())
            .isEqualByComparingTo("125000");

        assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
        assertThat(model.hasLink("orders")).isTrue();
        assertThat(model.hasLink("cancel")).isTrue();
    } finally {
        RequestContextHolder.resetRequestAttributes();
    }
}
~~~

When an assembler uses `WebMvcLinkBuilder`, unit tests need a request context if they want to generate absolute URIs. You can configure `MockHttpServletRequest` and `RequestContextHolder`, or test via `MockMvc` so Spring sets up the request context.

Example testing that an action link is absent:

~~~java
@Test
void omitsCancelLinkWhenOrderCannotBeCancelled() {
    Order order = new Order(
        UUID.randomUUID(),
        "DELIVERED",
        new BigDecimal("125000"),
        false
    );

    EntityModel<OrderRepresentation> model =
        assembler.toModel(order);

    assertThat(model.hasLink("cancel")).isFalse();
}
~~~

Unit tests should focus on mapping rules and relations. Avoid hardcoding host, port, or scheme if they depend on the environment.

## 13. Testing the HTTP Response After Calling toModel

Unit tests do not verify the serializer, content negotiation, or controller mapping. Add integration tests to confirm the HAL response that clients receive.

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists());
~~~

If the order is allowed to be cancelled, check the `cancel` relation:

~~~java
mockMvc.perform(get("/orders/{id}", processingOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel.href").exists());
~~~

If the order has been delivered, verify that the link is absent. Testing both the assembler and the HTTP response lets you distinguish model-mapping bugs from hypermedia-serialization bugs.

## 14. Common Mistakes in toModel

| Mistake | Consequence | Solution |
|---|---|---|
| Returning `null` from `toModel` | Collection assembler or controller may produce invalid results | Return a valid representation or throw an appropriate error |
| Using the wrong generic type `D` | Result cannot be assigned to the expected model type | Choose `D` extending `RepresentationModel` |
| Putting persistence entities directly in the response | Exposes internal data, lazy loading, and circular references | Map to a DTO when needed |
| Building links with hardcoded strings | Links do not follow mappings when routes change | Use `WebMvcLinkBuilder` |
| Forgetting the `self` link | Hard for clients to identify the resource URI | Create the `self` link in the assembler or use `AssemblerSupport` |
| Attaching every action link in every state | Clients see unavailable operations | Check state and permissions before adding links |
| Querying multiple relationships inside `toModel` | Increases queries and makes the assembler hard to test | Prepare required data in the service/query layer |
| Using `SimpleRepresentationModelAssembler` when needing a different DTO | Content type remains the source entity | Use the general `RepresentationModelAssembler` |
| Assuming `toCollectionModel` automatically adds `self` for the collection | Collection response lacks collection-level links | Add collection links separately |
| Using a synchronous assembler in WebFlux | Risks blocking the reactive pipeline | Use `ReactiveRepresentationModelAssembler` |

## 15. Implementation Workflow for toModel

When creating an assembler for a new resource, you can follow this sequence:

1. Identify the source type `T` returned by the service.
2. Choose the output type `D`: `EntityModel<DTO>` or a custom model.
3. Declare `RepresentationModelAssembler<T, D>`.
4. Implement `toModel(T)` to map public fields.
5. Create the `self` link from the handler method and attach the appropriate relation.
6. Add links to related resources and conditional action links.
7. Inject the assembler into the controller and call `toModel` for single-resource endpoints.
8. Use `toCollectionModel` for collections and add collection-level links.
9. Test content, relations, link conditions, and the HAL response.
10. If using WebFlux, choose the corresponding reactive assembler and keep all operations within the publisher.

`toModel` is the central place that defines how a domain object becomes a hypermedia resource. When this method maps public data clearly, generates links from mappings, and keeps action rules consistent, controllers can return uniform and easily testable representations. This is the foundation for a Spring HATEOAS API to preserve its navigation contract while internal structures and URIs evolve in a controlled way.

## References

- [Spring HATEOAS Reference Documentation – Representation model assembler](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [SimpleRepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/SimpleRepresentationModelAssembler.html)
- [RepresentationModelAssemblerSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelAssemblerSupport.html)
- [ReactiveRepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/ReactiveRepresentationModelAssembler.html)
