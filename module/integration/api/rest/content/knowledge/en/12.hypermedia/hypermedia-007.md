# Media Types, Profiles, and Representation Processing Conventions

## 1. Why Is a Plain JSON Representation Not Enough for Clients to Understand a REST API?

Suppose a client receives the following response:

~~~json
{
  "id": "ord-913",
  "status": "PENDING_PAYMENT",
  "customerId": "cus-41",
  "paymentUrl": "/api/orders/ord-913/payment"
}
~~~

This is valid JSON. Yet looking at JSON syntax alone, the client **cannot tell on its own**:

- Is **paymentUrl** a URI to GET for information, or a POST target to execute payment?
- When the order becomes **PAID**, is the payment URL still valid?
- Should **customerId** be appended manually to **/api/customers/**, or reached via a server-supplied link?
- Can the client use a uniform model to interpret domain-specific fields, or must it memorize custom conventions per endpoint?

**Hypermedia** solves a major part of this problem by embedding **links, link relations, and potentially permitted operations** inside the representation. However, merely having a field named **links** does not guarantee two systems will interpret it the same way. Clients need a **representation processing model**.

In the **INTEGRATION_API_REST** module, this topic bridges **resource and URI design**, HTTP methods/status codes, data contracts, caching, idempotency, authentication/authorization, OpenAPI, and testing with Java/Spring or equivalent technologies.

Three parts play distinct roles:

1. **Media type** identifies the **data format and baseline processing model** of a representation.
2. **Profile** adds **specialized conventions or constraints** on top of a representation that already has a media type, without altering the foundational semantics of that media type.
3. **Link relations and action semantics** help clients understand **how a link or operation relates** to the current resource and how to continue the business flow.

**Lesson goal:** design and consume hypermedia representations under an explicit contract, avoiding arbitrary meanings assigned to JSON field names or guessing URIs.

## 2. Distinguishing Resource, Representation, Media Type, Profile, and Affordance

A **resource** is a conceptual entity identified by a URI. A resource can have multiple **representations**: plain JSON, HAL JSON, XML, or HTML. In HTTP, clients do not receive "the resource itself"; they receive a representation matching their request and server policies.

| Concept | Role | Example |
|---|---|---|
| **Resource** | Logical entity with a URI | **/api/orders/ord-913** |
| **Representation** | Transmitted data describing resource state/capabilities | JSON body of the order |
| **Media type** | Rules for parsing and processing the representation | **application/json**, **application/hal+json** |
| **Profile** | Supplementary conventions for a set of representations | **https://api.example.test/profiles/order-v1** |
| **Link** | URI referencing a related resource | Link to customer or collection |
| **Link relation** | Meaning of the relationship from source to target | **self**, **collection**, **next**, or custom relation URI |
| **Affordance / action** | Specific interaction capability, possibly with method and inputs | "Cancel order" using **POST** with matching form/fields |
| **State transition** | Business state change resulting from an operation | **PENDING_PAYMENT → PAID** |

**Critical distinction:** links carry only an address and relation; **a link does not automatically specify POST/PATCH**, unless the hypermedia format or profile adds a published convention. Even a URI ending in **/cancel** does not prove whether DELETE, POST, or PATCH is appropriate.

### Hypermedia as the Engine of Application State

The **HATEOAS (Hypermedia as the Engine of Application State)** principle guides clients to:

1. Start from a known **entry point**.
2. Read the representation and valid links/actions.
3. Pick the next step by **relation/action semantics**, rather than guessing paths from IDs.
4. After each response, **read the updated state and affordances**, never assuming business state stays static.

This lets servers adjust certain URI layouts or navigation paths with less client impact, **provided clients genuinely follow links and understand stable relations**. Hypermedia does not eliminate the need for versioning, schemas, and compatibility testing.

## 3. Media Type Is the Baseline Processing Contract

HTTP uses **Content-Type** in responses to indicate the body's media type and **Accept** in requests to declare which media types the client accepts.

~~~http
GET /api/orders/ord-913 HTTP/1.1
Host: api.example.test
Accept: application/hal+json, application/json;q=0.6

~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{"id":"ord-913","_links":{"self":{"href":"/api/orders/ord-913"}}}
~~~

Here, the client prefers **application/hal+json** and also accepts **application/json** at lower relative preference. The server selects **application/hal+json** because it supports it and the client accepts it.

### Common Media Types

| Media Type | Payload Style | What Can Clients Expect? |
|---|---|---|
| **application/json** | Generic JSON | Only JSON syntax; a property named **_links** has no universal standardized semantics |
| **application/hal+json** | HAL (Hypertext Application Language) in JSON | **_links**, **_embedded**, and link relations per HAL model |
| **application/vnd.siren+json** | Siren | Entities, links, actions, and input details per Siren model |
| **application/vnd.api+json** | JSON:API | Resource objects, relationships, links, and JSON:API specification rules |
| **application/problem+json** | Problem Details | HTTP error details via type/title/status/detail/instance and extensions |
| **text/html** | HTML | Browsers apply HTML link, form, and navigation rules |

**Valid JSON does not mean all JSON formats are semantically interchangeable.** HAL, Siren, and JSON:API all share JSON syntax yet apply **different processing models**; you cannot send a Siren body labeled **Content-Type: application/hal+json** and expect clients to parse it correctly.

An API does not need to support every format above. Picking **one consistent model with documentation and libraries** usually makes integration far cleaner than mixing formats.

### What Does the +json Suffix Tell Us?

The **+json** structured syntax suffix indicates the payload uses JSON syntax and allows generic JSON tooling to inspect it. However, a client sending **Accept: application/json** does **not automatically** accept every `+json` media type under standard Accept matching rules. If HAL is expected, explicitly declare **application/hal+json** or an appropriate supported media range.

## 4. HAL Example: Interpreting Links from a Representation

Suppose the server returns an order:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Link: <https://api.example.test/profiles/order-v1>; rel="profile"
Vary: Accept

{
  "id": "ord-913",
  "status": "PAID",
  "total": {
    "amount": 150000,
    "currency": "VND"
  },
  "_links": {
    "self": {
      "href": "/api/orders/ord-913"
    },
    "collection": {
      "href": "/api/orders"
    },
    "https://api.example.test/rels/customer": {
      "href": "/api/customers/cus-41"
    },
    "https://api.example.test/rels/invoice": {
      "href": "/api/orders/ord-913/invoice"
    }
  }
}
~~~

This is an **illustrative example**; URIs, amounts, and statuses are for learning purposes.

### What Does the Client Understand via HAL?

- **_links.self**: link to the represented resource itself.
- **_links.collection**: link to the collection containing the item per chosen relation semantics.
- Relation URI **/rels/customer**: link to the customer resource; clients learn details from corresponding relation documentation.
- Relation URI **/rels/invoice**: link to the invoice; the server can change the actual target without requiring clients to concatenate **/invoice**.
- **Link rel="profile"**: a profile hinting at specialized conventions for order representations without changing HAL media type semantics.

A HAL client interprets **_links** per HAL rather than taking **customerId** and guessing path construction. When written against stable relation URIs, the target can move to **/api/billing/invoices/inv-72** and the client keeps using the returned link.

### _embedded Optimizes Representations Without Replacing Relations

A HAL response can embed a related resource:

~~~json
{
  "id": "ord-913",
  "_links": {
    "self": {"href": "/api/orders/ord-913"},
    "https://api.example.test/rels/customer": {
      "href": "/api/customers/cus-41"
    }
  },
  "_embedded": {
    "https://api.example.test/rels/customer": {
      "id": "cus-41",
      "name": "Example Customer",
      "_links": {
        "self": {"href": "/api/customers/cus-41"}
      }
    }
  }
}
~~~

**_embedded** sends a related resource's representation inline to reduce request count. However:

- Embedded resources still carry their own **access permissions** and caching rules to evaluate.
- Clients must not assume every relation always includes **_embedded**; the server may emit only the link.
- Deeply nested embedding bloats responses, increases coupling, and heightens data-leak risk.
- When related resources mutate, embedded copies can lag behind an independent GET; contracts should clarify consistency expectations.

### An Important Limitation of HAL

HAL expresses **links** cleanly, yet **does not offer a complete action/form model like Siren**. A relation named "cancel" in HAL does not tell clients whether to send **POST**, **PATCH**, or what body to submit. If method and input guidance are needed, pick an action-capable format or publish an explicit profile/convention supported by clients.

## 5. Siren Example: When Representations Must Describe Actions

In a payment workflow, clients may need to know **currently available operations**, HTTP methods, endpoints, and input fields. Siren is a hypermedia model using **application/vnd.siren+json**.

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.siren+json

{
  "class": ["order"],
  "properties": {
    "id": "ord-913",
    "status": "PENDING_PAYMENT",
    "totalAmount": 150000
  },
  "links": [
    {
      "rel": ["self"],
      "href": "/api/orders/ord-913"
    }
  ],
  "actions": [
    {
      "name": "pay",
      "title": "Pay order",
      "method": "POST",
      "href": "/api/orders/ord-913/payments",
      "type": "application/json",
      "fields": [
        {"name": "paymentMethodId", "type": "text"}
      ]
    }
  ]
}
~~~

In this example:

1. **properties** describes order state.
2. **links** describes navigational links.
3. **actions** describes an interaction: name, method, URI, request media type, and fields.
4. **class** supplies Siren classification; exact domain meaning still requires a contract.

**Note:** an action's **type** field specifies the expected request body media type; for **application/json**, the server still needs clear rules mapping **fields** to JSON structure and validation. A Siren action does not guarantee every input value will pass validation.

Once the order transitions to **PAID**, the server can omit the **pay** action and emit only the invoice link. Clients must **fetch fresh state after operations** instead of treating old actions as permanent rights.

### Links, Forms, and Actions Do Not Replace Authorization

Even when a representation includes the **pay** action, the server must still:

- Authenticate the caller and verify authorization on that specific order.
- Check order state at **actual POST execution time**.
- Validate payload, payment method, amount, and business constraints.
- Enforce idempotency keys on actions carrying double-charge risk.
- Return appropriate HTTP status/Problem Details if the action is no longer valid.

**"Action absent from body"** signals the UI not to render the button, **not** an access-control enforcement mechanism; **"action present in body"** is never a license to bypass authorization.

## 6. Profiles Under RFC 6906: Adding Conventions Without Changing Media Type Foundations

A media type defines a **general representation model**. Many systems need to publish additional domain conventions such as:

- How to interpret **status**, **total**, and **amount** fields.
- Domain-specific link relations such as **invoice**, **refund**, and **shipment**.
- Rules governing which fields appear in a given state.
- Additional constraints or processing expectations for a set of representations.

**RFC 6906** defines the **profile** link relation to associate a resource/representation with **a set of supplementary semantics**, such as rules, constraints, or conventions. A profile **must not replace or contradict the baseline semantics of the media type**.

### Advertising a Profile via Link Header

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Link: <https://api.example.test/profiles/order-v1>; rel="profile"

{"id":"ord-913","status":"PAID","_links":{"self":{"href":"/api/orders/ord-913"}}}
~~~

Here:

- **application/hal+json**: the client parses the body using HAL rules.
- **rel="profile"**: the representation links to the **order-v1** profile defining extra conventions.
- The profile URI is an **identifier for a set of conventions**; if it resolves to documentation, clients or developers can inspect it for details.
- Adding a profile Link does not turn the body into a different media type.

A profile can be advertised via an **HTTP Link header** or through a **hypermedia format's native linking mechanism**. The representation mechanism must match the format in use.

### Is a Profile the Same as a Schema?

**Not necessarily.** A profile can be written as human-readable documentation, JSON Schema, ALPS, or another format. It can supply **interaction rules and semantics**, not solely data structure. JSON Schema validates field types, yet rarely expresses full rules like "when an order may be cancelled" or "the role of a refund link."

| Component | Question Answered | Does It Replace the Rest? |
|---|---|---|
| **Media type** | Under which model is this representation parsed? | Does not replace domain rules |
| **Profile** | What supplementary semantic constraints/conventions apply? | Does not alter media type baseline semantics |
| **JSON Schema** | Which data structure, types, and constraints are valid? | Does not automatically describe full navigation or workflows |
| **OpenAPI** | How are endpoints, methods, parameters, responses, security, and schemas specified? | Does not turn a static body into hypermedia |
| **Link relation** | What is the relationship between source and target? | Does not automatically specify request methods/actions |
| **HTTP status/headers** | What is the request outcome and protocol metadata? | Must not be replaced by fields inside a profile |

### Profiles Are Not Free Versioning

A profile URI **order-v2** helps document a new contract, yet does not make breaking changes safe for older clients. Changing required field names, altering relation URIs, or modifying action semantics requires a real **versioning/negotiation/migration strategy**.

### The profile Parameter in Content-Type/Accept

Some media types **explicitly define** a **profile** parameter (or similar parameter like **ext**). However, **RFC 6906 does not require every media type to support a profile parameter**, and you cannot arbitrarily append **;profile=...** to any Content-Type expecting universal client/server understanding.

When a format supports profile parameters, follow **that format's specification** on media type parameters, quoting, normalization, and negotiation. A more universal, straightforward approach for supplementary profile metadata is **Link rel="profile"**.

## 7. Representation Processing Conventions (Processing Model)

A client interprets JSON across **multiple layers** and must keep them distinct:

~~~mermaid
flowchart TD
    R["Receive HTTP response"] --> S["1. Read status + headers"]
    S --> T["2. Select parser from Content-Type"]
    T --> M["3. Apply media type semantics<br/>HAL / Siren / JSON:API / Problem Details"]
    M --> P["4. Apply profile and relation semantics<br/>if supported by client"]
    P --> A["5. Identify appropriate links/actions"]
    A --> C["6. Send next request per method & contract"]
    C --> R
~~~

### Layer 1 — HTTP Semantics

First, handle **HTTP status**: 200 means success; 401/403 involve authentication/authorization; 404 not found; 409 conflict; 429 rate limited; 5xx server failure. A **204 No Content** response has no body to parse for hypermedia. A **304 Not Modified** response validates cache freshness rather than delivering a new representation to inspect links from.

### Layer 2 — Media Type

Read **Content-Type** and invoke the matching parser/handler. For **application/hal+json**, read **_links** and **_embedded**. For **application/vnd.siren+json**, read **links** and **actions**. For **application/problem+json**, handle errors using problem type and status.

### Layer 3 — Profile

Clients can apply profiles for domain conventions, yet a profile **must never cause a HAL parser to misinterpret _links or _embedded**. Clients unaware of a profile can still parse baseline HAL elements while potentially missing specialized fields or actions.

### Layer 4 — Relations and Actions

Look up understood relations, such as **self**, **next**, or **https://api.example.test/rels/invoice**. Do not:

- Rely on array index inside links instead of relation names.
- Append **/invoice** manually when an **invoice** relation exists.
- Send **POST** merely because a URI ends with **/pay**.
- Invoke an action no longer advertised without validating current conditions.

Clients must treat **absent relations/actions** as an expected runtime state rather than immediately assuming a server error; per contract, a missing link may reflect state, permissions, configuration, or calculation limits.

## 8. Link Relations: Standard vs. Domain-Specific

HTTP Web Linking (RFC 8288) defines **link relations**: a link is not just a target URI, but also a **relation type** connecting source context and target.

~~~http
HTTP/1.1 200 OK
Link: </api/orders/ord-913>; rel="self"
Link: </api/orders>; rel="collection"
Link: <https://api.example.test/profiles/order-v1>; rel="profile"
~~~

### Standardizing Relations for Client Comprehension

- **Registered relations** like **self**, **next**, **prev**, and **profile** carry meanings defined outside any single API.
- **Application-defined relations** should use **stable custom URIs** or format-supported syntax to avoid collisions.
- A relation URI **identifies semantics**, not necessarily a callable runtime endpoint; relation documentation is valuable.
- Changing **target hrefs** differs from changing **relation semantics**. You can move an href while preserving the relation when meaning stays constant.

Example:

~~~json
{
  "_links": {
    "self": {"href": "/api/orders/ord-913"},
    "https://api.example.test/rels/invoice": {
      "href": "/api/billing/invoices/inv-72"
    }
  }
}
~~~

Clients recognize **invoice** without knowing in advance which service or bounded context hosts the invoice URI.

### Relative URIs vs. Absolute URIs

Links may use **relative URIs**, resolved against the representation URI or proper context, or **absolute URIs**. Either way, clients must:

1. Resolve per URI standards, avoiding arbitrary string concatenation.
2. Verify scheme and host before **automatically sending credentials** to the target.
3. Respect redirects, authorization, CORS, and rate limits of the new endpoint.
4. Never assume every link shares the **same origin** or **trust boundary**.

Servers must not construct absolute hrefs from untrusted client-sent **Host/X-Forwarded-Host** headers to prevent host poisoning. Use a trusted base URL or proper trusted-proxy configuration.

### URI Templates and Input Parameters

A representation can advertise a **URI template** when supported by the media type or profile. Example search relation with template:

~~~json
{
  "_links": {
    "search": {
      "href": "/api/orders{?status,limit}",
      "templated": true
    }
  }
}
~~~

This matches URI Template syntax such as RFC 6570, yet **clients must know the format's template model**, escape query values properly, and validate parameter documentation. Seeing curly braces alone is insufficient to assume arbitrary strings are valid URI templates.

## 9. Representing Navigation Across Business States

Hypermedia is particularly effective for workflows where actions shift with state. Order example:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: submit
    PENDING_PAYMENT --> PAID: pay
    PENDING_PAYMENT --> CANCELLED: cancel
    PAID --> SHIPPED: ship
    PAID --> CANCELLED: cancel per policy
    SHIPPED --> DELIVERED: confirm delivery
    DELIVERED --> [*]
    CANCELLED --> [*]
~~~

These state transitions are an **illustrative domain example**, not universal REST or commerce rules. Real policies may support refunds or different cancellation conditions.

With a Siren API:

- In **DRAFT**, **submit** can be present.
- In **PENDING_PAYMENT**, **pay** and **cancel** can be present.
- In **PAID**, **pay** disappears; **invoice** link and role-appropriate actions appear.
- In **SHIPPED**, **shipment tracking** appears while cancel disappears.

The advantage is not that errors can never happen. Between reading state and POSTing an action, permissions or state can shift. The server must still validate and return **409 Conflict**, **412 Precondition Failed**, **403 Forbidden**, or another appropriate status.

### Preventing Race Conditions with ETag/If-Match

If an action modifies a versioned resource, the API can return **ETag** and require **If-Match** on mutating requests:

~~~http
GET /api/orders/ord-913 HTTP/1.1
Host: api.example.test
Accept: application/vnd.siren+json

HTTP/1.1 200 OK
Content-Type: application/vnd.siren+json
ETag: "order-913-v8"

{"properties":{"id":"ord-913","status":"PENDING_PAYMENT"}}
~~~

~~~http
POST /api/orders/ord-913/payments HTTP/1.1
Host: api.example.test
If-Match: "order-913-v8"
Idempotency-Key: pay-ord-913-attempt-1
Content-Type: application/json

{"paymentMethodId":"pm-7"}
~~~

This is an **illustrative application contract**. Exactly which resource/action endpoints use **If-Match** must be stated clearly; HTTP preconditions apply to the request's target resource rather than automatically comparing ETags of another resource. To check `/api/orders/ord-913`'s ETag on a POST to `/payments`, define a **dedicated contract** binding order version—such as passing **expectedOrderVersion** in the payload or using an endpoint targeting the order directly.

For payments, **idempotency** and reconciliation remain mandatory alongside ETags, because network status can become unknown after side effects occur.

## 10. Media Type Negotiation and Profile Discovery over HTTP

### Accept and Content-Type Are Not the Same

**Accept** declares which representations the client accepts; **Content-Type** declares what the actual body is.

~~~http
GET /api/orders/ord-913 HTTP/1.1
Host: api.example.test
Accept: application/hal+json;q=1.0, application/json;q=0.5

~~~

The server may choose:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Vary: Accept
Link: <https://api.example.test/profiles/order-v1>; rel="profile"

{"id":"ord-913","_links":{"self":{"href":"/api/orders/ord-913"}}}
~~~

When a server serves **multiple representations** for one resource, **Vary: Accept** informs caches that content varies by Accept. If localizing by **Accept-Language**, consider **Vary: Accept, Accept-Language** and set **Content-Language** properly.

### Meaning of q-values

| Accept | Interpretation |
|---|---|
| **application/hal+json** | Client accepts HAL |
| **application/hal+json, application/json;q=0.5** | Prefers HAL over generic JSON |
| **application/hal+json;q=0** | Rejects HAL under this expression |
| `application/*` | Accepts subtypes under application |
| `*/*` | May accept any media type |
| **application/json** | Does not automatically imply accepting HAL/Siren |
| No Accept header | Client does not constrain response media type via this header |

**406 Not Acceptable:** if the server has no representation matching Accept and chooses not to send a default representation, it can return **406**. Document the policy and test it; never silently force HAL onto clients expecting plain JSON.

**415 Unsupported Media Type:** relates to an endpoint not supporting the **request body's Content-Type**, not response format selection. For example, if a Siren action requires **application/json** and the client sends **text/plain**, return 415.

### Profile Negotiation Is Policy-Specific

Some systems let clients request specific profiles, yet **nothing in RFC 6906 mandates every API support an arbitrary header like Accept-Profile**. Distinguish:

- **Link rel="profile"** in responses to discover the active profile.
- **Media type parameter `profile`** only where the specific media type defines its syntax and semantics.
- **Custom header/query or API version** if an API designs its own profile selection mechanism; document it and ensure compatibility with HTTP caching.

If representations vary by a custom request header, verify **Vary** and cache behavior; if profiles serve strictly as supplementary metadata, avoid inventing complex negotiation headers unnecessarily.

## 11. Media Types, Profiles, and API Versioning

Systems evolve over time. The real question is not "what version number is it?" but **"could this change cause clients to misinterpret representations?"**

| Change | Usually Backward-Compatible? | What to Check |
|---|---|---|
| Adding an optional link relation | Usually yes, if clients ignore unknown relations | Flexible client parser that tolerates new keys |
| Changing href while keeping relation semantics | Can be safe for hypermedia clients | Are clients truly following links instead of assembling URIs? |
| Removing an action when resource state changes | Normal runtime behavior if documented | Do clients handle absent actions cleanly? |
| Renaming or altering required fields | Likely breaking | Schemas, SDKs, fallback logic |
| Changing the meaning of an existing relation URI | Usually semantically breaking | Relation docs, profiles, contract tests |
| Switching media type from HAL to Siren | Breaking for HAL-only clients | Accept negotiation, parallel support phase |
| Tightening profile constraints | Can break clients relying on that profile | Profile guarantees and client inventory |
| Adding a new status enum value | Client-dependent | Do clients handle unknown enum values gracefully? |

### Documenting Design Decisions

A sound hypermedia contract specifies:

1. **Default media type** and media types supported via Accept negotiation.
2. **Profile URIs** for supported versions/conventions.
3. **Relation registry**: relation names, URIs, meanings, and target resources.
4. **Action semantics**: methods, request media types, payload fields, side effects, idempotency.
5. **States and availability rules** for links/actions.
6. **Status codes and Problem Details** when calling a stale affordance.
7. **Security, caching, and versioning** rules for representations.

Putting **v=2** in URLs, media types, profiles, or headers solves nothing unless you specify **what changed and how clients select versions**.

## 12. Illustrative Implementation with Spring MVC

The example below uses **Spring Framework 6 / Spring Boot 3** to return a minimal HAL response without requiring an extra hypermedia library. In larger projects, **Spring HATEOAS** can assist link construction, provided you verify the exact contract and version behavior.

### Endpoint Returning HAL and Profile Link

~~~java
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderHypermediaController {

    private static final String BASE = "https://api.example.test";
    private static final String ORDER_PROFILE =
            "https://api.example.test/profiles/order-v1";

    @GetMapping(
            path = "/api/orders/{id}",
            produces = "application/hal+json")
    ResponseEntity<Map<String, Object>> getOrder(@PathVariable long id) {
        // Simulated data: production code needs DB query + authorization by principal.
        Map<String, Object> body = Map.of(
                "id", id,
                "status", "PAID",
                "_links", Map.of(
                        "self", Map.of(
                                "href", "/api/orders/" + id),
                        "collection", Map.of(
                                "href", "/api/orders")));

        return ResponseEntity.ok()
                .contentType(MediaType.parseMediaType("application/hal+json"))
                .header(HttpHeaders.LINK,
                        "<" + ORDER_PROFILE + ">; rel=\"profile\"")
                .header(HttpHeaders.VARY, "Accept")
                .body(body);
    }
}
~~~

**Example limitations:** the controller returns a hardcoded response without loading orders, checking permissions, or inspecting state. It is **not a complete production app**, yet accurately demonstrates:

- **produces = application/hal+json**: endpoint serves HAL media type, not arbitrary application/json.
- **Content-Type** aligns with the response body.
- **Link rel="profile"** advertises Order v1 conventions.
- **Vary: Accept** when representations are negotiated by Accept.
- **_links** structured inside the body per HAL.

If the endpoint serves only HAL and a client sends **Accept: application/xml**, Spring MVC can return **406 Not Acceptable** depending on negotiation configuration. Errors may pass through custom exception handlers; test final responses through security and proxies. When multiple handlers share a URI for plain JSON vs. HAL, keep **Accept** selection unambiguous.

### Do Not Trust Untrusted Host Headers

In the snippet, **BASE** is unused; when switching from relative URIs to absolute URIs, use a **trusted configured base URL** or forwarded headers exclusively from trusted proxies. Never assemble links from raw client **Host** headers pointing to arbitrary domains.

### Adding Actions Requires a Suitable Format

To describe **pay/cancel** actions with methods and inputs, consider Siren or a clear action spec. Never invent an ad-hoc **_actions** field inside HAL assuming every HAL client understands it; if using a custom extension, document it in a profile and verify baseline client compatibility.

## 13. Describing the Contract in OpenAPI 3.1

OpenAPI documents **endpoints, media types, schemas, headers, and response codes**. It complements hypermedia; OpenAPI never turns a JSON body into a hypermedia representation unless the server actually emits compliant links/actions at runtime.

~~~yaml
openapi: 3.1.0
info:
  title: Orders Hypermedia API
  version: 1.0.0
paths:
  /api/orders/{id}:
    get:
      summary: Read an order as HAL
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: integer
            format: int64
      responses:
        '200':
          description: HAL representation of an order
          headers:
            Link:
              description: >
                May include rel="profile" pointing to Order v1 conventions.
              schema:
                type: string
              example: >
                <https://api.example.test/profiles/order-v1>; rel="profile"
            Vary:
              description: Response may vary by Accept header
              schema:
                type: string
              example: Accept
          content:
            application/hal+json:
              schema:
                $ref: '#/components/schemas/OrderHal'
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '404':
          description: Order not found
        '406':
          description: No representation matches Accept
components:
  schemas:
    HalLink:
      type: object
      required: [href]
      properties:
        href:
          type: string
    OrderHal:
      type: object
      required: [id, status, _links]
      properties:
        id:
          type: integer
          format: int64
        status:
          type: string
        _links:
          type: object
          required: [self]
          properties:
            self:
              $ref: '#/components/schemas/HalLink'
            collection:
              $ref: '#/components/schemas/HalLink'
~~~

**Note:** the JSON Schema above is a **subset of this API's HAL contract**: it declares **self/collection** without capturing arbitrary optional extension relations or array-valued links. When supporting dynamic relation URIs, write schemas matching your HAL shape and API constraints rather than mistaking a minimal schema for all of HAL.

### OpenAPI Links Object Is Not HAL _links

OpenAPI's **Links Object** documents design-time relationships between a response and follow-up operations; it is **OpenAPI specification metadata**, not an **_links** field automatically emitted in HTTP responses.

To support HATEOAS at runtime, the server must **emit real links/actions in representations**, and clients must read them per the published media type/profile.

## 14. Security, Caching, and Operating Hypermedia Representations

### Safety When Clients Follow Links

Hypermedia encourages clients to follow server-supplied links, yet that never means **every returned URL deserves blind trust**:

- SDKs should send **Authorization/cookies/secrets** only to permitted origins.
- Never fetch arbitrary external relation URLs from untrusted servers using internal backend HTTP clients (SSRF risk).
- Enforce **https** schemes when required by policy and handle redirects safely.
- Never treat link/action presence as **access permission** or a guarantee of immutable state.
- Never put access tokens or sensitive values into href query strings.
- For third-party links, enforce sandboxing/allowlists or user confirmation depending on client type.

### Caching Representation Variants

One URI may return HAL or plain JSON depending on **Accept**. Caches must distinguish variants:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Vary: Accept, Accept-Language
ETag: "order-913-hal-vi-v8"
Cache-Control: private, max-age=30
~~~

This is illustrative; **do not blindly cache sensitive orders for 30 seconds in every system**. For payloads containing personal or payment data, prefer **Cache-Control: no-store** and enable caching only after reviewing privacy, mutation rates, and access models.

**ETag** validates a specific representation/variant as defined by the server. Never casually reuse the same **strong validator** across HAL and plain JSON bodies when bytes differ. For state-dependent links, caching can leave stale actions in UIs; target write endpoints must still validate conditions and return appropriate errors.

### CORS and Link Headers

If a cross-origin frontend needs to read **Link rel="profile"** on responses, expose the header:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Link, ETag
Vary: Origin, Accept
~~~

CORS only controls cross-origin JavaScript header/body visibility in browsers; **it never replaces authorization**. If responses also depend on language, ensure `Vary` reflects all request headers actually influencing representation selection.

### Observability

Track at minimum:

- **Response media types** per endpoint and HTTP status.
- **Accept negotiation failures** (406) and **request media type errors** (415).
- Volume of clients using older **profile versions** if distinguishable.
- Failure rates of key **relations/actions**, including 409/412 on state changes.
- 401/403/429/5xx responses by gateway/controller and request ID.
- Links showing unexpected hosts/schemes or unexpected redirects.
- Cache hit/miss, ETag/304 rates by variant, and any cross-variant leakage.

## 15. Testing Media Types, Profiles, and Link Traversal

### 15.1. Using curl to Verify HTTP Contracts

~~~bash
curl -i \
  -H 'Accept: application/hal+json' \
  'https://api.example.test/api/orders/913'

curl -i \
  -H 'Accept: application/json' \
  'https://api.example.test/api/orders/913'

curl -i \
  -H 'Accept: application/xml' \
  'https://api.example.test/api/orders/913'
~~~

Domain and ID are illustrative. If the endpoint supports only HAL, the first request should return **application/hal+json** when authenticated/authorized. The second and third requests must follow actual Accept negotiation rules—such as returning **406** if no match exists and no fallback is used—rather than silently attaching the wrong Content-Type.

### 15.2. MockMvc Verifying HAL and Profile

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHypermediaContractTest {

    @Autowired MockMvc mvc;

    @Test
    void orderUsesHalAndAdvertisesProfile() throws Exception {
        mvc.perform(get("/api/orders/913")
                  .accept("application/hal+json"))
           .andExpect(status().isOk())
           .andExpect(content().contentTypeCompatibleWith(
                   "application/hal+json"))
           .andExpect(jsonPath("$._links.self.href")
                   .value("/api/orders/913"))
           .andExpect(header().string("Link",
                   "<https://api.example.test/profiles/order-v1>; rel=\"profile\""));
    }
}
~~~

This test assumes a matching controller and that the request passed authentication/authorization. With Spring Security enabled, provide matching test/mock principals. This is an **illustrative contract test skeleton**, not an executed test run.

### 15.3. Key Test Matrix

| Scenario | What Must Be Verified |
|---|---|
| Client Accepts HAL | Content-Type is HAL; _links conforms to schema |
| Client Accepts plain JSON | Server serves JSON variant or 406 per policy |
| Client sends q=0 for HAL | HAL is not selected against Accept preferences |
| Profile header | Valid, stable URI; does not violate media type semantics |
| New profile version returned | Older clients still operate or follow migration policy |
| HAL links use relation URIs | Clients find relations without depending on href paths |
| HAL _embedded present/absent | Clients handle links and authorization cleanly |
| Siren actions appear only in valid states | Clients do not retain outdated actions forever |
| Action returns conflict | 409/412/403 matches actual state/permissions |
| Client follows cross-host href | No token/cookie leak; origin allowlist honored |
| Link header diverges from body links | Contract tests catch and unify link generation |
| 406/415 and JSON errors | Never confuse response Accept with request Content-Type |
| Variant-aware ETag | HAL variant never served for plain JSON request |
| CORS reading Link header | Frontend reads header only when allowed by policy |
| Proxy/gateway host rewriting | Never emit URLs pointing to untrusted domains |
| Client receives unknown relation | Ignored safely or handled via fallback without crashing |

### 15.4. Behavioral Tests Rather Than Pure JSON Snapshots

A snapshot test comparing raw JSON bytes catches structural shifts, yet fails to prove hypermedia works:

1. Fetch a representation from the entry point.
2. Select a supported relation semantically, **without assembling URLs from IDs**.
3. Follow the href or execute the action per format.
4. Verify HTTP status, media type variant, new state, and permissions.
5. Attempt an invalidated state/action to prove server rejection.
6. Test missing relations, unknown relations, old clients, and new profiles for fallback resilience.

**Crucial test:** change the target URI of the **invoice** relation on the server while keeping the relation and contract; a proper hypermedia client still finds the invoice via the new link, whereas a client hardcoding **/api/orders/{id}/invoice** fails.

## 16. Case Study Exercise: Event Ticketing API

A ticketing service exposes resources:

- **/api/reservations/{id}**: reservation status.
- **/api/reservations/{id}/payments**: creates a payment request per contract.
- **/api/tickets/{id}**: views issued ticket.
- **/api/events/{id}**: views event.

States are **HELD**, **PAID**, and **EXPIRED**. While **HELD**, the user can pay before expiration; once **PAID**, a link to the ticket appears; once **EXPIRED**, no payment action remains. The frontend wants HAL to browse resources, yet the payment form needs clear method/body metadata.

### Questions

1. Identify an appropriate **media type** for link navigation and **a representation approach** for explicit method/body actions.
2. Write a **HAL** response for a HELD reservation including self, event, and a relation URI to payment info.
3. Write a **Siren** response or equivalent action description with **method=POST**, href, type, and **paymentMethodId**.
4. Propose a **reservation-v1** profile URI and list at least **four conventions** the profile should publish.
5. Distinguish **Content-Type: application/hal+json** from **Link rel="profile"** and from **OpenAPI**.
6. Describe client behavior if it invokes the payment action right after the reservation becomes **EXPIRED**.
7. If a client sends **Accept: application/json** while the server supports only HAL, how should the server handle it per chosen negotiation policy?
8. Design **six tests** covering media types, profiles, links, actions, permissions, and compatibility.

### Suggested Answers

**Q1:** HAL works well for reading relations via **_links**. To express actions with methods and inputs, Siren is one option; a well-defined custom contract also works when supported by clients, provided you never assume HAL natively provides action semantics.

**Q2:** Example:

~~~json
{
  "id": "res-19",
  "status": "HELD",
  "_links": {
    "self": {"href": "/api/reservations/res-19"},
    "https://api.example.test/rels/event": {
      "href": "/api/events/evt-4"
    },
    "https://api.example.test/rels/payment-info": {
      "href": "/api/reservations/res-19/payment-info"
    }
  }
}
~~~

**Q3:** Siren example:

~~~json
{
  "class": ["reservation"],
  "properties": {"id": "res-19", "status": "HELD"},
  "links": [
    {"rel": ["self"], "href": "/api/reservations/res-19"}
  ],
  "actions": [
    {
      "name": "pay",
      "title": "Pay reservation",
      "method": "POST",
      "href": "/api/reservations/res-19/payments",
      "type": "application/json",
      "fields": [
        {"name": "paymentMethodId", "type": "text"}
      ]
    }
  ]
}
~~~

**Q4:** Profile **https://api.example.test/profiles/reservation-v1** can define valid statuses, hold duration units, meanings of **event/payment-info/ticket** relations, when payment actions appear, and data contract rules. It must not alter baseline HAL/Siren semantics. If the profile targets only HAL or Siren, document which format it governs.

**Q5:** Media type defines **how to parse the representation**; profile defines **supplementary conventions**; OpenAPI defines **endpoint contracts and schemas**, without guaranteeing runtime links/actions in responses.

**Q6:** The API must check current state and permissions, returning **409 Conflict** or a contracted error code instead of allowing payment solely because an older response included the action. Payment side effects also require idempotency, reconciliation, and consistent reservation policies.

**Q7:** **application/json** does not implicitly cover HAL. The server can serve a plain JSON variant if supported; otherwise, if avoiding fallback that violates Accept, **406 Not Acceptable** is a valid choice. Docs and contract tests must align.

**Q8:** Test Accept HAL/Siren, profile Link, relation URIs, actions in HELD/EXPIRED, 403 when unauthorized, 409 on races, CORS/Link headers, and ensuring clients do not leak credentials when following links.

## 17. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Sending **application/json** while treating **_links** as standard HAL | Clients lack a standardized processing contract | Advertise the proper media type when actually using HAL |
| Sending a HAL body with **Content-Type: application/vnd.siren+json** | Parsers misread representations | Match Content-Type to actual body format |
| Equating **profile** with **schema** | Misses relation/action semantics | Document conventions, constraints, and behavior |
| Treating **Link rel=profile** as switching parsers | Misunderstands profile's role | Select parser from Content-Type; layer profile semantics on top |
| Appending a **profile** parameter to arbitrary media types | Clients/servers disagree on parsing | Use parameter only where media type defines it; Link rel=profile is portable |
| Sending POST solely because an href ends in **/cancel** | URIs do not dictate methods | Use explicit action semantics or contracts |
| Hardcoding hrefs from IDs instead of following rels | Servers struggle to change URIs | Look up stable relations and follow returned hrefs |
| Advertising actions without checking authorization on invoke | Permission bypasses, race conditions | Check state and permissions on every request |
| Reusing one ETag across variants with differing bytes | Broken caches and conditional requests | Compute validators per actual representation |
| Returning HAL for **Accept: application/json** without policy | Inconsistent content negotiation | Serve matching variant or 406 where appropriate |
| Generating links from untrusted Host headers | Host injection and token leaks when followed | Use trusted base URLs / proxies only |
| Clients forwarding Authorization to every href | Credential leakage / SSRF | Enforce origin/scheme/redirect allowlists |
| Failing to handle missing relations/actions | Client crashes on state changes | Fall back cleanly based on present capabilities |
| Testing only JSON shape without testing traversal | Broken links and actions slip through | Write contract tests that actually follow links |

## 18. Checklist for Designing a Hypermedia Contract

- [ ] Resources and representations are clearly identified; servers never overload path names ambiguously for actions.
- [ ] **Content-Type** accurately reflects the body media type; **Accept** is negotiated consistently.
- [ ] When using HAL/Siren/JSON:API, bodies conform strictly to the chosen format model.
- [ ] Profiles are advertised via an appropriate mechanism (such as **Link rel="profile"**) without altering baseline media type semantics.
- [ ] Profile URIs are stable, documenting fields, relations, constraints, and compatibility rules.
- [ ] Standard or custom **link relations** carry clear semantics; hrefs can change while clients keep locating targets.
- [ ] Actions declare **method, request media type, input fields, and availability conditions** per format/contract.
- [ ] Clients handle **missing relations/actions** driven by state or permissions.
- [ ] Mutating requests still enforce auth/authz, state validation, preconditions, and idempotency as needed.
- [ ] Profiles are never used to replace HTTP statuses, Allow, ETag, If-Match, Retry-After, or Problem Details.
- [ ] **406/415**, Vary, caching, ETag, CORS, and localization are tested across variants.
- [ ] Hypermedia links contain no tokens/secrets; clients never send credentials outside origin allowlists.
- [ ] OpenAPI, schemas, runtime media types/links/actions, and profile docs stay aligned.
- [ ] Tests cover **entry point → relation/action → next request → new state**, not just JSON snapshots.
- [ ] Versioning, migration, and telemetry plans exist for legacy clients when evolving media types/profiles/relations.

**Key takeaway:** **Media types** tell clients **which processing model to parse representations with**; **profiles** specify **supplementary conventions** without changing baseline semantics; and **link relations/actions** turn payloads into meaningful navigational and interactive steps. Using these three layers coherently reduces hardcoded URI coupling while preserving HTTP semantics, access control, and safe contract evolution.

### Foundational References

- **RFC 9110 — HTTP Semantics:** Content-Type, Accept, status codes, conditional requests, and content negotiation.
- **RFC 8288 — Web Linking:** Link headers and describing link relations.
- **RFC 6906 — The 'profile' Link Relation Type:** profiles as supplementary representation semantics.
- **RFC 6570 — URI Template:** URI template syntax and expansion when formats support it.
- **HAL — Hypertext Application Language:** `_links` and `_embedded` model for `application/hal+json`.
- **Siren specification:** entities, links, actions, and `application/vnd.siren+json`.
- **OpenAPI Specification 3.1:** media-typed content, response headers, schemas, and Links Object.
