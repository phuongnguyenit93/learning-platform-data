# DTO and Resource Model

In a REST API built with Spring HATEOAS, data returned to clients typically passes through multiple layers before being serialized into JSON. Domain objects express business rules; DTOs define the data the API accepts or returns; resource models combine public data with hypermedia links. Distinguishing these three concepts gives the API a clear contract, avoids direct coupling to database structure, and lets clients discover resources via links.

For example, a sales system has an `Order` entity with relationships to customers, product lines, payments, and processing history. A client viewing an order list may only need the ID, status, total amount, and a link to details. Serializing the entity directly can leak internal fields, pull in unnecessary relationships, or trigger JSON serialization cycles. A DTO constrains exposed data, while a resource model attaches links such as `self`, `customer`, or `cancel` depending on context.

## Distinguishing Domain Entity, DTO, and Resource Model

These objects serve different purposes even when they share some fields:

| Concept | Role | Example |
| --- | --- | --- |
| Domain entity / aggregate | Represents state and business rules in the application domain. | `Order`, containing status, line items, and `cancel()` behavior. |
| Request DTO | Describes data sent by a client to request an operation. | `CreateOrderRequest`, containing shipping address and list of items. |
| Response DTO | Describes the data fields the application chooses to expose. | `OrderDto`, containing order ID, status, and total amount. |
| Resource model / representation model | Represents an API resource, typically combining data and hypermedia links. | `EntityModel<OrderDto>` or a custom class extending `RepresentationModel`. |

DTO stands for *Data Transfer Object*. It bundles data across layer boundaries or over the network. A DTO carries no hypermedia semantics on its own. A resource model describes how a resource is published to clients and can attach links so clients can continue from the response.

In Spring HATEOAS, *representation* refers to how a resource is expressed in a response. A representation does not have to mirror a database entity. A resource can aggregate data from multiple aggregates, hide certain attributes, or present a tailored view for clients. Therefore, do not treat every table or JPA entity as a mandatory API resource.

## Why Not Return Entities Directly?

Returning JPA entities directly may seem fast initially, but it couples the API to the storage model. Changes such as splitting tables, altering relationships, or adding internal fields can unintentionally change public JSON. Entities can also contain lazy-loading proxies, bidirectional relationships causing serialization cycles, or sensitive data not meant for clients.

A dedicated API boundary brings these benefits:

- **Control over exposed data:** include only fields clients need to read, such as `id`, `status`, `totalAmount`.
- **Lifecycle decoupling:** entities or storage schemas can change while keeping response DTOs stable.
- **Use-case optimization:** list views, detail pages, and admin screens can use different projections.
- **Attached navigation behavior:** resource models can include links based on current state and permissions.
- **Input data control:** request DTOs explicitly define allowed input fields and enforce validation.

DTOs must also be designed intentionally. Avoid creating one giant DTO shared across all requests and responses when use cases have different needs. For example, a client sends `CreateOrderRequest` to place an order, whereas the order response includes `id`, `status`, `totalAmount`, and links that the client must not set directly.

## Designing DTOs for Resources

Suppose the domain has an order. The response DTO exposes only the necessary fields:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderDto(
        UUID id,
        String status,
        BigDecimal totalAmount
) {
}
```

`OrderDto` holds the response data. The `@Relation` annotation tells Spring HATEOAS which relation names to use when this model type is embedded in a HAL collection: `orders` for the collection and `order` for individual items. This annotation does not create links and does not replace the DTO's data attributes.

A separate request DTO can be designed for creating an order:

```java
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
        @NotNull String shippingAddress,
        @NotEmpty List<@Valid OrderLineRequest> lines
) {
}

public record OrderLineRequest(
        @NotNull String productCode,
        @NotNull Integer quantity
) {
}
```

In a real application, use stricter constraints for address, product code, and quantity, such as `@NotBlank` and `@Positive`. This example focuses on the data boundary: clients send only the fields required to create an order. The server must still verify permissions, inventory, pricing, and domain rules in the business layer; DTO validation does not replace business validation.

## Resource Model Types in Spring HATEOAS

Spring HATEOAS provides several abstractions for creating representations with links:

| Type | Usage | When it fits |
| --- | --- | --- |
| `RepresentationModel<T>` | Base class for application-defined models; models can attach `Link` instances. | When you want a dedicated resource type and control over root-level data structure. |
| `EntityModel<T>` | Wraps content `T` along with links. | When you already have a clear DTO and simply need to attach links to that payload. |
| `CollectionModel<T>` | Wraps a collection of models along with collection-level links. | When returning a list of resources. |
| `PagedModel<T>` | Represents a collection with pagination metadata. | When the API returns paged results and needs pagination metadata. |

`EntityModel<T>` and `CollectionModel<T>` reuse the link mechanism of `RepresentationModel`. The generic parameter is the wrapped content/model type—it does not mean that type must be a JPA entity. In many APIs, `EntityModel<OrderDto>` is a straightforward choice: data remains separate, and links are added at the wrapper layer.

### Option 1: Wrapping a DTO with EntityModel

An assembler converts a domain entity into a DTO, then wraps the DTO in an `EntityModel` and adds links:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(
                order.getId(),
                order.getStatus().name(),
                order.getTotalAmount());

        EntityModel<OrderDto> model = EntityModel.of(dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .all()).withRel("orders"));

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId())).withRel("cancel"));
        }

        return model;
    }
}
```

`RepresentationModelAssembler` keeps the domain-to-resource conversion in one place. `linkTo(...)` and `methodOn(...)` derive URIs from controller mappings, avoiding manual URL string concatenation. The `cancel` relation appears only if the current state permits the action. In systems with authorization, this condition should also check the permissions of the user making the request.

`Order`, `OrderStatus`, and `OrderService` in the example are application business types. The `canBeCancelled()` method represents a domain rule, not a built-in Spring API. If the rule requires user context or authorization policy, the assembler can inject a collaborator dedicated to checking action eligibility.

### Option 2: Creating a Custom Resource Model Extending RepresentationModel

When a resource has a custom structure, requires derived properties, or benefits from an explicit type in the API contract, you can define a dedicated model:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderResource extends RepresentationModel<OrderResource> {

    private final UUID id;
    private final String status;
    private final BigDecimal totalAmount;

    public OrderResource(UUID id, String status, BigDecimal totalAmount) {
        this.id = id;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

The custom model's assembler returns `OrderResource` and attaches links directly:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderResourceAssembler
        implements RepresentationModelAssembler<Order, OrderResource> {

    @Override
    public OrderResource toModel(Order order) {
        OrderResource resource = new OrderResource(
                order.getId(), order.getStatus().name(), order.getTotalAmount());

        resource.add(linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel());
        resource.add(linkTo(methodOn(OrderController.class)
                .all()).withRel("orders"));

        return resource;
    }
}
```

With this approach, data properties and links live directly on the resource model. `RepresentationModel<OrderResource>` uses a generic self type so fluent operations on the model retain the concrete type. The model can add computed fields such as `displayStatus`, `canReview`, or aggregated summaries without exposing internal domain structure.

Both approaches are valid design choices. `EntityModel<DTO>` fits well when a DTO already describes all data and you want to add links via a wrapper. A dedicated model extending `RepresentationModel` is useful when a resource has its own public identity and structure or needs to be reused across multiple endpoints. Avoid creating a custom model purely to rename a wrapper when it brings no clear benefit.

## Combining Resource Models with Controllers

Controllers should coordinate HTTP and delegate to services and assemblers. They do not need to convert entities into JSON manually or assemble individual URLs by hand:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    EntityModel<OrderDto> one(@PathVariable UUID id) {
        return assembler.toModel(service.findById(id));
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<EntityModel<OrderDto>> all() {
        List<EntityModel<OrderDto>> orders = service.findAll().stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(orders,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping
    ResponseEntity<EntityModel<OrderDto>> create(
            @Valid @RequestBody CreateOrderRequest request) {
        Order created = service.create(request);
        EntityModel<OrderDto> response = assembler.toModel(created);
        return ResponseEntity.created(response.getRequiredLink("self").toUri())
                .body(response);
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

`create` uses the newly created resource's `self` link as the URI in the `Location` header. This keeps the response body and header pointing to the exact same address. In a real application, the service might accept a command object mapped from the request DTO; the example passes the request directly for clarity, though the domain layer should not depend on HTTP types.

`CollectionModel` enables list responses to carry collection-level links as well as links for each item. When pagination is needed, return `PagedModel` to express page metadata alongside navigation links such as `first`, `prev`, `self`, `next`, and `last`. Clients should follow advertised relations rather than computing the next page's URL manually.

## Embedded Data and Resource Links

A resource model can express relationships between resources using links. For example, an order can have a `customer` link to the customer and an `items` link to the line items. If the API chooses to embed a related resource in the response, HAL represents it under `_embedded` with the corresponding relation.

Choose between links and embedded resources based on client needs:

- Use a link when the client can access the related resource via its own endpoint or when related data changes independently.
- Use an embedded resource when the client usually needs that data at the same time and embedding reduces API round-trips.
- Use both when the client needs summary data immediately while still needing a link to the full representation.

Do not embed an entire entity graph just because relationships exist in the database. Embedding must be designed at the API level with clear depth and data limits. This avoids bloated responses, duplicate data, and hard-to-evolve contracts.

## Resource Models and Action Capabilities

A resource model can contain navigation links and action links. The `self` link points to the current resource; `orders` leads back to the collection; `cancel` expresses an operation available in the current context. For operations requiring input data or HTTP method descriptions, use affordances and a format such as HAL-FORMS to include form metadata.

The presence of an action link should reflect current business state and permissions. However, links are not a security barrier: the endpoint must still authenticate, authorize, and re-verify state when a client sends a request. Clients must also accept that action availability may change between reading a representation and sending a command.

## Testing the DTO and Resource Model Boundary

API tests should verify exposed data, links, and media types. Example using MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderResourceTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void detailReturnsDtoFieldsAndResourceLinks() throws Exception {
        mockMvc.perform(get("/api/orders/{id}",
                        "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").exists())
                .andExpect(jsonPath("$.status").exists())
                .andExpect(jsonPath("$.totalAmount").exists())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.orders.href").exists());
    }

    @Test
    void collectionEmbedsOrdersAndExposesSelfLink() throws Exception {
        mockMvc.perform(get("/api/orders").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._embedded.orders").isArray());
    }
}
```

The UUIDs in the example must exist in the test data. JSON property names depend on Jackson configuration; if the application uses a naming strategy such as `SNAKE_CASE`, adjust the JSONPath expressions accordingly. In tests, also verify that internal fields are not exposed, relations appear only in appropriate states, and creation responses include a `Location` header pointing to the `self` link.

Some common design mistakes:

| Issue | Consequence | How to address |
| --- | --- | --- |
| Returning JPA entities directly | Leaks internal fields, lazy loading errors, or serialization cycles. | Map entities to DTOs before constructing resource models. |
| Using one DTO for every endpoint | Responses include extra fields or requests permit sending unneeded fields. | Design DTOs per use case and data direction. |
| DTO holding string-concatenated URLs | Client and server couple to route structures. | Let assemblers attach links using `linkTo` and `methodOn`. |
| Confusing DTOs with `EntityModel` | Unclear separation between payload and hypermedia. | Use DTOs for payload; use HATEOAS models to add links. |
| Embedding all domain relationships | Large responses and deep contract coupling to storage schemas. | Choose links or embedded resources based on client needs. |

## Keeping the Resource Contract Evolvable

The resource model is part of the public contract. When changing the database structure, you can keep DTOs and relations intact so clients stay insulated from storage details. When adding optional fields, older clients can usually ignore them if designed properly. When renaming properties, removing required fields, or changing relation semantics, treat those as compatibility-impacting changes and apply an appropriate versioning or migration strategy.

Keep relations stable by business semantics. URIs should be generated from server mappings and obtained by clients from links. Place domain-to-DTO conversion rules inside mappers or assemblers so endpoints do not produce inconsistent response variants unintentionally. Test JSON payloads, media types, and relations just as rigorously as any other part of the API contract.

When entities, DTOs, and resource models are cleanly separated, an application can evolve its internal model while still delivering consistent representations. DTOs govern the data crossing the API boundary; resource models add hypermedia relations so clients can discover resources and next actions.
