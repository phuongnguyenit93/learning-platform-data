# 401 vs. 403: Distinguishing Authentication Errors from Authorization Errors

A document management API receives a request from a user to read a document. When the request fails, should the server return **401 Unauthorized**, **403 Forbidden**, or another status? Choosing the wrong status can cause the client to repeatedly prompt for login even though the user already has a valid identity, mask an authorization error, or inadvertently disclose that a private document exists.

In the **Error handling** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson explains how to select and handle these two HTTP status codes based on **subject, action, resource, and context**. The examples apply RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, auditing, and unauthorized-access testing.

## 1. Core Differences

| HTTP Code | Protocol Meaning | Common Scenario in an Authenticated API |
|---|---|---|
| **401 Unauthorized** | The request lacks valid authentication credentials for the protected resource; the server issues an authentication challenge | Missing access token; invalid, expired, revoked, or unverifiable token |
| **403 Forbidden** | The server understood the request but refuses to fulfill it | Identity is authenticated, but the subject lacks sufficient permissions to perform the action on the current resource/context |
| **404 Not Found** | No representation of the resource was found, or the server does not wish to disclose its existence | The object does not exist; or policy chooses to conceal private objects from unauthorized callers |

**Practical rule of thumb for a Bearer-token-protected API:**

- Cannot authenticate identity with valid credentials → **401**.
- Valid identity, but the authorization decision is *deny* → **403**, or **404** when the existence of the resource must not be disclosed.
- Both identity and permissions are valid → continue processing; subsequent business logic may still result in 400, 404, 409, or another error.

The name **"401 Unauthorized"** is historical and easily misleading: in common usage today, it expresses an **authentication** problem, whereas **403 Forbidden** typically indicates an **authorization** problem. However, according to HTTP semantics, 403 is a general refusal to fulfill a request and does not strictly apply only when a user is already logged in. The rule "401 when authentication is missing, 403 when permission is missing" is a **practical convention suited for authenticated APIs**, not the sole definition of every 403 scenario.

## 2. Authentication First, Authorization Second

An access decision requires the following information:

| Component | Question | Example |
|---|---|---|
| **Subject** | Who is making the request? | `user-17`, service account, session state |
| **Action** | What action is requested? | `document:read`, `document:delete` |
| **Resource** | Which object is affected? | Document `doc-42`, with `owner_id`, `tenant_id` |
| **Context** | What conditions apply? | Current tenant, active membership, environment, authentication level |

Authentication must identify the subject from trusted evidence: a valid session cookie, a Bearer token whose signature/issuer/audience/expiration have been verified, or another mechanism supported by the system. **Do not treat `userId`, `role`, or `tenantId` sent in a request body or an arbitrary header as authentication evidence.**

Next, authorization evaluates permissions for the **specific action and resource**. For example, user A who is logged in and holds the editor role in tenant X is not automatically allowed to delete user B's document in tenant X, and certainly does not automatically hold permissions in tenant Y. This is where RBAC/ABAC policies, ownership, tenant boundaries, and record state are evaluated.

~~~mermaid
flowchart TD
    A[Receive request] --> B{Valid authentication credentials?}
    B -->|No| C[401 + authentication challenge]
    B -->|Yes| D[Apply action / resource / context policy]
    D -->|Allow| E[Execute business logic]
    D -->|Deny| F{Need to conceal object existence?}
    F -->|Yes| G[404 Not Found]
    F -->|No| H[403 Forbidden]
~~~

This diagram is a rule for classifying access errors, not a reason to always return 200 when authorized: the resource may still not exist, the input data may be invalid, or there may be a business state conflict.

## 3. When to Return 401 Unauthorized?

### 3.1. Common Cases

An API requiring a Bearer token may return 401 when:

1. The `Authorization` header is missing for a resource requiring authentication.
2. The token is invalid, has a bad signature, was tampered with, has expired, or is not yet valid (`nbf`).
3. The token's issuer or audience does not match the API.
4. The token has been revoked according to the system's revocation checks.
5. The credentials provided are not accepted by the server for the requested resource.

Example when **no credentials are sent**:

~~~http
GET /api/v1/documents
Host: api.example.test

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required."
}
~~~

In HTTP, a **401 response must include a `WWW-Authenticate` header** containing at least one challenge applicable to the requested resource. For Bearer, `Bearer realm="documents-api"` informs the client of the authentication scheme it can use. `Content-Type: application/problem+json` here is an optional error body format following the Problem Details standard; using this format does not replace the HTTP header requirement.

Example when **a token was sent but is no longer valid**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token"
Cache-Control: no-store
~~~

With Bearer authentication under RFC 6750, `invalid_token` helps the client understand that the issue lies in **token validity**. Depending on policy, avoid placing internal details in `error_description`, such as verification algorithms, token structure, or sensitive identity data. When a request **contains no credentials at all**, do not mechanically add `error="invalid_token"`.

### 3.2. 401 Does Not Mean Simply "Click Log In Again"

A client can handle 401 by:

- Directing the user to the login flow if there is no active session.
- If the access token has expired and a valid refresh token exists, attempting a refresh **once according to policy**, then retrying the appropriate request.
- If refresh fails, requiring re-authentication rather than looping indefinitely.

For requests that mutate data, automatically retrying after a refresh must guarantee safety against duplicate execution, for example by using an idempotency key when appropriate. **401 does not by default permit infinite client retries.**

For applications using session cookies, 401 is still commonly used when a session is invalid. However, consider how to express the authentication challenge in a way compatible with HTTP and the application's authentication architecture; many traditional web applications redirect to a login page. For APIs returning JSON, avoid inadvertently replacing a 401 response with an HTML login page returning HTTP 200, which causes clients to misbehave.

## 4. When to Return 403 Forbidden?

403 is appropriate when the server has identified the caller and **policy denies the action**. Some examples:

| Subject and Action | Denial Reason | Typical Result |
|---|---|---|
| Reader calls full data export API, which requires admin role | Insufficient RBAC permissions | 403 |
| Editor attempts to delete a locked document that cannot be deleted | ABAC/state condition not met | 403, or 409 if it is a publicly disclosable business state conflict |
| Employee with only `invoice:read` calls `invoice:approve` | Missing scope/action permission | 403 |
| Member whose tenant access was revoked while their session is still valid | No longer holds required membership/role | 403 or 404 depending on resource-concealment policy |
| Logged-in user attempts to access the organization's admin configuration section | No permission for the feature | 403 |

Example 403 response:

~~~http
HTTP/1.1 403 Forbidden
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "You do not have permission to perform this action."
}
~~~

Do not convert every 403 into a 401 just so the client displays a login dialog: logging in again with the **same identity and permissions** will not make a forbidden action valid. If policy allows users to request additional permissions, the UI can guide them to contact an administrator or follow an access-request workflow.

### 4.1. Bearer `insufficient_scope`

When a Bearer token is valid but lacks the scope required for an endpoint, RFC 6750 defines the **`insufficient_scope`** error parameter and 403 is typically used. Depending on the case, the server can send:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="documents-api", error="insufficient_scope"
Cache-Control: no-store
~~~

The challenge on 403 can help an OAuth client understand that it needs to request additional scopes. The `scope` parameter in the response is optional; **do not disclose sensitive permission lists** if publishing them helps infer internal resources or policies. Do not mix `invalid_token` with `insufficient_scope`: one concerns an invalid token, while the other concerns the permissions of a valid token.

### 4.2. Permission Checks Must Happen on the Server

Hiding the "Delete" button, blocking routes on the frontend, or hiding resource names from the UI only aids user experience. Users can still call the API directly. Every action requires permission checks at the backend/service/repository layer or an equivalent controlled enforcement mechanism.

For example, an `editor` role may edit their own documents but not someone else's documents. When returning 403, the outcome must come from the **actual authorization policy**, not from comparing role names in frontend code.

## 5. Why Is 404 Sometimes Better Than 403?

An API that returns **403** for existing document IDs and **404** for nonexistent IDs can become an **existence oracle**: an attacker can probe IDs and deduce which records actually exist even without viewing their contents.

HTTP allows the server to return **404** instead of 403 when it wants to hide the existence of a forbidden resource. For example:

- `GET /tenants/t-a/documents/doc-private` for a confidential document in another tenant → **404**.
- A document ID that genuinely does not exist → **404**.
- A user is authenticated but lacks permission to access a general administrative reporting **feature**, unrelated to the existence of a confidential record → **403** may be clearer.

Keep in mind that **404 does not grant authorization** and does not fix IDOR/BOLA vulnerabilities. It only hides details from the returned response. Queries must still be scoped by tenant, membership, ownership, policy, and state. Avoid leaks via response bodies, exploitable latency differences, pagination, counts, guest-visible audits, or caches.

Choose the 403/404 convention based on your data model and sensitivity level, and apply it consistently across endpoints. Do not arbitrarily return 404 for every permission error if users need to know that a feature requires a certain role.

## 6. Multi-Tenant API Example: Combining 401, 403, and 404

Suppose each document has `tenantId`, `ownerId`, and `visibility`; the membership table stores roles and active status. Example policy:

- API access requires a valid Bearer token.
- Reading a document requires a token with the `documents:read` scope.
- The subject must be an **active** member of the tenant containing the document.
- A tenant admin can read non-deleted documents in the tenant.
- An owner can read their own private documents.
- An active member can read documents with `visibility = tenant`.
- A document ID belonging to another tenant must appear nonexistent to the caller.

Let's separate the three processing layers:

~~~typescript
type Principal = {
  userId: string;
  scopes: string[]; // Verified from token/authorization server
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  title: string;
};

interface DocumentRepository {
  findReadable(args: {
    userId: string;
    tenantId: string;
    documentId: string;
  }): Promise<Document | null>;
}

// Illustrative function: authenticateBearer verifies signature,
// issuer, audience, expiry, and revocation mechanism if applicable.
async function getDocument(
  bearerToken: string | null,
  requestedTenantId: string,
  requestedDocumentId: string,
  repo: DocumentRepository
) {
  const principal: Principal | null =
    await authenticateBearer(bearerToken);

  if (!principal) {
    return {
      status: 401,
      headers: {
        "WWW-Authenticate": 'Bearer realm="documents-api"',
        "Cache-Control": "no-store"
      },
      body: { code: "AUTH_REQUIRED" }
    };
  }

  if (!principal.scopes.includes("documents:read")) {
    return {
      status: 403,
      headers: { "Cache-Control": "no-store" },
      body: { code: "INSUFFICIENT_PERMISSION" }
    };
  }

  const document = await repo.findReadable({
    userId: principal.userId,
    tenantId: requestedTenantId,
    documentId: requestedDocumentId
  });

  if (!document) {
    // Includes: nonexistent, other tenant, revoked permission, hidden/deleted.
    // Do not distinguish these cases in the public response.
    return { status: 404, body: { code: "NOT_FOUND" } };
  }

  return { status: 200, body: document };
}
~~~

**Important:** `requestedTenantId` taken from the URL is a **client-selected value**, not an access right in itself. The repository must actually verify that the caller has an active membership in that tenant and that the document belongs to that exact tenant. The following `findReadable` query illustrates the required conditions:

~~~sql
SELECT d.id, d.tenant_id, d.owner_id, d.title, d.visibility
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND (
    m.role = 'admin'
    OR d.owner_id = m.user_id
    OR d.visibility = 'tenant'
  );
~~~

Parameter `$1` is `principal.userId` derived from authentication credentials, `$2` is `documentId`, and `$3` is the requested `tenantId`. The query must use parameter binding, never string concatenation with input.

This mechanism aligns with **deny by default**: if no record satisfies the policy, the repository returns null and the API can return 404. In systems with additional policies, such as ABAC based on data classification, time, or step-up level, incorporate the appropriate conditions into the policy/repository and re-check them at access time.

Do not treat the example as a copy-pasteable runnable library: `authenticateBearer` and the repository are placeholder components to be implemented with concrete technologies. It illustrates **where 401 and 403 decisions happen** as well as how to conceal objects using 404.

## 7. Edge Cases That Must Be Analyzed Clearly

### 7.1. Valid Token, Revoked Role

A token may not yet be expired, while the tenant membership has changed from editor to reader or been suspended. Authentication still succeeds, yet current authorization denies the action. The typical outcome is **403**, or **404 if the resource needs to be concealed**. If the system proactively revokes the token/session as well, the token is no longer valid and the result may be **401**. Distinguish the state of the **credential** from the state of the **permission**.

### 7.2. Valid User Requiring Step-Up Authentication

For example, deleting a tenant requires recent re-authentication. This differs from lacking a role. The API needs to define how to represent the "stronger authentication required" state suitable for the scheme in use: it can use a relevant authentication challenge in a supported flow, or an application error code such as `STEP_UP_REQUIRED` alongside the chosen status and safe guidance. Do not automatically conclude that **every** missing MFA is a 401 or that every 403 can be resolved with MFA.

Even after step-up, current permissions must still be checked and the verification evidence bound to the sensitive action if policy requires it. Completing MFA does not by itself grant tenant or object permissions.

### 7.3. Session Cookies and CSRF

If a request uses a valid session cookie but lacks or has an invalid required CSRF token, the server may return **403** because the request is rejected by a protection policy, even though the user is logged in. If the session cookie has expired, handle it as the corresponding authentication error (typically 401 for APIs). CSRF checks **do not replace** resource-level authorization.

### 7.4. Nonexistent Resource or Invalid Business Data

Do not use 403 to stand in for every error. For example:

| Scenario | Status to Consider |
|---|---|
| Malformed JSON, invalid field | 400 Bad Request or 422 Unprocessable Content depending on error and API contract |
| User has edit permission, but the record does not exist | 404 Not Found |
| User has permission to operate, but the resource version has changed | 409 Conflict or 412 Precondition Failed depending on concurrency mechanism |
| API method not supported for the resource | 405 Method Not Allowed, with `Allow` per HTTP |
| Request is rate-limited | 429 Too Many Requests |
| System or infrastructure dependency error | Appropriate 5xx, with controlled error information |

Another distinction: **407 Proxy Authentication Required** is for proxy authentication, not a substitute for application-level 401.

### 7.5. How to Check Permissions When Resource Existence Is Unknown?

Many policies need to read object metadata before deciding between 403 and 404. That internal read must run through a scoped query, or through a protected slice of data permitted **only for policy evaluation**; do not expose record contents in the response, public logs, or error messages. Do not run an unrestricted `findById` and then leak existence details when policy denies access.

## 8. Designing Error JSON and Proper UI/API Handling

Include **stable application error codes** alongside HTTP status codes so clients can decide how to display errors, such as `AUTH_REQUIRED`, `TOKEN_INVALID`, `ACCESS_DENIED`, `NOT_FOUND`, and `STEP_UP_REQUIRED`. The HTTP status is the primary signal; internal codes supplement application behavior.

An error structure can look like this:

~~~json
{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Forbidden",
  "status": 403,
  "code": "ACCESS_DENIED",
  "detail": "You do not have permission to perform this action.",
  "requestId": "req_8c1"
}
~~~

The example uses an application error-documentation URL; if no corresponding definition page exists yet, `about:blank` may be used. `requestId` supports log lookup without exposing internal policies. For sensitive data, avoid messages like "The finance department's document exists, but you are not in the allowed group" when the caller has no right to know it exists.

Frontend applications can handle responses as follows:

| Status / Code | Appropriate Behavior |
|---|---|
| 401, no valid session | Log in or refresh per policy; stop retrying when authentication fails |
| 403, access denied | Display "Insufficient permissions," guide to request access if available; do not loop re-login |
| 403 or dedicated status, `STEP_UP_REQUIRED` | Open only a server-supported step-up flow; afterward re-check the action |
| 404 for resource | Display "Not found or you do not have permission to view" if that message is appropriate |
| 409 or 412 | Reload the latest state and let the user decide whether to resubmit changes |

For SPAs or mobile apps, beware of **302 redirects to an HTML login page** from JSON endpoints. Browsers or HTTP clients might follow the redirect and receive HTML with status 200; the app would then mistakenly treat the API call as successful. Configure clear boundaries between web-page routes and API routes.

On endpoints serving private data or sensitive error responses, apply appropriate caching directives such as `Cache-Control: no-store` where needed. A 403/404 response is not safe if a shared cache mixes responses across principals.

## 9. Auditing and Error Information Security

Write structured logs to investigate denial reasons without inadvertently leaking information to the caller. Useful fields include: timestamp, request ID, verified tenant, actorId or service principal (if present), action, resourceId when permitted to log, HTTP status, normalized reason code, and policy version if used by the system.

Some rules:

- Do not log access tokens, refresh tokens, session cookies, OTPs, or `Authorization` headers.
- Distinguish **authentication failure** (`credential_missing`, `token_invalid`) from **authorization deny** (`role_insufficient`, `tenant_mismatch`, `ownership_required`) in access-controlled logs.
- Do not send internal reasons that could reveal resources or policies in the client response body; use `requestId` to correlate events when needed.
- Restrict audit log read permissions and retention periods. Check API gateway, reverse proxy, tracing, and error monitoring logs as well.
- Measure 401/403/404 rates by endpoint or anomalous behavior; high 401 rates may indicate token misconfiguration, while many cross-tenant denials may indicate ID probing.

**Do not rely on HTTP status codes to make authorization decisions:** the status is the **result** of policy enforcement, not the policy itself. Authorization must still rely on trusted server-side data and evaluate RBAC, ABAC, object, and tenant checks at every relevant access point.

## 10. 401 vs. 403 Test Matrix

Assume a system with two tenants A/B and the document-reading rules from Section 6. The API allows the owner, admin, or documents shared internally within the tenant; the `documents:read` scope is required to use the endpoint.

| Case | Expected | What to Verify |
|---|---|---|
| No Bearer token sent | **401** | `WWW-Authenticate` present; no document returned |
| Expired token sent | **401** | Token rejected; do not query documents for an unauthenticated subject |
| Token with invalid signature/audience sent | **401** | Do not trust role/scope claims in an invalid token |
| Valid token missing `documents:read` | **403** | No content returned; Bearer may indicate `insufficient_scope` |
| Active reader of tenant A reads a `tenant` document in A | **200** | Query enforces tenant and active membership |
| Active reader of A reads someone else's private document in A | **404** per concealment policy | Indistinguishable from a nonexistent ID |
| Owner of private document in A reads that document | **200** | Ownership verified against the database |
| Admin of tenant A reads a document in B | **404** per concealment policy | No cross-tenant access by altering ID/URL |
| Valid token, membership has been revoked | **403/404** per policy | Do not use stale cached membership to grant access |
| User has read permission but lacks delete permission | **403** | Per-action authorization, not inferred from read permission |
| Reading an ID that has never existed | **404** | No data leak or differing message |
| Expired session cookie | **401** per matching API contract | Client is not mistakenly redirected to HTML 200 |
| Valid cookie, invalid CSRF token | **403** per chosen mechanism | Mutating operation is not executed |

Beyond individual cases, automate checks for:

1. **No existence disclosure:** cross-tenant resources, private resources, and nonexistent resources produce consistent response structures according to policy.
2. **No bypasses:** direct APIs, bulk/export/search, GraphQL resolvers, background jobs, or other repositories evaluate the same permissions.
3. **Mutating state:** changing roles, revoking membership, or transitioning document state immediately before a request must have the proper effect on 403/404 outcomes.
4. **Headers and contract:** 401 must have the right scheme challenge; Bearer `invalid_token` / `insufficient_scope` used in the right context; appropriate body and Content-Type.
5. **Frontend:** 401 triggers bounded login/refresh behavior; 403 does not cause a refresh loop; 404 does not display sensitive metadata.
6. **Logs and caches:** no token, unauthorized data, or internal content leaked; one principal's response is never served to another principal.

### Self-Check

1. Why should a logged-in user who lacks the `admin` role generally receive 403 instead of 401?
2. If a token is valid but the member was removed from the tenant, are they still considered authenticated? How will the object access outcome change?
3. Why is 404 sometimes more appropriate than 403 for private documents, and can 404 replace authorization?
4. What is the role of `WWW-Authenticate` in a 401 response? How does `invalid_token` differ from `insufficient_scope`?
5. If an API returns 401 when permissions are lacking, what bug can automatic frontend token refresh cause?

## 11. Implementation Takeaways

**401: valid authentication credentials and an appropriate challenge are required. 403: the request is refused, usually due to insufficient permissions after authentication. 404: can be used to conceal the existence of a forbidden object.** Status selection must follow authentication and authorization decisions based on trusted subject, action, resource, tenant, and context.

Consistent error codes help clients handle responses properly, while **true protection** lies in server-side permission checks, object/tenant query filtering, preventing response leaks, and tests covering every access path.
