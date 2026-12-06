# OPTIONS and Describing Endpoint Communication Capabilities

> **Chapter:** HTTP Method Semantics and Resource Operations  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

When integrating with an API, a caller needs to know **what types of interactions an endpoint supports**: can a resource be read, partially updated, deleted, or only queried? When a web application calls an API on a different domain, the browser may also have to ask beforehand whether the actual request with a given method and headers will be accepted under the **CORS policy**. Both scenarios can involve the HTTP `OPTIONS` method, yet **they are not the same contract**.

In the `INTEGRATION_API_FUNDAMENTALS` module, an API is a **communication contract between systems**. Understanding `OPTIONS` must connect to HTTP semantics, resources, request–response, data schemas, errors, access permissions, reliability, performance, and compatibility. Merely knowing an endpoint returns a list of methods is not enough to conclude which operation is actually permitted or will succeed.

After this lesson, you will be able to:

1. Explain `OPTIONS` per HTTP semantics: querying **communication options** for a target resource or server, without executing business operations itself.
2. Distinguish `OPTIONS`, the `Allow` header, `405 Method Not Allowed` responses, and detailed contract documentation like OpenAPI.
3. Recognize **CORS preflight** sent by browsers, and read `Origin`, `Access-Control-Request-*`, and `Access-Control-Allow-*` headers.
4. Distinguish **methods supported by an endpoint**, **origins/methods/headers allowed by browsers**, and **business permissions of a user**.
5. Design sensible OPTIONS responses at API gateways and services, including errors, preflight caching, security, and compatibility.
6. Write tests and acceptance criteria for standard OPTIONS, CORS, and actual operation scenarios.

## 1. What Kind of Question Does OPTIONS Answer?

According to HTTP semantics, `OPTIONS` is a method **requesting information about the communication options** available for the target resource, at the origin server or an intermediary when appropriate. Simply put, the caller asks:

> "In what ways can I communicate with this target, and is there supporting information I need to know before proceeding?"

Example with an order resource:

```http
OPTIONS /v1/orders/ord_8245 HTTP/1.1
Host: api.example.test
```

A server **may** respond:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json
```

In this illustrative approach:

- `Allow` lists the HTTP methods currently advertised as supported for the target resource.
- `Accept-Patch` indicates one or more PATCH document media types accepted by the resource, **if** the API implements and publishes this header.
- `204 No Content` indicates no response body; not every OPTIONS must use `204`.

Important: this response **does not** confirm the order exists within a specific user's permission scope, nor does it guarantee that a `PATCH` will succeed. An update can still be rejected due to insufficient permissions, invalid data, version conflict, or an order state that forbids editing.

### 1.1. OPTIONS is a safe and idempotent method

In HTTP semantics, `OPTIONS` is a **safe** method: the intent requested by the client is to discover communication information, not modify the resource's business state. It is also **idempotent** by method semantics. The server may still write logs, metrics, or enforce protective policies; those side effects do not turn OPTIONS into a business update command.

Do not let `OPTIONS /v1/orders/ord_8245` modify order status, create resources, or charge money. If an endpoint uses OPTIONS to perform a business operation, the design violates HTTP semantics and can cause bugs when proxies, browsers, or testing tools send OPTIONS.

### 1.2. OPTIONS is not an "API to fetch the full schema"

`OPTIONS` is not required to return:
- Every JSON field of requests/responses.
- Validation rules for each attribute.
- Business error codes and retry instructions.
- OAuth/token scopes and role-based permissions.
- SLAs, latencies, event versions, or idempotency limits.

The server can provide metadata or links to additional documentation, yet **there is no single universal OPTIONS body format required of every API**. OpenAPI specifications, contract docs, and consumer–provider testing remain essential.

## 2. Placing OPTIONS Alongside Other HTTP Methods

The table below shows where `OPTIONS` fits in a resource-oriented API:

| Method | Typical Intent | Safe per HTTP? | Idempotent per HTTP? | Example |
| --- | --- | --- | --- | --- |
| `GET` | Retrieve a representation of the resource. | Yes | Yes | `GET /v1/orders/ord_8245` |
| `HEAD` | Retrieve metadata corresponding to GET, without returning representation body content. | Yes | Yes | `HEAD /v1/orders/ord_8245` |
| `POST` | Request processing of representation per endpoint semantics, often creating/executing an action. | No | Not by default | `POST /v1/orders` |
| `PUT` | Create/replace the state of the target resource with the submitted representation. | No | Yes | `PUT /v1/preferences/usr_1` |
| `PATCH` | Request applying a set of changes to a resource. | No | Not by default; can be designed idempotent | `PATCH /v1/orders/ord_8245` |
| `DELETE` | Request removal of the current association to a resource per endpoint semantics. | No | Yes | `DELETE /v1/sessions/ses_9` |
| **`OPTIONS`** | Query communication options. | **Yes** | **Yes** | `OPTIONS /v1/orders/ord_8245` |

**Idempotency** refers to the intended effect of multiple identical requests on server state, **not** meaning every response is identical, no logs are written, or the client may retry infinitely. For instance, `DELETE` can return a different status on a subsequent call while remaining idempotent per HTTP semantics. `PATCH` can be designed to be safe on retry using version preconditions or idempotent content, though that is a specific commitment, not inherent in the method name.

OPTIONS helps discover part of the **HTTP interface**; it does not replace understanding the full contracts of `GET`, `POST`, or `PATCH`.

## 3. The Allow Header Describes Resource Capabilities

`Allow` contains the set of HTTP methods currently supported by the target resource in the response context. Two cases to understand:

1. A server **can** return `Allow` in an OPTIONS response to describe supported methods.
2. When returning **`405 Method Not Allowed`**, a server **must** send an `Allow` header listing the methods currently supported by the target resource.

Example of a client calling an unsupported method:

```http
DELETE /v1/orders/ord_8245 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, OPTIONS
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/method-not-allowed",
  "title": "HTTP method is not supported for this resource",
  "status": 405,
  "code": "METHOD_NOT_SUPPORTED"
}
```

`405` means **the method is recognized yet not supported by the target resource**. It differs from:

| Scenario | Interpretation | Usually Appropriate HTTP Code |
| --- | --- | --- |
| Method is supported but client lacks valid identity. | Authentication error. | `401 Unauthorized` per applicable auth scheme. |
| Method is supported but this identity lacks permission to use it. | Authorization error. | `403 Forbidden`; sometimes `404` to hide resource. |
| Resource not found or needs to be hidden. | Resource not found per policy. | `404 Not Found`. |
| Method is recognized by server yet disallowed on that resource. | Method not supported for target. | **`405 Method Not Allowed` with `Allow`**. |
| Server does not recognize or support functionality needed for the method. | Method not implemented. | Possibly `501 Not Implemented`. |
| Method is supported and permitted yet business preconditions are unmet. | Rule/state error. | `409 Conflict`, `422 Unprocessable Content`, or contract choice. |

**Do not use `405` instead of `403`** just because the caller lacks sufficient permissions. `Allow` speaks to the set of currently supported methods, not a license for the caller to execute all of them.

### 3.1. Supported methods can depend on the resource

`OPTIONS /v1/orders` can describe a different method set than `OPTIONS /v1/orders/ord_8245`. For instance, the collection allows `GET` and `POST`; an item allows `GET`, `HEAD`, and `PATCH`.

A resource in `FINALIZED` state may no longer be editable. An API has two design choices:

- Continue treating `PATCH` as a supported method for this resource type, returning business error `409` when the specific state forbids it.
- Actively adjust the currently supported methods for the resource based on state and return the corresponding `Allow`, if the API contract specifies doing so.

Both require clear documentation and avoiding inconsistent responses. **The presence of PATCH in Allow does not guarantee every PATCH will succeed.**

### 3.2. When GET is supported, HEAD should be considered

HTTP defines `HEAD` as having the same semantics as `GET` except the server does not send response content. A server supporting GET should support HEAD per standard semantics when appropriate. If a router/framework automatically provides HEAD for GET, verify that `Allow` and method configuration match actual behavior. Do not advertise HEAD just for show if HEAD requests return inconsistent errors.

## 4. Standard OPTIONS and CORS Preflight Are Two Different Mechanisms

This is the easiest point to confuse. **CORS (Cross-Origin Resource Sharing)** is a browser-enforced mechanism controlling whether JavaScript from one origin can read/send cross-origin requests under a policy published by the server. **Preflight** is a special OPTIONS call that a browser may automatically send before certain cross-origin requests.

Although both are HTTP OPTIONS, they ask different questions:

| Case | Question | Key Signals | Who Uses the Result |
| --- | --- | --- | --- |
| **Standard OPTIONS** | What communication options does the endpoint offer? | `Allow`, possibly with other metadata. | HTTP client, integration tool, or designer. |
| **CORS preflight** | Is this origin allowed by the browser to send the actual request with the intended method/headers? | `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`; response `Access-Control-Allow-*`. | **The browser** before sending the actual request. |

**Do not equate `Allow` with `Access-Control-Allow-Methods`.** They are two different headers in purpose and semantics.

### 4.1. What constitutes an "Origin"?

A web origin is defined by **scheme, host, and port**. For example:

- `https://admin.example.test` and `https://api.example.test` are **different origins** because the host differs.
- `https://app.example.test` and `http://app.example.test` are **different origins** because the scheme differs.
- `https://app.example.test` and `https://app.example.test:8443` are **different origins** because the port differs.

A backend client calling an HTTP API server-to-server **is not governed by browser CORS mechanisms**. The backend must still obey authentication, authorization, rate limits, and the API contract.

### 4.2. Not every cross-origin request triggers a preflight

Browsers only send preflight when checks are required under CORS rules. Factors that commonly trigger a preflight include:

- Using methods such as `PUT`, `PATCH`, or `DELETE`.
- Sending request headers outside the CORS-safelisted group, such as `Authorization` or custom headers.
- Sending `POST` with `Content-Type: application/json`, which is not among the safelisted Content-Types for simple CORS requests.

Some `GET`/`HEAD`/`POST` requests with allowed headers and Content-Types can be sent **without a preflight**. Even then, the response still needs proper CORS headers for cross-origin JavaScript to read it. Do not deduce "no OPTIONS seen means CORS does not apply."

**Security note:** For a non-preflighted request, the server may have already executed side effects before the browser blocks JavaScript from reading the response due to missing CORS headers. CORS cannot substitute for CSRF defenses, authentication, or authorization.

## 5. A CORS Preflight Exchange End to End

Suppose the admin UI runs at `https://admin.example.test`, and the API at `https://api.example.test`. The UI wants to partially update an order using `PATCH`, carrying an access token and an `If-Match` precondition header.

The browser may automatically send a preflight:

```http
OPTIONS /v1/orders/ord_8245 HTTP/1.1
Host: api.example.test
Origin: https://admin.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, if-match
```

A successful response under an illustrative configuration:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://admin.example.test
Access-Control-Allow-Methods: GET, HEAD, PATCH
Access-Control-Allow-Headers: authorization, content-type, if-match
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Explanation:

- `Origin` identifies the origin from which the browser wants to make the cross-origin request.
- `Access-Control-Request-Method: PATCH` is **the method of the upcoming actual request**, not the preflight's method (preflight remains OPTIONS).
- `Access-Control-Request-Headers` lists the non-safelisted headers the actual request intends to send.
- `Access-Control-Allow-Origin` determines which specific origin is permitted per the CORS policy.
- `Access-Control-Allow-Methods` must permit the actual method `PATCH` for the browser to proceed.
- `Access-Control-Allow-Headers` must permit the headers the actual request needs to send.
- `Access-Control-Max-Age` lets the browser cache the preflight result subject to its own caps; it does not cache the resource's representation.
- `Vary` is useful metadata when the response differs by requested origin, method, and headers; consider it alongside intermediary caching policies.

**The example only permits the allowed origin and methods; it is not an open configuration for every website.** If the actual request uses cookies or credentials in a credentialed mode that the browser must allow, the relevant responses must also satisfy CORS credential rules, such as `Access-Control-Allow-Credentials: true` when appropriate, and **must not use `Access-Control-Allow-Origin: *`** when credentials are required.

### 5.1. Once preflight is accepted, the actual request is sent

After the browser accepts preflight, the actual request must still pass security and business rules:

```http
PATCH /v1/orders/ord_8245 HTTP/1.1
Host: api.example.test
Origin: https://admin.example.test
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-repr-v12"

{
  "deliveryNote": "Deliver at reception desk"
}
```

In this example, if the actual request sends `Content-Type: application/merge-patch+json`, the preflight policy must permit the `content-type` header; the media type value is handled by the API per the PATCH contract, **not** semantically checked by CORS.

Example actual response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://admin.example.test
Access-Control-Expose-Headers: ETag, X-Request-Id
ETag: "order-repr-v13"
X-Request-Id: req-8245-02

{
  "orderId": "ord_8245",
  "deliveryNote": "Deliver at reception desk",
  "status": "PACKED"
}
```

`Access-Control-Expose-Headers` can allow JavaScript code to read response headers outside the browser's default exposed set, such as `ETag` or `X-Request-Id`. This is **not** a header allowing clients to send request headers; that is the role of `Access-Control-Allow-Headers` during preflight.

### 5.2. Actual sequence across systems

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant UI as Browser at admin.example.test
    participant GW as API Gateway
    participant API as Order API
    User->>UI: Edit delivery note
    UI->>GW: OPTIONS + Origin + request method PATCH + headers
    GW->>GW: Check CORS policy for origin/route/method/headers
    alt Preflight permitted
        GW-->>UI: 204 + Access-Control-Allow-*
        UI->>GW: PATCH + Bearer token + JSON + If-Match
        GW->>API: Forward actual request
        API->>API: Authenticate, authorize, check version, process
        API-->>GW: 200 or business error
        GW-->>UI: Actual response + appropriate CORS headers
        UI-->>User: Display result
    else Preflight rejected by browser policy
        GW-->>UI: Response not satisfying CORS policy
        UI-->>User: Browser blocks actual request
    end
```

Preflight **does not send the order update body** and does not perform the PATCH operation. If preflight succeeds yet the access token in the actual request is expired, the API can still return `401`; if the order is already finalized, the API can still return `409`. CORS policy does not replace those checks.

## 6. Reading Each Header Correctly: Allow Differs from Access-Control-Allow-Methods

| Header | Where It Usually Appears | What It Speaks To | What It Does Not Mean |
| --- | --- | --- | --- |
| **`Allow`** | OPTIONS or `405` response | Set of HTTP methods currently supported by target resource. | Current caller has permission to use all those methods. |
| **`Access-Control-Allow-Methods`** | CORS preflight response | Set of methods the browser may use for actual cross-origin requests per CORS policy. | API supports no other methods for all clients. |
| **`Access-Control-Allow-Origin`** | CORS preflight and actual CORS responses | Which origin the browser permits to read responses/communicate per policy. | Origin is a trusted identity for resource authorization. |
| **`Access-Control-Allow-Headers`** | CORS preflight response | Request headers the browser is allowed to send in the actual request. | Which HTTP methods or business capabilities are allowed. |
| **`Access-Control-Allow-Credentials`** | CORS response when credentials are needed | Can allow the browser to use the response in credentialed CORS situations per rules. | Token/cookie is valid or authorized. |
| **`Access-Control-Expose-Headers`** | Actual CORS response | Additional response headers JavaScript can read. | Which request headers may be sent. |
| **`Access-Control-Max-Age`** | CORS preflight response | Duration browser may cache preflight result, within implementation limits. | API data is fresh or HTTP OPTIONS caches representations. |

Example of two differing yet equally valid outcomes:

- API publishes `Allow: GET, HEAD, PATCH, OPTIONS` on the order resource.
- CORS policy only allows `GET, HEAD` from a reporting origin, while allowing `PATCH` from an admin origin.

For a backend application with valid credentials, browser CORS may be irrelevant; it can still call `PATCH` per the API contract. Conversely, an origin permitted to PATCH **does not mean everyone visiting that web page is authorized to edit every order**.

### 6.1. Distinguishing CORS from authentication, authorization, and CSRF

CORS is a **browser policy** based on origin, not a mechanism proving identity or resource permissions. A non-browser program can set any `Origin` header manually; the server must never treat Origin as a credential.

An application using cookies for state-changing operations must separately assess **CSRF** risks and apply appropriate defenses (SameSite, CSRF tokens, Origin/Referer validation per design, etc.). Preflight can restrict certain scenarios yet **does not replace** these security layers.

## 7. OPTIONS Can Return 200, 204, or Additional Information

There is no rule that every OPTIONS must return `204` or always include `Allow`. This method asks for communication options; presentation depends on the server and contract.

### 7.1. Returning 204 No Content

Suitable when the server only needs to convey metadata via headers:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS
```

A `204` response **has no body**. Consumers must not run a JSON parser and treat an empty body as a data error.

### 7.2. Returning 200 OK with a published representation

An API can proactively supply JSON metadata:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Allow: GET, HEAD, PATCH, OPTIONS

{
  "resourceType": "order",
  "supportedMethods": ["GET", "HEAD", "PATCH", "OPTIONS"],
  "documentation": "/docs/orders"
}
```

This is solely an **application-designed format**, not a standard OPTIONS schema understood by all HTTP clients. If consumers are expected to consume it automatically, the provider must version and document the metadata schema.

### 7.3. Describing detailed capabilities with other documentation

When wanting to state complete request schemas, response schemas, errors, and security, usually use:

- **OpenAPI** for HTTP operations, paths, parameters, request bodies, responses, and security schemes.
- Request–response examples covering both success and failure scenarios.
- Rules for pagination, idempotency, rate limits, ETag/conditional requests, deadlines, and versioning.
- Business lifecycle descriptions: which states permit PATCH, which situations return 409, and per-role permissions.

A `Link` header or discovery documentation path can be added if the API supports it, yet **OPTIONS does not standardize the entire business contract on its own**.

## 8. OPTIONS * and Server-Level Options

In HTTP/1.1, an asterisk request-target can be used with OPTIONS:

```http
OPTIONS * HTTP/1.1
Host: api.example.test
```

The goal is asking about **capabilities of the server in general**, not the exact capabilities of `/v1/orders/ord_8245`. Therefore:

- `OPTIONS *` is **not** equivalent to `OPTIONS /`.
- `OPTIONS *` **does not** prove a specific URI supports `PATCH`.
- CORS preflight normally targets **the actual request path**, not the asterisk.
- In other HTTP versions, protocol-level target representation differs from text-based HTTP/1.1; do not manually craft `OPTIONS * HTTP/1.1` inside HTTP/2 frames.

HTTP also defines using `Max-Forwards` with OPTIONS to investigate paths through intermediaries in appropriate situations. That is an advanced operational need, **not** a way to discover API schemas or bypass security.

### 8.1. Proxies or gateways may answer OPTIONS themselves

A gateway can be configured to handle CORS preflight at the edge without forwarding to the business service. This works if the gateway knows the exact allowed origins, routes, methods, headers, and policy updates.

Conversely, OPTIONS used to inspect a resource's methods may require router information managed by the service. If the gateway returns a static list that does not reflect the real router, clients may receive an inaccurate `Allow`. The team owning the API must agree on **the source of truth for supported methods** and ownership when configurations change.

## 9. Designing CORS/OPTIONS at the Gateway and Service

A viable configuration must account for both the **preflight reply** and the **actual response**:

1. Define **allowed origins** based on a trusted allowlist (scheme, host, port), per environment and purpose.
2. Define supported **route + method** pairs per the API contract.
3. Define **request headers** genuinely needed by consumers, e.g., `authorization`, `content-type`, `if-match`.
4. Allow browsers to send preflight **without a business bearer token** where appropriate, because preflight is sent by the browser before the actual request and normally carries no actual request credentials.
5. Return appropriate CORS headers when policy approves; then **authenticate and authorize the actual request independently**.
6. Emit appropriate CORS headers on both **successful and error** actual responses, so the frontend can read error statuses/bodies and handle them.
7. Test whenever gateway, service, CDN, WAF, or deployment environment policies change.

### 9.1. Avoid blocking preflight with token-enforcing middleware

A common mistake:

```text
Browser → OPTIONS /v1/orders/ord_8245
Gateway → 401 Unauthorized (missing Authorization)
Browser → Does not send PATCH
```

With a CORS configuration using bearer tokens in actual requests, requiring a token on preflight typically prevents browsers from proceeding. The gateway can evaluate preflight against **origin/method/header policy** before actual-request authentication middleware. This does not mean every OPTIONS must disclose all details, or that actual requests do not need security.

### 9.2. Do not configure "allow all" just to silence browser errors

An overly permissive configuration:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Methods: GET, POST, PUT, PATCH, DELETE
Access-Control-Allow-Headers: *
```

Do not copy this configuration as a default "quick fix." It can violate data requirements, permissions, browser policies, and credential settings. If cookies/credentialed CORS are needed, wildcard origin `*` **does not satisfy** response-reading rules for that scenario. Permit only the origins and capabilities genuinely needed.

### 9.3. Return clear errors without over-disclosing

CORS preflight does not require returning lists of all resources, IDs, or sensitive data. An endpoint can reject a disallowed origin by omitting CORS allow headers; the browser will block the actual request. Error configuration and logs should suffice for engineers to diagnose issues without turning OPTIONS into a tool enumerating unnecessary internal details.

### 9.4. CORS policy and HTTP Allow must stay consistent by ownership

If an endpoint removes PATCH support in a new version:

- OpenAPI docs and router must be updated.
- `Allow` on the target resource must reflect the change.
- The corresponding CORS method allowlist should stop advertising PATCH if the API no longer supports it.
- Web and backend consumers must receive migration guidance, not just a header edit.

**Adding `OPTIONS` does not guarantee backward compatibility for old clients.** Removing methods, changing bodies, or altering state semantics remain contract changes requiring governance.

## 10. CORS Preflight Cache Differs from Standard HTTP Caching

Per HTTP semantics, **an OPTIONS response is not cacheable in the usual HTTP sense**. However, **browsers can cache CORS preflight results** based on `Access-Control-Max-Age` and browser-imposed limits.

Those two layers differ:

| Mechanism | What Does It Store? | What Must Not Be Inferred? |
| --- | --- | --- |
| Browser **CORS preflight cache** | Preflight permission keyed by origin, URL, method/headers, and browser-managed rules. | Does not cache PATCH business results; does not guarantee fresh API responses. |
| **HTTP cache** for GET | Resource representation per cache policy, validators, and HTTP rules. | Does not replace authorization or CORS rules for cross-origin usage. |
| **API internal cache or proxy** | Data/metadata per application/infrastructure design. | Does not turn OPTIONS into a full schema or keep policies accurate if config is stale. |

For example, `Access-Control-Max-Age: 600` is a **request for how long to remember the preflight result** in seconds; actual cache duration may be shorter due to browser caps. It does **not** mean the API may return 600-second-old data or that a user token gains 600 extra seconds.

If allowed origin, method, or headers depend on the request, manage caching and headers like `Vary` across the entire path. When revoking an important permission, understand that **browsers may still hold a previous preflight result within its cache window**, yet the actual request still passes through current authentication and authorization.

## 11. CORS Is Not the Only Factor Deciding Access

A frontend can encounter four distinct outcome layers:

| Layer | Question | Example |
| --- | --- | --- |
| **HTTP method support** | Does the resource support PATCH? | `Allow`, `405`, API docs. |
| **Browser CORS policy** | May this web origin send/read a PATCH response? | `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`. |
| **Authentication/authorization** | Does the current caller have permission to edit this order? | Bearer token, scopes, tenant, resource authorization. |
| **Business and concurrency rules** | Is the order still editable? Is version valid? | `409 Conflict`, `412 Precondition Failed` if If-Match is unsatisfied. |

For `If-Match`, the client may send a validator from a prior read. When the condition is no longer true, the server can return `412 Precondition Failed` per HTTP conditional requests. That is an **update precondition** error, not a CORS error or lack of PATCH support.

For example, the browser receives preflight 204 and then actual PATCH 412: preflight succeeded; the request reached the server; the server rejected it **because the representation version no longer matched**. The UI should reload or let the user resolve the conflict, not "fix" it by allowing every origin.

### 11.1. When preflight fails, what does JS know?

When a browser blocks a request due to CORS, JavaScript normally does not receive a readable HTTP response via application code, seeing instead a network/CORS error in developer tools. Backend logs should still record authorized origins, and the frontend should distinguish **network/CORS errors** from **HTTP status responses** during debugging. Do not assume a CORS failure can ever be solved by retrying.

## 12. Designing OPTIONS Endpoints Reflecting Resource Contracts

Consider an order API with multiple resources:

| Resource | Intended Behavior | Illustrative Allow | Notes |
| --- | --- | --- | --- |
| `/v1/orders` | List and create orders | `GET, HEAD, POST, OPTIONS` | Creation rules and permissions cannot be inferred from Allow alone. |
| `/v1/orders/{orderId}` | View and update selected fields | `GET, HEAD, PATCH, OPTIONS` | PATCH may be rejected due to order state, version, or permission. |
| `/v1/orders/{orderId}/events` | Query event history per permissions | `GET, HEAD, OPTIONS` | Do not advertise POST if consumers cannot create events here. |
| `/v1/shipment-requests/{id}` | Query asynchronous processing progress | `GET, HEAD, OPTIONS` | Status GET does not re-create a shipment. |

A gateway should not return the same `GET, POST, PUT, DELETE, PATCH` list for every URI merely because those methods exist in HTTP. Each target resource has its own contract.

### 12.1. Declaring the contract in OpenAPI

Abbreviated OpenAPI example for a resource:

```yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Get order details
      responses:
        "200":
          description: Order details within permission scope
        "404":
          description: Not found within permitted scope
    patch:
      summary: Update delivery note
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                deliveryNote:
                  type: string
      responses:
        "200":
          description: Updated successfully
        "409":
          description: Order state disallows updating
        "412":
          description: If-Match no longer satisfied
        "403":
          description: Not permitted to edit order
```

This spec only illustrates describing GET/PATCH. It **does not automatically enable CORS** and is not yet complete production documentation (security schemes, detailed response schemas, errors, limits, tests…). The actual method list returned via OPTIONS/Allow should reflect implemented operations.

### 12.2. Does OPTIONS replace API documentation?

No. OPTIONS can say "PATCH is supported," yet fails to answer:
- Use `application/json-patch+json` or `application/merge-patch+json`?
- Does `deliveryNote` have character limits, and which states forbid editing it?
- Which bearer scopes and resource permissions are needed?
- Does the request require `If-Match` or use a version field in the body?
- On timeout, is it safe to retry?
- Does the API return `200`, `204`, or `202` in each case?

All of those are parts of the **API contract** that must be defined separately.

## 13. How to Test OPTIONS and CORS in Practice

`curl` can check HTTP behavior, yet **curl does not enforce browser CORS policies**. It shows what headers the server returns; to confirm whether a browser truly accepts and sends the actual request, test in a real browser or browser automation tool.

### 13.1. Testing standard OPTIONS

```bash
curl -i -X OPTIONS "https://api.example.test/v1/orders/ord_8245"
```

Expected per lesson example: a valid response with supported methods if the service publishes `Allow`. If the response is `204`, do not expect a JSON body. Do not assume every endpoint must return `Allow` on OPTIONS if the contract does not promise it.

### 13.2. Simulating CORS preflight

```bash
curl -i -X OPTIONS "https://api.example.test/v1/orders/ord_8245" \
  -H "Origin: https://admin.example.test" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: authorization,content-type,if-match"
```

Check that the response permits the exact origin, method, and required headers. Then use a real browser to send the PATCH request with a valid token and verify the CORS headers on the actual response.

### 13.3. Testing an unsupported method

```bash
curl -i -X DELETE "https://api.example.test/v1/orders/ord_8245" \
  -H "Authorization: Bearer <access-token>"
```

If the resource does not support DELETE and conditions reach the method check, expect `405 Method Not Allowed` with `Allow`. If the gateway returns `401` before evaluating the method, that reflects policy evaluation order; test with valid credentials and inspect logs to confirm the cause.

### 13.4. Testing a disallowed origin

```bash
curl -i -X OPTIONS "https://api.example.test/v1/orders/ord_8245" \
  -H "Origin: https://untrusted.example.test" \
  -H "Access-Control-Request-Method: PATCH"
```

Verify the policy **does not grant CORS permission to origins outside the allowlist**. Rejection can be an error status or a response lacking allow headers; the practical browser outcome is that the actual request is blocked per policy. The backend must not rely on CORS as its sole barrier against non-browser callers.

## 14. Important Failure Scenarios

| Scenario | Symptom Seen by Caller | Investigation Direction |
| --- | --- | --- |
| OPTIONS returns 404 even though GET endpoint exists | Gateway/router does not handle OPTIONS on that route. | Check route matching and middleware. |
| OPTIONS blocked with 401 | CORS preflight lacking token is blocked by auth middleware. | Separate preflight policy from actual-request authentication. |
| Preflight succeeds yet PATCH still blocked by CORS | Actual response lacks `Access-Control-Allow-Origin` or has invalid credentials config. | Check CORS headers on both success and error responses. |
| Allow includes PATCH yet actual PATCH returns 403 | Method is supported but caller lacks permission. | Check scopes, tenant, and resource permissions. |
| Allow includes PATCH yet actual PATCH returns 409 or 412 | State rules or version preconditions violated. | Do not treat as an OPTIONS bug; handle business/concurrency conflict. |
| Preflight advertises too many methods | Gateway config is broader than the service. | Align CORS policy, router, and documentation. |
| Origin A works, Origin B reports CORS error | Allowlist differs in scheme/host/port or environment policy differs. | Check full origin, not just similar domain names. |
| Browser works initially, keeps working briefly after policy change | Preflight cache may still be within max age. | Check `Access-Control-Max-Age` and actual-request enforcement. |
| Preflight gets redirected and client hits compatibility errors | Possible URL rewrite, HTTP-to-HTTPS redirect, or auth gateway redirect. | Use canonical HTTPS endpoint, avoid unnecessary preflight redirects, test target browsers. |
| Proxy serves different OPTIONS responses by origin without honoring cache keys | Policies or headers may be mixed across origins. | Check cache configuration, `Vary`, and origin allowlist. |
| Configuring `Access-Control-Allow-Origin: *` with credentials | Browser rejects credentialed CORS response. | Return specific allowed origin and proper credentials header when needed. |

### 14.1. Do not fix CORS errors by turning off security

If the browser reports a CORS error, the proper step is identifying **which request is blocked** (preflight or actual response), which origin/method/header is invalid, and which permission is required. Never disable authentication, hand admin tokens to everyone, open wildcards to all origins, or skip TLS verification.

## 15. Performance, Reliability, and Operating OPTIONS

Although OPTIONS is usually lightweight, a web app can generate many preflights if it repeatedly calls cross-origin endpoints with varying methods/headers. In design, consider:

- **Latency**: preflight adds an extra network round trip before the actual request when no valid cached result exists.
- **Load**: OPTIONS volume at the gateway, preflight-to-actual request ratio, server resource limits.
- **Preflight caching**: set `Access-Control-Max-Age` balancing fewer calls against policy agility; browsers may impose their own caps.
- **Configuration consistency**: gateway, CDN, service, and deployment environments must share the exact origin/method/header definitions.
- **Observability**: log route templates, OPTIONS method, policy-permitted origins, requested methods/headers, and decisions; never log tokens or sensitive data.
- **System protection**: rate limiting or anti-abuse controls can be applied to OPTIONS, without randomly blocking legitimate preflights.
- **Error recovery**: an OPTIONS failure is never a promise that the actual command executed; preflight creates no business side effects.

A useful metric is preflight failure rate by origin/route/method. However, do not treat every failed preflight as a system outage: an untrusted origin being blocked **may simply be the policy working properly**. Distinguish valid rejections from misconfigurations affecting supported clients.

## 16. Acceptance Criteria for the OPTIONS Contract

The Given–When–Then examples below test behavior at the API/browser boundary rather than prescribing a specific gateway architecture.

### AC-01 — OPTIONS describes resource methods

```gherkin
Given the API publishes GET, HEAD, PATCH, and OPTIONS for /v1/orders/{orderId}
When a client sends OPTIONS /v1/orders/ord_8245 per contract
Then the response does not alter order data
And if the API publishes Allow via OPTIONS, Allow accurately reflects supported methods
And the response does not assert the caller has permission to run all those methods
```

### AC-02 — Unsupported method returns Allow

```gherkin
Given resource /v1/orders/ord_8245 does not support DELETE
And the client passes necessary policies to reach method evaluation
When the client sends DELETE to that resource
Then the API returns 405 Method Not Allowed
And the response includes an Allow header with methods currently supported by the resource
And the resource is not deleted
```

### AC-03 — Browser permitted to preflight PATCH

```gherkin
Given origin https://admin.example.test is allowed to send PATCH with agreed headers
When the browser sends an OPTIONS preflight with Origin and Access-Control-Request-Method PATCH
Then the preflight response permits the exact origin, method, and required request headers
And the browser can proceed to send the actual PATCH per CORS policy
And the actual PATCH must still be independently authenticated and authorized
```

### AC-04 — Untrusted origin is not granted permission

```gherkin
Given origin https://untrusted.example.test is not in the allowlist
When the browser sends an OPTIONS preflight with that Origin requesting PATCH
Then the CORS policy does not grant permission for the browser to send the actual PATCH
And no business bearer token is required in the preflight
And order data is not altered by the preflight
```

### AC-05 — Preflight succeeds yet actual PATCH lacks permission

```gherkin
Given the admin origin is permitted by CORS to use PATCH
And the caller's token lacks permission to edit order ord_8245
When the browser sends a successful preflight and then sends PATCH
Then the API rejects the actual PATCH per authorization policy
And the order remains unchanged
And the actual error response carries appropriate CORS headers so the frontend can read the error when policy permits
```

### AC-06 — Handling version conflict

```gherkin
Given the API supports PATCH and the client holds a stale ETag version
When the browser passes preflight and sends PATCH with an unsatisfied If-Match
Then the API returns 412 Precondition Failed per the conditional request contract
And newer data is not overwritten
And the client does not confuse the precondition error with a CORS or OPTIONS support failure
```

### AC-07 — OPTIONS creates no side effects

```gherkin
Given order ord_8245 is in PACKED status
When a client sends OPTIONS repeatedly to the order's URI
Then the order's business status remains PACKED
And no shipment is created, payment charged, or order-change event emitted due to OPTIONS calls
```

## 17. Practical Exercise: Delivery Scheduling API via Web and Backend

**Context:** A company operates a delivery scheduling API at `https://api.delivery.example.test`. The web admin app runs at `https://ops.delivery.example.test`, the customer website at `https://shop.example.test`, and an internal service calls the API from the backend. Resource contract:

- `GET /v1/delivery-slots/{id}`: view details of a time slot.
- `PATCH /v1/delivery-slots/{id}`: permitted staff edit descriptions/availability per rules.
- `POST /v1/delivery-reservations`: request holding a delivery slot, with idempotency key.
- Direct `DELETE` on time slots is not supported; cancelling a reservation requires a separate business operation.
- Customer website is allowed to read partial data; only admin UI is allowed to make PATCH requests at the CORS layer. **Actual PATCH permission is still governed by tokens and resource permissions**.

**Tasks:**

1. Propose `Allow` for each URI, and explain why `POST /v1/delivery-reservations` does not mean `POST /v1/delivery-slots/{id}` is also supported.
2. Write a standard OPTIONS request to check methods of a time slot.
3. Write a CORS preflight when the admin UI sends PATCH with `Authorization`, `Content-Type`, and `If-Match`.
4. Design a preflight response accepting only the admin origin; explain what outcome the customer origin gets when attempting PATCH.
5. Explain why the backend can still call PATCH with proper permissions even though it is not in the browser CORS allowlist.
6. Name two scenarios where preflight succeeds yet the actual request is rejected: insufficient permission and version conflict.
7. Write at least three Given–When–Then criteria testing `405 + Allow`, disallowed origin, and post-preflight authorization.
8. Propose an operational metric distinguishing misconfiguration preflight errors from valid policy-rejected preflights.

### 17.1. Suggested solution

| URI | Reference Allow | Notes |
| --- | --- | --- |
| `/v1/delivery-slots/{id}` | `GET, HEAD, PATCH, OPTIONS` | PATCH still undergoes permission and state checks. |
| `/v1/delivery-reservations` | `GET, HEAD, POST, OPTIONS` | Supports listing/querying and creating reservations per problem assumptions; omit GET if actual API does not support it. |
| `/v1/delivery-reservations/{id}` | `GET, HEAD, OPTIONS` | Lookup only; no self-cancelling via DELETE without a contract. |

An admin UI preflight:

```http
OPTIONS /v1/delivery-slots/slot_17 HTTP/1.1
Host: api.delivery.example.test
Origin: https://ops.delivery.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, if-match
```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://ops.delivery.example.test
Access-Control-Allow-Methods: GET, HEAD, PATCH
Access-Control-Allow-Headers: authorization, content-type, if-match
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

The solution must explain **browser policy scope** vs. **business authorization**. If the API requires a valid token and dispatcher role, a browser at the admin origin still cannot edit the slot if the token lacks sufficient permission. If the API does not support PATCH at all, preflight must not advertise that method simply because it exists in the standard HTTP method list.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `OPTIONS` always returns an OpenAPI schema | Consumers expect an unstandardized body. | Use separate API specs/docs; only read published OPTIONS metadata. |
| Thinking `Allow` equals `Access-Control-Allow-Methods` | Confuses supported methods with browser CORS policy. | Design and test both headers independently yet consistently. |
| Thinking CORS allowing PATCH means the user can edit | Object-level privilege escalation if backend lacks authorization. | Verify token, scopes, tenant, and resource in the actual request. |
| Assuming every cross-origin request sends OPTIONS | Misdiagnoses requests that skip preflight. | Distinguish safelisted requests from requests requiring preflight. |
| Blocking all OPTIONS with a bearer token check | Browsers cannot preflight before actual requests. | Handle preflight per appropriate policy; protect actual requests separately. |
| Adding wildcard origin plus credentials to "fix errors" | Browsers reject credentialed CORS and widen exposure. | Allowlist specific origins; configure credentials to actual need. |
| Returning the same `Allow` for all endpoints | Clients receive wrong method information. | Base it on router and per-resource contracts. |
| Returning `405` without `Allow` | Violates HTTP requirement for 405. | Ensure header reflects currently supported methods. |
| OPTIONS creates/updates business state | Breaks safe semantics; probing requests cause side effects. | Keep OPTIONS strictly for supplying communication info. |
| Attaching CORS headers only to 2xx responses | Frontend cannot read actual request error bodies. | Apply proper CORS policy to error responses as well. |
| Equating `Access-Control-Max-Age` with data TTL | Misunderstands freshness, caching, and policy. | Distinguish preflight cache from GET caching. |
| Using successful curl calls to conclude CORS works | curl does not enforce browser CORS checks. | Test in real browsers and inspect the Network panel. |
| Using OPTIONS instead of authentication or CSRF controls | Security holes when real requests hit the server. | Keep security mechanisms independent. |
| Not managing CORS policy when changing endpoints/versions | Web clients get blocked or advertised deprecated methods. | Keep router, gateway, docs, and compatibility tests in sync. |

## 19. Checklist Before Publishing OPTIONS/CORS

- [ ] Determined which resources support GET, HEAD, POST, PUT, PATCH, DELETE, and OPTIONS per actual semantics.
- [ ] OPTIONS creates no business side effects; response status and body fit the contract.
- [ ] If OPTIONS publishes `Allow`, the list reflects methods currently supported on the target resource.
- [ ] Every `405 Method Not Allowed` response includes an appropriate `Allow`.
- [ ] Distinguished `Allow`, `Access-Control-Allow-Methods`, and user operation permissions.
- [ ] Know which origins call from browsers, which origins are allowed, and which methods/headers are needed.
- [ ] CORS preflight is handled at the appropriate gateway/service without requiring actual-request tokens unnecessarily.
- [ ] Actual requests still undergo authentication, authorization, and business validation.
- [ ] Error responses of actual requests carry appropriate CORS headers so the frontend can handle them when policy allows.
- [ ] Wildcard origin is not used with credentialed CORS responses; credentials and CSRF are evaluated separately.
- [ ] `Access-Control-Max-Age` policy exists, understanding preflight cache differs from HTTP cache and impacts policy changes.
- [ ] If CORS varies by origin, method, or header, caching metadata such as `Vary` is handled properly.
- [ ] Gateway, router, OpenAPI, and CORS policy do not advertise contradictory methods.
- [ ] Tested standard OPTIONS, 405, valid/invalid preflights, and actual requests via browsers.
- [ ] Monitoring exists for CORS/preflight errors by origin, route, method, distinguishing valid rejections from outages.
- [ ] OPTIONS is not used to replace schema docs, error codes, idempotency, security, or business lifecycles.

**Key takeaway:** `OPTIONS` is a safe HTTP method for querying **communication options** of a resource or server. The `Allow` header speaks about **supported methods**; `Access-Control-Allow-*` headers help **browsers enforce CORS policy**; while authentication, authorization, and business rules decide **whether an actual request is executed**. Distinguishing these three layers is essential for designing clear, testable API contracts that preserve security, reliability, performance, and compatibility in integrated systems.
