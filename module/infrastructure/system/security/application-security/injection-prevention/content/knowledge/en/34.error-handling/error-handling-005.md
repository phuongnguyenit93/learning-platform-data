# Consistent Error Codes: Designing Safe, Stable, and Observable Error Responses

## 1. Why Are Consistent Error Codes a Security Control?

When an API receives an invalid request or encounters an internal error, the system typically returns a message. If every endpoint invents its own error names, picks its own HTTP statuses, and reflects raw exception messages into responses, the exact same condition can appear in many inconsistent forms:

```json
{"error": "Invalid parameter"}
```

```json
{"message": "SQL syntax error near ..."}
```

```json
{"status": false, "reason": "Something went wrong"}
```

Inconsistency causes three categories of problems:

1. **Security:** error messages inadvertently expose table names, SQL queries, stack traces, resource existence, or differences between protected accounts.
2. **Reliability:** clients have to guess errors by parsing message strings; they retry the wrong error types or mishandle 401/403/404.
3. **Operations:** logs, alerts, and dashboards cannot categorize errors reliably; a single underlying problem spawns hundreds of dynamic message variants.

**Consistent error codes** are **stable machine codes** belonging to a **controlled public error catalog**, with clear semantics and consistent mapping to HTTP or transport statuses. Clients rely on **`code`** to make decisions, while `message`/`detail` serves as safe, localizable human-facing text.

Example of a standardized response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
```

```json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "code": "VALIDATION_FAILED",
  "request_id": "req_7f3a2c"
}
```

`req_7f3a2c` is an **illustrative example**, not a hard-coded ID. In production, request/correlation IDs must be **generated or validated by trusted infrastructure before use**, never taken verbatim from arbitrary input and placed into logs/responses.

This lesson belongs to the **Error handling** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module explores injection when untrusted data is interpreted as queries, commands, or executable syntax—SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—and countermeasures such as parameterization, output encoding, testing, and context-specific defenses. For those error classes, the **error contract** forms the boundary between internal information needed for investigation and information permitted to be disclosed to callers.

> **Consistency does not mean "every error returns the exact same sentence."** The goal is accurate classification, disclosing only the right level of detail to authorized callers, and never turning internal errors into leak channels or injection oracles.

### Learning Objectives

After this lesson, the reader can:

1. Distinguish **HTTP status**, **public error code**, **message/detail**, **internal error classification**, and **correlation ID**.
2. Build an **error catalog** with stable codes, meaningful names, and versioning capability.
3. Design a consistent JSON error envelope or `application/problem+json` structure.
4. Map validation/authentication/authorization/conflict/rate limit/server failures with accurate semantics rather than applying one code everywhere.
5. Keep SQLSTATE, DB error messages, stack traces, secrets, filesystem paths, and raw payloads out of public responses.
6. Recognize **error-based injection**, user/resource enumeration, timing oracles, and cross-endpoint discrepancies.
7. Centralize mapping logic in middleware/exception handlers rather than letting each controller craft errors ad hoc.
8. Implement illustrative patterns in Node.js/Express, Python/FastAPI, GraphQL, and service boundaries.
9. Design retries/idempotency and operational alerts driven by error codes.
10. Write contract tests and security regression tests ensuring uniform error behavior across execution paths.

## 2. An Error Carries at Least Five Distinct Types of Information

| Component | Consumer | Example | Principle |
| --- | --- | --- | --- |
| **HTTP status** | HTTP clients/proxies/caches | `400`, `401`, `404`, `409`, `429`, `500` | Reflect HTTP error category semantically |
| **Public error code** | Client apps, SDKs, integrations | `VALIDATION_FAILED` | Machine-readable, stable, allowlisted |
| **Safe message/detail** | End users or client developers | `Request validation failed` | No internal details, i18n-friendly |
| **Request/trace ID** | Support, logs, tracing | `req_7f3a2c` | Internally searchable, not a credential |
| **Internal diagnostic** | Backend logs/metrics | Exception type, DB SQLSTATE, dependency name | Access-controlled, redaction/retention enforced |

Never collapse all five into a single library- or database-generated `error.message`.

### 2.1. Public Codes Are Contracts, Not Free-Form Text

Examples:

```text
VALIDATION_FAILED
AUTHENTICATION_REQUIRED
PERMISSION_DENIED
RESOURCE_NOT_FOUND
RESOURCE_CONFLICT
RATE_LIMITED
DEPENDENCY_UNAVAILABLE
INTERNAL_ERROR
```

Public codes should:
- Name the **action/error category** meaningfully without tying to implementation names.
- Never embed request IDs, timestamps, emails, or resource IDs.
- Never be built by concatenating user input.
- Be documented and compatibility-tested when added or changed.
- Have a scope clients can handle deterministically.

A manageable character convention is ASCII uppercase with underscores, e.g., `^[A-Z][A-Z0-9_]{2,63}$`. **Regex is only a naming convention**, not a substitute for a catalog allowlist. Code values must come from **server-owned constants**, never raw user input or exception names.

### 2.2. Messages Can Change Across Languages

Clients should never do:

```javascript
// AVOID: depending on display text.
if (error.message === "Permission denied") {
  showLogin();
}
```

because messages can change due to localization, wording improvements, or security redaction.

Prefer:

```javascript
switch (error.code) {
  case "AUTHENTICATION_REQUIRED":
    startLoginFlow();
    break;
  case "RATE_LIMITED":
    showRateLimitState();
    break;
  default:
    showGenericError();
}
```

**Messages are for human readers; codes are for program logic.** Do not abuse codes to smuggle raw internals into responses just because a client wants easier debugging.

### 2.3. Internal Diagnostics Must Stay Separate From Public Responses

Internal logs may legitimately need:

```json
{
  "level": "error",
  "request_id": "req_7f3a2c",
  "public_code": "INTERNAL_ERROR",
  "internal_category": "DB_QUERY_FAILURE",
  "db_sqlstate": "42601",
  "operation": "orders.search",
  "duration_ms": 48
}
```

Yet the corresponding public response should contain only `INTERNAL_ERROR` and a safe message. The illustrative log excludes SQL text, raw parameters, and secrets. If exceptions/stacks are logged to internal stores, **redaction, access control, and retention** remain mandatory.

## 3. Error Taxonomy: Classify by Meaning, Not Exception Strings

An application can group errors into categories:

1. **Request validation:** HTTP envelope, JSON schema, type/range/format.
2. **Authentication:** missing or invalid credentials.
3. **Authorization:** principal lacks permission to perform action on resource.
4. **Resource lifecycle:** missing, deleted, not yet ready.
5. **Business conflict:** version conflict, duplicate external reference, invalid state transition.
6. **Rate/resource policy:** throttling, quotas, size limits.
7. **Dependencies:** DB/queue/cache/third-party unavailable or timed out.
8. **Internal defect:** unhandled exceptions, invariant violations, developer query bugs.

Categories do not always map one-to-one to statuses, but **the same public error type must maintain a stable policy**.

### 3.1. Example Catalog

| Public Code | Common HTTP Status | When Appropriate | Public Detail Safe to Disclose |
| --- | --- | --- | --- |
| `INVALID_REQUEST` | 400 | Malformed JSON or invalid request shape | General description of request error |
| `VALIDATION_FAILED` | 400 or 422 per API contract | One or more fields fail format/range | Allowlisted field codes |
| `AUTHENTICATION_REQUIRED` | 401 | Valid authentication needed | Guide client to run auth flow |
| `PERMISSION_DENIED` | 403 | Principal identified but lacks permission | Omit policy internals |
| `RESOURCE_NOT_FOUND` | 404 | Resource missing or hidden per policy | Consistent message |
| `RESOURCE_CONFLICT` | 409 | Valid business state/version/duplicate conflict | Safe business conflict description |
| `PAYLOAD_TOO_LARGE` | 413 | Body exceeds limit | Public limit if intentional |
| `RATE_LIMITED` | 429 | Rate/quota policy exceeded | Valid retry hint without exposing algorithms |
| `DEPENDENCY_UNAVAILABLE` | 503 | Dependent service temporarily unavailable | Generic message, retry per policy |
| `UPSTREAM_TIMEOUT` | 504 on matching gateway | Gateway/proxy waited too long for upstream | Omit sensitive topology |
| `INTERNAL_ERROR` | 500 | Unpublishable backend error | Generic phrasing and correlation ID |

**Note:** 400 vs. 422 is a consistency choice per API contract. `504` fits when the component genuinely acts as a gateway/proxy; a standalone backend timeout need not pretend to be a gateway. For other dependency errors, choose 502/503/500 per actual architecture and document the policy clearly.

### 3.2. Do Not Force All Errors Into HTTP 200

A REST endpoint returning:

```json
{"success": false, "code": "INTERNAL_ERROR"}
```

with HTTP 200 for every error prevents HTTP tooling, metrics, SDKs, and retry policies from working properly. Unless a specific legacy/protocol contract dictates otherwise, preserve accurate HTTP semantics.

**Known exceptions:** GraphQL and certain RPC protocols have different response envelope/status conventions from REST; do not mechanically copy HTTP JSON rules across every transport.

### 3.3. Do Not Force All Errors Into 500

If a client sends a malformed JSON body, that is usually 400; if rate-limited, usually 429. Returning 500 for everything:
- Causes clients to retry requests guaranteed to fail.
- Skews health/availability metrics.
- Causes alert fatigue.
- Masks validation and authorization bugs.

Conversely, **do not return 400 just because a SQL parser exception occurred**: that may be a backend query-construction bug, not "invalid user input".

## 4. A Public Code Is Not a Raw Exception Class

Avoid emitting class names:

```json
{
  "code": "org.postgresql.util.PSQLException",
  "message": "relation internal_tokens does not exist"
}
```

Or:

```json
{
  "code": "TypeError: Cannot read properties of undefined",
  "stack": "..."
}
```

Such data:
- Ties the public API to implementation.
- Reveals technology stack, structure, or DB state.
- Creates an oracle across differing inputs.
- Breaks stability across version upgrades.
- Can contain secrets and raw values.

**Mapping must be deliberate** from known exceptions/domain errors to the public catalog; all unclassified errors must **fail closed** to a fallback such as `INTERNAL_ERROR`.

### 4.1. Unknown Exceptions Must Fall Into a Safe Bucket

An arbitrary JavaScript error like:

```javascript
throw new Error("Cannot connect to db.internal:5432 for user ...");
```

must never automatically become `detail` in an HTTP response. Send it to redacted internal logging (where appropriate) and return:

```json
{
  "code": "INTERNAL_ERROR",
  "message": "An unexpected error occurred.",
  "request_id": "req_7f3a2c"
}
```

**Do not return `err.message` "for convenience" when `NODE_ENV !== "production"`** in environments reachable by other users. Debug output belongs in controlled logs or developer tooling, not behind an easily misconfigured environment check.

## 5. Separating Public and Internal Errors via a Policy Registry

Instead of each endpoint picking HTTP statuses ad hoc, define a catalog:

```javascript
export const PUBLIC_ERRORS = Object.freeze({
  INVALID_REQUEST: {
    status: 400,
    title: "Invalid request",
    retryable: false,
  },
  VALIDATION_FAILED: {
    status: 400,
    title: "Request validation failed",
    retryable: false,
  },
  AUTHENTICATION_REQUIRED: {
    status: 401,
    title: "Authentication required",
    retryable: false,
  },
  PERMISSION_DENIED: {
    status: 403,
    title: "Permission denied",
    retryable: false,
  },
  RESOURCE_NOT_FOUND: {
    status: 404,
    title: "Resource not found",
    retryable: false,
  },
  RESOURCE_CONFLICT: {
    status: 409,
    title: "Resource conflict",
    retryable: false,
  },
  RATE_LIMITED: {
    status: 429,
    title: "Too many requests",
    retryable: true,
  },
  DEPENDENCY_UNAVAILABLE: {
    status: 503,
    title: "Service temporarily unavailable",
    retryable: true,
  },
  INTERNAL_ERROR: {
    status: 500,
    title: "An unexpected error occurred",
    retryable: false,
  },
});
```

**Review note:** `retryable: true` does not promise clients may retry **every HTTP method immediately**. Retrying also depends on idempotency, `Retry-After`, backoff, attempt caps, and request policy. `INTERNAL_ERROR` should not be retried by default.

### 5.1. Centralized Public Codes Prevent Drift

If one controller returns `"VALIDATION_ERROR"`, another returns `"BAD_INPUT"`, and a worker returns `"INVALID_PARAMETER"` for the same contract failure, clients have to handle three codes. A registry helps:
- Unify naming and statuses.
- Restrict codes so internal messages cannot leak.
- Generate SDK/API documentation.
- Check backward compatibility.
- Keep metric label cardinality low.
- Review privacy/security when introducing new codes.

### 5.2. A Registry Does Not Replace Business Classification

Never map every `UniqueViolation` to `RESOURCE_CONFLICT` if doing so could **disclose that a secret identifier already exists**. Mapping must evaluate context: uniqueness of a public order reference may be publishable; uniqueness on an email/account lookup may require a **non-existence-revealing** response.

A consistent error code requires a policy governing **who is allowed to see it**, not just its status.

## 6. Problem Details: A Suitable REST Response Structure

The **Problem Details for HTTP APIs** standard (RFC 9457) defines the JSON media type `application/problem+json` and standard fields:

- `type`: URI identifying the problem type; when omitted or generic, the standard defines a default.
- `title`: short description, typically stable per `type`.
- `status`: HTTP status code describing the problem.
- `detail`: safe explanation of the specific occurrence.
- `instance`: URI reference identifying the specific occurrence if desired.

Applications can include **extension members** such as `code` or `request_id`, provided the contract is clear.

Example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
```

```json
{
  "type": "https://api.example.com/problems/resource-conflict",
  "title": "Resource conflict",
  "status": 409,
  "detail": "The resource cannot be updated in its current state.",
  "code": "RESOURCE_CONFLICT",
  "request_id": "req_7f3a2c"
}
```

### 6.1. `type` URLs Are Not Input Sinks

The URI used for `type` is normally a server-owned **stable identifier** that may link to documentation. Never construct it from raw exception messages, SQLSTATEs, table names, user IDs, or query strings.

### 6.2. `instance` May Be Omitted

If endpoint URLs carry secret IDs or full paths/query parameters, avoid placing raw request URLs into `instance`. Use a properly issued opaque request reference, or **omit `instance`** and include only a safe `request_id` extension.

### 6.3. `status` in Body Must Match HTTP Status

An error body saying `"status": 400` on an HTTP 500 response creates ambiguity. When using Problem Details, verify **actual HTTP status** and the `status` field match whenever the field is present.

### 6.4. Alternative: An Internal API Envelope

Not every project has to use Problem Details. A JSON contract like the following can be equally consistent:

```json
{
  "error": {
    "code": "RESOURCE_CONFLICT",
    "message": "The resource cannot be updated.",
    "request_id": "req_7f3a2c"
  }
}
```

**What matters is never mixing multiple envelope formats across controllers.** When migrating a legacy API toward Problem Details, do so through versioning and planned migration rather than silently breaking clients.

## 7. Authentication, Authorization, and Not-Found: Three Different Questions

- **401 Unauthorized** (its historical HTTP name) indicates missing/unprovided valid authentication or invalid credentials. For schemes like Bearer, responses must follow applicable `WWW-Authenticate` rules.
- **403 Forbidden** usually means the server understood the request but **refuses the action**.
- **404 Not Found** can mean the resource does not exist, **or the server intentionally declines to confirm its existence to the caller** per security policy.

Never conflate all three by returning `AUTH_FAILED` everywhere.

### 7.1. When to Intentionally Return 404 Instead of 403

Suppose a user in tenant A requests a document belonging to tenant B. Policy may require **not revealing that the document exists**:

```json
{"code": "RESOURCE_NOT_FOUND", "message": "Resource not found"}
```

with HTTP 404 for both:
- A nonexistent ID.
- An ID that exists but the caller is not allowed to know about.

This only holds if **other observable channels are sufficiently uniform**: HTTP headers, payload shape, response timing, cache behavior, error details, and side effects. You cannot guarantee identical timing simply by changing the status code; measure and mitigate observable oracles appropriately.

### 7.2. Authorization Must Happen Before Disclosing Details

An endpoint must not return `DOCUMENT_ARCHIVED` to a user lacking permission to view the document if that reveals document state. Consider the ordering:
1. Identify the principal.
2. Check permission to know/view the resource.
3. Check existence/state per policy.
4. Only then return a domain-specific code if the caller is authorized.

Some systems fetch the resource first to evaluate ACLs. Even then, **observable responses** must still adhere to privacy policy, and the lookup itself must execute safely.

## 8. Enumeration: Consistent Error Codes Eliminate One Kind of Oracle

A login feature can leak valid usernames if it returns:

```text
UNKNOWN_USERNAME
INVALID_PASSWORD
ACCOUNT_EXISTS_BUT_LOCKED
```

for different conditions before authenticating the principal.

For flows requiring anti-account enumeration, return a single generic public response like `AUTHENTICATION_FAILED` across cases that must remain indistinguishable, backed by matching timing, rate limiting, and side-effect policies.

### 8.1. Password Reset Example

For forgot-password requests, policy commonly returns the **same status/body** whether or not the email has an account:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "message": "If the account is eligible, further instructions will be sent."
}
```

This is a **request-acceptance success response**, not an error code. Additional protections needed:
- Rate limiting/CAPTCHA or abuse controls per policy.
- No easily guessable timing differences.
- No links/tokens emitted in the response.
- No unnecessary logging of emails/tokens.
- Prevent queue/SMTP errors from becoming observable oracles.

**Never claim enumeration is prevented solely by returning an identical message**; timing, headers, quotas, and downstream dependencies also matter.

### 8.2. After the Principal Is Verified

For an authenticated user **authorized to view the status of their own account**, more specific codes such as `MFA_REQUIRED` or `PASSWORD_CHANGE_REQUIRED` can be appropriate. The level of detail depends on authorization policy, not a dogmatic rule of "one code for everything".

## 9. Error-Based Injection: DB Exceptions Must Never Be Disclosed

A SQL injection vulnerability can produce differing responses depending on how the database parses and executes statements. If the backend returns raw DB errors, attackers can learn:
- SQL dialect, query structure, table/column names.
- Data types and constraint names.
- Which expressions are accepted.
- Whether a query condition evaluates true or false via error vs. response differences.
- Database functions or execution paths.

**Specific error granularity can become an observation channel for injection**, especially where query source already contains raw input concatenation.

### 9.1. Anti-Pattern

```javascript
// AVOID: raw SQL exception message sent over HTTP.
try {
  const result = await db.query(sqlBuiltFromRequest);
  res.json(result.rows);
} catch (err) {
  res.status(500).json({
    code: err.code,
    message: err.message,
    stack: err.stack,
  });
}
```

This is a double fault:
1. `sqlBuiltFromRequest` may use SQL concatenation.
2. The response **returns internal diagnostics** as a public error.

### 9.2. Proper Defense Requires Two Independent Layers

**Layer 1 — Prevent injection:** SQL queries must use prepared statements/bind parameters; dynamic identifiers must use allowlists/trusted builders.

**Layer 2 — Prevent diagnostic leaks:** raw database errors are classified/logged only internally; the public response is an appropriate stable code.

```text
Untrusted input -> schema/type validation
                -> prepared SQL + tenant authorization
                -> DB exception if any
                -> safe error mapper
                -> public code + request ID
                -> restricted structured internal logs
```

### 9.3. Do Not Use Generic Error Handling to Mask Injection Instead of Fixing It

Even if every DB error becomes `INTERNAL_ERROR`, SQL injection can still operate:
- Queries return unauthorized data.
- Boolean outcomes or result counts change.
- Response timing changes.
- Writes execute if the DB role has write privileges.
- Side effects occur even without a raw SQL error.

**Consistent error codes reduce information disclosure; they do not by themselves prevent SQL injection.**

## 10. SQLSTATE and DB Error Codes: Keep Them in Internal Mapping

Database drivers return codes distinct from public API codes.

| Internal Signal | Common Meaning | Public Mapping Considerations |
| --- | --- | --- |
| PostgreSQL `23505` | Unique violation | `RESOURCE_CONFLICT` if no sensitive data is disclosed |
| PostgreSQL `23503` | Foreign key violation | `VALIDATION_FAILED`/`RESOURCE_CONFLICT` per business contract |
| PostgreSQL `42501` | Insufficient privilege | Usually `INTERNAL_ERROR` if caused by service misconfiguration |
| PostgreSQL `42601` | SQL syntax error | Usually `INTERNAL_ERROR`; investigate bug/query injection |
| PostgreSQL `22P02` | Invalid text representation | Input error or internal mapping bug; do not force 400 blindly |
| DB connection timeout | Dependency failed | `DEPENDENCY_UNAVAILABLE`/gateway timeout policy |
| Unknown DB exception | Unclassified | `INTERNAL_ERROR` |

**The same SQLSTATE does not necessarily map to the same public code** across every business operation.

### 10.1. Why Isn't `23505` Always "Email Already Exists"?

A unique constraint on user email can confirm an account exists. In a public registration flow sensitive to enumeration, returning `EMAIL_ALREADY_REGISTERED` creates an information leak. A neutral message/code or alternative workflow may be required by product requirements.

In an admin-only API authorized to manage accounts, a more specific conflict can be valid. **Public mapping depends on authorization context and privacy policy.**

### 10.2. Is `42501` an Infrastructure Error or a User Permission Error?

If a service uses a read-only DB account yet code accidentally runs `UPDATE`, PostgreSQL can report `42501`. Do not automatically convert that into HTTP 403 `PERMISSION_DENIED` implying "the caller lacks permission".

That is likely a **server configuration/code bug**, needing `INTERNAL_ERROR` and an internal alert. **End-user authorization** and **database service account privileges** are two separate boundaries.

### 10.3. Never Use Raw SQLSTATE as a Public Code

SQLSTATE is useful for logs and internal routing, but making it a public error for every query:
- Couples SDKs to the database vendor.
- Exposes implementation details.
- Causes inaccurate business semantics.
- May give attackers signals to distinguish DB execution paths.

When exposing a specific business condition, define a dedicated **public domain code** governed by mapping policy.

## 11. Node.js/Express: Building a Centralized Error Handler With a Public Allowlist

A common pattern is defining **explicit domain error classes** and **a single error middleware** responsible for converting every exception into the error contract.

Example (condensed to highlight the mechanism):

```javascript
// error-policy.mjs
import crypto from "node:crypto";

export const ERROR_POLICY = Object.freeze({
  VALIDATION_FAILED: {
    status: 400,
    title: "Request validation failed",
  },
  AUTHENTICATION_REQUIRED: {
    status: 401,
    title: "Authentication required",
  },
  PERMISSION_DENIED: {
    status: 403,
    title: "Permission denied",
  },
  RESOURCE_NOT_FOUND: {
    status: 404,
    title: "Resource not found",
  },
  RESOURCE_CONFLICT: {
    status: 409,
    title: "Resource conflict",
  },
  RATE_LIMITED: {
    status: 429,
    title: "Too many requests",
  },
  DEPENDENCY_UNAVAILABLE: {
    status: 503,
    title: "Service temporarily unavailable",
  },
  INTERNAL_ERROR: {
    status: 500,
    title: "An unexpected error occurred",
  },
});

export class PublicApiError extends Error {
  constructor(code) {
    if (!Object.hasOwn(ERROR_POLICY, code) ||
        code === "INTERNAL_ERROR") {
      throw new TypeError("Unknown application error code");
    }

    super(code);
    this.name = "PublicApiError";
    this.code = code;
  }
}

export function assignRequestId(req, _res, next) {
  // Server generates the ID. Do not trust arbitrary client header bytes.
  req.requestId = crypto.randomUUID();
  next();
}

export function classifyForClient(err) {
  const code =
    err instanceof PublicApiError &&
    Object.hasOwn(ERROR_POLICY, err.code)
      ? err.code
      : "INTERNAL_ERROR";

  return { code, ...ERROR_POLICY[code] };
}

export function errorHandler(logger) {
  return function handleError(err, req, res, next) {
    if (res.headersSent) {
      return next(err);
    }

    const exposed = classifyForClient(err);

    // Structured internal log: no raw query, credentials or user input.
    logger.error({
      request_id: req.requestId,
      public_code: exposed.code,
      internal_type: err?.constructor?.name,
    }, "request failed");

    const typeSlug =
      exposed.code.toLowerCase().replaceAll("_", "-");

    return res.status(exposed.status)
      .type("application/problem+json")
      .json({
        type: "https://api.example.com/problems/" + typeSlug,
        title: exposed.title,
        status: exposed.status,
        code: exposed.code,
        request_id: req.requestId,
      });
  };
}
```

**Security highlights:**

1. Only server-constructed `PublicApiError` instances with codes in the registry are returned as specific errors.
2. Driver exceptions carrying a `code` property matching a public code name **are not trusted automatically**.
3. Unknown exceptions fall back to `INTERNAL_ERROR` without using raw `err.message`.
4. HTTP status is determined by the registry, never read arbitrarily from `err.status`.
5. Request IDs are server-generated without reflecting raw client headers.
6. Public type URIs are built from **allowlisted codes**, with zero dynamic input.
7. Logs emit minimal structured metadata. Internal stacks can be stored in secured, scrubbed diagnostic storage—never sent to clients.
8. If headers are already sent, the middleware avoids writing a second JSON response and delegates to downstream error handling.

### 11.1. Register Middleware in the Proper Order

Express example:

```javascript
import express from "express";
import {
  assignRequestId,
  errorHandler,
  PublicApiError,
} from "./error-policy.mjs";

const app = express();

app.use(assignRequestId);
app.use(express.json({ limit: "256kb" }));

app.get("/reports/:id", async (req, res) => {
  const principal = req.authenticatedPrincipal;
  if (!principal) {
    throw new PublicApiError("AUTHENTICATION_REQUIRED");
  }

  const report = await lookupAuthorizedReport(
    principal,
    req.params.id
  );

  if (!report) {
    throw new PublicApiError("RESOURCE_NOT_FOUND");
  }

  res.json(report);
});

// Error handler at the end of routes.
app.use(errorHandler(logger));
```

This is a **wiring diagram**, not a complete application with imports/authn/repository/logger. **In Express 5**, rejected promises from async route handlers are forwarded into the error flow; **in Express 4**, an async wrapper or equivalent mechanism is needed to forward rejected promises to `next(err)`. Never copy the snippet assuming every Express version catches async errors identically.

### 11.2. Parser Errors Need Dedicated Mapping

JSON parsers can raise `SyntaxError` or payload-size errors before routes execute. Never return raw parser messages; equally, avoid turning all parser errors into 500.

You can:
- Add an adapter converting **known JSON syntax failures** to `INVALID_REQUEST`.
- Convert **known request body size failures** to `PAYLOAD_TOO_LARGE`.
- Let unknown exceptions fall through to `INTERNAL_ERROR`.
- Never classify based on `err.message` containing words like "invalid" or "size".

If the sample registry in Section 11 omits `INVALID_REQUEST`/`PAYLOAD_TOO_LARGE`, add them with reviewed mappings and test status 400/413.

### 11.3. `PublicApiError` Accepts No Arbitrary `detail`

In the code above, the class accepts only a **catalog-owned code**. When field-level errors are needed, construct **safe structured details** using an allowlisted set of field names/rules rather than concatenating raw error text into `detail`.

If developers need to return a specific user-facing message, establish a review process: stable code, known field, non-sensitive value, localization key—never build APIs via `throw new Error(userInput)`.

## 12. Domain Layer: Mapping Business Errors to Public Codes

A service may raise domain exceptions such as:

```text
ReportNotReady
OwnershipDenied
DuplicatePublicReference
InvalidReportDateRange
PaymentProviderUnavailable
```

There is no need to publish those class names directly. Example mapping:

| Internal Domain Result | Public Code | Condition |
| --- | --- | --- |
| Report still processing, caller authorized to view | `REPORT_NOT_READY` | Specific code useful to client |
| Resource missing or caller not permitted to know | `RESOURCE_NOT_FOUND` | Do not disclose resource existence |
| Authenticated principal lacks action permission | `PERMISSION_DENIED` | Caller permitted to know permission reason |
| Duplicate external reference safe to disclose | `RESOURCE_CONFLICT` | Does not create account/resource enumeration |
| Date range violates schema/range | `VALIDATION_FAILED` | Controlled field codes |
| Upstream temporarily unavailable | `DEPENDENCY_UNAVAILABLE` | Bounded retry policy |
| DB schema mismatch or coding bug | `INTERNAL_ERROR` | Internal alert and fix |

### 12.1. Not Every Domain Error Needs Its Own Public Code

If the client takes no different action between:
- `CUSTOMER_NAME_TOO_LONG`
- `CUSTOMER_NAME_HAS_INVALID_CONTROL`

a single `VALIDATION_FAILED` code can suffice, with safe field-level subcodes if UI guidance requires it.

Conversely, when the client genuinely needs to:
- Wait for a job to finish,
- Prompt the user to re-authenticate,
- Show a version conflict,
- Trigger an MFA step after verifying the principal,

a dedicated code can be worthwhile. **Group by client behavior and disclosure permissions**, rather than creating a public code for every exception class in the codebase.

### 12.2. Error Precedence Must Have Rules

A single request might simultaneously:
- Contain an invalid field.
- Reference a nonexistent resource.
- Come from an unauthenticated principal.

If endpoints check conditions in inconsistent orders, responses can leak differing states. Document a check ordering, for example:
1. Transport/size limits and basic parsing.
2. Principal authentication.
3. Authorization to act on / know about the resource.
4. Domain input/state validation per policy.
5. Side effects via trusted APIs.

**Exact ordering varies by endpoint**: some validation can run before auth to protect resources, provided it never exposes resource state or internal information before the caller is authorized. Never treat a single order as universal for every API.

## 13. Python/FastAPI: Exception Handlers Returning Stable Codes

FastAPI provides exception handlers for request validation and application exceptions. A usable pattern:

```python
from dataclasses import dataclass
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI(debug=False)

PUBLIC = {
    "VALIDATION_FAILED": (400, "Request validation failed"),
    "AUTHENTICATION_REQUIRED": (401, "Authentication required"),
    "PERMISSION_DENIED": (403, "Permission denied"),
    "RESOURCE_NOT_FOUND": (404, "Resource not found"),
    "RESOURCE_CONFLICT": (409, "Resource conflict"),
    "INTERNAL_ERROR": (500, "An unexpected error occurred"),
}

@dataclass(frozen=True)
class DomainFailure(Exception):
    code: str

def make_problem(code: str, request_id: str):
    status, title = PUBLIC[code]
    slug = code.lower().replace("_", "-")

    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": "https://api.example.com/problems/" + slug,
            "title": title,
            "status": status,
            "code": code,
            "request_id": request_id,
        },
    )

def request_id_for(request: Request) -> str:
    # Real production uses request ID middleware at a trusted boundary.
    return getattr(request.state, "request_id", str(uuid4()))

@app.exception_handler(DomainFailure)
async def handle_domain_error(request: Request, exc: DomainFailure):
    code = (
        exc.code if exc.code in PUBLIC and
        exc.code != "INTERNAL_ERROR"
        else "INTERNAL_ERROR"
    )
    return make_problem(code, request_id_for(request))

@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request,
    _exc: RequestValidationError,
):
    # Do not return raw validation errors if they include user input.
    return make_problem(
        "VALIDATION_FAILED",
        request_id_for(request),
    )

@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    # Emit internal logging/tracing with redaction in production.
    return make_problem(
        "INTERNAL_ERROR",
        request_id_for(request),
    )
```

**Implementation notes:**
- This is an **error mapping pattern**, omitting auth middleware, API routes, metrics, and exception logging.
- `DomainFailure` should be constructed from **server-owned code constants**, never raw user `code`.
- Framework validation errors can contain input values or model details; public responses must be filtered.
- Default `HTTPException` and other middleware/ASGI errors have separate paths. To apply the contract to **all** 400/401/403/404/405/413/429 responses, add corresponding handlers/adapters and regression tests.
- `debug=False` is crucial to prevent debug traceback pages. Never enable debug on deployments accessible to untrusted users.
- Log `exc`/tracebacks to a secured internal sink with redaction; never send `str(exc)` to clients.
- Unknown-exception handlers must not hide programming or instrumentation bugs; internal alerting remains essential.

### 13.1. Why Not Return `exc.errors()` Directly?

Some validation frameworks emit error structures containing paths, input values, and context. Those fields can expose raw secrets, access tokens, or large payloads.

A safer choice:

```json
{
  "code": "VALIDATION_FAILED",
  "field_errors": [
    {"field": "limit", "code": "OUT_OF_RANGE"},
    {"field": "sort", "code": "UNSUPPORTED_VALUE"}
  ]
}
```

Here `field` and `code` must originate from a **reviewed schema/allowlist**, never arbitrary deeply nested paths or error messages carrying client data.

## 14. Java/Spring: Exception Advice and Stable Public Contracts

In Spring MVC, `@RestControllerAdvice` can centralize mapping domain exceptions to HTTP error responses. Architectural pseudocode:

```java
// Architectural PSEUDOCODE - not a complete Spring class.
@RestControllerAdvice
class ApiErrorAdvice {

    @ExceptionHandler(DomainFailure.class)
    ResponseEntity<ApiError> handleDomain(DomainFailure failure) {
        PublicErrorPolicy policy = catalog.getOrInternal(
            failure.publicCode()
        );

        return ResponseEntity
            .status(policy.httpStatus())
            .body(new ApiError(
                policy.code(),
                policy.safeTitle(),
                currentRequestId()
            ));
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiError> handleUnknown(Exception failure) {
        // Log securely; never put failure.getMessage() in response.
        return ResponseEntity.status(500).body(
            new ApiError(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                currentRequestId()
            )
        );
    }
}
```

`DomainFailure`, `ApiError`, `PublicErrorPolicy`, `catalog`, and `currentRequestId()` are **illustrative** abstractions to define in your product. In Spring 6+, `ProblemDetail` and exception-handling utilities help emit Problem Details; check actual API/version behavior and response media types.

### 14.1. Framework Exceptions Should Not Fall Back to Raw Responses

Verify:
- Bean validation errors.
- JSON deserialization errors.
- Missing headers/params.
- Authentication/security filter errors.
- Method not allowed.
- Unsupported media type.
- Async timeouts.
- Business state conflicts.
- Internal ORM/database exceptions.

Mapping only domain exceptions while ignoring security filters or parsers still leaves the error contract **inconsistent across execution paths**.

## 15. .NET/ASP.NET Core: Unifying Problem Details and Exception Flows

ASP.NET Core provides `ProblemDetails`, `IProblemDetailsService`, and exception/status-code middleware depending on version. An API needs to:
- Configure global exception handling.
- Map domain errors via a stable catalog.
- Return safe details without raw `Exception.Message`.
- Align validation/authorization/middleware errors under one contract.
- Attach a server-controlled request/trace ID.
- Never serve the developer exception page to clients.
- Write integration tests matching the actual framework version and pipeline order.

Illustrative pure mapper example:

```csharp
public sealed record PublicError(
    string Code,
    int Status,
    string Title
);

public static PublicError MapPublicError(
    string? trustedDomainCode)
{
    return trustedDomainCode switch
    {
        "VALIDATION_FAILED" =>
            new("VALIDATION_FAILED", 400, "Request validation failed"),
        "PERMISSION_DENIED" =>
            new("PERMISSION_DENIED", 403, "Permission denied"),
        "RESOURCE_NOT_FOUND" =>
            new("RESOURCE_NOT_FOUND", 404, "Resource not found"),
        "RESOURCE_CONFLICT" =>
            new("RESOURCE_CONFLICT", 409, "Resource conflict"),
        _ =>
            new("INTERNAL_ERROR", 500, "An unexpected error occurred"),
    };
}
```

**Limitation:** `trustedDomainCode` must be issued by the application/domain layer, never taken directly from the client request body. The mapper does not cover HTTP middleware or `Exception` types; production uses appropriate ASP.NET Core APIs and tests.

## 16. GraphQL Error Codes: HTTP Status and Field Errors Are Two Layers

GraphQL responses can look like:

```json
{
  "data": {
    "document": null
  },
  "errors": [
    {
      "message": "Resource not found",
      "path": ["document"],
      "extensions": {
        "code": "RESOURCE_NOT_FOUND",
        "request_id": "req_7f3a2c"
      }
    }
  ]
}
```

In GraphQL, `errors[].extensions.code` is commonly where machine-readable codes live by framework/application convention; names and semantics must be documented in the schema/contract/API docs. `extensions` is an extension area, meaning frameworks do not share one standardized built-in code set.

### 16.1. Do Not Equate GraphQL HTTP 200 With Complete Success

A GraphQL operation can return partial `data` alongside `errors` under field resolution and null propagation rules. HTTP status also depends on **GraphQL-over-HTTP transport behavior and media types**. Clients must inspect:
- HTTP transport status.
- The GraphQL `errors` array if present.
- `data` and specific fields.
- Public `extensions.code` if defined by contract.

**Never adopt a blanket rule that "GraphQL is always 200 regardless of error"** across parse, validation, and transport failures.

### 16.2. Format Errors Centrally

A GraphQL adapter can:
- Translate known domain errors into public `extensions.code`.
- Use `INTERNAL_ERROR` for unknown exceptions.
- Never copy raw database error messages into `message`.
- Never return stack traces inside `extensions`.
- Retain safe `path`/`locations` only when consistent with privacy policy.
- Define behavior for partial data, invalid inputs, and authorization failures.

### 16.3. Nested Resolvers and Permissions

A top-level query may permit viewing a document while nested `ownerEmail` or `downloadUrl` requires separate permissions. On failure:
- Never let a nested resolver emit a private value before erroring.
- Never reveal a resource via a specific domain error code before authorization.
- Test both `errors` and `data` to ensure private fields are absent.
- Prevent caches/DataLoaders from serving data across principals.

**Error contracts do not replace field- and resource-level authorization.**

## 17. gRPC, Queues, and Cross-Service Mapping

Internal systems may combine HTTP APIs, gRPC services, queues, and background workers. Not every transport uses HTTP statuses, yet **public semantics** can remain uniform.

Example:

| Business Situation | HTTP REST | Typical gRPC Status | Internal Event/Workflow |
| --- | --- | --- | --- |
| Invalid input | 400 or 422 | `INVALID_ARGUMENT` | Reject command |
| Missing auth | 401 | `UNAUTHENTICATED` | Refuse request |
| Unauthorized | 403 | `PERMISSION_DENIED` | Denied event |
| Resource not found | 404 | `NOT_FOUND` | No matching resource |
| State conflict | 409 | `ABORTED`/`ALREADY_EXISTS` by cause | Conflict event |
| Quota exceeded | 429 | `RESOURCE_EXHAUSTED` | Rate limit outcome |
| Dependency unavailable | 503 | `UNAVAILABLE` | Retryable failure |
| Internal defect | 500 | `INTERNAL` | Incident/alert |

**This table is guidance, not a mandatory one-to-one mapping.** Pick gRPC statuses according to specific semantics; for instance, version conflicts may use `ABORTED`, while duplicate creations may use `ALREADY_EXISTS`. Some RPC frameworks support structured error details like `google.rpc.ErrorInfo` with reason/domain/metadata; place only **safe metadata** there, never raw exceptions or secrets.

### 17.1. Never Forward Raw Exceptions Across Service Boundaries

A gRPC upstream can return an internal status, and a queue worker can report a processing failure. The gateway must **select a public mapping per the endpoint's contract**, never forwarding raw upstream messages to the Internet.

Illustrative flow:

```mermaid
flowchart LR
    A["Web/API client"] --> B["Public API gateway"]
    B --> C["Domain service / gRPC"]
    C --> D["Database / external provider"]
    D --> E["Internal diagnostic"]
    E --> F["Internal classification"]
    F --> G["Public error catalog"]
    G --> B
    H["Tracing + restricted logs"] --- E
```

### 17.2. Queue Retries Are Not Public Error Codes

A background job might have states `FAILED_RETRYABLE` and `FAILED_PERMANENT` in a workflow. Those are **job states**, not necessarily HTTP public codes. APIs should publish job/operation states under their own contract and never expose raw worker stack traces.

### 17.3. Lower-Layer Errors May Change Based on Caller Permissions

An upstream returning `NOT_FOUND` with private metadata does not mean the downstream client is authorized to know that specific resource exists. The public gateway must still evaluate **principal and privacy policy** before returning a specific code.

## 18. Retries, Idempotency, and `Retry-After`

A stable error code should come with **documented behavior**, e.g.:
- `VALIDATION_FAILED`: fix input before resending.
- `AUTHENTICATION_REQUIRED`: run auth flow.
- `PERMISSION_DENIED`: do not retry the same request hoping for access.
- `RESOURCE_CONFLICT`: refresh state or resolve version conflict.
- `RATE_LIMITED`: back off per policy.
- `DEPENDENCY_UNAVAILABLE`: bounded retry when the request is idempotent or carries an idempotency key.

### 18.1. Do Not Retry Every `5xx` Unconditionally

A `POST` may have been executed successfully downstream while the response was lost. Retrying without idempotency can **create duplicate transactions** or send emails twice.

Required:
- Idempotency keys for operations needing safe retries.
- Retry budgets, exponential backoff, and jitter.
- Checking which operations are retry-safe.
- Deadline/cancellation propagation.
- Server-side request deduplication where needed.
- Never using public codes to drive retries while ignoring action semantics.

### 18.2. Send `Retry-After` Only When Meaningful

For 429 or 503, `Retry-After` can be sent when policy provides an accurate/helpful value. This header follows HTTP syntax (delay-seconds or HTTP-date per specification), never reflecting raw user input.

**Do not fabricate a guaranteed retry time if the backend does not know.** Without reliable data, clients can apply their own backoff policies.

### 18.3. Do Not Leak Quota/Tenant Internals

A response can say "rate limited" without disclosing database table names, internal shards, rate algorithms, or another tenant's quota. Rate-limit headers should follow a consistent, security-reviewed policy.

## 19. Correlation IDs, Trace IDs, and Privacy

An error code tells **the type of error**; a correlation/request ID tells **the specific occurrence**. These are two separate layers.

A good request ID:
- Is sufficiently random/unpredictable where needed.
- Is generated at a trusted entry point or strictly validated.
- Contains no usernames, emails, access tokens, or secrets.
- Propagates in a controlled manner across services.
- Can locate logs/traces in internal monitoring systems.
- Is not a URL that implicitly grants log access.

### 19.1. Do Not Use Raw Client Headers as Log Identities

If the backend accepts `X-Request-ID` from clients and writes it verbatim to logs, attackers can inject control characters/line breaks or spoofed IDs to disrupt correlation.

Choose one of:
- Generate request IDs server-side.
- Or validate, bound length/charset, and normalize the header per trusted-proxy rules.

Structured logging still requires control-character handling. Never treat a request ID as a credential, and never return internal logs simply because the caller knows the ID.

### 19.2. Tracing and Parent-Child Relationships

In a request traversing gateway → API → DB service:
- Each span carries trace/span context per the tracing system.
- Public responses may include an opaque request ID.
- Internal logs correlate via trace ID.
- Sampling/retention must not leak PII.
- Never reflect arbitrary raw distributed tracing headers as public error fields.

**A correlation ID aids investigation; it does not replace hiding sensitive content.**

## 20. Error Logs Can Become Injection Sinks

An error message can contain user-controlled data. If a logger writes raw text lines, input with CR/LF can cause **log forging/log injection**. If a log viewer renders unescaped HTML, logger output can trigger XSS in the dashboard.

### 20.1. Structured Logging and Escaping

Prefer:

```javascript
logger.warn({
  request_id: req.requestId,
  code: "VALIDATION_FAILED",
  field: "email",
  input_size: inputLength,
}, "invalid input");
```

Avoid:

```javascript
// AVOID: raw user input easily leaks PII or causes log forging.
logger.warn("invalid value: " + req.body.email);
```

Even structured logs still require:
- Access control.
- PII/secret redaction.
- Retention and storage limits.
- Output encoding in log viewers.
- Event size caps.
- Exporter handling of control characters.
- Omitting raw SQL/GraphQL variables from default logs.

### 20.2. Error Cardinality Can Overload Observability

An `error_code` metric label must come from a **finite set of codes**, never set to `err.message` or a user's resource ID. Using raw messages as labels causes unbounded time-series growth, driving operational cost and breaking alerting.

**Consistent error codes are a cardinality-control tool**, in addition to helping clients decide how to react.

## 21. Safe Messages and Localization

An error catalog can define:
- Fixed `code`.
- Fixed `status` per endpoint contract.
- `message_key` for i18n.
- Safe default title/detail.
- List of publishable fields.
- Client actions/retry hints.
- Privacy class.

Internal metadata example:

```json
{
  "code": "VALIDATION_FAILED",
  "http_status": 400,
  "message_key": "errors.validation_failed",
  "retryable": false,
  "public_fields": ["field", "rule"]
}
```

For Vietnamese clients, `message` can read "Dữ liệu gửi lên không hợp lệ"; for English, "Request validation failed". **The code must stay unchanged**—never create `VALIDATION_FAILED_VI`.

### 21.1. Never Build Messages From Raw Error Values

Dangerous example:

```python
# AVOID: raw field value may contain secrets.
detail = f"Invalid email: {request.email}"
```

Replace with:
- `"Email address format is invalid."`
- Field key `"email"` from schema allowlist.
- Rule code `"INVALID_FORMAT"`.

If the UI needs to highlight the bad input, **the UI already holds what the user typed in the form**; the server need not echo it back in the error response.

### 21.2. Field-Level Validation Must Bound Paths

Parsers can return deeply nested paths, array indexes, and client-controlled object keys. Never emit them verbatim in public errors when there is a risk of:
- Exposing internal secrets/data structures.
- Producing oversized responses.
- Causing XSS if a frontend renders messages unsafely.
- Creating high-cardinality metrics.

Bound error counts, path depth, and map back to field names defined in the API schema.

## 22. Business Conflict Codes: Specific Enough and Properly Authorized

A `409 Conflict` can occur when:
- A resource is in a state disallowing the transition.
- Optimistic concurrency version mismatches.
- An idempotency key is reused with a different payload.
- An external reference duplicates an existing one.
- An operation is already in progress.

An API can define:
- `RESOURCE_CONFLICT`: generic.
- `VERSION_CONFLICT`: prompt refresh/version update.
- `OPERATION_IN_PROGRESS`: wait for job.
- `IDEMPOTENCY_KEY_REUSED`: adjust client request.

Yet for each code consider:
1. Is the caller permitted to know the resource state?
2. Does the code enable the client to take a distinct action?
3. Does it create an enumeration oracle?
4. Is it stable across migrations and backends?
5. Could any field/version metadata expose sensitive information?

### 22.1. Internal Constraint Names Do Not Dictate Public Codes

`users_email_key`, `orders_reference_unique`, or `fk_invoice_customer` are database constraint names. Never emit them directly in responses. The domain service should map **known, business-appropriate constraints** to corresponding public codes.

If a new or unknown constraint fires, use a safe fallback and alert; never turn every `IntegrityError` into `VALIDATION_FAILED`.

## 23. Distinguishing Client Errors, Server Errors, and Policy Denials

A request can be rejected for very different reasons. Choosing the **right public code** depends on *who is responsible for changing the condition to succeed*, not merely the exception class.

| Situation | Who Can Fix It? | Typical Appropriate Response |
| --- | --- | --- |
| Malformed JSON | Client fixes request | `400 INVALID_REQUEST` |
| Field outside schema | Client fixes request | `400/422 VALIDATION_FAILED` |
| Missing access token | Client authenticates | `401 AUTHENTICATION_REQUIRED` |
| Principal lacks permission | Policy/admin; do not retry unchanged request | `403 PERMISSION_DENIED` or `404` to hide existence |
| Stale optimistic lock version | Client refreshes and resends | `409 VERSION_CONFLICT` or `412` with preconditions |
| Quota/rate exceeded | Client backs off | `429 RATE_LIMITED` |
| Query template produces invalid SQL | Server developer | `500 INTERNAL_ERROR` |
| DB credentials unexpectedly lose grants | Server operator | `500/503` per failure semantics, not user `403` |
| External provider temporarily down | Service/operator | `503 DEPENDENCY_UNAVAILABLE` per architecture |
| Client accesses nonexistent resource | Client fixes resource reference | `404 RESOURCE_NOT_FOUND` |

### 23.1. `412 Precondition Failed` in Optimistic Concurrency

If an API uses HTTP conditional requests like `If-Match`/ETag, an unmet precondition can be represented by `412 Precondition Failed`. If the API does not use HTTP preconditions and relies on a custom business version field, `409 Conflict` is a common choice.

Do not apply `409` to every version failure without checking the contract; avoid forcing SDKs to infer semantics from message text.

### 23.2. `405` and `415` Are Transport/Protocol Errors

- `405 Method Not Allowed` for unsupported HTTP methods; honor `Allow` header semantics where appropriate.
- `415 Unsupported Media Type` when the request media type is unsupported.
- `413 Content Too Large`/Payload Too Large for oversized bodies per HTTP version/terminology.
- `406 Not Acceptable` can arise from content negotiation.

These errors are often generated by frameworks/proxies **before the controller**. For a uniform error envelope, configure transport middleware and edge/proxy behavior too, without breaking header semantics.

### 23.3. Never Turn Network Errors Into Definitive Business Claims

A provider timeout does not prove a payment **failed** or was **never processed**. Public codes should reflect **known state** such as `OPERATION_STATUS_UNKNOWN` when business reconciliation is required, rather than falsely reporting `PAYMENT_DECLINED`. On retry, use idempotency and status reconciliation.

**Consistent error codes are also a matter of business outcome accuracy.**

## 24. Error Oracles Do Not Live Solely in `code` or `message`

An attacker can observe:
- HTTP status.
- Public code.
- Response body length and field set.
- Headers such as `Location`, `WWW-Authenticate`, `ETag`, `Cache-Control`.
- Redirect behavior.
- Response timing.
- Rate-limit behavior.
- Side effects like emails or webhooks.
- Differing data/null values.
- GraphQL partial `data`/`errors`.
- Connection termination or retry patterns.

If an application unifies only `message` while status, headers, or timing still differ between "document exists without permission" and "does not exist", resource enumeration remains possible.

### 24.1. An Anti-Enumeration Policy Must Evaluate the Entire Observable Response

For APIs looking up resources where existence must stay hidden, policy can specify:
1. `404 RESOURCE_NOT_FOUND` for both missing and forbidden-hidden.
2. Identical response body structure.
3. No extra fields like `ownerId`, `archivedAt`, or `isLocked`.
4. Consistent, privacy-safe `Cache-Control`.
5. No easily observable redirect differences.
6. No exploitable timing gaps under the threat model.
7. Uniform rate limiting per policy.
8. Internal logs still record the real reason for operations.

**Never promise strict "constant-time" execution for an entire HTTP request.** Query plans, networks, and caches make that impractical; measure, reduce exploitable variance, and enforce rate limits.

### 24.2. Hiding Existence Is Not Always the Goal

In a public catalog lookup API, distinguishing an item that does not exist from an item that exists but cannot be purchased may be a valid requirement. Decisions should follow **business/privacy policy**, never accidental error leaks.

### 24.3. Identical 500s Do Not Neutralize SQL Injection

An injectable query can return data or alter timing without ever throwing an exception. **Injection must be fixed at query construction**, while consistent error responses only curb specific inference channels.

## 25. Error Responses Are Output Sinks: Avoid XSS, Header Injection, and Log Injection

Error strings are commonly displayed in:
- Browser toasts/dialogs.
- Server-rendered HTML error pages.
- Mobile apps.
- Support dashboards.
- Audit/log viewers.
- CLI output.
- HTTP headers or redirect URLs.

### 25.1. JSON Serialization Is Unsafe If Embedded Into HTML

An API returning JSON with the proper media type and text content poses less direct HTML risk than a server rendering values into HTML. However, if the frontend runs:

```javascript
// AVOID: raw error text becomes HTML markup.
errorPanel.innerHTML = error.message;
```

then backend error messages become an **HTML sink**. Even if current server messages are static, a future change could introduce raw input.

Prefer:

```javascript
errorPanel.textContent =
  safeLocalizedMessageForCode(error.code);
```

`safeLocalizedMessageForCode` looks up `code` from a client-controlled i18n catalog; never inject raw error details as HTML.

### 25.2. HTTP Response Headers Have Their Own Grammar

Never put raw exceptions or user input into `Location`, `Content-Disposition`, `WWW-Authenticate`, or custom error headers. Use HTTP framework APIs and validate header values. A JSON-escaped or HTML-escaped message is **not HTTP header-safe**.

### 25.3. XML Error Messages Require an XML Writer

If a SOAP/XML API emits faults:
- Choose public fault codes from an allowlist.
- Put safe messages into XML text nodes via a serializer.
- Never concatenate raw stack traces into XML tags/attributes.
- Enforce valid XML characters.
- Never turn Fault details into database diagnostics dumps.

### 25.4. Error Logging Must Not Record Unbounded Raw Payloads

Long inputs can bloat logs or cause log forging when concatenated. Instead of `"Invalid JSON: " + requestBody`, log `payload_bytes`, request ID, parser category, and allowlisted field names.

## 26. Unit Tests: Public Mapping Must Reject Spoofed Exceptions

Using `node:test` and `assert/strict` with the helper from Section 11:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import {
  PublicApiError,
  classifyForClient,
} from "./error-policy.mjs";

test("known domain failure has stable status", () => {
  const result = classifyForClient(
    new PublicApiError("RESOURCE_CONFLICT")
  );

  assert.equal(result.code, "RESOURCE_CONFLICT");
  assert.equal(result.status, 409);
  assert.equal(result.title, "Resource conflict");
});

test("unknown exception becomes INTERNAL_ERROR", () => {
  const result = classifyForClient(
    new Error("DB query references private relation")
  );

  assert.equal(result.code, "INTERNAL_ERROR");
  assert.equal(result.status, 500);
  assert.equal(
    result.title,
    "An unexpected error occurred"
  );
});

test("spoofed code property does not become public code", () => {
  const driverError = new Error("private DB detail");
  driverError.code = "PERMISSION_DENIED";

  const result = classifyForClient(driverError);

  assert.equal(result.code, "INTERNAL_ERROR");
  assert.equal(result.status, 500);
});

test("unknown codes cannot be constructed as public errors", () => {
  assert.throws(
    () => new PublicApiError("DB_INTERNAL_TABLE_NAME")
  );
});
```

These tests matter because driver exceptions often carry a `code` property; if middleware blindly reads `err.code` and trusts it as a public error code, **internal details can slip into the contract**.

### 26.1. Verify Catalog Invariants

```javascript
import { ERROR_POLICY } from "./error-policy.mjs";

const CODE_PATTERN = /^[A-Z][A-Z0-9_]{2,63}$/u;

test("all public error names are stable identifiers", () => {
  for (const [code, spec] of Object.entries(ERROR_POLICY)) {
    assert.equal(CODE_PATTERN.test(code), true);
    assert.equal(Number.isInteger(spec.status), true);
    assert.ok(spec.status >= 400 && spec.status <= 599);
    assert.equal(typeof spec.title, "string");
    assert.ok(spec.title.length > 0);
  }
});
```

**Note:** This test belongs in the same test module with the `test` and `assert` imports from the example above; both tests reference the **exact same `ERROR_POLICY` registry** declared in Section 11.

### 26.2. Do Not Assert Exact Message Text Across Every Language

When testing localization, verify message keys and fallback behavior. The **machine contract** relies on `code`, status, and response shape; wording can be refined without breaking the API.

## 27. Integration Tests: HTTP Status, Content Type, and Response Shape

Unit-testing `classifyForClient` alone does not prove proxies, parsers, or auth middleware honor the error contract. Test against the application's actual HTTP server.

HTTP test pseudocode example:

```javascript
// PSEUDOCODE: use the product's HTTP test client.
const response = await httpClient.post("/orders", {
  json: {
    quantity: "not-a-number",
  },
  auth: validTestUser,
});

assert.equal(response.status, 400);
assert.match(
  response.headers["content-type"],
  /^application\/problem\+json\b/
);

const problem = await response.json();
assert.equal(problem.code, "VALIDATION_FAILED");
assert.equal(problem.status, response.status);
assert.equal(typeof problem.request_id, "string");

assert.equal(problem.stack, undefined);
assert.equal(problem.sql, undefined);
assert.equal(problem.db_sqlstate, undefined);
```

**This pseudocode has no built-in `httpClient` implementation**; use `supertest`, `fetch` against a test server, or an appropriate framework test client. Never run against production.

### 27.1. Cover Every Error Layer

An HTTP integration test suite should cover:
- Malformed JSON.
- Oversized bodies.
- Unsupported media types.
- Missing tokens.
- Invalid/expired tokens.
- Unauthorized principals.
- Nonexistent resources.
- Existing resources hidden by permissions.
- Business conflicts.
- Rate limits.
- Dependency failures.
- Unknown exceptions.
- Exceptions after response headers are sent.
- Query/controller timeouts.
- Validation field errors.

**Testing only domain errors while skipping reverse proxies or auth middleware leaves the system returning inconsistent error formats.**

### 27.2. Test Contract Headers

- `Content-Type`.
- `Cache-Control` on error responses carrying private data.
- `WWW-Authenticate` when required by HTTP auth schemes.
- `Retry-After` when rate/availability policies specify valid values.
- Application baseline security headers.
- Absence of raw header injection from user input.

Do not require a header on every error type if its HTTP semantics do not apply.

## 28. Security Tests: No Diagnostics Exposed in Responses

A set of tests should inject **controlled simulated errors** in repositories/services to verify public mapping. There is no need to run exploit payloads in production.

Example generic check helper:

```javascript
import assert from "node:assert/strict";

function assertNoInternalDiagnostic(body) {
  const encoded = JSON.stringify(body);

  for (const forbidden of [
    "postgres://",
    "jdbc:",
    "SELECT * FROM internal_",
    "private_table",
    "node_modules/",
    "Traceback (most recent call last)",
    "password=",
  ]) {
    assert.equal(
      encoded.includes(forbidden),
      false,
      "Internal diagnostic leaked"
    );
  }
}
```

These are **sample sentinel strings in tests**, not a claim that blacklisting makes code secure. Real protection comes from the server **never copying raw diagnostics** into public bodies and building responses strictly from **allowlisted fields**.

### 28.1. Test Unknown Error Mapping Across Every Boundary

Inject hypothetical errors:
- DB syntax/internal driver exception.
- DB connection failure.
- ORM model error.
- File permission exception.
- External HTTP client exception.
- Template rendering exception.
- XML parsing exception.
- GraphQL resolver exception.

Expectation: **stable public contracts without leaking internal details**, while internal metrics/logs still classify the failures for operations.

### 28.2. Test That Database Permission Errors Do Not Become HTTP 403

A test where the service account lacks `UPDATE` privilege triggers a DB insufficient-privilege error. That is a **server configuration or code bug**, requiring a public `INTERNAL_ERROR`/availability mapping rather than concluding the end user lacked business permission.

### 28.3. Test Enumeration Across Full Response Profiles

In staging, using controlled resource inputs:
- A nonexistent ID.
- An ID belonging to another tenant that the caller cannot know about.

If policy requires hiding existence:
- Equal HTTP statuses.
- Equal codes.
- Bodies/headers contain no distinguishing details.
- Zero owner/state leaks.
- Response times measured and evaluated for significant gaps per threat model.
- Zero differing external side effects.

**Never claim "constant time" from a handful of samples**, nor treat a single timing test as absolute proof. Statistical observation and request rate limiting are what reduce exploitability.

## 29. Testing GraphQL: Codes in `extensions` and Partial Data

A GraphQL field can fail while other fields still return data. Tests must inspect:
- `errors[].extensions.code` against the catalog.
- `errors[].message` free of raw internal exceptions.
- `data` holding partial values matching nullability.
- Private fields omitted when authorization fails.
- `path`/`locations` exposing no out-of-policy information.
- `request_id` traceable internally.
- HTTP transport status matching the GraphQL-over-HTTP implementation.

Expected response example when an authorized field returns not-found:

```json
{
  "data": {
    "report": null,
    "viewer": {
      "id": "me"
    }
  },
  "errors": [
    {
      "message": "Resource not found",
      "path": ["report"],
      "extensions": {
        "code": "RESOURCE_NOT_FOUND",
        "request_id": "req_7f3a2c"
      }
    }
  ]
}
```

**This example is an illustrative contract**, not an assertion that every GraphQL runtime emits the exact same shape under differing schemas/`NonNull` definitions. Clients must not rely solely on HTTP 200.

### 29.1. Test Resolver Error Masking

A resolver intentionally throws an exception containing a database table name in a test fixture. The GraphQL error formatter must replace it with `INTERNAL_ERROR` and a safe message. Never use `err.originalError.message` as the default public GraphQL `message` in production.

### 29.2. Error Paths Are Not Data Access Controls

`path` helps clients see which field failed; however, if field paths or dynamic keys contain private IDs, evaluate whether extra info leaks. Error masking is only one part of a data access policy.

## 30. Error Codes and API Versioning

Public error codes are **client contracts**, so arbitrary changes can cause breaking changes.

### 30.1. Change Principles

- **Adding a code:** review semantics, status, disclosure permissions, and client fallback.
- **Renaming a code:** treat as a breaking change unless clear aliases/migrations exist.
- **Changing HTTP status:** can break retry/auth flows.
- **Changing an existing code's meaning:** avoid; one code must never serve two conflicting actions.
- **Removing a code:** deprecate and provide a migration path.
- **Changing messages:** usually non-breaking if clients do not parse message strings.
- **Adding safe fields:** check compatibility/privacy and size limits.

### 30.2. Catalogs Need Owners and Documentation

Document each code, for example:

```yaml
code: RESOURCE_CONFLICT
http_status: 409
summary: Resource cannot be changed in current state
exposure: public_after_authorization
client_action: refresh_or_resolve_conflict
retry_policy: conditional
owner: order-domain
```

This is solely a **lesson example of catalog content**, not an instruction to create another metadata file. `owner` is a hypothetical team/domain owner; `exposure` and `retry_policy` are project-defined policy terms.

### 30.3. Backward Compatibility With Older Clients

Clients should fall back cleanly on **unknown codes**:
- Rely on HTTP status class or generic error UX.
- Never treat an unknown code as success.
- Never retry infinitely.
- Never show raw codes/stacks as end-user messages.
- Emit telemetry by code with bounded cardinality.

Servers should document stable codes in OpenAPI/SDK documentation or an error-catalog contract; snapshot tests can lock down **code/status/shape** without snapshotting raw localized messages across every language.

## 31. Case Study: Invoice Export API and Error Leak Risks

A multi-tenant system exposes:

```http
GET /api/invoices/{invoiceId}/export
Authorization: Bearer ...
Accept: application/pdf
```

Steps:
1. Authenticate principal.
2. Validate invoice ID.
3. Load invoice with tenant scope.
4. Authorize action `invoice:export`.
5. Read invoice data.
6. Render PDF.
7. Return file or error.

### 31.1. Initial Design Had Multiple Leak Paths

```text
Unknown invoice ID       -> 404 "Invoice missing"
Other tenant invoice     -> 403 "Invoice belongs to tenant-X"
Invalid invoice state    -> 400 "SQL query failed: ..."
PDF service unavailable  -> 500 "renderer on host..."
PDF timeout              -> 200 {"error":"timeout"}
Invalid ID syntax        -> 500 stack trace
```

Risks:
- Callers can distinguish whether a document exists in another tenant.
- Tenant/DB/render service names leak.
- API clients retry improperly based on statuses.
- Timeout errors are counted as successes in metrics.
- Inconsistent request IDs hinder tracing.
- Query errors can serve as error oracles in SQL injection scenarios.
- The render service may process unauthorized data before ACL checks run.

### 31.2. Standardized Design

| Situation | HTTP Status | Public Code | Internal Category |
| --- | --- | --- | --- |
| Malformed ID format | 400 | `VALIDATION_FAILED` | `INVALID_INVOICE_ID` |
| Missing token | 401 | `AUTHENTICATION_REQUIRED` | `TOKEN_MISSING` |
| ID does not exist | 404 | `RESOURCE_NOT_FOUND` | `INVOICE_MISSING` |
| ID belongs to another tenant under existence-hiding policy | 404 | `RESOURCE_NOT_FOUND` | `INVOICE_HIDDEN` |
| Caller lacks export permission and is allowed to know resource | 403 | `PERMISSION_DENIED` | `EXPORT_NOT_ALLOWED` |
| Invoice not eligible for export (caller authorized to know) | 409 | `RESOURCE_CONFLICT` | `INVOICE_NOT_FINALIZED` |
| PDF renderer temporarily unavailable | 503 | `DEPENDENCY_UNAVAILABLE` | `RENDERER_UNAVAILABLE` |
| SQL query template defect | 500 | `INTERNAL_ERROR` | `DB_QUERY_DEFECT` |
| Unexpected exception | 500 | `INTERNAL_ERROR` | `UNCLASSIFIED_EXCEPTION` |

**Specific scope:** this is an illustrative policy; if export runs as an asynchronous job, the API may return `202 Accepted` upon job acceptance and publish separate job status instead of `503` in every case. What matters is keeping the contract consistent with the real architecture.

### 31.3. Security Flow

```mermaid
flowchart TD
    A["GET invoice export + token"] --> B["Body/path limits + basic parse"]
    B --> C["Authenticate principal"]
    C --> D["Validate invoice ID type"]
    D --> E["Scoped lookup + authorization"]
    E --> F{"Export permitted?"}
    F -->|"No, hide existence"| G["404 RESOURCE_NOT_FOUND"]
    F -->|"Yes"| H["PDF render bounded job"]
    H --> I{"Renderer success?"}
    I -->|"Yes"| J["Authorized PDF response"]
    I -->|"Unavailable"| K["503 DEPENDENCY_UNAVAILABLE"]
    I -->|"Unknown defect"| L["500 INTERNAL_ERROR"]
    M["Safe error mapper + request ID"] --- G
    M --- K
    M --- L
    N["Restricted logs/metrics/traces"] --- M
```

### 31.4. Never Fix Responses While Skipping Business Controls

Even when returning the exact same `404` for cross-tenant documents, a flawed DB query could still return another tenant's PDF if unscoped. Maintain:
- SQL parameter binding.
- Tenant/resource authorization before export.
- PDF rendering never processing unauthorized documents.
- Output file responses free of another resource's sensitive data.
- Resource quotas/timeouts.
- Error response masking.
- Access-controlled tracing and logs.

**Error consistency reduces certain information channels; it never replaces data access controls.**

### 31.5. Case Study Testing

1. Missing token → 401 + stable code.
2. Malformed ID → 400 or defined policy, no DB exception leak.
3. Missing vs. hidden invoice → identical public code/status/shape per policy.
4. Authorized invoice → PDF with correct content type, no other documents leaked.
5. Export not ready → 409 + appropriate code, no private state leaked to unauthorized callers.
6. Renderer unavailable → 503 + appropriate retry semantics.
7. Unknown renderer exception → 500 + generic public message.
8. Internal DB error → 500, no raw SQL/SQLSTATE/table names.
9. Response request ID matches internal trace event.
10. Concurrent retries use idempotency if export creates side effects.
11. Status/headers/body consistent across controller, middleware, and gateway.
12. Metrics categorize error codes accurately without high-cardinality labels.

## 32. Common Anti-Patterns

| Anti-Pattern | Problem | Alternative |
| --- | --- | --- |
| Returning raw `err.message` | Leaks SQL/stack/secrets | Safe public catalog |
| Using exception class as public code | Ties API to implementation | Explicit domain/public mapping |
| Each controller uses its own response shape | Clients must guess | Centralized error handler |
| Generating `code` from input/SQLSTATE | Injection/oracle/high cardinality | Allowlisted constants |
| Returning HTTP 200 for all REST errors | Breaks monitoring/retries | Accurate HTTP semantics |
| Returning 500 for all invalid inputs | Unnecessary client retries | `400`/`422` per contract |
| Returning 403 for DB permission errors | Confuses DB grant with user ACL | Appropriate server error/alert |
| Returning `EMAIL_ALREADY_REGISTERED` in hidden-account flows | Account enumeration | Policy-neutral response |
| Differing 403/404 by resource existence when hiding | BOLA oracle | Identical observable error policy |
| Same message but different timing/headers | Oracle still exists | Review full response profile |
| Fabricated `Retry-After` | Misleads client retries | Policy-grounded hints |
| Auto-retrying non-idempotent POST | Duplicate side effects | Idempotency and backoff |
| Using raw request ID header | Log forging/correlation spoofing | Generate/validate trusted ID |
| Echoing raw invalid field value | Leaks PII/tokens | Safe field code |
| Unbounded `field_errors` | Oversized response/leak | Field allowlist + cap |
| Putting error messages into HTML via `innerHTML` | UI XSS | i18n catalog + `textContent` |
| Logging full request body on errors | Leaks secrets/PII | Structured redacted logs |
| Using `err.message` as metric label | High cardinality | Fixed public/internal categories |
| GraphQL formatter copying `originalError` | Leaks resolver internals | Safe masking |
| Gateway forwarding raw gRPC messages | Leaks topology/internals | Transport-specific mapping |
| Hiding 500s instead of fixing SQL concat | Injection persists | Prepared statements |
| Mapping all unique violations to duplicate-email | Enumeration | Contextual privacy mapping |
| Renaming public codes without versioning | Breaks SDKs | Deprecation/migration tests |

## 33. Code Review Checklist: Consistent Error Codes

1. Does a public error catalog exist with clear owners, names, and semantics?
2. Is there a stable code naming convention containing no user input or internals?
3. Are HTTP statuses and body codes mapped consistently?
4. Do responses use Problem Details or one fixed envelope?
5. Do `application/problem+json`/`application/json` responses use the exact media type?
6. Do unknown exceptions fail closed to a generic internal error?
7. Are raw `err.message`, SQLSTATE, SQL text, and stack traces blocked from public responses?
8. Is each known exception mapped **by business context** rather than blindly by class?
9. Are DB permission errors kept distinct from end-user permissions?
10. Are 400/401/403/404/409/422/429/500/503 used with accurate semantics?
11. Do 405/413/415 and proxy/parser errors share the same contract?
12. Are `WWW-Authenticate`/`Retry-After`/`Allow` used properly when needed?
13. Are validation field errors bounded in count and constrained by a field allowlist?
14. Do error details avoid echoing raw emails/tokens/PII?
15. Are unknown resources and unauthorized-hidden resources handled per privacy policy?
16. Do bodies, statuses, headers, redirects, and timing avoid creating oracles?
17. Do login/reset flows prevent enumeration per policy?
18. Do SQL queries use parameter binding to prevent the root cause of injection?
19. Does the error formatter mask resolver/GraphQL internals?
20. Can partial GraphQL data leak private fields before authz?
21. Are gRPC/queue/dependency errors prevented from leaking verbatim publicly?
22. Are business conflicts stable and disclosed only after authorization checks?
23. Are `retryable` codes paired with idempotency/backoff/deadline policies?
24. Is `Retry-After` grounded in real policy rather than fabricated?
25. Are correlation IDs generated/validated at a trusted boundary?
26. Are logs structured, redacted, and governed by retention/access controls?
27. Are log injection and HTML log viewer risks mitigated?
28. Does the `error_code` metric label have bounded cardinality?
29. Are global middleware/exception handlers registered in the right order and catching async errors?
30. Are headers-sent/streaming failures handled appropriately?
31. Does client logic rely on `code` rather than parsing localized messages?
32. Do clients have safe fallbacks for unknown error codes?
33. Do public codes have lifecycle/versioning and documentation?
34. Do contract tests cover middleware/proxy/auth/parser errors?
35. Do security tests simulate DB exceptions and verify no diagnostics leak?
36. Are cross-tenant vs. nonexistent resources tested across the full response profile?
37. Do tests verify trace IDs and internal log correlation?
38. Do incident alerts classify 5xx/dependency/permission failures?
39. Is masking verified not to suppress server-side error reporting?
40. Is private content inside errors checked for authorization before publishing?

**Never conclude "safe" merely because every response has a `code` field.** Verify **how the code is chosen, what it discloses, whether HTTP/transport semantics are preserved, and whether underlying injection flaws have been fixed**.

## 34. Self-Assessment Questions

1. Why should a public error code stay stable when messages are translated?
2. How does an HTTP status differ from `error.code`?
3. Why should SQLSTATE not be converted directly into a public code?
4. Why must a driver error carrying a `code` property not be trusted as a domain error?
5. What fields should `INTERNAL_ERROR` contain?
6. How does an error registry help bound metrics cardinality?
7. What purpose does the `application/problem+json` media type serve?
8. How do `type` and `instance` differ in Problem Details?
9. Why should the `status` field in a problem body match the HTTP response status?
10. When does 401 differ semantically from 403?
11. When might a server use 404 to hide resource existence?
12. Why are identical response codes alone insufficient to prevent user enumeration?
13. Under what conditions might forgot-password need an identical 202 response?
14. Should a `23505` database error always become "email already exists"?
15. Is `42501` from a DB role lacking privileges equivalent to an end-user 403?
16. Does a SQL syntax exception usually indicate a server bug or a client error?
17. Why does hiding raw SQL errors not replace prepared statements?
18. What can error-based injection learn from responses?
19. What should Node.js error middleware do with an unknown exception?
20. In Express 4 vs. 5, what must be checked regarding async error propagation?
21. What sensitive data can `RequestValidationError` contain?
22. Do FastAPI global handlers automatically cover all proxy errors?
23. What contract does GraphQL `errors[].extensions.code` represent?
24. Why can GraphQL return partial `data` together with `errors`?
25. Why do nested GraphQL resolvers need dedicated authorization?
26. Do gRPC statuses always map one-to-one with HTTP statuses?
27. Why should you not immediately retry every POST receiving 503?
28. What values may `Retry-After` legally send?
29. Should a request ID be used as a credential to retrieve logs?
30. Why can a raw client `X-Request-ID` cause log forging?
31. Why must error text never be passed directly into `innerHTML`?
32. Why should metric labels never use raw exception messages?
33. When does `409` differ from `412` in optimistic concurrency?
34. Can security leak tests run without firing exploit payloads in production?
35. How do you test that a DB error is not mapped into a caller 403?
36. If 404s for unknown vs. unauthorized-hidden differ in timing, what risk remains?
37. When renaming a public code, how must backward compatibility be evaluated?
38. If a request fails after performing a side effect, what should the error code reflect?
39. What makes something a **contract test** for error handling rather than merely unit-testing a helper?
40. Which defensive layers must remain in place even after error codes are standardized?

## 35. Summary

**Consistent error codes** form a public contract that helps clients act accurately, helps backends observe cleanly, and limits **information disclosure through error responses**. A well-designed system separates:
- **HTTP/transport status** per protocol semantics.
- **Stable public machine code** from an allowlist.
- **Safe title/detail** for humans, ready for localization.
- **Request/trace ID** for incident lookup.
- **Internal diagnostics** in access-controlled, redacted logs/metrics/traces.

Keep raw database errors, SQLSTATEs, stack traces, filesystem paths, query text, tokens, and user input out of responses. Mapping must be **deliberate according to business context and privacy policy**, falling back to `INTERNAL_ERROR` for unclassified exceptions. In particular, 401/403/404 and account/resource states must be handled so they **do not create enumeration oracles** beyond what the caller is authorized to learn; besides codes and messages, audit headers, timing, and side effects.

For REST, `application/problem+json` or a consistent envelope works well. For GraphQL, handle `errors`, `extensions.code`, and partial data; for gRPC, align mappings with transport semantics. Middleware, parsers, auth filters, gateways, and background services should share one **behavioral catalog**, without forcing identical HTTP statuses across every transport. Retries must depend on idempotency and resource policy, not `5xx` alone.

Finally, **consistent error handling does not fix SQL/NoSQL/XPath/template injection**: prepared statements, typed filters, variable binding, output encoding, authorization, least privilege, and resource limits remain required at their respective boundaries. Likewise, safe error responses never replace internal logs and traces needed to detect, investigate, and fix root causes.

**Key code review question:** "When a request fails, does the caller see **only the error category they are permitted to know** with a stable code, or can they infer system internals, unauthorized data, and secret state from response differences—and has the root bug been fixed at the proper parser or permission boundary?"
