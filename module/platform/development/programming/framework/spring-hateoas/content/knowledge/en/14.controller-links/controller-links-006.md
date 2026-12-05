# Links for PATCH

In a REST API, **PATCH** is used to apply a partial modification to a resource. With Spring HATEOAS, the server can expose a link to the resource and describe the PATCH operation the client is allowed to perform. Creating a link pointing to a **@PatchMapping** method only provides the URI; for the client to know the method, content type, and input data, the API needs to publish an affordance using a hypermedia format that supports operation descriptions, such as HAL-FORMS.

An order detail response can provide a self link along with a PATCH affordance while the order is still in an editable state. The client reads this control to know where to send partial updates and in what format to send the data. When the state changes, the server can omit the PATCH affordance from subsequent responses.

In the SPRING_HATEOAS module, controller links are generated from controller mappings to avoid hardcoding URIs. This lesson focuses on creating links for PATCH, describing actions with affordances, choosing a media type for patch documents, and testing the contract.

After this lesson, you will be able to:

- Distinguish PATCH from PUT and plain URI links.
- Generate a URI to a @PatchMapping endpoint using linkTo and methodOn.
- Attach a PATCH affordance to a link using afford(...) and andAffordance(...).
- Understand why a basic HAL link does not describe the HTTP method and body schema.
- Expose PATCH operations via HAL-FORMS.
- Choose an appropriate patch document and handle the difference between omitted properties and properties with null values.
- Expose operations only when state and permissions allow, and test the responses.

## What Is PATCH Used For?

PUT typically represents replacing a resource's representation at the target URI. PATCH represents applying a set of changes to the current resource. PATCH is suitable when the client only needs to change a few properties without resending the entire resource.

For example, an order has the properties description, status, deliveryNote, and total. If the client only wants to update the delivery note, the PATCH request can contain just the changed portion:

~~~http
PATCH /orders/42 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/hal+json

{
  "deliveryNote": "Deliver at the reception desk"
}
~~~

The server applies the change and returns the new representation or an appropriate status. Properties not present in the patch document are handled according to the media type's semantics.

### PATCH and PUT

| Aspect | PUT | PATCH |
| --- | --- | --- |
| Common purpose | Replace the resource representation | Apply partial modifications |
| Request content | Usually sends the full representation per the contract | Sends a patch document or partial update data |
| Omitted properties | Handled per the API's replacement rules | Handled per the patch format's semantics |
| Idempotent | Defined as idempotent by HTTP | Not idempotent by default; can be designed to be idempotent |
| Media type | Usually the media type of the resource representation | Can be JSON Merge Patch, JSON Patch, or a custom format |

Do not use PATCH solely because the body is shorter. Clearly define the update semantics, especially how omitted properties, null values, arrays, and read-only fields are handled.

## Creating a Link to a PATCH Endpoint

Suppose a controller provides endpoints to read and update an order:

~~~java
@GetMapping("/{id}")
EntityModel<OrderResponse> one(@PathVariable Long id) {
    // ...
}

@PatchMapping("/{id}")
EntityModel<OrderResponse> patch(
        @PathVariable Long id,
        @RequestBody OrderPatchRequest request) {
    // ...
}
~~~

The two methods share the same URI path but have different HTTP methods. linkTo(methodOn(...)) can read the mapping and parameters from the PATCH method to build the URI:

~~~java
Link patchTarget = linkTo(methodOn(OrderController.class)
    .patch(id, null))
    .withRel("edit");
~~~

The link above points to the PATCH endpoint's URI and has the relation edit. However, the edit relation only describes the meaning of the link; it does not by itself state that the client must send PATCH, nor does it describe the body to send. When serialized as basic HAL JSON, the client usually only sees the relation and href.

Example of a plain HAL link:

~~~json
{
  "_links": {
    "edit": {
      "href": "/orders/42"
    }
  }
}
~~~

The client cannot reliably infer the method from the relation name edit. The same URI might support GET, PATCH, or DELETE. If the API wants to describe the PATCH operation directly in the response, add an affordance.

## Affordances Describing the PATCH Operation

An affordance is a description of an interaction capability attached to a link. It can specify the method, media type, and input properties of the operation. Spring HATEOAS lets you derive affordances from controller methods.

Commonly used components:

- afford(...) creates an affordance descriptor from a controller method.
- andAffordance(...) attaches an affordance to an existing Link.
- methodOn(...) captures the method and required arguments so Spring HATEOAS can infer the mapping and input information.

Example attaching a PATCH affordance to a self link:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderResponse> toModel(OrderResponse order) {
    Link self = linkTo(methodOn(OrderController.class)
        .one(order.id()))
        .withSelfRel()
        .andAffordance(afford(methodOn(OrderController.class)
            .patch(order.id(), null)));

    return EntityModel.of(order, self);
}
~~~

The self link still points to the current resource. The attached affordance additionally describes the PATCH operation available on that URI. null in the simulated call is a placeholder for the request body; methodOn does not call the endpoint or send a real body.

You can attach multiple affordances to the same link if the resource supports multiple operations:

~~~java
Link self = linkTo(methodOn(OrderController.class).one(order.id()))
    .withSelfRel()
    .andAffordance(afford(methodOn(OrderController.class)
        .patch(order.id(), null)))
    .andAffordance(afford(methodOn(OrderController.class)
        .delete(order.id())));
~~~

In this example, the same URI can have both PATCH and DELETE affordances. Each affordance is inferred from the corresponding method mapping and signature. Only add affordances that are actually available in the current context.

## Declaring a PATCH Endpoint in a Controller

A controller can use a dedicated DTO to define a custom patch document. The following example illustrates a partial update contract according to application rules:

~~~java
public record OrderPatchRequest(
    String description,
    String deliveryNote
) {}
~~~

Controller:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> one(@PathVariable Long id) {
        OrderResponse order = orderService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return toModel(order);
    }

    @PatchMapping(path = "/{id}", consumes = MediaType.APPLICATION_JSON_VALUE)
    EntityModel<OrderResponse> patch(
            @PathVariable Long id,
            @RequestBody OrderPatchRequest request) {
        OrderResponse updated = orderService.patch(id, request);
        return toModel(updated);
    }
}
~~~

This example assumes OrderService.patch performs business validation and returns the updated DTO. Here the API uses application/json for an application-specific patch document. The contract must clearly specify which fields may be modified and how omitted or null values are interpreted.

A standard Java DTO might not distinguish an omitted property from a property explicitly sent as null: both can deserialize to null. If the API needs to distinguish "unchanged" from "clear value", use a data type that tracks property presence or choose a standard patch format with clear semantics.

### JSON Merge Patch

JSON Merge Patch is defined by RFC 7396 and uses the application/merge-patch+json media type. Key rules:

- Properties absent from the patch document retain their current values.
- Properties with a null value request removal of the corresponding property per merge patch semantics.
- Nested objects are merged recursively.
- Arrays are replaced as a single value; merge patch does not update individual array elements by index.

Endpoint declaration:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

@PatchMapping(
    path = "/{id}",
    consumes = "application/merge-patch+json")
EntityModel<OrderResponse> mergePatch(
        @PathVariable Long id,
        @RequestBody JsonNode patchDocument) {
    OrderResponse updated = orderService.applyMergePatch(id, patchDocument);
    return toModel(updated);
}
~~~

JsonNode allows the service to inspect which properties are present in the patch document and apply the appropriate semantics. The service must validate editable fields, data types, limits, and business rules. Never apply arbitrary JSON patches directly to a JPA entity.

### JSON Patch

JSON Patch is defined by RFC 6902 and uses the application/json-patch+json media type. The body is an array of operations such as add, remove, replace, move, copy, and test.

Example:

~~~http
PATCH /orders/42
Content-Type: application/json-patch+json

[
  { "op": "replace", "path": "/deliveryNote", "value": "Deliver at the reception desk" }
]
~~~

JSON Patch allows specifying exact paths and operations on the document. The server must validate allowed paths, data types, and field-level edit permissions. Do not allow clients to modify sensitive fields such as total, ownerId, or status unless the business workflow permits it.

## Exposing PATCH with HAL-FORMS

Basic HAL JSON describes links via _links, but lacks a standard structure to fully describe the PATCH method and request fields. If clients need to discover operations and input forms, you can use HAL-FORMS (application/prs.hal-forms+json).

When a controller attaches a PATCH affordance to a link, Spring HATEOAS can render the operation information as a HAL-FORMS template. An illustrative response might look like:

~~~json
{
  "id": 42,
  "description": "Mechanical keyboard",
  "status": "DRAFT",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "default": {
      "method": "PATCH",
      "contentType": "application/json",
      "properties": [
        {
          "name": "description",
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
~~~

This is an illustrative structure showing the meaning of affordances; actual template names, titles, and property metadata depend on the relation, controller signature, configuration, and Spring HATEOAS version. Inspect the serialized response from your application rather than assuming every DTO property is automatically described identically.

The client can read the PATCH method, contentType, and properties to build a request. After receiving the template, the client sends the request to the linked URI using the described method and media type.

To request HAL-FORMS, the client sends:

~~~http
GET /orders/42 HTTP/1.1
Accept: application/prs.hal-forms+json
~~~

If the client only requests application/hal+json, the basic HAL response may contain only links and not represent affordances as forms. Thus, the two media types serve two different contract levels:

| Media type | Primary Content |
| --- | --- |
| application/hal+json | Resource, _links, and _embedded |
| application/prs.hal-forms+json | HAL plus templates describing operations and input data |

## Exposing PATCH Based on Business State

Not every order can be edited. For example, an order in DRAFT status may allow changing the description and delivery note; a SHIPPED order may no longer permit these changes.

You can add affordances conditionally:

~~~java
EntityModel<OrderResponse> toModel(OrderResponse order) {
    Link self = linkTo(methodOn(OrderController.class)
        .one(order.id()))
        .withSelfRel();

    if (order.status() == OrderStatus.DRAFT) {
        self = self.andAffordance(afford(methodOn(OrderController.class)
            .patch(order.id(), null)));
    }

    return EntityModel.of(order, self);
}
~~~

Conditions can be based on:

- The current state of the resource.
- Permissions of the authenticated user.
- Tenant rules or ownership scope.
- Business deadlines or approval conditions.
- Client capabilities if the API has an appropriate negotiation mechanism.

Omitting the affordance prevents clients from displaying unavailable actions. However, affordances are not a security mechanism. A client can hold onto an old response or send requests directly to the endpoint; the server must re-verify permissions and state in the service when handling PATCH.

## Updating the Response and Links After PATCH

After a successful PATCH, the server can return:

- 200 OK with the new representation, including links and affordances matching the new state.
- 204 No Content if the contract does not require returning a representation.

If returning a representation, rebuild links from the post-update data. For example, when an order transitions from DRAFT to a non-editable state, the PATCH affordance may disappear from the new response.

Do not return stale affordances just because they existed before the request. Links and affordances must reflect the current state at response creation time.

## Controlling Concurrent Updates with ETag

A client might read a resource, wait some time, and then send a PATCH while another user has already updated the same resource. ETag and the If-Match precondition help prevent overwriting newer changes.

Example:

~~~http
GET /orders/42
~~~

Response:

~~~http
HTTP/1.1 200 OK
ETag: "order-42-v7"
Content-Type: application/hal+json
~~~

Client sends PATCH with the ETag it read:

~~~http
PATCH /orders/42
If-Match: "order-42-v7"
Content-Type: application/merge-patch+json

{
  "deliveryNote": "Deliver at the reception desk"
}
~~~

If the resource version has changed, the server can return 412 Precondition Failed. ETag does not replace business validation, but it helps detect updates based on stale versions.

## Testing PATCH Links and Affordances

Tests should verify the exposed URI, method, and media type. With HAL JSON, you can assert on the self link. With HAL-FORMS, verify that the template has method PATCH and the appropriate input properties.

Example verifying a HAL-FORMS response with Spring MVC Test:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPatchAffordanceTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void draftOrderAdvertisesPatchTemplate() throws Exception {
        mockMvc.perform(get("/orders/{id}", 42)
                .accept("application/prs.hal-forms+json"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                "application/prs.hal-forms+json"))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._templates.default.method").value("PATCH"));
    }
}
~~~

The test assumes order 42 is in DRAFT status, the controller exposes the affordance on the self link, and the template is named default. If relation configuration produces a different template name, the JSONPath must match the actual response.

Testing the PATCH request:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;

@Test
void patchUpdatesAllowedFields() throws Exception {
    mockMvc.perform(patch("/orders/{id}", 42)
            .contentType("application/json")
            .content("{\"deliveryNote\":\"Deliver at the reception desk\"}"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.deliveryNote")
            .value("Deliver at the reception desk"));
}
~~~

In a full test, import patch from MockMvcRequestBuilders and prepare the order test data. If the endpoint uses JSON Merge Patch, change contentType to application/merge-patch+json and test null semantics, omitted properties, and arrays.

Cases to test:

1. An editable resource exposes the PATCH affordance.
2. A non-editable resource does not expose the PATCH affordance.
3. HAL-FORMS describes the correct method and content type.
4. The URI in the link points to the appropriate PATCH endpoint.
5. A valid PATCH updates only the permitted fields.
6. A PATCH with wrong data types or validation violations returns an appropriate client error.
7. Unauthorized users are rejected even when calling the endpoint directly.
8. A stale ETag with If-Match returns the appropriate precondition error.
9. The post-PATCH response reflects the new state and affordances.

## Common Mistakes

**Assuming a link to @PatchMapping automatically tells the client to use PATCH.** A basic HAL link only provides a relation and URI. Affordances with a supporting media type are needed if clients need to know the method and body.

**Treating the edit relation as if it were an HTTP method.** A relation describes the link's purpose. The PATCH method must be described separately in an affordance or media type contract.

**Confusing PATCH with PUT.** PATCH applies partial changes per a patch format; PUT typically replaces the resource representation per the contract.

**Not defining semantics for null and omitted properties.** Both states can deserialize to the same value in a simple DTO. Choose a patch format and data types that express the needed semantics clearly.

**Allowing clients to modify every property on an entity.** Only expose and accept editable fields. IDs, owners, totals, or status may require dedicated business operations.

**Treating affordances as access permissions.** Affordances only describe actions advertised at response time. The server must re-check permissions and conditions when a request arrives.

**Failing to update links after PATCH.** The new representation must reflect the new state, including removing affordances that are no longer available.

**Ignoring concurrent updates.** Use ETag and If-Match when clients need to protect updates against stale resource versions.

## Conclusion

Links to PATCH endpoints are built from controller mappings using linkTo and methodOn, yet a regular HAL link only provides a URI and relation. To clearly describe partial operations, Spring HATEOAS allows attaching affordances with afford(...) and andAffordance(...). HAL-FORMS can render the PATCH method, media type, and input properties so clients can discover how to perform the operation.

Define patch documents clearly, expose affordances based on current state and permissions, re-verify conditions on the server, and generate fresh responses after updates. Test URIs, methods, media types, validation, and post-PATCH links so the hypermedia contract supports safe client interactions.
