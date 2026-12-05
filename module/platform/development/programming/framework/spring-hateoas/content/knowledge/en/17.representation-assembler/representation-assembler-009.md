# Reusing Assemblers

In a REST API, the same resource type can appear across multiple endpoints: a detail endpoint, a global list, a sub-collection of a parent resource, or search results. If each controller converts domain objects to DTOs and attaches links on its own, the data and hypermedia relations of the same resource easily diverge between endpoints.

Spring HATEOAS provides `RepresentationModelAssembler` to centralize the rule for converting a domain object into a linked representation. Whenever a controller needs to represent a single resource or a collection, it can reuse the same assembler. This keeps item data and links consistent while allowing controllers to add collection-level links tailored to the endpoint context.

This lesson covers how to design reusable assemblers, how to use `toModel` and `toCollectionModel`, how to reuse the same assembler across multiple controllers, how to separate mapping from link generation, how to organize assemblers along resource boundaries, and how to test the representation contract.

## 1. Why Reuse an Assembler?

Suppose the `Order` resource appears in three places:

- `GET /api/orders/42` returns the details of a single order.
- `GET /api/orders` returns the list of orders.
- `GET /api/customers/7/orders` returns the orders belonging to a specific customer.

All three endpoints need to represent each `Order` with fields such as order ID, status, total, and links like `self`, `customer`, or `cancel`. If each controller constructs the representation separately, the same order could end up with different field names, missing links on one endpoint, or inconsistent link conditions.

A shared assembler solves that problem:

~~~mermaid
flowchart TD
    S["OrderService"]
    S --> O1["OrderController: detail"]
    S --> O2["OrderController: collection"]
    S --> O3["CustomerOrderController: sub-collection"]
    O1 --> A["OrderModelAssembler"]
    O2 --> A
    O3 --> A
    A --> R["EntityModel<OrderDto>"]
    R --> H["Consistent HAL representation"]
~~~

Each controller focuses on receiving requests, invoking the use case, and adding endpoint-level links. The assembler is responsible for creating the representation of an `Order`. When an `Order`'s DTO or link rules change, you can update them in one place and all endpoints using that assembler pick up the change together.

Reusing does not mean cramming every resource type into one generic assembler. An assembler should have a clear responsibility for one domain object type and one defined representation type.

## 2. The RepresentationModelAssembler Contract

Spring HATEOAS defines `RepresentationModelAssembler` with two generic parameters:

~~~java
public interface RepresentationModelAssembler<
        T,
        D extends RepresentationModel<?>
> {
    D toModel(T entity);
}
~~~

Where:

- `T` is the domain object or source data type to convert.
- `D` is the representation type extending `RepresentationModel`, such as `EntityModel<OrderDto>`.
- `toModel(T)` converts one source object into a representation with data and links.

The interface also provides `toCollectionModel(Iterable<? extends T>)` to convert a collection of objects into a `CollectionModel<D>`. The default implementation calls `toModel` for each element, so collections use the exact same representation rules as single resources.

Example assembler type:

~~~java
public class OrderModelAssembler
        implements RepresentationModelAssembler<
                Order,
                EntityModel<OrderDto>
        > {

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        // Convert Order into EntityModel<OrderDto>.
    }
}
~~~

This is an abbreviated skeleton to illustrate the generic signature; the full implementation is shown in the next section.

The generic declaration lets the compiler check input and output types. The controller knows the assembler takes an `Order` and returns `EntityModel<OrderDto>`, without needing casts or manually building wrappers.

## 3. Building a Shared Assembler

First, define the domain object and the public DTO. For example:

~~~java
import java.math.BigDecimal;

public record Order(
        Long id,
        Long customerId,
        String customerName,
        BigDecimal total,
        OrderStatus status
) {
}
~~~

~~~java
import java.math.BigDecimal;

public record OrderDto(
        Long id,
        String customerName,
        BigDecimal total,
        OrderStatus status
) {
}
~~~

Status used in the example:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

The assembler transforms the data and attaches the standard links of an order:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<
                Order,
                EntityModel<OrderDto>
        > {

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(
                order.id(),
                order.customerName(),
                order.total(),
                order.status()
        );

        EntityModel<OrderDto> model = EntityModel.of(
                dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .all()).withRel("orders"),
                linkTo(methodOn(CustomerController.class)
                        .one(order.customerId())).withRel("customer")
        );

        if (order.status() == OrderStatus.PENDING) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.id())).withRel("cancel"));
        }

        return model;
    }
}
~~~

An assembler is typically registered with `@Component` and managed by Spring as a shared bean. Therefore, keep the assembler stateless: do not store the current `Order`, do not write request data into fields, and do not mutate link configuration across calls. Each `toModel` invocation takes its own input object and produces a fresh representation.

The example assumes `OrderController` has `one`, `all`, and `cancel` methods, and `CustomerController` has a `one` method. The `OrderStatus`, controller, and service types are declared in the application. In a Java project, each public type is placed in its own source file.

The assembler performs three tasks:

1. Selects and maps domain fields into a public DTO.
2. Builds links that are always meaningful for an `Order`, such as `self`, `orders`, and `customer`.
3. Adds links based on current state, such as `cancel` when the order is `PENDING`.

The assembler does not query the database and does not execute the cancellation operation. It only uses data already provided by the service to describe the resource. The `cancel` endpoint must still validate state and permissions when the client submits a request.

## 4. Using One Assembler for Detail and Collection Endpoints

The controller can inject the assembler via its constructor:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler
    ) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderDto> one(@PathVariable Long id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderDto>> all() {
        return assembler.toCollectionModel(orderService.findAll());
    }
}
~~~

The detail endpoint calls `toModel`. The collection endpoint calls `toCollectionModel`. Every element in the collection is built by the same `toModel` method, keeping DTO data and item-level links consistent.

If the collection endpoint needs a collection-level `self` link, the controller can append it after the assembler finishes. Here is the replacement for the `all` method in the example above:

~~~java
@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
public CollectionModel<EntityModel<OrderDto>> all() {
    return assembler.toCollectionModel(orderService.findAll())
            .add(linkTo(methodOn(OrderController.class)
                    .all()).withSelfRel());
}
~~~

The `self` link of each `Order` is the responsibility of `OrderModelAssembler`. The `self` link of the collection belongs to the endpoint and is added by the controller. Both links share the `self` relation, yet reference two different resources: a single `Order` and the collection of `Orders`.

## 5. Reusing the Assembler in a Sub-Collection Endpoint

An `Order` can also appear inside a collection attached to a `Customer`. This endpoint needs the same representation for each `Order`, while the collection has its own context:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/customers/{customerId}/orders")
public class CustomerOrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    public CustomerOrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler
    ) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderDto>> orders(
            @PathVariable Long customerId
    ) {
        return orderAssembler.toCollectionModel(
                orderService.findByCustomer(customerId)
        ).add(
                linkTo(methodOn(CustomerOrderController.class)
                        .orders(customerId)).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(customerId)).withRel("customer")
        );
    }
}
~~~

The service must provide `findByCustomer(customerId)` and verify that the customer exists and is valid. `OrderModelAssembler` still builds each `Order` the exact same way as the global endpoint. `CustomerOrderController` only adds the sub-collection's `self` link and a link back to the `Customer`.

By separating item links from collection links, the assembler is reusable across multiple endpoints without needing to know whether the current collection is `/api/orders` or `/api/customers/7/orders`.

## 6. Splitting Links by Scope

When designing reusable assemblers, distinguish two link scopes:

| Scope | Examples | Usually Created In |
| --- | --- | --- |
| Links of a single resource | `self`, `customer`, `cancel`, `receipt` | Resource assembler |
| Links of a collection or endpoint | Collection `self`, link back to parent resource, page links | Controller or dedicated collection assembler |

If an assembler always adds the `self` link of the global collection endpoint, and then a sub-collection controller also adds `self`, the representation may contain duplicate links or cause confusion about the current collection. Let the item assembler create links attached to the item itself; let the controller or a dedicated collection component create context-specific links.

Similarly, the `customer` link on an `Order` can always point to its `Customer`. The link back to the `/api/customers/7/orders` collection depends on which endpoint the client just called. Do not force `OrderModelAssembler` to guess which collection the client is viewing.

## 7. Separating DTO Mapping and Link Creation When Needed

When data mapping becomes complex, you can separate DTO conversion from hypermedia building. This helps if multiple representations share the same domain-to-DTO conversion rules or if mapping is managed with MapStruct.

Mapper example:

~~~java
import org.springframework.stereotype.Component;

@Component
public class OrderDtoMapper {

    public OrderDto toDto(Order order) {
        return new OrderDto(
                order.id(),
                order.customerName(),
                order.total(),
                order.status()
        );
    }
}
~~~

Assembler using the mapper:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<
                Order,
                EntityModel<OrderDto>
        > {

    private final OrderDtoMapper mapper;

    public OrderModelAssembler(OrderDtoMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = mapper.toDto(order);

        EntityModel<OrderDto> model = EntityModel.of(
                dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.customerId())).withRel("customer")
        );

        if (order.status() == OrderStatus.PENDING) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.id())).withRel("cancel"));
        }

        return model;
    }
}
~~~

The mapper knows nothing about URIs or link relations. The assembler does not repeat field-conversion rules. Both components can be tested independently and reused in appropriate use cases.

Do not extract a mapper just because a DTO has a few simple fields. Add a separate class when mapping involves nontrivial rules, is reused in multiple places, or requires an independent mapping tool.

## 8. Organizing Assemblers Along Resource Boundaries

An application can have multiple assemblers:

| Assembler | Input | Representation |
| --- | --- | --- |
| `OrderModelAssembler` | `Order` | `EntityModel<OrderDto>` |
| `CustomerModelAssembler` | `Customer` | `EntityModel<CustomerDto>` |
| `ProductModelAssembler` | `Product` | `EntityModel<ProductDto>` |
| `PaymentModelAssembler` | `Payment` | `EntityModel<PaymentDto>` |

Each assembler defines how one resource type is exposed. Whenever that resource appears across multiple collections or endpoints, controllers can inject the same assembler.

If a parent resource needs to navigate to child resources, adding a link relation is usually enough. For example, `CustomerModelAssembler` can add an `orders` link pointing to that customer's order collection. Clients follow that link to retrieve the collection; `OrderModelAssembler` continues to represent each individual order.

Avoid creating circular dependencies between assemblers. For example, `OrderModelAssembler` injecting `CustomerModelAssembler` while `CustomerModelAssembler` injects `OrderModelAssembler` can cause a circular dependency and blur responsibilities. Prefer linking via URIs and relations; if you truly need embedded representations, organize dependencies in one direction or create a dedicated composite assembler for that use case.

## 9. When Should You Not Reuse the Same Assembler?

Not every endpoint needs the same representation. Several cases call for separate assemblers:

- A list endpoint exposes only summary fields, while a detail endpoint exposes additional data.
- A new API version has a different schema from the old version.
- A use case has a specialized projection, such as reports or dashboards.
- Different client groups are allowed to view different fields under access policies.
- A resource has different representations depending on media type or profile.

In these cases, create appropriate DTOs and assemblers such as `OrderSummaryAssembler` and `OrderDetailAssembler`. Do not add multiple boolean flags to a shared assembler like `toModel(order, includeItems, includePayments, compact)`, because flag combinations make the contract hard to understand and test.

A clean organization:

| Use Case | Representation Type |
| --- | --- |
| Order list | `OrderSummaryDto` and `OrderSummaryAssembler` |
| Order detail | `OrderDetailDto` and `OrderDetailAssembler` |
| Customer's order collection | Reuse `OrderSummaryAssembler` for each element |

If two representations share the same data and semantics, reuse the assembler. If they differ in their public contract, create separate assemblers instead of forcing them into a single shared type.

## 10. Business Conditions and Access Permissions

An assembler can include or omit links based on state already present in the domain object:

~~~java
if (order.canBeCancelled()) {
    model.add(linkTo(methodOn(OrderController.class)
            .cancel(order.id())).withRel("cancel"));
}
~~~

This helps clients discover meaningful actions at the moment they receive the representation. If an operation also depends on user permissions, you can use a well-designed policy or authorization service to determine whether to advertise the link.

Do not call repositories or fetch additional data inside an assembler just to decide links. If extra information is needed to build the representation, the service should prepare that data or projection beforehand. The assembler should keep its work at the level of conversion and linking.

Links are not a security mechanism. Clients can bookmark a URI and invoke it later after state or permissions have changed. Controllers and services must authenticate, authorize, and verify invariants at action execution time.

## 11. Testing Assemblers and Reusability

Tests should verify two things: that the same resource is represented consistently across multiple endpoints, and that each endpoint still carries collection links matching its context.

With MockMvc, you can test the detail endpoint:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void returnsOrderWithReusableRepresentation() throws Exception {
        Order order = new Order(
                42L,
                7L,
                "Nguyen An",
                BigDecimal.valueOf(1250000),
                OrderStatus.PENDING
        );
        when(orderService.getRequired(42L)).thenReturn(order);

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(42))
                .andExpect(jsonPath("$.customerName").value("Nguyen An"))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.customer.href").exists())
                .andExpect(jsonPath("$._links.cancel.href").exists());
    }
}
~~~

A sub-collection endpoint test can verify the collection's `self` link and `customer` link:

~~~java
mockMvc.perform(get("/api/customers/7/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders.length()").value(1))
    .andExpect(jsonPath("$._embedded.orders[0].id").value(42))
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists());
~~~

These are illustrative test snippets. The `Order`, `OrderStatus`, `OrderService`, controller, and assembler types must be declared in the application package. Each test slice must import the assembler used by the controller and mock dependent services.

Additional assertions worth testing:

- The same `Order` has identical DTO fields in both the detail endpoint and collections.
- Each item's `self` link points to the `Order` detail endpoint.
- The `customer` link points to the customer who owns the order.
- The `cancel` link appears only when the status allows.
- The global collection has the `self` link for `/api/orders`.
- The sub-collection has the `self` link for `/api/customers/{id}/orders` and the `customer` link.
- Empty collections still have appropriate collection links.

If you need to test a mapper separately, you can use unit tests without a Spring context. If you need to assert absolute links, set up an appropriate request context; avoid locking tests to fixed hostnames and ports if they vary by environment.

## 12. Common Pitfalls

**Every controller builds DTOs and links itself.** The same resource can end up with different representations across endpoints. Move item representation rules into a shared assembler.

**Assembler queries repositories.** This makes the assembler hard to test and mixes data access with presentation. Services should prepare data before calling the assembler.

**Assembler executes business logic.** Do not cancel orders or mutate state inside `toModel`. The assembler only describes the resource and navigation capabilities.

**Putting context-specific collection links into the item assembler.** An item can appear in multiple collections. Let the controller or collection assembler create the `self` and parent links of the current collection.

**Using one assembler for every representation type.** Summaries, details, and different API versions may have different contracts. Create dedicated assemblers when public structures genuinely differ.

**Creating circular dependencies between assemblers.** Assemblers should have one-way dependencies. Use link relations to connect resources instead of cross-injecting assemblers.

**Using boolean flags to alter representations.** One assembler with many flag combinations is hard to follow and prone to inconsistent output. Use dedicated DTO and assembler types per use case.

**Believing a link grants permission to perform an action.** Links only assist discovery. Endpoints must check permissions and state when receiving requests.

## 13. Key Takeaways

`RepresentationModelAssembler<T, D>` standardizes how a source object is converted into a representation. `toModel` creates `EntityModel` or an appropriate `RepresentationModel` type; `toCollectionModel` reuses `toModel` for each element and builds a `CollectionModel`. As a result, the same assembler can be injected into detail endpoints, global lists, and sub-collections.

Let the assembler own DTOs and links attached to individual resources. Controllers or dedicated collection components add endpoint-dependent links such as collection `self` or links back to a parent resource. Services prepare data and enforce business rules; a separate mapper should only be extracted when conversion rules are complex enough or need reuse.

Reuse an assembler when the representation contract is the same. When summaries, details, versions, or profiles have different public structures, create dedicated DTOs and assemblers. Test multiple endpoints to confirm that the same resource has a consistent representation and that collections carry links fitting their context.
