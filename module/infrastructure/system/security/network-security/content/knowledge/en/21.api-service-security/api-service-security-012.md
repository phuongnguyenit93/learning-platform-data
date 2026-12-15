# Restricting HTTP Methods and Content Types to Protect APIs and Network Services

## 1. The Problem: An API Should Not Accept Arbitrary Request Shapes

A business API might need only **`GET /orders/{id}`** to read orders and **`POST /orders`** to create them. If the system continues accepting unused HTTP methods, arbitrary request body formats, or lets reverse proxies and backends interpret requests differently, attack surface and operational risk grow.

Two straightforward yet vital control axes:

1. **HTTP method allowlist:** for **each route/resource**, which methods are actually supported and permitted? `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`, or others?
2. **Media type allowlist:** for each method carrying a request body, which **`Content-Type`** values does the backend accept, how is content parsed, and how is schema validated? For responses, which types can clients negotiate via **`Accept`**?

Design example:

```http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <redacted-token>

{"itemCode":"ABC-001","quantity":2}
```

An order-creation API can accept this request **if the token verifies, the user is authorized, JSON matches schema, and business state allows it**. Yet that same route does not need to accept `PUT`, `TRACE`, `application/xml`, or undeclared body types.

In the **SECURITY_NETWORK_SECURITY** module, HTTP method/content-type controls connect with **WAFs, reverse proxies, API gateways, TLS, firewalls/segmentation, IDS/IPS, NAC, VPNs, and threat modeling**. This is **HTTP/API-layer** defense: TLS secures the channel, firewalls control reachability, and the app/gateway must understand and enforce **request semantics**.

> **Principle:** Accept **only designed methods and media types**, authenticate/authorize every operation, and parse data consistently from edge to backend. Method and `Content-Type` **are neither proof of identity** nor substitutes for post-parse data validation.

### Learning Objectives

After this lesson, learners can:

- Explain method semantics, **safe**, **idempotent**, and method-override risks.
- Distinguish **`Content-Type`, `Accept`, `Content-Encoding`, `415`, `406`, `405`, and `501`**.
- Design allowlists **per route + method + request media type + response representation**, rather than domain-wide.
- Spot discrepancies across **CDN/WAF, gateway, reverse proxy, and backend** in methods, headers, and parsers.
- Apply context-appropriate policies for **JSON, XML, forms, multipart, `PATCH`, GraphQL/gRPC**.
- Build test plans, logging, rollouts, and incident responses without disrupting legitimate traffic.

## 2. HTTP Method Is Not Access Permission

An **HTTP method** describes the **intended semantics** of an operation against a target resource. In HTTP requests, method tokens accompany URIs, versions, or pseudo-headers depending on HTTP version.

A **method allowlist** answers: "Does this endpoint implement and permit this method?" **Authentication/authorization** answers a different question: "May this specific principal perform that operation on this specific object?"

Example:

```text
Method:     DELETE
Target:     /api/v1/orders/42
Principal:  user-123

Method policy:    DELETE /api/v1/orders/{id} is defined
Authentication:   valid token?
Authorization:    may user-123 delete order 42?
Business rule:    is order 42 in a deletable state?
```

Supporting `DELETE` on an endpoint **does not mean** every user may delete; conversely, an admin holding full privileges **does not make** an unsupported `TRACE` route valid.

### 2.1. Decision Layers to Separate

| Layer | Question | Control Example |
|---|---|---|
| Network/firewall | Can the request reach the gateway? | TCP/443, private routes, egress limits |
| TLS | Is the endpoint verified and transit protected? | Certificates, SNI, TLS version |
| HTTP parser/router | Are method, path, headers, and framing valid? | Strict parser, route matching |
| Method allowlist | Which methods does this route support? | `GET`/`POST` on designated resource |
| Media type policy | Which format does the request body use? | `application/json` or patch media type |
| Authentication | Who sent the request? | OIDC, mTLS, session, API key |
| Authorization | What may they do to which resource? | Role/scope/tenant/object-level policy |
| Validation/business | Are body and business state valid? | Schema, constraints, invariants |
| Observability | How are decisions recorded? | Request ID, normalized method, route, status |

**Never delegate access control solely to a WAF just because it filters HTTP methods.** The application must still enforce business authorization and data checks.

## 3. Semantics of Common HTTP Methods

| Method | Typical Purpose | Safe per HTTP Semantics? | Idempotent per HTTP Semantics? | Security Notes |
|---|---|---|---|---|
| **GET** | Read representation | Yes | Yes | No user-requested state changes; keep secrets out of query strings |
| **HEAD** | Retrieve response metadata like GET without response content | Yes | Yes | Frameworks may auto-enable HEAD for GET routes |
| **OPTIONS** | Query communication options; commonly CORS preflight | Yes | Yes | Scoped CORS policy needed; never turn into a bypass |
| **TRACE** | Diagnostic message loop-back | Yes per spec | Yes | Rarely needed on public APIs; consider disabling to prevent reflecting sensitive data |
| **POST** | Process request per target resource semantics | Not by default | Not by default | Creates/changes state; needs AuthZ, CSRF where relevant, idempotency |
| **PUT** | Create/replace representation at target URI | No | Yes | Disallow arbitrary writes to arbitrary URIs; validate entire object |
| **DELETE** | Request removal of target resource association | No | Yes | Still causes business side effects; requires auth and auditing |
| **PATCH** | Apply a set of changes to a resource | No | Not by default | Patch document media type must be agreed and validated |
| **CONNECT** | Establish tunnel to target per supported semantics | No | No | Sensitive on proxies; never enable by default on business APIs |
| **Extension methods** | WebDAV or extended protocols | Depends on definition | Depends on definition | Allow only when explicitly needed and properly supported across layers |

**Safe/idempotent are semantic properties**, not bug-free implementation guarantees. A `GET` transferring money is **broken design**; a `PUT` may emit audit logs on every call while its intended state effect remains idempotent per HTTP.

### 3.1. Safe Does Not Mean DoS-Proof

A `GET` returning huge datasets, running CPU-heavy searches, or scanning unindexed tables can still exhaust resources. Safe methods still need **authorization, pagination, query limits, rate limits, and resource budgets**.

### 3.2. Idempotent Does Not Mean Every Retry Is Safe

Idempotency describes the **intended resource state effect of multiple identical requests vs. one**. In distributed systems:

- Proxies may retry on upstream timeouts.
- A request may execute while its response drops in transit.
- Apps may send emails, emit events, or trigger non-idempotent side workflows.

For `POST` operations creating orders or charging cards, add **idempotency keys bound to principal and payload, stored results, and concurrency locks** if safe retries are required—never expect `POST` to provide that automatically.

## 4. Design Allowlists per Route, Not "Site-Wide GET and POST"

Blanket rules like "allow GET/POST on every path" look simple, yet are often **too broad on read-only routes** and **too restrictive on routes legitimately needing `PUT`/`PATCH`/`DELETE`**.

Mapping template:

| Route | Allowed Methods | Request `Content-Type` | Primary Response Type | Required Permissions |
|---|---|---|---|---|
| `/api/v1/products` | `GET`, optionally `HEAD` | No request body | `application/json` | Public-read or matching policy |
| `/api/v1/orders` | `POST` | `application/json` | `application/json` | `orders:create` |
| `/api/v1/orders/{id}` | `GET`, `HEAD`, `PATCH` | PATCH: `application/merge-patch+json` | `application/json` | Read/update + object ownership |
| `/api/v1/files` | `POST` | `multipart/form-data` | `application/json` | `files:upload` |
| `/api/v1/status` | `GET` or `HEAD` | None | `application/json` | Network/role-restricted if internal |
| `/api/v1/admin/reindex` | `POST` | `application/json` or empty per contract | `application/json` | Admin + MFA/step-up if required |

These are **illustrative contracts**, not live routes. Resources may define other methods per business design.

### 4.1. Generating Policies from API Contracts

**OpenAPI** describes each operation's method/path, `requestBody.content`, and `responses.content`. Controlled pipelines can diff or generate policies from contracts, provided:

1. **Contracts stay synced with apps**; stale specs generate wrong rules.
2. Route templates, optional trailing slashes, versioning, and URL rewrites match identically.
3. Generated gateway rules never replace **per-object authorization**.
4. Edits undergo regression tests and runtime verification—not just YAML/OpenAPI syntax checks.

### 4.2. Default Deny for Undefined Methods

Starting from **explicit allowlists** on managed APIs prevents accidentally leaving open:

- Debug endpoints.
- Unused `TRACE`/`CONNECT`.
- Unneeded WebDAV extension methods.
- Auto-registered framework or third-party plugin routes.
- Overridden methods via headers or parameters.

Still, **gateway denials must align with legitimate supported methods**, especially `HEAD`, `OPTIONS`, gRPC, WebSockets, and health checks. Default deny never means blocking valid methods blindly.

## 5. Choosing Appropriate HTTP Status Codes When Rejecting Methods

Per HTTP semantics (RFC 9110):

| Status | Meaning | Example |
|---|---|---|
| **`405 Method Not Allowed`** | Server knows the method, yet the target resource does not support it | `DELETE /api/v1/products` on a read-only route |
| **`501 Not Implemented`** | Server does not recognize or support the functionality for that method | Extension method unsupported server-wide |
| **`403 Forbidden`** | Request understood, yet caller lacks permission | User unauthorized to call `POST /api/v1/admin` |
| **`401 Unauthorized`** | Missing/invalid authentication per scheme | Missing/expired token on protected endpoint |
| **`404 Not Found`** | Target resource not found or deliberately hidden | Non-existent URI; privacy-hiding design |
| **`400 Bad Request`** | Syntax or structural error | Invalid HTTP request line/headers |
| **`429 Too Many Requests`** | Request rate policy exceeded | Rate limit by principal/route |

**Do not equate 403 with blocked methods.** 403 reflects **authorization decisions**; 405 reflects **target resource method support**. In some architectures, security filters run before routers and emit 401/403 before 405; design this intentionally balancing clarity against information disclosure.

### 5.1. `Allow` Header on `405`

Per RFC 9110, servers **MUST** generate an `Allow` field in **`405 Method Not Allowed`** responses listing currently supported methods for that target resource:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Method Not Allowed","status":405}
```

`Allow` must reflect the **targeted resource** and current state. Never hardcode `Allow: GET, POST, PUT, DELETE` across every URL simply because those methods exist somewhere in the app.

### 5.2. Methods Are Case-Sensitive

HTTP method names are **case-sensitive**. `GET` differs from `get` per standard syntax. Routers typically expect uppercase conventions; proxies must handle inputs **consistently** without silently changing case and altering backend semantics.

## 6. `GET` and `HEAD`: Blocking User-Requested Side Effects

`GET` is defined as safe: clients do not request resource state modifications merely by reading. Servers may write access logs, increment metrics, or cache, yet should never attach **dangerous state mutations** to `GET`.

**Anti-pattern to avoid:**

```http
GET /admin/delete-user?id=42 HTTP/1.1
Host: api.example.com
```

Actions like deleting users, placing orders, or transferring funds must use mutating methods (`POST`/`DELETE` per semantics) backed by **AuthN, AuthZ, CSRF controls where needed, validation, auditing, and safe retry policies**.

### 6.1. Frameworks Often Serve `HEAD` via `GET` Handlers

`HEAD` requests the same metadata as `GET` **without returning a response body**. Many frameworks automatically enable `HEAD` for `GET` routes, so policies claiming "only `GET`" may misrepresent runtime behavior.

Test and verify:

- Whether `HEAD` is intentionally allowed.
- Whether statuses, headers, and authorization match `GET`.
- That responses carry zero message body per `HEAD` semantics.
- That proxies/caches never trigger side effects or bypass auth merely because "there's no body."

### 6.2. Request Bodies on `GET`

Bodies inside `GET` requests have **no generally defined semantics** in HTTP. Sending bodies on `GET` causes inconsistencies across clients, proxies, and backends, raising request-desynchronization risks if parsers disagree.

For standard APIs, **avoid relying on `GET` bodies** to carry business inputs. Use validated, bounded query parameters, or define a dedicated `POST` search operation with explicit policy. Never put tokens or secrets in query strings either, as URLs leak into logs.

## 7. `OPTIONS` and CORS Preflight: Do Not Block Valid Browser Flows

Browsers send **`OPTIONS` CORS preflight** requests before certain cross-origin calls:

```http
OPTIONS /api/v1/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type
```

A gateway blocking **all `OPTIONS`** breaks legitimate web apps even when `POST` is valid. Conversely, blindly returning CORS wildcards on `OPTIONS` is unsafe.

### 7.1. Distinguish Preflight from Actual Requests

- **Preflight** checks browser/server CORS policy for the planned cross-origin method/headers.
- **Actual requests** must still undergo full **authentication and authorization**.
- Headers like `Origin` and `Access-Control-Request-Method` **are not credentials** and can be sent freely by non-browser clients.
- CORS is **browser-enforced**, not a firewall, user authentication, or API authorization.

### 7.2. Designing CORS

Best practices:

1. Allowlist **specific origins** per environment; reserve wildcards strictly for genuinely public resources.
2. Advertise `Access-Control-Allow-Methods` scoped to the route—never advertise unsupported methods.
3. Permit only required `Access-Control-Allow-Headers`.
4. Set **credentials/cookies** policy accurately; `Access-Control-Allow-Origin: *` does not enable credentialed cross-origin reads.
5. Include `Vary: Origin` when CORS headers depend on request `Origin` and responses are cached.
6. Ensure preflight **does not demand an access token browsers withhold during preflight** when browser CORS flows are needed; enforce tokens on the actual request.

Never let an API gateway return CORS preflight success for a route/method the backend **does not actually support**, creating confusion or cross-layer drift.

## 8. `TRACE`, `CONNECT`, and Extension Methods

### 8.1. `TRACE`

`TRACE` performs HTTP diagnostic loop-back. Most public APIs have zero use for it. Because servers can echo request lines/headers back and expose metadata under certain conditions, organizations routinely **disable `TRACE` where unneeded**.

Do not claim every server allowing `TRACE` is instantly hijackable—actual risk depends on auth, browser limits, header reflection, and setup. Still, **shrinking attack surface** by disabling unused methods is sound practice.

### 8.2. `CONNECT` and Proxy Tunnels

`CONNECT` establishes transport tunnels per protocol semantics. It belongs on **forward proxies** or tunneling gateways—**not** on business REST APIs.

A proxy allowing `CONNECT` to arbitrary hosts/ports becomes an **open proxy** or egress bypass vector. Enable only where needed with **proxy authentication, destination allowlists, network controls, logging, and rate limits**.

**HTTP/2 and HTTP/3 extended `CONNECT`** powers features like WebSockets; never block all `CONNECT` blindly on gateways performing legitimate tunneling without distinguishing **mode and target**.

### 8.3. WebDAV and Extension Methods

Methods like `PROPFIND`, `MKCOL`, or `LOCK` serve WebDAV, not typical JSON REST APIs. Absent approved WebDAV needs, reject them at the gateway and verify backends do not leave legacy handlers enabled.

## 9. HTTP Method Override and Tunneling Must Be Controlled

Some legacy frameworks/apps support "method overrides" for old clients/forms limited to `GET`/`POST`:

```http
POST /api/v1/orders/42 HTTP/1.1
Host: api.example.com
X-HTTP-Method-Override: DELETE
Content-Type: application/x-www-form-urlencoded

_method=DELETE
```

Headers like `X-HTTP-Method-Override` and `_method` form fields **are not universal mandatory standards**; support varies by framework/middleware. Yet if a proxy permits `POST` while the backend **converts it into `DELETE`** from client-supplied fields, edge method policies get bypassed.

### 9.1. Safety Rules

- **Disable method override unless genuinely needed**; never leave it on by default in modern APIs.
- If needed for legacy clients, restrict by **route, principal, client source, and target methods**.
- Normalize or reject overrides **at the trust boundary before method allowlists and AuthZ**; if layers cannot agree, reject them.
- Never let multiple middlewares evaluate `_method`, override headers, and native methods in unclear priority orders.
- Log **`wire_method`** and **`effective_method`** separately for investigations, enforcing permissions on the effective method.
- Test conflicts: native `GET` with `DELETE` override, duplicate headers, or malformed override values.

**Do not search solely for `X-HTTP-Method-Override`:** frameworks support alternate headers and query/form parameters. Audit active middlewares and configs directly.

## 10. How Do `Content-Type`, `Accept`, and `Content-Encoding` Differ?

Three frequently confused fields:

| Field | Sent By | Purpose | Example |
|---|---|---|---|
| **`Content-Type`** | Message sender (request or response) | Media type of the **representation carried in the message** | `application/json` |
| **`Accept`** | Client/requester | Response media types the client accepts | `application/json`, `application/problem+json` |
| **`Content-Encoding`** | Sender applying content coding | Content coding (e.g., compression) to decode the representation | `gzip`, `br` per support |
| **`Accept-Encoding`** | Client | Content codings the client accepts in responses | `gzip, br` |
| **`Content-Length`** | Sender when framing applies | Content length per HTTP framing | `173` |
| **`Transfer-Encoding`** | HTTP/1.1 transport framing | Transfer coding/framing per version | `chunked` |

Example:

```http
POST /api/v1/events HTTP/1.1
Host: api.example.com
Content-Type: application/json; charset=utf-8
Content-Encoding: gzip
Accept: application/json
```

Here the request is a **gzip-encoded JSON representation**. The server must check **permitted content codings**, decode safely, then parse JSON and validate schemas. Never equate `Content-Encoding: gzip` with `Content-Type: application/gzip` automatically.

### 10.1. Five Distinct Policy Groups

1. **Allowed methods** per route.
2. **Accepted request media types** per method.
3. **Allowed content codings** per route with decompression limits.
4. **Response representations** per `Accept` and contract.
5. **Limits & validation** post-decoding, parsing, and authentication.

Writing a naive regex "only allow `application/json`" ignores these distinctions, breaking valid clients or letting compressed/altered bodies slip through.

## 11. What Is a Media Type and How Is It Matched?

Media types follow **`type/subtype`** with optional parameters:

```text
application/json
application/json; charset=utf-8
application/problem+json
application/merge-patch+json
application/json-patch+json
application/x-www-form-urlencoded
multipart/form-data; boundary=----form-boundary-example
application/xml
text/plain; charset=utf-8
application/octet-stream
```

### 11.1. Avoid Both Extremes

**Too broad:**

```text
Accept every Content-Type
-> Parse everything as JSON or guess from first byte
```

**Too brittle:**

```text
Compare raw header strictly to "application/json"
-> Reject valid permitted parameter variants
```

Use a **standards-compliant media-type parser** handling `type/subtype`, parameters, and **supported charsets**. For instance, JSON follows strict encoding rules (RFC 8259); a parser accepting some `charset` does not mean every encoding is valid or permitted by policy.

### 11.2. Structured Syntax Suffix `+json`

`application/problem+json` and `application/merge-patch+json` carry the `+json` suffix, yet **do not share identical semantics** with `application/json` on every endpoint.

- `application/json` normally carries schema-defined JSON payloads.
- `application/problem+json` formats **problem details error responses**, not order-creation request bodies.
- `application/json-patch+json` represents a **sequence of JSON Patch operations**.
- `application/merge-patch+json` represents a **JSON Merge Patch document**.

**Broadly allowing `application/*+json`** can trick apps into parsing a patch document as an ordinary object or skipping validation. List the exact **media types implemented by each route**.

## 12. Status Codes for Media Types and Content

| Status | Typical Cause | Example |
|---|---|---|
| **`415 Unsupported Media Type`** | Server rejects **request content format** (or coding) for route/method | `POST /orders` with `application/xml` when only JSON is accepted |
| **`406 Not Acceptable`** | No acceptable response representation matches `Accept` | Client accepts only `application/xml`; API serves only JSON |
| **`400 Bad Request`** | Syntax or structural error in request/body | Malformed JSON, broken framing |
| **`422 Unprocessable Content`** | Media type and syntax understood, yet semantic rules fail | Valid JSON field violating domain rule modeled as 422 |
| **`413 Content Too Large`** | Request content exceeds size limits | Oversized upload |
| **`431 Request Header Fields Too Large`** | Request headers exceed limits | Oversized header block |
| **`405 Method Not Allowed`** | Method unsupported on target resource | `DELETE` on read-only route |
| **`401`/`403`** | Unauthenticated or unauthorized | Missing token / insufficient scope |

**Status codes reflect which layer caught the error.** Gateways may return `413` before backends run; auth filters may return `401` before controllers inspect `Content-Type`; apps may pick `400` or `422` per contract. Align on an **error handling contract** rather than assuming every validation error returns 422.

### 12.1. `415` Example

```http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Content-Type: text/plain

{"itemCode":"ABC-001","quantity":2}
```

If an endpoint **accepts only `application/json`**, a JSON-shaped body **does not make `text/plain` acceptable**. Reject explicitly per policy instead of sniffing content and parsing anyway.

### 12.2. `406` Example

```http
GET /api/v1/orders/42 HTTP/1.1
Host: api.example.com
Accept: application/xml
```

If the API serves only `application/json` and policy forbids fallback formats, `406` fits. **Never confuse request `Content-Type` with response `Accept`.**

### 12.3. Problem Details

APIs can standardize errors per **RFC 9457** using `application/problem+json` with `type`, `title`, `status`, `detail`, and `instance` where appropriate:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "This endpoint accepts application/json."
}
```

Ensure error details never leak **stack traces, internal network paths, service tokens, sensitive parser internals, or user data**. Define sensible error formats even when the client's `Accept` header mismatches.

## 13. JSON Endpoints: Check Types and Schemas, Not Just Syntax

For JSON APIs, processing layers cover:

```mermaid
flowchart TD
    R["HTTP request"] --> M{"Method + route valid?"}
    M -->|No| D["Reject per policy"]
    M -->|Yes| C{"Content-Type / coding permitted?"}
    C -->|No| E["415 or policy error"]
    C -->|Yes| L["Enforce size, depth, decompression limits"]
    L --> P["Strict JSON parse"]
    P --> V["Validate schema and business rules"]
    V --> A["Authorize principal/object/action"]
    A --> X["Execute + audit"]
```

This is a **logical responsibility diagram**, not a fixed filter execution order: authentication often runs before body parsing to conserve resources and prevent data leaks. Regardless of order, **no required check may be skipped**.

### 13.1. Post-Parse Checks

- Valid JSON syntax and supported encoding.
- Exact root type: object vs. array per API contract.
- Required fields, types, min/max lengths, enums, patterns, numeric bounds.
- Reject **unknown fields** when schema/policy mandates default deny.
- Cap **nesting depth, array element counts, string lengths, and total bytes**.
- Validate Unicode, canonical forms, and business string rules.
- Distinguish `null`, missing fields, empty strings, and `0`.
- Bind **tenant/owner/object identities** from **verified** auth context—never trust client-submitted privilege fields.

### 13.2. Duplicate JSON Keys

A JSON object such as:

```json
{"role":"viewer","role":"admin"}
```

may be handled **differently** across parsers (first wins, last wins, or error). If the WAF inspects one value while the backend uses the other, policy enforcement diverges. On sensitive APIs, **reject duplicate keys** or enforce **identical parser semantics** across WAF, gateway, and backend and test it.

### 13.3. `Content-Type` Does Not Authenticate Clients

Any client can send `Content-Type: application/json`. It is a **format declaration**, not proof of valid payloads, user identity, or business integrity. TLS/mTLS and token auth establish those properties.

## 14. XML and Parsers Requiring Specialized Hardening

If a route has a business requirement to accept `application/xml` or `text/xml`, apply dedicated parser policies rather than enabling XML API-wide.

Key risks:

- **External entity resolution (XXE)** when parsers leave unsafe features enabled, potentially reading local files or making unintended network calls.
- **Entity expansion/resource exhaustion** when parsers expand nested entities.
- Discrepancies in namespaces, schemas, encodings, or normalization between gateway and backend.
- XML bodies accepted on endpoints intended for JSON lacking matching validation.

Mitigations:

1. Enable XML strictly on routes/consumers that genuinely require it.
2. Configure parsers to disable **external entity resolution and DTDs** unless strictly needed, per library guidelines.
3. Cap bytes, depth, and entity expansions.
4. Enforce schema/required fields and business authorization.
5. Test malformed messages under authorized lab procedures.
6. Never treat WAF acceptance of XML as proof the backend XML parser is hardened.

If your system **does not need XML**, rejecting `application/xml` is far simpler and safer than hardening unused parsers.

## 15. Form Data and `application/x-www-form-urlencoded`

Traditional HTML forms submit:

```http
POST /account/preferences HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

theme=dark&notifications=on
```

On legitimate browser form routes, permitting `application/x-www-form-urlencoded` requires:

- Authentication and **CSRF protection** whenever cookies/sessions carry credentials.
- Bounds on field count, field length, and total body size.
- Clear rules for **duplicate field names**, encoding, and nested keys.
- Input type validation and authorization matching JSON APIs.
- Never treating `_method=DELETE` as valid without explicit method-override policies.

**A JSON-only endpoint rarely needs to accept form-encoded bodies.** Supporting extra formats multiplies parser paths and control discrepancies.

### 15.1. CORS Does Not Replace CSRF

Certain HTML form posts and browser **simple requests** fire **without CORS preflight**. When cookie credentials authorize state changes without CSRF protections, CORS alone fails to stop cross-site requests.

Design CSRF tokens, `SameSite` cookies, `Origin`/`Referer` checks where appropriate, and session controls per app model. Never treat `Content-Type: application/json` as a complete CSRF defense by itself.

## 16. Multipart and Uploads: `multipart/form-data` Needs Dedicated Policy

File uploads commonly submit multipart content:

```http
POST /api/v1/files HTTP/1.1
Host: api.example.com
Content-Type: multipart/form-data; boundary=----demoBoundary
```

A multipart body mixes files and form fields, each part carrying its own headers. Servers cannot inspect only the top-level `Content-Type` and assume every part is safe.

### 16.1. Critical Limits

- Permit uploads only on **approved routes and roles**.
- Cap **total request bytes, part counts, per-file sizes, filenames, and field lengths**.
- Parse `boundary` strictly; reject malformed multipart framing.
- **Never trust client-declared MIME types or filenames** as proof a file is safe.
- Verify file signatures/magic bytes appropriately and scan/quarantine risky uploads.
- Prevent **path traversal**—never save directly under client-supplied filenames.
- Store uploads outside executable web roots under server-generated IDs/names.
- Enforce user/tenant authorization on downloads/views; prevent unintended public access.
- Apply quotas, retention, and auditing.

### 16.2. Do Not Abuse `application/octet-stream` as a Bypass

Raw binary endpoints can be valid when explicitly designed, yet accepting `application/octet-stream` across all routes just to avoid 415 creates unvalidated parser paths. Uploads, protobuf, and object storage each warrant specific media types paired with matching **schema/size/content validation**.

### 16.3. Large Uploads and Proxies

CDNs, WAFs, load balancers, ingresses, and backends often have **mismatched body size limits**; document the first enforcing point, streaming/buffering mode, timeouts, and error responses. Letting a gateway pass 500 MB before a 10 MB backend rejects it wastes bandwidth and produces inconsistent errors.

## 17. `PUT`, `PATCH`, and Patch Media Types

### 17.1. `PUT`

`PUT /resource/{id}` creates or replaces the target resource representation per semantics. If used for updates, specify:

- Whether create-if-absent is allowed or only updating existing resources.
- Which fields callers may modify.
- Whether conditional requests (`If-Match`/ETag) prevent lost updates.
- Exact accepted JSON/schema or media type.
- Guarding against **mass assignment** if callers inject `role`/`ownerId`.

Never enable `PUT` merely because `POST` exists; their default semantics differ.

### 17.2. `PATCH`

`PATCH` applies a **patch document** formatted per an explicit media type:

| Media Type | Meaning | Appropriate Use |
|---|---|---|
| `application/json-patch+json` | Array of operations (`add`, `remove`, `replace`) with JSON Pointers | Targeted edits across explicit JSON paths |
| `application/merge-patch+json` | JSON object/value using merge-patch rules where `null` deletes object members | Partial JSON document updates |
| `application/json` | Plain JSON | Use for `PATCH` only if the API explicitly defines transparent custom semantics |

Never let backends silently accept both patch formats just because both are JSON.

### 17.3. Protecting Patched Data

- Allowlist **modifiable fields/paths** per principal/tenant.
- Block callers from editing `ownerId`, `role`, `isAdmin`, or payment state unless authorized.
- Handle **JSON Pointer escaping and nested paths** strictly—avoid fragile string matching.
- Cap patch operation counts, sizes, and CPU cost.
- Check preconditions/versions/ETags to avoid lost updates.
- Log actions and object IDs without logging secrets.
- Never auto-retry side-effecting patches without verified idempotency.

### 17.4. Advertising `Accept-Patch` Where Appropriate

Servers supporting `PATCH` can advertise accepted patch media types via `Accept-Patch` per standard. Yet the header is advisory; **the application must still enforce consumed media types** on incoming requests.

## 18. Content Sniffing, Charsets, and `X-Content-Type-Options`

**Content sniffing** occurs when browsers or components guess content formats from raw bytes rather than obeying declared media types. This differs from **server-side request media-type enforcement**.

### 18.1. Request-Side Principles

- Never parse a body as JSON merely because it starts with `{` when `Content-Type` is disallowed.
- Never pick parsers from filename extensions while skipping actual content checks.
- Handle media-type parameters per spec; reject unrecognized charsets.
- Bound content codings/decompression pre-parse per policy and resource budgets.
- Define explicit behavior for bodies missing `Content-Type`: require declaration or apply tightly controlled defaults.

### 18.2. Response-Side Principles

`X-Content-Type-Options: nosniff` is a **response header** curbing MIME sniffing in browsers across supported contexts like scripts and styles.

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff
Cache-Control: no-store
```

**`nosniff` does not replace server request validation**, does not sanitize unsafe uploads, and does not fix stored XSS. For file downloads, also configure `Content-Disposition`, isolated hosting, CSP, and browser rendering controls.

### 18.3. Compression and Expansion Controls

`Content-Encoding` like `gzip` shrinks wire bytes while expanding vastly upon decompression. Enforce **compressed caps, decoded caps, time/CPU budgets, and depth caps**. If edges decompress while backends see transformed bodies, align metadata/contracts so WAF and app evaluate matching representations.

## 19. Response Content Negotiation and Caching

`Accept` lists preferred response types and `q`-weights:

```http
GET /api/v1/orders/42 HTTP/1.1
Host: api.example.com
Accept: application/json, application/problem+json;q=0.8
```

The client declares desired representations. The server picks a matching contract format or returns `406` per policy.

### 19.1. Do Not Treat `Accept: */*` as Request Media-Type Permission

`Accept: */*` governs **responses**—it does not authorize clients to `POST` XML to a JSON endpoint. Conversely, sending `Content-Type: application/json` does not mean the client accepts arbitrary response formats.

### 19.2. `Vary` and Caching

When representations vary by `Accept`, servers/proxies must configure **`Vary: Accept`** and aligned cache keys. If caches key solely on URL while serving JSON/XML variants, clients receive wrong representations—an even greater risk with private data.

**Pair `Cache-Control`/`Vary` with authentication and tenant boundaries.** Never store personal data in shared public caches merely because the response is `GET 200`.

### 19.3. Languages and Versioning

Some APIs use vendor media-type versioning; treat it as a **real contract** supported consistently by parsers, response serializers, gateways/WAFs, and SDKs—never turn versioning into permitting all `application/*+json`.

## 20. CORS, `Content-Type`, and CSRF in Browser Apps

Subtle point: **CORS preflight** is not a complete security boundary. Browsers send **non-preflighted requests**, while CLI tools and backend services **ignore CORS completely**.

Legacy cookie-session example:

```text
Authenticated browser session
  v cross-site request
Cross-site POST with permitted form media type
  v
Backend checks session cookie only, omits CSRF check
  v
Unintended state change can occur if CSRF conditions hold
```

Mitigations:

- Define separate threat models for **session cookies, bearer tokens, mTLS, and CSRF**.
- Enforce framework/browser **CSRF defenses** on cookie-authenticated state-changing routes.
- `SameSite` helps curb risks without replacing full CSRF policy.
- Validate `Origin`/`Referer` where useful, noting cases where browsers omit them.
- Never use CORS wildcards to open access.
- Never allow `text/plain` or form bodies to parse as JSON on sensitive routes just to "help old clients."

**Rejecting unnecessary media types** reduces execution paths and certain CSRF vectors, yet **never acts as a standalone or absolute CSRF guarantee**.

## 21. Proxy/WAF/Gateway/Backend Must Interpret Methods Identically

Multi-layer architecture:

```mermaid
flowchart LR
    C["Client / SDK"] --> CDN["CDN / WAF"]
    CDN --> GW["API Gateway"]
    GW --> LB["Ingress / Reverse proxy"]
    LB --> APP["Application router"]
    APP --> DB[("Database / service")]
```

A request may use HTTP/3 to the CDN, HTTP/2 to the gateway, and HTTP/1.1 to the backend. Each hop has its own parser and rules; end-to-end policy requires unified interpretation of **effective method, canonical path, `Content-Type`, content coding, and body boundaries**.

### 21.1. Dangerous Discrepancies

| Discrepancy | Illustrative Example | Risk |
|---|---|---|
| Method override | Gateway sees `POST`; app runs `DELETE` | Method policy bypass |
| URL rewrite | WAF checks `/public`; app receives `/admin` | AuthZ/routing mismatch |
| Case/encoding normalization | One hop decodes path differently from next | Rules applied to wrong resource |
| Duplicate headers | Proxy takes first `Content-Type`; app takes last | Wrong parser invoked |
| Message framing | Frontend/backend disagree on `Content-Length` vs. `Transfer-Encoding` | HTTP desync/request smuggling |
| `Content-Encoding` | WAF inspects compressed bytes; app decodes and parses | Body inspection skipped |
| HTTP version translation | h2 pseudo-headers differ from h1 `Host`/framing | Altered request semantics |
| Trusting identity headers | Backend trusts client-sent `X-User` | App privilege spoofing |

### 21.2. Defensive Principles

1. **Reject malformed HTTP** as early as possible rather than guessing intent.
2. Use **strict parsers** with consistent handling of duplicate/ambiguous headers.
3. Normalize method/path/`Host`/content metadata **before routing and enforcing policies**.
4. Strip untrusted override/identity headers from clients at the public edge.
5. Align **method + media type allowlists** across WAF, gateway, and backend—or verify equivalence explicitly.
6. **Keep backend enforcement intact**; never treat WAF rules as the sole boundary.
7. Test protocol translations with valid and negative fixtures in **authorized staging**.

### 21.3. Request Smuggling Is a Framing/Parser Problem, Not Just MIME

Disagreements over **`Content-Length`/`Transfer-Encoding`/message boundaries** cause request desynchronization. Banning `application/xml` does not fix framing bugs. Patch HTTP stacks, reject ambiguity, and verify **frontend/backend parser agreement**.

Never send destructive payloads to external assets to test this; use approved internal test suites.

## 22. HTTP/2, HTTP/3, gRPC, and WebSockets Cannot Be Treated as "REST JSON"

### 22.1. HTTP/2 and HTTP/3

HTTP/2/3 use pseudo-headers (`:method`, `:scheme`, `:authority`, `:path`) rather than HTTP/1.1 request lines. Proxies must run **protocol-compliant HTTP implementations**, never forwarding raw bytes or invalid hop-by-hop headers.

If a gateway checks methods only on HTTP/1.1 paths while HTTP/3 terminates elsewhere, verify rules also cover **HTTP/3 semantics**. Never equate ALPN `h3` with route authorization.

### 22.2. gRPC

Standard gRPC runs over HTTP/2 using **`POST`** and **`application/grpc`** content types. A blanket "JSON only" ingress rule breaks all valid gRPC calls.

gRPC policies require:

- Exact allowlisted gRPC services/methods—not blanket HTTP `POST` across all `/package.Service/Method`.
- Validating **gRPC content types**, protobuf message bounds, and schemas.
- mTLS/workload identity auth plus service/method authorization.
- Stream size, deadline, concurrency, and retry caps.
- Inspecting gRPC statuses/trailers rather than HTTP statuses alone.

### 22.3. WebSockets

WebSockets typically start with an HTTP/1.1 `GET`/Upgrade handshake or extended `CONNECT`. Once upgraded/tunneled, frames are no longer REST requests.

Thus **HTTP handshake method allowlists do not govern WebSocket messages**. Enforce auth at handshake, per-action authorization, frame/message size caps, origin checks where relevant, and idle/session lifecycles.

### 22.4. GraphQL

GraphQL uses `POST` with JSON bodies (and sometimes `GET` for queries). **`Content-Type: application/json` and `POST` do not constrain query contents**: cap operation types, depth, complexity, field-level authorization, batching, and resource budgets.

Never move GraphQL mutations onto `GET` just for URL caching; that violates safe-method semantics and invites CSRF/crawler abuse.

## 23. Layered Policy: Gateway First, Backend Decides Last

Reference architecture:

```mermaid
flowchart TB
    Client["Client / Internet"] --> Edge["CDN/WAF: malformed HTTP + limits"]
    Edge --> GW["API gateway: route + method + media type policy"]
    GW --> Auth["AuthN: token / session / mTLS"]
    Auth --> App["Backend: route contract + strict parser"]
    App --> AZ["AuthZ: principal + object + action"]
    AZ --> Business["Business validation + execute"]
    Edge -. "Events" .-> SIEM["SIEM / telemetry"]
    GW -. "Policy decisions" .-> SIEM
    App -. "Schema / status" .-> SIEM
```

**Order in the diagram reflects responsibilities.** Gateways may authenticate before parsing bodies or reject oversized payloads at the edge. What matters is **enforcing every required check**, not mandating one rigid sequence across every product.

### 23.1. Policy Boundaries

| Layer | Should Enforce | Should NOT Be Sole Guardian Of |
|---|---|---|
| WAF/CDN | HTTP syntax, body/header bounds, basic method/media checks, rate/bot controls | Business object permissions |
| API gateway | Route/method/media-type allowlists, TLS/identity integration, normalization | App schemas/invariants lacking business context |
| Reverse proxy/ingress | Valid paths, upstream TLS, header trust, timeouts, protocol consistency | Final auth if backend is reachable elsewhere |
| Application | Parser/schema, auth context, per-object AuthZ, business rules | Edge packet-flood mitigation |
| Network/firewall | Bypass prevention and reachability, internal service isolation | HTTP `Content-Type` validation |

### 23.2. Direct-Origin Bypass

If a WAF blocks `TRACE` yet the backend remains publicly reachable on another IP/port, WAF rules get bypassed. Pair **network ACLs/security groups/private links and authenticated origin pulls/mTLS** with backend method enforcement.

DNS is not a blocker: hiding an origin hostname never blocks direct IP calls.

## 24. Defining API Contracts with OpenAPI

Minimal example for `POST /api/v1/orders` accepting and returning JSON only:

```yaml
# Illustrative OpenAPI excerpt; integrate real securitySchemes
openapi: 3.1.0
info:
  title: Order API
  version: "1.0"
paths:
  /api/v1/orders:
    post:
      operationId: createOrder
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [itemCode, quantity]
              properties:
                itemCode:
                  type: string
                  minLength: 1
                  maxLength: 64
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 100
      responses:
        "201":
          description: Created
          content:
            application/json:
              schema:
                type: object
                properties:
                  id: {type: string}
                  status: {type: string}
        "400": {description: Malformed or invalid request}
        "401": {description: Missing or invalid credentials}
        "403": {description: Forbidden}
        "415": {description: Unsupported request media type}
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

**This is a contract document, not automatic enforcement.** If your framework still accepts `application/xml` or your proxy allows `DELETE`, a clean spec will not save you. Pair OpenAPI linting/validation with contract tests and runtime enforcement.

### 24.1. Avoid Overusing Generic Catch-All Operations

A `/*` route taking any method/media type and dispatching off a JSON `action` field is harder to govern than explicit operations. If using generic endpoints (like GraphQL), enforce **operation-level allowlists, AuthZ, resource budgets, and telemetry**.

## 25. Spring Boot Example: Explicit Request/Response Media Types

In Spring MVC, mappings bind method, path, `consumes`, and `produces`. Educational example:

```java
// Illustrative Spring MVC; assumes authentication/authorization
// and OrderService are configured in the application.
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {

    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest body,
            Authentication principal) {
        OrderResponse result = service.createFor(principal.getName(), body);
        return ResponseEntity.status(HttpStatus.CREATED).body(result);
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    ResponseEntity<OrderResponse> get(
            @PathVariable String id,
            Authentication principal) {
        return ResponseEntity.ok(
            service.getAuthorized(principal.getName(), id)
        );
    }
}
```

This is an **illustrative snippet**, not a complete program: it omits imports, DTOs, service implementation, security bean configuration, `@EnableMethodSecurity`, JWT/resource-server or auth providers, and error handling.

### 25.1. What `consumes` and `produces` Solve

- `consumes = application/json` restricts request media types matched by the handler.
- `produces = application/json` restricts response representations during content negotiation.
- `@Valid` validates configured bean constraints; business validation still applies.
- `@PreAuthorize` works only when **method security** is enabled and authorities come from verified sources.
- `service.getAuthorized` must check permissions on **that specific order**, not merely a generic read role.

**Spring MVC can automatically support `HEAD` for `GET` mappings** and handle `OPTIONS` per configuration. Security filter chains may reject before reaching controllers. Always **test actual statuses** for unsupported methods and media types rather than guessing from annotations.

### 25.2. `SecurityFilterChain` and Method-Based Authorization

Conceptual Spring Security configuration:

```java
// Simplified config snippet illustrating method-specific authorization.
// Add authentication provider / JWT decoder / exception handling and
// other route policies in real implementations.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.POST, "/api/v1/orders")
        .hasAuthority("SCOPE_orders.write")
    .requestMatchers(HttpMethod.GET, "/api/v1/orders/**")
        .hasAuthority("SCOPE_orders.read")
    .anyRequest().denyAll()
);
```

**Note:** rules like these can **deny `HEAD`/`OPTIONS`** unless explicitly handled. They also highlight a key subtlety: security filters **can return 403** before routers ever emit 405; if your contract mandates 405, align filter ordering and exception mapping carefully without introducing bypasses.

Never grant `permitAll()` to all `OPTIONS` broadly just to unblock CORS; configure proper CORS processing while keeping AuthZ strict on actual requests.

### 25.3. Do Not Rely Only on DTO Validation

A DTO with `@NotBlank` and `@Min` does not prevent **mass assignment** if code binds fields directly onto database entities. Use dedicated request DTOs, explicit field allowlists, and per-object permission checks.

## 26. Public Gateway Nginx Example: Prefer Exact Routes

Nginx can restrict methods per location, though full configs require **routing, upstreams, TLS, host validation, and app method semantics**. The snippet below illustrates blocking methods other than `POST` on one route:

```nginx
# Academic example: omits full server/TLS/upstream configuration.
location = /api/v1/orders {
    # Nginx "if" with "return" inside location returns simple rejections.
    # Do not apply this pattern to routes needing OPTIONS/CORS.
    if ($request_method != POST) {
        add_header Allow "POST" always;
        return 405;
    }

    # Request formats still require gateway/backend validation;
    # never assume anything here parses JSON or validates schemas.
    proxy_set_header Host api.internal.example.com;
    proxy_pass https://api.internal.example.com;
    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example.com;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/trust/internal-ca.pem;
}
```

**Incomplete for production**: `add_header Allow "POST" always` inside the reject branch sets `Allow` on `405` per RFC 9110 without advertising `Allow` elsewhere. Other routes may need `HEAD`/`OPTIONS` per contract and browser needs. Production also requires default servers, Host/SNI checks, limits, logs, auth, and upstream health policies.

### 26.1. Why Avoid Regex-Only Media-Type Checks?

Rules like `if ($http_content_type !~ ...) { return 415; }` mishandle **parameters, duplicate headers, missing types, content codings, and media-type variants**. Use **gateways with proper media-type parsers and backend `consumes` enforcement**, or tested modules covering valid and invalid cases.

### 26.2. Public Gateways Must Never Be the Sole Method Guard

If origin services can be called directly from another VLAN, enforce method/media-type policies **on the backend too**; network ACLs/mTLS ensure live traffic traverses intended control points.

## 27. Safe `curl` Verification on Authorized Systems

Commands below use **`https://api.example.com` as an illustrative hostname**. Run only against staging or production APIs **you own or are authorized to test**; never send mutating requests without test data and explicit permission.

### 27.1. Checking Methods and `Allow`

```bash
# Check GET on a read endpoint
curl -i https://api.example.com/api/v1/products

# Check whether HEAD is supported
curl -I https://api.example.com/api/v1/products

# Use a staging route to verify unsupported methods;
# illustrative command only, never run against out-of-scope services.
curl -i -X DELETE https://api.example.com/api/v1/products
```

Inspect `status` and `Allow` on 405s. **Never send `DELETE` to live resources** unless certain it will be rejected; misconfigured proxies or apps can execute it.

### 27.2. Checking JSON `Content-Type`

```bash
# Synthetic data on staging API, with test token if required.
curl -i \
  -X POST https://api.example.com/api/v1/orders \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"itemCode":"TEST-001","quantity":1}'

# Staging negative test: JSON body with wrong media type.
curl -i \
  -X POST https://api.example.com/api/v1/orders \
  -H 'Content-Type: text/plain' \
  --data '{"itemCode":"TEST-001","quantity":1}'
```

On auth-protected endpoints, tokenless requests may receive **401/403 before 415**. When testing media types, use an **authorized test account** and harmless fixtures—never look for ways to bypass auth just to provoke error codes.

### 27.3. Checking `Accept` and `OPTIONS`

```bash
# Check response negotiation on a read route.
curl -i \
  -H 'Accept: application/xml' \
  https://api.example.com/api/v1/products

# Check CORS preflight for an approved origin.
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,authorization' \
  https://api.example.com/api/v1/orders
```

**A `curl` preflight result does not prove browser CORS flows are secure**; verify inside real browsers covering cookies/credentials, caching, and actual request authorization.

## 28. Test Matrix: Methods, Media Types, Permissions, and Parsers

| Case | Expected per Example Contract | Evidence |
|---|---|---|
| `POST /orders` + valid JSON + authorized principal | `201`, zero out-of-scope data leaked | Application audit, status, request ID |
| `POST /orders` + `text/plain` | Reject media type, typically `415` post-auth | Gateway/backend type decision |
| `POST /orders` + malformed JSON | Reject, typically `400` | Parser error code, zero side effects |
| `POST /orders` + invalid field value | Reject `400`/`422` per contract | Schema/business logs |
| `POST /orders` + unexpected `role=admin` field | Reject or strip per secure policy | DTO/schema test and AuthZ |
| `DELETE /products` on GET-only route | `405` or security-layer deny per design | Method routing + response headers |
| `GET /products` | Valid representation returned | Response/media type |
| `HEAD /products` | Per policy/framework; empty response body | HEAD test, cache behavior |
| Valid `OPTIONS` preflight | Policy-compliant CORS response | Preflight + browser test |
| `OPTIONS` from unapproved origin | Zero unauthorized CORS headers | Headers and browser behavior |
| `Accept: application/xml` on JSON-only API | `406` or contract-defined fallback | Response negotiation log |
| Missing `Content-Type` on JSON-required body | Reject per defined policy | Gateway/handler outcome |
| Duplicate `Content-Type` or ambiguous framing | Strict reject; consistent across hops | Parser and proxy negative tests |
| Out-of-scope method override header | Never turns `POST` into `DELETE` | Wire/effective method logs |
| `application/merge-patch+json` on valid `PATCH` route | Handled per Merge Patch rules with AuthZ | Patch and object audit |
| `application/json-patch+json` on unsupported `PATCH` | Reject `415` per contract | Content-type enforcement |
| Multipart exceeds size/parts limit | Reject `413` or appropriate structural error | Edge/application telemetry |
| Gzip JSON expands past decoded budget | Reject per decompressed budget | Decompression metrics |
| Invalid auth with any method | Zero side effects | Auth logs + data integrity check |
| Request across `h3 edge → h2 gateway → h1 backend` | Method/route/content semantics preserved | Per-hop request IDs and logs |
| Direct-origin call to edge-blocked method | Cannot bypass control | Network ACL + backend policy |

### 28.1. When Does a Negative Test Pass?

Confirm **zero side effects**, not just the error code. A gateway returning `415` while middleware already wrote to the DB is a **critical failure**.

Record for invalid requests:

```yaml
# Test record template - not runtime config
test_id: HTTP-METHOD-MEDIA-012
environment: authorized-staging
route: /api/v1/orders
wire_method: POST
request_content_type: text/plain
principal: test-user
expected:
  method_supported: true
  media_type_supported: false
  business_side_effects: false
  response_status: 415
evidence:
  - edge_request_id
  - gateway_policy_log
  - application_validation_log
  - database_state_check
result: pending
```

## 29. Unit, Integration, and Contract Tests in Java

### 29.1. Coverage Goals

- Exact **`path + method`** mappings.
- `consumes`/`produces` and media-type parameters.
- Missing `Content-Type`, unsupported `Content-Type`, malformed JSON.
- `Accept` negotiation, `406`, and Problem Details representations.
- Auto-generated `HEAD`/`OPTIONS`.
- Security filter ordering and actual **`401`/`403`/`405`/`415`** statuses.
- Method override endpoints (allowed vs. blocked).
- Per-resource authorization, asserting zero side effects on rejection.
- Proxy path rewrites, HTTP/2/3 translation, `Content-Encoding`.

### 29.2. Spring MockMvc Idea Example

```java
// Spring MockMvc-style pseudocode; add imports and test context.
// Uses a synthetic principal configured in a controlled test environment.

mockMvc.perform(post("/api/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .content("{\"itemCode\":\"TEST-001\",\"quantity\":1}"))
    .andExpect(status().isCreated());

mockMvc.perform(post("/api/v1/orders")
        .contentType(MediaType.TEXT_PLAIN)
        .content("{\"itemCode\":\"TEST-001\",\"quantity\":1}"))
    .andExpect(status().isUnsupportedMediaType());
```

**MockMvc alone is insufficient:** it skips CDN/WAF/Nginx and production-like auth filters. Run **integration/e2e tests** across real ingress paths with suitable test identities, asserting zero unauthorized side effects.

### 29.3. Do Not Guess Statuses When Spring Security Is Active

Without an authenticated principal, a wrong-`Content-Type` test may **hit `401`/`403` before `415`**. Never weaken security to force a status code; test separately:

1. **Unauthenticated:** `401`/`403` per security policy, zero side effects.
2. **Authenticated + wrong `Content-Type`:** `415` if router/backend match contract.
3. **Authenticated + unsupported method:** `405`/`403` per documented enforcing layer.
4. **Authenticated + allowed method + invalid business data:** `400`/`422` per API contract.

## 30. Telemetry and Anomaly Detection at the API Gateway

To verify method/media-type enforcement, logs should include:

| Field | Meaning |
|---|---|
| `timestamp_utc` | Timezone-aware timestamp for hop correlation |
| `request_id` / `trace_id` | Edge → gateway → backend correlation |
| `route_id` / `normalized_path` | Actual routed resource |
| `wire_method` / `effective_method` | Detect method overrides and policy drift |
| `request_media_type` | Parsed canonical request media type |
| `accept_media_types` | Response negotiation targets |
| `content_encoding` | Compression/decoding applied |
| `compressed_bytes` / `decoded_bytes` | Detect oversized expansions |
| `parser_result` / `schema_result` | `malformed`/`valid`/`invalid` |
| `authenticated_principal` | Verified account/workload |
| `authorization_decision` | Allow/deny per object/action |
| `gateway_policy_version` | Which rule evaluated the request |
| `http_status` / `upstream_status` | Separate edge rejections from backend rejections |
| `client_ip_source` | Peer or canonical IP with provenance |
| `upstream_attempts` | Track retry amplification |

**Never log passwords, API secrets, bearer tokens, session cookies, raw uploads, or unneeded personal data.** Bound logged field lengths and escape against log injection.

### 30.1. Illustrative Log Sample

```json
{
  "time_utc": "2026-11-28T09:10:00Z",
  "request_id": "req-illustration-001",
  "route_id": "orders-create",
  "wire_method": "POST",
  "effective_method": "POST",
  "request_media_type": "text/plain",
  "allowed_media_types": ["application/json"],
  "media_type_decision": "reject",
  "principal_id": "test-user",
  "http_status": 415,
  "business_action_executed": false,
  "source": "illustrative-staging-log"
}
```

### 30.2. Alerts Worth Considering

- Sudden spikes in **`405`/`415`** post-deploy or on admin routes.
- Disallowed methods—especially `TRACE`/`CONNECT`/extension methods—hitting public business APIs.
- Requests carrying `X-HTTP-Method-Override` or `_method` where unsupported.
- `Content-Type` mismatches between gateway and backend.
- Unusual body decompression ratios/decoded sizes.
- `OPTIONS`/CORS preflight failures spiking after policy edits.
- Oversized or high-part-count multipart uploads.
- Side effects written despite edge rejection.
- Requests arriving via **direct-origin** paths meant to traverse the gateway.

These signals **do not prove an attack by themselves**. Buggy SDKs, browser updates, or bad media-type deploys also spike 415/405. Attach **change windows, client versions, request IDs, roles, and business impact** to alerts.

## 31. Threat Modeling with STRIDE

Assets to protect: **API business data, admin actions, authentication tokens, HTTP parsers, gateway rules, file storage, WAF telemetry, and backend capacity**.

| STRIDE | Scenario to Assess | Mitigation |
|---|---|---|
| **Spoofing** | Request sends forged identity headers and gateway allows method | Verify tokens/mTLS, strip untrusted headers, per-action AuthZ |
| **Tampering** | Method override turns `POST` into `DELETE` | Disable overrides or enforce effective-method policy |
| **Tampering** | WAF and backend parse duplicate JSON keys differently | Strict parsers, reject ambiguity, consistency tests |
| **Repudiation** | Unclear whether action ran as wire `POST` or effective `DELETE` | Log request ID and both methods in audit |
| **Information Disclosure** | `TRACE`/diagnostics echo credentials/logs | Disable unneeded methods; redact/control logs |
| **Information Disclosure** | Multipart upload becomes executable or publicly readable | File type checks, storage isolation, download AuthZ |
| **Denial of Service** | Deep JSON/XML nesting or gzip expansion | Byte/CPU/depth budgets at edge and app |
| **Denial of Service** | `POST` retries create duplicate transactions | Idempotency, retry budgets, deadlines |
| **Elevation of Privilege** | `PATCH` updates `role`/`ownerId` | Field-level/object-level AuthZ, allowlists |
| **Elevation of Privilege** | Direct-origin bypasses gateway method policy | Network ACLs/mTLS and backend enforcement |

### 31.1. Trust Boundaries

1. **Internet → CDN/WAF:** untrusted request line, headers, and body.
2. **WAF → API gateway:** provenance-backed normalized metadata over protected transport.
3. **Gateway → reverse proxy/ingress:** canonical route/method/content contract.
4. **Ingress → backend:** aligned parser and authentication context.
5. **Backend → DB/object storage:** per-object authorization; zero side effects from rejected calls.
6. **Admin → API gateway config:** policy edits gated by MFA/RBAC/audits/approvals.

### 31.2. Residual Risk

Even with airtight method and media-type allowlists, an authorized principal can still exploit **business logic flaws**, data leakage, SSRF, insecure dependencies, or compromised services. HTTP method/content-type allowlists are **surface-reduction defenses**, not total security certification.

## 32. Policy Deployment and Migration Process

### Step 1 — Inventory

Catalog **service owners, exposed hosts, routes, methods, media types, auth schemes, client SDKs, gRPC/GraphQL/WebSocket routes, uploads, and CORS requirements**. Never declare an old route dead from a single day's logs.

### Step 2 — Build Contracts and Threat Models

Document for every operation:

```text
route + effective method
accepted request media types + content codings
required schema / max sizes / parser limits
response representations / Accept behavior
authentication + authorization
CORS / CSRF policy where applicable
upstream mapping / rewrite / direct-origin restriction
owner + exception expiry + audit evidence
```

### Step 3 — Compare Enforcement Points

- What do CDN/WAF parse and block?
- Which methods/routes does the API gateway match?
- How does ingress rewrite URLs or headers?
- What annotations/middlewares sit on app handlers?
- Are HTTP/2/3, method overrides, uploads, gRPC, or streaming present?
- Do backends expose direct endpoints bypassing the gateway?

### Step 4 — Monitor/Shadow Mode

Where supported, log requests that **would be rejected** before enforcing widely; classify legitimate SDKs, browsers, and legacy clients without storing raw tokens/bodies just to debug compatibility.

### Step 5 — Pilot and Enforce

Roll out by controlled route/region/traffic slices. Run the test matrix for **200/201, 400/401/403/405/406/415, 413, `OPTIONS`, and `HEAD`**, plus zero-side-effect checks. Assign a rollback owner.

### Step 6 — Check DR, Bypasses, and Docs

Verify standby gateways, internal ingresses, alternate hostnames, and legacy API versions **leave zero bypasses**. Retest HTTPS/TLS, DNS, firewalls, WAF, and app security post-rollout.

### Step 7 — Ongoing Governance

Monitor policy drift, unsupported methods, media-type exceptions, error trends, and parser CVEs throughout the lifecycle. **Never keep `"allow any Content-Type"` permanently** just because an unscheduled legacy client exists.

## 33. Case Study: Gateway Blocks `DELETE`, Yet Backend Still Deletes

### 33.1. Hypothetical Context

Application layers:

```text
Internet → CDN/WAF → API Gateway → Nginx Ingress → Java Backend
```

The gateway allows `GET` and `POST` on `/api/v1/orders` and blocks `DELETE` on public APIs. However, the legacy backend runs **method-override** middleware for HTML forms; some routes accept `application/x-www-form-urlencoded` and `_method`.

In authorized staging tests, security discovers a request arriving as **`POST`** can be interpreted by the backend as a **`DELETE`** operation on a resource when routes and middlewares lack strict controls.

### 33.2. Root Causes

- Gateway enforced **wire method** while backend executed a different **effective method**.
- Method override was omitted from the API contract inventory.
- Backend accepted **form-encoded** bodies on a JSON-intended route.
- Business AuthZ rules on deletion were insufficiently strict.
- Logs recorded only proxy HTTP method rather than effective method and backend action.

### 33.3. Remediation

1. Inventory **all active override mechanisms** and identify which clients genuinely need them.
2. Disable overrides on modern JSON APIs; isolate legacy forms onto **dedicated scoped routes**.
3. Enforce **effective operation + resource authorization** at gateway/backend and reject out-of-contract body types.
4. Guard delete routes with principal/scope/ownership checks—not method lists alone.
5. Add logs and tests distinguishing **wire method, effective method, route, `Content-Type`, and side effects**.
6. Test direct-origin and alternate proxy/regional paths to confirm zero bypasses.

### 33.4. A Second Pitfall: Blocking All `OPTIONS`

After tightening the gateway, the browser UI breaks on `POST` because preflight gets 405. The **right fix** configures CORS preflight for approved origins/methods/headers while keeping AuthZ on **actual `POST`**—never opening all `OPTIONS`, relaxing browser CORS safety, or dropping authentication.

### 33.5. Expected Outcome

The system maintains **explicit per-route contracts**, single strict parsers per supported media type, backend AuthZ, and aligned statuses/logs. Legacy clients enter owned, time-bounded migration plans rather than forcing permissive API-wide configs.

## 34. Playbook for Method/Media-Type Bypass Incidents

### Phase A — Triage

1. Capture **hostname, route, wire method, effective method, media type, principal, and request ID**.
2. Locate where interpretations diverged: WAF, gateway, proxy, app middleware, or parser.
3. Check how the request body was **decoded/parsed** and whether side effects occurred.
4. Search similar requests across the approved timeframe; check ACLs and direct-origin paths.
5. Separate intentional abuse from SDK/framework misconfiguration; **never attribute intent from 405/415 spikes alone**.

### Phase B — Containment

- Disable unneeded **method-override paths** or tighten allowlists on affected routes.
- For sensitive resources, **restrict roles/routes** and strengthen authentication/authorization.
- Isolate direct-origin bypasses or backends reachable outside the gateway.
- Cap body/parser/patch/upload limits where DoS risk exists.
- Preserve logs, policy versions, and data-change audits without copying raw secrets unnecessarily.

### Phase C — Recovery

1. Patch/upgrade gateways, proxies, or frameworks if parser flaws contributed.
2. Standardize method/path/media-type configs to match contracts.
3. Run negative tests verifying **zero database state changes on rejection**.
4. Verify CORS/`HEAD`/`OPTIONS`, SDK/legacy compatibility, and SLOs.
5. Canary, roll out system-wide, and audit DR/standby gateways.
6. Update runbooks, route inventories, alerts, owners, and exception retirement plans.

**Never "fix" dashboard errors by opening all methods/media types**; that removes essential defenses.

## 35. Common Misconceptions

1. **"HTTPS is enough; no need to restrict HTTP methods."** TLS protects transit, not business method policies.
2. **"`GET`/`POST` on every route is always safe."** Policies must match each resource and effective method.
3. **"`GET` can never cause harm."** Apps can wire improper side effects or heavy resource work to `GET`.
4. **"Idempotent means proxy retries are always harmless."** Retries and business side effects still need controls.
5. **"405 and 403 mean the same thing."** One reflects method support; the other reflects permissions.
6. **"Unsupported HTTP methods must always return 501."** 405 fits when the resource recognizes the method yet disallows it there.
7. **"`OPTIONS` only helps attackers, so block it all."** Browser CORS preflight requires valid `OPTIONS` handling.
8. **"Passing CORS preflight proves the user is authenticated."** CORS is neither AuthN nor AuthZ.
9. **"`Content-Type` equals `Accept`."** One describes sent payloads; the other describes desired responses.
10. **"`Content-Type: application/json` guarantees valid JSON."** Clients forge headers; parse and validate.
11. **"If it looks like JSON, parse it even if `text/plain`."** Opens parser/policy gaps outside contracts.
12. **"`application/*+json` works identically to JSON."** JSON Patch and Merge Patch carry distinct semantics.
13. **"`nosniff` replaces server request validation."** It is a browser response protection for specific contexts.
14. **"415 and 406 are the same error."** 415 rejects request content; 406 rejects response negotiation.
15. **"Capping wire bytes is enough."** Decompression can expand payloads dramatically.
16. **"`PATCH` is always idempotent."** Depends on patch document semantics and implementation.
17. **"`PUT` lets clients write any field."** Field-level and object-level authorization still apply.
18. **"Multipart filename/MIME proves file safety."** Both can be spoofed; validate content and isolate storage.
19. **"If WAF understands JSON, backend matches identically."** Duplicate keys, encodings, and framing can differ.
20. **"Gateway blocks `DELETE`, so backend can't delete via `POST`."** Method overrides or alternate routes can exist.
21. **"Backend is behind a proxy so it needs no method checks."** Origin bypass or policy drift still happens.
22. **"HTTP/3 removes HTTP method semantics."** HTTP/3 still carries HTTP methods under updated framing.
23. **"gRPC is just REST JSON over HTTP/2."** Protobuf, streams, and gRPC content types differ fundamentally.
24. **"Banning XML stops all request smuggling."** Smuggling stems from HTTP framing/parser discrepancies.
25. **"Logging only response status is enough for investigations."** Record effective method, route, `Content-Type`, policy, and zero-side-effect proof.

## 36. Self-Check Questions and Exercises

**Question 1.** Distinguish **method support**, **authentication**, **authorization**, and **validation** using `DELETE /orders/{id}`.

**Question 2.** Among `GET`, `HEAD`, `OPTIONS`, `POST`, `PUT`, `PATCH`, `DELETE`, `TRACE`, and `CONNECT`, which are safe/idempotent per HTTP semantics, and why doesn't safe exempt AuthZ?

**Question 3.** When should 405, 501, 403, 415, 406, 400, 422, and 413 be returned? Which layers can emit errors before controllers?

**Question 4.** Why shouldn't `Content-Type: application/json; charset=utf-8` be rejected solely for not matching `"application/json"` literally, yet when can unsupported parameters/encodings still be denied?

**Question 5.** Contrast `Content-Type` and `Accept` using an example of posting JSON and receiving `application/problem+json` on error.

**Question 6.** Why must `application/json-patch+json` and `application/merge-patch+json` never be processed identically?

**Question 7.** A request sends `X-HTTP-Method-Override: DELETE` through a `POST`-only gateway. Where must method policy be enforced?

**Question 8.** Why do browsers send `OPTIONS` preflight, and why doesn't CORS replace CSRF protection?

**Question 9.** An upload carries request-level `multipart/form-data`. What checks are needed beyond MIME type?

**Question 10.** If a CDN decompresses gzip while WAF/backend apply different size caps, what can go wrong?

**Question 11.** Why can duplicate JSON keys, duplicate `Content-Type` headers, or CL/TE ambiguities divide parsers?

**Question 12.** A Spring controller defines `@GetMapping` and `@PostMapping(consumes=...)`. How must `HEAD`, `OPTIONS`, and security filters be tested?

**Question 13.** What data/method limits do GraphQL and gRPC need beyond HTTP method and media type?

**Question 14.** A request has schema-valid JSON yet the principal lacks write permission for another tenant's order. What decision must return and why?

**Question 15.** Which log fields prove a 415 request made zero database changes?

**Exercise A — Contract design:** Pick an e-commerce API with products, orders, users, and uploads. Build a table of **route / method / request `Content-Type` / `Accept` / response / AuthZ / schema / body limit**, specifying `HEAD`/`OPTIONS` and unsupported methods.

**Exercise B — Spring Boot:** Build DTOs and a controller where `POST` takes only JSON, `GET` is read-only, and `PATCH` uses Merge Patch via a controlled handler. Enable method security and write MockMvc/E2E tests for **401/403/405/415/406** with zero side effects—never run against production data.

**Exercise C — Proxy chain:** Diagram **`CDN/WAF → API Gateway → Nginx Ingress → Java Backend`**, annotating wire/effective methods, path rewrites, media-type parsing, and content codings per hop. Write negative tests for method override, duplicate headers, and HTTP/2→HTTP/1.1 translation.

**Exercise D — Upload & parser limits:** Build a test matrix for valid files, disallowed files, multipart missing boundary, oversized bodies, large gzip expansion, deep/duplicate-key JSON, and unsupported XML. Mark expected statuses and confirm zero data persisted.

**Exercise E — Threat modeling:** Apply STRIDE to an admin API using CDN/WAF, token AuthN, web UI session cookies, and a Java backend. Analyze **direct-origin, method override, CSRF, PATCH mass assignment, request smuggling, and retry overload**.

**Exercise F — Observability:** Define a dashboard keyed by route/method/media type/status with correlation IDs and policy versions. Distinguish **post-deploy legitimate client errors** from **method probing** without relying on one lone metric.

## 37. Summary

**Restricting HTTP methods and content types** reduces API attack surface: **each resource supports only needed methods**, **each operation accepts only designed request media types and content codings**, and **responses follow content-negotiation contracts**. Status codes `405`, `415`, `406`, `400`, `422`, and `413` signal distinct fault classes; none replaces **authentication, per-object authorization, schema validation, or business logic**.

Sound architecture requires understanding **`GET`/`HEAD`/`OPTIONS`/`POST`/`PUT`/`PATCH`/`DELETE`** semantics, disabling unneeded **`TRACE`/`CONNECT`/extension methods**, governing **method overrides**, CORS preflight, and CSRF, and bounding parsers, sizes, and decompression across **JSON, XML, forms, multipart, and `PATCH`**. Most importantly, maintain **consistent method/path/header/body interpretation** across **CDN/WAF, API gateway, ingress, and backend** to eliminate bypasses and request desynchronization.

Within layered network security, integrate **TLS/mTLS, firewalls/segmentation, DNS security, VPN/ZTNA, WAF, IDS/IPS, identity, and SIEM**. Success is not merely "gateway returned 405/415," but **invalid requests blocked cleanly with zero side effects, legitimate traffic flowing reliably, full traceability, and SLO compliance**.

**Further Reading:** RFC 9110 (*HTTP Semantics*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 6838 (*Media Type Specifications and Registration Procedures*); RFC 8259 (*JSON*); RFC 5789 (*PATCH Method for HTTP*); RFC 6902 (*JSON Patch*); RFC 7396 (*JSON Merge Patch*); RFC 7578 (*multipart/form-data*); RFC 9457 (*Problem Details for HTTP APIs*); RFC 7239 (*Forwarded HTTP Extension*); Fetch Standard (CORS); OpenAPI 3.1 Specification; OWASP API Security Top 10, Input Validation, REST Security, File Upload, and HTTP Request Smuggling guidance; official docs for Spring MVC/Spring Security, Nginx, Envoy, and your deployed API gateway/WAF platform.
