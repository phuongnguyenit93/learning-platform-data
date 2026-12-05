# EntityModel with Entities

Spring HATEOAS provides EntityModel<T> to represent a single resource by wrapping content and hypermedia links in the same model. When working with entities in an application, we can use EntityModel to add a self link, a link to the collection, or links to actions that the resource currently permits.

Two easily confused concepts must be distinguished: EntityModel is a representation class from Spring HATEOAS; an entity is an application domain object or persistence object. EntityModel is not a JPA entity, does not manage data lifecycle, and does not automatically convert an entity into a DTO. The generic parameter T is the type of the wrapped content.

This lesson covers how to create EntityModel from an entity, attach links using WebMvcLinkBuilder, integrate with controllers and assemblers, handle relationships between resources, output HAL JSON, and test the hypermedia contract. The running example uses orders.

## 1. What is EntityModel?

EntityModel<T> is a concrete implementation of RepresentationModel, designed to wrap a content object alongside Link instances. The word Entity in the class name refers to a resource with content, not a JPA entity class.

Its generic declaration can be understood via this structure:

~~~java
public class EntityModel<T>
        extends RepresentationModel<EntityModel<T>> {
    // Content T and links
}
~~~

The parameter T is the type of the wrapped content. For example:

- EntityModel<Order> wraps an Order object.
- EntityModel<OrderDto> wraps a DTO named OrderDto.
- EntityModel<CustomerSummary> wraps customer summary data.

EntityModel provides two main parts:

1. The resource content, readable via getContent().
2. The link collection, managed through methods inherited from RepresentationModel.

As a result, a controller can return a unified type containing both data and hypermedia links.

### 1.1. EntityModel is not a JPA Entity

The two names can confuse newcomers:

| Concept | Role | Example |
|---|---|---|
| JPA entity | Persistence model mapped by ORM to a database table | Order annotated with @Entity |
| Domain entity | Object with identity and business rules | Order with status and cancel behavior |
| DTO | Data type defining fields exposed by the API | OrderDto |
| EntityModel<T> | Spring HATEOAS wrapper containing content and links | EntityModel<OrderDto> |

EntityModel does not persist data to the database. It does not replace @Entity, repositories, or domain models. It only wraps content for a hypermedia response.

An entity can be used as the content of EntityModel, but doing so does not automatically turn the entity into a safe API representation. The application must still decide which fields are allowed to be exposed and how internal relationships are handled.

## 2. Creating EntityModel from an entity

The simplest way is using the static method EntityModel.of(...). For example, suppose a service has retrieved an order:

~~~java
Order order = orderRepository.findById(orderId)
    .orElseThrow(() -> new OrderNotFoundException(orderId));

EntityModel<Order> model = EntityModel.of(order);
~~~

The model variable holds the order content. You can retrieve the content with getContent():

~~~java
Order content = model.getContent();
~~~

To create the model with links upfront, pass Link instances as additional arguments:

~~~java
EntityModel<Order> model = EntityModel.of(
    order,
    selfLink,
    ordersLink
);
~~~

EntityModel.of(content, links...) creates the wrapper and adds the supplied links. If the model has already been created, you can add links using add():

~~~java
EntityModel<Order> model = EntityModel.of(order);

model.add(selfLink);
model.add(ordersLink);
~~~

Multiple links can be added in a single add call:

~~~java
model.add(selfLink, ordersLink, customerLink);
~~~

Link-management methods are inherited from RepresentationModel. They allow inspecting links by relation, reading links, or removing links. The entity content remains stored inside the model.

### 2.1. Creating the self link

Each single-resource representation should generally have a self link so clients know the URI of that resource itself.

With Spring MVC, WebMvcLinkBuilder helps generate URIs from controller mappings:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

var selfLink = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();

EntityModel<Order> model = EntityModel.of(order, selfLink);
~~~

methodOn(...) creates a proxy controller call so Spring HATEOAS can read mapping metadata and path arguments. This call does not execute the handler's business logic. linkTo(...) converts the mapping information into a link builder; withSelfRel() attaches the standard self relation.

When controller mappings change, links generated from mappings follow the new URI without having to search and replace hardcoded URL strings across many places.

### 2.2. Creating a link to the collection

Besides self, a single resource can provide a path back to the collection:

~~~java
var ordersLink = linkTo(
    methodOn(OrderController.class).all()
).withRel("orders");

EntityModel<Order> model = EntityModel.of(
    order,
    selfLink,
    ordersLink
);
~~~

The orders relation carries business meaning and is part of the API contract. Choose relation names that are clear, stable, and independent of Java method names.

### 2.3. Creating a link to a related resource

An order typically has a relationship with a customer. You can provide a link to the customer resource:

~~~java
var customerLink = linkTo(
    methodOn(CustomerController.class).one(order.getCustomer().getId())
).withRel("customer");

model.add(customerLink);
~~~

Clients can follow the customer relation to access customer details. This keeps the order representation compact and avoids embedding full customer data in every response.

If clients truly need a portion of customer data in the same response, the application can design a DTO with nested fields or use an appropriate embedding mechanism. Links and embedded data serve two different needs: links allow navigating to a resource; embedded content provides related data directly inside the current representation.

## 3. Order entity and EntityModel example

Suppose the application has an order entity:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.math.BigDecimal;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class Order {

    @Id
    private UUID id;

    private String status;
    private BigDecimal total;

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public boolean canCancel() {
        return "NEW".equals(status) || "PROCESSING".equals(status);
    }
}
~~~

This is an illustrative entity; constructors, setters, relationship mappings, and state-transition rules are omitted to focus on representation.

A controller can wrap the entity with EntityModel:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderRepository repository;

    public OrderController(OrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    public EntityModel<Order> one(@PathVariable UUID id) {
        Order order = repository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));

        return EntityModel.of(
            order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders")
        );
    }

    @GetMapping
    public CollectionModel<EntityModel<Order>> all() {
        // Collection creation is presented in the next section.
        return CollectionModel.empty();
    }
}
~~~

When returning EntityModel<Order>, the response contains content from the serialized public properties of Order and the _links section managed by the model. This directly illustrates EntityModel with an entity.

However, if Order is a JPA entity in a production application, direct serialization can expose internal fields, trigger lazy queries, create circular references, or couple the API to persistence layout. The next section shows how to keep the entity internal to the application and use a DTO as the content of EntityModel.

## 4. Wrapping a DTO instead of directly exposing a JPA entity

An API should explicitly control exposed data. A storage entity may hold information not meant for clients, such as internal notes, audit fields, detailed payment state, or relationships to other entities.

Create a DTO containing only the fields the endpoint needs to expose:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

Then convert the entity to the DTO and wrap the DTO inside EntityModel:

~~~java
OrderRepresentation body = new OrderRepresentation(
    order.getId(),
    order.getStatus(),
    order.getTotal()
);

EntityModel<OrderRepresentation> model =
    EntityModel.of(body, selfLink, ordersLink);
~~~

Here, EntityModel still performs the exact same job: wrapping content along with links. The change is in the content type T, from Order to OrderRepresentation.

Benefits of this organization:

- The API exposes only selected fields.
- Changes to table layout or ORM relationships have minimal impact on clients.
- Proxies or lazy associations are not accidentally serialized.
- Different representations can be built for different use cases.
- The API contract is governed by DTO types instead of depending on persistence entities.

If an application entity is also a pure domain model containing no ORM details or sensitive data, it can be used directly as content in some simple cases. That decision should be based on API contract boundaries and actual entity characteristics.

## 5. Using RepresentationModelAssembler to create EntityModel

If multiple endpoints need to produce the same type of representation, avoid repeating conversion and link-building logic in every controller. Spring HATEOAS provides RepresentationModelAssembler<S, D> to standardize converting a source object into a representation.

The two generic parameters mean:

- S is the source object type, such as Order.
- D is the output model type, such as EntityModel<OrderRepresentation>.

Assembler example:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        var body = new OrderRepresentation(
            order.getId(),
            order.getStatus(),
            order.getTotal()
        );

        var model = EntityModel.of(
            body,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel(),
            linkTo(methodOn(OrderController.class).all())
                .withRel("orders")
        );

        if (order.canCancel()) {
            model.add(
                linkTo(methodOn(OrderController.class).cancel(order.getId()))
                    .withRel("cancel")
            );
        }

        return model;
    }
}
~~~

The assembler is responsible for:

1. Converting the Order entity into OrderRepresentation.
2. Creating the self link pointing to the order itself.
3. Creating the orders link pointing to the collection.
4. Adding the cancel link only when the order status permits it.

Centralizing this logic ensures endpoints produce consistent representations and prevents one controller from omitting links or using inconsistent relation names.

### 5.1. Using the assembler in a controller

The controller only needs to retrieve the entity and delegate to the assembler:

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
    public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        Order order = service.findById(id);
        return assembler.toModel(order);
    }
}
~~~

The controller focuses on HTTP and coordinating services. The assembler defines how the resource is represented. The service handles retrieval and business rules.

In a real application, the service might return Optional<Order> or throw an exception when not found. The condensed example uses Order directly to highlight coordination between the controller and assembler.

### 5.2. Using toCollectionModel

RepresentationModelAssembler also provides toCollectionModel(...) to convert a collection of entities into a CollectionModel of corresponding representations.

~~~java
@GetMapping
public CollectionModel<EntityModel<OrderRepresentation>> all() {
    List<Order> orders = service.findAll();

    return assembler.toCollectionModel(orders)
        .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
}
~~~

Each Order passes through toModel(...), so every element has its own links. CollectionModel can also carry collection-level links such as self, create, or search depending on the API contract.

Do not return CollectionModel<Order> if you want each element to have its own links without a mechanism to attach per-element links. Choose the element type that matches the desired representation.

For large datasets, use pagination. PagedModel or Spring HATEOAS pagination mechanisms can provide metadata and page navigation links. Do not load an entire database table just to build a collection response.

## 6. EntityModel and relationships between resources

An entity often has multiple business relationships. For example:

- An order belongs to a customer.
- An order contains multiple line items.
- An order may link to a payment.
- An order may allow cancel or confirm actions.

There are two ways to represent related information.

### 6.1. Using links to separate resources

An order response might contain:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    },
    "customer": {
      "href": "/customers/CUS-7"
    },
    "items": {
      "href": "/orders/ORD-42/items"
    }
  }
}
~~~

Clients follow the customer or items relation to access related resources. This works well when resources have independent lifecycles, access permissions, or query needs.

### 6.2. Using embedded content

If clients need concise customer information directly in the order response, the DTO can include nested fields:

~~~java
public record CustomerSummary(
    UUID id,
    String name
) {}

public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total,
    CustomerSummary customer
) {}
~~~

This is nested data inside the payload. It is not automatically an independent EntityModel and does not inherently carry its own link set. If navigation to the customer is needed, the customer relation can still be added to the order's EntityModel.

Deciding whether to link or embed data depends on the use case:

| Need | Suitable representation |
|---|---|
| Client needs to open the related resource | Add a Link with a clear relation |
| Client only needs a small snippet for immediate display | Nested DTO |
| Related resource has its own access permissions | Link to a separate endpoint |
| Related data is large or changes independently | Link; avoid embedding everything |
| Data is small and always needed with the primary resource | Can embed in the DTO |

EntityModel does not automatically discover ORM relationships or decide whether to embed or link. Your representation design and added Link instances determine the hypermedia response.

## 7. Advertising available action links

A resource can expose different actions depending on its business state. For example, a newly created order can be cancelled; a delivered order cannot.

The assembler can decide whether to add the cancel link:

~~~java
if (order.canCancel()) {
    model.add(
        linkTo(methodOn(OrderController.class).cancel(order.getId()))
            .withRel("cancel")
    );
}
~~~

When the link is present, the client knows the server is advertising the endpoint for that action. When the link is absent, the client can understand that the operation is not advertised in the current representation.

However, links are not an authorization mechanism. The cancel endpoint must still validate order status, user permissions, and business rules upon receiving a request. A response may already be stale by the time the client sends the action.

A controller example:

~~~java
@PostMapping("/{id}/cancellation")
public ResponseEntity<Void> cancel(@PathVariable UUID id) {
    service.cancel(id);
    return ResponseEntity.noContent().build();
}
~~~

The cancel relation name should remain stable and carry domain meaning. Clients should rely on the returned relation rather than concatenating URLs or assuming every order can be cancelled.

## 8. HAL JSON generated from EntityModel

When a controller returns EntityModel and the application is configured to support HAL, Spring HATEOAS can serialize the model into HAL JSON. Links are represented inside _links; the wrapped content becomes the resource's properties.

Example:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/ORD-42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    },
    "cancel": {
      "href": "https://api.example.com/orders/ORD-42/cancellation"
    }
  }
}
~~~

EntityModel does not create a separate JSON wrapper around the content under a property named content. With HAL, the content is presented alongside the hypermedia sections defined by the format.

The controller can declare the media type:

~~~java
@GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
    return assembler.toModel(service.findById(id));
}
~~~

Clients send Accept: application/hal+json to request HAL. Conversion depends on the application's hypermedia and message converter configuration.

If using standard JSON media types or different serializer settings, the response structure may differ. Verify the actual response with tests rather than inferring it solely from Java types.

## 9. Error handling and empty content

EntityModel is designed to represent a single resource with content. If the resource does not exist, the controller should return HTTP 404 instead of creating a meaningless empty model.

Example:

~~~java
@GetMapping("/{id}")
public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
    Order order = service.findById(id)
        .orElseThrow(() -> new OrderNotFoundException(id));

    return assembler.toModel(order);
}
~~~

Exceptions can be mapped via @ControllerAdvice:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<Void> handleNotFound() {
        return ResponseEntity.notFound().build();
    }
}
~~~

If the service returns Optional, the controller can translate the Optional into an exception or an appropriate ResponseEntity. Keep HTTP semantics clear: 404 when not found, 403 when lacking permission, 409 when an operation conflicts with state, depending on API rules.

Do not return HTTP 200 with an EntityModel whose content is null just to avoid error handling. Clients need to know whether a resource exists and is accessible.

## 10. Testing EntityModel and links

Tests must verify both content data and links. With Spring MVC, you can use MockMvc:

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$.status").value("PROCESSING"))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
~~~

Testing a non-cancellable order:

~~~java
mockMvc.perform(get("/orders/{id}", deliveredOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
~~~

You can test the assembler independently:

~~~java
Order order = sampleOrder();
EntityModel<OrderRepresentation> model = assembler.toModel(order);

assertThat(model.getContent().id()).isEqualTo(order.getId());
assertThat(model.hasLink("self")).isTrue();
assertThat(model.hasLink("orders")).isTrue();
~~~

For a delivered order, verify that hasLink("cancel") returns false. This confirms business conditions properly affect the link set.

Test meaningful relations and data fields instead of hardcoding the full absolute host in every test. Host, context path, or reverse proxies can alter the full URI. When verifying URIs, check the path portion according to the test configuration.

## 11. Common mistakes when using EntityModel with entities

| Mistake | Consequence | How to handle |
|---|---|---|
| Confusing EntityModel with JPA @Entity | Treating the wrapper as a persistence class | View EntityModel as a response representation layer |
| Directly wrapping entities with lazy associations | May trigger unexpected queries or serialization errors | Convert to a DTO and query required data |
| Exposing the entire entity | Leaks internal fields and locks API structure to storage schema | Select a DTO/representation intentionally |
| Forgetting the self link | Clients struggle to identify the current resource's URI | Build the self link from controller mappings |
| Using manually concatenated URL strings | Client/server couple to route structure and break when mappings change | Use WebMvcLinkBuilder or an appropriate link builder |
| Putting every ORM relationship into the response | Large responses, circular references, and tight coupling | Choose links or embedded data per use case |
| Advertising action links without endpoint validation | Stale or forged requests can still execute the action | Re-check permissions and state on the server |
| Using unstable relations | Clients depend on internal names or method names | Use domain-language relations and keep them stable |
| Returning an empty model when not found | Clients receive HTTP 200 that misrepresents resource state | Return 404 or an appropriate status |

## 12. Workflow for applying EntityModel

When building an endpoint that returns a single resource, you can follow this sequence:

1. Identify the source entity/domain object and the fields permitted for publication.
2. Create a DTO/representation if the entity contains persistence details or internal fields.
3. Use EntityModel.of(content) to wrap the content.
4. Create the self link from the controller mapping and add required relations.
5. Add action links only when current state and permissions allow.
6. Use an assembler if multiple endpoints need the same entity-to-representation conversion.
7. Return EntityModel from the controller and advertise the appropriate media type.
8. Test content, relations, optional link cases, and missing-resource errors.

EntityModel combines resource content with hypermedia navigation in a clear return type. When used together with DTOs and assemblers, an application can keep entities inside the business domain, control exposed API data, and provide stable links so clients can discover resources and available actions.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [EntityModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [RepresentationModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
- [RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring MVC Link Builder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
