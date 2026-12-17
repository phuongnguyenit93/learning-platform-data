# Discovering Path, Query, Header, Cookie, and Body Parameters

## 1. Objectives and Position of This Lesson

Before dynamic security testing (**DAST**), a DevSecOps team needs to know **where the application accepts data from**. A single URL can accept an identifier in the **path**, filters in the **query**, authentication data in **headers/cookies**, business payload in the **body**, or all of them combined. Scanning only visible forms on web pages will miss many API input sources, background workflows, and role-specific fields.

In the **DEVSECOPS_SAST_DAST** module, **SAST** tools like **Semgrep** and **CodeQL** help locate data read points in source code and flows to sensitive operations; **DAST** tools like **OWASP ZAP** observe actual requests and responses. This lesson belongs to the **Attack Surface Discovery** chapter, focusing on cataloging **testable parameters and data sources**, which is not yet equivalent to detecting or proving vulnerabilities.

After this lesson, readers will be able to:

1. Distinguish **path, query, header, cookie, and body** parameters, including nested fields and duplicate parameter names.
2. Discover endpoints and inputs from **OpenAPI, routers/controllers, browsers, proxies, ZAP, test cases, and sanitized logs**.
3. Record each parameter's name, location, data type, required/optional status, control source, role, constraints, impact, and sensitivity.
4. Recognize cases where data is added by **reverse proxies, middleware, SDKs, or server-side systems**, avoiding assuming every header is client-controlled.
5. Organize discovery in an **authorized lab/staging environment**, avoiding data deletion, payments, email sending, webhooks, and unintended side effects.
6. Build a coverage matrix across **operation × role × input type**, cross-check SAST/DAST, and integrate the inventory step into CI/CD.

**Principle:** *surface discovery* answers "which inputs does the application accept and interpret?". *Vulnerability testing* answers "do those inputs lead to insecure behavior?". A parameter with a sensitive name is not automatically a vulnerability, and not seeing a parameter in one scan session does not prove it does not exist.

## 2. Anatomy of an HTTP Request

Consider a hypothetical request in a lab environment:

~~~http
PATCH /api/v1/orders/o-101?notify=false&view=compact HTTP/1.1
Host: lab.example.test
Authorization: Bearer <test-token>
Content-Type: application/json
If-Match: "revision-4"
Cookie: session=<test-session>; locale=vi

{
  "delivery": {
    "addressId": "addr-7",
    "note": "Leave at reception"
  },
  "items": [
    {"sku": "sku-9", "quantity": 2}
  ]
}
~~~

| Location | Example | What Needs Clarification |
| --- | --- | --- |
| **Path** | **o-101** in /orders/o-101 | Order ID; access permissions; does the route accept other formats? |
| **Query** | **notify=false**, **view=compact** | Does it alter side effects or returned data? |
| **Header** | **If-Match**, **Authorization**, **Content-Type** | Which headers are client-controlled, and which are auth/preconditions? |
| **Cookie** | **session**, **locale** | Is the cookie used for auth, UI preference, or server control? |
| **JSON Body** | **delivery.addressId**, **items[0].quantity** | Schema, types, constraints, and business logic? |

An operation is the combination **HTTP method + path pattern + protocol + authentication conditions**, not merely a URL string. On the same **/api/v1/orders/{id}**, GET and PATCH can accept different parameters, different authorization policies, and different impact levels.

~~~mermaid
flowchart LR
    A["Client / browser / SDK"] --> B["Gateway & reverse proxy"]
    B --> C["Router / controller"]
    C --> D["Validation, binding, authz"]
    D --> E["Service / domain logic"]
    E --> F["Database / file / external API"]
    G["Path, query, headers, cookies, body"] -.-> C
    H["Proxy-added metadata"] -.-> B
    I["Events, jobs, logs"] -.-> E
~~~

**Key point:** inputs may be decoded, normalized, or overwritten at the gateway before application code sees them. To conclude caller controllability, you must know **which value actually reaches the handler**, not merely what the client sent.

## 3. Safety Boundaries Before Discovery

Discovery activities can automatically send requests, follow links, or run scripts in a browser. Clear scope and testing authorization are therefore mandatory:

1. Use an **isolated lab or staging environment**, specific hostname/port, test accounts, and synthetic data. Do not automatically redirect to production or third-party endpoints.
2. List operations **allowed for reading**, operations **tested only with fixtures**, and operations **prohibited from automated discovery**. An endpoint using GET does not guarantee zero side effects if the application is improperly designed.
3. Never allow crawlers to trigger **deletion, registration/emailing, payments, refunds, webhook replay, permission changes, or batch jobs**.
4. Use **mock payments, mail sinks, isolated queues, and dummy webhook receivers**, and restrict network egress for both scanner and backend.
5. Apply least privilege; separate accounts across roles and tenants. Never place real tokens/cookies into documentation, terminal history, or public artifacts.
6. Cap duration, rate, concurrency, request volume, and enable logging by scan ID. Ensure a kill switch if out-of-scope requests appear.
7. Before adding a URL to the crawl queue, verify redirects, hostnames, and final destinations are in the **allowlist**.

**Passive scanning does not mean zero requests:** ZAP can passively analyze collected traffic, yet the browser/spider generating that traffic can still perform real actions. Likewise, blocking a route in ZAP config does not guarantee a running backend job will not connect to production services.

## 4. Sources for Discovering Parameters

| Discovery Source | What Can Be Found? | Common Limitations |
| --- | --- | --- |
| **OpenAPI/Swagger** | Paths, methods, path/query/header/cookie params, schemas, requestBody, auth | May be outdated, omit internal endpoints, or misdescribe the implementation |
| **Routers/controllers in source** | Mappings, binders, DTOs, validation annotations, filters/interceptors | Undeployed code may exist; middleware or gateway may add logic |
| **Browser DevTools/Network** | UI requests, fetch/XHR, form submits, actual cookies and headers | Sees only exercised flows and the logged-in role |
| **ZAP HTTP history/proxy** | Observed requests/responses and parameters that appeared | Does not prove all routes/roles or body variants were discovered |
| **API collections/tests** | Intentional requests for different states | Collections may lack coverage and contain secrets needing redaction |
| **Server/access logs** | Real paths/methods, parameter names if selectively logged | Logs may hold sensitive data and cannot serve as schemas |
| **Client SDK / frontend code** | Custom headers, query/body names, and called endpoints | May construct routes without showing whether backend accepts them |
| **Gateway / ingress config** | Prefixes, rewrites, header requirements, routing rules | Values after rewrite may differ from initial requests |
| **GraphQL schema / proto** | Fields, args, types, RPC methods, and message fields | A schema does not reveal all resolver logic/permissions |
| **Business owners** | Hidden actions, optional flags, required states/roles | Must be re-verified with technical evidence |

Never rely on one source as the "single source of truth". Build a **unified inventory**, tagging each item as coming from schema, source code, traffic, or hypothesis. When sources conflict, measure behavior in a controlled environment and consult the owner rather than guessing.

### 4.1. Safety-First Discovery Workflow

~~~mermaid
flowchart TD
    A["Define scope and owners"] --> B["Read API contracts / source / client"]
    B --> C["Catalog operations and input types"]
    C --> D["Capture lab traffic via browser/proxy"]
    D --> E["Merge, tag sources and roles"]
    E --> F["Verify missing/drifted contracts with safe tests"]
    F --> G["Assess coverage & document limits"]
    G --> H["Plan risk-based DAST"]
~~~

**Active discovery** should begin with known low-impact read requests, then expand gradually. Anything with undetermined consequences should default to **disallowed from automated fuzzing/crawling**.

## 5. Discovering Path Parameters

### 5.1. Identifying Route Patterns and Variable Segments

~~~http
GET /api/customers/c-17/orders/o-101 HTTP/1.1
Host: lab.example.test
Authorization: Bearer <test-token>
~~~

API pattern:

~~~text
GET /api/customers/{customerId}/orders/{orderId}
~~~

**customerId** and **orderId** are two distinct parameters, even though both live in the path. Record:

- Type and format: UUID, integer, slug, or custom code.
- Relationship between IDs: which **customerId** does **orderId** belong to, and must tenants match?
- Which routes share the same identifier: GET, PATCH, DELETE, export, resend?
- Error styles and authorization policy: 400, 403, 404, or domain-specific messages?
- Which layer resolves routing: load balancer, gateway, or framework?

**A valid ID does not imply permission to access it.** If user B substitutes A's **orderId** and receives A's private data in a test environment, that may be **BOLA/IDOR**; the issue is not whether the ID matches a format, but authorization checks on the **actual object**.

### 5.2. Look Beyond Slashes

Paths may be processed differently due to:

- URL encoding/decoding of characters and delimiters.
- Trailing slashes or route aliases.
- Prefix rewrites at reverse proxies.
- Path variables containing dots, Unicode characters, or wildcards.
- Semicolon matrix/path parameters in some frameworks, when explicitly enabled.
- Case sensitivity differences across systems.

Do not automatically blast thousands of route variants against real environments; in a lab, a **bounded set of boundary values** can verify route matching and canonicalization behavior. Before calling something a security issue, distinguish **router bugs**, **valid normalization differences**, and **access-control bypasses**.

### 5.3. Path Inventory Template

| Operation | Parameter | Type | Who Controls It? | Permission Condition | Status |
| --- | --- | --- | --- | --- | --- |
| GET /customers/{customerId} | customerId | String ID | Caller | User permitted to view customer | Observed |
| GET /customers/{customerId}/orders/{orderId} | orderId | String ID | Caller | Order belongs to allowed scope | In OpenAPI, needs verification |
| DELETE /orders/{id} | id | String ID | Caller | Delete permission + synthetic data | **Excluded from crawl** |

## 6. Discovering Query Parameters

### 6.1. Queries Carry Application Semantics

~~~http
GET /api/products?category=tools&page=2&size=20&sort=price HTTP/1.1
Host: lab.example.test
~~~

What to record for each parameter name:

| Parameter | Meaning | Expected Type/Limits | Risks to Review |
| --- | --- | --- | --- |
| **category** | Category filter | Valid ID/enum | Unsafe SQL/filter concatenation, category visibility permissions |
| **page** | Page index | Non-negative or 1-based integer per API | Large values causing query cost, overflow |
| **size** | Page size | Bounded integer with max | Resource abuse if unbounded |
| **sort** | Sort column | Allowlist of values | SQL identifier injection if concatenated directly |
| **include** | Data expansion option | Allowed field list | Sensitive data returned if unchecked |

**Query strings are not necessarily read-only.** Applications using **?sendEmail=true**, **?approve=true**, **?unsubscribe=...**, or GET endpoints with side effects must be classified by **business behavior**, not by the GET method alone.

### 6.2. Repeated Parameters and Array Syntax

~~~http
GET /api/products?tag=blue&tag=sale HTTP/1.1
Host: lab.example.test
~~~

Some frameworks treat repeated query parameters as a list; some configurations take the first value, last value, or reject them. No single semantic applies across all stacks. The following syntaxes can also mean different things:

~~~text
tag=blue&tag=sale
tag[]=blue&tag[]=sale
filter[status]=active
filter.status=active
tag=blue,sale
~~~

Compare the **API contract with the actual parser**. For parameters governing authentication, authorization, or tenant selection, discrepancies between gateway and backend when handling duplicate keys can cause inconsistent behavior. That is why duplicate-key handling should be flagged in the inventory; do not assume it is a vulnerability without proving a security property is violated.

### 6.3. Do Not Forget Defaults and Hidden Parameters

An API might accept **includeArchived**, **preview**, **locale**, **tenant**, **cursor**, **expand**, or **debug** even though the normal UI never sends them. Parameters appearing only in backend code or API tests must be marked **unverified via traffic**, rather than assumed reachable by clients.

Safe workflow:

1. Compare query parameters seen in network traffic against OpenAPI and controller definitions.
2. Flag parameters omitted by the UI yet present in the contract/schema.
3. Inspect defaults and missing, empty, repeated, or wrong-type cases **in the lab**.
4. Compare outputs without testing out-of-scope delete/modify/send variants.

## 7. Discovering HTTP Header Parameters

Headers can control **authentication, content negotiation, caching, routing, client identity, or update preconditions**. They can be sent by clients or injected/normalized by proxies.

| Header / Group | Common Role | Checks to Keep in Mind |
| --- | --- | --- |
| **Authorization** | Tokens, Basic, or other auth schemes | Who issues the token, what roles/scopes, can it be logged or sent to wrong host? |
| **Host / :authority** | Target hostname and routing | Used to construct absolute URLs, callbacks, or links? |
| **Content-Type** | Uploaded body format | Which contract does the controller parse JSON/form/multipart against? |
| **Accept** | Desired response format | Do multiple representations alter schemas and output encoding? |
| **Origin** | Browser-context request origin | Where are CORS/CSRF/WS Origin checks enforced? |
| **Referer** | Client-supplied navigation metadata | Not a reliable authorization mechanism |
| **X-Forwarded-For**, **Forwarded** | Proxy forwarding metadata | Trust only from trusted proxies; client-sent headers can be spoofed |
| **X-Tenant-Id** or internal headers | Tenant/namespace selection | Does the backend verify binding to the principal? |
| **If-Match** | ETag update precondition | Prevents lost updates; does not replace authorization |
| **Idempotency-Key** | Deduplicating retries in some APIs | Properly scoped to principal and request parameters? |
| **User-Agent / X-Request-Id** | Client info, tracing | Never use for auth identity; prevent log injection |

### 7.1. Proxy Trust Boundaries

Suppose a reverse proxy accepts Internet HTTP and sets **X-Forwarded-For** for the backend. If the backend blindly trusts client-supplied forwarding headers without ensuring origin from a **trusted proxy**, IP-based decisions can be wrong.

What needs discovery is not just **header names**, but also:

1. Who adds, modifies, or strips headers before reaching the service?
2. Is the backend directly reachable, bypassing the gateway?
3. Are there multiple proxies in the chain, and what address-selection rule applies?
4. Does the application use the header for authorization, rate limiting, auditing, or building redirects?

Never conclude host-header injection, spoofing, or bypass solely because an arbitrary header can be sent. You need **evidence in a test environment that the value affects sensitive behavior in an unauthorized way**.

### 7.2. Headers Are Not Always in OpenAPI

Many auth schemes in OpenAPI are declared under **securitySchemes**, rather than as regular parameters. Headers required by middleware or gateways belong in the inventory **distinct** from business API headers. When logging, redact **Authorization**, keys, cookies, and all credentials.

### 7.3. Multiple Header Occurrences and Name Normalization

HTTP header names are case-insensitive per protocol semantics; however, handling of **duplicate headers, comma-separated value lists, proxy normalization, or hop-by-hop headers** can differ across components. Experiments around parsing and request ambiguity must stay strictly inside an isolated lab with clear scope; never turn discovery into disruptive probing or request smuggling on live systems.

## 8. Discovering Cookies and Session State

Cookies typically appear in the request **Cookie** header, while the server sets cookies via **Set-Cookie** in responses. Cookies can manage:

- **Session ID:** session identifier, requiring protection against hijacking.
- **CSRF tokens or auxiliary tokens:** may be bound to sessions and different submission methods.
- **Preferences:** locale, theme, UI settings.
- **Feature flags/experiments:** if the server relies on a cookie to toggle logic, feature access controls must be checked.
- **Tracking/analytics:** may be managed by third-party scripts/SDKs.

~~~http
Cookie: session=<redacted>; locale=vi; ui_mode=compact
~~~

~~~http
Set-Cookie: session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

### 8.1. Cataloging Both Names and Attributes

| Field | What to Record | Reason |
| --- | --- | --- |
| Cookie name | session, locale… | Know which parameters the app reads |
| Issuer | Backend, identity provider, third party | Identify who manages it |
| Path/Domain | Cookie transmission scope | Avoid assuming a cookie applies to all subdomains |
| Secure/HttpOnly/SameSite | Protection flags when set | Evaluate against HTTPS, XSS, CSRF, and browser context |
| Max-Age/Expires | Lifecycle | Check session timeout and logout |
| User/role/tenant binding | Test accounts A/B or roles | Risk of session or tenant mix-ups |
| Sensitive value? | Token/secret/session | Never store raw values in the inventory |

**HttpOnly** restricts cookie access via JavaScript in supporting browsers, yet does not prevent all XSS. **SameSite** mitigates certain cross-site cookie sends, yet does not fully replace CSRF defenses when needed. **Secure** governs transmission over secure channels per user-agent policy, without proving the entire system has correct HTTPS configuration.

### 8.2. Do Not Confuse a Cookie with Authorization

If a client changes **role=admin** in a cookie and the API grants admin privileges, that could be an authorization flaw or flawed session design; however, **a cookie named role** proves nothing by itself. The backend might only use it for UI rendering, or verify signatures/claims. Compare permissions against the **server-side principal** and real behavior using test accounts.

**Cookies with the same name** can also exist with different Path/Domain scopes. When reproducing requests, know which cookie the browser actually sends for that URL and scope; do not simply copy a Cookie line and treat it as an equivalent session.

## 9. Discovering Request Body Parameters

Never assume every body is JSON. **Content-Type**, framework binders, schema validation, size limits, and nesting determine how data reaches handlers.

### 9.1. JSON: Fields, Nested Objects, Arrays

~~~http
POST /api/orders/draft HTTP/1.1
Host: lab.example.test
Content-Type: application/json
Authorization: Bearer <test-token>

{
  "customer": {"addressId": "addr-lab-1"},
  "items": [
    {"sku": "book-lab", "quantity": 1}
  ],
  "comment": "For training",
  "clientMetadata": {"channel": "web"}
}
~~~

The inventory should use **explicit field paths**:

~~~text
customer.addressId
items[].sku
items[].quantity
comment
clientMetadata.channel
~~~

Record **required/optional**, nullable, enums, length limits, min/max, empty arrays, nested objects, and the distinction between an **omitted field** and a **null field**. Schema validity does not imply permission to reference someone else's **addressId**.

### 9.2. JSON Should Not Bind Unchecked Domain Objects

A DTO containing fields like **price, ownerId, isAdmin, approved** may be auto-bound from requests if configuration permits. This is a surface to inspect for **mass assignment/overposting**. Do not conclude a bug just because a field exists on an entity: inspect DTOs/mappers, validation, field allowlists, and service logic deciding which fields clients may write.

Example of explicit contract design:

~~~java
public record UpdateProfileRequest(
    String displayName,
    String locale
) {}
~~~

This DTO does not accept **role** or **ownerId**. The service must still verify which profile the user is permitted to edit, not rely solely on the field list.

### 9.3. Form URL-Encoded and Multipart

~~~http
POST /api/preferences HTTP/1.1
Host: lab.example.test
Content-Type: application/x-www-form-urlencoded

theme=dark&locale=vi
~~~

**multipart/form-data** can carry both text fields and file parts. For file uploads, the inventory should record:

- Part names, file types, sizes, and counts.
- Is the client-sent **filename** used to construct file paths?
- Is the client-declared MIME type verified by file content and policy?
- Is the file treated purely as data or passed to external parsers/antivirus/previewers?
- Where is the file stored, and what access controls and size limits apply?

Never upload potentially harmful files outside a lab. In practice, use **harmless canary text files** and simulated backends rather than attempting disk-exhaustion or destructive file techniques.

### 9.4. Other Body Formats

| Content-Type / Body Format | Potential Inputs | Key Concerns |
| --- | --- | --- |
| application/json | Objects, arrays, scalars, nested fields | Schema, null handling, duplicate key semantics, mass assignment |
| application/x-www-form-urlencoded | Key/value pairs | Encoding and repeated parameters |
| multipart/form-data | Form fields + file parts | Filename, type, size, storage, parsers |
| text/plain | Free-form text | Length, internal parsers, encoding |
| application/xml | XML elements/attributes | Parser, entity policy, schema, namespaces |
| application/octet-stream | Binary payload | Parser, expected format, resource limits |
| application/graphql or JSON containing GraphQL query | Operation, variables, extensions | Operations and fields actually executed |

Do not label an endpoint "JSON-only" simply because the UI sends JSON once. Verify **supported Content-Types and route parser behavior** via API contracts, source code, and safe checks; unsupported types may be rejected with 415, 400, or another error mechanism.

## 10. HTTP Methods, Routing, and Content Negotiation

One route name can accept multiple methods:

| Method | Common Purpose | Discovery Notes |
| --- | --- | --- |
| GET / HEAD | Read metadata/resource | HEAD typically has no response body; GET can still cause side effects if app violates semantics |
| POST | Create data or execute an action | May be used for search, GraphQL queries, or dangerous mutations |
| PUT | Replace resource state | Can overwrite; avoid testing on real data |
| PATCH | Partial update | Requires inventorying writable fields |
| DELETE | Delete resource | Exclude from read-only scans; use lab fixtures only |
| OPTIONS | Method/CORS info in some flows | Allow header does not guarantee each method is implemented or accessible |

**HTTP idempotency does not mean harmless.** An idempotent DELETE can still delete data on the first call. **POST /graphql** may only read data, yet can also carry state-changing mutations; classify **business logic and operations** accordingly.

When an API serves multiple formats based on **Accept** or **Content-Type**, the same parameter may enter different parsers or output encoders. The inventory must bind **media types** to operations rather than recording only field names.

## 11. OpenAPI: Reading Parameter Specifications in the Right Places

Hypothetical contract example:

~~~yaml
openapi: 3.0.3
info:
  title: Lab Catalog API
  version: 1.0.0
paths:
  /api/products/{productId}:
    get:
      parameters:
        - name: productId
          in: path
          required: true
          schema: { type: string }
        - name: include
          in: query
          required: false
          schema: { type: string, enum: [summary, details] }
        - name: X-Lab-Trace
          in: header
          required: false
          schema: { type: string }
      responses:
        '200':
          description: Product found
        '404':
          description: Not found
~~~

In OpenAPI, **parameters** can be declared at the path-item or operation level, with **in: path/query/header/cookie** per spec version capabilities. **requestBody** is a separate structure; a JSON body may contain dozens of fields not listed as top-level parameter entries.

When reading a contract:

1. Record **method + path template** and media types.
2. Read parameter name, **in**, required, schema, and style/explode if used.
3. Expand **requestBody.content[media-type].schema** to map nested field paths.
4. Inspect **securitySchemes** and operation security requirements; bearer tokens are usually auth mechanisms, not business parameters.
5. Flag definitions using **$ref**, schema inheritance, or unions that require spec-compliant resolution.
6. Compare contracts against **code and real traffic**; a field in the spec does not prove runtime support or authorization.

Never upload internal API contracts or authentication data to public tools merely for parsing convenience.

## 12. GraphQL, WebSocket, and gRPC: Extending the Input Map

For non-REST protocols, categorizing path/query/header/cookie/body remains useful at the transport layer, yet **business parameters** usually reside inside operations/messages.

### 12.1. GraphQL

~~~http
POST /graphql HTTP/1.1
Host: lab.example.test
Content-Type: application/json
Authorization: Bearer <test-token>

{
  "operationName": "FindOrder",
  "query": "query FindOrder($id: ID!) { order(id: $id) { id status } }",
  "variables": {"id": "o-lab-1"}
}
~~~

If you only store the endpoint **POST /graphql**, you miss:

- **operationName**, query document, and **variables.id**.
- Fields/arguments: **order(id: ...)**; nested fields have their own resolvers.
- **Query** vs. **mutation**, and the behavior of each resolver.
- Batching, aliases, persisted queries, or extensions if supported by runtime.
- Field-level and object-level permissions, not just access to the `/graphql` URL.

A **variables.id** field typed as **ID!** may be syntactically valid while the user lacks permission to view that object. BOLA still must be tested at resolvers/services.

### 12.2. WebSocket

~~~text
Handshake: GET /ws/events
Header: Origin, Cookie/Authorization (per client and configuration)

Message:
{"type":"orders.subscribe","orderId":"o-lab-1"}
~~~

After the handshake, **inputs continue through message types, payloads, channels, and state machines**. ZAP HTTP history can see the handshake yet does not guarantee discovering all message types or authorization checks on subscribe/reconnect. The inventory must capture:

- Message types, fields, and permitted sender roles.
- Channels/subscriptions and per-object permissions.
- When authentication runs: handshake, per message, or on subscribe.
- Size and rate limits.
- Whether messages mutate state or emit unintended events.

### 12.3. gRPC

~~~proto
syntax = "proto3";

service OrderService {
  rpc GetOrder(GetOrderRequest) returns (GetOrderResponse);
}

message GetOrderRequest {
  string order_id = 1;
  bool include_details = 2;
}

message GetOrderResponse {
  string order_id = 1;
  string status = 2;
}
~~~

Critical inputs are **service/method**, **protobuf fields**, and **metadata**; streaming RPCs also send multiple messages over time. HTTP-centric scanners do not automatically parse all Protobuf bodies and grpc-status codes. When practicing, use **authorized protos/schemas** and protocol-appropriate test tools in a lab, recording methods, stream types, metadata, and security preconditions.

## 13. OWASP ZAP: Collecting Parameters Within Approved Scope

### 13.1. Preparation

1. Confirm lab/staging address, scope, and authorization evidence.
2. Configure **Context/Scope** with appropriate hosts/paths; exclude impactful operations from automated execution.
3. Create test accounts for roles, configure session/auth if needed, and ensure the scanner detects when logged out.
4. Use a browser or API client routed through ZAP proxy to send **a few known-safe requests**.
5. In **HTTP history**, verify method, URL, query, headers, cookies, body, and response match expectations.

### 13.2. When to Use Each Mechanism

| Feature / Collection Method | Benefit | Limitation |
| --- | --- | --- |
| **Manual explore via proxy** | Precisely observes user-executed flows | Covers only interacted screens/roles |
| **HTTP history and Sites tree** | Views observed URLs, methods, requests/responses | One tree node does not reflect all payload variants |
| **OpenAPI import** (if add-on/version supports) | Builds operation list from contract | Schema may be incomplete or differ from runtime |
| **Traditional Spider** | Finds links/paths from HTML | Sends requests; unaware of all API endpoints |
| **AJAX Spider** | Discovers dynamic UI via automated browser | Can trigger interactions/state; not for uncontrolled scanning |
| **Passive scan** | Evaluates captured traffic | Does not prove a parameter is vulnerable |
| **Active scan** | Sends mutated requests to find flaws | Requires authorization, scope, and isolation; risks mutating state |

**ZAP does not replace an API inventory or source review.** In particular, fields appearing only in role-specific JSON bodies, UI-hidden parameters, or WebSocket/gRPC messages may never show up in a crawl.

### 13.3. Workflow for Reading a Request in the Proxy

Suppose history records:

~~~http
GET /api/products?sort=name&size=10 HTTP/1.1
Host: lab.example.test
Accept: application/json
Cookie: session=<redacted>
~~~

Record:

- **Operation:** GET /api/products, HTTP/JSON.
- **Query observed:** sort, size.
- **Headers observed:** Accept; cookie session (record name only, not value).
- **Role:** logged-in test account.
- **Not yet observed:** other optional queries in spec, body (none), auth headers sent by other SDKs.
- **Next safe action:** compare OpenAPI and handler, test reading synthetic data with other valid values if authorized.

Do not use this observation to write "all catalog parameters tested". It proves **only one request variant was observed**.

## 14. Cross-Checking SAST and DAST to Find Gaps

In code, frameworks often expose multiple input-binding points:

~~~java
@GetMapping("/api/products/{id}")
public ProductView getProduct(
        @PathVariable String id,
        @RequestParam(defaultValue = "summary") String view,
        @RequestHeader(value = "X-Lab-Trace", required = false) String trace) {
    return productService.find(id, view, trace);
}
~~~

~~~python
from flask import request

product_id = request.view_args.get("id")
sort = request.args.get("sort", "name")
token = request.headers.get("Authorization")
locale = request.cookies.get("locale")
body = request.get_json(silent=True) or {}
~~~

These examples show many **API inputs** do not appear simultaneously in ZAP history. Source-code analysis can add **mapping annotations, DTO fields, handlers, middleware, and custom wrappers** to the inventory.

| Question | How Does DAST/ZAP Help? | How Does SAST/Semgrep/CodeQL Help? |
| --- | --- | --- |
| Does the route appear at runtime? | Observes requests/responses | Sees mappings in code, though deployment is uncertain |
| Which parameters did clients send? | Evidence from real traffic | Can list binders/DTOs accepted by code |
| Where does the data go? | Inferred from behavior; lacks full internal logic | Traces inputs to SQL/HTML/file/HTTP sinks per model |
| Are auth/permission checks present? | Tested with roles/fixtures | Finds annotations, middleware, policies, guards, or absences |
| Are there untested parameters? | Traffic/role gaps | Cross-checks handlers/DTOs/source and contracts |
| Does the parameter definitely cause a flaw? | Needs controlled test and impact | Needs trace inspection, runtime reachability, and sanitizers |

**Semgrep and CodeQL do not automatically replace discovery:** rules can miss custom frameworks, reflection, deserialization, or wrapper layers. Conversely, ZAP seeing a field in a response does not prove a dangerous processing path. The two sources complement each other and both must document limitations.

### 14.1. Sample Reconciliation of a Sensitive Field

~~~text
Source contract: PATCH /api/users/{id} accepts displayName, locale
Observed traffic: displayName only
Source review: controller DTO also maps locale
Unknown: hidden field adminFlag in internal entity is externally bindable?
Action: review DTO/mapper and create a safe negative test in lab
Conclusion: locale is in scope; adminFlag is unverified, not confirmed vulnerable
~~~

Especially with **mass assignment**, never try updating permissions on production accounts merely because a field name appears in code. In a lab, use synthetic objects and unprivileged accounts to verify the server rejects sensitive fields.

## 15. Parameter and Execution-Condition Matrix

A parameter does not exist independently of **role, tenant, content type, and session state**.

### 15.1. Basic Inventory Matrix

| Operation | Location | Parameter | Role | Evidence Source | Status |
| --- | --- | --- | --- | --- | --- |
| GET /products/{id} | Path | id | Guest | OpenAPI + traffic | Observed |
| GET /products/{id} | Query | include | Guest | OpenAPI | Documented, unobserved |
| GET /products/{id} | Header | X-Lab-Trace | Guest | Controller | Source-only, unobserved |
| GET /me | Cookie | session | User | Proxy history | Observed, secret redacted |
| PATCH /me | JSON body | displayName | User | Traffic + DTO | Observed |
| PATCH /me | JSON body | locale | User | DTO | Not yet exercised |
| POST /payments/capture | JSON body | amount | Sandbox operator | API contract | **Excluded from read-only scan** |

Add **owner, environment, timestamp, commit, test case, risk, and exclusion reason** in real implementations.

### 15.2. Inventory Statuses That Should Not Be Merged

| Status | Meaning |
| --- | --- |
| **Documented** | Parameter name exists in contract |
| **Source-observed** | Seen in handler/binder or code reading input |
| **Traffic-observed** | Seen in captured requests |
| **Verified supported** | Verified runtime accepts/interprets under test conditions |
| **Rejected by design** | Input disallowed per contract |
| **Excluded intentionally** | Untested due to side effects or out-of-scope |
| **Untested** | Insufficient permissions, data, or test conditions |
| **Scan failure** | Scanner/test failed to complete due to technical error |

**Excluded** is not **passed**; **documented** is not **implemented**; **traffic-observed** is not **tested for vulnerabilities**.

## 16. Measuring Coverage Meaningfully

Avoid an ill-defined "100% coverage" percentage. For parameter surfaces, multiple denominators apply:

1. **Endpoint coverage:** operations with traffic or test evidence / total known operations.
2. **Parameter inventory coverage:** parameters with clear name/location/schema/owner / total parameters known across sources.
3. **Parameter exercise coverage:** parameters tested appropriately / parameters within authorized test scope.
4. **Role coverage:** tested **operation × role/tenant** combinations / threat-model-prioritized combinations.
5. **Media type coverage:** whether supported JSON/form/multipart and other representations were observed/tested.
6. **Security behavior coverage:** validation, authorization, input handling, and side-effect checks for high-risk fields.

Illustrative metrics (not real repository figures):

~~~text
Inventory: 40 operations / 95 parameters
Allowed for non-destructive DAST: 25 operations / 60 parameters
Traffic-observed: 22 operations / 41 parameters
Verified through safe tests: 18 operations / 32 parameters
Excluded with reason: 15 operations / 35 parameters
Untested allowed parameters: 28
~~~

**The "untested allowed parameters" count must be tracked**, not erased from dashboards simply because the scanner raised no alerts. If an operation's body has 20 fields and one request sends only 2 fields, that traffic does not prove sufficient schema coverage.

## 17. Prioritizing Parameters by Risk

| Priority Signal | Example | Why Inspect |
| --- | --- | --- |
| **Resource identifiers** | userId, orderId, tenantId | BOLA/IDOR or cross-tenant access |
| **URLs/hosts/paths** | callbackUrl, imageUrl, filePath | SSRF, path traversal, and out-of-scope resource access |
| **Query clauses** | sort, filter, search, fields | SQL injection, data exposure, query cost |
| **Privilege/state fields** | role, approved, ownerId, isAdmin | Mass assignment, business logic bypass |
| **Currency and transactions** | amount, currency, refundReason | Asset modification; requires sandbox and strict policy |
| **Identity/gateway headers** | Host, Forwarded, X-Tenant-Id | Trust boundaries between client/proxy/backend |
| **Sessions/cookies** | session, csrfToken | Authentication/session handling |
| **File uploads** | filename, MIME, content | Parsers, storage, sizes, file permissions |
| **Paging and batching** | limit, pageSize, count | Resource abuse, abnormal load |
| **Behavior flags** | notify, sendEmail, dryRun | May trigger side effects when scanner probes |

**High priority does not mean permission to send test requests.** For payment or deletion endpoints, SAST/source review and integration tests with fake dependencies are usually safer than an automated DAST crawler.

## 18. Repeatable Workflow in CI/CD

~~~mermaid
flowchart TD
    A["API or controller change"] --> B["Reconcile contract, DTOs, routes"]
    B --> C["Update inventory and risk classification"]
    C --> D{"Are scope and test fixtures safe?"}
    D -->|No| E["Block impactful tests, route to owner review"]
    D -->|Yes| F["Capture traffic/tests from isolated staging"]
    F --> G["Compare coverage against inventory"]
    G --> H["Targeted Semgrep/CodeQL + DAST"]
    H --> I["Triage findings and coverage gaps"]
    I --> J["Reporting, regression, and release gate"]
~~~

In the pipeline:

- **API contract check:** when adding operations/fields, verify owner, permissions, data, and side effects are documented.
- **Static analysis:** Semgrep/CodeQL inspect corresponding source code; do not use finding count as the sole coverage metric.
- **Authorized DAST discovery:** import API contracts if supported, run read-only smoke tests with fixtures and proxy history.
- **Dedicated security tests:** for authorization, use user/tenant A/B and synthetic objects; for side-effect inputs, use fakes/sandboxes.
- **Coverage gate:** fail to pass if critical new modules/operations are unclassified or mandatory tests failed to run.
- **Failure gate:** distinguish **scanner error, auth failure, timeout, out-of-scope, and zero findings**.
- **Artifacts:** retain secret-redacted reports and build/scanner/ruleset versions; enforce access control and retention.

Logical policy example (for reading, **not a ZAP or CI engine config usable directly**):

~~~yaml
target_environment: isolated-lab
authorized_scope:
  hosts: [lab.example.test]
  operations:
    - GET /api/products
    - GET /api/products/{id}
    - GET /api/users/me
disallowed_for_crawler:
  - DELETE /api/orders/{id}
  - POST /api/payments/capture
  - POST /api/mail/send
authentication:
  accounts: [lab-user-a, lab-user-b]
  secrets_in_artifacts: false
checks:
  - compare_contract_to_observed_inputs
  - record_untested_and_excluded
  - fail_if_required_scan_incomplete
network:
  external_egress: deny_by_default
~~~

A written policy is only helpful when actually **enforced** in the scanner, gateway/test harness, and infrastructure. If code changes without updating the endpoint map, the system may report "high coverage" over an outdated inventory.

## 19. Hands-On Exercise on a Lab API

Suppose a lab application has these operations:

~~~text
GET   /api/products/{productId}
GET   /api/products?category=&sort=&size=
GET   /api/orders/{orderId}
PATCH /api/profile
POST  /api/attachments
POST  /api/receipts/send
~~~

In the lab, the team has two accounts **user A** and **user B**, synthetic product/order fixtures, and a mail sink. Initially only **GET requests verified to have no side effects** are permitted for discovery; PATCH and POST requests must undergo impact review and dedicated tests.

### Step 1 — Draft the Inventory Hypothesis

Record at least:

- **productId**, **orderId** in path, tied to permission relationships.
- **category**, **sort**, **size** in query, with types/ranges and defaults.
- **Authorization/Cookie** per lab auth mechanism; record names and roles, not values.
- **Profile body** from OpenAPI/code DTO, including nested fields if any.
- **Attachment body** with filename, Content-Type, size, and text parts if any.
- **Receipt/send** in the side-effect group, **excluded from automated crawlers**.

### Step 2 — Observe Safely via Client/Proxy

In a running, authorized local lab, send a read request:

~~~bash
curl --request GET \
  --url "http://127.0.0.1:8000/api/products?category=books&sort=name&size=10" \
  --header "Accept: application/json"
~~~

This is a **curl example for a team-controlled server on localhost**. Run only against real lab endpoints; never substitute unauthorized external URLs. If the backend requires authentication, use secure test-token storage and never put tokens into public commands/reports.

### Step 3 — Cross-Check Other Interfaces

Locate parameters uncalled by the UI yet appearing in OpenAPI/controllers, such as **include=details**, **If-Match**, or **profile.locale**. Mark them **documented/source-observed** rather than executed. Verify user A/B authorization using **synthetic orderIds**, never enumerating real customer IDs.

### Step 4 — Prioritize Risks

Rank priorities:

- **orderId**: test BOLA with user A/B and fixtures.
- **sort**: check allowed column list, whether code uses placeholders/allowlists or SQL concatenation.
- **attachment.filename**: inspect file storage and path handling; test with a text canary.
- **receipt/send**: test only with a fake/mail sink and separate approval.

### Step 5 — Coverage Conclusions and Handoff

Sample result table:

| Item | Evidence | Accurate Conclusion |
| --- | --- | --- |
| GET /products: category | OpenAPI + lab GET request | Input and response observed |
| GET /products: sort | Controller + traffic | In scope; must inspect repository usage |
| GET /orders/{orderId} | API contract, user A/B fixtures | Authorization test planned; confirmed only with real results |
| PATCH /profile body | DTO in source | Schema identified, not yet auto-fuzzed |
| POST /attachments | Multipart spec | Surface identified, needs isolated test |
| POST /receipts/send | Mail-sending flow | Excluded from crawler, separate fake scenario |

**Deliverable:** an inventory containing **operation, method, parameter names and locations, schema, role, source evidence, status, impact, owner, and next test**. Explicitly report unexecuted parameters instead of merely submitting a ZAP Sites tree screenshot.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "ZAP found the URL, so all its parameters were tested." | One URL can have multiple methods, body variants, cookies, headers, and unseen internal operations. |
| "GET is always safe to spider." | An app may implement GET with side effects; classify behavior first. |
| "A field in OpenAPI means the backend supports it identically." | Contracts can be outdated; compare against source and runtime traffic. |
| "Seeing X-Forwarded-For means its value is always trusted." | Headers are only trustworthy when handled through an explicit trusted-proxy config. |
| "If a UUID is valid, the user is authorized for that object." | Format validation does not replace object authorization. |
| "Secure/HttpOnly/SameSite cookie flags solve all CSRF/XSS." | Each flag has a specific scope; evaluate context and additional controls. |
| "Seeing a debug parameter guarantees a bug." | It is a signal to verify whether it is processed, authorized, and deployed. |
| "Zero scan alerts means full input coverage." | Accounts, paths, schemas, files, rules, or scanner execution may be missing. |
| "SAST showing input reaching a sink proves exploitability." | Traces require verifying sanitizers, reachability, and runtime behavior. |

## 21. Self-Assessment Questions

**Question 1.** Why should **GET** and **PATCH** on the same path **/orders/{id}** be recorded as two separate operations?

**Question 2.** When seeing **tag=blue&tag=sale**, can you conclude the backend uses a two-element array?

**Question 3.** Why can a client-sent **X-Tenant-Id** header never be assumed to grant access to that tenant?

**Question 4.** OpenAPI lists a JSON body with **user.name** and **user.role**, while the UI sends only **user.name**. What statuses are appropriate to record?

**Question 5.** Why must a **session** cookie be included in the inventory even without recording its value?

**Question 6.** GraphQL has a single `/graphql` URL with many operations and arguments. Why is URL-only inventorying insufficient?

**Question 7.** In ZAP, passive scan reports no findings on `/pay`. Can you conclude payment security was tested?

**Question 8.** The scanner fails to log in and misses admin endpoints. What should the coverage report state?

**Question 9.** A DTO contains an `ownerId` field, yet the business API forbids changing ownership. Does the field's presence in code prove mass assignment?

**Question 10.** After adding a new field to `requestBody`, what conditions must be verified before CI considers coverage met?

### Suggested Answers

1. Method changes behavior, schemas, permissions, and impact; GET reads while PATCH can modify data.
2. No. Parsers/frameworks may take first/last, a list, or reject duplicates; read the contract and verify in a lab.
3. Client headers can be spoofed; the server must bind the tenant to the principal and authorization policy.
4. **user.name** can be marked traffic-observed; **user.role** is documented/source-observed but unverified for runtime handling or write permission.
5. Cookie names and attributes belong to the session/auth surface; values are typically sensitive credentials requiring redaction.
6. Queries/mutations, variables, resolvers, and field/object permissions represent distinct business surfaces behind a single URL.
7. No. Empty passive alerts do not test business behavior thoroughly; payments require dedicated sandbox/fake scenarios.
8. Record **authentication failure / untested role / coverage gap** or appropriate scan failure; never mark secure.
9. No. Inspect DTO binding, mappers, guards, and actual behavior using synthetic accounts/data.
10. Update the inventory, classify impact, assign owner/scope, add tests or exclusion reasons, and verify the job actually runs.

**Key Takeaway:** parameter surface discovery follows the chain **operation → input location → schema → roles/trust boundaries → contract/code/traffic evidence → safe tests → coverage**. Combine **OpenAPI, source code, ZAP HTTP history, and Semgrep/CodeQL results**, always distinguishing **parameter discovered**, **parameter exercised**, and **security flaw verified**. In CI/CD, untested surface must be documented explicitly rather than turned into a pass merely because no alerts fired.
