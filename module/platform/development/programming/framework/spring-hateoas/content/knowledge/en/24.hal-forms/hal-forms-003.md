# `_templates`

In HAL-FORMS, `_templates` is the metadata section that describes the actions a client can perform on a resource. Each template provides an action name, HTTP method, request media type, and the list of properties the client needs to send. As a result, a client can build a form or interactive UI based on the hypermedia response instead of hardcoding every endpoint and request structure.

Spring HATEOAS can generate templates from affordances attached to links. When a controller publishes an affordance for updating or cancelling an order, the HAL-FORMS serializer converts that metadata into entries inside `_templates`. The client reads the template, collects input values, and submits a request to the target with the published method and content type.

## Where Does `_templates` Appear in HAL-FORMS?

HAL-FORMS uses the `application/prs.hal-forms+json` media type. A representation can include resource data, `_links` for navigation, and `_templates` to describe actions that accept input:

```json
{
  "id": "o-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    }
  },
  "_templates": {
    "default": {
      "title": "Update order",
      "method": "PUT",
      "contentType": "application/json",
      "target": "https://shop.example/api/orders/o-42",
      "properties": [
        {
          "name": "note",
          "prompt": "Note",
          "type": "text",
          "required": false
        },
        {
          "name": "deliveryDate",
          "prompt": "Estimated delivery date",
          "type": "date",
          "required": true
        }
      ]
    },
    "cancel": {
      "title": "Cancel order",
      "method": "POST",
      "contentType": "application/json",
      "target": "https://shop.example/api/orders/o-42/cancellation",
      "properties": [
        {
          "name": "reason",
          "prompt": "Cancellation reason",
          "type": "text",
          "required": true,
          "maxLength": 250
        }
      ]
    }
  }
}
```

`_templates` is an object mapping template names to template definitions. In this example:

- `default` is the resource's default template name, describing how to update the order.
- `cancel` is a named template for the cancellation action.
- `method` indicates the HTTP method the client uses when submitting.
- `contentType` indicates the media type of the request body.
- `target` specifies the URI that receives the request; if not published explicitly, the target defaults to the resource's URI according to HAL-FORMS rules.
- `properties` describes the input fields the client can collect.

`_templates` is not a rendered HTML form. It is structured metadata so the client can build a UI suited to its platform: web, mobile, desktop, or an automated HTTP client.

## Distinguishing `_links` and `_templates`

These two sections complement each other but serve different roles:

| Component | Purpose | Example |
| --- | --- | --- |
| `_links` | Publishes URIs and relations for the client to navigate to resources. | `self`, `customer`, `items` |
| `_templates` | Publishes how to perform an action, including method, target, content type, and input properties. | `default`, `cancel` |

A `self` link tells the client the order's URI. A `default` template can tell the client to send a `PUT` to that URI with a body containing `note` and `deliveryDate`. Links tell the client where it can navigate; templates tell the client how it can submit an action.

Not every link needs a template. A link to a read-only resource may have no input actions. Conversely, a template is normally tied to a specific resource and target so the client knows where the action applies. A relation in `_links` does not automatically generate a template if the server does not publish a corresponding affordance.

## Key Fields of a Template

A template can contain the following metadata:

| Field | Meaning | Example |
| --- | --- | --- |
| `title` | Label describing the action for UI display. | `Update order` |
| `method` | HTTP method used when sending the request. | `PUT`, `POST`, `PATCH`, `DELETE` |
| `contentType` | Media type of the request body. | `application/json` |
| `target` | Target URI of the action when published. | `/api/orders/o-42` |
| `properties` | List of input fields and their metadata. | `status`, `note` |

A template name is a key in `_templates`, such as `default`, `cancel`, or `approve`. `default` carries a conventional meaning so a client can pick the default template; other names allow a resource to publish multiple actions. Names should be stable and meaningful, because clients may use them to select the right interaction flow.

`method` and `contentType` help the client construct a request matching the endpoint. `target` allows a template to specify the receiving URI explicitly; clients should not infer the endpoint from the template name. When `target` is absent, the client applies HAL-FORMS default rules and the resource context rather than concatenating URLs manually.

## Properties Describing Input

Each element in `properties` describes a field the client can display or submit. A property can have:

- `name`: the property name in the request payload.
- `prompt`: a UI hint label.
- `type`: an appropriate input type such as `text`, `number`, `date`, `email`, `checkbox`, or `select`.
- `required`: indicates whether the field is required according to the template metadata.
- `readOnly`: indicates that the field is display-only and should not be edited by the user.
- `value`: a default or current published value.
- `min`, `max`, `minLength`, `maxLength`, `regex`: suggested input constraints.
- `options`: a set of choices for input types like select or radio.

Example property for updating an order status:

```json
{
  "name": "status",
  "prompt": "Order status",
  "type": "select",
  "required": true,
  "value": "PENDING",
  "options": {
    "inline": false,
    "link": {
      "href": "https://shop.example/api/order-status-options"
    },
    "promptField": "label",
    "valueField": "code"
  }
}
```

For choice fields, `options` can describe an inline list or point to an options source for the client to fetch; fields such as `promptField` and `valueField` help map display labels and submitted values. The options structure must match the HAL-FORMS conventions supported by the client. Property metadata helps the client build appropriate inputs without knowing the entire schema ahead of time. However, it only describes the UI and published constraints. The server must still validate incoming requests, check permissions, and enforce business rules upon receiving data.

## Multiple Templates on the Same Resource

A resource can publish multiple templates for different actions. For example, an order in the `PENDING` state may allow updating notes and cancelling the order. Both templates live under `_templates` with their own names, methods, targets, and properties.

```json
{
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    }
  },
  "_templates": {
    "default": {
      "title": "Update order",
      "method": "PATCH",
      "contentType": "application/json",
      "properties": [
        { "name": "note", "prompt": "Note", "type": "text" }
      ]
    },
    "cancel": {
      "title": "Cancel order",
      "method": "POST",
      "contentType": "application/json",
      "target": "https://shop.example/api/orders/o-42/cancellation",
      "properties": [
        {
          "name": "reason",
          "prompt": "Reason",
          "type": "text",
          "required": true
        }
      ]
    }
  }
}
```

The client can render buttons for "Update order" and "Cancel order". When the user chooses an action, the client reads the corresponding template to determine what request to send. The server should only publish a template when the action is valid for the current resource state and current user.

## Publishing Templates from Spring HATEOAS Affordances

Spring HATEOAS generates HAL-FORMS templates from affordances attached to links. An affordance describes an action that can be performed on a resource, including controller mapping and input/output metadata. The HAL-FORMS converter transforms affordances into `_templates` when a controller returns a representation using the HAL-FORMS media type.

Example input DTOs for the two actions:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateOrderRequest(
        @Size(max = 250) String note
) {
}

public record CancelOrderRequest(
        @NotBlank @Size(max = 250) String reason
) {
}
```

The controller defines the corresponding endpoints:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final OrderAssembler assembler;

    OrderController(OrderService service, OrderAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_FORMS_JSON_VALUE)
    EntityModel<OrderDto> one(@PathVariable UUID id) {
        return assembler.toModel(service.findById(id));
    }

    @PutMapping(value = "/{id}", consumes = "application/json")
    ResponseEntity<Void> update(
            @PathVariable UUID id,
            @Valid @RequestBody UpdateOrderRequest input) {
        service.update(id, input);
        return ResponseEntity.noContent().build();
    }

    @PostMapping(value = "/{id}/cancellation", consumes = "application/json")
    ResponseEntity<Void> cancel(
            @PathVariable UUID id,
            @Valid @RequestBody CancelOrderRequest input) {
        service.cancel(id, input.reason());
        return ResponseEntity.noContent().build();
    }
}
```

The assembler attaches affordances to the self link:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Affordances;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;

@Component
class OrderAssembler {

    EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(order.getId(), order.getStatus().name());

        Link self = linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel();

        Link affordanceLink = Affordances.of(self)
                .afford(afford(methodOn(OrderController.class)
                        .update(order.getId(), null))
                        .withInput(UpdateOrderRequest.class)
                        .withName("default"))
                .andAfford(afford(methodOn(OrderController.class)
                        .cancel(order.getId(), null))
                        .withInput(CancelOrderRequest.class)
                        .withName("cancel"))
                .toLink();

        return EntityModel.of(dto, affordanceLink);
    }
}
```

In this example, `Affordances.of(self)` starts from the order's self link. `afford(...)` describes the update endpoint; `withInput(UpdateOrderRequest.class)` supplies the input type so Spring HATEOAS generates property metadata; `withName("default")` sets the template name. `andAfford(...)` adds the cancel template with its own input. `toLink()` returns a link with the attached affordances.

`methodOn(...)` only describes the method mapping to build the URI and metadata; it does not invoke the update or cancel endpoints. When serializing the representation as HAL-FORMS, the affordances are converted into `_templates`. The `Order`, `OrderDto`, `OrderService`, and `OrderAssembler` types are application components; define them according to your actual domain.

## Creating Default and Named Templates

`withName("default")` sets the default template name. An additional template can use a name like `cancel`, `approve`, or `ship`. This name becomes the key in `_templates` and helps the client choose the right action.

```java
Affordances.of(self)
        .afford(afford(methodOn(OrderController.class)
                .update(orderId, null))
                .withInput(UpdateOrderRequest.class)
                .withName("default"))
        .andAfford(afford(methodOn(OrderController.class)
                .cancel(orderId, null))
                .withInput(CancelOrderRequest.class)
                .withName("cancel"))
        .toLink();
```

If there is only a single affordance and no custom name is given, Spring HATEOAS may apply the builder/serializer's default rules. For contracts where the client needs to pick a template explicitly, assign an explicit name and inspect the actual JSON to confirm the expected key is published.

Do not reuse the same name for actions with different semantics. Also avoid letting clients infer behavior from Java method names; template names are part of the hypermedia contract and should remain stable across refactorings.

## Where Does Template Metadata Come From?

Spring HATEOAS can extract input information from the DTO type passed to `withInput(...)`. The DTO's fields along with validation metadata can be used to describe properties in HAL-FORMS. For example:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record UpdateDeliveryRequest(
        @NotBlank @Size(max = 100) String address,
        @Min(1) @Max(10) int deliveryWindow
) {
}
```

Validation annotations can supply constraints for Spring HATEOAS to expose in property metadata if the corresponding metadata configuration is enabled. Depending on the version and setup, you may need `HalFormsConfiguration` or custom property metadata to adjust prompt, type, options, and validation interpretation.

Do not assume that adding `@NotBlank` guarantees the client receives every piece of metadata you expect. Check the actual HAL-FORMS response. Server-side validation must still run on the endpoint; clients can ignore metadata or send invalid requests.

## Templates and Resource State

Not every action is available in every state. For instance, an order in `PENDING` might allow `default` and `cancel`; a `SHIPPED` order might no longer include the cancel template. The assembler or application layer must decide which affordances are attached to the current resource.

```java
var affordances = Affordances.of(self)
        .afford(afford(methodOn(OrderController.class)
                .update(orderId, null))
                .withInput(UpdateOrderRequest.class)
                .withName("default"));

if (order.canBeCancelled()) {
    affordances = affordances.andAfford(
            afford(methodOn(OrderController.class)
                    .cancel(orderId, null))
                    .withInput(CancelOrderRequest.class)
                    .withName("cancel"));
}

Link link = affordances.toLink();
```

This example illustrates conditional template creation; keep the exact builder types consistent with the Spring HATEOAS version you are using. Business conditions should be evaluated by the domain/service or a policy collaborator, avoiding database queries inside the assembler.

Hiding a template does not replace security. The `cancel` endpoint must still perform authentication, authorization, and state checks when receiving a request. A client can send a request manually even if the template did not appear in an earlier response.

## How Clients Consume `_templates`

The client does not need to know the cancel endpoint or input structure in advance. The general workflow is:

1. Send a GET request asking for `application/prs.hal-forms+json`.
2. Read `_templates` in the response.
3. Choose a template by name or by the action displayed to the user.
4. Build inputs from `properties`, using `prompt`, `type`, `required`, `options`, and constraints to assist data entry.
5. Send the request to `target` using the template's HTTP method and `contentType`.
6. Read the new response to update the resource and current templates/links.

For example, a client selecting the `cancel` template can send:

```http
POST /api/orders/o-42/cancellation HTTP/1.1
Content-Type: application/json
Accept: application/prs.hal-forms+json

{
  "reason": "Customer requested cancellation"
}
```

The client obtains target, method, and content type from the template; the body is built from the property named `reason`. If the server returns a validation error, the client should display the corresponding error and let the user correct the input. After a successful action, the client should read the new representation to receive templates and links matching the updated state.

## Content Negotiation for HAL-FORMS

Spring HATEOAS provides the constants `MediaTypes.HAL_FORMS_JSON` and `MediaTypes.HAL_FORMS_JSON_VALUE` for the `application/prs.hal-forms+json` media type:

```java
import org.springframework.hateoas.MediaTypes;

@GetMapping(value = "/{id}", produces = MediaTypes.HAL_FORMS_JSON_VALUE)
EntityModel<OrderDto> one(@PathVariable UUID id) {
    return assembler.toModel(service.findById(id));
}
```

The client should send:

```http
Accept: application/prs.hal-forms+json
```

The server must return a `Content-Type` compatible with this media type so the client knows the response includes `_templates`. With Spring Boot, add the HATEOAS starter and configure hypermedia appropriately. If enabling support manually, you can select `HypermediaType.HAL_FORMS` in `@EnableHypermediaSupport`; avoid duplicate registration when auto-configuration already handles it.

HAL-FORMS differs from standard HAL JSON in its media type and template metadata. If a client only requests `application/hal+json`, the server should not silently return a HAL-FORMS document as though the two formats were identical. Declare `produces` and test negotiation against your contract.

## Testing `_templates` with MockMvc

Testing the response protects the template names, methods, targets, and property metadata that clients rely on:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHalFormsTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publishesDefaultAndCancelTemplates() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-42")
                        .accept(MediaTypes.HAL_FORMS_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
                .andExpect(jsonPath("$._templates.default.method").value("PUT"))
                .andExpect(jsonPath("$._templates.default.contentType")
                        .value("application/json"))
                .andExpect(jsonPath("$._templates.default.properties[0].name")
                        .value("note"))
                .andExpect(jsonPath("$._templates.cancel.method").value("POST"))
                .andExpect(jsonPath("$._templates.cancel.properties[0].name")
                        .value("reason"));
    }
}
```

The test fixture needs order `o-42` to be in a state that allows both actions. If templates are published conditionally, add a test for a state where cancellation is disallowed and verify `_templates.cancel` is absent. You should also test that a request constructed from the template is actually accepted by the endpoint, rather than only asserting metadata.

## Common Pitfalls

| Issue | Consequence | Resolution |
| --- | --- | --- |
| Confusing `_templates` with `_links` | Client looks for templates as links or fails to build forms. | Read templates from `_templates`; use `_links` for navigation. |
| Using the wrong media type | Client does not recognize the response as HAL-FORMS. | Use `application/prs.hal-forms+json` and the `MediaTypes.HAL_FORMS_JSON` constant. |
| Not naming templates clearly | Client struggles to choose the right action when multiple templates exist. | Use `default` and distinct names such as `cancel`, `approve`. |
| Property metadata out of sync with DTO | Client sends incomplete payloads or wrong field names. | Keep input types, controller request DTOs, and JSON tests aligned. |
| Treating `required` or `regex` as security validation | Invalid requests can still reach the server. | Re-validate at the endpoint with Bean Validation and business rules. |
| Publishing templates for unavailable actions | UI presents actions that fail in the current state. | Build affordances based on state and permissions; endpoint still re-checks. |
| Client assembling target manually | URIs break when routes change. | Use the template's `target` or HAL-FORMS target rules. |

## Design Principles

- Use `_templates` to publish metadata for input-driven actions in HAL-FORMS.
- Distinguish templates from navigation links in `_links`.
- Use `default` for the default action and distinct names for additional actions.
- Explicitly publish `method`, `contentType`, `target`, and `properties`.
- Use `withInput(...)` to describe the request DTO and verify serialized property metadata.
- Only publish affordances appropriate to the current state and permissions.
- Treat property constraints as UI hints; the server always validates requests.
- Use the `application/prs.hal-forms+json` media type and test content negotiation.
- Test both template metadata and actual requests executed from the template.

`_templates` allows HAL-FORMS to describe actions directly inside a resource representation. Clients read the metadata to build UIs and send requests with the right method, target, content type, and input properties. When templates have stable names and accurately reflect current capabilities, the server can guide client interaction with the API without forcing clients to hardcode every endpoint and form.
