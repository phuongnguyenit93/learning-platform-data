# Linking to Endpoints with Spring HATEOAS

When building a REST API with hypermedia, a controller often needs to return links to the current endpoint being handled, a collection endpoint, related resources, or a business operation. Spring HATEOAS provides **WebMvcLinkBuilder** to build these links from Spring MVC mappings.

Instead of manually concatenating URL strings, the application directly references the controller and handler method using **linkTo** and **methodOn**. Spring HATEOAS reads the mapping metadata, binds the required parameters, and generates the appropriate URI. The links are then attached to a representation model so clients can discover them from the API response.

## 1. Why Build Links from Controllers?

Suppose an API has the following endpoints:

~~~http
GET  /orders
GET  /orders/42
GET  /orders/42/items
POST /orders/42/cancel
GET  /payments/91
~~~

If a controller manually concatenates strings like this:

~~~java
String href = "/orders/" + orderId;
~~~

the path is duplicated across multiple places. When the class-level mapping, context path, or endpoint structure changes, manually constructed URL strings may no longer match the actual mappings.

Building links from controllers helps:

- Use the mappings already declared on the controller and method.
- Pass path variable values according to the exact endpoint.
- Include query parameter values in the URI when needed.
- Reduce URL string duplication in assemblers and controllers.
- Keep links synchronized with mapping changes when the code is updated.

Generated links remain part of the API contract. The relations and semantics used by clients need to be designed stably and documented.

## 2. WebMvcLinkBuilder, linkTo, and methodOn

For Spring MVC applications, the main class is:

~~~java
org.springframework.hateoas.server.mvc.WebMvcLinkBuilder
~~~

Two methods are commonly statically imported:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

Role of each component:

| Component | Role |
|---|---|
| linkTo(...) | Creates a link builder based on a controller or controller method invocation |
| methodOn(...) | Creates a proxy-style reference to the controller to capture the method and parameters |
| withSelfRel() | Finalizes the link with the self relation |
| withRel(...) | Finalizes the link with the specified relation |

Example of creating a link to an order:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();
~~~

In this example, Spring HATEOAS uses the mapping of the `one` method and the `orderId` value to build the URI. The `methodOn` call does not execute the business logic inside the controller method body. It creates a reference so the framework can identify the method and arguments to use when constructing the link.

Therefore, the referenced method must have an appropriate Spring MVC mapping. If you rename or delete an endpoint without updating the link-building logic, the application may fail to generate the link properly.

## 3. Creating a Self Link for the Current Endpoint

A resource retrieval endpoint usually returns a self link so the client can access that same resource again.

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{orderId}")
    public EntityModel<OrderDto> one(
            @PathVariable("orderId") Long orderId) {

        Order order = orderService.findById(orderId);
        OrderDto dto = mapper.toDto(order);

        EntityModel<OrderDto> model = EntityModel.of(dto);

        model.add(
            linkTo(methodOn(OrderController.class).one(orderId))
                .withSelfRel()
        );

        return model;
    }
}
~~~

With the class-level mapping `/orders` and method-level mapping `/{orderId}`, the self link is built from both parts of the mapping. If the endpoint is changed to `/api/orders/{orderId}`, the generated link also reflects the new mapping.

You should build the self link from the resource retrieval method itself. This ensures the `self` relation points to a URI that can `GET` the current representation.

## 4. Creating a Link to a Collection Endpoint

A single resource often includes a link back to the collection that contains it. You can reference the collection method directly:

~~~java
Link orders = linkTo(
    methodOn(OrderController.class).all()
).withRel(IanaLinkRelations.COLLECTION);
~~~

Here, `all` is the method mapped with `@GetMapping` on `/orders`.

You can also create a link from the entire controller:

~~~java
Link orders = linkTo(OrderController.class)
    .withRel(IanaLinkRelations.COLLECTION);
~~~

Using the class is appropriate when you need the root URI from the class-level mapping. If the collection endpoint has a method-level path or query parameters, referencing the method directly usually expresses it more accurately.

The `COLLECTION` relation is a standard relation provided by `IanaLinkRelations`. It describes a link to a collection. Avoid inventing arbitrary relation names if a standard relation already fits the link's meaning.

## 5. Passing Path Variables into methodOn

For endpoints with one or more path variables, pass the corresponding values into the `methodOn` call.

~~~java
@GetMapping("/{orderId}/items/{itemId}")
public OrderItemDto item(
        @PathVariable Long orderId,
        @PathVariable Long itemId) {
    // Read an item in the order.
    throw new UnsupportedOperationException("Illustrative example");
}
~~~

Create a link to the item:

~~~java
Link itemLink = linkTo(
    methodOn(OrderItemController.class).item(orderId, itemId)
).withSelfRel();
~~~

Values are passed in the exact parameter order of the Java method. Spring HATEOAS uses the mapping metadata to determine the corresponding positions in the URI.

If a method has multiple parameters, use clear parameter names and declare `@PathVariable` with explicit names when needed. This makes the code easier to read and prevents mixing up the parent resource ID and the child resource ID.

## 6. Creating a Link with Query Parameters

Parameters annotated with `@RequestParam` can be passed through the `methodOn` call to generate a URI containing a query string.

Example search endpoint:

~~~java
@GetMapping("/search")
public CollectionModel<OrderDto> search(
        @RequestParam(name = "status", required = false) String status) {
    // Search orders by status.
    throw new UnsupportedOperationException("Illustrative example");
}
~~~

Create a search link with a specific status:

~~~java
Link paidOrders = linkTo(
    methodOn(OrderController.class).search("PAID")
).withRel("search");
~~~

The generated link will include the corresponding `status` query parameter. Clients can follow the link instead of constructing the query string themselves.

For optional parameters, clearly define how the API handles `null` or default values. If you want to expose a URI template so clients can fill in multiple search parameters themselves, create a separate templated link. A link to a specific query and a templated link for general search are two different cases.

## 7. Linking to Another Controller

A resource can navigate to an endpoint managed by another controller. For example, an order links to a payment.

~~~java
Link payment = linkTo(
    methodOn(PaymentController.class).one(order.getPaymentId())
).withRel("https://api.example.com/rels/payment");
~~~

This example uses an extension relation URI to describe the payment relationship. In a real API, this relation needs to be documented and maintained with stable semantics.

Multiple links can be combined in a single representation:

~~~java
EntityModel<OrderDto> model = EntityModel.of(orderDto);

model.add(
    linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel()
);

model.add(
    linkTo(methodOn(OrderItemController.class).all(orderId))
        .withRel("https://api.example.com/rels/order-items")
);

if (order.getPaymentId() != null) {
    model.add(
        linkTo(methodOn(PaymentController.class)
            .one(order.getPaymentId()))
            .withRel("https://api.example.com/rels/payment")
    );
}
~~~

The target controller may reside in a different package or bounded context. What matters is that the target endpoint belongs to the API contract exposed by the application and the relation accurately expresses the link's meaning.

## 8. Placing Link-Building Logic in an Assembler

When multiple endpoints return the same resource type, representation and link-building logic should be centralized in an assembler. The controller then primarily coordinates the request and business logic.

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

    private final OrderMapper mapper;

    public OrderAssembler(OrderMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        EntityModel<OrderDto> model =
            EntityModel.of(mapper.toDto(order));

        model.add(
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel()
        );

        model.add(
            linkTo(methodOn(OrderController.class).all())
                .withRel(IanaLinkRelations.COLLECTION)
        );

        if (order.canBeCancelled()) {
            model.add(
                linkTo(methodOn(OrderController.class)
                    .cancel(order.getId()))
                    .withRel("https://api.example.com/rels/cancel")
            );
        }

        return model;
    }
}
~~~

The assembler takes a domain object, converts it into a DTO, and creates the appropriate links. The controller can use the assembler as follows:

~~~java
@GetMapping("/{orderId}")
public EntityModel<OrderDto> one(@PathVariable Long orderId) {
    return orderAssembler.toModel(orderService.findById(orderId));
}
~~~

This organization prevents each controller from creating a different set of links for the same resource type. When a relation or endpoint changes, the link-building logic can be updated in one place.

An assembler does not replace services or authorization mechanisms. Conditions for displaying a link only determine what capabilities are advertised in the representation; the endpoint executing the action must still verify the caller, access permissions, and business state.

## 9. Links to Action Endpoints and Affordances

A link with a relation such as `cancel` tells the client the meaning of the target. However, a basic link does not fully describe the HTTP method, request body, or input schema.

For example:

~~~java
model.add(
    linkTo(methodOn(OrderController.class).cancel(order.getId()))
        .withRel("https://api.example.com/rels/cancel")
);
~~~

This snippet exposes the URI and relation of the cancellation operation. The client needs to know from the API contract that this endpoint accepts `POST`. If you need to describe the method and input data directly in the representation, Spring HATEOAS supports affordances and hypermedia formats that can represent affordances, such as HAL-FORMS.

Distinguish between:

- **Link:** indicates the target destination and relation.
- **Affordance:** additionally describes an actionable operation, including method and input information supported by the format.
- **Controller endpoint:** receives the request and executes the business logic.

Whether a link or affordance is advertised or not, the endpoint must still check permissions and business conditions when a request arrives.

## 10. HAL Structure After Controller Link Creation

When a representation model is serialized into HAL JSON, the links appear inside the `_links` property.

Example order response:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "collection": {
      "href": "https://api.example.com/orders"
    },
    "https://api.example.com/rels/order-items": {
      "href": "https://api.example.com/orders/42/items"
    },
    "https://api.example.com/rels/cancel": {
      "href": "https://api.example.com/orders/42/cancel"
    }
  }
}
~~~

The client reads the relation and follows the URI in `href`. If the server changes the mapping, new URIs are generated from the controller mapping and sent back in subsequent representations.

To receive HAL JSON, clients typically send:

~~~http
Accept: application/hal+json
~~~

A Spring Boot application can use the `spring-boot-starter-hateoas` dependency to integrate Spring HATEOAS and configure the appropriate serialization.

## 11. Testing Links Created from Controllers

Controller tests should verify that the response contains the required links and that the URIs are generated from the correct mappings. For example:

~~~java
mockMvc.perform(
        get("/orders/42").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.collection.href").exists())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/cancel'].href"
    ).exists());
~~~

If an order cannot be cancelled, there should be a separate test case confirming that the `cancel` relation does not appear:

~~~java
mockMvc.perform(
        get("/orders/43").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/cancel']"
    ).doesNotExist());
~~~

In addition, verify that:

- The `self` link points to the correct resource retrieval endpoint.
- The `collection` link points to the list endpoint.
- Links with path variables use the correct IDs.
- Query parameters are included in the URI according to the mapping.
- Cross-controller links point to the correct target endpoints.
- Action relations appear based on state and context.
- Endpoints still reject unauthorized requests even if a client calls the URI directly.

Avoid asserting only hardcoded URL strings if the application has a context path, reverse proxy, or generates absolute URIs. Validate URIs according to environment configuration or assert on the key components of the link.

## 12. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Manually concatenating URLs from IDs | Links easily drift from mappings | Use `linkTo` and `methodOn` |
| Calling the wrong method inside `methodOn` | Link points to the wrong endpoint | Reference the exact mapped method |
| Passing parameters in the wrong order | URI contains incorrect values | Match the controller method signature |
| Using a class-level link for an endpoint with its own query/path | Link does not point to the intended operation | Reference the method-level mapping |
| Using unclear relation names | Difficult for clients to interpret | Use standard relations or documented relation URIs |
| Assuming a `cancel` link self-describes POST and body | Clients lack execution details | Use affordances or contract documentation |
| Treating hiding a link as authorization | Users can still call the URI directly | Enforce authorization at the endpoint/service |
| Building links from a controller without proper mappings | Cannot generate reliable URIs | Ensure the method has proper mappings and parameters |

## 13. Workflow for Linking to Endpoints

When building links from controllers with Spring HATEOAS, follow this sequence:

1. Identify the target endpoint and a relation that accurately describes its meaning.
2. Check the controller's class-level and method-level mappings.
3. Use `methodOn` to reference the method along with the required parameters.
4. Use `linkTo` to generate the URI from the mapping.
5. Attach the relation using `withSelfRel` or `withRel`.
6. Add the link to `EntityModel`, `CollectionModel`, or the appropriate representation model.
7. Move shared logic into an assembler when multiple endpoints produce the same representation type.
8. Test links in HTTP responses, including cases where a state does not expose an action.
9. Enforce authorization on the target endpoint and describe affordances if clients need to know the method or input data.

`WebMvcLinkBuilder` helps build links tied to actual Spring MVC mappings. By combining `linkTo`, `methodOn`, meaningful relations, and representation models, controllers can consistently advertise paths to resources or next operations. Clients discover endpoints through links in responses, while the application retains control over business logic and access policies.
