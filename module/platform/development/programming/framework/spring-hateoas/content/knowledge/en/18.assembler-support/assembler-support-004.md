# Automatic model creation

When a REST API returns a resource with hypermedia, each response typically needs to convert a domain object into a DTO, add a `self` link, and expose the appropriate navigation relations. Repeating these steps across every controller makes representation construction logic fragmented and inconsistent.

Spring HATEOAS provides `RepresentationModelAssembler` to centralize converting a domain object into a representation model. The `RepresentationModelAssemblerSupport` base class assists further by instantiating the model and generating the `self` link from the controller and the resource ID. As a result, controllers can delegate model creation to the assembler and focus on request handling.

## Objectives

After this lesson, you can:

- Explain the role of `RepresentationModelAssembler` in converting domain objects into representations.
- Use `toModel()` and `toCollectionModel()` to create a model for a single resource or a collection.
- Extend `RepresentationModelAssemblerSupport` to automatically instantiate a model and add a `self` link.
- Customize `instantiateModel()` and add business links.
- Integrate an assembler into a Spring MVC controller.
- Test data, relations, and URIs in automatically created representations.

## Why do we need an assembler?

Suppose an order management API has the following domain object and DTO:

```java
import java.util.List;

record Order(long id, String status, long total) {
    public boolean canCancel() {
        return status.equals("NEW") || status.equals("SUBMITTED");
    }
}

record OrderView(long id, String status, long total) {
    static OrderView from(Order order) {
        return new OrderView(order.id(), order.status(), order.total());
    }
}

interface OrderService {
    Order findById(long id);
    List<Order> findAll();
    void cancel(long id);
}
```

If the controller builds responses manually for every endpoint, it may have to repeat converting `Order` to `OrderView`, creating the `self` link, adding `orders`, and adding `cancel` when the status permits. As more search, pagination, or business action endpoints are added, the conversion logic can end up duplicated across many places.

An assembler consolidates that logic into a component with a clear responsibility:

```text
Order (domain object)
        |
        v
OrderViewAssembler
        |  convert content
        |  create self link
        |  add state-based relations
        v
EntityModel<OrderView>
        |
        v
HAL representation
```

The controller simply retrieves the domain object and calls the assembler. The same assembler can be reused across detail endpoints, action endpoints, and list endpoints.

## What is `RepresentationModelAssembler`?

`RepresentationModelAssembler<T, D>` is a Spring HATEOAS interface used to convert a source object of type `T` into a representation model of type `D`. Type `D` must extend `RepresentationModel`.

Two key methods:

| Method | Role |
|---|---|
| `toModel(T entity)` | Converts a single domain object into a representation model |
| `toCollectionModel(Iterable<? extends T> entities)` | Converts a collection of domain objects into a `CollectionModel<D>` |

For example, an assembler can convert an `Order` into an `EntityModel<OrderView>`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderViewAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        EntityModel<OrderView> model = EntityModel.of(
            OrderView.from(order),
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()
        );

        model.add(linkTo(methodOn(OrderController.class).all())
            .withRel("orders"));

        if (order.canCancel()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(order.id()))
                .withRel("cancel"));
        }

        return model;
    }
}
```

In the example, `toModel()` performs three steps:

1. Converts `Order` into the `OrderView` DTO to define the exposed data.
2. Creates a `self` link to the detail endpoint using `linkTo(methodOn(...))`.
3. Adds the `orders` relation and the `cancel` relation when the order can be cancelled.

`RepresentationModelAssembler` does not infer all business rules on its own. You decide which fields are exposed and which links appear in the representation. If a link depends on user permissions, check the corresponding policy before adding the link.

## Using `toCollectionModel()` for collections

The interface provides `toCollectionModel()` to convert each element through `toModel()` and wrap the result in a `CollectionModel`. A controller can use it as follows:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;
    private final OrderViewAssembler assembler;

    OrderController(OrderService orders, OrderViewAssembler assembler) {
        this.orders = orders;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        return assembler.toModel(orders.findById(id));
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        return assembler.toCollectionModel(orders.findAll())
            .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancellation")
    void cancel(@PathVariable long id) {
        orders.cancel(id);
    }
}
```

`toCollectionModel()` builds representations for the elements. Collection-level links such as `self`, `search`, or `create` still need to be added according to the endpoint contract. Do not confuse collection-level links with each element's `self` link: the assembler already creates item links, while the controller or a collection-level assembler is responsible for the collection's own links.

`CollectionModel` is suitable for collections without pagination metadata. If the API needs `page`, `size`, `totalElements`, `totalPages`, and `next`/`prev` links, use `PagedModel` together with the paged assembler mechanism.

## Automatic model creation with `RepresentationModelAssemblerSupport`

`RepresentationModelAssemblerSupport<T, D>` is an abstract base class implementing `RepresentationModelAssembler`. Its constructor takes the controller class and the model class. The base class provides `createModelWithId(...)` to instantiate the model and add a `self` link based on the controller mapping and resource ID.

This is a helpful option when the API follows a clear item resource convention, such as `GET /orders/{id}`. For example:

```java
import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    protected OrderModel instantiateModel(Order order) {
        return new OrderModel(order.id(), order.status(), order.total());
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.id(), order);

        model.add(linkTo(methodOn(OrderController.class).all())
            .withRel("orders"));

        if (order.canCancel()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(order.id()))
                .withRel("cancel"));
        }

        return model;
    }
}
```

The target model extends `RepresentationModel`:

```java
import org.springframework.hateoas.RepresentationModel;

class OrderModel extends RepresentationModel<OrderModel> {

    private final long id;
    private final String status;
    private final long total;

    OrderModel(long id, String status, long total) {
        this.id = id;
        this.status = status;
        this.total = total;
    }

    public long getId() { return id; }
    public String getStatus() { return status; }
    public long getTotal() { return total; }
}
```

In the assembler:

- `super(OrderController.class, OrderModel.class)` registers the controller for URI generation and the model type to instantiate.
- `instantiateModel(Order entity)` creates the model from the domain object. By default, the base class uses a no-arg constructor; override this method when the model requires a custom constructor or when you want to avoid reflective instantiation.
- `createModelWithId(order.id(), order)` instantiates the model and automatically adds the `self` link to the item resource according to the controller convention.
- `toModel()` adds the remaining business links and returns the completed model.

`instantiateModel()` receives the source entity itself and must return the model constructed from that data. The example uses `OrderModel`'s constructor, so no empty constructor is needed. If the model has a no-arg constructor, you can omit the override so the base class instantiates the model via reflection.

The base class assumes the controller has a matching item mapping to build the URI from the ID. If the item endpoint uses a complex nested structure or needs extra parameters beyond the ID, use `RepresentationModelAssembler` directly and build links with `linkTo(methodOn(...))` for full control over the mapping.

## Comparing the two implementation approaches

| Criterion | `RepresentationModelAssembler` | `RepresentationModelAssemblerSupport` |
|---|---|---|
| Type | Interface | Abstract base class |
| Model instantiation | Implemented manually in `toModel()` | Provides `instantiateModel(T entity)` and `createModelWithId()` |
| `self` link | Built manually with a link builder | Can be added via `createModelWithId()` |
| Flexibility | Full control over how representations are built | Follows controller and item ID conventions |
| When to use | Complex mappings or full link control needed | Conventional item mappings needing automated model and self-link creation |

Using the base class is not mandatory. For small APIs or non-conventional mappings, implementing the interface directly is often clearer. Use `RepresentationModelAssemblerSupport` when the item URI convention fits the controller structure and you want to reuse the `self`-link addition mechanism.

## Organizing assemblers in an application

An assembler is typically a stateless Spring bean with no request state. It can be annotated with `@Component` and constructor-injected into controllers:

In the controller declared earlier, the constructor receives `OrderViewAssembler` and stores it in a `final` field. The detail handler simply calls `assembler.toModel(orders.findById(id))`; the list handler calls `assembler.toCollectionModel(orders.findAll())` and then adds collection-level links. Thus, endpoints share one conversion rule without redeclaring DTOs or relation construction logic.

Let services return domain objects or appropriate projections, let assemblers handle converting them to representations, and let controllers handle receiving requests and selecting endpoints. This separation keeps the same representation rules consistent across multiple flows.

Avoid placing complex data queries or business state mutations inside an assembler. The assembler should focus on conversion and linking. If determining whether an action link should be exposed requires permission checks, use a dedicated policy or service to retrieve the necessary information and avoid duplicating security rules.

## Testing the assembler and response

You can unit test the assembler independently to verify content and relations:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

class OrderModelAssemblerTest {

    private final OrderModelAssembler assembler = new OrderModelAssembler();

    @BeforeEach
    void bindRequestContext() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setScheme("http");
        request.setServerName("localhost");
        request.setServerPort(8080);
        RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(request));
    }

    @AfterEach
    void clearRequestContext() {
        RequestContextHolder.resetRequestAttributes();
    }

    @Test
    void createsModelWithSelfAndCancelLinksForNewOrder() {
        Order order = new Order(42L, "NEW", 1_250_000L);

        OrderModel model = assembler.toModel(order);

        assertThat(model.getId()).isEqualTo(42L);
        assertThat(model.getStatus()).isEqualTo("NEW");
        assertThat(model.getLink("self")).isPresent();
        assertThat(model.getLink("orders")).isPresent();
        assertThat(model.getLink("cancel")).isPresent();
    }

    @Test
    void doesNotCreateCancelLinkForShippedOrder() {
        Order order = new Order(42L, "SHIPPED", 1_250_000L);

        OrderModel model = assembler.toModel(order);

        assertThat(model.getLink("self")).isPresent();
        assertThat(model.getLink("cancel")).isEmpty();
    }
}
```

These tests verify the model construction and relation logic. When using `WebMvcLinkBuilder`, tests need a request context to generate absolute URIs; if you only check relation presence, you can assert on relations without depending on host or port.

Testing the endpoint with MockMvc verifies that the model serializes to HAL:

```java
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderViewAssembler.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void returnsAssembledOrderAsHal() throws Exception {
        given(orders.findById(42L))
            .willReturn(new Order(42L, "NEW", 1_250_000L));

        mockMvc.perform(get("/orders/{id}", 42).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.cancel.href").exists());
    }
}
```

The slice test needs to register the assembler and mock the service. If the assembler uses `RepresentationModelAssemblerSupport`, ensure `OrderModel` and the controller's item mapping are compatible with how the base class constructs the `self` link. You can add a test for a non-cancellable status to verify that the `cancel` relation is omitted from the response.

## Common pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Repeating DTO conversion and link creation in multiple controllers | Inconsistent representations that are hard to maintain | Centralize logic inside an assembler |
| Confusing domain types with representation types | API may expose internal entity structure | Use a DTO or dedicated API model |
| Forgetting collection-level links | Clients only have item links and lack collection navigation | Add relations at the `CollectionModel` level |
| Assuming `toCollectionModel()` adds all collection links automatically | Response lacks `self`, `search`, or `create` | Add collection-level links manually per contract |
| Using `RepresentationModelAssemblerSupport` when mappings are non-conventional | `self` link is built incorrectly or fails | Implement the interface and use `linkTo(methodOn(...))` |
| Overriding `instantiateModel()` without copying source data | Returned model is missing content | Instantiate the model from the passed-in entity |
| Putting business logic and complex queries in the assembler | Assembler is hard to test and reuse | Let services handle business logic; assemblers only convert representations |
| Checking only content and ignoring relations | Hypermedia contract can silently break | Test both `_links` and link visibility conditions |

## Key takeaways

`RepresentationModelAssembler<T, D>` centralizes converting a domain object or collection into a representation model. Use `toModel()` for single resources and `toCollectionModel()` for collections; collection-level links must be added according to the API contract. When controllers follow conventional item mappings, `RepresentationModelAssemblerSupport` helps create the model and add `self` via `createModelWithId()`, while `instantiateModel()` lets you customize DTO/model instantiation. Separating assemblers from controllers keeps representations consistent, easy to test, and easier to evolve as the API changes.

## References

- [Spring HATEOAS – Representation model assembler](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.representation-model-assembler)
- [RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [RepresentationModelAssemblerSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelAssemblerSupport.html)
