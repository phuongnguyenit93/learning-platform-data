# Creating Resource DTOs

In a REST API project with Spring HATEOAS, business data and the representation sent to clients need to be clearly organized. A JPA entity typically contains persistence state, internal relationships, and data used for business processing. Returning an entity directly accidentally exposes storage structure and couples the HTTP contract to the application's internal model.

In this hands-on exercise, you will create a DTO representing an order resource, map data from the domain object to the DTO, and wrap the DTO with **EntityModel** to add hypermedia links. You will then build a collection representation using **CollectionModel**, expose endpoints through a controller, and inspect the HAL JSON that clients actually receive.

The result is a resource with controlled public data, a **self** relation to access itself, and a **collection** relation to return to the order list. Elements in the collection are placed under the **orders** relation, helping clients understand the semantics of embedded resources.

## Practice Objectives

After completing this lesson, you will be able to:

- Distinguish between domain entities, request DTOs, and resource DTOs.
- Create resource DTOs containing only the data that should be exposed via the API.
- Convert domain objects to DTOs without returning entities directly.
- Use EntityModel to combine a DTO with links.
- Use CollectionModel to represent a list of resources.
- Use RepresentationModelAssembler to centralize conversion and link-building logic.
- Declare item relations and collection relations with @Relation.
- Integrate the assembler into a Spring MVC controller.
- Verify HAL responses using MockMvc.
- Evaluate DTOs and links against the criteria of a public API contract.

## Problem Statement

You are building an order management API. The domain model may contain many attributes for business logic and persistence, but clients only need a subset of the data:

| Domain attribute | Expose? | Reason |
|---|---|---|
| Order ID | Yes | Identifies the order |
| Order number | Yes | Display and lookup |
| Status | Yes | Indicates processing progress |
| Total amount | Yes | Required business information |
| Creation timestamp | Yes | Displays history |
| Internal notes | No | Operations-only |
| Persistence flags or internal version | No | Storage details |
| Credentials or confidential data | No | Not part of the public contract |

The API needs to provide:

~~~text
GET /api/orders
GET /api/orders/{id}
~~~

The detail endpoint returns a single order resource. The list endpoint returns a collection with embedded order resources. Both use HAL so clients can navigate via links.

## Project Setup

Create a Spring Boot application with Spring MVC and Spring HATEOAS. With the Spring Framework 7 and Spring HATEOAS 3.x stack, use Spring Boot 4 dependency management; the main dependencies are typically:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webmvc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-hateoas</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Let Spring Boot dependency management or the parent POM manage dependency versions; do not manually upgrade Spring HATEOAS outside the compatible release train. If the project uses Spring Boot 3 and Spring HATEOAS 2.x, the corresponding Web MVC starter is spring-boot-starter-web. Keep Spring Boot, Spring Framework, and Spring HATEOAS within a compatible version set.

The examples use Java 17 or higher to declare DTOs as records. If the project uses an older Java version or needs mutable DTO classes, you can replace records with classes having constructors and getters.

A suggested package structure:

~~~text
com.example.orders
├── domain
│   └── Order.java
├── application
│   └── OrderService.java
└── web
    ├── OrderController.java
    ├── OrderResourceDto.java
    └── OrderModelAssembler.java
~~~

DTOs belong to the web/API layer because they describe the data exposed to clients. The domain model and application service remain responsible for business logic.

## Step 1: Create a Minimal Domain Model

In a real project, Order could be a JPA entity or an aggregate root. To stay focused on resource DTOs, the example below uses a simple domain record:

~~~java
package com.example.orders.domain;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record Order(
    UUID id,
    String orderNumber,
    String status,
    BigDecimal total,
    Instant createdAt,
    String internalNote
) {
}
~~~

internalNote is internal data and should not appear in the API. When using JPA entities, persistence properties such as lazy relationships, internal audit fields, or optimistic lock versions should also not automatically become JSON simply because the entity has getters.

Declare an application service returning domain objects:

~~~java
package com.example.orders.application;

import java.util.List;
import java.util.UUID;

import com.example.orders.domain.Order;

public interface OrderService {

    Order findById(UUID id);

    List<Order> findAll();
}
~~~

The service and repository implementations can use a database, an in-memory store, or fixtures. In this lesson, assume the service can already look up a single order and return a list of orders.

## Step 2: Create the Resource DTO

Create OrderResourceDto in the web package:

~~~java
package com.example.orders.web;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

import com.example.orders.domain.Order;

@Relation(
    itemRelation = "order",
    collectionRelation = "orders"
)
public record OrderResourceDto(
    UUID id,
    String orderNumber,
    String status,
    BigDecimal total,
    Instant createdAt
) {

    public static OrderResourceDto from(Order order) {
        return new OrderResourceDto(
            order.id(),
            order.orderNumber(),
            order.status(),
            order.total(),
            order.createdAt()
        );
    }
}
~~~

This is the DTO for responses. The from() method copies data from the domain model into the public structure. internalNote is not copied, so it cannot accidentally be serialized outward through this DTO.

### Why doesn't the DTO contain links as fields?

Do not add fields such as selfUrl, customerUrl, or cancelUrl. Those fields mix business data with navigation metadata. Spring HATEOAS already provides EntityModel and RepresentationModel to represent links separately. Keeping the DTO focused on data helps:

- Separate the data contract from navigation mechanics.
- Change URIs without changing the DTO structure.
- Reuse the DTO across multiple representations or media types.
- Easily audit exposed data and mappings.

### Role of @Relation

@Relation defines relation names for items and collections when Spring HATEOAS serializes resources. In the example:

- itemRelation = "order" describes a single order item.
- collectionRelation = "orders" describes a collection of orders.

When serializing CollectionModel<EntityModel<OrderResourceDto>> to HAL, the collection relation can be used as the key under _embedded:

~~~json
{
  "_embedded": {
    "orders": []
  }
}
~~~

Relation names are part of the contract clients rely on. Changing from orders to another name should be treated as a contract change and evaluated for client impact.

## Step 3: Create an Assembler for the Resource

The assembler is responsible for converting a domain object into a resource representation. Create OrderModelAssembler:

~~~java
package com.example.orders.web;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import com.example.orders.domain.Order;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<
            Order,
            EntityModel<OrderResourceDto>
        > {

    @Override
    public EntityModel<OrderResourceDto> toModel(Order order) {
        OrderResourceDto dto = OrderResourceDto.from(order);

        return EntityModel.of(
            dto,
            linkTo(methodOn(OrderController.class).one(order.id()))
                .withSelfRel(),
            linkTo(methodOn(OrderController.class).all())
                .withRel(IanaLinkRelations.COLLECTION)
        );
    }
}
~~~

RepresentationModelAssembler takes an Order domain object and returns an EntityModel<OrderResourceDto>. Conversion and link creation live in one place, keeping the controller from manually mapping every field or repeating URI construction.

Two links are exposed:

| Relation | Target | Meaning |
|---|---|---|
| self | Detail endpoint of the current order | Client accesses the resource again |
| collection | Orders list endpoint | Client navigates back to the collection |

linkTo(methodOn(...)) builds links based on controller mappings. If a route changes while method mappings and semantics remain, the assembler automatically produces hrefs matching the new mapping.

Do not manually concatenate strings like "/api/orders/" + order.id() in the assembler. Doing so reintroduces route coupling into application logic and defeats the benefit of the link builder.

### toCollectionModel()

RepresentationModelAssembler also provides toCollectionModel(). This method calls toModel() for each domain object and returns a CollectionModel:

~~~java
CollectionModel<EntityModel<OrderResourceDto>> collection =
    assembler.toCollectionModel(orders);
~~~

As a result, each order in the collection has its own DTO and links. The controller only needs to add a self link for the collection.

## Step 4: Create the Controller

Create OrderController:

~~~java
package com.example.orders.web;

import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.mvc.WebMvcLinkBuilder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.orders.application.OrderService;
import com.example.orders.domain.Order;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orders;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orders,
            OrderModelAssembler assembler) {
        this.orders = orders;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderResourceDto> one(
            @PathVariable("id") UUID id) {
        Order order = orders.findById(id);
        return assembler.toModel(order);
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderResourceDto>> all() {
        return assembler.toCollectionModel(orders.findAll())
            .add(
                WebMvcLinkBuilder.linkTo(
                    WebMvcLinkBuilder.methodOn(OrderController.class)
                        .all())
                    .withSelfRel()
            );
    }
}
~~~

The controller returns Spring HATEOAS models instead of returning DTOs or entities directly:

- EntityModel<OrderResourceDto> for a single resource.
- CollectionModel<EntityModel<OrderResourceDto>> for a collection resource.

Spring MVC uses a hypermedia message converter to serialize models according to the media type requested by the client. When using Spring Boot with the HATEOAS starter, auto-configuration normally provides HAL support. If the application customizes message converters or does not use Boot auto-configuration, register appropriate hypermedia support.

## Step 5: Inspect the HAL Representation

Call the detail endpoint:

~~~http
GET /api/orders/6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16
Accept: application/hal+json
~~~

The response has a structure like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
~~~

~~~json
{
  "id": "6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16",
  "orderNumber": "ORD-2026-0042",
  "status": "SUBMITTED",
  "total": 1250000.00,
  "createdAt": "2026-11-20T08:30:00Z",
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders/6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16"
    },
    "collection": {
      "href": "http://localhost:8080/api/orders"
    }
  }
}
~~~

The collection response may look like:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16",
        "orderNumber": "ORD-2026-0042",
        "status": "SUBMITTED",
        "total": 1250000.00,
        "createdAt": "2026-11-20T08:30:00Z",
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/orders/6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16"
          },
          "collection": {
            "href": "http://localhost:8080/api/orders"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders"
    }
  }
}
~~~

The host in the example is an illustrative local host. When running behind a reverse proxy, the scheme, host, and prefix may differ based on forwarded headers configuration. Clients should read hrefs from responses rather than assembling URIs from examples.

Verify the following points:

- The internalNote field does not appear.
- A single resource has self and collection links.
- The collection has _embedded.orders.
- Each embedded order has a self link.
- The collection has a self link.
- Content-Type is application/hal+json.

## Step 6: Test the Resource DTO and HAL Representation

Testing DTO mapping separately verifies that public fields are selected correctly. Example:

~~~java
package com.example.orders.web;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.junit.jupiter.api.Test;

import com.example.orders.domain.Order;

class OrderResourceDtoTest {

    @Test
    void mapsOnlyPublicOrderFields() {
        Order order = new Order(
            UUID.fromString("6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16"),
            "ORD-2026-0042",
            "SUBMITTED",
            new BigDecimal("1250000.00"),
            Instant.parse("2026-11-20T08:30:00Z"),
            "Internal note"
        );

        OrderResourceDto dto = OrderResourceDto.from(order);

        assertThat(dto.orderNumber()).isEqualTo("ORD-2026-0042");
        assertThat(dto.status()).isEqualTo("SUBMITTED");
        assertThat(dto.total()).isEqualByComparingTo("1250000.00");
    }
}
~~~

This unit test verifies mapping from domain to DTO. It does not check serializers, media types, or links, so MVC tests are also needed.

### MVC Test for the Detail Endpoint

Example using @WebMvcTest and @MockitoBean to mock the service while running the controller and MVC message converters:

~~~java
package com.example.orders.web;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import com.example.orders.application.OrderService;
import com.example.orders.domain.Order;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerRepresentationTest {

    private static final UUID ORDER_ID =
        UUID.fromString("6d2d1d4d-ec8d-4ed7-b8f8-8f42f43d9b16");

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orders;

    @Test
    void returnsHalOrderResourceWithLinks() throws Exception {
        Order order = new Order(
            ORDER_ID,
            "ORD-2026-0042",
            "SUBMITTED",
            new BigDecimal("1250000.00"),
            Instant.parse("2026-11-20T08:30:00Z"),
            "Internal note"
        );

        given(orders.findById(ORDER_ID)).willReturn(order);

        mockMvc.perform(get("/api/orders/{id}", ORDER_ID)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.orderNumber")
                .value("ORD-2026-0042"))
            .andExpect(jsonPath("$.status").value("SUBMITTED"))
            .andExpect(jsonPath("$.internalNote").doesNotExist())
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/api/orders/" + ORDER_ID)))
            .andExpect(jsonPath("$._links.collection.href")
                .exists());
    }
}
~~~

@MockitoBean is available in modern Spring Test. If the project uses an older Spring Framework line, use the corresponding mock bean mechanism for that Spring Boot version. @WebMvcTest needs the appropriate HATEOAS configuration loaded; if the project's test slice does not auto-configure HAL converters, import the hypermedia configuration used by the application.

### MVC Test for the Collection

Add a test verifying the embedded relation:

~~~java
@Test
void returnsOrdersInsideEmbeddedCollection() throws Exception {
    Order order = new Order(
        ORDER_ID,
        "ORD-2026-0042",
        "SUBMITTED",
        new BigDecimal("1250000.00"),
        Instant.parse("2026-11-20T08:30:00Z"),
        "Internal note"
    );

    given(orders.findAll()).willReturn(List.of(order));

    mockMvc.perform(get("/api/orders")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._embedded.orders[0].orderNumber")
            .value("ORD-2026-0042"))
        .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
            .exists());
}
~~~

This is an additional method for the OrderControllerRepresentationTest class above. The imports, mockMvc, orders, and ORDER_ID are already declared in that class; List must also be imported at the top of the test class. If splitting the method into a separate test class, redeclare the required fixtures and mock beans.

## Step 7: Review the DTO Contract

Before finishing, review the DTO as part of the public contract. Answer:

1. Is each field truly necessary for clients?
2. Has any internal field or sensitive data been placed into the DTO?
3. Are field names stable and meaningful to clients?
4. Can data types be serialized consistently?
5. Do timestamps have explicit timezones?
6. Is currency described alongside monetary values, or does the API need a currency code?
7. Are links built from mappings rather than string concatenation?
8. Does the collection relation have a clear name?
9. Can clients navigate without guessing URIs?

If the API supports multiple currencies, the DTO should include a currency field rather than letting clients guess from locale or configuration. If status is an enum, consider serializing with a stable API code instead of relying on internal enum names that may change.

### Resource DTO vs. Request DTO

Do not use the same DTO for all data directions. For example:

~~~java
import java.util.List;
import java.util.UUID;

public record CreateOrderRequest(
    String customerReference,
    List<CreateOrderLineRequest> lines
) {
}

public record CreateOrderLineRequest(
    UUID productId,
    int quantity
) {
}
~~~

CreateOrderRequest describes the data a client sends to create an order. OrderResourceDto describes the data the server exposes after the order is created. The two contracts can differ:

- The request does not need server-managed id, createdAt, or status.
- The response can expose id, status, total, and navigation links.
- The request should not allow clients to submit internal fields or arbitrary statuses.
- The response should not let clients overwrite read-only data.

Separating request DTOs and resource DTOs helps control validation, mass assignment, and independent API evolution.

## Step 8: Extend the Resource Based on State

After completing the basic resource, you can extend the assembler to expose links only when an action is available. For example, only add the cancel relation when the order is in a state that allows cancellation:

~~~java
@Override
public EntityModel<OrderResourceDto> toModel(Order order) {
    EntityModel<OrderResourceDto> model = EntityModel.of(
        OrderResourceDto.from(order),
        linkTo(methodOn(OrderController.class).one(order.id()))
            .withSelfRel(),
        linkTo(methodOn(OrderController.class).all())
            .withRel(IanaLinkRelations.COLLECTION)
    );

    if ("SUBMITTED".equals(order.status())) {
        model.add(
            linkTo(methodOn(OrderController.class).cancel(order.id()))
                .withRel("cancel")
        );
    }

    return model;
}
~~~

This is an optional extension. To use it, the controller needs a cancel(UUID id) method with an appropriate mapping and the service must enforce business rules. Do not add an action link simply because the UI wants to display a button; the server must decide capability based on state and policy.

Links do not replace authorization. The cancel endpoint must still authenticate permissions and verify state when receiving a request, because the resource may have changed after the representation was generated.

## Expected Outcomes

Upon completing the mandatory part, the project has:

- An Order domain model.
- An OrderResourceDto containing only public fields.
- An assembler converting Order into EntityModel<OrderResourceDto>.
- A controller returning single-resource and collection responses.
- HAL responses with self, collection, and embedded orders relations.
- Unit tests for DTO mapping.
- MVC tests verifying media types, fields, and links.

You can self-evaluate using the table:

| Criterion | Achieved when |
|---|---|
| Domain and DTO separation | Controller does not return entities directly |
| Field selection | Does not expose internalNote or persistence details |
| Item relation | An order has item semantics order |
| Collection relation | List is embedded under orders |
| Self link | Each order points to its own URI |
| Collection link | Clients have a navigation link back to the collection |
| Controller | Returns EntityModel/CollectionModel |
| Serialization | HAL media type and JSON structure are valid |
| Tests | Verify both DTO mapping and HTTP representation |

## Extension Exercises

1. Add a customer relation to the customer resource and verify the href is generated from the controller mapping.
2. Add currency to the DTO and update tests.
3. Replace the status string with a dedicated API enum, independent of persistence enums.
4. Create a POST endpoint accepting CreateOrderRequest and returning 201 Created with the resource DTO and a Location header taken from the self link.
5. Add a conditional cancel relation based on state, then test both when the link appears and when it is absent.
6. Try changing the mapping from /api/orders to /commerce/orders; verify the assembler generates links using the new mapping and tests do not hardcode the old route.

## Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Returning JPA entities directly | Exposes persistence details and internal relationships | Map to a resource DTO |
| Using DTOs to hold selfUrl and cancelUrl | Mixes business data with hypermedia metadata | Wrap the DTO with EntityModel |
| Using request DTOs as response DTOs | Clients could write server-managed fields or response fields could be missing | Separate request DTOs and resource DTOs |
| Mapping all entity fields to the DTO | May expose internal notes or sensitive data | Explicitly select public fields |
| Building links by string concatenation | Couples to routes and risks malformed URIs | Use linkTo(methodOn(...)) |
| Repeating mapping and links in controllers | Hard to reuse and prone to inconsistency | Move into RepresentationModelAssembler |
| Forgetting @Relation for collections | Embedded relations may get unintended inferred names | Declare item and collection relations explicitly |
| Testing only the DTO | Misses HAL serializer or content negotiation bugs | Add MockMvc tests |
| Testing only status 200 | Links and payloads can be wrong while tests still pass | Assert media type, fields, and relations |
| Treating links as access control | Direct requests can bypass policy if endpoint is unprotected | Enforce authorization at the endpoint |

## Key Takeaways

A resource DTO holds the public data the API intends to expose; EntityModel combines that data with hypermedia links. Map domain objects to DTOs in an assembler, explicitly select public fields, and keep navigation metadata on EntityModel instead of embedding URLs in DTOs. Use @Relation to establish stable item and collection names, use link builders to construct hrefs from controller mappings, and verify HAL responses with MockMvc. Doing so gives resources clear data structure while allowing clients to navigate by relations without guessing routes.

## References

- [Spring HATEOAS – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS – RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring HATEOAS – EntityModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [Spring HATEOAS – Relation annotation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html)
- [Spring HATEOAS – WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Spring Framework – MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
