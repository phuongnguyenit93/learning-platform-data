# Assemblers in Spring MVC with Spring HATEOAS

In a Spring MVC application, a controller typically fetches data from a service and returns an HTTP response. When the response needs hypermedia, the controller must also convert the entity into a representation model and add a self link along with business-related links. Repeating this conversion logic across multiple endpoints easily leads to inconsistent response structures.

An **assembler** solves this by centralizing the conversion of domain objects into representation models. Spring HATEOAS provides `RepresentationModelAssembler`, `RepresentationModelAssemblerSupport`, and specialized assemblers for collections or pages. The controller simply calls the assembler and returns the model; Spring MVC and the message converter serialize the model according to the negotiated media type.

## 1. Where do assemblers fit in the Spring MVC flow?

A common processing flow:

~~~text
HTTP request
    |
    v
Spring MVC Controller
    |
    v
Application Service
    |
    v
Repository / Domain
    |
    v
Entity or Page<Entity>
    |
    v
RepresentationModelAssembler
    |
    v
EntityModel / CollectionModel / PagedModel
    |
    v
Spring HATEOAS message converter
    |
    v
HTTP response (e.g., application/hal+json)
~~~

The assembler receives domain data and builds the representation exposed by the API. It typically performs the following tasks:

- Select the fields permitted to appear in the response.
- Convert an entity into a DTO or custom model.
- Create the `self` link for the resource.
- Add links to related resources or available actions.
- Convert multiple entities into a `CollectionModel`.
- Collaborate with `PagedResourcesAssembler` when the result is a `Page`.

An assembler should not query the database or decide business rules. Those responsibilities belong to the service/repository layer. Clear separation of concerns allows the same assembler to be reused across multiple controllers or endpoints without duplicating conversion logic.

## 2. Common representation model types

Spring HATEOAS provides these core model types:

| Type | Purpose |
|---|---|
| `EntityModel<T>` | Wraps a single content object and links |
| `CollectionModel<T>` | Wraps a collection of models and collection-level links |
| `PagedModel<T>` | Wraps a collection with pagination metadata and navigation links |
| `RepresentationModel<T>` | Base class for custom models with links |

For example, an order can be represented using `EntityModel<OrderDto>`:

~~~json
{
  "id": 42,
  "status": "PAID",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/customers/7"
    }
  }
}
~~~

Both content and links live together in one representation. The client can read the order status and discover links to the order or the customer without manually assembling URLs.

## 3. What is RepresentationModelAssembler?

`RepresentationModelAssembler<T, D>` is an interface that converts a domain object `T` into a representation model `D`, where `D` must extend `RepresentationModel<?>`.

The interface has two important methods:

- `toModel(T entity)`: converts a single entity into a representation.
- `toCollectionModel(Iterable<? extends T> entities)`: a default method that converts a collection of entities into a `CollectionModel` containing the representations.

General signature overview:

~~~text
D toModel(T entity)
CollectionModel<D> toCollectionModel(Iterable<? extends T> entities)
~~~

`toCollectionModel` is a default method on the interface; the snippet above only summarizes the signatures to clarify the two operations an assembler provides.

In real applications, you do not need to redefine this interface. Implement it for the domain type and representation that your API wants to return.

## 4. Creating a DTO for the response

You should not directly serialize JPA entities as responses by default. Entities may contain lazy relationships, internal fields, sensitive information, or persistence structures that should not become part of the HTTP contract.

Create a dedicated DTO:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderDto(
    Long id,
    String status,
    BigDecimal total,
    Instant createdAt
) {}
~~~

The DTO contains only the data the client needs. When the domain entity changes for persistence or business reasons, the API representation can remain unchanged if the DTO does not need to change.

The assembler is responsible for creating the DTO from the entity and adding the appropriate links.

## 5. Implementing RepresentationModelAssembler directly

Example assembler for an order:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(
            order.getId(),
            order.getStatus().name(),
            order.getTotal(),
            order.getCreatedAt()
        );

        return EntityModel.of(
            dto,
            linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel(),
            linkTo(methodOn(CustomerController.class)
                .one(order.getCustomer().getId())).withRel("customer")
        );
    }
}
~~~

Key components:

- `Order` is the input domain type.
- `EntityModel<OrderDto>` is the output representation type.
- `toModel` performs data mapping and adds links.
- `methodOn` describes the controller invocation so Spring HATEOAS can infer the URI from its mapping.
- `withSelfRel()` attaches the standard `self` relation.
- `withRel("customer")` attaches the relation describing the link to the customer.

If the customer relationship may be null, the assembler needs to check before creating the link. Do not generate a link pointing to a non-existent resource.

For example:

~~~java
EntityModel<OrderDto> model = EntityModel.of(
    dto,
    linkTo(methodOn(OrderController.class)
        .one(order.getId())).withSelfRel()
);

if (order.getCustomer() != null) {
    model.add(
        linkTo(methodOn(CustomerController.class)
            .one(order.getCustomer().getId())).withRel("customer")
    );
}

return model;
~~~

The assembler is the right place to express links that depend on entity data. However, links should only be added when the relationship or action is genuinely available for that representation.

## 6. Adding collection-level links

The default `toCollectionModel` method converts each entity into a model and wraps them. If the collection needs its own links such as `self` or `search`, you can override this method.

~~~java
@Override
public CollectionModel<EntityModel<OrderDto>> toCollectionModel(
        Iterable<? extends Order> orders) {

    CollectionModel<EntityModel<OrderDto>> collection =
        RepresentationModelAssembler.super.toCollectionModel(orders);

    collection.add(
        linkTo(methodOn(OrderController.class).all()).withSelfRel()
    );

    return collection;
}
~~~

Here:

- Each element is still converted via `toModel`.
- `CollectionModel` contains the `EntityModel<OrderDto>` items.
- The `self` link is added at the collection level, not on each individual order.

If the API exposes a search link, you can add a `search` relation with a URI template to the collection model. Do not add the same collection link to every entity if that link belongs to the collection.

## 7. Using an assembler in a controller for a single resource

An assembler is typically registered as a Spring bean using `@Component` and injected via constructor.

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderDto> one(@PathVariable Long id) {
        Order order = orderService.getById(id);
        return assembler.toModel(order);
    }
}
~~~

The controller focuses on the HTTP boundary:

1. Receives the path variable.
2. Calls the service to fetch the entity.
3. Calls the assembler to create the representation.
4. Returns the representation to Spring MVC.

The controller does not need to know how individual fields are mapped or how the self link is built. If the API has multiple endpoints returning `OrderDto`, they can share the same `OrderModelAssembler`.

## 8. Using an assembler for a collection endpoint

For an unpaginated collection, you can call `toCollectionModel`:

~~~java
@GetMapping
CollectionModel<EntityModel<OrderDto>> all() {
    List<Order> orders = orderService.findAll();
    return assembler.toCollectionModel(orders);
}
~~~

The HAL response may look like:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PAID",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      },
      {
        "id": 43,
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "/orders/43"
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

The collection relation name in `_embedded` is determined by the relation rules of the representation type, such as `@Relation` configuration or a relation provider. Do not assume every collection automatically serializes with the exact name clients expect; verify the actual payload in tests.

## 9. Using PagedResourcesAssembler for Page

`Page<T>` contains metadata such as page number, size, total elements, and total pages. Spring Data's `PagedResourcesAssembler` converts `Page<T>` into `PagedModel` and creates navigation links.

The single-entity assembler is still used to convert each element on the page.

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;

@GetMapping
PagedModel<EntityModel<OrderDto>> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findAll(pageable);

    return pagedAssembler.toModel(page, assembler);
}
~~~

`PagedResourcesAssembler` is a separate component from `OrderModelAssembler`:

| Component | Responsibility |
|---|---|
| `OrderModelAssembler` | Converts a single `Order` into `EntityModel<OrderDto>` |
| `PagedResourcesAssembler<Order>` | Converts `Page<Order>` into `PagedModel` and creates page links |

The response can contain `_embedded`, `_links`, and `page` metadata:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PAID",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders?page=0&size=20"
    },
    "next": {
      "href": "/orders?page=1&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 57,
    "totalPages": 3,
    "number": 0
  }
}
~~~

When using `PagedResourcesAssembler`, do not manually construct `next` by concatenating query strings. Let the assembler generate links based on `Pageable` and the current request so page size, sort, and query parameters are preserved.

## 10. RepresentationModelAssemblerSupport

If the API has a custom model class extending `RepresentationModel`, `RepresentationModelAssemblerSupport` is a base class that reduces boilerplate. It automatically instantiates the model and adds a self link based on the controller class, resource type, and identifier.

Example custom model:

~~~java
import org.springframework.hateoas.RepresentationModel;

public class OrderRepresentation extends
        RepresentationModel<OrderRepresentation> {

    private Long id;
    private String status;

    public OrderRepresentation(Long id, String status) {
        this.id = id;
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
~~~

Assembler:

~~~java
import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;

public class OrderRepresentationAssembler
        extends RepresentationModelAssemblerSupport<
            Order, OrderRepresentation> {

    public OrderRepresentationAssembler() {
        super(OrderController.class, OrderRepresentation.class);
    }

    @Override
    protected OrderRepresentation instantiateModel(Order order) {
        return new OrderRepresentation(
            order.getId(),
            order.getStatus().name()
        );
    }

    @Override
    public OrderRepresentation toModel(Order order) {
        return createModelWithId(order.getId(), order);
    }
}
~~~

`createModelWithId` creates the model and adds the `self` link according to the controller mapping passed to the constructor. `instantiateModel` is overridden to instantiate the model using a custom constructor, avoiding the requirement for the representation class to have a no-argument constructor.

This support class is suitable when you need a custom model class and want Spring HATEOAS to assist with creating the self link. For simple DTOs wrapped in `EntityModel`, implementing `RepresentationModelAssembler` directly is usually easier to read.

## 11. SimpleRepresentationModelAssembler

`SimpleRepresentationModelAssembler<T>` is a concise option when you want to use the domain type `T` itself as the content of `EntityModel<T>`, without creating a separate DTO.

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.server.SimpleRepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class SimpleOrderAssembler
        implements SimpleRepresentationModelAssembler<Order> {

    @Override
    public void addLinks(EntityModel<Order> model) {
        Order order = model.getContent();

        model.add(
            linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel()
        );
    }

    @Override
    public void addLinks(CollectionModel<EntityModel<Order>> collection) {
        collection.add(
            linkTo(methodOn(OrderController.class).all()).withSelfRel()
        );
    }
}
~~~

The interface provides default implementations of `toModel` and `toCollectionModel`, while requiring you to define links for each entity model and collection model.

Only use this approach when the domain object is genuinely suitable as a public representation. If the entity has internal fields, persistence relationships, or data that must be hidden, use `RepresentationModelAssembler<Order, EntityModel<OrderDto>>` to control the response.

## 12. Which assembler type should you choose?

| Requirement | Choice |
|---|---|
| Map entity to DTO and add custom links | `RepresentationModelAssembler<T, EntityModel<Dto>>` |
| Use entity directly inside `EntityModel<T>` | `SimpleRepresentationModelAssembler<T>` |
| Use custom model class and need automatic self link | `RepresentationModelAssemblerSupport<T, D>` |
| Convert `Iterable<T>` into a collection representation | `toCollectionModel` |
| Convert `Page<T>` into a paged representation | `PagedResourcesAssembler<T>` |

Do not choose a complex support class just because it has many methods. Pick the smallest abstraction that satisfies your API's representation structure.

## 13. How Assemblers differ from RepresentationModelProcessor

An assembler builds a representation from a domain object. A `RepresentationModelProcessor` post-processes a representation model after the controller or assembler has created it.

For example, a policy link can be added to every `EntityModel<OrderDto>`:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderModelProcessor
        implements RepresentationModelProcessor<EntityModel<OrderDto>> {

    @Override
    public EntityModel<OrderDto> process(EntityModel<OrderDto> model) {
        model.add(
            Link.of("/policies/orders")
                .withRel("order-policy")
        );

        return model;
    }
}
~~~

Use a processor when links or additional rules apply broadly across a representation type. Use an assembler for entity-specific mapping, self links, and relationships that depend on the entity's data.

Avoid putting all link logic inside a processor. An overly broad processor can make responses harder to predict because links are added away from the controller and assembler.

## 14. Configuration and integration with Spring MVC

In a Spring Boot application using the appropriate Spring HATEOAS starter, auto-configuration registers the components needed to serialize `EntityModel`, `CollectionModel`, and `PagedModel` in supported media types.

Typically, all you need to do is:

- Register the assembler as a bean using `@Component` or `@Bean`.
- Inject the assembler into the controller via constructor.
- Return a `RepresentationModel` directly or a `ResponseEntity` containing the model.
- Send requests with `Accept: application/hal+json` when requesting HAL JSON.

For example:

~~~http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
~~~

If not using Spring Boot auto-configuration, hypermedia support can be enabled with `@EnableHypermediaSupport`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
~~~

Do not blindly re-register this configuration in a Spring Boot application that already auto-configures hypermedia. When configuring manually, inspect the message converters and Jackson modules to make sure representations serialize in the right media type.

## 15. Returning RepresentationModel with ResponseEntity

A controller can return the model directly or wrap it in `ResponseEntity` when status/header control is needed.

Example creating an order and returning HTTP 201:

~~~java
import java.net.URI;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping
ResponseEntity<EntityModel<OrderDto>> create(
        @RequestBody CreateOrderRequest request) {

    Order order = orderService.create(request);
    EntityModel<OrderDto> model = assembler.toModel(order);

    URI location = model
        .getRequiredLink(IanaLinkRelations.SELF)
        .toUri();

    return ResponseEntity.created(location).body(model);
}
~~~

The `self` link inside the representation is also used as the `Location` header. This keeps the new resource's URI consistent between HTTP metadata and the hypermedia body.

If a controller only returns a single representation with the default 200 status, you can return `EntityModel` directly without wrapping it unnecessarily in `ResponseEntity`.

## 16. Testing assemblers at two levels

You can test the assembler directly to verify mapping and links:

~~~java
import java.math.BigDecimal;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.MediaTypes;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void mapsOrderAndAddsLinks() {
    Order order = new Order(
        42L,
        OrderStatus.PAID,
        new BigDecimal("1250000")
    );

    EntityModel<OrderDto> model = assembler.toModel(order);

    assertThat(model.getContent().id()).isEqualTo(42L);
    assertThat(model.getContent().status()).isEqualTo("PAID");
    assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
}
~~~

Run Spring MVC integration tests with MockMvc to verify the actual response has the expected media type and hypermedia structure:

~~~java
mockMvc.perform(
        get("/orders/42")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(42))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

For collections or pages, also verify:

- Collection relation and element count in `_embedded`.
- Collection-level `self` or `search` links.
- `page.size`, `page.number`, and `page.totalElements` metadata.
- `next` and `prev` links when corresponding pages exist.
- Current sort/filter parameters preserved in page links.

Direct unit testing of the assembler catches mapping bugs quickly. MockMvc verifies the entire pipeline across controller, assembler, message converter, and content negotiation.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Mapping entities directly across multiple controllers | Inconsistent representations | Centralize mapping in an assembler |
| Returning JPA entities without field control | Exposes internal fields or hits lazy-loading issues | Use DTOs and an assembler |
| Assembler calling repositories | Mixes mapping with data querying | Fetch data through services before assembling |
| Forgetting the self link | Clients lack a standard link to the current resource | Add links using `methodOn` or `createModelWithId` |
| Adding collection links to every item | Incorrect hypermedia relation level | Add links to `CollectionModel` |
| Using `PagedResourcesAssembler` as an item assembler | Confuses page conversion with entity conversion | Pass the item assembler as an argument to the page assembler |
| Using `SimpleRepresentationModelAssembler` with sensitive entities | May serialize unintended fields | Use a dedicated DTO |
| Using `RepresentationModelAssemblerSupport` for overly simple mappings | Adds unnecessary boilerplate | Implement the interface directly |
| Not testing media types | Models might not serialize as HAL as expected | Test `Accept` and `Content-Type` using MockMvc |
| Generating links from hardcoded routes | Controller mapping changes leave links outdated | Use `WebMvcLinkBuilder` and `methodOn` |

## 18. Workflow for integrating assemblers into Spring MVC

When building hypermedia endpoints, follow this sequence:

1. Identify the domain type and the data the API is permitted to expose.
2. Create an appropriate DTO or representation model.
3. Create an assembler implementing `RepresentationModelAssembler`.
4. Map data inside `toModel` and generate self/related links.
5. Override `toCollectionModel` if the collection needs collection-level links.
6. Register the assembler as a Spring bean and inject it into the controller.
7. Use `PagedResourcesAssembler` if the service returns a `Page`.
8. Return `EntityModel`, `CollectionModel`, `PagedModel`, or a `ResponseEntity` wrapping the model.
9. Test the assembler in isolation and HTTP responses with MockMvc.
10. Verify links, embedded relations, page metadata, and media types.

Assemblers allow Spring MVC controllers to focus on request orchestration while ensuring Spring HATEOAS representations are built consistently. When entity mapping, DTOs, and links are consolidated in a dedicated component, the API becomes easier to test, easier to reuse, and able to evolve its representation without bloating controllers.

## References

- [Spring HATEOAS Reference — Representation model assembler](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc.representation-model-assembler)
- [RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [SimpleRepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/SimpleRepresentationModelAssembler.html)
- [RepresentationModelAssemblerSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelAssemblerSupport.html)
- [PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
