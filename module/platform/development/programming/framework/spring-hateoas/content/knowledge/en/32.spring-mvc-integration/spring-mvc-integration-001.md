# ResourceModel in MVC

## Objectives

In Spring MVC, controllers typically return DTOs or entities for Spring to serialize into JSON. For a HATEOAS-compliant REST API, the response also needs links and potentially embedded resources so clients can discover next steps. Spring HATEOAS provides representation models so controllers can return data alongside hypermedia within the MVC processing flow.

The name "ResourceModel" in this lesson refers to the resource representation model. In the modern Spring HATEOAS API, the base class is **RepresentationModel**; there is no official class named ResourceModel. Types such as EntityModel, CollectionModel, and PagedModel extend this model for specific response types.

If you read older Spring HATEOAS tutorials from before version 1.0, you may encounter the following names:

| Legacy API | Current API |
|---|---|
| ResourceSupport | RepresentationModel |
| Resource | EntityModel |
| Resources | CollectionModel |
| PagedResources | PagedModel |
| ResourceAssembler | RepresentationModelAssembler |

Therefore, when encountering examples using ResourceSupport or Resource, recognize them as legacy APIs and map them to the current types before applying them to a new project.

After this lesson, you will be able to:

- Understand where representation models fit in the Spring MVC flow.
- Distinguish between RepresentationModel, EntityModel, CollectionModel, and PagedModel.
- Return representation models directly from a controller.
- Create links based on controller mappings using WebMvcLinkBuilder.
- Enable hypermedia support for a Spring MVC application.
- Distinguish manual configuration from Spring Boot auto-configuration.
- Test HAL responses with MockMvc.

## Where do representation models fit in Spring MVC?

In Spring MVC, a controller receives a request and returns a value. If the value is returned as the response body, Spring MVC selects an appropriate HttpMessageConverter to write the object as an HTTP response. For JSON, the converter typically uses Jackson.

Spring HATEOAS integrates into this flow: the controller returns a RepresentationModel; hypermedia support provides a Jackson module to transform links and embedded resources into the structure of the negotiated media type, such as HAL JSON.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[DispatcherServlet]
    B --> C[Controller method]
    C --> D[RepresentationModel]
    D --> E[HttpMessageConverter]
    E --> F[Jackson and Hypermedia module]
    F --> G[HAL JSON response]
    G --> H[HTTP client]
~~~

The controller does not need to manually concatenate JSON strings or convert links into object maps. It focuses on building the representation; Spring MVC and Spring HATEOAS handle writing the response according to the media type.

For example, a client requests:

~~~http
GET /api/orders/42
Accept: application/hal+json
~~~

The server can return the order data along with `self` and `collection` relations:

~~~json
{
  "id": "42",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/api/orders/42"
    },
    "collection": {
      "href": "/api/orders"
    }
  }
}
~~~

The client reads the relation to find the required link and follows the href provided by the server. The client does not have to guess the URL structure from an ID or controller name.

## Representation model types

Spring HATEOAS provides a type hierarchy centered around RepresentationModel:

| Type | When to use? | Main content |
|---|---|---|
| RepresentationModel<T> | Need a custom model holding representation properties and links. | Subclass-defined data along with links. |
| EntityModel<T> | Want to wrap an object or DTO into a single-item representation. | A content object and links. |
| CollectionModel<T> | Want to represent a collection resource. | List of items and collection-level links. |
| PagedModel<T> | Collection with pagination metadata. | Items, navigation links, and page metadata. |
| SlicedModel<T> | Slice-based results without needing the total element count. | Items and slice-based navigation information. |

### RepresentationModel

RepresentationModel is the base class for creating custom models:

~~~java
import org.springframework.hateoas.RepresentationModel;

public class OrderModel extends RepresentationModel<OrderModel> {

    private final String id;
    private final String status;

    public OrderModel(String id, String status) {
        this.id = id;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
~~~

The generic self-type allows methods like add(link) to return the model's own type so calls can be chained. The subclass holds the attributes the API wants to expose, while RepresentationModel manages the links.

### EntityModel, CollectionModel, and PagedModel

If you do not need a separate subclass, you can wrap a DTO with EntityModel:

~~~java
import org.springframework.hateoas.EntityModel;

OrderResponse response = new OrderResponse("42", "PAID");
EntityModel<OrderResponse> model = EntityModel.of(response);
~~~

Links can be added after creating the model or passed directly into the factory method:

~~~java
EntityModel<OrderResponse> model =
        EntityModel.of(response, selfLink, collectionLink);
~~~

CollectionModel represents a collection resource:

~~~java
import java.util.List;
import org.springframework.hateoas.CollectionModel;

CollectionModel<OrderResponse> model =
        CollectionModel.of(orderResponses, collectionLink);
~~~

Items can be plain DTOs or representation models with their own links. The collection's self link belongs at the collection level; each item's self links belong at the item level.

When a collection is paginated, you typically use Page from Spring Data and PagedResourcesAssembler to create a PagedModel. PagedModel contains page metadata and links such as first, prev, self, next, and last when meaningful. The controller does not need to manually calculate the URI for each page.

## Returning representation models directly from controllers

Spring MVC can write a RepresentationModel as a response body just like any other object. Use @RestController so return values are treated as response bodies:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@ExposesResourceFor(Order.class)
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> findById(@PathVariable UUID id) {
        Order order = orderService.findById(id);
        OrderResponse response = OrderResponse.from(order);

        Link self = linkTo(methodOn(OrderController.class)
                .findById(id))
                .withSelfRel();

        Link collection = linkTo(methodOn(OrderController.class)
                .findAll())
                .withRel(IanaLinkRelations.COLLECTION);

        return EntityModel.of(response, self, collection);
    }

    @GetMapping
    CollectionModel<EntityModel<OrderResponse>> findAll() {
        List<EntityModel<OrderResponse>> items =
                orderService.findAll().stream()
                        .map(this::toModel)
                        .toList();

        Link self = linkTo(methodOn(OrderController.class)
                .findAll())
                .withSelfRel();

        return CollectionModel.of(items, self);
    }

    private EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse response = OrderResponse.from(order);
        Link self = linkTo(methodOn(OrderController.class)
                .findById(order.getId()))
                .withSelfRel();

        return EntityModel.of(response, self);
    }
}
~~~

The example assumes OrderService returns the domain object Order and OrderResponse.from(...) converts that object into a DTO. The controller creates an EntityModel for each item and a CollectionModel for the list. In a real-world application, this mapping logic can be moved to a RepresentationModelAssembler for reuse across multiple endpoints.

If the controller uses @Controller instead of @RestController, annotate methods returning a body with @ResponseBody or return a ResponseEntity with a body. Otherwise, Spring MVC may interpret the return value through view resolution.

You can wrap a representation in ResponseEntity when you need control over status or headers:

~~~java
import org.springframework.http.ResponseEntity;

ResponseEntity<EntityModel<OrderResponse>> response(
        EntityModel<OrderResponse> model) {
    return ResponseEntity.ok(model);
}
~~~

ResponseEntity does not replace the representation model. It controls the HTTP response; the body remains the EntityModel serialized by Spring HATEOAS.

## Building links based on Spring MVC mappings

Avoid scattering URL strings like /api/orders/42 across multiple places. When mappings change, manually concatenated strings can be missed. WebMvcLinkBuilder creates links based on the controller's actual mapping:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(OrderController.class)
        .findById(orderId))
        .withSelfRel();
~~~

methodOn(...) creates a proxy that records the method invocation so Spring HATEOAS can inspect the mapping. It does not invoke the real controller method, query the database, or send an HTTP request. The @PathVariable value is used to build the corresponding URI.

WebMvcLinkBuilder obtains the current request information to construct the base URI and reads the controller's mapping. Consequently, the link can include the context path and host appropriate for the request being handled.

If the application runs behind a reverse proxy or load balancer, the public URI may differ from the host and scheme seen by the servlet container. Spring Framework supports forwarded headers; only enable and trust these headers when they come from a properly configured, trusted proxy. Do not allow clients to arbitrarily control the host of links via forwarded headers.

## Configuring hypermedia support in Spring MVC

Spring HATEOAS needs to register components that convert representation models into hypermedia media types. How you configure this depends on whether the application uses Spring Boot or manual Spring MVC configuration.

### Spring MVC applications without Spring Boot auto-configuration

HAL support can be enabled with @EnableHypermediaSupport:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
~~~

This annotation registers the Jackson modules required to serialize EntityModel and CollectionModel in the selected hypermedia format. It also registers related infrastructure such as LinkDiscoverer and EntityLinks when the corresponding conditions are met.

By default, Spring HATEOAS detects the web stack in use. If an application has both Spring MVC and WebFlux components for outbound clients but only wants to enable hypermedia support for MVC, you can restrict the stack using the stacks = WebStack.WEBMVC attribute of @EnableHypermediaSupport.

When explicit configuration is needed, import WebStack from org.springframework.hateoas.support:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.hateoas.support.WebStack;

@Configuration
@EnableHypermediaSupport(
        type = HypermediaType.HAL,
        stacks = WebStack.WEBMVC)
class MvcOnlyHypermediaConfiguration {
}
~~~

### Spring Boot applications

With Spring Boot, the standard dependency is spring-boot-starter-hateoas. This starter is intended for Spring MVC; do not combine it with spring-boot-starter-webflux in the same WebFlux application configuration. For WebFlux, use the spring-hateoas dependency directly alongside the appropriate WebFlux starter.

Spring Boot provides auto-configuration for Spring HATEOAS, including a JsonMapper configured to serialize representations. Therefore, typical Boot applications do not need to add @EnableHypermediaSupport.

Only use @EnableHypermediaSupport when you want to take manual control over hypermedia configuration. Enabling this annotation alters Boot's auto-configuration path and disables the JsonMapper customizations described in the Boot documentation. Avoid registering two competing configuration mechanisms without a clear reason.

## Content negotiation and HAL JSON

Representation models can be serialized into different hypermedia media types. The client specifies the desired format using the Accept header:

~~~http
GET /api/orders/42
Accept: application/hal+json
~~~

With HAL JSON, links are placed inside _links and related collection items can be placed inside _embedded. If an endpoint declares produces, that value must be compatible with the media type requested by the client.

In tests, Spring HATEOAS provides MediaTypes.HAL_JSON:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists());
~~~

With Spring Boot, the current default configuration may return HAL JSON even when the client requests application/json. You can disable this behavior with the property spring.hateoas.use-hal-as-default-json-media-type=false. This default behavior belongs to Boot's configuration; do not generalize it to all manually configured Spring MVC applications.

## EntityLinks and RepresentationModelProcessor

When multiple controllers need to create links to collection or item resources of the same domain type, EntityLinks helps avoid direct dependencies on controller classes. The OrderController in the previous example declared @ExposesResourceFor(Order.class). This annotation informs Spring HATEOAS that the controller manages collection and item resources of type Order. The class-level mapping represents the collection; a method mapping with a path variable represents an item.

When hypermedia support is enabled, Spring HATEOAS can discover controllers and create EntityLinks. Other components can inject EntityLinks to generate links by resource type:

~~~java
import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.stereotype.Component;

@Component
class PaymentLinkFactory {

    private final EntityLinks entityLinks;

    PaymentLinkFactory(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    Link orderLink(UUID orderId) {
        return entityLinks.linkToItemResource(Order.class, orderId);
    }
}
~~~

EntityLinks is useful when the link-creating component does not need to know the concrete OrderController. For the default mechanism to infer the URI, the controller must follow the convention of a class-level collection mapping and an item mapping with an ID path variable.

Spring HATEOAS can also invoke RepresentationModelProcessor on representation models returned by controllers. A processor is suitable when you need to add shared links after the controller or assembler has constructed the model:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelProcessor;
import org.springframework.stereotype.Component;

@Component
class OrderHelpProcessor
        implements RepresentationModelProcessor<EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> process(
            EntityModel<OrderResponse> model) {

        if (!model.hasLink("help")) {
            model.add(Link.of("/docs/orders", "help"));
        }
        return model;
    }
}
~~~

The generic type restricts the kind of model the processor receives. Use processors for shared metadata or links; links that depend on the state of an individual order should still be created in the assembler or corresponding representation-building logic.

## MVC integration testing

MockMvc tests the entire path from controller mapping to message converter and hypermedia serializer. A basic test:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$.id").value(orderId.toString()))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.collection.href").exists());
~~~

For collection endpoints, verify _embedded and collection-level links:

~~~java
mockMvc.perform(get("/api/orders")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._embedded").exists());
~~~

You should also verify:

- The client requests HAL JSON and receives the correct Content-Type.
- The self link points to the mapping corresponding to the path variable.
- The collection link belongs to the collection level, while item self links belong to the item level.
- The embedded relation matches @Relation or LinkRelationProvider.
- The processor is invoked and adds shared links.
- Unsupported request media types return an appropriate error.
- URIs are generated correctly when the application has a context path or runs behind a trusted proxy.

Testing an assembler directly does not prove that Spring MVC serializes the representation into HAL. At least one MockMvc test should cover the message converter and content negotiation.

## Common pitfalls

- **Looking for a class named ResourceModel:** The modern API uses RepresentationModel; EntityModel, CollectionModel, and PagedModel are the specialized types.
- **Returning a plain DTO and expecting _links automatically:** DTOs do not automatically become hypermedia models. Wrap them with EntityModel or create a class extending RepresentationModel.
- **Returning an object from @Controller without @ResponseBody:** Spring MVC may treat the result as a model for a view instead of a response body. Use @RestController or @ResponseBody.
- **Concatenating URLs manually in controllers:** Use WebMvcLinkBuilder to generate links based on actual mappings.
- **Serializing manually with a new ObjectMapper:** A standalone mapper may lack HATEOAS modules. Return a representation model so Spring MVC uses the configured converter.
- **Missing hypermedia configuration:** Manual MVC applications must enable @EnableHypermediaSupport or equivalent media type configuration.
- **Unnecessarily adding @EnableHypermediaSupport in Spring Boot:** Boot already auto-configures it; the annotation can alter JsonMapper configuration.
- **Confusing HAL JSON with regular JSON:** Check Accept, produces, and Content-Type.
- **Using the MVC starter in a WebFlux application:** Choose dependencies matching the web stack.
- **Trusting forwarded headers from every request:** Only accept headers controlled by a trusted proxy.

## Workflow for integrating representation models into Spring MVC

1. Choose the representation type: RepresentationModel for a custom model, EntityModel for an item, CollectionModel for a collection, or PagedModel for pages.
2. Create a DTO/model containing only data permitted to be exposed.
3. Use WebMvcLinkBuilder or EntityLinks to create links based on MVC mappings.
4. Return the representation model from a @RestController or as a ResponseEntity body.
5. Enable hypermedia support manually if the application does not use Spring Boot auto-configuration.
6. Negotiate the media type via Accept and verify the response Content-Type.
7. Test via MockMvc to cover the controller, converter, serializer, links, and embedded resources.

Spring MVC does not require a separate pipeline to return HATEOAS resource models. Controllers return representation models like regular response bodies; Spring HATEOAS adds hypermedia conversion capabilities to Spring MVC. By choosing the right model type, generating links from mappings, and configuring media types consistently, an API can expose data alongside navigation paths in a discoverable response.

## References

- Spring HATEOAS Reference Documentation, Representation models: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models
- Spring HATEOAS Reference Documentation, Building links in Spring MVC: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-builder
- Spring HATEOAS Reference Documentation, Configuration: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#configuration
- Spring Boot Reference Documentation, Spring HATEOAS: https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html
