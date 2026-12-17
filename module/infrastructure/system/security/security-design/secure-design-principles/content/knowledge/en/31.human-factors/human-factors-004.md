# Error Messages That Do Not Leak Data

## Learning Objectives

After this lesson, learners can:

- Explain why **error messages are an attack surface** and identify data that can leak via UI, HTTP responses, CLI, emails, logs, or support services.
- Design messages clear enough for users to know their next step without exposing the existence of accounts, resources, sensitive data, or system internals.
- Separate **safe external messages** from **protected internal technical evidence**; define access and retention policies for each channel.
- Establish grouped error-mapping rules and consistent status codes and response payloads across trust boundaries.
- Test for information disclosure via message content, status codes, timing, response size, and behavioral differences across processing paths.

**Module Context — Secure Design Principles:** This lesson belongs to *Human factors* and applies **least privilege, secure defaults, defense in depth, attack surface reduction**, and **fail-secure error handling**. Error messages sit right where users interact with security controls. Overly detailed messages help attackers infer data; overly vague messages push users toward unsafe actions or leave them stuck. Good design solves both problems at once.

## 1. Why Are Error Messages Part of Secure Design?

Consider a customer profile management application. When a user enters a profile ID, the system returns:

> `Customer 9876 exists, but you are not in the finance group so you cannot view it`.

This message leaks **customer existence**, how the system models authorization, and potentially business relationships. The caller does not need to read the profile to extract information. Another example is a login endpoint returning `Email does not exist` for unregistered addresses, versus `Incorrect password` for registered ones. Comparing the two responses reveals which accounts exist.

For technical failures, responses like `SQLSTATE 23505: duplicate key value violates unique constraint users_email_key` expose table names, columns, and data constraints; stack traces expose library names, server paths, and service addresses. Responses may even accidentally include tokens, account numbers, or third-party payloads.

**The goal is not to hide all error information.** Users still need to know what can be fixed, whether the action ran, whether to retry, and how to seek help. The rule is: **disclose only information that the recipient is already authorized to know and needs in order to act safely**.

An effective error message has four traits:

1. **Truthful:** describes a confirmed outcome; never promises “email sent” when the system does not know if sending succeeded.
2. **Actionable:** guides fixing input, re-authenticating, retrying later, or contacting support when appropriate.
3. **Non-leaking:** avoids confirming identities, resources, internal policies, secrets, topology, or lower-layer fault details.
4. **Consistent:** cases meant to remain confidential cannot be distinguished via another easily observable response field.

## 2. Classifying Data at Risk of Leaking Through Errors

| Information Type | Unsafe Message Example | Risk |
| --- | --- | --- |
| **Identity existence** | “Account `alice@example.com` is not in the system” | User enumeration, targeted phishing, or credential stuffing |
| **Resource existence** | “Record `doc-713` belongs to tenant B” | Cross-tenant probing, inferring business relationships |
| **Permission details** | “You need role `super_finance_admin`” | Exposing role structure and control workflows |
| **Personal or business data** | “Card number ... declined due to...” with full details | PII and transaction content leakage |
| **Secrets and credentials** | URLs with API keys, Authorization headers, cookies | Session hijacking or unauthorized service calls |
| **Internal architecture** | DB names, SQL, tables, columns, directories, containers, stack traces | Aids vulnerability exploitation or target mapping |
| **Vendor details** | Raw payment gateway errors, internal endpoints | Exposes third parties, contracts, or operational codes |
| **Sensitive operational state** | “Security backups are disabled” shown publicly | Reveals vulnerable time windows |

Do not inspect only UI strings. Information can also leak via:

- HTTP statuses, headers, JSON fields, redirect URLs, cookies, HTML content, and CDN/proxy error pages.
- Email bodies, push notifications, webhooks, and support ticket records.
- Browser console logs, analytics, client crash reports, automated screenshots, and URLs containing input data.
- GraphQL query results, gRPC status details, batch errors, CLI output, and public API responses.
- Measurable differences in processing latency, response size, caching, or rate-limit behavior.

Even an `error_code` field leaks information if the code is too specific, such as `USER_EXISTS_BUT_PASSWORD_WRONG`. **Rewording the text while keeping sensitive error codes does not fix the issue.**

## 3. Start from the Threat Model and Trust Boundaries

Error message design should start at **trust boundaries**, not by rewriting strings. For a multi-tenant API, a typical flow looks like:

```mermaid
flowchart LR
    U["User / Client"] --> G["Gateway / BFF"]
    G --> A["Application + authn / authz"]
    A --> D[("Database / Internal services")]
    A --> X["External partners"]
    A --> T["Security log / Collector"]
    G --> U
    T --> R["Authorized investigators"]
```

At each boundary, ask:

1. **Who controls the input?** Outsiders can pick emails, profile IDs, headers, URL paths, and attempt counts.
2. **Who is authorized to read the output?** Unauthenticated clients, restricted users, admins, other tenants, or integrated systems?
3. **What must remain internal only?** SQL, existence checks, real identities and tenants, policy rules, SDK faults, or vendor details.
4. **What is observable indirectly?** Different statuses, latency differences, redirects, longer payloads, retry behavior, or delivered emails.
5. **What evidence is needed for investigation?** Internal error code, request ID, trace ID, cause category, failing component, and timestamp—not necessarily raw sensitive payloads.

### 3.1. Perspectives from Four Roles

| Role | Information They Should See | Information They Should Not See Automatically |
| --- | --- | --- |
| **Unauthenticated user** | Generic login/recovery messages; guidance to re-enter or retry later | Which accounts exist, another account’s MFA methods, internal policies |
| **Authenticated user** | Errors on resources they are allowed to know about, input fields to fix | Other tenants’ resources, service secrets, backend internals |
| **Support agent** | Reference code, timestamp, processing status within assigned scope | Out-of-scope customer data, tokens, raw stack traces |
| **Authorized on-call engineer** | Sanitized events, correlated traces/logs, and controlled technical causes | Unnecessary secrets, personal data outside investigation scope |

Being logged in **does not mean seeing all error details**. Access depends on tenant, resource, action, and purpose. “Logged in” is not a license to display technical internals or reveal denied resources.

## 4. Two Channels: Public Feedback and Internal Diagnostics

Errors carry rich context, yet only an **approved subset** crosses the boundary to the client:

```mermaid
flowchart TD
    E["Exception or failure result"] --> C["Trusted error classifier"]
    C --> P["Map to public code + message"]
    C --> L["Write structured internal event"]
    P --> O["HTTP / UI / email / API"]
    L --> S[("Access-controlled log store")]
    S --> I["Investigate via request ID"]
```

These are not two copies of the same `exception.message` with varying verbosity. The **external channel** uses a controlled catalog of codes and messages. The **internal channel** logs investigative context after filtering and sensitivity labeling; never log entire raw requests or stack traces by default.

### 4.1. Safe Response Example

For an unexpected server error:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "code": "INTERNAL_ERROR",
  "message": "Unable to complete the request right now. Please try again later.",
  "request_id": "req_7d2f"
}
```

**Never** return `exception.message`, SQL, file paths, hostnames, or credentials in this response. `request_id` is server-generated, sufficiently unpredictable, and linked to internal logs per policy. It helps support look up the event, **not** act as a bearer key granting log/trace access. If using `trace_id`, evaluate linkability exposure; usually expose only an approved public correlation ID.

A corresponding diagnostic event might look like:

```json
{
  "event": "request.failed",
  "time": "2026-12-03T04:30:00Z",
  "request_id": "req_7d2f",
  "service": "profile-api",
  "route_template": "POST /profiles",
  "public_code": "INTERNAL_ERROR",
  "internal_reason": "DB_WRITE_UNAVAILABLE",
  "outcome": "failed",
  "incident_group": "storage-unavailable",
  "tenant_ref": "tenant_opaque_42"
}
```

This event uses controlled IDs and cause categories. When stack traces must be stored, send them to an appropriately protected sink with sensitive-data filtering. Never dump raw request bodies into logs just for “easy debugging”.

### 4.2. Rules for the Error Mapper

- Only errors **explicitly classified by the application and marked safe for disclosure** receive specific public messages.
- Unexpected exceptions, SDK errors, or external service errors pass through a generic mapper; unknown fields are dropped rather than serializing the whole object.
- Public codes must be stable, clearly documented, and never leak details hidden by authorization policies.
- Internal errors and client responses share `request_id` so issues can be investigated without exposing internals.
- Responses generated by proxies, API gateways, web servers, apps, and workers must follow consistent rules; if a reverse proxy renders a detailed debug page, app-level sanitization is defeated.

## 5. Choosing Detail Levels Appropriate to the Error Type

Avoid returning `Something went wrong` for every failure. Categorize errors based on the recipient’s authorization and actionable remediation.

| Scenario | User-Facing Feedback | Internal-Only Context |
| --- | --- | --- |
| Public input field format error | “Invalid date. Please use YYYY-MM-DD format.” | Validator name, parsing exception |
| Wrong username or password on login | “Invalid sign-in credentials.” | Whether the account exists, exact auth failure reason |
| Password reset request | “If this information matches an account, you will receive instructions.” | User lookup result, send decision, anti-abuse limits |
| Missing API authentication | “Session invalid or expired. Please sign in again.” | Expired token, invalid signature, audience mismatch |
| Access denied to out-of-scope resource | “Resource not found or inaccessible.” or return 404 per policy | Whether resource exists in another tenant, exact policy rule |
| User knows resource exists but lacks action rights | “You do not have permission to perform this action.” | Detailed permission group, policy expression |
| Concurrent edit conflict on authorized data | “Data has changed. Please reload and try again.” | Record version, lock error, or unique constraint name |
| Downstream dependency temporarily unavailable | “Unable to complete right now. Please try again later.” | Endpoint, credentials, vendor name, stack trace |
| Unexpected system error | “Unable to process the request right now.” with reference ID | Exception and protected backend details |

**Disclosure scope depends on context.** A display-name form can safely state “Name must be 3 to 30 characters”, whereas signup or recovery forms may need to avoid confirming whether an email is already registered. Likewise, an authorized order owner can be told “Order already paid”; a user from another tenant must not learn whether the order exists or was paid.

### 5.1. HTTP Status Codes and Consistency

HTTP status codes should still reflect error classes meaningfully. Do not turn every failure into `200` to hide it, as that breaks caching, success checks, and client handling.

| Common Code | Scenario Class | Security Note |
| --- | --- | --- |
| `400` | Malformed request / public parameter validation failure | Do not echo raw input containing secrets |
| `401` | Unauthenticated or authentication failed | Never distinguish existing user vs wrong password via subcode, body, or headers |
| `403` | Authenticated but unauthorized | Use only when disclosing resource existence/scope is permitted |
| `404` | Not found or hiding resource existence | Keep output identical for nonexistent and unauthorized resources when required |
| `409` | State conflict the caller is allowed to know | Avoid leaking sensitive unique constraints, such as registered email |
| `429` | Rate limit exceeded | Do not let responses/quotas reveal other users’ identities |
| `500` | Unexpected error | Generic payload without backend internals |
| `503` | Service temporarily unavailable | Include only policy-compliant retry guidance; do not expose topology |

Returning `404` to hide a resource only works when **every related observable channel** aligns—including body, metadata, timing, pagination, secondary routes, and caches. Returning `404` with the message “Resource belongs to another tenant” still leaks data.

### 5.2. Authentication Errors and Account Enumeration

Consider three login cases:

1. Unregistered email.
2. Registered email with wrong password.
3. Temporarily locked account or account requiring additional verification.

If an app returns three distinct public responses before establishing sufficient identity proof, attackers can infer account state. Choose a uniform response suited to the flow, such as `Invalid sign-in credentials or currently unavailable. Check your details and try again later.`. The message guides the next step without confirming account state.

Do not merely “hide the wording” while differing in `status`, processing time, body size, redirects, or rate-limit behavior. Use equivalent execution paths in sensitive branches, enforce rate limits, and measure across many samples. **Perfectly constant timing cannot be guaranteed** across real networks, caches, and varying server loads; the goal is eliminating systematic, exploitable differences.

For password reset emails, “If an account matches, instructions will be sent” prevents enumeration. The system must still accurately log whether sending succeeded or failed internally, never claiming success if the email service errors.

### 5.3. Access Errors and Cross-Tenant Resource Probing

Suppose an API exposes `GET /invoices/{invoice_id}`. A tenant A user tries an invoice ID from tenant B. A dangerous implementation is:

```text
record = database.findInvoiceById(invoice_id)
if record == null:
    return 404 "Invoice does not exist"
if record.tenant_id != verifiedTenant:
    return 403 "Invoice belongs to another tenant"
```

Instead, the query should **scope permissions right in the retrieval condition**, then return one uniform public result:

```text
record = database.findInvoice(
    id = invoice_id,
    tenant = verifiedTenantFromAuthContext
)
if record == null:
    return 404 "Invoice not found"
return authorizedView(record)
```

This simultaneously reduces the risk of forgetting authorization checks and leaking the existence of another tenant’s invoice. For data with finer-grained rules, a policy engine must still enforce permissions at the handling boundary without leaking internals through errors.

## 6. Designing Helpful, Accessible Error Language

Security and user experience both matter. When messages are unclear, users repeatedly resubmit requests, take screenshots containing sensitive data to seek help, or fall for fake “assistance” offers. Good copy guides users toward safe actions.

A simple sentence structure:

**Disclosable condition → safe action the user can take → trusted support channel (when needed).**

Examples:

- `Unable to save changes right now. Please try again later or contact support with request ID req_7d2f.`
- `Your session has expired. Please sign in again via the official page.`
- `File exceeds the maximum allowed size. Please choose a smaller file.`
- `You cannot access this content yet. If you believe this is an error, contact your organization administrator.`

Never instruct users to **send passwords, OTPs, recovery codes, API keys, or token screenshots** to support staff. When directing users to support, provide the official channel and reference ID.

### 6.1. Error Detail by Privilege Level

Helpfulness depends on what fields the recipient is already authorized to see and edit:

- For public fields on a user’s own form, show specific reasons like “End date must be after start date”.
- For unauthorized access to sensitive resources, use generic wording without inserting owner names or security classifications.
- In internal admin tools, provide richer diagnostics only when the admin holds **permissions on that specific resource**; an “admin” role should not automatically view all tenants.
- For partner APIs, publish an error catalog in the API contract; raw backend exceptions must never automatically become new public error codes.

### 6.2. Accessibility and Localization

Messages should use familiar words and short, consistent sentences. On forms, bind errors to the corresponding input field, provide descriptions for screen readers, and manage focus appropriately after submission. Never convey errors solely through color or icons.

When localizing across languages, keep **public error codes** fixed while pulling display strings from vetted translations. Different locales must never accidentally leak different facts—e.g., Vietnamese giving a generic message while English says “user not found”.

Never interpolate raw client or backend strings into translations as HTML. When echoing field names or user values is genuinely helpful, include only allowlisted parts, escape properly for the output context, and bound length. Keep span names, technical fault codes, or SQL snippets out of uncleaned UI output.

## 7. Fail-Secure Error Handling

Secure design governs more than message wording. Failures must never become bypasses around authentication, authorization, or resource quotas.

### 7.1. Fail-Secure Rules

- If authorization fails or the policy service does not return a trusted decision, **never default to allow**. Return an appropriate error without disclosing policy or authorization system internals.
- If a write request fails mid-way, never report “success” without confirmed commitment; for repeatable actions, apply proper idempotency and present honest status.
- If a downstream service is unavailable, never print its raw URL, hostname, or secrets. Respond with “temporarily unable to process”.
- If part of a batch fails, return details only for items the caller is authorized to access; never include IDs from other tenants.
- If abusive requests are detected, keep applying rate limits and access controls rather than switching to messages revealing internal detection logic.

### 7.2. Database and Unique-Constraint Errors

Database errors must never pass through verbatim:

```text
UNSAFE:
duplicate key value violates unique constraint "accounts_email_key"
DETAIL: Key (email)=(alice@example.com) already exists.

SAFE (in signup flows needing anti-enumeration):
"If the information matches, check your email to continue."
```

Exact messaging depends on business design. If a system intentionally treats usernames as public (e.g., a public forum), rules may differ; document the disclosure policy and review the entire flow. The key is preventing unexpected technical faults from breaking the chosen policy.

### 7.3. Errors from Partners, Queues, and API Gateways

For instance, a payment gateway might return `merchant_secret_invalid`, `card_ending_1234`, or an internal processing endpoint. Internal adapters must map these to approved public error groups like `PAYMENT_UNAVAILABLE` or `PAYMENT_NOT_COMPLETED` as appropriate, logging sanitized causes internally.

With message queues, failed messages may hold untrusted producer payloads. Dead-letter queues, dashboards, and on-call alerts need matching access controls, size limits, and sanitization. At API gateways, disable debug pages in production, standardize timeout/backend error responses, and prevent reverse proxies from revealing upstream names or internal paths.

## 8. Implementing an Error Mapper

Below is **TypeScript pseudocode** illustrating the boundary between classified business errors and unexpected exceptions. It is framework-agnostic; authentication, authorization, and logging require dedicated implementations:

```typescript
type SafeCode =
  | "INVALID_INPUT"
  | "AUTHENTICATION_FAILED"
  | "RESOURCE_NOT_FOUND"
  | "ACCESS_DENIED"
  | "RATE_LIMITED"
  | "SERVICE_UNAVAILABLE"
  | "INTERNAL_ERROR";

type PublicFault = {
  status: number;
  code: SafeCode;
  message: string;
};

const PUBLIC_FAULTS: Record<SafeCode, PublicFault> = {
  INVALID_INPUT: {
    status: 400,
    code: "INVALID_INPUT",
    message: "The submitted input is invalid. Please check and try again."
  },
  AUTHENTICATION_FAILED: {
    status: 401,
    code: "AUTHENTICATION_FAILED",
    message: "Sign-in credentials are incorrect or cannot be used."
  },
  RESOURCE_NOT_FOUND: {
    status: 404,
    code: "RESOURCE_NOT_FOUND",
    message: "Resource not found."
  },
  ACCESS_DENIED: {
    status: 403,
    code: "ACCESS_DENIED",
    message: "You do not have permission to perform this action."
  },
  RATE_LIMITED: {
    status: 429,
    code: "RATE_LIMITED",
    message: "Too many requests. Please try again later."
  },
  SERVICE_UNAVAILABLE: {
    status: 503,
    code: "SERVICE_UNAVAILABLE",
    message: "Service is temporarily unavailable. Please try again later."
  },
  INTERNAL_ERROR: {
    status: 500,
    code: "INTERNAL_ERROR",
    message: "Unable to complete the request right now."
  }
};

// Internal error class: allowed to select only from approved public codes.
class PublicFaultCode extends Error {
  constructor(readonly safeCode: SafeCode) {
    super("Classified public fault");
  }
}

function classifyForClient(error: unknown): PublicFault {
  if (error instanceof PublicFaultCode) {
    return PUBLIC_FAULTS[error.safeCode];
  }
  return PUBLIC_FAULTS.INTERNAL_ERROR;
}

function handleFailure(
  error: unknown,
  request: AuthenticatedRequest,
  response: ServerResponse
) {
  // Server-generated ID; never trust client-supplied request_id.
  const requestId = request.serverGeneratedRequestId;
  const fault = classifyForClient(error);

  // Log payload is built from controlled fields;
  // do not log raw body, secrets, or third-party error.message.
  securityLogger.record({
    request_id: requestId,
    route_template: request.routeTemplate,
    actor_ref: request.verifiedActorReference ?? null,
    tenant_ref: request.verifiedTenantReference ?? null,
    public_code: fault.code,
    internal_error_class: approvedInternalClass(error)
  });

  response.setHeader("Cache-Control", "no-store");
  response.status(fault.status).json({
    code: fault.code,
    message: fault.message,
    request_id: requestId
  });
}
```

Several important caveats to this example:

- **Classification must happen in trusted logic.** Clients cannot send a `safeCode` and force the server to return that message. Authentication handlers should normalize sensitive reasons before reaching `handleFailure`.
- `ACCESS_DENIED` is appropriate only when disclosing resource existence is allowed. If policy requires hiding existence, authorization logic must choose `RESOURCE_NOT_FOUND` and ensure no differences appear across other observable channels.
- `approvedInternalClass` returns only a value from an approved allowlist; it must never directly pull `error.message`, SQL, or paths. Stack traces, if needed, travel through a separately controlled channel.
- Ensure error handling cannot throw a secondary exception that leaks details; for example, a failing logger must report health appropriately while preserving the authentication/authorization decision.
- Success and failure codes must be determined when the business outcome is known; never equate a transport error with “transaction did not happen”.

### 8.1. Anti-Pattern: Returning Raw Exceptions to Clients

```typescript
// DO NOT DO THIS in production APIs:
catch (error) {
  response.status(500).json({
    error: String(error),
    stack: error.stack,
    input: request.body
  });
}
```

This snippet can leak stack traces, tokens, customer data, and attacker-injected request strings. Hiding the `stack` field in the UI is insufficient if the Network tab or API clients still receive the full JSON payload.

### 8.2. Never Build Messages from Raw Input

A string like `Invoice <user input> not found` can be exploited for HTML injection or log forging if unescaped. If echoing input genuinely helps, show only non-sensitive data, validate format, cap length, and escape for the output context; prefer field names over raw values whenever possible.

## 9. Watch Out for Indirect Leakage Channels

### 9.1. Timing, Status, Response Size, and Redirects

Two responses with identical wording may still not be equivalent:

- An unregistered username returns in 5 ms; a registered username takes 100 ms due to password hashing.
- An API returns `404` for nonexistent IDs but `403` for IDs in another tenant.
- A login page redirects clients to a different URL only when the username exists.
- One branch sets an extra cookie, `Retry-After` header, longer JSON body, or internal error subcode.
- Different caching behavior allows repeated queries to infer resource state.

In the threat model, list differences an adversary can measure repeatedly. Apply rate limits, symmetric processing flows in sensitive branches, appropriate cache policies, and multi-sample testing. Do not promise “constant timing” across an entire web app; networks, caches, and server loads fluctuate. For sensitive cryptographic operations, use primitives and libraries with proper side-channel protections.

### 9.2. Errors Surfaced in Logs, Analytics, and Support Tools

A system may sanitize HTTP responses yet send raw exceptions to a JavaScript error tracker or customer support tool. When integrating third parties:

- Collect only allowlisted fields; disable automatic capture of passwords, form bodies, tokens, and URLs with sensitive query params.
- Apply masking/sanitization **before** data crosses the trust boundary; enforce read permissions and retention at the destination.
- For support-bound errors, provide `request_id` and contact steps rather than asking users to copy responses containing secrets.
- Ensure localization files and email templates never use server `error.message` directly as display text.

### 9.3. Error Messages Can Become an Oracle

An **oracle** is a mechanism whose answers let callers deduce protected information. Example:

```text
GET /accounts/1001 -> 404 "Not found"
GET /accounts/1002 -> 403 "Access denied"
GET /accounts/1003 -> 404 "Not found"
```

An attacker can deduce that account 1002 exists. Even without seeing account data, that is an information leak. Fixes include scoping authorization right inside queries, returning uniform public outputs, and preventing automated probing. If an endpoint supports lists/pagination, also ensure total counts, offsets, or metadata do not expose counts of out-of-scope resources.

## 10. Testing Error Messages Across Observable Behavior

Do not just write unit tests checking that `message` does not contain `SQL`. Test the full response from the perspective of an actor sending real requests—including headers, status, body, timing, and retry outcomes.

| Scenario | How to Test | Acceptance Criteria |
| --- | --- | --- |
| Login with real user/wrong password vs nonexistent user | Compare status, code, message, headers, redirects, length; collect multiple latency samples | No consistent difference revealing identity; proper rate limiting |
| Account recovery request for existing vs nonexistent user | Check responses and messages across all locales | Does not confirm existence; truthfully describes guaranteed outcome |
| Reading another tenant’s resource | Use actor A to probe tenant B’s ID and a nonexistent ID | Indistinguishable on forbidden disclosure channels; no tenant B data leaked |
| Permissions revoked between two requests | Retry and observe status/message/cache | Consistently denies per current rights; no internal rules leaked |
| Database or external service failure | Simulate timeouts, connection drops, constraint errors | No SQL, hostnames, secrets, or stack traces; reference ID included |
| HTML injection / control characters | Submit special inputs into validated fields | UI renders safely, logs stay structured, strings do not execute |
| Proxy/gateway error | Force timeouts or oversized payloads upstream of the app | No debug pages, server paths, or upstream details exposed |
| Client switches language | Run identical request across locales | Same disclosure policy and code; only vetted translation changes |
| High request volume / rate limiting | Test error branches under identical policies | Does not create a new oracle via 429, Retry-After, or quotas |
| Telemetry and support | Look up request ID in support tool under restricted role | Shows permitted details only; cannot infer tokens/PII or other tenants |

For timing differences, test across multiple samples with warm-up, separate cache hits from service work, and use proper statistics. Concluding “safe” from a single request is unfounded. For log data, inspect collector and exporter outputs, not just application console output.

### 10.1. Core Test Case for a Multi-Tenant API

**Setup:**

- Tenant A has `user_A` and document `doc_A`.
- Tenant B has `doc_B`, whose existence `user_A` must not learn.
- ID `doc_X` does not exist.
- Clients can set `x-request-id`, inject untrusted headers, and switch locales.

**Execution:**

1. Send `GET /documents/doc_B` using A’s session.
2. Send `GET /documents/doc_X` using the same session.
3. Compare responses across status, code, message, body fields, headers, redirects, cache behavior, and multi-sample timing.
4. Repeat with other IDs/locales; verify URLs and payloads do not contain tenant B, owner, document title, or policy ID.
5. Using tenant A support permissions, look up details via `request_id`; results must respect authorization even when the ID is known.

**Expected Result:** `user_A` gains no evidence of `doc_B`’s existence from forbidden channels. Authorized operations staff still have enough correlation to investigate the denial.

## 11. Design Scenario: “Are More Specific Messages Always Better?”

An HR management platform has two APIs:

- `POST /password-reset` takes an email and sends recovery instructions.
- `GET /employees/{id}` returns an employee profile, restricted to authorized unit staff.

The product team proposes:

- For password reset, display `Email not found in system` to reduce re-typing.
- For employee profiles, return `You are not in HR; ask an admin to grant HR_MANAGER`.
- For server errors, return raw `exception.message` to cut support debugging time.

**Evaluate the proposal with these questions:**

1. What can an outsider infer by repeatedly calling password reset?
2. Why can the profile error leak data even when the API returns 403?
3. What evidence does support need to find faults, and do they need raw stack traces on the client?
4. How should responses be designed so users still know how to proceed?

**Analysis Guide:**

- Recovery flows should return a generic response when protecting account existence. Display `If this email matches an account, we will send instructions.` Avoid systematic differences in status, redirects, and timing. Rate-limit requests to stop abuse.
- Profile access must be scoped by tenant/permissions at query and policy layers; return `Content not found` identically for nonexistent and unauthorized records. If the user is already authorized to know the profile exists but cannot edit it, “You do not have permission to edit” can be acceptable.
- Support needs `request_id`, timestamp, service, operation type, and a sanitized internal error code. Detailed log/trace access belongs strictly to authorized investigators—never unlocked solely via URL or lookup code.
- Server errors use generic public codes with retry/support instructions. Internal logs record cause codes and retain evidence per policy. Error messages must never substitute for real authorization.

## 12. Pre-Deployment Review Checklist

- [ ] Prohibited disclosures are defined per recipient role and trust boundary.
- [ ] An approved catalog of `public error codes`/messages exists; raw `exception.message`, stack traces, and backend data are never forwarded.
- [ ] Enumeration risks for accounts, tenants, resources, and business states have been reviewed.
- [ ] Observable channels are aligned: content, status codes, headers, redirects, caching, timing, and response length.
- [ ] `401`/`403`/`404`/`409`/`429`/`5xx` codes follow explicit disclosure rules without creating information oracles.
- [ ] Error messages provide safe next actions; never ask users to share secrets with support.
- [ ] UI supports localization, screen readers, and context-appropriate input escaping.
- [ ] Public feedback and internal logs are separated; `request_id` is server-generated and never treated as a credential.
- [ ] Logs, error trackers, collectors, emails, and support tools enforce sanitization, authorization, and retention limits.
- [ ] Tested faults from DB, gateway, proxy, queue, partner services, and partial failures.
- [ ] When authentication/authorization fails, the system never defaults to granting access; safe fallback handling is verified.
- [ ] Tested with real users, simulated attackers, cross-tenant actors, different locales, and repeated requests.

## 13. Conclusion

Error messages are **information disclosure decisions** at a trust boundary. Phrasing meant for quick diagnosis can confirm the existence of accounts, resources, internal roles, or sensitive data. Secure design must account for indirect channels including status codes, timing, headers, caches, and logs.

Build a controlled public error catalog, enforce access control over diagnostic data, test for enumeration, and always preserve **a clear safe next action for the user**. When error messaging works alongside access control, least privilege, defense in depth, and fail-secure handling, the system becomes both easier to use and harder to probe.
