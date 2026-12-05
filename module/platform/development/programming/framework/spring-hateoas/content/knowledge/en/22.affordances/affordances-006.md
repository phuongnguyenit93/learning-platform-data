# Affordances for PATCH

An order management application allows clients to change the shipping address without resending the entire order representation. The API can provide `PATCH /api/orders/{id}` to partially update the resource. When returning order details, the server can describe the PATCH operation with an affordance attached to a link. The client discovers which endpoint supports updates, which HTTP method to use, and, if the media type supports it, the request input fields.

Spring HATEOAS lets you build an affordance from a controller method mapping using `afford(methodOn(...))`, and then attach it to a link using `andAffordance(...)`. A regular link provides a URI and relation; an affordance adds information about how to interact with that URI. When using HAL-FORMS, this information can be serialized into a template in `_templates`, including the PATCH method and request properties.

## What Is PATCH Used For?

HTTP `PATCH` requests the server to apply a set of changes to the target resource. Unlike PUT, which is typically used to replace a representation according to a contract, PATCH fits partial updates or a transformation operation described by a patch document.

For example, a client only wants to change an order's shipping address. Instead of sending the entire order information, the client sends the change:

```http
PATCH /api/orders/ord-1042
Content-Type: application/json
Accept: application/hal+json

{
  "shippingAddress": "25 Le Loi, District 1"
}
```

PATCH does not dictate the body structure on its own. The API must advertise the patch format and the meaning of each field. Common formats include:

| Format | Media type | How changes are represented |
| --- | --- | --- |
| JSON Merge Patch | `application/merge-patch+json` | A JSON object describing values to merge; `null` values typically indicate removing a property. |
| JSON Patch | `application/json-patch+json` | An array of operations such as `add`, `remove`, `replace`, `move`, `copy`, `test` on JSON Pointer paths. |
| Custom API Patch DTO | Usually `application/json` or a custom vendor media type | Fields and absent/null rules defined by the API. |

Do not simply change an annotation to `@PatchMapping` and assume the JSON body has standard semantics. Clearly define the media type, how omitted fields are interpreted, how `null` is handled, validation, and atomicity of changes.

### Is PATCH Idempotent?

PATCH is not guaranteed to be idempotent by default. A patch that sets `shippingAddress` to a fixed value can be idempotent if repeated applications yield the same state. A patch that increments a quantity by one will not be idempotent if applied multiple times.

The server should apply the entire patch atomically: either all changes succeed, or the resource remains unchanged. If concurrent update protection is needed, combine ETag and `If-Match` to detect when a client is modifying an outdated version.

## Creating a PATCH Endpoint in a Controller

Suppose the API allows partial updates to certain order fields. The patch DTO below illustrates an application-specific contract:

```java
public record OrderPatchRequest(
    String shippingAddress,
    String deliveryNote
) {
}
```

The controller accepts the DTO and passes it to the service:

```java
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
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

    @PatchMapping(path = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    OrderView patch(
            @PathVariable UUID id,
            @Valid @RequestBody OrderPatchRequest patch) {
        return orders.patch(id, patch);
    }
}
```

The example uses `application/json` because this is an application-specific patch DTO. `OrderService.patch(...)` must enforce the published partial-update rules. Specifically, if the client omits `deliveryNote`, the service can treat it as keeping the existing value; if the client sends `null`, the contract must explicitly specify whether to keep or clear the value. A simple record DTO does not automatically distinguish every absent vs. explicit null case after deserialization.

If the API needs to accurately distinguish the three states "not sent", "sent null", and "sent a value", use a data type or parser capable of preserving property presence, or choose JSON Merge Patch/JSON Patch with defined semantics. Never silently interpret `null` as "no change" if the client is not informed.

## Attaching a PATCH Affordance to a Link

A `self` link to an order only provides the resource URI. To describe the partial-update operation, create an affordance from the `patch(...)` method:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Link;

Link self = linkTo(methodOn(OrderController.class).one(order.getId()))
    .withSelfRel()
    .andAffordance(afford(
        methodOn(OrderController.class).patch(order.getId(), null)));
```

The example assumes the controller also has `one(UUID id)` to read an order. `methodOn(...)` creates a proxy that records the method mapping and arguments; it does not execute the controller body, send a PATCH request, or modify data. `null` is a placeholder for the request body when referencing the method signature so Spring HATEOAS can read metadata.

`afford(...)` creates an affordance from the PATCH method; `andAffordance(...)` attaches that operation description to the self link. When a serializer supports affordances, the client can receive the method's metadata and input fields inferred from the mapping/DTO.

You can create a separate `edit` link if the API wants to distinguish the read relation from the edit relation:

```java
Link edit = linkTo(methodOn(OrderController.class).one(order.getId()))
    .withRel("edit")
    .andAffordance(afford(
        methodOn(OrderController.class).patch(order.getId(), null)));
```

In this approach, `self` still points to the current representation, while `edit` represents the edit capability. The `edit` relation is an API convention; use it consistently and document it in the contract. Affordances can be attached to the same link or a separate link depending on how clients need to discover the operation.

## Complete Example with EntityModel

The assembler can build the order representation, self link, and PATCH affordance:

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
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = OrderView.from(order);

        Link self = linkTo(methodOn(OrderController.class).one(order.getId()))
            .withSelfRel();

        if (order.isEditable()) {
            self = self.andAffordance(afford(
                methodOn(OrderController.class).patch(order.getId(), null)));
        }

        return EntityModel.of(view, self);
    }
}
```

`OrderView.from(...)` and `order.isEditable()` are illustrative domain/mapper methods. The application needs to implement editability conditions based on actual state and policies. If user permissions also determine PATCH availability, take the security context into account when building the representation.

Omitting an affordance does not prevent clients from calling the endpoint directly. The controller/service must still authenticate, authorize, check state, and validate every time a PATCH request arrives.

## Basic HAL and HAL-FORMS

### Basic HAL

HAL (`application/hal+json`) represents links in `_links`. Example:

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

Basic HAL tells the client the order's URI. It has no standard form structure to describe that the endpoint accepts PATCH, nor does it describe request body properties. If a client receives only basic HAL, it needs to know the PATCH contract through API documentation or another mechanism.

### HAL-FORMS

HAL-FORMS (`application/prs.hal-forms+json`) extends the representation with `_templates`. A template can describe the HTTP method, target, and properties the client needs to send.

Illustrative example:

```json
{
  "id": "ord-1042",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042"
    }
  },
  "_templates": {
    "default": {
      "method": "PATCH",
      "target": "https://api.example.com/api/orders/ord-1042",
      "contentType": "application/json",
      "properties": [
        {
          "name": "shippingAddress",
          "required": false
        },
        {
          "name": "deliveryNote",
          "required": false
        }
      ]
    }
  }
}
```

Actual template names, `contentType` serialization, and property metadata depend on relations, hypermedia configuration, and the Spring HATEOAS version. The JSON above illustrates the information clients need to know; inspect the actual response generated by your application rather than assuming every configuration produces the exact bytes shown in the example.

Clients request HAL-FORMS using the header:

```http
GET /api/orders/ord-1042
Accept: application/prs.hal-forms+json
```

With Spring Boot starter HATEOAS, hypermedia support is usually auto-configured. If configuring Spring MVC manually, HAL-FORMS can be enabled as follows:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HypermediaConfiguration {
}
```

If the API needs to support both HAL and HAL-FORMS simultaneously, configure content negotiation according to the guide for your Spring HATEOAS version and test each `Accept` header. Do not assume that affordance metadata appears in every media type.

## Choosing the Right PATCH Format

An affordance describes the endpoint and input a client can send, but does not replace choosing the semantics of the patch document.

### Application-Specific Patch DTO

This is the easiest way to integrate with Spring MVC controllers and request DTOs. For example, `OrderPatchRequest` has optional fields. Clearly define:

- Whether an omitted field means no change.
- Whether a field with a new value replaces the old value.
- Whether a `null` field means keep unchanged, clear, or invalid.
- Which fields are updatable and which fields are forbidden.
- Whether updating multiple fields in a single request is allowed.

HAL-FORMS can help clients discover property names and metadata. However, a form template does not by itself fully describe all business rules or absent/null semantics of the DTO.

### JSON Merge Patch

JSON Merge Patch uses the `application/merge-patch+json` media type. Example:

```json
{
  "shippingAddress": "25 Le Loi, District 1",
  "deliveryNote": null
}
```

According to JSON Merge Patch, a `null` value means removing the corresponding member from the target object. Therefore, this format is unsuitable if the API needs to distinguish "set field to JSON null" from "remove field" without an additional convention. The server must support the media type and apply merge semantics per RFC 7396.

### JSON Patch

JSON Patch uses the `application/json-patch+json` media type. The body is a list of operations:

```json
[
  {
    "op": "replace",
    "path": "/shippingAddress",
    "value": "25 Le Loi, District 1"
  },
  {
    "op": "remove",
    "path": "/deliveryNote"
  }
]
```

JSON Patch fits when clients need to describe explicit operations on paths. The server must validate paths, operations, per-field edit permissions, and apply the entire patch atomically. An affordance for a JSON Patch endpoint should describe the request body as a patch document rather than assuming the body is a DTO containing the resource's fields directly.

## Content Negotiation and Accept-Patch

The server can advertise supported patch media types via the `Accept-Patch` response header, for example:

```http
Accept-Patch: application/merge-patch+json, application/json-patch+json
```

This header tells the client which patch formats the endpoint accepts. It supplements the affordance, especially when the same endpoint can accept multiple types of patch documents.

Use `consumes` on `@PatchMapping` to restrict the media types accepted by the endpoint. Requests sending an unsupported media type should receive an appropriate response, typically `415 Unsupported Media Type`. If the body is syntactically valid but violates business rules, return a validation or conflict error according to the contract.

## Conditions for Advertising a PATCH Affordance

Not every resource or state permits updates. For example, a shipped order may not allow changing its address. When building the representation, attach the affordance only if current business conditions and permissions allow it:

```java
Link self = linkTo(methodOn(OrderController.class).one(order.getId()))
    .withSelfRel();

if (order.isEditable() && authorization.canEdit(order)) {
    self = self.andAffordance(afford(
        methodOn(OrderController.class).patch(order.getId(), null)));
}
```

`authorization.canEdit(...)` illustrates an authorization policy. If responses are cached, user- or role-dependent links require an appropriate caching policy so one user's affordances are not mistakenly served to another.

State can change between when the client reads the representation and when it sends PATCH. Therefore, the server must re-check conditions at update time. If optimistic concurrency is needed, use ETag/If-Match or an appropriate version field.

## Testing PATCH Affordances

Tests should verify the link, method, target, and input metadata according to the media type. Separate testing the real PATCH controller from testing affordance serialization.

### Checking Basic HAL

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
```

This test only verifies the link. It does not prove that basic HAL describes the PATCH method or request properties.

### Checking the HAL-FORMS Template

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/prs.hal-forms+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._templates.default.method").value("PATCH"))
    .andExpect(jsonPath("$._templates.default.target")
        .value(org.hamcrest.Matchers.endsWith("/api/orders/" + orderId)));
```

`default` is an illustrative template name. If the serializer places the template under another key, adjust the JSON path according to the actual response and published contract. You can additionally assert `_templates.default.properties[*].name` to ensure the required patch fields appear.

### Checking the PATCH Endpoint

```java
mockMvc.perform(patch("/api/orders/{id}", orderId)
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .content("""
            {"shippingAddress":"25 Le Loi, District 1"}
            """))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.shippingAddress")
        .value("25 Le Loi, District 1"));
```

This is a test for an application-specific patch DTO. If the endpoint uses JSON Merge Patch or JSON Patch, replace `Content-Type` and the body with the corresponding format.

Additionally, test:

- Omitted fields retain their values per contract.
- `null` is handled according to published semantics.
- Fields not permitted to be updated are rejected.
- Syntactically invalid patch documents or invalid paths do not partially mutate the resource.
- Unauthorized users do not see the affordance if policy requires, and are still rejected when calling the endpoint directly.
- ETag/If-Match detects concurrent updates if supported by the API.
- Content negotiation returns HAL or HAL-FORMS properly according to `Accept`.

## Common Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Adding only a link `href` and expecting clients to know how to use PATCH | Basic HAL does not describe the method and body. | Attach an affordance and use a supporting media type like HAL-FORMS. |
| Using PATCH without defining body semantics | Clients do not know what omitted fields or `null` mean. | Publish the patch format and clear absent/null rules. |
| Assuming PATCH is always idempotent | Retries can apply increment/append operations multiple times. | Design operations to be idempotent when needed or handle retries/concurrency explicitly. |
| Treating `methodOn` as a real controller invocation | Misunderstanding that the placeholder body will be sent or business logic will run. | Treat `methodOn` as a proxy recording invocations to generate metadata. |
| Using affordances as a security mechanism | Clients can still call the endpoint directly. | Enforce permissions and state checks in the controller/service. |
| Not restricting `consumes` | Endpoint may accept media types with incompatible semantics. | Declare supported media types and advertise `Accept-Patch` when appropriate. |
| Testing only the self link | Fails to catch missing methods or properties in templates. | Assert HAL-FORMS `_templates` alongside the actual PATCH endpoint. |
| Ignoring concurrent updates | Clients can overwrite newer changes. | Use ETag/If-Match or appropriate versioning. |

## Key Takeaways

- PATCH applies changes to part of a resource; the body and semantics are defined by the patch format/API contract.
- Use `@PatchMapping` for the endpoint and `afford(methodOn(...))` to describe that mapping.
- `andAffordance(...)` attaches the PATCH operation to a link; `methodOn(...)` only records the method and arguments and does not execute the controller.
- Basic HAL provides links; HAL-FORMS can represent the method, target, and request properties in `_templates`.
- Distinguish application-specific patch DTOs, JSON Merge Patch, and JSON Patch; explicitly define absent/null behavior and media types.
- Advertise affordances based on state/permissions, yet always re-check on the server when requests arrive.
- PATCH is not idempotent by default; consider atomicity, ETag/If-Match, and retries.
- Test templates, the PATCH endpoint, content negotiation, and error cases.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Spring HATEOAS API – Affordance](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Affordance.html)
- [HAL-FORMS specification](https://rwcbook.github.io/hal-forms/)
- [RFC 5789 – PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789)
- [RFC 7396 – JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396)
- [RFC 6902 – JSON Patch](https://www.rfc-editor.org/rfc/rfc6902)
