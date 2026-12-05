# Testing Assemblers

## Objectives

After this lesson, you will be able to test a `RepresentationModelAssembler` at two levels: directly testing data mapping and link creation, and testing the HTTP response serialized into HAL. You will also be able to verify that conditional links appear appropriately according to resource state, test collections, and avoid assertions overly coupled to implementation details.

## 1. Why Test an Assembler?

An assembler converts domain objects into representations exposed by the API. It is typically responsible for three groups of behaviors:

- Mapping public data fields accurately.
- Building relations and hrefs pointing to related resources or actions.
- Advertising certain links only when business state or access permissions allow.

An assembler can compile cleanly and still produce an incorrect hypermedia contract. For instance, the `self` link might point to the wrong ID, the `cancel` relation might appear even when an order has been shipped, or a collection might lack a self link. These defects directly affect clients even when business logic runs properly.

Combining two kinds of tests is recommended:

| Test Type | Scope | What to Verify |
|---|---|---|
| Assembler unit test | Calling `toModel` or `toCollectionModel` directly | Field mapping, relations, hrefs, and conditional links |
| HTTP integration test | Calling controllers via MockMvc | Status, media type, HAL JSON, and actual links in the response |

Unit tests find bugs quickly and isolate assembler logic clearly. MockMvc additionally tests that the controller calls the assembler, Spring picks the right message converter, and the serializer produces the expected hypermedia structure.

## 2. Preparing the Assembler Under Test

Suppose the application has an `Order` domain object with `getId()`, `getStatus()`, `getTotal()`, and `canBeCancelled()` methods. The assembler creates an `EntityModel<Order>`, adds a self link, and only adds the `cancel` link when the order can be cancelled:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        EntityModel<Order> model = EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .getOrder(order.getId())).withSelfRel()
        );

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancelOrder(order.getId(), null)).withRel("cancel"));
        }

        return model;
    }
}
```

Key imports:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

The example assumes the controller has two mappings:

```java
@GetMapping("/{id}")
public EntityModel<Order> getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}

@PostMapping("/{id}/cancellations")
public EntityModel<Order> cancelOrder(
        @PathVariable UUID id,
        @RequestBody CancellationRequest request) {
    return assembler.toModel(
            orderService.cancel(id, request.reason()));
}
```

`methodOn(...)` only references method signatures to build links; it does not send requests and does not execute the cancellation operation. The `null` argument is a placeholder for the request body when building the href.

## 3. Unit Testing toModel Directly

When calling an assembler directly, Spring MVC's link builder requires a request context to determine the base URI. In unit tests, you can set up a `MockHttpServletRequest` and bind `ServletRequestAttributes` to `RequestContextHolder`.

Example with JUnit 5, Spring Test, and AssertJ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

class OrderModelAssemblerTest {

    private final OrderModelAssembler assembler =
            new OrderModelAssembler();

    private ServletRequestAttributes requestAttributes;

    @BeforeEach
    void bindRequestContext() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/orders");

        request.setScheme("https");
        request.setServerName("api.example.test");
        request.setServerPort(443);
        request.setRequestURI("/orders");

        requestAttributes = new ServletRequestAttributes(request);
        RequestContextHolder.setRequestAttributes(requestAttributes);
    }

    @AfterEach
    void clearRequestContext() {
        RequestContextHolder.resetRequestAttributes();
        requestAttributes.requestCompleted();
    }

    @Test
    void addsSelfAndCancelLinksWhenOrderCanBeCancelled() {
        Order order = OrderTestData.pendingOrder();

        EntityModel<Order> model = assembler.toModel(order);

        assertThat(model.getContent()).isSameAs(order);
        assertThat(model.getLink("self")).isPresent();
        assertThat(model.getLink("cancel")).isPresent();

        assertThat(model.getLink("self").orElseThrow().getHref())
                .endsWith("/orders/" + order.getId());

        assertThat(model.getLink("cancel").orElseThrow().getHref())
                .endsWith("/orders/" + order.getId() + "/cancellations");
    }

    @Test
    void omitsCancelLinkWhenOrderCannotBeCancelled() {
        Order order = OrderTestData.shippedOrder();

        EntityModel<Order> model = assembler.toModel(order);

        assertThat(model.getLink("self")).isPresent();
        assertThat(model.getLink("cancel")).isEmpty();
    }
}
```

`OrderTestData` is a project-defined test fixture for creating orders in valid states. Replace this helper with your domain model's actual factory or builder.

Points to note:

- The request context is initialized before calling the assembler and cleaned up in `@AfterEach`.
- A mock scheme and host are used to control the link base URI in tests.
- Model content is verified independently of links.
- Relations are checked using the relation names clients will use.
- Meaningful path segments are checked rather than depending on full hostnames or ports if those are not part of the API contract.

If the assembler uses `EntityLinks`, `WebFluxLinkBuilder`, or another link-building mechanism, the test context setup may differ. Provide the exact context required by your link builder implementation.

## 4. Testing Data Mapping

Beyond links, the assembler must expose the right fields and values. If the assembler builds a DTO or custom representation, verify each important field:

```java
@Test
void mapsOnlyThePublicOrderFields() {
    Order order = OrderTestData.pendingOrder();
    OrderSummaryModelAssembler summaryAssembler =
            new OrderSummaryModelAssembler();

    OrderSummaryModel model = summaryAssembler.toModel(order);

    assertThat(model.getId()).isEqualTo(order.getId());
    assertThat(model.getStatus()).isEqualTo("PENDING");
    assertThat(model.getTotal()).isEqualByComparingTo(order.getTotal());
}
```

This test uses a dedicated `OrderSummaryModelAssembler` whose target type is `OrderSummaryModel` (a DTO extending `RepresentationModel`). It illustrates the case where an assembler actually maps each field into a new representation. With the `EntityModel<Order>` assembler in the previous section, the return type is `EntityModel<Order>` and the content remains the domain object; in that case you can verify that content is preserved, but it does not prove the API restricts public fields. For APIs that need strict control over public fields, use a dedicated DTO and test that DTO. Do not use assembler unit tests to legitimize accidentally serializing an entire persistence entity.

Which fields to verify depends on the API contract. Prioritize ID, status, monetary amounts, display info, and values actually used by clients. If internal fields must not be exposed, test the HTTP response to ensure those fields do not appear.

## 5. Testing toCollectionModel

If the assembler uses the default `toCollectionModel` implementation, Spring HATEOAS invokes `toModel` for each element and collects the results into a `CollectionModel`. If you have overridden this method to add collection-level links, verify both outer-level links and per-item links.

Example:

```java
@Test
void convertsEveryOrderAndAddsCollectionSelfLink() {
    List<Order> orders = List.of(
            OrderTestData.pendingOrder(),
            OrderTestData.shippedOrder()
    );

    CollectionModel<EntityModel<Order>> model =
            assembler.toCollectionModel(orders);

    assertThat(model.getContent()).hasSize(2);
    assertThat(model.getLink("self")).isPresent();

    assertThat(model.getContent()).allSatisfy(item ->
            assertThat(item.getLink("self")).isPresent());
}
```

The example assumes the assembler overrides `toCollectionModel` and adds a self link for the collection. If it is not overridden, the `model.getLink("self")` assertion will fail; in that case you can check items in unit tests and let the controller or a dedicated collection assembler add outer-level links.

For collection relations exposed in HAL, declare the relation explicitly using `@Relation` on the representation model if clients rely on a stable name such as `orders`. Then verify the relation name in MockMvc instead of checking only the element count.

## 6. Integration Testing with MockMvc

Unit tests do not verify message converters or JSON structure after serialization. MockMvc lets you invoke controllers through Spring MVC without starting a real server.

Test slice configuration example:

```java
@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerWebTest {

    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private OrderService orderService;

    @Test
    void returnsOrderWithHalLinks() throws Exception {
        UUID id = UUID.fromString(
                "8d1f1e3c-4c21-4e3f-a4e1-1f2e3d4c5b6a");
        Order order = OrderTestData.pendingOrder(id);

        given(orderService.getRequired(id)).willReturn(order);

        mockMvc.perform(get("/orders/{id}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(id.toString()))
            .andExpect(jsonPath("$._links.self.href")
                    .value(endsWith("/orders/" + id)))
            .andExpect(jsonPath("$._links.cancel.href")
                    .value(endsWith("/orders/" + id + "/cancellations")));
    }
}
```

Commonly used test imports:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;
```

The test slice needs to import the assembler if it is not picked up within the test configuration scope. Other controller dependencies must be mocked or imported according to the application structure. In newer Spring Boot versions, the mock bean annotation may be replaced by the corresponding Spring Test API in use.

This test verifies an important chain: the controller calls the service, the assembler creates the model, the message converter serializes HAL, and the response contains relations and hrefs that clients can follow.

## 7. Testing State-Based Links

Action links typically depend on business state. Include at least one test for an allowed state and one test for a disallowed state.

```java
@Test
void doesNotExposeCancelLinkForShippedOrder() throws Exception {
    UUID id = UUID.fromString(
            "8d1f1e3c-4c21-4e3f-a4e1-1f2e3d4c5b6a");
    Order order = OrderTestData.shippedOrder(id);

    given(orderService.getRequired(id)).willReturn(order);

    mockMvc.perform(get("/orders/{id}", id)
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/orders/" + id)))
        .andExpect(jsonPath("$._links.cancel").doesNotExist());
}
```

If links depend on user permissions, test with authorized and unauthorized identities. For example, a user with order-management permissions receives the `cancel` relation, whereas a read-only user does not. Use your application's security test support to establish the proper principal and authorities.

Hiding a link guides the client on which actions to display. It does not replace authorization checks on the endpoint. Add separate tests proving that direct cancellation requests are still rejected when the user lacks permission or the order state does not allow it.

## 8. Testing Collection Responses with MockMvc

For collection endpoints, verify the outer self link, embedded structure, and per-item links:

```java
@Test
void returnsCollectionWithItemLinks() throws Exception {
    Order first = OrderTestData.pendingOrder();
    Order second = OrderTestData.shippedOrder();

    given(orderService.findAll()).willReturn(List.of(first, second));

    mockMvc.perform(get("/orders")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
                MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/orders")))
        .andExpect(jsonPath("$._embedded").exists());
}
```

If the collection relation is pinned to `orders` via `@Relation`, you can assert specifically:

```java
.andExpect(jsonPath("$._embedded.orders").isArray())
.andExpect(jsonPath("$._embedded.orders.length()").value(2))
.andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

Also test empty collections. A collection with no items may still need a self link and search or creation links according to the API contract. If the API uses `PagedModel`, verify `page` metadata and `first`, `prev`, `next`, and `last` relations based on page position.

## 9. What to Assert and What to Avoid

A good test protects semantics that clients depend on without locking down internal details that can safely change.

| Should Assert | Consider Avoiding |
|---|---|
| HTTP status and media type | Entire long JSON snapshots when unnecessary |
| Key relations such as `self`, `collection`, `cancel` | Ordering of JSON properties |
| Hrefs pointing to the right resource or mapping | Local host/port not part of the contract |
| Presence or absence of links per state/permissions | Every internal field of the domain object |
| `_embedded` relation name if committed | Serializer details that do not affect clients |

If the public host is part of the contract or tests are verifying forwarded headers, assert the full scheme and host. If tests only verify mappings, checking suffixes or paths is usually less environment-dependent.

Never assert merely that `_links` exists. A response that has `_links` yet lacks `self` or contains a wrong href still fails the contract.

## 10. Common Testing Mistakes

**Calling the assembler without setting up a request context.** Spring MVC's link builder may require the current request to construct hrefs. Bind request attributes in unit tests or use MockMvc to run through an MVC context.

**Not cleaning up RequestContextHolder.** Request attributes are thread-bound state. Always reset them after tests to prevent leaking context into subsequent tests.

**Checking only that a link exists.** An href could point to the wrong ID or endpoint. Assert the significant URI portions required by the contract.

**Skipping invalid states.** Tests that only assert link presence when valid fail to catch an assembler that always adds the link. Also test cases where the link must be absent.

**Only unit testing the assembler.** Unit tests do not test HAL serialization, content negotiation, or controller mappings. Add at least one HTTP test via MockMvc.

**Using fixture data that does not represent valid state.** Fixtures should construct valid domain objects accurately reflecting business conditions. Avoid mocking getters in ways that produce objects impossible in the real system.

**Confusing links with security.** Testing that a response omits an action link does not prove the endpoint is protected. Test endpoint authorization separately.

## 11. Recommended Testing Workflow

For a new assembler or relation change, you can proceed in this order:

1. Create test fixtures for at least one valid resource and two different business states.
2. Unit test `toModel` to verify data, the self link, and conditional links.
3. Unit test `toCollectionModel` if the assembler contains collection-level logic.
4. Use MockMvc to call the detail endpoint and verify status, media type, relations, and hrefs.
5. Call the collection endpoint to verify the embedded relation and outer-level links.
6. Test empty collections, disallowed states, and unauthorized users where applicable.
7. Run the project's appropriate test suite to catch integration issues with real configuration.

Every assertion should tie back to a specific API guarantee. When relations or semantics change, intentionally update both the contract and tests instead of tweaking tests just to make them pass.

## Conclusion

Testing `RepresentationModelAssembler` must verify both data mapping and the navigation capabilities exposed by the representation. Unit tests exercise `toModel` and `toCollectionModel` directly; MockMvc confirms that controllers, content negotiation, and HAL serialization work together. Verify relations, hrefs, and link presence by state or permissions, while also testing action-executing endpoints independently. This approach protects the hypermedia contract that clients actually rely on.
