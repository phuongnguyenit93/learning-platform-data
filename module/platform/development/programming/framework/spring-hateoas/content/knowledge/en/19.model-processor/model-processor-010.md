# Testing Processors

In Spring HATEOAS, `RepresentationModelProcessor<T>` lets you enrich or adjust a representation after the controller or assembler has finished building the model. Processors are typically used for links that need to be added across multiple flows, such as a payment link for orders awaiting payment or a support link based on user context. Testing a processor requires verifying its model-processing logic, its link-addition conditions, and that Spring automatically applies the processor before the response is serialized.

`RepresentationModelProcessor<T>` defines a single method `process(T model)` and returns the processed model. The generic type `T` specifies the representation type the processor targets, such as `EntityModel<OrderResponse>` or `CollectionModel<EntityModel<OrderResponse>>`. Spring HATEOAS inspects this type to select matching processors when handling return values from Spring MVC controllers.

## How Does a Processor Differ from an Assembler?

An assembler builds a representation from a domain object. A processor receives an already-created representation and adjusts it further. Both components can participate in the same response, yet they handle distinct responsibilities.

| Component | Timing | Responsibility | Example |
|---|---|---|---|
| `RepresentationModelAssembler` | When converting a domain object into a model | Creates content and core resource links | `Order` into `EntityModel<OrderResponse>` with `self`, `customer` |
| `RepresentationModelProcessor` | After the model has been created | Adds or adjusts hypermedia info for shared concerns | Adding a `payment` link for orders awaiting payment |

For example, `OrderController` and `OrderModelAssembler` only need to know about orders. A separate processor can add the payment link without forcing order-handling code to depend directly on `PaymentController`.

A processor should focus on adjusting the representation. Avoid turning it into a place for write operations or business workflow orchestration. If a link depends on capabilities or user permissions, the processor can receive that decision from a dedicated service; the target endpoint must still enforce permissions when the client sends a request.

## How Spring Applies Processors

A processor is registered as a Spring bean, for example via `@Component` or `@Bean`. With Spring MVC, return-value handling locates processors whose generic type matches the `RepresentationModel` returned by the controller, invokes `process(...)`, and passes the processed model to the HTTP response writing step.

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller calls service / assembler]
    B --> C[EntityModel or CollectionModel]
    C --> D[Spring finds matching RepresentationModelProcessor]
    D --> E[process(model)]
    E --> F[Processed RepresentationModel]
    F --> G[HTTP message converter]
    G --> H[HAL JSON response]
```

A key testing point is that calling `processor.process(model)` directly only tests the logic inside the processor. It does not prove the processor is registered as a bean or that Spring MVC automatically invokes it. To verify the entire flow, you need an integration test calling an actual endpoint.

## Example Processor Adding a Payment Link

Suppose the API returns an order with status and ID:

```java
import java.util.UUID;

public enum OrderStatus {
    AWAITING_PAYMENT,
    PAID,
    CANCELLED
}

public record OrderResponse(UUID id, OrderStatus status) {}
```

The processor only adds the `payment` link when the order is awaiting payment. It also checks for the existing relation to avoid adding duplicate links if the model was processed previously:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
public class PaymentLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> process(EntityModel<OrderResponse> model) {
        OrderResponse order = model.getContent();

        if (order != null
                && order.status() == OrderStatus.AWAITING_PAYMENT
                && !model.hasLink("payment")) {
            model.add(Link.of("/api/payments/" + order.id()).withRel("payment"));
        }

        return model;
    }
}
```

The processor has type `RepresentationModelProcessor<EntityModel<OrderResponse>>`, so it targets `EntityModel<OrderResponse>` representations. It does not process an arbitrary DTO or `EntityModel<CustomerResponse>`. The status condition ensures the link only appears when payment capability is advertised. Checking `hasLink("payment")` makes repeated processing safer.

## Unit Testing the process() Method

Unit tests should verify each logic branch by creating a model directly and calling `process(...)`. There is no need to start a Spring context if the processor has no bean dependencies.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;

class PaymentLinkProcessorTest {

    private final PaymentLinkProcessor processor = new PaymentLinkProcessor();

    @Test
    void addsPaymentLinkWhenOrderAwaitsPayment() {
        UUID id = UUID.fromString("2c13c6a2-53e4-4ef4-9b6b-8d3a9a1c0123");
        EntityModel<OrderResponse> model = EntityModel.of(
                new OrderResponse(id, OrderStatus.AWAITING_PAYMENT)
        );

        EntityModel<OrderResponse> result = processor.process(model);

        assertTrue(result.hasLink("payment"));
        assertEquals("/api/payments/" + id,
                result.getRequiredLink("payment").getHref());
    }

    @Test
    void doesNotAddPaymentLinkWhenOrderIsAlreadyPaid() {
        UUID id = UUID.randomUUID();
        EntityModel<OrderResponse> model = EntityModel.of(
                new OrderResponse(id, OrderStatus.PAID)
        );

        EntityModel<OrderResponse> result = processor.process(model);

        assertFalse(result.hasLink("payment"));
    }
}
```

These two tests verify the case where the link must appear and the case where it must be absent. You can add a test where the model already has a `payment` link to confirm the processor does not add a duplicate relation. If the processor takes a collaborator such as `PaymentCapabilityService`, mock the collaborator and verify the processor uses the capability result properly.

This unit test does not verify Spring's generic dispatch mechanism. It only verifies that when called with a model, the processor handles that model correctly.

## Testing Automatic Spring MVC Processor Invocation

To confirm the processor is registered and automatically applied, create a controller returning `EntityModel<OrderResponse>`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> one(@PathVariable UUID id) {
        OrderResponse order = new OrderResponse(id, OrderStatus.AWAITING_PAYMENT);

        return EntityModel.of(
                order,
                Link.of("/api/orders/" + id).withSelfRel()
        );
    }
}
```

Because `PaymentLinkProcessor` is annotated with `@Component`, Spring Boot registers the bean when its package is component-scanned. An integration test using MockMvc confirms the link is added to the HAL response:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PaymentLinkProcessorMvcTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void processorAddsPaymentLinkToControllerResponse() throws Exception {
        UUID id = UUID.fromString("2c13c6a2-53e4-4ef4-9b6b-8d3a9a1c0123");

        mockMvc.perform(get("/api/orders/{id}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(id.toString()))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.payment.href")
                    .value("/api/payments/" + id));
    }
}
```

This test exercises Spring MVC return-value handling and the HTTP message converter. If the `process(...)` unit test passes while the `_links.payment` assertion in MockMvc fails, check whether the processor is a Spring bean, whether the generic type matches the model returned by the controller, and whether Spring HATEOAS configuration is loaded in the test context.

## Testing Processors for Other Model Types

A processor can target `CollectionModel` instead of `EntityModel`. For example, a collection-level processor adds a search link to the order list:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
public class OrderCollectionProcessor implements
        RepresentationModelProcessor<CollectionModel<EntityModel<OrderResponse>>> {

    @Override
    public CollectionModel<EntityModel<OrderResponse>> process(
            CollectionModel<EntityModel<OrderResponse>> model
    ) {
        if (!model.hasLink("search")) {
            model.add(Link.of("/api/orders/search").withRel("search"));
        }
        return model;
    }
}
```

When a collection has elements, the dispatch mechanism can inspect element types to determine matching processors. With an empty collection, however, Java type erasure prevents the runtime from inferring the full element type solely from collection contents. By default, a collection-targeting processor may not be invoked for an empty `CollectionModel`.

To provide a fallback element type, create the empty collection with `fallbackType`:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

CollectionModel<EntityModel<OrderResponse>> emptyOrders =
        CollectionModel.<EntityModel<OrderResponse>>empty()
                .withFallbackType(
                        new ParameterizedTypeReference<EntityModel<OrderResponse>>() {}
                );
```

Or for a collection holding a simple element type, use `CollectionModel.empty(OrderModel.class)` or `withFallbackType(OrderModel.class)`. When testing a collection processor, include at least one empty-collection test case to catch dispatch failures caused by missing type information.

## Testing Processors for Empty Collections

A unit test calling `process(...)` directly can still pass even when Spring fails to select the processor for an empty collection. Therefore, add an integration test that returns an empty collection through the controller and verifies the processor-added link still appears.

Example controller method:

```java
@GetMapping
public CollectionModel<EntityModel<OrderResponse>> all() {
    return CollectionModel.<EntityModel<OrderResponse>>empty()
            .withFallbackType(
                    new ParameterizedTypeReference<EntityModel<OrderResponse>>() {}
            );
}
```

In MockMvc, invoke `GET /api/orders` with `Accept: application/hal+json` and assert:

```java
mockMvc.perform(get("/api/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.href").value("/api/orders/search"));
```

This test verifies fallback type retention, generic matching, processor registration, and HAL serialization all at once. If you omit `withFallbackType(...)`, the processor may not be invoked for the empty collection even though a direct `process(...)` test still passes.

## Testing Multiple Processors and Stability

An application can have multiple processors targeting the same representation type, such as one processor adding a payment link and another adding a support link. In that case, tests should verify the final response contains all required relations and no out-of-condition links.

If one processor depends on changes made by another processor, avoid relying on implicit ordering. Design processors to be independent or consolidate strictly ordered logic into a single component with a clear responsibility. When a project explicitly configures bean ordering, verify actual behavior in an integration test rather than testing each `process(...)` in isolation.

Processors should be idempotent whenever possible: running them again should not create duplicate links or alter the response unexpectedly. You can verify this by calling `process(...)` twice on the same model and confirming each relation has only one link per contract.

## Testing Processors That Depend on Services or Permissions

Spring HATEOAS allows a processor to use a service to decide whether to add, omit, or adjust links based on state or user context. In that case, unit tests should mock the dependency and test both allow and deny branches.

Testing matrix example:

| Case | Expected Result |
|---|---|
| Service confirms order can be paid | `payment` link is present |
| Service confirms order is already paid | `payment` link is absent |
| User lacks permission to pay | `payment` link is not advertised |
| Service fails | Error is handled per application policy without silently creating an invalid link |

Do not call external systems or a real database in processor unit tests. Use mocks or fake collaborators to verify presentation decisions. For integration tests, enable only the required components and use controlled test data.

## Processors in Spring Data REST

If an application uses Spring Data REST, `RepresentationModelProcessor<EntityModel<T>>` also serves as an extension point to customize entity representations produced by repository exporters. Spring Data REST automatically detects matching processor beans and invokes them when building representations for the corresponding entity.

This code path differs from a hand-written Spring MVC controller. Therefore, if a processor is used for repository-exported endpoints, test the actual Spring Data REST endpoint. Testing a custom controller does not prove the repository exporter is applying the processor as expected.

## Common Mistakes When Testing Processors

| Mistake | Why It Happens | How to Fix |
|---|---|---|
| Only calling `process()` in unit tests | Fails to test whether Spring automatically calls the processor | Add MockMvc integration tests |
| Processor is not registered as a bean | Spring does not detect the processor | Use `@Component` or declare a `@Bean` |
| Generic type mismatch | Processor is not selected for the returned model | Declare the exact `RepresentationModelProcessor<EntityModel<...>>` or matching collection type |
| Testing only non-empty collections | Fails to catch dispatch failure on empty collections | Test empty collections and use `withFallbackType(...)` |
| Checking only that a link exists | `href` may be wrong or the relation incorrect | Assert both the relation and the URI |
| Processor adds links unconditionally | Clients see operations invalid for the current state | Test both allowed and disallowed states |
| Processor creates duplicate links when re-run | Response contains multiple links for the same relation | Check for existing links and test idempotency |
| Testing a hand-written controller instead of Spring Data REST | Fails to test the exporter pipeline | Call the repository-exported endpoint in dedicated tests |

## Processor Testing Checklist

1. Test `process(model)` directly for each significant state.
2. Verify content and existing links remain intact when the processor's job is only to add links.
3. Verify the new link has the expected relation and `href`.
4. Verify the processor does not add the link when business conditions or permissions disallow it.
5. Register the processor as a Spring bean and test the controller with MockMvc.
6. Verify the response is serialized in the selected hypermedia media type.
7. When handling `CollectionModel`, test both non-empty collections and empty collections with a fallback type.
8. When multiple processors or Spring Data REST are involved, test the exact integration pipeline in use.

## Conclusion

`RepresentationModelProcessor` helps adjust a representation after the assembler has built the model, making it especially suitable for links added across multiple controllers or shared contexts. Thorough testing combines unit tests for `process(...)` with integration tests confirming Spring automatically applies the processor, matches the generic type, and includes the right links in the HAL response. For an empty `CollectionModel`, supply a fallback type so the dispatch mechanism has enough information to identify the processor.

## References

- [Spring HATEOAS Reference – Representation Model Processors](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.representation-model-processors): how to register and apply processors, and handling empty collections.
- [RepresentationModelProcessor API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelProcessor.html): contract for `process(T model)`.
- [CollectionModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html): `empty(...)` and `withFallbackType(...)`.
- [Spring Data REST – Customizing JSON Output](https://docs.spring.io/spring-data/rest/reference/customizing/customizing-json-output.html): processor integration with repository exporters.
