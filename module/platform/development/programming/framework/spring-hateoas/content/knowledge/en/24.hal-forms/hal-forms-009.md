# HAL-FORMS client

HAL-FORMS extends HAL by describing the actions a client can perform on a resource. A HAL-FORMS document does not only contain links for navigation, but also `_templates`: a collection of request templates describing the HTTP method, target URI, request media type, and input properties. The client reads this metadata to generate forms or build requests dynamically without hardcoding every endpoint and payload.

For example, an order resource might provide a `cancelOrder` template using `POST`, an `updateOrder` template using `PATCH`, and their corresponding properties. When the order's state changes, the server can change the published templates and links. The client continues discovering new capabilities from the subsequent response.

This lesson belongs to the **HAL-FORMS** chapter in the **SPRING_HATEOAS** module and focuses on the client side: media type negotiation, reading `_links` and `_templates`, selecting templates, building interfaces from properties, fetching options, validating data, encoding requests, and handling responses.

After this lesson, you can:

- Recognize HAL-FORMS via the `application/prs.hal-forms+json` media type.
- Parse `_templates`, template keys, and the `method`, `target`, `contentType`, and `properties` attributes.
- Build forms from `name`, `prompt`, `type`, `required`, `readOnly`, `value`, and constraints.
- Handle inline options or load options from a described URI.
- Send requests using the template's HTTP method and media type.
- Distinguish requests with a body from requests encoding data into the query string.
- Handle errors, unsupported templates, and state transitions after submission.
- Design clients that stay compatible when the server adds templates or metadata.

## 1. What Does a HAL-FORMS client Do?

A HAL-FORMS client follows a basic lifecycle:

1. Send a request with `Accept: application/prs.hal-forms+json`.
2. Parse the JSON response, links in `_links`, and templates in `_templates`.
3. Select the template corresponding to the action the user wants to perform.
4. Build the UI from properties and default values.
5. Collect data and check constraints published by the template.
6. Construct a request with the target, method, `Content-Type`, and payload specified by the template.
7. Read the new response to update the UI and discover the next capabilities.

```mermaid
flowchart TD
    A[GET resource with Accept HAL-FORMS] --> B[Parse _links and _templates]
    B --> C[Select template]
    C --> D[Build form from properties]
    D --> E[User enters data]
    E --> F[Check required and constraints]
    F -->|Invalid| D
    F -->|Valid| G[Select target, method, contentType]
    G --> H[Send request]
    H --> I[Read response and new state]
    I --> B
```

HAL-FORMS is a distinct media type, even though its structure shares many similarities with HAL. A client should not treat an ordinary HAL response as HAL-FORMS if the response lacks valid `_templates`. Conversely, a HAL-FORMS client can still use `_links` to navigate just like a HAL client.

## 2. Requesting the Media Type and Fetching the Document

The HAL-FORMS media type is:

```http
application/prs.hal-forms+json
```

The client should request this media type via the `Accept` header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Accept: application/prs.hal-forms+json
```

The server returns a response with the matching `Content-Type`:

```http
HTTP/1.1 200 OK
Content-Type: application/prs.hal-forms+json
```

Example using the Fetch API:

```javascript
async function getHalForms(url) {
  const response = await fetch(url, {
    headers: {
      Accept: "application/prs.hal-forms+json"
    }
  });

  if (!response.ok) {
    throw new Error(`Failed to load resource: HTTP ${response.status}`);
  }

  const contentType = response.headers.get("Content-Type") ?? "";
  if (!contentType.toLowerCase().includes("application/prs.hal-forms+json")) {
    throw new Error(`Unsupported media type: ${contentType}`);
  }

  return response.json();
}
```

In some APIs, the client fetches the HAL-FORMS document directly from the resource. In other flows, an initial HAL response may publish a link relation pointing to a URL that serves the HAL-FORMS document; the client follows that link and sends the appropriate `Accept` header. Either way, the client must use the URI returned by the server instead of guessing the form's URL.

If the response lacks the HAL-FORMS `Content-Type` or valid `_templates`, the client should report that the form action is not described in HAL-FORMS. It should not guess the method and payload from property names.

## 3. Document Structure and _templates

A HAL-FORMS document typically has two main sections:

- `_links`: links to the current resource and related resources.
- `_templates`: templates describing available state transitions.

Example:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    }
  },
  "_templates": {
    "default": {
      "title": "Update order",
      "method": "PATCH",
      "contentType": "application/json",
      "properties": [
        {
          "name": "note",
          "prompt": "Note",
          "type": "text",
          "required": false,
          "value": ""
        }
      ]
    }
  }
}
```

`_templates` is an object whose keys are template names and whose values are template metadata. If there is only one template, the key should be `default`. If there are multiple templates, the server can name them after the action or affordance, such as `updateOrder`, `cancelOrder`, or `addPayment`.

Per the specification, if there is no `default` key, the client can treat the first template as the default template. Clients should keep the ability to pick templates by specific key rather than always picking `default`, since a resource may publish multiple distinct state transitions.

`_templates` is a required section of a HAL-FORMS document. If it is missing or unparseable, the client should ignore that template document. Extension attributes that the client does not understand should be ignored to support contract evolution.

## 4. Reading Template Metadata

A template has the following primary attributes:

| Attribute | Meaning to the client |
|---|---|
| `title` | Human-readable label for displaying the action or form title. |
| `method` | HTTP method used when submitting, e.g., `GET`, `POST`, `PUT`, `PATCH`, `DELETE`. |
| `target` | Target URI for sending the request; if absent or invalid, use the `href` of the `self` link. |
| `contentType` | Media type used to encode the request body. If missing or unrecognized, the specification requires defaulting to `application/json`. |
| `properties` | Input parameters for the state transition. If missing or empty, the template requires no parameters. |

Example template with a separate target:

```json
{
  "_templates": {
    "createPayment": {
      "title": "Create payment",
      "method": "POST",
      "target": "https://api.example.com/payments",
      "contentType": "application/json",
      "properties": [
        { "name": "orderId", "type": "number", "required": true },
        { "name": "amount", "type": "number", "required": true }
      ]
    }
  }
}
```

In this example, the `self` link may point to the order while the template submits data to `/payments`. The client must prioritize a valid `target` if the template declares one. If `target` is not provided, the client uses the `self` link's `href`; if neither exists, the template has no valid submission target and should be ignored.

If `method` is missing, empty, or contains a value the client does not recognize, the HAL-FORMS specification prescribes treating it as `GET`. In real clients, log non-standard templates for API observability and avoid sending a request body with an unrecognized method.

## 5. Selecting the Right Template

When a document contains multiple templates, the client needs to present actions suitable for the context. For example:

```json
{
  "_templates": {
    "updateOrder": {
      "title": "Update order",
      "method": "PUT",
      "properties": [
        { "name": "note", "type": "text", "required": false }
      ]
    },
    "cancelOrder": {
      "title": "Cancel order",
      "method": "POST",
      "target": "https://api.example.com/orders/42/cancellation",
      "properties": [
        { "name": "reason", "type": "text", "required": true }
      ]
    }
  }
}
```

The client can render two separate actions. When the user chooses "Cancel order", the client uses the `cancelOrder` template; when choosing "Update order", the client uses `updateOrder`.

A small helper to select a template:

```javascript
function selectTemplate(document, templateKey) {
  const templates = document?._templates;

  if (!templates || typeof templates !== "object") {
    throw new Error("HAL-FORMS document does not have valid _templates");
  }

  const template = templates[templateKey]
    ?? (templateKey === "default" ? Object.values(templates)[0] : undefined);

  if (!template || typeof template !== "object") {
    throw new Error(`Template not found: ${templateKey}`);
  }

  return template;
}
```

When the user selects a specific action, pass that template's exact key. Falling back to the first template is only appropriate when the client wants the default template and the document has no `default` key.

## 6. Reading properties and Building Input Fields

Each element in `properties` describes a parameter sent to the server. `name` is a required parameter name; if missing or empty, the client should ignore that property. `prompt` is the display label; if missing, the client can use `name` as the label.

Common attributes:

| Attribute | How the client uses it |
|---|---|
| `name` | Field name in the payload or query string. |
| `prompt` | Label displayed to the user. |
| `type` | Input type such as `text`, `email`, `number`, `date`, `textarea`, `checkbox`. |
| `required` | If `true`, requires the user to enter a value. Defaults to `false`. |
| `readOnly` | If `true`, displays without allowing edits and does not submit as an editable field. |
| `value` | Initial value; if missing, treat as an empty string. |
| `templated` | Indicates `value` contains a URI template that needs expansion. |
| `regex` | Regular expression to check the value. |
| `placeholder` | Format hint or sample value. |
| `min`, `max` | Numeric bounds or appropriate range limits. |
| `minLength`, `maxLength` | String length limits. |

Example:

```json
{
  "name": "email",
  "prompt": "Email address",
  "type": "email",
  "required": true,
  "placeholder": "name@example.com",
  "regex": "^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$"
}
```

The client can use `type` to select the right control, `required` to mark mandatory fields, and `regex` for preliminary validation before submitting. A `readOnly` property should be rendered as read-only and omitted from editable data. If `required` or `readOnly` is absent, its default is `false`.

Validation attributes are hints to improve user experience. The server must still re-validate all data because the client can be bypassed or modified.

## 7. Default Values and URI Templates in Properties

`value` supplies an initial value for the property. If `value` is absent, the client uses an empty value per the specification. Values can pre-populate a form when editing an existing resource.

If `templated: true`, that value is treated as an RFC 6570 URI template and the client must expand variables before using it. For example:

```json
{
  "name": "callbackUrl",
  "prompt": "Callback URL",
  "type": "url",
  "value": "https://client.example.com/callback{?code}",
  "templated": true
}
```

The client must recognize the `templated` flag and expand variables according to URI Template syntax. Avoid manual string concatenation because it can break variable encoding or separator rules. If `templated` is absent or `false`, treat `value` as a literal value.

For properties used in a request body, the client must perform appropriate type conversions when serializing JSON. For example, `number` should become a JSON number, `checkbox` can become a boolean, and `date` is typically sent as a string in the format published by the API. With `application/x-www-form-urlencoded`, values are encoded as strings following form URL-encoding rules.

## 8. Handling Inline options

A property with `options` can represent a constrained list of values such as a dropdown, radio group, or checkbox group. When choices are embedded directly, they appear in `options.inline`:

```json
{
  "name": "shippingMethod",
  "prompt": "Shipping method",
  "type": "radio",
  "options": {
    "selectedValues": ["STANDARD"],
    "inline": [
      { "prompt": "Standard", "value": "STANDARD" },
      { "prompt": "Express", "value": "EXPRESS" },
      { "prompt": "Same day", "value": "SAME_DAY" }
    ],
    "minItems": 1,
    "maxItems": 1
  }
}
```

The client uses `prompt` to display labels and `value` to send to the server. `selectedValues` holds the initially selected values. If options is simply an array of strings, the client can use each string as both prompt and value.

For object entries, `promptField` and `valueField` allow specifying the corresponding field names. By default they are `prompt` and `value`, respectively:

```json
{
  "options": {
    "inline": [
      { "label": "Standard shipping", "code": "STD" },
      { "label": "Express shipping", "code": "EXP" }
    ],
    "promptField": "label",
    "valueField": "code"
  }
}
```

If both `inline` and `link` appear, the specification prioritizes `inline`; the client does not need to fetch from the remote source. Supporting `options` is optional in the specification, but clients that support it should handle `selectedValues`, `minItems`, and `maxItems` to construct appropriate controls.

## 9. Loading options from an External Resource

If the choice list changes frequently or is too large, the server can describe options using `options.link`:

```json
{
  "name": "shippingMethod",
  "prompt": "Shipping method",
  "type": "select",
  "options": {
    "selectedValues": ["STANDARD"],
    "link": {
      "href": "https://api.example.com/shipping-options",
      "type": "application/json",
      "templated": false
    },
    "promptField": "label",
    "valueField": "code"
  }
}
```

The client sends `GET` to `options.link.href`. The `Accept` header should use `options.link.type`; if absent, default to `application/json`. If the link is marked `templated`, the client must expand the URI template before calling it.

The response can be a simple array of values:

```json
["STANDARD", "EXPRESS", "SAME_DAY"]
```

Or an array of objects:

```json
[
  { "label": "Standard", "code": "STANDARD" },
  { "label": "Express", "code": "EXPRESS" }
]
```

For objects, the client uses `promptField` and `valueField` to extract labels and values. If the resource returns extra fields that the client does not understand, ignore them. This lets the server add metadata without breaking older clients.

If both `options.inline` and `options.link` are present, use inline options per specification rules. Do not send a request to load options in that case.

## 10. Multi-Selection Options

For checkboxes or multi-select controls, `selectedValues` is an array. `minItems` and `maxItems` specify the minimum and maximum number of selectable values:

```json
{
  "name": "notificationChannels",
  "prompt": "Notification channels",
  "type": "checkbox",
  "options": {
    "selectedValues": ["EMAIL"],
    "inline": ["EMAIL", "SMS", "PUSH"],
    "minItems": 1,
    "maxItems": 2
  }
}
```

The client should validate the number of selections before submitting. If `minItems` is absent, the default is `0`; if `maxItems` is absent, there is no upper bound per the specification. These constraints must still be re-verified on the server.

When sending JSON, the array is serialized as a JSON array. When sending `application/x-www-form-urlencoded`, each value can be sent as a repeated name/value pair, such as `notificationChannels=EMAIL&notificationChannels=SMS`.

## 11. Building Request URLs for GET, DELETE, and HEAD

Methods that do not send a request body, such as `GET`, `DELETE`, or `HEAD`, use property names and values to build a query string. The client must encode names and values according to URL/form encoding rules.

Example template:

```json
{
  "_templates": {
    "searchOrders": {
      "title": "Search orders",
      "method": "GET",
      "properties": [
        { "name": "status", "value": "PAID" },
        { "name": "customer", "value": "" }
      ]
    }
  }
}
```

With user-entered values `status=PAID` and `customer=Lan Nguyen`, the request URL can become:

```text
/orders?status=PAID&customer=Lan+Nguyen
```

A JavaScript client can use `URL` and `URLSearchParams`:

```javascript
function buildQueryUrl(target, values) {
  const url = new URL(target);

  for (const [name, value] of Object.entries(values)) {
    if (Array.isArray(value)) {
      for (const item of value) url.searchParams.append(name, String(item));
    } else if (value !== undefined && value !== null) {
      url.searchParams.set(name, String(value));
    }
  }

  return url;
}
```

If the template already has query parameters, the helper above preserves them and adds or updates the properties. For multiple values, use `append` to create repeated pairs instead of overwriting.

## 12. Encoding Bodies for POST, PUT, and PATCH

For methods with a body such as `POST`, `PUT`, or `PATCH`, the client uses the template's `contentType` to serialize properties.

### application/json

This is the mandatory body format that HAL-FORMS clients must support. The payload is a JSON object whose keys are `property.name` and whose values are the user-entered data:

```json
{
  "title": "November order",
  "completed": false
}
```

Example request submission:

```javascript
async function submitJson(target, method, values) {
  return fetch(target, {
    method,
    headers: {
      Accept: "application/prs.hal-forms+json, application/hal+json, application/json",
      "Content-Type": "application/json"
    },
    body: JSON.stringify(values)
  });
}
```

### application/x-www-form-urlencoded

Clients should also support the form URL-encoded format. Use `URLSearchParams` to encode it:

```javascript
function encodeFormUrl(values) {
  const body = new URLSearchParams();

  for (const [name, value] of Object.entries(values)) {
    if (Array.isArray(value)) {
      for (const item of value) body.append(name, String(item));
    } else if (value !== undefined && value !== null) {
      body.append(name, String(value));
    }
  }

  return body;
}
```

When sending, set `Content-Type: application/x-www-form-urlencoded` and pass `body.toString()` or the `URLSearchParams` object. Multi-valued arrays are represented as multiple pairs with the same name.

If the server publishes another media type, the client needs a dedicated codec or documentation to serialize correctly. Do not arbitrarily send JSON when the template requires a different format.

## 13. A Template Submission Helper

The following code combines target, method, content type, and entered data. It assumes `document` is a HAL-FORMS document, `templateKey` is the chosen key, and `values` has already been validated on the client:

```javascript
function getTemplateTarget(document, template) {
  if (typeof template.target === "string" && template.target.trim()) {
    return template.target;
  }

  const selfHref = document?._links?.self?.href;
  if (typeof selfHref === "string" && selfHref.trim()) {
    return selfHref;
  }

  throw new Error("Template has no valid target or self link");
}

async function submitTemplate(document, templateKey, values) {
  const template = selectTemplate(document, templateKey);
  const target = getTemplateTarget(document, template);
  const method = String(template.method || "GET").toUpperCase();
  const contentType = String(template.contentType || "application/json").toLowerCase();
  const noBody = ["GET", "HEAD", "DELETE"].includes(method);

  const headers = {
    Accept: "application/prs.hal-forms+json, application/hal+json, application/json"
  };

  let url = target;
  let body;

  if (noBody) {
    url = buildQueryUrl(target, values).toString();
  } else if (contentType === "application/json") {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(values);
  } else if (contentType === "application/x-www-form-urlencoded") {
    headers["Content-Type"] = "application/x-www-form-urlencoded;charset=UTF-8";
    body = encodeFormUrl(values).toString();
  } else {
    throw new Error(`No encoder available for contentType: ${contentType}`);
  }

  return fetch(url, { method, headers, body });
}
```

This helper illustrates the basic flow. Real applications need to add allowed-method checks, credentials/authentication, CSRF handling when using cookie sessions, CORS, and response status handling. Do not send a body with `GET`, `HEAD`, or `DELETE` under HAL-FORMS request URL encoding rules.

## 14. Handling Responses After Submission

After sending a request, the client must inspect the status code and response body. Common cases:

| Response | Client behavior |
|---|---|
| `200 OK` | Read the new representation and update data, links, and templates. |
| `201 Created` | Read the new resource; use the `Location` header if present and links in the body. |
| `202 Accepted` | Inform the user the action is processing; follow a status link if provided by the server. |
| `204 No Content` | Update the UI for success without attempting to parse an empty JSON body. |
| `400 Bad Request` / `422 Unprocessable Content` | Display validation errors or Problem Details if present in the response. |
| `401 Unauthorized` / `403 Forbidden` | Prompt for login or notify about insufficient permissions. |
| `404 Not Found` / `409 Conflict` | Notify that the resource no longer exists or state conflicted; reload the resource if appropriate. |

Safe response-handling example:

```javascript
async function readSubmissionResponse(response) {
  if (response.status === 204) {
    return { ok: true, body: null };
  }

  const contentType = response.headers.get("Content-Type") ?? "";
  const body = contentType.includes("json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message = typeof body === "object" && body?.detail
      ? body.detail
      : `Request failed: HTTP ${response.status}`;
    throw new Error(message);
  }

  return { ok: true, body };
}
```

After success, the client should use the new representation or reload the resource via the link returned by the server. Do not keep stale templates if business state may have changed. For instance, after payment, the `pay` link may disappear and a `receipt` link may appear.

## 15. Client-Side and Server-Side Validation

HAL-FORMS can describe several input rules:

- `required`: mandatory field.
- `regex`: pattern for format checking.
- `min`, `max`: value bounds.
- `minLength`, `maxLength`: length bounds.
- `options.minItems`, `options.maxItems`: selection count limits.

The client should use these for immediate feedback before sending a request. For example, if `required: true`, prevent submission when empty; if `regex` is present, validate against the pattern; if multi-select, validate the number of selected items.

However, client-side validation is only for user experience. Users can tamper with requests using other tools or call the API directly. The server must re-verify data types, permissions, state, and all business constraints. Never treat `readOnly`, `required`, or hiding a template as a security measure.

In particular, a `readOnly` property only instructs the client not to let users edit that field. The server must still decide which fields are allowed to be bound and updated. Clients should also avoid resending read-only fields unnecessarily.

## 16. Compatibility When Templates Evolve

One goal of HAL-FORMS is letting the server publish state transitions at runtime. Therefore, clients should be designed to tolerate the server adding new properties or templates:

- Ignore unrecognized attributes instead of breaking the whole document.
- Skip properties without a valid `name`.
- Use `name` as the prompt when `prompt` is absent.
- Use an empty string when `value` is absent.
- Treat absent `required` and `readOnly` as `false`.
- Treat absent or unrecognized `contentType` as `application/json` per the specification.
- Handle both a single `default` template and multiple named templates.
- Do not hardcode template names if the server publishes keys and titles.
- Always use `target` or the `self` link from the document to send requests.

Clients should not depend on property ordering to assign values. Map by `name`, because the server can reorder fields without changing semantics.

## 17. Security When Executing Templates

HAL-FORMS describes requests the client can make; it does not handle authentication or authorization itself. Clients need to follow these principles:

- Only send credentials to trusted origins permitted by the application.
- Do not assume every `target` from a response is safe to send cookies or bearer tokens to.
- Apply CORS and CSRF protections appropriate to the application's authentication model.
- Do not display or submit `readOnly` properties as editable data.
- Do not trust `options` or `regex` as security rules; the server must re-validate.
- Do not execute scripts or HTML taken from `title`, `prompt`, `placeholder`, or other text fields.
- Do not automatically submit a template simply upon loading a document; require explicit user action or an authorized workflow.

If the client runs in a server-to-server environment, verify origins and redirects before forwarding credentials to avoid leaking tokens to unintended hosts.

## 18. Testing a HAL-FORMS client

Tests should verify that the client reads the right media type, selects the right template, resolves targets, sends the expected method/content type, and constructs payloads from properties. You can use `MockWebServer`, WireMock, or a test HTTP server to inspect actual requests.

Scenarios to test:

| Scenario | Expected result |
|---|---|
| Response has a `default` template | Client selects that template |
| Response has multiple templates | Client selects based on user action |
| `target` is absent | Client uses `self.href` from the link carrying the affordance |
| `target` is a relative URI | Client resolves it against the document URI |
| `contentType` is present | Request uses the published media type |
| `contentType` is absent | Client uses the agreed default |
| Required property is missing a value | UI reports error before sending or server returns validation error |
| Property has remote options | Client fetches the option list via the link |
| Server returns `400` or `422` | Client displays errors and preserves user-entered data |
| Server returns `204` | Client handles the empty response cleanly |

Example unit test with Vitest for template selection and body serialization:

```javascript
import { describe, expect, it } from "vitest";

describe("HAL-FORMS client", () => {
  it("uses the default template when it exists", () => {
    const document = {
      _templates: {
        default: { method: "POST" },
        update: { method: "PATCH" }
      }
    };

    expect(selectTemplate(document, "default").method).toBe("POST");
  });

  it("falls back to the first template when default is absent", () => {
    const document = {
      _templates: {
        create: { method: "POST" },
        update: { method: "PATCH" }
      }
    };

    expect(selectTemplate(document, "default").method).toBe("POST");
  });

  it("serializes repeated values for form encoding", () => {
    const body = encodeFormUrl({ channels: ["EMAIL", "SMS"] });

    expect(body.toString()).toBe("channels=EMAIL&channels=SMS");
  });
});
```

Beyond unit tests, include integration tests with a real API or mock server to verify headers, redirects, targets, credentials, and response media types. Specifically, test a complete end-to-end flow from GET HAL-FORMS through submission to reading the new representation.

## 19. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Sending `Accept: application/hal+json` when needing form metadata | Response may omit `_templates`. | Request `application/prs.hal-forms+json`. |
| Treating HAL and HAL-FORMS as the same media type | Client ignores or fails to understand templates. | Check `Content-Type` and `_templates`. |
| Always picking the `default` template | Cannot perform actions with custom keys. | Allow choosing templates by key/title. |
| Ignoring `target` | Sends request to the resource URI instead of the action endpoint. | Prefer a valid target; fall back to self href. |
| Sending every request as POST | Wrong method and state transition. | Use the template's `method`. |
| Always serializing JSON | Server rejects bodies with other media types. | Use the template's `contentType` and matching encoder. |
| Sending a body with GET/DELETE | Request violates HAL-FORMS encoding rules. | Encode properties as a query string. |
| Ignoring readOnly and required | Form allows invalid input or submits non-editable fields. | Build controls from metadata and validate before submitting. |
| Not handling remote options | Dropdowns/radios lack choices. | GET options.link and use type, promptField, valueField. |
| Trusting client-side validation | Invalid data can still reach the server. | Server always re-validates and re-authorizes. |
| Parsing JSON on a 204 response | Client crashes parsing an empty body. | Handle status 204 before reading the body. |
| Keeping stale templates after a state transition | UI shows actions that are no longer valid. | Read the new representation after submission. |

## 20. Client Implementation Workflow

When implementing a HAL-FORMS client, follow this sequence:

1. Send a request with `Accept: application/prs.hal-forms+json` and verify the response media type.
2. Parse `_links` and `_templates`; if templates are invalid, display an unsupported state.
3. Allow selecting a template by key or title, applying the default rule when appropriate.
4. Determine target from `template.target`, or from `self.href` when target is absent.
5. Build controls from properties, initial values, required, readOnly, type, and constraints.
6. Fetch remote options when needed and handle selectedValues along with selection limits.
7. Validate data on the client to improve user experience.
8. Serialize the request according to method and contentType; use query strings for bodyless methods.
9. Send the request with appropriate headers and handle the returned status/body.
10. Read the new representation and update links/templates to reflect the current state.
11. Test error cases, new templates, new properties, and remote options.

A HAL-FORMS client uses runtime metadata to turn affordances into executable actions. When the client reads templates accurately, builds forms from properties, and sends requests using the published target, method, and content type, the UI can adapt to API state without hardcoding every operation. The server still retains final authority over validation, state, and security.

## References

- [Spring HATEOAS – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [HAL-FORMS Media Type specification](https://rwcbook.com/hal-forms/)
- [HAL Explorer – HAL-FORMS support](https://toedter.github.io/hal-explorer/snapshot/reference-doc/)
- [RFC 6570 – URI Template](https://www.rfc-editor.org/rfc/rfc6570)
# HAL-FORMS client

HAL-FORMS helps clients discover actions published by an API directly inside the representation. In addition to data and HAL links in `_links`, the response can contain `_templates` describing how to submit an action such as `POST`, `PUT`, or `PATCH`, the target URI, request media type, and input fields.

A HAL-FORMS client reads the template, selects the right action, collects values for properties, and sends a request to the target published by the server. Thus, the client does not have to guess the update endpoint, HTTP method, or request body field names. Spring HATEOAS provides client-side support components such as `HypermediaWebClientConfigurer`, `LinkDiscoverer`, and `Traverson`; selecting templates, rendering forms, and building payloads remain part of client application logic.

## What Does a HAL-FORMS client Do?

Suppose a client needs to update an employee profile. With a conventional API, the client might need to know in advance that:

- The update URI is `/api/employees/{id}`.
- It must send HTTP `PUT`.
- The request body contains the fields `firstName`, `lastName`, and `role`.
- The request uses `application/json`.

If the API changes the URI or input field names, a client that hardcodes these rules may break. HAL-FORMS shifts part of the action description into the response. The client discovers the template from the current resource and uses the supplied metadata.

General workflow:

```mermaid
flowchart TD
    A[GET resource with Accept HAL-FORMS] --> B[Read _links and _templates]
    B --> C[Select matching template]
    C --> D[Read method, target, contentType]
    D --> E[Read properties and collect values]
    E --> F[Validate input on client]
    F --> G[Send request per template]
    G --> H{HTTP response}
    H -->|2xx| I[Read representation or navigate further]
    H -->|4xx| J[Display error and validation]
```

The client still needs to understand the business meaning of the actions it supports. HAL-FORMS helps discover how to invoke them and the input structure at runtime; it does not decide which action the user ought to pick.

## Requesting the Right Media Type

HAL-FORMS uses the media type:

```http
application/prs.hal-forms+json
```

The client requests a HAL-FORMS representation via the `Accept` header:

```http
GET /api/employees/42 HTTP/1.1
Accept: application/prs.hal-forms+json
Accept-Language: vi
```

`Accept` specifies the format the client wants to receive. `Accept-Language` can be used so the server returns localized titles, prompts, and placeholders if the application has configured resource bundles.

HAL-FORMS is an independent extension of HAL. Clients need to distinguish `application/hal+json` from `application/prs.hal-forms+json`: a standard HAL response has `_links` and may have `_embedded`; a HAL-FORMS response adds `_templates` to describe actions. If a client only requests `application/hal+json`, it should not assume the response will include form templates.

## Reading the `_templates` Structure

An employee response example might look like:

```json
{
  "id": "42",
  "firstName": "An",
  "lastName": "Nguyen",
  "role": "ENGINEER",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/employees/42"
    }
  },
  "_templates": {
    "default": {
      "title": "Update employee",
      "method": "put",
      "contentType": "application/json",
      "properties": [
        {
          "name": "firstName",
          "required": true,
          "type": "text"
        },
        {
          "name": "lastName",
          "required": true,
          "type": "text"
        },
        {
          "name": "role",
          "required": true,
          "type": "text",
          "options": {
            "inline": ["ENGINEER", "MANAGER", "DESIGNER"]
          }
        }
      ]
    }
  }
}
```

`_templates` is an object containing one or more templates. Each template describes an affordance published by the server. When there is only one template, HAL-FORMS requires the name `default`. When there are multiple affordances, templates are usually named after the corresponding affordance or controller method, unless explicitly named by the application.

Key template attributes:

| Attribute | Meaning to the client |
|---|---|
| `title` | Human-readable name for displaying the action |
| `method` | HTTP method to use, e.g., `post`, `put`, `patch` |
| `target` | URI receiving the request; may be absent if the target is the link the affordance is attached to |
| `contentType` | Request body media type when published by the server |
| `properties` | List of fields the client can or must send |

When `target` is absent, the client uses the `href` of the link the template is attached to, typically `_links.self.href`. When `contentType` is absent, the client uses the default media type specified by the API contract or configured for the endpoint; do not infer media types solely from property names.

## Reading Property Metadata

Each element in `properties` describes an input field. The client can use metadata to build forms, show guidance, and validate data before submitting.

| Attribute | How the client can use it |
|---|---|
| `name` | Field name in the payload sent to the server |
| `required` | Marks the field as required |
| `readOnly` | Displays without allowing edits if `true` |
| `type` | Selects input type, e.g., `text`, `email`, `date`, `number` |
| `prompt` | Human-readable label for the field |
| `placeholder` | Format hint or sample value |
| `regex` | Validates string format against the published pattern |
| `min`, `max` | Numeric bounds or range limits |
| `minLength`, `maxLength` | String length limits |
| `options` | Static list of choices or remote choice source |

Spring HATEOAS can generate some metadata from the input type, Jackson, and Bean Validation. For example, `@Email` can map to input type `email`, `@Pattern` to `regex`, `@NotNull` to `required`, and numeric/length constraints can produce `min`, `max`, `minLength`, or `maxLength`. Attributes with default values may be omitted from the response; clients should apply HAL-FORMS defaults instead of treating absent attributes as format errors.

A property with `options.inline` provides a list of values directly in the response. `options` can also point to a remote resource for the client to load dynamic choices. Clients should support both forms if the API contract uses them.

Metadata helps the client provide a better input experience, but the server remains the final validator. Data can be altered after client checks or submitted directly without a form UI.

## Selecting the Right Template

A resource can publish multiple templates, for example:

- `default`: full profile replacement via `PUT`.
- `partiallyUpdateEmployee`: partial update via `PATCH`.
- `deleteEmployee`: delete action if the API publishes the corresponding affordance.

Clients must select a template based on user intent and supported application capabilities. Do not always pick `default` if a response contains multiple templates with different meanings.

Example reading the `default` template using Jackson `JsonNode`:

```java
JsonNode document = ...;

JsonNode templates = document.path("_templates");
JsonNode updateTemplate = templates.path("default");

if (updateTemplate.isMissingNode()) {
    throw new IllegalStateException("API does not publish a default update template");
}

String method = updateTemplate.path("method").asText();
JsonNode properties = updateTemplate.path("properties");
```

If the client needs to present choices, iterate over `templates.fieldNames()` and build an action list from template names along with `title`, `method`, and corresponding metadata. Do not assume every API only has one template.

## Configuring WebClient to Read Hypermedia

Spring HATEOAS provides `HypermediaWebClientConfigurer` to register the encoders and decoders required for the hypermedia media types supported by the application. You can configure a `WebClient.Builder` as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.client.HypermediaWebClientConfigurer;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class HypermediaClientConfiguration {

    @Bean
    WebClient.Builder hypermediaWebClientBuilder(
            HypermediaWebClientConfigurer configurer
    ) {
        return configurer.registerHypermediaTypes(WebClient.builder());
    }
}
```

Then inject the builder and create the client:

```java
@Service
public class EmployeeApiClient {

    private final WebClient webClient;

    public EmployeeApiClient(WebClient.Builder builder) {
        this.webClient = builder
                .baseUrl("https://api.example.com")
                .build();
    }
}
```

With Spring Boot, you can register a `WebClientCustomizer` to apply `configurer.registerHypermediaTypes(...)` to Boot's auto-configured builder. This is useful when an application has multiple WebClients that all need hypermedia support.

## Loading a HAL-FORMS Document with WebClient

The client can read the response as a `JsonNode` for flexible access to `_links` and `_templates`:

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpHeaders;
import reactor.core.publisher.Mono;

public Mono<JsonNode> loadEmployeeForm(URI employeeUri) {
    return webClient.get()
            .uri(employeeUri)
            .accept(MediaTypes.HAL_FORMS_JSON)
            .header(HttpHeaders.ACCEPT_LANGUAGE, "vi")
            .retrieve()
            .bodyToMono(JsonNode.class);
}
```

`MediaTypes.HAL_FORMS_JSON` is Spring HATEOAS's media type constant. If a client uses a plain `WebClient` without a hypermedia configurer, Jackson can still read plain JSON, but configuring `HypermediaWebClientConfigurer` ensures full codec support for hypermedia representations and Spring HATEOAS model types.

## Resolving Target and Request Metadata

The client needs to obtain the target URI from the template. According to HAL-FORMS, `target` only appears when the affordance points to a different URI from the link it is attached to. If `target` is absent, the client uses the `href` of the corresponding link.

```java
JsonNode template = document.path("_templates").path("default");

String target = template.path("target").asText();
if (target.isBlank()) {
    target = document.path("_links").path("self").path("href").asText();
}

if (target.isBlank()) {
    throw new IllegalStateException("HAL-FORMS document has no target or self link");
}

HttpMethod method = HttpMethod.valueOf(
        template.path("method").asText().toUpperCase(Locale.ROOT)
);

String contentTypeValue = template.path("contentType").asText();
```

If `target` is a relative URI, the client must resolve it against the fetched document's URI. If `target` is an absolute URI, it can be used directly after verifying the host and scheme fall within allowed boundaries. Never forward credentials or tokens to another host merely because a response contains a link to that host.

If the template omits `contentType`, the client uses the default media type agreed upon with the API. In the next example, the API specifies JSON as the default when this attribute is absent. For other APIs, derive the rule from the corresponding contract.

## Building the Payload and Sending the Request

The outgoing payload contains only data matching the properties described by the template. The client does not send `_templates` or `_links` objects back as part of the request body.

Example where the API specifies JSON when `contentType` is not published:

```java
import java.net.URI;
import java.util.Locale;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.hateoas.MediaTypes;
import reactor.core.publisher.Mono;

public Mono<Void> submitUpdate(JsonNode document, URI documentUri) {
    JsonNode template = document.path("_templates").path("default");

    String targetValue = template.path("target").asText();
    if (targetValue.isBlank()) {
        targetValue = document.path("_links").path("self").path("href").asText();
    }
    if (targetValue.isBlank()) {
        return Mono.error(new IllegalStateException("Missing target and self link"));
    }

    URI target = documentUri.resolve(targetValue);
    HttpMethod method = HttpMethod.valueOf(
            template.path("method").asText().toUpperCase(Locale.ROOT));

    String contentTypeValue = template.path("contentType").asText();
    MediaType contentType = contentTypeValue.isBlank()
            ? MediaType.APPLICATION_JSON
            : MediaType.parseMediaType(contentTypeValue);

    Map<String, Object> payload = Map.of(
            "firstName", "An",
            "lastName", "Nguyen",
            "role", "MANAGER"
    );

    return webClient.method(method)
            .uri(target)
            .contentType(contentType)
            .accept(MediaTypes.HAL_FORMS_JSON)
            .bodyValue(payload)
            .retrieve()
            .toBodilessEntity()
            .then();
}
```

This example uses a `Map` to illustrate a payload built from template property names. Real applications should convert form data into a DTO or structure matching the `contentType` published by the server. If a template uses a media type other than JSON, the client must choose the corresponding body encoder rather than always calling `bodyValue(Map)`.

`Accept` on the outgoing request specifies the response format the client wants to receive. If the update endpoint returns `204 No Content`, an empty response body is expected. If the endpoint returns a new representation, use `bodyToMono(JsonNode.class)` or a suitable model type instead of `toBodilessEntity()`.

## Supporting Input and Validation in the Client UI

The client can build a dynamic form by iterating over `properties`:

```java
JsonNode properties = template.path("properties");

for (JsonNode property : properties) {
    String name = property.path("name").asText();
    String type = property.path("type").asText("text");
    boolean required = property.path("required").asBoolean(false);
    boolean readOnly = property.path("readOnly").asBoolean(false);
    String prompt = property.path("prompt").asText(name);
    String placeholder = property.path("placeholder").asText("");

    // Use metadata to create the appropriate input in the UI.
}
```

Examples of rendering behavior:

- `type=email`: use an email input and perform basic format checks.
- `type=date`: display a date picker.
- `required=true`: mark the field as required.
- `readOnly=true`: display the value without allowing edits.
- `regex`, `min`, `max`, `minLength`, `maxLength`: support pre-submission checks.
- `options.inline`: display the available list of choices.
- `options.link`: fetch the list of choices from the designated resource.

The client should preserve the user's entered values when the server returns a validation error, display an appropriate message, and let the user correct the input. Never use client-side validation as a reason to skip server-side checks; the server must always validate requests independently.

## Handling Multiple Templates and Action Types

A response can contain multiple templates, such as `default` for PUT and `partiallyUpdateEmployee` for PATCH. Clients should build a list of actions from `_templates` rather than assuming there is only a single template.

| Template | Method | Purpose | Typical input |
|---|---|---|---|
| `default` | `put` | Replace editable representation | Required fields of the resource |
| `partiallyUpdateEmployee` | `patch` | Partial update | Optional fields |
| `createEmployee` | `post` | Create new resource | Initialization fields |

The template name is an identifier for the client to select an affordance. Do not infer the method solely from the template name; always read `method` from metadata. Likewise, do not infer `target` from paths or IDs; use the published target or link.

## Using Traverson and LinkDiscoverer

Spring HATEOAS provides client utilities to assist with hypermedia navigation:

- `Traverson` follows chains of link relations from an entry point to a target resource. It fits well when clients navigate by relation instead of manually concatenating URIs.
- `LinkDiscoverer` finds links by relation inside a representation. It can extract `self`, `orders`, or custom relations.
- `HypermediaWebClientConfigurer` registers hypermedia encoders/decoders for `WebClient`.
- `HypermediaRestTemplateConfigurer` registers hypermedia support for `RestTemplate`.

Link navigation utilities do not automatically replace `_templates` handling logic. The client still needs to inspect templates to obtain method, target, content type, and input properties, and then construct the request. `Traverson` helps find the path to a resource; HAL-FORMS templates help understand what actions can be performed on that resource.

Example `Traverson` following relations in a HAL API:

```java
Traverson traverson = new Traverson(
        URI.create("https://api.example.com/api/"),
        MediaTypes.HAL_JSON
);

String customerName = traverson
        .follow("orders", "customer")
        .toObject("$.displayName");
```

This example illustrates following link relations. When you need to read HAL-FORMS and submit templates, use an HTTP client configured for hypermedia and process `_templates` as shown in earlier sections.

## Security and Reliability of Metadata

HAL-FORMS describes actions published by the server, but clients must enforce safety policies when consuming metadata:

1. Only send requests to permitted schemes and hosts; never automatically send tokens or cookies to unfamiliar hosts.
2. Only allow HTTP methods that the client permits in the application.
3. Verify that `target` resolved to a valid URI before sending requests.
4. Do not submit sensitive data in fields not defined in the template or outside the action's purpose.
5. Do not treat `required`, `regex`, or `readOnly` as security boundaries; the server must still authenticate, authorize, and validate.
6. Handle HTTP errors, timeouts, redirects, and template changes cleanly.

Seeing an affordance on the client does not guarantee the user has permission to execute it at submission time. Permissions can change between loading the form and submitting it. The server makes the final decision.

## Testing a HAL-FORMS client

Tests should confirm the client requests the right media type, chooses the right template, resolves targets, sends the expected method/content type, and builds payloads from properties. You can use `MockWebServer`, WireMock, or a test HTTP server to inspect actual requests.

Scenarios to verify:

| Scenario | Expected result |
|---|---|
| Response has one `default` template | Client selects that template |
| Response has multiple templates | Client selects based on user action |
| `target` is absent | Client uses `self.href` of the link carrying the affordance |
| `target` is a relative URI | Client resolves it against the document URI |
| `contentType` is present | Request uses the published media type |
| `contentType` is absent | Client uses the agreed default |
| Required property is missing a value | UI reports error before sending or server returns validation error |
| Property has remote options | Client fetches the option list via the link |
| Server returns `400` or `422` | Client displays errors and preserves user input |
| Server returns `204` | Client handles the empty response cleanly |

Simple test example with `WebTestClient` when verifying that the test client can decode a hypermedia model:

```java
@SpringBootTest
@AutoConfigureWebTestClient
class EmployeeHypermediaClientTest {

    @Autowired
    WebTestClient.Builder builder;

    @Autowired
    HypermediaWebTestClientConfigurer configurer;

    @Test
    void requestsHalFormsRepresentation() {
        WebTestClient client = builder.apply(configurer).build();

        client.get()
                .uri("/api/employees/42")
                .accept(MediaTypes.HAL_FORMS_JSON)
                .exchange()
                .expectStatus().isOk()
                .expectHeader().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON)
                .expectBody()
                .jsonPath("$._links.self.href").exists()
                .jsonPath("$._templates.default.method").isEqualTo("put");
    }
}
```

This test confirms the server provides a HAL-FORMS document per the contract. For a real client service, add HTTP stub tests to confirm the PUT/PATCH requests produced by the client have the right URI, method, content type, and body.

## Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Sending `Accept: application/hal+json` while expecting `_templates` | Server may return HAL without form metadata | Request `application/prs.hal-forms+json` |
| Assuming the template is always named `default` | Cannot select affordances when multiple templates exist | Inspect `_templates` and choose by name/meaning |
| Assuming `target` is always present | Client fails to send requests even when affordance is on self link | Use `self.href` when `target` is absent |
| Hardcoding PUT | Ignores the method published by the server | Read `method` from the template |
| Always assuming JSON | Sends the wrong request media type | Read `contentType` or use the agreed default |
| Sending the entire document as the body | Mixes hypermedia metadata into business input | Only send a payload matching the template's properties |
| Treating metadata as security validation | Forged requests can bypass the client | Validate and authorize on the server |
| Using Traverson as a form engine | Fails to handle methods and input templates | Use Traverson for navigation, handle `_templates` separately |
| Forwarding credentials to untrusted targets | Risks leaking tokens or cookies | Verify origins and credential policies |

## HAL-FORMS client Implementation Workflow

1. Configure `WebClient` or `RestTemplate` with a Spring HATEOAS hypermedia configurer.
2. Send requests with `Accept: application/prs.hal-forms+json`.
3. Read `_links` and `_templates` from the response.
4. Select the template matching the action the user or workflow needs to perform.
5. Read `method`, `target`, `contentType`, and `properties`.
6. Resolve target if it is a relative URI; check origin and method before sending.
7. Collect inputs, applying metadata for UI rendering and client-side validation.
8. Build a payload containing only submitted properties and encode according to content type.
9. Send the request, handle success or error responses, and continue navigating along new links.

## Conclusion

A HAL-FORMS client reads `_templates` to discover actions, methods, targets, media types, and input fields published by the server. Spring HATEOAS supports client integration via `HypermediaWebClientConfigurer`, `LinkDiscoverer`, `Traverson`, and other client/test configurers. The client still remains responsible for selecting templates, building UIs, constructing payloads, and sending requests according to metadata, while verifying targets, protecting credentials, and handling validation on both sides. By navigating via links and submitting via templates, clients can adapt much more smoothly to changes in API endpoints and inputs.

## References

- [Spring HATEOAS Reference – HAL-FORMS](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal-forms): template structure, property attributes, options, and affordances.
- [Spring HATEOAS Reference – Client-side Support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client): `Traverson`, `LinkDiscoverer`, `HypermediaWebClientConfigurer`, `WebTestClient`, and `RestTemplate`.
- [HAL-FORMS Specification](https://rwcbook.github.io/hal-forms/): formatting rules for `_templates` and property metadata.
