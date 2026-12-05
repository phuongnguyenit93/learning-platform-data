# Item Processors

## Objectives

After this lesson, you will be able to use `RepresentationModelProcessor` to add links to a single item representation in Spring HATEOAS, choose the right model type for the processor to handle, distinguish processors from assemblers and collection processors, avoid creating duplicate links, and test automatic processor execution in HAL responses.

## 1. What Problem Does an Item Processor Solve?

An API can return the same resource type from multiple processing flows. For example, an order may be returned from a detail endpoint, search results, or a business operation. All of these representations may share a set of common links such as:

- A `self` link to the order itself.
- A `customer` link to the related customer.
- A `cancel` link if the order is still eligible for cancellation.
- An `invoice` link if the invoice has been issued.

If every location adds the same group of links on its own, logic is easily duplicated and can become inconsistent. Spring HATEOAS provides `RepresentationModelProcessor` as an extension point to enrich or adjust a representation model before it is returned to the client.

For an item processor, the type parameter is typically `EntityModel<Order>` or a concrete representation class like `OrderModel`. The processor receives an already-created model, inspects its content and existing links, and adds the shared links.

## 2. What Is RepresentationModelProcessor?

`RepresentationModelProcessor<T>` is an interface in the `org.springframework.hateoas.server` package. The type `T` specifies the representation model that the processor accepts and returns.

For example, if a controller returns `EntityModel<Order>`, you can declare:

```java
@Component
public class OrderItemProcessor
        implements RepresentationModelProcessor<EntityModel<Order>> {

    @Override
    public EntityModel<Order> process(EntityModel<Order> model) {
        // Add or adjust item links.
        return model;
    }
}
```

Spring HATEOAS detects processors registered as beans and invokes matching processors while processing the representation. As a result, controllers do not need to call `process(...)` manually each time they return an item.

Key points to remember:

- `T` must match the representation type the processor is intended to handle.
- A processor receives a representation model, not the HTTP request or domain repository directly.
- A processor should return the model after processing.
- A processor can read the model's content and links added earlier by an assembler.
- A processor does not replace authentication, authorization, or business rule checks at the endpoint.

If the application uses `OrderModel extends RepresentationModel<OrderModel>` instead of `EntityModel<Order>`, the processor type should be `RepresentationModelProcessor<OrderModel>`. Declaring the exact type helps Spring determine which processor matches the representation.

## 3. Creating a Processor for an Item's EntityModel

Suppose an assembler has already created an `EntityModel<Order>` with a `self` link. We want every order item response to include a `cancel` link when the state permits, even when the item is returned from multiple endpoints.

A processor can do this:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderItemProcessor
        implements RepresentationModelProcessor<EntityModel<Order>> {

    private final OrderActionPolicy actionPolicy;

    public OrderItemProcessor(OrderActionPolicy actionPolicy) {
        this.actionPolicy = actionPolicy;
    }

    @Override
    public EntityModel<Order> process(EntityModel<Order> model) {
        Order order = model.getContent();

        if (actionPolicy.canCancel(order)
                && model.getLink("cancel").isEmpty()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancelOrder(order.getId(), null))
                    .withRel("cancel"));
        }

        return model;
    }
}
```

Explanation:

1. `EntityModel<Order>` indicates that the processor handles representations of a single order.
2. `getContent()` retrieves the domain object wrapped in the model.
3. `actionPolicy.canCancel(order)` asks the application's policy whether the action is available in the current context.
4. `getLink("cancel").isEmpty()` avoids adding another link with the same relation if the assembler has already created it.
5. `linkTo(methodOn(...))` builds the href according to the cancellation endpoint's mapping.
6. `return model` returns the enriched representation.

The `null` argument in `cancelOrder(..., null)` is a placeholder so Spring HATEOAS can inspect the signature of a method that takes a request body. `methodOn` does not send a request or perform the cancellation. The `cancel` relation conveys the link's meaning; if clients need to know the HTTP method and input schema, describe the appropriate affordances as well.

This example assumes the controller has corresponding mappings:

```java
@GetMapping("/{id}")
public EntityModel<Order> getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}

@PostMapping("/{id}/cancellations")
public EntityModel<Order> cancelOrder(
        @PathVariable UUID id,
        @RequestBody CancellationRequest request) {
    Order cancelled = orderService.cancel(id, request.reason());
    return assembler.toModel(cancelled);
}
```

Since the processor is a Spring bean, it must be component-scanned or registered in the application configuration. With Spring Boot and the HATEOAS starter, the hypermedia processing infrastructure is typically auto-configured.

## 4. How Do Processors Work Together with Assemblers?

Both assemblers and processors act on representations, but they have different responsibilities:

| Component | Primary Responsibility | Example |
|---|---|---|
| `RepresentationModelAssembler` | Converts a domain object into a representation | Creates `EntityModel<Order>`, maps fields and the `self` link |
| `RepresentationModelProcessor` | Enriches or adjusts an already-created model | Adds a shared `cancel` link to eligible items |
| Controller | Coordinates requests and returns the representation | Calls service, calls assembler, returns model |
| Service/domain | Provides data and business rules | Determines whether an order can be cancelled |

A clean organization is to let the assembler construct the resource's data and core links, while the processor handles shared links across multiple responses of the same model type.

Assembler example:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .getOrder(order.getId())).withSelfRel()
        );
    }
}
```

The processor can then add the `cancel` link without repeating the `self` mapping. The controller simply calls the assembler:

```java
@GetMapping("/{id}")
public EntityModel<Order> getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}
```

When the response is processed by Spring HATEOAS, matching processors are applied based on the representation type. As a result, endpoints returning the same `EntityModel<Order>` type can share link-enrichment logic.

Do not let both the assembler and the processor own the same relation without a clear convention. If both add `cancel`, check for the existing relation as shown above or assign link creation to a single component. Avoid relying on how duplicate links will be handled by the serializer.

## 5. Advertising Links Based on State and Access Permissions

Processors are especially useful when a shared link depends on item content. For example, an order in the `PENDING` state can be cancelled; a shipped or already cancelled order cannot.

| Order State | `cancel` Link |
|---|---|
| `PENDING` | Can be advertised if the user has permission |
| `PAID` | Depends on business rules |
| `SHIPPED` | Typically not advertised |
| `CANCELLED` | Not advertised |

This table is illustrative; actual conditions must follow your application's rules. If cancellation eligibility depends on user permissions, the processor must receive permission information or an evaluation result from an appropriate component. Do not guess permissions directly from item data.

You can use a dedicated policy to make that decision. For instance, the policy contract can be as simple as:

```java
public interface OrderActionPolicy {
    boolean canCancel(Order order);
}
```

`OrderActionPolicy` is injected into the processor shown earlier. The policy can combine order state with the current user's permissions. If the policy needs the security context, ensure it is invoked within the proper request context and write tests for users with different permissions. Avoid placing repository queries or remote service calls inside a processor when a policy or service can supply the decision more efficiently.

Omitting a link only informs the client that the action is currently unavailable. The server must still validate state and permissions at the cancellation endpoint, because a client may send a direct request or act on a stale response.

## 6. Item Processors vs. Collection Processors

The processor's generic type determines the level of representation it processes. For example:

```java
RepresentationModelProcessor<EntityModel<Order>>
```

targets the model of a single order item, whereas:

```java
RepresentationModelProcessor<CollectionModel<EntityModel<Order>>>
```

targets a collection model containing order items.

These two types must not be confused:

- An item processor adds links or metadata to the representation of a single order.
- A collection processor adds collection-level links or metadata, such as `self`, `search`, `create`, or navigation information.
- If you want every embedded element in a collection to have its own links, ensure the item assembler creates those links. Do not assume that a collection processor will automatically process each item inside.

Example of a collection-level processor:

```java
@Component
public class OrderCollectionProcessor
        implements RepresentationModelProcessor<
                CollectionModel<EntityModel<Order>>> {

    @Override
    public CollectionModel<EntityModel<Order>> process(
            CollectionModel<EntityModel<Order>> model) {

        if (model.getLink("self").isEmpty()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .getOrders()).withSelfRel());
        }

        return model;
    }
}
```

This example adds a collection-level self link if one is not already present. If the collection is filtered or paginated, the self link should preserve the current request's query parameters; in that case, use a link builder suited to the mapping and query context rather than building a bare root link without filters.

## 7. Preventing Processors from Increasing Complexity

Processors are invoked automatically, so a small change can affect many endpoints returning the same representation type. Keep processors focused and predictable:

- Only add or adjust links that belong to the processor's shared responsibility.
- Do not perform N+1 queries for each item in a collection.
- Do not call remote services just to decide whether to add a link if that data can be supplied by an existing service or policy.
- Do not mutate the domain object's contents inside a processor.
- Avoid creating links with duplicate relations; check existing links before adding.
- Keep processors idempotent: processing the same model multiple times should not create duplicate links or unexpectedly alter the result.

If business data is needed to build a link, consider having the service or assembler include that data in the model beforehand. A processor should not become a new business-orchestration layer.

Also pay attention to type scope. A processor for `EntityModel<Order>` should not be expected to handle `EntityModel<Customer>` or another DTO simply because they are both representation models. Create separate processors for each type or extract a shared helper only when they genuinely share the same semantics.

## 8. Testing the Processor Directly

Unit tests can call `process(...)` directly to verify links are added or omitted under the right conditions. Because the example uses `linkTo(methodOn(...))`, the test needs to set up a request context for the Spring MVC link builder.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

class OrderItemProcessorTest {

    private final OrderActionPolicy actionPolicy = mock(OrderActionPolicy.class);
    private final OrderItemProcessor processor =
            new OrderItemProcessor(actionPolicy);

    private ServletRequestAttributes attributes;

    @BeforeEach
    void setUpRequestContext() {
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/orders");

        request.setScheme("https");
        request.setServerName("api.example.test");
        request.setServerPort(443);

        attributes = new ServletRequestAttributes(request);
        RequestContextHolder.setRequestAttributes(attributes);
    }

    @AfterEach
    void clearRequestContext() {
        RequestContextHolder.resetRequestAttributes();
        attributes.requestCompleted();
    }

    @Test
    void addsCancelLinkWhenOrderCanBeCancelled() {
        Order order = OrderTestData.pendingOrder();
        given(actionPolicy.canCancel(order)).willReturn(true);
        EntityModel<Order> model = EntityModel.of(order);

        EntityModel<Order> processed = processor.process(model);

        assertThat(processed.getLink("cancel")).isPresent();
        assertThat(processed.getLink("cancel").orElseThrow().getHref())
                .endsWith("/orders/" + order.getId() + "/cancellations");
    }

    @Test
    void doesNotAddCancelLinkWhenOrderCannotBeCancelled() {
        Order order = OrderTestData.shippedOrder();
        given(actionPolicy.canCancel(order)).willReturn(false);
        EntityModel<Order> model = EntityModel.of(order);

        EntityModel<Order> processed = processor.process(model);

        assertThat(processed.getLink("cancel")).isEmpty();
    }
}
```

`OrderTestData` is an application test fixture that should construct objects in valid states. If the processor uses `OrderActionPolicy`, inject a mock policy into the constructor and test both allow and deny outcomes.

You can verify idempotency by calling the processor twice on the same model and confirming there is only one `cancel` link:

```java
Order order = OrderTestData.pendingOrder();
given(actionPolicy.canCancel(order)).willReturn(true);
EntityModel<Order> model = EntityModel.of(order);

EntityModel<Order> once = processor.process(model);
EntityModel<Order> twice = processor.process(once);

assertThat(twice.getLink("cancel")).isPresent();
```

Because the processor only adds the link when `getLink("cancel").isEmpty()`, the second pass does not add the relation again. Direct unit tests verify the processor's logic; they do not prove Spring automatically detects and applies the processor bean to controller responses, so integration tests are still needed.

## 9. Testing Automatic Processor Application with MockMvc

Use MockMvc to test the Spring MVC pipeline and HAL serialization. In a test slice, import the processor if components are not scanned automatically:

```java
@WebMvcTest(OrderController.class)
@Import({OrderModelAssembler.class, OrderItemProcessor.class})
class OrderItemProcessorWebTest {

    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private OrderService orderService;

    @MockBean
    private OrderActionPolicy actionPolicy;

    @Test
    void appliesItemProcessorToOrderResponse() throws Exception {
        UUID id = UUID.fromString(
                "8d1f1e3c-4c21-4e3f-a4e1-1f2e3d4c5b6a");
        Order order = OrderTestData.pendingOrder(id);

        given(orderService.getRequired(id)).willReturn(order);
        given(actionPolicy.canCancel(order)).willReturn(true);

        mockMvc.perform(get("/orders/{id}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.cancel.href")
                    .value(endsWith("/orders/" + id + "/cancellations")));
    }
}
```

This test confirms that the controller returns `EntityModel<Order>`, the processor is registered in the application context, and the HAL response includes the `cancel` link when the state permits.

You should also add a test for a disallowed state:

```java
Order shippedOrder = OrderTestData.shippedOrder(id);
given(orderService.getRequired(id)).willReturn(shippedOrder);
given(actionPolicy.canCancel(shippedOrder)).willReturn(false);

mockMvc.perform(get("/orders/{id}", id)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

If the processor does not take effect in the response, check:

1. Is the processor registered as a Spring bean?
2. Does the generic type match the model returned by the controller?
3. Is the controller returning a representation model rather than a plain DTO or entity?
4. Does the test slice import the processor and required HATEOAS configuration?
5. Is the client requesting the appropriate hypermedia media type?

## 10. Common Mistakes

**Declaring the wrong generic type.** A processor for `EntityModel<Order>` does not automatically become a processor for `EntityModel<Customer>` or `OrderModel`. Declare the exact representation type to handle.

**Calling the processor manually in every controller.** Once a processor is registered with Spring HATEOAS, let the pipeline apply matching processors. Calling it manually as well can cause the logic to run twice.

**Adding an already existing link.** If both an assembler and a processor create the same relation, the response may contain duplicate links or behave unpredictably. Check existing links and clearly assign ownership of each relation.

**Putting business queries inside a processor.** A processor can be invoked across many responses. Running extra queries per invocation increases latency and causes N+1 queries. Use already-loaded data or a properly designed policy/service.

**Using an item processor to add collection links.** Collection-level links belong on the collection representation. Use a collection processor or the assembler that creates the collection.

**Unit testing only without testing the pipeline.** Calling `process(...)` directly does not prove Spring automatically applies the bean. Add MockMvc tests for the actual HTTP response.

**Treating links as a security mechanism.** A processor hiding a link does not stop clients from sending requests. Endpoints must still enforce authentication and authorization.

## 11. When Should You Use an Item Processor?

Use `RepresentationModelProcessor<EntityModel<T>>` when a link-enrichment rule applies broadly across multiple responses of the same item type and the needed data is already available in the representation.

Use an assembler when logic is tied to converting a specific domain object into a representation, especially when mapping fields, building the self link, or creating links that depend on the source data.

Use a collection processor when you want to add links or metadata to the collection wrapper. If links are needed on each embedded item, ensure the assembler creates them for each element.

Before adding a processor, consider whether the logic is truly shared or appears in only one endpoint. A global processor alters every response matching the model type, so its scope of impact should be clearly covered by tests.

## Conclusion

`RepresentationModelProcessor<EntityModel<Order>>` lets you add shared links to individual order representations inside the Spring HATEOAS pipeline. The assembler remains responsible for mapping domain objects and building the core structure; the processor enriches links based on model type, state, or existing policy. Declare the exact generic type, avoid duplicate links, keep processors lightweight and idempotent, and test both `process(...)` and HAL responses via MockMvc to confirm Spring applies the processor automatically as expected.
