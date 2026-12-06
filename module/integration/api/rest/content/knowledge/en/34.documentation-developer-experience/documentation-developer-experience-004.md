# Examples of Errors, Retries, Caching, and Conditional Requests

## 1. API Documentation Must Show Clients How to Handle Imperfect Conditions

API documentation that only shows **GET /orders → 200 OK** and **POST /orders → 201 Created** is insufficient for safe partner integration. In practice, tokens expire, two staff members edit the same order concurrently, the gateway returns 429, the network drops after the server creates an order, or a cache holds a stale representation. If the documentation does not clarify **which headers the client must send, when retries are permitted, and how to handle 304/412**, each team guesses on its own—frequently causing duplicate orders, lost updates, or retry storms.

This lesson belongs to the **Documentation and Developer Experience** chapter of the **INTEGRATION_API_REST** module: REST design grounded in resources, URIs, HTTP methods and status codes, data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, errors, and testing with Java/Spring. The focus is on **writing consistent, testable integration examples**, not just listing definitions of individual HTTP codes.

After this lesson, you will know how to provide examples for:

- **Errors** using Problem Details, distinguishing validation, authentication, authorization, conflict, precondition, and overload.
- **Retries** with bounds, backoff/jitter, Retry-After, deadlines, and idempotency keys.
- **Caching** with Cache-Control, ETag, Vary, 304 Not Modified, and user data protection requirements.
- **Conditional requests** with If-Match, If-None-Match, 412, and 428 to prevent overwriting another client's changes.
- **OpenAPI, Java/Spring, and contract tests** ensuring documentation does not drift from real system behavior.

## 2. Fixed Context So Every Example Connects Together

Suppose a public API lives at **https://api.example.com**. An order belongs to an authenticated tenant, has ID **11111111-1111-4111-8111-111111111111**, and has a monotonically increasing version on each change. For readability, assume currency and monetary values are expressed in the smallest unit:

~~~json
{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "CREATED",
  "totalMinorUnit": 125000,
  "currency": "VND",
  "version": 7
}
~~~

**Design assumptions used throughout this lesson:**

| Topic | Illustrative convention | Client responsibility |
| --- | --- | --- |
| Authentication | **Authorization: Bearer** access token with API-accepted issuer/audience/scopes. | Do not send ID token instead of access token; protect tokens, never log them. |
| Authorization | Orders filtered by actor/tenant on the server. | Do not infer permissions from IDs; never bypass 403/404. |
| Create order | **POST /api/orders**, supports **Idempotency-Key**. | Keep the same key for the same command when retrying. |
| Read order | **GET /api/orders/{id}**, returns **ETag** for representation. | Send If-None-Match when revalidating cache. |
| Update order | **PATCH /api/orders/{id}**, requires **If-Match** to avoid lost updates. | Reload/resolve conflicts upon receiving 412. |
| Errors | **application/problem+json** per RFC 9457. | Use stable status/type/code; do not parse free-text messages. |
| Overload | **429/503**, may include **Retry-After**. | Respect budget, backoff, and retry policy. |

All hosts, UUIDs, tokens, and ETags are **example data**. A real API response only includes headers/fields that are implemented and defined in the contract. Never put production addresses or secrets in copyable snippets.

### 2.1. Request Lifecycle Map

~~~mermaid
flowchart TD
    A["Client sends method + URI + headers"] --> B{"Authenticated and authorized?"}
    B -->|"401/403/404"| E["Problem Details / Bearer challenge"]
    B -->|"Yes"| C{"Precondition / idempotency valid?"}
    C -->|"428/412/409"| E
    C -->|"Yes"| D{"Business processing and system load"}
    D -->|"200/201/204"| S["Representation / ETag / Location"]
    D -->|"429/503"| E
    S --> R["Cache, store ETag; retry only per contract"]
    E --> R
~~~

The diagram is for integration decision-making only; **actual filter/execution order** may differ. Never assume every 403 error is a resource-permission error: when an API uses cookies, 403 can also result from CSRF; examples here assume Bearer headers.

## 3. Error Examples: Problem Details Is a Contract, Not a Stack Trace

**Problem Details** per RFC 9457 uses the media type **application/problem+json**, with common members **type, title, status, detail, instance**. The **type** field is a stable error-type identifier; **detail** is a human-oriented message that may change or be localized, not a key for client retry decisions.

### 3.1. Validation Error: 400 with Enough Information to Fix the Request

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Idempotency-Key: 893c5e76-9b44-4db0-81cc-8fcdba22e053
Content-Type: application/json
Accept: application/problem+json

{"customerId":"not-a-uuid","totalMinorUnit":-100}

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-demo-001

{
  "type": "https://api.example.com/problems/validation",
  "title": "Invalid request",
  "status": 400,
  "detail": "Some input fields are invalid.",
  "instance": "/api/orders",
  "errors": [
    {"field": "customerId", "code": "invalid_format"},
    {"field": "totalMinorUnit", "code": "min_value"}
  ],
  "requestId": "req-demo-001"
}
~~~

**errors** and **requestId** are application **extension fields**, not mandatory RFC 9457 fields. **instance** identifies the specific occurrence and may be a URI/relative reference depending on implementation; it must not contain sensitive information. For validation errors, the client must **fix the request**, not automatically retry it unchanged. If an API chooses **422 Unprocessable Content** for parseable input violating domain rules, define the 400/422 boundary consistently in OpenAPI and examples.

### 3.2. Authentication vs. Authorization Errors: 401 Differs from 403

~~~http
GET /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <expired-token>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/authentication",
  "title": "Authentication failed",
  "status": 401
}
~~~

When credentials are missing, **WWW-Authenticate** may contain only the **Bearer** challenge without an error parameter; when a token is expired, badly signed, or has the wrong issuer/audience, the server may add **invalid_token** per configuration. Clients must not retry 401 infinitely: attempt to refresh the access token **via the authorization server** only if the flow permits, bounded to once, then require re-authentication. **Never send refresh tokens to the Orders API.**

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/forbidden",
  "title": "Access denied",
  "status": 403
}
~~~

**403** means identity is established, but the operation is not permitted. **404** may be used instead of 403 when policy requires concealing the existence of orders belonging to other tenants. Neither **allows automatic retry with the same credentials**. Avoid placing the order owner's name, customer email, detailed internal roles, or cross-tenant data into Problem Details.

### 3.3. Error Types Frequently Confused with Each Other

| Status | Semantics | Default client action |
| --- | --- | --- |
| **400** | Invalid JSON/path/query/headers per contract. | Fix request; do not retry unchanged. |
| **401** | Missing/invalid credentials; Bearer challenge when applicable. | Run bounded auth flow. |
| **403** | Insufficient permission; or security failure such as CSRF on cookie routes. | Do not retry as-is. |
| **404** | Resource not found / not disclosed. | Check ID/permissions; do not assume enumeration is allowed. |
| **409** | Domain conflict, in-progress idempotency key, or same key with different payload per contract. | Resolve state; do not retry blindly. |
| **412** | Conditional request failed **If-Match/If-None-Match**. | Fetch latest representation, decide merge/retry. |
| **428** | Server requires a precondition, but request omitted it. | Read ETag, then send valid If-Match. |
| **429** | Quota/rate limit; may include Retry-After. | Backoff with jitter within budget. |
| **500** | Unclassified server error; write outcome may be unknown. | Do not default to retrying POST with a new key. |
| **502/503/504** | Intermediary error, service temporarily unavailable, or gateway timeout. | May retry safely subject to conditions, deadline, and idempotency. |

**status** determines the HTTP handling category; **type** or a published **application code** lets clients branch in detail. A client should not rely on the **detail** string, as it can change with translation or copy edits.

### 3.4. Safety Rules for Error Examples

Never include **Authorization, cookies, refresh tokens, passwords, SQL bind parameters, or stack traces** in responses or documentation examples. Return **X-Request-ID** or a safe trace correlation ID to aid reconciliation; do not place high-cardinality IDs into metric labels. If an undisclosed error occurs (DB exception, config issue), map it to a generic **5xx** Problem Details and log redacted details internally—never turn it into a 400 to "look friendly".

## 4. Retry: Guiding When to Retry and When Never To

**Retry** means resending a request due to failure or timeout. Retries can improve availability during brief glitches, but they can also **worsen overload** or execute a command twice. API documentation must state the **safe/idempotent** nature of HTTP methods, the endpoint's **idempotency contract**, which errors are retryable, and time/attempt limits.

### 4.1. Method Semantics Do Not Mean Every Request Is Safe to Retry

| Method | HTTP property | Example | Retry rule |
| --- | --- | --- | --- |
| **GET/HEAD** | Safe and idempotent per method contract. | Read order, metadata. | May retry transient errors, still bounding total load/time. |
| **PUT** | Idempotent regarding **intended effect** when repeating same request. | Replace full representation at fixed URI. | May retry per contract and preconditions; response/status across attempts need not be identical. |
| **DELETE** | Idempotent regarding intended effect. | Delete a resource. | Retry may return 204 first and 404 later; do not assume identical responses. |
| **PATCH** | Not inherently idempotent; depends on patch contents. | Set status=PAID vs. increment amount. | Retry only when the command is designed idempotently or backed by key/condition. |
| **POST** | Not idempotent by default. | Create order/charge payment. | **Never retry blindly after timeout**; use Idempotency-Key if supported by the API. |

"Idempotent" means the intended effect on system state after **n repetitions** equals **one execution**, not that HTTP responses or audit logs must look identical. For instance, a versioned PUT that already committed may return **412** when repeated with an old `If-Match`; this still upholds preventing overwrites.

### 4.2. Retry-After with 429 and 503

~~~http
GET /api/orders?limit=50 HTTP/1.1
Authorization: Bearer <redacted>
Accept: application/json

HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Temporary request limit reached."
}
~~~

**Retry-After: 5** means **5 seconds**, not milliseconds. The header may also contain an **HTTP-date**; clients should parse both formats per contract. With HTTP-dates, client/server clocks may skew; never build an unbounded retry schedule from a bad timestamp. If the server emits additional quota/rate-limit headers, document **scope, window, meaning, and interaction with Retry-After** explicitly instead of guessing from custom header names.

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503
}
~~~

**503** indicates temporary service unavailability, distinct from **429** (limit/quota), though both may ask the caller to wait. **502 Bad Gateway**, **504 Gateway Timeout**, or network timeouts can also be transient, yet **a write's outcome may already be committed**. Never equate 504 with "the server definitely did nothing".

### 4.3. Responsible Retry Algorithm

~~~text
Try at most 3 attempts for one logical request:
  - Retry only errors published by the endpoint as transient.
  - Do not exceed the user/request overall deadline.
  - If a valid Retry-After is present, use it as the minimum wait
    within budget; if the wait exceeds remaining budget, stop.
  - If Retry-After is absent, use exponential backoff + jitter
    and cap at max delay.
  - Keep the same idempotency key and payload for the same logical POST.
  - Do not retry validation/auth/permission/precondition conflicts
    unless input or state has changed.
~~~

Illustrative bounds like **base 200 ms, max 2 s, max 3 attempts** only make sense alongside a **total deadline** and corresponding SLO. When a request is nearly out of deadline, one more retry consumes connections/queues and can trigger a retry storm. One jitter strategy draws uniformly between 0 and **min(maxDelay, base × 2^attempt)**, capped by max attempts. Never let the SDK and API gateway **both retry 3 times** uncoordinated; multi-layer fan-out severely amplifies backend load.

**Do not automatically retry:**

- **400/401/403/404/412/428** without semantic changes: fix input, authentication, permissions, preconditions, or business decision.
- **409** if it is an unresolvable collision/version conflict; the specific "idempotency key in progress" state may be documented as retryable after waiting.
- **Side-effecting POST/PATCH** without valid idempotency/confirmation; if the response is lost, the client cannot tell whether it committed.

### 4.4. Java HttpClient: Example GET Retry with Deadline

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

public final class OrdersReadClient {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public String getOrder(URI uri, String accessToken)
            throws IOException, InterruptedException {
        int maxAttempts = 3;
        long start = System.nanoTime();
        long budgetNanos = Duration.ofSeconds(8).toNanos();

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            long left = budgetNanos - (System.nanoTime() - start);
            if (left <= 0) throw new IOException("Request deadline exceeded");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofNanos(left))
                    .header("Authorization", "Bearer " + accessToken)
                    .header("Accept", "application/json")
                    .GET().build();
            try {
                HttpResponse<String> response = client.send(
                        request, HttpResponse.BodyHandlers.ofString());
                if (response.statusCode() == 200) return response.body();

                // 429 and 503 may be transient; distinct from general 4xx errors.
                boolean transientStatus = response.statusCode() == 429
                        || response.statusCode() == 503;
                if (!transientStatus || attempt == maxAttempts)
                    throw new IOException(
                            "GET failed: HTTP " + response.statusCode());
            } catch (java.net.http.HttpTimeoutException ex) {
                if (attempt == maxAttempts) throw ex;
            }

            long delayMillis = Math.min(200L << (attempt - 1), 1000L);
            long delayNanos = Duration.ofMillis(delayMillis).toNanos();
            if (budgetNanos - (System.nanoTime() - start) <= delayNanos)
                throw new IOException("No time left to retry");
            Thread.sleep(delayMillis); // Simplified: no jitter yet.
        }
        throw new IOException("Retry attempts exhausted");
    }
}
~~~

**Explicit limitations of this snippet:** this sample illustrates bounding attempts and deadlines, **does not yet read Retry-After**, does not add jitter, does not check content-type/response size, does not implement a circuit breaker, does not handle 502/504 per contract, and does not classify I/O exceptions beyond `HttpTimeoutException`. In a production SDK, extract a dedicated retry policy, parse `Retry-After` delta-seconds/HTTP-date, honor cancellation/interrupts, validate target URIs against an allowlist, and avoid creating a new `HttpClient` per request. Do not use this code as-is for side-effecting POSTs.

## 5. Idempotency-Key: Required Example for Potentially Resent POSTs

The network can drop **after the server commits but before the client receives 201**. Without deduplication, a client retrying POST can create **two orders**. A stable contract can use a client-generated **Idempotency-Key** for **one logical create command**:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: "create-order-4e519c0e-6d85-4451-86ce-a0a6696324e1"

{"customerId":"22222222-2222-4222-8222-222222222222","totalMinorUnit":125000}

HTTP/1.1 201 Created
Location: /api/orders/11111111-1111-4111-8111-111111111111
Content-Type: application/json
Cache-Control: no-store

{
  "id":"11111111-1111-4111-8111-111111111111",
  "status":"CREATED",
  "version":7
}
~~~

**The Idempotency-Key syntax in the example** is a **Structured Field String** enclosed in double quotes per the Internet-Draft/standard chosen by the API. Many systems or SDKs have their own header format contract; actual documentation must pin down **syntax, length, allowed characters, scope, and TTL** rather than assuming every partner expects one format. For example, the client retains the exact same key and **does not generate a new key after a network timeout**.

### 5.1. Same Key, Same Payload; Same Key, Different Payload

Suppose the first attempt committed:

~~~http
POST /api/orders HTTP/1.1
Idempotency-Key: "create-order-4e519c0e-6d85-4451-86ce-a0a6696324e1"
Content-Type: application/json

{"customerId":"22222222-2222-4222-8222-222222222222","totalMinorUnit":125000}

HTTP/1.1 201 Created
Location: /api/orders/11111111-1111-4111-8111-111111111111
Content-Type: application/json
Cache-Control: no-store

{"id":"11111111-1111-4111-8111-111111111111","status":"CREATED","version":7}
~~~

In this example the API chooses to **replay the same 201 result, Location, and body** once the duplicate has completed. Another API may choose to return 200 or an extra field, but it **must publish and test that behavior**. If the key was already used with a **different payload**, return **409 Conflict** per contract:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.com/problems/idempotency-key-conflict",
  "title":"Idempotency key already used with different request",
  "status":409
}
~~~

If two requests with the **same key** arrive concurrently while the first is **still in flight**, the API must document how it responds—such as **409 in_progress** with **Retry-After**, or a suitable command-tracking mechanism. Avoid leading clients to believe 409 is always retryable; **type/code** governs that decision. Never confuse **idempotency key** with conditional **If-Match**: the key prevents **repeating the same command**, while `If-Match` prevents **overwriting a modified resource**.

### 5.2. Implementation Constraints That Make Documentation Trustworthy

The server must store deduplication results keyed by **tenant/principal or appropriate namespace + method + endpoint/operation + key**, alongside a fingerprint of parameters affecting behavior. **Claiming the key, executing the command, and storing the status/result** must have safe transaction/commit boundaries. If a result is cached while the business transaction rolls back, a "false success" occurs; if the business transaction commits while the dedupe record is not durable, a retry can create a second resource.

Define key **TTL/retention**, size/entropy limits, key reuse policy after expiry, and handling for in-progress or indeterminate requests. Never log arbitrary keys if they contain PII; never let a caller in tenant B retrieve a stored response from tenant A even by guessing the key. An idempotency key itself **does not replace authentication, authorization, unique constraints, or transactions**.

## 6. Retry Documentation Must Let Clients Decide on Both Status and Outcome

Recommended action table ready for SDK docs:

| Outcome | Safe GET | POST with supported Idempotency-Key | POST without key |
| --- | --- | --- | --- |
| **200/201/204** | Complete. | Complete; store resource ID/Location. | Complete. |
| **304** after conditional GET | Use valid cached body. | Not applicable to ordinary POST. | Not applicable. |
| **400/401/403/404** | Do not retry as-is. | Do not retry as-is; fix input/auth/permissions. | Do not retry as-is. |
| **409/412/428** | Handle per specific contract. | Read state, fix precondition or key conflict. | Do not resend blindly. |
| **429/503 + Retry-After** | May wait and retry within budget. | May retry **same key + payload**, per contract. | Must verify outcome before repeating. |
| **Timeout/connection drop after send** | Bounded retry. | Retry **same key** or query operation/resource. | Outcome unknown; do not generate a new key just to retry. |

**Note to place right below the table in docs:** status codes do not fully describe a write's impact when the response is lost; clients must rely on idempotency and lookup/reconciliation mechanisms. If a gateway performs retries on the client's behalf, establish a **shared policy** so attempts are not multiplied and access tokens are never leaked via redirects.

## 7. Caching and ETag: Re-reading Without Downloading Unnecessary Bodies

**Caching** is useful only when clients understand **which representation is stored, how long it stays fresh, and when it must revalidate**. Docs should show **Cache-Control**, **ETag**, **Vary**, and **304** responses—not merely write "the API supports caching".

### 7.1. First GET: Store Body with Validator

~~~http
GET /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "order-11111111-v7-json"
Vary: Accept, Accept-Encoding

{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "CREATED",
  "totalMinorUnit": 125000,
  "currency": "VND",
  "version": 7
}
~~~

**private** allows private caches only (forbids shared caches from storing); **no-cache** in HTTP **does not mean "do not store"**, rather it requires **revalidation before reuse**. For sensitive data that must not be stored, use **Cache-Control: no-store**. When using `no-store`, do not simultaneously advertise reusing a cached body for that same response.

**ETag** is a validator for a **specific representation**, not simply a DB row version. The ETag above is illustrative: to be a **strong ETag**, the server must ensure the same tag is used only for representations satisfying strong comparison requirements; byte changes in JSON, encoding, or variants may require a different ETag. Do not reuse a JSON strong tag for XML or responses with differently hidden/shown fields.

### 7.2. Subsequent GET: Revalidate with If-None-Match

~~~http
GET /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
If-None-Match: "order-11111111-v7-json"

HTTP/1.1 304 Not Modified
ETag: "order-11111111-v7-json"
Cache-Control: private, no-cache
Vary: Accept, Accept-Encoding
~~~

**304 has no message body.** Caches/clients may use the **corresponding stored body** and update metadata per HTTP caching rules. **Matching validators do not bypass authentication/tenant/object authorization**: never return 304 to an actor who lost access simply because they hold an old ETag.

If the order changed, return **200 with the new body and ETag**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-11111111-v8-json"
Cache-Control: private, no-cache

{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "PAID",
  "totalMinorUnit": 125000,
  "currency": "VND",
  "version": 8
}
~~~

**If-None-Match** uses **weak comparison** for GET/HEAD revalidation; a weak validator **W/"..."** can fit caching when properly defined. **If-Match** for updates uses **strong comparison** (section 8): a weak ETag **does not satisfy** `If-Match`. Do not conflate the two mechanisms.

### 7.3. Cache-Control and Vary Belong to the Contract

| Header/pattern | Meaning | Common mistake |
| --- | --- | --- |
| **Cache-Control: no-store** | Do not store the response in any cache per HTTP rules. | Calling this "cache for 5 minutes". |
| **Cache-Control: private, no-cache** | Private caches may store, must revalidate before reuse. | Thinking `no-cache` means do not store. |
| **Cache-Control: private, max-age=60** | Private cache reuses for up to 60s while fresh per policy. | Promising strict read-your-write within the stale window. |
| **ETag / If-None-Match** | Revalidate stored body. | Returning 304 from stale Redis instead of the authoritative source. |
| **Vary: Accept, Accept-Encoding** | Distinguish headers affecting representation. | Mixing JSON/XML/encoded variants. |
| **Authorization + private** | Prevent shared caches from mixing private data. | Public CDN cache serving another tenant's data. |

**Vary: Authorization** does not replace authorization/cache-scope design. If the body varies by role, locale, feature flag, or tenant, the cache key/ETag must incorporate those dimensions; never serve user A's body to user B. For collection GETs with filter/sort/pagination, query params are part of the cache key and representation: never reuse a single-order GET ETag across list pages.

### 7.4. Redis, CDN, and HTTP Caches Are Different Layers

Redis cache-aside, CDN shared caches, browser caches, and HTTP conditional requests have different responsibilities. A stale Redis entry or lagging DB replica **does not prove a representation has not changed**. If an API promises read-your-writes after PATCH, GET needs an up-to-date source or primary read; **an ETag is only as accurate as the data used to compute it**. For private order data, use **private** or **no-store** and verify tenant/representation scoping rather than optimizing public CDN caching before a security review.

## 8. If-Match: Example Preventing Clients from Overwriting Each Other's Changes

Two staff members read order v7. A updates it to v8; B still holds v7 and sends PATCH. If writes only match on ID, B silently overwrites A. **Conditional requests** let the server verify the version before executing the command.

### 8.1. PATCH with Current Strong ETag

~~~http
PATCH /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-11111111-v7-json"

{"status":"PAID"}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-11111111-v8-json"
Cache-Control: private, no-store

{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "PAID",
  "totalMinorUnit": 125000,
  "currency": "VND",
  "version": 8
}
~~~

This is **JSON Merge Patch** using **application/merge-patch+json**; the server must explicitly define patchable fields, valid state transitions, and null handling. Never allow callers to alter DB-trusted `tenantId`, `ownerId`, or `price` simply because the payload is JSON. A proper strong ETag must represent the **selected representation** of the order and never be reused across different representations with different bytes.

### 8.2. Stale ETag → 412 Precondition Failed

~~~http
PATCH /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-11111111-v7-json"

{"status":"CANCELLED"}

HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/precondition-failed",
  "title": "Resource changed since last read",
  "status": 412,
  "detail": "Please load the latest version and decide whether to update again."
}
~~~

**412** states that the HTTP precondition failed: **the PATCH was not executed**. The client GETs the representation again, displays the conflict/merge, or asks the user to decide. **Do not automatically swap If-Match for the new ETag and retry the same payload** if doing so risks losing updates. **409** is reserved for domain conflicts, such as PAID not transitioning to CANCELLED per policy; never substitute 412 with 409 for a mismatched `If-Match` merely because both represent conflicts.

### 8.3. Missing If-Match → 428 Precondition Required

~~~http
PATCH /api/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{"status":"PAID"}

HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.com/problems/precondition-required",
  "title":"If-Match is required",
  "status":428
}
~~~

**428** reflects an API policy mandating preconditions; the client must fetch the latest ETag and send `If-Match`. Present-but-**wrong** precondition → **412**, not 428. Document the `If-Match` requirement in OpenAPI, per-operation docs, and SDKs, rather than only failing at runtime.

### 8.4. Precondition Check and DB Write Must Be Atomic

Concurrency bug:

~~~text
GET order version=7
if (ifMatch == "v7") {
    // Another transaction committed version=8 in the meantime.
    UPDATE orders SET status='PAID' WHERE id=42;
}
~~~

Correct principle is **compare-and-swap inside a transaction**:

~~~sql
UPDATE orders
SET status = :status, version = version + 1
WHERE id = :id
  AND tenant_id = :trustedTenant
  AND version = :expectedVersion;
-- affected_rows = 0: resource unchanged;
-- classify not found / unauthorized / wrong version per policy.
~~~

The controller must compare the **strong ETag** of the selected representation and map it to `expectedVersion`; the DB updates atomically by version and tenant. Do not parse `If-Match` by stripping quotes and trusting the string: HTTP supports **entity-tag lists, wildcards, and weak/strong semantics**; use a tested parser and precondition evaluator. **`If-Match: *`** only asserts the resource exists, not that the client's version is fresh. If the API enforces lost-update protection, do not allow wildcards to bypass concurrency control.

### 8.5. Create-Resource "Only If Absent"

For **PUT** with a client-chosen ID, **`If-None-Match: *`** expresses **create-if-absent**: if the resource already exists → **412**. This differs from `POST`'s `Idempotency-Key`. Clients may choose IDs and access resources only when authorized by the API; tenant-scoped URIs must also be verified. For **`If-Unmodified-Since`**, accuracy depends on timestamp resolution; when a strong ETag is available, prefer it for sensitive concurrency. Preconditions must be evaluated in the order defined by HTTP.

## 9. Choose ETag, Idempotency-Key, or Both?

| Goal | Suitable mechanism | Example |
| --- | --- | --- |
| Reduce payload for unchanged GETs | **ETag + If-None-Match → 304** | GET the same order 5 seconds later. |
| Prevent lost updates | **Strong ETag + If-Match → 200/412/428** | Two staff members PATCH the same order. |
| Create resource only if URI does not exist | **If-None-Match: \*** on PUT/applicable operation | PUT order with client-chosen ID. |
| Prevent POST from executing twice on lost response | **Idempotency-Key** with durable dedupe | POST create order after network timeout. |
| Wait out system overload | **Retry-After + backoff/jitter + deadline** | GET receives 429 or 503. |

**Do not confuse** HTTP ETags with event/outbox versioning, do not treat retry keys as access credentials, and do not let client headers replace business authorization. They address distinct failure modes. An API can combine **Idempotency-Key** to deduplicate commands and **If-Match** to guard the target resource's version, with evaluation order and replay behavior clearly documented.

## 10. Java/Spring: Illustrating Contract Enforcement Across Controller and Domain

**Good docs never force clients to guess how ETags are computed.** The controller reads an authorized resource and handles HTTP preconditions; the service updates versions and enforces business rules **inside a transaction**. This Spring Boot 3 / Spring MVC example focuses on separation of responsibilities; repositories and HTTP entity-tag parsers are components to implement separately.

### 10.1. GET and Conditional GET

~~~java
import java.util.UUID;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.context.request.WebRequest;
import org.springframework.security.core.Authentication;

record OrderView(UUID id, String status, long version) {}
record OrderSnapshot(OrderView view, String strongEtag,
                     long version) {}

interface OrderApplicationService {
    OrderSnapshot readAuthorized(Authentication actor, UUID id);
    OrderSnapshot changeAuthorized(
            Authentication actor, UUID id,
            long expectedVersion, String newStatus);
}

@RestController
@RequestMapping("/api/orders")
class OrderHttpController {
    private final OrderApplicationService service;
    private final EntityTagPolicy tagPolicy;

    OrderHttpController(OrderApplicationService service,
                        EntityTagPolicy tagPolicy) {
        this.service = service;
        this.tagPolicy = tagPolicy;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable UUID id, Authentication actor,
            WebRequest request) {
        // Authorize before returning 200 or 304.
        OrderSnapshot snapshot = service.readAuthorized(actor, id);
        String etag = snapshot.strongEtag();
        CacheControl cache = CacheControl.noCache().cachePrivate();

        if (request.checkNotModified(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                    .eTag(etag)
                    .cacheControl(cache)
                    .build();
        }
        return ResponseEntity.ok()
                .eTag(etag)
                .cacheControl(cache)
                .body(snapshot.view());
    }

    record StatusPatch(String status) {}

    @PatchMapping(path = "/{id}",
            consumes = "application/merge-patch+json")
    ResponseEntity<OrderView> patch(
            @PathVariable UUID id,
            @RequestHeader(name = HttpHeaders.IF_MATCH,
                    required = false) String ifMatch,
            @RequestBody StatusPatch patch,
            Authentication actor) {
        if (ifMatch == null) throw new MissingPreconditionException();

        OrderSnapshot before = service.readAuthorized(actor, id);
        if (!tagPolicy.strongIfMatch(ifMatch, before.strongEtag()))
            throw new StalePreconditionException();

        // REQUIRED atomic CAS on expectedVersion in the DB:
        // if a race occurs after the read, the service must also reject.
        OrderSnapshot after = service.changeAuthorized(
                actor, id, before.version(), patch.status());
        return ResponseEntity.ok()
                .eTag(after.strongEtag())
                .cacheControl(CacheControl.noStore())
                .body(after.view());
    }
}

interface EntityTagPolicy {
    // RFC-compliant parser: entity-tag list, wildcard, weak/strong comparison.
    boolean strongIfMatch(String headerValue, String currentStrongTag);
}

class MissingPreconditionException extends RuntimeException {}
class StalePreconditionException extends RuntimeException {}
~~~

**Taking to production:** **EntityTagPolicy** must parse `If-Match` per HTTP, versioning must match the selected representation, and status patches should use enums/Bean Validation + business transition checks. The service must enforce tenant/object authorization, transactions, and atomic CAS. **`WebRequest.checkNotModified`** on GET assists conditional evaluation in Spring, but you must test **Vary/Content-Encoding/representation variants** and guarantee the validator reflects true state rather than stale Redis.

**Never place state-mutating logic in GET**; 304 is solely for conditional retrieval. When the controller receives a matching `If-Match` but a concurrent writer commits between read and update, the service **must** reject on `CAS = 0`—otherwise a controller-only check still leaves a race condition.

### 10.2. ProblemDetail Handlers: Same Semantics, Same Response

~~~java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class OrdersProblemAdvice {
    @ExceptionHandler(MissingPreconditionException.class)
    ResponseEntity<ProblemDetail> missing(
            MissingPreconditionException ex) {
        return problem(HttpStatus.PRECONDITION_REQUIRED,
                "precondition-required", "If-Match is required");
    }

    @ExceptionHandler(StalePreconditionException.class)
    ResponseEntity<ProblemDetail> stale(
            StalePreconditionException ex) {
        return problem(HttpStatus.PRECONDITION_FAILED,
                "precondition-failed", "Resource version changed");
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String code, String title) {
        ProblemDetail detail = ProblemDetail.forStatus(status);
        detail.setTitle(title);
        detail.setType(URI.create(
                "https://api.example.com/problems/" + code));
        return ResponseEntity.status(status)
                .cacheControl(CacheControl.noStore())
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(detail);
    }
}
~~~

This advice only handles **428/412**, not replacing the API's 400/401/403/404/409/429/503 handlers. **401/403 from Spring Security** are typically handled via authentication entry points/`AccessDeniedHandler` and do not automatically enter `@RestControllerAdvice`. Contract tests must verify both paths. If the API uses a canonical host other than `example.com`, load **Problem type URIs** from trusted configuration rather than deriving them from raw `Host`/`X-Forwarded-Host` headers.

### 10.3. Dedupe Logic for POST: Transactions, Not Just In-Memory Cache

~~~text
POST /api/orders with Idempotency-Key:
  1. Authenticate, verify scope and tenant.
  2. Validate key/payload, compute stable fingerprint.
  3. Atomic claim (tenant + operation + key) in durable store.
  4. Key completed and fingerprint matches: replay documented result.
  5. Key matches but fingerprint differs: 409.
  6. Key in-progress: 409/Retry-After or status per contract.
  7. New key: create order in transaction, persist dedupe outcome.
  8. Commit; return 201 with Location, body, cache policy.
~~~

Within the same DB, the claim/dedupe record and order require **unique constraints + transaction/race policy**; only one concurrent request may execute the command. If atomicity between command and dedupe store is not possible, use a durable state machine/outbox/reconciliation to avoid phantom successes or duplicates. **`synchronized` within one JVM is insufficient** across multiple replicas.

## 11. OpenAPI 3.1: Examples Must Live in the Machine-Readable Contract

Prose on a wiki is not enough: **OpenAPI** specifies request/response headers, media types, example values, and status codes readable by SDKs, mock servers, and contract tests. The excerpt below illustrates two core operations; production schemas must be fully fleshed out.

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.example.com
security:
  - bearerAuth: []
paths:
  /api/orders/{id}:
    parameters:
      - name: id
        in: path
        required: true
        schema:
          type: string
          format: uuid
    get:
      operationId: getOrder
      parameters:
        - name: If-None-Match
          in: header
          required: false
          schema: { type: string }
          description: Entity-tag from previous GET to revalidate.
      responses:
        '200':
          description: Current representation
          headers:
            ETag:
              schema: { type: string }
            Cache-Control:
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
              example:
                id: 11111111-1111-4111-8111-111111111111
                status: CREATED
                version: 7
        '304':
          description: Unchanged; no response body
          headers:
            ETag:
              schema: { type: string }
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
    patch:
      operationId: updateOrderStatus
      parameters:
        - name: If-Match
          in: header
          required: true
          schema: { type: string }
          description: Strong ETag of the selected representation.
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                status:
                  type: string
                  enum: [CREATED, PAID, CANCELLED]
      responses:
        '200':
          description: Update succeeded
          headers:
            ETag:
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '412':
          $ref: '#/components/responses/PreconditionFailed'
        '428':
          $ref: '#/components/responses/PreconditionRequired'
        '403':
          $ref: '#/components/responses/Forbidden'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, status, version]
      properties:
        id: { type: string, format: uuid }
        status: { type: string }
        version: { type: integer, format: int64 }
    Problem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
  responses:
    Unauthorized:
      description: Missing or invalid access token
      headers:
        WWW-Authenticate:
          schema: { type: string }
    Forbidden:
      description: Not permitted
    NotFound:
      description: Resource does not exist or is not disclosed
    PreconditionFailed:
      description: If-Match does not match
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    PreconditionRequired:
      description: Missing If-Match
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
~~~

**This is not yet a complete spec:** add POST with Idempotency-Key/201/409/429/503, requestBody/errors/examples, patch transitions, permissions, 400/415, and 304 cache headers. OpenAPI describes **the contract surface**, not enforcing strong ETag validation, CAS, or dedupe on its own. **Never declare `If-Match` required and let the server silently ignore it**; verify via contract tests.

### 11.1. Checking Consistency Between Prose and OpenAPI

| Developer docs | Location in OpenAPI | What to test |
| --- | --- | --- |
| Send **If-Match** on PATCH. | Header parameter, required. | Missing → 428, stale → 412. |
| GET returns ETag/Cache-Control. | 200/304 response headers. | Validator, cache directive, and bodyless 304. |
| POST supports duplicate-prevention key. | Request header + status/response examples. | Same key/payload creates no extra resource. |
| Validation errors return Problem Details. | `application/problem+json` response content, examples. | Content-Type, type, status, extension contract. |
| Rate limits include Retry-After. | Header on corresponding 429/503. | Delta-seconds/HTTP-date and exact status. |
| 401 requires auth challenge. | `WWW-Authenticate` response header. | Missing/expired token → 401, missing scope → 403. |

Do not put a GET example returning status PAID in the schema when the actual response returns CREATED for an un-updated fixture; use **deterministic fixtures** and verify examples in a test environment. When the API version changes, update docs, SDKs, examples, and tests together; never let stale snippets lead integrators into new security errors.

## 12. Contract Tests: Proving Documentation Examples Match Real HTTP

**Parseable OpenAPI does not prove runtime conformance.** A regression suite should send the exact documented requests and assert **status, headers, media type, body, ETag, and DB state**. For negative tests, also prove that side effects did not occur.

### 12.1. Minimum Matrix

| ID | Context | Key assertions |
| --- | --- | --- |
| D01 | POST missing field / wrong type | **400**, Problem Details with right type, no order created. |
| D02 | Expired/wrong-aud/bad-sig access token | **401**, Bearer challenge; no data returned. |
| D03 | Valid token without tenant permission | **403/404** per policy, no resource leaked. |
| D04 | GET without If-None-Match | **200** + body + proper ETag, Cache-Control, Vary. |
| D05 | GET with matching If-None-Match | **304 without body**, consistent ETag/cache metadata. |
| D06 | GET with stale If-None-Match | **200 with new body/tag**, no stale 304. |
| D07 | PATCH without If-Match | **428**, DB unchanged. |
| D08 | PATCH with stale/invalid weak If-Match | **412** or proper parser error, DB unchanged. |
| D09 | Two concurrent PATCHes with same ETag | Only **one** CAS succeeds; the other returns 412. |
| D10 | POST same key/payload twice | Only **one resource**, replays exact published response. |
| D11 | POST same key with different payload | **409** with stable type; existing data unchanged. |
| D12 | Lost ACK after commit, retry same key | No second order created, result reconcilable. |
| D13 | Rate limit/overload | **429/503**, contracted Retry-After, no infra leak. |
| D14 | Client retries upon deadline expiry | Stops after budget; no request loop. |
| D15 | Cache/responses across two tenants | Never returns another tenant's body or 304 validator. |

### 12.2. MockMvc: Testing Conditional GET and Missing Precondition

Assume **Spring Boot, Spring Security Test**, and the test DB have seeded order v7 belonging to an authorized actor. Illustrative example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderConditionalIT {
    private static final String ORDER_ID =
            "11111111-1111-4111-8111-111111111111";

    @Autowired MockMvc mvc;

    @Test
    void conditionalGetReturns304WithoutBody() throws Exception {
        String etag = mvc.perform(get("/api/orders/{id}", ORDER_ID)
                    .with(jwt()))
                .andExpect(status().isOk())
                .andExpect(header().exists(HttpHeaders.ETAG))
                .andReturn().getResponse().getHeader(HttpHeaders.ETAG);
        assertNotNull(etag);

        mvc.perform(get("/api/orders/{id}", ORDER_ID)
                    .with(jwt())
                    .header(HttpHeaders.IF_NONE_MATCH, etag))
                .andExpect(status().isNotModified())
                .andExpect(content().string(""));
    }

    @Test
    void patchWithoutIfMatchReturns428() throws Exception {
        mvc.perform(patch("/api/orders/{id}", ORDER_ID)
                    .with(jwt())
                    .contentType(MediaType.valueOf(
                            "application/merge-patch+json"))
                    .content("{\"status\":\"PAID\"}"))
                .andExpect(status().isPreconditionRequired());
    }
}
~~~

**Prepare fixtures before running:** the `jwt()` principal must map to the tenant owning the order, required scopes must be present, and the application must have a security chain for the route. **`jwt()` in Spring Security Test creates a mock authentication** and does not verify signature/issuer/audience; real JWT tests require a decoder with test keys. The **428** test should also re-read the DB to verify the version did not change. If the endpoint allows anonymous GETs, use a corresponding fixture rather than implicitly letting any token read it.

### 12.3. Concurrency and Idempotency Tests Require Real Storage

**Two concurrent requests** sharing the same `If-Match` must run against a real DB or equivalent transaction engine; mocking a service to return 412 only tests controller mapping, **not CAS**. Tests should use a barrier/synchronization so both requests read the same version, then confirm **only one UPDATE commits**. For POST keys, send the same key concurrently and verify **`COUNT orders = 1`**, completed dedupe state, and replayed body/Location; combine with fault injection simulating **commit then lost response**.

**304 tests must verify both authorization and freshness:** a tenant B actor sending an `If-None-Match` taken from tenant A must not receive a representation or existence confirmation. After an actual PATCH, GET with the old tag must return **200 + new ETag**, never 304 from stale Redis/replica if the contract requires post-commit freshness.

### 12.4. Testing Retry Policy Outside the Server

A mock HTTP server for the SDK returns sequentially:

~~~text
GET: 503 Retry-After: 1 -> 200
    => waits appropriately then succeeds, within published max attempts.

GET: 401 -> no blind retry, delegates to auth flow.

POST with key: timeout after mock server records commit -> replay 201
    => same key, same payload, only one command executed.

GET: 429 Retry-After exceeds remaining deadline
    => stops, returns handleable error, does not wait past budget.

PATCH: 412
    => does not silently overwrite using the new ETag.
~~~

Measure **attempt counts, wait durations, keys/headers per attempt, and final state**, not just a boolean "test passed". Retries across gateway, SDK, and consumer background workers can compound; testing one layer does not replace end-to-end testing. Avoid putting actual access tokens into test logs, and use fake billing/notification services so no real transactions are created.

## 13. Developer Experience: What Should a Sample Page Contain?

Integrators must be able to **answer "what do I do after this response?"** without jumping across disconnected pages. For each major endpoint, docs should place side by side:

1. **Purpose + side effects:** does the request create/modify data, and is it safe to retry?
2. **Authentication/scope/tenant:** Bearer, audience, resource permissions, no ID tokens.
3. **Required request headers:** Content-Type, Accept, If-Match, Idempotency-Key, and which are mandatory.
4. **Complete request/response samples:** method, URI, headers, body, status, Location/ETag/Cache-Control.
5. **Actionable error table:** 400/401/403/404/409/412/428/429/503 with Problem Details and retry rules.
6. **Recovery recipes:** network timeout after POST, expired token, conflict, cache revalidation, rate limits.
7. **Operational parameters:** max payload, pagination, retry deadline, quotas, key TTL, timeouts, freshness.
8. **Code samples/test fixtures:** curl, Java/Spring or corresponding SDK, synthetic UUIDs/tokens, and contract tests.

A safe curl example for a test environment, using provided variables without exposing secrets in docs:

~~~bash
curl -i "$BASE_URL/api/orders/$ORDER_ID" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Accept: application/json" \
  -H 'If-None-Match: "order-11111111-v7-json"'
~~~

Never put production tokens into commands captured in CI logs or shell history; use short-lived, least-privileged test tokens. When writing error examples, provide helpful messages but **never copy stack traces**. For retries, also publish when *not* to retry; "retry every 5xx three times" is not a safe policy for POST.

### 13.1. Do Not Contradict Between Guide Pages and the SDK

If OpenAPI specifies **bodyless 304** while the SDK forces JSON deserialization on all 2xx/3xx responses, users will hit errors. If the guide requires `If-Match` while the SDK does not expose the header, that is a genuine Developer Experience failure. Test the **generated SDK**, mock server, and examples against the same contract; version changes to retry semantics, error enums, ETags, and idempotency behavior just like any other API change.

## 14. Case Study Exercise: Investigating Duplicate Retries and Stale Caches

**Context:** a mobile client sends a POST to create an order. The server commits the order and returns 201, but the connection drops before the client receives the response. The client generates a **new Idempotency-Key** and retries; the DB now has two orders. Later, two staff members edit the same order, but the API does not require `If-Match`; the second overwrites the first. Subsequent GETs occasionally return 304 even after the record changed because the service serves ETags from an old cache. Under load, the client retries 429 every 50 ms, driving traffic higher.

**Tasks:**

1. Identify the four independent failure modes and propose the right mechanism for each.
2. Write HTTP examples for keyed POST, PATCH with If-Match, GET with If-None-Match, and 429 with Retry-After.
3. Explain why **Idempotency-Key does not replace If-Match**, and why **304 does not prove the actor has permission**.
4. Propose server logic to create only one order when a client sends the same key twice; specify dedupe store data and tenant scope.
5. List six tests proving no duplicates, no lost updates, no stale 304s, no retry storms, and no cross-tenant data leaks.

**Solution guidance:** POST retries **with the same key/same payload**, server performs atomic dedupe claim and persists outcome; client has a lookup mechanism on timeout. PATCH requires **strong ETag/If-Match** and atomic DB CAS: mismatched → 412; missing → 428. GET uses the ETag of the **current selected representation** to evaluate `If-None-Match`, never trusting stale Redis as proof; still authenticate/authorize. 429 specifies `Retry-After`, client uses **exponential backoff + jitter + total deadline**. Test two concurrent POSTs with the same key, two PATCHes with the same ETag, GET after update, cross-tenant actor, 429 with large delay, and timeout after commit.

## 15. Pre-Publication Documentation Review Checklist

- [ ] Every example has accurate **method, URI, required headers, body, HTTP status, and Content-Type**.
- [ ] **Problem Details** has stable type/status and never leaks tokens, PII, SQL, or stack traces.
- [ ] Distinguishes **401 Bearer challenge**, 403 permission/CSRF, 404 non-disclosure, 409 conflict, 412/428 conditional.
- [ ] Describes **Retry-After** (seconds or HTTP-date), retryable statuses, deadline, backoff/jitter, and max attempts.
- [ ] **POST retries with Idempotency-Key** preserve key/payload, publish scope/TTL, and test duplicates.
- [ ] **GET ETag + Cache-Control + Vary + bodyless 304** are verified; 304 does not skip authorization.
- [ ] **PATCH/PUT If-Match** uses strong ETags, atomic CAS; missing → 428, stale → 412.
- [ ] Cache policies never leak tenant data or serve stale responses violating contract; `no-cache` differs from `no-store`.
- [ ] OpenAPI defines headers, errors, and examples compatible with runtime, SDK, and snippets.
- [ ] Regression tests verify **DB state remains unchanged on failure**, alongside header/status/body checks per scenario.
- [ ] Examples use synthetic domains/UUIDs/tokens; no production secrets or spoofed callback URLs.
- [ ] Includes **recovery instructions**, not just happy-path responses.

**Conclusion:** Trustworthy REST API documentation does not stop at 2xx responses. It must teach clients **how to handle predictable errors**, **retry properly without duplicating side effects**, **use ETags for safe caching/revalidation**, and **use preconditions to prevent lost updates**. HTTP examples, Java/Spring code, OpenAPI, and contract tests must express **the exact same contract**, including tenant permissions and operational limits.
