# Processor Ordering

In Spring HATEOAS, `RepresentationModelProcessor<T>` lets you enrich or adjust a representation after the controller or assembler creates the model. An application can register multiple processors that apply to the same model type—for example, one processor adds a customer link, another adds a payment link, and a third adds actions based on order status. In such cases, **processor ordering** determines the sequence in which those post-processing steps run.

Spring HATEOAS uses Spring's ordering mechanism to sort processors. You can declare the order using the `@Order` annotation or by implementing `Ordered`. Smaller order values mean the processor runs earlier. If the order between processors affects the outcome, assign distinct values and test the actual processing chain.

## 1. Where Does RepresentationModelProcessor Run?

`RepresentationModelProcessor<T>` belongs to the `org.springframework.hateoas.server` package. Type `T` must extend `RepresentationModel<?>`. The interface has a single method:

```java
public interface RepresentationModelProcessor<T extends RepresentationModel<?>> {

    T process(T model);
}
```

A processor receives a representation model, performs a post-processing step, and returns the model so it can continue to be serialized into the response's media type. It can add links, alter representation data, or return another instance of the declared type.

In Spring MVC integration, Spring HATEOAS registers a mechanism to invoke matching `RepresentationModelProcessor` beans on models returned by controllers before passing the response to serialization. As a result, controllers do not need to call each processor manually.

For example, the controller and assembler create an `EntityModel<OrderRepresentation>` containing order data and a `self` link. A separate processor can add a payment link without putting `PaymentController` details into `OrderController` or the order assembler.

## 2. Processors Only Apply to Matching Model Types

The processor's generic type specifies which representation type it handles. For example:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderProcessor
        implements RepresentationModelProcessor<EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> process(
            EntityModel<OrderRepresentation> model) {
        // Enrich the representation of OrderRepresentation.
        return model;
    }
}
```

This processor is registered for `EntityModel<OrderRepresentation>`. It is not a general processor for every `EntityModel` regardless of content type. Spring HATEOAS's mechanism inspects generic types to select processors matching the model being processed.

This matters when an application has multiple distinct representations, such as `EntityModel<OrderRepresentation>`, `EntityModel<CustomerRepresentation>`, and `CollectionModel<EntityModel<OrderRepresentation>>`. Declare the exact generic type for the model you want to post-process so logic for one resource is not applied to another.

In the examples below, `OrderRepresentation` is the DTO exposed in responses:

```java
import java.util.UUID;

public record OrderRepresentation(UUID id, String status) {
}
```

With `CollectionModel`, Java type erasure means the runtime cannot always determine the element type from a generic declaration alone. Spring HATEOAS can inspect the elements inside the collection to determine the type. Therefore, by default, a processor may not be invoked for an empty collection. If you need to process empty collections as well, supply a fallback type matching the payload type declared by the processor—such as `CollectionModel.empty(OrderRepresentation.class)` when the collection directly contains `OrderRepresentation`, or by calling `withFallbackType(...)` on the created collection.

## 3. Declaring Order with @Order

The simplest approach is placing `@Order` on the processor class:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Component
@Order(10)
class OrderIdentityProcessor
        implements RepresentationModelProcessor<EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> process(
            EntityModel<OrderRepresentation> model) {
        model.add(Link.of("/orders/" + model.getContent().id() + "/history")
                .withRel("history"));
        return model;
    }
}
```

Another processor can run afterward:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Component
@Order(20)
class OrderActionProcessor
        implements RepresentationModelProcessor<EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> process(
            EntityModel<OrderRepresentation> model) {

        if ("DRAFT".equals(model.getContent().status())) {
            model.add(Link.of("/orders/" + model.getContent().id() + "/submit")
                    .withRel("submit"));
        }

        return model;
    }
}
```

In this example, `OrderIdentityProcessor` has order `10` and runs before `OrderActionProcessor` with order `20`. Each processor receives the result of the previous step, so the second processor observes the model already enriched by the first.

The `OrderRepresentation` class and URI structure are illustrative examples. Real applications should build links from controller mappings using `WebMvcLinkBuilder` or `EntityLinks` where appropriate, rather than concatenating fixed URI strings.

## 4. Rules for Order Values

Spring uses numeric ordering to sort processors:

| Value | Relative Meaning |
| --- | --- |
| `@Order(0)` | Higher priority, runs earlier than `@Order(10)` |
| `@Order(10)` | Runs before `@Order(20)` |
| `@Order(20)` | Runs after processors with smaller values |
| No order declared | Defaults to the lowest priority (`Ordered.LOWEST_PRECEDENCE`) |

Smaller values have higher priority and run first. Larger values run later. You can leave gaps such as `10`, `20`, `30` to make it easy to insert new processors in between as the system evolves.

If multiple processors share the same order value, do not rely on bean registration order or class name alphabetical order to infer execution order. When the result depends on which processor runs first, assign different values. If they are independent, sharing a priority level is acceptable, though implicit dependencies should still be avoided.

## 5. Using Ordered Instead of @Order

In addition to the annotation, a processor can implement `org.springframework.core.Ordered` and return a value from `getOrder()`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.core.Ordered;
import org.springframework.stereotype.Component;

@Component
class OrderAuditProcessor
        implements RepresentationModelProcessor<EntityModel<OrderRepresentation>>, Ordered {

    @Override
    public int getOrder() {
        return 30;
    }

    @Override
    public EntityModel<OrderRepresentation> process(
            EntityModel<OrderRepresentation> model) {
        model.add(Link.of("/orders/" + model.getContent().id() + "/audit")
                .withRel("audit"));
        return model;
    }
}
```

`Ordered` is suitable when the priority value must be computed dynamically or supplied by an object's configuration. For a fixed order, `@Order` is usually shorter and easier to read.

Do not implement both mechanisms at once without a clear reason. If a processor both implements `Ordered` and carries `@Order`, Spring's precedence rules may cause the `Ordered` value to take precedence over annotation metadata. Pick a single source of order configuration to avoid confusing readers.

## 6. Execution Order and Combined Results of Multiple Processors

Suppose a representation is processed by three processors:

```mermaid
flowchart TD
    A[Controller / assembler creates EntityModel] --> B[Processor order 10: adds history link]
    B --> C[Processor order 20: adds submit link by status]
    C --> D[Processor order 30: adds audit link]
    D --> E[HAL serializer builds response]
```

This ordering is useful when one processor depends on the output of an earlier one. For example:

- The first processor normalizes data or adds foundational links.
- The second processor inspects the normalized model to decide whether to add action links.
- The third processor adds audit links or shared metadata.

A later processor sees the model modified by an earlier one if they mutate the same instance. If a processor returns a new instance, the next processor receives that returned instance. Therefore, always return the processed model; do not mutate an object and return `null` or an incompatible representation type.

Avoid creating complex dependencies across many processors. If a step only makes sense after another step has run, document the order explicitly, assign distinct `@Order` values, and test the final output. If logic is tightly coupled and only used for one resource, consider keeping it together in the assembler rather than splitting it across multiple processors.

## 7. Registering Processors in Spring

Processors must be managed by Spring so the Spring HATEOAS infrastructure can discover and invoke them. You can use `@Component`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Component
@Order(10)
class PaymentLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> process(
            EntityModel<OrderRepresentation> model) {
        model.add(Link.of("/payments/{orderId}")
                .expand(model.getContent().id())
                .withRel("payments"));
        return model;
    }
}
```

Or register via `@Bean`:

When using this approach, remove `@Component` from `PaymentLinkProcessor` so Spring registers only one bean.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;

@Configuration
class ModelProcessorConfiguration {

    @Bean
    @Order(10)
    PaymentLinkProcessor paymentLinkProcessor() {
        return new PaymentLinkProcessor();
    }
}
```

Choose one registration approach per processor. If a class is both component-scanned via `@Component` and created again via `@Bean`, you may accidentally register two instances and run the processor twice.

## 8. Processors and Assemblers Have Different Responsibilities

`RepresentationModelAssembler` and `RepresentationModelProcessor` can both affect a representation, but they are used at different stages and scopes:

| Component | Primary Role | Appropriate Scope |
| --- | --- | --- |
| `RepresentationModelAssembler` | Converts domain objects/DTOs into models and creates core links | Presentation logic specific to one resource type |
| `RepresentationModelProcessor` | Post-processes already-created models, adds links, or adjusts content | Shared logic, cross-cutting integration across multiple controllers or resources |

For example, the order assembler may create `self`, `customer`, and `items`. A payment processor can add a `payments` link to every `EntityModel<OrderRepresentation>` awaiting payment. This keeps payment details decoupled from the order assembler.

Processors should not replace business services. They may read state already present in the model or use a dependency to determine appropriate links, but they should not execute transactions such as charging payments, cancelling, or deleting resources while building the response.

## 9. Testing Processor Order

To verify actual execution order, you can create a representation that records the list of executed steps:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.hateoas.RepresentationModel;

class ProcessorTraceModel extends RepresentationModel<ProcessorTraceModel> {

    private final List<String> steps = new ArrayList<>();

    public void addStep(String step) {
        steps.add(step);
    }

    public List<String> getSteps() {
        return steps;
    }
}
```

Two processors append trace markers in their declared order:

```java
import org.springframework.core.annotation.Order;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
@Order(10)
class FirstTraceProcessor implements RepresentationModelProcessor<ProcessorTraceModel> {

    @Override
    public ProcessorTraceModel process(ProcessorTraceModel model) {
        model.addStep("first");
        return model;
    }
}

@Component
@Order(20)
class SecondTraceProcessor implements RepresentationModelProcessor<ProcessorTraceModel> {

    @Override
    public ProcessorTraceModel process(ProcessorTraceModel model) {
        model.addStep("second");
        return model;
    }
}
```

A test controller returns a fresh model:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProcessorProbeController {

    @GetMapping("/processor-probe")
    ProcessorTraceModel probe() {
        return new ProcessorTraceModel();
    }
}
```

With Spring MVC and `MockMvc`, verify the response contains `steps` in the expected order:

```java
mockMvc.perform(get("/processor-probe"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.steps[0]").value("first"))
        .andExpect(jsonPath("$.steps[1]").value("second"));
```

This is an illustrative example; real tests need the processors and controller registered in the same Spring test context along with the proper Spring MVC/JUnit imports. The key point is testing through the controller infrastructure to confirm processors are invoked automatically, rather than only calling `process(...)` manually.

## 10. Additional Cases to Test

- Processors with matching generic types are invoked for the target model.
- A processor for one model type is not mistakenly applied to another type.
- Lower `@Order` values execute before higher values.
- Unordered processors are not relied upon for steps with explicit ordering dependencies.
- Multiple processors modifying relations do not create unintended duplicate links.
- Subsequent processors receive the exact model returned by previous processors.
- Processors return the exact declared model type.
- Empty collections are handled properly if a processor targets `CollectionModel`; supply a fallback type when element type inference is needed.
- Processors only add links when representation conditions are met.
- The final response serializes content, links, and media type accurately.

## 11. Common Mistakes

**Assuming bean registration order equals processor order:** Spring uses ordering metadata to sort processors. Declare `@Order` or `Ordered` when sequence matters.

**Reversing the meaning of order values:** `@Order(10)` runs before `@Order(20)`, not after. Smaller numbers mean higher priority.

**Using the same order value for dependent steps:** if two processors share the same value, do not rely on relative ordering. Assign distinct values.

**Thinking every processor runs for every representation:** generic type determines applicability scope. Declare the exact `EntityModel<T>` or `CollectionModel<T>`.

**Forgetting to return the model:** `process(...)` must return the processed representation so the pipeline can continue.

**Registering a processor twice:** component scanning via `@Component` combined with a `@Bean` method can run the logic twice. Register only a single instance.

**Using processors in place of business logic:** processors should focus on post-processing representations. Transactions and business rule checks belong in the service/domain layer.

## 12. Processor Ordering Design Checklist

- Identify the exact representation type each processor handles.
- Register each processor as a Spring bean.
- Use `@Order` for fixed ordering or `Ordered` for programmatically computed ordering.
- Remember that smaller numbers run first and the default value is `Ordered.LOWEST_PRECEDENCE`.
- Use distinct order values when steps depend on one another.
- Keep processors independent when possible; group tightly coupled logic into the same assembler or processor.
- Return the proper model type after processing.
- Handle empty collections with a fallback type when necessary.
- Test ordering via Spring MVC integration and verify the final representation.
- Avoid duplicate processor registrations and business side effects during response assembly.

Processor ordering helps organize hypermedia post-processing steps into a predictable sequence. By choosing the right generic type, registering each processor once, and using `@Order` or `Ordered` explicitly, an application can add links across multiple resources while maintaining control over the representation before serialization.

## References

- [Spring HATEOAS Reference — Representation Model Processors](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#representation-model-processors)
- [RepresentationModelProcessor API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelProcessor.html)
- [RepresentationModelProcessorInvoker API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelProcessorInvoker.html)
