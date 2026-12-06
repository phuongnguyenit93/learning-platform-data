# Distinguishing 401, 403, and 404 in Access Experience Design

In an integration API, the HTTP status code is part of the **communication contract** between the service provider and the calling system. When a request fails to access data, the three codes `401 Unauthorized`, `403 Forbidden`, and `404 Not Found` can trigger three completely different behaviors in the client application: prompting for login, reporting missing permissions, or displaying that the resource is unavailable.

This lesson belongs to the **HTTP Status Codes and Response Metadata** chapter, focusing on choosing codes that both conform to HTTP semantics and support a consistent experience without leaking sensitive information. The illustrative context is a multi-tenant API for managing projects, documents, and reports.

## 1. Three questions to separate

Consider calling `GET /v1/projects/p_204`. When the server does not return data, the cause may be:

1. The caller **has not proven their identity**: missing access token, invalid token, or expired token.
2. The server **identifies the caller**, yet that caller is not permitted to perform the requested operation.
3. No project with that ID exists, **or security policy requires not disclosing** whether the project exists.

These three cases correspond to the following core meanings:

| HTTP code | Question the response answers | Typical scenario | Client handling direction |
|---|---|---|---|
| `401 Unauthorized` | Were valid authentication credentials supplied for the protected resource? | Missing token, invalid token, expired token | Trigger login/re-authentication; optionally refresh token per policy |
| `403 Forbidden` | Given the current identity/context, is this request permitted? | Logged in yet lacks report export permission, missing role, or policy fails | Explain restricted permission; guide requesting access if appropriate |
| `404 Not Found` | Is there a resource the server is willing to expose at this URI? | Nonexistent ID, deleted resource, or hidden resource to avoid revealing existence | Display not found/unavailable state; navigate back to list |

> The standard name of `401` is **Unauthorized**, yet semantically it typically indicates **missing or failed authentication**. `403` is the signal commonly used when **authorization is denied**. Do not infer from the word “Unauthorized” alone that it is an authorization error.

Two foundational concepts:

- **Authentication:** “Who is the caller, and is their proof of identity valid?” For example, verifying a bearer token, login session, or mTLS.
- **Authorization:** “Which resources may this identity view and which actions may it perform, in what context?” For example, roles, ownership, OAuth scopes, organization, or object state.

A validly logged-in user can still encounter `403`; a real resource can still be presented as `404`.

## 2. When to return 401: valid authentication required

Return `401` when an endpoint requires authentication and the current request lacks valid authentication credentials. Common situations include:

- Not sending `Authorization` to a protected endpoint.
- Sending a malformed, revoked, or unverifiable bearer token.
- An access token has expired and has not been successfully refreshed.
- The login session is no longer valid.

Example where a client requests personal info without sending a token:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server responds:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="integration-api"
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "AUTHENTICATION_REQUIRED",
    "message": "Authentication is required to access this resource.",
    "requestId": "req_a17"
  }
}
```

**Important contract point:** Under HTTP semantics, a `401` response must include at least one **challenge** in the `WWW-Authenticate` header indicating the authentication scheme applicable to the resource. For bearer-token APIs, the challenge may be `Bearer realm="integration-api"`. `WWW-Authenticate` describes the authentication mechanism; it does not mean the server must render a login screen.

When a bearer token was sent yet rejected, the response may add Bearer standard details:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="integration-api", error="invalid_token"
Cache-Control: no-store
```

Error details should be sufficient for the client to choose an action, yet avoid revealing details such as which signature step failed, internal verification config, or token contents. For requests with no token at all, a simple challenge is usually preferable to exposing error details.

**Access experience:** An app with a refresh token flow can attempt a refresh **once** upon receiving `401` due to an invalid/expired token, then retry the request if refresh succeeds. If refresh fails, the app prompts re-login and can save the user's current route if safe. Avoid infinite “401 → refresh → retry → 401” loops.

## 3. When to return 403: request understood, not permitted

`403 Forbidden` indicates the server understood the request yet refuses to authorize it. In authenticated APIs, this code typically appears when identity is valid yet **lacks permission for the action**.

Example where a user with role `viewer` can view reports yet cannot export data:

```http
POST /v1/reports/r_52/exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid-access-token>
Content-Type: application/json

{"format": "csv"}
```

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "INSUFFICIENT_PERMISSION",
    "message": "You do not have permission to export reports.",
    "requestId": "req_b28"
  }
}
```

Here, re-logging in with **the exact same identity and permissions** will not fix the problem. The UI should explain the action is restricted and optionally show a “Request access” button if governance workflows allow. Automated integration clients should log the permission failure so an administrator can adjust roles/scopes.

`403` does not strictly require the user to be logged in: an endpoint can refuse a request based on network policy, region, tenant, or other conditions that sending additional credentials will not resolve. Hence, a more accurate phrasing is **the server refuses execution in the current context**, while “authenticated yet lacking permission” is the most common case.

If the API uses OAuth 2.0 Bearer and scopes are insufficient, it may return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="integration-api", error="insufficient_scope"
```

Exposing the required scope can help integrating apps fix configuration, **only when revealing the scope does not violate security policy**. Do not return role lists, authorization rules, or internal resource structures just to explain `403`.

## 4. When to return 404: not found or intentionally undisclosed

`404 Not Found` applies not only when an ID does not exist. HTTP allows servers to use `404` to **avoid confirming the existence of a forbidden resource**.

Suppose organization A owns project `p_204`. A user in organization B guesses the ID and calls:

```http
GET /v1/projects/p_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <org-B-token>
```

If the server returns `403` for real IDs and `404` for nonexistent IDs, a caller can enumerate IDs to discover which projects exist. For resources whose identity or existence must be protected, the server can return **the same `404` pattern** in both cases:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json
Cache-Control: no-store

{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "Resource not found.",
    "requestId": "req_c39"
  }
}
```

Client applications cannot and **must not try to guess** whether a response represents a hidden real resource or a nonexistent ID. When design chooses to hide existence, UI messages should remain neutral—such as “Resource not found or inaccessible”—and navigate back to lists the user is permitted to see.

Choosing `403` vs. `404` for a real yet restricted resource depends on **visibility policy**:

- If the user **is allowed to know the resource exists** yet lacks permission for a specific action, `403` is usually more helpful (e.g., seeing a document title without permission to download the source file).
- If the user **is not allowed to know the resource exists**, returning `404` hides that information (e.g., an internal project belonging to another tenant).
- If the URI genuinely does not identify an existing resource, return `404` in the standard sense.

Using `404` to conceal resources is **an intentional security choice**, not a rule that “every missing permission returns 404”. Switching `403` to `404` must be documented in the API contract and applied consistently.

## 5. Decision flow by authentication, visibility, and action

To keep decisions consistent across both backend and client, separate three policy layers:

1. **Endpoint authentication requirement:** are valid credentials required?
2. **Resource visibility:** may the current identity know the object exists?
3. **Action permission:** for a visible object, is the specific operation allowed?

```mermaid
flowchart TD
    A["Receive API request"] --> B{"Endpoint requires authentication?"}
    B -->|Yes| C{"Credentials valid?"}
    C -->|No| X["401 + WWW-Authenticate"]
    C -->|Yes| D{"Resource exists and is visible?"}
    B -->|No| D
    D -->|No| Y["404 with neutral message"]
    D -->|Yes| E{"Operation permitted?"}
    E -->|No| Z["403 or 404 if existence must be hidden"]
    E -->|Yes| F["Execute and return matching result"]
```

This diagram is a **decision template** for resource-access endpoints; it does not replace system-specific rules. For instance, if revealing a resource is unsafe, the “visible” check must include tenant, ownership, or ACL policies before deciding to return `403`.

Scenario table for a project management API:

| Scenario | Recommended code | Rationale |
|---|---|---|
| No token when calling `GET /v1/me` | `401` | Unauthenticated; caller identity unknown |
| Expired token on private endpoint | `401` | Current credentials are no longer valid |
| Logged-in user can view report yet lacks export permission | `403` | Resource is visible; action is forbidden |
| Tenant B user guesses private project ID of Tenant A | `404` | Must not disclose Tenant A's project exists |
| User with project access enters nonexistent ID | `404` | Resource not found |
| Valid user with sufficient permissions for action | Appropriate `2xx` | Request processed successfully |
| Request blocked by policy independent of login | Typically `403` | Additional authentication will not alter refusal |

**Practical rule:** Return identical status codes, headers, and error structures across cases that security policy requires callers **not to distinguish**. Differences in response timing, `message` text, error titles, or caching behavior can also leak information under repeated probing.

## 6. Designing the response contract and client-side experience

HTTP status tells the client the **action category** needed; a stable application error code clarifies useful details without leaking data. A contract may use a shared structure:

```json
{
  "error": {
    "code": "INSUFFICIENT_PERMISSION",
    "message": "You do not have permission to perform this action.",
    "requestId": "req_b28"
  }
}
```

Where:

- HTTP status is the standard signal for proxies, SDKs, web/mobile apps, and monitoring systems.
- `error.code` is machine-readable, should be stable and documented, and independent of display language.
- `error.message` is concise and safe to show; clients can translate or rewrite it contextually.
- `requestId` aids log correlation, letting operations investigate internal causes without exposing details externally.

Never return `200 OK` with a payload like `{"success": false, "reason": "forbidden"}` on access failure: clients, caches, middleware, and monitoring can misinterpret it as success.

### Status-to-user-behavior mapping table

| HTTP | User-facing experience | Automatic SDK/client handling | What to avoid |
|---|---|---|---|
| `401` | Prompt re-login or report expired session; preserve in-progress work safely | May refresh token once; if refresh fails, raise auth error | Infinite refresh loops; defaulting to “You lack permission” |
| `403` | “You do not have permission for this action”; suggest requesting access if valid | Stop retrying with same credentials; surface missing permission/scope if allowed | Sending user back to login screen unnecessarily |
| `404` | “Resource not found or inaccessible”; suggest returning to list | Treat resource as unavailable to caller; check URI or sync flow | Confirming “resource exists yet is hidden” |

In web UIs, distinguish **full-page errors** (navigating to a deep link) from **action errors** (clicking “Export report” on an open page). For a `403` action error, keep the valid page state/data and display the notice near the action. For `401`, preserve unsent input or navigation state only if doing so does not leak data across logouts.

For token-based APIs, a simple handling flow looks like:

```text
Send request with access token
  ├─ 2xx       → consume data
  ├─ 401       → if refresh available and not yet tried: refresh and retry once
  │              if unsuccessful: prompt login/re-authentication
  ├─ 403       → report missing permission, do not auto-retry with same credentials
  └─ 404       → show resource unavailable per visibility policy
```

Clients should not attempt to turn `404` into `403` by calling another “check if resource exists” endpoint; doing so defeats data-hiding policies.

## 7. Backend implementation example: separating visibility from permission

Suppose `GET /v1/documents/:id/download` requires login. A user may be permitted to **see document metadata** yet lack permission to download the file. Conversely, if the document belongs to another tenant, even knowing it exists is forbidden.

This pseudocode illustrates check ordering, framework-agnostic:

```javascript
async function downloadDocument(request) {
  const principal = await authenticateBearer(request);

  if (!principal) {
    return response(401, {
      headers: {
        "WWW-Authenticate": 'Bearer realm="integration-api"',
        "Cache-Control": "no-store"
      },
      body: errorBody("AUTHENTICATION_REQUIRED")
    });
  }

  // Query method constrains both tenant and visibility for the principal.
  const document = await documentStore.findVisibleTo({
    documentId: request.params.id,
    tenantId: principal.tenantId,
    userId: principal.userId
  });

  if (!document) {
    // Do not distinguish invalid ID from document belonging to another tenant.
    return response(404, {
      headers: { "Cache-Control": "no-store" },
      body: errorBody("RESOURCE_NOT_FOUND")
    });
  }

  if (!can(principal, "download", document)) {
    return response(403, {
      headers: { "Cache-Control": "no-store" },
      body: errorBody("INSUFFICIENT_PERMISSION")
    });
  }

  return streamDownload(document);
}
```

`findVisibleTo` must enforce checks using the **identity from trusted authentication credentials**, never trusting a `tenantId` or `userId` supplied directly in query/body parameters. Endpoints must prevent **IDOR/BOLA** (unauthorized object access via ID): never verify only “user is logged in” and then fetch records solely by ID.

If a forbidden action must also conceal the resource's existence, the backend must return `404` in that policy branch. Apply this visibility policy consistently across list views, direct lookups, search, share links, and metadata endpoints so existence never leaks via side channels.

## 8. HTTP metadata and integration risks

Status codes are just the surface; **headers and cache policies** dictate much of real-world behavior:

**`WWW-Authenticate`.** For `401` responses, provide an appropriate challenge. If a system supports multiple authentication mechanisms, document which schemes each endpoint accepts. With OAuth Bearer, `invalid_token` can be used for invalid tokens and `insufficient_scope` on `403` when safe to disclose.

**`Cache-Control`.** `404` can be cached under HTTP rules unless restricted, risking a permission-dependent `404` being served erroneously to another user or persisting too long after permissions change. For sensitive access outcomes, set clear policies such as `Cache-Control: no-store`; use per-user/per-tenant caching only after carefully validating cache keys and shared caches.

**Operational telemetry.** Emit structured internal logs containing `requestId`, endpoint, authentication/authorization decision, visibility check result, and HTTP code. Never log raw tokens, session secrets, or sensitive data. Spikes in `401` can signal mass token expiration, `403` spikes can follow role changes, and `404` spikes can indicate broken URLs—yet never assume every `404` represents nonexistent data.

**Reliability and safety.** Never mass-retry `403`/`404` errors as if they were transient network faults. Apply rate limits, detect ID enumeration, and keep concealment policies consistent across API gateway, backend, and downstream services. Never let an API gateway return `403` while the backend returns `404` for the same hidden resource unintentionally.

**Contract versioning.** SDKs may branch on `401`/`403`/`404`, so changing `403` to `404` can break UI flows, support workflows, and automation. When changing visibility policy, update endpoint documentation, run integration tests, and assess compatibility with existing clients.

## 9. Testing edge cases

Do not test only happy-path payloads. A contract test suite for private endpoints should cover:

| Test case | Input conditions | Verification expected |
|---|---|---|
| A. Unauthenticated | Protected endpoint, request lacks `Authorization` | `401`, with appropriate `WWW-Authenticate` |
| B. Expired token | Access token past expiration | `401`; client refreshes cleanly without infinite loops |
| C. Missing action permission | Valid identity, document visible, download forbidden | `403` with safe error code; no redirect to login screen |
| D. Nonexistent | ID has no record | `404` with neutral body |
| E. Not visible | Real ID belonging to another tenant or outside visibility | `404` with response surface matching Case D |
| F. Authorized | Valid identity, resource visible, action allowed | Matching `2xx` and tenant-scoped data |
| G. Cached access | Users A and B access same URI with different permissions | No unauthorized reuse of sensitive cached responses |
| H. Permission changed | Permission just granted or revoked | State reflects updated policy within defined validity window |

In Cases D and E, verify equivalence across **status code, JSON structure, public headers, links, and UI behavior**. Where enumeration risk is high, also check timing differences and anti-enumeration controls. Internal logs are still allowed to distinguish the root cause for troubleshooting.

## 10. Mistakes that easily introduce design bugs

- **Using `401` for all permission errors:** forces clients to re-authenticate even with a valid token. Reserve `401` for missing/invalid authentication.
- **Using `403` for private resource IDs belonging to others:** confirms the object exists. Review visibility policy and consider `404`.
- **Using `404` for all authorization errors:** leaves users unaware they could request access to an object they are permitted to see. When disclosure is allowed, `403` gives a clearer experience.
- **Letting error bodies narrate internals:** e.g., “Project p_204 exists, but you belong to tenant B” defeats `404` concealment.
- **Forgetting `WWW-Authenticate` on `401`:** deprives clients and tools of the challenge describing the authentication scheme.
- **Allowing caches to store user-dependent `404`s:** causes stale errors after permission grants or cross-principal leakage.
- **Equating HTTP errors directly with UI screens:** `401` does not automatically compel every app to open a login page; `404` does not necessarily mean data was deleted. UIs interpret statuses per API contract and permitted disclosure level.

## 11. Applying these principles to API design

A well-crafted API contract states clearly, per endpoint or resource group: authentication requirements; when `401` and its challenge are returned; authorization conditions leading to `403`; and **existence-hiding rules** leading to `404`. Machine-readable error codes, client guidance, and cache policies should remain consistent across API versions.

When designing an access flow, ask three questions in order: **(1) Is authentication valid, (2) Is the resource allowed to be seen, (3) Is the action permitted?** Separating these keeps user guidance accurate, limits data exposure on the backend, and maintains a crisp HTTP contract for integrating systems.

### Standards for cross-reference

- **RFC 9110 – HTTP Semantics**, Sections 15.5.2 (401), 15.5.4 (403), 15.5.5 (404), and 11.6 (HTTP Authentication): https://www.rfc-editor.org/rfc/rfc9110
- **RFC 6750 – OAuth 2.0 Bearer Token Usage**, Section 3 (`WWW-Authenticate` and `invalid_token`, `insufficient_scope` errors): https://www.rfc-editor.org/rfc/rfc6750
- **RFC 9111 – HTTP Caching** (caching and shared cache rules): https://www.rfc-editor.org/rfc/rfc9111