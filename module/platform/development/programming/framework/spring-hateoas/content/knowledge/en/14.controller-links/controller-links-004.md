# Links for POST

In a REST API, `POST` is commonly used to create a new resource in a collection or to send a command that triggers a business state change. When a client needs to perform such an operation, the server can expose a hypermedia link pointing to the POST endpoint. The link helps the client discover the entry point; an **affordance** attached to the link can additionally describe the HTTP method and request data the operation requires.

Spring HATEOAS supports building links from controller mappings with `linkTo(...)` and `methodOn(...)`, and then attaching affordances with `andAffordance(...)`. This lets a representation advertise the ability to create a resource or execute a command whenever the action is available.

## Why Do We Need Links for POST?

A client may know that the URI `/orders` is used to read the collection, yet it should not have to guess that sending a `POST` to that URI creates an order. The server can publish a link with a relation signifying order creation, such as `https://api.example.com/rels/create-order`.

A link typically contains two basic pieces of information:

- **Relation (`rel`):** the meaning of the link, such as creating an order or submitting an approval request.
- **Href:** the target URI to which the client will send the request.

However, a plain link only indicates the target and relationship. It does not by itself fully describe that the client must use `POST`, which fields the request body has, which fields are required, or which media types are accepted. When clients need this information, attach an affordance to the link and choose a hypermedia format capable of representing affordances, such as HAL-FORMS.

`POST` can be used in two common scenarios:

| Scenario | Example | Link That Can Be Published |
| --- | --- | --- |
| Create a new element in a collection | Create a new order from `/orders` | An order-creation relation on the collection representation |
| Send a command or create a sub-resource | Request cancellation or approval of an order | A domain relation on the order's representation |

Relations for business operations should have stable semantics. For public APIs, you can use an extension relation URI controlled by your organization, such as `https://api.example.com/rels/create-order`. Do not force clients to infer actions solely from paths or controller method names.

## Creating POST Links with Spring HATEOAS

Suppose a controller has a GET endpoint to list orders and a POST endpoint to create an order. You can create a link to the POST method using `methodOn(...)`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

class OrderLinks {

    static final LinkRelation CREATE_ORDER =
        LinkRelation.of("https://api.example.com/rels/create-order");

    Link createOrder() {
        return linkTo(methodOn(OrderController.class).create(null))
            .withRel(CREATE_ORDER)
            .andAffordance(afford(
                methodOn(OrderController.class).create(null)));
    }
}
```

`create(null)` is a simulated invocation so Spring HATEOAS can read the method's mapping. It does not invoke order-creation business logic and does not send a request body. The `null` argument is used here because the POST endpoint's URI does not depend on body contents; the request body type is still declared in the controller method signature so the framework can inspect the relevant metadata.

`withRel(CREATE_ORDER)` attaches the order-creation semantics to the link. `andAffordance(afford(...))` attaches an interaction description based on the POST method's mapping. If you only need to expose the entry point and the client already knows the request contract from another document, a regular link may suffice; affordances are useful when you want clients to discover interactions from the representation.

## Publishing the Link on the Collection Representation

Creation links typically reside on the collection representation because creating a new element belongs to that collection. For example, an assembler can build a `CollectionModel` like this:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;

@Component
class OrderCollectionAssembler {

    CollectionModel<EntityModel<OrderRepresentation>> toModel(
            List<EntityModel<OrderRepresentation>> orders) {

        Link self = linkTo(methodOn(OrderController.class).all())
            .withSelfRel();

        Link create = linkTo(methodOn(OrderController.class).create(null))
            .withRel(OrderLinks.CREATE_ORDER)
            .andAffordance(afford(
                methodOn(OrderController.class).create(null)));

        return CollectionModel.of(orders, self, create);
    }
}
```

`OrderRepresentation` and `OrderController` are types from the illustrative application. The collection includes a `self` link so clients can revisit the list and a `create-order` link to discover the creation operation. If the caller lacks permission to create orders or the system is temporarily not accepting orders, the server can omit the creation affordance from the current representation.

Do not add an order-creation POST link onto every individual `EntityModel<OrderRepresentation>` if the operation actually creates a new item in the collection. If POST operates on a specific order, such as submitting an approval command, that relation is better placed on that order's own representation.

## Controller Handling POST and Returning the New Resource

The POST endpoint receives data, calls a service to create the resource, and returns `201 Created`. The response should include a `Location` pointing to the new resource and a representation with a `self` link:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.net.URI;

import jakarta.validation.Valid;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping(consumes = "application/json", produces = "application/hal+json")
ResponseEntity<EntityModel<OrderRepresentation>> create(
        @Valid @RequestBody CreateOrderRequest request) {

    Order created = orderService.create(request);
    EntityModel<OrderRepresentation> body = assembler.toModel(created);

    URI location = linkTo(methodOn(OrderController.class)
        .one(created.getId())).toUri();

    return ResponseEntity.created(location).body(body);
}
```

This snippet assumes the controller has `orderService`, `assembler`, and an `one(id)` endpoint; `CreateOrderRequest` is the input DTO. `ResponseEntity.created(location)` creates a `201 Created` response and sets the `Location` header. The assembler attaches the self link to the new resource's representation. With Spring Boot 3, the validation API uses the `jakarta.validation` namespace; Spring Boot 2 projects use the corresponding `javax.validation` namespace.

A POST that creates a resource typically returns `201 Created`. If the operation is only accepted for asynchronous processing and has no final result yet, `202 Accepted` may be more appropriate; the response should expose a job status link if the client needs to track progress.

## Affordances Describing Method and Request Body

An affordance associates interaction metadata with a link. For an order creation link, an affordance can indicate that the operation uses `POST` and requires an input representation structured like:

```java
import java.util.List;

public record CreateOrderRequest(
    Long customerId,
    List<CreateOrderItem> items,
    String note
) {}

public record CreateOrderItem(
    Long productId,
    int quantity
) {}
```

The request body type is an important part of the controller signature. When Spring HATEOAS builds an affordance, the framework can use information from mappings, parameters, data types, and available metadata to describe the interaction. Details such as required fields, constraints, or business descriptions may require validation annotations, additional metadata, or specific configuration depending on the media type.

Affordances do not replace server-side validation. Even if a client reads the form and sends a matching structure, the server must still validate the data, permissions, and business rules when receiving the POST.

## HAL JSON and HAL-FORMS

HAL JSON is a popular format for representing data and links. A typical POST link might appear under `_links`:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders"
    },
    "https://api.example.com/rels/create-order": {
      "href": "https://api.example.com/orders"
    }
  }
}
```

The representation above exposes the entry point to create an order. However, from `href` and relation alone, the client cannot know the full request body or method without a supplementary contract.

HAL-FORMS extends the representation to describe interactive forms/templates. An illustrative response might look like:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders"
    },
    "https://api.example.com/rels/create-order": {
      "href": "https://api.example.com/orders"
    }
  },
  "_templates": {
    "default": {
      "method": "POST",
      "contentType": "application/json",
      "properties": [
        {
          "name": "customerId",
          "type": "number",
          "required": true
        },
        {
          "name": "items",
          "type": "text",
          "required": true
        },
        {
          "name": "note",
          "type": "text",
          "required": false
        }
      ]
    }
  }
}
```

This is a simplified illustrative example of HAL-FORMS structure; the actual template name and properties depend on the affordance, serializer configuration, and metadata provided by the application. The client reads the template to learn the method, content type, and exposed properties, and then sends the request to the corresponding `href`. When checking the actual contract, inspect the response serialized by Spring HATEOAS rather than assuming every DTO will automatically emit every UI constraint.

In Spring HATEOAS, HAL-FORMS can be requested via the `application/prs.hal-forms+json` media type when the application has enabled the corresponding hypermedia support. With Spring Boot, check the dependencies and auto-configuration for your version; with manual configuration, enable the appropriate HAL-FORMS hypermedia type.

## Client Flow Using a POST Link

A hypermedia client can follow this workflow:

1. Send GET to the entry point or collection resource with an appropriate `Accept` header, such as `application/prs.hal-forms+json`.
2. Read `_links` and locate the order-creation relation exposed by the API.
3. If the representation includes an affordance/template, read the described method, content type, and input fields.
4. Collect data from the user or application flow, validating fields against the received metadata.
5. Send POST to the `href` with the corresponding content type and body.
6. Handle the response, typically `201 Created`, reading `Location` and the new representation along with its self link.

Clients should not hardcode `/orders` just because they know it is the collection. If the relation does not appear, the client can interpret the operation as unavailable in the current state or context. When the link is present but affordances are not supported, the client needs to use a known compatible contract or skip the operation.

## Security and Repeatability of POST

The presence of a POST link is merely navigation information, not granted permission. The endpoint must authenticate the caller, check resource creation permissions, validate the body, and enforce business rules. A user can still send requests directly even when the representation omits the link.

By HTTP semantics, POST is generally not idempotent: resending the same request can create multiple resources or perform an action multiple times. Clients should not blindly retry POST after network errors without a clear strategy. For operations requiring duplicate protection, the API can support an idempotency key or a unique request identifier per a dedicated contract.

Additionally, limit body size, validate referenced IDs, avoid trusting client-supplied values to determine ownership, and ensure responses do not leak data the caller is not permitted to see.

## Testing POST Links and Affordances

Test both the links in representations and the behavior of the POST endpoint. For example, with MockMvc, verify the collection includes the creation link:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._links['https://api.example.com/rels/create-order'].href").exists());
```

With HAL-FORMS, verify the template and method against the actual structure returned by the application. For the POST endpoint, verify status `201`, the `Location` header, the new resource's self link, and the response body. Add a test case where the user lacks creation permission to verify the link is omitted, while confirming the endpoint still rejects direct unauthorized requests.

Common mistakes:

- **Exposing only `href`:** clients do not know the method or body if the contract lacks affordances or corresponding documentation.
- **Placing the link at the wrong level:** attaching a link to create a new element onto each item instead of the collection.
- **Using ambiguous relations:** clients cannot tell whether a link creates a new resource or performs another action.
- **Not returning `Location`:** clients have trouble identifying the newly created resource's URI per HTTP conventions.
- **Relying on links for authorization:** endpoints must still enforce permissions independently.
- **Uncontrolled POST retries:** can create duplicate resources or repeat business side effects.

Links for POST help clients discover entry points to create resources or send commands. Combining meaningful relations, suitable affordances, HAL-FORMS when describing request bodies, `201 Created` responses with `Location`, and HTTP tests, Spring HATEOAS helps the API contract clearly express the interactions the server provides.
