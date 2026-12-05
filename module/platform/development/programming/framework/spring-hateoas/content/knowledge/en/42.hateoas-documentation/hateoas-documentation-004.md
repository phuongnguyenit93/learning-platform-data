# Media Type Documentation

## Objectives

After this lesson, you will be able to document media types for a REST API using Spring HATEOAS, describe the representations that endpoints provide and accept, distinguish HAL, HAL-FORMS, plain JSON, and Problem Details, explain content negotiation via `Accept` and `Content-Type`, advertise profiles and link metadata, write OpenAPI examples, and test media type contracts using MockMvc.

## 1. Why do media types need to be documented?

A media type tells clients how to interpret the contents of an HTTP body. A plain JSON response and a HAL response can both be parsed into a JSON object, but their structure and semantics are different.

Plain JSON example:

```json
{
  "id": "order-42",
  "status": "PENDING"
}
```

HAL representation:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "collection": {
      "href": "/orders"
    }
  }
}
```

If the server returns HAL while the documentation only states that the endpoint returns `application/json`, clients may not know that `_links` is part of the contract and may not know which relations to follow. Conversely, if the documentation describes HAL while the server actually returns plain JSON, clients may look for `_links` and fail.

Media type documentation must answer:

- Which representation does the endpoint return?
- With which `Accept` header can clients request that representation?
- Which media type is used to send the request body?
- What is the actual response `Content-Type`?
- Does the body follow HAL, HAL-FORMS, or a custom JSON schema?
- Which link relations, affordances, and profiles are advertised?
- How does the server respond when the client sends an unsupported media type?
- Which media types can different client versions rely on to distinguish representations?

With Spring HATEOAS, media types are part of the hypermedia contract. Documentation must describe both the body structure and how clients discover resources and actions.

## 2. Distinguishing media type, Accept, and Content-Type

Three concepts often appear together but serve different roles.

| Concept | Location | Meaning |
|---|---|---|
| Media type | Format contract | Name of the content type such as `application/hal+json` |
| `Accept` | Request header | Client declares which response media types it can handle |
| `Content-Type` | Request or response header | Media type of the body currently being sent |

Example of a client requesting a HAL representation:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
```

Server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
```

Here, `Accept` states that the client wants to receive HAL; `Content-Type` confirms that the server actually returned HAL.

For an order creation request, the body can be plain JSON while the response is HAL:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "customerId": "customer-7",
  "note": "Deliver after 5 PM"
}
```

The two headers describe two different directions:

- `Content-Type: application/json` describes the request body sent by the client.
- `Accept: application/hal+json` describes the response the client wants to receive.

Do not record a single shared media type for both request and response if the two bodies have different formats.

## 3. Common media types in Spring HATEOAS APIs

An API can use multiple media types depending on the representation kind.

| Media type | Purpose | Notable structure |
|---|---|---|
| `application/hal+json` | Hypermedia JSON per HAL | `_links`, `_embedded` |
| `application/prs.hal-forms+json` | Hypermedia JSON with form templates per HAL-FORMS | `_links`, `_templates` |
| `application/json` | Plain JSON, typically used for request DTOs or non-hypermedia data | Fields per API schema |
| `application/problem+json` | Problem Details for HTTP API errors | `type`, `title`, `status`, `detail`, `instance` |
| `application/vnd.acme.order-v2+json` | Example vendor-specific media type defined by the API | Depends on custom contract |

In Spring HATEOAS, you can use the constants:

- `MediaTypes.HAL_JSON` and `MediaTypes.HAL_JSON_VALUE`.
- `MediaTypes.HAL_FORMS_JSON` and `MediaTypes.HAL_FORMS_JSON_VALUE`.

For Problem Details, Spring Framework provides `MediaType.APPLICATION_PROBLEM_JSON`.

Do not treat all JSON as the same representation. The media type must describe the semantics and structure clients need to understand, not merely serialization syntax.

## 4. Documenting HAL representations

HAL defines conventions for representing links and embedded resources in JSON. Two important sections are:

- `_links`: link relations leading to other resources or capabilities.
- `_embedded`: resources embedded in the current representation.

Example documenting an order resource:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "collection": {
      "href": "/orders"
    },
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel"
    }
  }
}
```

When describing this representation, documentation should state:

1. The response media type is `application/hal+json`.
2. `id`, `status`, and `total` are data properties of the order.
3. `self` points to the current order itself.
4. `collection` points to the order collection.
5. The extension relation `https://api.example.com/rels/cancel` describes the ability to cancel the order when the link appears.
6. The `cancel` link may be absent when the order's state or the principal's permissions do not allow it.

Do not merely list relation names. Describe semantics, targets, the HTTP method if the client needs to perform an operation, appearance conditions, and expected responses.

### 4.1. Describing `_embedded`

A HAL collection can embed items:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "order-42",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "/orders/order-42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders"
    },
    "next": {
      "href": "/orders?page=1"
    }
  }
}
```

Documentation should define the `orders` relation used inside `_embedded`, the item schema, links present on each item, and how pagination works. Do not assume embedded relation names always match Java class names or repository names.

### 4.2. Describing link metadata

A HAL link can include metadata beyond `href`, such as `type`, `title`, `hreflang`, `templated`, or `deprecation` depending on conventions and libraries.

Example:

```json
{
  "_links": {
    "invoice": {
      "href": "/orders/order-42/invoice",
      "type": "application/pdf",
      "title": "PDF Invoice"
    }
  }
}
```

`type` on a link is a media type hint for the target. It is not the `Content-Type` of the current response, nor does it prove the actual target always returns PDF. Documentation should describe the media types the target supports, and clients must still verify `Content-Type` when calling the link.

## 5. Documenting HAL-FORMS representations

HAL-FORMS extends hypermedia descriptions with form templates. Clients can discover the fields and methods needed to send a request.

Example representation with a template to update an order:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    }
  },
  "_templates": {
    "default": {
      "title": "Update order",
      "method": "PATCH",
      "contentType": "application/merge-patch+json",
      "properties": [
        {
          "name": "note",
          "prompt": "Delivery note",
          "required": false
        }
      ]
    }
  }
}
```

When documenting HAL-FORMS, describe:

- That the response media type is `application/prs.hal-forms+json`.
- What template names such as `default` mean.
- That `method` is the HTTP method the client must send.
- That `contentType` is the media type of the request body constructed from the template.
- For each property, its `name`, `prompt`, `required`, data type, and validation rules.
- Conditions under which templates appear or are hidden.
- Successful or error responses after submission.

Do not assume every HAL-FORMS representation has `_templates`. Templates only appear when the API advertises the corresponding affordance. If a client only accepts HAL JSON, do not require it to look for `_templates`.

## 6. Declaring media types in Spring MVC

Spring MVC lets you declare response media types with `produces` and request body media types with `consumes`.

Example endpoint returning HAL:

```java
import java.util.UUID;

import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(
            value = "/orders/{id}",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public OrderModel getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }
}
```

`produces` helps Spring select a handler matching `Accept`. It also makes explicit in the source code that the endpoint commits to returning HAL JSON.

Example endpoint accepting JSON and returning HAL:

```java
import jakarta.validation.Valid;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping(
        value = "/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaTypes.HAL_JSON_VALUE
)
public ResponseEntity<OrderModel> createOrder(
        @Valid @RequestBody CreateOrderRequest request) {

    Order created = orderService.create(request);
    OrderModel model = assembler.toModel(created);

    return ResponseEntity
            .created(model.getRequiredLink(IanaLinkRelations.SELF).toUri())
            .body(model);
}
```

The example assumes `OrderModel`, `OrderModelAssembler`, `OrderService`, and `CreateOrderRequest` are already defined. `consumes` and `produces` describe the two independent bodies of request and response.

If an endpoint supports multiple representations, you can declare multiple media types:

```java
@GetMapping(
        value = "/orders/{id}",
        produces = {
                MediaTypes.HAL_JSON_VALUE,
                MediaTypes.HAL_FORMS_JSON_VALUE
        }
)
public OrderModel getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}
```

Mapping multiple `produces` values is only accurate when the application actually has converters and hypermedia configuration to write each media type. Do not advertise HAL-FORMS merely by adding the constant to the annotation.

## 7. Configuring hypermedia format support

Spring HATEOAS provides a mechanism to register support for hypermedia formats. An explicit configuration can look like this:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = {
        HypermediaType.HAL,
        HypermediaType.HAL_FORMS
})
public class HypermediaConfiguration {
}
```

Actual configuration depends on the Spring Boot version, Spring HATEOAS version, and registered message converters. Some Boot applications auto-configure HAL. Before adding `@EnableHypermediaSupport`, inspect active converters to avoid duplicate or conflicting configuration.

API documentation should clearly record which formats are supported in the deployment environment. Controller annotations alone are not enough to prove a converter can serialize representations into that media type.

## 8. Content negotiation and possible outcomes

Clients can send multiple media types in `Accept`, with quality factors:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json, application/prs.hal-forms+json;q=0.8
```

The server selects a representation supported by both the endpoint and converter, following content negotiation rules. Documentation needs to describe:

- The default media type if the client sends no `Accept` or sends `*/*`.
- Supported media types and precedence order if the API has specific rules.
- Behavior when no matching representation exists.
- Request headers that vary the response variant.

If a client requests XML while the endpoint only provides HAL, the server typically returns `406 Not Acceptable`.

```http
GET /orders/42 HTTP/1.1
Accept: application/xml
```

If an endpoint only accepts JSON but the client sends a `text/plain` body, the server typically returns `415 Unsupported Media Type`.

```http
POST /orders HTTP/1.1
Content-Type: text/plain
Accept: application/hal+json

order-42
```

Documentation should clearly distinguish:

| Status | Cause |
|---|---|
| 406 Not Acceptable | Server does not provide a representation matching `Accept` |
| 415 Unsupported Media Type | Server does not accept the request body media type via `Content-Type` |

If the API standardizes errors with Problem Details, also describe the `application/problem+json` error media type and how it is negotiated when the request `Accept` header only lists HAL. Do not promise that every error returns Problem Details unless error negotiation and security filters are configured to do so.

## 9. Profiles and representation semantics

A media type describes representation format; a profile can further describe semantics or conventions applied to that representation.

RFC 6906 defines the `profile` link relation and how profiles point to a profile URI. For example, a response can advertise a profile via an HTTP Link header:

```http
Content-Type: application/hal+json
Link: <https://api.example.com/profiles/order>; rel="profile"
```

A profile can define:

- Meanings of data properties.
- The relation vocabulary used by the API.
- Rules for handling links and embedded resources.
- States or affordances that may appear.
- Additional constraints on the representation.

A profile does not replace the media type. `application/hal+json` still describes HAL syntax and conventions; the profile URI adds order domain semantics.

Some systems use the `profile` parameter on the media type per RFC 6906. Only advertise this form if the server, converters, proxies, and clients actually support that negotiation style. Otherwise, using a Link header `rel="profile"` is a clear way to advertise it without creating an unhandled media type variant.

Clients that do not understand a profile need safe fallback behavior. Profile documentation should have a stable URI, accessible content, and compatibility rules when the profile is extended.

## 10. Vendor-specific media types and versioning

An API can define its own media type to signify a domain-specific or versioned representation:

```http
Accept: application/vnd.acme.order-v2+json
```

If choosing this approach, documentation must specify:

- Exact media type name and how its vocabulary is registered or managed.
- Body structure and semantics of each field.
- Whether the underlying hypermedia format is HAL or not.
- Which converter serializes and deserializes the representation.
- Behavior when a client sends an unsupported version media type.
- How versioning combines with `Accept`, URIs, or request headers.

Do not invent a vendor media type and assume the default HAL converter will recognize it. Spring HATEOAS converters are typically configured for known hypermedia media types. A new media type may require a dedicated converter or custom configuration.

If versions are selected by URI such as `/v1/orders` and `/v2/orders`, both endpoints can still return `application/hal+json`. The version lives in the URI; the media type describes the format. Documentation must clarify both dimensions so clients do not confuse versioning with representation format.

## 11. Advertising media types in OpenAPI

OpenAPI describes request and response media types inside the `content` property. Abbreviated example:

```yaml
paths:
  /orders/{id}:
    get:
      summary: Get order
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        "200":
          description: HAL representation of the order
          content:
            application/hal+json:
              schema:
                $ref: "#/components/schemas/OrderHal"
              examples:
                pendingOrder:
                  value:
                    id: order-42
                    status: PENDING
                    _links:
                      self:
                        href: /orders/order-42
                      collection:
                        href: /orders
        "404":
          description: Order not found
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    OrderHal:
      type: object
      properties:
        id:
          type: string
        status:
          type: string
        _links:
          type: object
          additionalProperties: true
    Problem:
      type: object
      required:
        - type
        - title
        - status
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
```

This is a skeleton example. An actual HAL schema should explicitly describe link objects, embedded relations, and extension properties per API. `additionalProperties: true` keeps the example brief, but does not replace a schema detailed enough for client generators or validators.

For an order creation endpoint, declare request and response separately:

```yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        $ref: "#/components/schemas/CreateOrderRequest"
responses:
  "201":
    description: Order created
    headers:
      Location:
        description: URI of the newly created resource
        schema:
          type: string
          format: uri-reference
    content:
      application/hal+json:
        schema:
          $ref: "#/components/schemas/OrderHal"
```

OpenAPI `content` explicitly documents media types for tooling and client generators. Meanwhile, an OpenAPI Link Object describes relationships between operations in the OpenAPI document; it does not replace HAL `_links` returned by the server at runtime. Documentation should distinguish these two concepts.

## 12. Documenting relations and affordances alongside media types

The media type tells how to read a representation, while relations and affordances tell what the client can navigate to or perform.

For each important relation, create a table:

| Relation | Target | When present | Meaning |
|---|---|---|---|
| `self` | Current order | Whenever the resource is returned | Read the order representation |
| `collection` | `/orders` | When the collection is discoverable | Access the collection of orders |
| `cancel` | Order cancellation endpoint | When the order can still be cancelled and principal has permission | Submit a cancellation request |
| `invoice` | Invoice resource | When the invoice has been issued and principal is permitted to view it | Download or view the invoice |

If a relation is an extension URI, publish the relation URI and semantic documentation. Do not merely write a short name like `cancel` if it could collide in meaning across APIs.

If the API advertises affordances via HAL-FORMS or other metadata, documentation should specify the method, request media type, fields, validation, and appearance conditions. Clients must still handle actual response status codes because state and permissions can change between reading the representation and invoking the action.

## 13. Example of complete endpoint documentation

An endpoint documentation section should consolidate information so client developers can implement integrations without guessing.

### GET /orders/{id}

**Purpose:** Retrieve an order and its currently available hypermedia relationships.

**Request headers:**

| Header | Value | Required |
|---|---|---|
| `Accept` | `application/hal+json` | Recommended |
| `Authorization` | Bearer token per API security scheme | Per endpoint policy |

**Response 200:**

- `Content-Type: application/hal+json`.
- Body follows HAL.
- `self` always points to the current order.
- `cancel` only appears when state and permissions allow.
- `invoice` only appears when the invoice is available and the principal is authorized to view it.

**Error responses:**

| Status | Media type | Meaning |
|---|---|---|
| 401 | `application/problem+json` | Unauthenticated |
| 403 | `application/problem+json` | Insufficient permissions |
| 404 | `application/problem+json` | Order not found |
| 406 | Per error negotiation contract | Requested `Accept` is not supported |

**Example request:**

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
Authorization: Bearer <access-token>
```

**Example response:**

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "collection": {
      "href": "/orders"
    },
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel"
    }
  }
}
```

**Client rules:** Look up relations by documented names; do not build URIs from IDs; ignore unknown relations; handle optional links that may be absent; always check the response when following a link.

## 14. Documenting media types for clients and SDKs

Client-facing documentation must explain both syntax and behavior.

For each media type, provide:

- Full media type name, including suffixes and parameters if any.
- Role: request body, response body, or both.
- Supported endpoints and required headers.
- Schema and realistic JSON examples.
- Important relations and their semantics.
- Rules for embedded resources and pagination.
- Affordances or templates that may appear.
- How to handle unknown relations or extensions.
- Negotiation errors such as 406 and 415.
- Associated profile URIs, versions, or vocabularies.

SDKs should allow explicit `Accept` configuration and not assume every response is plain JSON. If an SDK only supports one media type, documentation must state that limitation clearly. If clients use generated models, specify how to handle links and extension relations that code generators may not know upfront.

Do not require clients to hard-code individual resource URIs when the API already advertises relations for navigation. Documentation can show sample URIs for illustration, but must make clear that actual URIs come from the `href` in responses.

## 15. Testing media type documentation with MockMvc

Documentation is only valuable when actual responses match what is published. MockMvc can verify mappings, media types, and representation structure.

Example testing HAL:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@Test
void documentsAndReturnsHalRepresentation() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").exists())
            .andExpect(jsonPath("$._links.self.href").exists());
}
```

Test HAL-FORMS if the endpoint commits to supporting it:

```java
@Test
void returnsHalFormsForSupportedAcceptHeader() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_FORMS_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_FORMS_JSON));
}
```

Only assert `_templates` when the fixture and endpoint actually advertise form templates. If the endpoint has no affordances, a HAL-FORMS response may not contain `_templates`.

Testing unsupported response media type:

```java
import org.springframework.http.MediaType;

@Test
void rejectsUnsupportedResponseMediaType() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaType.APPLICATION_XML))
            .andExpect(status().isNotAcceptable());
}
```

Testing unsupported request body:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
void rejectsUnsupportedRequestMediaType() throws Exception {
    mockMvc.perform(post("/orders")
                    .contentType(MediaType.TEXT_PLAIN)
                    .accept(MediaTypes.HAL_JSON)
                    .content("order-42"))
            .andExpect(status().isUnsupportedMediaType());
}
```

These tests assume the controller declares `produces` and `consumes` properly, the corresponding converters are registered, and the test context includes the necessary services/assemblers. If the API standardizes 406/415 errors into Problem Details, add `Content-Type` and body assertions matching the error contract.

## 16. Testing media types and cache variation

If the same URI can return HAL or HAL-FORMS depending on `Accept`, the response should advertise `Vary: Accept` so caches distinguish variants.

Example:

```http
Vary: Accept
```

If the response also depends on a version or language header, `Vary` must include those headers per content negotiation policy. When versioning is in the URI path, the URI already distinguishes versions so there is no need to add a version header to `Vary` solely for path versioning.

Tests can verify:

```java
import org.springframework.http.HttpHeaders;

mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(header().string(
            HttpHeaders.VARY,
            org.hamcrest.Matchers.containsString("Accept")
    ));
```

`Vary` only distinguishes cache variants. It does not replace `Cache-Control: private` or `no-store` when representations depend on the principal or contain sensitive data.

## 17. Common mistakes when documenting media types

**Recording every response as `application/json`.** Clients do not know representations have HAL links or HAL-FORMS templates. Record the exact media type for each response.

**Confusing `Accept` with `Content-Type`.** Clients send the wrong header or server mappings mismatch. Document request body and response negotiation separately.

**Advertising HAL-FORMS without a converter.** The endpoint cannot serialize the promised media type. Check converters and test actual responses.

**Describing `_links` without explaining relations.** Clients see URIs but do not know semantics. Define relations, targets, appearance conditions, and operations.

**Treating `Link.type` as the `Content-Type` of the current response.** Clients may mis-handle representations. State clearly that `type` on a link is a target hint.

**Confusing Problem Details with HAL.** `application/problem+json` does not automatically contain `_links`. Document error representations and HAL resources separately.

**Using a vendor media type without configuring a converter.** The header might be declared in the mapping, but the body is not serialized as expected. Test the converter.

**Ignoring 406 and 415.** Clients do not know what errors occur when negotiation fails. Publish actual statuses and error media types.

**Not advertising profiles.** Clients do not understand extended domain semantics. Provide stable profile URIs and vocabulary documentation.

**Omitting `Vary: Accept`.** Caches may serve HAL to a HAL-FORMS request or vice versa. Verify cache variation.

**Updating only OpenAPI without checking runtime.** Spec and server can drift. Use contract tests to cross-check.

**Confusing OpenAPI Link Objects with HAL links.** One describes operation relationships inside an OpenAPI document; the other is sent by the server in runtime representations. Clarify the role of each.

## 18. Design principles

- Record exact media types for each request body and response body.
- Use `Accept` for response negotiation and `Content-Type` for the body being sent.
- Use `produces` and `consumes` to make the Spring MVC contract explicit.
- Describe HAL, HAL-FORMS, and Problem Details structures separately.
- Document relation semantics, embedded relations, affordances, and link metadata.
- Distinguish target `Link.type` from response `Content-Type`.
- Only advertise media types when converters actually support them.
- Publish profile URIs and vendor-specific media types along with semantics and compatibility rules.
- Describe 406, 415, and error media types.
- Use `Vary` when request headers change the representation.
- Synchronize OpenAPI with runtime responses.
- Test media types, body structures, relations, and cache headers with MockMvc or integration tests.

## Conclusion

Media type documentation defines how clients request, receive, and interpret API representations. With Spring HATEOAS, clearly describe HAL, HAL-FORMS, JSON requests, and Problem Details; distinguish `Accept` from `Content-Type`; explain relations, embedded resources, affordances, and profiles; and document 406/415 cases. `produces`, `consumes`, OpenAPI, and MockMvc help keep documentation synchronized with runtime. When media types and semantics are accurately described, clients can discover the API via hypermedia without relying on guessed URIs or JSON structures.

## References

- [Spring HATEOAS Reference – Hypermedia formats](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes)
- [Spring HATEOAS API – MediaTypes](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
- [JSON Hypertext Application Language (HAL) – Internet-Draft](https://datatracker.ietf.org/doc/html/draft-kelly-json-hal-11)
- [HAL-FORMS specification](https://rwcbook.github.io/hal-forms/)
- [RFC 6906 – The 'profile' Link Relation Type](https://www.rfc-editor.org/rfc/rfc6906.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 9110 – HTTP Semantics, Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12)
- [OpenAPI Specification – Media Types](https://spec.openapis.org/oas/latest.html#media-type-object)
