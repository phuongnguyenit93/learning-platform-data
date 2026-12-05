# Separating the Assembler from the Controller

In a REST API using Spring HATEOAS, the controller should focus on receiving HTTP requests, invoking business logic, and returning responses. Converting a domain object into public data and attaching `self` links, collection links, and action links should be gathered into an assembler class. Spring HATEOAS provides `RepresentationModelAssembler` to standardize this boundary.

Without separating the assembler, a controller often calls the service, builds the DTO, constructs URIs, and decides which relations appear all at once. A controller with multiple endpoints will repeat mapping and link-building logic. When the response structure changes, you must edit multiple places and risk making endpoints return inconsistent representations.

Separating the assembler gives each component a clear responsibility: the service executes business logic and retrieves data; the assembler converts domain objects into resource representations with hypermedia links; the controller coordinates HTTP and calls the assembler. This organization matches the goal of Spring HATEOAS: exposing resources with data and navigational relations for clients to discover.

## Responsibility Boundaries

Consider an order management API. When a client calls `GET /api/orders/{id}`, the application needs to locate the order, convert it into a public DTO, and attach links such as `self`, `orders`, and `cancel` if the operation is still available.

```mermaid
flowchart LR
    A[HTTP request] --> B[OrderController]
    B --> C[OrderService]
    C --> D[Order domain]
    D --> E[OrderModelAssembler]
    E --> F[OrderDto + HATEOAS links]
    F --> G[HTTP response]
```

| Component | Responsibility | Should Not Do |
| --- | --- | --- |
| Controller | Map endpoints, read path/query/body, call the service, and return status/headers/body. | Duplicate field-mapping logic and concatenate URLs with strings. |
| Service | Enforce business rules, check state/permissions, and retrieve domain data. | Build JSON or depend on `EntityModel` when the domain does not need to know about HTTP. |
| Assembler | Convert domain objects into DTOs/resource models and add links based on representation context. | Query the database, execute business logic, or invoke controller beans. |
| DTO/resource model | Define the data and hypermedia exposed to clients. | Expose raw JPA entities and internal storage relationships. |

The assembler is a conversion layer at the API boundary. It may know about controller endpoints to build links from mappings, but it does not need to inject the controller as a Spring bean or invoke controller methods directly. `methodOn(...)` creates a method description for Spring HATEOAS to inspect the mapping; it is not an HTTP call and does not execute controller logic.

## Starting from DTOs and Resource Representations

Avoid returning JPA entities directly by default. Define the data that clients need to read. For example, an order response exposes only the ID, status, and total amount:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderDto(
        UUID id,
        String status,
        BigDecimal totalAmount
) {
}
```

`OrderDto` does not contain links. `EntityModel<OrderDto>` wraps the DTO together with the resource's links. This keeps public data separate from hypermedia metadata and allows the domain model to change without forcing the response to change along with it.

If you need a resource with a custom structure, you can define a class extending `RepresentationModel`. However, when a DTO already describes the content completely, `EntityModel<DTO>` is usually the concise and readable choice.

## Using RepresentationModelAssembler

`RepresentationModelAssembler<T, D>` is a Spring HATEOAS interface. `T` is the domain input type; `D` is the generated representation type and must extend `RepresentationModel`. The most important method is `toModel(T entity)`, which accepts one object and returns a resource model.

An assembler for orders can be written as follows:

```java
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

In this example, `Order` is the domain object; `OrderDto` is the response data; `EntityModel<OrderDto>` is the complete representation with links. `linkTo(...)` and `methodOn(...)` generate URIs from controller mappings. The `cancel` relation only appears when the order status permits cancellation. `canBeCancelled()` is an assumed application domain rule, not a Spring HATEOAS method.

The assembler does not call `OrderService` to look up the order itself. The controller or application layer provides the loaded and validated domain object. As a result, the conversion has a clear input, is easy to test, and does not trigger hidden queries while serializing the response.

## The Controller Only Coordinates Requests

Once the assembler is in place, the controller no longer needs to map individual fields or create links for each order:

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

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
        return assembler.toCollectionModel(service.findAll())
                .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @PostMapping
    ResponseEntity<EntityModel<OrderDto>> create() {
        Order created = service.create();
        EntityModel<OrderDto> resource = assembler.toModel(created);
        URI location = resource.getRequiredLink("self").toUri();

        return ResponseEntity.created(location).body(resource);
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

The controller only knows about the service and the assembler. The detail endpoint fetches the domain object and passes it to `toModel`. The collection endpoint uses `toCollectionModel`, the default method of `RepresentationModelAssembler`, to map each element to a model. The controller adds the collection's self link because it is a link for the current collection endpoint.

In the example, `create()` is abbreviated to highlight the flow; real-world applications typically accept a request DTO, validate input, pass a command to the service, and return a `201 Created` response with `Location`. The `self` link of the newly created resource can be used as the URI in the `Location` header, ensuring both body and header point to the same resource.

If you want to include the collection self link inside the assembler as well, you can override `toCollectionModel(...)`. Only do this when the assembler always knows the exact collection endpoint to represent. If the same item type is returned in multiple different collections, let the controller or a specialized assembler add links based on the collection context.

## Separating the Assembler Does Not Mean Dropping All Ties to the Controller

In the example, `OrderModelAssembler` references `OrderController.class` to use `methodOn`. This is a compile-time type dependency, not a runtime bean dependency. The assembler does not inject `OrderController`, does not call `one()` directly, and does not depend on `OrderService`.

The separation is meaningful because the controller contains no representation-building logic, and the assembler does not orchestrate HTTP requests. If you need to reduce coupling to the controller class even further, you can consider entity-based link abstractions such as `EntityLinks` or a dedicated URI service. That approach fits when the application has a uniform URI convention or wants to completely decouple mappings from the assembler; do not add extra abstractions if a `methodOn` reference is already clear enough.

Do not inject a controller into an assembler to invoke controller methods. That creates a circular dependency between controller and assembler, mixes HTTP responsibilities with representation conversion, and makes testing harder. `methodOn` is only for describing the method/mapping when building URIs.

## Placing Link Conditions in the Right Place

The assembler can decide which links to advertise based on state already present in the domain object. For example, the `cancel` link appears only for `PENDING` orders. If the decision depends on user permissions or a complex policy, compute that capability in the application/security layer and pass the result to the assembler, or inject a dedicated collaborator that evaluates action eligibility.

Avoid letting the assembler query repositories or duplicate business rules. If `toModel` has to call the database to check permissions, the assembler becomes an obscured service that can cause N+1 queries when mapping collections. The assembler's input should already contain all the data needed to build the representation.

Links are not a security mechanism. Even if a response omits the `cancel` link, the cancellation endpoint must still authenticate, authorize, and validate state on every request. State can change after the client receives a representation.

## Organizing Multiple Assemblers by Use Case

One domain object type can have multiple representations. For instance, an order list may only need ID and status, while a detail page needs total amount, shipping address, and an invoice link. You can create separate DTOs/resources such as `OrderSummaryModel` and `OrderDetailModel`, along with corresponding assemblers.

| Case | Organization |
| --- | --- |
| Same data, same set of links across multiple endpoints | Use one shared assembler. |
| List and detail have different payloads | Split DTOs and assemblers per representation. |
| Links depend on collection context | Add links in the collection controller or a specialized assembler. |
| Multiple domain types share a relation/URI convention | Consider a shared abstraction once an actual need arises. |

Do not create a single assembler with multiple boolean flags like `toModel(order, true, false, true)` to control all variants. Such parameters make response semantics hard to read and can easily produce invalid combinations. Naming assemblers by use case keeps the contract clearer.

## Testing the Assembler and Controller

Test the two layers at two different levels. Assembler unit tests focus on field mapping and link-addition rules. Controller tests via MockMvc verify wiring, status codes, media types, and the HAL JSON that clients actually receive.

Integration test example:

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
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void detailReturnsDtoAndLinksFromAssembler() throws Exception {
        mockMvc.perform(get("/api/orders/{id}",
                        "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").exists())
                .andExpect(jsonPath("$.status").exists())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.orders.href").exists());
    }
}
```

The test needs a fixture for the UUID used. When testing the assembler directly with `WebMvcLinkBuilder`, set up an appropriate mock request context for building base URIs, or use integration testing via MockMvc so Spring supplies the request context. Always clean up `RequestContextHolder` after unit tests to prevent context leaks between tests.

Additional cases worth testing:

- `toModel` accurately maps allowed public fields and does not leak internal properties.
- Each resource has a `self` link pointing to the correct ID.
- Action links appear when state and permissions allow, and are absent when disallowed.
- `toCollectionModel` produces the expected item models; the collection has a self link matching the endpoint.
- The controller returns the expected `Content-Type`, status, and `Location` when creating a resource.
- Service errors such as not found or forbidden are translated into HTTP responses per contract.

## Common Mistakes When Not Separating the Assembler

| Issue | Consequence | Solution |
| --- | --- | --- |
| Controller creates DTOs and links in multiple methods | Duplicated logic and inconsistent responses. | Move item mapping into a `RepresentationModelAssembler`. |
| Assembler injects a controller bean | Can create circular dependencies and mix responsibilities. | Use `methodOn(Controller.class)` to reference mappings. |
| Assembler queries repositories | Causes N+1 queries and makes the conversion layer hard to test. | Load data in the service first, passing a complete domain object to the assembler. |
| Assembler enforces business rules | Domain logic becomes scattered in the representation layer. | Let the service/domain decide state and action eligibility. |
| Using one DTO for every representation | Payload has extra or missing fields depending on the use case. | Create DTOs/assemblers for summary, detail, or specific use cases. |
| Testing only the mapper, not HTTP | Can miss HAL configuration, content negotiation, or controller wiring issues. | Add MockMvc contract tests. |

## Design Principles

- Use `RepresentationModelAssembler` to centralize converting domain objects into resource representations.
- Keep controllers focused on HTTP orchestration and service calls.
- Use dedicated DTOs to control public data; wrap DTOs with `EntityModel` when links are needed.
- Build URIs with `linkTo(methodOn(...))`, not manual URL concatenation.
- Do not inject or invoke controller beans from an assembler; `methodOn` only describes the mapping.
- Do not query the database or implement business logic inside an assembler.
- Split assemblers by use case when payloads or link sets differ significantly.
- Test both the mapping logic and the final HAL response.

When the assembler takes responsibility for building representations, controllers become shorter and easier to read. Mapping rules and hypermedia links are centralized, reused, and tested independently; controllers merely coordinate requests and leave business logic to services. This boundary helps the API maintain consistent responses as the number of endpoints and resource relationships grows.
