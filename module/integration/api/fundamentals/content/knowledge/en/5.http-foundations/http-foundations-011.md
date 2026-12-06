# Distinguishing Standard Headers, Extension Headers, and Application Metadata

When building HTTP APIs, many developers see lines like `Content-Type`, `Authorization`, `X-Request-Id`, and `X-Tenant-Id` all formatted as `Name: value` and assume they play equivalent roles. In reality, you must distinguish **standardized header fields**, **system- or provider-defined convention header fields**, and **application metadata**—information that may live in headers, URIs, or the body depending on its business meaning.

In **INTEGRATION_API_FUNDAMENTALS**, the goal is designing APIs as **communication contracts between systems**. This lesson belongs to the chapter **HTTP Foundations and Message Structure**: starting from a concrete request–response, we learn to identify protocol-level fields, integration extension fields, and business data, while weighing security, reliability, performance, and compatibility.

Running example throughout: a **sales application** sends an inventory reservation request to a **warehouse service API**. All endpoints, custom header names, and IDs in this lesson are illustrative, not mandatory HTTP configurations.

## 1. Three Concepts: Different Origins and Responsibilities

| Concept | Nature | Examples | What Needs Agreement? |
| --- | --- | --- | --- |
| **Standard header** | HTTP field whose name and semantics are specified by standards or normative specifications. | `Content-Type`, `Accept`, `Authorization`, `Cache-Control`, `ETag`, `If-Match`, `Location` | Apply exact defined semantics and syntax; never assign meanings that conflict with the spec. |
| **Extension / custom header** | HTTP field additionally defined by a system, vendor, or application protocol; not universally understood by every HTTP client/proxy by default. | `X-Request-Id`, `Warehouse-Client-Version`, `Warehouse-Request-Context` | Who sets it, who is trusted, format, scope, versioning, missing/invalid handling, proxy propagation. |
| **Application metadata** | Supplementary information describing processing context, transaction origin, or business entities; **not a separate HTTP syntax construct**. | `salesChannel`, `externalOrderId`, tenant, correlation code, client version | Business meaning and **appropriate transport location**: header, path/query, or body. |

**Key distinction:** both standard headers and extension headers appear on the wire as **HTTP fields**. The protocol does not separate a "standard header section" from a "custom header section". The difference lies mainly in **where semantics are specified and how broadly systems interoperate on them**.

Application metadata, on the other hand, is a **data concept**, not HTTP syntax. An order ID in a JSON body, a filter in the query, and a request ID in a header can all be metadata in a broad sense, yet how they are carried leads to very different handling.

### 1.1. Reading a Sample Request

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-1042
X-Request-Id: req-7b91
Warehouse-Client-Version: seller-backend/3.2.0

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "salesChannel": "web",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

Grouping the information in the request:

- `Host`, `Authorization`, `Content-Type`, and `Accept` are widely known HTTP headers with defined semantics.
- `Idempotency-Key` represents a deduplication capability **useful only when specified and implemented by the API**; regardless of how far a field name is documented/standardized, concrete behavior cannot be assumed solely from the header's presence.
- `X-Request-Id` and `Warehouse-Client-Version` are examples of **integration-convention headers**: not every server understands or requires them.
- `externalOrderId`, `warehouseId`, `salesChannel`, and `items` are **business data in the body**. In this example, `salesChannel` affects order origin, so it lives in the body per the contract.

This request also has the **method** `POST` and **request target** `/v1/reservations`. They are **not headers**. The blank line separates the header section from the body in HTTP/1.1 notation.

## 2. Understanding Standard HTTP Headers Properly

### 2.1. Standard Headers Carry Reusable Semantics

A standardized header enables many components—clients, proxies, gateways, servers, caches—to **apply the same rules** without each team inventing its own interpretation. For example, `Content-Type: application/json` describes the media type of the accompanying content; `Cache-Control: no-store` instructs caches not to store the message per HTTP caching semantics.

However, **being a standard header does not mean it is required on every request**. `Authorization` applies only when a resource uses a matching auth scheme. `If-Match` is needed only when enforcing conditional updates. `Location` plays a role in specific responses. Whether a field is required depends on **the protocol and the endpoint's contract**.

### 2.2. Common Standard Header Groups

| Group | Header | Primary Meaning | Design Mistake to Avoid |
| --- | --- | --- | --- |
| Target address | `Host` in HTTP/1.1 | Identifies the target authority of the request | Trusting arbitrary Host values to build URLs or decide access permissions. |
| Authentication | `Authorization`, `WWW-Authenticate` | Transports credentials; describes auth challenges | Logging tokens; returning `401` without describing the auth scheme when needed. |
| Format | `Content-Type`, `Content-Encoding` | Data media type and additional representation coding | Confusing media type with compression, or thinking `Content-Type` requests response types. |
| Content negotiation | `Accept`, `Accept-Language`, `Accept-Encoding` | Types, languages, content codings client can accept | Setting `Accept` yet parsing responses without checking actual `Content-Type`. |
| Caching | `Cache-Control`, `Vary`, `ETag` | Storage/reuse rules and version validators | Caching per-user data as public data. |
| Conditional requests | `If-Match`, `If-None-Match` | Validator-based preconditions | Overwriting newer data by ignoring changed ETags. |
| Location / retry | `Location`, `Retry-After` | Created/redirect resource reference and wait-time hint | Emitting `Location` pointing to unreachable internal IPs. |
| HTTP/1.1 framing | `Content-Length`, `Transfer-Encoding` | Defines content framing per HTTP/1.1 rules | Emitting messages with conflicting length framing. |
| Intermediaries / connections | `Connection`, `Via` | Manages HTTP/1.1 hop options and intermediary trace per rules | Forwarding hop-by-hop headers as end-to-end metadata. |

This list only helps classify headers; it is not a checklist requiring every endpoint to support all of them. To check whether a field is registered, consult the **IANA HTTP Field Name Registry** and its defining specification. Read the **semantics, syntax, and standard status** of a field rather than guessing from its name.

### 2.3. `Content-Type` Differs from `Accept`

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Accept: application/json, application/problem+json

{"externalOrderId":"order-1042","warehouseId":"WH-HCM","items":[{"sku":"SKU-101","quantity":2}]}
```

- `Content-Type` describes the **data the sender is transmitting**; here the request body is JSON.
- `Accept` describes the **media types the client can receive**; here plain JSON or Problem Details.
- If the request uses a media type unsupported by the API, `415 Unsupported Media Type` may apply.
- If the server cannot produce a representation acceptable to the client, `406 Not Acceptable` may apply under content negotiation.

Never set `Content-Type: application/json` and conclude the response is always JSON. Responses have their own **status**, headers, and body; for instance, `204 No Content` has no body, and error responses may use `application/problem+json`.

### 2.4. `Authorization` Does Not Replace Resource Authorization

`Authorization` transports credentials per the chosen mechanism, **not a guarantee the caller can do everything**. After verifying the token, the provider must still check tenant, warehouse permissions, operation type, and the specific target object in the path/body.

For example, Store A's token may be valid yet unauthorized to reserve stock in a warehouse restricted to Store B. Contracts usually distinguish `401 Unauthorized` for missing/invalid credentials from `403 Forbidden` when an identified caller lacks permission; the choice can also depend on resource-hiding policies.

### 2.5. Validators, Caching, and Update Preconditions

Suppose the API returns a representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "reservation-v3"

{"id":"res_8472","status":"reserved","note":"Afternoon delivery"}
```

Here, `ETag` identifies a server-chosen version of **the representation**; not the HTTP version, client app version, or server IP. `Cache-Control: private, no-cache` allows private caches to store it while requiring revalidation before reuse (for compliant caches); **`no-cache` does not mean `no-store`**.

The client can perform a conditional update:

```http
PATCH /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
If-Match: "reservation-v3"
Content-Type: application/merge-patch+json

{"note":"Customer requested morning delivery"}
```

If the representation changed and the precondition no longer holds, the server can return `412 Precondition Failed`, preventing overwrites based on stale data. This is **standard `If-Match` semantics**; do not replace it with a custom `X-Version` header without a clear reason.

## 3. Extension Headers: When Is a Custom Field Needed?

### 3.1. An Extension Header Is Part of the Contract

An API may need to pass information not expressed by common standard headers, such as log correlation IDs or integration client versions. In such cases, a dedicated field can be useful.

Examples:

```http
X-Request-Id: req-7b91
Warehouse-Client-Version: seller-backend/3.2.0
Warehouse-Request-Context: checkout
```

The headers in the example **do not carry universal semantics**. The provider must define them in the contract; gateways may decide to regenerate, forward, or strip them per policy. Do not treat all `X-`-prefixed fields as alike.

**A custom name does not mean permanently non-standard.** A field may be standardized or registered later; conversely, a name without `X-` can still be proprietary. Equally, a name standardized by another organization does not automatically become a universal business mechanism across all APIs.

### 3.2. Do Not Prefix New Fields with `X-` by Default

`X-Request-Id`, `X-Correlation-Id`, and `X-Tenant-Id` are common historical names. However, modern best practice **avoids using `X-` merely to mark a field as "non-standard"** (in the spirit of RFC 6648): once a field gains wide adoption, that prefix becomes baggage during standardization.

To choose a new field name:

1. **Search for an existing field** with the same meaning in HTTP standards or conventions already used by your systems.
2. **Create a custom field only when** matching semantics are genuinely missing.
3. **Pick a clear name** avoiding collisions; a vendor-scoped name like `Warehouse-Client-Version` is one illustrative approach, though a prefix alone does not grant global ownership.
4. **Document full syntax and behavior** so clients and proxies handle it consistently.
5. **Plan a migration path** if a standard field or mechanism later replaces it.

### 3.3. Specification Template for an Extension Header

Suppose both sides agree on `Warehouse-Client-Version`:

| Specification Item | Illustrative Convention |
| --- | --- |
| Field name | `Warehouse-Client-Version` |
| Direction | Request from sales backend to warehouse API |
| Purpose | Aids compatibility analysis and incident investigation |
| Format | `<client-name>/<version>`, e.g., `seller-backend/3.2.0` |
| Required? | Optional in `v1`; if omitted, record `unknown`, do not reject by default |
| Limits | Max 128 bytes, allowed characters per contract |
| Security | Client-asserted metadata; **never used for identity or authorization** |
| Gateway | Forward when valid or apply published normalization policy |
| Compatibility | Adding optional headers must not suddenly break older clients |

These rules are **design examples**, not automatic HTTP behavior. If a header truly becomes mandatory, schedule consumer upgrades and deployment tests.

A field specification template should answer: **who produces it; who reads it; whether it is required; syntax, allowed values, length; whether it contains sensitive data; whether it can be forwarded/logged/cached; error behavior if missing/invalid; lifecycle and versioning**.

### 3.4. Field Syntax and Bounds Are Not Arbitrary

HTTP field names are **case-insensitive**: `Content-Type` and `content-type` are the same name. However, field values follow specific syntax; never lowercase tokens, signatures, IDs, or other data unless permitted by the spec.

- **Do not put large JSON blobs in a header** just to avoid using a body: gateways and servers cap header section sizes and may reject oversized requests.
- **Reject invalid newline characters** in user-supplied header values to prevent header injection or message parsing bugs.
- **Do not treat every repeated header as a comma-separated list**: some fields support comma-combining rules, while others do not; `Set-Cookie` is a critical exception that cannot be arbitrarily merged that way.
- **Do not assign business meaning to header order**; HTTP does not guarantee applications receive headers in the same order across proxies.
- In systems supporting **Structured Fields** (RFC 8941), use that syntax for eligible fields, yet do not declare an arbitrary field as structured unless its protocol specifies it.

HTTP/2 and HTTP/3 require lowercase HTTP field names in their representation and use **pseudo-headers** like `:method`, `:scheme`, `:authority`, and `:path` for control data. Those are **not a place for applications to invent `:warehouse-id`**.

## 4. Where Should Application Metadata Live?

This is the most important design question. Not everything called "metadata" belongs in a header; examine **the information's role relative to the resource and processing**.

| Information Type | Example | Typically Appropriate Location | Reason |
| --- | --- | --- | --- |
| Resource identifier | `reservationId=res_8472` | **Path** `/v1/reservations/res_8472` | Selects the target object to read/update. |
| Representation selection criteria | `status=reserved`, `limit=50` | **Query** | Filtering, sorting, pagination, or query control per contract. |
| Data written to the resource | `externalOrderId`, `warehouseId`, `items` | **JSON body** | Core business content of the create/update action. |
| Order origin to store/audit | `salesChannel=web` | **Body**, in the reservation example | Has business meaning and can affect processing outcomes. |
| Sent/received media formats | `Content-Type`, `Accept` | **Standard headers** | Carries HTTP semantics understood across client, server, and intermediaries. |
| Credentials | `Authorization: Bearer ...` | **Header per chosen auth scheme** | Keeps secrets out of URLs or bodies unless specified by the auth mechanism. |
| Update precondition | `If-Match` | **Standard header** | Enforces preconditions per HTTP semantics. |
| Technical correlation ID | `X-Request-Id` or `traceparent` | **Header**, if used by contract/stack | Cross-hop tracing, not business domain data. |
| Operational client info | `Warehouse-Client-Version` | **Extension header**, if truly needed | Aids debugging/compatibility without altering business records. |
| Tenant identity or permission scope | Tenant ID, account | **Verified identity + auth checks**; optionally path/body per semantics | Client-supplied headers **alone are insufficient for trust or authorization**. |

No single placement rule fits every API. For example, tenant identity might live in a dedicated hostname, route, token, or request field by convention, yet **the server must enforce consistency with verified identity and permissions**.

### 4.1. Same Word "Channel", Two Different Meanings

**Case A — `salesChannel` is business data.** The business uses the sales channel for promotions, reconciliation, and reporting. When creating an order/reservation, it is an attribute persisted on the resource; placing it in the body is straightforward to model and test.

```json
{
  "externalOrderId": "order-1042",
  "salesChannel": "web",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ]
}
```

**Case B — `Warehouse-Request-Context` is purely for operational tracing.** The value `checkout` helps filter logs yet **never changes reservation logic**. If needed, an extension header makes sense.

Avoid having three "sources of truth" for the same datum—such as `salesChannel` in query, header, and body—without defining precedence. If they disagree, provider and consumer may behave differently. The contract must designate **one primary source** or publish conflict validation rules.

### 4.2. When Metadata Becomes Part of the Business Outcome

If information must be returned on `GET`, persisted durably, used to check status, or emitted in events, it usually fits the **resource schema** better than a transient request header.

For example, `externalOrderId` must be searchable for reconciliation if a reservation-creation response is lost. If that ID existed only in an unpersisted header, a single client timeout could prevent the provider from locating the transaction by order code. That is a **business contract problem**, not a limitation of HTTP headers.

## 5. Complete Example: Sales Integrating with Warehouse

### 5.1. Create Reservation Request

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json, application/problem+json
Idempotency-Key: checkout-1042
X-Request-Id: req-7b91
Warehouse-Client-Version: seller-backend/3.2.0

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "salesChannel": "web",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ]
}
```

In this example:

1. **Gateway** checks protocol conditions and assigned policies, potentially authenticating the token and recording correlation IDs.
2. **Warehouse service** checks permissions for `WH-HCM`, validates schema and quantity rules, and creates the reservation.
3. **Idempotency-Key** supports safe retries only if the contract defines key scope, result storage, and replay handling.
4. **Warehouse-Client-Version** is treated as client-asserted info for operational support; never use it to decide client access rights.
5. `salesChannel` is stored/interpreted per the business schema so sales and warehouse align.

```mermaid
sequenceDiagram
    participant C as Sales Backend
    participant G as API Gateway
    participant S as Warehouse API
    participant D as Data Store
    C->>G: POST /v1/reservations
    Note over C,G: Standard headers + contract headers
    Note over C,G: JSON body = business data
    G->>G: Authenticate, authorize passage, attach trace
    G->>S: Forward request and trusted context
    S->>S: Authorize warehouse, validate schema/idempotency
    S->>D: Persist reservation record
    D-->>S: Commit succeeded
    S-->>G: 201 Created + Location + JSON
    G-->>C: Response + correlation per policy
```

### 5.2. Successful Response

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472
Cache-Control: no-store
X-Request-Id: req-7b91

{
  "id": "res_8472",
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "salesChannel": "web",
  "status": "reserved"
}
```

`Location` and `Cache-Control` follow HTTP semantics. `X-Request-Id` helps match logs if the system echoes or generates a correlation ID. `status` and `salesChannel` inside the JSON body are **business data**, not "headers" just because they appear in the response.

### 5.3. Validation Error Response

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7b91

{
  "type": "https://api.warehouse.example/problems/invalid-reservation",
  "title": "Invalid reservation data",
  "status": 422,
  "detail": "quantity must be a positive integer",
  "invalidParams": [
    {"name": "items[0].quantity", "reason": "must-be-positive"}
  ]
}
```

This illustrates **Problem Details** following RFC 9457; `invalidParams` is an extension member of the **error JSON body**, not a standard HTTP header. If the contract provides this field, define its data type and handling rules. Never include internal info, tokens, or stack traces in error bodies.

### 5.4. When the Client Loses the Response

Suppose the warehouse committed the reservation yet the connection dropped before the client received `201`. Then:

- `X-Request-Id` helps operations teams find traces/logs, yet **does not automatically prevent duplicates**.
- `Idempotency-Key` enables safe retries if the **provider implements** key/outcome persistence per policy.
- `externalOrderId` in business data allows lookup or reconciliation if the API supports that mechanism.
- Not receiving a response **does not prove the transaction did not occur**.

These are three mechanisms serving distinct goals: **tracing**, **deduplication**, and **business transaction reconciliation**. Do not substitute one for another simply because all three contain an ID string.

## 6. Headers Across Proxies, Gateways, and Trust Boundaries

### 6.1. Not Every Header Is Forwarded Intact

HTTP/1.1 has **hop-by-hop** fields and options applying to only one connection hop. When forwarding, proxies must handle them according to protocol rules rather than treating everything as end-to-end metadata.

```text
Client ----(connection 1)----> Reverse proxy ----(connection 2)----> Service
           hop headers                       different hop headers

                   Contract fields
         forwarded / normalized per policy
```

`Connection`, `Keep-Alive`, `Transfer-Encoding`, and certain proxy/tunnel fields must never be casually passed through as application fields. In HTTP/2 and HTTP/3, connection-only fields such as `Connection` are forbidden under protocol rules; `TE` has a specific condition for `trailers`. Therefore, **never invent business headers whose semantics depend on a single hop**.

In real networks, gateways may alter or strip fields per policy. If an extension header is required for service processing, **test the end-to-end path** and document behavior if a gateway strips it.

### 6.2. Client-Sent Headers Are Not a Trusted Source of Truth

Suppose a request carries:

```http
X-Tenant-Id: enterprise-vip
X-Forwarded-For: 127.0.0.1
Warehouse-Client-Version: premium/99.0
```

These lines are merely **caller-supplied strings** unless a verified security boundary guarantees their origin. The server must not grant access to `enterprise-vip` simply because `X-Tenant-Id` claims it; never trust `127.0.0.1` in `X-Forwarded-For` as the real IP without a trusted proxy chain; never unlock sensitive features based on a self-reported client version.

Mitigations:

- Verify identity via the chosen scheme (e.g., tokens validated for signature, audience, expiration, and required claims), then enforce **object-specific authorization**.
- At the edge/gateway boundary, strip or overwrite internal headers that external clients are forbidden to set.
- Only consume `Forwarded`/`X-Forwarded-*` per **trusted proxies** configuration; never trust user-controlled chains.
- Bound field sizes, characters, and counts; keep secrets out of unnecessary headers/logs.

### 6.3. Tracing Is Technical Metadata, Not Proof of Authentication

`traceparent` and `tracestate` belong to **W3C Trace Context**, a standardized format for propagating distributed tracing context. `X-Request-Id` is a common name following **system convention**. Both correlate events yet **never replace identity, tokens, or signatures**.

Not every service shares one span ID; the trace ID links spans, while each span ID identifies one unit of work within a trace. When accepting trace context from untrusted parties, enforce validation, sampling, regeneration, and value limits. Trace IDs can also be spoofed if client-supplied values are trusted blindly.

```text
Client:             X-Request-Id=req-7b91
Gateway:            correlation=req-7b91; traceId=...
Inventory service:  correlation=req-7b91; traceId=...; spanId=...
Database span:      traceId=...; spanId=...(different)
```

### 6.4. CORS and Custom Headers in Browsers

Backend-to-backend calls are not subject to browser CORS restrictions. However, **browser-based frontends** may trigger a CORS preflight when sending non-CORS-safelisted headers, such as `Warehouse-Client-Version` or `Authorization` in eligible cross-origin contexts.

The server must configure allowed **origins, methods, and request headers** (`Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`) safely. If JavaScript needs to read **custom response headers**, `Access-Control-Expose-Headers` may be required per CORS rules. Naming a new header can thus impact browser usability.

CORS **is not an API authentication or authorization mechanism**: browsers restrict cross-origin response reads in JavaScript, whereas a server-to-server HTTP client can send requests without browser CORS checks.

## 7. Compatibility and Performance of Extension Headers

### 7.1. Optional Headers, Required Headers, and API Versioning

When adding a new extension header, distinguish:

| Change | Risk | Acceptable Rollout Approach |
| --- | --- | --- |
| Adding an **optional** request header for logging | Usually low if server handles absence cleanly | Publish default behavior and test older clients. |
| Requiring legacy clients to send a new header | **Breaking change** for unupgraded consumers | Provide a transition window or new contract version; notify and test. |
| Changing meaning of `Warehouse-Client-Version` | Consumers/proxies may send valid old values that are misread | Version the rules or introduce a new field when needed. |
| Removing a header clients use for reconciliation | Breaks log/monitoring correlation | Preserve compatibility or provide a migration plan to trace context. |
| Changing how gateway forwards `Idempotency-Key` | Retries stop deduplicating properly | Test across the **entire chain** before rollout. |
| Tying new authorization to a client-asserted header | Critical security risk | Use verified identity/claims and resource-level permissions instead. |

**Adding fields does not guarantee universal compatibility.** Some proxies, CDNs, frameworks, or consumers use allowlists that drop unknown headers; strict schema/header checks in some clients may reject altered responses. For critical headers, test against **actual consumer contracts** rather than hitting the service directly alone.

### 7.2. Performance Impact

Headers consume wire bandwidth and parsing resources. Repeating long metadata on every request affects performance, especially at high traffic or across many hops. HTTP/2 (HPACK) and HTTP/3 (QPACK) compress headers, yet **compression does not make headers free** and does not replace concise fields and size limits.

Do not stuff entire customer profiles or SKU lists into headers: bodies fit large data far better. Headers holding secrets also require care regarding compression policies, logging, and security boundaries. Moreover, **automatic caching** relies on standard headers like `Cache-Control` and `Vary`; adding a custom header does not teach caches its semantics automatically.

If responses vary by tenant or permission, **do not assume `Vary: X-Tenant-Id` alone secures data**. Review the auth model, cache keys, `private`/`no-store` policies, and shared caching behavior. Avoid publicly caching private responses without a vetted, safe caching design.

## 8. Troubleshooting: Wrong Header or Wrong Metadata?

| Symptom | What to Check | Why Not to Jump to Conclusions? |
| --- | --- | --- |
| `415 Unsupported Media Type` | Request `Content-Type` and whether body matches declared format | Syntactically valid JSON with the wrong declared media type can still be rejected. |
| `406 Not Acceptable` | Whether `Accept` demands a media type the server does not provide | `Accept` specifies desired response format, not the request body sent. |
| `401 Unauthorized` | Whether credentials were sent and verified per scheme | Changing `X-Tenant-Id` will not fix an invalid token. |
| `403 Forbidden` | Permissions on target warehouse/object; verified tenant | A valid token does not mean access to every warehouse. |
| `412 Precondition Failed` | `If-Match` and current ETag | Likely optimistic concurrency protection, not a network failure. |
| `429 Too Many Requests` | Rate-limit policy and `Retry-After` if present | Do not burst-retry immediately. |
| `400 Bad Request` from invalid header | Field syntax, size, format, duplicate/unexpected values | Client-added headers may be rejected by the gateway before reaching the service. |
| `400`/`422` from body schema | JSON fields such as `salesChannel`, `items`, `quantity` | Changing headers will not fix invalid business data. |
| Missing correlation ID at backend | Whether gateway forwards/overwrites `X-Request-Id` or `traceparent` | Sending a header from the client does not prove the service received it. |
| Retries create two reservations | `Idempotency-Key` policy and side-effect checks | A request ID used for tracing does not automatically deduplicate. |

When diagnosing, inspect the **actual request passing through the gateway**, not only the code intending to build it. Browsers, SDKs, reverse proxies, or ingresses can add, strip, or normalize headers; logs may also mask credentials. Share only logs redacted of tokens, cookies, and sensitive data.

### 8.1. Example Check Using an HTTP Client

```bash
curl --include --request POST \
  'https://api.warehouse.example/v1/reservations' \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json, application/problem+json' \
  --header 'X-Request-Id: req-demo-001' \
  --header 'Warehouse-Client-Version: seller-backend/3.2.0' \
  --data '{"externalOrderId":"order-demo-001","warehouseId":"WH-HCM","salesChannel":"web","items":[{"sku":"SKU-101","quantity":2}]}'
```

This command is illustrative only: `.example` hostnames are not live services and the command intentionally **contains no real token**. If an API requires `Authorization`, the request will be rejected per contract. Never run data-creating tests against production solely to test headers; use an authorized test environment.

## 9. Practice Scenarios

**Scenario A — An integration team wants to add `X-Order-Id` and remove `externalOrderId` from JSON.** Should they?

Not without strong justification. If `externalOrderId` is a business key that must be stored and reconciled after timeouts, moving it to a header can weaken modeling, validation, and resource representation. If there is a concrete technical reason to use a header, update **the entire contract**, persistence rules, and retry logic—not just move the field.

**Scenario B — The API documents `Content-Type: application/json` in responses yet returns an HTML body.** Whose bug is it?

The response violates its declared media type. Consumers will fail to parse; the provider or proxy must investigate where the response originated. If a gateway generates an HTML error page, it must set the accurate media type and status, or emit the agreed API error schema.

**Scenario C — A client sends `X-Tenant-Id: tenant-B` even though its token belongs to tenant-A.** What should the service do?

Never rely on self-asserted headers to grant permissions. Derive the tenant from verified identity/claims and enforce resource permissions. If the two conflict, reject or handle per published policy; never return tenant-B data merely because of the header value.

**Scenario D — After switching to a new gateway, `Idempotency-Key` disappears.** What could happen?

Consumers retrying `POST` may create duplicate reservations if the service never sees the key. Test and fix gateway forwarding rules, monitor errors, and protect transactions with durable deduplication. Calling the service IP directly is not a safe default workaround.

**Scenario E — A client sends `If-Match: "reservation-v3"` and receives `412`.** Should it delete the header and retry?

Never delete it blindly. `412` signals the precondition no longer holds; the client must fetch the latest version, resolve conflicts, and resend the update only when certain it will not overwrite important changes.

**Scenario F — The API returns `X-Request-Id`, yet browser JavaScript cannot read that header.** What to do?

For cross-origin responses in browsers, check the CORS **`Access-Control-Expose-Headers`** configuration alongside allowed origins and headers. Also verify the gateway actually emits the field. Never use CORS as a substitute for auth/authorization.

## 10. Design and Acceptance Checklist

Before publishing or modifying a header, verify:

1. **Meaning**: Is this protocol metadata, operational info, or business data that must be persisted?
2. **Reuse standards**: Does an already specified HTTP field express this exact meaning?
3. **Placement**: Should it live in a header, path/query, or JSON body? Does it create duplicate sources of truth?
4. **Syntax**: Are name, value format, limits, repetition rules, and missing/invalid handling clearly specified?
5. **Trust source**: Who can set/overwrite it? Can clients spoof it? Could it mistakenly drive authorization?
6. **Intermediaries**: Do proxies/gateways/CDNs forward or normalize it properly? Is it compatible with HTTP/1.1, HTTP/2, and HTTP/3 where applicable?
7. **Confidentiality and caching**: Does it hold credentials/PII? How do logs, traces, caches, and CORS treat it?
8. **Compatibility**: Is a new field optional? Do legacy consumers, SDKs, or proxies require upgrades?
9. **Reliability**: Are headers tied to idempotency, versioning, or retries verified against real side effects and data?
10. **Acceptance evidence**: Are there tests for happy paths, invalid payloads, missing fields, through gateways, browsers, and retries?

## Key Takeaways

**Standard headers** carry specified HTTP semantics understood consistently across components. **Extension headers** are supplementary mechanisms when integrations truly need a custom field, yet require an explicit **syntax, semantic, security, and forwarding contract**. **Application metadata** is content to represent—not automatically a header; business data generally belongs in bodies, resource identifiers in paths, query parameters in queries, and HTTP control metadata in appropriate headers.

Placing information in the right layer keeps APIs readable, proxy-safe, accurate under retries and caching, and resilient against breaking consumers across version changes. That is the foundation for reliable inter-system communication contracts.
