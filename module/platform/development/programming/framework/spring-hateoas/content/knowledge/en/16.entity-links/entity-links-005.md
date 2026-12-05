# EntityLinks in controllers

`EntityLinks` is a Spring HATEOAS abstraction that creates links to resources based on the domain type exposed by a controller. Instead of letting one controller know the name and mappings of another controller, an application can ask `EntityLinks` to build a link to a collection or item resource by passing the resource type and its identifier.

For example, `PaymentController` needs to return a link to the related order. Calling `linkTo(methodOn(OrderController.class).one(orderId))` directly makes the payment controller depend on the `OrderController` class. With `EntityLinks`, it only needs to call `entityLinks.linkToItemResource(Order.class, orderId)`. The controller managing `Order` is annotated with `@ExposesResourceFor(Order.class)`, and Spring HATEOAS maps that domain type to the URI exposed by the controller.

This approach decouples resource usage from the details of the controller handling it. It is particularly useful when multiple controllers or assemblers need to build links to the same resource type, or when you want to reorganize controllers while keeping a consistent link-building API.

After this lesson, you will be able to:

- Explain the role of `EntityLinks` and how it differs from `WebMvcLinkBuilder`.
- Annotate controllers with `@ExposesResourceFor` to expose a resource type.
- Enable hypermedia infrastructure and inject `EntityLinks`.
- Create links to collection resources and item resources.
- Use `EntityLinks` in controllers and assemblers to link resources together.
- Use `TypedEntityLinks` to reuse identifier extraction logic.
- Recognize URI structures that `ControllerEntityLinks` can derive.
- Test mappings between domain types and controllers.

## 1. Why is EntityLinks needed?

Suppose an e-commerce system has two resources: `Order` and `Payment`. A payment always references an order. When returning payment details, the API wants to provide a link to the corresponding order.

If building the link directly from the controller:

~~~java
Link orderLink = linkTo(
    methodOn(OrderController.class).one(payment.getOrderId())
).withRel("order");
~~~

This approach is valid, but `PaymentController` must know `OrderController`. As an application grows to many controllers or undergoes controller restructuring, direct class references can spread throughout the codebase.

Using `EntityLinks`:

~~~java
Link orderLink = entityLinks
    .linkToItemResource(Order.class, payment.getOrderId())
    .withRel("order");
~~~

Here, the code only specifies the `Order` domain type and its ID. `EntityLinks` finds an implementation that knows how to generate a URI for that type. With Spring MVC, the default implementation is `ControllerEntityLinks`, which uses metadata from controllers exposing resources via `@ExposesResourceFor`.

The difference in responsibilities:

| Link-building approach | Depends on | Best suited when |
|---|---|---|
| `WebMvcLinkBuilder.linkTo(methodOn(...))` | Specific controller class and method | A link to a specific endpoint or action is needed |
| `EntityLinks` | Domain type and resource mapping infrastructure | A link to a conventional collection or item resource is needed |
| URI from configuration | Address managed by an external system | Linking to external services or documentation |

`EntityLinks` does not replace all link builders. It solves locating collection and item resources by domain type. For action endpoints such as `cancel`, `approve`, or `publish`, `WebMvcLinkBuilder` remains useful because those operations are not necessarily conventional item resources.

## 2. Exposing a resource type with @ExposesResourceFor

So that `ControllerEntityLinks` can locate the controller managing a domain type, the controller must declare `@ExposesResourceFor`.

Example:

~~~java
@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/orders")
public class OrderController {

    @GetMapping
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        // ...
    }

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(
            @PathVariable("id") UUID id) {
        // ...
    }
}
~~~

Key imports for the controller:

~~~java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
~~~

The annotation:

~~~java
@ExposesResourceFor(Order.class)
~~~

indicates that this controller exposes collection and item resources for the `Order` type.

Parts of the mapping:

- `@ExposesResourceFor(Order.class)` binds the domain type to the controller.
- `@RequestMapping("/orders")` defines the base URI of the collection.
- `@GetMapping` or another method-level HTTP mapping handles the collection.
- `@GetMapping("/{id}")` exposes the item resource with an identifier in the path.

The controller needs a mapped method for the collection and a mapped method for the item resource with a path variable. This is the convention `ControllerEntityLinks` uses to derive URIs.

### 2.1. Distinguishing domain type and representation type

The value of `@ExposesResourceFor` is typically the domain type managed by the controller, such as `Order.class`. It does not have to be the DTO serialized in the response.

~~~java
@ExposesResourceFor(Order.class)
public class OrderController {
    // The response can return EntityModel<OrderRepresentation>
}
~~~

Here:

- `Order` is the type used to look up links.
- `OrderRepresentation` is the public data type in the response.
- `EntityModel<OrderRepresentation>` wraps the DTO together with hypermedia links.

This separation allows the API to evolve DTOs without changing how `EntityLinks` identifies resources.

### 2.2. Each resource type needs a clear mapping

If a domain type is exposed by multiple controllers with different URIs, lookup can become ambiguous or the implementation may not know which mapping to choose. Clearly identify which controller owns the canonical collection and item resources for that type.

If the system has multiple representations or multiple API versions for the same domain type, consider using distinct resource types, a custom `EntityLinks` implementation, or another abstraction to pick the appropriate endpoint for the context.

## 3. Enabling EntityLinks and injecting it into a controller

In Spring MVC configuration, enable hypermedia support with `@EnableHypermediaSupport`. Example using HAL:

~~~java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
public class HypermediaConfiguration {
}
~~~

Imports:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.HypermediaType;
~~~

When hypermedia support is enabled, Spring HATEOAS registers the default `EntityLinks` implementations. The foundational implementation for Spring MVC is `ControllerEntityLinks`; it inspects controllers in the `ApplicationContext` for `@ExposesResourceFor` and derives collection/item mappings.

You can inject the `EntityLinks` interface into a controller:

~~~java
@RestController
@RequestMapping("/payments")
public class PaymentController {

    private final EntityLinks entityLinks;

    public PaymentController(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }
}
~~~

Imports:

~~~java
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.LinkBuilder;
~~~

Inject the interface rather than instantiating `ControllerEntityLinks` directly. Using the interface allows Spring to choose the appropriate implementation and supports extensibility with other implementations.

If your Spring Boot application already configures hypermedia support through its active setup, use that configuration and avoid unnecessary duplicate registrations. The key requirement is that an `EntityLinks` bean exists in the `ApplicationContext` and annotated controllers are discovered.

## 4. Creating links to a collection resource

A collection resource represents a set of objects of the same type. Given the controller:

~~~java
@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/orders")
public class OrderController {

    @GetMapping
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        // ...
    }

    @GetMapping("/{id}")
    public EntityModel<OrderRepresentation> one(
            @PathVariable("id") UUID id) {
        // ...
    }
}
~~~

You can create a link builder to the collection:

~~~java
Link collection = entityLinks
    .linkFor(Order.class)
    .withRel(IanaLinkRelations.COLLECTION);
~~~

`linkFor(Order.class)` returns a `LinkBuilder` pointing to the collection resource of type `Order`. You can then choose the appropriate relation using `withRel(...)`.

An alternative returns a complete link directly:

~~~java
Link collection = entityLinks
    .linkToCollectionResource(Order.class)
    .withRel(IanaLinkRelations.COLLECTION);
~~~

`linkToCollectionResource(...)` returns a built `Link`. By API contract, the default relation is determined by the implementation and is typically `self`; if you need to represent a collection relation inside another resource, override it with an appropriate relation such as `collection`.

Standard relation import:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
~~~

Do not assume a collection link must always have the `self` relation or always have the `collection` relation. The meaning depends on where the link sits in the representation:

- When the response itself is the collection, the link to the collection typically uses `self`.
- When an item points back to the collection containing it, the `collection` relation expresses that relationship clearly.

## 5. Creating links to an item resource

An item resource is a member resource with its own identifier, such as `/orders/{id}`.

Use `linkForItemResource(...)` to obtain a `LinkBuilder`:

~~~java
LinkBuilder itemBuilder = entityLinks
    .linkForItemResource(Order.class, orderId);

Link self = itemBuilder.withSelfRel();
~~~

Or use `linkToItemResource(...)` to obtain a `Link` directly:

~~~java
Link self = entityLinks.linkToItemResource(Order.class, orderId);
~~~

By convention, a link to an item resource typically carries the `self` relation. You can change the relation when using the link inside another representation:

~~~java
Link orderLink = entityLinks
    .linkToItemResource(Order.class, orderId)
    .withRel("order");
~~~

This is often useful when another resource references an order. For example, a payment representation may include an `order` link relation pointing to the order's item resource.

### 5.1. Comparing the main methods

| Method | Return type | Purpose |
|---|---|---|
| `linkFor(Order.class)` | `LinkBuilder` | Create a link builder to the collection |
| `linkForItemResource(Order.class, id)` | `LinkBuilder` | Create a link builder to the item |
| `linkToCollectionResource(Order.class)` | `Link` | Create a complete collection link |
| `linkToItemResource(Order.class, id)` | `Link` | Create a complete item link |

Methods starting with `linkFor...` return a builder so you can append path segments or relations. Methods starting with `linkTo...` return a `Link` ready to attach to a representation.

## 6. Using EntityLinks in another controller

A practical case is a controller handling one resource that needs to create links to another resource. For instance, `PaymentController` returns a payment along with a link to the order.

Suppose these DTOs exist:

~~~java
public record PaymentRepresentation(
    UUID id,
    BigDecimal amount,
    String status
) {}

public record CreatePaymentRequest(
    UUID orderId,
    BigDecimal amount
) {}
~~~

The controller exposes the payment resource and uses `EntityLinks` to create links to both payment and order:

~~~java
@RestController
@ExposesResourceFor(Payment.class)
@RequestMapping("/payments")
public class PaymentController {

    private final PaymentService service;
    private final EntityLinks entityLinks;

    public PaymentController(
            PaymentService service,
            EntityLinks entityLinks) {
        this.service = service;
        this.entityLinks = entityLinks;
    }

    @PostMapping
    public EntityModel<PaymentRepresentation> create(
            @RequestBody CreatePaymentRequest request) {

        Payment payment = service.create(request);

        Link self = entityLinks.linkToItemResource(
            Payment.class,
            payment.getId()
        );

        Link order = entityLinks.linkToItemResource(
            Order.class,
            payment.getOrderId()
        ).withRel("order");

        return EntityModel.of(
            new PaymentRepresentation(
                payment.getId(),
                payment.getAmount(),
                payment.getStatus().name()
            ),
            self,
            order
        );
    }

    @GetMapping("/{id}")
    public EntityModel<PaymentRepresentation> one(@PathVariable("id") UUID id) {
        Payment payment = service.getRequired(id);

        return EntityModel.of(
            new PaymentRepresentation(
                payment.getId(),
                payment.getAmount(),
                payment.getStatus().name()
            ),
            entityLinks.linkToItemResource(Payment.class, id),
            entityLinks.linkToItemResource(Order.class, payment.getOrderId())
                .withRel("order")
        );
    }
}
~~~

The controller does not need to import or call `OrderController`. It only knows that `Order.class` is an exposed resource type. Spring HATEOAS finds the controller annotated with `@ExposesResourceFor(Order.class)` and constructs the href from that controller's mapping.

In the example, `PaymentController` is also annotated with `@ExposesResourceFor(Payment.class)` because it exposes the item resource for `Payment`. Thus, the payment's self link can be created with `entityLinks.linkToItemResource(Payment.class, payment.getId())`.

### 6.1. Key imports

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
~~~

The example assumes types `Payment`, `Order`, `PaymentService`, and their accessor methods are already defined in the application.

## 7. Using EntityLinks in an assembler

If multiple responses need to create links to the same resource type, you can inject `EntityLinks` into an assembler rather than repeating logic in controllers.

~~~java
@Component
public class PaymentModelAssembler {

    private final EntityLinks entityLinks;

    public PaymentModelAssembler(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    public EntityModel<PaymentRepresentation> toModel(Payment payment) {
        Link self = entityLinks.linkToItemResource(
            Payment.class,
            payment.getId()
        );

        Link order = entityLinks.linkToItemResource(
            Order.class,
            payment.getOrderId()
        ).withRel("order");

        return EntityModel.of(
            new PaymentRepresentation(
                payment.getId(),
                payment.getAmount(),
                payment.getStatus().name()
            ),
            self,
            order
        );
    }
}
~~~

The controller now only coordinates:

~~~java
@GetMapping("/{id}")
public EntityModel<PaymentRepresentation> one(
        @PathVariable UUID id) {
    return assembler.toModel(service.getRequired(id));
}
~~~

Benefits of this organization:

- Rules for converting `Payment` into a representation are centralized.
- Links to `Payment` and `Order` are built using the same mechanism.
- The controller does not need to know the URI structure of the controller managing `Order`.
- The assembler can be unit tested independently by mocking `EntityLinks`.

Not every link has to live inside an assembler. For an action that only appears on a single endpoint, either the controller or the assembler can create the corresponding link. Choose the placement that keeps presentation logic reusable and easy to test.

## 8. TypedEntityLinks and declaring the identifier once

When frequently generating links for the same domain type, an application might repeat passing the class and ID:

~~~java
entityLinks.linkToItemResource(Order.class, order.getId());
entityLinks.linkToItemResource(Order.class, anotherOrder.getId());
~~~

`EntityLinks.forType(...)` creates a `TypedEntityLinks<T>` bound to an ID extraction function. For example:

~~~java
TypedEntityLinks<Order> orderLinks =
    entityLinks.forType(Order::getId);
~~~

Import for the typed variant:

~~~java
import org.springframework.hateoas.server.TypedEntityLinks;
~~~

Then:

~~~java
Link self = orderLinks.linkToItemResource(order);
~~~

The `Order::getId` function is declared once; each time you build a link, you only need to pass the `Order` object.

It can be used inside an assembler:

~~~java
@Component
public class OrderModelAssembler {

    private final TypedEntityLinks<Order> orderLinks;

    public OrderModelAssembler(EntityLinks entityLinks) {
        this.orderLinks = entityLinks.forType(Order::getId);
    }

    public EntityModel<OrderRepresentation> toModel(Order order) {
        return EntityModel.of(
            new OrderRepresentation(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
            ),
            orderLinks.linkToItemResource(order)
        );
    }
}
~~~

If you need both explicit type information and the ability to build collection links, the API provides an overload `forType(Order.class, Order::getId)` returning `ExtendedTypedEntityLinks<Order>`. Pick the typed form matching the needs of your assembler and controller.

Typed links are useful when ID extraction has complex rules or is used in many places. If you only build one or two links, calling `linkToItemResource(Order.class, id)` directly may be easier to read.

## 9. Parameterized mappings at the controller level

`ControllerEntityLinks` derives URIs from declared mapping structures. For collection mappings without path variables, you can call:

~~~java
entityLinks.linkFor(Order.class)
~~~

If the class-level mapping contains a variable, for example:

~~~java
@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/customers/{customerId}/orders")
public class CustomerOrderController {
    // ...
}
~~~

then you must supply values for the URI template when building the collection link:

~~~java
LinkBuilder collection = entityLinks.linkFor(
    Order.class,
    customerId
);

Link collectionLink = collection.withRel(IanaLinkRelations.COLLECTION);
~~~

`linkFor(Class, Object... parameters)` accepts parameters to expand the URI template of the controller mapping. For an item resource nested under that collection, you can append the ID to the builder:

~~~java
Link item = entityLinks
    .linkFor(Order.class, customerId)
    .slash(orderId)
    .withSelfRel();
~~~

This relies on the convention that the collection path takes parent parameters and the item ID is the next path segment. Test the actual mappings, especially when routes have multiple path variables or nested structures.

For complex URIs that do not follow conventions supported by `ControllerEntityLinks`, use `WebMvcLinkBuilder` for the specific endpoint or register a custom `EntityLinks` implementation.

## 10. Limitations and extending EntityLinks

`ControllerEntityLinks` relies on specific mapping conventions. A controller needs:

1. `@ExposesResourceFor(DomainType.class)`.
2. A class-level mapping as the base URI of the collection.
3. At least one mapped method handling the collection.
4. A mapped method for the item resource with an identifier path variable.

If a controller does not follow this structure, the default `EntityLinks` may not be able to derive links. When a domain type is not registered or no implementation supports it, the call may throw `IllegalArgumentException`.

You can check whether an implementation supports a resource type before calling it:

~~~java
if (!entityLinks.supports(Order.class)) {
    throw new IllegalStateException(
        "No EntityLinks mapping registered for Order"
    );
}
~~~

### 10.1. EntityLinks is an SPI

`EntityLinks` is a Service Provider Interface. Default hypermedia configuration provides `DelegatingEntityLinks`, which aggregates implementations registered in the `ApplicationContext`. `ControllerEntityLinks` is the foundational implementation for Spring MVC controllers.

An application can register a custom implementation when URIs are managed by another source, such as:

- Repository-based resource mappings.
- A gateway or API registry.
- A domain URI structure that does not follow default controller conventions.
- A system with multiple representations for the same domain type.

Example configuring a custom implementation:

~~~java
@Configuration
public class CustomEntityLinksConfiguration {

    @Bean
    CustomOrderEntityLinks customOrderEntityLinks() {
        return new CustomOrderEntityLinks();
    }
}
~~~

`CustomOrderEntityLinks` needs to implement `EntityLinks` or extend a suitable base implementation. When properly registered in the `ApplicationContext`, the delegating mechanism can select the implementation supporting the corresponding domain type.

There is no need to write a custom implementation if `ControllerEntityLinks` already satisfies your application's URI conventions.

### 10.2. Limitations with WebFlux

`EntityLinks` was originally designed for Spring Web MVC. Spring HATEOAS does not currently provide equivalent built-in `EntityLinks` implementations for Spring WebFlux. If an application uses WebFlux, consider link builder APIs meant for WebFlux or an implementation suited to a reactive architecture.

## 11. Testing EntityLinks

Tests should confirm that domain types map to the expected collection and item URIs. An integration test can initialize the `ApplicationContext` with hypermedia support and the annotated controllers.

~~~java
@SpringBootTest
class EntityLinksIntegrationTest {

    @Autowired
    EntityLinks entityLinks;

    @Test
    void createsItemLinkForOrderType() {
        Link link = entityLinks.linkToItemResource(
            Order.class,
            42L
        );

        assertThat(link.getHref()).endsWith("/orders/42");
    }

    @Test
    void createsCollectionLinkForOrderType() {
        Link link = entityLinks.linkToCollectionResource(Order.class);

        assertThat(link.getHref()).endsWith("/orders");
    }
}
~~~

The example assumes the controller managing `Order` has collection mapping `/orders`, item mapping `/orders/{id}`, and the test context enables `@EnableHypermediaSupport`. The link's default relation is determined by the implementation; if you need to check a specific relation, set it in code or assert against the contract published by your application.

Key imports:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;

import static org.assertj.core.api.Assertions.assertThat;
~~~

### 11.1. Testing unregistered resource types

If an application has many domain types, test which types are supported:

~~~java
assertThat(entityLinks.supports(Order.class)).isTrue();
assertThat(entityLinks.supports(UnmappedResource.class)).isFalse();
~~~

Do not merely assert that a JSON response contains an `href` field. Confirm that the link points to the exact mapping exposed by the controller, especially when there are multiple controllers and multiple resource types.

### 11.2. Testing via HAL responses

In addition to testing `EntityLinks` directly, you can verify that controller responses contain the expected relations and hrefs:

Suppose the test injects `MockMvc` and required services are configured or mocked:

~~~java
mvc.perform(get("/payments/{id}", paymentId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
        .value(endsWith("/payments/" + paymentId)))
    .andExpect(jsonPath("$._links.order.href")
        .value(endsWith("/orders/" + orderId)));
~~~

Commonly used imports for HTTP tests:

~~~java
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

This confirms that `EntityLinks` is properly integrated into the controller or assembler and links are serialized in HAL as expected.

## 12. Common pitfalls when using EntityLinks

| Pitfall | Consequence | How to fix |
|---|---|---|
| Forgetting `@ExposesResourceFor` | The controller is not recognized for the domain type | Annotate the controller managing the resource |
| Declaring only an item mapping, missing collection mapping | Cannot derive the collection resource by convention | Declare the collection mapping |
| Missing a method mapping with a path variable for the item | Cannot generate item resources as expected | Add an item mapping with an ID |
| Passing a DTO class instead of the exposed domain type | Mapping not found | Pass the exact type used in `@ExposesResourceFor` |
| Calling EntityLinks when hypermedia support is not enabled | No bean or no ControllerEntityLinks available | Configure `@EnableHypermediaSupport` appropriately |
| Using EntityLinks for arbitrary action endpoints | Does not properly represent action mappings | Use `WebMvcLinkBuilder` for specific methods |
| Assuming EntityLinks checks permissions automatically | Clients may see or invoke inappropriate actions | Conditionally emit links by permissions and enforce at endpoints |
| Using ControllerEntityLinks for WebFlux | No equivalent default implementation | Use WebFlux APIs or a custom implementation |
| Multiple controllers exposing the same domain type | Mapping can be ambiguous | Choose a single owning controller or use a custom EntityLinks |

## 13. Adoption workflow in an API

When adding `EntityLinks` to a Spring HATEOAS application, you can follow this sequence:

1. Identify the domain type your API wants to expose, such as `Order.class`.
2. Annotate the controller managing that type with `@ExposesResourceFor(Order.class)`.
3. Declare a class-level mapping for the collection and an item mapping with a path variable.
4. Enable hypermedia support so Spring registers `EntityLinks`.
5. Inject the `EntityLinks` interface into controllers or assemblers.
6. Use `linkToCollectionResource` or `linkFor` to build collection links.
7. Use `linkToItemResource` or `linkForItemResource` to build item links.
8. Choose appropriate relations based on the link's role in the representation.
9. Use `TypedEntityLinks` if you need to reuse ID extraction logic.
10. Use `WebMvcLinkBuilder` for action endpoints outside collection/item conventions.
11. Test domain types, hrefs, relations, and HAL responses.
12. Use a custom implementation if the URI structure does not fit default `ControllerEntityLinks`.

## 14. Conclusion

`EntityLinks` provides a way to create links based on domain types instead of directly depending on controller classes. With Spring MVC, `ControllerEntityLinks` reads controllers annotated with `@ExposesResourceFor`, combining collection and item mappings to build URIs. Methods `linkToCollectionResource`, `linkToItemResource`, `linkFor`, and `linkForItemResource` cover common link-building needs; `TypedEntityLinks` helps reuse identifier extraction functions.

When using `EntityLinks` in controllers or assemblers, one resource can reference another without knowing the target controller. This reduces coupling between controllers and centralizes resource-locating rules. Follow the mapping structure supported by the implementation, enable hypermedia support, test mappings, and use `WebMvcLinkBuilder` or custom implementations for cases outside conventions.

## References

- [Spring HATEOAS Reference — Using the EntityLinks interface](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.entity-links): enabling EntityLinks, ControllerEntityLinks, TypedEntityLinks, and SPI.
- [Spring HATEOAS API — EntityLinks](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/EntityLinks.html): methods for building collection and item links.
- [Spring HATEOAS API — ControllerEntityLinks](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/ControllerEntityLinks.html): mapping conventions and how controllers are discovered.
- [Spring HATEOAS API — ExposesResourceFor](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/ExposesResourceFor.html): annotation exposing the domain type managed by a controller.
