# Assembler and DTO Mapping

In a Spring HATEOAS API, domain data (domain model) and data exposed over HTTP often have different structures. A JPA entity may contain persistence relationships, internal fields, or business-specific properties; a response DTO should only contain the fields clients need. After converting an entity into a DTO, the application also needs to attach hypermedia links such as `self`, `orders`, or `cancel`.

`RepresentationModelAssembler<T, D>` consolidates the step of converting a source object `T` into a representation model `D`. When `D` is `EntityModel<OrderResponse>`, the assembler coordinates two tasks: calling a mapper to build the DTO and adding the appropriate links to the `EntityModel`. As a result, the controller can focus on fetching data and returning the model, while mapping and hypermedia link-creation rules are reused.

This lesson belongs to the **Representation assembler** chapter in the **SPRING_HATEOAS** module, focusing on the boundary between DTO mapping and hypermedia assembly, how to implement `RepresentationModelAssembler`, using the assembler for items, collections, and paginated pages, as well as testing the response contract.

After this lesson, you will be able to:

- Distinguish a domain-to-DTO mapper from `RepresentationModelAssembler`.
- Design response DTOs decoupled from persistence entity structures.
- Implement `RepresentationModelAssembler<T, EntityModel<D>>`.
- Build links from the source entity and DTO data.
- Reuse the assembler for detail, collection, and `PagedModel` endpoints.
- Separate state-based link rules from the controller.
- Test DTO content, relations, media types, and different states.

## 1. Two Distinct Steps: Mapping and Assembly

A HATEOAS endpoint typically transforms data across two layers:

1. **Data mapping:** convert a domain object or entity into a DTO matching the API contract.
2. **Hypermedia assembly:** wrap the DTO in `EntityModel` or another `RepresentationModel` type, then attach links describing the resource and navigation capabilities.

```mermaid
flowchart TD
    A[Repository / Service] --> B[Domain entity]
    B --> C[DTO mapper]
    C --> D[Response DTO]
    B --> E[Link mapping]
    D --> F[RepresentationModelAssembler]
    E --> F
    F --> G[EntityModel DTO + links]
    G --> H[HAL / HTTP response]
```

These two steps have different responsibilities:

| Component | Input | Output | Responsibility |
|---|---|---|---|
| DTO mapper | Entity/domain object | DTO | Selects and transforms exposed data. |
| `RepresentationModelAssembler` | Entity/domain object | Representation model | Creates the DTO, adds links, and returns the hypermedia model. |
| Controller | HTTP request and service | HTTP response | Coordinates queries, handles status codes, and returns the model. |

You can write a dedicated mapper and inject it into the assembler, or map the DTO directly inside `toModel` if the logic is minimal. For systems with many fields, nested objects, or reusable mapping rules, extracting a mapper makes the assembler easier to read and test.

Do not place core business rules in the mapper or assembler. The mapper converts data; the assembler builds representations and links; the service/domain layer still decides business rules such as calculating totals, confirming orders, or allowing cancellation.

## 2. Designing the Response DTO

Suppose an order entity has `id`, `status`, `total`, `createdAt`, and a relationship to a customer. The API only needs to expose the order ID, status, total, creation timestamp, and customer name:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderResponse(
        Long id,
        String status,
        BigDecimal total,
        Instant createdAt,
        String customerName
) {}
```

This DTO is the endpoint's data contract. It does not need to extend `RepresentationModel`, because the assembler will wrap it in `EntityModel<OrderResponse>`. This separates the JSON data structure from hypermedia links.

A good DTO should:

- Expose only the fields clients are authorized to see and genuinely need.
- Use clear, stable data types without leaking persistence proxies or collections.
- Avoid referencing other JPA entities directly if there is a risk of lazy loading or circular references.
- Support derived fields like `customerName` without modifying the entity schema.
- Keep field names and semantics stable according to the API contract.

Do not return entities directly just to save a DTO class if the entity contains internal data, complex relationships, or has a lifecycle different from the API. A DTO lets you control exactly what gets serialized.

## 3. Creating an Entity-to-DTO Mapper

The mapper is responsible for transforming data. It can be written manually with a simple class or method:

```java
import org.springframework.stereotype.Component;

@Component
public class DefaultOrderMapper implements OrderMapper {

    @Override
    public OrderResponse toResponse(Order order) {
        return new OrderResponse(
                order.getId(),
                order.getStatus().name(),
                order.getTotal(),
                order.getCreatedAt(),
                order.getCustomer().getName()
        );
    }
}
```

The mapper contract is a small interface:

```java
public interface OrderMapper {
    OrderResponse toResponse(Order order);
}
```

The example assumes `Order` has `getStatus()`, `getCustomer()`, and corresponding getters; `getCustomer()` must return a relationship loaded within the transaction scope or prepared beforehand by the service. Otherwise, accessing `getCustomer().getName()` can trigger lazy loading outside a transaction or cause unwanted queries.

If complex mapping or many DTOs are needed, you can use MapStruct. MapStruct generates mapper code at compile time:

```java
import org.mapstruct.Mapper;
import org.mapstruct.Mapping;

@Mapper(componentModel = "spring")
public interface OrderMapper {

    @Mapping(target = "customerName", source = "customer.name")
    OrderResponse toResponse(Order order);
}
```

The MapStruct snippet is an alternative implementation for the `OrderMapper` interface; do not register both `DefaultOrderMapper` and the MapStruct mapper at the same time if both are beans for the same interface. MapStruct can convert enums to string names in basic cases; for custom display rules, declare explicit conversion methods.

MapStruct requires the corresponding dependency and annotation processor in your Maven or Gradle configuration. This is a mapping-layer choice; Spring HATEOAS does not require MapStruct. A manual mapper is completely suitable when the number of fields is small and transformations are straightforward.

## 4. Implementing RepresentationModelAssembler

`RepresentationModelAssembler<T, D>` is in the `org.springframework.hateoas.server` package. Parameter `T` is the source object; `D` is the representation model type, which must extend `RepresentationModel`.

With the `Order` entity and `OrderResponse` DTO, it can be implemented as follows:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    private final OrderMapper mapper;

    public OrderModelAssembler(OrderMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse response = mapper.toResponse(order);

        return EntityModel.of(
                response,
                linkTo(methodOn(OrderController.class).one(order.getId()))
                        .withSelfRel(),
                linkTo(methodOn(OrderController.class).all())
                        .withRel("orders")
        );
    }
}
```

The `toModel` method is the entry point for converting one entity into one representation. It calls the mapper to produce the content and attaches two links:

- `self` pointing to the detail endpoint of the order itself.
- `orders` pointing to the order collection.

`methodOn(...)` uses controller mappings to build URIs. This proxy invocation does not execute controller business logic. The assembler does not query repositories; the `Order` object must already be supplied by the controller or service.

If you do not need a dedicated mapper, you can instantiate the DTO directly in `toModel`. However, as mapping logic grows, keeping the mapper separate lets the assembler focus on links and representations.

## 5. Adding Links Based on Resource State

A representation can expose different actions depending on business state. For example, an order may only be cancelled when its status is `PENDING`:

```java
@Override
public EntityModel<OrderResponse> toModel(Order order) {
    OrderResponse response = mapper.toResponse(order);

    EntityModel<OrderResponse> model = EntityModel.of(
            response,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                    .withSelfRel(),
            linkTo(methodOn(OrderController.class).all())
                    .withRel("orders")
    );

    if (order.getStatus() == OrderStatus.PENDING) {
        model.add(linkTo(methodOn(OrderController.class).cancel(order.getId()))
                .withRel("cancel"));
    }

    return model;
}
```

Clients inspect the `cancel` relation to know whether cancellation is advertised. If the order is already delivered or cancelled, the assembler omits this link.

Hiding a link does not replace security. The `cancel` endpoint must still check permissions, current state, and business preconditions upon receiving a request. State can change between the time a client receives a representation and the time it sends an action.

If availability rules are complex—for instance depending on user permissions or policies—you can inject a dedicated policy/service into the assembler to determine which links to expose. Do not reimplement business rules inside the assembler that already belong in the service/domain layer.

## 6. Using the Assembler in a Controller for a Single Item

The controller does not need to know how DTOs or links are constructed. It fetches the entity from the service and calls `toModel`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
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

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable Long id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

The controller is responsible for HTTP handling and the not-found case. `OrderService` is responsible for querying and preparing required data. `OrderModelAssembler` is responsible for DTO conversion and link creation. Each class has one clear responsibility, so it can evolve more independently.

## 7. Using the Assembler for Collections

`RepresentationModelAssembler` provides `toCollectionModel(Iterable<? extends T>)` to convert multiple source objects into a `CollectionModel` containing item models. This method uses `toModel` for each element, so each item's links follow the exact same rules.

```java
@GetMapping
public CollectionModel<EntityModel<OrderResponse>> all() {
    List<Order> orders = service.findAll();

    CollectionModel<EntityModel<OrderResponse>> model =
            assembler.toCollectionModel(orders);

    model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    return model;
}
```

This is a method body placed inside the `OrderController` from the previous section; import `CollectionModel`, `EntityModel`, `List`, and static imports `linkTo`, `methodOn` at the top of the file. `toCollectionModel` builds the model for each item. The collection's `self` link is added separately to represent the URI of the entire list.

Do not confuse the collection's `self` link with an individual item's `self` link. The collection `self` link points to `/orders`; each item's `self` link points to `/orders/{id}`. If the collection endpoint supports filtering or sorting, the `self` link should preserve the current request parameters.

## 8. Using the Assembler with PagedModel

When the repository returns `Page<Order>`, `PagedResourcesAssembler<Order>` can work alongside the same `OrderModelAssembler` to produce `PagedModel<EntityModel<OrderResponse>>`:

```java
@GetMapping("/page")
public PagedModel<EntityModel<OrderResponse>> page(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = service.findAll(pageable);
    return pagedAssembler.toModel(page, assembler);
}
```

This is the body of a separate pagination method inside `OrderController`; import `Page`, `Pageable`, `PagedResourcesAssembler`, `EntityModel`, and `PagedModel` at the top of the file. `PagedResourcesAssembler` handles page metadata and navigation links; `OrderModelAssembler` still handles the DTO and links for each order. Consequently, entity-to-DTO mapping logic is not duplicated across detail, collection, and paginated endpoints.

If you need to cap page size, sorting, or filtering, configure `Pageable` and the service/repository accordingly. Do not load all data and paginate in memory when datasets are large.

## 9. Separating Mapper and Assembler When Mapping Is Complex

In large APIs, mappers and assemblers can have distinct responsibilities:

| Component | Example Responsibilities |
|---|---|
| `OrderMapper` | Entity to DTO, enum to string, nested customer to `customerName`. |
| `OrderModelAssembler` | Adding `self`, `orders`, `customer`, `cancel`, and affordances. |
| `OrderService` | Checking state, business permissions, querying, and calculations. |
| `OrderController` | Receiving HTTP requests, calling the service, and returning representations. |

If multiple views need to be represented, you can create separate DTOs and mappers—for example, `OrderSummaryResponse` for collections and `OrderDetailResponse` for detail pages. You can then create a corresponding assembler for each representation:

```java
public interface OrderSummaryMapper {
    OrderSummaryResponse toSummary(Order order);
}

public interface OrderDetailMapper {
    OrderDetailResponse toDetail(Order order);
}
```

Each assembler can use the appropriate mapper while still sharing common link-building rules via helpers or a link factory component. Avoid cramming all DTO variants into one large assembler with many boolean flags, as that makes it hard to tell which endpoint exposes which fields and relations.

## 10. When to Use RepresentationModelAssemblerSupport?

Spring HATEOAS also provides `RepresentationModelAssemblerSupport<T, D>` as a base class to help instantiate representation models and link to items. This is an option when you want to inherit model instantiation tied to a controller and representation type.

However, for most modern applications, directly implementing the `RepresentationModelAssembler<T, D>` interface is often simpler and more flexible: the mapper is injected explicitly, links are declared explicitly, and there is no coupling to an assembler inheritance hierarchy.

Choose `RepresentationModelAssemblerSupport` when project conventions already use this class or you need the helpers it provides. Before using it, check the API for your project's Spring HATEOAS version, as older projects may use previous-version class names or model types.

## 11. Testing the Mapper and Assembler

Test the two layers with two different goals:

- Mapper: verify that DTO fields are transformed accurately, including nested properties, enums, nulls, and derived fields.
- Assembler: verify that content is wrapped properly and required relations are attached according to data and state.

Unit test example for the assembler:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import static org.assertj.core.api.Assertions.assertThat;

class OrderModelAssemblerTest {

    @BeforeEach
    void setUpRequestContext() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setScheme("http");
        request.setServerName("localhost");
        request.setServerPort(8080);
        request.setRequestURI("/orders/42");
        RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(request));
    }

    @AfterEach
    void clearRequestContext() {
        RequestContextHolder.resetRequestAttributes();
    }

    @Test
    void pendingOrderContainsSelfOrdersAndCancelLinks() {
        OrderMapper mapper = order -> new OrderResponse(
                order.getId(),
                order.getStatus().name(),
                order.getTotal(),
                order.getCreatedAt(),
                order.getCustomer().getName()
        );

        OrderModelAssembler assembler = new OrderModelAssembler(mapper);
        Order order = OrderFixtures.pendingOrder(42L);

        EntityModel<OrderResponse> model = assembler.toModel(order);

        assertThat(model.getContent().id()).isEqualTo(42L);
        assertThat(model.getLink("self")).isPresent();
        assertThat(model.getLink("orders")).isPresent();
        assertThat(model.getLink("cancel")).isPresent();
    }

    @Test
    void deliveredOrderDoesNotContainCancelLink() {
        OrderMapper mapper = order -> new OrderResponse(
                order.getId(), order.getStatus().name(), order.getTotal(),
                order.getCreatedAt(), order.getCustomer().getName());

        OrderModelAssembler assembler = new OrderModelAssembler(mapper);
        Order order = OrderFixtures.deliveredOrder(43L);

        EntityModel<OrderResponse> model = assembler.toModel(order);

        assertThat(model.getLink("self")).isPresent();
        assertThat(model.getLink("cancel")).isEmpty();
    }
}
```

`OrderFixtures` is a test helper that creates valid entities with customers and required fields. The example uses a lambda for the mapper to focus on assembler behavior; in dedicated mapper tests, verify each transformed field directly.

### Testing the HTTP Response

Unit tests cannot verify the HAL serializer and controller mappings. Include at least one integration test using MockMvc:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderRepresentationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderEndpointReturnsDtoAndHypermediaLinks() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value(42))
                .andExpect(jsonPath("$.customerName").exists())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.orders.href").exists())
                .andExpect(jsonPath("$._links.cancel.href").exists());
    }
}
```

The example assumes a fixture for order `42` in `PENDING` status, customer data prepared, and the endpoint returning HAL JSON. For a delivered order, verify that the `cancel` relation is absent. For collections or pages, also verify the collection-level self link and pagination metadata.

## 12. Common Pitfalls

| Mistake | Consequence | Solution |
|---|---|---|
| Mapper returns an entity instead of a DTO | Persistence model leaks directly into the API. | Map to a DTO with controlled fields. |
| Assembler contains all business logic | State and permission rules are duplicated or hard to test. | Move business logic into a service or domain policy. |
| Controller maps DTOs and builds all links itself | Representation logic is duplicated across multiple endpoints. | Use a shared mapper and `RepresentationModelAssembler`. |
| Assembler builds DTOs but forgets links | Response has data but lacks hypermedia. | Test the `self` relation and business links. |
| One oversized assembler for multiple DTO types | Many conditional branches and inconsistent fields. | Create dedicated assemblers per representation/use case. |
| Triggering lazy associations inside the mapper | N+1 queries or lazy-loading exceptions. | Prepare data in the service/query or use a suitable projection. |
| Assuming `toCollectionModel` adds collection links automatically | Collection may lack a self link. | Explicitly add collection links if required by the contract. |
| Using `EntityModel<List<DTO>>` for a collection | Loses collection semantics and per-item links. | Use `CollectionModel<EntityModel<DTO>>`. |
| Testing only the mapper without testing HAL | Serializer, media type, or relation errors go undetected. | Add MockMvc integration tests. |

## 13. Implementation Workflow

When building an endpoint that returns a DTO with hypermedia, you can follow this sequence:

1. Identify the data clients need and design the response DTO.
2. Write the entity/domain-to-DTO mapper; handle nested properties and nulls intentionally.
3. Create `RepresentationModelAssembler<Entity, EntityModel<DTO>>` and inject the mapper.
4. In `toModel`, convert to the DTO, then attach the `self` link and related relations.
5. Add action links based on state or policies determined by the service/domain.
6. Use `toCollectionModel` for collections and add a collection-level self link when needed.
7. Use `PagedResourcesAssembler` for `Page<T>` to preserve metadata and navigation links.
8. Keep the controller focused on requests, services, and status codes.
9. Test the mapper, assembler, and HTTP responses across different states.

`RepresentationModelAssembler` serves as the boundary that turns domain objects into hypermedia representations. When the mapper handles selecting DTO data and the assembler handles wrapping the DTO and building links, the API can evolve its persistence structure while maintaining a clear HTTP contract. Controllers also stay cleaner because mapping and linking logic is not repeated in every endpoint.

## References

- [Spring HATEOAS – Representation Model Assemblers](https://docs.spring.io/spring-hateoas/reference/server/representation-models.html#representation-model-assemblers)
- [Spring HATEOAS – RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring HATEOAS – RepresentationModelAssemblerSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelAssemblerSupport.html)
- [MapStruct – Reference Guide](https://mapstruct.org/documentation/stable/reference/html/)
