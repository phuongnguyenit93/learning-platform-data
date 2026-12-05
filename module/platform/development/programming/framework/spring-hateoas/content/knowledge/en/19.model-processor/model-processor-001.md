# RepresentationModelProcessor

An API can build an order representation from multiple controllers or multiple processing flows. Assemblers already add data and links specific to each use case, yet the entire system may still need certain shared links, such as a link to the customer profile or policy documentation. If that logic is duplicated across every controller, responses can easily miss links or use inconsistent relations.

Spring HATEOAS provides `RepresentationModelProcessor` to process a representation model after the controller or assembler finishes creating it. A processor receives a model of the declared type, adds or adjusts links, and returns the model. This approach fits shared hypermedia rules for a given type of representation.

## What Is RepresentationModelProcessor?

`RepresentationModelProcessor<T>` is an interface in the `org.springframework.hateoas.server` package. The type `T` must be a subtype of `RepresentationModel<?>`. The interface has a single method:

```java
T process(T model);
```

A processor takes a representation model, performs an additional processing step, and returns the model. Typically, a processor adds links or affordances based on data already present in the model. It does not replace the controller, service, or assembler.

A processor can also modify data or replace the model with another instance, provided the return type is compatible with the input type declared in `RepresentationModelProcessor<T>`. In most cases, you simply update the existing model and return that same instance.

In a Spring MVC application configured with Spring HATEOAS, processors are registered as Spring beans. Spring HATEOAS's integration mechanism applies matching processors to the representation model returned from a controller before the model is serialized into JSON or another hypermedia media type.

General processing flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller]
    B --> C[Service fetches data]
    C --> D[Assembler creates RepresentationModel]
    D --> E[RepresentationModelProcessor]
    E --> F[Hypermedia serializer]
    F --> G[HAL or selected media type]
```

The processor runs at the representation finalization step. Therefore, it can add a shared link without requiring changes to every place where the assembler is called.

## When Should You Use a Processor?

A processor is useful when a hypermedia enrichment rule applies to a model type across multiple endpoints. For example:

- Adding a `profile` link to resource documentation for every order representation.
- Adding a link to a support policy or guide related to a resource type.
- Adding shared affordances to a model when business conditions are already represented in the model.
- Standardizing a group of common links for a collection resource.

You should not use a processor for every mapping task. If you need to convert `Order` into `OrderView`, select fields, or create links specific to a single use case, `RepresentationModelAssembler` is usually more appropriate. If only one controller needs a specific link, adding the link directly in that controller can be simpler.

| Component | Primary Responsibility |
| --- | --- |
| Controller | Receives requests, coordinates the use case, and returns the representation. |
| Service | Executes business logic and fetches data. |
| `RepresentationModelAssembler` | Converts domain objects/DTOs into representation models and builds item-level links. |
| `RepresentationModelProcessor` | Adds or adjusts shared links after the model has been created. |
| Serializer | Converts the model into HAL or the negotiated media type. |

## Creating a Processor for EntityModel

Suppose the API has an order DTO:

```java
import java.util.UUID;

public record OrderView(
    UUID id,
    UUID customerId,
    String status
) {
}
```

A processor can add a `customer` link to every `EntityModel<OrderView>`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderRepresentationProcessor
        implements RepresentationModelProcessor<EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> process(EntityModel<OrderView> model) {
        OrderView order = model.getContent();

        if (order != null && order.customerId() != null
                && !model.hasLink("customer")) {
            model.add(linkTo(methodOn(CustomerController.class)
                .one(order.customerId()))
                .withRel("customer"));
        }

        return model;
    }
}
```

The processor is registered with `@Component`, so Spring can detect and manage it as a bean. The generic type `EntityModel<OrderView>` specifies which representation type this processor targets. When applied, the processor reads the DTO content, adds the `customer` link if not already present, and returns the model itself.

This example assumes `CustomerController.one(UUID id)` is the endpoint for reading a customer profile. In a real application, you should handle cases where `customerId` is missing or the relationship is not permitted to be exposed. Whether a link appears should follow the API's contract and access permissions.

### Why Check for a Link Before Adding It?

A model may already have a `customer` link added earlier by an assembler or controller. If the processor unconditionally adds a link with the same relation, the response could contain multiple targets for the same relation, which the client may not expect.

`hasLink(...)` ensures the processor only adds the link when it does not yet exist. If policy requires replacing an existing link, do so explicitly by removing or replacing the link via the `RepresentationModel` API, then test the result. Avoid accidentally creating duplicate relations.

## Processor for CollectionModel

A processor can also target a collection model. For example, an order collection might always need a `profile` link pointing to documentation describing the collection structure:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderCollectionProcessor
        implements RepresentationModelProcessor<CollectionModel<OrderView>> {

    @Override
    public CollectionModel<OrderView> process(
            CollectionModel<OrderView> collection) {

        if (!collection.hasLink("profile")) {
            collection.add(Link.of("https://api.example.com/profiles/orders")
                .withRel("profile"));
        }

        return collection;
    }
}
```

This example uses `CollectionModel<OrderView>` to illustrate a collection whose elements are DTOs directly. If your application returns `CollectionModel<EntityModel<OrderView>>`, the processor's generic type must match that actual collection type.

A collection processor handles the top-level collection model. Do not assume that a processor for `EntityModel<OrderView>` will automatically run recursively on each item inside `_embedded`. If individual items need their own links, add them in the assembler or use an explicit item-processing mechanism and verify the final response.

## Empty Collections and Fallback Types

For a non-empty collection, Spring HATEOAS can infer the element type from its contents. For an empty collection, there are no items to determine the generic payload at runtime due to Java type erasure. As a result, a processor targeting a specific collection type may not be selected if the framework cannot determine the element type.

You can provide a fallback type when creating an empty collection:

```java
CollectionModel<OrderView> empty = CollectionModel.empty(OrderView.class);
```

The fallback type indicates which element type the empty collection represents. This helps the infrastructure recognize the right collection type so it can apply the matching processor. If your API uses collections with elements of type `EntityModel<OrderView>`, provide a fallback type matching the generic structure targeted by the processor and verify it with tests for your version of Spring HATEOAS.

Do not omit collection links simply because there are no items. Self links and collection-level links can still be added directly when creating the model; the fallback type solves type recognition for generic-based processing steps.

## Processors with Custom Models

`RepresentationModelProcessor` is not limited to `EntityModel` or `CollectionModel`. It can target a custom class extending `RepresentationModel`:

```java
import java.util.UUID;

public class OrderModel extends RepresentationModel<OrderModel> {

    private UUID id;
    private String status;

    public OrderModel(UUID id, String status) {
        this.id = id;
        this.status = status;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

Processor for the custom model:

```java
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;

@Component
class OrderCustomModelProcessor
        implements RepresentationModelProcessor<OrderModel> {

    @Override
    public OrderModel process(OrderModel model) {
        model.add(Link.of("https://api.example.com/order-help")
            .withRel("help"));
        return model;
    }
}
```

Because `OrderModel` extends `RepresentationModel<OrderModel>`, it can be handled by `RepresentationModelProcessor<OrderModel>`. Custom models should still be created by an assembler; the processor only adds shared hypermedia aspects.

## Registering and Applying Processors

In a Spring application, a processor is usually registered as a bean using `@Component` or `@Bean`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;

@Configuration
class HypermediaProcessorConfiguration {

    @Bean
    RepresentationModelProcessor<EntityModel<OrderView>> orderProcessor() {
        return model -> {
            OrderView order = model.getContent();
            if (order != null && order.customerId() != null
                    && !model.hasLink("customer")) {
                model.add(linkTo(methodOn(CustomerController.class)
                    .one(order.customerId())).withRel("customer"));
            }
            return model;
        };
    }
}
```

The example above uses a lambda to illustrate registration via `@Bean`; real code requires the corresponding static imports and dependencies. Choose `@Component` for processors with dedicated logic, or `@Bean` when you want centralized configuration.

With Spring Boot and the HATEOAS starter, integration is usually auto-configured. If you configure Spring MVC manually, you must enable appropriate hypermedia support so Spring HATEOAS return value handlers are registered. Simply having a processor bean without the representation-handling integration is not enough to guarantee the processor will be invoked.

`RepresentationModelProcessor` is described as an SPI for processing models returned from Spring MVC controllers. If your application uses Spring WebFlux, do not assume the same MVC return value handler applies; check support for your version and reactive stack or build an equivalent integration mechanism.

## Multiple Processors and Processing Order

An application can have multiple processors for different model types, or multiple processors that apply to the same model type. Keep each processor focused on a single responsibility, such as adding documentation links, collection links, or state-based affordances.

If multiple processors modify the same model, execution order can affect the outcome. You can use Spring's ordering mechanisms such as `@Order` when a deterministic order is genuinely required. However, good design minimizes order dependencies: a processor checks whether a link exists before adding it, does not delete links from other processors, and does not assume another specific processor ran beforehand.

Example of marking order:

```java
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;

@Component
@Order(Ordered.LOWEST_PRECEDENCE)
class OrderDocumentationProcessor
        implements RepresentationModelProcessor<EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> process(EntityModel<OrderView> model) {
        if (!model.hasLink("profile")) {
            model.add(Link.of("https://api.example.com/profiles/order")
                .withRel("profile"));
        }
        return model;
    }
}
```

`@Order` should only be used when there is a clear reason, and the actual order should be verified with tests. Avoid creating chains of mutually dependent processors where changing one bean alters responses across many endpoints.

## Processors Do Not Replace Assemblers

Both assemblers and processors can add links, but their timing and purpose differ:

| Criterion | Assembler | Processor |
| --- | --- | --- |
| Timing | When converting a domain object/DTO into a representation | After the representation model has been created |
| Scope | Usually tied to a specific item type or use case | Shared enrichment rules for a model type |
| Data | Has an explicit source object to map from | Receives an already-created representation model |
| Example | Creating `OrderView`, `self` link, and item-related links | Adding a shared `profile` link to every `EntityModel<OrderView>` |
| Invocation | Controller/service typically calls the assembler explicitly | Spring HATEOAS infrastructure applies registered processors |

If a link needs data that only exists in the domain object and is not exposed in the representation, the assembler is usually the better place. A processor should not have to query the database for each model to add links, as this can cause N+1 queries and increase latency.

## Processors and Security Conditions

A processor can rely on state or user context to decide which links are advertised. For example, adding a `cancel` link only when the order is `PENDING`. However, omitting a link does not prevent a client from calling the endpoint directly.

Every operation must still be authenticated, authorized, and validated for business invariants at the endpoint/service level. A processor only shapes the affordances that the representation advertises to the client. Do not use a processor as the sole security boundary.

Additionally, if responses are cached, links that depend on the user or permissions require an appropriate caching policy. Never allow a shared cache to serve responses containing user-specific links to another user.

## Testing RepresentationModelProcessor

You should have two layers of tests:

1. Unit tests for the processor to verify the input model receives the expected relations and no duplicates are created.
2. Integration tests for the controller to verify the processor is actually applied before the response is serialized.

Unit test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.hateoas.EntityModel;

OrderView order = new OrderView(orderId, customerId, "PENDING");
EntityModel<OrderView> model = EntityModel.of(order);

EntityModel<OrderView> result = processor.process(model);

assertThat(result.hasLink("customer")).isTrue();
```

With MockMvc, verify the link appears in the HAL response:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.customer.href").exists());
```

If the processor adds a link conditionally, test both branches:

```java
mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(jsonPath("$._links.cancel.href").exists());

mockMvc.perform(get("/api/orders/{id}", shippedOrderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

For empty collections, write a dedicated test to verify whether the fallback type allows the processor to be applied as configured. Do not only unit test the `process(...)` method, because that does not prove Spring HATEOAS selected the processor in the MVC pipeline.

## Common Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Using a processor to replace the entire assembler | Domain mapping logic and use-case-specific links become hard to follow. | Use an assembler for model creation; use a processor for shared additions. |
| Processor generic type does not match the returned model type | The processor is not applied to the expected representation. | Declare the exact generic type of `EntityModel`, `CollectionModel`, or custom model. |
| Assuming a processor runs recursively on embedded items | Individual item links may not be added. | Add item links in the assembler and test the collection response. |
| Empty collection without a fallback type | The framework cannot infer the element type to select the processor. | Provide a fallback type for empty collections when needed. |
| Adding the same relation multiple times | Response contains duplicate links or unintended multiple targets. | Check `hasLink(...)` before adding, or replace the link intentionally. |
| Querying the database inside each processor | Increases latency and can create N+1 queries. | Prepare required data in the service/assembler before creating the model. |
| Treating hidden affordances as authorization | Clients can still call the endpoint directly. | Enforce permissions and state checks on the server for every request. |
| Only unit testing `process()` | Fails to catch processors that are unregistered or not invoked in the MVC pipeline. | Add integration tests with MockMvc. |

## Key Takeaways

- `RepresentationModelProcessor<T>` receives a `RepresentationModel` and returns the model after additional processing.
- Register processors as Spring beans using `@Component` or `@Bean`.
- The generic type `T` defines which model type the processor targets; it must match the actual representation type.
- Use processors for shared links or affordances; use assemblers for domain mapping and item-specific links.
- Empty collections may need a fallback type so the framework can identify the element type and select the processor.
- Do not assume a processor runs recursively on items in `_embedded`.
- Avoid duplicate relations, heavy data queries, and processor order dependencies.
- Processors do not replace endpoint authentication/authorization; test both the processor and the MVC pipeline.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – RepresentationModelProcessor](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelProcessor.html)
- [Spring HATEOAS API – CollectionModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [Spring HATEOAS API – RepresentationModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
