# Links for PUT

An order management application lets users open order details and replace shipping information. The API can provide `GET /api/orders/{id}` to read the order and `PUT /api/orders/{id}` to update the order representation. When returning the details, the server can describe the update operation using an affordance attached to the link. The client knows which resource can be updated and, if the media type supports it, learns the method and input fields to send.

Spring HATEOAS builds links from controller mappings using `linkTo(methodOn(...))`. To describe a PUT operation, you can use `afford(methodOn(...))` and attach the affordance to a link with `andAffordance(...)`. A normal link indicates the destination; an affordance adds a description of how to interact with it. Basic HAL renders links in `_links`, while HAL-FORMS can additionally render operation templates in `_templates`.

## What Is PUT Used For?

HTTP `PUT` requests that the server create or replace the state of the resource at the target URI with the representation sent in the request, according to the endpoint's contract. In an API that updates an existing order, the client sends all fields required by the contract to replace the current representation.

PUT has **idempotent** semantics: sending the same request one or more times must result in the same resource state as sending it once. This does not mean every operational detail must be identical; the server can still write logs or update audit metadata, but the business state defined by PUT must remain stable across repeated requests.

If the client only sends a few fields for a partial update, consider `PATCH` with a clearly published patch format. Avoid using PUT with a partial body and silently preserving omitted fields, unless the API contract explicitly defines that behavior.

Typical PUT outcomes include:

| Status | Common Case |
| --- | --- |
| `200 OK` | The server updates the resource and returns the new representation. |
| `204 No Content` | The server updates successfully without returning a body. |
| `201 Created` | PUT creates a new resource at the target URI and returns the appropriate result. |
| `400 Bad Request` or `422 Unprocessable Content` | The body is invalid according to the contract or business rules. |
| `404 Not Found` | The target resource does not exist and the API does not support creating via PUT. |
| `409 Conflict` or `412 Precondition Failed` | There is a state conflict or an update precondition such as `If-Match` is not satisfied. |

## Linking to a PUT Endpoint

Suppose a controller has endpoints to read and replace an order:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return EntityModel.of(orders.get(id));
    }

    @PutMapping("/{id}")
    OrderView replace(
            @PathVariable UUID id,
            @Valid @RequestBody ReplaceOrderRequest request) {
        return orders.replace(id, request);
    }
}
```

The `replace(...)` method is mapped with `@PutMapping`. To build a link pointing to this endpoint, use `methodOn` with the exact method signature:

```java
Link update = linkTo(methodOn(OrderController.class)
    .replace(orderId, null))
    .withRel("edit");
```

`methodOn(...)` creates a proxy to record the controller method and its arguments. The `null` value in the body position is merely a placeholder when referencing the method to construct the URI and metadata; it does not call `replace(...)`, does not send a PUT request, and does not perform any data update. The path variable `orderId` is used to build the `/{id}` segment of the URI. The request body does not become part of the URI.

In real code, keep controller signatures clear and use the same request DTO type that the endpoint accepts. If the method has multiple parameters, the argument order in `methodOn` must match the Java signature.

## Describing a PUT Operation with Affordances

A link with `rel="edit"` and an `href` only tells the client the edit target. A basic HAL link itself does not tell the client whether to use PUT or PATCH, nor does it describe the fields in the request body. Spring HATEOAS allows attaching an affordance to describe the corresponding controller operation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link edit = linkTo(methodOn(OrderController.class).one(orderId))
    .withSelfRel()
    .andAffordance(afford(
        methodOn(OrderController.class).replace(orderId, null)));
```

Here the `self` link points to the order representation. The affordance is created from the `replace(...)` method, so Spring HATEOAS can read the mapping metadata, the PUT HTTP method, and the method's parameter information. Clients use a media type that supports affordances to discover how to execute the operation.

You can attach the affordance to a separate `edit` link instead of the `self` link, depending on how you structure the contract:

```java
Link edit = linkTo(methodOn(OrderController.class).replace(orderId, null))
    .withRel("edit")
    .andAffordance(afford(
        methodOn(OrderController.class).replace(orderId, null)));
```

In this approach, `self` still represents the current resource, while `edit` is the relation used by the API to denote the edit operation. Pick a consistent convention and document the relation so clients interpret it properly.

## Complete Example with EntityModel

The following example returns an order along with a self link and a PUT affordance. The request DTO defines the fields that the endpoint allows replacing:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderView(
    UUID id,
    String status,
    String shippingAddress,
    BigDecimal total
) {
}
```

```java
import jakarta.validation.constraints.NotBlank;

public record ReplaceOrderRequest(
    @NotBlank String shippingAddress
) {
}
```

Controller:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        OrderView order = orders.get(id);

        Link self = linkTo(methodOn(OrderController.class).one(id))
            .withSelfRel()
            .andAffordance(afford(
                methodOn(OrderController.class).replace(id, null)));

        return EntityModel.of(order, self);
    }

    @PutMapping("/{id}")
    OrderView replace(
            @PathVariable UUID id,
            @Valid @RequestBody ReplaceOrderRequest request) {
        return orders.replace(id, request);
    }
}
```

The `OrderService`, `OrderView`, and `ReplaceOrderRequest` types are assumed to be application components. In a real project, add imports for the DTOs and services from their respective packages. This simplified example highlights the key point: the self link is built from GET, the affordance is derived from PUT, and the actual PUT only executes when a client sends a request to the endpoint.

If an order may only be updated while in the `PENDING` state, add the affordance only when the current state and permissions allow it:

```java
Link self = linkTo(methodOn(OrderController.class).one(id)).withSelfRel();

if ("PENDING".equals(order.status()) && currentUser.canEdit(order)) {
    self = self.andAffordance(afford(
        methodOn(OrderController.class).replace(id, null)));
}
```

`currentUser.canEdit(order)` is only an illustrative expression for the application's authorization policy. The PUT endpoint must still check permissions and state when a request actually arrives. Hiding an affordance is not a security measure.

## HAL and HAL-FORMS Represent PUT Differently

### Basic HAL

HAL (`application/hal+json`) represents links in `_links`. If the server attaches an affordance but the client only requests basic HAL, the client still sees the `self` or `edit` link with its `href`. Basic HAL does not provide a standard form structure to fully describe the PUT method and body fields.

Simplified HAL example:

```json
{
  "id": "ord-1042",
  "status": "PENDING",
  "shippingAddress": "12 Nguyen Hue, District 1",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042"
    }
  }
}
```

A client wanting to send PUT when only HAL is used needs to know the endpoint contract from documentation or another mechanism. Looking at `href` alone is not enough to infer the method and body.

### HAL-FORMS

HAL-FORMS (`application/prs.hal-forms+json`) can represent affordances as templates inside `_templates`. A template describes the method, target, and input properties that the client can submit.

Illustrative example for the replace-order operation:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042"
    }
  },
  "_templates": {
    "default": {
      "method": "put",
      "target": "https://api.example.com/api/orders/ord-1042",
      "properties": [
        {
          "name": "shippingAddress",
          "required": true
        }
      ]
    }
  }
}
```

The actual template name and property list depend on the relation, hypermedia configuration, and metadata that Spring HATEOAS derives from the controller and request DTO. The JSON above illustrates structure and meaning, not a guarantee that every configuration produces the exact same template name.

Clients request the HAL-FORMS media type via the header:

```http
GET /api/orders/ord-1042
Accept: application/prs.hal-forms+json
```

Spring Boot applications using the HATEOAS starter usually include automatic hypermedia configuration. With manual Spring MVC configuration, HAL-FORMS can be enabled as follows:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HypermediaConfiguration {
}
```

If the application needs to support multiple media types, configure and test content negotiation according to the Spring HATEOAS version in use.

## Creating PUT Links in RepresentationModelAssembler

When multiple endpoints need to represent an order identically, link and affordance creation logic can be placed in an assembler:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {
        Link self = linkTo(methodOn(OrderController.class).one(order.id()))
            .withSelfRel();

        if ("PENDING".equals(order.status())) {
            self = self.andAffordance(afford(
                methodOn(OrderController.class).replace(order.id(), null)));
        }

        return EntityModel.of(order, self);
    }
}
```

The assembler above adds the PUT affordance when the status is `PENDING`. If user permissions affect whether an update is allowed, pass the authorization context into representation building or handle it in the appropriate controller/service. Avoid letting the assembler assume every user has the same permissions.

## PUT, ETag, and Concurrent Updates

Idempotency alone does not resolve conflicts when multiple clients edit the same resource concurrently. One client may read a stale version while another client has already updated it. If the API needs to prevent overwriting newer changes, you can use a validator such as `ETag` alongside the `If-Match` precondition.

Typical flow:

1. The client GETs the order and receives `ETag: "v7"`.
2. The client sends PUT with `If-Match: "v7"`.
3. The server updates only if the current version still matches.
4. If the resource has changed, the server returns `412 Precondition Failed` so the client reloads and resolves the conflict.

An affordance can describe the PUT operation, but it does not replace HTTP precondition mechanisms. Clients still need to send precondition headers if the contract requires them. Likewise, attaching an affordance does not automatically generate an ETag or handle optimistic locking; that is the responsibility of the controller, service, and persistence layer.

## Testing PUT Links and Affordances

Tests should verify the relation, target URI, and operation metadata according to the exposed media type.

### Checking Basic HAL

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
```

This test confirms that the link to the resource is present. It does not prove that a client can infer the PUT method from basic HAL.

### Checking the HAL-FORMS Template

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/prs.hal-forms+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._templates.default.method").value("put"))
    .andExpect(jsonPath("$._templates.default.target")
        .value(org.hamcrest.Matchers.endsWith("/api/orders/" + orderId)));
```

The JSON path `default` is an illustrative template name; if the relation configuration produces a different template name, adjust the test according to the actual contract. You can also assert on the `shippingAddress` property to verify the body schema described to the client.

### Checking the Actual PUT

In addition to links, test the PUT endpoint independently:

```java
mockMvc.perform(put("/api/orders/{id}", orderId)
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"shippingAddress":"12 Nguyen Hue, District 1"}
            """))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.shippingAddress")
        .value("12 Nguyen Hue, District 1"));
```

To test idempotency, send the same PUT request twice and verify that the final resource state does not change after the second request. If the API uses `If-Match`, add tests verifying that updates succeed with the current ETag and fail with a stale ETag.

## Common Mistakes

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Returning only a link with `href` and expecting clients to know PUT is required | Basic HAL does not describe the method or body. | Use affordances with a supporting media type like HAL-FORMS, or publish an alternative endpoint contract. |
| Treating `methodOn` like a real controller invocation | May mistakenly assume a `null` body will be sent or business logic will run. | Treat `methodOn` as a proxy recording an invocation to build metadata. |
| Using PUT for partial updates without publishing it clearly | Clients may inadvertently clear or preserve the wrong fields. | Define PUT as replacement per the contract, or use PATCH for partial updates. |
| Adding PUT affordances for every state | Clients see invalid actions. | Only emit the affordance when state and permissions allow; the endpoint must still re-verify. |
| Assuming affordances are a security mechanism | Callers can still hit the PUT endpoint directly. | Enforce authentication, authorization, and invariants on the server. |
| Testing only the self link | Fails to catch wrong methods or missing template properties. | Verify HAL-FORMS method, target, and properties. |
| Ignoring concurrent updates | PUT may overwrite another client's changes. | Use ETag/If-Match or an appropriate versioning mechanism. |

## Key Takeaways

- PUT replaces resource state according to the contract and has idempotent semantics.
- Use `linkTo(methodOn(...))` to generate URIs from controller mappings.
- Use `afford(methodOn(...))` and `andAffordance(...)` to describe the PUT operation attached to a link.
- `methodOn` only records the method and arguments; a `null` body in an affordance expression does not send a request or execute the controller.
- Basic HAL represents links; HAL-FORMS can describe the PUT method, target, and properties inside `_templates`.
- Emit affordances only when state and permissions allow, but always re-verify at the endpoint.
- Test both the PUT template and the actual endpoint, idempotency, and concurrent update preconditions if applicable.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Spring HATEOAS API – Affordance](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Affordance.html)
- [HAL-FORMS specification](https://rwcbook.github.io/hal-forms/)
- [RFC 9110 – HTTP Semantics, PUT](https://www.rfc-editor.org/rfc/rfc9110#section-9.3.4)
