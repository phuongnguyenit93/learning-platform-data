# Affordances for POST in Spring HATEOAS

A regular hypermedia link tells the client which resource can be accessed and the relation of that link. However, when an API allows creating an order, submitting a refund request, or canceling an order, a URI alone is not enough: the client also needs to know which HTTP method the operation uses, what data to send, and where to send it.

**Affordances** add a description of an action that can be performed on a resource. With Spring HATEOAS, affordances can be attached to a Link using the Affordances API. When the response is rendered as **HAL-FORMS**, these actions are represented as templates in the _templates section. This lesson focuses on **POST** affordances, specifically creating a new resource and executing a business command.

## 1. Links and Affordances Answer Different Questions

A Link has an href and a relation. It tells the client the target and the meaning of the relation:

~~~json
{
  "_links": {
    "orders": {
      "href": "/orders"
    }
  }
}
~~~

The client knows it can navigate to the orders collection at /orders, yet does not know whether it can send a POST to create an order, what data needs to be sent, or which fields are required.

An affordance adds action information:

- HTTP method, such as POST.
- Target URI of the operation.
- Input data type and properties that can be sent.
- Output representation type when declared.
- Metadata helping the client build a form or appropriate request.

We can distinguish:

| Component | Role |
|---|---|
| Link | Advertises the target and relation |
| Affordance | Describes an action that can be performed on the target |
| Controller endpoint | Receives requests and executes business logic |
| HAL-FORMS template | Serializes the affordance into machine-readable metadata |

An affordance does not replace an endpoint. It describes a capability advertised by the server; actual requests are still handled by the controller and business layers.

## 2. Why Does POST Often Need Affordances?

POST is used for many kinds of operations. Two common scenarios are:

1. **Creating a resource:** POST to a collection, such as POST /orders to create a new order.
2. **Executing an action:** POST to an action endpoint, such as POST /orders/42/cancel to request order cancellation.

In both scenarios, the client needs to know what structure the request body has and which endpoint to send it to.

Order creation example:

~~~http
POST /orders
Content-Type: application/json

{
  "customerId": 7,
  "shippingAddress": "12 Nguyen Hue",
  "items": [
    {
      "productId": 31,
      "quantity": 2
    }
  ]
}
~~~

Order cancellation request example:

~~~http
POST /orders/42/cancel
Content-Type: application/json

{
  "reason": "Customer requested cancellation"
}
~~~

The examples above illustrate two different contracts. The order creation request includes customer and item details; the cancellation request can accept a cancellation reason. You should not share a single input DTO just because both endpoints use POST.

## 3. The Affordances API in Spring HATEOAS

Spring HATEOAS provides the Affordances class to add actions to a Link. Common methods:

| API | Role |
|---|---|
| Affordances.of(link) | Begin declaring affordances for a link |
| afford(HttpMethod.POST) | Begin a manual affordance with a specific HTTP method |
| andAffordance(afford(methodOn(...))) | Attach an affordance inferred from a controller method to a Link |
| withInput(Type.class) | Declare the input data type |
| withOutput(Type.class) | Declare the output representation type when needed |
| withInputMediaType(...) | Declare the request body media type when creating a manual affordance |
| withName(...) | Set the template name |
| toLink() | Return the Link with declared affordances when using the manual API |

Common imports with Spring MVC:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.hateoas.Link;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
~~~

When referencing a controller method, Spring HATEOAS can infer the mapping and request/response metadata:

~~~java
Link collectionWithCreate = linkTo(
    methodOn(OrderController.class).all()
).withSelfRel()
    .andAffordance(afford(methodOn(OrderController.class).create(null)));
~~~

Calling afford(methodOn(...)) generates metadata from the referenced POST method. The null value is only a placeholder argument for the request body when describing the method; methodOn does not invoke the controller body and does not create an order.

When manual declaration is needed, use the Affordances API:

~~~java
Link collection = linkTo(
    methodOn(OrderController.class).all()
).withSelfRel();

Link createOrder = Affordances.of(collection)
    .afford(HttpMethod.POST)
    .withInput(CreateOrderRequest.class)
    .withInputMediaType(MediaType.APPLICATION_JSON)
    .withOutput(OrderDto.class)
    .toLink();
~~~

In this manual approach, withInput and withOutput supply the data types for the template; withInputMediaType declares the request body type; toLink() returns the Link with the affordance attached. You can add withName(...) if you want to name the template explicitly. If you want the framework to inspect mappings and payload types automatically from the controller, use the andAffordance(afford(methodOn(...))) approach shown earlier.

## 4. Declaring a POST Endpoint to Create Orders

First, the controller needs an actual POST endpoint. Example using dedicated input DTOs:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.util.List;

public record CreateOrderRequest(
    @NotNull Long customerId,
    @NotNull @Size(min = 1) String shippingAddress,
    @NotNull @Size(min = 1) List<@Valid CreateOrderLineRequest> items
) {}

public record CreateOrderLineRequest(
    @NotNull Long productId,
    @NotNull @Min(1) Integer quantity
) {}
~~~

Validation annotations describe data constraints checked by the server when receiving requests. For applications using Spring Boot 2 or the older Java EE namespace, the validation package may be javax.validation instead of jakarta.validation.

Controller:

~~~java
import org.springframework.http.MediaType;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderDto>> all() {
        // List querying is abbreviated in this example.
        throw new UnsupportedOperationException("Illustrative example");
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<EntityModel<OrderDto>> create(
            @Valid @RequestBody CreateOrderRequest request) {

        Order created = orderService.create(request);
        EntityModel<OrderDto> representation = assembler.toModel(created);

        URI location = representation
            .getRequiredLink(IanaLinkRelations.SELF)
            .toUri();

        return ResponseEntity
            .created(location)
            .body(representation);
    }
}
~~~

The endpoint receives the request body, validates the data, calls the service, and returns the newly created resource. For successful resource creation, HTTP 201 Created along with a Location header is usually appropriate. The returned representation can contain the self link of the new resource.

An affordance only describes this endpoint to clients. It does not create the POST mapping, does not call the service, and does not automatically produce a 201 response.

## 5. Attaching a POST Affordance to a Collection Link

Once the POST endpoint exists, the API can advertise the ability to create orders directly on the collection representation.

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;

@Component
public class OrderCollectionAssembler {

    private final OrderService orderService;
    private final OrderAssembler orderAssembler;

    public OrderCollectionAssembler(
            OrderService orderService,
            OrderAssembler orderAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    public CollectionModel<EntityModel<OrderDto>> toModel() {
        var content = orderService.findAll().stream()
            .map(orderAssembler::toModel)
            .toList();

        Link collectionWithCreate = linkTo(
            methodOn(OrderController.class).all()
        ).withSelfRel()
            .andAffordance(afford(
                methodOn(OrderController.class).create(null)
            ));

        return CollectionModel.of(content, collectionWithCreate);
    }
}
~~~

In this example:

1. The collection link is created from the mapping of the all method.
2. afford(methodOn(...).create(null)) references the order-creation POST method.
3. andAffordance attaches the POST operation description to the collection link.
4. Spring HATEOAS inspects the request body and response types from the controller signature.
5. CollectionModel returns the orders and the collection link with the affordance.

When the collection is returned from the controller, use this assembler to build the representation. Clients can read the collection link and the creation affordance from the same response.

Do not add a POST affordance if the endpoint does not exist yet or is unavailable in the current contract. Advertised metadata must accurately reflect mappings that the server can handle.

## 6. How Does HAL-FORMS Represent a POST Affordance?

HAL-FORMS is a hypermedia media type that can represent links and action templates. When a Link with affordances is serialized into HAL-FORMS, action metadata is placed in _templates.

Illustrative example for the create-order template:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders"
    }
  },
  "_templates": {
    "default": {
      "method": "post",
      "properties": [
        {
          "name": "customerId",
          "required": true
        },
        {
          "name": "shippingAddress",
          "required": true
        },
        {
          "name": "items",
          "required": true
        }
      ]
    }
  }
}
~~~

The template tells the client:

- The HTTP method to use is POST.
- The advertised input properties.
- Which properties are marked as required.
- The associated link or target specifying where to send the operation.

This is an illustrative structure to explain HAL-FORMS. Actual template names, target, contentType, and property metadata depend on the affordance, serializer configuration, and declared data types.

Clients should read the template rather than assuming every collection supports POST or guessing request field names.

## 7. Choosing the Media Type to Advertise Affordances

Regular HAL JSON mainly advertises links and embedded resources. To send form metadata for affordances, the API can return HAL-FORMS:

~~~http
GET /orders
Accept: application/prs.hal-forms+json
~~~

In Spring HATEOAS, the media type has corresponding constants:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = {
    HypermediaType.HAL,
    HypermediaType.HAL_FORMS
})
class HypermediaConfiguration {}
~~~

The controller can declare the produced media types:

~~~java
import org.springframework.hateoas.MediaTypes;

@GetMapping(produces = {
    MediaTypes.HAL_JSON_VALUE,
    MediaTypes.HAL_FORMS_JSON_VALUE
})
public CollectionModel<EntityModel<OrderDto>> all() {
    return orderCollectionAssembler.toModel();
}
~~~

If the endpoint needs to support multiple formats, configure content negotiation to return HAL-FORMS or HAL JSON based on the Accept header. Be sure to test the exact media type requested by the client.

HAL-FORMS extends the ideas of HAL, yet is a separate media type; the two formats cannot be treated as direct drop-in replacements for each other. A HAL JSON response can still contain the collection link, but the client will not receive the HAL-FORMS template structure like a response serialized with the HAL-FORMS media type.

## 8. Affordances for Action POSTs on a Resource

POST is not only used to create new resources. Some APIs use POST for business actions, such as canceling an order or confirming a payment.

Request DTO:

~~~java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CancelOrderRequest(
    @NotNull @Size(min = 1) String reason
) {}
~~~

Endpoint:

~~~java
import org.springframework.http.MediaType;

@PostMapping(value = "/{id}/cancel", consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<EntityModel<OrderDto>> cancel(
        @PathVariable Long id,
        @Valid @RequestBody CancelOrderRequest request) {

    Order updated = orderService.cancel(id, request.reason());
    EntityModel<OrderDto> representation = assembler.toModel(updated);

    return ResponseEntity.ok(representation);
}
~~~

When the order can be canceled, the assembler can attach the affordance to the self link:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

Link self = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();

if (order.canBeCancelled()) {
    self = self.andAffordance(afford(methodOn(OrderController.class)
        .cancel(order.getId(), null)));
}

return EntityModel.of(orderMapper.toDto(order), self);
~~~

Here, the self link still points to the order resource. The affordance adds the description of the POST cancel operation provided by the controller. If the order state does not allow cancellation, the response does not advertise that affordance.

Because the URI of the cancel operation differs from the href of the self link, HAL-FORMS can include a separate target in the template so the client sends POST to /orders/{id}/cancel. For the order-creation operation, the target usually matches the href of the collection link, so the target property can be omitted.

Omitting an affordance is not a security mechanism. The cancel endpoint must still check permissions, state, and business conditions at the time the request arrives.

## 9. Input Metadata and Validation

When declaring an affordance manually, withInput(CreateOrderRequest.class) tells Spring HATEOAS the data type accepted by the POST operation. When directly referencing a controller method via afford(methodOn(...)), the framework inspects the request body parameter and response type from the method signature.

If the controller declares consumes = application/json, Spring HATEOAS can include the corresponding contentType in the HAL-FORMS template. When using the manual API, withInputMediaType(MediaType.APPLICATION_JSON) provides the same information.

When designing input DTOs:

- Use concrete types with clear field names.
- Separate creation DTOs from read DTOs or update DTOs if their contracts differ.
- Use validation annotations so the server checks incoming data.
- Include only fields the client is allowed to submit in the input type.
- Avoid using a JPA entity directly as the request body.

HAL-FORMS can translate some Bean Validation metadata into form properties:

| Annotation/metadata | HAL-FORMS property that may be generated |
|---|---|
| @NotNull | required |
| @Pattern | regex |
| @Size, @Min, @Max, @DecimalMin, @DecimalMax | min or max |
| @Email or corresponding data type | appropriate type, such as email |

Bean Validation must still be enforced on the server. Not every annotation or custom validator is converted into an interactive rule in HAL-FORMS. Clients can use metadata to build forms, yet the server remains the authority deciding whether a request is valid.

If the API involves enums, nested collections, default values, or state-dependent rules, inspect the generated HAL-FORMS JSON and document any constraints that templates cannot fully express.

## 10. Describing POST Output and Responses

A POST operation can return several kinds of results:

| Outcome | Common HTTP response | Meaning |
|---|---|---|
| Synchronous resource creation | 201 Created | New resource created; usually accompanied by Location |
| Accepted for background processing | 202 Accepted | Request accepted but not yet completed |
| Completed operation with no body | 204 No Content | Operation succeeded, no representation returned |
| Returning business result | 200 OK | Server returns a result representation |

An affordance can describe the output type with withOutput(...) when the output representation needs to be explicitly declared. However, that metadata does not replace the actual status code, response headers, or response body.

For example, resource creation should return 201 and a Location pointing to the newly created resource. If POST only starts a background task, the response can be 202 with a link to the task status. Design responses according to HTTP semantics and the endpoint's contract.

## 11. POST and Retry Safety

POST is not idempotent by default. If a client resends the same request due to a timeout or lost connection, the server might create multiple resources or execute an action multiple times.

An affordance only describes how to invoke the operation; it does not guarantee that the operation is safe to retry. For sensitive business operations such as creating orders, payments, or refunds, an idempotency key mechanism or server-managed unique request identifier may be needed.

Header example:

~~~http
POST /orders
Idempotency-Key: 4b1e9a0c-unique-request-key
Content-Type: application/json
~~~

If the contract uses an idempotency key, document how to send it, its uniqueness scope, retention duration, and the response when the client resends the same key. Do not assume HAL-FORMS automatically generates or manages this mechanism.

## 12. Testing POST Affordances

You should test both the endpoint executing POST and the affordance metadata advertised in the HAL-FORMS response.

Checking the media type and template:

~~~java
mockMvc.perform(
        get("/orders")
            .accept(MediaTypes.HAL_FORMS_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_FORMS_JSON
    ))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates.default.method").value("post"))
    .andExpect(jsonPath(
        "$._templates.default.properties[?(@.name=='customerId')]"
    ).exists());
~~~

Checking the order creation endpoint:

~~~java
mockMvc.perform(
        post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "customerId": 7,
                  "shippingAddress": "12 Nguyen Hue",
                  "items": [
                    {
                      "productId": 31,
                      "quantity": 2
                    }
                  ]
                }
                """)
    )
    .andExpect(status().isCreated())
    .andExpect(header().exists(HttpHeaders.LOCATION))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

For Java projects prior to version 15, build the JSON request using ObjectMapper or appropriate strings instead of a text block.

Testing state-based action affordances:

- Order can be canceled: the POST cancel template appears.
- Shipped or already canceled order: the cancel template does not appear.
- Cancel request missing reason: server returns a validation error per contract.
- Caller lacks permission: server rejects the request even if the URI is known.
- Valid request sent: order state changes according to business rules.

In addition, verify that the target and method in the template point to the right endpoint. Checking only that the template exists is not enough.

## 13. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Advertising only the collection link without describing POST | Client does not know how to create the resource | Attach an affordance with the input type |
| Having an affordance without an endpoint | Client sends requests to a non-existent route | Implement the POST mapping first |
| Using the wrong input DTO | Template advertises fields that do not match the request | Use the input DTO matching @RequestBody |
| Confusing HAL JSON with HAL-FORMS | Client does not see affordance templates | Return the HAL-FORMS media type |
| Attaching the cancel affordance to all orders | Advertises an unavailable action | Check state before attaching |
| Using affordances as authorization | Direct requests can still bypass if the endpoint does not check | Enforce permission checks on the server |
| Assuming validation metadata guarantees valid requests | Clients can send invalid data | Re-validate with Bean Validation and business rules |
| Assuming POST is safe on retry | May create duplicates or repeat actions | Design idempotency when needed |

## 14. Workflow for Designing POST Affordances

When advertising a POST operation with Spring HATEOAS, follow these steps:

1. Determine whether POST is used to create a resource or execute a business action.
2. Design the endpoint, HTTP status, and response according to HTTP semantics.
3. Create a dedicated input DTO and identify required fields.
4. Use linkTo and methodOn to create the base link from the controller mapping.
5. Use andAffordance(afford(methodOn(...))) to derive metadata from the POST method, or Affordances.of(link).afford(HttpMethod.POST) to declare it manually.
6. With manual declaration, use withInput(...), withInputMediaType(...), and withOutput(...) if data types and media types need to be described.
7. Return a HAL-FORMS response when clients need to read form templates.
8. Advertise the affordance only when the operation is available in the current context.
9. Enforce authorization, validation, and business rules at the endpoint.
10. Test both the advertised template and the actual POST request.

Affordances for POST help an API clearly describe an available action, including its target, HTTP method, and input data. When combining Affordances with controller mappings and HAL-FORMS, clients can discover resource creation operations or business commands directly from the response. The server remains responsible for authenticating, validating data, enforcing business rules, and returning responses that match the contract.
