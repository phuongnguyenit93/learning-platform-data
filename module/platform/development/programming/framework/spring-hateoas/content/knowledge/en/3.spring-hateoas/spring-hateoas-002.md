# Position in Spring

## Objectives

Spring HATEOAS is a library in the Spring ecosystem that helps applications build REST APIs following the hypermedia approach. The library provides a representation model capable of carrying links, tools to generate URIs from controller mappings, assemblers to convert domain data into representations, and integration to serialize those models into formats such as HAL.

Spring HATEOAS sits at the boundary between the HTTP handling layer and the representation received by the client. It helps the application describe resources and the next steps a client can take through links in the response. It does not replace Spring MVC, Spring Boot, the business layer, the data access layer, or Spring Security.

After this lesson, you will be able to:

- Identify the responsibilities of Spring HATEOAS in a Spring REST application.
- Distinguish Spring HATEOAS from Spring MVC, Spring Boot, and Spring Data REST.
- Organize controllers, services, assemblers, and representation models with clear responsibilities.
- Configure hypermedia support and return HAL representations from a controller.
- Test links in responses to protect the API contract.

## Where Does Spring HATEOAS Fit in Application Architecture?

A Spring REST application typically includes the following parts:

| Component | Main Responsibility |
|---|---|
| Spring Boot | Provides the application foundation, manages configuration, and auto-configures components when appropriate dependencies are present. |
| Spring MVC | Receives HTTP requests, maps URLs and methods to controllers, converts requests/responses, and manages HTTP statuses and headers. |
| Controller | Orchestrates requests, invokes use cases or services, chooses statuses, and returns results to the web layer. |
| Service / domain | Executes business rules, checks resource states, and enforces action permissions within application scope. |
| Spring Data / repository | Queries and persists data. |
| Spring HATEOAS | Represents resources, attaches link relations, builds links from mappings, and supports converting models into hypermedia representations. |
| Spring Security | Authenticates callers and enforces access control on endpoints or data. |

General processing flow:

```mermaid
flowchart TD
    A[HTTP client] --> B[Spring MVC]
    B --> C[Controller]
    C --> D[Service / domain]
    D --> E[Repository / Spring Data]
    E --> D
    D --> C
    C --> F[Spring HATEOAS assembler]
    F --> G[RepresentationModel and links]
    G --> H[HTTP message converter]
    H --> I[HAL or hypermedia representation]
    I --> A
    J[Spring Security] -. checks request .-> B
```

Spring Security controls who is allowed to call an endpoint. Spring HATEOAS helps the response indicate the links appropriate for the generated representation. Hiding a link based on state or permissions can improve the navigation experience, but it does not replace server-side authorization checks. A client can still construct a request to a known URI; the endpoint must authenticate and authorize on every call.

### Spring HATEOAS and Spring MVC

Spring MVC provides the web mechanism: `@RestController`, `@GetMapping`, `@PostMapping`, `ResponseEntity`, `HttpMessageConverter`, and request-handling components. Spring HATEOAS adds the ability to construct hypermedia content for controllers to return.

For example, a controller can return a plain DTO, in which case the response contains only data. When returning `EntityModel<OrderResponse>`, the response can include the DTO along with `_links`. With `CollectionModel` or `PagedModel`, the application can describe collections and navigation links between pages.

Spring HATEOAS leverages Spring MVC mappings to build links to handler methods. Therefore, when a path is changed in a controller annotation, links generated from the mapping continue to reflect the new path without requiring assembler code to manually concatenate URL strings.

### Spring HATEOAS and Spring Boot

Spring Boot makes integrating Spring HATEOAS into an application more convenient through starters and auto-configuration. For a Spring Boot application using Spring MVC, the commonly used dependencies are:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
```

Or with Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
```

When using Spring Boot dependency management, let the Spring Boot version's BOM manage compatible versions rather than choosing a different Spring HATEOAS version manually. The starter brings the library and required integrations onto the classpath; Boot's auto-configuration sets up hypermedia support suited to the application environment.

In a Spring Framework application without Boot, you can declare the `org.springframework.hateoas:spring-hateoas` dependency and explicitly enable hypermedia support in configuration. Example HAL configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

In a Boot application that already has auto-configuration for HATEOAS, you typically do not need to add this configuration just to enable HAL. Avoid declaring duplicate configuration if the application is already configured in the way Boot supports.

## Model Types Provided by Spring HATEOAS

Spring HATEOAS separates application data from hypermedia structure using dedicated model types:

| Type | Role |
|---|---|
| `RepresentationModel<T>` | Base class for representations that can carry a set of `Link` instances. |
| `EntityModel<T>` | Wraps a content object together with that resource's links. |
| `CollectionModel<T>` | Represents a collection of representations and collection-level links. |
| `PagedModel<T>` | Represents a collection with pagination metadata and page navigation links. |
| `Link` | Describes a link with a URI, relation (`rel`), and related link attributes. |

For example, an `EntityModel<OrderResponse>` can contain order status information and `self`, `collection`, and `cancel` links. A `CollectionModel<EntityModel<OrderResponse>>` can hold a list of orders and a link to the collection. A `PagedModel` can also carry `first`, `prev`, `self`, `next`, and `last` links depending on the current page.

Links are attached using relations. `self` is the standard relation commonly used for the resource itself; `collection` denotes the related collection; `next` and `prev` describe navigation. Applications can also use custom relations such as `cancel` or `approve`. Relation names should be stable and clearly meaningful so clients can rely on them instead of depending on fixed paths.

## Dividing Responsibilities Between Controller and Assembler

A maintainable structure is to let services handle business logic, assemblers convert domain objects into representations, and controllers handle the HTTP protocol. Assemblers should not become a place for arbitrary business logic or data querying.

The following example illustrates an assembler creating links based on controller mappings. The `Order`, `OrderService`, and `OrderResponse` types are domain/DTO components of the sample application.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        EntityModel<OrderResponse> model = EntityModel.of(OrderResponse.from(order));

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());

        model.add(linkTo(methodOn(OrderController.class)
                .findAll()).withRel(IanaLinkRelations.COLLECTION));

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId())).withRel("cancel"));
        }

        return model;
    }
}
```

`RepresentationModelAssembler` defines a consistent way to convert a domain object into a representation. `linkTo(methodOn(...))` references a controller handler method; `methodOn` creates a proxy invocation for Spring HATEOAS to determine the mapping rather than executing that controller method. `withSelfRel()` attaches the `self` relation; `withRel("cancel")` attaches a custom relation.

Adding the `cancel` link only when an order can be cancelled helps the representation reflect the resource's current state. However, `cancel` must still verify state and permissions in the service/controller when the client sends a request. A link is a navigation hint, not a pass to bypass business guards.

The controller can use the assembler as follows:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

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
    EntityModel<OrderResponse> findById(@PathVariable UUID id) {
        return assembler.toModel(orderService.findById(id));
    }

    @GetMapping
    CollectionModel<EntityModel<OrderResponse>> findAll() {
        return assembler.toCollectionModel(orderService.findAll());
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<Void> cancel(@PathVariable UUID id) {
        orderService.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

The controller does not assemble URLs manually in JSON. The assembler is responsible for attaching links; Spring HATEOAS generates URLs from mappings; Spring MVC and the HTTP message converter serialize the model into the response. This separation also makes it possible to unit-test the assembler independently and test endpoints via MockMvc.

## HAL Is a Representation Format, Not a Business Layer

Spring HATEOAS provides hypermedia models and integration with representation formats. HAL is a popular format that represents links in the `_links` property and embedded resources in `_embedded`. For HAL JSON, the commonly used media type is `application/hal+json`.

Example response for an order:

```json
{
  "id": "7f2b6c9a-1f5c-4d6d-9f10-1a2b3c4d5e6f",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/7f2b6c9a-1f5c-4d6d-9f10-1a2b3c4d5e6f"
    },
    "collection": {
      "href": "https://api.example.com/api/orders"
    },
    "cancel": {
      "href": "https://api.example.com/api/orders/7f2b6c9a-1f5c-4d6d-9f10-1a2b3c4d5e6f/cancellation"
    }
  }
}
```

The client reads the `self` relation to re-access the resource, the `collection` relation to navigate back to the list, and the `cancel` relation to know that cancellation is currently offered. Clients should look up links by relation rather than inferring URLs from IDs or concatenating path strings.

A regular `Link` indicates a URI and a relation. If the API needs to describe operations in richer detail—such as the HTTP method, input fields, or form structure—Spring HATEOAS also supports affordances. Formats such as HAL-FORMS can represent those affordances for clients. Choose a hypermedia format and configuration aligned with the contract your clients need to consume; do not assume a plain HAL link describes the full request schema.

## How Does Spring HATEOAS Differ from Spring Data REST?

The two projects are related but address different levels:

| Spring HATEOAS | Spring Data REST |
|---|---|
| Provides APIs and abstractions for the application to build hypermedia representations manually. | Automatically exposes REST resources from Spring Data repositories by convention. |
| Typically used inside controllers designed by the development team. | Focuses on exposing repositories and related resources over HTTP with appropriate configuration. |
| Allows fine-grained control over DTOs, use cases, links, and response structures. | Reduces the amount of controller boilerplate needed for repository-style CRUD cases. |
| Does not dictate the persistence model or automatically expose repositories. | Builds on Spring Data and uses Spring HATEOAS hypermedia capabilities. |

If the API has custom business workflows, multiple states, and contextual actions, controllers combined with services and assemblers usually offer clear control. If the goal is to quickly expose repositories by convention, Spring Data REST may fit. Both approaches can be combined in one system, provided endpoint boundaries and representations are designed consistently.

## Testing the Role and Presence of Hypermedia

Controller tests should verify that responses have the expected media type and contain the required link relations. Example with MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.collection.href").exists())
        .andExpect(jsonPath("$._links.cancel.href").exists());
```

You should also add a test case for an order that cannot be cancelled to verify that the `cancel` link does not appear. When clients rely on link relations, these tests protect the navigation contract when paths or controller structure change.

## Misconceptions to Avoid

- **Treating Spring HATEOAS as a replacement for Spring MVC:** Spring MVC receives and handles HTTP requests; Spring HATEOAS builds hypermedia representations to return.
- **Putting business logic in assemblers:** assemblers transform data and attach links. State transition rules, condition checks, and data persistence belong in the service/domain layer.
- **Treating links as an authorization mechanism:** the server must still authenticate and authorize when an endpoint is called, even when the client did not receive a link to that endpoint.
- **Concatenating URLs as strings:** this breaks easily when mappings change, the app runs under a context path, or a proxy is configured. Use link builders tied to Spring mappings.
- **Equating Spring HATEOAS with Spring Data REST:** one is a toolkit for building hypermedia; the other is a convention-based mechanism to expose repositories as REST resources.
- **Assuming HAL describes every detail of an operation:** a basic HAL link mainly conveys a URI and a relation. Use affordances and an affordance-capable format when clients need more information about operations or forms.

## Determining Whether Spring HATEOAS Fits

Spring HATEOAS fits when an API wants clients to discover resources and next actions through server-provided links, when URIs may evolve over the API lifecycle, or when representations need to describe collection navigation and pagination. The library is especially useful when an application wants to maintain a clean boundary between domain objects, DTOs, and HTTP representations.

If an API only needs to return simple JSON to a fixed internal client with no need for hypermedia navigation, Spring MVC and DTOs alone may suffice. When choosing HATEOAS, keep link relations stable, test the presence of critical relations, and ensure every endpoint independently enforces authentication, authorization, and business rules.
