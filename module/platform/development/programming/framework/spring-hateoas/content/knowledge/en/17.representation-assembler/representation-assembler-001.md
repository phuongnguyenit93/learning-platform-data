# RepresentationModelAssembler

## Objectives

After this lesson, you will be able to explain the role of `RepresentationModelAssembler` in Spring HATEOAS, convert a domain object into a representation with data and hypermedia links, build a representation for a collection, integrate an assembler with a controller, and test the HAL contract.

## 1. Why Do We Need an Assembler?

An application typically has multiple data layers serving different purposes:

- **Domain object** represents business logic and may contain internal state, rules, or relationships.
- **Representation model** represents the data that the API wants to expose to the client, along with hypermedia links.
- **Controller** receives an HTTP request, calls a service, and returns an appropriate representation.

If each controller converts domain objects into responses on its own, field-mapping and link-creation logic is easily duplicated. One endpoint might add a `self` link while another forgets it; or two responses might use different relation names for the same relationship.

Spring HATEOAS provides `RepresentationModelAssembler` to centralize the work of converting a source object into a representation. The assembler determines which data is exposed, which relations should be present, and which hrefs lead to related resources or actions.

Typical processing flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller]
    B --> C[Application service]
    C --> D[Domain object]
    D --> E[RepresentationModelAssembler]
    E --> F[Representation model + links]
    F --> G[HAL serializer]
    G --> H[HTTP response]
```

The controller does not need to know how to build each link itself. It receives data from the service, passes it through the assembler, and returns the representation to Spring for serialization.

## 2. What Is RepresentationModelAssembler?

The `RepresentationModelAssembler<T, D>` interface is located in the `org.springframework.hateoas.server` package. The two type parameters have the following meanings:

- `T`: the source object type, typically a domain object or a result from a service.
- `D`: the target representation type, which must be a type extending `RepresentationModel`.

Key methods:

| Method | Role |
|---|---|
| `toModel(T entity)` | Converts a single source object into a representation |
| `toCollectionModel(Iterable<? extends T> entities)` | Converts multiple source objects into a `CollectionModel<D>` |

An assembler typically performs three tasks:

1. Selects and maps the data fields to expose.
2. Creates links such as `self`, `customer`, `collection`, or action links.
3. Returns a strongly typed model for the controller and serializer to use.

`toCollectionModel(...)` has a default implementation that calls `toModel(...)` for each element and collects the results into a `CollectionModel`. You can override this method if the collection needs its own collection-level links or metadata.

## 3. Building a Representation Model

For example, an order API has a domain object `Order`. Instead of returning the persistence entity directly, we create an `OrderModel` class to control the public data:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(value = "order", collectionRelation = "orders")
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

This class extends `RepresentationModel<OrderModel>`, so it can carry hypermedia links. It only exposes the order ID, status, and total amount; internal fields such as operational notes, persistence keys, or sensitive information do not automatically appear in the response.

The `@Relation` annotation defines the relation used for a single item (`order`) and the relation for the embedded collection (`orders`) in HAL. As a result, the collection response can use a stable `_embedded.orders` name instead of depending on the Java class name.

## 4. Implementing an Assembler for a Single Resource

The assembler takes an `Order`, creates an `OrderModel`, and then adds links based on controller mappings:

```java
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        model.add(linkTo(methodOn(OrderController.class)
                .getOrder(order.getId())).withSelfRel());

        model.add(linkTo(methodOn(CustomerController.class)
                .getCustomer(order.getCustomerId())).withRel("customer"));

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancelOrder(order.getId(), null)).withRel("cancel"));
        }

        return model;
    }
}
```

Key points:

- `implements RepresentationModelAssembler<Order, OrderModel>` declares the source as `Order` and the target as `OrderModel`.
- `toModel(...)` maps business data to the model intended for the API.
- `withSelfRel()` creates the `self` relation pointing to the endpoint that reads the order itself.
- `withRel("customer")` creates a link to the related customer.
- The `cancel` link is only added when the order status allows cancellation.

The `null` argument in the `cancelOrder(..., null)` call is a placeholder value so that Spring HATEOAS can inspect the method signature that has a request body. `methodOn` does not send a request and does not execute the cancellation action.

The example assumes the controller has `getOrder(UUID)` and `cancelOrder(UUID, CancellationRequest)` methods, and the customer controller has `getCustomer(UUID)`. In a real application, replace these types and methods with your existing mappings.

Exposing the `cancel` link is guidance for the client. The cancellation endpoint must still verify the state, user permissions, and request data on the server, because a client can send a request directly or use a stale representation.

## 5. Creating a Collection with toCollectionModel

When a controller returns a list, the assembler can convert each domain object into a model using `toCollectionModel(...)`. You can also override this method to add collection-level links:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;

@Override
public CollectionModel<OrderModel> toCollectionModel(
        Iterable<? extends Order> orders) {

    CollectionModel<OrderModel> collection =
            RepresentationModelAssembler.super.toCollectionModel(orders);

    collection.add(linkTo(methodOn(OrderController.class)
            .getOrders()).withSelfRel());

    return collection;
}
```

The call `RepresentationModelAssembler.super.toCollectionModel(orders)` uses the default implementation to map each element via `toModel(...)`. The assembler then appends a self link for the collection.

With this organization, each `OrderModel` has its own self link and the collection has an outer-level self link. If you need search, creation, or summary links at the collection level, you can add them to `collection` before returning.

Not every collection needs to override `toCollectionModel`. If you only need to convert each element and have no additional collection-level links, the default implementation is sufficient.

## 6. Integrating the Assembler with a Controller

The controller can inject the assembler via its constructor and use the same mapping rules for both the detail endpoint and the collection endpoint:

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
    public OrderModel getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @GetMapping
    public CollectionModel<OrderModel> getOrders() {
        return assembler.toCollectionModel(orderService.findAll());
    }

    @PostMapping("/{id}/cancellations")
    public OrderModel cancelOrder(
            @PathVariable UUID id,
            @RequestBody CancellationRequest request) {
        Order updated = orderService.cancel(id, request.reason());
        return assembler.toModel(updated);
    }
}
```

Illustrative imports for the controller:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
```

The controller only coordinates requests and services. Converting `Order` to `OrderModel` is performed consistently in the assembler. After the cancellation operation completes, the controller calls `toModel(...)` again; the assembler decides whether the `cancel` link is still appropriate for the new state.

This approach also prevents responses from multiple endpoints from drifting in structure. If you need to rename a field or add a relation, you can update the assembler and representation model in one place.

## 7. Using an Assembler with Paginated Results

With Spring Data, services often return `Page<Order>` instead of the entire list. `PagedResourcesAssembler` can work together with `RepresentationModelAssembler` to convert elements into models and generate pagination metadata:

```java
@GetMapping("/search")
public PagedModel<OrderModel> searchOrders(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findAll(pageable);

    return pagedAssembler.toModel(page, assembler);
}
```

In this example:

- `Pageable` holds the page number, page size, and sorting information.
- `Page<Order>` holds the domain objects of the current page along with the total element count.
- `PagedResourcesAssembler` invokes the assembler for each element, creating a `PagedModel` with metadata and navigation links.

The client receives relations such as `first`, `prev`, `self`, `next`, and `last` when they are appropriate for the page position. There is no need to manually construct pagination URLs in the controller.

If the API needs to preserve filters or sorting criteria during navigation, make sure those parameters are retained in the request and that page links are generated from the appropriate query context.

## 8. HAL Structure After the Assembler Runs

With `OrderModel` having relations declared via `@Relation`, a HAL collection response can look like:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "status": "PENDING",
        "total": 125000,
        "_links": {
          "self": {
            "href": "/orders/42"
          },
          "customer": {
            "href": "/customers/7"
          },
          "cancel": {
            "href": "/orders/42/cancellations"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders"
    }
  }
}
```

The sample response shows two levels:

- `_embedded.orders` contains the representations of individual orders.
- `_links.self` at the outer level points to the collection.
- The `self`, `customer`, and `cancel` links inside an item describe that order's resource and its relationships.

If the order status does not allow cancellation, the assembler does not add the `cancel` relation. The client can then adjust its UI according to the actions advertised by the server. The server must still enforce business checks when receiving a request.

## 9. Testing the Assembler and Response

HTTP tests with MockMvc verify the final output after the controller invokes the assembler and Spring serializes the model into HAL.

Testing the detail endpoint:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists());
```

For a pending order that can be cancelled, verify the action link:

```java
mockMvc.perform(get("/orders/{id}", pendingOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For a shipped order, the cancel link should not appear:

```java
mockMvc.perform(get("/orders/{id}", shippedOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

Testing the collection:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

In addition to response tests, you can write unit tests for the assembler to verify that fields are mapped correctly and relations change according to state. HTTP tests are still necessary because they verify that relations are serialized with the expected media type and collection relation name used by clients.

## 10. Common Pitfalls

**Returning domain objects directly from every endpoint.** Entities may contain internal fields or persistence relationships that should not be exposed. Use a representation model to control the data contract.

**Duplicating link-creation logic across multiple controllers.** Links can become missing or inconsistent. Move mapping and link rules into a shared assembler.

**Forgetting collection-level links.** The default implementation of `toCollectionModel` converts each item; if the collection needs its own self link or search link, add it by overriding the method.

**Using the wrong relation for an embedded collection.** If clients depend on `_embedded.orders`, declare the collection relation explicitly with `@Relation` and test the actual JSON.

**Putting business logic into the assembler.** An assembler should transform data and describe navigation capabilities. Price calculation, complex state checks, or data queries belong in the service or domain layer.

**Assuming links secure endpoints.** Links only guide clients. The controller/service/security layer must still authenticate, authorize, and validate conditions on every request.

**Ignoring empty collections and pagination.** Test empty collections as well as first and last pages to ensure navigation links and metadata are appropriate.

## 11. Design Principles

- One centralized assembler per representation type keeps data and relations consistent.
- Use DTOs or representation models to control public fields.
- Use `toModel(...)` for individual items and `toCollectionModel(...)` for collections.
- Override `toCollectionModel(...)` when the collection needs outer-level links or metadata.
- Use `@Relation` to control relation names for items and embedded collections.
- Use `PagedResourcesAssembler` when the data source is `Page<T>`.
- Only advertise affordances appropriate for the current state and permissions, while always re-checking on the server.
- Test relations, hrefs, data, and media types as part of the API contract.

## Conclusion

`RepresentationModelAssembler<T, D>` is the central place for converting a domain object into a representation with data and hypermedia links. `toModel(...)` builds the model for a single resource; `toCollectionModel(...)` maps a collection and can be overridden to add collection-level links. When integrated with controllers or `PagedResourcesAssembler`, the same mapping rules are used for detail, collection, and paginated responses. Separating the assembler from business logic, controlling relations, and testing HAL responses keep the API contract consistent and easy to evolve.
