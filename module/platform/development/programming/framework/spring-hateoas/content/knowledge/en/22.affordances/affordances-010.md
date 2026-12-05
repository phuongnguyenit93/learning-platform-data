# Rendering Affordances for Clients

In a hypermedia-enabled REST API, a link tells the client which URI it can navigate to. **Affordances** add information about actions a resource can support, such as updating, canceling, or deleting; this information can include the HTTP method and input data descriptions. Thanks to affordances, clients can build user interfaces based on the capabilities advertised by the server instead of hardcoding every action per endpoint.

Spring HATEOAS allows attaching affordances to a `Link` using `afford(...)` and `andAffordance(...)`. For clients to receive structured operation descriptions, the application needs to use a media type that supports affordances, such as HAL-FORMS (`application/prs.hal-forms+json`). The client reads the link to locate the resource, reads the affordance/template to learn the operation and required input data, and then sends the request according to the published contract.

## 1. What Is an Affordance?

A basic hypermedia link typically has a URI `href` and a relation `rel`. For example, the `self` relation points to the order itself:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-101"
    }
  }
}
```

The link gives the resource's address. However, a basic HAL link alone does not fully describe which HTTP method the client needs to send, which fields the body contains, or which values are required when updating the order.

An affordance describes an operation attached to that resource or link. For example, the same order resource might support:

- `PUT` to update the order note.
- `DELETE` to delete the order if its state permits.
- `POST` to an action endpoint to cancel the order.

An affordance can provide information about the HTTP method, request media type, and input properties. The exact set of metadata depends on the media type and the configured affordance model factory. Clients can use that metadata to display appropriate forms or action buttons.

## 2. Links and Affordances Have Different Roles

| Component | Question Answered | Example |
| --- | --- | --- |
| Link `self` | Where is this resource? | `/orders/ORD-101` |
| Link `items` | Where is the order line collection? | `/orders/ORD-101/items` |
| Affordance `update` | How can this resource be updated? | `PUT` with update payload |
| Affordance `delete` | How can this resource be deleted? | `DELETE` with no body |

A link is a mechanism for navigating to a resource or endpoint. An affordance describes an interaction that can be performed through a link. One link can carry multiple affordances; for example, an order's self link can attach both update and delete operations.

An affordance does not execute the action itself, does not send requests on the client's behalf, and does not grant access permissions. It is metadata advertised by the server so clients understand available interaction capabilities at the time the response is produced.

## 3. Declaring Operations on the Controller

Suppose an order management API has read, update, and delete endpoints:

```java
import java.util.UUID;

import jakarta.validation.Valid;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    OrderRepresentation one(@PathVariable("id") UUID id) {
        return orderService.getRepresentation(id);
    }

    @PutMapping("/{id}")
    ResponseEntity<Void> update(
            @PathVariable("id") UUID id,
            @Valid @RequestBody UpdateOrderRequest request) {
        orderService.update(id, request);
        return ResponseEntity.noContent().build();
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(@PathVariable("id") UUID id) {
        orderService.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

`UpdateOrderRequest` is the payload type the client sends when updating:

```java
public record UpdateOrderRequest(String note) {
}
```

The representation returned from the handler can be a dedicated DTO:

```java
import java.util.UUID;

public record OrderRepresentation(UUID id, String status) {

    static OrderRepresentation from(Order order) {
        return new OrderRepresentation(order.getId(), order.getStatus().name());
    }
}
```

The controller mappings tell Spring HATEOAS the URI, HTTP method, and handler signature. When creating an affordance, the application references the actual handler so metadata is inferred from the mapping instead of manually re-describing endpoints with strings.

## 4. Attaching Affordances to a Link with Spring HATEOAS

You can attach affordances for the update and delete operations to the order's self link:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> toModel(Order order) {
    Link self = linkTo(methodOn(OrderController.class)
            .one(order.getId()))
            .withSelfRel()
            .andAffordance(afford(methodOn(OrderController.class)
                    .update(order.getId(), null)))
            .andAffordance(afford(methodOn(OrderController.class)
                    .delete(order.getId())));

    return EntityModel.of(OrderRepresentation.from(order), self);
}
```

`methodOn(...)` creates a proxy describing the handler invocation so Spring HATEOAS can read the mapping. It does not call the service and does not execute the update or delete operation. The `null` argument in the `update(...)` call is only used to reference the handler signature and request body type; it is not a payload sent while building the link.

`afford(...)` creates an operation description from the referenced handler. `andAffordance(...)` attaches that description to the existing link. As a result, a single self link can carry multiple operations, in this example `PUT` and `DELETE`.

If only a navigation link is needed without operation metadata, you can create a separate link with a relation like `update` or `delete`. However, a plain custom relation does not automatically describe the method and input schema the way an affordance does.

## 5. Advertising Affordances Only When Actions Are Available

Whether an action can be performed often depends on the resource state and the current user. For example, a `DRAFT` order can be updated or deleted, while a shipped order no longer supports those operations.

The assembler can add affordances conditionally:

```java
EntityModel<OrderRepresentation> toModel(Order order) {
    Link self = linkTo(methodOn(OrderController.class)
            .one(order.getId())).withSelfRel();

    if (order.canBeUpdated()) {
        self = self.andAffordance(afford(methodOn(OrderController.class)
                .update(order.getId(), null)));
    }

    if (order.canBeDeleted()) {
        self = self.andAffordance(afford(methodOn(OrderController.class)
                .delete(order.getId())));
    }

    return EntityModel.of(OrderRepresentation.from(order), self);
}
```

A client receiving the response can display actions matching the advertised affordances. If the server does not advertise the `delete` affordance, the UI can hide the delete button or mark the action as unavailable.

Conditions in the assembler should reflect business state and the caller's permissions when authentication information is available in the request context. However, omitting an affordance does not replace authorization. The server must re-check permissions, state, and business constraints when receiving requests because data may change after the response was sent.

## 6. Choosing a Media Type That Can Represent Affordances

An affordance is an operation model in Spring HATEOAS. How this model is serialized depends on the media type. Basic HAL (`application/hal+json`) focuses on links and embedded resources; ordinary HAL clients cannot rely on basic HAL structure to read the full HTTP method and form fields of an affordance.

HAL-FORMS (`application/prs.hal-forms+json`) adds a template structure for operations. A template can describe:

- Action name or title.
- HTTP method, such as `PUT`, `POST`, or `DELETE`.
- Payload content type if the operation has a body.
- Input properties, data types, labels, and required flags when metadata can be inferred.

Clients request HAL-FORMS using content negotiation:

```http
GET /orders/ORD-101 HTTP/1.1
Host: api.example.test
Accept: application/prs.hal-forms+json
```

The server needs the corresponding HAL-FORMS serializer/media type configuration. In Spring Boot, the HATEOAS starter usually provides auto-configuration for supported media types. With plain Spring configuration, HAL-FORMS support can be enabled:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL_FORMS)
class HypermediaConfiguration {
}
```

If a client requests `application/hal+json`, the response may contain only basic HAL link structures depending on configuration. Clients need to request and support the HAL-FORMS media type if they want to render affordances as form templates.

## 7. The HAL-FORMS Structure Read by Clients

An illustrative HAL-FORMS response might look like this:

```json
{
  "id": "ORD-101",
  "status": "DRAFT",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-101"
    }
  },
  "_templates": {
    "default": {
      "title": "Update order",
      "method": "PUT",
      "contentType": "application/json",
      "properties": [
        {
          "name": "note",
          "prompt": "Note",
          "required": false
        }
      ]
    },
    "delete": {
      "title": "Delete order",
      "method": "DELETE"
    }
  }
}
```

This is a conceptual example to illustrate how clients read templates; actual template names and fields are generated according to the affordance model factory and application configuration. Do not hardcode the names `default` or `delete` across every API if the actual contract uses different names.

The client reads `_links.self.href` to identify the resource, and then reads the templates in `_templates`. For the update template, the client can render a form for the `note` property, use the `PUT` HTTP method, and send the payload according to `contentType`. For the delete template, the client can display a confirmation action and send `DELETE` to the target determined by the template/link per HAL-FORMS conventions.

Templates are not pre-embedded HTML forms. They are structured metadata for the client to build a UI suited to its capabilities. A web application can render a textbox, dropdown, or button; a mobile application can use the same metadata to render native UI controls.

## 8. How Should Clients Render Affordances?

Clients should process the response in two steps:

1. Read `_links` to identify the resource and navigation URIs.
2. Read the affordances/templates provided by the media type to determine the operation, HTTP method, content type, and input properties.

A client can apply rendering rules such as:

| Metadata | Suggested rendering |
| --- | --- |
| Template with `method: PUT` and property `note` | Display a note-editing form and save button |
| Template with `method: DELETE` | Display a delete button, usually with a confirmation step |
| Property with `required: true` | Mark the field as required and validate before submitting |
| Property with described type or options | Choose an appropriate control such as input, checkbox, or select |
| No affordance for an action | Do not display that action as currently available |

Clients should not infer operations solely from URI names or the presence of a `self` link. If an API emits only basic HAL without affordances, the client may need to rely on a separately known contract. To achieve client-driven behavior, advertise affordances through a media type that the client supports.

## 9. Sending Requests from Affordances

After the user enters data, the client sends a request with the method and content type described by the template. Illustrative example for the update operation:

```http
PUT /orders/ORD-101 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/prs.hal-forms+json

{
  "note": "Deliver after 5 PM"
}
```

For the delete operation:

```http
DELETE /orders/ORD-101 HTTP/1.1
Host: api.example.test
Accept: application/prs.hal-forms+json
```

The client should use the target and method from the template/affordance advertised by the server. Do not construct URLs from IDs or concatenate paths using internal conventions if the response already provides target links.

After sending the request, the client should read the new response to update the UI state and discover subsequent affordances. For example, after a successful update, an order may transition from `DRAFT` to `SUBMITTED`; the new response can omit the update affordance and advertise a tracking affordance.

## 10. Validation and Input Data

Affordances can help clients understand input properties and certain metadata such as data types or required fields, depending on what the model factory and media type can express. However, metadata rendered on the client only assists user experience.

The server must still validate the request body using validation and business rules. Example:

```java
import jakarta.validation.constraints.Size;

public record UpdateOrderRequest(
        @Size(max = 500) String note) {
}
```

The handler can trigger validation:

```java
@PutMapping("/{id}")
ResponseEntity<Void> update(
        @PathVariable UUID id,
        @Valid @RequestBody UpdateOrderRequest request) {
    orderService.update(id, request);
    return ResponseEntity.noContent().build();
}
```

Clients can use metadata to limit input length before submitting, yet the server must re-validate because requests can come from other clients or be modified manually. Affordances do not replace Bean Validation, permission checks, or domain rules.

## 11. Affordances and Security

Advertising affordances should align with resource state and caller permissions. For example, only users with order-management permissions receive update or delete affordances. This helps clients display only actions that can be executed in the current context.

However, never treat affordances as a security boundary:

- A client can cache an old response and use an affordance after permissions have changed.
- Users can manually send requests to URIs they already know.
- Resource state can change between when the server generates the affordance and when the request arrives.
- A client can bypass the UI and call the endpoint directly.

Therefore, the endpoint must authenticate, authorize, check state, and validate data on every request. When conditions are no longer met, the server returns the status code defined by the contract, such as `403 Forbidden`, `404 Not Found`, `409 Conflict`, or the corresponding validation error.

## 12. Testing Affordances in Responses

Tests should verify that the controller attaches the right affordances and that the response is serialized according to the media type requested by the client. With Spring MVC and `MockMvc`, you can test HAL-FORMS:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;
import java.util.UUID;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAffordanceTest {

    @Autowired
    MockMvc mockMvc;

    private final UUID draftOrderId = UUID.fromString(
            "a6a1f2b4-1f0d-4a7c-8e12-123456789abc");

    @Test
    void exposesUpdateTemplateForDraftOrder() throws Exception {
        mockMvc.perform(get("/orders/{id}", draftOrderId)
                        .accept(MediaTypes.HAL_FORMS_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._templates.default.method")
                        .value("PUT"));
    }
}
```

`draftOrderId` is a test fixture or test data that needs to be prepared. The actual template name depends on configuration; if the application uses a name other than `default`, adjust the JSONPath to match the agreed response. You can also assert `contentType` and the properties inside the template.

Include state-comparison tests:

- A `DRAFT` order has the update affordance if business rules allow it.
- A shipped order does not have update or delete affordances.
- A user without sufficient permissions does not receive restricted affordances, if the API is designed around caller permissions.
- Actual requests are still rejected if permissions or state change after the response was created.
- Clients requesting basic HAL receive the defined HAL representation; clients requesting HAL-FORMS receive affordance templates.
- Templates accurately describe the HTTP method and input content type.

## 13. Common Mistakes

**Thinking an affordance is another link:** an affordance describes an operation attached to a link; it can add the method and input data.

**Using only basic HAL while expecting clients to read forms:** basic HAL links do not necessarily serialize full affordances. Use a supporting media type such as HAL-FORMS.

**Hardcoding UIs to endpoints:** clients lose adaptability when the server changes capabilities. Read the templates and metadata advertised by the server.

**Assuming affordances send requests automatically:** affordances only describe. The client still has to build and send the HTTP request.

**Treating affordances as access permissions:** metadata does not protect endpoints. The server must check permissions and state when receiving requests.

**Not refreshing the representation after an operation:** affordances can change with state. Clients should read the new response after a successful action.

**Trusting validation metadata from the client:** clients can ignore or alter forms. The server must validate payloads with validation and business rules.

## 14. Implementation Checklist

- Identify the actions supported by the resource in each state.
- Declare handlers with explicit mappings and request bodies.
- Build links to resources using `linkTo(...)` and `methodOn(...)`.
- Attach operations using `afford(...)` and `andAffordance(...)`.
- Advertise affordances only when appropriate for the current state and permissions.
- Choose a media type supporting affordances, such as HAL-FORMS.
- Configure content negotiation so clients request the appropriate media type.
- Have clients read `_links` for navigation and `_templates` to construct operations.
- Use the method, content type, and input properties from the template when sending requests.
- Refresh the representation after an operation completes.
- Test affordances across states, permissions, methods, and payloads.
- Always authenticate, authorize, and check state on the server when receiving requests.

Affordances help an API describe interaction capabilities alongside resources. When Spring HATEOAS attaches affordances to links and serializes them via HAL-FORMS, clients can discover operations, render appropriate UIs, and send requests according to server-advertised metadata. The server retains final authority by validating data, access permissions, and business state at execution time.
