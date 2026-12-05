# Resources and Representations in Spring HATEOAS

In a REST API, a resource is a domain concept that clients can reference via a URI; a representation is the data describing the current state of that resource sent over HTTP. Spring HATEOAS helps pair representation data with hypermedia links so clients can discover related resources and the operations the API advertises.

This lesson lays the foundation for designing resources and response structures with Spring HATEOAS. The running examples use an order resource, but the same organization applies to customers, products, records, or other business workflows.

## 1. Distinguishing resources, representations, and domain models

These three concepts are closely related but not synonymous:

- **Resource** is an object or concept meaningful in the business domain, identified by a URI. For example: an order has the URI **/orders/ORD-42**.
- **Representation** is how the API transmits the state of a resource at a point in time and in a specific format. An order may be represented as JSON containing the order code, status, and total amount.
- **Domain model** is the structure the application uses to enforce business rules. It may include internal state, ORM relationships, methods, and data that the client does not need to know.

A single resource can have multiple representations. For instance, the same order can be returned as HAL JSON for a web application or another format for an integration system. Conversely, a representation can aggregate information from multiple domain objects. Therefore, do not assume every database entity corresponds to exactly one public resource.

For example, an order in the system might hold payment details, shipping address, change history, and internal references. An order list API might only need to return the order ID, status, and total. Only when a client opens a specific order does the API provide additional links to the customer, shipping details, or the cancel action if that action is still valid.

The URI identifies the resource; the response body describes its state; the links point to relationships or next paths that the client can discover.

## 2. Designing resource boundaries

When designing an API, start from the business concepts and relationships clients need to work with, and then decide how to map them to endpoints.

For the order domain, a basic design might include:

| Resource | Example URI | Meaning |
|---|---|---|
| Order collection | **/orders** | Search and browse orders |
| Single order | **/orders/ORD-42** | View the state of a single order |
| Customer | **/customers/CUS-7** | View customer information |
| Order items | **/orders/ORD-42/items** | View line items belonging to the order |

Resource names are typically nouns reflecting the business language. URIs should remain stable throughout the API's lifecycle; clients should not have to derive the next URI by concatenating strings onto the current URI.

Several practical principles:

1. **Choose boundaries by domain semantics.** A resource should have a clear identity and meaning to the client. Do not expose every internal database table as a public endpoint.
2. **Distinguish single resources from collections.** **/orders** represents the collection; **/orders/ORD-42** represents one order. The two responses can use different Spring HATEOAS models.
3. **Express relationships with links.** An order can provide links to its customer or line items instead of forcing the client to know the URL structure in advance.
4. **Keep exposed data intentional.** Only return fields needed for the use case. Avoid letting entity structure, column names, or ORM relationships dictate the API contract.
5. **Separate actions from state.** An order's status is data; the ability to cancel an order is an action that can vary depending on state and caller permissions.

Not every relationship needs its full data embedded into the response. If related data is large, changes independently, or is shared by multiple resources, a link to a separate resource generally keeps responses concise and reduces coupling between parts of the API.

## 3. Model types in Spring HATEOAS

Spring HATEOAS provides model classes to combine content with links. They form the representation layer for the API, not JPA persistence entities.

| Type | When to use | Primary contents |
|---|---|---|
| **RepresentationModel<T>** | When defining a custom representation type with links | Base class for adding and managing **Link** instances |
| **EntityModel<T>** | Returning a single resource along with a DTO payload | A single content object wrapped in a model with links |
| **CollectionModel<T>** | Returning a collection of resources | Multiple element models, optionally accompanied by collection-level links |
| **PagedModel<T>** | Returning paginated results | Collection of elements along with pagination metadata and navigation links |

### 3.1. RepresentationModel

When you need a dedicated representation type, you can extend **RepresentationModel**:

~~~java
public class OrderView extends RepresentationModel<OrderView> {

    private UUID id;
    private String status;
    private BigDecimal total;

    // Constructors, getters, and setters
}
~~~

This class can hold the fields the API intends to expose and accept additional links via the **add** method. The self-referential generic type ensures link-manipulation methods return the exact model type.

However, you do not need to create a subclass for every response. If you only need to wrap an existing DTO and attach links, **EntityModel<T>** is usually more concise.

### 3.2. EntityModel

**EntityModel<T>** represents a single resource. For example, the order payload is kept in the **OrderRepresentation** DTO, while links are attached on the wrapper:

~~~java
OrderRepresentation body =
    new OrderRepresentation(order.getId(), order.getStatus().name(), order.getTotal());

EntityModel<OrderRepresentation> model = EntityModel.of(body);
~~~

Links can then be added:

~~~java
model.add(linkTo(methodOn(OrderController.class)
        .one(order.getId()))
        .withSelfRel());
~~~

**self** is the standard relation indicating a link to the resource currently being represented. Placing links alongside the payload allows the client to see both the data and the resource's location in the API.

### 3.3. CollectionModel and PagedModel

**CollectionModel<T>** fits when an endpoint returns a collection. Beyond the elements, the collection model can carry a **self** link, links to related resources, or navigation links.

~~~java
CollectionModel<EntityModel<OrderRepresentation>> result =
    assembler.toCollectionModel(orders);
~~~

For large lists, pagination limits the payload size per response and tells clients how to navigate to the previous, next, or first/last pages. **PagedModel<T>** adds pagination metadata to a collection. Navigation links should be generated from actual pagination metadata rather than requiring clients to compute URLs themselves.

Choose the model type according to the response shape: a single resource, a collection, or a paginated collection. Do not return a plain array of DTOs if the endpoint's goal is to provide hypermedia-navigable resources.

## 4. Separating DTOs from entities and building representation models

A maintainable API typically separates three layers of responsibility:

- **Entity or domain object** holds state and business rules.
- **DTO/representation** defines the public data the client receives.
- **Assembler** converts domain objects into representations and attaches the appropriate links.

An example DTO can use a Java record:

~~~java
import org.springframework.hateoas.server.core.Relation;

import java.math.BigDecimal;
import java.util.UUID;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

**@Relation** supplies relation names for the item and collection when Spring HATEOAS builds HAL representations. This allows relation names inside **_embedded** to be defined explicitly in the API's vocabulary.

The assembler is responsible for conversion and attaching links:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        var body = new OrderRepresentation(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        var model = EntityModel.of(
            body,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel()
        );

        model.add(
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

In this example, **Order** is the domain model; **OrderRepresentation** is the public data contract; **OrderModelAssembler** is where content and links are combined. The **toModel** method only includes the **cancel** link when business rules allow cancellation.

**RepresentationModelAssembler<T, D>** standardizes converting a source object into a representation model. Besides **toModel**, the assembler provides **toCollectionModel** to convert a collection of source objects into **CollectionModel<D>**. This avoids duplicating DTO-creation and link-building logic across controllers.

Imports and type names in the example assume the application has added Spring HATEOAS. With Spring Boot, you can use the dependency whose version is managed by Spring Boot:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
~~~

Do not return JPA entities directly just to save one conversion layer. Entities may contain internal fields, lazy relationships, circular references, or persistence details that do not belong in the API contract. DTOs keep public data controlled and allow changing the storage model without forcing clients to change.

## 5. Building links using controller mappings

Spring HATEOAS integrates with Spring MVC via **WebMvcLinkBuilder**. Two commonly used methods are:

- **linkTo(...)** creates a link builder from controller mapping metadata or a URI.
- **methodOn(...)** creates a simulated controller invocation so Spring HATEOAS can inspect mapping metadata and build the corresponding URI. This call does not execute the controller's business logic.

The controller can return models prepared by the assembler:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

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
    public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(service.findById(id));
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        return assembler.toCollectionModel(service.findAll())
            .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

This is a structural example; **Order**, **OrderService**, and error-handling rules belong to the application's business layer. The key point is that the controller returns HATEOAS model types while the assembler centralizes representation-building logic.

Building links from controller methods avoids repeating URI strings in multiple places. If mappings change, links generated from mapping metadata automatically follow the new configuration. Even so, link relations like **orders** or **cancel** remain part of the public contract; name them meaningfully and keep them stable so clients can rely on them.

## 6. HAL representation in JSON

HAL (Hypertext Application Language) is a hypermedia format supported by Spring HATEOAS. In HAL JSON, links are placed under **_links**; embedded resources reside under **_embedded**.

An illustrative order representation might look like:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    },
    "orders": {
      "href": "/orders"
    },
    "cancel": {
      "href": "/orders/ORD-42/cancellation"
    }
  }
}
~~~

**self** indicates the URI of the current order. **orders** leads to the order collection. **cancel** advertises an action path currently available given the state and access policy at the time the response was generated.

A collection response can contain embedded elements:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-42",
        "status": "PROCESSING",
        "total": 125000,
        "_links": {
          "self": {
            "href": "/orders/ORD-42"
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
~~~

Relation names inside **_embedded** depend on relation provider configuration or metadata such as **@Relation**. Therefore, if clients need to rely on those relation names, declare them intentionally and test them as part of the API contract.

In a Spring Boot application with **spring-boot-starter-hateoas**, Spring HATEOAS provides built-in integration for converting models to HAL. Clients can request the **application/hal+json** media type via content negotiation. If the API needs to declare the format explicitly, the controller can specify **produces = "application/hal+json"** on the corresponding endpoint.

HAL helps clients look up links by relation instead of having to know the URL structure of every endpoint. However, basic HAL primarily describes links and link targets; a regular link object does not fully describe the HTTP method, request body schema, or input fields. If clients need to discover forms or operation details, explore Spring HATEOAS affordances and affordance-capable formats such as HAL-FORMS.

## 7. Links reflect available actions

An important characteristic of hypermedia is that the set of links can vary depending on resource state and caller permissions.

For example, a processing order can be canceled; a delivered order cannot. The assembler should apply business rules to decide whether to include the **cancel** link in the representation. The client inspects the links to know whether the API is advertising that action.

This approach provides several benefits:

- Clients do not have to replicate all of the server's state transition rules.
- When an action is unavailable, the API can omit the corresponding link.
- When rules change, the server can adjust links without requiring clients to construct URLs against old endpoint structures.

Even so, links do not replace server-side permission and state checks. A client might hold a stale response, craft requests manually, or send a request after the state has already changed. The action-executing endpoint must still authenticate, authorize, and validate business conditions before mutating data.

It is also important to distinguish relation semantics from HTTP methods. The **cancel** relation describes a published relationship or business capability; it does not by itself declare whether the request must use **POST**, **PATCH**, or **DELETE**. With basic HAL, clients must know the operation's semantics from the API contract or accompanying documentation. To describe operations in a structured manner, use proper affordances rather than inferring HTTP methods from relation names.

## 8. Keeping the representation contract evolvable

HATEOAS helps clients discover an API, but it does not automatically make every change backward-compatible. Both data and relations must be managed as a public contract.

- **Keep relations stable.** Names like **self**, **orders**, **customer**, or **cancel** should reflect business meaning rather than Java method names or internal route names.
- **Do not force clients to construct URIs.** Provide links for the relations clients need to traverse next. Clients should follow links from responses instead of appending an order ID to **/orders/**.
- **Make additive changes for compatibility.** Adding new fields or links is generally easier to keep compatible than renaming or removing fields/links already used by clients.
- **Handle optional links.** Clients must understand that a link may be absent due to state, access permissions, or policies at query time.
- **Do not treat a link as authorization.** The server must re-check every condition upon receiving a request.
- **Control embedded data.** Only embed what is needed; if a related resource has its own lifecycle or access rules, consider linking to it instead.

For example, if the API changes the detail path from **/orders/{id}** to another structure, clients following the **self** relation can continue discovering the new URI from responses. Clients relying on hardcoded old URL strings will have to update. That is the practical value of having the server publish paths via hypermedia.

## 9. Testing content and links

Testing HATEOAS endpoints should verify both payload data and link structure. Checking only HTTP status codes or a few DTO fields is not enough to protect the hypermedia contract.

Example with MockMvc:

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith("application/hal+json"))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
~~~

For an order that cannot be canceled, verify that the **cancel** link is not published:

~~~java
mockMvc.perform(get("/orders/{id}", deliveredOrderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
~~~

For collection endpoints, verify the **self** link, the **_embedded** structure, and the chosen relation for elements. When pagination is used, verify pagination metadata and navigation links in scenarios with previous or next pages.

Prefer verifying the presence and meaning of relations rather than pinning full absolute URLs in every test. Host, context path, or proxy settings can alter the URL prefix. When a specific URI must be verified, assert the path portion according to the appropriate test configuration.

## 10. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning JPA entities directly | Exposes internal data, prone to lazy-loading issues and circular references | Create dedicated DTOs/representations |
| Concatenating URL strings manually | Client and server become coupled to route structure | Build links from controller mappings or a URI builder |
| Only attaching links to single resources | Hard for clients to return to collections or discover relationships | Consider **self** links for both resources and collections, plus related links |
| Advertising every action in every state | Clients see actions that are no longer valid | Include links only when business rules and permissions allow |
| Using method names as relations | API contract becomes coupled to source-code naming | Use stable relations based on domain language |
| Assuming HAL links already describe HTTP methods and request bodies | Clients may invoke operations incorrectly | Use an appropriate contract or affordances to describe operations |

## 11. Implementation workflow

When adding a new resource to a Spring HATEOAS API, you can follow this sequence:

1. Identify the business concept, identity, and URI of the resource.
2. Select the public fields needed in the representation; do not expose the entire entity by default.
3. Choose **EntityModel**, **CollectionModel**, or **PagedModel** based on the response shape.
4. Write an assembler to transform data and generate links using controller mappings.
5. Decide which relations are always present and which depend on state or permissions.
6. Define the media type advertised by the API, such as HAL JSON.
7. Test data fields, relations, **_embedded** structures, and cases where actions are unavailable.

When applied consistently, each response becomes an entry point for API discovery: clients read the representation to understand resource state, follow links to locate related resources, and recognize the actions currently advertised by the server. This provides the foundation for subsequent lessons that dive deeper into link building, controller integration, HAL, and testing REST contract evolution.
