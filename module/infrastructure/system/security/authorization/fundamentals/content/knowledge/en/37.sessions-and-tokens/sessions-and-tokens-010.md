# Do not trust unverified claims

A request may carry a JWT, session cookie, header, or parameter containing information such as `sub` (user), `role` (role), `scope` (scope), `tenant_id` (tenant), and `exp` (expiration). These values are commonly called **claims**: assertions about a subject or a session. A claim becomes trusted input for the system only after the server properly verifies its issuer, integrity, intended use, and validity state.

In authorization, two steps must be distinguished:

- **Token/session authentication:** Does the request genuinely represent the declared subject?
- **Authorization decision:** Is the authenticated subject permitted to perform the **specific action** on the **specific resource**, within the **current tenant and context**?

A JWT with a valid signature can still contain a revoked role, belong to another tenant, or be intended for a different API. Therefore, **decoding claims is not verifying claims; verifying claims does not automatically equate to granting authorization**.

## 1. Understanding claim trust boundaries

A JWT typically has three parts formatted as `header.payload.signature`, separated by dots. The payload is Base64URL-encoded for transport; **Base64URL is not confidential encryption and does not prove authenticity**. Anyone receiving the token can read the payload and construct a new payload string. Only verifying the signature under a trusted key and algorithm policy detects tampering with signed data.

Example of an apparently valid payload:

~~~json
{
  "iss": "https://id.example.test/",
  "sub": "user-42",
  "aud": "https://api.example.test",
  "exp": 1893456000,
  "role": "admin",
  "tenant_id": "tenant-a"
}
~~~

Looking at the JSON above **cannot** establish that the caller is an administrator. You must know whether the token was signed by an issuer the API trusts, is meant for this API, remains valid, and whether the role/tenant still aligns with current access policy.

| Data source | Initial trust level | Safe usage |
| --- | --- | --- |
| Body, query, `X-User-Id`, `X-Role`, `X-Tenant-Id` headers | Client-controlled | Treat strictly as a request or lookup parameter; verify on server |
| *Decoded* JWT payload without signature verification | Untrusted | Limited diagnostics only; never use for authentication or authorization |
| Claims from a fully verified access token | Confirmed issuer, integrity, and token constraints | May serve as identity/scope inputs strictly per issuer contract |
| Roles, memberships, account/resource status from controlled data store | Trusted per source freshness and consistency | Use to evaluate RBAC, ABAC, object-level, and tenant policies |
| Session ID successfully looked up in server session store | Session authenticated per system policy | Derive identity from verified session, then evaluate current permissions |

**Origin principle:** Clients are allowed to *state* which `tenant_id` or `resource_id` they wish to access; clients are never allowed to *certify* that they belong to that tenant or own that resource.

## 2. Failure scenario: trusting client-sent payloads or headers

Suppose a report-reading API uses this code:

~~~ts
// WRONG: JWT decode only reads payload without verifying signature.
const payload = decodeJwt(accessToken);
if (payload.role === "admin") {
  return exportReport(request.params.reportId);
}
~~~

An attacker can edit the payload to set `role = "admin"` and send the modified token to the server. If the system only decodes, the tampered value is trusted as authentic data.

Another variant needs no JWT at all:

~~~http
GET /tenants/tenant-b/reports/report-99
X-User-Id: user-42
X-Role: admin
X-Tenant-Id: tenant-b
~~~

Those headers can be filled in by the client itself. Even when requests pass through a gateway, backends may trust identity info from the gateway only when an **enforced trust boundary** exists: the backend accepts no spoofed external headers directly, the gateway strips client-supplied headers before injecting identity, and the internal channel is authenticated/protected. Without those guarantees, the backend must verify tokens and permissions itself.

A subtler scenario: a real, unexpired JWT with a valid signature containing `role: "manager"`. After token issuance, an administrator revoked the role or removed tenant membership. If the API treats old claims as permanently valid permissions, the user can still read data they are no longer permitted to access.

## 3. Verification chain from request to authorization decision

~~~mermaid
flowchart TD
    A["Request: Bearer token / session cookie"] --> B["Extract credentials<br/>untrusted input"]
    B --> C{"Token or session<br/>verified?"}
    C -->|No| D["401 Unauthorized"]
    C -->|Yes| E["Authenticated principal<br/>issuer + subject + session"]
    E --> F["Look up current membership, roles<br/>and resource by tenant"]
    F --> G{"Policy allows<br/>action on resource?"}
    G -->|No| H["403 Forbidden<br/>or 404 per policy"]
    G -->|Yes| I["Execute operation"]
~~~

Three questions must be answered in order:

1. **Who vouches for this claim?** Is the JWT signature or server session valid and from a trusted source?
2. **Does the claim fit this request?** Do issuer, audience, token type, validity window, and other constraints match this API?
3. **What is the subject currently allowed to do?** Is there an active membership, right role/scope, resource in the right tenant, and are ABAC conditions like owner, document status, time, or approval workflow satisfied?

The first two questions produce an *authenticated principal*. Only the third produces an *authorization decision*.

## 4. Verifying JWT access tokens on the server

The server must use a maintained JWT verification library configured per its contract with the identity provider/authorization server. A sound procedure includes:

1. **Extract the token from the designated source.** For Bearer token APIs, parse the `Authorization: Bearer ...` header strictly; do not silently fall back to credentials from other locations unless supported. Never log raw tokens.
2. **Pin issuer and trusted key set in server configuration.** Accept only approved issuers. The JWKS endpoint must be configured or discovered from a controlled issuer; never fetch keys from `jku`/`x5u` URLs self-specified by the token header.
3. **Verify signature with an allowed algorithm.** Pin algorithms compatible with the issuer (e.g., `RS256`); reject `alg: none` and unlisted algorithms. `kid` only selects a *key within the trusted source*; it never makes a new key source trustworthy.
4. **Validate standard claims.** `iss` must match the issuer; `aud` must include the receiving API; `exp` is mandatory per profile and unexpired; `nbf` (if present) is not in the future beyond tolerance; `iat` and token age are checked when required by profile. Clock skew tolerance should be small and justified.
5. **Check token type and application constraints.** Distinguish *access tokens* from *ID tokens* and *refresh tokens*. If the profile uses `typ: at+jwt`, verify that exact value. Also check client/subject, scope, tenant, or token binding when required by design.
6. **Check session/permission status when needed.** Signatures do not automatically reflect logout, token revocation, account lockout, tenant membership removal, or role changes after issuance. Combine short access token lifetimes with server status checks, permission versions, `jti` denylists, or introspection matching the risk.

A token signed by the right issuer but carrying an `aud` intended for another service must still be rejected. Likewise, **ID tokens inform the client that a user logged in**, and must not be used as access tokens to call APIs unless a specific protocol/design explicitly defines an equivalent mechanism.

### TypeScript example: constructing a principal from a verified JWT

The example below assumes the authorization server issues **JWT access tokens under a profile with `typ: at+jwt`**, signed with `RS256`, requiring `sub` and `exp`. Issuer, JWKS, and audience URLs are illustrative server config; real deployments must load trusted values from the operational environment.

~~~ts
import { createRemoteJWKSet, jwtVerify } from "jose";

const ISSUER = "https://id.example.test/";
const AUDIENCE = "https://api.example.test";
const JWKS = createRemoteJWKSet(
  new URL("https://id.example.test/.well-known/jwks.json")
);

type Principal = {
  subject: string;
  issuer: string;
  tokenId?: string;
};

class UnauthenticatedError extends Error {}

export async function authenticateAccessToken(
  authorization: string | undefined
): Promise<Principal> {
  const match = /^Bearer\s+(\S+)$/i.exec(authorization ?? "");
  if (!match) throw new UnauthenticatedError("Missing Bearer token");

  // jwtVerify verifies signature along with iss, aud, and exp/nbf if present.
  // Accepts only keys from configured JWKS and the RS256 algorithm.
  const { payload, protectedHeader } = await jwtVerify(match[1], JWKS, {
    issuer: ISSUER,
    audience: AUDIENCE,
    algorithms: ["RS256"],
    clockTolerance: "5s",
  });

  if (protectedHeader.typ !== "at+jwt") {
    throw new UnauthenticatedError("Unexpected token type");
  }
  if (
    typeof payload.sub !== "string" ||
    payload.sub.length === 0 ||
    typeof payload.exp !== "number"
  ) {
    throw new UnauthenticatedError("Missing required claims");
  }

  return {
    subject: payload.sub,
    issuer: ISSUER,
    tokenId: typeof payload.jti === "string" ? payload.jti : undefined,
  };
}
~~~

Points to understand in the example:

- `jwtVerify` is the authentication gate; reading the payload beforehand with `decodeJwt` or splitting strings is **insufficient**. If signature, issuer, audience, algorithm, or JWT time constraints fail, the library throws.
- `exp` is validated for time when present; the code also **mandates** that this claim exist per profile. Checking `typ` reflects the token contract assumed by the example; an issuer not using that profile must configure the corresponding token-type check rather than arbitrarily skipping ID/access token differentiation.
- Verification errors map at the HTTP layer to **401** with a safe message; never return the JWT, signature details, or internal info to the client. JWKS availability must be managed via caching, key rotation, and fail-closed policies.
- `Principal` holds only the verified identity. The code deliberately **does not** assign admin or tenant privileges from the payload. When multiple issuers exist, identify subjects by the `(iss, sub)` pair, as `sub` values can collide across issuers.

### From principal to resource permissions

Suppose the user wants to read `report-99` in `tenant-b`. The tenant taken from the URL remains client-chosen input. The server must check that the user holds active membership in that tenant, the report genuinely belongs to that tenant, and policy permits reading.

~~~ts
// Service-layer pseudocode: memberships, reports, and policy are internal
// implemented and access-controlled services/repositories.
async function canReadReport(
  principal: Principal,
  requestedTenantId: string,
  reportId: string
): Promise<boolean> {
  const membership = await memberships.findActive({
    issuer: principal.issuer,
    subject: principal.subject,
    tenantId: requestedTenantId,
  });
  if (!membership) return false;

  const report = await reports.findByIdAndTenant({
    id: reportId,
    tenantId: requestedTenantId,
  });
  if (!report) return false;

  return policy.allows({
    actor: { subject: principal.subject, roles: membership.roles },
    action: "report:read",
    resource: report,
    context: { tenantId: requestedTenantId },
  });
}
~~~

In practice, queries and read/write operations must always be **tenant-scoped on the server**. Hiding UI buttons or carrying `tenant_id` in an access token never replaces object-level checks. Someone may be an admin of `tenant-a` yet have zero permissions in `tenant-b`. When immediacy is required, read membership/policy from current sources or use bounded caches with proper invalidation. For concurrent writes, evaluate permissions close to update time and enforce tenant conditions right inside the update query.

## 5. Valid JWT yet claims are still insufficient to grant authorization

There are at least four distinct levels of correctness:

| Scenario | Conclusion |
| --- | --- |
| Payload self-declares `role: admin`, invalid signature | Reject authentication: no trusted principal |
| Valid signature, but `aud` meant for another API, expired, or wrong issuer | Reject authentication: token invalid for current request |
| Valid token carries `role: manager` yet role was revoked | Only shows issuer once asserted the role; must enforce freshness/revocation policy before granting permissions |
| Valid token and membership, yet report belongs to another tenant | Reject authorization on specific resource |
| Token, membership, resource, and policy conditions all valid | Allow exact requested action |

**RBAC** uses system-recognized roles (such as `reviewer`, `admin`); **ABAC** adds attributes like document status, department, owner, or time. Object-level permissions verify the relationship between subject and record. All three must be evaluated within the **current tenant and context**. If roles/scopes inside a token are accepted as a permission source, an explicit contract is needed defining the issuer, which permissions the token represents, revocation latency, and max lifetime; never assume every signed claim suffices to access every resource.

Even a completely valid token can be stolen. Verifying a signature does not prove the sender possesses the user's device; a Bearer token works for whoever holds it. HTTPS, secure token storage, sensible TTLs, revocation, and holder-binding mechanisms when needed serve as additional layers of defense.

## 6. Session cookies and opaque tokens follow the same principle

Not every credential is a JWT:

- **Server-side session:** Cookies typically hold a random session ID. The server looks up the session ID in the session store, checking expiry, revocation, user status, and required conditions. Never treat client-chosen IDs or unauthenticated JSON cookies as proof of permission.
- **Signed/encrypted cookie:** If a cookie carries state data, the server must verify MAC/signatures or authenticated encryption, expiration, and key rotation policies. Encryption alone does not replace integrity verification. State values can also be stale despite valid signatures.
- **Opaque access token:** The API does not read claims from the token string. It verifies via a trusted authorization server/introspection endpoint or internal session/token store; checking `active`, issuer/client/audience/scope, and expiration per protocol. Introspection outcomes must still pass through resource-level authorization decisions.

For browser cookie apps, also set appropriate `Secure`, `HttpOnly`, `SameSite`, and CSRF protections on state-changing requests. Cookie attributes mitigate browser risks, **not** replace server-side session verification and authorization.

## 7. Common implementation flaws and fixes

| Mistake | Risk | Fix |
| --- | --- | --- |
| `JSON.parse` JWT payload and read `isAdmin` | Client can tamper with claims | Require full JWT verification before building principal |
| Checking signature only, skipping `iss`/`aud`/token type | Token from another source or ID token mistaken for access token | Configure fixed issuer, audience, algorithm, and token profile |
| Accepting `alg` or JWKS URL proposed by token | Algorithm confusion or untrusted key injection | Keep algorithm allowlists and key sources in server config |
| Using `tenant_id` from URL/header as proof of membership | Cross-tenant access (IDOR/BOLA) | Check membership and query resources scoped by tenant |
| Treating roles in JWT as always current | Access persists after revocation | Appropriate TTLs, current permission lookups, introspection/revocation, or versions |
| Only disabling buttons on frontend | Direct API calls bypass controls | Enforce server-side policies across all access paths |
| Gateway adds `X-User` while backend still accepts external headers | Identity spoofing in headers | Block direct access, strip client headers, secure gateway-backend channel |
| Skipping verification when JWKS or session store fails | Fail open and control bypass | Reject requests or return transient errors; monitor incidents |
| Logging access tokens or refresh tokens | Credential leakage enabling reuse | Log error codes, request IDs, and safe metadata; never raw tokens |

## 8. Testing: intentionally send bad claims

The scenarios below are mandatory tests for an endpoint requiring login and tenant-scoped authorization:

| Test case | Expected outcome |
| --- | --- |
| Missing token, tampered payload, bad signature, or `alg: none` | **401** |
| Expired token, before `nbf`, wrong issuer, or wrong audience | **401** |
| ID token/refresh token sent to an access-token-only endpoint | **401** |
| Valid access token but subject disabled or session/token revoked per policy | Rejected; typically **401** per authentication contract |
| Valid token, user lacks tenant membership | **403** or **404** per non-disclosure policy |
| User is admin of tenant A but requests tenant B report | **403/404**, no B data returned |
| User has report read permission but calls delete action | **403** |
| Client injects `X-Role: admin` or alters `tenant_id` | Does not alter server check outcomes |
| User has membership, same-tenant resource, and policy allows action | Succeeds within proper data scope |

Test across HTTP endpoints, background jobs, GraphQL resolvers, exports, search, and alternative paths to the same resource. Specifically test role/tenant changes between two requests, warm permission caches, signing key rotation, and unreachable issuer/JWKS scenarios. Returned payloads must never leak cross-tenant resources, even through verbose error messages.

## 9. Practice exercise

**Scenario:** A token has a valid signature, `sub = user-42`, `role = editor`, `tenant_id = tenant-a`, and an unexpired `exp`. The client calls `PATCH /tenants/tenant-b/documents/doc-7` and also sends `X-Role: admin`. In the database, `user-42` is only an editor in tenant A; `doc-7` belongs to tenant B.

1. Can the server read `X-Role` to permit the update?
2. Is having a valid token enough to update `doc-7`?
3. At a minimum, which data must the server verify?

**Suggested answers:** (1) No, client-supplied headers do not prove roles. (2) No, the token only helps authenticate identity and claims covered by the issuer contract. (3) Verify the credential and identify the principal; check the principal's membership in tenant B; query the document by `id + tenant B`; verify `document:update` permission and current ABAC conditions. Due to missing tenant B membership, the request must be rejected prior to updating.

**Code review rule of thumb:** Every path from `claim` to `allow` must answer: *where did the claim come from, how was it verified, which API is it meant for, how fresh is it, and which policy confirms permission on the exact resource/tenant?* If any link remains unproven, do not grant access.
