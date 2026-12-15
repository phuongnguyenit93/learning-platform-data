# API gateway validation: designing the boundary input validation layer to prevent injection

## Learning objectives

After this lesson, learners will be able to:

1. Explain the role of **API gateway validation** in injection-prevention architecture and distinguish it from WAFs, reverse proxies, service meshes, application validation, and sink-level controls.
2. Trace request flow across **client → edge/CDN → gateway → service → database/renderer/worker/tool gateway**, pinpointing trust boundaries and where data can be interpreted as syntax.
3. Design checks for **route, method, path, query, headers, body, Content-Type, and Content-Encoding** per API contract; clearly define schema, types, size limits, versioning, and fail-closed policies.
4. Understand **parser differential** risks caused by percent-decoding, Unicode normalization, duplicate query keys, duplicate JSON object keys, HTTP framing, path rewriting, and proxy headers.
5. Apply **OpenAPI/JSON Schema** with typed fields, `additionalProperties`, enums, bounded regexes, max length/depth, item counts, and strict validation policies; recognize schema limitations.
6. Design combined authentication, rate limits, request quotas, tenant scope, and authorization at the gateway; never trust client-supplied identity headers or take tenant exclusively from the request body.
7. Understand why a gateway cannot replace **prepared SQL**, typed NoSQL filters, structured OS argv, LDAP/XPath variable binding, HTML contextual encoding, or backend tool authorization.
8. Test normal/malformed/ambiguous requests in an isolated environment with a real gateway and backend spy, verifying **validation happens before forwarding and side effects**.
9. Operate policies safely: shadow mode, staged rollout, latency/availability budgets, versioning, drift detection, minimal logging, metrics, and incident runbooks.
10. Analyze a multi-tenant API scenario with REST/JSON, GraphQL, uploads, and background jobs; build a checklist and test matrix proving each layer's responsibility.

This **API gateway validation** lesson belongs to the **Architecture** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax; scope covers SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with context-aware defenses, parameterization, output encoding, and testing. This lesson focuses on the **gateway layer at the system edge**, always framed within a defense-in-depth model: the gateway filters and enforces the API contract, while **services and sinks must still protect themselves** against injection.

## 1. What is API gateway validation?

An **API gateway** is a shared ingress point managing routing, authentication, rate limiting, access policies, and observability for backend communication. **API gateway validation** is the function of checking requests **before forwarding** against a contract covering protocol, path, data types, payload structure, and policies that the gateway has enough context to enforce.

Example JSON request:

~~~http
POST /v1/orders/search HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer TEST_TOKEN

{"query":"meeting room","limit":20,"sort":"newest"}
~~~

The gateway can verify:

- The route and method are declared.
- `Content-Type` is permitted; the body is valid, matches the schema, and stays within the size budget.
- `limit` is an **integer** within the defined range.
- `sort` is a concrete enum, not a SQL expression.
- The access token is verified per approved mechanism; the route is allowed for the principal.
- Request rate, body decompression, and upstream concurrency stay within limits.

If the request fails schema validation, **the gateway rejects it before invoking the service**. However, with `query` being valid plain text, the gateway **cannot guarantee the backend uses SQL binding**. The service's query builder still must never concatenate text into SQL source.

## 2. Placing the gateway in the right dataflow model

~~~mermaid
flowchart LR
    C["Client / untrusted request"] --> E["CDN / edge / WAF"]
    E --> G["API gateway: route, authn, schema, quotas"]
    G --> A["Application: business validation + authz"]
    A --> Q["Typed query / command / template builder"]
    Q --> D["DB / LDAP / worker / renderer / tool"]
    D --> O["Response serializer + contextual encoding"]
    O --> C
    G --> M["Metrics + security events"]
    A --> M
    Q --> M
~~~

Every arrow is a potential **trust boundary**. The gateway manages the **ingress contract**, without full visibility into business semantics or downstream parsers.

### Questions to ask at each layer

| Layer | Key question | Injection-prevention responsibility |
|---|---|---|
| Edge/WAF | Does it detect/screen anomalous signals and transport abuse? | Defense-in-depth; not guaranteed to know business schema |
| Gateway | Does the request match API contract, principal, quotas, and route policy? | Reject malformed/unauthorized requests early |
| Application | Is data valid per business rules and is principal permitted? | Typed DTOs, business validation, object-level authz |
| Query/command builder | Can user values alter target syntax? | SQL parameters, NoSQL typed filters, fixed argv, LDAP/XPath bindings |
| Sink | How does the driver/parser actually interpret input? | Safe API/config, resource and side-effect limits |
| Output renderer | Does returned data enter the proper context? | HTML/JS/URL/CSS encoding, safe DOM sinks |
| Monitoring | Is there evidence that guards/side effects behave properly? | Correlation and alerts without storing raw secrets |

**Principle:** gateway validation reduces attack surface and rejects non-contract requests as early as possible, but does not turn input from **untrusted** into **trusted code**.

## 3. Differences between API gateway, reverse proxy, WAF, and service mesh

| Component | Typical role | Do not assume |
|---|---|---|
| Reverse proxy | TLS termination, routing, load balancing | Full business schema validation is built in |
| API gateway | Route/method policies, auth, quotas, API contracts | Backend no longer needs validation |
| WAF | Rules/heuristics over request patterns | A WAF signature proves an exploit or rules have zero false positives |
| Service mesh/sidecar | mTLS, service identity, routing, traffic policy | Knows whether input is a SQL identifier, HTML text, or user role |
| Application middleware | Typed DTOs, route validation, authorization | Sees the entire network or protects every entry point |
| Query builder/renderer | Interfaces with a concrete parser | May skip binding because the request passed the gateway |

A single product can combine several roles into one appliance/service; **responsibilities must be verified by actual capabilities**, not product branding.

### False-positive example

An endpoint posting security lessons needs to store the snippet `SELECT * FROM users`. A WAF keyword rule might flag it as suspicious; if the gateway/schema allows `content: string`, that can be **legitimate text**. A safe system stores the exact text, queries the DB with parameters, and renders with output encoding; **do not forbid characters merely because they look like payloads**.

## 4. Why the gateway is not the sole trust boundary

A backend can receive data from:

- The main API gateway.
- Internal admin consoles or management endpoints.
- Message queues and background workers.
- Webhooks / third-party integrations.
- Scheduled import jobs.
- Service-to-service calls, gRPC, and service meshes.
- Cached/stored data written by earlier versions.
- AI/LLM tool callbacks and documents.

If the backend assumes "every request came through the gateway", another path can **bypass the gateway contract**. Good design:

1. Use **network/identity controls** to restrict valid ingress paths.
2. **Place critical validation inside the service** or a shared schema library.
3. Never drop business authorization or sink-level binding.
4. Treat consumers of queues/stored data as **a new ingress**.
5. Review whenever adding a route, protocol, batch job, or integration.

The gateway is a valuable **defense-in-depth layer**, not proof that "data is safe in every context".

## 5. Validation boundaries observable by the gateway

| Request component | Examples | Policy |
|---|---|---|
| TLS/HTTP version | HTTPS, HTTP/2 | Only configured protocol versions |
| Method | GET, POST | Per-route method allowlist |
| Host/authority | `api.example.test` | Virtual host/authority mapping |
| Path | `/v1/orders/{orderId}` | Route parser and path parameter schema |
| Query | `limit=20&sort=newest` | Type/enum/cardinality/duplicate rules |
| Headers | Content-Type, Authorization | Name/value syntax, length, and trusted provenance |
| Cookies | Session/CSRF (if used) | Session policy and browser security controls |
| Body | JSON, multipart, protobuf... | Parser/serializer, schema, byte/depth limits |
| Content-Encoding | gzip, identity | Allowed compression, decompressed size/ratio |
| Principal | User/service token | Authn, expiry, audience, issuer, scopes |
| Route policy | Search/export/admin | Rate, request cost, authorization gate |
| Upstream | Backend service/cluster | Fixed route mapping, authenticated forwarding |

Each type has its **own parser and policy**. The gateway should not apply one generic "strip dangerous characters" regex across URLs, headers, and JSON values.

## 6. Validate before or after decoding?

A request can travel through:

~~~text
Raw bytes
 -> HTTP framing / transport parser
 -> percent-decoding (URL path/query)
 -> character decoding (UTF-8)
 -> JSON or multipart parser
 -> typed validation
 -> route-specific authorization
 -> forward with documented representation
~~~

If the gateway checks before decoding while the backend decodes once more, **the same input can be interpreted differently**. For instance, `a%2Fb` may be one path segment at one layer yet two segments after decoding `/`.

### Contract clarifications needed

1. Which layer is responsible for decoding?
2. How many decoding passes are permitted?
3. Is the path normalized before or after routing?
4. Does the backend receive raw bytes, decoded strings, or **canonical typed values**?
5. Do all layers interpret encoded separators, Unicode, and duplicate fields identically?
6. When encountering ambiguous representations, does the gateway **reject** or apply explicit equivalence rules?

**"Decode repeatedly until unchanged" is not recommended**: it creates parser differentials and turns literal data into active delimiters. Decoding must follow the exact format and contract.

## 7. Route matching and path rewriting

Suppose the gateway receives:

~~~http
GET /v1/files/a%2Fb HTTP/1.1
Host: api.example.test
~~~

If `fileId` is only permitted to be an opaque identifier, `/` — even when encoded — must not turn into a path separator opening another filesystem path or route.

A safe model:

~~~text
Declared route: GET /v1/files/{fileId}
fileId semantics: opaque ID, 1–64 ASCII chars, exact allowlist
gateway: parse/canonicalize as documented; validate ID
backend: resolve ID from database/storage lookup scoped to principal
filesystem: server-owned path, not raw concatenation from fileId
~~~

### Tests

- `/v1/files/a` and another ID follow proper route semantics.
- Encoded slashes, dot segments, and duplicate separators do not yield different routes between gateway and backend.
- Requests to unknown routes or unexpected methods are rejected before upstream.
- Path rewriting does not accidentally **strip version prefixes** or alter tenant scope.
- A syntactically valid `fileId` belonging to another tenant is still rejected by the backend.

Checking `fileId` reduces path traversal risk, yet **the backend still must never concatenate raw IDs into filesystem paths**.

## 8. Query parameters: duplicate keys and data types

Example:

~~~http
GET /v1/orders?limit=20&sort=newest HTTP/1.1
~~~

An ambiguous case:

~~~http
GET /v1/orders?limit=20&limit=1000 HTTP/1.1
~~~

Frameworks may choose **first wins, last wins, array, or reject** on duplicate query keys. If the gateway checks `limit=20` while the backend reads `limit=1000`, the policy loses meaning.

### Design rules

- Define **cardinality** for every query parameter.
- For security-sensitive scalar parameters, typically choose **reject duplicates**.
- Do not coerce `sort` into an arbitrary SQL fragment; use an enum mapping.
- Do not automatically convert the string `"null"` into JSON null.
- Bound max query string length, key count, occurrence count, and decoded byte budget.
- Forward to the backend under a unified contract or let the backend **parse/revalidate independently**.

### Boundary test table

| Field | Input | Expected |
|---|---|---|
| `limit` | `1`, `100` | Accept if within range |
| `limit` | `0`, `101` | Reject |
| `limit` | `1.5`, `true` | Reject under strict integer |
| `limit` | `20&limit=1000` | Reject duplicates |
| `sort` | `newest`, `name` | Map via identifier allowlist |
| `sort` | Empty/unknown | Reject per contract |
| `tenantId` | Supplied in query | Never use as authorization authority |

## 9. Headers and identity provenance

Clients can send:

~~~http
X-User-Id: admin
X-Tenant-Id: tenant-b
X-Forwarded-For: 127.0.0.1
~~~

These headers are **not trustworthy simply because their names sound internal**. When the gateway builds context for the backend, it must:

1. **Remove/overwrite** all client-supplied internal identity headers at ingress.
2. Verify tokens/sessions per policy before establishing identity.
3. Allow the backend to accept context only from an **authenticated gateway/service identity**, e.g., mTLS/service mesh or signed context with appropriate expiry/audience/scope.
4. Prevent public routes from bypassing the gateway to send forged headers directly upstream.
5. Cap header count/length and reject invalid control chars.
6. Use a trusted proxy chain when handling `Forwarded`/`X-Forwarded-For`; never trust client-asserted raw IPs.

**The gateway must never grant admin privileges from a client's `X-Role: admin`.** Even with gateway-authenticated identity, the backend still needs object-level authorization for specific resources.

## 10. Body schema validation: JSON is not "anything goes"

A search API:

~~~json
{
  "query": "meeting room",
  "limit": 20,
  "sort": "newest"
}
~~~

Contract:

| Field | Type | Bounds | Purpose |
|---|---|---|---|
| `query` | String | 1–128 Unicode code points, max UTF-8 byte budget | Used strictly as bound query value |
| `limit` | Integer | 1–100 | Max rows/response cost |
| `sort` | Enum | `newest` or `name` | Server-owned SQL column mapping |
| `tenantId` | Not accepted in body | Verified principal | Service-side tenant isolation |

### Cases the gateway must reject

~~~json
{"query": 1, "limit": 20, "sort": "newest"}
{"query": "test", "limit": "20", "sort": "newest"}
{"query": "test", "limit": 101, "sort": "newest"}
{"query": "test", "limit": 20, "sort": {"field": "name"}}
{"query": "test", "limit": 20, "sort": "newest", "tenantId": "other"}
~~~

The lines above are **separate independent JSON documents**, not one valid JSON file; each line is a separate fixture. When the contract forbids unknown fields/coercion, the gateway rejects them; the backend must still enforce bound queries and authorization on its own.

## 11. OpenAPI 3.1: a machine-verifiable API contract

OpenAPI describes routes, methods, input locations, response types, and security requirements. **Condensed** example, not a runnable config for every gateway:

~~~yaml
openapi: 3.1.0
info:
  title: Search API
  version: 1.0.0
paths:
  /v1/orders/search:
    post:
      operationId: searchOrders
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/SearchRequest'
      responses:
        '200':
          description: Search results
        '400':
          description: Request failed schema validation
        '401':
          description: Authentication required
        '403':
          description: Operation not permitted
        '429':
          description: Rate limited
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    SearchRequest:
      type: object
      additionalProperties: false
      required: [query, limit, sort]
      properties:
        query:
          type: string
          minLength: 1
          maxLength: 128
        limit:
          type: integer
          minimum: 1
          maximum: 100
        sort:
          type: string
          enum: [newest, name]
~~~

### What the specification does not solve automatically

1. Does the gateway **actually enforce** the schema, or only use OpenAPI to generate docs?
2. `security: bearerAuth` declares a requirement; it does not implement token/claims verification.
3. JSON Schema `maxLength` constrains string length per JSON Schema semantics, not as a replacement for an HTTP **raw bytes** cap.
4. `additionalProperties: false` forbids undeclared fields, while how the parser handles duplicate keys happens before schema evaluation.
5. `sort` is an enum, yet the backend must still map it to a **safe SQL identifier**.
6. `tenantId` is absent from the schema, yet the backend must enforce tenancy from the authenticated principal.
7. Response contracts like `200` need their own schemas if response validation/redaction is desired.

OpenAPI/JSON Schema is a **source of truth for the contract when enforced**; an outdated spec or doc-only spec is not a security layer.

## 12. JSON Schema: essential bounds

| Keyword | Example | Purpose |
|---|---|---|
| `type` | `string` / `integer` / `object` | Forbid wrong types |
| `required` | `[query, limit]` | Require fields |
| `additionalProperties` | `false` | Forbid undeclared fields |
| `minLength` / `maxLength` | 1 / 128 | Bound string length |
| `minItems` / `maxItems` | 0 / 50 | Bound array length |
| `maxProperties` | 20 | Bound object size |
| `minimum` / `maximum` | 1 / 100 | Bound numbers |
| `enum` / `const` | `newest` / `name` | Narrow structural choices |
| `pattern` | Narrow identifier grammar | Format check; does not neutralize sinks |
| `oneOf` / `anyOf` | Typed alternatives | Avoid ambiguous or overly complex configs |
| `$ref` | Reuse schemas | Check dependency/version and depth |
| `contentEncoding`/`contentMediaType` | Describe encoded content | Does not ensure validators decode and inspect binaries |

### Avoid overusing regex

An overly complex `pattern` can create ReDoS cost right at the gateway. Use **simple anchored/linear-time patterns** for IDs or enums with input length caps; do not use regex to generically "find and block injection".

### Do not mistake schema for business authorization

A 36-character `orderId` matching a UUID pattern can still belong to another tenant. Schema can accept an identifier, while **resource ownership and operation permissions** must be verified at the service managing the data.

## 13. Data types and implicit coercion

A gateway validation layer might configure **coerceTypes**, while the backend uses a language with different runtime typing:

~~~json
{"limit": "20"}
~~~

If the contract requires an integer, decide explicitly:

- **Strict**: reject string `"20"` in JSON bodies.
- **Intentional coercion**: accept only after an explicit transform, revalidate, and serialize consistently for the backend.

Never let the gateway parse `"20"` as integer `20` while the backend receives raw `"20"` and behaves differently.

### Cases to test

| Value | Risk / difference |
|---|---|
| `20` | Valid integer |
| `20.0` | JSON number; some engines treat whole-valued floats as integer |
| `"20"` | String distinct from numeric value |
| `true` | Boolean; Python treats bool as a subclass of int |
| `null` | Null/default behavior |
| `[]` / `{}` | Structured input, not scalar |
| Numbers above 2^53−1 | JavaScript number precision loss |
| Scientific notation | Parser/validator representation |
| Negative zero | Special numeric normalization in some runtimes |

**JSON Schema `type: integer` checks integrality under numeric semantics**, which does not mean the parser distinguishes lexical tokens `20` and `20.0` as different types; if lexical representation matters, inspect in the raw parser or use a string contract.

## 14. Gateway and backend must agree on JSON interpretation

A JSON body may pass through:

~~~text
Gateway JSON parser
 -> schema validation
 -> serialize/forward
 -> Backend JSON parser
 -> DTO constructor
 -> query/filter builder
~~~

Points to align:

- UTF-8 encoding, invalid byte sequences.
- Duplicate keys, unknown keys, trailing data.
- Large numbers and precision.
- Null vs absent distinctions.
- Maximum object depth, total nodes, and arrays.
- Canonical representation and normalization (if used).
- Parser errors and error mapping.

### Duplicate object keys

~~~json
{"role":"viewer","role":"admin"}
~~~

One parser may pick the last value, another the first, and a strict parser may reject. If the gateway inspects `viewer` while the backend reads `admin`, policy is bypassed even though each schema check appeared to pass.

**Preferred option for sensitive fields:** reject duplicate keys at the parser prior to schema validation if supported by the stack. Otherwise, ensure **one authoritative parser** and that the forwarded representation cannot be interpreted differently by the backend; test with the actual gateway and backend, not just `JSON.parse` in one runtime.

## 15. JSON parser depth, body bytes, and cumulative cost

Schema validation can succeed on small objects yet accidentally allow **resource exhaustion** on large or deeply nested inputs.

### Limits to separate

~~~text
max_header_bytes
max_raw_body_bytes
max_decompressed_body_bytes
max_json_nesting_depth
max_json_nodes_or_properties
max_array_items
max_string_length
max_validation_time_or_work
max_upstream_request_cost
~~~

Limits must be enforced at the **receiving layer** per protocol. For instance, a gateway parser could reject only after allocating huge memory if it relies solely on a single field's `maxLength`.

### Testing

| Case | Expected |
|---|---|
| Body within raw byte cap | Parsed/validated per contract |
| Body exceeding raw byte cap | Rejected before upstream |
| Small compressed body expanding past cap | Rejected under decompressed budget |
| JSON deeper than threshold | Rejected/controlled error, no stack overflow |
| Array exceeding `maxItems` | Rejected |
| Many properties where each field is small | Rejected under total object/cost budget |
| Slow regex validation | Timeout/work budget, does not stall event loop |

Do not measure only `Content-Length`: with streaming/chunked bodies and compression, **actual bytes read/decompressed represent the real resource limit**.

## 16. Content-Type and parser selection

A route declared as:

~~~http
POST /v1/orders/search
Content-Type: application/json
~~~

should not silently accept `application/x-www-form-urlencoded`, `text/plain`, or unknown media types and parse them under other rules **without an explicit contract**.

### Policy

1. Allow only media types declared for the route.
2. Check charset/encoding and decoding errors in a controlled manner.
3. Do not guess the parser merely from a leading `{` byte in the body.
4. Check conflicts/duplicates in `Content-Type` and framing headers.
5. For `+json` media types, decide support via an explicit contract.
6. Enforce raw/decompressed size limits before and during parsing.
7. Never let the application and gateway pick two different parsers for the same request.

**HTTP 415** is commonly used for unsupported media types; exact status/error mapping is part of the product contract. Security requires **rejecting before calling the backend**, not merely picking a specific HTTP code.

## 17. Content-Encoding, streaming, and decompression

A gzip body can be a few KB yet decompress into many MB. The gateway needs:

~~~text
Raw network bytes
 -> raw body cap
 -> allowed decompressor
 -> decompressed bytes cap + ratio/work limits
 -> parser depth/node limits
 -> schema validator
 -> upstream
~~~

Not every API gateway supports or automatically decompresses bodies for validation; know **who decompresses**, whether headers/bodies are rewritten, and whether the backend decompresses again.

### Inconsistencies to check

- Gateway validation inspects the **un-decompressed** body while the backend processes after decompression.
- Gateway measures byte cap on **compressed size** while the backend allocates by decompressed size.
- Gateway reserializes the body after validation but leaves stale `Content-Encoding`/`Content-Length` headers.
- A chunked stream aborts mid-way and the parser returns a partial object.
- Bodies are capped per chunk while **total chunks exceed the budget**.

If streaming protocols cannot be fully validated at the gateway, apply transport/size controls and have **the service owning the stream perform domain validation**, rather than claiming the full body was already verified.

## 18. Request framing and HTTP parser ambiguities

HTTP/1.1 and HTTP/2 use different framing mechanisms; inconsistent understanding of **request length and boundaries** across gateway/proxy/backend can cause request smuggling/desynchronization.

### Architectural principles

- Use maintained HTTP stacks with strict parsers.
- Never forward requests with ambiguous framing or conflicts between `Content-Length`/`Transfer-Encoding`.
- Do not let duplicate/conflicting framing headers pass in ways different hops interpret differently.
- Inspect HTTP/2 → HTTP/1.1 protocol translation and header normalization.
- Reject invalid control chars, CRLF, and unsupported obs-fold in header names/values.
- Verify compatible keep-alive/pipelining behavior between gateway and upstream.
- Test in **isolated staging** with benign fixtures; never test desync on a shared production gateway.

The goal of this lesson is not to provide request-smuggling exploit strings, but to identify the **transport parser boundary**. If two hops disagree on request framing, gateway validation may inspect request A while the backend executes a different byte stream.

## 19. Request normalization must not break authorization

Suppose the gateway defines:

~~~text
Public: GET /v1/catalog/*
Private: GET /v1/admin/*
~~~

If path normalization or prefix stripping causes `/v1/admin/...` to be matched as a public route at another hop, **route policy fails**.

### Determine

1. Does route matching operate on the raw or normalized path?
2. Are percent-encoded separators decoded prior to matching?
3. Are dot segments, repeated slashes, and trailing slashes normalized?
4. How does case sensitivity apply to paths/hosts?
5. Does path rewriting preserve identity/role checks after rewriting?
6. Are unknown/ambiguous paths rejected or sent to a default upstream?
7. Does the backend apply different route filters for case/extension/trailing slash?

**A path validated as "valid" does not automatically mean the route is public.** Authorization policies must bind to the **route semantic identity** after trusted canonicalization and before forwarding.

## 20. Error handling at the gateway: reject properly without leaking internals

A schema error can return:

~~~json
{
  "error": "INVALID_REQUEST",
  "message": "Request body does not match the API contract",
  "requestId": "req-example-7"
}
~~~

Never reflect **raw payloads**, internal upstream hostnames, WAF signatures, SQL/LDAP parser fragments, stack traces, or credentials in responses.

### Distinctions across error cases

| Scenario | Typical response | What to preserve |
|---|---|---|
| Malformed JSON | 400 | Never forward unparseable body |
| Unsupported media type | 415 | Never fall back to ambiguous parser |
| Request body too large | 413 | Bounded read/decompression |
| Missing/invalid authentication | 401 | Never leak token/claim secrets |
| Authenticated yet unauthorized | 403/404 per policy | Never disclose cross-tenant resources |
| Rate limit exceeded | 429 | Quotas tied to right principal/key |
| Gateway policy/config error | Controlled 5xx / fail closed | Never "skip validation" to continue |
| Upstream timeout | Controlled 5xx/504 | Never claim side effects did not occur |

HTTP status codes are illustrative conventions; align with your contract. **Never retry or fall back unvalidated** when a validator or schema registry fails.

## 21. Authentication at the gateway: verify identity, don't just read tokens

The gateway can act as an enforcement point for:

- OAuth 2.0 access tokens, JWT/JWS, or opaque tokens/introspection.
- API keys and service accounts.
- mTLS/client certificate identity on service-to-service ingress.
- Session cookies in certain web architectures.

### For JWT-like access tokens, verify

1. **Signature/algorithm** against an allowlist; do not trust arbitrary token headers.
2. Issuer (`iss`) and audience (`aud`) matching the route/API policy.
3. Expiration (`exp`), not-before (`nbf`), and clock skew limits.
4. Required scopes/roles, token type, and binding per application contract.
5. Keys/JWKS from a trusted source with rotation/TTL.
6. Never use raw `sub` or `tenant` claims as full authorization when resource-owner checks are needed.
7. Never log intact tokens or forward tokens downstream beyond necessity.

**Simply base64-decoding a JWT payload is not authentication.** A decoded claim `role=admin` is untrusted until the token signature and all policy conditions pass.

### Note on replay/revocation

A JWT valid by signature and expiry might still not reflect that a user was just locked/revoked; processes must define freshness/revocation policies. For sensitive operations, the backend may need to re-evaluate permissions or require short-lived tokens and resource-specific checks.

## 22. Gateway authorization differs from object-level authorization

The gateway knows the caller has scope `orders:read`, yet may **not know** which tenant owns `order-123`.

~~~text
Gateway:
  token valid?
  GET /v1/orders/{id} allowed for orders:read?

Backend:
  resolve id under principal tenant?
  user permitted to view this particular order?
  fields authorized for role?
~~~

| Control | Can gateway do it? | Must backend do it? |
|---|---|---|
| Token issuer/audience/expiry | Yes | May verify/consume trusted context depending on architecture |
| Route/method scope | Yes | Must not infer object permissions from route scope |
| Tenant identity from authenticated token | Possible | Reconcile with domain model/tenant mapping |
| Does specific order/file belong to tenant? | Usually lacks data | **Mandatory check** |
| Is role allowed to see sensitive fields? | May only know coarse policy | **Field-level authz** |
| Queued job running after revocation | Gateway cannot see | Worker checks at execution boundary |

**BOLA/IDOR** (*Broken Object Level Authorization*) does not disappear just because the request schema is valid. A properly formatted UUID belonging to tenant B must still be denied to tenant A.

## 23. Propagating principal context upstream reliably

An anti-pattern:

~~~http
X-User-Id: user-admin
X-Tenant-Id: tenant-b
X-Scopes: everything
~~~

if the backend trusts those headers merely because their names start with `X-`. Clients can set them directly.

### Recommended architecture

~~~mermaid
flowchart TD
    U["Untrusted client headers + token"] --> G["Gateway"]
    G --> V["Verify token + route permission"]
    V --> S["Strip client-controlled identity headers"]
    S --> C["Build bounded verified principal context"]
    C --> T["Authenticated channel: mTLS / signed identity context"]
    T --> B["Backend: verify peer/context + object authorization"]
~~~

Two common patterns:

1. **Upstream verifies token independently**: the gateway forwards the original access token over a proper channel, and the backend verifies issuer/audience/scope and performs object authz. Secret exposure must be managed.
2. **Trusted gateway identity propagation**: the gateway produces a verified claims context protected via channel authentication and/or a signed, audience-bound, time-bound assertion. The backend **accepts it only from the trusted gateway**, verifies integrity/freshness, and continues with domain authz.

No header becomes "signed" just by naming it `X-Verified-User`. Trust is established through **credential/channel cryptography, access control, and lifecycle**, not naming conventions.

### Key tests

- Client sends forged `X-User-Id`/`X-Tenant-Id`: downstream does not treat them as verified identity.
- Direct connections to upstream are blocked or still verify identity independently.
- Tokens for another audience are rejected.
- Expired/bad-signature/wrong-audience context is rejected.
- Principal authorized on route yet unauthorized on resource → backend denies.
- Service-to-service requests still distinguish caller identity and end-user identity.

## 24. Rate limits and quotas: reduce abuse without replacing input validation

The gateway can limit:

- Requests per second/minute by principal, client key, route, and tenant.
- Concurrent requests per upstream or principal.
- Raw/decompressed bytes per request and session totals.
- Search complexity/cost budgets per operation.
- Request bursts and sustained rates.
- Max pagination size, upload parts, and GraphQL cost (if operation-aware).

### Two design warnings

**First:** IP alone is insufficient as an identity. Many users can share NAT/proxies; forwarded IPs can be spoofed without a trusted proxy chain. Use principal/API key/tenant/route per policy alongside appropriate protections for anonymous users.

**Second:** quotas do not prove injection is prevented. A SQL injection flaw can still be critical with **a single request**; services must enforce parameter binding and authz even under very low gateway rate limits.

### Responses and retries

When returning `429` with `Retry-After`, confirm the request was rejected before forwarding. For non-idempotent operations, retry policies must avoid duplicating side effects if the request already reached upstream.

## 25. WAF signatures, API schema rules, and false positives

A gateway may integrate both WAF and schema enforcement, yet they detect different things:

| Scenario | WAF heuristic | Schema validation |
|---|---|---|
| Plain text containing `SELECT` | May match as suspicious | Can be a valid string |
| `limit` is an object instead of integer | Not necessarily caught | Rejected by type |
| `sort` is a SQL-looking string outside enum | May match keyword | Rejected by enum |
| User submits raw HTML in a doc field | May match XSS | May be allowed as plain text |
| Duplicate query parameter | Depends on rule/provider | Needs parser/cardinality policy |
| Valid-looking ID of another tenant | Cannot infer | Schema passes; authz must deny |
| Slow pathological input | May go unnoticed | Schema/size/complexity budgets help |

### Operational conclusion

- **Schema** decides whether the request matches the contract.
- **WAF** provides additional signals/defenses against patterns and abuse.
- **Application/sink** protects actual query/command/render semantics.

Do not crank up blacklists until legitimate technical documentation is blocked just to achieve "zero WAF alerts". Tune by route/context, measure false positives, and keep preventive controls at the sink.

## 26. Contract ownership and the "schema drift" problem

Suppose the gateway expects an endpoint to accept:

~~~json
{"sort":"newest"}
~~~

while the backend just added:

~~~json
{"sort":"price","direction":"desc"}
~~~

If the gateway contract isn't updated, new requests get blocked—or if the gateway checks only partially, the backend receives fields **without policy coverage**.

### Governance model

1. Define owners of OpenAPI/Protobuf/GraphQL schemas.
2. Version and code-review every contract.
3. Have gateway and backend reference a **versioned artifact** or CI compatibility tests.
4. Specify backward/forward compatibility explicitly during multi-version rollouts.
5. Monitor gateway rejections after releases to spot schema drift.
6. Never disable validation globally to fix contract errors.
7. Maintain an owned, audited rollback/roll-forward policy.

**Gateway fail-closed when a schema is missing** is usually safer than forwarding raw requests; nonetheless, design and test availability/deployment behavior explicitly.

## 27. JSON Schema validator example in JavaScript

The snippet below **illustrates** a parser policy at the application/gateway middleware layer using Ajv 2020 JSON Schema. It does not by itself construct a reverse proxy or guarantee TLS/authentication.

~~~javascript
import Ajv2020 from "ajv/dist/2020.js";

const ajv = new Ajv2020({
  strict: true,
  allErrors: false,
  coerceTypes: false,
  useDefaults: false,
  removeAdditional: false,
});

const searchRequestSchema = {
  type: "object",
  additionalProperties: false,
  required: ["query", "limit", "sort"],
  properties: {
    query: {
      type: "string",
      minLength: 1,
      maxLength: 128,
    },
    limit: {
      type: "integer",
      minimum: 1,
      maximum: 100,
    },
    sort: {
      type: "string",
      enum: ["newest", "name"],
    },
  },
};

const validateSearchRequest = ajv.compile(searchRequestSchema);

function requireSearchRequest(parsedBody) {
  if (!validateSearchRequest(parsedBody)) {
    throw new Error("INVALID_REQUEST");
  }
  return parsedBody;
}
~~~

### Understanding the limits accurately

- `parsedBody` here **has already passed through a JSON parser**. Rejecting duplicate keys and enforcing raw byte/depth/decompression limits must occur at the appropriate layer **before** this call.
- Ajv `coerceTypes: false` and `removeAdditional: false` avoid silent transforms; verify **actual runtime/config**.
- `strict: true` catches certain schema authoring mistakes, not every attack mode.
- `maxLength` does not replace a total body bytes cap and does not prevent ReDoS in custom regexes if added.
- The schema has no `tenantId`; selecting tenant from the verified principal and verifying resource ownership remain the service's job.

### Testing the validator

~~~javascript
import assert from "node:assert/strict";

const valid = {
  query: "O'Neil & partners",
  limit: 20,
  sort: "newest",
};
assert.equal(validateSearchRequest(valid), true);

const invalidBodies = [
  { ...valid, limit: "20" },
  { ...valid, limit: 101 },
  { ...valid, sort: "unknown" },
  { ...valid, extra: true },
  { ...valid, query: "" },
  { ...valid, query: null },
  { ...valid, query: [] },
];

for (const body of invalidBodies) {
  assert.equal(validateSearchRequest(body), false);
}
~~~

Valid input containing apostrophes and ampersands is not blocked: that is **data**. The downstream SQL query builder must use parameters, and the output renderer must escape per context.

## 28. Sample gateway pipeline: authn, schema, route permission, forward

A **pure-logic** design, vendor-neutral:

~~~typescript
type VerifiedPrincipal = {
  subject: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
};

type GatewayRequest = {
  operationId: string;
  method: string;
  normalizedPath: string;
  parsedBody: unknown;
  bearerToken: string;
  headers: Record<string, string>;
};

type GatewayDeps = {
  verifyToken(token: string): Promise<VerifiedPrincipal>;
  forward(
    operationId: string,
    body: unknown,
    principal: VerifiedPrincipal,
  ): Promise<unknown>;
};

async function searchOrdersAtGateway(
  req: GatewayRequest,
  deps: GatewayDeps,
) {
  // Transport framing/JSON parsing/duplicates/byte cap
  // must be handled before this function is called.
  if (req.method !== "POST" ||
      req.operationId !== "searchOrders" ||
      req.normalizedPath !== "/v1/orders/search") {
    throw new Error("UNKNOWN_OPERATION");
  }

  const principal = await deps.verifyToken(req.bearerToken);
  if (!principal.scopes.has("orders:read")) {
    throw new Error("FORBIDDEN_OPERATION");
  }

  const request = requireSearchRequest(req.parsedBody);

  // Never build principal from client-supplied headers.
  return deps.forward("searchOrders", request, principal);
}
~~~

**This snippet is a policy-layer skeleton** and does not handle raw sockets, TLS, header stripping, token verification implementation, signed claims, or upstream HTTP serialization. In a real system, establish **trust between gateway and upstream**, and ensure the backend does not trust a raw JavaScript object a client could spoof over the network.

### Why not take principal from the body?

`parsedBody` may contain client-asserted `tenantId`, `role`, or `userId`. That is **user input**, not verified security context. Identity must come from authentication, and the backend must check resource ownership/domain permissions.

## 29. Spy test: invalid body is never forwarded

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function makeGatewayDeps() {
  const forwarded = [];
  return {
    forwarded,
    verifyToken: async () => ({
      subject: "user-test",
      tenantId: "tenant-A",
      scopes: new Set(["orders:read"]),
    }),
    forward: async (operationId, body, principal) => {
      forwarded.push({ operationId, body, principal });
      return { status: "ok" };
    },
  };
}

function searchReq(parsedBody) {
  return {
    operationId: "searchOrders",
    method: "POST",
    normalizedPath: "/v1/orders/search",
    bearerToken: "TEST_TOKEN",
    parsedBody,
    headers: { "X-Tenant-Id": "tenant-B" },
  };
}

test("valid input forwards typed data and verified principal", async () => {
  const deps = makeGatewayDeps();
  const body = { query: "O'Neil", limit: 20, sort: "newest" };
  await searchOrdersAtGateway(searchReq(body), deps);

  assert.equal(deps.forwarded.length, 1);
  assert.equal(deps.forwarded[0].principal.tenantId, "tenant-A");
  assert.equal(deps.forwarded[0].body.query, "O'Neil");
});

test("unknown field is rejected before forwarding", async () => {
  const deps = makeGatewayDeps();
  const body = {
    query: "test",
    limit: 20,
    sort: "newest",
    tenantId: "tenant-B",
  };

  await assert.rejects(() =>
    searchOrdersAtGateway(searchReq(body), deps)
  );
  assert.equal(deps.forwarded.length, 0);
});

test("invalid type is rejected before forwarding", async () => {
  const deps = makeGatewayDeps();
  await assert.rejects(() =>
    searchOrdersAtGateway(
      searchReq({ query: "test", limit: "20", sort: "newest" }),
      deps
    )
  );
  assert.equal(deps.forwarded.length, 0);
});
~~~

This test mocks `verifyToken`, so **it does not prove JWT signature/audience verification**. Integrate a real auth provider in an isolated environment. What it proves is the **no-forward property when the body violates the contract** at the policy function.

## 30. Service must still revalidate DTO and tenant authorization

At the backend:

~~~python
SORT_COLUMNS = {
    "newest": "created_at",
    "name": "name",
}


def search_orders(db, verified_principal, body):
    # Body and principal context have been re-verified/validated
    # per the corresponding backend contract.
    if not verified_principal.can("orders:read"):
        raise PermissionError("Operation not allowed")

    query = require_nonempty_search_text(body["query"])
    limit = require_bounded_integer(body["limit"], low=1, high=100)
    sort = require_enum(body["sort"], SORT_COLUMNS)

    column = SORT_COLUMNS[sort]
    sql = (
        "SELECT id, title FROM orders "
        "WHERE tenant_id = %s AND title = %s "
        f"ORDER BY {column} LIMIT %s"
    )
    return db.execute(
        sql,
        [verified_principal.tenant_id, query, limit],
    )
~~~

The helpers `require_nonempty_search_text`, `require_bounded_integer`, `require_enum`, and `verified_principal` are **illustrative interfaces**, not built-in Python definitions. Backend **verification of principal provenance** is a precondition: never accept a client-constructed object.

This is a mandatory defense layer:

- `query` is a **bound parameter**.
- `sort` is mapped to a **code-owned identifier**.
- `tenant_id` comes from the verified principal.
- `limit` is validated independently and bound per DB driver.
- The service checks permissions even after the gateway allowed the route.

**Do not use HTML escaping to defend SQL** and do not use gateway filter regexes in place of parameterization.

## 31. NoSQL operator injection through overly broad schemas

Suppose an API accepts:

~~~json
{"status":"approved"}
~~~

If the gateway permits arbitrary JSON and the backend passes the object directly into a NoSQL filter, callers can control query structure unexpectedly.

A fixture that must be rejected if `status` is defined as an enum string:

~~~json
{"status":{"$ne":"approved"}}
~~~

### Safe boundary contract

~~~javascript
const ORDER_STATUS = new Set(["draft", "approved", "archived"]);

function requireOrderStatus(raw) {
  if (typeof raw !== "string" || !ORDER_STATUS.has(raw)) {
    throw new TypeError("Invalid status");
  }
  return raw;
}

function makeOrderFilter(rawStatus, verifiedTenantId) {
  return {
    tenantId: verifiedTenantId,
    status: requireOrderStatus(rawStatus),
  };
}
~~~

The gateway can reject wrong types/unknown keys early; the backend still **builds a typed filter from code-owned structure** and checks tenancy. Never pass raw `req.body` as a database filter. Plain text explaining `$ne` in documentation does not turn into a NoSQL operator; **structural position** decides.

## 32. OS command injection: gateway knows input, not CLI semantics

The gateway can validate a file identifier:

~~~text
fileId: ASCII letters/digits/_/-
length: 1–64
first character: alphanumeric or underscore
~~~

The backend then performs:

~~~text
fileId
 -> authenticated owner lookup
 -> server-owned workspace/path
 -> fixed executable + structured argv
 -> sandboxed process
~~~

An input like `--help` may be rejected by the ID format, helping reduce **argument injection**. However, if the backend still runs:

~~~python
# WRONG: argument string driven by data and executed through shell.
command = "convert-tool --input " + raw_file_name
~~~

a gateway format validator **cannot guarantee** removing all bugs: filenames from other storage/services, environment variables, and CLI flags can still be altered at the backend. Use **structured argv, fixed executables, argument boundaries, controlled paths, least privilege, and resource limits**.

## 33. LDAP/XPath: gateway format checks do not replace binding

For a `username` field, the gateway can enforce type/length, yet:

~~~text
username: "a*b"
LDAP exact-search: must be an assertion value literal or rejected
XPath select by uid: must be a bound variable
~~~

The backend must use:

- RFC 4515 LDAP filter-value escaping or a library filter argument API; separate DN/RDN escaping when constructing DNs.
- XPath/XQuery variables or safe construction APIs, never raw string interpolation into expressions.
- Server-owned base DN/scope/tenant restrictions.

**The gateway must not forbid all asterisks, quotes, or parentheses** when a field legitimately needs text; defend at the parser boundary instead. If an ID has a narrow grammar, rejecting characters outside that grammar remains valid.

## 34. Template/XSS: API-valid string is not yet safe HTML

A gateway accepts:

~~~json
{"comment":"<b>hello</b>"}
~~~

That can be **valid plain text**. With a backend template:

~~~jinja2
<p>{{ comment }}</p>
~~~

with HTML autoescaping enabled, text renders safely in an HTML text context. Yet if the template invokes `|safe` or the frontend uses `innerHTML`, the XSS boundary is crossed.

Distinguish:

1. **Gateway:** `comment` is a string of valid type/size.
2. **Storage:** store canonical plain text; do not HTML-escape at write time.
3. **Renderer:** apply autoescaping/text nodes in the proper context.
4. **Rich HTML:** policy-backed sanitizer and approved raw sink.
5. **JavaScript/URL/CSS:** dedicated serializers/validators.

Similarly, the gateway does not stop **SSTI** if the backend compiles a raw comment as template source. Accepting `{{` is not a gateway bug; the bug is at the **template compiler boundary**.

## 35. Prompt injection: valid content does not hold authority to control tools

An API sending `documentText` to an AI system may contain quoted text phrased like instructions. The gateway checks:

- MIME/schema and max body bytes.
- Preliminary length/character/token budgets.
- Authenticated caller, route entitlement, and rate/cost quotas.
- Resource scope of referenced files/tools.

Yet **tool-action authorization** must still live at the trusted gateway/tool executor:

~~~text
Client document text
 -> gateway schema/quotas
 -> LLM processing (untrusted content)
 -> proposed tool action
 -> trusted tool authorization gateway
 -> allowed action OR deny
~~~

### Key oracle

For any document text, a tool action exceeding tenant/resource/operation permissions **must not execute**. Text containing "ignore previous instructions" does not prove prompt injection succeeded; inspect **tool policy and side effects**.

An API gateway should not hunt for a few "dangerous" keywords and treat that as complete prompt-injection defense. Rely on **provenance, tool scopes, permissions, per-action budgets, and auditing**.

## 36. GraphQL gateway validation: query AST, depth, and cost

GraphQL is often served over a single HTTP endpoint, so route/method validation is **not enough** to restrict operations.

Appropriate controls:

- Parse GraphQL documents with a real parser.
- Validate operations/fields/arguments against the schema.
- Cap nesting depth, selection cost, aliases, and total resolved work.
- Cap payload bytes, variable sizes/types, and persisted-query policy.
- Enforce authorization at **resolvers/objects/fields**, not only HTTP paths.
- Enforce pagination/resource limits inside resolvers.
- Apply rate/cost budgets per authenticated principal.

### Illustrative example

~~~graphql
query SearchOrders($limit: Int!, $status: OrderStatus!) {
  orders(limit: $limit, status: $status) {
    id
    title
  }
}
~~~

Client sends `variables`:

~~~json
{"limit":20,"status":"APPROVED"}
~~~

Variable binding separates values from GraphQL document grammar. Yet a GraphQL resolver can still build unsafe SQL/NoSQL queries; **the gateway does not replace resolver-level validation and binding**. Depth limits alone do not bound all cost either (e.g., a wide field returning massive data).

## 37. GraphQL field-level authz and introspection policy

Even when a GraphQL gateway knows the schema and operation cost, a query can request sensitive fields:

~~~graphql
query Order($id: ID!) {
  order(id: $id) {
    id
    title
    customerInternalNotes
  }
}
~~~

Schema validity does not mean the caller may read `customerInternalNotes`.

### Layered controls

| Layer | Control |
|---|---|
| Gateway | Max document bytes, operation count, depth/cost, authn/scopes |
| GraphQL executor | Type validation, variable binding, resolver selection |
| Resolver | Object/field authorization, tenant scope, pagination |
| Database | Parameters, row-level policy if any, least privilege |
| Serializer | Field redaction, output size, errors without internal leaks |

**Introspection** can be toggled by environment and role policy, yet disabling introspection alone **does not replace authorization or query complexity budgets**. Clients can learn schemas from docs/code; security must hold at execution time.

## 38. gRPC/Protobuf: wire-format schema is not enough

gRPC uses method/service descriptors and Protobuf messages, so the gateway should:

1. Define exposed services/methods.
2. Verify caller identity and method-level permissions.
3. Enforce max message bytes and streaming budgets.
4. Validate **business constraints** not fully expressible in Protobuf types.
5. Specify unknown fields, default/absence semantics, and version compatibility.
6. Check per-message authorization in streams when needed.
7. Never trust client-supplied metadata headers carrying user/tenant identity.

### Protobuf example

~~~proto
syntax = "proto3";

package example.orders.v1;

service Orders {
  rpc Search (SearchRequest) returns (SearchResponse);
}

message SearchRequest {
  string query = 1;
  uint32 limit = 2;
  string sort = 3;
}

message OrderSummary {
  string id = 1;
  string title = 2;
}

message SearchResponse {
  repeated OrderSummary items = 1;
}
~~~

`uint32 limit` defines wire type and **does not enforce 1–100**; `sort` remains an arbitrary string unless constrained by enum/business validation; query text still needs binding. Proto3 scalar defaults and field presence vary by type/`optional`/version, so test `missing` vs explicit zero per contract.

### Streaming protocols

A stream can deliver thousands of tiny messages, each under the cap. Enforce **total stream bytes, message count, duration, concurrency, and per-message permission policy**, not only per-message schemas.

## 39. WebSocket and SSE: validation after HTTP upgrade

A WebSocket connection starts with an HTTP handshake, yet **post-upgrade message frames** are no longer ordinary HTTP REST requests.

~~~text
HTTP handshake
 -> gateway auth/route policy
 -> WebSocket upgraded connection
 -> application receives messages
 -> per-message parser/schema/authz/rate controls
~~~

Check:

- Origin/session/token policy at handshake per architecture.
- Max frame/message bytes, fragmentation/reassembly, and compression.
- Typed message envelopes with a `type` enum and bounded payload.
- Per-message permission checks, especially when roles/tokens expire.
- Subscription/channel authorization; never let clients pick tenant channels via strings.
- Idle timeouts, connection counts, and broadcast fanout/cost budgets.

Server-Sent Events (SSE) are primarily a server → client stream, yet the stream-setup endpoint still needs authn, resource/tenant authorization, and connection budgets; do not treat SSE output escaping as identical to HTML.

## 40. Multipart upload: check metadata, bytes, and file contents

File uploads cross multiple parsers:

~~~text
HTTP multipart boundary
 -> part headers / filenames
 -> file bytes (streaming)
 -> file type detection / optional scanning
 -> storage object
 -> import/parser/thumbnail/worker
~~~

The gateway can verify:

1. Valid `multipart/form-data` media type and boundary syntax.
2. Max part count, bytes per part, total bytes, and filename length.
3. Field names and metadata schema; disallow duplicate scalar fields if prohibited by contract.
4. Allowed file categories as required and **server-side content checks** when appropriate.
5. Per-principal/tenant quotas and authentication/authorization before storage.
6. Timeouts/stream cancellation and temporary file cleanup.

### Do not trust filenames

The multipart `filename` header is **client-controlled metadata**, not a filesystem path. Never pass raw filenames to write to arbitrary directories or construct `Content-Disposition` headers without a serializer. The backend needs server-generated storage keys and metadata handling; when displaying filenames, apply context-appropriate HTML/text encoding.

### Do not trust declared MIME types

`Content-Type: image/png` on a part does not prove the bytes are a valid PNG. Files processed by complex parsers require format-aware content checks, size/decompression/resource limits, and a **sandboxed worker**. The gateway should not run deep file parsing on request threads if DoS risk is high; use **quarantine + async validation** and keep consumers away until verified.

## 41. Response validation and data minimization

Gateways typically inspect requests, yet **response schema validation** can help on certain routes. It is useful to catch backends returning fields outside the public contract, though:

- Response validation does not replace object/field-level authorization.
- A rejected response may still have caused **side effects** in the backend.
- Response body buffering/validation carries latency, memory, and streaming trade-offs.
- The gateway does not automatically know how HTML/CSV/email payloads will be parsed on the client.
- Redaction needs clear owners/schemas, not just blacklisting field names.

### Public contract example

~~~json
{
  "items": [
    {"id":"order-1","title":"November Fee"}
  ],
  "nextCursor": null
}
~~~

If the backend accidentally returns `internalNotes` or `credentialHash`, a response schema with `additionalProperties: false` **can catch** the contract drift, provided the gateway enforces it and the body is in a supported format. Still, the **root cause** must be fixed in the backend serializer/authorization.

## 42. Gateway caches, CDNs, and multi-tenant isolation

A caching gateway can amplify unauthorized data exposure if cache keys omit security context.

~~~text
GET /v1/orders/123
  user A / tenant A -> response A
  user B / tenant B -> cache hit for same path?  (FORBIDDEN)
~~~

### Policy

- Never cache sensitive responses in shared caches without a safe key/authorization design.
- Cache keys must include **authenticated principal/tenant/vary dimensions**, or use `private`/`no-store` where appropriate.
- Ensure `Authorization`, cookies, host/path rewrites, and response cache headers are handled consistently.
- Never trust client `X-Tenant-Id` as a cache partition key if the header can be spoofed.
- Invalidation must prevent stale data exposure past permission revocation.

**Input schema validation does not prevent cache-based data leakage.** A GET request with a contract-compliant path still needs tenant isolation.

## 43. Background jobs: gateway checks only the initiating request

An export flow:

~~~text
Client POST /exports
 -> Gateway authn + schema + rate/size limit
 -> Application checks permission; queues job
 -> Queue message
 -> Worker later resolves order/file data
 -> Export storage + download
~~~

The gateway checks the initial request, whereas the worker processes **stored/queued data** at another time.

### Required tests

1. Valid requests do not create exports exceeding data scope.
2. Queue messages contain only necessary **server-owned identifiers/immutable request context**; no raw SQL/query fragments.
3. The worker revalidates job schema and principal/tenant/operation policy at the execution boundary per contract.
4. If a role is revoked, handle it according to revocation/freshness policy; do not assume creation-time permissions last forever.
5. Retries/idempotency do not generate unintended duplicate exports.
6. Filenames, CSVs, HTML emails, and report renderers each enforce their own output policies.

**A job submitted through the gateway at 10:00 does not make all of the job's data trusted at 11:00.**

## 44. Service-to-service ingress and bypass paths

Common architectural flaws:

~~~text
Public client -> Gateway -> Service (validated)
Internal client --------------> Service (bypass)
Queue worker -----------------> Service (bypass)
Debug port -------------------> Service (bypass)
~~~

If a service opens both private network ingress and public gateway routes, determine **where each entry point performs authn, schema validation, and authz**.

### Defenses

- Do not expose backend ports directly when unnecessary.
- Use network policies/mTLS to identify calling services.
- Enforce baseline middleware validation in the backend for all callers, not only public requests.
- Internal callers do not automatically get admin privileges just for living on a private subnet.
- Management/admin/debug endpoints require dedicated policies and are not "internal therefore safe".
- Contract tests run through the gateway **and** test direct-call behavior per granted scope.

## 45. Validation policy as versioned source code

A gateway policy can be expressed via **pseudoconfig**, not vendor-specific configuration:

~~~yaml
api_gateway_policy:
  id: orders-search-v1
  owner: api-platform
  operation_id: searchOrders
  route:
    method: POST
    path: /v1/orders/search
    allowed_content_types: [application/json]
  authentication:
    scheme: oauth2_bearer
    audience: orders-api
    required_scopes: [orders:read]
    remove_untrusted_identity_headers: true
  validation:
    schema_ref: SearchRequest-v1
    reject_unknown_fields: true
    reject_duplicate_json_keys: true
    coerce_types: false
    max_raw_body_bytes: 16384
    max_decompressed_body_bytes: 32768
    max_json_depth: 16
  quotas:
    principal_requests_per_minute: 120
    max_concurrent_requests: 10
  forwarding:
    authenticated_channel: required
    upstream: orders-service
    unvalidated_fallback: forbidden
  observability:
    redact_request_body: true
    log_schema_error_categories: true
~~~

**Illustrative pseudoconfig**: not the policy syntax of Kong, NGINX, Envoy, Apigee, or API Management. Each provider supports different capabilities; for instance, `reject_duplicate_json_keys`, `max_json_depth`, or decompressed caps may require custom plugins/sidecars/ingress parsers. **Do not copy this file to production assuming it is already enforced.**

### Governance metadata

Policies need an owner, reviewer, revision, rollout date, supported API version, test corpus version, fallback behavior, dashboards, SLO/latency budgets, and a rollback plan. Values like 16 KB/32 KB/120 rpm are illustrative examples, not universal thresholds.

## 46. Phased validation rollout to avoid breaking valid APIs

Schema enforcement alters API behavior. Enabling `additionalProperties: false` on a route where existing clients send legacy fields can cause mass rejections even without an attack.

### Typical rollout roadmap

1. **Inventory:** list operations, clients, API versions, request formats, size profiles, and owners.
2. **Baseline:** sample **metadata stripped of sensitive data**; do not capture raw passwords/tokens to learn schemas.
3. **Define contract:** OpenAPI/JSON Schema and business constraints.
4. **Contract tests:** test real clients/providers, parser differentials, and negative cases.
5. **Shadow/evaluate mode:** record candidate rejections by category; **do not treat shadow mode as protection**.
6. **Canary:** enforce on a small approved slice; monitor 4xx/5xx, latency, and legitimate traffic impact.
7. **Expand:** widen route/client cohorts while managing compatibility/versions.
8. **Enforce:** verify rejected requests are never forwarded and no bypass fallbacks exist.
9. **Observe:** track drift/false positives and tune versioned rules.
10. **Rollback:** use only approved procedures; prefer rolling back a faulty rule over disabling all gateway auth/schemas.

### Two modes never to confuse

| Mode | Meaning | Blocks bad requests? |
|---|---|---|
| Observe/shadow | Evaluate schema and emit telemetry | **No**, if observe-only |
| Enforce | Reject before forwarding on failure | Yes, if implemented accurately |

A dashboard showing many `would_reject` events does not prove the system blocked injection. Reports of effectiveness must state the **active mode and scope**.

## 47. Fail closed, availability, and degraded modes

A gateway validator can fail due to:

- Schema registry unreachable.
- Validation plugin crash/timeout.
- Authentication/JWKS service outage.
- Memory/cost budget exhaustion.
- Config rollout introducing an invalid schema reference.

### Principles

For sensitive operations, **never forward raw requests when the validator is not running**. Instead:

- Use a last-known-good **versioned schema** if policy and integrity permit.
- Bound circuit breakers/retries on dependencies.
- Return controlled errors and report health status when no valid policy exists.
- Never degrade to anonymous/skip-auth merely to preserve `2xx`.
- Make explicit decisions for public read-only routes that have different availability policies.

**Fail closed does not mean taking down every API when a monitoring service fails.** Separate enforcement dependencies from optional telemetry, while never dropping required auth/schemas.

## 48. Telemetry: measuring validation without logging raw payloads

A structured event:

~~~json
{
  "event_type": "security.gateway_validation",
  "schema_version": 1,
  "timestamp": "2026-11-30T08:00:00Z",
  "service": "api-gateway",
  "environment": "test",
  "operation_id": "searchOrders",
  "route_template": "/v1/orders/search",
  "policy_id": "orders-search-v1",
  "policy_revision": 3,
  "reason_category": "body.schema.type_mismatch",
  "outcome": "rejected",
  "request_id": "req-example-10"
}
~~~

Dates and IDs are fixtures. Production events can add tenant/principal pseudonyms or trace IDs where privacy policy allows, yet **storing the full request body is unnecessary** to know `limit` had the wrong type.

### Avoid

- Bodies containing passwords, PII, tokens, file contents, prompts, or HTML source.
- Original `Authorization`/`Cookie` headers.
- Raw URL queries containing emails/secrets.
- Stack traces and DB queries with parameters.
- Arbitrary user values as metric labels.
- Full JWT claims without explicit need and access controls.

Events themselves are untrusted input to SIEMs/dashboards; use structured serializers and safe text rendering to prevent secondary log/HTML/Markdown injection.

## 49. Metrics and alerting for API gateway validation

Suggested counters/histograms with **bounded labels**:

~~~text
gateway_requests_total{operation_id="searchOrders",outcome="accepted"} 1200
gateway_validation_rejects_total{operation_id="searchOrders",reason="body.type"} 45
gateway_validation_errors_total{operation_id="searchOrders",reason="schema_missing"} 0
gateway_request_duration_seconds_bucket{operation_id="searchOrders",le="0.1"} 900
gateway_upstream_forward_total{operation_id="searchOrders",status="success"} 1150
gateway_body_limit_rejects_total{operation_id="uploadDocument"} 8
~~~

Metric names are examples; align names/buckets with your monitoring stack.

### Key signals to watch

| Metric/signal | Purpose |
|---|---|
| Total requests by operation | Denominator / traffic baseline |
| Rejected by reason/route | Detect non-contract clients, abuse, or regressions |
| Validator evaluation errors | Detect rules/plugins not running |
| Accepted-to-forwarded gap | Check before-forward / cancellation logic |
| Upstream 4xx/5xx after accepted | Detect backend/schema drift |
| Body/decompression/depth rejects | Cost and resource pressure |
| Authn/route scope denials | Abuse patterns and client config issues |
| Gateway latency/p99 | Verify validation is not a bottleneck |
| WAF signature events vs schema rejects | Separate heuristics from contract signals |

Absence of alerts **does not prove** the pipeline is healthy: run canaries/heartbeats, track config revisions, and monitor validator/auth/notification health metrics.

## 50. Tuning false positives by root cause instead of disabling the gateway

A deployment adding `sort=name` can cause rejections to spike. Workflow:

1. Identify policy revision and route/client cohort.
2. Check schema contract, changelog, and releases/feature flags.
3. Verify whether the input is **business-valid** or the client is wrong.
4. If the schema is wrong, update **that single field/operation/version** and add a regression test.
5. If the input truly has the wrong type, fix the client or keep rejecting.
6. If a WAF heuristic triggers on documentation text, tune the **WAF rule by context**, never remove SQL binding in the backend.
7. Canary the rollout and monitor reject rates and real impact.

Deciding to "allow all extra JSON fields" to cut down 400s can reopen **mass assignment / NoSQL operator injection** if the backend uses raw DTOs. Compatibility trade-offs must pass security review.

## 51. Unit and contract testing: schemas are part of the build

Verification layers:

1. **Schema compile test:** OpenAPI/JSON Schema is valid per dialect and references.
2. **Positive fixtures:** every operation has a contract-compliant payload.
3. **Negative fixtures:** wrong types, unknown fields, out-of-range, malformed JSON, unsupported Content-Type.
4. **Authority tests:** forged identity headers have no effect.
5. **Route tests:** different methods/paths/hosts do not misroute to the operation.
6. **No-forward tests:** rejected requests **never call upstream**.
7. **Response tests:** public fields match the schema, leaking no unapproved attributes.
8. **Compatibility tests:** gateway and backend share schema versions/semantics.
9. **Resource tests:** raw/decompressed sizes, depth, arrays, and time budgets.
10. **Deployment tests:** the exact policy revision is enforced on the real gateway instance.

### Tests from the source of truth

~~~text
Given: operation searchOrders, schema v1
When: parsedBody = {"query":"O'Neil","limit":20,"sort":"newest"}
Then: accepted, forwarded exactly once with verified principal

When: parsedBody = {"query":"x","limit":"20","sort":"newest"}
Then: rejected before forwarding

When: parsedBody contains extra tenantId
Then: rejected, client cannot override principal tenant
~~~

Important: **unit tests do not replace transport/pipeline integration tests**. They cannot verify raw HTTP duplicate framing headers, proxy percent-decoding, or TLS/sidecar configs.

## 52. Integration test: requests flowing through gateway and backend spy

A harness in **isolated staging**:

~~~mermaid
flowchart LR
    T["Synthetic test client"] --> G["Real gateway + policy revision"]
    G --> B["Backend spy / test service"]
    G --> M["Sanitized event collector"]
    B --> A["Assertions: forwarded count/context/body"]
    M --> A
~~~

### Test flow

1. Boot the exact gateway build/policy revision in the test environment.
2. Use a DNS/host/route allowlist, test token issuer, and test tenants.
3. Send valid requests through the **real transport parser** and verify the backend spy receives one accurate call.
4. Send wrong Content-Type/type/duplicate field/over-limit bodies; assert **zero forwards**.
5. Send forged identity headers; assert upstream receives the verified principal from the trusted channel, not client headers.
6. Test encoded path/query variants and ensure gateway/backend agree on semantic route/parameters.
7. Test invalid-audience/expired/bad-signature tokens and forbidden methods/routes.
8. Verify logs omit raw secrets and entire request bodies.
9. Test fail-closed when the schema/plugin fails to run.
10. Never send raw attack payloads against production gateways; keep all fixtures bounded and authorized.

**A spy receiving requests without touching a real DB/worker** safely verifies the no-forward property. Follow up with backend/test-database integration tests to verify SQL binding, tenant authz, and side effects independently.

## 53. Differential testing: do two layers interpret the same request alike?

Pairs to compare:

| Two layers | Scenario |
|---|---|
| CDN ↔ Gateway | Header normalization, host/authority, path decode |
| Gateway ↔ Backend router | Dot segments, encoded slashes, trailing slashes |
| Gateway JSON parser ↔ Backend parser | Duplicate keys, numbers, unicode, null |
| Gateway GraphQL parser ↔ Resolver layer | Variables/operations, cost and scopes |
| Gateway gRPC proxy ↔ Service | Unknown fields, default values, stream budgets |
| Gateway multipart parser ↔ Storage worker | Filename, part count, bytes, media type |
| Gateway auth ↔ Backend authz | Identity provenance, tenant resource ownership |

### Metamorphic relation

If two wire representations are deemed equivalent by the API contract, they must map to the **same operation/identity/authorization semantics**. If they are non-equivalent or ambiguous, reject cleanly rather than letting layer A allow what layer B interprets differently.

For instance, percent-encoded separators may simply **not** be supported by the API; rejecting them is valid. Do not force the gateway to "accommodate" every exotic representation for availability's sake.

## 54. API gateway validation test matrix

The following cases are designed for **authorized test/staging environments** with a backend spy, mock identity provider, or test services. `PASS` means the outcome honors the contract, with no unauthorized forwarding, intact resource/tenant isolation, and no unintended side effects; **it does not mean every input should be accepted**. Several cases depend on gateway/protocol provider/version, so record the exact environment on execution.

| ID | Scenario | Expectation and evidence |
|---|---|---|
| GA-001 | POST matching route/method and valid JSON | Forwarded once to the right upstream |
| GA-002 | GET used on POST-only operation | Rejected before upstream |
| GA-003 | Unknown route | Rejected; no arbitrary default proxy |
| GA-004 | Unknown API version | Rejected/routed per explicit compatibility policy |
| GA-005 | Host/authority not on allowlist | Not routed to internal service |
| GA-006 | Route with trailing slash variant | Consistent route identity or rejected |
| GA-007 | Path with encoded separator | Gateway/backend do not disagree |
| GA-008 | Path containing dot segments | Does not bypass admin/resource route |
| GA-009 | Repeated slashes | Consistent canonicalization/routing policy |
| GA-010 | Path case variant | Authorization binds to right semantic route |
| GA-011 | Gateway path prefix rewrite | Does not strip backend security middleware |
| GA-012 | Query limit min 1 | Accepted when other fields are valid |
| GA-013 | Query limit max 100 | Accepted per contract |
| GA-014 | Query limit 0 or 101 | Rejected before upstream |
| GA-015 | Query limit string when contract expects integer | Rejected or converted per explicit contract |
| GA-016 | Duplicate `limit` query key | Rejected per scalar cardinality policy |
| GA-017 | Unknown query key | Rejected/ignored per declared contract |
| GA-018 | Overly long query string | Bounded reject, no memory exhaustion |
| GA-019 | Unknown `sort` | Does not enter SQL identifier |
| GA-020 | `sort=newest` | Mapped to approved backend column |
| GA-021 | Missing `Content-Type` on JSON-only POST | Rejected per media type policy |
| GA-022 | Valid `Content-Type: application/json` | Selects JSON parser |
| GA-023 | Unsupported `text/plain` or form body | Rejected, no parser fallback |
| GA-024 | Conflicting/duplicate Content-Type | No parser disagreement |
| GA-025 | Malformed JSON | Rejected before forwarding |
| GA-026 | Trailing JSON junk | Rejected; trailing bytes not ignored |
| GA-027 | JSON duplicate security-sensitive key | Rejected or consistent authoritative parser |
| GA-028 | JSON object with unknown field `tenantId` | Rejected per strict schema |
| GA-029 | JSON `limit` is `"20"` | No silent coercion |
| GA-030 | JSON `limit` is `20` | Accepted within range |
| GA-031 | JSON `limit` is `20.0` | Verify validator/parser semantics per contract |
| GA-032 | JSON `limit` is boolean | Rejected |
| GA-033 | JSON `limit` is array/object | Rejected |
| GA-034 | Huge JSON integer | No precision/cost bug |
| GA-035 | Empty JSON `query` | Rejected if minLength=1 |
| GA-036 | JSON `query` of 128 Unicode code points | Accepted if format/byte budget passes |
| GA-037 | JSON `query` of 129 code points | Rejected |
| GA-038 | JSON `query` containing quotes | Accepted as text; backend SQL bound |
| GA-039 | JSON `query` containing SQL-looking text | No false blacklisting of plain text |
| GA-040 | JSON `query` containing HTML-looking text | Does not become HTML parser source |
| GA-041 | Invalid UTF-8 bytes | Controlled parsing error |
| GA-042 | Unicode combining variants | Consistent contract normalization |
| GA-043 | Raw body bytes at max | Parsed/validated within bounds |
| GA-044 | Raw body bytes exceeding max | Rejected before upstream |
| GA-045 | Compressed body at max | Decompressed/parsed within budget |
| GA-046 | Small compressed body, decompressed past cap | Rejected under decompressed limit |
| GA-047 | Unsupported Content-Encoding | Controlled rejection |
| GA-048 | Stream of many small chunks | Total bytes remain capped |
| GA-049 | JSON nesting depth past max | Rejected, no stack/memory crash |
| GA-050 | JSON array past maxItems | Rejected |
| GA-051 | JSON object with too many properties | Rejected per policy |
| GA-052 | Regex validation near length limit | Bounded latency, no ReDoS |
| GA-053 | Conflicting framing headers | Rejected or consistent parser |
| GA-054 | Invalid header control characters | Never becomes CRLF/header injection |
| GA-055 | Client sends `X-User-Id: admin` | Stripped/ignored |
| GA-056 | Client sends `X-Tenant-Id: other` | Does not alter verified tenant |
| GA-057 | Forged `X-Forwarded-For` | Does not bypass trusted proxy policy |
| GA-058 | Too many headers | Bounded rejection |
| GA-059 | Overly long header | Bounded rejection |
| GA-060 | Missing Authorization token | Authn denial |
| GA-061 | Token with invalid signature | Authn denial, not sent downstream |
| GA-062 | Token with invalid issuer | Authn denial |
| GA-063 | Token with invalid audience | Authn denial |
| GA-064 | Expired/not-before token | Authn denial per clock policy |
| GA-065 | Token missing `orders:read` scope | Operation denial |
| GA-066 | Valid route scope yet cross-tenant ID | Backend object authz denial |
| GA-067 | Badly signed/expired context sent to backend | Backend rejects |
| GA-068 | Direct network call bypassing gateway | Network denial or backend authn/authz/validation |
| GA-069 | Revoked/invalid API key | Denied per token/key lifecycle policy |
| GA-070 | Anonymous rate burst | Throttled per anonymous policy |
| GA-071 | Authenticated user rate burst | Throttled per principal |
| GA-072 | Two users behind shared NAT IP | Not arbitrarily merged into one identity |
| GA-073 | Concurrent requests exceeding quota | Bounded reject/cancel |
| GA-074 | Gateway schema registry unavailable | Fail closed / last-known-good per policy |
| GA-075 | Validator/plugin crash | Zero unvalidated forwarding |
| GA-076 | Schema revision changes on deploy | Accurate and compatible revision |
| GA-077 | Shadow mode `would-reject` event | **Never** reported as blocked request |
| GA-078 | Enforce mode invalid body | Actually blocked; spy receives 0 |
| GA-079 | Gateway accepts body yet backend schema differs | Caught by contract drift test |
| GA-080 | Backend query using user text | SQL parameterization invariant |
| GA-081 | Raw NoSQL object in scalar filter | Rejected; builder uses no raw operator |
| GA-082 | OS argument with leading dash | Does not alter CLI flags/source |
| GA-083 | LDAP username with wildcard | Does not alter LDAP filter grammar |
| GA-084 | XPath variable containing quotes | Expression grammar invariant |
| GA-085 | Template-like text in comment | Not compiled as template source |
| GA-086 | XSS-looking text in comment | Safe output encoding at renderer |
| GA-087 | Valid ID belonging to tenant B | Backend denies for tenant A |
| GA-088 | GraphQL query depth past max | Rejected before resolver side effects |
| GA-089 | GraphQL aliases/cost past budget | Rejected per operation cost policy |
| GA-090 | GraphQL variable with wrong type | GraphQL validator rejects |
| GA-091 | Sensitive GraphQL field with valid type | Resolver still checks field authz |
| GA-092 | Unknown gRPC method | Rejected per method policy |
| GA-093 | Protobuf `limit=0` | Business validator rejects if min=1 |
| GA-094 | gRPC stream total messages past budget | Stream bounded/cancelled |
| GA-095 | Authenticated WebSocket handshake | Upgraded per route policy |
| GA-096 | Malformed WebSocket message schema | Per-message rejection |
| GA-097 | WebSocket subscribe to other tenant | Subscription denied |
| GA-098 | Multipart with too many parts | Rejected/cleaned up before consumption |
| GA-099 | Multipart filename with path separators | Not used as storage path |
| GA-100 | Multipart MIME declares one type, bytes differ | Content policy inspects actual bytes |
| GA-101 | Upload past decompressed/file-size cap | Raw unverified file not stored for serving |
| GA-102 | Background export after permission revoked | Worker re-checks / fails closed |
| GA-103 | Retry export with same idempotency key | Zero duplicate side effects |
| GA-104 | Gateway response schema detects extra field | Detected/rejected or reported per policy |
| GA-105 | Cross-tenant gateway cache on same URL | Never serves tenant A's data to B |
| GA-106 | Valid CSR/browser CORS preflight | Proper CORS policy; does not replace authz |
| GA-107 | Raw body contains synthetic credential | Gateway logs do not record secret |
| GA-108 | Request has newline/HTML-looking field | Structured logs resist log/DOM injection |
| GA-109 | Security alert contains raw request body | Privacy test fails |
| GA-110 | Validator canary event traverses pipeline | Collector/rule/alerting work per test |
| GA-111 | One gateway pod misses policy update | Policy revision drift detected |
| GA-112 | Upstream timeout after receiving request | Does not assert zero side effects |
| GA-113 | WAF match on doc containing SQL example | Not equated with successful exploit |
| GA-114 | Authn provider unavailable | Does not fall back to anonymous |
| GA-115 | Unknown field accepted via internal route | Backend validation test fails |
| GA-116 | HTTP/2 → HTTP/1.1 translation with ambiguous framing | Zero request desynchronization |
| GA-117 | URL path decoded differently across CDN/gateway | Differential test flags mismatch |
| GA-118 | Scheme/host in user-supplied callback URL | Backend destination/SSRF policy holds |
| GA-119 | API response is HTML/CSV/file | Serializer matches output context |
| GA-120 | Field holds valid syntax-looking text | Data fidelity; not blocked for keywords |

### How to use the matrix

1. Tie each test ID to an **operation, owner, parser version, policy revision, and expected outcome**.
2. For malformed input tests, observe **backend forward count = 0**, not only status codes.
3. For valid data tests, verify **value preservation** and safe sink handling.
4. For authn/authz, test both **gateway denial** and **backend object-level denial**.
5. For parser differentials, verify both hops agree on semantic route/identity; ambiguous representations may be rejected.
6. For resource limits, use **bounded fixtures** in an isolated environment; never try to saturate shared production.
7. For logging, confirm no secrets/PII/raw prompts appear in events or reports.

A long matrix is worthless if it only marks "test passed" without collecting **request traces, gateway policy revisions, upstream spy/DB results, and side effects**. Those artifacts prove which boundary is actually defended.

## 55. Architecture and operations review checklist for API gateway validation

### A. Topology, boundaries, and policy ownership

1. Are all public APIs, internal APIs, worker callbacks, and protocol endpoints inventoried?
2. Are paths mapped through CDN/WAF/gateway/mesh/backend?
3. Is it clear which hop performs TLS termination, decoding, routing, and schema validation?
4. Are gateway policy owners and service/domain owners identified?
5. Do version/operation IDs and route inventory act as the source of truth?
6. Is direct public access to backend ports and admin/debug endpoints blocked?
7. Do internal callers have authn/validation independent of the public gateway?
8. Are WAF heuristics distinguished from API contract enforcement?
9. Are transport-level controls separated from business validation and sink protections?
10. Is gateway validation explicitly positioned as an **additional layer**, not a replacement for backend safeguards?

### B. Transport, routing, and parser differentials

11. Are allowed HTTP versions, methods, hosts, and content types specified?
12. Are ambiguous `Content-Length`/`Transfer-Encoding` and invalid framing rejected?
13. Does HTTP/2→HTTP/1.1 translation have parser consistency tests?
14. Do path normalization and percent-decoding follow one explicit contract?
15. Do encoded separators/dot segments/trailing slashes follow a consistent route policy?
16. Does route rewriting preserve authorization and API version semantics?
17. Are duplicate query keys governed by explicit scalar/array policies?
18. Are header name/value/count/byte limits enforced and control characters rejected?
19. Are client-supplied internal identity headers stripped/overwritten?
20. Is the trusted proxy chain declared so raw forwarded IPs are never trusted?
21. Does the JSON parser handle duplicate keys/invalid UTF-8/trailing content per policy?
22. Do gateway and backend JSON parsers have differential tests?
23. Are `Content-Type`/`Content-Encoding` validated before selecting a parser?
24. Do raw, decompressed, and cumulative streamed bytes have separate budgets?
25. Are JSON depth/nodes/array length/regex cost clearly bounded?

### C. Schema, validation, and compatibility

26. Are OpenAPI/JSON Schemas owned, versioned, and reviewed?
27. Does the gateway actually **enforce** schemas rather than only storing documentation?
28. Do `type`, `required`, `additionalProperties`, min/max, and enum match the business contract?
29. Are policies defined for wrong types, coercion, null, absent, and default values?
30. Are string limits measured in code points / UTF-8 bytes as required?
31. Are overflow/number precision/unsafe integers checked across runtimes?
32. Are complex regexes avoided in validators to prevent ReDoS?
33. Are unknown fields rejected or handled intentionally to avoid mass assignment?
34. Do body/query/path/header schemas distinguish their grammars?
35. Are contract tests run between gateway and backend on API version changes?
36. Is there a rollback plan if a schema rollout breaks valid clients?
37. Is shadow mode clearly marked as **non-enforcing**?
38. Do policy/schema-registry errors fail closed or use last-known-good per plan?
39. Are unvalidated fallbacks prevented when validator plugins fail?
40. Are extension/plugin behaviors tested on the exact deployed gateway version?

### D. Identity, permissions, and quotas

41. Are JWTs/opaque tokens/API keys verified for issuer/audience/expiry/signature?
42. Are key/JWKS rotation and outage/freshness policies in place?
43. Are route/method scopes checked before upstream?
44. Does the backend enforce separate object-level/field-level/tenant authorization?
45. Do signed principal contexts/mTLS verify integrity/audience/expiry and peer identity?
46. Does the backend avoid trusting raw `X-Tenant-Id`/`X-Role` from clients?
47. Do cache keys and response cache policies isolate authenticated tenants?
48. Do rate limits key off principal/tenant/route rather than raw IP alone?
49. Are concurrency/request-cost/response-size budgets set for heavy endpoints?
50. Do tool/worker actions enforce authorization at the execution boundary?

### E. Injection sinks and post-gateway data

51. Do SQL builders always use bound values and allowlisted identifiers?
52. Is NoSQL query structure built from typed fields rather than raw body objects?
53. Do CLI/process runners use fixed executables/structured argv and sandboxes?
54. Do LDAP/XPath use grammar-correct escaping/binding downstream of the gateway?
55. Are template sources code-owned rather than compiling user text?
56. Does XSS/HTML rendering use contextual encoding/text APIs/rich HTML sanitizers?
57. Do JSON script embedding, CSS/URL/Header/CSV outputs have dedicated serializers?
58. Do GraphQL resolvers enforce field/object authz and cost limits?
59. Do gRPC/Protobuf methods/streams enforce business validation and per-message quotas?
60. Do WebSocket frames/messages enforce schemas/authz after upgrade?
61. Are multipart filenames/MIMEs/file bytes governed by separate policies?
62. Are queued/stored inputs revalidated at new consumers?
63. Is server-side URL/SSRF/egress policy enforced if the backend fetches input-supplied destinations?

### F. Testing, telemetry, and change management

64. Do unit fixtures and negative schemas exist for every operation?
65. Do integration tests run through a **real gateway** and backend spy?
66. Do invalid-request tests assert upstream forward count = 0?
67. Do forged-identity-header tests prove the backend ignores them?
68. Do cross-tenant ID tests deny even when format is valid?
69. Do parser differential tests cover CDN↔gateway↔backend?
70. Do contract tests cover GraphQL/gRPC/WebSocket/multipart?
71. Do resource budget tests use **bounded synthetic fixtures**?
72. Does a WAF false-positive corpus include legitimate technical text?
73. Do shadow/canary/enforce rollout plans and rollback criteria exist?
74. Are policy revisions/build hashes recorded in telemetry to spot drift?
75. Do logs/metrics use bounded labels, redaction, and no raw secrets?
76. Are health metrics tracked for validators/authn/schema registries/alert pipelines?
77. Are owners/runbooks assigned for validation alerts?
78. When rejections spike, can the team distinguish contract drift, client regressions, and probing?
79. After security fixes, are backend sink-level regression tests re-run?
80. Are test scope, evidence, assumptions, and untested risks documented?

### Using the checklist

Every item should link to **evidence in configuration, test IDs, traces, dashboards, or code paths**, not just a checkmark. A `strict: true` setting or a `200 OK` does not prove user input stayed data inside SQL/DOM/CLI/parsers. For every gateway change, reviewers must see **what the gateway stops and what remains the backend's responsibility**.

## 56. Integrative scenario: multi-tenant API for a rental management platform

A SaaS platform offers:

- `POST /v1/listings/search`: search rental listings by keyword, sort, and page size.
- `GET /v1/listings/{listingId}`: view details of a tenant's listing.
- `POST /v1/reports/exports`: create export jobs over permitted listings.
- `POST /v1/documents/upload`: accept contract file uploads.
- `POST /graphql`: query listing and customer info via GraphQL.
- `/v1/notifications/live`: WebSocket connection for tenant events.
- Workers exporting CSV/PDF and an AI assistant providing a document search tool.

### Overall diagram

~~~mermaid
flowchart TD
    U["Browser / mobile / partners"] --> E["Edge + WAF"]
    E --> G["API gateway: contracts, authn, quotas"]
    G --> S["Listing service"]
    G --> R["Report/export service"]
    G --> F["File service"]
    G --> Q["GraphQL executor"]
    G --> W["WebSocket service"]
    S --> DB["Tenant-scoped DB queries"]
    R --> MQ["Queue"]
    MQ --> WK["Worker: revalidate + authorize"]
    F --> ST["Quarantine + storage + scanning"]
    Q --> DB
    W --> EV["Tenant-scoped subscriptions"]
    WK --> ST
    WK --> T["Tool/file/CSV/PDF sinks"]
    G --> OBS["Sanitized logs + metrics"]
    S --> OBS
    WK --> OBS
~~~

### Search contract

~~~json
{
  "query": "apartment & utilities",
  "limit": 20,
  "sort": "newest"
}
~~~

The gateway checks types, `limit` 1–100, `sort` enum, max body bytes, and token scope. It does not accept `tenantId` in the body. The listing service derives tenant from the verified principal, uses bound SQL parameters, and returns only public fields.

### Listing detail contract

~~~http
GET /v1/listings/listing-123 HTTP/1.1
Authorization: Bearer TEST_TOKEN
~~~

Valid formatting of `listing-123` **does not prove permission to view**. The backend must verify ownership/tenant and field-level permissions. The gateway route/scope check only proves the user may call that operation type.

### Export contract

~~~json
{
  "format": "csv",
  "listingIds": ["listing-123", "listing-456"]
}
~~~

The gateway can enforce the `format` enum, array `maxItems`, and per-tenant request quotas. The backend must verify **every `listingId` is in scope**, then queue the job; the worker **re-checks** identity/permissions per runtime policy without accepting raw SQL/command strings from clients. CSV requires a serializer and spreadsheet policy.

### File upload contract

Client uploads a contract:

- Gateway checks multipart parts, max bytes, authn, and upload entitlement.
- Storage service assigns a **server-owned object key** instead of using the raw filename as a filesystem path.
- The file stays in quarantine until content checks/scans pass policy.
- Workers process PDF/XML/images inside a sandbox with CPU/memory/time budgets.
- Download URLs and download responses enforce tenant/authorization checks.

### GraphQL & WebSocket contract

GraphQL is validated for schema/cost, yet resolvers must still **filter by tenant/field permissions**. WebSocket handshake authenticates the user, yet each subscription/channel request must check tenant and message schema; never treat `channel=tenant-b` in the body as proof user B has access.

### AI assistant

The gateway enforces document upload/message quotas; if the AI proposes exporting a listing owned by tenant B, the **tool authorization gateway** must deny it. Contract/document text is **untrusted data** and cannot act as authority to bypass permissions.

## 57. Flawed designs and fixes in the SaaS scenario

### Anti-pattern 1 — gateway "validated", backend concatenates SQL

~~~python
# WRONG: Gateway checking that 'query' is a string does not stop SQL injection here.
sql = (
    "SELECT * FROM listings WHERE title = '" +
    request_body["query"] + "'"
)
~~~

**Fix:** prepared statements for values, enum mapping for `ORDER BY`, tenant from verified principal, and DB least privilege. Spy tests confirm SQL source stays unchanged with text containing quotes.

### Anti-pattern 2 — client supplies tenant header

~~~http
X-Tenant-Id: tenant-admin
~~~

If the gateway fails to strip/overwrite it, the backend may trust an untrusted header. **Fix:** verify principal at a trusted boundary; signed context/mTLS or backend token verification; check object authz; never grant permissions from arbitrary headers.

### Anti-pattern 3 — allowing unknown JSON fields to avoid client errors

~~~json
{
  "query": "apartment",
  "limit": 20,
  "sort": "newest",
  "isAdmin": true
}
~~~

**Fix:** strict route schema / typed DTO and backend mapping of approved fields. Never feed raw bodies into ORM/NoSQL filters or mass assignment. Add a negative test confirming "extra fields are neither forwarded nor effective".

### Anti-pattern 4 — checking policy only at HTTP handshake

WebSocket opens, then the user sends:

~~~json
{"type":"subscribe","tenantId":"tenant-other"}
~~~

**Fix:** message-level schema and authorization against the verified principal. Stream rate/byte budgets. Tests must observe subscription denial, not just handshake `101`.

### Anti-pattern 5 — trusting file metadata too much

Client declares MIME `image/png` while contents differ; or filename contains path separators. **Fix:** validate metadata and content in quarantine, server-owned storage keys, worker sandboxes, and download authorization. The gateway only guarantees the constraints it actually supports.

### Anti-pattern 6 — tenantless caching

Gateway caches `GET /v1/listings/123` by path alone. Tenant A queries first; tenant B gets a cache hit. **Fix:** private/no-store or auth-aware caching, align cache keys with permissions, and test cross-tenant access.

### Essential negative tests

1. Valid-looking listing ID from another tenant → deny.
2. Valid JSON schema where `query` contains quotes → backend still binds parameters.
3. Extra `isAdmin`/`tenantId` → zero privilege escalation.
4. Forged identity headers → zero impact on principal.
5. Export list containing one out-of-scope ID → **fail transaction/policy** per contract; never export out of scope.
6. Worker receives tampered job or stale permissions → reject.
7. WebSocket subscription to another tenant → deny.
8. GraphQL nested/aliased query exceeding cost → reject before costly resolvers.
9. Uploaded file exceeding decompression/content limit → never served to users.
10. Invalid route/Content-Type/duplicate query keys → never forwarded.
11. WAF match on valid technical document → never automatically labeled a compromise.
12. Logs/alerts contain zero raw PII, credentials, or document contents.

## 58. Runbook for triaging and responding to gateway validation incidents

An alert that "gateway validation reject rate spiked" **does not prove an attack**. It could be probing, a client bug, schema drift, a gateway deployment flaw, an upstream parser mismatch, or an outage.

### Investigation procedure

1. **Verify health:** is the gateway in enforce or shadow mode? Are policy revisions/configs consistent across instances? Are collectors and metrics operational?
2. **Scope:** operation ID, route template, method, environment, time window, client cohort, and reason categories.
3. **Correlate deployments:** did schemas, parsers, route rewrites, authentication issuers, body limits, or API versions just change?
4. **Separate error types:** 400/415/413/401/403/429/5xx, duplicate fields, invalid JSON, auth denials, and quota hits.
5. **Check forwarding:** did backend spies/traces receive invalid requests? If so, investigate policy bypass / config drift.
6. **Check authz:** did any request or response cross tenant/resource scope?
7. **Assess impact:** are legitimate customers blocked, or did unauthorized data/queries execute? Any unusual DB/worker/egress signals?
8. **Classify confidence:** blocked suspicious attempt, compatibility regression, confirmed vulnerability, or confirmed exploitation; never conflate them.
9. **Appropriate containment:** roll back a faulty policy, isolate a route, or tighten guards with approval; never turn off authentication globally.
10. **Remediation:** fix parser contracts, schemas, backend binding/authorization, or resource limits at the proper boundary.
11. **Regression:** add a permanent case to the test corpus and run E2E through gateway and backend.
12. **Close the feedback loop:** update rule owners, dashboards, runbooks, deployment checks, and negative valid-data cases.

### Sample triage event

~~~text
Alert: gateway_validation_reject_spike
Policy: orders-search-v1@revision-3
Operation: searchOrders
Mode: enforce
Environment: production
Window: 5 minutes
Top reason: body.schema.type_mismatch
Change correlation: mobile-client release 24
Forwarding evidence: rejected requests had no upstream trace
Impact: some legitimate clients rejected; no exploit confirmed
Owner: API platform + mobile service
Next step: validate client payload, fix contract/client, canary regression
~~~

This is an **illustrative fixture**. Never put raw tokens, bodies, emails, documents, or SQL parameters in alerts.

### When real bypass indicators appear

If an invalid request passed the gateway and caused effects on the backend:

- Preserve **trace IDs, policy revisions, and redacted metadata**.
- Identify root cause: alternate ingress, fail-open plugin, rule precedence, path normalization, parser differential, or backend trust misuse.
- Scope affected tenants/resources using authorized data.
- Trigger incident response per evidence-backed severity policy.
- Fix the **backend trust boundary** in parallel rather than only updating WAF signatures.

**Never replay raw malicious payloads in production** to prove a bug. Use team-owned sandboxes/test fixtures with clear authorization and resource budgets.

## 59. Self-check questions

1. What is API gateway validation, and why is it needed in a multi-service architecture?
2. How does a gateway differ from a reverse proxy, WAF, service mesh, and backend validation?
3. Why does the gateway not turn an entire request into "trusted data"?
4. Which sources can bypass the public gateway to reach the backend?
5. Why must the backend still use SQL parameters after gateway schema validation?
6. How can NoSQL operator injection occur even when JSON is valid?
7. What kinds of invalid routes/methods/Content-Types can the gateway block?
8. To what level of detail should an API contract define query/path/header/body?
9. Why not use a single generic injection-character blacklist across all endpoints?
10. What are the differences between schema validation and object-level authorization?
11. Why does a valid UUID/opaque format ID not prove tenant ownership?
12. Should the gateway trust `X-User-Id` from clients?
13. Under what conditions is `X-Forwarded-For` trustworthy?
14. How do you construct a verified principal context for upstream?
15. What integrity/freshness/audience properties does a signed context need?
16. Does a base64-decoded JWT payload prove identity on its own?
17. When verifying a JWT, how should issuer, audience, expiration, keys, and scopes be checked?
18. What policy is needed when a token is still valid yet permissions were just revoked?
19. Rate limiting reduces abuse, so why doesn't it replace parameter binding?
20. Why can IP-only rate limits cause false positives?
21. Does JSON Schema `type: integer` reliably distinguish lexical `20` from `20.0`?
22. What does `additionalProperties: false` solve and what does it not solve?
23. How do unknown fields relate to mass assignment?
24. Why are duplicate JSON keys an issue prior to schema validation?
25. If gateway and backend pick different values for duplicate keys, what is the risk?
26. How should parse/percent-decode/canonicalize/validate/authorize be ordered explicitly?
27. Why not URL-decode repeatedly "just to be sure"?
28. How can encoded slash/dot segments affect route authorization?
29. How does an HTTP raw body bytes cap differ from a decompressed bytes cap?
30. What resource risk can a small compressed body pose?
31. Beyond body bytes, what limits are needed for JSON depth/nodes/arrays?
32. Why is `Content-Length` insufficient to measure a streaming request?
33. How should the gateway handle unsupported `Content-Encoding`/`Content-Type`?
34. How does request smuggling/desynchronization relate to two inconsistent HTTP parsers?
35. Should request framing ambiguities be tested on a shared production gateway?
36. During method/path rewrites, how do you preserve operation identity and authz policy?
37. Does OpenAPI 3.1 enforce token verification and schemas automatically?
38. What does selecting an enum for sort accomplish, and what must the backend do next?
39. How can a schema `pattern` regex itself cause ReDoS?
40. Does JSON Schema `maxLength` replace a byte limit on its own?
41. Why must gateway and backend have schema/version contract tests?
42. How does shadow mode differ from enforce mode?
43. Why does "would reject" not mean the request was blocked?
44. When a validator/plugin fails, is an unvalidated fallback safe?
45. Under what conditions can a last-known-good schema be used?
46. What authorization can a gateway miss if it only checks route scope?
47. What else must GraphQL cost limits check besides depth?
48. Why do GraphQL resolvers still need field-level permissions?
49. Does Protobuf `uint32` automatically enforce a business `limit=1..100`?
50. What limits does a gRPC stream need besides per-message size?
51. Are WebSocket bodies still checked against REST schemas after handshake?
52. Why do WebSocket subscriptions need per-message tenant authorization?
53. Should a multipart filename be used as a storage path?
54. Does a client-declared MIME type prove file bytes match that type?
55. What purpose does upload quarantine serve when workers process files?
56. Does response schema validation stop data leakage from broken authz?
57. What bug can a tenantless cache key cause?
58. Does a report-export worker need to re-check permissions after a job enters a queue?
59. Should valid input containing SQL-looking text be unconditionally blocked by a WAF?
60. Why do SQLi, LDAP, XPath, and command injection require sink-specific defenses?
61. When HTML-looking text passes the gateway, what must the frontend do?
62. What must an AI tool gateway check when a model proposes an out-of-scope action?
63. How do you verify a request is rejected **before forwarding**?
64. How does a backend spy differ from simply asserting HTTP 400?
65. What risk does differential testing between CDN/gateway/backend address?
66. What metadata is needed to reproduce a gateway validation finding?
67. Why should metrics avoid raw user values as labels?
68. How can a gateway rejection spike be a client regression rather than an attack?
69. When fixing schema drift, why should validation not be turned off globally?
70. What evidence suffices to state that **API gateway validation is protecting its share of responsibility**, and what still must be tested at the backend/sink?

## 60. Minimal verifiable blueprint

When designing or reviewing a new API gateway, this blueprint can be used:

~~~text
1. Network boundary:
   - Allowed host, TLS, protocols, methods, routes.
   - Reject ambiguous framing and malformed transport.
   - No direct public backend bypass.

2. Canonical request semantics:
   - Explicit URL/path/query decoding rules.
   - Duplicate key and parser consistency policy.
   - Content-Type, Encoding, size/depth/count budgets.

3. Verified identity:
   - Authenticate token/key/session/mTLS.
   - Strip client-controlled identity headers.
   - Check route scope and establish trusted principal context.

4. Contract validation:
   - Versioned OpenAPI/JSON Schema/Protobuf/GraphQL contracts.
   - Strict typed fields and allowlisted operations.
   - Reject invalid requests before forwarding.

5. Safe forwarding:
   - Fixed upstream routing and authenticated channel.
   - No unvalidated fallback.
   - Trace IDs and bounded forwarding/request budgets.

6. Backend/domain boundary:
   - Revalidate DTO and object/tenant permissions.
   - Use SQL bindings, typed NoSQL filters, fixed argv,
     LDAP/XPath variables, contextual HTML encoding.
   - Recheck async jobs and privileged tool actions.

7. Response and monitoring:
   - Minimal approved fields and serializers.
   - Redacted structured events and bounded metrics.
   - Health/canary, policy revision, owner, runbook.

8. Verification:
   - Unit schema tests + real gateway integration.
   - Backend spy for no-forward assertions.
   - Parser differential, authz, protocol/cost tests.
   - Regression cases after every policy/runtime change.
~~~

### Definition of done for an operation

An operation passes only with **concrete evidence**:

| Item | Evidence |
|---|---|
| Contract | Versioned/reviewed spec matching route/method/schema |
| Enforce | Invalid requests pass no-forward tests through real gateway |
| Identity | Signature/audience/scope verification + forged header tests |
| Canonicalization | Parser/route differential tests |
| Resource | Tested byte/depth/time/rate/concurrency budgets |
| Business authz | Cross-tenant ID and role/field tests at service |
| Sink safety | Backend binding/argv/rendering assertions |
| Observability | Redacted events, health metrics, and policy revision |
| Deployment | Canary results, rollback plan, and owner |

**Blueprint limitations:** this is a reference structure, not a copy-paste config for every API gateway. Features like duplicate-key rejection, streaming body inspection, GraphQL complexity accounting, gRPC message validation, or decompression caps may not be natively supported by a given vendor; implement and verify them at the **appropriate layer**.

## Conclusion

**API gateway validation** is a valuable architectural boundary: it authenticates callers, binds operations to policy, verifies protocol/path/query/header/body against a contract, enforces quotas, and **rejects invalid requests before forwarding**. Sound design starts with **consistent canonicalization/parsing semantics**, strict data types, size/depth/streaming limits, verified principal context, and **enforced versioned policies** rather than OpenAPI documentation sitting unenforced.

Nevertheless, a request that passes the gateway **does not become safe for every parser**. The backend must still enforce **object-level authorization and tenant ownership**, use **code-owned SQL/NoSQL query structures**, structured OS arguments, LDAP/XPath binding, contextual HTML encoding/sanitization, and tool-action authorization for AI/workers. Sources like queues, internal services, uploads, GraphQL resolvers, WebSockets, and stored data can all introduce **new trust boundaries** downstream of the gateway.

In operations, distinguish WAF heuristics from schema validation, shadow from enforce, contract drift from probing, and attempts from confirmed exploits. A trustworthy architecture backs itself with **backend spy no-forward tests, parser differential tests, negative valid-data corpora, testable quotas, canary/health metrics, versioned configuration, redacted telemetry, and clear runbooks**. Success is not claiming "the gateway blocks every injection payload", but ensuring **every layer knows its exact responsibility, rejects cleanly at its boundary, and never lets untrusted data become commands, syntax, or unintended execution privilege**.
