# Spring HATEOAS Learning Roadmap

Spring HATEOAS is a library that helps Spring applications build and publish hypermedia-enabled resource representations. The library provides resource models, link types, tools for building URIs from controllers, assemblers to convert data into representations, and support for formats such as HAL. When learned in the right sequence, you can progress from a simple endpoint returning JSON to an API where clients discover resources and next steps through links.

This roadmap follows one end-to-end project: an order management API. You will build representations for an order, add state-based links, expose data using HAL, and test how clients navigate. The goal is not to memorize every class in the library, but to understand which part of the problem each component solves and know how to choose them when building real APIs.

## 1. Preparing Knowledge and Environment

Before adding Spring HATEOAS, you should be familiar with the following:

- **HTTP and REST:** request methods, status codes, headers, URIs, resources, and resource representations.
- **Spring Boot and Spring MVC:** `@RestController`, `@RequestMapping`, `@GetMapping`, `@PostMapping`, `@PathVariable`, dependency injection, and how controllers return responses.
- **Java and data modeling:** classes, interfaces, generics, DTOs, collections, and separating domain models from public API data.
- **JSON and Jackson:** how Java objects are serialized into JSON, property names, and nested data structures.
- **HTTP testing:** inspecting status codes, content types, response bodies, and asserting JSON with MockMvc or an equivalent tool.

You should also understand that an API can return multiple media types. `application/json` typically represents plain data; `application/hal+json` is the HAL media type, where links are expressed according to hypermedia conventions.

### Adding the Library to a Project

If the project uses Spring Boot, you can add the HATEOAS starter and let Spring Boot's dependency management handle compatible versions:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
```

With Maven, declare the `org.springframework.boot:spring-boot-starter-hateoas` dependency in `pom.xml`. If not using Spring Boot, declare `org.springframework.hateoas:spring-hateoas` directly and ensure version compatibility with the Spring platform in use.

After adding the dependency, run the application and call an existing endpoint. Confirm the project starts cleanly before modifying response structures. In Spring Boot applications, hypermedia configuration is typically set up automatically by auto-configuration; if using manual Spring MVC configuration, learn about `@EnableHypermediaSupport` and the hypermedia type to enable.

## 2. Learn Resource Models Before Building Links

Here is the core set of data types in Spring HATEOAS:

| Type | Role | When to Use |
| --- | --- | --- |
| `RepresentationModel<T>` | Base class for representations that can carry links. | When you want a dedicated representation type and full control over data structure. |
| `EntityModel<T>` | Wraps a data object together with links. | When a resource already has its own DTO or view model. |
| `CollectionModel<T>` | Represents a collection of models, optionally with collection-level links. | When returning a list of resources. |
| `PagedModel<T>` | Represents paginated results along with page info and navigation links. | When an endpoint returns paginated data. |
| `Link` | Describes a link with a URI and a relation. | When adding `self`, `next`, or business relations. |

Do not treat these types as database entities. Domain entities describe data and business rules inside the application; representation models describe content the API exposes to clients. A DTO can be wrapped with `EntityModel` without exposing internal entity fields.

For example, an order DTO might expose only the order ID, status, and total amount:

```java
public record OrderView(UUID id, String status, BigDecimal total) {}
```

To begin, create an `EntityModel<OrderView>` from the DTO:

```java
OrderView view = new OrderView(order.getId(), order.getStatus().name(), order.getTotal());
EntityModel<OrderView> model = EntityModel.of(view);
```

At this point, the model wraps the data but has no links yet. The next step adds links so clients can discover resources.

## 3. Master Link and Relations

A hypermedia link has two essential parts:

- **Target URI (`href`):** where the client can navigate or send the next request.
- **Relation (`rel`):** the meaning of the link relative to the current resource.

`self` typically refers to the resource currently being represented. `next` and `prev` are commonly used for pagination navigation. Business relations such as `cancel`, `approve`, or `shipment` must be defined by the API team with consistent semantics.

Spring HATEOAS represents links with `Link`. You can add links to a model using `add`:

```java
model.add(Link.of("/orders/42", "self"));
model.add(Link.of("/orders/42/cancel", "cancel"));
```

This is a structural example. In Spring MVC controllers, prefer building URIs from controller mappings instead of concatenating path strings by hand. That reduces the risk of broken URIs when mappings change or parameters are added.

When using relations, distinguish between standard relations and custom ones. Spring HATEOAS provides `IanaLinkRelations` for standard relations supported by the library, such as `SELF` and `NEXT`. For custom relations, agree on names, define their meanings, and document them in the API contract. Clients need to know which relations to look for and the behavior associated with each relation.

## 4. Build URIs from Controllers with WebMvcLinkBuilder

`WebMvcLinkBuilder` provides helper methods for creating links from Spring MVC mappings. Two commonly used methods are:

- `linkTo(...)`: resolves a path from a controller or method.
- `methodOn(...)`: creates a method reference so Spring HATEOAS can infer the mapping without actually invoking the controller method.

For example, a controller has an endpoint to read an order by ID:

```java
@GetMapping("/{id}")
EntityModel<OrderView> one(@PathVariable UUID id) {
    // Fetch the order and build the representation.
}
```

A `self` link can be created like this:

```java
Link self = linkTo(methodOn(OrderController.class).one(id)).withSelfRel();
model.add(self);
```

A business link can be created with `withRel`:

```java
Link cancel = linkTo(methodOn(OrderController.class).cancel(id)).withRel("cancel");
model.add(cancel);
```

The examples above assume `id` is the value passed to the controller method. `methodOn` only helps Spring HATEOAS inspect the mapping; do not use it to execute business logic. For applications behind a reverse proxy or running under a context path, configure and test how the application resolves external request details so generated URIs match addresses reachable by clients.

Practice at this stage:

1. Build a `self` link for the order detail endpoint.
2. Build a link back to the order collection.
3. Build a link to a related resource, such as the order's customer.
4. Change a controller mapping and verify links still reflect the updated mapping.

## 5. Organize Conversions with RepresentationModelAssembler

If every controller converts entities into DTOs and adds multiple links itself, representation-building logic gets duplicated easily. `RepresentationModelAssembler<T, D>` provides an extension point to convert a domain object into a representation model. The interface includes `toModel` and supports creating collection models from multiple entities.

Example assembler for orders:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        UUID id = order.getId();
        OrderView view = new OrderView(
                id,
                order.getStatus().name(),
                order.getTotal()
        );

        EntityModel<OrderView> model = EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel"));
        }

        return model;
    }
}
```

This is an illustrative example; the `Order`, `OrderView`, `OrderController` types and the `canBeCancelled()` rule belong to the application. The assembler is responsible for creating the representation and published links. Deciding whether an order is eligible for cancellation should still come from domain or service business rules.

The controller then focuses on receiving requests, invoking the service, and returning representations:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        return assembler.toCollectionModel(service.findAll());
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return assembler.toModel(service.getRequired(id));
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

When learning assemblers, pay attention to the input and output generic types. `Order` is the domain object; `EntityModel<OrderView>` is the returned representation. This separation makes it possible to evolve the API structure with minimal impact on storage models and business logic.

## 6. Organizing Collections, Embedded Resources, and Relations

Once you can build single resources, learn how to represent collections and relationships between resources.

- Use `CollectionModel` to return a list of models. A collection can carry list-level links such as `self`, `next`, or a creation link if the API contract exposes that capability.
- Use embedded resources when clients frequently need a related object immediately within the current representation. Weigh response size and coupling between resources.
- Use links between resources when you want clients to navigate from an order to a customer, line items, or shipping details.
- Define relation names for each resource type and collection. You can use `@Relation` to customize relation names when you need control over how resource names appear in HAL.

Not every relationship in a data model should become embedded data. Base the choice on client behavior: if clients navigate independently or the data has its own lifecycle, links usually fit; if the data is small, always needed alongside the parent resource, and rarely changes independently, embedding can be more convenient.

When moving to paginated data, study `PagedModel` and its integration with Spring Data. The goal is for clients to receive current page details, total elements when available, and navigation links such as `first`, `prev`, `self`, `next`, and `last` matching the results. Do not concatenate pagination query strings manually across controllers; use a consistent pagination mechanism and test the generated links.

## 7. Exposing Representations with HAL

HAL (Hypertext Application Language) is a popular hypermedia representation format. In HAL JSON, links typically appear under `_links`, and embedded resources appear under `_embedded`. An order response might look like this:

```json
{
  "id": "42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "cancel": {
      "href": "/orders/42/cancel"
    }
  }
}
```

This is an illustrative structure. When a controller returns `EntityModel` or `CollectionModel`, Spring HATEOAS's hypermedia converter handles serialization according to the configured media type. Clients can request HAL using the `Accept: application/hal+json` header.

Verify both headers and body. Receiving valid JSON is not enough to conclude HAL works properly: confirm a HAL-compatible content type and verify links are emitted under `_links`. For collections, check both the collection relation name and embedded resources if the API uses `_embedded`.

After mastering basic HAL, you can explore further:

- **HAL-FORMS:** extends representations to describe forms and operations clients can execute.
- **Affordances:** describe interactive capabilities attached to a link, such as details for an update operation.
- **Media types and profiles:** publish representation conventions so clients understand the API's structure and semantics.

These are advanced topics. Before diving into them, make sure you thoroughly understand `Link`, relations, `EntityModel`, and basic HAL. Not every client supports HAL-FORMS or affordances; choose a format aligned with client capabilities and the contract the system needs to expose.

## 8. Integrating with Controllers and Business Workflows

A HATEOAS controller typically performs three tasks: receiving requests, calling the business layer, and returning representations. Link creation can live inside an assembler or a dedicated component so multiple endpoints share the same rules.

For state-dependent links, the workflow should look like this:

1. The controller receives a request to read a resource.
2. The service loads the resource and applies required business rules.
3. The assembler converts data into a model and adds links appropriate for the current state.
4. Spring HATEOAS serializes the model in the selected media type.
5. The client reads relations and decides the next step.

For instance, a `PENDING` order can advertise a `cancel` link; a `SHIPPED` order does not. Omitting the link signals to clients that cancellation is not currently advertised. However, the `POST /orders/{id}/cancel` endpoint must still check permissions and state when a request arrives, because state can change after the client reads a representation.

If the application uses Spring Data REST, study that integration separately after understanding how controllers and assemblers work. Spring Data REST has its own mechanism for exporting repositories and links; do not confuse it with designing custom controllers using Spring HATEOAS.

## 9. Testing Representations and Navigation

HATEOAS tests need to verify more than status codes. With Spring MVC, MockMvc can send requests and inspect responses. The example below illustrates checking the media type, `self` link, and `cancel` link:

```java
mockMvc.perform(get("/orders/{id}", id)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For an order that cannot be cancelled, verify that the `cancel` relation does not appear:

```java
mockMvc.perform(get("/orders/{id}", shippedOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

Field names and embedded structures can vary with the application's relation configuration, so write assertions based on the chosen contract. Avoid depending on link ordering in JSON.

A useful test suite should cover:

- The `self` link points to the correct resource.
- Business relations appear when conditions permit and disappear when conditions no longer hold.
- Collections have accurate navigation and pagination links.
- Responses return the right media type when clients send a matching `Accept` header.
- Action endpoints still reject unauthorized or invalid-state requests, even if a client sends a request directly without relying on links.
- A sample client can start at the root URI, read relations, and follow `href` values without constructing detail URIs manually.

For WebFlux applications, learn how to test with `WebTestClient` and the corresponding hypermedia integrations. Pick testing tools that match the project's actual web stack.

## 10. Testing API Contract Evolvability

An important goal of HATEOAS is reducing client coupling to specific URIs. To verify this goal, write a small client test: the client starts from a known entry point, reads the `orders` or `self` link, and continues following received relations. When an endpoint's target mapping changes, the client continues working as long as relations and contract semantics stay stable.

However, hypermedia does not make every change backward-compatible automatically. The following elements remain part of the contract:

- Relation names and meanings.
- Media types and representation structure.
- Field names, types, and meanings.
- How operations are invoked, preconditions, and possible error responses.

When changing an API, identify which relations, fields, and media types clients depend on. If renaming a relation, plan a transition or publish a new relation. If changing the data schema, check clients using that field. Contract tests should focus on the client's ability to discover and interpret steps correctly rather than comparing raw full JSON verbatim.

## 11. Staged Practice Project

Complete an order management API through the following stages. Each stage produces a runnable, testable outcome before moving on.

| Stage | Tasks | Expected Outcome |
| --- | --- | --- |
| 1. Setup | Add dependency, run the app, and verify hypermedia configuration. | The project starts cleanly. |
| 2. Model | Create a DTO and wrap it with `EntityModel`. | Detail endpoint returns a representation with order data. |
| 3. Links | Add `self`, collection link, and links to related resources using `WebMvcLinkBuilder`. | URIs are built from controller mappings. |
| 4. Assembler | Extract entity-to-model conversion into `RepresentationModelAssembler`. | Controller is concise and multiple endpoints share representation logic. |
| 5. State | Advertise `cancel` only when the order can be cancelled. | Links reflect business state. |
| 6. HAL | Return responses as `application/hal+json`; check `_links` and `_embedded` if present. | Clients can read HAL structure. |
| 7. Collections & Pagination | Return lists and add page navigation links. | Clients browse collections without building query strings. |
| 8. Testing | Write tests for relations, media types, state, and permissions. | Key behaviors have automated tests. |
| 9. Evolution | Change one endpoint's URI and update the sample client to follow links. | Clients continue working when relations and contract remain stable. |

Once the project is complete, try adding an approval workflow. An order can be approved when in pending-approval state; the representation advertises the `approve` relation only when appropriate. Add tests for success, invalid state, and insufficient user permissions.

## 12. Study Plan and Completion Criteria

You can split your learning into short sessions, each focusing on one capability:

1. Session 1: install the library, understand media types, and learn basic models.
2. Session 2: build `Link`, relations, and URIs with `WebMvcLinkBuilder`.
3. Session 3: build assemblers, collections, and inter-resource relationships.
4. Session 4: configure HAL, embedded resources, and pagination.
5. Session 5: integrate controllers, state-based links, and tests.
6. Session 6: test client traversal, affordances, and contract evolvability.

You have mastered the fundamentals of Spring HATEOAS when you can independently do the following:

- Explain the roles of `RepresentationModel`, `EntityModel`, `CollectionModel`, and `Link`.
- Convert a domain object into a representation without exposing internal storage structures.
- Build links from controller mappings and explain the meaning of relations.
- Organize representation-building logic using assemblers.
- Emit and read HAL responses, including links and embedded resources when needed.
- Advertise links based on business state while still protecting endpoints on the server side.
- Test media types, URIs, relations, and a client's ability to follow links.
- Assess the impact of relation, media type, and data changes on clients.

After completing these core competencies, choose an advanced area matching your project's needs: HAL-FORMS and affordances for clients requiring operation metadata; Spring Data REST integration for applications exposing repositories; or link types, URI templates, pagination, and custom relations for large APIs. Learning driven by real needs helps you master the parts of the library you actually use and maintain a roadmap applicable to production systems.
