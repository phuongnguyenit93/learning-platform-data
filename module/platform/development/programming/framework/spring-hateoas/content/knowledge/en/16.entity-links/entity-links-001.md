# What is EntityLinks

## Objectives

When building hypermedia links, an application often needs to point to a collection or a specific resource. If every assembler had to reference the controller and describe how to build the URI itself, the code would depend on the controller structure. Spring HATEOAS provides EntityLinks to build links based on the resource type and its identifier. This allows code to express “a link to the Order collection” or “a link to the Order with this ID” without directly referencing OrderController.

EntityLinks is a server-side abstraction that supports looking up a Link or LinkBuilder for domain resources. With Spring MVC, the ControllerEntityLinks implementation can read mappings from controllers annotated with @ExposesResourceFor.

After this lesson, you will be able to:

- Explain the purpose of EntityLinks in Spring HATEOAS.
- Distinguish between links to collection resources and item resources.
- Configure and use ControllerEntityLinks via @EnableHypermediaSupport.
- Annotate controllers with @ExposesResourceFor to declare the exposed resource type.
- Use EntityLinks in assemblers and test the generated URIs.
- Recognize when TypedEntityLinks or a custom implementation is needed.

## What problem does EntityLinks solve?

Suppose an application exposes an Order resource through two endpoints:

~~~text
GET /api/orders
GET /api/orders/42
~~~

An assembler may need to generate two types of links:

- Collection resource: /api/orders.
- Item resource: /api/orders/42.

If you use WebMvcLinkBuilder, the code directly references OrderController and the corresponding method. This is useful when a link is tied to a specific handler. However, if many places only need links by resource type and ID, repeating the controller class and method can create unnecessary coupling.

EntityLinks provides a resource-type-based API:

~~~java
Link collection = entityLinks.linkToCollectionResource(Order.class);
Link item = entityLinks.linkToItemResource(Order.class, 42L);
~~~

This code expresses intent at the domain level: create a link to the Order collection or the Order item with identifier 42. The implementation finds the controller managing that type and uses its mapping to build the URI. Consumers of EntityLinks do not need to know the controller's name.

EntityLinks is not an entity model and not a repository. It does not load data, persist entities, execute business logic, or decide access permissions on its own. It is solely an abstraction for creating links to resources exposed by the application.

## Collection resources and item resources

A collection resource represents a set of resources of the same type. An item resource represents a single element in that set.

| Link type | API | Example output |
|---|---|---|
| Collection resource | linkToCollectionResource(Order.class) | /api/orders |
| Item resource | linkToItemResource(Order.class, orderId) | /api/orders/42 |
| Resource-type link builder | linkFor(Order.class) | Builder for the base URI of the Order collection |

Methods starting with linkTo... return a built Link. The linkFor(...) method returns a LinkBuilder, allowing you to append path segments or metadata before building the link.

For example, linkFor creates a builder for the collection resource. You can append an ID to the builder to create an item link:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.LinkBuilder;

LinkBuilder orders = entityLinks.linkFor(Order.class);
Link item = orders.slash(orderId).withSelfRel();
~~~

Example:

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
        return entityLinks.linkToCollectionResource(Order.class);
    }

    Link itemLink(Order order) {
        return entityLinks.linkToItemResource(
                Order.class, order.getId());
    }
}
~~~

The identifier must match the type and mapping convention of the application. If the ID is a UUID, pass a UUID; if the ID is a Long, pass a Long. Do not pass the entire entity into the overload that accepts a Class and an ID.

## Configuring EntityLinks in Spring MVC

In Spring HATEOAS configuration for Spring MVC, enable hypermedia support using @EnableHypermediaSupport. This annotation registers the required hypermedia components and an injectable EntityLinks bean. The primary default implementation is ControllerEntityLinks, which uses metadata on controllers to look up mappings for resource types.

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
~~~

This example uses HAL JSON. If a Spring Boot application already has auto-configuration for Spring HATEOAS, check the existing configuration before declaring a duplicate one. Explicitly declaring @EnableHypermediaSupport gives explicit control over the configuration; in Boot, using this annotation changes how auto-configuration handles the JSON mapper.

For ControllerEntityLinks to recognize a controller, annotate the controller with @ExposesResourceFor and organize mappings by convention:

~~~java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/api/orders")
class OrderController {

    @GetMapping
    CollectionModel<EntityModel<OrderResponse>> findAll() {
        return null; // Replace with the application's collection representation.
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> findById(@PathVariable UUID id) {
        return null; // Replace with the order representation.
    }
}
~~~

What each component means:

1. @ExposesResourceFor(Order.class) declares that this controller exposes collection and item resources for the Order type.
2. @RequestMapping("/api/orders") defines the base mapping of the collection resource.
3. A handler method with a method-level mapping handles the collection resource, such as @GetMapping.
4. Another handler method with a path variable identifies the item resource, such as @GetMapping("/{id}").

ControllerEntityLinks relies on this mapping structure to derive collection and item links. If a controller uses a non-conventional URI structure, multiple distinct base paths for the same entity, or complex item mapping logic, the default implementation may not fit; in that case, consider a custom EntityLinks.

## Injecting EntityLinks into an assembler

An assembler can depend on the EntityLinks abstraction instead of a specific controller:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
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
        Link self = entityLinks.linkToItemResource(
                Order.class, order.getId())
                .withRel(IanaLinkRelations.SELF);

        Link collection = entityLinks.linkToCollectionResource(Order.class)
                .withRel(IanaLinkRelations.COLLECTION);

        return EntityModel.of(
                OrderResponse.from(order), self, collection);
    }
}
~~~

EntityLinks generates the URI and default relation based on the resource information. The assembler can override the link relation when the representation contract requires it, for example using self for the item and collection for the link back to the list. Choose relations consistently with the semantics clients will consume.

In this example, the assembler does not need to know whether the URI is constructed from /api/orders/{id} or another mapping. Changing the mapping on the controller is automatically reflected in the links because the implementation looks up the mapping.

## TypedEntityLinks and ID extractors

If multiple places frequently create item links from the same entity type, passing the class and ID repeatedly can be consolidated using TypedEntityLinks.

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.TypedEntityLinks;

class OrderLinkFactory {

    private final TypedEntityLinks<Order> orderLinks;

    OrderLinkFactory(EntityLinks entityLinks) {
        this.orderLinks = entityLinks.forType(Order::getId);
    }

    Link self(Order order) {
        return orderLinks.linkToItemResource(order)
                .withRel("self");
    }
}
~~~

forType(Order::getId) provides the ID extraction function once. Afterward, code can create item links directly from the entity using linkToItemResource(order) without passing the class and ID at every call site. This approach is helpful when the ID extractor is reused across multiple assemblers or link-building services.

The ID extractor must return the exact identifier used in the URI mapping. If an entity has not been persisted or its ID has not been assigned yet, the item link may fail to produce a valid URI; only generate links after an identifier is available.

## EntityLinks vs. WebMvcLinkBuilder

Both APIs create links from Spring MVC mappings, but they start from different concepts:

| EntityLinks | WebMvcLinkBuilder |
|---|---|
| Starts from the resource type and ID. | Starts from the controller or handler method. |
| Does not require assemblers to reference a specific controller. | Directly references the controller class and method via methodOn. |
| Well suited for consistent collection/item conventions. | Well suited for special endpoints, actions, or custom mapping structures. |
| linkToItemResource(Order.class, id) | linkTo(methodOn(OrderController.class).findById(id)) |

For example, a link to a standard Order item can use EntityLinks. Links to actions like cancel, approve, or a specialized search endpoint are often easier to express with WebMvcLinkBuilder, since those operations are not necessarily conventional collection/item resources.

You can combine both APIs in the same application. Use EntityLinks for common item/collection links and WebMvcLinkBuilder for specialized handlers.

## EntityLinks as an extensible SPI

EntityLinks is a service provider interface. Hypermedia support configuration registers a DelegatingEntityLinks, an implementation that aggregates all EntityLinks implementations registered as Spring beans. ControllerEntityLinks is the default implementation based on controller mappings.

If an application has a custom URI structure, you can write a custom EntityLinks implementation. For example, a resource type might be exposed through a gateway or another routing system that does not follow the @ExposesResourceFor convention. The custom implementation is responsible for generating links according to that system's mappings and is registered as a bean so DelegatingEntityLinks can use it.

Spring Data REST also includes RepositoryEntityLinks, an implementation that uses repository mapping metadata to build links to resources exposed by repositories. This lets code work in terms of entity types without knowing controller or repository mapping details.

Note: EntityLinks was originally designed for Spring MVC. Current Spring HATEOAS documentation does not provide built-in equivalent EntityLinks implementations for Spring WebFlux; do not assume that simply injecting the same interface provides default behavior in a reactive application.

## Testing EntityLinks

Integration testing with MockMvc helps verify that @ExposesResourceFor and controller mappings produce the expected URIs:

~~~java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/api/orders/" + orderId)));
~~~

If the representation includes a collection link, verify the corresponding relation and path. You can also test EntityLinks directly in a test with an ApplicationContext that has hypermedia support enabled:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

Link item = entityLinks.linkToItemResource(Order.class, orderId);
Link collection = entityLinks.linkToCollectionResource(Order.class);

assertThat(item.getHref()).endsWith("/api/orders/" + orderId);
assertThat(collection.getHref()).endsWith("/api/orders");
~~~

Scenarios that should be tested:

- The controller has @ExposesResourceFor with the correct domain type.
- The class-level mapping produces the correct collection path.
- The item mapping with a path variable produces the correct URI with the ID.
- Different ID types are serialized properly in the path.
- A custom EntityLinks implementation is selected properly if the application has multiple resource mappings.
- When a mapping changes, the generated links still follow the updated endpoint.

If EntityLinks cannot find a matching controller, check the @ExposesResourceFor annotation, class-level mapping, item mapping, and @EnableHypermediaSupport configuration before replacing the implementation.

## Common pitfalls

- **Confusing EntityLinks with EntityModel:** EntityLinks creates links; EntityModel wraps representation content together with links.
- **Assuming EntityLinks queries data:** The API only builds URIs; it does not call repositories or load entities.
- **Forgetting @ExposesResourceFor:** ControllerEntityLinks needs to know which domain type a controller exposes.
- **Mappings not following collection/item conventions:** The default implementation relies on a base mapping and an item mapping with a path variable. Other structures require a custom implementation or direct link builders.
- **Using EntityLinks for every action:** This API focuses on collection and item resources. Special actions usually require WebMvcLinkBuilder and affordances.
- **Mismatched ID types:** Passing an ID of the wrong type or an ID that does not exist yet will produce an incorrect link or fail to expand the URI.
- **Assuming WebFlux has a default implementation:** Check support for the version in use; EntityLinks currently targets Spring MVC.

## Workflow for using EntityLinks

1. Identify the domain types to expose and their corresponding collection/item URIs.
2. Annotate controllers with @ExposesResourceFor and organize collection and item mappings by convention.
3. Enable hypermedia support in Spring MVC to register EntityLinks.
4. Inject EntityLinks into assemblers or link-building components.
5. Use linkToCollectionResource and linkToItemResource; consider TypedEntityLinks when an ID extractor is used repeatedly.
6. Use WebMvcLinkBuilder or a custom EntityLinks for special mappings.
7. Test collection/item URIs, relations, and resilience to mapping changes.

EntityLinks helps build links based on resource types and identifiers, reducing assembler coupling to controller names and methods. When controllers explicitly declare their resource type via @ExposesResourceFor and mappings follow collection/item conventions, Spring HATEOAS can generate consistent links for hypermedia representations.