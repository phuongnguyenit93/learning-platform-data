# Template properties

In HAL-FORMS, a template describes an action a client can perform on a resource. Each element in the `properties` array describes an input value the client may need to send when performing that action. Metadata such as `name`, `prompt`, `required`, `type`, `value`, and length or value constraints help the client build an appropriate UI without hardcoding the form structure for every endpoint.

Spring HATEOAS models actions using affordances and converts that metadata into templates when the response is serialized with the HAL-FORMS media type (`application/prs.hal-forms+json`). Therefore, it is important to understand both the meaning of each property in the contract and how it relates to request types, validation, and consuming clients.

## 1. What Are Template properties?

A HAL-FORMS template typically resides under `_templates` in the response. A template describes an action, such as updating an order with `PUT`. The `properties` array inside the template lists the input fields:

```json
{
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
          "prompt": "Delivery note",
          "required": false,
          "type": "text",
          "maxLength": 300
        },
        {
          "name": "priority",
          "prompt": "Priority level",
          "required": true,
          "type": "number",
          "min": 1,
          "max": 5,
          "value": 3
        }
      ]
    }
  }
}
```

In this example, `default` is the template name, `method` is the HTTP method, and `contentType` is the request body media type. The two elements in `properties` describe `note` and `priority`. The client can use this metadata to render a textbox and a numeric input, set display labels, mark required fields, and constrain input values.

A property describes input data for the action, usually corresponding to a field in the request body. It does not necessarily correspond to a field returned in the current representation. A response can contain multiple templates for different actions, each with its own set of properties.

## 2. Common Metadata

HAL-FORMS defines metadata attributes to describe properties. Common fields include:

| Metadata | Meaning | How a client can use it |
| --- | --- | --- |
| `name` | Property name in the outgoing data | Used as the key in the request payload |
| `prompt` | Display label or prompt | Displayed as a label next to the control |
| `required` | Whether the property is required | Marks the field required and validates before sending |
| `readOnly` | Whether the property is read-only | Displays the value without allowing edits |
| `type` | Suggested input type or control | Chooses textbox, number input, checkbox, select, etc. |
| `value` | Pre-supplied value | Fills in the current or default value |
| `regex` | Regular expression for the value | Validates format on the client |
| `min`, `max`, `step` | Bounds and step for numeric/date values depending on control | Configures range and increment step |
| `minLength`, `maxLength` | String length limits | Limits the number of entered characters |
| `options` | Choices for selection properties | Builds select, radio, or multi-select controls |
| `multiple` | Property accepts multiple values | Allows selecting multiple items if supported by the control |
| `cols`, `rows` | Suggested dimensions for a text area | Renders a textarea with appropriate dimensions |
| `templated` | Property value is a URI template | Allows the client to expand the template according to convention |

Not every property needs all metadata. For example, `name` is the core identifier of the field; `prompt`, `type`, or `value` may be omitted if there is no corresponding data. Clients should provide sensible defaults when optional metadata is absent.

## 3. name and prompt

`name` identifies the field name in the data sent to the server. It is machine-readable and must match the request body structure defined by the API contract. `prompt` provides friendlier text for display to users.

Example:

```json
{
  "name": "deliveryNote",
  "prompt": "Delivery note"
}
```

The client can display the label "Delivery note" while sending the key `deliveryNote` in JSON:

```json
{
  "deliveryNote": "Call before delivery"
}
```

Do not use `prompt` as the payload key. Prompt text can be localized or revised to improve user experience; `name` must remain stable so the client sends the right data.

## 4. required and readOnly

`required` indicates that the property needs a value when submitting the action. `readOnly` indicates that the client should display the value without letting the user modify that property.

```json
{
  "name": "customerNumber",
  "prompt": "Customer number",
  "required": true,
  "readOnly": true,
  "type": "text",
  "value": "C-105"
}
```

In this example, the client can display the customer number while disallowing changes. If a property is required, the client should ensure the payload includes a value as required by the template.

This metadata guides the UI and request construction. The server must still validate the actual payload. Never assume clients will honor `required` or `readOnly`; a manual request can still omit fields or alter values. Security and business rules must be enforced on the server.

## 5. type and Choosing Controls

`type` provides a hint about the appropriate control type. For example, `text` typically maps to a textbox, `number` to a numeric field, `checkbox` to a boolean choice, and `date` to a date field.

| Suggested type | Client-side control |
| --- | --- |
| `text` | Text input |
| `number` | Numeric input |
| `date` | Date picker |
| `checkbox` | Checkbox |
| `textarea` | Multi-line text area |
| `email` | Email input |
| `url` | URL input |
| `password` | Password input |
| `select` | Selection list |

The list of types and rendering behavior depend on the HAL-FORMS specification, the serializer, and the client's capabilities. Clients should fall back gracefully when encountering an unsupported type rather than rejecting the entire response. Do not assume `type` is a Java class name or JSON data type; it is metadata meant for describing inputs.

## 6. value and Pre-populated Values

`value` can provide the current value or a default value for a property. The client can pre-fill that value in the form for the user to edit or confirm.

```json
{
  "name": "priority",
  "prompt": "Priority level",
  "type": "number",
  "required": true,
  "value": 3,
  "min": 1,
  "max": 5
}
```

In this example, the client can display an initial value of `3`. When the user saves, the client sends the chosen value in the payload. The server must not assume the client kept `value` unchanged; validate the received value against business rules.

For sensitive data, never include secret values in metadata. For instance, do not expose tokens, passwords, or credentials as `value`. `readOnly` is not a data-hiding mechanism either; if a client should not know a value, the server must not send it.

## 7. regex and Length Constraints

`regex` describes a regular expression that can be used for format checks. `minLength` and `maxLength` describe minimum and maximum string lengths.

```json
{
  "name": "referenceCode",
  "prompt": "Reference code",
  "type": "text",
  "required": true,
  "regex": "^[A-Z]{3}-[0-9]{4}$",
  "minLength": 8,
  "maxLength": 8
}
```

The client can validate input before submission to reduce interaction errors. However, the regex should follow conventions supported by HAL-FORMS and clients; do not rely on differences across regex engines. The server must still enforce the same rule on the backend.

In Spring, constraints such as `@NotBlank`, `@Size`, or `@Pattern` can supply validation info to metadata-generation mechanisms when configured to support them. Exactly how constraints translate into specific metadata depends on the Spring HATEOAS version, Jackson, and the affordance model factory in use. Inspect the actual HAL-FORMS response instead of assuming every annotation serializes to the exact same property.

## 8. min, max, and step

`min`, `max`, and `step` specify valid bounds and increments for numeric values or range-supporting controls. For example:

```json
{
  "name": "quantity",
  "prompt": "Quantity",
  "type": "number",
  "required": true,
  "min": 1,
  "max": 50,
  "step": 1
}
```

The client can build a numeric input with values from 1 to 50 and a step increment of 1. For certain date or time types, range metadata may be interpreted according to the corresponding control's rules. Verify client capabilities before relying on advanced metadata.

UI bounds only assist the input experience. The server needs to re-check values in the request body and reject out-of-range data.

## 9. options and Available Choices

For selection properties, `options` can describe the set of values the client is allowed to pick. Inline options example:

```json
{
  "name": "shippingMethod",
  "prompt": "Shipping method",
  "type": "select",
  "required": true,
  "options": {
    "inline": [
      {
        "value": "STANDARD",
        "prompt": "Standard"
      },
      {
        "value": "EXPRESS",
        "prompt": "Express"
      }
    ]
  }
}
```

`value` is the value the client sends in the request; `prompt` is the display label. When the option list changes frequently or is too large, the API can expose options via a link instead of embedding the entire list. The client follows the options link to load choices according to the HAL-FORMS contract it supports.

Clients should not infer the submitted value from the display label. Labels can be translated or changed, whereas submitted values must match the identifiers published by the server. The server must still verify that the chosen option remains valid at request time.

## 10. multiple, cols, and rows

`multiple` indicates that a property can accept multiple values. It is useful for tag lists, role groups, or multi-select fields. `cols` and `rows` can suggest dimensions for a text input area.

```json
{
  "name": "tags",
  "prompt": "Order tags",
  "type": "select",
  "multiple": true,
  "options": {
    "inline": [
      { "value": "FRAGILE", "prompt": "Fragile" },
      { "value": "GIFT", "prompt": "Gift" },
      { "value": "PRIORITY", "prompt": "Priority" }
    ]
  }
}
```

For longer content, you can use a textarea:

```json
{
  "name": "internalNote",
  "prompt": "Internal note",
  "type": "textarea",
  "cols": 60,
  "rows": 4,
  "maxLength": 1000
}
```

The client can ignore size hints if the platform does not support them. Presentational metadata does not alter the data structure received by the server.

## 11. templated and URI Template Values

The `templated` metadata can indicate that a property value is a URI template rather than a fixed value. The client must expand the template according to URI template rules before using it. This is useful when a property holds a URI or references a parameterized resource.

Conceptual example:

```json
{
  "name": "callbackUri",
  "prompt": "Callback address",
  "type": "url",
  "templated": true,
  "value": "https://client.example.test/events/{eventId}"
}
```

The client must distinguish a URI template from a concrete URL. When receiving URI data from a user or external system, the server needs to validate the scheme, host, and appropriate access policies; never trust an arbitrary URI just because it appeared in a template.

## 12. Generating Template properties from Request Types in Spring HATEOAS

Spring HATEOAS builds affordances from controller handlers. When a handler accepts a typed request body, the affordance model factory can inspect that type and supported metadata to describe properties in HAL-FORMS.

Example request DTO:

```java
import com.fasterxml.jackson.annotation.JsonPropertyDescription;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Size;

public record UpdateOrderRequest(
        @JsonPropertyDescription("Note displayed to the delivery courier")
        @Size(max = 300)
        String note,

        @Min(1) @Max(5)
        int priority) {
}
```

Controller declaring the handler accepting the DTO:

```java
import java.util.UUID;

import jakarta.validation.Valid;

import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PutMapping("/{id}")
ResponseEntity<Void> update(
        @PathVariable("id") UUID id,
        @Valid @RequestBody UpdateOrderRequest request) {
    orderService.update(id, request);
    return ResponseEntity.noContent().build();
}
```

Assembler attaching the update affordance to the self link:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(methodOn(OrderController.class)
        .one(order.getId()))
        .withSelfRel()
        .andAffordance(afford(methodOn(OrderController.class)
                .update(order.getId(), null)));

return EntityModel.of(OrderRepresentation.from(order), self);
```

When the response is serialized as HAL-FORMS, metadata from `UpdateOrderRequest` can be used to generate the corresponding template properties. `@JsonPropertyDescription` supplies a property description in Jackson metadata; validation annotations supply constraints for introspection if the affordance model factory is configured to read them. Exactly how property names, prompts, and constraints are serialized should be verified against your application's version and configuration. Only add constraints that match business rules; do not add annotations solely to make a form look required.

## 13. Distinguishing Template properties from Query Parameters

Template properties typically describe input data for an action, especially the request body. Query parameters can also be part of a URI or mapping, but you should not assume every handler parameter becomes a property in `properties`.

For example, a handler with `@RequestParam` to filter a collection can produce a URI template or a search link with query parameters. A handler with `@RequestBody UpdateOrderRequest` describes an update payload; the DTO's fields are natural candidates for template properties.

When designing an API, distinguish:

- Path variables identify a resource in the URI, such as `id`.
- Query parameters alter how results are selected or filtered, such as `status` or `page`.
- Template properties describe an input value for an affordance, such as `note` or `priority`.

The client must send each value in the exact place described by the template and HTTP contract. Do not put a path variable into the JSON body just because it appears in the handler signature.

## 14. Testing Template properties

Tests should verify that templates appear with the expected HTTP method and key metadata. With Spring MVC and `MockMvc`, you can request HAL-FORMS:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderTemplatePropertiesTest {

    @Autowired
    MockMvc mockMvc;

    private final UUID draftOrderId = UUID.fromString(
            "a6a1f2b4-1f0d-4a7c-8e12-123456789abc");

    @Test
    void publishesUpdatePropertiesForDraftOrder() throws Exception {
        mockMvc.perform(get("/orders/{id}", draftOrderId)
                        .accept(MediaTypes.HAL_FORMS_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._templates.default.method")
                        .value("PUT"))
                .andExpect(jsonPath("$._templates.default.properties[?(@.name == 'note')]")
                        .isNotEmpty())
                .andExpect(jsonPath("$._templates.default.properties[?(@.name == 'priority')]")
                        .isNotEmpty());
    }
}
```

`draftOrderId` is a fixture or test record that needs to be prepared. Template names and JSONPath expressions must match the application's actual response. If the affordance model factory does not emit expected constraint metadata, check Jackson, validation, and media type configuration before assuming a serializer bug.

You should also verify:

- `name` matches the field name in the request payload.
- `prompt` has appropriate text for client display.
- `required` and `readOnly` accurately reflect input rules.
- `type` fits the expected data and control.
- `value` does not leak sensitive information.
- `min`, `max`, `step`, `minLength`, `maxLength` accurately reflect constraints.
- `options` contains the right values and labels, or a valid options link.
- HAL-FORMS is only returned when the client requests the matching media type.
- The server still rejects payloads violating validation even when a client ignores metadata.

## 15. Common Pitfalls

**Confusing `name` with `prompt`:** `name` is the data key, `prompt` is the display label. The client uses `name` to build the payload.

**Assuming all metadata is mandatory:** many fields are optional. Clients need fallbacks when `prompt`, `type`, or `value` is absent.

**Treating `required` and `readOnly` as security:** clients can ignore metadata. The server must authenticate and authorize independently.

**Using an option label as the submitted value:** labels can be localized. Submit the `value` published by the server.

**Putting secrets into `value`:** responses are sent to the client. Never serialize tokens, passwords, or secrets into templates.

**Assuming every annotation automatically becomes property metadata:** introspection depends on the version and affordance model factory. Inspect the actual HAL-FORMS response.

**Confusing request body properties with query parameters:** each kind of data belongs in a different part of the HTTP request. Follow the template metadata and action contract.

## 16. Template properties Design Checklist

- Every property has a stable `name` matching the payload the server accepts.
- Use `prompt` as a friendly label, never as a JSON key.
- Set `required` and `readOnly` according to actual rules.
- Choose `type` appropriate to the data and client capabilities.
- Only supply `value` when it is safe to expose.
- Describe constraints using `regex`, `min`, `max`, `step`, `minLength`, or `maxLength` when applicable.
- Use `options` for fixed choices or an options link for dynamic lists.
- Verify how Jackson and validation metadata are converted into HAL-FORMS.
- Distinguish request body properties from path variables and query parameters.
- Test templates across media types, resource states, and caller permissions.
- Always validate requests on the server, even when the client already checked against the template.

Template properties turn an affordance's input structure into metadata that clients can read and use to build interfaces. When `name`, `prompt`, data types, values, and constraints are published clearly, clients can construct requests aligned with server-supported actions; Spring HATEOAS connects that metadata to handlers, while the server remains responsible for validating and enforcing business rules.
