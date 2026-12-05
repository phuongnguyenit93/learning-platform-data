# Conditions for Applying RepresentationModelProcessor

Spring HATEOAS provides `RepresentationModelProcessor` to enrich or adjust a representation model before it is returned to the client. A processor can add shared links for a model type, or advertise a relation when data satisfies a specific condition. However, a processor is only applied when it is registered in the Spring context and the model type it declares matches the representation passing through the hypermedia processing flow.

This lesson focuses on the conditions under which a processor is invoked, how to scope it with generic types, how to implement business conditions inside `process(...)`, and how to test both applied and non-applied cases. The running example is an order management API where the `cancel` relation is only advertised for pending orders.

## 1. At Which Stage Does RepresentationModelProcessor Run?

An assembler typically converts a domain object into a model and builds links directly tied to the resource. `RepresentationModelProcessor` participates in the representation-processing step after the model is created, before the response is serialized and sent to the client.

General flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller]
    B --> C[Service fetches data]
    C --> D[Assembler creates RepresentationModel]
    D --> E[Matching RepresentationModelProcessor]
    E --> F[Hypermedia serialization]
    F --> G[HTTP response]
```

A matching processor can add links or update the model at step E. As a result, shared logic for a representation type can live outside individual controllers and assemblers.

For example, the assembler builds an `EntityModel<OrderView>` with order data and a self link. A processor can inspect the order status and add a `cancel` relation if the condition holds. Controllers do not need to duplicate the same logic across every endpoint returning that model type.

## 2. First Condition: The Processor Must Be a Spring Bean

Spring HATEOAS needs to find the processor in the application context to integrate it into the representation-processing pipeline. The standard way is to annotate the class with `@Component` or register it via a `@Bean` method in a Spring configuration class.

Example:

```java
@Component
class OrderModelProcessor
        implements RepresentationModelProcessor<EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> process(EntityModel<OrderView> model) {
        return model;
    }
}
```

This class must lie within component-scan scope or be imported into the application context. If you simply instantiate it with `new OrderModelProcessor()` in a test or service, Spring HATEOAS will not know about that instance to invoke it automatically.

You can also register it explicitly:

```java
@Configuration
class HypermediaConfiguration {

    @Bean
    OrderModelProcessor orderModelProcessor() {
        return new OrderModelProcessor();
    }
}
```

Do not register the same processor in multiple ways if that creates multiple beans for the same purpose. If the processor appears twice in the context, the same processing step may run multiple times.

## 3. Second Condition: The Model Type Must Match the Processor's Generic Type

The generic parameter of `RepresentationModelProcessor<T>` determines which representation type the processor intends to handle. `T` must be a type extending `RepresentationModel<?>`.

Example:

```java
class OrderModelProcessor
        implements RepresentationModelProcessor<EntityModel<OrderView>> {
    // Only processes representations of type EntityModel<OrderView>.
}
```

This processor is designed for `EntityModel<OrderView>`. It is not a general processor for all JSON responses, plain `OrderView` DTOs, or every model in the application.

A few examples of type scope:

| Processor Generic Type | Targeted Representation |
| --- | --- |
| `RepresentationModelProcessor<EntityModel<OrderView>>` | Model wrapping `OrderView`. |
| `RepresentationModelProcessor<OrderModel>` | Dedicated model class `OrderModel`. |
| `RepresentationModelProcessor<CollectionModel<EntityModel<OrderView>>>` | Collection model containing `EntityModel<OrderView>` items. |

Declare the exact model type that the controller or assembler actually returns. If an endpoint returns `OrderModel` while the processor declares `EntityModel<OrderView>`, that processor does not target the endpoint's representation.

## 4. Third Condition: The Representation Must Flow Through Spring HATEOAS Integration

Having a processor bean with a matching generic type is not enough if the model does not pass through Spring's hypermedia processing flow. In a Spring MVC application, Spring HATEOAS integrates representation model processing with controller return-value handling. Spring Boot setups with the HATEOAS starter usually configure the required integration; in manual configurations, appropriate hypermedia support must be enabled.

Processors are applied when a controller returns a matching representation model through the integrated web pipeline. If code simply calls `assembler.toModel(order)` directly inside a unit test, that call only builds the model; it does not pass through Spring MVC response processing. Therefore, do not expect processor beans to run automatically in a plain assembler unit test.

Common situations where a processor does not trigger automatically:

- The controller returns a plain DTO or `String` instead of a representation model.
- The processor has not been registered as a Spring bean.
- The processor's generic type does not match the model being processed.
- The model is created and used directly in a unit test without going through Spring HATEOAS web integration.
- Required hypermedia web support has not been enabled in a custom setup.

When unsure whether a processor is invoked, verify it with an HTTP test via MockMvc or WebTestClient instead of only calling assembler methods directly.

## 5. Distinguishing Type Conditions from Business Conditions

There are two distinct layers of conditions:

1. **Processor applicability condition:** Spring HATEOAS determines whether the processor matches the representation model being handled. This relates to bean registration, generic type, and web integration flow.
2. **Processing condition inside the processor:** the `process(...)` method inspects the model's content or application policy to decide whether to modify the model.

For example, `OrderModelProcessor` applies to every `EntityModel<OrderView>` it targets, yet only adds the `cancel` link when the order status is `PENDING`:

```java
@Component
class OrderModelProcessor
        implements RepresentationModelProcessor<EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> process(EntityModel<OrderView> model) {
        OrderView order = model.getContent();

        if ("PENDING".equals(order.status()) && !model.hasLink("cancel")) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.id())).withRel("cancel"));
        }

        return model;
    }
}
```

The status check does not decide whether Spring invokes the processor. It decides what the processor does after it has been applied. If the status is `SHIPPED`, the processor may still be called, yet it does not add the `cancel` link.

## 6. When Does a Processor Match a Model Type?

Choose the generic type according to the scope of responsibility:

- If the logic applies only to `EntityModel<OrderView>`, declare that exact type.
- If the logic applies only to a custom model class, target that class.
- If the logic is for a collection, declare a processor for the corresponding `CollectionModel` type.
- If the logic truly applies across multiple representation types, consider an appropriate base type and carefully test its effect on all subtype models.

Example processor for an order collection:

```java
@Component
class OrderCollectionProcessor implements
        RepresentationModelProcessor<CollectionModel<EntityModel<OrderView>>> {

    @Override
    public CollectionModel<EntityModel<OrderView>> process(
            CollectionModel<EntityModel<OrderView>> collection) {

        collection.add(linkTo(methodOn(OrderController.class).all())
                .withSelfRel());
        return collection;
    }
}
```

This processor targets the collection-level representation. It adds a self link for the list without replacing individual item self links. Items should have their own links created by their assembler.

Do not assume a processor for `EntityModel<OrderView>` will automatically run recursively on each embedded element inside a `CollectionModel`. Target the root model handled by the response flow, and use the assembler to create item links. If you need to process a collection model, declare a processor for the collection model and test its actual scope.

## 7. Using Processors for Shared Link Logic

Processors are useful when the same model type needs a group of links or post-processing rules across multiple endpoints. For instance, every order representation might advertise a link to documentation or a support policy.

```java
@Component
class OrderHelpProcessor
        implements RepresentationModelProcessor<EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> process(EntityModel<OrderView> model) {
        if (!model.hasLink("help")) {
            model.add(Link.of("/help/orders", "help")
                    .withTitle("Order guide"));
        }

        return model;
    }
}
```

If multiple controllers return the same `EntityModel<OrderView>` type, a processor can apply shared link rules without repeating them in each assembler. However, links specific to a single endpoint should be created in the corresponding assembler or controller.

The `hasLink("help")` check avoids re-adding a relation that already exists. This check is useful for relations that should appear only once. For relations allowed to have multiple links, such as `alternate`, do not apply a blanket deduplication rule mechanically.

## 8. Combining Business State and Access Permissions

A processor can decide whether to advertise a link based on resource state. For example:

| Order Status | `cancel` Link |
| --- | --- |
| `PENDING` | May be advertised if business policy allows. |
| `PROCESSING` | Depends on cancellation rules in the application. |
| `SHIPPED` | Not advertised if the order can no longer be cancelled. |
| `CANCELLED` | Do not advertise the cancellation operation again. |

If the link also depends on the current user, the processor can collaborate with an application access-permission policy to decide whether to advertise the affordance. Keep permission evaluation in a dedicated service/policy rather than writing complex security logic directly inside the processor.

Whether the link appears or not, the target endpoint must still authenticate the user, check permissions on that specific resource, and re-verify state when the request arrives. The processor only shapes client discoverability; it does not protect the endpoint and does not replace authorization.

## 9. What Should and Should Not a Processor Do?

Processors are well suited for lightweight, clearly scoped post-processing tasks:

- Adding shared links for a representation type.
- Adding relations when model data satisfies a condition.
- Standardizing a set of shared hypermedia metadata.
- Adding collection-level links for a collection model type.

Do not turn a processor into the place where all representation-building logic lives:

- Do not reload domain entities for every model if the assembler already had the needed data.
- Avoid per-item database queries, as they can cause N+1 queries.
- Do not call slow network services or perform blocking operations during response serialization.
- Do not modify business data; processors handle representations.
- Do not add action links without clear rules for state and permissions.
- Do not store request state in fields of a singleton processor.

If logic requires substantial business data, have the service load the data or build a view model containing sufficient information before the processor runs. The processor should consume an already-prepared model and make small, easily testable decisions.

## 10. When Should You Use an Assembler Instead of a Processor?

Both assemblers and processors can add links, but their timing and scope of responsibility differ:

| Criterion | Assembler | Model processor |
| --- | --- | --- |
| Timing | When converting a domain object into a representation. | After the representation is created in the hypermedia processing pipeline. |
| Scope | Usually tied to a specific resource type and conversion rules. | Can apply to any response model matching the generic type. |
| Data | Can accept a domain object and transform its fields. | Usually operates on an already-created model. |
| Well suited for | Data fields, self links, direct item relations. | Shared links, post-processing rules across multiple endpoints. |
| Testing | Call `toModel` or `toCollectionModel` directly. | Test the `process` method and integrated HTTP flow. |

If only one endpoint needs the `customer` relation, adding it in the assembler is usually clearer. If every order representation needs a `help` link, a processor can reduce duplication. If a collection needs a `self` link, you can build it in the controller or use a processor targeting the collection model; choose a single owner for that link to avoid duplicate relations.

## 11. Testing Conditions for Applying Processors

You should have both unit tests for the `process(...)` logic and integration tests to verify Spring automatically applies the processor in responses.

### Unit Test: Allowed State

```java
@Test
void addsCancelLinkForPendingOrder() {
    OrderView view = new OrderView(orderId, "PENDING", total);
    EntityModel<OrderView> model = EntityModel.of(view);

    EntityModel<OrderView> result = processor.process(model);

    assertThat(result.hasLink("cancel")).isTrue();
}
```

### Unit Test: Disallowed State

```java
@Test
void doesNotAddCancelLinkForShippedOrder() {
    OrderView view = new OrderView(orderId, "SHIPPED", total);
    EntityModel<OrderView> model = EntityModel.of(view);

    EntityModel<OrderView> result = processor.process(model);

    assertThat(result.hasLink("cancel")).isFalse();
}
```

These examples assume `OrderView` is a record and `processor` has been injected. Unit tests call `process` directly to verify business conditions, though they do not yet confirm that Spring HATEOAS automatically invokes the processor bean.

### Integration Test: Processor Applied Over HTTP

With MockMvc, call the real endpoint and verify the relation appears in HAL:

```java
mockMvc.perform(get("/orders/{id}", pendingOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For a shipped order:

```java
mockMvc.perform(get("/orders/{id}", shippedOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

Integration tests verify bean registration, model type matching, web integration, and the processing conditions inside the processor. If a processor does not run, check each of those conditions in order rather than only editing `process` logic.

## 12. Common Mistakes

**Forgetting to register the bean.** A class implementing the interface without being managed by Spring will not be discovered automatically. Use `@Component` or `@Bean`.

**Mismatched generic declaration.** A processor for `EntityModel<OrderView>` does not target `OrderModel` or a plain DTO. Verify the exact type the controller returns.

**Testing only the assembler and concluding the processor works.** Assembler unit tests do not pass through web integration's model-processing step. Use HTTP tests to confirm the processor runs automatically.

**Confusing applicability conditions with business conditions.** The generic type determines model scope; `if` statements inside `process` decide whether to modify the model.

**Putting every link into processors.** Endpoint-specific links belong in the assembler or controller. Processors should only handle rules with shared scope.

**Adding duplicate links.** Check whether a relation already exists before adding links that should only appear once.

**Assuming links protect the endpoint.** The server must still authenticate, authorize, and validate state on incoming requests.

**Querying or blocking inside a processor.** Processors run during response creation; heavy operations increase latency and can affect the processing pipeline. Prepare data in the service or assembler.

## 13. Practice Exercise and Completion Criteria

Implement a processor for the order API:

1. Create `OrderModelProcessor` implementing `RepresentationModelProcessor<EntityModel<OrderView>>`.
2. Register the processor using `@Component` or `@Bean`.
3. Verify the controller returns `EntityModel<OrderView>` so the processor targets it.
4. Inside `process`, add the `cancel` link only when the status allows it.
5. Ensure the link is not added repeatedly if the model already has the `cancel` relation.
6. Write unit tests for `PENDING`, `SHIPPED`, and `CANCELLED` statuses.
7. Use MockMvc to verify the processor is applied in the HAL response.
8. Create an endpoint returning another model type and confirm the order processor does not alter that representation.
9. If a collection-level link is needed, declare a separate processor for the collection model or build the link in the controller; do not re-add item links.
10. Verify the cancel endpoint still rejects requests lacking permission or in an invalid state.

You understand the conditions for applying a processor when you can explain the roles of Spring beans, generic model types, and web integration; distinguish them from business conditions inside `process(...)`; choose the right item or collection scope; and demonstrate the behavior with both unit tests and integration tests. When placed appropriately, `RepresentationModelProcessor` adds shared hypermedia without making assemblers and controllers repeat the same rules.
