# Processors for representations

In Spring HATEOAS, **`RepresentationModelProcessor`** is the mechanism for post-processing a representation model before it is converted into an HTTP response. A processor accepts a specific model type, can add or adjust links, and returns the processed model. This is useful when multiple endpoints need the same linking rules or when a link should only appear based on resource state and caller permissions.

For example, a pending order for which the current user has cancellation permission can provide a `cancel` link. When the order has already been shipped or the caller lacks permission, the representation omits that link. A processor helps centralize link-creation rules in a dedicated component rather than repeating them in every controller.

## Where does a processor sit in representation creation?

A typical processing flow consists of these steps:

1. The controller retrieves business data from a service or repository.
2. An assembler converts the business object into `EntityModel`, `CollectionModel`, or an appropriate `RepresentationModel` subtype and attaches foundational links.
3. Spring HATEOAS looks up registered `RepresentationModelProcessor` beans whose type matches the returned model, then applies them during response processing.
4. The message converter serializes the model into a representation according to the chosen media type, such as HAL JSON.

A processor operates on an already-created representation model. It does not replace the controller, does not query or convert every domain object into DTOs on its own, and does not replace the message converter. Its responsibility is to process models of the type it declares.

## The `RepresentationModelProcessor` interface

The interface has the general form `RepresentationModelProcessor<T extends RepresentationModel<?>>`. The type `T` specifies the representation model type that the processor accepts and returns. Its primary method is:

```java
T process(T model);
```

A processor can add links to the model and return the same instance, or create and return an adjusted model. In a Spring application, a processor is typically registered as a bean, for instance with `@Component`, so Spring HATEOAS infrastructure can discover and apply it.

An important point is that the generic type must match the model the endpoint actually returns. If an endpoint returns `EntityModel<OrderRepresentation>`, a processor declared for `EntityModel<CustomerRepresentation>` will not process that order model. Choose explicit types and keep the contract consistent across controllers, assemblers, and processors.

## Example: conditionally adding an order cancellation link

Suppose the API uses the following DTO as representation content:

```java
import java.math.BigDecimal;

public record OrderRepresentation(
    Long id,
    String status,
    BigDecimal total
) {}
```

The controller exposes a detail endpoint and a cancel endpoint:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderQueryService orderQueryService;
    private final OrderCommandService orderCommandService;

    OrderController(OrderQueryService orderQueryService,
                    OrderCommandService orderCommandService) {
        this.orderQueryService = orderQueryService;
        this.orderCommandService = orderCommandService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable Long id) {
        return orderQueryService.getModel(id);
    }

    @GetMapping
    CollectionModel<EntityModel<OrderRepresentation>> all() {
        return orderQueryService.getAllModels();
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(@PathVariable Long id) {
        orderCommandService.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

`orderQueryService` and `orderCommandService` represent the application's business components. The cancel link is created in the processor:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderActionProcessor implements
        RepresentationModelProcessor<EntityModel<OrderRepresentation>> {

    private final OrderActionPolicy actionPolicy;

    OrderActionProcessor(OrderActionPolicy actionPolicy) {
        this.actionPolicy = actionPolicy;
    }

    @Override
    public EntityModel<OrderRepresentation> process(
            EntityModel<OrderRepresentation> model) {

        OrderRepresentation order = model.getContent();
        if (order == null) {
            return model;
        }

        if (actionPolicy.canCancel(order.id())) {
            model.add(linkTo(methodOn(OrderController.class).cancel(order.id()))
                .withRel("cancel"));
        }

        return model;
    }
}
```

`OrderActionPolicy.canCancel(id)` is an application policy that determines whether the order is still in a cancellable state and whether the current caller has permission to perform that action. The processor advertises the link only when the policy returns `true`. The link is built with `methodOn(...)` so the URI is derived from the controller mapping, reducing manual URL string concatenation.

When the response is serialized as HAL JSON, an eligible order may have a structure like this:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "cancel": {
      "href": "https://api.example.com/orders/42/cancel"
    }
  }
}
```

If the policy denies the operation, the `cancel` link does not appear. The client can check the `cancel` relation to decide whether to show a cancel button; the client does not need to infer it from the status string or construct the endpoint URL itself.

## How do processors and assemblers differ?

Both components can add links, yet they serve different points in the representation-building process:

| Component | Input | Appropriate responsibility |
| --- | --- | --- |
| Controller | HTTP request and route parameters | Orchestrate use cases, call services, and return models. |
| `RepresentationModelAssembler` | Source domain object or DTO | Create representation models, map data, and attach resource-specific links. |
| `RepresentationModelProcessor` | Already-created representation model | Post-process a model type, applying shared or conditional link rules. |

For example, an order assembler might always add `self`, `orders`, and `customer`. A processor might add `cancel` when the current state and permissions allow. If a link belongs only to one endpoint or one specific representation, placing it in the assembler is usually easier to follow. If a rule needs to apply consistently across all models of the same type, a processor can be a good fit.

Do not make both an assembler and a processor responsible for adding the exact same relation. Assign a single owner for each link rule to avoid duplicate links and unpredictable behavior.

## Using processors for collections or multiple model types

A processor can be declared for other model types, such as a collection:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderCollectionProcessor implements
        RepresentationModelProcessor<CollectionModel<EntityModel<OrderRepresentation>>> {

    @Override
    public CollectionModel<EntityModel<OrderRepresentation>> process(
            CollectionModel<EntityModel<OrderRepresentation>> model) {

        model.add(linkTo(methodOn(OrderController.class).all())
            .withSelfRel());
        return model;
    }
}
```

The example assumes `OrderController.all()` returns the exact declared collection type. This processor adds the `self` link for the collection. In a real application, if the assembler already adds that link, do not add it again; the example simply illustrates choosing the model type for a processor.

Multiple processors can be registered for different model types. Keep each processor focused on one easy-to-understand rule, and avoid creating a catch-all processor with too many conditional branches across unrelated resource types.

## Links, affordances, and processor boundaries

A link such as `cancel` tells the client there is a path with an order-cancellation relation. However, a plain link does not necessarily describe the full HTTP method, request body fields, or input data types. If clients need interaction details, Spring HATEOAS supports attaching affordances to links and rendering them via media types capable of representing affordances.

A processor can add links or affordances if that belongs to model post-processing rules. Even so, whether a link appears or is absent is only a navigation signal for the client. The server must still authenticate, authorize, and check business state at the endpoint when a request arrives. Users can call the cancel URI directly even if the link is absent, so hiding a link must never be used as a security measure.

Processors should also not execute business logic that mutates data. The `process` method should focus on the representation and links; write operations belong in command services called from the corresponding endpoint. If a processor needs to decide links based on state or permissions, rely on a policy/service with clear responsibilities and watch query costs to avoid triggering excessive queries for large collections.

## Testing processors through HTTP responses

You should test the final response to confirm that the processor is actually registered and links are serialized properly. Example with MockMvc and HAL JSON:

```java
mockMvc.perform(get("/orders/42")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For a case where cancellation is not permitted, verify that the relation is not advertised:

```java
mockMvc.perform(get("/orders/43")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

These test snippets assume `MockMvc`, `MediaTypes.HAL_JSON`, `jsonPath`, and test data are configured. At a minimum, test these scenarios: permitted state and authorized user; disallowed state; user lacking permission; a model without content if the application allows that case; and link URIs generated accurately from mappings. If the processor depends on the current user, configure the corresponding security context in each test.

## Common design mistakes

- **Declaring the wrong generic type:** the processor is not applied to the model returned by the endpoint. Match the controller's actual return type with the processor's type.
- **Putting all logic into the processor:** the processor becomes the center of business logic, queries, and orchestration. Keep business logic in services or policies, and let the processor decide only presentation details.
- **Adding duplicate links:** both the assembler and processor create the same relation. Assign a clear owner for each link.
- **Treating links as security:** clients can still send requests on their own. Endpoints must validate permissions and state independently.
- **Not testing the final response:** unit tests calling `process()` directly do not verify Spring wiring, processing order, or serialization. Add HTTP integration tests when verifying the contract.

`RepresentationModelProcessor` is a good fit when representations need post-processing with a reusable rule. Combining assemblers for initial model creation, processors for policy-driven link additions, and integration tests to verify responses helps Spring HATEOAS APIs keep hypermedia relations consistent as the number of endpoints grows.
