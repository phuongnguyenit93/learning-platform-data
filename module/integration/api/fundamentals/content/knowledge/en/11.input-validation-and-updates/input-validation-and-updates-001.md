# Allocating Data to Path, Query, Header, and Body

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**: the caller must know what data to send, where, and in what format; the receiver must know how to interpret, validate, and respond. This lesson belongs to the chapter **Input Handling, Validation, and Updates**, focusing on a fundamental design decision that directly affects clarity, compatibility, security, performance, and reliability: **where to place each type of data—in the path, query, header, or body of an HTTP request**.

After this lesson, you will be able to:

- Distinguish the roles of path, query, header, and body, including in requests that create or update resources.
- Choose parameter placement based on its meaning in the API contract, rather than framework convenience.
- Specify and validate input per location; handle invalid data consistently.
- Design requests that support authentication, pagination, conditional updates, and compatibility as the API evolves.

## 1. Viewing an HTTP Request as a Contract

For example, an application needs to read an order along with its line items and requests a response in JSON format:

```http
GET /v1/orders/ord_842?include=items HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Accept-Language: vi
```

A request has parts with different purposes:

| Component | Example | Question it answers |
| --- | --- | --- |
| **HTTP method** | `GET` | Which operation with HTTP semantics does the caller want to perform? |
| **Path** | `/v1/orders/ord_842` | What is the target resource or resource collection? |
| **Query** | `include=items` | How should the resource be filtered, searched, or adjusted in reading/representation? |
| **Header** | `Authorization`, `Accept` | Under what protocol conditions and context is the request processed? |
| **Body** | None in this `GET` example | What representation data or command payload does the server need to receive? |

The path and query both reside in the **request target** (the URI address part), but they have different roles. Headers sit outside the address and carry request metadata. The body, if present, contains the transmitted payload. The method is not one of the four data containers, yet it must be considered alongside them because `GET`, `POST`, `PUT`, and `PATCH` have different semantics.

**Selection principle:** determine the *meaning of the information* first, and only then choose *where to transmit it*. The same string such as `status=paid` can be a filter when reading a list (query) or a value to write when updating (body). Do not decide based solely on the field name.

## 2. Path: Identifying the Target Resource

The path represents the resource or resource collection that the request targets. Identifiers required to pinpoint a resource are typically **path parameters**.

```http
GET /v1/products/p_42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

Here, `/v1/products` denotes the product collection and `p_42` denotes a specific product. A nested structure can express an ownership relationship:

```text
GET /v1/customers/c_100/orders
GET /v1/customers/c_100/orders/o_900
```

Only use nested paths when that relationship is truly meaningful in the API model. If `order` has a unique identifier and is accessed independently, `/v1/orders/o_900` can also be a reasonable contract.

### Path Design Rules

- **Use nouns for resources**, letting the method express the operation: `GET /v1/orders/o_900`, `DELETE /v1/orders/o_900`. Avoid designing consistently around verbs such as `/getOrder` or `/deleteOrder`.
- **Use stable identifiers**: a resource ID is better suited than a mutable attribute such as a display name or email. Identifiers appearing in the path must undergo syntax validation and access control checks.
- **Keep the structure predictable**: `/v1/orders/{orderId}/items/{itemId}` is only appropriate if the item is identified within the scope of the order; do not nest too deeply just to mirror every internal data relationship.
- **Do not place secrets in the path**: URIs can appear in logs, history, monitoring systems, and intermediary components.
- **Specify character encoding**: spaces, `/` characters, or reserved characters must be handled according to URI rules. For IDs, use a safe character set and avoid relying on how proxies/routers handle encoded `/` characters.

A path parameter is usually **required to match a specific route**, yet whether the ID has a valid format and whether the resource exists remain two separate checks. For example, `/v1/products/not-an-id` may violate the ID format; `/v1/products/p_999` may match the format yet find no record.

Do not put parameters meant only for choosing a list view into the path when they do not identify a resource. For instance, `/v1/orders?status=paid` is usually easier to extend with filters than `/v1/orders/paid`, because `paid` is a status of the records, not an order ID.

## 3. Query: Selecting, Searching, and Adjusting Results

The query is typically used for options of a **read operation**: filtering, searching, sorting, pagination, or selecting fields to return.

```http
GET /v1/orders?status=paid&sort=-createdAt&limit=20&cursor=eyJpZCI6... HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
```

In the example:

| Query parameter | Meaning | What needs to be specified in the contract |
| --- | --- | --- |
| `status=paid` | Retrieve only orders with status `paid` | Supported status values |
| `sort=-createdAt` | Sort descending by creation time | Syntax of the `-` sign and list of sortable fields |
| `limit=20` | Limit the number of returned records | Integer type, default value, and maximum limit |
| `cursor=...` | Continue from the previous page | Server-issued cursor, validity, and expiration if any |

Query parameters are **usually optional**, but an API may still require a query parameter for a specific operation, such as `GET /v1/search?q=api`. Whether a parameter is required must be documented in the specification; it must not be inferred from where the parameter is placed.

Decisions to clarify:

1. **Type and bounds:** `limit` is a positive integer; do not accept `limit=abc`, `limit=-1`, or values exceeding the server-supported threshold.
2. **Default value:** when `limit` is omitted, how many records does the server return? The default value must be stable and published.
3. **Duplicate parameters:** is `?status=paid&status=pending` a multi-value set or an invalid request? Frameworks may interpret it differently; the API must choose a consistent rule.
4. **Unrecognized parameters:** is `?srot=createdAt` rejected or ignored? Silently ignoring easily hides typos; the policy must be published.
5. **Encoding:** special characters in search values must be URL-encoded—for example, spaces can be written `q=may%20lanh`; the server must decode safely before validation.

Do not use query parameters to send passwords, access tokens, or sensitive data. Queries are frequently recorded along with the URL across many infrastructure layers. For very large or complex filters, an API can design a search endpoint using `POST` and a body, such as `POST /v1/orders/search`; in that case, clearly document the implications for caching, idempotency, and linkability to search results.

**Distinguishing intent:** `GET /v1/orders?status=paid` means *read paid orders*. If you want to *change an order's status*, you must design an update operation with an appropriate method and body, along with permission checks and valid state transitions.

## 4. Header: Metadata, Security, and Protocol Conditions

Headers describe the conditions for processing the request or representing the content, rather than business attributes of the resource.

| Header | Common role | Design notes |
| --- | --- | --- |
| `Authorization: Bearer ...` | Carries authentication credentials | Validate token, scopes/permissions; do not log token values |
| `Accept: application/json` | Declares response media type(s) the caller can accept | Different from `Content-Type`; server may return `406` if unsupported |
| `Content-Type: application/json` | Declares the media type of the **request body** | Must match the actual body format; may return `415` if unsupported |
| `Accept-Language: vi` | Desired response language | If content is cached differently by header, consider `Vary` |
| `If-Match: "v8"` | Update only when the resource version matches the ETag | Helps prevent concurrent update overwrites; mismatch is typically `412` |
| `Idempotency-Key: ...` | Identifies retries of an API-supported operation | Contract must specify key retention TTL, scope, and handling of same key with different payload |
| `traceparent: ...` | Propagates distributed tracing context | Follow agreed tracing conventions; do not treat as proof of user identity |

Distinguish two easily confused headers:

- **`Content-Type` says “what content am I sending”**: important when the request has a body, such as `POST` or `PATCH`.
- **`Accept` says “what content do I want to receive”**: can appear even in a `GET` with no body.

HTTP header names are **case-insensitive**; header values must be interpreted according to the rules specific to each header type. Even though they come from headers, the data is still **untrusted input**: validate structure, length, value, authentication, and corresponding permissions. Do not trust an arbitrary client-supplied `X-User-Id` to determine identity; identity must be derived from a trusted authentication mechanism.

Prefer standard headers when appropriate semantics already exist. Custom headers should only appear when there is a clear reason and they are documented in the contract; avoid turning headers into a hiding place for long-lived business attributes such as prices, shipping addresses, or product quantities.

## 5. Body: Representation of Data to Create or Update

The body contains the payload that the operation needs to process, usually structured business data. Example of creating an order:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Content-Type: application/json
Idempotency-Key: 7d9c2d24-5df0-46a6-92bc-dfe1a80d9c73

{
  "customerId": "c_100",
  "items": [
    { "productId": "p_42", "quantity": 2 },
    { "productId": "p_77", "quantity": 1 }
  ],
  "shippingAddress": {
    "recipient": "Lan",
    "city": "Da Nang"
  }
}
```

In this contract:

- `/v1/orders` is the **target resource collection**.
- Headers specify **authorization**, request/response format, and the retry key if idempotency is provided.
- The body contains the **customer, list of line items, and shipping address** to be created.
- `orderId`, `createdAt`, and server-calculated totals can be **read-only** fields that the client must not arbitrarily write.

The body is not automatically more “trustworthy” than the query or path. The server must check whether the JSON can be parsed, whether the media type is valid, whether the structure and data types are correct, which fields are writable, whether values fall within bounds, whether referenced resources exist, and whether the caller is authorized to perform the action.

### Updating with PUT and PATCH

The two methods typically use the body differently:

| Method | Typical meaning | Body design implications |
| --- | --- | --- |
| `PUT /v1/products/p_42` | Create or replace the target resource state per contract | Client sends the **full representation** of the state being replaced; must clearly document which fields are server-managed |
| `PATCH /v1/products/p_42` | Apply a set of changes to an existing resource | Client sends only **the changes**; semantics depend on the published media type and schema |

In particular, `PATCH` **does not mean “arbitrary JSON where any omitted field is kept unchanged”**. The patch type must be defined:

**JSON Merge Patch** (`application/merge-patch+json`) uses a structure similar to the resource and fits many simple update operations:

```http
PATCH /v1/products/p_42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "v8"

{
  "price": 149000,
  "name": "Binh giu nhiet"
}
```

Under JSON Merge Patch, omitted fields are normally preserved; **`null` means deleting the field** per the format's rules, so caution is needed if business logic must distinguish “set to `null`” from “delete”. In addition, arrays are usually replaced as a whole value.

**JSON Patch** (`application/json-patch+json`) expresses discrete operations:

```http
PATCH /v1/products/p_42 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "v8"

[
  { "op": "replace", "path": "/price", "value": 149000 }
]
```

Both formats must be explicitly supported by the server. One must not assume that every `PATCH` endpoint supports either one. When an update is prone to contention, `If-Match` with an **ETag obtained from a prior read** lets the server verify the version before writing; a mismatch typically returns `412 Precondition Failed`. If the API requires a condition and the client omits it, it can return `428 Precondition Required`.

A `GET` body has no universally defined semantics for most HTTP APIs; many clients and proxies do not support it consistently. Therefore, use query parameters for ordinary read options. Conversely, `POST` does not always require a body: that depends on the operation's contract.

## 6. Choosing Data Placement in Real-World Scenarios

Suppose we are building an orders API. The following table shows how the same data can be allocated differently depending on the purpose.

| Need | Method and path | Query | Related headers | Body |
| --- | --- | --- | --- | --- |
| Read a single order | `GET /v1/orders/o_900` | `include=items` if expanding the representation | `Authorization`, `Accept` | None |
| List paid orders | `GET /v1/orders` | `status=paid&limit=20` | `Authorization`, `Accept` | None |
| Create an order | `POST /v1/orders` | Usually unnecessary | `Authorization`, `Content-Type`, possibly `Idempotency-Key` | Line items, shipping address |
| Update customer contact info | `PATCH /v1/customers/c_100` | Usually unnecessary | `Authorization`, `Content-Type`, possibly `If-Match` | Writable contact fields |
| Delete a resource | `DELETE /v1/cart-items/ci_55` | Usually unnecessary | `Authorization`, possibly `If-Match` | Usually unnecessary |
| Upload a file | `POST /v1/documents` | May have published options | `Authorization`, `Content-Type: multipart/form-data` | File content and metadata per schema |

From this, four questions can guide endpoint design:

1. **Does this information specify which resource?** Place it in the **path**.
2. **Does this information select, filter, or adjust read results?** Typically place it in the **query**.
3. **Is this information communication metadata, authentication, format, or processing conditions?** Place it in a **header**, preferring standard conventions.
4. **Is this information content to create, replace, or modify?** Typically place it in the **body**, accompanied by a schema and media type.

These are guiding principles, not a substitute for examining the semantics of each API. For example, a report export endpoint might use a body to send complex criteria via `POST`; in that case, document the method's behavior and retry handling rules clearly.

## 7. Validating Input According to Where It Is Received

Clear data allocation helps the server know **what to validate, at which layer, and where to report errors**.

| Input location | Typical checks | Invalid examples |
| --- | --- | --- |
| **Path** | Route, ID format, length limit, resource existence, resource access permission | `/v1/products/../../admin` or ID violating format rules |
| **Query** | Parameter name, type, value set, value range, occurrence count, pagination limits | `?limit=-10`, `?sort=internalSecret` |
| **Header** | Credential syntax, media type, ETag, size, protocol preconditions | `Content-Type: text/plain` when the endpoint only supports JSON |
| **Body** | Payload parsing, schema, required/read-only fields, length, types, cross-field relationships, and business rules | `{"quantity": -2}` or writing the read-only `createdAt` field |

A typical processing flow is:

```mermaid
flowchart TD
    A["Receive request"] --> B["Identify method and route; decode safely"]
    B --> C["Check metadata, authentication, and authorization"]
    C --> D["Parse and normalize path, query, header, body"]
    D --> E["Validate schema and input values"]
    E --> F["Check business rules and update preconditions"]
    F --> G["Execute read or write"]
    G --> H["Return status code, headers, and response payload"]
    C --> I["Return appropriate error"]
    D --> I
    E --> I
    F --> I
```

The exact order depends on the architecture, but it must ensure **no update is performed before required checks complete**. URL decoding must be performed consistently; avoid situations where the proxy, router, and application interpret the same path differently. Never concatenate path/query/body directly into SQL statements or file paths: always use parameterized query APIs and strictly validate routing values.

For an update endpoint, validation has at least three layers:

- **Syntax:** can the JSON body be parsed, is the `limit` parameter an integer, is `If-Match` properly formatted?
- **Contract:** are required fields present, are only writable fields sent, do enums and length limits match, is the media type valid?
- **Business and authorization:** does the product exist, is the caller allowed to change the price, is the price non-negative, is the version precondition still valid?

There should be a clear policy for **unrecognized fields** and **duplicate parameters**; in an update API, silently accepting every field easily leads to *mass assignment* vulnerabilities (clients writing internal attributes or unauthorized fields).

### Error Responses to the Client

The HTTP status helps the client classify the error, while the error body should pinpoint the invalid field and location. Common status codes:

| Code | When to use |
| --- | --- |
| `400 Bad Request` | Malformed request syntax or parameter cannot be parsed per contract |
| `401 Unauthorized` | Missing or invalid authentication credentials |
| `403 Forbidden` | Caller identified but not permitted to perform the operation |
| `404 Not Found` | Target resource/route not found (or hiding existence per security policy) |
| `406 Not Acceptable` | Unable to produce a representation matching `Accept` |
| `409 Conflict` | Conflict with current state or business invariant |
| `412 Precondition Failed` | Precondition such as `If-Match` not satisfied |
| `415 Unsupported Media Type` | Unsupported `Content-Type` of the body |
| `422 Unprocessable Content` | Syntax and media type understood, but content violates semantic/schema constraints |
| `428 Precondition Required` | Endpoint requires an update precondition, such as `If-Match`, which the client omitted |

The boundary between `400` and `422` is a **contract choice** for many validation errors; what matters is consistency and documentation. If the API uses *Problem Details for HTTP APIs* (`application/problem+json`), it can return:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation",
  "title": "Du lieu khong hop le",
  "status": 422,
  "detail": "Gia san pham phai lon hon hoac bang 0.",
  "errors": [
    {
      "in": "body",
      "field": "price",
      "code": "min_value",
      "message": "Gia phai lon hon hoac bang 0."
    }
  ]
}
```

`type`, `title`, `status`, and `detail` follow the Problem Details structure; the `errors` array is an **API-defined extension**, not a required field of the standard. The `in` property can use a stable set of conventions such as `path`, `query`, `header`, `body` so the client can locate the error. Do not include secrets or sensitive internal data in error messages.

## 8. Complete Example: Controlled Product Price Update

Suppose an API allows a manager role to update product prices. First, the client reads the resource and receives an ETag:

```http
GET /v1/products/p_42 HTTP/1.1
Authorization: Bearer <access_token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v8"

{
  "id": "p_42",
  "name": "Binh giu nhiet",
  "price": 139000,
  "currency": "VND"
}
```

Then the client sends the change:

```http
PATCH /v1/products/p_42 HTTP/1.1
Authorization: Bearer <access_token>
Accept: application/json
Content-Type: application/merge-patch+json
If-Match: "v8"

{
  "price": 149000
}
```

The server must understand each input source:

| Source | Data | Processing responsibility |
| --- | --- | --- |
| Path | `p_42` | Identify target product; check existence and permission for this product |
| Query | None | No read or filter options |
| Header | Bearer token, `Accept`, `Content-Type`, `If-Match` | Authentication, content negotiation, parse Merge Patch properly, verify ETag |
| Body | `{"price": 149000}` | Validate price is a valid number, non-negative, and `price` is editable |

If all conditions hold, the server updates atomically against the resource version and can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v9"

{
  "id": "p_42",
  "name": "Binh giu nhiet",
  "price": 149000,
  "currency": "VND"
}
```

If the ETag changed because another request updated it first, the server returns `412` so the client re-reads the data and decides how to resolve the conflict. If the body sends `{"price": -20}`, the server rejects it per schema/business rules (for example, `422`). If the caller lacks permission to change the price, return the appropriate authorization error. Each piece of data is validated according to **its meaning and location**.

## 9. Security, Performance, and Compatibility

Data placement decisions have consequences beyond whether a route looks neat or ugly:

**Security and privacy.** Path and query frequently end up in access logs, history, and observability systems. Authentication headers can also leak if logged improperly. Use HTTPS, mask or strip secrets from logs, limit request sizes, enforce per-resource authorization, and never trust client data just because it appears in a particular location. Putting sensitive data in the body does not eliminate the need for transport encryption and log protection.

**Caching and performance.** For `GET`, path and query form the target URI, which typically affects the cache key. If representations vary by `Accept-Language` or `Accept`, configure caching and `Vary` appropriately. Do not move large filters into a `GET` body and assume all proxies and caches will handle it identically. Cap `limit` to protect the system from overloaded requests.

**Retry reliability.** `GET` has safe semantics; `PUT` and `DELETE` have idempotent semantics at the HTTP level. `POST` typically needs its own mechanism if clients want to retry without creating duplicate objects, such as an `Idempotency-Key` supported by the API design. This key requires rules for same-key/same-payload, scope, and expiration; merely adding a header does not automatically create idempotency.

**Compatibility.** Parameter placement is part of the contract. Moving `status` from query to body or renaming a path parameter can break existing clients even if the values are unchanged. When extending an API, prefer adding optional parameters with published defaults, document read-only/writable fields, and plan versioning or migration for breaking changes.

## 10. Common Design Mistakes

| Problematic design | Why it causes errors | How to fix |
| --- | --- | --- |
| `GET /v1/orders?token=secret` | Token appears in the URI and many log types | Use an appropriate header-based authentication mechanism |
| `GET /v1/orders` with body `{"status":"paid"}` | No shared GET body semantics; behavior easily diverges across HTTP components | Use query parameters for standard read filters |
| `PATCH /v1/products/p_42?price=149000` | Price to write is mixed with result selection; hard to express update schema | Put changes in the PATCH body |
| `POST /v1/orders` with `customerId` in a custom header | Business field hidden inside protocol metadata | Put `customerId` in the body schema |
| `PATCH` accepts all fields of the stored object | Risks modifying IDs, permissions, or system values unintentionally | Accept only an allowlist of updatable fields |
| Unbounded `?limit=999999` | Risk of heavy queries, excessive memory and bandwidth use | Set a maximum threshold and return a clear error |
| `If-Match` ignored on update | Two concurrent editors can overwrite each other | Apply conditional checks atomically |

There is no universal rule that “every ID must be in the path” or “every query must be optional” for all APIs. What matters is **consistent semantics, documentation, validation, and alignment with HTTP behavior**.

## 11. Practice Exercises

**Scenario A.** Build an endpoint for customer support staff to view the 20 newest orders of customer `c_100`, only those that have been delivered, displaying messages in Vietnamese. The system requires authentication.

A possible design is:

```http
GET /v1/customers/c_100/orders?status=delivered&sort=-createdAt&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
Accept-Language: vi
```

Explain to yourself: `c_100` is in the path because it identifies the customer/order collection to read; `status`, `sort`, and `limit` are in the query because they select the returned data; `Authorization` and `Accept-Language` are metadata; this read request needs no body. The server must still verify that the support staff member is authorized to view `c_100`'s orders.

**Scenario B.** A customer changes the contact phone number on their account. Choose where to place `customerId`, the new phone number, the access token, and the current ETag.

Reference answer: `customerId` in the path such as `PATCH /v1/customers/c_100`; the new phone number in the body per the update schema; the access token in `Authorization`; the current ETag in `If-Match`. The phone number must be normalized and validated; the server must verify the caller is allowed to modify this customer's data while handling version mismatches.

**Contract self-check:** before publishing an endpoint, make sure you can answer who sends each field, where it is located, what its type and bounds are, whether it is required, what the default is, what permissions are needed, and what HTTP status/error body the client will receive on violation.

## 12. Key Takeaways

**Path identifies “which resource we are talking about”; query specifies “how we want to select or read the resource”; header describes “communication and processing conditions”; body contains “the content to receive, create, or change”.** The HTTP method determines the operation's behavior. When these four places are allocated consistently, the API is easier for integrators to understand, validates inputs more accurately, and suffers fewer bugs during expansion or updates.

### Reference Standards

- RFC 9110 — *HTTP Semantics*: methods, requests, headers, content negotiation, preconditions, and status codes.
- RFC 3986 — *Uniform Resource Identifier (URI): Generic Syntax*: URI structure and encoding.
- RFC 5789 — *PATCH Method for HTTP*: `PATCH` method semantics.
- RFC 7396 — *JSON Merge Patch*: `application/merge-patch+json` format.
- RFC 6902 — *JSON Patch*: `application/json-patch+json` format.
- RFC 9457 — *Problem Details for HTTP APIs*: structured error responses.