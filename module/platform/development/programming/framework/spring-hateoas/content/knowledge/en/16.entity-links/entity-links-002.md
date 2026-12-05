# Linking by Entity Type

When building a REST API with Spring HATEOAS, many places in an application need to create links to the same resource type. For example, a payment controller needs a link to an order; an invoice assembler needs a link to a customer; an aggregate response needs a link to a product collection. If every caller had to know the controller class, its mappings, and how to assemble the ID, the codebase would be tightly coupled to the web layer structure.

`EntityLinks` solves this problem by creating a `Link` or `LinkBuilder` based on the **entity/domain type**. Instead of directly referencing `OrderController`, the caller only needs to state that it wants a link to the `Order` resource or a specific `Order`. Spring HATEOAS finds the appropriate implementation to translate that request into a URI according to the declared mappings.

This lesson belongs to the **EntityLinks** chapter in the **SPRING_HATEOAS** module, focusing on annotating controllers with `@ExposesResourceFor`, enabling and injecting `EntityLinks`, building collection/item links, using `TypedEntityLinks`, and extending the mechanism via SPI.

After this lesson, you will be able to:

- Explain why `EntityLinks` creates links by entity type rather than by controller.
- Configure `@EnableHypermediaSupport` to inject `EntityLinks`.
- Declare controllers compatible with `ControllerEntityLinks` using `@ExposesResourceFor`.
- Use `linkToCollectionResource`, `linkToItemResource`, `linkFor`, and `linkForItemResource`.
- Centralize ID extraction logic using `TypedEntityLinks<T>`.
- Understand how `DelegatingEntityLinks` selects an implementation and the role of `RepositoryEntityLinks`.
- Recognize the limitations of `EntityLinks` and test links by entity type.

## 1. Why is EntityLinks needed?

Suppose an application has `Order`, `Customer`, and `Payment` resources. A payment response needs to contain a link to the related order. If constructing the URL manually, the code might be written as:

```java
Link orderLink = Link.of("/orders/" + orderId).withRel("order");
```

This code hardcodes knowledge of the `/orders/{id}` structure. If the controller changes its path to `/sales/orders/{id}`, every place doing string concatenation must be found and updated. Using `WebMvcLinkBuilder` helps reference the controller mapping, but the caller still has to know the controller class.

`EntityLinks` adds a layer of abstraction: mapping from an entity type to the resource exposed by a controller or repository.

```java
Link orderLink = entityLinks.linkToItemResource(Order.class, orderId)
        .withRel("order");
```

The code only needs to know that the resource type is `Order` and its ID. How `Order` maps to a URI is delegated to the `EntityLinks` implementation.

This is useful when:

- Multiple controllers or assemblers need to link to the same entity type.
- You want to avoid making a business controller directly depend on the target resource's controller.
- Paths are managed by convention or repository metadata.
- You want to change how URIs are mapped via a different implementation with minimal impact on calling code.

`EntityLinks` builds URIs by entity type; it does not query the database, verify whether an entity exists, or replace a service or repository. The caller remains responsible for fetching data and determining valid IDs.

## 2. Enabling EntityLinks support

Under Spring HATEOAS configuration, `EntityLinks` is provided via dependency injection when the application enables `@EnableHypermediaSupport` for Spring MVC. This annotation registers the hypermedia infrastructure components, including `DelegatingEntityLinks` and appropriate implementations in the `ApplicationContext`.

Example enabling HAL:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

Once configured, you can inject the `EntityLinks` interface into a controller, assembler, or service:

```java
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

@Component
class PaymentLinkFactory {

    private final EntityLinks entityLinks;

    PaymentLinkFactory(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }
}
```

You should depend on the `EntityLinks` interface rather than injecting `ControllerEntityLinks` directly. That way, calling code does not need to know whether links are generated from controller mappings, repository mappings, or a custom implementation.

## 3. Declaring controllers with ExposesResourceFor

The default `ControllerEntityLinks` implementation looks for Spring MVC controllers annotated with `@ExposesResourceFor`. This annotation declares the domain/entity type for which the controller exposes collection and item resources.

Example controller managing `Order`:

```java
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/orders")
class OrderController {

    @GetMapping
    ResponseEntity<Void> all() {
        // Querying and building the CollectionModel are omitted in this mapping example.
        return ResponseEntity.ok().build();
    }

    @GetMapping("/{id}")
    ResponseEntity<Void> one(@PathVariable("id") Long id) {
        // Querying and building the EntityModel are omitted in this mapping example.
        return ResponseEntity.ok().build();
    }
}
```

This example shows the mapping structure that `ControllerEntityLinks` expects to recognize:

1. `@ExposesResourceFor(Order.class)` identifies that this controller exposes `Order` resources.
2. `@RequestMapping("/orders")` defines the base path of the collection.
3. The method with `@GetMapping` attached to the class mapping, without additional path segments, handles the collection resource.
4. The method with `@GetMapping("/{id}")` handles the item resource with the ID in `@PathVariable`.

The method bodies above are omitted to focus on mapping conventions. In an actual application, implement them using the corresponding service and representation assembler.

`ControllerEntityLinks` relies on collection and item URI conventions. If a controller uses a different path structure—for example, if the item is not nested under the collection path or uses multiple special path variables—verify the implementation's mapping capabilities before using it. Do not assume every arbitrary URL structure can be inferred solely from the entity class.

## 4. Creating links to collection resources

Given an entity type, you can create a link to its collection using `linkToCollectionResource`:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;

Link collectionLink = entityLinks.linkToCollectionResource(Order.class);
```

This method returns a fully constructed `Link`. The relation is determined by the implementation and by default convention is typically `self`. If the link is added to another representation with the meaning "list of orders", you can change the relation:

```java
Link ordersLink = entityLinks.linkToCollectionResource(Order.class)
        .withRel("orders");
```

When you need to continue building the URI before creating the link, use `linkFor` to obtain a `LinkBuilder`:

```java
import org.springframework.hateoas.server.LinkBuilder;

LinkBuilder ordersBuilder = entityLinks.linkFor(Order.class);
Link ordersLink = ordersBuilder.withRel("orders");
```

`linkFor(Order.class)` targets the collection resource and requires the controller mapping to be fully expanded with no unresolved path variables. The API also provides an overload `linkFor(Class<?>, Object... parameters)` to pass parameters needed to expand URI templates in the mapping.

Distinguish the two method groups:

- `linkFor...` returns a `LinkBuilder`, suitable when you need to append path segments or customize the link before finalizing it.
- `linkTo...` returns a `Link`, suitable when you already know the target link to produce.

## 5. Creating links to item resources

To create a link to a specific object, you need the entity type and the object's ID:

```java
Link orderLink = entityLinks.linkToItemResource(Order.class, 42L);
```

By `ControllerEntityLinks` convention, the link will point to the corresponding item resource, such as `/orders/42`. The default relation of the link is determined by the implementation and is typically `self`.

If you want to customize the relation when adding it to another representation:

```java
Link relatedOrder = entityLinks
        .linkToItemResource(Order.class, 42L)
        .withRel("order");
```

Or obtain a builder to extend it further:

```java
import org.springframework.hateoas.server.LinkBuilder;

LinkBuilder orderBuilder = entityLinks.linkForItemResource(Order.class, 42L);
Link self = orderBuilder.withSelfRel();
```

In practice, use `linkToItemResource` when you only need a complete link. Only use `linkForItemResource` if you still need to append segments, query parameters, or customize the builder.

### Attaching an entity link to another representation

A controller can return payment information along with a link to the order without referencing `OrderController`:

```java
import java.math.BigDecimal;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

record PaymentResponse(Long id, Long orderId, BigDecimal amount) {}

@Component
class PaymentRepresentationFactory {

    private final EntityLinks entityLinks;

    PaymentRepresentationFactory(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    EntityModel<PaymentResponse> toModel(PaymentResponse payment) {
        return EntityModel.of(
                payment,
                entityLinks.linkToItemResource(Order.class, payment.orderId())
                        .withRel("order")
        );
    }
}
```

`PaymentRepresentationFactory` only knows `Order.class` and the ID obtained from `PaymentResponse`. The path `/orders/{id}` is resolved by the implementation managing that entity. This reduces coupling between the payment module and the order controller.

## 6. Centralizing ID extraction with TypedEntityLinks

If many places have to call `linkToItemResource(entity, entity.getId())`, you can centralize the ID extraction function using `TypedEntityLinks<T>`. `EntityLinks.forType(...)` creates an object that already knows the entity type and the identifier extractor.

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.TypedEntityLinks;

class OrderLinkFactory {

    private final TypedEntityLinks<Order> orderLinks;

    OrderLinkFactory(EntityLinks entityLinks) {
        this.orderLinks = entityLinks.forType(Order::getId);
    }

    Link selfLink(Order order) {
        return orderLinks.linkToItemResource(order);
    }
}
```

In the constructor, `Order::getId` is registered once. Subsequent calls only need to pass the `Order` object; there is no need to pass the ID separately or repeat the extractor.

`TypedEntityLinks<T>` also provides `linkForItemResource(entity)` if a `LinkBuilder` is needed instead of a complete link. The API includes an overload `forType(Class<T>, Function<T, Object>)` when you want to explicitly specify the entity type instead of letting the compiler infer it from the extractor.

Typed links are particularly useful when:

- An assembler builds links for many orders.
- There are multiple ID types or different ways of extracting IDs.
- You want to group link-building rules into a factory per domain type.
- You want to reduce boilerplate and prevent passing an ID belonging to the wrong entity type.

The identifier extractor is only responsible for extracting the ID from the object. It does not check whether the ID exists in the database and does not load the entity from a repository.

## 7. EntityLinks and the LinkBuilder API

The main methods of `EntityLinks` can be grouped by return type:

| Method | Input | Result | Purpose |
|---|---|---|---|
| `linkFor(type)` | Entity class | `LinkBuilder` | Start building a link to the collection resource. |
| `linkFor(type, parameters...)` | Entity class and mapping parameters | `LinkBuilder` | Expand the mapping's URI template. |
| `linkForItemResource(type, id)` | Entity class and ID | `LinkBuilder` | Start building a link to the item resource. |
| `linkToCollectionResource(type)` | Entity class | `Link` | Create a complete link to the collection. |
| `linkToItemResource(type, id)` | Entity class and ID | `Link` | Create a complete link to the item. |
| `forType(extractor)` | ID extraction function | `TypedEntityLinks<T>` | Create a typed API reusing the extractor. |

Example using both collection and item links:

```java
Link orders = entityLinks.linkToCollectionResource(Order.class)
        .withRel("orders");

Link order = entityLinks.linkToItemResource(Order.class, orderId)
        .withSelfRel();

model.add(orders, order);
```

Note that the link relation depends on the purpose of the representation. A link to a collection may carry `self` when the collection itself is the resource being represented, or carry a domain relation like `orders` when it is a link from another resource. Do not use the same relation for different meanings.

## 8. ControllerEntityLinks and URI conventions

`ControllerEntityLinks` is the default implementation based on Spring MVC controllers. It inspects controllers annotated with `@ExposesResourceFor` and infers collection/item resources from their mappings.

A controller following the basic convention looks like this:

```java
import org.springframework.http.ResponseEntity;

@RestController
@ExposesResourceFor(Customer.class)
@RequestMapping("/customers")
class CustomerController {

    @GetMapping
    ResponseEntity<Void> all() {
        // Collection handling is omitted in this mapping example.
        return ResponseEntity.ok().build();
    }

    @GetMapping("/{id}")
    ResponseEntity<Void> one(@PathVariable("id") Long id) {
        // Item handling is omitted in this mapping example.
        return ResponseEntity.ok().build();
    }
}
```

When `EntityLinks` is enabled, other components can create links using `Customer.class` without knowing the controller's name. If the collection path changes from `/customers` to `/clients`, updating the controller mapping is reflected in the links resolved by the implementation.

Key points to keep right:

- `@ExposesResourceFor` must point to the domain type that the controller actually manages.
- The class-level mapping defines the collection resource.
- The item mapping must extend the collection path and accept the ID via a path variable.
- The controller must be in the `ApplicationContext` scanned by `EntityLinks`.
- If multiple controllers expose the same entity type or mappings do not follow conventions, consider a custom implementation to avoid ambiguous mappings.

## 9. EntityLinks as an SPI

`EntityLinks` is not just a utility tied to controllers. It is also an SPI (*Service Provider Interface*) that allows multiple implementations to participate in link generation.

When `@EnableHypermediaSupport` registers the infrastructure, the bean injected as `EntityLinks` is typically `DelegatingEntityLinks`. It delegates requests to implementations registered in the `ApplicationContext`. `ControllerEntityLinks` is the default implementation for Spring MVC controllers; an application can add its own implementations by registering beans.

Example illustrating a custom implementation being registered:

```java
@Configuration
class CustomEntityLinksConfiguration {

    @Bean
    CustomOrderEntityLinks customOrderEntityLinks(/* dependencies */) {
        return new CustomOrderEntityLinks(/* dependencies */);
    }
}
```

`CustomOrderEntityLinks` needs to implement `EntityLinks` or extend an appropriate base class, and define how to build links for the entity types it supports. `DelegatingEntityLinks` uses the plugin mechanism to select the implementation whose `supports(type)` matches.

The SPI is useful when:

- URIs are stored in metadata or configuration instead of controller annotations.
- Resources are served by an external system or gateway.
- Certain domain types have URI structures that differ from the default convention.
- You need to change how links are generated without modifying components that inject `EntityLinks`.

Do not write a custom implementation if `ControllerEntityLinks` already satisfies your application's mapping conventions. A custom SPI requires tests for supported entity types, unsupported types, and invalid mapping cases.

## 10. Integrating with Spring Data REST via RepositoryEntityLinks

Spring Data REST provides `RepositoryEntityLinks`, an `EntityLinks` implementation that can build links based on repository mappings. This differs from `ControllerEntityLinks`, which reads Spring MVC controller mappings.

`RepositoryEntityLinks` fits when resources are exported by Spring Data REST and you need to create links to collections, items, pages, or search resources according to repository configuration. It understands customizations such as repository base paths and ID converters that an implementation looking only at controllers cannot infer on its own.

In an application with Spring Data REST, you can inject the specialized implementation when you need its extended API:

```java
import org.springframework.hateoas.Link;
import org.springframework.data.rest.webmvc.support.RepositoryEntityLinks;
import org.springframework.stereotype.Component;

@Component
class RepositoryLinkFactory {

    private final RepositoryEntityLinks repositoryLinks;

    RepositoryLinkFactory(RepositoryEntityLinks repositoryLinks) {
        this.repositoryLinks = repositoryLinks;
    }

    Link productSearchLink() {
        return repositoryLinks.linkToCollectionResource(Product.class);
    }
}
```

This example illustrates creating a collection link for an exported repository. `RepositoryEntityLinks` also has dedicated APIs to create links to paged resources and search resources. If you only need standard `EntityLinks` operations, depend on the interface; only inject `RepositoryEntityLinks` when you truly need Spring Data REST-specific features.

## 11. Limitations and considerations when using EntityLinks

`EntityLinks` currently targets Spring MVC. The Spring HATEOAS 3.1.2 documentation explicitly states that these implementations and SPI are not provided out of the box for Spring WebFlux because the original contract was designed around Spring MVC and does not yet model reactive types. If an application uses WebFlux, use the corresponding WebFlux link builder mechanisms or design a suitable abstraction yourself.

Additionally, keep in mind:

- **Does not query data:** `EntityLinks` only creates links; services/repositories still fetch entities.
- **Does not verify resource existence:** A URI can be generated from a type and ID even if that ID does not exist. The target endpoint must still handle `404`.
- **Does not replace authorization:** Published links are not an access control mechanism. The target endpoint must verify permissions when a request arrives.
- **Depends on registered mappings:** With `ControllerEntityLinks`, the controller must have `@ExposesResourceFor` and an appropriate mapping structure.
- **Avoid depending on concrete implementations unnecessarily:** Injecting the `EntityLinks` interface keeps code more flexible.
- **Relations must be explicit:** Link builders create URIs, while the relation must still be chosen according to the representation's semantics.

## 12. Testing EntityLinks

Tests should verify that `EntityLinks` is injected, resolves the right mapping for the entity type, and generates accurate URIs for collections and items. With MockMvc, you can verify links attached to responses.

Example of another controller using `EntityLinks` to return related order information:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record PaymentPreview(Long orderId) {}

@RestController
@RequestMapping("/payment-previews")
class PaymentPreviewController {

    private final EntityLinks entityLinks;

    PaymentPreviewController(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    @GetMapping("/{orderId}")
    EntityModel<PaymentPreview> preview(@PathVariable Long orderId) {
        PaymentPreview content = new PaymentPreview(orderId);

        return EntityModel.of(
                content,
                entityLinks.linkToItemResource(Order.class, orderId)
                        .withRel("order")
        );
    }
}
```

Testing the HAL response:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class EntityLinksIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void paymentPreviewContainsLinkToOrderItem() throws Exception {
        mockMvc.perform(get("/payment-previews/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.order.href", endsWith("/orders/42")));
    }
}
```

This example assumes `OrderController` is annotated with `@ExposesResourceFor(Order.class)`, `@EnableHypermediaSupport` is enabled, and `PaymentPreview` is a DTO with a constructor accepting `orderId`. There is no need to hardcode host or port in the assertion; checking the path suffix makes tests less environment-dependent.

In addition to HTTP tests, you can directly test cases such as:

- `linkToCollectionResource(Order.class)` produces the right collection URI.
- `linkToItemResource(Order.class, 42L)` produces the right item URI.
- `TypedEntityLinks<Order>` extracts the right ID from the object.
- An entity type unsupported by any implementation produces an appropriate error rather than returning an incorrect link.
- When a controller mapping changes, the new links reflect the updated mapping.
- If a custom implementation exists, `supports(type)` selects the right implementation.

## 13. Common pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Forgetting `@ExposesResourceFor` | `ControllerEntityLinks` does not recognize the controller's entity type. | Annotate the controller with the right domain type. |
| Controller does not follow collection/item conventions | Item links may not be inferred properly. | Use collection mappings and item methods with path variables according to convention. |
| Confusing `linkFor` with `linkTo` | Code uses the wrong type (builder vs. complete link). | Remember `linkFor...` returns `LinkBuilder`, while `linkTo...` returns `Link`. |
| Calling item link without passing an ID | Cannot determine the URI for a specific item. | Use an overload accepting an ID or `TypedEntityLinks` with an extractor. |
| Repeating `entity.getId()` in many places | Code is error-prone when the identifier retrieval changes. | Use `forType(Order::getId)`. |
| Injecting `ControllerEntityLinks` everywhere | Business components become locked to the controller implementation. | Inject the `EntityLinks` interface. |
| Assuming EntityLinks checks entity existence | Links may point to non-existent IDs. | Use services/repositories and let endpoints handle `404`. |
| Using EntityLinks for WebFlux | No equivalent default implementation exists in current Spring HATEOAS. | Use appropriate reactive APIs or a custom abstraction. |

## 14. Adoption workflow

When you need to create links by entity type, follow this sequence:

1. Identify the domain type exposed by the controller or repository.
2. If using a Spring MVC controller, annotate it with `@ExposesResourceFor` and declare collection/item mappings by convention.
3. Enable `@EnableHypermediaSupport` to register the infrastructure and inject `EntityLinks`.
4. Use `linkToCollectionResource` for collections or `linkToItemResource` for a single item.
5. Use `linkFor` or `linkForItemResource` if you need to further customize the URI via a builder.
6. Use `forType` to centralize the identifier extractor when creating multiple links for the same entity type.
7. If URIs are based on repository mappings, consider `RepositoryEntityLinks`; if you have a custom structure, register an appropriate SPI implementation.
8. Test collection URIs, item URIs, relations, and unsupported entity type cases.

`EntityLinks` allows an application to request links in domain language rather than by controller names or URL strings. When mappings are declared accurately and the right implementation is selected, components such as assemblers, payment services, or aggregate controllers can consistently generate collection and item links while reducing coupling to internal web structures.

## References

- [Spring HATEOAS – Using the EntityLinks interface](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.entity-links)
- [Spring HATEOAS – EntityLinks API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/EntityLinks.html)
- [Spring HATEOAS – ControllerEntityLinks API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/ControllerEntityLinks.html)
- [Spring HATEOAS – ExposesResourceFor API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/ExposesResourceFor.html)
- [Spring HATEOAS – TypedEntityLinks API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/TypedEntityLinks.html)
- [Spring Data REST – RepositoryEntityLinks API](https://docs.spring.io/spring-data/rest/docs/current/api/org/springframework/data/rest/webmvc/support/RepositoryEntityLinks.html)