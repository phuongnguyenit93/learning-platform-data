# Inspecting Error Handling, Status Codes, and Inconsistent Responses

An API can return accurate data on success paths yet remain insecure during failures. For example, **GET /api/orders/{id}** returns 404 for a nonexistent resource, yet returns 500 with SQL table names for a malformed ID; a login API returns different messages for existing versus nonexistent accounts; a controller returns **HTTP 200** with **"success": false** when an update fails; or a gateway replaces the backend's JSON 403 response with an HTML page leaking infrastructure details. Such discrepancies can cause **information leakage, user enumeration, broken business handling, uncontrolled retries, or blind spots in security detection**.

**Inspecting error handling, status codes, and inconsistent responses** does not mean forcing every error to look identical. An API must distinguish real error conditions so clients behave properly while **never exposing internal details or information the caller is unauthorized to know**. The goal is ensuring **accurate HTTP semantics, stable error schemas, zero unintended side effects, contract-consistent responses, and sufficient server-side audit trails**.

This lesson belongs to the **Application Configuration** chapter of the **DEVSECOPS_SAST_DAST** module, aimed at distinguishing **SAST** (static source analysis without running the app) from **DAST** (observing and testing the running app), selecting techniques to find vulnerabilities, verifying findings, handling false positives, and integrating **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. It uses REST/HTTP and Java/Spring as examples while also examining gateways, caching, GraphQL, and asynchronous processing.

**Learning Objectives**

- Explain the meaning of **2xx, 3xx, 4xx, and 5xx** groups per HTTP; pick proper codes for input errors, authentication, authorization, conflicts, rate limiting, and dependency failures.
- Detect responses leaking **stack traces, server paths, SQL, secrets, class names, technology versions, account details, or tenant info** via errors.
- Apply **RFC 9457 Problem Details** without turning the **detail** field into a debug channel; keep the **body status** consistent with the HTTP status.
- Design a test matrix by **method × route × identity × input × dependency state × response layer**, covering both positive and negative cases.
- Verify **401/403/404**, account enumeration, inaccurate error states, and side effects following failed responses.
- Configure **Spring Security, @RestControllerAdvice, ProblemDetail, exception mapping, and Spring Boot error responses** appropriately.
- Combine manual/ZAP testing with Semgrep/CodeQL, log correlation, regression tests, and CI/CD quality gates.

> **Safety boundary:** All test requests occur inside authorized staging/sandbox environments using synthetic accounts, orders, and tokens. Never enumerate real accounts, send load-breaking payloads, disrupt production dependencies to "force errors", or publish discovered stack traces or secrets in public reports. `.test` hostnames are illustrative examples, not live Internet targets.

## 1. Threat Model of Error Handling

An error typically traverses multiple layers:

~~~mermaid
flowchart TD
    C["Client: browser / API test"] --> G["Gateway / CDN / WAF"]
    G --> S["Authentication / Authorization"]
    S --> V["Input & schema validation"]
    V --> H["Controller / business service"]
    H --> DB["Database / queue / downstream API"]
    DB --> H
    H --> E["Exception mapping / error schema"]
    E --> G
    G --> R["Final HTTP response"]
    E --> L["Sanitized internal logs + trace"]
~~~

**The error response path** is a distinct attack surface because:

1. Clients can influence error paths via parameters, authentication state, headers, or timing.
2. An unhandled exception can be converted directly into response content.
3. Multiple layers can independently generate or overwrite statuses, bodies, or headers.
4. Responses may reveal that **accounts, resources, or system components exist** even when the caller lacks permission.
5. Wrong status codes cause browsers, SDKs, proxies, caches, or retry queues to take unintended actions.
6. Late-layer errors may emit **after a database commit** or event enqueue has already occurred.
7. Debug logs can accumulate PII, tokens, or malicious payloads even when public responses are clean.

### 1.1. Distinguishing Functional Bugs from Security Vulnerabilities

| Observation | Necessarily a Vulnerability? | What to Verify |
|---|---|---|
| API returns 400 for malformed JSON | No | Matches contract, no leaks or side effects? |
| API returns 500 when database fails | Not automatically | Leaks stack traces, causes bad retries/loss, or corrupts state? |
| API returns 404 for another tenant's resource | May be intentional design | Hides existence with zero side effects? |
| API returns HTML instead of JSON when token expires | Usually compatibility flaw | Leaks redirect/login details or causes bypass? |
| API returns 200 on business failure | May violate contract; not automatically a vuln | Do clients detect failure, or risk mishandling? |
| Response includes SQL query and stack trace | Risk of information disclosure | Actual contents, source, and reproducibility |
| Login reveals whether an email exists | May create user enumeration | Account policy, response/timing/rate limits |
| 429 response with Retry-After | May be correct | Real rate-limit enforcement, not header-only |

**A verified finding must tie to policy or impact**, never merely the presence of a 4xx/5xx status.

## 2. Understanding HTTP Status Codes Before Writing Tests

The HTTP status line is part of the communication contract. Per **RFC 9110**, status codes fall into classes, and standard HTTP software inspects the **actual status** rather than scanning JSON for `"error"`.

| Group | General Meaning | Scenarios |
|---|---|---|
| **1xx** | Informational during processing | 100 Continue; not a final outcome |
| **2xx** | Request succeeded per status semantics | 200 OK, 201 Created, 202 Accepted, 204 No Content |
| **3xx** | Redirection or alternate representation | 301/302/307/308, 304 Not Modified |
| **4xx** | Request issue or client lacks permission/cannot be processed | 400, 401, 403, 404, 409, 422, 429 |
| **5xx** | Server or upstream unable to fulfill request | 500, 502, 503, 504 |

**Do not classify mechanically:** 4xx does not mean the user is attacking; 5xx does not automatically prove a security flaw. A system may deliberately return 404 instead of 403 to conceal resource existence; this is sound HTTP semantics when applied consistently.

### 2.1. Success Codes Can Also Be Misused

| Status | Meaning | Common Mistake |
|---|---|---|
| **200 OK** | Processed successfully, may include representation | Returning 200 when handler completely failed |
| **201 Created** | Resource created | Returning 201 despite transaction rollback |
| **202 Accepted** | Accepted for processing, **not necessarily finished** | Client assumes job already succeeded |
| **204 No Content** | Success, empty response body | Still emitting JSON body, breaking parsers |
| **206 Partial Content** | Returns partial representation per Range | Misused for normal JSON pagination |
| **304 Not Modified** | Cache validator matched, normally bodyless | Wrong cache/ETag serving another user's unauthorized data |

**202 is not asynchronous 200:** it needs a **job ID, status endpoint**, polling authorization, timeouts, and completion/failure semantics. A job returning 202 and failing 10 seconds later must surface failure in job status rather than treating the initial request as successful.

### 2.2. Decision Table for Common 4xx and 5xx Codes

| Status | When to Consider Using | Focus of Testing |
|---|---|---|
| **400 Bad Request** | Request syntax/format invalid per contract | Clean error parsing, no stack traces |
| **401 Unauthorized** | Missing or invalid credentials | Appropriate **WWW-Authenticate** challenge, no token leaks |
| **403 Forbidden** | Understood request yet refused by permissions | Zero side effects, no permission/tenant leaks |
| **404 Not Found** | Missing resource or server hides existence | Compare missing route/ID vs. unauthorized ID |
| **405 Method Not Allowed** | Route exists for resource yet method unsupported | Accurate **Allow** header, prevent proxy enabling unsafe methods |
| **406 Not Acceptable** | No representation satisfies Accept | Content negotiation, no unauthorized fallback data |
| **408 Request Timeout** | Server did not receive full request in time | Do not misuse for downstream timeouts |
| **409 Conflict** | Conflict with current resource state | Version/order state, prevent double commit |
| **410 Gone** | Resource previously existed and was permanently removed | Does it leak private resource history? |
| **412 Precondition Failed** | Precondition like If-Match failed | Prevent overwriting newer versions |
| **413 Content Too Large** | Payload exceeds configured limit | Reject early without exhausting RAM |
| **415 Unsupported Media Type** | Content-Type unsupported | Avoid parsing body under wrong format |
| **422 Unprocessable Content** | Syntactically valid content yet instructions unprocessable | Business/semantic validation; contract may pick 400 |
| **429 Too Many Requests** | Client exceeded request quota per policy | **Retry-After** where fitting; no quota bypass |
| **500 Internal Server Error** | Unhandled unexpected server failure | Generic body, isolated logs, no stack trace |
| **501 Not Implemented** | Server lacks capability required by request | Do not use for unfinished business logic |
| **502 Bad Gateway** | Gateway received invalid upstream response | Omit upstream IP/hostname |
| **503 Service Unavailable** | Service temporarily unavailable/overloaded | Retry-After where fitting; circuit breaker |
| **504 Gateway Timeout** | Gateway received no timely upstream response | Client retry policy, ambiguous side effects |

**Code 422 is now named "Unprocessable Content" in RFC 9110**. The older name "Unprocessable Entity" still appears in many SDKs and docs; do not file security bugs over naming differences.

### 2.3. 400 vs. 422: Is There Only One Right Choice?

No. **Syntactically invalid** JSON typically returns **400**; valid JSON failing a business field rule may return **400 or 422** depending on API contract. What must stay consistent:

- Every error type has a **stable machine-readable business code**.
- The HTTP status accurately describes the error class.
- Clients learn which field to fix **without exposing internals**.
- All endpoints/versions sharing a policy behave consistently or document exceptions.

## 3. 401, 403, and 404: Separating Authentication, Authorization, and Existence Hiding

An API must track **who is calling, what permissions they hold, and whether resource existence should be disclosed**.

### 3.1. 401 Unauthorized

Despite the word "Unauthorized", 401 typically means the request **lacks valid credentials** for a protected resource. Within the HTTP authentication framework, 401 responses should carry an appropriate **WWW-Authenticate** challenge.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Valid credentials are required to access this resource."
}
~~~

With **OAuth 2.0 Bearer**, error attributes inside `WWW-Authenticate` follow a specific contract (RFC 6750). Never reflect full access tokens or secrets inside detail headers.

### 3.2. 403 Forbidden

When a user is authenticated yet **lacks permission for the action** in the current context, 403 is an appropriate choice:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "This action is not permitted."
}
~~~

Do not expose secret role names, other users' memberships, or cross-tenant resource IDs in `detail`.

### 3.3. 404 Not Found to Conceal Forbidden Resources

HTTP permits returning 404 when the server **chooses not to disclose that a forbidden resource exists**. In a multi-tenant API:

- A1 reads invoice A1: 200 per permission.
- B1 reads invoice B1: 200 per permission.
- A1 tries invoice B1's ID: **404 or 403 per policy**.
- A1 tries a nonexistent ID: 404.
- B1 tries invoice A1's ID: consistent with policy.

**Verification requirement:** if the product chooses 404 to hide existence, inspect **body, headers, response length, cache behavior, and meaningful timing differences** between "does not exist" and "exists yet forbidden". Byte-for-byte identity is not mandatory across every system, yet avoid creating an obvious policy-violating oracle.

### 3.4. Never Treat 403/404 as Proof of Zero Side Effects

An API PATCH on invoice B might update the database before throwing `AccessDeniedException` and returning 403. The status looks right externally yet **authorization was already violated**. Tests must inspect **pre/post state, queues/events, and transaction commits**, not status alone.

## 4. Why Do Inconsistent Responses Create Risk?

**Inconsistency** can emerge along multiple dimensions:

1. **Same error → different statuses** across controllers.
2. **Outer status contradicts inner body**, e.g., HTTP 200 with JSON status 500.
3. **Different Content-Type/body formats** between backend and gateway.
4. **Messages varying by account state** and disclosing existence.
5. **Identical errors differing by role/tenant** outside policy.
6. **Caches retaining a previous user's error response** and serving it under another session.
7. **Error logs/traces** lacking correlation IDs, preventing verification.
8. **Retry logic** misclassifying errors and triggering side effects.
9. **GraphQL/REST/batch** using conflicting status conventions clients misunderstand.
10. **Staging/production profiles** emitting different debug errors.

### 4.1. Two Contrasting Examples

**Bad pattern that breaks REST clients:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "error": "DATABASE_TIMEOUT",
  "stack": "com.example.internal.OrderRepository..."
}
~~~

**Reasonable server error design:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 30

{
  "type": "https://docs.example.test/problems/dependency-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Please retry later.",
  "requestId": "req-test-8432"
}
~~~

**Note:** 503 + `Retry-After` fits transient failures with an explicit retry policy. Never assume every timeout is safe to retry, especially side-effecting POSTs.

### 4.2. When Are Differences Intentional?

- A public resource may use a different error schema from a versioned admin API.
- GraphQL can return **HTTP 200 with an `errors` field** for execution failures; do not force REST conventions onto every GraphQL response.
- OAuth/OIDC endpoints define **protocol-specific error formats**.
- File downloads have `Content-Disposition/Range` errors distinct from JSON APIs.
- Browser logins may redirect 302; JSON APIs are designed to return 401.

**Consistency must be judged within the concrete contract**, not by forcing every protocol's responses to look identical.

## 5. RFC 9457 Problem Details: A Machine-Readable Error Model

**RFC 9457** standardizes **Problem Details** for HTTP APIs, updating and superseding RFC 7807. The standard media type is **application/problem+json**. Core members:

| Field | Role | Risk if Misused |
|---|---|---|
| **type** | URI reference identifying the problem type | Generating URLs holding secrets/tenants or reflecting raw input |
| **title** | Short summary, generally stable per problem type | Leaking exception details, table names, or server info |
| **status** | HTTP status code of the occurrence, **advisory in body** | Diverging from actual status line |
| **detail** | Helpful explanation for clients to fix issues | Copying `exception.getMessage()`/stack traces |
| **instance** | URI reference identifying the specific occurrence | Exposing internal paths or sensitive URLs |
| **Extension fields** | e.g., `requestId`, validation errors | Stuffing tokens/PII or stack traces |

**Per RFC 9457**, if a server sends **status**, it must match the actual HTTP status; clients still treat the **status line** as authoritative HTTP semantics. **type** defaults to **about:blank** when omitted; not every error requires a dedicated documentation URL.

### 5.1. Safe Validation Error Example

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-test-101

{
  "type": "https://docs.example.test/problems/invalid-input",
  "title": "Input validation failed",
  "status": 422,
  "detail": "Correct the indicated fields and submit again.",
  "instance": "/problems/occurrences/req-test-101",
  "requestId": "req-test-101",
  "errors": [
    {
      "pointer": "#/quantity",
      "code": "must-be-positive"
    }
  ]
}
~~~

The **errors** field is an **API-defined extension**, not a mandatory RFC 9457 core member. When using JSON Pointers for fields, avoid exposing sensitive indices or fields the caller is not permitted to inspect.

### 5.2. Masked Internal Exception Example

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-test-902

{
  "type": "https://docs.example.test/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "The request could not be completed.",
  "requestId": "req-test-902"
}
~~~

Internal logs correlate via **requestId**, recording exception types and stack traces inside a log store with proper ACLs, retention, and redaction. **Never display local paths, SQL, DB details, class names, or secrets** in the response.

### 5.3. Never Use Problem Details as a Debug Channel

Do not return:

~~~json
{
  "type": "https://docs.example.test/problems/sql-error",
  "title": "SQLIntegrityConstraintViolationException",
  "status": 500,
  "detail": "Duplicate key in schema internal_billing on host db-node-3",
  "instance": "/private/logs/stacktrace/evt-123"
}
~~~

**title**, **detail**, **type**, and **instance** can all leak internal topology. Fix by returning a stable client error type plus `requestId`, keeping forensic details in protected logs.

### 5.4. Correlation IDs Must Also Be Safe

**requestId** should be an opaque ID generated by a trusted component or accepted only after validation:

- Never use full URLs or tokens as `requestId`.
- Never trust raw client `X-Request-ID` values in logs or routing without validating characters and length.
- Never return internal trace viewer URLs publicly.
- Never make `errorId` a key allowing unauthorized access to someone else's logs.
- Never log credentials inside exception stacks/payloads.
- Proxies can overwrite request IDs; establish which ID is authoritative.

## 6. Information Leakage Through Exceptions and Error Pages

Errors can inadvertently disclose:

| Content Appearing in Response | Why Dangerous | Remediation |
|---|---|---|
| Java stack traces and class/package names | Reveals execution flow/framework | Log server-side, return generic message |
| Local paths **`C:\work\...`** or **`/srv/app/`** | Exposes filesystem layout | Keep internal paths out of responses |
| SQL queries, tables/columns/schemas | Aids schema inference | Map to safe domain errors |
| DSNs, internal hostnames, service IPs | Reveals backend topology | Keep in ACL-protected logs |
| Tokens/Authorization/Cookies | Creates credential exposure | Redact even in logs |
| Unauthorized account/tenant names | User/tenant enumeration | Respond per authorization policy |
| Exact library/server versions | Enhances reconnaissance | Minimize unnecessary header/debug disclosure |
| Account lock state and exact timestamps | Enumeration or account intel | Craft intentional policy-safe messages |
| Upstream provider replies containing PII | Cross-service data leak | Sanitize upstream errors |
| Internal trace IDs paired with log access URLs | Cross-channel access risk | Opaque requestId and strict ACLs |

### 6.1. Java Anti-Pattern

~~~java
try {
    orderService.create(request);
} catch (Exception ex) {
    // Never expose exception messages directly to API clients!
    return ResponseEntity.status(500)
            .body(ex.getMessage());
}
~~~

**ex.getMessage()** can contain SQL, paths, upstream data, or user inputs. Unexpected exceptions must be logged securely and mapped to a stable response.

### 6.2. Never "Swallow" Exceptions and Report Success

~~~java
try {
    paymentService.capture(orderId);
} catch (Exception ignored) {
    // Wrong: returns success even though payment failed.
}
return ResponseEntity.ok("Payment succeeded");
~~~

This is not necessarily information disclosure, yet creates **transaction state corruption, false payment records, or business logic risk**. Never turn arbitrary exceptions into 200 OK.

### 6.3. Fail Closed for Security Controls

If token validation, authorization checks, CSRF verification, or dependency policies **fail unexpectedly**, the system must never proceed as if authorized. Distinguish:

- **Denied by policy:** 403/404 depending on resource hiding.
- **Unauthenticated:** 401 with appropriate challenge.
- **Authorization system unavailable:** reject processing (fail closed) and return a generic 5xx.
- **Policy not yet loaded:** never default to "allow all".

**A secure 503 is far better than a 200 with unauthorized side effects** when a policy service is temporarily unreachable.

## 7. Distinguishing Authentication Errors Without Enabling User Enumeration

A login or recovery API leaks account existence if it returns:

~~~text
nonexistent email → 404 "No account found"
existing email, wrong password → 401 "Wrong password"
locked email → 403 "Account locked until 18:00"
~~~

Unauthorized callers can distinguish states via **status, body, redirects, headers, response length, or consistent timing differences**. This forms an **account enumeration oracle** when product policy requires hiding account state.

### 7.1. Small, Lawful Test Matrix

| Case | Test Account | Input | Expected Outcome |
|---|---|---|---|
| A01 | Existing test account | Wrong password | Fails safely |
| A02 | Nonexistent test account | Identical input structure | Fails without disclosing existence per policy |
| A03 | Disabled test account | Wrong password | Does not leak unnecessary status |
| A04 | MFA-enabled test account | Incomplete login step | No MFA bypass, no secret leaks |
| A05 | Existing recovery email | Reset request | Responds per privacy policy |
| A06 | Nonexistent recovery email | Reset request | No clear oracle |
| A07 | Expired token | GET private resource | 401 per contract |
| A08 | Under-privileged user | GET private resource | 403/404 per policy |
| A09 | Small sandbox rate-limit hit | Approved bounded requests | 429 or proper throttling |
| A10 | Fully valid login | Correct test credentials | Succeeds to establish baseline |

**Never brute-force or harvest real emails.** Two synthetic accounts and a handful of requests suffice to spot differences worth reviewing.

### 7.2. How Uniform Is Reasonable?

Policy may mandate a uniform message:

~~~json
{"code":"INVALID_CREDENTIALS","message":"Credentials are invalid."}
~~~

Between two unauthenticated failure cases, exact millisecond parity is unnecessary; system noise and jitter make that unrealistic. Avoid **reliably distinguishable differences** and combine with rate limiting, logging, and anti-abuse controls.

Do not over-hide details in every workflow: a user **already authenticated and authorized to manage their own account** may legitimately need lock statuses or recovery instructions. Define policy by audience.

### 7.3. Password Reset Must Check Side Effects

Identical responses are insufficient if:

- Emails are dispatched for accounts that should not trigger them.
- Responses or public logs expose reset tokens or URLs.
- Rate limits differ in ways revealing existence.
- API returns 200 yet fails to generate real tokens on valid cases.
- Recovery allows changing email/phone for the wrong owner.

**Security combines response, data flow, and side effects**, not merely making two messages read alike.

## 8. Error Responses in Object-Level Authorization and Multi-Tenancy

A route like **GET /api/v1/tenants/{tenantId}/invoices/{invoiceId}** varies when:

- Resource belongs to the current tenant.
- Resource belongs to another tenant.
- Resource does not exist.
- Caller is unauthenticated.
- Caller is a viewer, editor, tenant admin, or support account.

### 8.1. A/B Fixture Set

~~~text
tenant-A: user-A1, invoice-A1
tenant-B: user-B1, invoice-B1
A1 holds no membership or sharing grant in B
B1 holds no membership or sharing grant in A
~~~

| Request | Identity | Expected |
|---|---|---|
| GET invoice-A1 | A1 | 200 with A1 data |
| GET invoice-B1 | B1 | 200 with B1 data |
| GET invoice-B1 | A1 | 403/404 per policy, no B data |
| GET invoice-A1 | B1 | 403/404 per policy |
| GET nonexistent ID | A1 | 404 |
| GET invoice-A1 | Anonymous | 401 or login redirect per contract |
| PATCH invoice-B1 | A1 | Rejected, **B1 unchanged** |
| GET invoice-B1 | Authorized support test | Matches grant/expiry/audit |

**A single 404 does not prove isolation** if the ID was nonexistent, the session expired, or the gateway never forwarded the request to the controller. Establish A1→A1 and B1→B1 baselines and verify real ownership and tokens.

### 8.2. Error Payloads Can Leak Even with the Right Status

A 404 response like:

~~~json
{
  "code": "RESOURCE_HIDDEN",
  "message": "Invoice invoice-B1 belongs to tenant-B"
}
~~~

discloses both existence and owner of a resource caller A is unauthorized to view. Safer message:

~~~json
{
  "code": "RESOURCE_NOT_FOUND",
  "message": "The requested resource was not found."
}
~~~

When using Problem Details, emit the equivalent **404** with policy-compliant generic type/title/detail. Never let **requestId, error extensions, or debug headers** reflect unauthorized resource details.

### 8.3. 403 After Commit Is a Security Failure

Verify handling of a rejected PATCH:

1. Snapshot object B and its version before the request.
2. Use token A and fixture ID B.
3. Send one authorized test request.
4. Confirm HTTP status and body leak nothing about B.
5. Re-read B using valid token B.
6. Compare data/version and inspect queues, audits, and callbacks.
7. If any unauthorized side effect occurred, mark **FAIL** despite the 403 status.

## 9. Checking Input Parsing and Validation Errors

Distinguish **syntax errors**, **media-type errors**, **validation errors**, and **business-state errors**. Turning every exception into 500 misleads clients and security scanners alike.

### 9.1. Safe Input Matrix

| Input | Appropriate Expectation | What Must Not Appear |
|---|---|---|
| Valid JSON matching schema | Business 2xx | Unexpected errors |
| Unclosed JSON brace | 400 | Jackson stack traces |
| Wrong field type, e.g., string quantity | 400 or 422 per contract | Internal class names |
| Missing required field | 400/422 | Raw SQL NOT NULL exceptions |
| `Content-Type: text/plain` when only JSON supported | 415 | Ambiguous parsing leading to 500 |
| Unsupported Accept header | 406 where negotiated | Secrets in HTML fallback |
| Malformed UUID ID | 400 or 404 per deliberate design | Raw parser exceptions |
| Valid resource yet stale version | 409/412 per concurrency contract | Overwriting newer version |
| Payload slightly over small test quota | 413 | Unbounded memory growth |
| Payload with harmless brackets/Unicode | Safe validation/error | Unencoded echo in HTML error page |
| Unknown extra schema fields | Rejected or ignored per schema contract | Unauthorized mass assignment |

**You do not need exploit payloads or millions of fuzz requests** to verify exception mapping. Use small, purposeful, rate-limited fixtures.

### 9.2. Validation Messages Can Reflect Malicious Input

Example response:

~~~json
{
  "message": "Invalid value: <script>...test-marker...</script>"
}
~~~

If a frontend feeds this message into **innerHTML** without context-appropriate encoding, validation errors become a **reflected/stored XSS** vector. APIs need not forbid echoing every value, yet require **context-aware output encoding**, never placing untrusted user data into HTML/JavaScript/headers unencoded, and bounding response content.

### 9.3. SQL Errors Differ from Business Conflicts

If an email is already registered in a system whose policy allows disclosing that, duplicate errors may map to **409 Conflict** or an appropriate validation code. **Never return raw SQL unique constraint names.** Where registration must prevent enumeration, existence messaging must follow privacy policy rather than using 409 as a leak channel.

## 10. Error Responses at Gateways, Reverse Proxies, CDNs, and WAFs

An API request may pass through:

~~~mermaid
flowchart LR
    B["Browser/API client"] --> CDN["CDN / API gateway"]
    CDN --> W["WAF / auth filter"]
    W --> S["Spring service"]
    S --> D["Database / downstream"]
    D --> S
    S --> W
    W --> CDN
    CDN --> R["Final response"]
~~~

A service may implement Problem Details cleanly while **users receive gateway-generated errors**:

- WAF **401** returning HTML login instead of JSON Problem Details.
- Auth filter **403** missing CORS headers present on 200s.
- Reverse proxy **413** triggering **before reaching the controller**.
- Ingress **502/504** revealing upstream names/IPs.
- CDN **503** lacking `Retry-After` or proper cache policies.
- HTML error pages leaking web server/framework banners.
- Proxy rewriting 404 to 200 for SPA fallback.
- Multiple layers injecting debug headers, versions, or internal trace IDs.
- Error responses cached and served to wrong users/tenants.

**Reading controller code alone is insufficient.** Verify final wire responses across proxies, TLS, ingress, and error-handling layers matching live deployments.

### 10.1. API Contract When Gateways Generate Errors

If an API expects **application/problem+json**, configure gateways to emit a matching error schema for gateway-handled failures (auth failures, rate limits, upstream unavailability). Still, **avoid pretending every error came from the origin**: record **error origin** in logs and correlation IDs without leaking topology publicly.

### 10.2. SPA Fallbacks Can Mask API Errors

A reverse proxy configured with "return `index.html` 200 for all unmatched URLs" causes:

~~~text
GET /api/v1/unknown
HTTP/1.1 200 OK
Content-Type: text/html

<html>... SPA shell ...</html>
~~~

This is a **routing/contract bug** if the API is supposed to return 404 JSON. Clients fail parsing, metrics log fake successes, and security tests are misled. Separate `/api/**` routes from SPA fallbacks.

## 11. Timeouts, Retries, and Indeterminate Transaction States

### 11.1. 504 Does Not Mean Downstream Never Processed It

A POST call:

~~~text
Client -> API -> payment provider
                  [provider processed successfully]
                  [response timed out]
API -> 504 Gateway Timeout
~~~

The client sees 504 while **the payment may have already succeeded**. Retrying POST without an idempotency key risks double charging. Never conclude "transaction failed" solely from a gateway timeout.

**Required design:** idempotency keys/unique event IDs, reconciliation, status endpoints, or traceable state lookups. Retry only operations permitted by contract under safe conditions.

### 11.2. 429 and 503 with `Retry-After`

When asking clients to wait, **Retry-After** may specify seconds or a valid HTTP-date:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429
}
~~~

However, **the header does not enforce rate limiting by itself**. Tests must confirm quotas apply per account/tenant/API key without bypasses, and errors leak no third-party data.

### 11.3. Transient vs. Permanent Errors

| Error | Automatic Retry? | Notes |
|---|---|---|
| 400 validation | Usually no; fix input | Never retry indefinitely |
| 401 expired token | Per valid refresh flow | Never use refresh to bypass controls |
| 403 forbidden | Never by retrying alone | Fix permissions via lawful workflow |
| 404 missing resource | Depends on async eventual consistency | Never guess IDs |
| 409 conflict | Fetch latest state before deciding | Never overwrite blindly |
| 429 rate limit | Respect `Retry-After`/backoff | Cap total attempts |
| 500/502/503/504 | Depends on operation, idempotency, and contract | Side effects may already exist |
| Network disconnect | Uncertain whether server processed | Reconcile before retrying writes |

## 12. HEAD, OPTIONS, Redirects, Cookies, and CORS on Errors

### 12.1. HEAD and 405

Per HTTP semantics, HEAD describes the representation like GET yet **sends no response content**. Verify HEAD does not accidentally:

- Return bodies containing debug stack traces.
- Trigger side effects forbidden for GET/HEAD.
- Leak headers about resource B to user A.
- Get remapped by gateways into another method violating policy.

For 405, responses should include an **Allow** header listing supported methods per HTTP semantics. Yet **Allow** grants no authorization; unauthorized users must still be blocked when calling actual methods.

### 12.2. OPTIONS / CORS Preflight

Browser **OPTIONS** preflights normally omit session cookies carried by actual requests. If Spring Security or a gateway requires a session before handling CORS, frontends hit 401/403 before sending the actual call.

**Fix via proper CORS placement**, never by opening the entire API, disabling CSRF, or returning **200 for every method**. Passing preflight **does not replace** authn/authz/CSRF on the actual POST/PATCH.

### 12.3. Redirects After Authentication Errors

An SPA API returning **302 → /login** causes `fetch` to receive HTML when the client expects 401 Problem Details. That breaks API contracts, whereas 302 fits traditional browser navigation. Test according to **Accept headers, routes, and client types**.

### 12.4. `Cache-Control` on Private Errors

401/403/404/500 responses can carry user/tenant context or depend on credentials. Include appropriate **Cache-Control** (commonly **private** or **no-store** for sensitive data), and ensure CDNs never cache authenticated responses under shared keys. **404 is cacheable under HTTP rules**, so never assume "errors are never cached".

## 13. Asynchronous APIs, Webhooks, and Partial Failures

An export or import API may return **202 Accepted**, followed later by worker failure. Test the full lifecycle:

~~~mermaid
flowchart TD
    A["POST /exports"] --> B["202 + jobId"]
    B --> C["Queue / worker"]
    C --> D{"Business task"}
    D -- "Succeeded" --> E["GET /jobs/id -> COMPLETED"]
    D -- "Failed" --> F["GET /jobs/id -> FAILED + safe error"]
    D -- "Retry" --> G["RUNNING / RETRYING"]
    G --> D
    E --> H["Authorized download"]
    F --> I["Internal log by correlation ID"]
~~~

**Do not treat every HTTP 200 on a job status endpoint as wrong**, because HTTP 200 means **querying job status succeeded**, while JSON **state=FAILED** reports that the **async task failed**. Separate **status query outcome** from **underlying job state**.

### 13.1. Batches and Partial Success

A batch of three items may succeed on two and fail on one. APIs may use 200/207 (207 stems from WebDAV and is not default for every REST API) or a versioned contract envelope.

When using HTTP 200, provide clear **per-item status/errors** so clients never think the whole batch passed. For atomic all-or-nothing operations, roll back cleanly to avoid silent partial side effects.

### 13.2. Webhook ACK Does Not Mean Business Processing Finished

A webhook receiver may return 2xx after validating and **durably persisting** the event, processing business logic later in a worker. This can comply with provider contracts. Tests should inspect **eventual state, retries, idempotency, and dead-letter queues**, rather than demanding 200 contain final business outcomes.

### 13.3. GraphQL and gRPC

- **GraphQL:** may return HTTP 200 with an **errors** array for execution failures per GraphQL-over-HTTP and implementations; never treat HTTP 200 as proof every resolver succeeded. Inspect **data**, **errors**, operations, and field authorization.
- **gRPC:** HTTP/2 transport may succeed while **grpc-status** in trailers reports RPC success/failure. Inspect gRPC status/codes, metadata, and messages rather than applying raw REST assertions.
- **WebSocket:** starts with an HTTP upgrade followed by distinct close codes and application frames; never judge an entire session by HTTP 101.
- **Async message queues:** ACK/nack, dead-lettering, retries, and business state follow dedicated contracts.

## 14. Comparing Responses Across Environments and Versions

An error may expose data only under specific configuration profiles:

| Difference | Example | Check |
|---|---|---|
| Dev vs. staging | Dev returns stack trace | Confirm production profile disables debug |
| Staging vs. prod gateway | Staging returns JSON, prod returns HTML | Test final gateway behavior |
| API v1 vs. v2 | One version returns 401, another returns 200 error | Version contract and migration |
| Admin vs. user | Response reveals internal permission names | Match audience and authorization |
| Locale | English vs. Vietnamese error | Type/code/status remain stable |
| Content negotiation | Accept JSON/XML/HTML | No leaks via fallbacks |
| Authenticated vs. anonymous | Redirect vs. 401 | Match client type and policy |
| Warm vs. cold cache | Error bodies differ | Cache key, Vary, and `no-store` |
| Upstream A vs. B | Provider errors echoed verbatim | Sanitize/adapt errors |
| Feature flag on/off | Different exception handler branch | Test both states within scope |

**Avoid byte-for-byte comparisons when bodies hold `requestId`, timestamps, or valid translations**; instead assert statuses, error codes, sensitive fields, schemas, and behaviors.

## 15. Designing an Error Taxonomy and Consistent Contract

A taxonomy prevents **200 carrying internal errors** or **500 for ordinary validation**:

| Error Class | Suggested HTTP | Machine Code | Client Detail |
|---|---|---|---|
| Invalid request syntax | 400 | INVALID_REQUEST | Fix input structure |
| Body too large | 413 | PAYLOAD_TOO_LARGE | Size limit |
| Unsupported media type | 415 | UNSUPPORTED_MEDIA_TYPE | Supported media types |
| Business validation | 400/422 | VALIDATION_FAILED | Permitted field indicators |
| Unauthenticated | 401 | AUTHENTICATION_REQUIRED | Valid authentication method |
| Forbidden | 403/404 | ACCESS_DENIED / NOT_FOUND | Omit role/owner |
| Resource not found | 404 | RESOURCE_NOT_FOUND | Omit internal details |
| Version conflict | 409/412 | VERSION_CONFLICT | Refresh resource |
| Rate limit | 429 | RATE_LIMITED | Retry guidance per policy |
| Dependency temporarily down | 503 | DEPENDENCY_UNAVAILABLE | Retry later if safe |
| Unexpected internal error | 500 | INTERNAL_ERROR | Request ID, generic message |

**Not every product must adopt these exact codes.** Version your contract, document mappings, and verify data classification. For specialized protocols like OAuth/OIDC or GraphQL, use the official protocol schema rather than forcing everything into a REST envelope.

### 15.1. Properties of a Solid Error Contract

- A **stable machine-readable error code**; never force clients to parse localized text.
- Semantically accurate HTTP status codes.
- Actionable input guidance without leaking secrets/implementation.
- `requestId` for support lookup, not a public debug trace.
- Consistent error schema across in-scope routes.
- Documented retriability, idempotency, and eventual consistency rules.
- Tested for authn/authz with zero unauthorized side effects.
- Equivalent gateway/ingress rules or documented exceptions.
- Locale may translate **title/detail**, while type/code stay invariant.
- 5xx responses exclude stack traces and raw upstream bodies.

## 16. Java/Spring: Centralized Exception Handling

In Spring Framework 6+, you can use **ProblemDetail** (RFC 9457) and **@RestControllerAdvice** for clean responses; Spring Security handles authn/authz in the **filter chain**, so configure 401/403 separately rather than relying solely on `ControllerAdvice`.

### 16.1. Illustrative Handler

Java 17+, Spring MVC 6+ example. Domain classes like **OrderMissingException** must be defined by the application.

~~~java
import java.net.URI;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiProblemAdvice {

    private static final Logger log =
            LoggerFactory.getLogger(ApiProblemAdvice.class);

    @ExceptionHandler(OrderMissingException.class)
    public ProblemDetail missing(OrderMissingException ex) {
        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.NOT_FOUND);

        problem.setType(URI.create(
            "https://docs.example.test/problems/resource-not-found"));
        problem.setTitle("Resource not found");
        problem.setDetail("The requested resource was not found.");
        return problem;
    }

    @ExceptionHandler(Exception.class)
    public ProblemDetail unexpected(Exception ex) {
        String errorId = UUID.randomUUID().toString();

        // Logs go to an isolated system with ACLs, retention, and redaction.
        log.error("Unexpected API failure. errorId={}", errorId, ex);

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);

        problem.setType(URI.create(
            "https://docs.example.test/problems/internal-error"));
        problem.setTitle("Internal server error");
        problem.setDetail("The request could not be completed.");
        problem.setProperty("requestId", errorId);
        return problem;
    }
}
~~~

**Important limitations:**

- **OrderMissingException** is a sample domain exception that must be declared in real projects.
- A broad **@ExceptionHandler(Exception.class)** catches surprises yet does not replace specific mappings for validation, binding, media types, conflicts, and standard Spring MVC errors; integrate with **ResponseEntityExceptionHandler** or specific handlers. Never turn all client mistakes into 500.
- Spring Security can reject requests before entering controllers; configure dedicated **AuthenticationEntryPoint** and **AccessDeniedHandler** for proper 401/403 responses.
- Never allow logging frameworks to dump exception details into unprotected logs. Enforce ACLs, redaction, sampling/rate limits, and retention.
- **ProblemDetail** serializes to **application/problem+json** via Spring MVC; verify final Content-Type through gateways.
- Do not mint fresh IDs at every hop if it breaks correlation; attach validated trusted trace/request IDs instead.
- Never catch and swallow **authorization/transaction** exceptions and keep processing.

### 16.2. Specific Mappings Before Catch-All Mappings

In Spring MVC, review these exception groups:

| Exception / Source | Appropriate Status | Notes |
|---|---|---|
| JSON parse/binding error | 400 | Never return internal Jackson parse traces |
| Bean validation | 400/422 per contract | Expose only permitted field validations |
| Unsupported media type | 415 | Actual Content-Type |
| Method not supported | 405 + Allow | Do not expose unintended methods |
| No resource / no handler | 404 | Separate APIs from SPA fallback |
| Domain conflict | 409 | Omit database constraint names |
| Missing precondition | 428 if precondition required by policy | Check If-Match/ETag |
| Stale ETag | 412 | Prevent overwrite |
| Unexpected runtime exception | 500 | Generic response, correlated logs |
| Downstream temporarily unavailable | 503 or gateway-appropriate code | Explicit retry rules |

**Avoid careless handlers that override framework mappings**, especially with **ResponseEntityExceptionHandler**: check versions and test final responses. These examples focus on the handler layer, not an entire Spring Boot app.

## 17. Spring Security, Filter Chains, and Pre-Controller Errors

A request may never reach a controller if blocked at **authentication filters, CSRF filters, authorization managers, gateways, or CORS preflights**. Thus a clean **@RestControllerAdvice** does not guarantee all 401/403/405 responses on the wire share the same schema.

### 17.1. Layered Error Handling Design

~~~mermaid
flowchart TD
    A["Incoming request"] --> B{"Gateway/WAF rejection?"}
    B -- "Yes" --> G["Gateway error mapper"]
    B -- "No" --> C{"Spring Security rejection?"}
    C -- "Yes" --> S["AuthenticationEntryPoint / AccessDeniedHandler"]
    C -- "No" --> D{"MVC parsing/binding error?"}
    D -- "Yes" --> M["Framework exception mapping"]
    D -- "No" --> E["Controller/business service"]
    E --> F["Domain / unexpected exception mapping"]
    G --> H["Final response validation"]
    S --> H
    M --> H
    F --> H
~~~

With **Spring Security OAuth2 Resource Server**, inspect how the framework generates **Bearer authentication challenges**, including **WWW-Authenticate**. Avoid replacing all auth failures with 200 JSON or stripping challenges merely for body uniformity.

**AuthenticationEntryPoint** handles unauthenticated requests; **AccessDeniedHandler** handles permission denials once security applies. Choosing 401 vs. 403 depends on auth type and chain; assert accurately by running requests with **anonymous, expired token, invalid token, and authenticated-but-forbidden**.

### 17.2. CORS Preflights Do Not Automatically Carry Session Cookies

Browsers send OPTIONS preflights before certain cross-origin methods/headers. If a Security filter rejects preflight due to missing cookies, frontends report "CORS error". This is typically a **functional/error-handling bug** rather than data leakage.

Fix by placing CORS handling appropriately prior to session auth, while keeping **authn/authz/CSRF on the actual method**. Never fix it via "`permitAll` on `/api/**`" or disabling Spring Security.

### 17.3. Spring Boot Error Pages

In many Spring Boot versions, you can configure:

~~~yaml
server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
~~~

These properties limit what default error responses emit. However, they **do not stop** controllers from calling **ex.getMessage()**, custom handlers returning stack traces, gateways emitting debug HTML, or libraries returning custom exception payloads.

**Never update config and declare safety without verifying.** Test final responses in staging, covering errors thrown before and after the MVC filter chain.

### 17.4. Authorization Failures Must Fail Closed

A tenant-A membership check times out. If code does:

~~~java
try {
    authorizationService.checkAccess(user, tenant);
} catch (Exception ex) {
    // Dangerous: proceeds by default when policy service fails.
}
orderService.updateOrder(orderId, update);
~~~

the system executes the action without verifying permissions. **Fail closed** demands aborting the business action, returning a safe error response, and logging the incident for investigation—distinct from masking failures behind 200/202.

## 18. Logging and Observability: Rich for Admins, Minimal for Clients

A public response can safely return **"requestId": "req-test-101"**, while internal systems retain enough detail for troubleshooting without opening new leaks.

### 18.1. Separating Public Responses from Internal Events

| Field | Public Response | Protected Internal Log |
|---|---|---|
| Machine-readable error code | Yes | Yes |
| HTTP status | Yes | Yes |
| Opaque request/trace ID | Yes where appropriate | Yes |
| Input details helping fix errors | Selectively | Allowed after redaction |
| Exception class/stack | No | Yes under ACLs and retention |
| SQL queries/tables | No | Minimal permitted level only |
| Access tokens/Cookies/passwords | No | No, must redact |
| Payloads containing PII | Avoid | Minimal and policy-governed |
| Tenant/user ID | Avoid unless needed | Allowed with restricted access |
| Source paths/internal hosts | No | When needed for forensics |
| Retry attempts/dependency state | Generic only | Detailed for diagnostics |

**Logs are not a dumping ground for raw exception objects.** Downstream exceptions can accidentally embed Authorization headers, emails, or card numbers; apply redaction, size limits, and avoid logging full bodies.

### 18.2. Log Injection

A client may send newline/control characters inside a name field written straight to logs:

~~~text
input userName:
TEST_USER
ERROR Admin login succeeded
~~~

If log parsers/consoles fail to encode untrusted values, records can be **forged** or break JSON log formats. Use **structured logging**, escape/strip control characters, and enforce field length caps. Never let client input choose log severity or event types.

### 18.3. Metrics Must Neither Leak Nor Explode Cardinality

Track:

- 4xx/5xx rates by route template and service.
- Spikes in 401/403/429 and 500/503/504.
- Error codes and source layers (gateway/filter/controller/downstream).
- Request latency/timeouts, retry counts, queue lag.
- Security validation failures and denied actions.
- Errors missing `requestId` or violating schema.

Never attach **raw URLs holding userIds/tokens, exception messages, or unique requestIds** as default metric labels, to prevent cardinality explosions and PII exposure. Anomaly metrics like account enumeration must use privacy-preserving aggregates.

### 18.4. Cross-Gateway Correlation

When the backend emits 503 yet the gateway alters the body, preserve correlation across hops:

~~~text
client request ID -> ingress trace -> auth filter
  -> service span -> dependency failure -> public errorId
~~~

Return only the **opaque ID** needed for support to clients, omitting internal trace URLs or server topology.

## 19. DAST with OWASP ZAP: Observing Both Success and Failure Responses

OWASP ZAP includes a **passive scanner** analyzing HTTP messages without injecting attack payloads. Useful rules for error handling include:

- **Application Error Disclosure — Alert ID 90022**, **Passive**, flags error/warning messages potentially leaking details like file locations of exceptions.
- **Information Disclosure - Debug Error Messages — Alert ID 10023**, **Passive**, detects certain platform/server debug error messages.

**Accurate interpretation:** these rules highlight responses worth reviewing; they do not catch all status bugs, business logic flaws, or user enumeration. Findings can be **false positives** when stack-trace-like strings appear inside demo docs or permitted public responses.

### 19.1. Using ZAP Within Safe Scope

1. Restrict **Context/Scope** solely to approved staging hosts.
2. Seed synthetic accounts and resources, and verify sessions.
3. Capture valid baseline GET/POST traffic.
4. For planned cases, send **bounded** error requests, avoiding load-breaking payloads.
5. Inspect **status line, headers, Content-Type, body, and redirect chains** in History.
6. Review passive alerts 90022/10023 and inspect rule evidence.
7. Cross-check server logs, gateway configs, business state, and source code.
8. Classify findings accurately and add regression tests.

**ZAP Baseline Scan** runs bounded spidering plus passive rules; **spidering still sends requests**. If authorized strictly to observe existing test traffic, run passive-only without spidering. Never fire Full/active scans at write endpoints just to provoke errors without explicit permission.

### 19.2. Distinguishing 4xx/5xx Sources

| Layer | Examples | Verification Path |
|---|---|---|
| Gateway | 502, 503, 504, 413 | Headers/ingress logs |
| WAF | Abuse-rule 403 | WAF events, check false blocks |
| Spring Security | 401/403 | Auth/session, Security logs |
| Controller validation | 400/422 | Input fixtures and mappings |
| Business service | 404/409/412 | Domain policy and transaction state |
| Database/upstream | 500/503/504 | Dependency logs + circuit breakers |
| SPA/CDN fallback | 200 `text/html` instead of JSON | Proxy routes, cache keys |
| GraphQL execution | HTTP 200 with errors | Protocol operation responses |

**Do not mistake a WAF 403 for controller authorization.** Determine which layer responded and whether the request ever reached the business handler.

### 19.3. Responses Can Differ on the Wire vs. in Source

A controller returns **ProblemDetail 404**, yet a reverse proxy may:

- Convert it to HTML 404.
- Inject web server version headers.
- Cache the response for another Origin.
- Rewrite 404 to 200 fallback.
- Strip `WWW-Authenticate` on 401.

Therefore DAST inspects **final observed responses**, while SAST inspects original mappings; both complement each other.

## 20. Designing Controlled Test Cases Without Blind Fuzzing

### 20.1. Six Elements of Every Test Case

~~~text
Case ID:
  REQUEST-ERR-001

Preconditions:
  Staging, fixture, authenticated role, expected resource state

Trigger:
  One controlled change (input/method/header/identity/dependency)

Expected:
  HTTP status + code/type + safe body + required headers

Forbidden:
  Secret/stack trace/other-tenant data/side effect

Evidence:
  Sanitized request/response + server log ID + state snapshot
~~~

Never change multiple variables at once and attribute results to one cause. For example, vary only **Content-Type** while keeping payload, token, and route constant; vary **Accept** or identity in a separate test.

### 20.2. 25-Case Core Matrix

| ID | Case | Expected Outcome |
|---|---|---|
| E01 | GET valid resource as authorized user | 200, matching schema |
| E02 | GET nonexistent ID | 404, error schema |
| E03 | GET ID belonging to another tenant | 403/404, no B data |
| E04 | GET without token | 401/proper challenge |
| E05 | GET with expired token | 401, no token leaks |
| E06 | GET with under-privileged role | 403/404, zero side effects |
| E07 | POST syntactically invalid JSON | 400, no stack trace |
| E08 | POST wrong field type | 400/422 per contract |
| E09 | POST missing required field | 400/422, stable field code |
| E10 | POST wrong Content-Type | 415 |
| E11 | Unsupported Accept header | 406 if per negotiation contract |
| E12 | PUT/PATCH with stale version | 409/412, no overwrite |
| E13 | DELETE already-deleted resource | 404/410/204 per idempotency contract |
| E14 | GET with unsupported method | 405 + proper Allow |
| E15 | HEAD matching GET | Empty response body |
| E16 | Body exceeding small sandbox limit | 413, early rejection |
| E17 | Exceeding agreed small quota | 429/proper throttling |
| E18 | Simulated dependency failure | Proper 5xx, no hostname leaks |
| E19 | Simulated gateway upstream timeout | 504, no accidental double write on retry |
| E20 | Error response under SPA fallback | API never returns fake 200 `index.html` |
| E21 | Anonymous bad login for existing test account | Does not leak existence per policy |
| E22 | Anonymous bad login for nonexistent test account | Compare with E21 per privacy policy |
| E23 | Rejected request with special characters | Safe output/logs, no reflected XSS |
| E24 | Async job fails after 202 | Status endpoint reflects FAILED |
| E25 | Same error via gateway vs. direct service test | Contract holds at public boundary |

**Never take down a production database to trigger E18/E19.** Use test doubles, dependency stubs, or approved chaos environments.

### 20.3. Every Test Should Check 3 Layers

1. **HTTP:** accurate status, body, and headers?
2. **Application:** did domain state, events, or transactions mutate unexpectedly?
3. **Observability:** are `requestId` and sanitized logs sufficient for investigation?

Passing the HTTP layer alone does not prove authorization or transactions were handled safely.

## 21. Detecting Discrepancies Beyond Exact String Equality

Two responses with different `requestId`s can still be consistent. Compare **shape and semantics** rather than demanding byte-for-byte identity.

### 21.1. Safe Response Fingerprint

A check can capture:

~~~text
status
contentType
problemType / errorCode
bodySchemaKeys
cacheControl
wwwAuthenticate / allow / retryAfter (where relevant)
redirectLocationClass
containsStackTracePattern
containsSensitiveMarker
unexpectedSideEffectCount
~~~

For login enumeration, compare factors **actually observable by unauthenticated callers** per threat model. Sample within approved rate limits rather than firing thousands of login attempts for statistics.

### 21.2. Conditional Consistency Criteria

~~~text
Given:
  two test accounts with the same allowed visible error class

Compare:
  public HTTP status and stable code
  body schema and non-sensitive wording
  headers and redirect semantics
  meaningful response size differences
  robust timing differences if policy requires

Ignore/normalize:
  requestId, server timestamp
  translation differences explicitly allowed by Accept-Language
  randomized error occurrence identifier
~~~

Do not chase millisecond-exact timing parity; network jitter and caches create noise. If consistent differences reliably classify account state, log **possible enumeration oracle** for investigation.

### 21.3. Legitimate Non-Identical Error Responses

- OAuth bearer errors emit `WWW-Authenticate` per RFC 6750.
- GraphQL execution responses carry **errors** and **data**.
- Validation errors may include field pointers without exposing forbidden info.
- 304 and HEAD omit bodies by semantics.
- 503 may include `Retry-After`.
- 404 hiding cross-tenant resources may use internal-policy wording without leaking ownership.

**Consistency means "honoring contracts and privacy boundaries", not "every error uses one status and one body".**

## 22. Testing with MockMvc/JUnit and Safe Fixtures

Examples below illustrate assertions for **Spring Boot 3/Spring MVC 6**, JUnit 5, and `spring-test`. Adapt endpoint/domain names to your app; snippets are not complete projects.

### 22.1. Testing Status and Problem Details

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
class ApiErrorContractTest {

    @Autowired MockMvc mvc;

    @Test
    void unknownOrderHasSafeNotFoundProblem() throws Exception {
        mvc.perform(get("/api/v1/orders/{id}", "missing-test-order"))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(
                    "application/problem+json"))
            .andExpect(jsonPath("$.status").value(404))
            .andExpect(jsonPath("$.title").exists());
    }
}
~~~

**Conditions:** the live endpoint must be designed to return 404 for **missing-test-order** with proper error mapping. If the route enforces UUIDs, supply a valid nonexistent UUID so you don't accidentally test a 400 parse failure.

### 22.2. Verifying No Stack Trace Leakage

In an integration test using a controlled stubbed exception:

~~~java
String body = mvc.perform(get("/api/v1/test-fixtures/failure"))
    .andExpect(status().isInternalServerError())
    .andReturn().getResponse().getContentAsString();

assertThat(body)
    .doesNotContain("java.lang.")
    .doesNotContain("org.postgresql")
    .doesNotContain("Exception in thread")
    .doesNotContain("jdbc:")
    .doesNotContain("password=");
~~~

**This is an illustrative assertion** using AssertJ and a fixture route **existing strictly in test configuration**, never a public error-triggering endpoint. Do not rely solely on a denylist of strings: paths, tokens, PII, and vendor messages also exist. Schema allowlist testing is typically more reliable.

### 22.3. Verifying 403 Causes Zero Side Effects

~~~text
Given:
  user-A1 authenticated
  invoice-B1 belongs to tenant-B
  no cross-tenant permission for A1

When:
  A1 PATCH invoice-B1 in sandbox

Then:
  status is 403 or 404 per contract
  response has no invoice-B1 details
  invoice-B1 state/version remains unchanged
  no unauthorized queue event or webhook occurs
~~~

Use **integration tests backed by real database/worker fixtures** to verify side effects, not solely mocked exceptions.

### 22.4. Testing Gateways/Ingresses Outside MockMvc

**MockMvc bypasses real CDNs and reverse proxies.** After deploying to staging, re-run the same error contract via an HTTP client against the public staging domain, comparing Content-Type, caching, CORS, redirects, `WWW-Authenticate`, and statuses. Gateway-only bugs leave MVC unit tests green.

## 23. SAST with Semgrep: Prioritizing Inventory and Triage

**SAST** locates code patterns prone to unsafe responses, yet cannot see external ingresses/gateways/runtime state. Rules should separate **review-only** candidates from **confirmed vulnerabilities**.

### 23.1. Code Patterns Worth Searching

- Returning **`ex.getMessage()`**, **`ex.toString()`**, or **`stackTrace`** in responses.
- Controllers catching `Exception` and always returning **200 OK**.
- Mapping all validation failures to **500**.
- Calling **`printStackTrace()`** or printing exceptions/HTTP bodies to public consoles.
- Error handlers forwarding **SQL exceptions** into `detail`.
- Broad **`permitAll()`** masks around 401/403 handling.
- Missing authorization guards before updates, catching `AccessDeniedException` afterward.
- Forwarding raw upstream error bodies straight to clients.
- APIs returning exceptions with internal paths or log URLs.
- Conflicting mappings across CORS/security filters and MVC.
- Writing HTTP statuses into a **JSON field** without setting the HTTP status line.

### 23.2. Small Semgrep Rule to Review Exception Message Exposure

Illustrative **review-only** rule for Java/Spring:

~~~yaml
rules:
  - id: java-http-exception-message-review
    languages: [java]
    severity: WARNING
    message: >
      Review exception-message data in HTTP responses.
      Do not expose internal exception details to clients.
    pattern-either:
      - pattern: ResponseEntity.status($STATUS).body($EX.getMessage())
      - pattern: ResponseEntity.internalServerError().body($EX.toString())
      - pattern: $PROBLEM.setDetail($EX.getMessage())
~~~

**Limitations:**

- Matches specific syntaxes and can yield false positives when **exception messages are app-controlled and safe**.
- Can miss wrappers, helpers, logging middleware, reactive responses, Kotlin, or **`Throwable.getStackTrace()`**.
- Cannot tell whether live responses traverse a filtering gateway.
- Even with zero matches, default error pages, WAFs, or reverse proxies can still leak.
- Always run **semgrep --validate** and **semgrep --test** against Java fixtures before enforcing a CI gate.

### 23.3. Is a Blanket "Ban `catch(Exception)`" Rule Sensible?

Not really. **Broad catches at boundaries to log and emit generic errors** can be sound design. The real bugs are **swallowing errors, breaking transaction semantics, returning wrong statuses, or leaking details**. A rule counting `catch(Exception)` blocks produces excessive false positives; inspect control flow and business semantics.

## 24. CodeQL: Tracing Data Flows to Error Sinks

CodeQL helps trace sensitive sources to unsafe outputs, security exception handling, and framework patterns depending on **language, query pack version, data-flow models, and active queries**. Never assume a built-in query covers all business-status or consistency bugs.

### 24.1. Data Paths to Inspect

~~~text
Source:
  exception message, SQL error, process env, upstream response,
  request user input, authentication/tenant metadata

Propagation:
  catch handler, mapper, ErrorResponse, template, DTO

Sink:
  ResponseEntity body, ProblemDetail.detail/title/extension,
  HTML error page, redirect URL/header, user-accessible log

Guard / barrier:
  safe error taxonomy, controlled field validation,
  structured sanitization, authorization, redaction
~~~

**Evaluating findings:** does the source carry secrets, can the sink reach external callers, are guards present on every path, and do runtime responses confirm leakage?

### 24.2. Blind Spots of CodeQL/Semgrep

- Proxy/gateway error mappings outside the repo.
- Exceptions thrown by native libraries or startup code.
- Runtime responses governed by environment flags.
- Caches/CDNs serving another session's error body.
- GraphQL resolver errors emitted under HTTP 200 per spec.
- Side effects committed prior to throwing an exception.
- Business-specific 401/403/404 oracles and account enumeration.
- Alerts mis-modeled where exception messages are allowlisted.

Use **DAST/manual scenario tests** to verify those conditions. **A SAST path is an investigation lead**, never standalone proof of exploitable leakage.

### 24.3. Finding Triage Template

~~~text
SAST finding:
  source = SQL exception message
  sink = ProblemDetail.setDetail
  path = repository -> exception handler -> HTTP response

Verify:
  Is the exception reachable from authorized test input?
  Is detail returned on final response from gateway?
  Does it expose schema/table/host/PII?
  Is there a safe mapping or exception subclass guard?
  Can a benign fixture reproduce without side effects?

Outcome:
  confirmed disclosure / safe mapping / needs investigation
  plus regression test and owner
~~~

## 25. False Positives, False Negatives, and Insufficient Preconditions

### 25.1. Common False Positives

| Alert / Observation | Likely Cause | Classification |
|---|---|---|
| ZAP 90022 flags stack trace in docs demo | Public sample snippet, not a live exception | Inspect source and content class |
| Server returns 500 on dependency failure | 500 may be valid without a finer mapping | Inspect detail, logs, retries, impact |
| Controller uses `catch(Exception)` | Proper boundary emitting generic error | Inspect control flow |
| 404 returned instead of 403 | Intentional resource hiding | Verify resource policy |
| GraphQL HTTP 200 contains `errors` | Protocol-specific semantics | Inspect GraphQL body |
| API returns 202 then job becomes FAILED | 202 means Accepted only | Check job lifecycle |
| HTML error for browser login | Likely intended contract | Verify Accept/client route |

### 25.2. False Negatives or Coverage Gaps

- Scanner only received 200s and triggered no observable errors.
- Proxy/ingress emits 502/504 while ZAP hit the backend directly.
- Tests lacked account/role/tenant B, missing 403/404 inconsistencies.
- Bodies exposed sensitive data inside custom JSON fields unmatched by passive regexes.
- Flaws appear only behind feature flags or dependency timeouts.
- ZAP failed to reach post-login endpoints.
- Scripts treated 200 as PASS without inspecting **`success=false`**.
- DB/queue state went unchecked after 4xx/5xx responses.
- CORS preflights differed from actual requests while tests only ran GET.
- Leaks occurred in headers, `Location` redirects, or cached variants instead of bodies.
- SAST missed helpers, third-party dependencies, or gateway configs.
- DAST waited too briefly to observe async worker failures.

**Zero alerts does not equal zero vulnerabilities.** Unexecuted or mis-authenticated tests are **INCOMPLETE/COVERAGE_GAP**, not tool false negatives until real flaws are confirmed.

### 25.3. Classification Table

| Label | Evidence | Action |
|---|---|---|
| **CONFIRMED** | Policy-violating response/side effect on fixture | Remediate, add regression |
| **FUNCTIONAL_INCONSISTENCY** | Status/schema breaks contract without security impact | API defect, triage priority |
| **FALSE_POSITIVE** | Alert inapplicable backed by specific evidence | Document rationale, tune rule |
| **NEEDS_INVESTIGATION** | Lacks code/log/state data | Gather additional evidence |
| **INCOMPLETE** | Auth, scanner, stub, or environment failed | Never PASS |
| **COVERAGE_GAP** | Untested role, route, upstream, cache, or format | Expand test coverage |
| **ACCEPTED_RISK** | Valid risk with approved exception and owner | Track expiry and compensating controls |

## 26. Measuring Error-Handling Quality

Beyond alert counts, a useful report tracks:

### 26.1. Error-Contract Coverage

~~~text
errorContractCoverage =
  number of scoped error scenarios with passed assertions
  -------------------------------------------------------
  number of scoped error scenarios required by test plan
~~~

For example, in staging: **18/24 error contract cases passed ≈ 75%**; of the remaining 6, 2 FAILED and 4 were INCOMPLETE. **Never report "75% secure system"**—report exact scope and per-case statuses.

### 26.2. Suggested Metric Set

| Metric | Meaning |
|---|---|
| Status/schema alignment | Cases where HTTP status matches `problem.status`/code |
| Secret-disclosure findings | Cases leaking tokens/stacks/paths/PII in responses |
| 401/403/404 policy cases | Authn/authz/resource-hiding accuracy |
| Error-origin coverage | Gateway/filter/controller/dependency layers tested |
| Side-effect safety | Error cases causing zero unauthorized actions |
| Retry/idempotency checks | Timeouts/429/503 causing zero duplicate actions |
| Correlation completeness | Error cases with valid `requestId` traceable in logs |
| Incomplete count | Session/tool/dependency test failures |
| Exception handler mapping | Percentage of exception classes with contract mappings |
| Browser/API compatibility | Valid Content-Type, CORS, redirect formats |

**Every metric needs full context:** commit, environment, role, route template, status code, and contract version, excluding raw credentials from reports.

## 27. CI/CD: Separating Static, Integration, and DAST

~~~mermaid
flowchart TD
    PR["Pull request"] --> B["Build/unit tests"]
    B --> SA["SAST Semgrep + CodeQL"]
    SA --> C["Error schema + status mapping tests"]
    C --> A["Authn/authz/tenant A/B tests"]
    A --> D["Dependency stub + failure injection in sandbox"]
    D --> I["Staging behind ingress/gateway"]
    I --> Z["ZAP passive + bounded DAST scenarios"]
    Z --> L["Logs, side effects, error correlation"]
    L --> Q{"All required assertions passed?"}
    Q -- "No" --> F["FAIL / REVIEW / INCOMPLETE"]
    Q -- "Yes" --> R["Release quality gate"]
~~~

### 27.1. PR Checks Should Be Fast and Deterministic

- Run exception-mapping unit tests.
- Contract-test **HTTP status ↔ ProblemDetail.status**.
- Test malformed JSON and validation errors.
- Test 401/403/404 per identity.
- Run Semgrep/CodeQL checks for exception exposure.
- Test no-stacktrace/no-PII using controlled fixtures.
- Test error schema/field allowlists.
- Avoid requiring live production DB failures or active fuzzing on every PR.

### 27.2. Nightly/Staging Checks

- Seed cross-role A/B fixtures.
- Use upstream stubs returning timeouts/503s to test mapping.
- Use MockWebServer/WireMock or equivalent sandbox mocks where fitting.
- Verify retries/idempotency and 202 job states.
- Route through test ingress/CDN to inspect final errors.
- Run ZAP passive over valid traffic plus scoped manual/bounded tests.
- Compare error responses across versions and profiles post-migration.
- Track 401/403/404 enumeration concerns per policy.

### 27.3. Quality Gates

| Gate | PASS When | Fails When |
|---|---|---|
| **SAST health** | Rules/queries completed on target code | INCOMPLETE on tool errors |
| **Error schema** | Body, Content-Type, status match contract | FAIL on divergence |
| **Disclosure** | No stacks, SQL, PII/tokens in responses | FAIL on verified leaks |
| **Authn/authz** | Proper 401/403/404; zero unauthorized side effects | FAIL on bypass |
| **Validation** | Proper 400/415/422, no spurious 500s | FAIL or REVIEW |
| **Retry/async** | No duplicate side effects; accurate job states | FAIL |
| **Gateway response** | No HTML fallbacks, debug pages, bad caching | FAIL or REVIEW |
| **DAST coverage** | In-scope cases executed sufficiently | COVERAGE_GAP if missing |
| **Observability** | Correlation and redacted logs sufficient | REVIEW if missing |
| **Exception handling regression** | No breaking semantic changes outside contract | FAIL on breaking changes |

### 27.4. Production Configurations Should Be Versioned

- Status mappings and error taxonomy per API version.
- Spring Security entry points, denied handlers, CORS, and CSRF.
- `ControllerAdvice`/`ProblemDetail`.
- Gateway/ingress/WAF error templates.
- `Retry-After`, rate limits, and circuit breakers.
- CDN/cache policies.
- Tracing/log redaction and access controls.
- ZAP scope, Semgrep rules, and CodeQL query suites.
- Test fixtures, expected statuses, and dependency versions.

**A minor gateway tweak can break error responses product-wide even when service code is unchanged**, making public-edge contract tests essential.

## 28. Scenario Exercises with Solutions

### Exercise A — HTTP 200 Yet Body Reports Error

**Facts:** `GET /api/v1/invoices` returns 200 with JSON **`success=false, error=DB_TIMEOUT`**.

**Question:** Is this definitely a security vulnerability?

**Answer:** Not enough evidence. It is a **contract inconsistency** that can mislead SDKs, caches, monitoring, or retries. Assess impact and map to proper 5xx/503 without inflating to a data leak absent evidence.

### Exercise B — Stack Trace Inside 500

**Facts:** Malformed JSON triggers a 500 containing Java class names and server paths.

**Answer:** Indicates **information disclosure** and flawed input error mapping. Return 400 for parse failures, emit generic error bodies, log stacks securely, and add regression tests.

### Exercise C — 401 and 403

**Facts:** Requests lacking tokens and requests with under-privileged user tokens both return 200 with `"Try again"`.

**Answer:** Violates standard API semantics. Separate **authentication failures (401)** from **authorization denials (403/404 per policy)**, keeping challenges where required. Also confirm zero side effects.

### Exercise D — 404 for Tenant B's Resource

**Facts:** A1 requests `invoice-B1` and receives 404 even though `invoice-B1` exists.

**Answer:** May be **correct** if policy conceals existence. Verify B1→B1 and A1→A1 baselines and ensure the response reveals nothing about owner B.

### Exercise E — 403 After Database Mutation

**Facts:** PATCH `invoice-B1` with A1's token returns 403, yet B1's version incremented.

**Answer:** **FAIL on authorization and transaction ordering.** An HTTP denial status never excuses a committed side effect.

### Exercise F — OPTIONS Returns 401

**Facts:** Browser PATCH from a trusted origin fails because Spring Security demands cookies on OPTIONS preflight.

**Answer:** Inspect CORS/security filter ordering. Permit proper preflight handling while keeping authn/authz/CSRF on the actual PATCH; never `permitAll` the API.

### Exercise G — 504 After a POST

**Facts:** Gateway returns 504, yet downstream payment may have completed.

**Answer:** Never retry POST blindly. Implement idempotency keys, reconciliation/status queries, and explicit indeterminate-state contracts.

### Exercise H — Login Enumeration

**Facts:** Across two test accounts, the endpoint returns 404 `"email does not exist"` vs. 401 `"wrong password"`.

**Answer:** Creates a **user enumeration oracle** if policy forbids disclosing account existence. Align messages/responses with policy, add rate limits, and check timing carefully.

### Exercise I — ZAP 90022 Flags Stack Trace in Docs Page

**Facts:** The response is a public documentation page containing an example stack trace snippet, not a live exception.

**Answer:** Likely a false positive. Document context, resource classification, and evidence; never disable the rule globally.

### Exercise J — GraphQL HTTP 200 with Errors

**Facts:** `POST /graphql` returns 200 with **`errors`** containing a resolver error.

**Answer:** Do not force REST rules rigidly; inspect GraphQL-over-HTTP contract, `data`/`errors`, and object-level permissions.

### Exercise K — 202 and Worker Failure

**Facts:** `POST /exports` returns 202, job later becomes FAILED, yet the client tells the user export succeeded.

**Answer:** Separate **accepted** from **completed**, add a status endpoint, and fix the client state machine. This is an async flow consistency bug.

### Exercise L — 405 Without Allow

**Facts:** API returns 405 yet omits the `Allow` header.

**Answer:** Violates HTTP semantics; fix routing/error mapper. Never treat `Allow` as an authorization check.

### Exercise M — CDN Alters Error Format

**Facts:** Backend emits 503 Problem Details, CDN rewrites it to HTML 200.

**Answer:** Public edge contract failure; inspect ingress/CDN fallbacks and caching. Controller unit tests alone miss this.

### Exercise N — Raw Upstream Exception

**Facts:** Service passes through a provider's 500 JSON containing hostnames and credential fragments.

**Answer:** Sanitize/adapt upstream errors, expose only safe codes/messages, log internally with redaction, and never pass raw errors straight through.

### Exercise O — Should We "Hide Every Error"?

**Facts:** A team wants every failure to return `"Something went wrong"` and 500 to stop reconnaissance.

**Answer:** Bad design: breaks HTTP semantics, prevents clients from fixing validation issues, triggers wrong retries, and masks security flaws. Use **accurate statuses + stable codes + controlled helpful details**, keeping debug details internal.

## 29. Self-Assessment Questions

**Question 1.** Why must the status line match **`ProblemDetail.status`**?

**Answer:** HTTP clients/proxies rely on the actual status line, whereas the RFC 9457 `status` field is advisory and must match when present.

**Question 2.** How does 401 differ from 403?

**Answer:** 401 applies when credentials are missing/invalid under the auth framework; 403 applies when the request is forbidden. 404 may hide forbidden resource existence.

**Question 3.** Must malformed JSON always return 500?

**Answer:** No, usually 400; avoid exposing Jackson internals.

**Question 4.** Why is checking HTTP 403 alone insufficient for a forbidden PATCH?

**Answer:** Because databases or events might have mutated before the rejection response was emitted.

**Question 5.** Does 202 Accepted mean the job succeeded?

**Answer:** No; you must inspect the subsequent job status.

**Question 6.** What type of rule is ZAP alert 90022?

**Answer:** Passive; helps catch application error disclosure, though it can false-positive on documentation pages.

**Question 7.** Why avoid returning **`ex.getMessage()`**?

**Answer:** Exception messages may contain SQL, paths, secrets, or internal details.

**Question 8.** Which status does `WWW-Authenticate` belong to?

**Answer:** 401 within the HTTP authentication framework.

**Question 9.** Does a 404 from a CDN prove the controller handled permissions right?

**Answer:** No; determine whether the error came from the gateway or controller.

**Question 10.** Should a 401 on CORS preflight be fixed by setting `permitAll` on the whole API?

**Answer:** No; configure preflight handling properly while keeping authn/authz/CSRF on actual requests.

**Question 11.** Can GraphQL HTTP 200 carry errors?

**Answer:** Yes; check `data` and `errors` per contract.

**Question 12.** When should a test be marked INCOMPLETE?

**Answer:** When scanners/tests time out, lack auth, fail to reach target endpoints, or lack required evidence.

## 30. Checklist for Inspecting Error Handling, Status Codes, and Responses

- [ ] Defined error taxonomy and status mappings per in-scope API/version.
- [ ] Verified RFC 9110 semantics for 2xx/3xx/4xx/5xx.
- [ ] Avoided returning HTTP 200 when operations genuinely fail outside contract.
- [ ] Verified status line matches `ProblemDetail.status` when included.
- [ ] Kept error types/codes stable without forcing clients to parse translated text.
- [ ] Ensured error responses carry proper Content-Type and schema.
- [ ] Confirmed zero stack traces, SQL, local paths, internal hostnames, tokens, or PII in public errors.
- [ ] Included opaque `requestId` backed by protected, redacted internal logs.
- [ ] Avoided trusting raw client `X-Request-ID`/headers when logging.
- [ ] Verified malformed JSON, wrong types, and missing fields return clean errors.
- [ ] Tested Content-Type, Accept, and unsupported methods.
- [ ] Verified 405 `Allow` and 401 `WWW-Authenticate` where applicable.
- [ ] Tested anonymous, expired token, wrong role, and cross-tenant object access.
- [ ] Confirmed 403/404 do not leak owner/resource details against policy.
- [ ] Confirmed zero side effects after rejected requests.
- [ ] Verified login/recovery introduce no policy-violating enumeration oracles.
- [ ] Handled cookie/CSRF/CORS preflight errors at the proper layer.
- [ ] Tested input echoing to prevent XSS/log injection.
- [ ] Confirmed 401/403/404/500 errors are not mis-cached across users/tenants.
- [ ] Tested gateway/WAF/CDN/SPA fallback and final wire responses.
- [ ] Confirmed Spring Boot default error settings hide messages/stacktraces, and custom handlers match.
- [ ] Tested domain conflicts, If-Match/ETag, and stale state.
- [ ] Ensured timeouts/5xx do not trigger non-idempotent write retries.
- [ ] Verified 429/503 and `Retry-After` policies without equating headers with enforcement.
- [ ] Tested 202/async job states and batch partial failures per contract.
- [ ] Applied protocol-specific assertions for GraphQL/gRPC/WebSocket.
- [ ] Reviewed ZAP passive 90022/10023 over representative traffic.
- [ ] Avoided active fuzzing/full scans without authorization.
- [ ] Reviewed Semgrep/CodeQL findings along source→sink and guards.
- [ ] Distinguished false positives, confirmed flaws, functional inconsistencies, and coverage gaps.
- [ ] Executed both public-edge staging tests and application-level tests.
- [ ] Refused PASS whenever scanners, auth, or test fixtures failed.
- [ ] Included owners, commits/versions, clean evidence, and deadlines in reports/artifacts.
- [ ] Enforced CI/CD regression gates for error schema, security, and side effects.

## References

- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — meaning of status codes, 401/403/404, 405, and Retry-After.
- [IETF RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html) — media type, type/title/status/detail/instance, and security considerations.
- [IETF RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html) — WWW-Authenticate and bearer errors.
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — safe error responses, hiding internals, and isolated logging.
- [OWASP Developer Guide — Handle all Errors and Exceptions](https://devguide.owasp.org/en/04-design/02-web-app-checklist/10-handle-errors-exceptions/) — centralized handlers, no sensitive details, fail-closed principles.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — testing error handling and information leakage.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — messaging and account enumeration controls.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — default deny and server-side authorization.
- [OWASP ZAP — Application Error Disclosure (90022)](https://www.zaproxy.org/docs/alerts/90022/) — passive alert for application errors.
- [OWASP ZAP — Information Disclosure - Debug Error Messages (10023)](https://www.zaproxy.org/docs/alerts/10023/) — passive alert for debug error messages.
- [OWASP ZAP — Passive Scanner](https://www.zaproxy.org/docs/desktop/addons/passive-scanner/) — limitations of passive scanning.
- [Spring Framework — Error Responses (RFC 9457)](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html) — ProblemDetail, ErrorResponse, ResponseEntityExceptionHandler.
- [Spring Security — Exception Handling](https://docs.spring.io/spring-security/reference/servlet/architecture.html) — security filter chains and error handling.
- [Spring Boot Reference Documentation](https://docs.spring.io/spring-boot/reference/) — error response and environment configuration.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — custom rules, source-to-sink analysis, and triage.

**Key takeaway:** a secure error response must follow **accurate HTTP semantics, remain stable enough for client handling, leak zero internal details, trigger zero unauthorized side effects, and emit protected audit logs**. **RFC 9457 Problem Details** standardizes bodies yet does not prevent leaking data inside **detail**. For authn/authz, distinguish **401/403/404** by context; for gateways/async/GraphQL, verify contracts at the right layer. Combine **SAST (Semgrep/CodeQL)** to spot suspicious code paths with **DAST (ZAP and controlled API tests)** to verify final responses, transaction state, false positives/negatives, and CI/CD coverage.
