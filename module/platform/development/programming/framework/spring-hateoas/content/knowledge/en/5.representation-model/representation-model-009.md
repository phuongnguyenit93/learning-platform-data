# Extending representations

## Objectives

Spring HATEOAS provides the RepresentationModel base class for applications to build custom representations capable of carrying hypermedia links. When an API needs more than a wrapped DTO with links, you can create a specialized model type extending RepresentationModel, define the response attributes, and add links according to resource state. For simpler cases, EntityModel remains a concise option for wrapping an existing DTO.

After this lesson, you will be able to:

- Distinguish RepresentationModel, EntityModel, and CollectionModel.
- Create a custom representation model extending RepresentationModel<T>.
- Convert domain objects into custom models using RepresentationModelAssembler.
- Customize item relations and collection relations in HAL.
- Test data structure, embedded relations, and links of a representation.

## Two ways to put data into a hypermedia model

Spring HATEOAS separates resource content from navigation links. There are two common ways to create a representation:

| Approach | When appropriate |
|---|---|
| Wrap a DTO with EntityModel<T> | The DTO already has the right data structure; you only need to add links for the resource. |
| Create a custom class extending RepresentationModel<T> | The API needs to define a concrete representation type combining data, computed fields, and links in a single model. |

EntityModel does not require DTOs to extend a Spring HATEOAS class. This is useful when DTOs are used in multiple places, or when you want to keep the application's data model independent of the hypermedia library. A custom model extending RepresentationModel is appropriate when the response structure is an explicit part of the API contract and needs consistent reuse.

RepresentationModel stores Link instances and provides an API to add, query, or inspect links. This class does not contain business rules, does not access repositories, and does not replace controllers. Business properties on a custom model are still defined by the application.

## Creating a custom model extending RepresentationModel

A representation class typically extends RepresentationModel with that same class type as its generic parameter. This self-type pattern allows fluent methods on the base class to return the concrete subclass type when adding links.

For example, an order response needs identifier, status, total amount, and links:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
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
~~~

This class has three parts:

1. Data properties describing the order.
2. RepresentationModel<OrderModel> providing a place to attach links.
3. @Relation defining the item and collection relations when a hypermedia serializer uses this model.

Data fields are declared final so the model cannot be mutated after creation. Links are added when the assembler builds the representation. If the project uses Jackson with custom visibility policies or constructors, make sure the properties can be serialized under the application's JSON configuration.

Do not make a JPA entity extend RepresentationModel just to add links. Entities belong to the persistence model, whereas custom models belong to the HTTP contract. Keeping the two classes separate prevents storage schema changes from automatically altering API responses and avoids exposing lazy relationships or internal fields over the API.

## Converting domain objects into representations

RepresentationModelAssembler consolidates conversion and link-building logic in one place. Controllers simply call services to retrieve data and ask the assembler to build the model.

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
                order.getId(),
                order.getStatus().name(),
                order.getTotal());

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());

        model.add(linkTo(methodOn(OrderController.class)
                .findAll()).withRel(IanaLinkRelations.COLLECTION));

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId(), null)).withRel("cancel"));
        }

        return model;
    }
}
~~~

The assembler performs three tasks: creating the data portion, attaching self and collection links, and then adding the cancel link when state allows. URIs are built from controller mappings via linkTo and methodOn; there is no manual URL string concatenation.

If multiple endpoints need the same representation, sharing an assembler keeps link relations and data conversion consistent. If an endpoint needs additional contextual information, split out a model creation method or use a specialized assembler; avoid cramming every response variant into a single large assembler with hard-to-maintain branches.

A controller can return the custom model directly:

~~~java
import java.util.Collection;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    OrderModel findById(@PathVariable UUID id) {
        return assembler.toModel(orderService.findById(id));
    }

    @GetMapping
    CollectionModel<OrderModel> findAll() {
        Collection<Order> orders = orderService.findAll();
        return assembler.toCollectionModel(orders)
                .add(linkTo(methodOn(OrderController.class)
                        .findAll()).withSelfRel());
    }
}
~~~

The default toCollectionModel method converts each element using toModel; the controller can add collection-level links after building the collection model. For paginated lists, consider PagedModel and page navigation links instead of appending query parameters to URLs manually.

## Customizing relations in HAL

When the HAL serializer converts a collection model into JSON, it needs to know the relation name used for embedded items. The @Relation annotation lets a custom model advertise its item relation and collection relation names.

With OrderModel above:

- itemRelation = "order" is the relation name for a single order item.
- collectionRelation = "orders" is the relation name for the order collection.

A collection response might look like:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "order-42",
        "status": "PENDING",
        "total": 125.50,
        "_links": {
          "self": { "href": "/api/orders/order-42" },
          "cancel": { "href": "/api/orders/order-42/cancellation" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/api/orders" }
  }
}
~~~

Relation names are part of the hypermedia contract. If clients look up _embedded.orders, changing collectionRelation to purchases impacts clients even if the endpoint path stays the same. Choose meaningful, stable names and test them just like other data fields.

The @Relation annotation can be placed on custom models. For DTOs wrapped in EntityModel or collection models using other element types, verify how the relation is resolved under your hypermedia configuration and actual model type; do not assume a Java class name always produces the intended relation.

## Combining custom models and EntityModel

There is no need to create a custom subclass for every response. If the API already has a clear DTO and only needs links, use EntityModel:

~~~java
OrderResponse response = OrderResponse.from(order);

EntityModel<OrderResponse> model = EntityModel.of(response)
        .add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());
~~~

If a response has a custom structure, multiple computed fields, or serves as a stable public type across multiple endpoints, a custom OrderModel helps describe that structure explicitly. You can use CollectionModel<OrderModel> for collections, or PagedModel<OrderModel> for paginated data.

A useful principle is keeping models at the level required by the API contract:

- Use DTOs to describe application data.
- Use EntityModel when you only need to wrap a DTO and links.
- Use a custom RepresentationModel when you need a dedicated representation type with links.
- Use CollectionModel or PagedModel to represent resource collections and collection navigation.

## Extending shared base models

If multiple representations share the same metadata, such as creation timestamps or resource versions, you can create an application-specific base class. Use a generic self type to preserve the subtype across inheritance:

~~~java
import java.time.Instant;

import org.springframework.hateoas.RepresentationModel;

abstract class AuditedModel<T extends AuditedModel<T>>
        extends RepresentationModel<T> {

    private final Instant createdAt;
    private final Instant updatedAt;

    protected AuditedModel(Instant createdAt, Instant updatedAt) {
        this.createdAt = createdAt;
        this.updatedAt = updatedAt;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }
}
~~~

A concrete model can extend this class:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public class AuditedOrderModel extends AuditedModel<AuditedOrderModel> {

    private final UUID id;
    private final BigDecimal total;

    public AuditedOrderModel(
            UUID id,
            BigDecimal total,
            Instant createdAt,
            Instant updatedAt) {
        super(createdAt, updatedAt);
        this.id = id;
        this.total = total;
    }

    public UUID getId() {
        return id;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
~~~

Only create a base class when representations truly share the same concept and contract. If they only share a few fields with different semantics or lifecycles, composition or separate DTOs are usually easier to understand. Avoid turning the base class into a dumping ground for every API utility, link, or business logic.

## Testing custom representations

Controller tests should verify that data and links are serialized in the expected format. Example with MockMvc and HAL JSON:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$.id").exists())
        .andExpect(jsonPath("$.status").value("PENDING"))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.cancel.href").exists());
~~~

Test the collection relation separately:

~~~java
mockMvc.perform(get("/api/orders")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._embedded.orders").isArray())
        .andExpect(jsonPath("$._links.self.href").exists());
~~~

If a HAL relation changes unexpectedly, the _embedded.orders test will catch the contract change. Add a test case for non-cancellable orders to verify the cancel link does not appear. For large or paginated collections, also test the first, prev, self, next, and last links against the returned page.

## Common mistakes

- **Making a JPA entity extend RepresentationModel:** this mixes the persistence model with the HTTP contract and can expose unintended data. Create a separate DTO or custom representation.
- **Using a custom subclass for every DTO:** extra classes increase structures to maintain. EntityModel fits when you only need to wrap data and links.
- **Forgetting the generic self type:** use RepresentationModel<OrderModel> so the base class's fluent API preserves the concrete model type.
- **Putting business logic in the model or assembler:** models describe data and links; assemblers convert and build links; services/domain decide business rules.
- **Not testing HAL relations:** collection relation names can change the _embedded structure clients rely on.
- **Creating a custom links property in DTOs:** let Spring HATEOAS manage Link instances and hypermedia serialization rather than maintaining a parallel links structure.
- **Making base classes overly broad:** only share an abstraction when representations genuinely share semantics and lifecycle.

## Workflow for extending representations

1. Decide whether an existing DTO is sufficient or a dedicated representation type is needed.
2. If a dedicated type is needed, create a class extending RepresentationModel with a generic self type and explicit response properties.
3. Use @Relation when you need control over item relations and collection relations in HAL.
4. Write a RepresentationModelAssembler to convert domain objects into models and build links from controller mappings.
5. Return the custom model or CollectionModel/PagedModel from the controller; let Spring HATEOAS handle hypermedia serialization.
6. Test data, media types, link relations, and embedded collection names as parts of the API contract.

Extending representations properly gives the API a clear, reusable response structure with links consistent with resource state. Spring HATEOAS provides the base class and assembler so application data can coexist with hypermedia without forcing persistence entities to carry HTTP contract responsibilities.
