# Testing EntityLinks

`EntityLinks` is a Spring HATEOAS abstraction used to create links to resources by entity type and identifier. Instead of directly referencing a controller and handler like `WebMvcLinkBuilder`, code can request a link to an item or collection using the resource's class. This lets assemblers focus on the resource model without tightly coupling to controller names.

Because links are derived from controller mappings, testing `EntityLinks` must verify two things: that mappings are declared properly so the library finds the resource, and that generated links have the expected URIs and relations under the API contract. Unit tests with mocks help verify that an assembler calls the abstraction properly; integration tests with a Spring context confirm that real `EntityLinks` can resolve the application's mappings.

## 1. What does EntityLinks do?

`EntityLinks` resides in the `org.springframework.hateoas.server` package. Common operations include:

| Method | Purpose |
| --- | --- |
| `linkToItemResource(Order.class, id)` | Creates a link to a specific order by identifier |
| `linkToCollectionResource(Order.class)` | Creates a link to the orders collection |
| `linkToSearchResource(Order.class, searchName, ...)` | Creates a link to a search resource exposed for the resource type, if the controller has a matching mapping |

These methods return a `LinkBuilder`. You can attach a relation with `withSelfRel()` or `withRel(...)`, then add the link to an `EntityModel`, `CollectionModel`, or a subtype of `RepresentationModel`.

Example:

```java
Link item = entityLinks
        .linkToItemResource(Order.class, orderId)
        .withSelfRel();

Link collection = entityLinks
        .linkToCollectionResource(Order.class)
        .withRel("orders");
```

`EntityLinks` is commonly implemented by `ControllerEntityLinks`, which scans controller mappings to find where resources are exposed. Controllers must specify which resource type they expose using `@ExposesResourceFor`.

## 2. Declaring a controller so EntityLinks finds mappings

Example controller exposing the `Order` resource at `/orders`:

```java
import java.util.UUID;

import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
@ExposesResourceFor(Order.class)
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping
    List<Order> all() {
        return orderService.findAll();
    }

    @GetMapping("/{id}")
    Order one(@PathVariable UUID id) {
        return orderService.getRequired(id);
    }
}
```

`@ExposesResourceFor(Order.class)` declares that this controller represents the `Order` resource. The class-level mapping defines the collection path; the item mapping and path variable provide the path to a specific order. This metadata allows `ControllerEntityLinks` to associate the `Order` type with the corresponding endpoints.

In a complete example, import `java.util.List` and define `Order` and `OrderService` for your application. Methods returning entities directly only illustrate mappings; real APIs typically return DTOs or hypermedia representations to control exposed data.

## 3. Configuring HATEOAS in the test context

When using Spring Boot with the HATEOAS starter, auto-configuration usually registers the hypermedia infrastructure for the application. In plain Spring configuration, you can enable hypermedia support with `@EnableHypermediaSupport`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HateoasConfiguration {
}
```

Integration tests should boot a context containing controllers annotated with `@ExposesResourceFor` and the corresponding HATEOAS configuration. If you only mock `EntityLinks`, tests cannot verify mapping discovery, path assembly, or actual configuration.

## 4. Testing item and collection links with real EntityLinks

In a Spring Boot application, you can use `@SpringBootTest` to inject a real `EntityLinks` bean:

```java
import java.net.URI;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class EntityLinksIntegrationTest {

    @Autowired
    EntityLinks entityLinks;

    @Test
    void createsSelfLinkForAnOrder() {
        UUID id = UUID.fromString(
                "f9b36b7a-9a10-4d21-9b53-0d9e8a2c0001");

        Link link = entityLinks
                .linkToItemResource(Order.class, id)
                .withSelfRel();

        URI uri = URI.create(link.getHref());

        assertThat(link.getRel()).isEqualTo(IanaLinkRelations.SELF);
        assertThat(uri.getPath()).endsWith("/orders/" + id);
    }

    @Test
    void createsLinkForTheOrderCollection() {
        Link link = entityLinks
                .linkToCollectionResource(Order.class)
                .withRel("orders");

        URI uri = URI.create(link.getHref());

        assertThat(link.getRel().value()).isEqualTo("orders");
        assertThat(uri.getPath()).endsWith("/orders");
    }
}
```

The assertions check the relation and path rather than hardcoding the full host, scheme, or port. When tests run inside a request context, URIs may include the test environment's origin; without a request context, URI construction also depends on link builder configuration. If the contract requires absolute links, add assertions for `uri.isAbsolute()`, scheme, and host in a test with an explicitly configured base URI.

The example assumes the application initializes an `EntityLinks` bean, `OrderController`, and the `Order` type. If the test cannot find the mapping, verify that the controller is within component scan/test context and annotated with `@ExposesResourceFor(Order.class)`.

## 5. Testing EntityLinks through an assembler

In applications, assemblers commonly use `EntityLinks` to build links for representations:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler {

    private final EntityLinks entityLinks;

    OrderModelAssembler(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    EntityModel<OrderRepresentation> toModel(Order order) {
        Link self = entityLinks
                .linkToItemResource(Order.class, order.getId())
                .withSelfRel();

        Link orders = entityLinks
                .linkToCollectionResource(Order.class)
                .withRel("orders");

        return EntityModel.of(OrderRepresentation.from(order), self, orders);
    }
}
```

You can test the assembler at two levels:

- Unit tests mock `EntityLinks` to confirm the assembler requests the right resource type and ID, then adds the returned links to the model.
- Integration tests use real `EntityLinks` to confirm controller mappings are discovered and URIs are built accurately.

These two test levels answer different questions. Unit tests are fast and isolated, yet mocks can be stubbed to return valid-looking URIs even when real mappings are broken. Integration tests verify actual configuration and mappings, at the cost of starting a Spring context.

## 6. Unit testing an assembler with mocked EntityLinks

If you only want to verify the assembler's conversion logic, you can mock `EntityLinks` and `LinkBuilder`. Example using Mockito:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.LinkBuilder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class OrderModelAssemblerTest {

    @Test
    void addsSelfLinkFromEntityLinks() {
        UUID id = UUID.randomUUID();
        EntityLinks entityLinks = mock(EntityLinks.class);
        LinkBuilder itemBuilder = mock(LinkBuilder.class);
        LinkBuilder collectionBuilder = mock(LinkBuilder.class);
        Link self = Link.of("/orders/" + id).withSelfRel();
        Link orders = Link.of("/orders").withRel("orders");

        when(entityLinks.linkToItemResource(Order.class, id))
                .thenReturn(itemBuilder);
        when(itemBuilder.withSelfRel()).thenReturn(self);
        when(entityLinks.linkToCollectionResource(Order.class))
                .thenReturn(collectionBuilder);
        when(collectionBuilder.withRel("orders")).thenReturn(orders);

        OrderModelAssembler assembler = new OrderModelAssembler(entityLinks);
        EntityModel<OrderRepresentation> model =
                assembler.toModel(OrderFixture.orderWithId(id));

        assertThat(model.getLink(IanaLinkRelations.SELF)).contains(self);
        verify(entityLinks).linkToItemResource(Order.class, id);
        verify(entityLinks).linkToCollectionResource(Order.class);
    }
}
```

`OrderFixture.orderWithId(...)` is a project fixture that creates an order with the given ID. This test confirms the assembler calls `linkToItemResource` with `Order.class` and the matching ID, then attaches the `self` link to the model. Because both `EntityLinks` and `LinkBuilder` are mocks, this test does not verify actual controller mappings.

When using Mockito across different Spring HATEOAS versions, check the exact return type of `LinkBuilder` in your project's dependencies. If APIs or generic types vary by version, adjust mock declarations to match the real signatures instead of using unsafe casts.

## 7. Testing HAL responses with MockMvc

Testing `EntityLinks` at the context level verifies the URI builder, while testing the controller verifies that links appear properly in the serialized response. With Spring MVC, use `MockMvc`:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerHateoasTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesSelfLinkForOrder() throws Exception {
        UUID id = UUID.fromString(
                "f9b36b7a-9a10-4d21-9b53-0d9e8a2c0001");

        mockMvc.perform(get("/orders/{id}", id)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href")
                        .value(endsWith("/orders/" + id)));
    }
}
```

The test requires matching order data and a service that returns that resource. If the application uses a real database, prepare data via fixtures or test setup; if using a mocked service, stub the service to return the expected order. This test exercises the controller, assembler, `EntityLinks`, and HAL serializer, catching integration issues across multiple layers.

## 8. Cases to verify

A thorough test suite for `EntityLinks` should cover the following scenarios:

| Scenario | What to assert |
| --- | --- |
| Item link | URI contains the right item mapping and ID |
| Collection link | URI points to the collection mapping without an item ID appended |
| Relation | `self` or domain relation has the expected value |
| Controller exposure | Controller is annotated with `@ExposesResourceFor` for the exact class |
| Mapping changes | Updated links reflect the actual mapping after updating the controller |
| Context path | URI includes the expected deployment prefix if the application uses a context path |
| HAL serialization | Links appear under the proper `_links` location in the response |
| Non-existent resource | Endpoint handles 404 or responds per API policy; do not confuse data errors with link-building errors |

If the controller is mounted under `/api/v2/orders`, assert that links include that prefix rather than only checking `/orders`. If the application runs behind a reverse proxy, test forwarded headers according to your deployment configuration so links do not expose internal hosts.

## 9. Testing that collection and item are distinct link types

A common mistake is generating a valid item link and mistakenly using it as a collection link. You can write a dedicated test for both methods:

```java
@Test
void itemAndCollectionLinksHaveDifferentPaths() {
    UUID id = UUID.randomUUID();

    String itemPath = URI.create(entityLinks
            .linkToItemResource(Order.class, id)
            .withSelfRel().getHref()).getPath();

    String collectionPath = URI.create(entityLinks
            .linkToCollectionResource(Order.class)
            .withRel("orders").getHref()).getPath();

    assertThat(itemPath).endsWith("/orders/" + id);
    assertThat(collectionPath).endsWith("/orders");
}
```

This test confirms that both link types are created from their respective APIs and point to the right resource level. If your application's item mapping does not use `/{id}` or the collection has a different prefix, update assertions to match the actual contract.

## 10. Common pitfalls when testing EntityLinks

**Mocking EntityLinks and concluding mappings are valid:** mocks do not run `ControllerEntityLinks`, so they will not catch a controller missing `@ExposesResourceFor` or having a broken mapping. Include at least one integration test with the real bean.

**Controller missing from the test context:** `EntityLinks` cannot find a controller if it is excluded from component scanning or not imported into the test context. Check test configuration and package scans.

**Missing `@ExposesResourceFor`:** if a controller does not declare its resource class, the default implementation cannot know which entity type the controller represents. Place the annotation on the appropriate controller.

**Comparing full absolute URLs across all environments:** host, port, and scheme may differ across local, CI, and production environments. When testing mappings, compare path and relation; only assert origin when the test explicitly configures a base URI.

**Checking only that a link exists:** a link may exist yet carry the wrong ID or wrong relation. Assert the specific path, path variable, and relation.

**Confusing endpoint errors with link builder errors:** if `EntityLinks` builds the right link but following that link returns 404, inspect handler mappings and data separately. These two concerns require separate assertions.

## 11. Testing checklist

- Controller declares `@ExposesResourceFor` with the right resource type.
- HATEOAS is configured in the Spring test context.
- Real `EntityLinks` is injected in integration tests.
- Item links contain the right ID and mapping.
- Collection links point to the collection endpoint.
- Relations are attached accurately and remain stable.
- Assembler unit tests verify calls to the expected `EntityLinks` APIs.
- MockMvc tests verify links are serialized in HAL responses.
- Assertions avoid depending on host/port when origin is not under test.
- Dedicated tests cover context paths or reverse proxies if deployed behind them.

Testing `EntityLinks` must verify the connection between resource types, controller mappings, and the hypermedia URIs clients receive. Combining unit tests for assemblers with integration tests using real `EntityLinks` and HAL response assertions catches both model-assembly bugs and mapping configuration errors in Spring HATEOAS applications.