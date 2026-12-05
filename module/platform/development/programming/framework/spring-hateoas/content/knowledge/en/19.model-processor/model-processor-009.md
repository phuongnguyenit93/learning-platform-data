# Avoiding Hidden Logic in Processors

Spring HATEOAS provides **RepresentationModelProcessor** to add or adjust hypermedia after a representation has already been built. This mechanism is useful when a relation needs to be advertised across multiple responses—for example, adding a link on every order representation to a payment capability managed by another controller.

However, processors are automatically applied by Spring HATEOAS to representation models matching the processor's declared generic type. Controllers usually do not call processors directly, so a bean added to ApplicationContext can alter responses across many endpoints without being visible to someone reading the controller. If you put data queries, business rules, permission checks, or state decisions into a processor, important logic becomes hidden from the main flow.

This lesson explains how processors work, distinguishes responsibilities suited for processors versus assemblers, identifies signs of hidden logic, addresses ordering and model types, and shows how to test to ensure responses do not change unexpectedly.

The examples use an order representation with an explicit status type:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

enum OrderStatus {
    AWAITING_PAYMENT, PROCESSING, DELIVERED
}

record OrderRepresentation(
    UUID id,
    OrderStatus status,
    BigDecimal total
) {}
~~~

The remaining controller, service, and domain classes represent existing components in the application.

The target handler for the payment link can be declared as follows:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/payments")
public class PaymentController {

    @GetMapping("/orders/{orderId}")
    public EntityModel<PaymentRepresentation> forOrder(
            @PathVariable UUID orderId) {
        return paymentAssembler.toModel(
            paymentService.findForOrder(orderId)
        );
    }
}
~~~

## 1. What Does RepresentationModelProcessor Do?

**RepresentationModelProcessor<T>** is an SPI in the **org.springframework.hateoas.server** package. It takes a representation model, performs post-processing, and returns the processed model:

~~~java
public interface RepresentationModelProcessor<
        T extends RepresentationModel<?>> {

    T process(T model);
}
~~~

A processor is typically registered as a Spring bean. In Spring MVC, the Spring HATEOAS infrastructure discovers processors and applies them to controller return values when the model type matches.

For example, the order system already has an **EntityModel<OrderRepresentation>** with a self link. A payment feature managed by **PaymentController** needs to add a payment link to the order representation. A processor can add that link without forcing the order assembler to know payment controller details.

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class PaymentLinkProcessor implements
        RepresentationModelProcessor<EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> process(
            EntityModel<OrderRepresentation> model) {

        OrderRepresentation order = model.getContent();

        Link payment = linkTo(
            methodOn(PaymentController.class).forOrder(order.id())
        ).withRel("payments");

        if (!model.hasLink("payments")) {
            model.add(payment);
        }

        return model;
    }
}
~~~

This processor has one narrow responsibility: adding the **payments** relation to the order representation. It does not query the database, change order status, or execute a payment.

Spring HATEOAS automatically applies matching processors inside Spring MVC's response processing flow. Therefore, the controller simply returns the representation model as usual; there is no need to call **process(...)** manually.

## 2. Why Can Processors Hide Logic?

Consider the controller:

~~~java
@GetMapping("/{id}")
public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
    Order order = service.findById(id);
    return assembler.toModel(order);
}
~~~

Reading the controller alone, you see the response being built by the assembler. Yet if the ApplicationContext also contains the following processors:

- A processor that adds a payment link.
- A processor that adds an admin link.
- A processor that changes a relation or deletes an existing link.
- A processor that reads user permissions and modifies links.
- A processor that queries related data before adding links.

then the actual response is no longer determined solely by the controller and assembler.

This is why processors can easily conceal logic: they operate in an automatic post-processing phase and can affect many endpoints returning compatible model types.

Common consequences include:

1. **Harder response tracing:** developers reading the controller and assembler do not see where links are added or modified.
2. **Broad blast radius:** a single processor can affect multiple controllers returning the same representation type.
3. **Harder condition management:** logic depending on state or users can become scattered across many processors.
4. **Incomplete test coverage:** assembler unit tests do not pass through the automatic processor mechanism.
5. **Order dependencies:** multiple processors modifying the same model can produce unpredictable results if they depend on each other's changes.

Processors are not a bad mechanism. The problem arises when they are used to hide decisions that readers of the business flow need to see clearly.

## 3. Dividing Responsibilities Between Assembler, Service, and Processor

An easy-to-follow organization lets each component own one kind of decision.

| Component | Primary Responsibility | Example |
|---|---|---|
| Controller | Receives requests, calls services, and chooses the HTTP response | Returns an order resource or 404 |
| Service/domain | Executes business rules and checks conditions | Determines whether an order can be paid or cancelled |
| RepresentationModelAssembler | Builds the DTO/model, maps data and resource-specific links | Creates self, customer, cancel |
| RepresentationModelProcessor | Adds shared hypermedia after the model has been created | Adds a shared payment link for orders |
| Security layer | Authenticates and authorizes requests | Blocks users without permission to cancel an order |

Assemblers fit links that depend directly on the resource and its business state. Services or domain models should own rules determining whether an action is valid. Processors fit shared link additions decoupled from initial representation construction.

A helpful rule of thumb: if someone needs to read the controller to understand a business decision, place that decision in the service/domain or in an assembler explicitly called by the controller. Only use a processor when automatic post-processing is an intentional part of the hypermedia contract.

## 4. Example: Placing Action Logic in the Assembler

Suppose the **cancel** link should only be advertised when the order is in a cancellable state. This is a business rule directly affecting what operations are available on the resource.

Do not hide this condition inside a global processor if it belongs specifically to the order representation. Place the condition in the assembler:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        var body = new OrderRepresentation(
            order.getId(),
            order.getStatus(),
            order.getTotal()
        );

        var model = EntityModel.of(
            body,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel()
        );

        if (order.canCancel()) {
            model.add(
                linkTo(methodOn(OrderController.class).cancel(order.getId()))
                    .withRel("cancel")
            );
        }

        return model;
    }
}
~~~

When reading **toModel**, reviewers immediately see the condition for creating the cancel link. The **canCancel()** rule belongs to the domain model or is decided by a service/domain policy; the assembler simply uses the result to build the representation.

If cancellation depends on user permissions, let the security/domain service evaluate permissions and pass the result into representation building. Do not treat the presence or absence of a link as endpoint protection. The cancel endpoint must still check permissions and state on the server when a request arrives.

## 5. When Is a Processor the Right Choice?

A processor is appropriate when adding a hypermedia capability with a clear scope that is shared across a representation type without altering core business rules.

Suitable cases often include:

- Adding a link to a capability in another bounded context needed by multiple responses.
- Adding documentation or profile links shared by a representation type.
- Adding a standardized relation at the collection level.
- Adding a navigation link based on data already present in the model.
- Applying a uniform hypermedia presentation rule to every representation of a specific type.

Example of help documentation for every order:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
public class OrderDocumentationProcessor implements
        RepresentationModelProcessor<EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> process(
            EntityModel<OrderRepresentation> model) {

        if (!model.hasLink("describedby")) {
            model.add(
                Link.of("/docs/orders")
                    .withRel("describedby")
                    .withTitle("Order resource documentation")
            );
        }

        return model;
    }
}
~~~

The **describedby** link means the same thing for every order representation. The processor does not need to know which endpoint built the model and does not need to read order state to make business decisions.

If a link only appears on a single endpoint or depends on a complex business decision, the assembler is usually the better place.

## 6. Signs a Processor Contains Too Much Logic

Re-examine the design if **process(...)** shows one or more of these signs:

| Sign | Why It Is Concerning | How to Address |
|---|---|---|
| Calling a repository or querying the database | Responses depend on hidden I/O during post-processing | Prepare data in the service before assembly |
| Calling a REST client or message broker | Introduces extra dependencies and network failures outside the controller flow | Orchestrate in the service/application layer |
| Performing state transitions or writing data | Processor turns response building into a side-effectful step | Move actions into service/domain commands |
| Making authorization decisions on its own | May mislead clients into treating links as execution rights | Use Spring Security and enforce permissions at endpoints |
| Containing many business branches | Important rules are separated from the main flow | Put policies in domain/service; let the assembler use the result |
| Mutating the model's content | Response data changes after the assembler finishes | Map content in the assembler or DTO mapper |
| Depending on another processor running first | Behavior becomes confusing if order changes | Design independent processors or declare explicit order |
| Building links with many per-endpoint rules | Processor becomes a dumping ground for controller logic | Build links in the respective assemblers |

A processor may read content to build links. However, reading already-available data is different from fetching new data or executing business logic. Keep processors fast, predictable, and focused on hypermedia enrichment.

## 7. Do Not Use Processors as a Security Barrier

A link is not an authorization token. Omitting the **cancel** link from a response only tells the client that the operation is not advertised at that moment; it does not prevent requests from being sent directly.

For example, a client may hold onto an older response from when the order was in the PROCESSING state. Later, the order transitions to DELIVERED, yet the client still sends a request to the saved cancel URI.

The endpoint must re-verify conditions:

~~~java
@PostMapping("/{id}/cancellation")
public ResponseEntity<Void> cancel(@PathVariable UUID id) {
    Order order = service.findById(id);

    authorizationService.assertCanCancel(order);
    service.cancel(order);

    return ResponseEntity.noContent().build();
}
~~~

A processor can add links based on the representation, but it does not replace endpoint authentication, authorization, or state checks. Do not put request-rejection logic or HTTP status modifications inside a processor.

If a link depends on user permissions, evaluate permissions in the security/domain layer and build the representation from the resolved outcome. When using a processor to add permission-based links, ensure the permission check is purely for consistent presentation while endpoints enforce independent checks.

## 8. Applicability Scope by Generic Type

A processor declares the model type it handles:

~~~java
@Component
public class PaymentLinkProcessor implements
        RepresentationModelProcessor<EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> process(
            EntityModel<OrderRepresentation> model) {
        // ...
        return model;
    }
}
~~~

Spring HATEOAS inspects the generic types of registered processors to find those matching the returned representation model. Therefore, the generic type is a critical part of applicability scope.

Examples:

| Declared Processor | Target Model |
|---|---|
| **RepresentationModelProcessor<EntityModel<OrderRepresentation>>** | Order representation as an EntityModel |
| **RepresentationModelProcessor<EntityModel<CustomerRepresentation>>** | Customer representation as an EntityModel |
| **RepresentationModelProcessor<CollectionModel<EntityModel<OrderRepresentation>>>** | Order collection with EntityModel elements |
| **RepresentationModelProcessor<OrderModel>** | Custom model OrderModel |

Avoid declaring a processor with an overly general type and then doing a series of **instanceof** checks or content casts inside. Specific generic types let Spring HATEOAS scope the processor and make the impact obvious right at the declaration.

A processor also needs to be registered as a Spring bean for the infrastructure to detect it. You can use **@Component** or declare a **@Bean** in configuration:

~~~java
@Configuration
public class HypermediaConfiguration {

    @Bean
    PaymentLinkProcessor paymentLinkProcessor() {
        return new PaymentLinkProcessor();
    }
}
~~~

Do not register the same processor in multiple ways, as that can cause the same processing step to be applied repeatedly.

## 9. Be Careful with Empty CollectionModel Instances

With **CollectionModel**, the infrastructure needs to determine the element type to select matching processors. When a collection has elements, Spring HATEOAS can inspect the actual elements. When a collection is empty, Java type erasure prevents the runtime from inferring the payload type from the content.

By default, a processor targeting an element type may not be invoked for an empty collection if the infrastructure cannot determine the type. Declare a fallback type whenever a collection can be empty:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.core.ParameterizedTypeReference;

CollectionModel<EntityModel<OrderRepresentation>> orders =
    CollectionModel.empty(
        new ParameterizedTypeReference<
            EntityModel<OrderRepresentation>>() {}
    );
~~~

Or attach a fallback type to a collection built from a query:

~~~java
CollectionModel<EntityModel<OrderRepresentation>> orders =
    CollectionModel.of(items)
        .withFallbackType(
            new ParameterizedTypeReference<
                EntityModel<OrderRepresentation>>() {}
        );
~~~

Example collection-level processor:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderCollectionProcessor implements
        RepresentationModelProcessor<
            CollectionModel<EntityModel<OrderRepresentation>>> {

    @Override
    public CollectionModel<EntityModel<OrderRepresentation>> process(
            CollectionModel<EntityModel<OrderRepresentation>> model) {

        if (!model.hasLink(IanaLinkRelations.SELF)) {
            model.add(
                linkTo(methodOn(OrderController.class).all())
                    .withSelfRel()
            );
        }

        return model;
    }
}
~~~

If the collection is empty and has no fallback type, the processor may not be selected. Therefore, tests should cover both non-empty and empty collections. This is a runtime type-inference issue, not an inability of **process(...)** to handle an empty collection.

## 10. Avoiding Order Dependencies Between Processors

An application may have multiple processors applying to the same model type. For example:

- Processor A adds the customer link.
- Processor B checks the customer link and adds a customer-profile link.
- Processor C normalizes or removes a relation.

If processor B only works when A has already run, the outcome depends on execution order. This makes logic harder to read and fragile when new beans are added.

Prefer designing each processor to be independent, without requiring another processor to run beforehand. If ordering truly is part of the design, declare it explicitly using Spring ordering mechanisms such as **@Order** or **Ordered**, then verify the final output through the MVC flow.

Do not use ordering as a substitute for proper separation of responsibilities. If two processors must coordinate closely to build a single representation, consider merging them into an assembler or an explicit component called by the assembler.

## 11. Keeping Processors Idempotent and Avoiding Duplicate Links

A processor may receive a model that already has links added earlier by an assembler. If the processor always adds the same relation without checking, the response can end up with multiple equivalent links.

Use **hasLink(...)** to avoid duplicate additions:

~~~java
@Override
public EntityModel<OrderRepresentation> process(
        EntityModel<OrderRepresentation> model) {

    if (!model.hasLink("payments")) {
        model.add(
            linkTo(methodOn(PaymentController.class)
                .forOrder(model.getContent().id()))
                .withRel("payments")
        );
    }

    return model;
}
~~~

If a processor might be invoked multiple times in tests or custom integration flows, checking before adding makes the result more predictable. A well-behaved processor should be idempotent: processing the same model again should not produce duplicate links or unnecessary changes.

Do not strip all existing links and rebuild them inside a processor unless that is a clearly defined responsibility. Doing so can accidentally remove self links, assembler-added relations, or affordances.

## 12. Testing Processors Directly

Unit tests for a processor verify the isolated post-processing logic. For example:

~~~java
@Test
void addsPaymentLinkToOrderModel() {
    OrderRepresentation order = new OrderRepresentation(
        orderId,
        OrderStatus.AWAITING_PAYMENT,
        new BigDecimal("125000")
    );

    EntityModel<OrderRepresentation> model =
        EntityModel.of(order);

    EntityModel<OrderRepresentation> processed =
        processor.process(model);

    assertThat(processed.hasLink("payments")).isTrue();
}
~~~

If the processor has a guard to avoid duplicate links, also test the case where the model already has the relation:

~~~java
@Test
void doesNotAddDuplicatePaymentRelation() {
    EntityModel<OrderRepresentation> model =
        EntityModel.of(orderRepresentation)
            .add(existingPaymentLink);

    EntityModel<OrderRepresentation> processed =
        processor.process(model);

    assertThat(processed.getLinks("payments"))
        .containsExactly(existingPaymentLink);
}
~~~

Type and field names in the examples should match your application DTOs. This unit test only checks the **process(...)** method; it does not yet prove Spring MVC automatically detects and invokes the processor.

## 13. Testing Automatic Processor Execution

Because processors are applied by Spring HATEOAS during controller return-value handling, integration tests are needed to confirm the bean is detected and the HTTP response actually contains the links.

Example with MockMvc:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderProcessorIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void processorAddsPaymentLinkToMvcResponse() throws Exception {
        mockMvc.perform(get("/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.payments.href").exists());
    }
}
~~~

The test must set up order data or mock services so the endpoint returns the target representation. When using **@WebMvcTest**, import the processor bean into the test slice; otherwise, the processor may not be present in the test ApplicationContext.

Add negative tests to guard the applicability scope: another model type should not receive order-only links. Also test endpoints returning **CollectionModel** if the application has collection-targeting processors.

## 14. Testing and Observability When Multiple Processors Exist

When a response changes unexpectedly, inspect in this order:

1. Identify the exact model type the controller actually returns.
2. List the **RepresentationModelProcessor** beans in ApplicationContext.
3. Match each processor's generic type against the representation type.
4. Check which processors are invoked during integration tests.
5. Identify which processor adds, modifies, or removes the link.
6. Check ordering if processors have dependencies.
7. Check whether empty collections specify a fallback type when a processor targets collection elements.

You can use debug logging in development or breakpoints in **process(...)** to see which processor touches a model. Avoid logging sensitive details such as full payloads, user info, or confidential business data.

A helpful convention is naming processors after their model type and link goal, such as **OrderPaymentLinkProcessor** or **OrderCollectionNavigationProcessor**. Avoid generic names like **GlobalModelProcessor** if the bean actually only modifies one group of resources.

## 15. Spring MVC and WebFlux

The **RepresentationModelProcessor** API is documented by Spring HATEOAS as an SPI for processing representation models returned from Spring MVC controllers. Do not assume a processor bean will automatically run across all WebFlux flows via the same mechanism.

With WebFlux, build links in the reactive pipeline using **WebFluxLinkBuilder** and use **ReactiveRepresentationModelAssembler** to transform data. If you want to apply a shared enrichment rule, create a dedicated component and call it explicitly in the reactive assembler, keeping the result in **Mono** rather than blocking the stream with **block()**.

Example:

~~~java
public Mono<EntityModel<OrderRepresentation>> toModel(
        Order order, ServerWebExchange exchange) {

    return createBaseModel(order, exchange)
        .map(paymentLinkEnricher::addPaymentLink);
}
~~~

Here **paymentLinkEnricher** is an application component we invoke explicitly; it is not assumed to be an automatic MVC processor. Explicit invocation makes the link-enrichment step visible in the reactive pipeline and easy to test with StepVerifier.

## 16. Checklist to Avoid Hidden Logic in Processors

Before adding a **RepresentationModelProcessor**, verify that:

1. The processor handles only one representation type with a clear scope.
2. Its primary job is adding shared hypermedia after the model has been assembled.
3. No database queries or network service calls happen inside **process(...)**.
4. It does not mutate domain state or execute business logic.
5. It does not use hiding links as an authorization mechanism.
6. Important action rules reside in the service/domain and are clearly expressed through the assembler.
7. The processor does not depend on another processor whenever avoidable.
8. A guard is present to avoid adding duplicate links.
9. Collection processors have tests for empty collections and fallback types.
10. Unit tests cover process logic and integration tests verify automatic application.
11. Processor beans are registered intentionally with descriptive names.
12. WebFlux uses explicit reactive pipelines instead of assuming MVC processors run automatically.

**RepresentationModelProcessor** is well suited for adding shared hypermedia after an assembler has constructed a representation. Keeping processors small, side-effect-free, and strictly scoped by generics lets this automatic mechanism share links across parts of an API without obscuring business logic. Decisions about state, permissions, and actions should remain visible in the service/domain layer and assemblers so readers can trace execution from controller to response.

## References

- [Spring HATEOAS Reference Documentation – Representation Model Processors](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [RepresentationModelProcessor API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelProcessor.html)
- [RepresentationModelProcessorInvoker API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/RepresentationModelProcessorInvoker.html)
- [CollectionModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [Spring Framework Ordering](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired.html)
