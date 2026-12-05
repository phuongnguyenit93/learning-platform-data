# Processors by Model Type

In Spring HATEOAS, RepresentationModelAssembler is responsible for building representations from domain objects. However, some links need to be added after a model has already been created, such as a payment link for an order, a support link for a customer, or a link that depends on the current user's permissions. Putting all of those concerns into the main assembler or controller causes those classes to know too much about features belonging to other modules.

Spring HATEOAS provides RepresentationModelProcessor to process a representation model after it is created. The key point is that a processor is declared with a specific model type using generics. For example, RepresentationModelProcessor<EntityModel<OrderDto>> targets only order models of type EntityModel<OrderDto>. Spring HATEOAS uses this type declaration to select processors that match the model being returned.

This lesson explains how processors work by model type, how to register beans, how to add links without mixing responsibilities across controllers, how to handle empty collections, and how to test the resulting hypermedia output.

## 1. What Problem Does a Model Processor Solve?

Suppose OrderController manages the order lifecycle. The controller and OrderModelAssembler build a representation containing the order ID, status, total amount, and a self link. Meanwhile, a payment module needs to add a link so clients can discover payment details for orders awaiting payment.

If you put payment logic directly into OrderModelAssembler, the assembler becomes coupled to PaymentController or payment-module rules. If you put that logic in OrderController, the order controller has to know about payment capabilities. As more modules need to add links, these classes grow increasingly complex.

RepresentationModelProcessor allows you to process the model after the assembler has finished:

~~~mermaid
flowchart TD
    A["Domain object: Order"] --> B["OrderModelAssembler"]
    B --> C["EntityModel<OrderDto>"]
    C --> D["PaymentLinkProcessor"]
    D --> E["Link-enriched representation"]
    E --> F["HAL serializer"]
    F --> G["HTTP response"]
~~~

Processing flow:

1. The service retrieves the domain object and executes the use case.
2. The assembler converts the domain object into a representation model.
3. The processor receives the created model and adds or adjusts links according to the model type it supports.
4. Spring serializes the processed model into the media type requested by the client.

A processor is well suited for additive or cross-cutting changes across multiple endpoints. It does not replace the assembler and should not become the place where core business logic is executed.

## 2. What Is RepresentationModelProcessor?

The Spring HATEOAS interface resides in the org.springframework.hateoas.server package:

~~~java
public interface RepresentationModelProcessor<
        T extends RepresentationModel<?>
> {

    T process(T model);
}
~~~

T is the representation model type that the processor handles. Some common types:

| Model Type | Purpose |
| --- | --- |
| EntityModel<OrderDto> | Model for a single order |
| CollectionModel<OrderDto> | Collection model of orders containing DTOs |
| PagedModel<OrderDto> | Collection model with pagination metadata |
| OrderRepresentation | Custom model class extending RepresentationModel |

The process method receives an already-created model and returns the processed model. A processor can add links, modify links, or adjust representation data if the API contract permits.

The return type must be compatible with the declared input type. For example, a processor accepting EntityModel<OrderDto> must return EntityModel<OrderDto>. It cannot accept EntityModel<OrderDto> and return CollectionModel<OrderDto> from the same processor.

## 3. Processors Are Selected by Generic Model Type

The core idea of this topic is that the generic type determines which processor can handle a model:

~~~java
public class OrderProcessor
        implements RepresentationModelProcessor<EntityModel<OrderDto>> {

    @Override
    public EntityModel<OrderDto> process(EntityModel<OrderDto> model) {
        // Process the order model.
        return model;
    }
}
~~~

The processor above targets EntityModel<OrderDto>. It is not a general processor for every EntityModel, nor is it a processor for CollectionModel<OrderDto>.

You can think of the declarations as:

| Processor Declaration | Targeted Model |
| --- | --- |
| RepresentationModelProcessor<EntityModel<OrderDto>> | EntityModel wrapping OrderDto |
| RepresentationModelProcessor<EntityModel<CustomerDto>> | EntityModel wrapping CustomerDto |
| RepresentationModelProcessor<CollectionModel<OrderDto>> | CollectionModel wrapping OrderDto |
| RepresentationModelProcessor<PagedModel<OrderDto>> | PagedModel wrapping OrderDto |

Spring HATEOAS inspects the generic declarations of registered processors to determine which ones match. This lets modules register specialized processors without requiring controllers to call each processor manually.

Avoid using RepresentationModelProcessor<RepresentationModel<?>> to handle every model if the logic actually applies to only one resource type. The more specific the declared type, the easier it is to understand and test the scope of impact.

## 4. Creating a Processor for EntityModel<OrderDto>

Suppose an order system has statuses:

~~~java
public enum OrderStatus {
    AWAITING_PAYMENT,
    PAID,
    CANCELLED
}
~~~

The DTO used in the representation:

~~~java
import java.math.BigDecimal;

public record OrderDto(
        Long id,
        OrderStatus status,
        BigDecimal total
) {
}
~~~

PaymentController provides an endpoint to view payment details for an order:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/payments")
public class PaymentController {

    @GetMapping("/orders/{orderId}")
    public EntityModel<PaymentDto> forOrder(
            @PathVariable Long orderId
    ) {
        // Query payment information for the order.
        return paymentService.getModelForOrder(orderId);
    }
}
~~~

The processor adds a payment link when the order is awaiting payment:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
public class PaymentLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderDto>> {

    @Override
    public EntityModel<OrderDto> process(EntityModel<OrderDto> model) {
        OrderDto order = model.getContent();

        if (order.status() == OrderStatus.AWAITING_PAYMENT
                && !model.hasLink("payment")) {
            model.add(linkTo(methodOn(PaymentController.class)
                    .forOrder(order.id())).withRel("payment"));
        }

        return model;
    }
}
~~~

The processor only cares about EntityModel<OrderDto>. It reads the status and order ID from the payload, then adds a link to PaymentController when the condition matches. The hasLink check avoids adding the payment relation again if the model already has that link.

The link is constructed with WebMvcLinkBuilder, so it relies on PaymentController's mapping. If the mapping changes, the processor references the controller method rather than requiring edits to a hardcoded URL string.

Before the processor runs, the order response might only have a self link:

~~~json
{
  "id": 42,
  "status": "AWAITING_PAYMENT",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    }
  }
}
~~~

After the processor adds the payment relation, the HAL representation can become:

~~~json
{
  "id": 42,
  "status": "AWAITING_PAYMENT",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "payment": {
      "href": "https://api.example.com/api/payments/orders/42"
    }
  }
}
~~~

## 5. Registering the Processor in the Spring ApplicationContext

A processor must be registered as a Spring bean so the representation-handling mechanism can discover it. You can use @Component as in the previous example, or declare a @Bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PaymentProcessorConfiguration {

    @Bean
    PaymentLinkProcessor paymentLinkProcessor() {
        return new PaymentLinkProcessor();
    }
}
~~~

Register it in only one way. If the class already has @Component and falls within component scanning, do not declare an additional @Bean for the same instance.

In Spring MVC, Spring HATEOAS integrates processors into controller return-value handling. When a controller returns a matching RepresentationModel, registered processors are evaluated and applied before the representation is serialized.

This means the controller does not need to write:

~~~java
return paymentLinkProcessor.process(orderAssembler.toModel(order));
~~~

The controller simply returns the model created by the assembler. The Spring HATEOAS infrastructure performs the post-processing step based on the processor's generic model type.

## 6. Distinguishing Assemblers from Processors

RepresentationModelAssembler and RepresentationModelProcessor both work with representations, but they play different roles:

| Criterion | RepresentationModelAssembler | RepresentationModelProcessor |
| --- | --- | --- |
| Input | Domain object or source data | Already-created RepresentationModel |
| Output | New RepresentationModel | Processed RepresentationModel of the same type |
| Purpose | Map data and build core resource links | Enrich or adjust a representation after assembly |
| Primary knowledge | Domain type and API representation | Model type and concern to be added |
| Typically used in | Controllers or presentation services | Spring HATEOAS model post-processing infrastructure |

Assemblers are suited for the resource's data fields and core links. Processors are suited for supplementary links belonging to another module or a cross-cutting concern.

For example, OrderModelAssembler creates self, customer, and cancel links based on order data. PaymentLinkProcessor adds a payment link for orders awaiting payment. The two components have distinct responsibilities and do not need to depend directly on each other.

## 7. Processors for CollectionModel Types

A processor can also target a collection model. The following example uses CollectionModel<OrderDto>, meaning the collection directly holds DTOs:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
public class OrderCollectionProcessor
        implements RepresentationModelProcessor<CollectionModel<OrderDto>> {

    @Override
    public CollectionModel<OrderDto> process(
            CollectionModel<OrderDto> model
    ) {
        if (!model.hasLink("self")) {
            model.add(linkTo(methodOn(OrderController.class)
                    .all()).withSelfRel());
        }

        return model;
    }
}
~~~

This processor targets CollectionModel<OrderDto>, not CollectionModel<EntityModel<OrderDto>>. Those are two different generic types and must be declared to match what the controller actually returns.

If the controller returns CollectionModel<EntityModel<OrderDto>>, the processor must declare that exact collection type:

~~~java
RepresentationModelProcessor<
        CollectionModel<EntityModel<OrderDto>>
>
~~~

Do not assume a processor for EntityModel<OrderDto> will automatically run on every collection containing EntityModel<OrderDto>. Be explicit about which model is the top-level return value at the controller and which models are nested elements inside the collection.

## 8. Empty Collections and Java Type Erasure

An easily overlooked case is an empty collection. Spring HATEOAS selects matching processors by inspecting generic declarations and, for CollectionModel, by inspecting elements inside the collection. However, when a collection is empty, there are no elements at runtime to infer the payload type. Java type erasure also prevents retaining the object's full generic type at runtime.

Therefore, a processor for CollectionModel will not be invoked by default on an empty collection if the infrastructure cannot infer the element type.

You can provide a fallback type when creating an empty collection:

~~~java
CollectionModel<OrderDto> emptyOrders =
        CollectionModel.empty(OrderDto.class);
~~~

Or provide a fallback type for a collection that may be empty:

~~~java
CollectionModel<OrderDto> orders =
        CollectionModel.of(orderDtos)
                .withFallbackType(OrderDto.class);
~~~

The fallback type lets Spring HATEOAS infer the payload type to select the appropriate processor even when the collection has no elements.

If a processor must apply even when the list has no data, write a dedicated test for the empty case. Do not test only collections with one or more elements and assume the processor is always invoked.

## 9. Business Conditions and User Permissions

A processor can add links based on resource state:

~~~java
if (order.status() == OrderStatus.AWAITING_PAYMENT) {
    model.add(paymentLink);
}
~~~

In a real application, whether an action can be performed may also depend on the current user. For example, only authorized staff should see a refund link. A processor can use a policy or authorization service to decide whether to advertise the link.

If the processor needs a service:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
public class RefundLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderDto>> {

    private final OrderActionPolicy actionPolicy;

    public RefundLinkProcessor(OrderActionPolicy actionPolicy) {
        this.actionPolicy = actionPolicy;
    }

    @Override
    public EntityModel<OrderDto> process(EntityModel<OrderDto> model) {
        OrderDto order = model.getContent();

        if (actionPolicy.canRefund(order)) {
            model.add(linkTo(methodOn(PaymentController.class)
                    .refund(order.id())).withRel("refund"));
        }

        return model;
    }
}
~~~

This example assumes OrderActionPolicy is configured to check the current principal's permissions and the order state. The policy should provide a clear decision; the processor itself should not contain all authorization logic.

Avoid issuing a separate repository query per model if the needed data can be prepared in the service or a projection. If a processor is called for a collection with many items, extra queries per element can trigger N+1 queries. Consider batch-loading permission or status info, or including the necessary data in the model.

Links do not replace endpoint security checks. A user might save an old URI and invoke it later after permissions or state have changed. Controllers and services must still authenticate, authorize, and validate invariants at execution time.

## 10. Keeping Processors Stateless and Avoiding Unintended Side Effects

Processors are typically registered as shared singleton Spring beans. Design processors to be stateless:

- Do not store the model being processed in a field.
- Do not write request data or the current principal into shared fields.
- Do not mutate domain object state inside a processor.
- Do not perform side effects such as processing payments, cancelling orders, or recording transactions.
- Only modify the passed-in representation and return the same model type.

A processor may be invoked concurrently across many requests. Storing request state in fields can leak or mix data between concurrent requests. Use the model parameter and thread-safe Spring-managed dependencies.

If multiple processors add the same relation, establish clear ownership to avoid duplicate links or links with conflicting meanings. You can check model.hasLink("payment") before adding, or use mapLink if the goal is to modify an existing link. Avoid relying on execution order between processors for correctness.

## 11. Processors in Spring MVC, Spring Data REST, and WebFlux

### Spring MVC

Spring HATEOAS integrates RepresentationModelProcessor into MVC controller return-value handling. Processor beans are selected by model type and applied before the response is serialized.

### Spring Data REST

Spring Data REST also integrates with Spring HATEOAS and can discover RepresentationModelProcessor beans to customize representations produced by its exporters. This is a useful way to add links to repository-exposed resources without modifying controllers managed by Spring Data REST.

### Spring WebFlux

RepresentationModelProcessor is documented as an SPI for post-processing representations in the Spring MVC flow. Do not assume that MVC's return-value handler mechanism automatically applies identically to Mono or Flux in WebFlux.

In WebFlux, if you need similar processing, apply model processing explicitly within the reactive pipeline or use ReactiveRepresentationModelAssembler to build representations and links with ServerWebExchange. For example:

~~~java
return orderService.findById(id)
        .flatMap(order -> assembler.toModel(order, exchange))
        .map(paymentLinkPolicy::process);
~~~

In this example, paymentLinkPolicy is an application component whose process method accepts and returns the exact model type. Using map keeps processing inside the reactive pipeline without calling block().

## 12. Unit Testing Processors

Unit tests verify that the processor adds links when conditions match and leaves the model unchanged when they do not:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;

class PaymentLinkProcessorTest {

    private final PaymentLinkProcessor processor =
            new PaymentLinkProcessor();

    @Test
    void addsPaymentLinkWhenOrderAwaitsPayment() {
        OrderDto dto = new OrderDto(
                42L,
                OrderStatus.AWAITING_PAYMENT,
                BigDecimal.valueOf(1250000)
        );
        EntityModel<OrderDto> model = EntityModel.of(dto);

        EntityModel<OrderDto> result = processor.process(model);

        assertThat(result.hasLink("payment")).isTrue();
    }

    @Test
    void doesNotAddPaymentLinkWhenOrderIsPaid() {
        OrderDto dto = new OrderDto(
                42L,
                OrderStatus.PAID,
                BigDecimal.valueOf(1250000)
        );
        EntityModel<OrderDto> model = EntityModel.of(dto);

        EntityModel<OrderDto> result = processor.process(model);

        assertThat(result.hasLink("payment")).isFalse();
    }
}
~~~

If the processor has dependencies such as a policy or service, use constructor injection and mock those dependencies in unit tests. You do not need to start an entire Spring context just to test link-addition logic.

## 13. Testing Automatic Processor Execution in MVC

Unit tests only prove that process works. An MVC integration test is needed to confirm the processor is registered and Spring HATEOAS actually invokes it when the controller returns a model.

Test slice example:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import({OrderModelAssembler.class, PaymentLinkProcessor.class})
class OrderProcessorMvcTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void addsPaymentLinkToOrderResponse() throws Exception {
        Order order = new Order(
                42L,
                OrderStatus.AWAITING_PAYMENT,
                BigDecimal.valueOf(1250000)
        );
        when(orderService.getRequired(42L)).thenReturn(order);

        mockMvc.perform(get("/api/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value(42))
                .andExpect(jsonPath("$._links.payment.href").exists());
    }
}
~~~

This is a test slice example. The Order, OrderDto, OrderService, OrderController, assembler, and status types must be defined in the application package. @Import registers the assembler and processor in the test context; the service is mocked to control test data.

Additional scenarios to test:

- Models of other types are not affected by the processor.
- The processor does not add the link when the state does not permit it.
- Duplicate links are not added when the model already has the relation.
- Collection processors work on non-empty collections.
- Empty collections include a fallback type when the processor needs to run.
- HAL output contains the right link relation and href.
- Multiple processors do not produce conflicting relations.

## 14. Common Mistakes

**Using the wrong generic type.** A processor declared for EntityModel<OrderDto> does not target EntityModel<CustomerDto> or CollectionModel<OrderDto>. Declare the exact type returned by the controller.

**Confusing processors with assemblers.** An assembler creates a model from a domain object; a processor receives an already-created model and modifies it. Do not use a processor to replace the entire mapping pipeline.

**Forgetting to register the processor as a bean.** A processor will not be discovered if it is not in the ApplicationContext. Use @Component or @Bean.

**Assuming every processor runs on every response.** The infrastructure selects processors by model type and generic declaration. Verify the controller's actual return type.

**Overlooking empty collections.** Type erasure prevents Spring HATEOAS from inferring the payload type from an empty collection. Use CollectionModel.empty(Payload.class) or withFallbackType(Payload.class) when needed.

**Putting business logic in processors.** Do not process payments, cancel orders, or mutate state inside process. A processor should only adjust the representation.

**Adding duplicate links or relying on processor ordering.** Clarify which module owns each relation, check existing links, and avoid depending on execution order.

**Assuming MVC processors automatically support WebFlux.** MVC's handler mechanism is not the reactive pipeline. In WebFlux, apply equivalent processing explicitly in the Mono/Flux pipeline or use a reactive assembler.

## 15. Key Takeaways

RepresentationModelProcessor<T> is Spring HATEOAS's SPI for post-processing representations. The generic type T identifies the model type the processor targets, such as EntityModel<OrderDto> or CollectionModel<OrderDto>. The process method accepts and returns the same model type, allowing you to add links or adjust the representation before the response is serialized.

Use assemblers to build representations from domain objects and processors to add independent concerns after assembly. Register processors as Spring beans so the MVC infrastructure discovers and applies them by model type. Keep processors stateless, avoid repeated queries, and avoid business side effects inside process.

For an empty CollectionModel, the generic type may not be inferable due to Java type erasure. Supply a fallback payload type if a processor needs to run. When using WebFlux, apply equivalent processing explicitly in the reactive pipeline rather than assuming the MVC mechanism applies automatically.

Test processor logic, generic model types, empty collections, and the final HAL response. Integration tests verify that the processor is registered and actually runs in the response pipeline.

## References

- [Spring HATEOAS Reference – Representation Model Processors](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.representation-model-processors)
- [RepresentationModelProcessor API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelProcessor.html)
- [RepresentationModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
- [CollectionModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [EntityModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
