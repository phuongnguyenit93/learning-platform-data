# Item resource link

A payment service receives an `orderId` and needs to include a link to the corresponding order in its response. Using `linkTo(methodOn(OrderController.class).one(orderId))` requires the link-building code to know the controller managing orders. When multiple services or assemblers need to reference the same resource type, directly depending on the controller can tightly couple components to the MVC structure.

Spring HATEOAS provides `EntityLinks` to create links based on an entity type and its identifier. Instead of specifying a controller, the code can request a link to the `Order` item resource with a specific ID. With a controller configured by convention, `ControllerEntityLinks` looks up the corresponding mapping and builds the URI. This approach is helpful when multiple places need to create links to the same resource type.

## What is an item resource link?

An item resource is a single resource within a collection. For example, `/api/orders` is the orders collection, while `/api/orders/ord-1042` is the item resource for a specific order.

An item link typically has:

- **Resource type:** the entity/model type exposed by the API, such as `Order.class`.
- **Identifier:** the ID of the item, such as `orderId`.
- **Target URI:** the public path to the item resource.
- **Relation:** the relationship of the link to the current representation, typically `self` if the link describes that item itself.

Spring HATEOAS `EntityLinks` provides an API to obtain a link or link builder from an entity type and ID. Methods starting with `linkTo...` return a complete `Link`; methods starting with `linkFor...` return a `LinkBuilder` so you can append path segments, parameters, or metadata before building the link.

## EntityLinks and ControllerEntityLinks

`EntityLinks` is an abstraction for creating links to collection resources and item resources based on entity types. Applications can inject this interface without directly referencing the controller managing the entity.

`ControllerEntityLinks` is the default implementation based on Spring MVC mappings. It looks for controllers declaring exposed entities and derives URIs by convention:

1. The controller is annotated with `@ExposesResourceFor(Order.class)` to declare the resource type it provides.
2. The class-level mapping, such as `@RequestMapping("/api/orders")`, defines the collection URI.
3. One mapped method handles the collection resource.
4. Another mapped method handles the item resource using a path variable, such as `@GetMapping("/{id}")`.

Example:

```java
import java.util.UUID;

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
    void all() { }

    @GetMapping("/{id}")
    void one(@PathVariable("id") UUID id) { }
}
```

The `@ExposesResourceFor` annotation binds the `Order` type to the controller. `ControllerEntityLinks` uses the class-level mapping as the collection URI and the item mapping with a path variable to determine the URI structure for an order. The empty `void` methods here only illustrate the required mappings; a real application would return the appropriate representations.

To inject `EntityLinks` in a manual Spring MVC configuration, enable hypermedia support:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

When this configuration is active, Spring HATEOAS registers hypermedia support components, including an `EntityLinks` bean that delegates to an appropriate implementation such as `ControllerEntityLinks`. With the Spring Boot HATEOAS starter, check the auto-configuration of your version before adding explicit configuration to avoid duplicate registrations.

## Creating a link to an item with EntityLinks

Suppose another controller needs to link to an order from an `orderId`. Inject `EntityLinks` and call `linkToItemResource(...)`:

```java
import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

@Component
class PaymentLinkFactory {

    private final EntityLinks entityLinks;

    PaymentLinkFactory(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    Link orderLink(UUID orderId) {
        return entityLinks.linkToItemResource(Order.class, orderId);
    }
}
```

`linkToItemResource(Order.class, orderId)` returns a `Link` pointing to the item resource of the `Order` entity with the corresponding ID. The relation is determined by the implementation and by default should be `self`. If the link is added to another representation to point to a related order, you can change the relation according to your contract:

```java
Link relatedOrder = entityLinks
    .linkToItemResource(Order.class, orderId)
    .withRel("order");
```

The example above uses `order` as an API-defined extension relation. Choose a stable relation that accurately describes the relationship between the current resource and the target order.

## Distinguishing linkToItemResource and linkForItemResource

`EntityLinks` provides both methods that return a complete link and methods that return a builder:

| Method | Return value | Usage |
| --- | --- | --- |
| `linkToItemResource(Order.class, id)` | `Link` | When you need a complete item link immediately. |
| `linkForItemResource(Order.class, id)` | `LinkBuilder` | When you need to append path segments, query parameters, or metadata before building the link. |
| `linkToCollectionResource(Order.class)` | `Link` | When you need a link to the collection of the entity type. |
| `linkFor(Order.class)` | `LinkBuilder` | When you need a builder for the collection resource by entity type. |

Example using a builder:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.LinkBuilder;

LinkBuilder builder = entityLinks.linkForItemResource(Order.class, orderId);
Link self = builder.withSelfRel();
```

In most cases, `linkToItemResource(...)` is the most concise choice. Use `linkForItemResource(...)` when you need to further build the URI or attach relations step by step.

Do not confuse `linkFor(Order.class)` with `linkForItemResource(Order.class, id)`: the former targets the collection resource, whereas the latter targets an item resource with a specific ID.

## Creating a link from the entity object itself

If you already have an `Order` object, you do not necessarily have to call the ID getter everywhere. `EntityLinks` has an overload that accepts the entity along with an identifier extractor function:

```java
Link self = entityLinks.linkToItemResource(order, Order::getId);
```

The `Order::getId` function tells Spring HATEOAS how to obtain the ID from the object. This is useful when models have various ID types or when you want to separate identifier retrieval logic from the link-building site.

If the entity is a record:

```java
Link self = entityLinks.linkToItemResource(order, Order::id);
```

The extractor function must return the identifier that the controller mapping uses to identify the item. Do not pass another property such as a display code or customer name if the endpoint expects a UUID or primary key.

## Using TypedEntityLinks to reuse an ID extractor

When an application builds many links to the same entity type, repeatedly passing `Order::getId` can become redundant. `EntityLinks.forType(...)` creates a `TypedEntityLinks<T>` that captures the entity type and ID extraction function.

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.TypedEntityLinks;

class PaymentServiceLinks {

    private final TypedEntityLinks<Order> orderLinks;

    PaymentServiceLinks(EntityLinks entityLinks) {
        this.orderLinks = entityLinks.forType(Order::getId);
    }

    Link linkToOrder(Order order) {
        return orderLinks.linkToItemResource(order);
    }
}
```

After creating `TypedEntityLinks<Order>`, the code only needs to pass the `Order` object. The ID is extracted using the configured function. This centralizes identifier rules and reduces the risk of using the wrong getter when building links in multiple places.

Typed links can also produce a link builder:

```java
LinkBuilder builder = orderLinks.linkForItemResource(order);
Link self = builder.withSelfRel();
```

Choose `TypedEntityLinks` when the same entity type and ID extractor are reused repeatedly. For a single one-off link, calling `linkToItemResource(entity, extractor)` is usually easier to read.

## Integrating an item link into EntityModel

An assembler can use `EntityLinks` to build self links for each item without directly depending on the controller:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    private final EntityLinks entityLinks;

    OrderModelAssembler(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = OrderView.from(order);

        return EntityModel.of(view,
            entityLinks.linkToItemResource(order, Order::getId));
    }
}
```

`EntityLinks` is responsible for generating the item URI; the assembler is responsible for converting the domain object into a representation and attaching links. `OrderView.from(order)` is an illustrative mapping method. If you want a relation other than `self`, you can call `.withRel(...)` on the link before passing it into `EntityModel.of(...)`.

For collections, the assembler can build item links for each element while the controller builds the collection-level link separately. The two link levels have distinct responsibilities: `EntityLinks.linkToItemResource(...)` points to an item, whereas `CollectionModel` carries the collection's links.

## Comparing EntityLinks with WebMvcLinkBuilder

Both approaches can build links to controller resources, but with different levels of coupling:

| Criterion | `EntityLinks` | `WebMvcLinkBuilder` with `methodOn` |
| --- | --- | --- |
| How target is specified | Entity type and ID | Controller class, method, and arguments |
| Coupling to specific controller | Lower; uses entity resource abstraction | Directly references controller and method |
| Mapping requirements | Requires `@ExposesResourceFor` and a URI convention understood by the implementation | Based on the mapping of the referenced method |
| Best suited for | Multiple places needing links to the same item/collection type | Needing links to a specific method or endpoint with special structure |
| URI customization | Can register a custom `EntityLinks` implementation | Can build links from method mappings or custom builders |

`WebMvcLinkBuilder` example:

```java
Link self = linkTo(methodOn(OrderController.class).one(orderId))
    .withSelfRel();
```

`EntityLinks` example:

```java
Link self = entityLinks.linkToItemResource(Order.class, orderId);
```

If you only need a link to an item resource by entity type, `EntityLinks` reduces dependency on controller names. If you need a link to a specific operation such as `cancel`, `ship`, or `replace`, `methodOn` is usually more direct because the operation is identified by a specific method mapping.

## URI structure and limitations of ControllerEntityLinks

`ControllerEntityLinks` relies on controller mapping conventions. It works well when the collection URI is on the class-level mapping and the item URI is formed by appending a path variable on a method-level mapping, such as `/api/orders` and `/api/orders/{id}`.

If the item URI has a complex structure such as `/tenants/{tenantId}/orders/{id}`, provide the required base mapping parameters through the appropriate builder APIs or consider a custom `EntityLinks` implementation. If a single controller manages multiple resource types with non-conventional URI structures, do not expect `ControllerEntityLinks` to infer arbitrary mappings automatically.

`EntityLinks` is an SPI, so you can register a custom implementation as a Spring bean. `DelegatingEntityLinks` delegates to implementations that support a given entity type. For example, Spring Data REST provides `RepositoryEntityLinks` to build links from repository mappings. This is useful when URIs are determined by another mapping system rather than MVC controllers.

Request-based implementations typically require a request context to determine the host and scheme. When creating links during an HTTP request, verify forwarded headers and reverse proxy configuration so that returned URIs use the public address. In batch jobs or background processes without a request context, use a configured base URI or an appropriate `EntityLinks` implementation rather than assuming a current request is always present.

## Notes on Spring WebFlux

`EntityLinks` was originally designed for Spring Web MVC and is not currently provided out of the box as an equivalent abstraction in Spring WebFlux. If an application uses WebFlux, check the support in your Spring HATEOAS version and consider building links using WebFlux-compatible APIs or a custom abstraction. Do not assume `EntityLinks` and `ControllerEntityLinks` beans will automatically appear in a reactive application.

## Testing item resource links

Tests should verify that the link points to the right item URI and has the right relation. For a factory unit test:

```java
Link link = entityLinks.linkToItemResource(Order.class, orderId);

assertThat(link.getRel()).isEqualTo(IanaLinkRelations.SELF);
assertThat(link.getHref()).endsWith("/api/orders/" + orderId);
```

The default relation depends on the `EntityLinks` implementation and the link relation provider. `ControllerEntityLinks` defaults item links to `self`; if an application customizes the relation provider or swaps implementations, test against the actual contract.

For an endpoint returning HAL, you can verify the link in the response using MockMvc:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(org.hamcrest.Matchers.endsWith("/api/orders/" + orderId)));
```

Additionally, verify:

- The passed ID maps properly into the path variable.
- Null or invalid IDs are rejected at the appropriate layer.
- Links in the assembler point to items, not mistakenly to the collection.
- `self` or extension relations match the contract.
- When class-level and item-level mappings change, generated links remain accurate.
- Public URIs have the right scheme, host, and context path when running behind a reverse proxy.

## Common pitfalls

| Pitfall | Consequence | How to fix |
| --- | --- | --- |
| Forgetting `@ExposesResourceFor` | `ControllerEntityLinks` does not know which entity the controller manages. | Annotate the controller with the exposed entity type. |
| Missing an item mapping with a path variable | Insufficient convention to derive the item URI. | Declare a method mapping for the item resource, such as `/{id}`. |
| Using `linkFor(Order.class)` when needing an item | The link builder points to the collection resource. | Use `linkForItemResource(Order.class, id)` or `linkToItemResource(...)`. |
| Passing the wrong ID extractor | Links may point to another item or an invalid URI. | Use an extractor matching the controller's path variable. |
| Directly depending on controllers across many services | Link creation becomes tightly coupled to the MVC structure. | Use `EntityLinks` when you only need item/collection references by entity type. |
| Using EntityLinks for specific action endpoints | Cannot clearly represent action methods like `cancel` or `replace`. | Use `WebMvcLinkBuilder`/`methodOn` and affordances for specific methods. |
| Assuming EntityLinks is available in WebFlux | No equivalent bean/implementation exists as in MVC. | Choose an API or abstraction suited for WebFlux. |

## Key takeaways

- `EntityLinks` builds links to collection and item resources based on entity type and ID.
- `ControllerEntityLinks` uses `@ExposesResourceFor`, class-level `@RequestMapping`, and a method mapping with a path variable to derive URIs.
- `linkToItemResource(type, id)` returns a `Link`; `linkForItemResource(type, id)` returns a `LinkBuilder`.
- You can pass the entity along with an ID extractor or use `TypedEntityLinks` to reuse the extractor.
- Use `EntityLinks` when you need an item link by entity type without referencing a specific controller.
- Use `WebMvcLinkBuilder`/`methodOn` when you need to point to a specific method or action.
- `EntityLinks` is extensible via SPI; there is no built-in default implementation for WebFlux.
- Test item relations and URIs in both models and serialized HAL responses.

## References

- [Spring HATEOAS Reference – Using the EntityLinks interface](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-generation.entity-links)
- [Spring HATEOAS API – EntityLinks](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/EntityLinks.html)
- [Spring HATEOAS API – ControllerEntityLinks](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/ControllerEntityLinks.html)
- [Spring HATEOAS API – TypedEntityLinks](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/TypedEntityLinks.html)
- [Spring HATEOAS API – ExposesResourceFor](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/ExposesResourceFor.html)