# Template method

## Objectives

After this lesson, you can explain the `method` attribute in a HAL-FORMS template, identify how Spring HATEOAS infers the HTTP method from a controller mapping, attach multiple affordances to a link, declare a method explicitly when needed, and verify that the method is serialized accurately inside `_templates`.

## 1. What Does Template method Mean?

HAL-FORMS extends HAL by describing the forms or interactions a client can perform on a resource. A template lives inside the `_templates` attribute and can contain a name, method, content type, target, and a list of input properties.

Example response:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "update": {
      "method": "put",
      "contentType": "application/json",
      "properties": [
        {
          "name": "shippingAddress",
          "required": true
        },
        {
          "name": "note",
          "required": false
        }
      ]
    }
  }
}
```

The `method` attribute specifies the HTTP method the client must use when submitting data for the template. In this example, the client sends a `PUT` request to the `update` template's target.

Distinguish these three pieces of information:

- `href` in `_links.self` is the URI of the current resource.
- `method` in the template describes the HTTP method used when submitting the interaction.
- `properties` describes the data fields the client can or must send.

For example, a client can fetch the resource with `GET /orders/42`, and then use the `update` template to send `PUT /orders/42`. The method used to fetch the representation and the template's method are two separate things.

## 2. Where Does Spring HATEOAS Get the method From?

Spring HATEOAS can infer an affordance from a referenced controller method. When using `afford(methodOn(...))`, the framework inspects that method's mapping, including its HTTP method and request/response metadata.

Mapping annotations typically determine the method as follows:

| Annotation | Described HTTP method |
|---|---|
| `@GetMapping` | `GET` |
| `@PostMapping` | `POST` |
| `@PutMapping` | `PUT` |
| `@PatchMapping` | `PATCH` |
| `@DeleteMapping` | `DELETE` |

Example controller:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<OrderView> getOrder(@PathVariable UUID id) {
        return EntityModel.of(orderService.getView(id));
    }

    @PutMapping(
        value = "/{id}",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public EntityModel<OrderView> updateOrder(
            @PathVariable UUID id,
            @Valid @RequestBody OrderUpdate input) {
        return EntityModel.of(orderService.update(id, input));
    }

    @PatchMapping(
        value = "/{id}",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public EntityModel<OrderView> partiallyUpdateOrder(
            @PathVariable UUID id,
            @Valid @RequestBody OrderPatch input) {
        return EntityModel.of(orderService.partiallyUpdate(id, input));
    }
}
```

When an affordance points to `updateOrder(...)`, Spring HATEOAS reads `@PutMapping` and generates method metadata `put`. When an affordance points to `partiallyUpdateOrder(...)`, the inferred method is `patch`.

Values in HAL-FORMS JSON are serialized in lowercase, such as `"put"` and `"patch"`. That is the template representation; the actual HTTP method the client sends remains the corresponding HTTP method.

## 3. Attaching methods to the self Link via Affordances

A resource usually has a self link built from a GET endpoint. You can attach affordances pointing to update methods directly onto that link:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

public EntityModel<OrderView> toModel(Order order) {
    Link self = linkTo(methodOn(OrderController.class)
            .getOrder(order.getId()))
            .withSelfRel();

    Link actions = self
            .andAffordance(afford(methodOn(OrderController.class)
                    .updateOrder(order.getId(), null)))
            .andAffordance(afford(methodOn(OrderController.class)
                    .partiallyUpdateOrder(order.getId(), null)));

    return EntityModel.of(order.toView(), actions);
}
```

In this example:

1. `self` points to `GET /orders/{id}`.
2. The first affordance references the method annotated with `@PutMapping`.
3. The second affordance references the method annotated with `@PatchMapping`.
4. Both actions are attached to the same resource link.

The `null` argument is a placeholder for the request body in the `methodOn(...)` proxy call. It lets Spring HATEOAS inspect the method signature; no request is sent and the update service is not invoked.

When the client requests HAL-FORMS, the response may contain two templates:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "updateOrder": {
      "method": "put"
    },
    "partiallyUpdateOrder": {
      "method": "patch"
    }
  }
}
```

If there is only one template, HAL-FORMS uses the name `default`. When there are multiple affordances, template names may be inferred from the referenced methods or explicitly configured via the affordance builder API. Clients should not depend on inferred names if the contract requires stable names; assign names intentionally and test them.

## 4. Naming Templates and Declaring methods Explicitly

When you need to control the template name and method independently of the Java method name, Spring HATEOAS provides the `Affordances` API for building affordances manually.

```java
import org.springframework.http.HttpMethod;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.hateoas.Link;

Link self = linkTo(methodOn(OrderController.class)
        .getOrder(orderId))
        .withSelfRel();

Link actions = Affordances.of(self)
        .afford(HttpMethod.PUT)
        .withInput(OrderUpdate.class)
        .withOutput(OrderView.class)
        .withName("update")
        .andAfford(HttpMethod.PATCH)
        .withInput(OrderPatch.class)
        .withOutput(OrderView.class)
        .withName("partialUpdate")
        .toLink();
```

With this approach, the method is specified directly using `HttpMethod.PUT` and `HttpMethod.PATCH`. `withName(...)` sets the published template name; `withInput(...)` declares the input payload type; `withOutput(...)` declares the output representation type.

Use manual construction when an affordance cannot be inferred directly from a controller method, or when you need fine-grained control over metadata. When using controller mappings, prefer referencing real methods so that method and target accurately reflect the implemented endpoint.

If you declare a method manually, make sure the actual endpoint accepts that method. Incorrect metadata can cause clients to send requests the server does not support.

## 5. Method and target Are Two Separate Attributes

A HAL-FORMS template can contain both `method` and `target`:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "update": {
      "method": "put",
      "properties": [
        {
          "name": "note"
        }
      ]
    },
    "cancel": {
      "method": "post",
      "target": "/orders/42/cancellations",
      "properties": [
        {
          "name": "reason"
        }
      ]
    }
  }
}
```

- `method` specifies how to send the request.
- `target` specifies the template's destination URI.
- If the affordance's target matches the URI of the link it is attached to, HAL-FORMS does not need to repeat `target`.
- If the target differs from the base link, Spring HATEOAS can include `target` in the template.

In this example, the `update` template operates on `/orders/42` itself, so the target can be inferred from the self link. The `cancel` template sends requests to the sub-resource `/orders/42/cancellations`, so it needs its own target.

Do not confuse changing the method with changing the target. Two templates can share the same target with different methods, such as `PUT` and `PATCH`; they can also share the same method with different targets.

## 6. Combining method with contentType and Input Properties

The `method` attribute does not describe the body format. HAL-FORMS uses `contentType` to describe the media type the server expects when receiving the request. Spring HATEOAS only includes this attribute in the template when the controller mapping declares `consumes` or when a media type is explicitly configured on the affordance.

Example:

```java
@PutMapping(
    value = "/{id}",
    consumes = MediaType.APPLICATION_JSON_VALUE
)
public EntityModel<OrderView> updateOrder(
        @PathVariable UUID id,
        @Valid @RequestBody OrderUpdate input) {
    return EntityModel.of(orderService.update(id, input));
}
```

The corresponding template may contain:

```json
{
  "method": "put",
  "contentType": "application/json",
  "properties": [
    {
      "name": "shippingAddress",
      "required": true
    },
    {
      "name": "note",
      "required": false
    }
  ]
}
```

Properties are inferred from the input type declared for the affordance. Validation metadata can also contribute information:

- `@NotNull` can mark a property as `required: true`.
- `@Pattern` can supply `regex`.
- Constraints like `@Min`, `@Max`, and `@Size` can provide corresponding bounds.
- For templates using `PATCH`, Spring HATEOAS automatically treats properties as optional to match partial-update semantics.

This metadata helps clients build suitable forms, but it does not replace server-side validation. Endpoints must still validate actual payloads with Bean Validation and business rules.

## 7. Methods of GET Templates and Write Actions

HAL-FORMS does not only describe write actions. A template can use `GET` for queries or searches with parameters, while `POST`, `PUT`, `PATCH`, and `DELETE` typically describe state-changing actions.

For example, a collection link can carry a search affordance:

```java
Link collection = linkTo(methodOn(OrderController.class)
        .getOrders(null, null))
        .withSelfRel()
        .andAffordance(afford(methodOn(OrderController.class)
                .searchOrders(null, null)));
```

If `searchOrders` is mapped with `@GetMapping`, the search template will describe method `get`. Query parameters may be represented as template properties or query parameters depending on the signature and supplied metadata.

Importantly, clients should not infer the method solely from the link relation. The `search` relation indicates the link's purpose; the `method` attribute is what defines the HTTP method to use for the template.

## 8. Enabling HAL-FORMS and Content Negotiation

HAL-FORMS uses the media type:

```text
application/prs.hal-forms+json
```

The client requests this format with the header:

```http
GET /orders/42 HTTP/1.1
Accept: application/prs.hal-forms+json
```

In a Spring Boot application using the HATEOAS starter, auto-configuration usually registers the necessary hypermedia infrastructure. When configuring Spring manually, you can enable HAL-FORMS with:

```java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
public class HypermediaConfiguration {
}
```

The controller or endpoint must support the corresponding media type during content negotiation. If a client requests standard HAL via `application/hal+json`, do not expect the response to include HAL-FORMS templates as it would when requesting the proper media type.

## 9. Testing method in Templates

MockMvc tests should verify that the response has the right media type, template names, and HTTP methods. For example, with affordances explicitly named `update` and `partialUpdate`:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_FORMS_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_FORMS_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._templates.update.method").value("put"))
    .andExpect(jsonPath("$._templates.partialUpdate.method").value("patch"));
```

If the update mapping declares `consumes = "application/json"`, also assert:

```java
.andExpect(jsonPath("$._templates.update.contentType")
        .value("application/json"));
```

You should also test these cases:

1. Full-update template publishes `put`.
2. Partial-update template publishes `patch`.
3. Search template publishes `get` if the endpoint is mapped with GET.
4. Cancel template publishes the right method and target for the cancellation endpoint.
5. Changing a controller mapping updates the template's method accordingly.
6. HAL-FORMS is only returned when the client requests the appropriate media type.
7. The actual endpoint accepts the published method and processes the corresponding payload.

Response tests verify metadata; endpoint tests verify that the action can be executed. Both are needed to protect the contract.

## 10. Common Pitfalls

**Confusing the template method with the resource-fetching method.** A client may use GET to fetch the representation, and then use PUT to submit the update template. These are two distinct requests.

**Attaching an affordance to the wrong controller method.** The template will publish the wrong method or target. Reference the exact method with the matching mapping.

**Setting a method manually that the endpoint does not support.** Clients will send requests that get rejected. When using `Affordances.of(...).afford(HttpMethod...)`, test the actual method.

**Assuming method determines content type.** `method` and `contentType` are separate metadata attributes. Declare `consumes` or configure the input media type when needed.

**Failing to distinguish target from link href.** A template may submit to the same URI or a different URI. Having `method` alone is not enough to determine the destination when target differs from the original link.

**Using unstable template names.** Inferred names can depend on Java method names. If clients rely on template names to find actions, name them explicitly and test them.

**Checking only JSON without calling the endpoint.** A template's method may look right in JSON while the real mapping does not support it. Test actual requests as well.

## 11. Design Principles

- Use real controller mappings so Spring HATEOAS can infer the HTTP method whenever possible.
- Attach affordances to the link representing the relevant resource or collection.
- Name templates explicitly if clients need stable identifiers.
- Distinguish `method`, `target`, and `contentType`.
- Declare dedicated input DTOs containing only the fields clients are allowed to send.
- Use validation to supply property metadata and protect endpoints.
- Publish templates according to the resource's current state and permissions.
- Test method, target, content type, and actual execution endpoints.

## Conclusion

In HAL-FORMS, `method` specifies the HTTP method a client must use when submitting a template. Spring HATEOAS can infer this value from a controller mapping referenced via `afford(methodOn(...))`, or allow explicit declaration via `Affordances`. Distinguish method from href, target, and content type; keep template names stable; test serialized metadata; and confirm the endpoint actually supports the published method.

## References

- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server-side.affordances)
- [Spring HATEOAS Reference – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [Spring HATEOAS Affordances API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/Affordances.html)
