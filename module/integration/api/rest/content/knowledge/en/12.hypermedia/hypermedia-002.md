# Link Relations, Target URIs, and Link Contexts in REST APIs

## 1. Why Does Hypermedia Need More Than Just a URL?

A REST API often returns JSON data and forces clients to assemble paths manually for the next step:

```json
{
  "id": "ord-123",
  "status": "PAYMENT_AUTHORIZED"
}
```

After reading an order, the client may want to view line items, return to the list, request cancellation, or track payment. If the client must know URL patterns such as `/api/orders/{id}/items` and `/api/orders/{id}/cancellation-requests` ahead of time, knowledge of URI layout becomes scattered across backend, frontend, and SDKs.

**Hypermedia** lets the server embed links with clear **relational semantics** inside resource representations. The client reads a link by its semantics and uses the target provided by the server:

```json
{
  "id": "ord-123",
  "status": "PAYMENT_AUTHORIZED",
  "_links": {
    "self": {
      "href": "/api/orders/ord-123"
    },
    "collection": {
      "href": "/api/orders"
    },
    "https://api.example.test/rels/cancellation-requests": {
      "href": "/api/orders/ord-123/cancellation-requests"
    }
  }
}
```

The example uses **HAL JSON** syntax with `_links`. The extended relation name as a URI (`https://api.example.test/rels/cancellation-requests`) is a **semantic identifier** here, not by default the endpoint URL to call for cancellation. The actual destination of the link resides in `href`.

In the **INTEGRATION_API_REST** module, this lesson belongs to the **Hypermedia** chapter, building upon choosing resources/URIs, HTTP methods and status codes, data contracts, pagination, caching, idempotency, OpenAPI, authentication/authorization, and testing with Java/Spring.

**Expected outcomes:** Learners distinguish **link relation**, **target URI**, and **link context**; know when to use standard vs. extension relations; read and produce links using the HTTP `Link` header or JSON representations; and design clients that follow links safely without guessing paths or HTTP methods.

## 2. Three Core Components of a Link

A hypermedia link can be modeled as:

```text
Link = (context, relation, target, optional attributes)
```

| Component | Question Answered | Example from Order `ord-123` |
| --- | --- | --- |
| **Link context** (source of the relation) | **From which resource or representation** is this relation asserted? | The representation of `/api/orders/ord-123` |
| **Link relation** (`rel`) | What **semantic relationship** does the target have to the context? | `self`, `collection`, cancellation-request creation relation |
| **Target URI** (`href`/URI-reference) | Where can the client find **the referenced target**? | `/api/orders`, `/api/orders/ord-123/cancellation-requests` |
| **Additional attributes** | Is there metadata to interpret or choose a representation? | `type`, `hreflang`, `title`, `templated` depending on format |

Example:

```mermaid
flowchart LR
    O["Context: /api/orders/ord-123"] -->|"rel=collection"| C["Target: /api/orders"]
    O -->|"rel=self"| O
    O -->|"rel=custom cancellation-requests"| R["Target: /api/orders/ord-123/cancellation-requests"]
```

**Three common pitfalls:**

1. `rel` is **not** a target URL. The `collection` relation can appear on thousands of orders and point to the same or different collections.
2. `href` tells **where to go**; by itself it does not state whether going there creates, deletes, or modifies a resource.
3. Context is not always "the currently open web page." For `Link` in a header, context is typically the **effective request URI** (unless overridden by context rules); for a link in JSON, context depends on the **representation format and where the link appears**.

### 2.1. One URI Can Participate in Multiple Relations

Suppose order `ord-123` has:

```text
Context: /api/orders/ord-123
  rel=self       -> /api/orders/ord-123
  rel=collection -> /api/orders
  rel=describedby -> https://docs.example.test/schemas/order
```

These three links differ by **semantics**, even though they originate from the same context. If a client ignores `rel` and scans `href` strings to guess based on trailing path segments, the client will break easily when the server reorganizes URIs.

### 2.2. Relations Are Directed Assertions

That `/api/orders/ord-123` has a `collection` link to `/api/orders` does **not** mean the collection uses `collection` to point back to the order. Inside the collection, each order may be represented using the `item` relation (where the media type and usage context fit).

```mermaid
flowchart LR
    D["Order"] -->|"collection"| L["Order list"]
    L -->|"item"| D
```

A relation has direction **context → target**. Never treat a relation as an arbitrary pair of URIs whose direction can be swapped.

## 3. Link Relations: Semantics First, Paths Second

### 3.1. Registered Relations

In **Web Linking** (RFC 8288), a link relation can be a **registered relation type** with a short name defined in the registry, or an **extension relation type** expressed as a URI defining custom semantics. Common relations include:

| Relation | Typical Meaning | Suitable Example |
| --- | --- | --- |
| `self` | Points to the represented resource/context itself | Order → URI of that order |
| `collection` | Points to the collection containing the context object | An order → order list |
| `item` | Points to a member belonging to the context collection | Order list → an order |
| `next` | Next page/step in a paginated series | List page 1 → page 2 |
| `prev` | Previous page/step in a series | List page 2 → page 1 |
| `first`, `last` | First/last in an ordered series | Paginated collection when boundaries can be identified |
| `alternate` | Suitable alternative representation of content | JSON → another supported representation |
| `describedby` | Resource describing the current resource | URI of documentation/schema for the order representation |

Specific meaning must follow the **definitions of the relation type and media type** in use. Do not repurpose `next` to mean "next approval step" when clients understand it as the next page. If the meaning differs, choose an appropriate relation or define an **extension relation**.

### 3.2. Extension Relations and Identifying URIs

When the domain has a specific concept, such as "collection accepting order cancellation requests," we can define:

```text
Relation type:
  https://api.example.test/rels/cancellation-requests

Definition:
  From an order, the link points to the collection holding/accepting
  cancellation requests for that order; permissions and operation methods
  are described in the API contract.

Target URI in a concrete representation:
  /api/orders/ord-123/cancellation-requests
```

The relation URI and target URI can be **completely different**:

- The relation URI identifies a **type of relationship**, reused across all orders and optionally resolving to explanatory documentation.
- The target URI identifies a **specific destination** in the context of one order.
- Relation definitions should remain stable long enough for clients to depend on them; when semantics change significantly, consider a new relation or explicit versioning.

Do not invent arbitrary short tokens like `cancel`, `approve`, or `my-next` and assume they are IANA-registered. For formats applying Web Linking rules, custom relations should use **absolute URIs** or a documented shorthand mechanism provided by the media type.

### 3.3. CURIEs in HAL

HAL supports **Compact URIs (CURIEs)** to avoid repeating long relation URIs:

```json
{
  "_links": {
    "self": { "href": "/api/orders/ord-123" },
    "curies": [{
      "name": "ops",
      "href": "https://api.example.test/rels/{rel}",
      "templated": true
    }],
    "ops:cancellation-requests": {
      "href": "/api/orders/ord-123/cancellation-requests"
    }
  }
}
```

By the CURIE convention in this example, `ops:cancellation-requests` expands to `https://api.example.test/rels/cancellation-requests`. Clients using CURIEs must understand **HAL's CURIE syntax and rules**; never infer meaning from colons in arbitrary JSON. Use full relation URIs if simplicity and compatibility matter more than brevity.

### 3.4. Relations Are Part of the Public Contract

Every important relation should document at least:

| Contract Attribute | Question to Answer |
| --- | --- |
| Relation name | Registered or extension URI? Is the identifier durable? |
| Valid contexts | Appears only on order, collection, item, or an operation resource? |
| Target | What resource type? Single link or list of links? |
| Meaning | What can the client infer from the relation's presence? |
| Presence conditions | Depends on which state, permissions, or feature flags? |
| Access method | Per hypermedia format, OpenAPI, and target methods |
| Versioning | How semantics evolve without breaking older clients |

Avoid defining `rel` by saying "the URL always contains `/cancel`" because that pushes clients back into depending on routing details rather than semantics.

## 4. Target URI: Locating Destinations Without Hardcoding Structure

### 4.1. Absolute, Relative, and URI Templates

Targets in many representations are written as **URI-references**:

```text
Absolute URI: https://api.example.test/api/orders/ord-123
Absolute path: /api/orders/ord-123
Relative path: ../orders/ord-123
Relative query: ?cursor=eyJuZXh0Ijo1MH0
URI template: /api/orders{?cursor,limit}
```

The first three (and relative query) are URI-references resolvable under proper URI/base URI rules; forms containing `{...}` are **templates**, not complete target URIs until expanded. Template semantics must follow RFC 6570 or the convention used by the media type; never substitute placeholders using unescaped string concatenation.

Given response context `https://api.example.test/api/orders?page=1`, the link:

```json
{"href": "/api/orders?page=2"}
```

resolves against the valid origin/base to the absolute target `https://api.example.test/api/orders?page=2`. Returning `href: "?page=2"` keeps the current path and replaces the query string according to URI resolution rules.

**Key distinction:** The **link context** and the **base URI for resolving relative targets** are related but not identical concepts. A media type may define a link's context by its position in the representation, while resolving a relative URI relies on the representation/HTTP URI and its base rules. Follow the format's specification rather than using `rel` as a base.

### 4.2. Do Not Parse Targets to Guess Business Logic

Clients **should not**:

```javascript
// Avoid: depending on paths from IDs and guessing server layout.
const cancelUrl = "/api/orders/" + order.id + "/cancellation-requests";
```

Clients **should**:

```javascript
// Example when HAL representation is agreed upon:
const rel = "https://api.example.test/rels/cancellation-requests";
const link = order._links?.[rel];
if (link) {
  const target = new URL(link.href, responseUrl);
  // Proceed per target contract, authentication, and appropriate method.
}
```

`responseUrl` is the URI of the received representation in this case. The client must also verify the target origin, scheme, and access policy before sending credentials or making requests.

Target URIs should be treated as **opaque identifiers** within the contract: do not extract IDs from the last path segment, infer tenants from subdomains, or hardcode page numbers into queries. If an ID is needed for display or business reconciliation, the server should return it as a dedicated schema field.

### 4.3. A Target URI Does Not State the HTTP Method

The link:

```json
{
  "_links": {
    "https://api.example.test/rels/cancellation-requests": {
      "href": "/api/orders/ord-123/cancellation-requests"
    }
  }
}
```

**does not automatically mean** the client can send `POST`, `DELETE`, or `PATCH` to the target. `href` locates the target; `rel` explains the relationship. **Methods, media types, request bodies, `If-Match` preconditions, idempotency, and response statuses** must come from the API contract, a media type providing affordances/forms, or an agreed operation description. Basic HAL links **do not inherently carry HTTP methods or request schemas**.

To reduce reliance on external documentation, an API may add structured affordances per an appropriate media type (such as form/action controls), provided a format with a clear specification and client support is chosen. Do not invent a custom `method: "POST"` property and call it standard HAL semantics.

### 4.4. Safety When Resolving and Following Targets

- Use a compliant **URI resolver**; never concatenate `host + href` as raw strings.
- Verify the scheme (`https`) and allowed origin list before sending access tokens.
- Never blindly follow links to arbitrary hosts from untrusted data, especially in backend HTTP clients, to prevent **SSRF**.
- Send credentials only when the target lies within the authorized security boundary; links to external origins must not automatically receive the current API's token.
- If the API emits absolute URIs behind a reverse proxy, configure forwarded headers from **trusted proxies** to avoid Host header injection and links pointing to internal hosts.
- Never build URLs containing access tokens or secrets in query parameters; URLs routinely appear in logs, browsers, and referrers.

## 5. Link Context: Where Is This Relation Asserted From?

### 5.1. Inside a Resource Representation

Suppose a client calls `GET /api/orders/ord-123` and receives a HAL representation containing:

```json
{
  "id": "ord-123",
  "_links": {
    "self": {"href": "/api/orders/ord-123"},
    "collection": {"href": "/api/orders"}
  }
}
```

Here `collection` means from the **current order** to the collection containing it. If the same `_links` snippet were placed inside a different representation, the context could differ, changing which resource the link originates from.

A collection typically contains items:

```json
{
  "_links": {
    "self": {"href": "/api/orders?limit=2"}
  },
  "_embedded": {
    "orders": [
      {
        "id": "ord-123",
        "_links": {"self": {"href": "/api/orders/ord-123"}}
      },
      {
        "id": "ord-124",
        "_links": {"self": {"href": "/api/orders/ord-124"}}
      }
    ]
  }
}
```

At the collection level, `_links.self` describes the collection being represented; inside each embedded order, `_links.self` describes **that specific order**. Where a link is placed is part of the semantics defined by the media type.

### 5.2. Inside the HTTP `Link` Header

Web Linking (RFC 8288) uses the `Link` header:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.example.test
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders/ord-123>; rel="self"
Link: </api/orders>; rel="collection"

{"id":"ord-123","status":"PAYMENT_AUTHORIZED"}
```

By default, the context of links in headers binds to the **effective request URI**, unless overridden by applicable parameters or specifications. Each value inside `<...>` is the **target URI-reference**, while `rel="..."` describes the relation. Headers may carry multiple link-values in a single field or across multiple `Link` fields, per HTTP header rules.

The context of a link in a **response header** is not always the same as that of links nested deep inside a **JSON body**. When consuming a specific media type, apply that media type's context rules.

### 5.3. The `anchor` Parameter and Context Overriding

In Web Linking, the `anchor` parameter can specify a context different from the request URI:

```http
HTTP/1.1 200 OK
Link: </api/customers/c-17>; rel="related"; anchor="/api/orders/ord-123"
```

This example asserts a relationship from **order `ord-123`** to **customer `c-17`**, even though the header might accompany another response. `anchor` must be processed per Web Linking semantics; it is not a default header mechanism for arbitrary media types. If a consumer does not properly support context overriding, it must not silently interpret the link as originating from the original response URI.

**Distinction:** `anchor` in Web Linking describes the **link's context**, whereas a URL fragment `#section` in the target is **part of the destination URI**.

### 5.4. Context Does Not Imply Authorization

If an order has a link to a customer or payment, that does not grant the user permission to read the customer or payment. The server handling requests at the target must still:

1. Authenticate the caller.
2. Verify tenant, ownership, and permission scopes.
3. Enforce business rules.
4. Return only permitted data, or `401`/`403`/`404` per the contract and security policy.

**Hiding a link** from unprivileged clients improves UX and reduces invalid suggestions; it **never replaces authorization at the target endpoint**.

## 6. Link Representation Formats: Link Header, HAL, and JSON:API

### 6.1. HTTP `Link` Header

Suitable when links should be published at the **HTTP response level** without forcing every response body into a hypermedia media type:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders?cursor=cursor-next>; rel="next"
Link: <https://docs.example.test/schemas/order-list>; rel="describedby"; type="application/schema+json"
```

`type` in a `Link` header is a **hint about the target's media type**; it does not override the `Content-Type` header returned by the target resource. Likewise, `title` or `hreflang` when present are supplementary metadata and do not change the meaning of `rel`.

### 6.2. HAL (`application/hal+json`)

HAL provides two familiar structures:

- `_links`: links keyed by relation name.
- `_embedded`: embedded resources to reduce round-trips when appropriate.

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "id": "ord-123",
  "status": "PAYMENT_AUTHORIZED",
  "_links": {
    "self": {"href": "/api/orders/ord-123"},
    "collection": {"href": "/api/orders"},
    "https://api.example.test/rels/cancellation-requests": {
      "href": "/api/orders/ord-123/cancellation-requests"
    }
  }
}
```

The example uses `Cache-Control: private, no-store` because order representations may vary by caller identity/permissions. Not every HAL representation requires `no-store`; cache policy depends on sensitivity and safe cacheability.

### 6.3. JSON:API: Links in a Different Structure

JSON:API structures links differently, for example:

```json
{
  "data": {
    "type": "orders",
    "id": "ord-123",
    "links": {
      "self": "/api/orders/ord-123"
    }
  },
  "links": {
    "self": "/api/orders?limit=1",
    "next": "/api/orders?cursor=next-cursor"
  }
}
```

The `links` members and their positions carry meaning defined by the **JSON:API specification**. `self` inside `data` relates to the **order resource**, whereas top-level `self` relates to the **response/document** containing the list. Do not mix HAL `_links` and JSON:API `links` haphazardly in the same contract and expect clients to infer semantics.

### 6.4. Which Format to Choose?

| Approach | Strengths | Trade-offs |
| --- | --- | --- |
| HTTP `Link` | Mostly independent of JSON body; good for pagination and documentation links | Clients must parse headers and track context; does not describe action schemas |
| HAL | Clean `_links` and `_embedded` structure; easy to model resource navigation | Requires agreed relations; basic links lack method/body descriptions |
| JSON:API | Broader standardized rules for resources, relationships, and pagination | Stricter contract and distinct body layout; clients must adapt |
| Affordance/form media types | Can describe actions, methods, and input fields per specification | Higher complexity; requires clients that genuinely understand the format |

What matters is a **clear and consistent contract**: chosen media type, relation conventions, and target resolution rules supported by both server and client.

## 7. Using Relations to Navigate Resource Lifecycles

Hypermedia is most useful when links reflect **current capabilities and relationships** of a resource, rather than copying a static routing table.

### 7.1. Orders With and Without Cancellation Requests

When an order is still eligible to request cancellation:

```http
GET /api/orders/ord-123 HTTP/1.1
Authorization: Bearer <synthetic-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-store

{
  "id": "ord-123",
  "status": "PAYMENT_AUTHORIZED",
  "_links": {
    "self": {"href": "/api/orders/ord-123"},
    "collection": {"href": "/api/orders"},
    "https://api.example.test/rels/cancellation-requests": {
      "href": "/api/orders/ord-123/cancellation-requests"
    }
  }
}
```

When the order is `SHIPPED`, the server may **omit** the link to create a cancellation request:

```json
{
  "id": "ord-123",
  "status": "SHIPPED",
  "_links": {
    "self": {"href": "/api/orders/ord-123"},
    "collection": {"href": "/api/orders"}
  }
}
```

Keep these distinctions clear:

- An advertised link is a **hint of capability at representation creation time**, not a guarantee the operation will always succeed.
- When a client does not see the link, it should not render the corresponding action in this UI flow; other workflows or representation versions might still exist.
- Unauthorized users cannot perform the operation merely by knowing the URI or fabricating `_links`.
- State may change after GET, so subsequent requests must still check **permissions, business conditions, and concurrency**.

Never return an `href` to an operation absent from the contract and expect the client to guess how to invoke it. For the relation pointing to the cancellation-requests collection, **POST method and request schema** are defined in the contract or chosen affordance format.

### 7.2. Following a Link to Create a Business Request

A client that understands the extension relation and the collection contract can execute:

```http
POST /api/orders/ord-123/cancellation-requests HTTP/1.1
Authorization: Bearer <synthetic-token>
Content-Type: application/json
Idempotency-Key: cancel-ord-123-operation-7

{"reasonCode":"CUSTOMER_REQUEST"}
```

The server may create a dedicated cancellation-request resource and return:

```http
HTTP/1.1 201 Created
Location: /api/orders/ord-123/cancellation-requests/can-901
Content-Type: application/hal+json

{
  "id": "can-901",
  "status": "REQUESTED",
  "_links": {
    "self": {
      "href": "/api/orders/ord-123/cancellation-requests/can-901"
    },
    "https://api.example.test/rels/order": {
      "href": "/api/orders/ord-123"
    }
  }
}
```

**`201 Created` indicates the cancellation request resource was created**, not that the order has already transitioned to `CANCELLED`. The client can follow the cancellation request's `self` link with GET to read its eventual status.

If work has only been **accepted for processing** and no result resource has been created yet, the API can use `202 Accepted` with a monitor URL. Specific rules must be published; hypermedia does not select HTTP status codes for the application.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order API
    participant W as Cancellation Worker

    C->>O: GET /orders/ord-123
    O-->>C: 200, self + cancellation-requests relation
    Note over C: Client selects link by relation
    C->>O: POST cancellation-requests + Idempotency-Key
    O-->>C: 201, Location + request self link
    O->>W: Process cancellation (via durable mechanism)
    C->>O: GET cancellation-request/can-901
    O-->>C: 200 PROCESSING or SUCCEEDED/REJECTED
```

### 7.3. State Updates and Errors Must Still Follow HTTP

| Situation When Client Follows Link | Typically Suitable HTTP Status | Action Required |
| --- | --- | --- |
| Resource has link, operation valid and creates request | `201` or `202` per contract | Return URI for tracking |
| Order state changed, no longer cancellable | `409 Conflict` | Return public error code; let client re-read order |
| Client lacks authentication | `401 Unauthorized` | Execute valid auth flow |
| Client authenticated but unauthorized | `403 Forbidden` or `404` per policy | Do not disclose information belonging to others |
| Wrong HTTP method called on target | `405 Method Not Allowed` | Response must include target's `Allow` header |
| Request body uses unsupported media type | `415 Unsupported Media Type` | Fix Content-Type per contract |
| POST retry after timeout | Cannot assume failure | Reuse same idempotency key / look up operation |

A link does not eliminate the need for **ETag/If-Match, optimistic locking, idempotency**, and concurrency testing. Note: if you want to guard the **parent order's** ETag on a `POST` to the cancellation-requests collection, do not blindly treat the collection's `If-Match` as the order's ETag; apply preconditions to the proper target resource or use an explicit business version condition described in the contract.

## 8. Pagination Using Link Relations

Pagination is an especially straightforward hypermedia use case because clients can follow `next` without calculating page numbers or decoding cursors.

### 8.1. Cursor Example

```http
GET /api/orders?limit=2 HTTP/1.1
```

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "_embedded": {
    "orders": [
      {"id":"ord-123","_links":{"self":{"href":"/api/orders/ord-123"}}},
      {"id":"ord-124","_links":{"self":{"href":"/api/orders/ord-124"}}}
    ]
  },
  "_links": {
    "self": {"href": "/api/orders?limit=2"},
    "next": {
      "href": "/api/orders?limit=2&cursor=c-n2K3"
    }
  }
}
```

On the final page with no remaining data, the server can **omit the `next` relation**. The client stops when `next` is absent, rather than relying on seeing fewer items than `limit`, since the API may filter or modify records.

Especially when cursors are signed or encoded state, **cursors are opaque tokens**: clients do not decode, increment, or construct them. If the link carries filters or sorting, use the full target as given so query conditions are preserved.

### 8.2. Using the HTTP Link Header

If the JSON body does not use HAL, the server can still return links in headers:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders?limit=2&cursor=c-n2K3>; rel="next"

{"items":[{"id":"ord-123"},{"id":"ord-124"}]}
```

Clients must parse `Link` header syntax properly rather than splitting naively on commas or semicolons, because delimiters can appear inside quoted values and parameters. If using an HTTP/link parser library, verify support for multiple field-values and multiple `rel` values.

### 8.3. Consistency of a Paginated Sequence

The `next` relation only describes a **link to the next step**; it does not guarantee a fixed snapshot across requests. When new orders arrive or records are deleted, results may shift depending on cursor strategy, sort order, and consistency model.

To handle this properly:

- Define a stable sort order, including a unique tie-breaker when multiple rows share timestamps.
- Document how long cursors remain valid and what happens on expiration, such as `400`, `410`, or another contracted code.
- If consistent snapshots are required, design snapshot tokens or appropriate data mechanisms; the `next` relation alone does not satisfy this requirement.
- Do not promise `last` if the API cannot efficiently compute the final page or lacks a stable end boundary.
- Test concurrent inserts and deletes during pagination to verify missed/duplicate records stay within business tolerances.

## 9. Java/Spring Boot: Producing Hypermedia Responses

The example uses **Java 17+, Spring Boot 3, and Spring MVC**. To stay focused on the three link components, the controller below constructs HAL-shaped JSON using DTOs and Jackson; in larger projects, **Spring HATEOAS** can generate links and affordances using library abstractions.

### 9.1. DTO and Controller Producing Resource Links

```java
package example.orders.api;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.security.Principal;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderHypermediaController {

    private static final String CANCEL_REQUESTS_REL =
        "https://api.example.test/rels/cancellation-requests";

    private final OrderQueryService service;

    public OrderHypermediaController(OrderQueryService service) {
        this.service = service;
    }

    public record LinkTarget(String href) {}

    public record OrderResponse(
        String id,
        String status,
        @JsonProperty("_links") Map<String, LinkTarget> links
    ) {}

    @GetMapping(value = "/{id}", produces = "application/hal+json")
    public ResponseEntity<OrderResponse> getOrder(
            @PathVariable String id, Principal principal) {

        // Service must check permissions and return canonical ID from database.
        OrderSnapshot order = service.findVisibleTo(id, principal.getName());
        String orderUri = "/api/orders/" + order.id();

        Map<String, LinkTarget> links = new LinkedHashMap<>();
        links.put("self", new LinkTarget(orderUri));
        links.put("collection", new LinkTarget("/api/orders"));

        if (service.canRequestCancellation(order, principal.getName())) {
            links.put(CANCEL_REQUESTS_REL, new LinkTarget(
                    orderUri + "/cancellation-requests"));
        }

        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(new OrderResponse(
                        order.id(), order.status(), links));
    }
}

interface OrderQueryService {
    OrderSnapshot findVisibleTo(String id, String username);
    boolean canRequestCancellation(OrderSnapshot order, String username);
}

record OrderSnapshot(String id, String status) {}
```

The example focuses on the contract; in a real system you must ensure:

1. Authentication is configured so `principal` exists on protected routes.
2. `findVisibleTo` enforces **order/tenant visibility permissions**, not merely an ID lookup.
3. `id` from persistence is canonical and path-safe; if IDs can contain special characters, encode path segments or use a URI builder.
4. `canRequestCancellation` only governs the **suggested link**; the cancellation POST must still enforce authorization and state checks inside a transaction.
5. Sensitive or user-specific data uses an appropriate cache policy, such as `no-store`.

For APIs built extensively on Spring HATEOAS, `EntityModel`, `Link`, `linkTo`, and `methodOn` reduce manual URI assembly. Declare the appropriate dependency and test encoding and forwarded headers; the library does not replace domain authorization.

### 9.2. HTTP Link Headers in Spring MVC

If you prefer keeping a standard JSON response body, you can emit `Link` headers per RFC 8288:

```java
return ResponseEntity.ok()
    .header("Link", "</api/orders/ord-123>; rel=\"self\"")
    .header("Link", "</api/orders>; rel=\"collection\"")
    .body(orderDto);
```

This snippet illustrates a handler with an `orderDto` variable; in a real application, URIs must be derived from the handled resource. Use framework/library helpers that quote and format links properly when metadata grows complex, rather than concatenating unvalidated inputs.

### 9.3. Java Client Resolving Targets Safely

```java
import java.net.URI;

URI representationUri =
    URI.create("https://api.example.test/api/orders/ord-123");
String href = "../orders/ord-124";

URI target = representationUri.resolve(URI.create(href));
System.out.println(target);
// https://api.example.test/api/orders/ord-124
```

This illustrates Java's `URI.resolve` syntax for a relative reference. Choosing the right base also depends on the media type and link location; real clients must use the **response/representation base URI** per contract and verify the **target is allowed**. Never log access tokens or URIs carrying sensitive query parameters.

## 10. OpenAPI, Media Types, and Link Contracts

OpenAPI can describe **body shapes**, media types, operations, and headers. Minimal example:

```yaml
openapi: 3.1.0
info:
  title: Orders Hypermedia API
  version: 1.0.0
paths:
  /api/orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - name: id
          in: path
          required: true
          schema: { type: string }
      responses:
        '200':
          description: Order representation with links
          content:
            application/hal+json:
              schema:
                type: object
                required: [id, status, _links]
                properties:
                  id: { type: string }
                  status: { type: string }
                  _links:
                    type: object
                    properties:
                      self:
                        type: object
                        required: [href]
                        properties:
                          href: { type: string }
                    additionalProperties:
                      type: object
                      properties:
                        href: { type: string }
        '401': { description: Authentication required }
        '403': { description: Forbidden }
        '404': { description: Order not found or hidden }
```

This is a basic illustrative schema; production APIs must accurately specify mandatory/state-dependent relations, whether links can be objects or arrays per HAL, URI templates, error formats, and security schemes.

**Important distinction:** OpenAPI also has a **Link Object** inside responses to describe relationships between operations. It **does not automatically generate `_links` in HTTP payloads**, nor does it share the structure of HTTP `Link` headers or HAL relations. For clients to see hypermedia at runtime, the server must **actually return those links at runtime**.

Do not assume OpenAPI completely replaces documentation of **relation semantics**. When custom `rel` values span services, maintain documentation detailing context, target type, usage, and evolution policy.

## 11. Security, Caching, and Link Correctness

### 11.1. Links Do Not Grant Permission

A server may omit a cancellation link for unauthorized callers, yet a `POST /cancellation-requests` handler must still check actor, tenant, ownership, state, and idempotency. An attacker or buggy client can still send direct requests even when the link is absent.

Pay special attention to **IDOR/BOLA**: knowing an `href` such as `/api/orders/ord-124` does not authorize reading or modifying that order. Check permissions on every request against the resolved ID/resource.

### 11.2. Do Not Let Caching Leak or "Freeze" Links

If `_links` varies by user or state, shared caches can leak one user's links to another or preserve stale links. Options:

- For sensitive data and identity-dependent links, use `Cache-Control: private, no-store` where appropriate.
- If caching is needed, configure cache keys/`Vary` and scope carefully; never assume CDNs partition responses by bearer token automatically.
- Use `ETag`/conditional GET to save bandwidth when appropriate, understanding that versions cover the **representation including links** and authorization checks.
- Even on fresh responses, resource state can change right after GET. Target endpoints must always re-verify commit conditions.

### 11.3. External System Links

A link to a different origin may point to public docs, a payment provider, or a third party. Consider:

- **Browser:** verify CORS, origin, redirect policies, and content security policies as applicable; never forward bearer tokens to a new origin just because it appeared in `href`.
- **Backend HTTP client:** validate scheme/host allowlists, DNS/IP resolution, and redirects to prevent SSRF; block unauthorized calls to loopback/private/metadata addresses.
- **Audit:** log relation names, target types, or permitted hosts; do not log query strings containing secrets, tokens, or personal data.

`rel` and `target` are untrusted inputs to the client. Hypermedia decouples structure, yet clients must still enforce a **trust policy** and control side effects when following links.

### 11.4. Operational Observability

Monitor link contract errors:

| Signal | Potential Issue |
| --- | --- |
| Client hits `404`/`405` after following a relation | Link points to wrong endpoint or method contract out of sync |
| Spike in `409` after acting on a link | Cached/stale representations or state race conditions |
| Target points to a private host after deploy | Misconfigured reverse proxy/forwarded headers or URL builder |
| `next` points back to previous page or loops infinitely | Broken cursor/target, altered filter/sort |
| A relation vanishes after release | Contract changed without compatibility plan |
| Link points to an unauthorized host | Misconfiguration or malicious link risk |

Only use approved route templates/relation codes as metric labels; never attach raw URIs containing orderIds or query tokens as unbounded-cardinality labels.

## 12. Testing Hypermedia: Test Semantics, Not Just URL Strings

A contract test suite should protect **relations**, **targets**, **contexts**, **presence conditions**, and the client's ability to follow links to perform the next step.

### 12.1. Test Matrix

| Scenario | What to Verify |
| --- | --- |
| GET valid order | `_links.self` identifies current order; `collection` points to the collection |
| Order eligible for cancellation request | Extension relation `cancellation-requests` present with valid target |
| Shipped order | Cancellation action not advertised in this caller's representation |
| Caller lacks order view permission | `401`/`403`/`404` per policy; no order links leaked |
| Direct POST to target despite missing link | Backend still enforces authorization, state, and idempotency |
| Unsupported method on target | `405` with accurate `Allow` header |
| Link with relative `href` | Client resolves against proper base without duplicating paths |
| Link with query string/cursor | Client preserves query and does not inspect/guess cursor meaning |
| Last page | `next` relation absent; client stops cleanly |
| Multiple link-values in `Link` header | Parser extracts every target, relation, and attribute accurately |
| Response through gateway/proxy | Targets contain no internal hostnames or client-spoofed hosts |
| State changes after retrieving link | Operation rejected with `409`/`412` per contract, guards never bypassed |
| Route changed / new API version deployed | Client still locates relation with preserved semantics if compatibility promised |
| Cross-origin target | Client neither leaks tokens nor calls hosts outside allowlist |
| User-specific representation | Shared cache does not leak another user's links/data |

### 12.2. Testing Spring MVC with MockMvc

The following test exercises `OrderHypermediaController` from Section 9. It intentionally uses a fake service to verify **links in the HTTP response** without a database:

```java
package example.orders.api;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class OrderHypermediaControllerTest {

    private final ObjectMapper mapper = new ObjectMapper();
    private static final String CANCEL_REL =
        "https://api.example.test/rels/cancellation-requests";

    private MockMvc mvcWithState(String state) {
        OrderQueryService fake = new OrderQueryService() {
            @Override
            public OrderSnapshot findVisibleTo(String id, String username) {
                return new OrderSnapshot(id, state);
            }

            @Override
            public boolean canRequestCancellation(
                    OrderSnapshot order, String username) {
                return "PAYMENT_AUTHORIZED".equals(order.status());
            }
        };
        return MockMvcBuilders.standaloneSetup(
                new OrderHypermediaController(fake)).build();
    }

    @Test
    void includesSelfAndBusinessRelationWhenEligible() throws Exception {
        MvcResult result = mvcWithState("PAYMENT_AUTHORIZED")
            .perform(get("/api/orders/ord-123")
                    .principal(() -> "alice"))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    "application/hal+json"))
            .andReturn();

        JsonNode links = mapper.readTree(
                result.getResponse().getContentAsString()).path("_links");

        assertTrue(links.has("self"));
        assertTrue(links.has("collection"));
        assertTrue(links.has(CANCEL_REL));
    }

    @Test
    void omitsCancellationRelationAfterShipping() throws Exception {
        MvcResult result = mvcWithState("SHIPPED")
            .perform(get("/api/orders/ord-123")
                    .principal(() -> "alice"))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode links = mapper.readTree(
                result.getResponse().getContentAsString()).path("_links");
        assertFalse(links.has(CANCEL_REL));
    }
}
```

This is an **isolated controller/representation test**, so the fake service cannot prove BOLA/authorization, race conditions, or API gateway behavior. Real applications need integration tests with Spring Security and end-to-end tests against externally exposed URLs.

When checking links by `rel`, **avoid asserting exact character-by-character URLs forever** if a goal of the API is allowing routes to evolve. Verify valid URI syntax, allowed scheme/host, target accessibility per contract, and proper relations. In integration tests, follow the returned links rather than hardcoding new paths.

### 12.3. A Client Test Flow

```text
1. GET entry point at configured URL.
2. Read Content-Type to choose appropriate parser.
3. Look up link by registered rel or published extension rel.
4. Resolve target URI per format/base URI rules.
5. Enforce trust policy before sending credentials.
6. Execute method and payload agreed in the API contract.
7. Read Location / self / operation-status relation of the new response.
8. Handle 401, 403, 404, 405, 409, 412, 429, and 5xx semantically.
```

If a required relation is missing, the client must treat it as **no action available** or use a documented fallback. Never guess URIs from older paths and repeatedly probe side-effecting operations.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using relation name instead of target URI | Client looks up `self` and tries calling `/self` | Keep `rel` and `href` as distinct fields with separate meanings |
| Using ad-hoc relations like `cancel` without definition | Clients lack semantics; potential registry conflicts | Use extension URI/CURIE per media type with docs |
| Building URLs from IDs instead of following `href` | Clients break on routing, prefix, or partitioning changes | Follow server-returned links; treat target URIs as opaque |
| Assuming HAL links implicitly specify HTTP POST/DELETE | Clients use wrong method or body | Document operations via contract or supported affordances/forms |
| Using `next` for next approval step | Confuses sequence/pagination with business workflow | Define a distinct business relation |
| Placing links in the wrong context | `self` points to parent inside an embedded item | Verify positional semantics of the media type |
| Concatenating relative URIs as strings | Duplicated `/api/api` segments or broken queries | Resolve against proper base URI |
| Dropping `next` early or emitting cyclic links | Pagination terminates early or loops forever | Test cursors, ordering, and terminal pages |
| Advertising stale-state links from shared cache | Users see invalid actions, potential data leak | Enforce identity-aware cache policies and verify state at commit |
| Treating link hiding as authorization | Callers craft requests directly to hidden URLs | Enforce authorization at target endpoints, BOLA checks |
| Letting clients follow arbitrary external links with existing tokens | Credential leaks or backend SSRF | Validate origin/scheme; block unauthorized private targets |
| Defining `rel` but silently altering semantics | Older clients misinterpret effects | Keep semantics stable; version contracts when needed |
| Using OpenAPI Link Object without emitting runtime links | Hypermedia clients have nothing to discover | Emit `Link` headers or body links in actual media type |
| Testing only `200` status | Broken relations/targets go unnoticed | Verify link structure and follow targets in integration tests |

## 14. Practical Exercise: Navigating an Orders API

### 14.1. Prompt

A system exposes these resources:

- Collection `GET /api/orders`, cursor-paginated.
- Order `GET /api/orders/{id}`.
- Order line items `GET /api/orders/{id}/items`.
- Cancellation requests collection `POST /api/orders/{id}/cancellation-requests`.
- Created cancellation request `GET /api/orders/{id}/cancellation-requests/{requestId}`.

Constraints:

- Only callers authorized to view an order may receive representations containing its links.
- Orders in `PAYMENT_AUTHORIZED` can create a cancellation request per business rules; `SHIPPED` orders cannot.
- Clients send `Idempotency-Key` when POSTing a cancellation request.
- The API uses HAL for order representations and `Link` headers for pagination on another JSON endpoint.

**Tasks:**

1. Write an order representation with `self`, `collection`, a link to items, and an extension relation to cancellation requests.
2. Identify the **context, relation, and target** of each link; explain why `https://api.example.test/rels/items` and `/api/orders/ord-123/items` serve different roles.
3. Write the response for a `SHIPPED` order without advertising cancellation capability.
4. Propose the `201` response when creating a cancellation request with `Location` and the new request's `self` link.
5. Write a `next` `Link` header for `GET /api/orders?limit=2` using an opaque cursor.
6. List tests for when the order changes state **after** the client reads the link, and when a client knows the URI without permission.
7. Explain how a client resolves relative `href` values and enforces policy when a target switches to an external origin.

### 14.2. Suggested Solution

An order representation:

```json
{
  "id": "ord-123",
  "status": "PAYMENT_AUTHORIZED",
  "_links": {
    "self": {
      "href": "/api/orders/ord-123"
    },
    "collection": {
      "href": "/api/orders"
    },
    "https://api.example.test/rels/items": {
      "href": "/api/orders/ord-123/items"
    },
    "https://api.example.test/rels/cancellation-requests": {
      "href": "/api/orders/ord-123/cancellation-requests"
    }
  }
}
```

For all four links, the **context** is the current order. `self`, `collection`, and the two extension URIs are **relations**, while each `href` is a **target URI-reference**. `https://api.example.test/rels/items` names/defines the relationship "line items of the order"; it is not the URI holding line-item data for order `ord-123`. The actual target URI is `/api/orders/ord-123/items`.

When `SHIPPED`, keep appropriate read links and **omit the cancellation-request creation link** for this caller. However, if a client saved the old link and sends POST, the server must still **reject per business logic** (e.g., `409` with a stable error code), without relying on whether the link was present.

On successfully creating a cancellation request:

```http
HTTP/1.1 201 Created
Location: /api/orders/ord-123/cancellation-requests/can-901
Content-Type: application/hal+json

{
  "id": "can-901",
  "status": "REQUESTED",
  "_links": {
    "self": {
      "href": "/api/orders/ord-123/cancellation-requests/can-901"
    }
  }
}
```

Pagination header example:

```http
HTTP/1.1 200 OK
Link: </api/orders?limit=2&cursor=opaque-page-2>; rel="next"
```

The client follows `href` directly and stops when `next` is no longer provided. For cross-origin targets, the client must enforce its **trust policy** and avoid sending existing tokens/API keys if the origin is not authorized. This scenario illustrates why hypermedia must be designed alongside security, not merely JSON structure.

### 14.3. Assessment Checklist

- [ ] Every link clearly separates **relation** and **target**, never conflating the two URI types.
- [ ] `self`, `collection`, and `next` have accurate semantics and contexts.
- [ ] Business relations use defined extension URIs or CURIEs, avoiding ambiguous names.
- [ ] Relative targets are resolved against proper URI/base rules, not naive string concatenation.
- [ ] Clients do not infer HTTP methods or bodies from `href` alone.
- [ ] Cancellation-request creation uses proper `201`/`202` semantics and a status-tracking path.
- [ ] Server always enforces permissions and state at the target, never treating links as access grants.
- [ ] Pagination uses opaque cursors, has a stopping condition, and checks data mutation cases.
- [ ] Cross-origin links do not leak tokens or allow backend SSRF targets.
- [ ] OpenAPI, HTTP Link/HAL representations, and contract tests align.

## 15. Conclusion

A REST hypermedia link answers three distinct questions: **context** identifies "where is the relation asserted from," **link relation** identifies "what does the target mean to the context," and **target URI** identifies "where is the target located." Used properly, these three parts let clients navigate via resource semantics instead of assembling URLs from internal server layouts.

Hypermedia still requires **contracts for HTTP methods, states, idempotency, authorization, content negotiation, caching, and testing**. Links merely describe paths and relationships; they do not grant permissions, replace business precondition checks, or guarantee operation outcomes. Good design keeps relations stable, emits reliable targets per context, and guards state transitions directly at target endpoints.
