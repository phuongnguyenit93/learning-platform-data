# Input field metadata

An order management application allows users to update the shipping address, note, and priority level. When the API only returns a link to the update endpoint, the client knows the target URI but does not yet know which fields to send, which fields are required, which are read-only, or which values are selectable. HAL-FORMS solves this discovery gap using metadata for each input field in a template.

In HAL-FORMS, an affordance is serialized into a template under `_templates`. The template describes the request's HTTP method and content type; the `properties` array describes the fields the client can submit. Each property can carry a name, prompt, data type, suggested value, constraints, and a list of options. The client uses this metadata to build a form or interactive UI tailored to the action published by the server.

## What Is Input field metadata?

Input field metadata is the set of information describing an input field inside a HAL-FORMS template. The metadata helps the client understand:

- Under what name the field is sent in the request.
- What friendly display label to show the user.
- Whether the field is required or read-only.
- Which control type the client should render, such as text, number, date, or select.
- What initial suggested value applies.
- Which length, value range, or pattern constraints are published.
- Whether the field has a fixed list of choices or a dedicated options source.

The metadata lives inside each object in `properties`:

```json
{
  "_templates": {
    "default": {
      "title": "Update order",
      "method": "PATCH",
      "contentType": "application/merge-patch+json",
      "properties": [
        {
          "name": "shippingAddress",
          "prompt": "Shipping address",
          "type": "text",
          "required": true,
          "minLength": 5,
          "maxLength": 200
        }
      ]
    }
  }
}
```

In this example, the `default` template describes a PATCH action. The `shippingAddress` property tells the client the field name, display label, input type, and length limits. This is request template metadata, not the resource's response data.

## Structure of a HAL-FORMS Template

A template is placed inside `_templates` of a HAL representation. A template usually has these template-level attributes:

| Attribute | Meaning |
| --- | --- |
| `title` | Friendly name of the action or form. |
| `method` | HTTP method used when submitting the request, such as `GET`, `POST`, `PUT`, `PATCH`, or `DELETE` depending on the action. |
| `contentType` | Media type of the request body sent by the template, such as `application/json` or `application/merge-patch+json`. |
| `properties` | List of metadata for the input fields. |

A more complete template example:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042"
    }
  },
  "_templates": {
    "default": {
      "title": "Update order",
      "method": "PATCH",
      "contentType": "application/merge-patch+json",
      "properties": [
        {
          "name": "shippingAddress",
          "prompt": "Shipping address",
          "type": "text",
          "required": true,
          "minLength": 5,
          "maxLength": 200
        },
        {
          "name": "deliveryNote",
          "prompt": "Delivery note",
          "type": "text",
          "required": false,
          "maxLength": 500
        }
      ]
    }
  }
}
```

The client uses the link to identify the target resource and the template to know how to interact with it. `method` and `contentType` apply to the request constructed from the template; the attributes in `properties` apply to each individual field.

## Property Attributes

HAL-FORMS defines many metadata attributes for describing input fields. Not every property needs every attribute; only declare information that is meaningful for that field.

| Attribute | Common data type | Meaning |
| --- | --- | --- |
| `name` | string | Field name in the request data. |
| `prompt` | string | Friendly label displayed to the user. |
| `type` | string | Input/control type hint for the client. |
| `required` | boolean | Whether the field must be provided in the action. |
| `readOnly` | boolean | Field is displayed without letting the user edit it. |
| `value` | JSON value | Suggested or current value for the field. |
| `regex` | string | Pattern the entered value must satisfy. |
| `min` | number or type-appropriate value | Minimum value. |
| `max` | number or type-appropriate value | Maximum value. |
| `minLength` | number | Minimum string length. |
| `maxLength` | number | Maximum string length. |
| `step` | number | Valid increment/decrement step for numeric or range types. |
| `options` | object | Inline list of choices or link to an options source. |

This metadata provides hints so clients can build interfaces and perform early input checks. The server must still verify the actual request with validation and business rules.

## name and prompt

`name` is the technical name of the property. It must match the request structure accepted by the endpoint after applying the application's serialization/deserialization rules.

`prompt` is a friendly label that the client can display. For example:

```json
{
  "name": "shippingAddress",
  "prompt": "Shipping address"
}
```

The client can use `shippingAddress` as the key in the JSON request and display "Shipping address" on the form. Do not use prompt as the key because prompts can change depending on language or UI design.

If the API serves multiple locales, prompt can be localized according to the response language. Keep `name` stable across languages so the request body does not vary by locale.

## type: Control Hints for the Client

`type` helps the client pick an appropriate input type. Common values share semantics closely aligned with HTML controls:

| Type | How the client may render it | Example |
| --- | --- | --- |
| `text` | Single-line text input | Recipient name, address. |
| `textarea` | Multi-line text area | Delivery note. |
| `number` | Numeric input | Quantity, weight. |
| `range` | Range slider | Numeric scale priority. |
| `date` | Date picker | Estimated delivery date. |
| `time` | Time picker | Delivery time window. |
| `datetime-local` | Date and time | Scheduled delivery timestamp. |
| `email` | Email input | Contact email. |
| `url` | URL input | Website address. |
| `tel` | Telephone number input | Contact number. |
| `checkbox` | Toggle checkbox | Request contactless delivery. |
| `radio` | Single-choice radio group | Choose shipping method. |
| `select` | Selection dropdown/list | Choose priority level. |

Example:

```json
{
  "name": "deliveryDate",
  "prompt": "Estimated delivery date",
  "type": "date",
  "required": true
}
```

`type` is a presentation hint. A client might not support certain control types or may render them differently. The server must never skip validation by assuming the client rendered the right control.

## required and readOnly

These two attributes answer two different questions:

- `required: true`: the action requires the client to supply a value for the field per the template contract.
- `readOnly: true`: the field is described, but the client should not let the user edit its value.

Example:

```json
{
  "name": "orderNumber",
  "prompt": "Order number",
  "type": "text",
  "readOnly": true,
  "value": "ORD-1042"
}
```

The client can display the order number without allowing edits. This field can be helpful for providing context inside an update form.

`required` is not synonymous with "cannot be null" in every request format. Its exact meaning also depends on the content type and endpoint contract. With JSON Merge Patch, omitting a field and sending `null` have different semantics; HAL-FORMS metadata does not replace patch document rules.

`readOnly` is not a security measure either. A client can still send a read-only field in a raw HTTP request. The server must ignore or reject that field according to the contract, while enforcing permissions and invariants in the request-handling layer.

## value: Initial Suggested Value

`value` provides the current value or a suggested value for the field. The client can use it to pre-populate the form:

```json
{
  "name": "deliveryNote",
  "prompt": "Delivery note",
  "type": "textarea",
  "required": false,
  "value": "Call before delivery"
}
```

Not every action needs `value`. For a creation action, default values can be provided if the API wishes to suggest them; for an update action, current values can be provided if the representation and security policy allow it.

Do not place sensitive data in `value` just for form convenience. Any value in the response can be read and stored by the client. If a field should not be viewed, omit it from the representation/template instead of merely marking it read-only.

## Constraints: regex, min, max, minLength, maxLength, and step

HAL-FORMS can publish constraints so clients can validate data before sending a request.

### regex

`regex` describes a pattern that a string must satisfy:

```json
{
  "name": "postalCode",
  "prompt": "Postal code",
  "type": "text",
  "regex": "^[0-9]{5,6}$"
}
```

A pattern is a client-side validation hint. Choose syntax compatible with clients and do not rely on client-side regex as the sole line of defense. The server must validate with an appropriate validator aligned with the language and business rules.

### min and max

For numeric types, `min` and `max` constrain the value range:

```json
{
  "name": "quantity",
  "prompt": "Quantity",
  "type": "number",
  "min": 1,
  "max": 50,
  "step": 1
}
```

For date or time types, range metadata can be used according to type conventions and client capabilities. Verify value formatting and client support before publishing them.

### minLength and maxLength

These two attributes constrain string length:

```json
{
  "name": "shippingAddress",
  "prompt": "Shipping address",
  "type": "text",
  "minLength": 5,
  "maxLength": 200
}
```

The client can use them to warn the user before submission. The server must still validate length upon receiving the request because clients can bypass or alter metadata.

### step

`step` describes valid increment intervals for numeric or range inputs:

```json
{
  "name": "weight",
  "prompt": "Weight (kg)",
  "type": "number",
  "min": 0.5,
  "max": 30,
  "step": 0.5
}
```

The step value should match the business domain and storage precision. For example, weight allows increments of `0.5` kg; the server should apply the same rule during validation.

## options: Choices for select, radio, and Value-Set Fields

When a field only accepts a discrete set of values, `options` can supply choices to the client. HAL-FORMS supports inline options or a link to an options source.

### Inline options

Example priority selection field:

```json
{
  "name": "priority",
  "prompt": "Priority level",
  "type": "select",
  "required": true,
  "options": {
    "inline": [
      { "value": "NORMAL", "prompt": "Normal" },
      { "value": "EXPRESS", "prompt": "Express" },
      { "value": "SCHEDULED", "prompt": "Scheduled" }
    ]
  }
}
```

The client displays prompt to the user but submits the `value` in the request. Do not use prompt as the business value because prompts may be localized or reworded.

Inline options work well when the choice set is small and rarely changes. If the value set is large or managed independently, use linked options.

### Linked options

When options are fetched from another resource, the template can reference a URI that provides the list of choices:

```json
{
  "name": "customerId",
  "prompt": "Customer",
  "type": "select",
  "required": true,
  "options": {
    "link": {
      "href": "https://api.example.com/api/customers/options"
    }
  }
}
```

The client follows the link to retrieve options. This avoids embedding a huge list in every response. The options resource can be paginated, cached, or protected with separate access permissions.

Ensure the options endpoint returns a structure understood by HAL-FORMS clients. Do not assume any plain JSON array automatically counts as valid options. Verify the response against the HAL-FORMS conventions published by your application.

## Connecting Input Metadata to Affordances

Input metadata is tied to the action described by an affordance. For example, an order has a PATCH endpoint:

```java
import java.util.UUID;

import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;

@PatchMapping(
    path = "/{id}",
    consumes = "application/json")
OrderView patch(
        @PathVariable UUID id,
        @RequestBody OrderPatchRequest request) {
    return orderService.patch(id, request);
}
```

The representation can attach the PATCH method's affordance to a link:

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

When the client requests HAL-FORMS, Spring HATEOAS can serialize the affordance into a template and describe input properties based on the method/input-type metadata recognized by the framework. `methodOn(...)` only records the method mapping and parameters; it does not call the controller or send a request.

The extent of automatic metadata inference depends on the request type, Jackson mapping, HAL-FORMS configuration, and framework version. Do not assume every validation annotation or business rule turns into property metadata. If the contract requires specific `options`, prompts, default values, or constraints, configure and test the corresponding HAL-FORMS output.

## Request DTOs and Server-Side Validation

A request DTO can use Bean Validation to guard the endpoint:

```java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

enum OrderPriority {
    NORMAL, EXPRESS, SCHEDULED
}

public record OrderPatchRequest(
    @NotBlank
    @Size(min = 5, max = 200)
    String shippingAddress,

    @Size(max = 500) String deliveryNote,

    @NotNull OrderPriority priority
) {
}
```

The controller needs to trigger validation:

```java
@PatchMapping(
    path = "/{id}",
    consumes = "application/json")
OrderView patch(
        @PathVariable UUID id,
        @Valid @RequestBody OrderPatchRequest request) {
    return orderService.patch(id, request);
}
```

Annotations like `@NotBlank` and `@Size` are server-side validation rules. HAL-FORMS metadata can help clients show required/length constraints if the framework and configuration map them, but the endpoint must still validate independently.

With PATCH, a plain DTO record does not automatically distinguish an omitted property from one explicitly sent with `null`. If the API uses JSON Merge Patch, `null` carries property-deletion semantics. If the API uses a dedicated patch DTO, design a type that can track field presence or document the rule clearly. Never infer that `required: false` means `null` is always accepted.

## Customizing Metadata in Spring HATEOAS

Spring HATEOAS builds HAL-FORMS templates from the affordance model and request metadata recognized by the framework. For simple metadata, Java types and controller signatures can supply part of the template information.

When you need to control options, relations, or how a data type is represented in HAL-FORMS, you can use Spring HATEOAS's HAL-FORMS configuration, such as `HalFormsConfiguration` and the corresponding option types in your version. Keep configuration focused on metadata needed by clients, without exposing business logic or sensitive data in templates.

Before relying on an annotation or automatic inference rule, check the API of the Spring HATEOAS version in your project. Versions can differ in how they map validation metadata, enum options, and custom property metadata. The serialized HAL-FORMS response is the contract the client actually receives.

## Localizing Prompts

Prompts are typically displayed directly to users, so they can be localized based on the request locale. For example:

| Locale | Prompt |
| --- | --- |
| `vi` | `Địa chỉ giao hàng` |
| `en` | `Shipping address` |

In both cases, `name` remains `shippingAddress`. The client sends the same request key; only the display label changes.

If responses vary by `Accept-Language`, caching must account for locale so one user does not receive prompts in another user's language. Never use prompt strings as identifiers in client or server logic.

## Security and Access Control of Input Fields

Input metadata can reveal which fields the server accepts or which business choices are available. Before publishing a template, consider:

- Whether the user has permission to perform the affordance.
- Whether the field is editable in the resource's current state.
- Whether options contain data or identifiers the user should not see.
- Whether `value` contains personal info or sensitive data.
- Whether read-only fields actually need to appear in the form.
- Whether templates are cached and shared across different roles or tenants.

`readOnly` and omitting fields from templates are only guidance for clients. The server must reject or ignore any field not permitted to change, even if the client crafts a request outside the template.

## Testing Input field metadata

Tests should verify that templates contain the exact metadata clients depend on. With MockMvc, request the HAL-FORMS media type:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.MediaType;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/prs.hal-forms+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._templates.default.method").value("PATCH"))
    .andExpect(jsonPath("$._templates.default.contentType")
        .value("application/json"))
    .andExpect(jsonPath("$._templates.default.properties[0].name")
        .value("shippingAddress"))
    .andExpect(jsonPath("$._templates.default.properties[0].prompt")
        .value("Shipping address"))
    .andExpect(jsonPath("$._templates.default.properties[0].required")
        .value(true));
```

`default` is an illustrative template name; affordance relations or configuration may produce another template name. In real tests, verify the exact keys and response structure published.

For options, check both value and prompt:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.MediaType;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/prs.hal-forms+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._templates.default.properties[2].options.inline[0].value")
        .value("NORMAL"));
```

This example assumes `priority` is the third property in the template. If property ordering changes, locate elements by `name` using `JsonPath`/`ObjectMapper` instead of relying on fixed indices.

Beyond metadata, test the actual endpoint:

- Send valid fields and verify the update succeeds.
- Omit optional fields and verify correct semantics.
- Send values violating `min`, `max`, `regex`, or length and verify the server rejects them.
- Send read-only or disallowed fields and verify the server does not perform unauthorized changes.
- Send an option value outside the allowed set and verify validation fails.
- Test prompts by locale if the API supports localization.
- Verify templates do not leak options or values belonging to other tenants/users.

## Common Pitfalls

| Pitfall | Consequence | Resolution |
| --- | --- | --- |
| Using `prompt` as the request key | Changing languages changes the request body. | Use `name` as a stable key; prompt is only a display label. |
| Thinking `required: false` means `null` is always valid | Client sending null can cause unexpected deletion or errors. | Define absent/null semantics per content type and endpoint. |
| Treating `readOnly` as security | Clients can still submit that field directly. | Enforce editable-field checks on the server. |
| Relying solely on `type` for validation | Different clients may support different controls. | Validate values in the controller/service. |
| Publishing overly broad options | Clients see or submit choices they lack permission to use. | Filter options by permissions and tenant on the server. |
| Embedding large options in every template | Heavy responses and options are hard to cache independently. | Use linked options when lists are large or change frequently. |
| Assuming Bean Validation always maps completely | Templates may miss constraints clients expect. | Test HAL-FORMS output and customize configuration as needed. |
| Testing only plain JSON responses | Fails to catch wrong metadata in HAL-FORMS. | Send `Accept: application/prs.hal-forms+json` and assert `_templates`. |

## Key Takeaways

- Input field metadata lives in `properties` of a HAL-FORMS template under `_templates`.
- `name` is the technical key; `prompt` is the display label and can be localized.
- `type` suggests a control; `required` and `readOnly` guide clients on input behavior.
- `value` supplies a suggested value; never put sensitive data into templates.
- `regex`, `min`, `max`, `minLength`, `maxLength`, and `step` describe constraints to support early client validation.
- `options.inline` embeds small choice sets; `options.link` references an independent options source.
- Metadata is tied to affordances and request types; automatic inference depends on Spring HATEOAS version and configuration.
- HAL-FORMS metadata does not replace server-side validation, authorization, or PATCH semantics.
- Test serialized HAL-FORMS responses along with actual endpoints, options, locales, and invalid-input cases.

## References

- [Spring HATEOAS Reference Documentation – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms)
- [Spring HATEOAS API – HalFormsConfiguration](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/forms/HalFormsConfiguration.html)
- [HAL-FORMS specification](https://rwcbook.github.io/hal-forms/)
- [RFC 5789 – PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789)
- [RFC 7396 – JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396)
