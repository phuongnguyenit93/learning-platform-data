# Processing Models After the Assembler

## Objectives

In Spring HATEOAS, an assembler converts domain objects into representations and typically attaches the links needed for the resource. After that step, an application sometimes needs to add shared links or metadata across multiple responses. RepresentationModelProcessor provides an extension point to process a representation model after the controller returns the model and before the model is serialized into an HTTP response.

A processor is well suited for shared modifications, such as adding a link to a collection, API documentation, or a related resource for every representation of a given type. It separates cross-cutting additions from per-entity conversion logic in the assembler.

After this lesson, you will be able to:

- Explain the role of RepresentationModelProcessor.
- Distinguish a processor from RepresentationModelAssembler.
- Register a processor as a Spring bean and specify the model type it handles.
- Add links after the assembler creates the representation.
- Choose the right processing scope for item models and collection models.
- Test links added to the response by a processor.

## Where Does RepresentationModelProcessor Run?

A common processing flow in a Spring MVC endpoint using Spring HATEOAS:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Controller]
    B --> C[Service / domain]
    C --> D[RepresentationModelAssembler]
    D --> E[EntityModel or CollectionModel]
    E --> F[RepresentationModelProcessor]
    F --> G[HTTP message converter]
    G --> H[HAL JSON response]
~~~

The assembler creates the representation from domain data. After the controller returns a RepresentationModel, Spring HATEOAS's integration mechanism finds matching processors in the application context and invokes them before serializing the response. The processor receives the model, may add links or adjust the model, and returns the model.

You do not need to call the processor manually in the controller. Register the processor as a Spring bean so Spring HATEOAS automatically applies it in the hypermedia processing pipeline. This mechanism is intended for representation models, not as a generic callback for every DTO or Java object returned by a controller.

The processor must reside in an application context configured with Spring HATEOAS web integration. With Spring Boot, the HATEOAS starter typically provides the necessary auto-configuration. In a manually configured Spring MVC application, enable hypermedia support with @EnableHypermediaSupport. @Component only registers the bean; if the package is not component-scanned, declare the processor using @Bean in a configuration class.

## Declaring a Processor

RepresentationModelProcessor<T> is an interface that accepts and returns type T, where T is a subtype of RepresentationModel. For example, a controller returns EntityModel<OrderResponse>; a processor can target this exact type:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderCollectionLinkProcessor
        implements RepresentationModelProcessor<EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> process(
            EntityModel<OrderResponse> model) {

        if (!model.hasLink(IanaLinkRelations.COLLECTION)) {
            model.add(linkTo(methodOn(OrderController.class)
                    .findAll())
                    .withRel(IanaLinkRelations.COLLECTION));
        }

        return model;
    }
}
~~~

In this example:

1. @Component registers the processor as a bean so Spring HATEOAS detects it.
2. The generic type EntityModel<OrderResponse> specifies the representation type the processor receives.
3. process(...) adds the collection link if it is not already present.
4. The method returns the processed model so the framework can continue serialization.

methodOn(...) only references the controller's mapping to build the URI; it does not execute findAll() or invoke the service. Checking hasLink(...) before adding avoids creating duplicate links if an assembler or another processor has already provided that relation.

The generic type is a key part of how Spring HATEOAS selects processors. A processor for EntityModel<OrderResponse> is designed for item representations of that type; a processor for CollectionModel<EntityModel<OrderResponse>> targets the corresponding collection representation. When changing a controller's return type or the model type in an assembler, review the processors and run HTTP tests to verify that the processors are still applied.

## Assemblers and Processors Have Different Responsibilities

Both components can add links, but their points of application and purposes differ:

| RepresentationModelAssembler | RepresentationModelProcessor |
|---|---|
| Converts a domain object into a representation. | Processes an already-created representation. |
| Often attaches links that depend on entity data or state. | Often adds shared links or metadata for a model type. |
| Called explicitly from a controller or from a collection/paging assembler. | Called automatically by Spring HATEOAS when a matching representation passes through the pipeline. |
| Can create self, cancel, or approve links based on order state. | Can add collection, profile, or help links for a group of responses of the same type. |

For example, an assembler might create a cancel link only when an order is in the PENDING state, since that is a decision tied to each individual order. A processor can add a collection link to every EntityModel<OrderResponse> so clients always have a way back to the list.

Do not move all assembler logic into a processor. The assembler remains the right place for mapping domain objects, building DTOs, and advertising state-dependent actions. Processors should focus on additions that can be applied after that step.

## Complete Example: Assembler Builds Item, Processor Adds Collection Link

Suppose a detail endpoint returns EntityModel<OrderResponse>:

~~~java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> findById(@PathVariable UUID id) {
        return assembler.toModel(orderService.findById(id));
    }

    @GetMapping
    CollectionModel<EntityModel<OrderResponse>> findAll() {
        return assembler.toCollectionModel(orderService.findAll());
    }
}
~~~

The assembler creates the content and the self link:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        return EntityModel.of(
                OrderResponse.from(order),
                linkTo(methodOn(OrderController.class)
                        .findById(order.getId())).withSelfRel());
    }
}
~~~

Then the OrderCollectionLinkProcessor from the previous section adds the collection link to the model. The resulting detail response can include both relations:

~~~json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/api/orders/order-42"
    },
    "collection": {
      "href": "/api/orders"
    }
  }
}
~~~

The assembler does not need to know which processor will add the collection link. That reduces coupling between per-entity conversion and shared navigation policies.

## Processing Collection Models

A processor must declare the exact representation type returned by the controller. If the controller returns CollectionModel<EntityModel<OrderResponse>> and you want to add a link at the collection level, you can create a separate processor:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderCollectionProcessor
        implements RepresentationModelProcessor<
                CollectionModel<EntityModel<OrderResponse>>> {

    @Override
    public CollectionModel<EntityModel<OrderResponse>> process(
            CollectionModel<EntityModel<OrderResponse>> model) {

        if (!model.hasLink(IanaLinkRelations.SELF)) {
            model.add(linkTo(methodOn(OrderController.class)
                    .findAll()).withSelfRel());
        }

        return model;
    }
}
~~~

This processor handles links at the collection level. Self or action links for each item should still be created by the item assembler. Do not assume that a CollectionModel processor will run recursively on every EntityModel inside it; attach item links where items are created and test both levels.

Another processor could target a custom model, such as OrderModel extends RepresentationModel<OrderModel>. The generic type must match the representation actually returned by the controller. If the controller switches from EntityModel<OrderResponse> to OrderModel, adjust the processor accordingly.

## Choosing Scope and Avoiding Duplicate Processing

Before creating a processor, identify the exact group of representations that need augmentation:

- Order items only: use RepresentationModelProcessor<EntityModel<OrderResponse>>.
- Order collections only: use RepresentationModelProcessor<CollectionModel<EntityModel<OrderResponse>>>.
- A custom representation: use the exact custom class extending RepresentationModel.

Do not use an overly broad processor if only one group of resources needs the link. A processor targeting RepresentationModel<?> can affect more response types than intended and make the API contract harder to track.

A processor should be safe to apply. Check whether a relation already exists before adding it to avoid duplicate links when multiple components provide the same relation. If multiple processors handle the same model type, keep each processor focused on a clear responsibility and test the final output; do not let implicit processing order dictate business content.

## When Should You Use a Processor?

A processor is suitable when a change applies to multiple responses of the same type and does not need to know which endpoint created the model. For example:

- Adding a profile link pointing to representation documentation.
- Adding a collection link for items belonging to the same resource type.
- Adding a help link or shared documentation link.
- Standardizing shared hypermedia metadata across multiple endpoints.

An assembler is more suitable when:

- Links depend on the data of each individual entity.
- Actions depend on the current state, such as cancel or approve.
- The response structure varies by use case or specific endpoint.
- You need to convert a domain object into a DTO or custom model.

If logic applies to only a single endpoint and does not need reuse, you can add the link directly in the assembler or controller. A processor is not mandatory for every HATEOAS response.

## Testing Processors

HTTP tests with MockMvc verify that the processor was invoked by Spring HATEOAS and that the link appears in the response:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.collection.href")
                .value("http://localhost/api/orders"));
~~~

The absolute host in the assertion depends on MockMvc configuration and the request context. If the test environment uses a different base URL, assert the path or configure the appropriate host instead of hardcoding an unstable address.

You can test the process(...) method directly to verify the processor does not add duplicate relations:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

EntityModel<OrderResponse> input = EntityModel.of(response);

EntityModel<OrderResponse> once = processor.process(input);
EntityModel<OrderResponse> twice = processor.process(once);

assertThat(twice.getLinks(IanaLinkRelations.COLLECTION)).hasSize(1);
~~~

This test assumes the processor checks hasLink(...) before adding the collection relation. Additionally, there should be tests for the collection processor to verify the self link is placed at the collection level and individual item links remain intact.

## Common Mistakes

- **Confusing a processor with an assembler:** an assembler builds a representation from a domain object; a processor processes an already-created model.
- **Calling the processor manually in a controller:** with Spring HATEOAS integration, register it as a bean so the framework applies it in the model processing pipeline.
- **Choosing the wrong generic type:** a processor should only target the exact representation type the controller returns.
- **Expecting a collection processor to process every item recursively:** create item links in the item assembler; a collection processor handles the collection-level model.
- **Adding duplicate links:** check the relation before adding or designate a single owner for that relation.
- **Putting business rules into a shared processor:** state-dependent actions should be decided in the service/domain layer and reflected in the assembler.
- **Using an overly broad processor:** a generic processor can alter unrelated representations.
- **Not testing the final response:** testing the processor in isolation does not prove the framework automatically applies the bean in the HTTP flow.

## Process for Handling Models After the Assembler

1. Identify the data and links that belong to the assembler's responsibility.
2. Identify shared metadata or links to add after the model is created.
3. Choose the exact model type as the generic type of RepresentationModelProcessor<T>.
4. Register the processor with @Component or declare a bean in Spring configuration.
5. In process(...), add the required links, check existing relations, and return the model.
6. Use MockMvc to verify the processor is applied in the actual response and does not create duplicate links.

RepresentationModelProcessor adds a post-assembler processing step so shared hypermedia rules do not have to be repeated everywhere models are constructed. By scoping processors to the right representation type and keeping state-based logic in assemblers, an API can reuse common links while keeping each component's responsibilities clear.
