# Status Codes Without Excessive Information Disclosure

## Scope and objectives

HTTP status codes tell clients the outcome of a request: success, authentication required, unauthorized, resource not found, malformed request, rate-limited, or server error. Status codes are also part of the information surface exposed by an application. If an endpoint returns `404` when an account does not exist but `403` when it exists and the caller lacks permission, an enumerator can infer the identity or existence of resources. If a server returns `500` with a stack trace, table names, or internal paths, the response can expose system internals.

The goal is not to hide every error behind the same status code. APIs need accurate HTTP semantics so clients can handle responses and operations teams can investigate issues. Choose status codes that are accurate enough yet disclose only what the caller is authorized to know; keep internal details inside access-controlled logs and telemetry.

This lesson belongs to the **HTTP response security** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides designing controls for untrusted data entering and leaving applications, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. Within responses, status codes, bodies, headers, and timing differences can all disclose information. Design them as a consistent security contract.

Core principles:

- Select status codes according to protocol semantics and the API contract.
- Hide the existence of accounts or resources only when policy requires it; enforce consistently across every access path.
- Never include stack traces, exceptions, SQL, paths, internal hostnames, tokens, or personal data in responses.
- Keep client errors helpful enough to fix requests without exposing internal details beyond caller privileges.
- Log investigative details in access-controlled logs, linking responses via a request/correlation ID.
- Inspect status, body, headers, caching, and side channels; unifying status codes alone is insufficient.

## 1. Status codes are part of the API contract

Status codes belong to the HTTP protocol layer. They help clients decide whether to retry, prompt for login, fix input, wait, or show an error. Misusing status codes can cause incorrect client behavior and introduce additional risks.

Examples:

| Status | General meaning | Common scenarios |
| --- | --- | --- |
| `200 OK` | Request succeeded | Data read or operation succeeded with a response body. |
| `201 Created` | Resource created | New record created; may return `Location`. |
| `202 Accepted` | Accepted for asynchronous processing | Job accepted, not necessarily finished yet. |
| `204 No Content` | Succeeded with no body | Update or deletion succeeded per contract. |
| `400 Bad Request` | Invalid request | Syntax, framing, or request data cannot be processed. |
| `401 Unauthorized` | Missing or invalid credentials | Authentication required; response typically includes `WWW-Authenticate`. |
| `403 Forbidden` | Server understood request but refused authorization | Authenticated principal is not permitted to perform the action. |
| `404 Not Found` | Resource not found or server declines to disclose it | ID does not exist; or policy hides unauthorized resources. |
| `405 Method Not Allowed` | Method unsupported for resource | Response should list allowed methods via `Allow`. |
| `409 Conflict` | Conflict with current state | Stale revision, incompatible business state. |
| `413 Content Too Large` | Request body exceeds limit | Upload or JSON payload is too large. |
| `415 Unsupported Media Type` | Media type unsupported | Endpoint expects JSON but received another body type. |
| `422 Unprocessable Content` | Content understood but fails processing rules | Schema/business validation failed per API contract. |
| `429 Too Many Requests` | Client exceeded rate limit | Throttled by user, token, IP, or tenant. |
| `500 Internal Server Error` | Unexpected server error | Internal fault that should not be detailed to clients. |
| `502 Bad Gateway` | Gateway received invalid response from upstream | Communication failure between proxy and backend. |
| `503 Service Unavailable` | Service temporarily unable to handle requests | Maintenance or overload; may include `Retry-After`. |
| `504 Gateway Timeout` | Gateway did not receive timely response | Upstream exceeded deadline. |

Not every API needs every status code. Choose a stable subset, document it clearly, and keep it consistent across endpoints, gateways, and API versions.

### 1.1. Do not use status codes to replace authorization

Status codes reflect processing outcomes, not access control enforcement. The server must authenticate the principal and check authorization before returning data or executing actions. Changing `403` to `404` does not protect a resource if the endpoint still exposes content via another route.

The processing order is typically:

1. Parse request and verify syntax/basic limits.
2. Authenticate credentials if the endpoint requires them.
3. Identify the resource and access policy per the security model.
4. Decide the response per policy, including whether to disclose resource existence.
5. Only after authorization succeeds, return data or perform the action.

Never load and serialize sensitive data into a response before checking permissions. Likewise, never rely on unguessable IDs or obscurity of URLs instead of authorization.

## 2. Distinguishing 401, 403, and 404

This status group commonly affects account and resource enumeration.

### 2.1. 401: unauthenticated or invalid credentials

`401 Unauthorized` means the request lacks valid authentication credentials for the target resource. Per HTTP, a 401 response must include at least one `WWW-Authenticate` challenge matching the authentication scheme used.

Example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Authentication required",
  "status": 401,
  "code": "authentication_required"
}
```

Do not return internal reasons such as which key signed a token, whether a user is locked in the database, or which step credential verification failed at if the caller is not authorized to know. For username/password logins, share a unified message for nonexistent usernames and wrong passwords to prevent account enumeration.

### 2.2. 403: authenticated but unauthorized

`403 Forbidden` applies when the server understands the request but policy denies the action. For example, the principal is logged in but lacks admin privileges, does not belong to the owning tenant, or lacks a required scope.

The response should state that the action was denied at an appropriate level, e.g., `insufficient_permissions`, without exposing internal role names, ACLs, security groups, or rule engine details.

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Access denied",
  "status": 403,
  "code": "insufficient_permissions"
}
```

Do not use 403 for all authentication errors. If credentials are missing or invalid, 401 is usually more accurate. For cookie/session-based APIs, a login page may be a separate UI flow; never automatically redirect all API requests to an HTML login page.

### 2.3. 404 to conceal resource existence

HTTP allows servers to decline to disclose that a forbidden resource exists by returning `404 Not Found`. This helps when existence itself is sensitive information, such as:

- Another user's profile in a private system.
- Documents belonging to a different tenant.
- Orders, invoices, or tickets outside the principal's access scope.
- Administrative endpoints or resources whose IDs must not be discoverable.

For example, if a user may view their own profile but must not learn whether another profile exists, both nonexistent IDs and existing out-of-scope IDs can return the same 404 response.

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Resource not found",
  "status": 404,
  "code": "resource_not_found"
}
```

This is a policy choice, not a mandatory rule for every resource. If the product allows users to know a resource exists while lacking write permission, `403` may be clearer and more appropriate. Avoid hiding information users legitimately need to complete valid tasks.

### 2.4. Making consistent decisions

| Actual state | Disclosure policy | Candidate response |
| --- | --- | --- |
| Missing or invalid credentials | Do not reveal authentication internals | `401` with challenge and generic error. |
| Authenticated principal, resource exists, policy allows knowing existence but forbids action | May inform caller of denied permission | `403`. |
| Resource does not exist | No resource to return | `404`. |
| Resource exists, but existence is outside allowed knowledge | Conceal existence | Same `404` as nonexistent case. |

Choose the policy per resource type and apply it across all endpoints: GET, update, delete, export, search, nested routes, GraphQL resolvers, and legacy API versions. If one endpoint returns 404 while another returns 403 or 200 with metadata, an enumerator can still distinguish them.

## 3. Preventing account enumeration

Account enumeration is the ability to infer whether an account exists from response differences. It can occur in login, registration, password reset, email verification, member invitations, or username lookups.

### 3.1. Login

Do not return differing messages for:

- Nonexistent username/email.
- Wrong password.
- Disabled account or account in a non-sign-in state, if policy forbids disclosure.

Example uniform public response for an API using HTTP Bearer authentication; if the system uses another scheme, the challenge must reflect the actual scheme:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json
Cache-Control: no-store

{
  "title": "Unable to sign in",
  "status": 401,
  "code": "invalid_credentials"
}
```

Responses should not state "email does not exist" or "wrong password". However, the system must still log the specific cause in a controlled internal channel, without logging passwords or credentials.

### 3.2. Forgot password and account verification

For password reset email requests, return the same response whether or not the address matches an account:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "message": "If the information matches an account, instructions will be sent."
}
```

`202 Accepted` is appropriate when the system accepts asynchronous processing; it neither confirms that an email was sent nor confirms that an account exists. If the API operates synchronously, choose a contract-appropriate success status while keeping the message generic.

Apply the same principle to signup, resending verification codes, member invitations, or username checks if confirming existence can be abused. Consider rate limits, appropriate CAPTCHA/risk controls, and protecting email/SMS delivery from abuse.

### 3.3. Same status but different timing

Unifying status and body alone may be insufficient. If an existing account runs an expensive password hash verification while a nonexistent account returns immediately, an attacker can measure response times to infer existence.

Countermeasures:

- Run password hashing of equivalent cost even for nonexistent accounts, such as verifying against a dummy hash with the same parameters.
- Avoid wildly divergent code paths between existing and nonexistent accounts.
- Do not add uncontrolled fixed delays that invite DoS; evaluate timing distributions under realistic load.
- Rate-limit requests and monitor enumeration activity.
- Never leak account status via differing response bodies, headers, or payload lengths.

You do not need to promise identical microsecond timing on every request; the goal is eliminating easily exploitable differences and throttling guessing attempts.

## 4. Status codes and validation errors

Requests with invalid syntax, types, or business rules should return appropriate errors that help clients fix data without exposing implementation details.

| Error | Applicable status | Appropriate public info |
| --- | --- | --- |
| Unparseable JSON | `400` | `invalid_json`, general location if helpful. |
| Body too large | `413` | `request_too_large`, public limit if needed. |
| Unsupported media type | `415` | Media types accepted by the endpoint. |
| Invalid schema/field | `400` or `422` per contract | Field name and validation error code containing no sensitive data. |
| Revision conflict | `409` | `version_conflict`, reload or retry guidance per contract. |
| Rate limit | `429` | `rate_limited`, `Retry-After` if applicable. |

Never return internal validator errors containing class names, SQL constraint names, table names, queries, source paths, or stack traces. You may return a field path and a stable error code such as `email_invalid` or `quantity_out_of_range`.

### 4.1. Do not collapse all errors into 400

Returning `400` for every case destroys semantics and prevents clients from distinguishing login prompts, missing permissions, conflicts, overload, or server faults. Clients may retry at the wrong time or skip authentication steps.

Only strip sensitive details from bodies/headers; preserve appropriate status codes. Validation errors should not become 500; permission errors should not become 400 merely to hide that an endpoint exists.

### 4.2. Do not return 200 for business errors

Returning `200 OK` with `{ "success": false }` for authentication or permission failures misleads clients, proxies, monitoring, and retry policies. Some middleware may cache the response or treat the request as successful.

Keep status codes reflective of actual outcomes. If a legacy API mandates a shared envelope, do not allow it to break HTTP semantics in security-critical cases.

## 5. Server errors: generic messages, internal details

`500 Internal Server Error` should inform the client that the request failed due to a server error without disclosing implementation details.

Example public response:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: 7f2c9b...

{
  "type": "about:blank",
  "title": "Internal server error",
  "status": 500,
  "code": "internal_error",
  "requestId": "7f2c9b..."
}
```

The request ID is a random/unguessable correlation token or suitable identifier, not an access token. It lets support teams look up logs without sending stack traces to clients.

### 5.1. Do not include the following in responses

- Stack traces, exception messages, or internal class/module names.
- SQL queries, table/column names, database hostnames, connection strings, or driver errors.
- File paths, deployment directories, hostnames, internal IPs, or network topology.
- Framework/library version strings, server banners, or unnecessary build metadata.
- Credentials, access tokens, refresh tokens, cookies, session IDs, or secrets.
- Raw request bodies, uploaded files, personal data, or sensitive header values.
- Content from upstream exceptions, proxy debug pages, or cloud metadata.

Never concatenate `exception.message` directly into responses. Exceptions from libraries or databases often contain system-generated details and occasionally attacker-controlled input.

### 5.2. Distinguish 500, 502, 503, and 504

Do not mask all failures as 500. Gateways can return `502` when an upstream sends an invalid response, `503` when a service is temporarily unavailable, or `504` when an upstream times out. These statuses help clients and monitoring without revealing hostnames, IPs, cluster names, or specific exceptions.

To external clients, bodies can use generic error codes such as `service_unavailable` or `upstream_timeout`. Specific failing services, internal endpoints timing out, and stack traces belong in controlled telemetry.

### 5.3. Never enable debug mode in public environments

Debug pages can expose request headers, environment variables, stack traces, source paths, local variables, or interactive consoles. Enable debug mode only in isolated development environments using synthetic data. Production requires centralized error handlers, stable responses, and tests verifying unexpected faults never fall through to framework default debug pages.

## 6. Response bodies and headers can also disclose information

Identical status codes do not guarantee two responses are indistinguishable. Enumerators can inspect bodies, headers, lengths, redirects, cache behavior, or timing.

### 6.1. Body

Avoid unnecessary differences such as:

- `{"error":"user_not_found"}` versus `{"error":"wrong_password"}`.
- Returning partial profile metadata for a forbidden resource while returning an empty body for a nonexistent ID.
- Returning role lists or policy names when access is denied.
- Placing exception details in a `message` field even when the status code is 500.

When policy requires concealing existence, use the exact same schema, code, and content level across equivalent cases. You do not need to pad every response to an identical byte count if impractical, but avoid obvious differences that reveal state.

### 6.2. Headers

Headers can leak information via:

- `Server`, `X-Powered-By`, or unnecessary version banners.
- Redirect `Location` headers containing internal hostnames, query secrets, or disallowed paths.
- `WWW-Authenticate` exposing overly detailed realms or internal configuration.
- `Set-Cookie` carrying session values or improper security attributes.
- Debug, trace, or upstream metadata headers.
- `Retry-After` or rate limit metadata revealing too much about per-account quotas.

Do not strip mandatory standard headers just to minimize data. For instance, 401 requires `WWW-Authenticate`; 405 requires `Allow`; 429/503 may use `Retry-After`. Keep protocol-meaningful headers while never stuffing secrets or internal details into them.

### 6.3. Redirects

3xx responses can leak information or send users to unintended destinations if `Location` is constructed from input:

- Parse and validate redirect targets against a scheme/host/origin allowlist.
- Avoid putting tokens, reset codes, or sensitive data in URL queries wherever possible.
- Use internal URLs or server-mapped redirect keys resolved to configured destinations.
- Never return internal hosts/paths in `Location` to external clients.
- Pick redirect statuses matching method semantics; never use redirects to mask authorization errors.

### 6.4. Caching

Responses that vary by account or permissions must not be unintentionally shared-cached. In particular, a 404 used to conceal a resource could be cached and affect other users if cache keys or cache policies are wrong.

For auth/permission responses or personal data, consider `Cache-Control: no-store` or an appropriate private policy. Where caching is allowed, define cache keys, `Vary`, and identity/tenant partitioning accurately. Never rely on status codes to ensure caches will not store a response.

## 7. Designing consistent error responses

APIs can adopt a unified error schema such as Problem Details (`application/problem+json`) or a custom envelope. The schema should have stable fields:

```json
{
  "type": "about:blank",
  "title": "Request could not be completed",
  "status": 403,
  "code": "access_denied",
  "requestId": "7f2c9b..."
}
```

Include `detail` or `errors` only when safe and necessary. For validation, field names and error codes help clients fix requests. For permission, authentication, or sensitive resource errors, keep messages generic.

Rules:

- `status` in the body must match the HTTP status line.
- `code` is a stable enum, not an exception message.
- `requestId` contains no sensitive identifying info and is not used as a credential.
- Never return `stack`, `trace`, `sql`, `path`, `host`, `debug`, or raw input.
- `Content-Type` accurately reflects the format, e.g., `application/problem+json`.
- Response content is serialized by a JSON serializer; never concatenate strings or HTML-escape the entire JSON document.

### 7.1. Error handler example

```ts
function sendInternalError(res, error, requestId) {
  // Details are written to a controlled internal logger.
  logger.error({
    requestId,
    errorClass: safeErrorClass(error),
    errorCode: mapInternalErrorCode(error)
  }, "Request failed");

  return res
    .status(500)
    .set("Cache-Control", "no-store")
    .type("application/problem+json")
    .json({
      type: "about:blank",
      title: "Internal server error",
      status: 500,
      code: "internal_error",
      requestId
    });
}
```

`logger`, `safeErrorClass`, and `mapInternalErrorCode` are illustrative helpers. Loggers must redact sensitive data; never pass whole request or exception objects to logs if the library might serialize secrets. Never return exception messages to clients.

## 8. Concealing resources by policy

Using 404 instead of 403 must be decided at the resource and threat-model level, not ad hoc inside individual controllers.

### 8.1. When to consider 404

- Private resources whose existence the caller has no right to know.
- Multi-tenant data: users in tenant A must not infer tenant B's IDs.
- Personal profiles, support tickets, invoices, medical records, or private documents.
- Sequential resource IDs where ID probing would aid data discovery.

### 8.2. When 403 may be more suitable

- Publicly visible resources where a specific operation is forbidden.
- Users need to know they lack permissions to request access or contact an administrator.
- The API contract publishes resource status and does not treat existence as confidential.
- Admin endpoints whose public policy states the principal is authenticated but lacks scope.

### 8.3. Consistent enforcement across the entire API

GET is not the only endpoint needing concealment. Enumerators can probe using:

- PUT/PATCH to test whether an ID exists.
- DELETE to observe differences between not found and forbidden.
- Search/filter endpoints to test whether a record appears.
- Nested routes such as `/projects/{id}/members`.
- Export, download, thumbnail, or attachment endpoints.
- GraphQL resolvers, batch APIs, or legacy endpoints.

Authorization must be checked per object and per operation. If the policy is to conceal existence, all related routes must return the same response decision, including body, headers, and cache policy.

### 8.4. Do not let timing disclose existence

Even when returning the same 404, code paths may differ: an existing record loads the object, checks ACLs, and returns 404; a nonexistent record exits immediately. If timing differences are pronounced, attackers can infer existence.

Mitigations can include:

- Designing query and authorization paths to minimize observable differences.
- Avoiding expensive operations along only one branch that could disclose existence.
- Using uniform response envelopes and headers.
- Rate limiting and detecting sequential/bulk enumeration queries.
- Measuring timing distributions in tests; never add fixed delays that invite DoS or degrade latency for everyone.

Not every microsecond variance can or needs to be eliminated. Focus on large, repeatable, remotely exploitable disparities.

## 9. Rate limiting and status codes

`429 Too Many Requests` signals to clients that requests are throttled. Yet rate limit responses can also leak quotas or account state.

Designs should:

- Limit across appropriate dimensions: principal, API key, tenant, IP/network, and operation type.
- Not rely solely on IP since many users may share NAT; nor solely on unauthenticated usernames.
- Use buckets/keys with bounded cardinality and server-side quotas.
- Return a generic error code like `rate_limited`; disclose only necessary retry info.
- Include `Retry-After` when clients may retry; never expose fraud detection thresholds or internal rules.
- Avoid differing responses that leak whether an account exists prior to authentication.
- Monitor enumeration patterns and apply throttling/risk controls.

For global service overload, `503 Service Unavailable` may fit better than per-user 429. Never use 429 to hide backend errors; status codes should reflect where the limit originated.

## 10. Logging, monitoring, and investigation

Public responses should be minimal, yet systems still need sufficient internal data to investigate issues. Never solve "non-disclosure" by deleting all logs.

Internal logs can record:

- Request/correlation ID.
- Principal/tenant identifier per policy with restricted read access.
- Endpoint, method, status code, and internal error code.
- Authorization decision at policy ID or secret-free reason code level.
- Exception class and stack trace in protected log stores, when needed.
- Upstream/service identifier and latency.
- Rate-limit decision and counters with bounded labels.

Never log passwords, bearer tokens, cookies, reset tokens, raw secrets, sensitive request bodies, or payment details. When investigative data is needed, apply redaction, masking, access control, retention, and auditing.

Metrics should use bounded-cardinality labels such as status class, route template, error code, and service name. Avoid labels using raw URLs, user input, emails, or arbitrary IDs since high cardinality can exhaust monitoring resources and create additional leaks.

## 11. Response design examples

### 11.1. Login

```ts
async function login(req, res) {
  const input = validateLogin(req.body);
  const user = await users.findByLogin(input.login);

  // Use a dummy hash when the user is not found to reduce timing oracles.
  const hash = user?.passwordHash ?? DUMMY_PASSWORD_HASH;
  const passwordMatches = await verifyPassword(input.password, hash);

  if (!user || !passwordMatches || !user.canSignIn) {
    return res
      .status(401)
      .set("WWW-Authenticate", 'Bearer realm="api"')
      .set("Cache-Control", "no-store")
      .json({ code: "invalid_credentials", message: "Unable to sign in" });
  }

  const session = await createSession(user);
  return res.status(200).json({ session });
}
```

This example assumes an API using Bearer challenges. Session/form-based endpoints need challenges matching the actual authentication scheme or a properly designed login contract. Real systems also need MFA, lockouts, password policies, secure session cookies, rate limiting, and event logging. Never log passwords or dummy hashes. For locked accounts, policy may require a generic response to avoid enumeration.

### 11.2. Cross-tenant resource

```ts
async function getInvoice(req, res) {
  const actor = requirePrincipal(req);
  const invoice = await invoices.findById(req.params.invoiceId);

  if (!invoice || invoice.tenantId !== actor.tenantId) {
    return res
      .status(404)
      .set("Cache-Control", "no-store")
      .json({ code: "resource_not_found" });
  }

  await authorize(actor, "invoice:read", invoice);
  return res.status(200).json(toInvoiceDto(invoice));
}
```

This example reflects a policy concealing cross-tenant resources. If the product allows users to know an invoice exists while forbidding viewing, 403 may be returned per contract. Whichever policy is chosen, check every read, update, delete, export, and download route—not just a single handler.

### 11.3. Internal error

```ts
try {
  const result = await service.execute(command);
  return res.status(200).json(result);
} catch (error) {
  const requestId = req.id;
  logger.error({
    requestId,
    errorClass: safeErrorClass(error),
    errorCode: mapInternalErrorCode(error)
  }, "Unhandled service failure");
  return sendInternalError(res, error, requestId);
}
```

`safeErrorClass` and `mapInternalErrorCode` are illustrative helpers. Loggers need redaction and access control configured; never serialize full request or exception objects that may hold secrets. `sendInternalError` returns a generic schema and status 500, while needed details reside solely in protected internal log stores.

## 12. Testing response leakage

Tests must compare entire responses, not only status lines.

### 12.1. Account enumeration tests

- Nonexistent usernames and wrong passwords return identical status, body schema, and public message.
- Locked/disabled accounts do not leak status if policy requires confidentiality.
- Password reset returns identical responses for emails with and without accounts.
- Response headers, content lengths, and redirects create no unintended obvious differences.
- Timing distributions exhibit no large, repeatable discrepancies exploitable for account probing.
- Rate limits stop bulk guessing without exposing internal quotas.

### 12.2. Resource enumeration tests

- Nonexistent IDs and out-of-scope IDs return identical 404s when policy conceals existence.
- GET/PUT/PATCH/DELETE/export/download methods enforce the same policy.
- Search, nested routes, batch endpoints, and GraphQL do not disclose existence via differing errors.
- No metadata, headers, or `Location` reveal out-of-scope resource IDs/names.
- Caches do not share private responses across users or tenants.

### 12.3. Error disclosure tests

- Unexpected faults return generic 500s with no stack traces, SQL, paths, hostnames, or internal versions.
- Responses contain a valid request ID for support log lookup.
- Error bodies contain no raw requests, tokens, cookies, secrets, or PII.
- Debug mode and default framework error pages are disabled in production.
- `Server`, `X-Powered-By`, and debug headers are audited.
- 401 includes `WWW-Authenticate`; 405 includes `Allow`; required standard headers remain intact.

### 12.4. Status semantics tests

- Validation failures use specified statuses; never downgraded to 500.
- Missing/invalid credentials, denied permissions, and resource not found are distinguished per policy.
- Conflicts, rate limits, overload, and upstream timeouts use semantically accurate statuses.
- Clients retry only on contract-permitted statuses and conditions.
- Status in Problem Details matches the HTTP status.

## 13. Common design mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Returning 403 for existing resources and 404 for nonexistent IDs when existence must stay confidential | Enables resource enumeration. | Return identical 404 per policy across all routes. |
| Login distinguishing nonexistent users from wrong passwords | Account enumeration. | Generic message/status, dummy password hash, and rate limits. |
| Password reset returning an error when email does not exist | Confirms account list. | Generic response, async delivery, and throttling. |
| Returning stack traces or exception messages in 500s | Exposes code, paths, queries, and internal data. | Centralized error handler; details in controlled logs. |
| Collapsing all errors into 400 or 200 | Clients misinterpret semantics and break retries/monitoring. | Keep status codes per HTTP contract. |
| Unifying status only while body/headers differ | State can still be inferred from responses. | Standardize schema, headers, and public messages. |
| Hiding all resources behind 404 regardless of policy | Hurts UX/API usability and masks actionable permission errors. | Decide based on sensitivity and threat model. |
| Shared-caching 404 responses | One user may receive a response shaped by another user's state/permissions. | Cache-Control and cache keys partitioned by identity/tenant. |
| Redirects containing internal URLs or tokens | Leaks topology or credentials via URLs/logs/referrers. | Allowlist targets, remove secrets from URLs. |
| Using 429 to mask server errors | Clients apply wrong retry behavior and corrupt monitoring. | Distinguish rate limits from service overload. |
| Not logging internal causes | Hinders investigation and abuse detection. | Structured logs with redaction, access control, and retention. |

## 14. Review checklist

- [ ] Status codes reflect HTTP semantics and are documented in the API contract.
- [ ] 401 is used for missing/invalid credentials with an appropriate `WWW-Authenticate` challenge.
- [ ] 403 is used when resource existence may be disclosed but the principal lacks permission.
- [ ] 404 is used to conceal existence only when policy requires it, and applied consistently across all routes/methods.
- [ ] Login, password reset, signup, and account lookup do not disclose account existence outside policy.
- [ ] Response bodies, headers, redirects, content lengths, and timing create no easily exploitable oracles.
- [ ] Validation, conflict, rate limit, overload, and server errors use proper statuses; not collapsed arbitrarily.
- [ ] 500/502/503/504 omit stack traces, SQL, paths, hostnames, versions, or exception details.
- [ ] Error responses use a stable schema, allowlisted error codes, and request IDs; body status matches HTTP status.
- [ ] Credentials, tokens, cookies, PII, and raw requests are excluded from errors.
- [ ] Required standard headers like `WWW-Authenticate`, `Allow`, and `Retry-After` are preserved without stuffing internal info.
- [ ] Redirect targets are parsed/allowlisted; URLs contain no secrets.
- [ ] Private responses have proper cache policies; caches partition by identity/tenant where needed.
- [ ] Internal logs capture sufficient investigative detail with redaction, access control, audit, and retention.
- [ ] Tests cover account/resource enumeration, timing, caching, status semantics, and error disclosure across the full API.

## Conclusion

Status codes must be semantically accurate without turning into an open window into internal state. Use 401 for invalid credentials, 403 when resource existence may be disclosed but the operation is forbidden, and 404 to conceal existence when policy requires it. For login, password reset, and private resources, inspect bodies, headers, redirects, caches, and timing because identical status codes can still form an oracle. Server errors should return generic messages with a request ID; stack traces and detailed causes belong in protected internal logs. A consistent response contract, proper server-side authorization, and enumeration testing minimize leaks while keeping APIs usable and operable.
