# Core Modules

## Objectives

After this lesson, you will be able to identify the main functional areas of Spring HATEOAS, understand how they work together to build hypermedia APIs, and choose the right components when building controllers, representations, links, response formats, or API navigation clients.

## 1. Viewing Spring HATEOAS as a Set of Functional Layers

Spring HATEOAS is a library that helps Spring applications build and consume hypermedia-enabled representations. When referring to "core modules" in this lesson, we mean the **functional areas of the library**. They are not separate Maven dependencies that every application must install individually.

Common functional areas include:

1. **Representation models:** modeling resource data together with hypermedia metadata.
2. **Links and link builders:** creating links to resources, operations, or next steps.
3. **Assemblers:** converting domain objects into API representations.
4. **Hypermedia formats:** serializing representations in HAL, HAL-FORMS, and other supported formats.
5. **Spring web integration:** connecting links to Spring MVC or Spring WebFlux mappings.
6. **Client navigation:** helping clients discover and follow hypermedia links.

These groups collaborate within a single request. Domain services supply data, assemblers build representations, link builders create links from controller mappings, and message converters serialize the result into the media type requested by the client.

```mermaid
flowchart TD
    A[Domain model and service] --> B[Representation assembler]
    C[Controller mappings] --> D[Link builders]
    D --> B
    B --> E[RepresentationModel]
    E --> F[Links and relations]
    E --> G[Hypermedia serializer]
    G --> H[HTTP response: HAL or other format]
    H --> I[Hypermedia client]
```

## 2. Representation Models: Modeling Returned Data

The representation model area provides class types to represent single resources and collections. Commonly used classes reside in the `org.springframework.hateoas` package.

| Type | Role | When to Use |
|---|---|---|
| `RepresentationModel<T>` | Base class capable of holding links | Building a custom API model |
| `EntityModel<T>` | Wraps a content object together with links | Returning a single resource |
| `CollectionModel<T>` | Represents a collection of models with collection-level links | Returning a list of resources |
| `PagedModel<T>` | Represents a paginated collection with page metadata | Returning paginated results |

For example, an application can use `EntityModel` to return an order:

```java
@GetMapping("/{id}")
public EntityModel<Order> getOrder(@PathVariable UUID id) {
    Order order = orderService.getRequired(id);

    return EntityModel.of(
            order,
            linkTo(methodOn(OrderController.class)
                    .getOrder(id)).withSelfRel(),
            linkTo(methodOn(OrderController.class)
                    .getOrders()).withRel("orders")
    );
}
```

The representation contains order data, a `self` link to the order itself, and an `orders` link to the list. Clients can follow these links without constructing URLs manually.

For lists, you can create a `CollectionModel`:

```java
@GetMapping
public CollectionModel<EntityModel<Order>> getOrders() {
    List<EntityModel<Order>> items = orderService.findAll()
            .stream()
            .map(order -> EntityModel.of(
                    order,
                    linkTo(methodOn(OrderController.class)
                            .getOrder(order.getId())).withSelfRel()))
            .toList();

    return CollectionModel.of(
            items,
            linkTo(methodOn(OrderController.class)
                    .getOrders()).withSelfRel()
    );
}
```

`CollectionModel` allows the API to attach collection-level links, such as a link to the current page or a related group of resources. When results are paginated, `PagedModel` adds page metadata and navigation links such as `first`, `prev`, `self`, `next`, and `last`. In Spring MVC, `PagedResourcesAssembler` can convert a Spring Data `Page<T>` into a `PagedModel` and generate the corresponding navigation metadata.

A design note: representation models form the external API contract. You do not have to return persistence entities directly. Dedicated DTOs or response models help control exposed fields and reduce coupling between the API and storage structures.

## 3. Links and Link Builders: Creating Meaningful Paths

The link area provides components to describe relationships between resources:

- `Link` holds the link target and relation.
- `LinkRelation` represents the relation name, such as `self`, `next`, or `orders`.
- Link builders construct URLs based on controller mappings, reducing hardcoded paths.

For Spring MVC, the common API is `WebMvcLinkBuilder`. The `linkTo(...)` and `methodOn(...)` methods allow referencing controller methods:

```java
Link self = linkTo(methodOn(OrderController.class)
        .getOrder(orderId))
        .withSelfRel();

Link collection = linkTo(methodOn(OrderController.class)
        .getOrders())
        .withRel("orders");
```

`methodOn` creates a proxy reference so Spring HATEOAS can inspect the method's mapping and parameters. This call does not execute controller business logic like a real HTTP request.

Use standard relations when appropriate, such as `self`, `next`, `prev`, or `first`. For custom business relations, choose clear, stable, and consistent names. Clients must know how to interpret the relations they consume; renaming a relation can break clients that depend on that name.

## 4. Assemblers: Separating Domain Objects from Representations

Assemblers are responsible for converting business objects into models exposed by the API. The commonly used interface is `RepresentationModelAssembler<T, D>`, where `T` is the source data type and `D` is the target representation type.

Example:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .getOrder(order.getId())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .getOrders()).withRel("orders")
        );
    }
}
```

The controller can use the assembler to keep HTTP handling concise:

```java
@GetMapping("/{id}")
public EntityModel<Order> getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}
```

Assemblers are useful when multiple endpoints need to build the same representation type. They centralize link creation and data-mapping rules in one place, keeping responses more consistent. For collections, the interface provides `toCollectionModel(...)` to convert multiple source objects into a `CollectionModel`.

In larger systems, you can create dedicated assemblers per resource type or per API view. Avoid putting complex business queries inside assemblers; data and business decisions should be supplied by services or dedicated components.

## 5. Hypermedia Formats: How Representations Are Sent Over HTTP

Representation models describe data and links at the Java object level. The hypermedia format determines the JSON structure or payload sent to clients. Spring HATEOAS supports several formats, commonly including:

| Format | Media Type | Characteristics |
|---|---|---|
| HAL | `application/hal+json` | Uses `_links` and `_embedded` to represent links and embedded resources |
| HAL-FORMS | `application/prs.hal-forms+json` | Extends HAL with templates describing operations and input fields |
| Collection+JSON | `application/vnd.collection+json` | Focuses on collections, items, links, and templates |
| UBER | `application/vnd.amundsen-uber+json` | Hypermedia format representing controls and data |
| ALPS | `application/alps+json` | Describes semantics and profiles of data/operations |

HAL is a popular choice when building Spring HATEOAS APIs. A simple HAL response looks like:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "orders": {
      "href": "/orders"
    }
  }
}
```

Here, `_links` holds the links. When an API embeds related resources, `_embedded` can hold representations of those resources. Exact structure depends on the model and how the serializer is configured.

Client and server must agree on the media type. Clients usually send an `Accept` header to request the desired format. The server must have a matching converter and return the corresponding `Content-Type`. Do not assume every client understands the same hypermedia format.

## 6. Integration with Spring MVC and WebFlux

Spring HATEOAS integrates with Spring's two primary web stacks:

- **Spring MVC:** uses `WebMvcLinkBuilder` to build links from MVC controller mappings.
- **Spring WebFlux:** uses `WebFluxLinkBuilder` for reactive applications, supporting link declarations suited to WebFlux controllers.

Your choice of link builder must match the application's web stack. A typical Spring MVC application uses `WebMvcLinkBuilder`; a WebFlux application should use the WebFlux API. Both ensure links follow actual mappings when controller paths or parameters change.

Spring Boot can auto-configure hypermedia components through its starter and auto-configuration mechanism. If not using Spring Boot, an application can enable hypermedia support using Spring HATEOAS configuration, such as `@EnableHypermediaSupport`, and register serialization components matching the chosen format.

## 7. Client Navigation: Discovering APIs from Links

Spring HATEOAS does not only help generate server responses. The library also provides `Traverson`, a client for navigating hypermedia APIs by relation. Instead of concatenating multiple URLs, the client starts at an entry point, follows known relations, and converts responses into target data types.

Illustrative example:

```java
Traverson traverson = new Traverson(
        URI.create("https://api.example.com"),
        MediaTypes.HAL_JSON
);

CollectionModel<EntityModel<Order>> orders = traverson
        .follow("orders")
        .toObject(new ParameterizedTypeReference<
                CollectionModel<EntityModel<Order>>>() {});
```

The exact traversal depends on the relations actually published by the API and the response types at each step. Clients still need to know the business relations they care about, but they do not have to concatenate URL segments themselves. For applications needing more complex API calls, Spring's HTTP clients can be combined with logic that reads links and relations from responses.

## 8. Declaring Dependencies

In a Spring Boot application, the simplest approach is adding the corresponding starter so Boot manages compatible versions:

**Gradle**

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
```

**Maven**

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
```

If integrating Spring HATEOAS without Spring Boot, the core library dependency is `org.springframework.hateoas:spring-hateoas`. When managing versions manually, select a version compatible with the Spring Framework and Spring Data versions in use. With Spring Boot, let Boot's dependency management choose the version rather than declaring an arbitrary Spring HATEOAS version.

## 9. Testing Coordination Across Functional Areas

API tests should verify that representations have expected data, links are generated accurately, and media types match. Example with MockMvc and HAL:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists());
```

Beyond testing individual responses, test behaviors that matter to clients:

- Key relations remain stable across implementation changes.
- Links point to active endpoints and reflect the right parameters.
- Collections and data pages have appropriate navigation links.
- The API returns the media type requested by the client.
- Changes in DTOs or serializers do not accidentally strip metadata used by clients.

To test contract evolvability, prioritize testing the relations and behaviors clients depend on rather than locking down every JSON detail that carries no public contract meaning. You can reorganize controllers or services without affecting clients as long as representations continue to publish the committed relations and semantics.

## 10. Choosing the Right Component for Each Need

| Need | Component to Consider |
|---|---|
| Return a single resource with links | `EntityModel<T>` |
| Return a collection | `CollectionModel<T>` |
| Return paginated results | `PagedModel<T>` and `PagedResourcesAssembler` |
| Build URLs from MVC controllers | `WebMvcLinkBuilder` |
| Build URLs from WebFlux controllers | `WebFluxLinkBuilder` |
| Map domain objects to representations | `RepresentationModelAssembler` |
| Serialize responses as HAL | HAL media type and hypermedia message converters |
| Navigate an API from the client side | `Traverson` |

When designing, start from the contract clients need to consume: which resources are returned, which relations enable navigation, which formats are supported, and which data fields are exposed. Then choose the appropriate representation model, assembler, link builder, and media type. This approach keeps boundaries clear across functional layers and makes them easier to test.

## Conclusion

Spring HATEOAS consists of complementary functional areas: representation models hold resource structure, links and link builders describe navigation relations, assemblers transform business data into representations, hypermedia formats determine how representations appear over HTTP, and MVC/WebFlux integration along with Traverson support both servers and clients. Understanding each area's role helps organize APIs cleanly, reduce hardcoded URLs, and keep hypermedia contracts stable as implementations evolve.
