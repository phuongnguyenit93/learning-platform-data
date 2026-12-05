# Spring MVC Integration

Spring MVC handles HTTP requests through controllers, invokes the business layer, and converts results into responses. When integrating Spring HATEOAS, controllers can return representation models such as EntityModel or CollectionModel; these models contain resource data along with hypermedia links. Spring MVC's HTTP message converters serialize the model into HAL or the configured hypermedia media type.

Proper integration keeps the controller focused on the HTTP protocol, the assembler responsible for building representations, and the service holding business rules. This lesson explains how to organize those components in an order management API, how to handle single resources and collections, how to build responses when creating resources, and how to test published links.

## 1. How Spring MVC and Spring HATEOAS Work Together

In a Spring Boot application, the commonly used dependency is:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
~~~

The starter integrates Spring HATEOAS with the Spring ecosystem. In a typical Spring Boot configuration, hypermedia and HAL support are auto-configured. If an application uses plain Spring MVC and manages configuration manually, the corresponding hypermedia support—such as HAL—must be registered using Spring HATEOAS configuration. Avoid adding manual configuration that duplicates active auto-configuration.

Typical processing flow:

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["DispatcherServlet"]
    B --> C["Spring MVC controller"]
    C --> D["Application service"]
    D --> C
    C --> E["Representation assembler"]
    E --> F["EntityModel / CollectionModel"]
    F --> G["HTTP message converter"]
    G --> H["HAL response"]
~~~

The controller receives parameters from the URL, query string, or request body via Spring MVC mechanisms. The controller calls the service to retrieve or modify data. Then, the assembler converts the business object into a representation model with links. Finally, the message converter serializes the model according to the media type requested by the client and supported by the endpoint.

Roles should be clearly defined:

| Component | Responsibility |
| --- | --- |
| Controller | Maps endpoints, reads HTTP inputs, chooses status codes, and returns representation models |
| Service | Executes business logic, validates state and permissions within application context |
| Representation assembler | Converts business objects or DTOs into hypermedia models |
| DTO | Defines the public API data, avoiding direct exposure of persistence structures |
| HTTP message converter | Serializes models into HAL or the configured format |

## 2. Preparing Data Models and DTOs

An order domain is used as an illustration. The business object holds the data managed by the service:

~~~java
import java.math.BigDecimal;

public record Order(
        Long id,
        String customerName,
        BigDecimal total,
        OrderStatus status
) {
}
~~~

Order status:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}
~~~

The API can use a dedicated DTO to decide which fields are sent to the client:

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

For creation data, a request DTO describes the input and can use Jakarta Bean Validation:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

import java.math.BigDecimal;

public record CreateOrderRequest(
        @NotBlank String customerName,
        @NotNull @Positive BigDecimal total
) {
}
~~~

The types above are illustrative models; real applications can use classes instead of records and add fields as needed by the domain. What matters is that the hypermedia representation layer is built from data chosen for the API. Avoid letting persistence entity serialization accidentally expose internal relationships, sensitive fields, or database structures.

Suppose OrderService provides the following business operations:

~~~java
import java.util.List;

public interface OrderService {
    Order getRequired(Long id);
    List<Order> findAll();
    Order create(CreateOrderRequest request);
    void cancel(Long id);
}
~~~

The service must be responsible for confirming the order exists, checking cancellation conditions, and applying changes. The presence or absence of a link in a response only helps clients discover currently available capabilities; the endpoint must still re-validate business rules when receiving a request.

## 3. Using RepresentationModelAssembler

If a controller converts each object into a DTO and attaches links on its own, representation-building logic gets duplicated across detail, list, and other endpoints. Spring HATEOAS provides RepresentationModelAssembler to consolidate conversion rules into a dedicated component.

Assembler for orders:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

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
                        .all()).withRel("orders")
        );

        if (order.status() == OrderStatus.PENDING) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.id())).withRel("cancel"));
        }

        return model;
    }
}
~~~

RepresentationModelAssembler<Order, EntityModel<OrderDto>> indicates that the assembler accepts an Order and produces an EntityModel<OrderDto>. The toModel method performs two tasks: converting business data into a DTO and attaching the necessary links.

linkTo(methodOn(OrderController.class).one(order.id())) references the controller method so Spring HATEOAS generates the URI according to its declared mapping. withSelfRel() attaches the self relation; withRel("orders") attaches the relation pointing to the collection. Building links via methods avoids repeating URL strings in the assembler while keeping controller mappings as the source of truth for paths.

The cancel link is added only when the status is PENDING. The "orders" and "cancel" relations in the example are API-defined relations; their meanings should be documented and kept stable in the contract. For public APIs requiring broad reusability, extension relations can be identified with URIs or CURIEs following the system's hypermedia conventions.

An assembler should not call repositories or execute business logic itself. It receives data already prepared by the service and converts it into a representation. Thus, business rules stay in the service, while presentation and navigation rules live in the assembler.

## 4. Integrating the Assembler into the Controller

The controller receives the assembler via dependency injection and returns hypermedia models. Example:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.net.URI;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.validation.Valid;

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
        Order order = orderService.getRequired(id);
        return assembler.toModel(order);
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderDto>> all() {
        return assembler.toCollectionModel(orderService.findAll())
                .add(linkTo(methodOn(OrderController.class)
                        .all()).withSelfRel());
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public ResponseEntity<EntityModel<OrderDto>> create(
            @Valid @RequestBody CreateOrderRequest request
    ) {
        Order created = orderService.create(request);
        EntityModel<OrderDto> body = assembler.toModel(created);

        URI location = linkTo(methodOn(OrderController.class)
                .one(created.id())).toUri();

        return ResponseEntity.created(location).body(body);
    }

    @DeleteMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable Long id) {
        orderService.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

@RestController combined with @RequestMapping defines the controller and its base path. The one and all methods advertise HAL representations; the create method accepts JSON and returns a representation of the newly created resource. The cancel method performs the cancellation operation and returns HTTP 204 No Content.

### Single Resources

one retrieves the order from the service and passes it through the assembler. The controller does not need to build hrefs manually or repeat link-creation conditions. The result is an EntityModel<OrderDto> containing order data and state-based links.

When a client sends:

~~~http
GET /api/orders/42
Accept: application/hal+json
~~~

Spring MVC selects the matching handler, calls the service, and receives the EntityModel from the controller. With HAL support configured, the message converter transforms the model into a response containing _links alongside the DTO fields. An illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
~~~

~~~json
{
  "id": 42,
  "customerName": "Nguyen An",
  "total": 1250000,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/api/orders"
    },
    "cancel": {
      "href": "https://api.example.com/api/orders/42/cancellation"
    }
  }
}
~~~

The host address in an actual response is generated based on the request, proxy configuration, and deployment environment. The example above only illustrates the structure; do not hardcode hostnames inside assemblers.

### Resource Collections

all uses toCollectionModel to convert a list of objects into a CollectionModel containing child models. Each element is processed by the same assembler, so it receives its self link and appropriate business links. A self link is added at the collection level so clients can identify the list's URI.

Do not attach links only at the collection level while omitting links on individual items if clients need to open details or perform actions on a specific resource. Conversely, do not add every business link to every item regardless of state; the assembler should reflect the actual capabilities of each resource.

### Resource Creation and the Location Response

When creating an order, the controller returns 201 Created, a Location header pointing to the newly created resource, and a body containing the hypermedia representation. linkTo(methodOn(...).one(created.id())).toUri() builds the URI from the detail endpoint mapping. Clients can use the Location header to open the resource and use the links in the body to continue navigating.

Attaching links in the body does not replace HTTP conventions. For creation operations, the status code and Location header still need to reflect the processing outcome accurately. For deletion or cancellation operations that return no body, 204 No Content is an appropriate choice when the business operation completes successfully.

## 5. Pagination When Using Spring Data

For large lists, APIs often accept Pageable to handle page, size, and sort. When integrating Spring Data Web, PagedResourcesAssembler can convert a Page<T> into a PagedModel and generate page navigation links.

Example replacing the unpaginated list endpoint:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
public PagedModel<EntityModel<OrderDto>> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler
) {
    Page<Order> page = orderService.findAll(pageable);
    return pagedAssembler.toModel(page, assembler);
}
~~~

PagedResourcesAssembler uses page information to generate metadata and links such as self, first, prev, next, and last when appropriate. RepresentationModelAssembler remains responsible for converting each Order into an EntityModel<OrderDto>. This collaboration keeps representation rules consistent between the list endpoint and the detail endpoint.

The pagination snippet assumes OrderService has a findAll(Pageable) method returning Page<Order> and the application integrates Spring Data Web. If not using Spring Data, you can build pagination models and navigation links manually based on the API contract.

## 6. Media Type Negotiation and HAL Configuration

A hypermedia model is just a Java object inside the controller. To send HAL responses, the application needs message converters and configuration supporting HAL. In Spring Boot applications using the Spring HATEOAS starter, auto-configuration usually provides the required integration.

Clients should send an Accept header to specify the desired format:

~~~http
GET /api/orders/42
Accept: application/hal+json
~~~

The server returns Content-Type: application/hal+json when the endpoint supports it and content negotiation succeeds. Setting produces = MediaTypes.HAL_JSON_VALUE on the mapping helps advertise the endpoint's response format. If the client requests a media type not supported by the endpoint, Spring MVC may return 406 Not Acceptable.

For the request body, consumes specifies the input format the endpoint accepts. For instance, create accepts application/json while its response body is HAL. These two negotiation directions are independent: the format the client sends does not have to match the format the server returns.

In a Spring MVC application not using Spring Boot auto-configuration, you must declare the corresponding hypermedia support using Spring HATEOAS configuration, such as @EnableHypermediaSupport with the HAL type. Check the Spring HATEOAS version in use and existing message converter configuration before adding new configuration.

## 7. Affordances and HTTP Operations

A link in basic HAL typically tells the client a relation and a target URI. From the href alone, a client cannot reliably infer whether an endpoint expects GET, POST, PATCH, or DELETE, nor does it know the full request body structure. Therefore, the cancel rel in the example must be interpreted according to the published API contract.

If clients need to discover how to perform operations, you can use Spring HATEOAS affordances and a format that supports describing HTTP methods and inputs, such as HAL-FORMS. During design, clearly define:

- Which action or resource a link relation denotes.
- Which HTTP methods are supported.
- Which input fields are required or optional.
- Which business conditions make the operation available.
- What success and error responses mean.

Do not treat the presence of a link as an authorization mechanism. A client can retain an old URI or send a request directly. The controller and service must still verify identity, access permissions, current state, and input validity before executing the operation.

## 8. Error Handling in a Spring MVC Application

Returning EntityModel from controllers does not alter Spring MVC's general error-handling mechanisms. You can continue using business exceptions, ResponseStatusException, or @RestControllerAdvice to map errors to appropriate HTTP statuses and bodies.

For example, when an order is not found, the service can throw an exception mapped to 404 Not Found. When an order is already paid and cannot be cancelled, the application can return 409 Conflict. When input is invalid, @Valid combined with Bean Validation lets Spring MVC reject invalid requests according to configured rules.

If the API requires error bodies in a specific format, define and test a separate error contract. Do not assume error bodies automatically have the same HAL structure as successful resource representations. Links in error responses should only be added when they serve a clear navigational purpose, such as links to support documentation or related resources.

## 9. Integration Testing with MockMvc

Controller tests should verify status codes, media types, DTO data, and hypermedia relations. Example testing the detail endpoint:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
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
    void returnsOrderWithHypermediaLinks() throws Exception {
        Order order = new Order(
                42L,
                "Nguyen An",
                BigDecimal.valueOf(1250000),
                OrderStatus.PENDING
        );
        when(orderService.getRequired(42L)).thenReturn(order);

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value(42))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.orders.href").exists())
                .andExpect(jsonPath("$._links.cancel.href").exists());
    }
}
~~~

The test snippet assumes domain types and the controller reside in a package accessible to the test. @Import brings the assembler into the test slice; OrderService is mocked to control returned data. Depending on the Spring Boot version, use the corresponding mock bean annotation from Spring Test.

The following cases should also be added:

| Case | What to Verify |
| --- | --- |
| Order exists and is PENDING | Contains self, orders, and cancel |
| Order is already PAID | Does not expose cancel link |
| Order not found | Returns specified error status, typically 404 |
| Valid order creation | Returns 201, Location header, and new representation |
| Invalid creation request | Returns validation error per contract |
| Unsupported media type requested | Returns 406 if no matching representation exists |

Beyond @WebMvcTest, integration tests with the full application context are useful to verify that HAL configuration, message converters, mappings, and services work together. For paginated endpoints, check page metadata and navigation links, especially on the first, middle, and last pages.

When writing assertions, check the rels and behaviors that clients rely on. Avoid comparing full absolute URLs because hostnames, ports, or context paths may vary across environments. If you need to verify URIs, check their structure and targets against the application's mappings.

## 10. Common Integration Mistakes

**Controller returns a plain DTO without links.** If an endpoint needs to advertise hypermedia, return EntityModel, CollectionModel, PagedModel, or an appropriate RepresentationModel type.

**Concatenating URIs as strings across multiple controllers.** Use WebMvcLinkBuilder with linkTo(methodOn(...)) to bind to controller mappings and reduce errors when paths change.

**Duplicating link-building logic across endpoints.** Move conversion logic into RepresentationModelAssembler so representations of the same resource type stay consistent.

**Exposing persistence entities directly in responses.** Use an appropriate DTO or representation model to control public data fields and avoid coupling to storage structures.

**Assuming a link grants permission to perform an operation.** Links only describe advertised navigation capabilities; the endpoint must still verify permissions and state when receiving a request.

**Failing to verify media types.** Ensure clients send an appropriate Accept header and the application has a message converter for the selected format. When HAL is expected, verify the response Content-Type as well.

**Putting business logic or data access inside assemblers.** Keep services responsible for business rules and data retrieval; assemblers only transform existing data into DTOs and links.

## 11. Takeaways

Spring MVC integrates with Spring HATEOAS by having controllers return hypermedia representation models. EntityModel fits a single resource, CollectionModel fits a collection, and PagedModel fits a paginated list. RepresentationModelAssembler centralizes logic for converting business objects into DTOs and links; WebMvcLinkBuilder constructs URIs from controller mappings.

In Spring Boot applications, the Spring HATEOAS starter typically provides HAL auto-configuration. Clients use Accept: application/hal+json to request the format, while controllers can declare produces to advertise the response format. For creation operations, return status codes and Location headers following HTTP conventions. For all operations, services and endpoints must still enforce business validation, authentication, and authorization.

A maintainable integration keeps controllers thin, services focused on business logic, assemblers focused on representations, and tests verifying both data and links. Consequently, clients can discover resources and transition states through the hypermedia contract published by the API.
