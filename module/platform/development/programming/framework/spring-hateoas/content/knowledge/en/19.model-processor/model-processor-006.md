# Adding Shared Links

A resource may need links to several other parts of the system. For instance, an order representation may need `self`, `orders`, and a link to payments when the order is awaiting payment. If every controller adds shared links on its own, the same rules get duplicated and feature teams end up needing to know each other's implementation details.

Spring HATEOAS provides `RepresentationModelProcessor<T>` to process a representation model after the controller or assembler has created it. A processor can add shared links, adjust existing links, or modify the model before it is serialized. It is a fitting extension point when one feature area wants to add hypermedia to a representation produced by another area without placing that logic in the originating controller.

This lesson belongs to the **Model processor** chapter in the **SPRING_HATEOAS** module and focuses on implementing and registering `RepresentationModelProcessor`, scoping a processor by representation type, adding conditional links, distinguishing processors from assemblers, and testing the added links.

After this lesson, you will be able to:

- Explain the role of `RepresentationModelProcessor<T>` in the response lifecycle.
- Implement the `process(T model)` method for a specific representation type.
- Register a processor with `@Component` or `@Bean`.
- Add shared links using `WebMvcLinkBuilder` and payload content.
- Limit a processor's scope by `EntityModel<T>` or `CollectionModel<T>`.
- Choose between an assembler, a processor, and link-creation logic in a controller.
- Test processors via unit tests and MockMvc.

## 1. Why Do We Need Model Processors?

Suppose the Order team owns `OrderController` and builds order representations. The Payment team needs to add a link to the order's payment list when the status is `AWAITING_PAYMENT`. If `OrderController` is modified directly, the Order team becomes coupled to `PaymentController` and has to understand payment domain rules.

A processor allows the Payment team to add the link after the order model has already been built:

```mermaid
flowchart TD
    A[OrderController] --> B[OrderModelAssembler]
    B --> C[EntityModel<OrderResponse>]
    C --> D[RepresentationModelProcessor]
    D --> E[Add payments link if eligible]
    E --> F[HAL serializer]
    F --> G[HTTP response]
```

The processor receives an already-created representation model and returns the processed model. Therefore, it fits hypermedia rules that span multiple endpoints or belong to a different capability than the one producing the original data.

Common use cases:

- Adding a link to payment functionality on an order representation.
- Adding help or API documentation links to a resource type.
- Adding links based on the current user's permissions.
- Adding relations to resources managed by another module or system.
- Applying a shared link rule to every representation of a given type.

Processors do not replace services, repositories, or assemblers. They handle representations and links; business data should still be prepared by services, and the initial model is still created by the controller or assembler.

## 2. What Is RepresentationModelProcessor?

`RepresentationModelProcessor<T>` belongs to the `org.springframework.hateoas.server` package. It is an SPI (*Service Provider Interface*) that lets an application register components to process representation models before responses are serialized.

General declaration:

```java
public interface RepresentationModelProcessor<T extends RepresentationModel<?>> {

    T process(T model);
}
```

Type `T` must extend `RepresentationModel`. The `process` method receives the model, applies changes, and returns a model of the same type. In the most common case, the processor adds links to the existing model:

```java
@Override
public EntityModel<OrderResponse> process(EntityModel<OrderResponse> model) {
    model.add(extraLink);
    return model;
}
```

A processor may mutate or replace the representation instance, provided the return type matches the declared input type. To keep behavior clear and predictable for clients, prefer adding hypermedia rather than altering content or replacing the entire model.

In Spring MVC, Spring HATEOAS uses a processor invoker mechanism to apply registered processors to representation models returned by controllers before passing them to the next processing step. Spring Data REST also has its own integration point to invoke processors when exporting repository resources.

## 3. Creating a Processor for EntityModel

For example, `OrderResponse` is the DTO returned by the Order API:

```java
import java.math.BigDecimal;

public record OrderResponse(
        Long id,
        String status,
        BigDecimal total
) {}
```

The Payment API provides an endpoint to list payments for an order:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record PaymentResponse(Long id) {}

@RestController
@RequestMapping("/orders/{orderId}/payments")
public class PaymentController {

    @GetMapping
    public CollectionModel<PaymentResponse> forOrder(@PathVariable("orderId") Long orderId) {
        // Query and return the order's payments.
        return CollectionModel.empty(PaymentResponse.class);
    }
}
```

A processor can add a link to the endpoint above on `EntityModel<OrderResponse>` instances returned by controllers:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderPaymentLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> process(EntityModel<OrderResponse> model) {
        OrderResponse order = model.getContent();

        if (order != null && "AWAITING_PAYMENT".equals(order.status())) {
            model.add(linkTo(methodOn(PaymentController.class).forOrder(order.id()))
                    .withRel("payments"));
        }

        return model;
    }
}
```

Key points to note:

- The generic `EntityModel<OrderResponse>` restricts the processor to order representations wrapping `OrderResponse`.
- The processor reads the status from the DTO to decide whether to add the `payments` link.
- `linkTo(methodOn(...))` generates the URI based on `PaymentController`'s mapping.
- `process` always returns the model so Spring HATEOAS can continue serialization.

This way, the Order API does not need to reference `PaymentController`. The payment link is added from a component at the integration boundary or in the Payment module.

## 4. Registering the Processor in ApplicationContext

A processor must be registered as a Spring bean for the Spring HATEOAS infrastructure to discover and invoke it. You can use `@Component` as in the previous example, or declare it using `@Bean`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class PaymentHypermediaConfiguration {

    @Bean
    OrderPaymentLinkProcessor orderPaymentLinkProcessor() {
        return new OrderPaymentLinkProcessor();
    }
}
```

This configuration is an alternative registration approach to `@Component` in the earlier example: if you use `@Bean`, remove `@Component` from `OrderPaymentLinkProcessor`. Choose one registration approach per processor to avoid having two beans performing the same action. In a Spring Boot application that already auto-configures Spring HATEOAS via the starter, you do not need to re-declare `@EnableHypermediaSupport` if it is already enabled.

If the processor needs a service, policy, or link-building component, inject it through the constructor:

```java
@Component
class OrderPaymentLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderResponse>> {

    private final PaymentAvailability paymentAvailability;

    OrderPaymentLinkProcessor(PaymentAvailability paymentAvailability) {
        this.paymentAvailability = paymentAvailability;
    }

    // process(...) uses paymentAvailability to decide on the link.
}
```

Spring manages the bean lifecycle and supplies dependencies. Keep processors stateless; do not store models or request data in fields because the same bean can handle multiple concurrent requests.

## 5. Scoping Processors by Representation Type

The generic type is a key part of how Spring HATEOAS selects processors. A processor declaring `RepresentationModelProcessor<EntityModel<OrderResponse>>` targets `EntityModel` instances containing `OrderResponse`, not every `EntityModel` in the application.

For example, the following types are distinct targets:

```java
RepresentationModelProcessor<EntityModel<OrderResponse>> orderProcessor;

RepresentationModelProcessor<EntityModel<CustomerResponse>> customerProcessor;

RepresentationModelProcessor<CollectionModel<EntityModel<OrderResponse>>> orderCollectionProcessor;
```

If you need to process a collection, declare the corresponding collection processor type. Do not assume an item processor is automatically invoked individually on every element inside a `CollectionModel`. When you want to add links to each item, build them in the item assembler; when you want to add collection-level links, process `CollectionModel`.

Example processor for an order collection:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderCollectionProcessor implements
        RepresentationModelProcessor<CollectionModel<EntityModel<OrderResponse>>> {

    @Override
    public CollectionModel<EntityModel<OrderResponse>> process(
            CollectionModel<EntityModel<OrderResponse>> model) {

        model.add(linkTo(methodOn(OrderController.class).all())
                .withRel("orders"));
        return model;
    }
}
```

The example above illustrates a collection-level link. If a collection assembler already adds the same relation, avoid creating duplicates; check `hasLink("orders")` before adding or assign ownership to a single place.

### Empty Collections and Generic Types

Spring HATEOAS identifies processors for `CollectionModel` by inspecting the generic type and, when elements exist, checking the types of the contained elements. Due to Java type erasure, an empty collection created via `CollectionModel.empty()` does not provide enough information to infer the element type; therefore, collection processors are not invoked by default in that case.

Declare a fallback type when creating an empty collection. For a collection holding `EntityModel<OrderResponse>`, you can use `ParameterizedTypeReference`:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

CollectionModel<EntityModel<OrderResponse>> emptyOrders = CollectionModel.empty(
        new ParameterizedTypeReference<EntityModel<OrderResponse>>() {});
```

If the collection is built from an iterable that may be empty, calling `withFallbackType(...)` on the model provides the same type information. Test both non-empty and empty collections to verify the processor runs as expected.

## 6. Adding Shared Links from Another Module

Processors are especially helpful when a link belongs to a different module from the one creating the representation. For example, Payment can add a link to transaction history, while Support can add a link to support tickets.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderSupportLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> process(EntityModel<OrderResponse> model) {
        OrderResponse order = model.getContent();

        if (order != null && !model.hasLink("support")) {
            model.add(linkTo(methodOn(SupportController.class).forOrder(order.id()))
                    .withRel("support"));
        }

        return model;
    }
}
```

In this example, `SupportController` is the support module's endpoint and `forOrder` accepts the order ID. The processor can add the link for all orders or apply conditions based on state/permissions. Checking `hasLink` prevents adding a relation already created by an assembler or another processor.

If an integrating module should not depend directly on controller classes, create a link-factory abstraction or use a centrally configured URI template/base URI. `WebMvcLinkBuilder` fits well when the target endpoint is a Spring MVC controller in the same application and you want links to track its mapping.

## 7. Using Services or User Permissions to Decide Links

A processor can inject a service or policy to add links based on the current context. For example, only advertising a payment link when the user has permission and the order is still awaiting payment:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderPaymentLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderResponse>> {

    private final PaymentAvailability paymentAvailability;

    OrderPaymentLinkProcessor(PaymentAvailability paymentAvailability) {
        this.paymentAvailability = paymentAvailability;
    }

    @Override
    public EntityModel<OrderResponse> process(EntityModel<OrderResponse> model) {
        OrderResponse order = model.getContent();

        if (order != null && paymentAvailability.canPay(order.id())
                && !model.hasLink("payments")) {
            model.add(linkTo(methodOn(PaymentController.class).forOrder(order.id()))
                    .withRel("payments"));
        }

        return model;
    }
}
```

`PaymentAvailability` is an application business abstraction. It can check status, permissions, and payment eligibility. The processor simply uses the outcome to decide how to represent the link.

This is an alternative variant to the dependency-free processor in Section 3; in an actual application, register only one implementation for the `payments` rule.

Be mindful of the cost of calling a service inside `process`. A collection may invoke processors across multiple items or representations in a single response; querying the database every time can cause N+1 queries. Put required data into the DTO, use a policy that avoids repeated queries, or batch-prepare eligibility status in the service before building representations.

Hiding a link based on permissions only helps the action-discovery UI. The payment endpoint must still authenticate, authorize, and validate state when a request actually arrives.

## 8. How Do Processors and Assemblers Differ?

Both components can add links, but they are used at different times and scopes:

| Criterion | `RepresentationModelAssembler` | `RepresentationModelProcessor` |
|---|---|---|
| Input | Domain/entity object | Already-created representation model |
| Output | New representation model | Post-processed representation model |
| Primary role | Convert domain objects into representations and create resource-specific links | Enrich or adjust an existing representation |
| Scope | Typically tied to one resource type and model-creation flow | Applies to representations matching the registered processor type |
| Best suited for | DTO mapping, self links, item-specific links | Shared links, cross-module links, contextual links |

For example:

- `OrderModelAssembler` builds `EntityModel<OrderResponse>` from `Order`, maps the DTO, and adds `self`.
- `OrderPaymentLinkProcessor` receives the created `EntityModel<OrderResponse>` and adds `payments` if the order is awaiting payment.

If a link belongs specifically to one endpoint's representation and needs source entity data, placing it in the assembler is usually easier to follow. If a link must be added after assembly and shared across multiple controllers returning the same representation type, a processor is the right choice.

Do not push every link into processors just to shrink the assembler's line count. Too many overlapping processors make it hard to trace where a relation originates or gets modified. Keep each rule in a clearly owning component.

## 9. Processors vs. Controller Advice

`RepresentationModelProcessor` operates on hypermedia objects and understands `RepresentationModel` types and links. Spring MVC's `ResponseBodyAdvice` operates at the HTTP message conversion layer and can intercept the body right before it is written to the response.

| Need | Appropriate Mechanism |
|---|---|
| Adding relations to `EntityModel` or `CollectionModel` | `RepresentationModelProcessor` |
| Transforming or wrapping response bodies at the MVC layer | `ResponseBodyAdvice` |
| Building DTOs and links from source entities | `RepresentationModelAssembler` |
| Business processing and data querying | Service/domain layer |

If the goal is to add hypermedia links, use a processor to operate directly on the model. Do not use `ResponseBodyAdvice` to manually parse serialized JSON and inject `_links`, as doing so bypasses Spring HATEOAS's abstractions and serializers.

## 10. Integration with Spring Data REST

Spring Data REST also integrates `RepresentationModelProcessor`. When an application exposes entities through repositories, processor beans of type `RepresentationModelProcessor<EntityModel<T>>` are discovered by Spring Data REST and applied when building representations for entity `T`.

Example of adding a support link to `EntityModel<Customer>`:

Suppose `SupportController` exposes method `forCustomer(Long id)` mapped to a customer support resource.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class CustomerProcessor
        implements RepresentationModelProcessor<EntityModel<Customer>> {

    @Override
    public EntityModel<Customer> process(EntityModel<Customer> model) {
        model.add(linkTo(methodOn(SupportController.class)
                .forCustomer(model.getContent().getId())).withRel("support"));
        return model;
    }
}
```

This example uses `WebMvcLinkBuilder` to track `SupportController`'s mapping. If the target is a resource exported by Spring Data REST, you can inject `RepositoryRestConfiguration` or `RepositoryEntityLinks` to build links conforming to the configured base path and repository mappings.

There is no need to add `@RepositoryRestController` to a processor. That annotation is for custom controllers in Spring Data REST; a processor only needs to be a bean discovered in `ApplicationContext`.

## 11. Testing Processors

You can test `process` directly to confirm the processor adds links under the right conditions:

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import static org.assertj.core.api.Assertions.assertThat;

class OrderPaymentLinkProcessorTest {

    @BeforeEach
    void setUpRequestContext() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.setScheme("http");
        request.setServerName("localhost");
        request.setServerPort(8080);
        request.setRequestURI("/orders/42");
        RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(request));
    }

    @AfterEach
    void clearRequestContext() {
        RequestContextHolder.resetRequestAttributes();
    }

    @Test
    void addsPaymentsLinkWhenOrderAwaitsPayment() {
        OrderPaymentLinkProcessor processor = new OrderPaymentLinkProcessor();
        OrderResponse order = new OrderResponse(42L, "AWAITING_PAYMENT", new BigDecimal("100000"));
        EntityModel<OrderResponse> model = EntityModel.of(order);

        EntityModel<OrderResponse> result = processor.process(model);

        assertThat(result.getLink("payments")).isPresent();
    }

    @Test
    void doesNotAddPaymentsLinkWhenOrderIsAlreadyPaid() {
        OrderPaymentLinkProcessor processor = new OrderPaymentLinkProcessor();
        OrderResponse order = new OrderResponse(42L, "PAID", new BigDecimal("100000"));
        EntityModel<OrderResponse> model = EntityModel.of(order);

        EntityModel<OrderResponse> result = processor.process(model);

        assertThat(result.getLink("payments")).isEmpty();
    }
}
```

This unit test exercises the dependency-free processor version from Section 3 and sets up a mock request context because `WebMvcLinkBuilder` derives the base URI from the current request. When testing the variant using `PaymentAvailability` in Section 7, inject a fake or mock policy to control the outcome.

### Testing with MockMvc

Unit tests verify `process` logic, but do not prove Spring HATEOAS automatically discovers and invokes the processor. Add an integration test with a controller returning the matching representation type:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderProcessorIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void controllerResponseContainsProcessorLink() throws Exception {
        mockMvc.perform(get("/orders/42").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.payments.href").exists());
    }
}
```

This example assumes order `42` has status `AWAITING_PAYMENT`, the processor is registered in the ApplicationContext, and the endpoint returns HAL JSON. Add a test for the `PAID` status to confirm the link does not appear. If the processor only targets `EntityModel<OrderResponse>`, tests should also verify that a different representation type is not unexpectedly modified.

## 12. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Not registering the processor as a bean | Spring HATEOAS does not discover the processor. | Use `@Component` or declare a `@Bean`. |
| Overly broad generic declaration | Processor may affect unintended representations. | Choose a specific type such as `EntityModel<OrderResponse>`. |
| Assuming an item processor processes all items in a collection | Item-level links are not added as expected. | Use an item assembler or a matching collection processor type. |
| Empty collection does not trigger the processor | Infrastructure cannot infer the generic payload due to type erasure. | Declare a fallback type with `CollectionModel.empty(...)` or `withFallbackType(...)`. |
| Forgetting to return the model from `process` | Processing pipeline lacks the final representation of the right type. | Always return the processed model. |
| Putting heavy queries inside a processor | Increases latency or triggers N+1 queries. | Prepare data beforehand or use an efficient policy. |
| Both processor and assembler add the same relation | Duplicate links or hard-to-manage rules. | Designate a single owner for the relation; check `hasLink` when needed. |
| Using a processor to execute business logic | Presentation layer becomes coupled to and executes domain logic. | Let the service/domain decide; the processor only reflects results as links. |
| Treating links as authorization | Endpoints can still be called directly. | Enforce permissions at the endpoint. |
| Unit tests pass but MVC does not apply the processor | Bean, generic type, or integration configuration is incorrect. | Add MockMvc integration tests. |

## 13. Application Workflow

When adding a shared link to a representation, follow this sequence:

1. Identify the representation type to process, such as `EntityModel<OrderResponse>`.
2. Identify the relation, target URI to add, and business conditions for the link to appear.
3. Create a bean implementing `RepresentationModelProcessor<T>` with a specific `T`.
4. In `process`, read the content or use a policy/service to decide on the link; build the URI with an appropriate link builder.
5. Check whether the relation already exists if an assembler or another processor may create the same link.
6. Return the processed representation and register the bean in ApplicationContext.
7. Write unit tests for link-addition conditions and integration tests to verify the processor runs before serialization.
8. Check other representation types to ensure the processing scope behaves as intended.

`RepresentationModelProcessor` is an extension point for adding hypermedia after the assembly step. When scoped by representation type and limited to shared link rules, processors allow modules to enrich resources with navigation capabilities without introducing dependencies into the controller that initially builds the data.

## References

- [Spring HATEOAS – Reference Documentation, Representation Model Processors section](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS – RepresentationModelProcessor API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelProcessor.html)
- [Spring HATEOAS – RepresentationModelProcessorInvoker API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelProcessorInvoker.html)
- [Spring Data REST – Customizing the JSON Output](https://docs.spring.io/spring-data/rest/reference/customizing/customizing-json-output.html)
