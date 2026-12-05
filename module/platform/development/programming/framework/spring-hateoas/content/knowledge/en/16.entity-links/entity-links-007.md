# Mapping entities to endpoints

In Spring HATEOAS, **EntityLinks** is an abstraction that builds links to a resource type's endpoints based on controller mappings. Instead of manually concatenating URL strings for each entity, an application declares which controller provides that resource and then uses EntityLinks to create links to the collection or a specific item.

For example, a controller managing orders is mapped to the `Order` domain type and exposes `/orders` and `/orders/{id}` endpoints. When an assembler needs to build a self link for an order, it can ask EntityLinks to create a link to the `Order` item with the matching ID. If the controller path changes, the mapping-based link builder follows the new structure.

EntityLinks only maps resource types to endpoints. It does not query databases, load entities, or decide access permissions. The application remains responsible for fetching data, checking permissions, and choosing links appropriate to business state.

After this lesson, you will be able to:

- Explain EntityLinks and its role in Spring HATEOAS.
- Map an entity type to a controller using @ExposesResourceFor.
- Create links to collections and items using EntityLinks.
- Integrate EntityLinks into RepresentationModelAssembler and controllers.
- Distinguish the entity type used to look up endpoints from the DTO used as response content.
- Test mappings, URIs, and relations serialized in HAL JSON.

## Why map entities to endpoints?

An application may have multiple resource types such as Order, Customer, Product, and Invoice. Each type has its own controller and URIs:

| Resource type | Collection endpoint | Item endpoint |
| --- | --- | --- |
| Order | /orders | /orders/{id} |
| Customer | /customers | /customers/{id} |
| Product | /products | /products/{id} |
| Invoice | /invoices | /invoices/{id} |

If an assembler constructs URIs by string concatenation, path rules get duplicated:

~~~java
String href = "/orders/" + order.id();
~~~

This ties the assembler to a specific URL structure. When a controller changes its base path, adds a context path, or adjusts routing, handwritten URL strings can become inaccurate.

Spring HATEOAS provides ways to build links from controller mappings. EntityLinks elevates that approach to the resource-type level: the caller states that it wants a link to Order or Customer, and the implementation looks up the declared mapping for that resource type.

## What is EntityLinks?

EntityLinks is an interface in Spring HATEOAS that provides methods for creating links to resources exposed by controllers. Two common needs are:

- A link to the collection of a resource type, such as /orders.
- A link to a specific item, such as /orders/42.

In MVC, the controller-mapping implementation can identify endpoints via the @ExposesResourceFor annotation. When a controller declares that it handles Order, EntityLinks can use that metadata to construct collection and item URIs.

EntityLinks is useful in assemblers, representation factories, or other components that need to create links without directly depending on a specific controller.

### EntityLinks is not ORM mapping

The name EntityLinks might make readers think of entity relationships in JPA. That is not what it does:

- EntityLinks maps Java resource types to HTTP endpoints.
- JPA mapping maps entities to database tables, columns, and relationships.
- EntityLinks does not load entities, invoke repositories, or check whether an entity exists.
- EntityLinks does not authenticate or authorize requests.

For example, requesting a link to Order ID 42 merely builds a URI from the mapping. If order 42 does not exist, the link can still be created; the endpoint handling the request is where 404 Not Found is returned.

## Declaring a controller with @ExposesResourceFor

The @ExposesResourceFor annotation declares the resource type provided by a controller. It is typically placed on the controller:

~~~java
import org.springframework.hateoas.server.core.ExposesResourceFor;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
@ExposesResourceFor(Order.class)
class OrderController {
    // Endpoints for the Order resource
}
~~~

Here:

- @RequestMapping("/orders") declares the controller's base path.
- @ExposesResourceFor(Order.class) states that this controller exposes resources of type Order.
- Endpoint methods inside the controller define how the collection and individual items are accessed.

EntityLinks can use this metadata to associate Order.class with the corresponding controller. When creating an item link, the caller supplies an ID; when creating a collection link, the caller supplies the resource type.

With the ControllerEntityLinks implementation, the standard mapping convention consists of three parts:

1. Class-level annotation @ExposesResourceFor(Order.class) declaring the resource type.
2. Class-level mapping, such as /orders, representing the collection resource.
3. A method-level mapping appending a path segment containing the identifier, such as /{id}, representing the item resource.

EntityLinks does not guess every arbitrary URI structure. If a controller does not follow a mapping convention supported by the implementation, use an appropriate LinkBuilder or provide your own EntityLinks implementation.

### A more complete controller

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.core.ExposesResourceFor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
@ExposesResourceFor(Order.class)
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderResponse>> all() {
        return assembler.toCollectionModel(orderService.findAll());
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> one(@PathVariable Long id) {
        Order order = orderService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return assembler.toModel(order);
    }
}
~~~

The illustrative snippet assumes OrderService.findAll() returns an Iterable<Order>, findById() returns Optional<Order>, and the types Order, OrderResponse, and OrderModelAssembler are already declared. The controller routes requests and invokes the service; the assembler converts domain data into representations with links.

## Creating links to collections and items

Once the controller declares its resource type, you can inject EntityLinks into components that need to build links:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

@Component
class OrderLinkFactory {

    private final EntityLinks entityLinks;

    OrderLinkFactory(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    Link collectionLink() {
        return entityLinks.linkToCollectionResource(Order.class)
            .withRel("orders");
    }

    Link itemLink(Long id) {
        return entityLinks.linkToItemResource(Order.class, id);
    }
}
~~~

The two calls serve different purposes:

- linkToCollectionResource(Order.class) creates a Link to the collection endpoint of type Order.
- linkToItemResource(Order.class, id) creates a Link to the item endpoint with the specific identifier filled in.

Both methods starting with linkTo return a complete Link. By default, the ControllerEntityLinks implementation uses the self relation for these links. You can override the collection link's relation with withRel("orders") as shown in the example. For the item link, the self relation is already attached.

If you need to customize the URI before creating a Link, use methods starting with linkFor. For example, linkFor(Order.class) returns a LinkBuilder for the collection, and linkForItemResource(Order.class, id) returns a LinkBuilder for the item. You can then append path segments or parameters before calling withRel(...) or withSelfRel().

Relation names should reflect API semantics. If a collection relation is used in many places, standardize the name and keep semantics stable so clients can rely on relations rather than URLs.

### Creating links from an entity instance and TypedEntityLinks

EntityLinks has overloads that accept an entity along with an identifier extraction function. This is useful when you do not want to repeat ID getter calls:

~~~java
Link self = entityLinks.linkToItemResource(order, Order::id);
~~~

If the same entity type is used in many places, you can configure the extractor once using TypedEntityLinks:

~~~java
import org.springframework.hateoas.server.TypedEntityLinks;

TypedEntityLinks<Order> orderLinks = entityLinks.forType(Order::id);

Link self = orderLinks.linkToItemResource(order);
~~~

TypedEntityLinks retains how to extract the ID and lets you build links from an instance. Regardless of which overload is used, the resource type must match the type declared on the controller via @ExposesResourceFor. If the controller exposes Order.class but a caller requests Product.class, EntityLinks cannot use the Order mapping to build links for Product.

## Using EntityLinks in RepresentationModelAssembler

An assembler is the right place to convert domain objects into representations and attach links. EntityLinks keeps the assembler from needing to import controllers or know concrete paths.

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    private final EntityLinks entityLinks;

    OrderModelAssembler(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse content = new OrderResponse(
            order.id(), order.description(), order.status());

        Link self = entityLinks
            .linkToItemResource(Order.class, order.id());

        Link collection = entityLinks
            .linkToCollectionResource(Order.class)
            .withRel("orders");

        return EntityModel.of(content, self, collection);
    }
}
~~~

In this example, Order is the domain type mapped to the controller; OrderResponse is the DTO used as public content. These two types can be different. EntityLinks needs Order.class to look up the controller, while EntityModel<OrderResponse> holds the DTO the API wants to return.

Such separation allows changing storage schemas or internal entities without forcing changes to public representations. The assembler is where domain models are transformed into DTOs and the corresponding links are attached.

### Adding links based on business state

An assembler can also advertise action links conditionally based on state:

~~~java
@Override
public EntityModel<OrderResponse> toModel(Order order) {
    OrderResponse content = new OrderResponse(
        order.id(), order.description(), order.status());

    EntityModel<OrderResponse> model = EntityModel.of(content,
        entityLinks.linkToItemResource(Order.class, order.id()),
        entityLinks.linkToCollectionResource(Order.class).withRel("orders"));

    if (order.status() == OrderStatus.PENDING_PAYMENT) {
        model.add(paymentLinks.linkToPayment(order.id()).withRel("payment"));
    }

    return model;
}
~~~

This example assumes PaymentLinkFactory is responsible for creating links to the payment resource. EntityLinks is used to map Order; the payment link may belong to another resource type or controller. Only publish links when the action is valid for the current business state and user permissions.

The absence of a link is not an authorization mechanism. The server must re-check permissions and state when a client sends a request.

## EntityLinks with DTOs and projections

In real-world APIs, you should not return JPA entities directly by default. You can use DTOs or projections as content to control exposed data:

~~~java
public record OrderResponse(
    Long id,
    String description,
    String status
) {}
~~~

The assembler can still use Order.class to look up endpoints:

~~~java
EntityModel<OrderResponse> model = EntityModel.of(
    orderResponse,
    entityLinks.linkToItemResource(Order.class, orderResponse.id()));
~~~

The key point is that the class passed to EntityLinks must be the resource type exposed by the controller. It does not have to be the class of the content inside EntityModel. If the controller uses @ExposesResourceFor(Order.class), pass Order.class even when the response contains OrderResponse.

## EntityLinks and custom mappings

EntityLinks relies on controller metadata to locate endpoints. Mappings can include base paths, path variables, and endpoint structures. For example:

~~~java
@RestController
@RequestMapping("/catalog/orders")
@ExposesResourceFor(Order.class)
class OrderController {

    @GetMapping
    CollectionModel<?> all() {
        // ...
    }

    @GetMapping("/{orderId}")
    EntityModel<?> one(@PathVariable("orderId") Long id) {
        // ...
    }
}
~~~

When the controller uses base path /catalog/orders and item variable orderId, EntityLinks uses the declared mapping to build links. Callers still pass Order.class and the ID; callers do not need to know that the path variable is named orderId.

If a controller has complex mappings, multiple base paths, or collection endpoints depending on extra parameters, verify the actual generated links. EntityLinks can only derive routes supported by mappings and metadata. For special URIs that cannot be expressed with this abstraction, use WebMvcLinkBuilder or UriComponentsBuilder as appropriate.

### Multiple controllers exposing the same entity type

A resource type should have a clear mapping so EntityLinks can locate endpoints consistently. If multiple controllers declare @ExposesResourceFor for the same entity type, controller selection can become ambiguous or depend on implementation/configuration details. Avoid unintended duplicate exposures.

If an API has multiple entry points for the same resource type, designate a canonical controller or route for EntityLinks; alternative routes can be advertised separately with dedicated link relations.

## Configuration and dependencies

In a Spring Boot application, add the Spring HATEOAS starter matching your Spring Boot version:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
~~~

The starter integrates Spring HATEOAS components into the Spring Boot ecosystem. With Spring MVC, EntityLinks is provided when hypermedia configuration is enabled with @EnableHypermediaSupport. Explicit configuration example:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = { HypermediaType.HAL })
class HypermediaConfiguration {}
~~~

In a Spring Boot application, auto-configuration may handle registering hypermedia support depending on the version and application setup. When using Spring MVC outside Boot or with custom configuration, verify that an EntityLinks implementation is registered in the application context.

Do not manually instantiate ControllerEntityLinks with new inside an assembler. Let Spring manage beans and dependencies so the implementation can access mappings, request context, and application configuration.

## Absolute URIs, context paths, and reverse proxies

Links built from controller mappings may need the current request's scheme, host, port, and context path to produce absolute URIs. In environments with a reverse proxy or API gateway, the application must correctly recognize the external address.

If forwarded headers are misconfigured, links may contain an internal host, internal port, or HTTP scheme even while clients connect over HTTPS. Configure proxies and forwarded headers according to your deployment infrastructure, only trust headers from trusted proxies, and test links in the target environment.

EntityLinks helps avoid hardcoding paths, but it does not automatically solve all network deployment concerns. Base URI generation still depends on request context and application configuration.

## Testing EntityLinks and mappings

Tests should verify that the controller is mapped to the right entity type and that generated links have accurate URIs and relations. You can test at two levels:

- Unit test the assembler to verify it requests links for the right resource type and ID.
- MVC test to verify actual serialized URIs in responses.

MockMvc example:

~~~java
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
class OrderEntityLinksTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderUsesMappedItemAndCollectionLinks() throws Exception {
        mockMvc.perform(get("/orders/{id}", 42)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").value(
                org.hamcrest.Matchers.endsWith("/orders/42")))
            .andExpect(jsonPath("$._links.orders.href").value(
                org.hamcrest.Matchers.endsWith("/orders")));
    }
}
~~~

The test assumes order ID 42 exists, the controller uses @ExposesResourceFor(Order.class), the assembler builds self and orders links, and the collection endpoint has URI /orders. If the application runs with a context path or gateway prefix, verify paths according to environment configuration rather than hardcoding the full host.

Cases that should be tested:

1. Order.class maps to the right controller.
2. The collection link points to the collection endpoint.
3. The item link contains the right ID and points to the item endpoint.
4. DTO responses still use the right entity type to build links.
5. When controller mappings change, new links are generated according to the updated mappings.
6. Controllers that do not declare a matching resource type are not mistakenly used to build links.
7. Absolute links have the right scheme, host, and prefix behind a reverse proxy.
8. Endpoints still verify existence and access permissions; generating a link does not guarantee that a resource exists or that a user is allowed access.

## Common mistakes

**Confusing EntityLinks with JPA relationships.** EntityLinks maps resource types to HTTP endpoints; it does not describe table relationships or load data.

**Forgetting @ExposesResourceFor.** If the implementation relies on this annotation and a controller does not declare its resource type, EntityLinks may fail to find a matching mapping.

**Passing a DTO class instead of the resource type.** A controller may expose Order.class while response content is OrderResponse. When building links, pass the exact Order.class that is mapped.

**Concatenating URL strings in assemblers.** This couples assemblers to concrete paths and breaks easily when mappings change. Use EntityLinks or link builders.

**Thinking EntityLinks checks whether an entity exists.** EntityLinks only builds URIs from mappings. Services/controllers must query data and return 404 if the resource does not exist.

**Thinking a link implies access permission.** Links do not replace authentication, authorization, or business state checks.

**Having multiple controllers expose the same entity type without defining a canonical route.** This can make mappings ambiguous. Design one clear mapping and expose alternative routes under separate relations.

## Conclusion

EntityLinks enables Spring HATEOAS to map a Java resource type to a controller's collection and item endpoints. Controllers declare their resource type with @ExposesResourceFor; assemblers or representation builders use linkToCollectionResource and linkToItemResource to build URIs without manually concatenating paths.

Distinguish the resource type used for endpoint lookup from the DTO used as content, centralize link creation in assemblers, and test actual URIs after serialization. EntityLinks reduces coupling to URL structures, while querying data, authentication, authorization, and state validation remain the application's responsibility.

Reference: [Spring HATEOAS Reference — Using the EntityLinks interface](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-entity-links).