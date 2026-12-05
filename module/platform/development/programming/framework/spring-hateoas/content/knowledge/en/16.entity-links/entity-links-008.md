# Registering EntityLinks

`EntityLinks` is a Spring HATEOAS abstraction that lets you create links to resources based on domain types rather than directly referencing controller classes or manually assembling URIs. For Spring HATEOAS to locate an entity's endpoints, the controller must declare the resource type it exposes using `@ExposesResourceFor` and follow collection/item mapping conventions. In a Spring MVC application, `@EnableHypermediaSupport` registers the hypermedia infrastructure and default `EntityLinks` implementations so `EntityLinks` can be injected into services or other controllers.

For example, `OrderController` exposes the `Order` resource at `/orders`. A payment controller only needs to call `entityLinks.linkToItemResource(Order.class, orderId)` to obtain a link to the corresponding order. When `OrderController`'s mapping changes, callers using `EntityLinks` still reference the `Order` type and continue getting URIs from controller metadata.

## Objectives

After this lesson, you will be able to:

- Explain the roles of `EntityLinks` and `ControllerEntityLinks`.
- Enable hypermedia support with `@EnableHypermediaSupport`.
- Annotate controllers with `@ExposesResourceFor` and declare collection/item mappings.
- Inject `EntityLinks` to create links to collection or item resources.
- Use `TypedEntityLinks` to reuse ID extraction logic.
- Register a custom `EntityLinks` implementation when mappings do not follow default conventions.
- Test bean registration and URIs generated from controller mappings.

## What problem does EntityLinks solve?

When creating a link to a resource, calling code often does not need to know which controller handles that resource. For instance, `PaymentController` needs to link to the paid order. If this controller directly references `OrderController`, components become coupled to how controllers are structured. If it manually concatenates `"/orders/" + orderId`, the path gets duplicated across many places.

`EntityLinks` allows requesting links based on entity type:

```java
Link orderLink = entityLinks.linkToItemResource(Order.class, 42L);
Link ordersLink = entityLinks.linkToCollectionResource(Order.class);
```

Spring HATEOAS finds the controller managing `Order`, reads its mappings, and constructs links to the collection or item resource. `EntityLinks` serves as an abstraction between callers needing links and controllers exposing resources.

## Enabling hypermedia infrastructure

In plain Spring MVC configuration, add `@EnableHypermediaSupport` to a `@Configuration` class. Example selecting HAL as the hypermedia format:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

This annotation registers the infrastructure components required for the chosen format. For `EntityLinks`, Spring HATEOAS creates a `DelegatingEntityLinks` and registers the `EntityLinks` implementations present in the `ApplicationContext`. The key default implementation is `ControllerEntityLinks`, which discovers controllers annotated with `@ExposesResourceFor`.

The registration flow can be visualized as follows:

```mermaid
flowchart TD
    A[EnableHypermediaSupport] --> B[Register hypermedia infrastructure]
    B --> C[DelegatingEntityLinks]
    B --> D[ControllerEntityLinks]
    D --> E[Scan controllers in ApplicationContext]
    E --> F[Read ExposesResourceFor and mappings]
    F --> C
    C --> G[Inject EntityLinks into application beans]
```

In a Spring Boot application using `spring-boot-starter-hateoas`, Boot's auto-configuration typically already provides hypermedia configuration. Current Spring Boot documentation states that auto-configuration replaces the need for `@EnableHypermediaSupport` in standard cases. Only add the annotation when you intentionally take control over hypermedia configuration; using the annotation hands configuration authority to Spring HATEOAS and changes how Boot customizes `JsonMapper`.

Gradle dependencies for a Spring MVC application:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-hateoas'
}
```

## Annotating controllers with `@ExposesResourceFor`

`ControllerEntityLinks` needs to know which controller exposes collection and item resources for a domain type. Place `@ExposesResourceFor(Order.class)` on the controller, declare a class-level mapping for the collection, and declare a method mapping with a path variable for the item.

```java
import java.util.List;

import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    List<OrderView> all() {
        return orders.findAll().stream()
            .map(OrderView::from)
            .toList();
    }

    @GetMapping("/{id}")
    OrderView one(@PathVariable("id") Long id) {
        return OrderView.from(orders.findById(id));
    }
}
```

In this example:

- `@ExposesResourceFor(Order.class)` declares the entity type managed by the controller.
- `@RequestMapping("/orders")` is the root mapping of the collection resource.
- `@GetMapping` on the `all()` method exposes the collection resource.
- `@GetMapping("/{id}")` exposes the item resource with a path variable identifying the order.

This is the convention `ControllerEntityLinks` uses to infer URIs. The controller must reside in the `ApplicationContext` where hypermedia is configured. If the controller lacks `@ExposesResourceFor`, the item mapping lacks a path variable, or the URI structure diverges from this convention, `ControllerEntityLinks` may fail to recognize the entity type.

Minimal data types and service contract used in the example:

```java
import java.util.List;

record Order(Long id, String status) {
}

record OrderView(Long id, String status) {
    static OrderView from(Order order) {
        return new OrderView(order.id(), order.status());
    }
}

interface OrderService {
    List<Order> findAll();
    Order findById(Long id);
}
```

## Injecting EntityLinks and creating links

After enabling hypermedia support and declaring the controller, `EntityLinks` can be injected into any bean in the same application context:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/payments")
class PaymentController {

    private final EntityLinks entityLinks;

    PaymentController(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    @GetMapping("/orders/{orderId}/link")
    EntityModel<PaymentView> orderLink(@PathVariable Long orderId) {
        PaymentView payment = new PaymentView(orderId, "PENDING");

        Link order = entityLinks
            .linkToItemResource(Order.class, orderId)
            .withRel("order");

        Link orders = entityLinks
            .linkToCollectionResource(Order.class)
            .withRel("orders");

        return EntityModel.of(payment, order, orders);
    }
}

record PaymentView(Long orderId, String status) {
}
```

`linkToItemResource(Order.class, orderId)` creates a link to the specific order. `linkToCollectionResource(Order.class)` creates a link to the collection of orders. Returned links carry the implementation's default relation; in the payment representation, the example changes the relations to `order` and `orders` to reflect their role in that context.

Notice that `PaymentController` does not need to import or reference `OrderController.class`. It only depends on the `Order` domain type and the `EntityLinks` abstraction. If the collection path changes from `/orders` to `/sales/orders`, callers using `EntityLinks` still request links for `Order` and receive URIs from the updated mapping.

## Commonly used EntityLinks APIs

| API | Result | Use case |
|---|---|---|
| `linkFor(Order.class)` | `LinkBuilder` | Create a builder for the collection resource and append segments or parameters |
| `linkToCollectionResource(Order.class)` | `Link` | Create a complete link to the collection resource |
| `linkToItemResource(Order.class, id)` | `Link` | Create a complete link to the item resource |
| `forType(Order::id)` | `TypedEntityLinks<Order>` | Bind an ID extraction method for reuse when building item links |

Methods starting with `linkFor...` return a builder that can be extended further. Methods starting with `linkTo...` return a fully constructed `Link`.

Example using `linkFor(...)` to append a path segment:

```java
import org.springframework.hateoas.server.LinkBuilder;

LinkBuilder orderBuilder = entityLinks.linkFor(Order.class);

Link order = orderBuilder
    .slash(42L)
    .withSelfRel();
```

In standard cases, prefer `linkToItemResource` because it clearly expresses the intent to build an item resource link and accepts the ID directly.

## Using TypedEntityLinks to reuse an ID extractor

If multiple places need to create links for the same entity type, you may end up repeating how the ID is extracted. `TypedEntityLinks<T>` allows registering the ID extractor function once:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.TypedEntityLinks;
import org.springframework.stereotype.Component;

@Component
class OrderLinkFactory {

    private final TypedEntityLinks<Order> orderLinks;

    OrderLinkFactory(EntityLinks entityLinks) {
        this.orderLinks = entityLinks.forType(Order::id);
    }

    Link self(Order order) {
        return orderLinks.linkToItemResource(order);
    }
}
```

`forType(Order::id)` creates a link helper object that knows how to extract the ID from an `Order`. Afterward, `linkToItemResource(order)` only requires the entity without passing the ID every time. This is helpful when an assembler or multiple services create links to the same resource type.

## Registering a custom EntityLinks implementation

`ControllerEntityLinks` works well when controllers follow collection/item mapping conventions. If an API uses a more complex structure—such as deeply nested URIs or IDs encoded with custom rules—you can provide an application-specific `EntityLinks` implementation.

Declare the custom implementation as a Spring bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CustomEntityLinksConfiguration {

    @Bean
    MyEntityLinks myEntityLinks(OrderUriPolicy uriPolicy) {
        return new MyEntityLinks(uriPolicy);
    }
}
```

`MyEntityLinks` is an application-defined class implementing `EntityLinks`; `OrderUriPolicy` is a component containing custom URI generation rules. When `@EnableHypermediaSupport` registers `DelegatingEntityLinks`, any `EntityLinks` implementations registered as beans are included in the delegation mechanism. Spring Data REST also provides `RepositoryEntityLinks`, which uses repository mappings to build links to resources exposed by Spring Data REST.

When writing a custom implementation, you can extend `AbstractEntityLinks` to reduce boilerplate. Clearly define which entity types the implementation supports and ensure collection/item links stay consistent with the API contract. If you only need to adjust a controller's URI within standard conventions, consider updating the controller mapping before creating a custom SPI.

## EntityLinks and Spring WebFlux

`EntityLinks` is currently designed primarily for Spring MVC. Current Spring HATEOAS documentation explicitly notes that these `EntityLinks` implementations and SPI are not provided out of the box for Spring WebFlux applications, because the contract does not yet account for Reactor return types. If an application uses WebFlux, create links using `WebFluxLinkBuilder` inside reactive pipelines or pass `ServerWebExchange` appropriately.

Do not combine `spring-boot-starter-hateoas` meant for Spring MVC with `spring-boot-starter-webflux` in the same application under default configuration. For WebFlux, Spring Boot guides using the `spring-hateoas` dependency directly alongside the WebFlux starter.

## Testing EntityLinks registration

An integration test can verify that the `EntityLinks` bean is injected and item links point to `OrderController`'s mapping. The test endpoint calls `PaymentController`, which uses `EntityLinks` to look up `OrderController`'s mapping.

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class EntityLinksRegistrationTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void createsOrderLinkFromExposedControllerMapping() throws Exception {
        mockMvc.perform(get("/payments/orders/{orderId}/link", 42L)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.order.href", endsWith("/orders/42")))
            .andExpect(jsonPath("$._links.orders.href", endsWith("/orders")));
    }
}
```

This test requires `HypermediaConfiguration` or Spring Boot auto-configuration, `OrderController` and `PaymentController` registered, and `PaymentController` able to inject `EntityLinks`. `OrderService` is mocked because the test only checks mapping discovery, not order lookup logic. If the test uses `@WebMvcTest`, import the hypermedia configuration and include the entity-managing controller in the test slice. Also test cases where a controller lacks `@ExposesResourceFor` or has a non-conventional item mapping to catch configuration errors early.

## Common pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Adding `@ExposesResourceFor` without enabling hypermedia support | No `EntityLinks` bean available for injection | Use `@EnableHypermediaSupport` in plain Spring MVC or Boot auto-configuration |
| Forgetting `@ExposesResourceFor` | `ControllerEntityLinks` does not know which controller manages the entity | Annotate the controller with the exact domain type |
| Missing conventional collection or item mappings | Cannot generate collection/item links | Declare a class-level mapping and an item mapping with a path variable |
| Using a DTO instead of the exposed domain type | `EntityLinks` cannot find a matching controller | Pass the exact class declared in `@ExposesResourceFor` |
| Complex API mappings still expected to be inferred by `ControllerEntityLinks` | Links may fail to generate properly | Use a custom `EntityLinks` implementation or an appropriate builder |
| Trying to use EntityLinks in WebFlux | No equivalent reactive implementation provided out of the box | Use `WebFluxLinkBuilder` |
| Adding `@EnableHypermediaSupport` in Boot without considering auto-configuration | May alter Boot's default JSON mapper configuration | Only take manual control of configuration when clearly needed |

## Key takeaways

To register `EntityLinks` for Spring MVC, enable the infrastructure with `@EnableHypermediaSupport` or use Spring Boot's corresponding auto-configuration. Annotate entity-managing controllers with `@ExposesResourceFor`, place the collection mapping at the class level, and place the item mapping with a path variable at the method level. `ControllerEntityLinks` uses that metadata to provide collection/item links through the `EntityLinks` bean. Callers simply invoke `linkToCollectionResource` or `linkToItemResource` by domain type without depending directly on controllers. When mappings deviate from convention, register a custom `EntityLinks` implementation; with WebFlux, use `WebFluxLinkBuilder` instead of this SPI.

## References

- [Spring HATEOAS – Using the EntityLinks interface](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.entity-links)
- [Spring HATEOAS – ControllerEntityLinks API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/ControllerEntityLinks.html)
- [Spring HATEOAS – EnableHypermediaSupport API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/EnableHypermediaSupport.html)
- [Spring Boot – Spring HATEOAS auto-configuration](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)